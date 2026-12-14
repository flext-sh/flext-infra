"""FLEXT embedded-code gate: ruff lint and format over embedded documentation code.

The code inside documentation is still code — parseable embedded sources are
held to the ruff contract. This gate extracts fenced ``python`` blocks and
doctest examples into one temporary source tree. It is the single owner of
ruff over Markdown fences: ``check`` renders the lint verdict of the fences
and the format verdict of every source read-only; ``fix`` — reached from
``make check`` — applies ruff's lint repairs to the fences, formats, verifies
the lint residue and writes the result back into fenced blocks when every
block of a file round-trips cleanly. Invalid Python
fences fail loudly; docstring write-back stays a human decision.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import tempfile
import time
from collections.abc import Mapping, MutableMapping, MutableSequence, Sequence
from pathlib import Path
from typing import ClassVar, override

from flext_infra import c, config, m, p, u
from flext_infra.gates import (
    FlextInfraGates,
    FlextInfraMarkdownCodeSources,
    FlextInfraMarkdownGateBase,
)


class FlextInfraGatesMarkdownCode(FlextInfraGates):
    """Embedded documentation-code gate."""

    gate_id: ClassVar[str] = c.Infra.MARKDOWN_CODE
    gate_name: ClassVar[str] = "Markdown Code"
    can_fix: ClassVar[bool] = True

    def _format_command(
        self,
        project_dir: Path,
        sources_dir: Path,
        *,
        write: bool,
    ) -> Sequence[str]:
        """Build one ruff format invocation (verdict with ``--check``, write otherwise).

        The project's own ``pyproject.toml`` is the format contract owner: embedded
        blocks must satisfy the exact same configuration (notably ``preview``) that
        ``make check`` and ``refactor mod`` apply to authored source. ``--isolated``
        ignored that contract and produced a second, divergent formatting, so a
        documented block could never satisfy both surfaces at once.

        Returns:
            The resulting ``Sequence[str]``.

        """
        args = ["format", "--no-cache", "--output-format", "concise"]
        config_path = project_dir / c.PYPROJECT_FILENAME
        args += (
            ["--config", str(config_path)] if config_path.is_file() else ["--isolated"]
        )
        return self._python_console_script_command(
            c.Infra.RUFF,
            *args,
            *(("--check",) if not write else ()),
            str(sources_dir),
        )

    def _lint_command(
        self,
        project_dir: Path,
        sources: Sequence[Path],
        *,
        fix: bool,
    ) -> Sequence[str]:
        """Build one ruff lint invocation over the extracted fence sources.

        The project's own ``pyproject.toml`` is the rule contract; the declared
        ``lint_fix``/``lint_check`` modes and the fence-only ignores complete it.

        Returns:
            The resulting ``Sequence[str]``.

        """
        ruff = config.Infra.codegen.make.ruff
        config_path = project_dir / c.PYPROJECT_FILENAME
        return self._python_console_script_command(
            c.Infra.RUFF,
            c.Infra.VERB_CHECK,
            *(ruff.lint_fix if fix else ruff.lint_check),
            "--extend-ignore",
            ",".join(c.Infra.PYTHON_FENCE_RUFF_EXTEND_IGNORE),
            "--no-cache",
            "--output-format",
            "concise",
            *(("--config", str(config_path)) if config_path.is_file() else ()),
            *map(str, sources),
        )

    @staticmethod
    def _lint_sources(
        project_dir: Path,
        sources_dir: Path,
        embedded: Mapping[str, tuple[str, tuple[str, int]]],
    ) -> Sequence[Path]:
        """Select the extracted Markdown fences the lint contract governs.

        Docstring examples stay format-only. A projected guide is linted once
        at its workspace source: its copy only reports the projection context.

        Returns:
            The staged source paths of the governed fences.

        """
        documents: MutableMapping[str, bool] = {}
        for _text, (document, _line) in embedded.values():
            if document not in documents:
                path = project_dir / document
                documents[document] = path.suffix != c.Infra.EXT_PYTHON and not (
                    path.read_text(c.DEFAULT_ENCODING).startswith(
                        c.Infra.DOCS_PROJECTION_MARKER
                    )
                )
        return tuple(
            sources_dir / name
            for name, (_text, (document, _line)) in embedded.items()
            if documents[document]
        )

    def _origin_issue(
        self,
        origin: Mapping[str, tuple[str, int]],
        location: tuple[str, int],
        message: str,
    ) -> p.Infra.Issue | None:
        """Map one extracted-source finding back to its documentation location.

        Returns:
            The resulting ``m.Infra.Issue | None``.

        """
        source, line = location
        if (documented := origin.get(Path(source).name)) is None:
            return None
        return m.Infra.Issue(
            file=documented[0],
            line=documented[1] + line - 1,
            column=1,
            code=self.gate_id,
            message=message,
        )

    def _issues_from_ruff(
        self,
        project_dir: Path,
        result: p.Cli.CommandOutput,
        origin: Mapping[str, tuple[str, int]],
        *,
        default_message: str,
    ) -> Sequence[p.Infra.Issue]:
        """Translate one ruff result into origin-mapped findings coded with this gate.

        Every ruff line that names an extracted source (verdict, parse error or
        any other diagnostic) maps to its documentation file and line, carrying
        the ruff line as evidence. A failed run naming no source never reads
        as a clean pass: the tool-level error becomes the finding.

        Returns:
            The resulting ``Sequence[p.Infra.Issue]``.

        """
        issues: MutableSequence[p.Infra.Issue] = []
        for line in (result.stdout + "\n" + result.stderr).splitlines():
            match = c.Infra.MARKDOWN_CODE_SOURCE_RE.search(line)
            issue = (
                self._origin_issue(
                    origin,
                    (match.group("file"), int(match.group("line") or 1)),
                    f"{default_message}: {line.strip()}",
                )
                if match
                else None
            )
            if issue is not None:
                issues.append(issue)
        if not u.Cli.process_succeeded(result.outcome) and not issues:
            issues.append(
                self._command_error_issue(result, c.Infra.RUFF, str(project_dir)),
            )
        return issues

    @staticmethod
    def _embedded_sources(
        project_dir: Path,
        scope_facts: p.Infra.GitScopeFacts | None,
        *,
        include_hidden: bool = False,
    ) -> Mapping[str, tuple[str, tuple[str, int]]]:
        """Name every embedded source with its text and documentation origin.

        Returns:
            The resulting ``Mapping[str, tuple[str, tuple[str, int]]]``.

        """
        markdown_files = FlextInfraMarkdownGateBase.collect_markdown_files(
            project_dir, scope_facts
        )
        return {
            name: (text, origin)
            for name, text, origin in (
                *FlextInfraMarkdownCodeSources.fenced_block_sources(
                    project_dir,
                    markdown_files,
                    include_hidden=include_hidden,
                ),
                *FlextInfraMarkdownCodeSources.docstring_sources(
                    project_dir,
                    scope_facts,
                ),
            )
        }

    @override
    def selected_for(self, project_dir: Path, ctx: p.Infra.GateContext) -> bool:
        """A project with either input kind of embedded code selects the gate.

        Applicability is the cheap derivation of the declared input kinds:
        governed Markdown or first-party Python. Extraction belongs to the
        gate's execution, which examines those inputs once and reports a
        project without embedded code as clean.

        Returns:
            The resulting ``bool``.

        """
        return bool(
            FlextInfraMarkdownGateBase.collect_markdown_files(
                project_dir,
                ctx.scope_facts,
            )
        ) or bool(self._python_targets(project_dir))

    def _run_extracted(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
        *,
        fix: bool,
    ) -> tuple[bool, bool, Sequence[p.Infra.Issue], bool]:
        """Run the single format operation over extracted sources.

        Returns ``(ran, passed, issues, tool_failed)``: ``ran`` is False only when the
        project carries no governed Python fence and no docstring example.
        Unparseable Python fences are findings here, never invisible
        fragments: a block written as Python is Python.

        Returns:
            ``tool_failed`` is True only when the repair formatter process
            failed, which is a native ``ERROR`` rather than a finding.

            The resulting ``tuple[bool, bool, Sequence[p.Infra.Issue], bool]``.

        """
        findings: MutableSequence[p.Infra.Issue] = [
            *self._fence_issues(project_dir, ctx.scope_facts, hidden=False),
            *(
                ()
                if fix
                else self._fence_issues(project_dir, ctx.scope_facts, hidden=True)
            ),
        ]
        embedded = self._embedded_sources(
            project_dir,
            ctx.scope_facts,
            include_hidden=fix,
        )
        if not embedded:
            return bool(findings), not findings, tuple(findings), False
        with tempfile.TemporaryDirectory(prefix="flext-markdown-code-") as tmp:
            sources_dir = Path(tmp)
            origin: MutableMapping[str, tuple[str, int]] = {}
            for name, (text, located) in embedded.items():
                (sources_dir / name).write_text(text, c.DEFAULT_ENCODING)
                origin[name] = located
            ran = True
            linted = self._lint_sources(project_dir, sources_dir, embedded)
            lint_failed = False
            if fix and linted:
                repaired = self._run(
                    self._lint_command(project_dir, linted, fix=True),
                    project_dir,
                    ctx,
                )
                lint_failed = (
                    repaired.outcome.raw_return_code
                    not in c.Infra.RUFF_COMPLETED_EXIT_CODES
                )
            formatted = self._run(
                self._format_command(project_dir, sources_dir, write=fix),
                project_dir,
                ctx,
            )
            format_ok = u.Cli.process_succeeded(formatted.outcome)
            if fix:
                findings.extend(
                    self._issues_from_ruff(
                        project_dir,
                        formatted,
                        origin,
                        default_message=(
                            "embedded block does not survive the format round-trip"
                        ),
                    ),
                )
                if format_ok:
                    changes = self._splice_formatted_blocks(
                        project_dir,
                        sources_dir,
                        ctx.scope_facts,
                    )
                    if changes:
                        u.Cli.publish_file_changes(
                            changes,
                            lock_path=u.Infra.mutation_lock_path(project_dir).unwrap(),
                        ).unwrap()
                    # Docstrings are not written back: staged formatting is
                    # native success, but their unchanged sources still block.
                    findings.extend(
                        m.Infra.Issue(
                            file=location[0],
                            line=location[1],
                            column=1,
                            code=self.gate_id,
                            message=(
                                "docstring example requires formatting; "
                                "source was not rewritten"
                            ),
                        )
                        for name, (text, location) in embedded.items()
                        if Path(location[0]).suffix == c.Infra.EXT_PYTHON
                        and (sources_dir / name).read_text(c.DEFAULT_ENCODING) != text
                    )
            else:
                findings.extend(
                    self._issues_from_ruff(
                        project_dir,
                        formatted,
                        origin,
                        default_message=(
                            "embedded code is not ruff-formatted (fix via `make check`)"
                        ),
                    ),
                )
            if linted and not lint_failed:
                findings.extend(
                    self._issues_from_ruff(
                        project_dir,
                        self._run(
                            self._lint_command(project_dir, linted, fix=False),
                            project_dir,
                            ctx,
                        ),
                        origin,
                        default_message="embedded code fails the ruff lint contract",
                    ),
                )
            passed = format_ok and not lint_failed and not findings
        return ran, passed, findings, fix and (lint_failed or not format_ok)

    def _fence_issues(
        self,
        project_dir: Path,
        scope_facts: p.Infra.GitScopeFacts | None,
        *,
        hidden: bool,
    ) -> Sequence[p.Infra.Issue]:
        """Report broken Python fences, or Python hidden behind a neutral language.

        One enumeration serves both scans; ``hidden`` selects the scanner and
        its diagnostic.

        Returns:
            The resulting ``Sequence[p.Infra.Issue]``.

        """
        scan = (
            FlextInfraMarkdownCodeSources.hidden_fences
            if hidden
            else FlextInfraMarkdownCodeSources.broken_fences
        )
        message = (
            c.Infra.MARKDOWN_CODE_HIDDEN_FENCE_MESSAGE
            if hidden
            else c.Infra.MARKDOWN_CODE_BROKEN_FENCE_MESSAGE
        )
        return tuple(
            m.Infra.Issue(
                file=md_path.relative_to(project_dir).as_posix(),
                line=fence.opening_line,
                column=1,
                code=self.gate_id,
                message=message.format(language=fence.language or "untagged"),
            )
            for md_path in FlextInfraMarkdownGateBase.collect_markdown_files(
                project_dir,
                scope_facts,
            )
            if md_path.is_file()
            for _index, fence in scan(
                md_path.read_text(c.DEFAULT_ENCODING),
                md_path,
            )
        )

    def _splice_formatted_blocks(
        self,
        project_dir: Path,
        sources_dir: Path,
        scope_facts: p.Infra.GitScopeFacts | None,
    ) -> Sequence[p.Cli.FileChange]:
        """Plan formatted blocks back into docs whose round-trip recompiles cleanly.

        Enumeration matches the extractor exactly: every parseable governed
        Python fence (``notest`` included) and every fence the shared
        ``docs_fence_hides_python`` predicate selects own a staged source,
        share its index, and take part in the all-or-nothing splice; fragments
        stay byte-identical. Nothing is written
        here: the caller publishes the whole batch in one verified effect.

        Returns:
            One change per rewritten document, in enumeration order.

        """
        changes: MutableSequence[p.Cli.FileChange] = []
        for md_path in FlextInfraMarkdownGateBase.collect_markdown_files(
            project_dir, scope_facts
        ):
            spliced = self._splice_document(md_path, project_dir, sources_dir)
            if spliced is not None:
                changes.append(spliced)
        return changes

    def _splice_document(
        self,
        md_path: Path,
        project_dir: Path,
        sources_dir: Path,
    ) -> p.Cli.FileChange | None:
        """Plan one document's formatted blocks back when its round-trip holds.

        Returns:
            The document's change, or ``None`` when it stayed identical.

        Raises:
            ValueError: If a staged block does not survive the round trip.

        """
        before = u.Cli.atomic_read_binary_file_state(md_path, required=True).unwrap()
        content = (before.content or b"").decode(c.DEFAULT_ENCODING)
        relative_posix = md_path.relative_to(project_dir).as_posix()
        staged = FlextInfraMarkdownCodeSources.formattable_fences(
            content,
            md_path,
            include_hidden=True,
        )
        if not staged:
            return None
        blocks, round_trips = self._formatted_blocks(
            tuple(index for index, _fence in staged),
            relative_posix,
            sources_dir,
            md_path,
        )
        if not round_trips:
            msg = (
                f"formatted block round-trip failed for {relative_posix}; "
                "the repair cannot publish a partial document"
            )
            raise ValueError(msg)
        replacements = {
            fence: (self._governed_info(fence), block)
            for (_index, fence), block in zip(staged, blocks, strict=True)
            if block != fence.code or not u.Infra.docs_is_python_fence(fence)
        }
        if not replacements:
            return None
        updated = u.Cli.markdown_rewrite_fences(content, replacements)
        if updated == content:
            return None
        return m.Cli.FileChange(
            path=md_path,
            before=before,
            desired_content=updated.encode(c.DEFAULT_ENCODING),
            desired_mode=(
                before.mode if before.mode is not None else c.Infra.CONFIG_SPEC[1]
            ),
        )

    @staticmethod
    def _governed_info(fence: p.Cli.MarkdownFence) -> str:
        """Return the fence info the embedded-code gate governs.

        A compiling neutral fence is relabeled ``python`` while preserving the
        markers (``notest``) that follow the language token.

        Returns:
            The resulting ``str``.

        """
        return u.Infra.docs_python_info(fence)

    @staticmethod
    def _formatted_blocks(
        staged: Sequence[int],
        relative_posix: str,
        sources_dir: Path,
        md_path: Path,
    ) -> tuple[list[str], bool]:
        """Read the formatted sources of one document's parseable blocks.

        Returns:
            The ``(blocks, round_trips)`` pair; a missing or non-recompilable
            staged source ends the round trip.

        """
        blocks: MutableSequence[str] = []
        for index in staged:
            source = sources_dir / FlextInfraMarkdownCodeSources.source_name(
                relative_posix,
                index,
            )
            if not source.is_file():
                return (list(blocks), False)
            formatted = source.read_text(c.DEFAULT_ENCODING)
            if FlextInfraMarkdownCodeSources.syntax_broken(formatted, md_path):
                return (list(blocks), False)
            blocks.append(formatted)
        return (list(blocks), True)

    def _clean_without_embedded_code(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
        started: float,
    ) -> p.Infra.GateExecution:
        """Report examined inputs that carry no embedded code as clean.

        Returns:
            A passing execution whose receipt records the examined absence.

        """
        return self._build_gate_execution(
            m.Infra.GateExecutionParams(
                project_dir=project_dir,
                verdict=True,
                issues=(),
                raw_output=f"{self.gate_id}: no embedded documentation code in the "
                "governed Markdown and first-party Python inputs",
                started=started,
            ),
            ctx,
        )

    @override
    def check(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> p.Infra.GateExecution:
        """Validate embedded sources read-only when documentation code exists.

        Returns:
            The resulting ``m.Infra.GateExecution``.

        """
        started = time.monotonic()
        ran, passed, issues, _ = self._run_extracted(project_dir, ctx, fix=False)
        if not ran:
            return self._clean_without_embedded_code(project_dir, ctx, started)
        return self._build_gate_execution(
            m.Infra.GateExecutionParams.model_validate({
                "project_dir": (project_dir),
                "verdict": (passed),
                "issues": (tuple(issues)),
                "raw_output": ("\n".join(issue.formatted for issue in issues)),
                "started": (started),
            }),
            ctx,
        )

    @override
    def fix(self, project_dir: Path, ctx: p.Infra.GateContext) -> p.Infra.GateExecution:
        """Run the single mutating pass: format blocks and splice clean docs back.

        Returns:
            The resulting ``m.Infra.GateExecution``.

        Raises:
            ValueError: If the context does not request a mutating operation.

        """
        if ctx.check_only or not ctx.apply_fixes:
            msg = "repair requires apply_fixes=True and check_only=False"
            raise ValueError(msg)
        started = time.monotonic()
        # The formatter subprocess and the round-trip checks are read-only
        # planning; only the splice publishes, in one verified batch.
        ran, passed, issues, tool_failed = self._run_extracted(
            project_dir, ctx, fix=True
        )
        if not ran:
            return self._clean_without_embedded_code(project_dir, ctx, started)
        return self._build_gate_execution(
            m.Infra.GateExecutionParams.model_validate({
                "project_dir": (project_dir),
                "verdict": (passed),
                "issues": (tuple(issues)),
                "raw_output": ("\n".join(issue.formatted for issue in issues)),
                "outcome": (c.Infra.ToolOutcome.ERROR if tool_failed else None),
                "started": (started),
            }),
            ctx=ctx,
        )


__all__: list[str] = ["FlextInfraGatesMarkdownCode"]
