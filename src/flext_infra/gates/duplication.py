"""Fail-closed jscpd duplicate-code detector (R2 consumer+family scope).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import socket
import time
from collections.abc import MutableSequence, Sequence
from pathlib import Path
from typing import ClassVar, override
from urllib.parse import urlsplit

from flext_infra import c, config, m, p, r, t, u
from flext_infra.codemod import FlextInfraCodemodSnapshotReconciler
from flext_infra.gates import (
    FlextInfraDuplicationEvidence,
    FlextInfraDuplicationReport,
    FlextInfraGates,
)


class FlextInfraGatesDuplication(FlextInfraDuplicationReport, FlextInfraGates):
    """Report every clone owned by one project from a fresh scan of that project.

    R2 extension: consumer+family scope via [tool.flext.project] config keys;
    thresholds in config SSOT. Structural ban forms only for mechanisms with
    a published canonical owner (derived from primitives set) — never per-site lists.
    """

    gate_id: ClassVar[str] = "duplication"
    gate_name: ClassVar[str] = "Code Duplication"
    can_fix: ClassVar[bool] = False
    scanner_binary: ClassVar[str] = c.Infra.JSCPD_BINARY
    check_timeout: ClassVar[int] = c.Infra.TIMEOUT_LONG
    semantic_probe_timeout_seconds: ClassVar[int] = 2
    "Bounded availability probe; never a data fetch."

    @override
    def check(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> p.Infra.GateExecution:
        """Run and validate jscpd, then expose every owned clone as an error.

        Returns:
            The resulting ``m.Infra.GateExecution``.

        """
        started = time.monotonic()
        overrides = self._read_project_config(project_dir)
        scan = self._scan_project(
            project_dir,
            ctx,
            fleet_enabled=overrides.success and overrides.value.fleet,
        )
        if (
            scan.outcome.timed_out
            or scan.outcome.forwarded_signal is not None
            or scan.outcome.raw_return_code < 0
        ):
            return self._parsed_gate_execution(project_dir, ctx, scan, started)
        report, issues, tool_failed = self._report_issues(scan, project_dir)
        skipped_roots = self._absent_comparison_note(project_dir)
        not_executed = self._semantic_not_executed_reason()
        overlay_note = self._overlay_note(project_dir)
        evidence = self._publish_raw_receipt(
            ctx,
            "\n".join(
                part
                for part in (
                    scan.stdout,
                    scan.stderr,
                    not_executed,
                    skipped_roots,
                    overlay_note,
                )
                if part
            ),
        )
        assessment: p.Infra.DuplicationAssessment | None = None
        if report is not None and overrides.success:
            assessment_failures, assessment = self._publish_assessment(
                (report, overrides.value),
                project_dir,
                evidence,
                (
                    f"return_code={scan.outcome.raw_return_code}; "
                    f"timed_out={scan.outcome.timed_out}; "
                    f"signal={scan.outcome.forwarded_signal}; "
                    f"{not_executed}; {skipped_roots}".rstrip("; ")
                ),
            )
            issues = (
                *(
                    self._blocking_issues(report, issues, assessment, project_dir)
                    if assessment is not None
                    else issues
                ),
                *assessment_failures,
            )
        outcome = (
            c.Infra.ToolOutcome.ERROR
            if tool_failed
            or any(issue.code == c.Infra.ToolOutcome.ERROR for issue in issues)
            else u.Infra.tool_outcome(
                scan.outcome,
                findings=len(issues),
                findings_exit_codes=(1,),
            )
        )
        return self._gate_execution_from(
            m.Infra.GateExecutionParams.model_validate({
                "project_dir": (project_dir),
                "verdict": (not issues),
                "outcome": (outcome),
                "issues": (tuple(issues)),
                "raw_output": (evidence.raw_output),
                "started": (started),
            }),
            evidence,
        ).model_copy(
            update={
                "process": m.Cli.ProcessOutcome.model_validate(
                    scan.outcome, from_attributes=True
                ),
            }
        )

    def _report_issues(
        self,
        scan: p.Cli.CommandOutput,
        project_dir: Path,
    ) -> tuple[p.Infra.JscpdReport | None, tuple[p.Infra.Issue, ...], bool]:
        """Parse the native report into owned clones plus any tool failure.

        A non-findings exit, or a findings exit whose report holds no clone,
        is a tool failure reported beside the parsed clones.

        Returns:
            The parsed report, its issues, and whether the tool itself failed.

        """
        report: p.Infra.JscpdReport | None = None
        try:
            if scan.stdout.strip():
                report = FlextInfraDuplicationEvidence.parse(scan.stdout)
            parsed = self._issues_from_report(project_dir, report)
        except ValueError as exc:
            parsed = r[tuple[p.Infra.Issue, ...]].fail(str(exc), exception=exc)
        issues: tuple[p.Infra.Issue, ...] = (
            parsed.value if parsed.success else (self._failure_issue(parsed.error),)
        )
        empty_failure = (
            scan.outcome.raw_return_code == 1
            and report is not None
            and report.statistics.total.clones == 0
        )
        tool_failed = scan.outcome.raw_return_code not in {0, 1} or empty_failure
        if tool_failed:
            issues = (*issues, self._tool_failure_issue(scan))
        return report, issues, tool_failed

    def _publish_assessment(
        self,
        assessed: tuple[p.Infra.JscpdReport, p.Infra.ProjectDuplicationOverrides],
        project_dir: Path,
        evidence: p.Infra.GateOutputReceipt,
        execution: str,
    ) -> tuple[tuple[p.Infra.Issue, ...], p.Infra.DuplicationAssessment | None]:
        """Publish the duplication assessment beside its receipt.

        Returns:
            The assessment's own failure issues and the published assessment
            (``None`` when the source analysis itself failed).

        """
        report, overrides = assessed
        try:
            assessment = FlextInfraDuplicationEvidence().assess(
                report,
                project_dir,
                overrides,
                raw_receipt=evidence.raw_output,
                execution=execution,
            )
        except (OSError, ValueError) as exc:
            failure = (self._failure_issue(f"duplication assessment: {exc}"),)
            return failure, None
        u.Cli.atomic_write_text_file(
            evidence.path.with_suffix(".assessment.json"),
            assessment.model_dump_json(indent=2),
            durability=c.Cli.WriteDurability.SCRATCH,
        ).unwrap()
        analysis_failures: tuple[p.Infra.Issue, ...] = ()
        if assessment.counts.get("analysis_error", 0):
            analysis_failures = (
                self._failure_issue(
                    "duplication assessment contains source analysis errors; "
                    "see assessment receipt",
                ),
            )
        return analysis_failures, assessment

    def _blocking_issues(
        self,
        report: p.Infra.JscpdReport,
        issues: tuple[p.Infra.Issue, ...],
        assessment: p.Infra.DuplicationAssessment,
        project_dir: Path,
    ) -> tuple[p.Infra.Issue, ...]:
        """Keep every raw clone issue the assessment holds behavioral.

        The assessment vocabulary already declares which spans carry no
        reviewable behavior: only removable syntax, or retained bodies below
        the selected floor. Those clones stay in the lossless assessment
        receipt with their disposition and never vanish from evidence; they
        stop failing the gate because there is no duplicated behavior to
        repair. Import overlap alone never reaches this filter: a clone
        whose retained bodies reach both floors stays ``unresolved`` and
        blocking.

        Returns:
            The resulting behavioral issues, aligned with the raw duplicates.

        """
        blocking = {
            candidate.canonical_index
            if candidate.canonical_index == candidate.index
            else candidate.index
            for candidate in assessment.candidates
            if candidate.disposition
            not in {"non_behavioral_only", "below_existing_behavior_floor"}
        }
        aligned: list[int] = []
        seen_pairs: set[str] = set()
        for index, duplicate in enumerate(report.duplicates):
            sides = (duplicate.first_file, duplicate.second_file)
            spans = tuple(self._typed_side_span_key(side) for side in sides)
            if spans[0] == spans[1]:
                continue
            if not any(
                Path(self._side_file_name(side)).is_relative_to(project_dir)
                for side in sides
            ):
                continue
            if any(
                self._is_generated_source(Path(self._side_file_name(side)))
                for side in sides
            ):
                continue
            pair = "|".join(sorted(spans))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            aligned.append(index)
        clone_count = len(aligned)
        blocking_issues = tuple(
            issues[position]
            for position, duplicate_index in enumerate(aligned)
            if duplicate_index in blocking
        )
        return (*blocking_issues, *issues[clone_count:])

    @staticmethod
    def _side_file_name(side: p.Infra.JscpdFile) -> str:
        """Return one typed clone side's on-disk file name.

        Returns:
            The name without jscpd's markdown-embedded ``:language`` suffix.

        """
        raw = side.name
        file_name, separator, _language = raw.rpartition(":")
        return file_name if separator and file_name and "." in file_name else raw

    @classmethod
    def _typed_side_span_key(cls, side: p.Infra.JscpdFile) -> str:
        """Return one typed clone side's raw-issue span identity.

        Returns:
            The resulting ``<file>:<start>:<end>`` key.

        """
        return (
            f"{cls._side_file_name(side)}:"
            f"{side.start_location.line}:{side.end_location.line}"
        )

    def _scan_project(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
        *,
        fleet_enabled: bool = False,
    ) -> p.Cli.CommandOutput:
        """Create one fresh report; tool, scope, and report failures escape.

        Returns:
            The resulting ``p.Cli.CommandOutput``.

        Raises:
            ValueError: If jscpd report target is not a physical file.

        """
        binary = self.resolve_binary()
        if binary is None:
            return m.Cli.CommandOutput(
                stdout="",
                stderr=(
                    f"{c.Infra.JSCPD_BINARY} not found on PATH; `make setup` "
                    "provisions it from codegen.toolchain.tools entry 'jscpd'"
                ),
                # jscpd itself exits 1 when it finds clones, so an absent binary
                # must not borrow that code or the gate would read it as a scan.
                outcome=m.Cli.ProcessOutcome(
                    raw_return_code=c.Infra.PROCESS_COMMAND_NOT_FOUND_EXIT_CODE,
                    timed_out=False,
                    forwarded_signal=None,
                ),
            )
        scope = (
            self._render_fleet_scope_dirs(project_dir)
            if fleet_enabled
            else self._render_scope_dirs(project_dir)
        )
        if scope.failure:
            return m.Cli.CommandOutput(
                stdout="",
                stderr=scope.error or "project scope resolution failed",
                outcome=m.Cli.ProcessOutcome(
                    raw_return_code=1,
                    timed_out=False,
                    forwarded_signal=None,
                ),
            )
        if not scope.value:
            return m.Cli.CommandOutput(
                stdout="",
                stderr="jscpd scope resolved no source or test directories",
                outcome=m.Cli.ProcessOutcome(
                    raw_return_code=1,
                    timed_out=False,
                    forwarded_signal=None,
                ),
            )
        rendered_config = self._render_config(project_dir)
        if rendered_config.failure:
            return m.Cli.CommandOutput(
                stdout="",
                stderr=rendered_config.error or "project duplication config invalid",
                outcome=m.Cli.ProcessOutcome(
                    raw_return_code=1,
                    timed_out=False,
                    forwarded_signal=None,
                ),
            )
        config_path = rendered_config.value
        report_dir = self._repository_root / c.Infra.JSCPD_REPORT_DIRNAME
        report_path = report_dir / c.Infra.JSCPD_REPORT_FILENAME
        if report_path.is_symlink() or (
            report_path.exists() and not report_path.is_file()
        ):
            msg = f"jscpd report target is not a physical file: {report_path}"
            raise ValueError(msg)
        if report_path.is_file():
            report_path.unlink()
        cmd = (
            binary,
            "--config",
            str(config_path),
            # The CLI reporters flag overrides the generated config, so the
            # typed SSOT constant must drive it here too; leaving "json"
            # hardcoded would silently drop the SARIF artifact.
            "--reporters",
            ",".join(c.Infra.JSCPD_REPORTERS),
            # The include set is the declared language formats; jscpd's
            # default scans every language it knows (Dockerfiles included).
            "--format",
            ",".join(c.Infra.JSCPD_FORMAT_EXTENSIONS),
            "--output",
            str(report_dir),
            *scope.value,
        )
        result = self._run(
            cmd,
            self._repository_root,
            ctx,
        )
        return self._load_report(report_dir, result)

    def _render_scope_dirs(self, project_dir: Path) -> p.Result[Sequence[str]]:
        """The invoking project's canonical scope plus its declared extra trees.

        Every repository evaluates only itself, locally exactly as in CI: the
        scan covers this project's check directories, the governed manifest's
        ``repository.duplication_trees`` (e.g. Helm charts) and the
        ``[tool.flext.project]`` scope keys that exist on disk. Other projects
        are libraries, never scanned from here.

        Each resolved directory appears exactly once. The check directories
        (``source_scan.roots``) and the declared scope keys overlap, so the
        union must be de-duplicated: handing jscpd the same directory twice
        makes it clone every file against itself, which is the double-scan
        artifact (a false 50%-duplication report), never real duplication.

        Returns:
            The resulting ``p.Result[Sequence[str]]``.

        """
        project_config = self._read_project_config(project_dir)
        if project_config.failure:
            return r[Sequence[str]].from_failure(project_config)
        scope_dirnames = project_config.value.scope
        declared_trees = self._declared_duplication_trees()
        if declared_trees.failure:
            return r[Sequence[str]].from_failure(declared_trees)
        candidates: MutableSequence[str] = []
        seen: set[str] = set()
        for candidate in (
            *self._existing_check_dirs(project_dir),
            *(tree for tree in declared_trees.value if (project_dir / tree).is_dir()),
            *(
                dirname
                for dirname in scope_dirnames
                if (project_dir / dirname).is_dir()
            ),
        ):
            if candidate in seen:
                continue
            seen.add(candidate)
            candidates.append(candidate)
        # External comparison roots join the same single scan so a clone
        # shared with a declared external checkout is a finding of this
        # project, never a per-project blind spot. Resolution is absolute;
        # a resolved alias of an internal entry would duplicate every file
        # against itself (the double-scan artifact), so membership is judged
        # on resolved identity, never on the raw strings.
        present, _absent = self._comparison_roots(project_config.value)
        internal: set[str] = {
            str(Path(candidate).resolve()) for candidate in candidates
        }
        for root_path in present:
            resolved = str(root_path.resolve())
            if resolved in internal:
                continue
            internal.add(resolved)
            candidates.append(resolved)
        return r[Sequence[str]].ok(
            tuple(str(project_dir / candidate) for candidate in candidates),
        )

    def _render_fleet_scope_dirs(self, project_dir: Path) -> p.Result[Sequence[str]]:
        """Union this project's scope with every declared member's scope.

        The cross-project view scans every member this workspace declares (the
        canonical member enumerator, derived from the workspace composition —
        never a hand-listed set) in ONE jscpd run, so a clone shared between two
        projects is reported instead of hidden behind per-project scoping.
        Ownership stays path containment under the invoking project, which is
        the governed workspace root.

        Returns:
            The resulting ``p.Result[Sequence[str]]``.

        """
        base = self._render_scope_dirs(project_dir)
        if base.failure:
            return r[Sequence[str]].from_failure(base)
        candidates: MutableSequence[str] = list(base.value)
        seen: set[str] = set(candidates)
        for member in u.Infra.discover_project_roots(project_dir):
            if member == project_dir:
                continue
            member_scope = self._render_scope_dirs(member)
            if member_scope.failure:
                return r[Sequence[str]].from_failure(member_scope)
            for candidate in member_scope.value:
                if candidate in seen:
                    continue
                seen.add(candidate)
                candidates.append(candidate)
        return r[Sequence[str]].ok(tuple(candidates))

    @staticmethod
    def _read_project_config(
        project_dir: Path,
    ) -> p.Result[p.Infra.ProjectDuplicationOverrides]:
        """Read ``[tool.flext.project.duplication]`` from pyproject.toml.

        Why: a malformed manifest is a declared error, never an empty config —
        silently returning the default model for a broken manifest would
        disable the operator's overrides without a trace (silent-failure law).
        An absent manifest or absent ``duplication`` table is not malformed;
        it legitimately yields the default overrides.

        Returns:
            The resulting ``p.Result[p.Infra.ProjectDuplicationOverrides]``.

        """
        pyproject_path = project_dir / c.PYPROJECT_FILENAME
        if not pyproject_path.is_file():
            return r[p.Infra.ProjectDuplicationOverrides].ok(
                m.Infra.ProjectDuplicationOverrides(),
            )
        loaded = u.Cli.config_load(pyproject_path, expand_env=False)
        if loaded.failure:
            return r[p.Infra.ProjectDuplicationOverrides].fail(
                f"invalid project manifest ({pyproject_path}): {loaded.error}",
            )
        tool = u.Cli.json_as_mapping(loaded.value.data).get("tool", {})
        flext = u.Cli.json_as_mapping(tool).get("flext", {})
        project = u.Cli.json_as_mapping(flext).get("project", {})
        duplication = u.Cli.json_as_mapping(project).get("duplication", {})
        validated: p.Result[p.Infra.ProjectDuplicationOverrides] = u.validate_value(
            m.Infra.ProjectDuplicationOverrides,
            u.Cli.json_as_mapping(duplication),
        )
        if validated.failure:
            return r[p.Infra.ProjectDuplicationOverrides].fail_op(
                f"[tool.flext.project.duplication] validation ({pyproject_path})",
                validated.error,
            )
        return r[p.Infra.ProjectDuplicationOverrides].ok(validated.value)

    @classmethod
    def _project_overlay(
        cls,
        project_dir: Path,
    ) -> p.Result[p.Infra.JscpdProjectOverlay]:
        """Read ``Infra.tooling.tools.jscpd`` from the project tooling overlay.

        The overlay has the same nesting as the packaged ``tooling.yaml``.
        An absent file, or a nesting level the overlay does not declare, is a
        typed absence (an empty overlay); a declared level that violates the
        schema fails loud instead of being silently ignored.

        Returns:
            The resulting ``p.Result[p.Infra.JscpdProjectOverlay]``.

        """
        tooling = project_dir / "config" / "tooling.yaml"
        if not tooling.is_file():
            return r[p.Infra.JscpdProjectOverlay].ok(m.Infra.JscpdProjectOverlay())
        loaded = u.Cli.yaml_safe_load(tooling)
        if loaded.failure:
            return r[p.Infra.JscpdProjectOverlay].fail(
                f"invalid project tooling overlay ({tooling}): {loaded.error}",
            )
        current: t.JsonValue = dict(loaded.value)
        for key in ("Infra", "tooling", "tools", "jscpd"):
            if not isinstance(current, dict):
                return r[p.Infra.JscpdProjectOverlay].fail(
                    f"project tooling.yaml level above {key!r} is not a mapping "
                    f"({tooling})",
                )
            if key not in current:
                return r[p.Infra.JscpdProjectOverlay].ok(m.Infra.JscpdProjectOverlay())
            current = current[key]
        validated = u.validate_value(
            m.Infra.JscpdProjectOverlay,
            u.Cli.json_as_mapping(current),
        )
        if validated.failure:
            return r[p.Infra.JscpdProjectOverlay].fail_op(
                f"project tooling.yaml jscpd overlay validation ({tooling})",
                validated.error,
            )
        return r[p.Infra.JscpdProjectOverlay].ok(validated.value)

    def _overlay_note(self, project_dir: Path) -> str:
        """Record merged project overlay exclusions beside the receipt.

        What the gate skipped must stay visible: the note names the merged
        count. An invalid overlay already fails the render, so it is never
        silently swallowed here.

        Returns:
            The note, or an empty string when the overlay declares nothing.

        """
        overlay = self._project_overlay(project_dir)
        if overlay.failure or not overlay.value.ignore:
            return ""
        return f"jscpd project overlay merged: {len(overlay.value.ignore)} globs"

    def _declared_duplication_trees(self) -> p.Result[Sequence[str]]:
        """Read duplication scope from the target's selected repository delta.

        Returns:
            The resulting ``p.Result[Sequence[str]]``.

        """
        loaded = u.Infra.load_codegen_inputs(self._repository_root)
        if loaded.failure:
            return r[Sequence[str]].from_failure(loaded)
        repository = loaded.value.spec.repository
        return r[Sequence[str]].ok(repository.duplication_trees)

    def _render_config(self, project_dir: Path) -> p.Result[Path]:
        """Materialize the jscpd config from this gate's typed SSOT.

        R2: Reads thresholds from [tool.flext.project] config SSOT and the
        operator-authorized scan exclusions from the project tooling overlay
        (``config/tooling.yaml``). A generated-at-scan-time projection, never
        a second hand-edited source; regenerating with unchanged constants
        produces byte-identical content (idempotent).

        Returns:
            The resulting ``p.Result[Path]``.

        """
        project_config = self._read_project_config(project_dir)
        if project_config.failure:
            return r[Path].from_failure(project_config)
        overrides = project_config.value
        overlay = self._project_overlay(project_dir)
        if overlay.failure:
            return r[Path].from_failure(overlay)
        passes = config.Infra.tooling.tools.jscpd
        # The embedding pass runs wherever its declared host answers; in CI
        # it is typed NOT EXECUTED, and a locally unreachable host is typed
        # the same way. It is never silently dropped and never faked.
        semantic = passes.semantic
        if self.semantic_not_executed() or self.semantic_host_unreachable() is not None:
            semantic = None
        jscpd_config = m.Infra.JscpdConfig(
            absolute=True,
            formatsExts={
                name: tuple(extensions)
                for name, extensions in c.Infra.JSCPD_FORMAT_EXTENSIONS.items()
            },
            ignore=(*self._derived_ignore_patterns(), *overlay.value.ignore),
            ignorePattern=passes.ignore_patterns,
            minLines=overrides.min_lines,
            minTokens=overrides.min_tokens,
            mode=overrides.mode,
            noColors=True,
            noTips=True,
            reporters=c.Infra.JSCPD_REPORTERS,
            threshold=overrides.threshold_percent,
            similarity=passes.similarity,
            semantic=semantic,
        )
        config_path = (
            self._repository_root
            / c.Infra.JSCPD_REPORT_DIRNAME
            / c.Infra.JSCPD_CONFIG_FILENAME
        )
        u.Cli.ensure_dir(config_path.parent).unwrap()
        rendered = jscpd_config.model_dump_json(by_alias=True, exclude_none=True)
        # Rendered per run and never recovered after a crash.
        u.Cli.atomic_write_text_file(
            config_path, rendered, durability=c.Cli.WriteDurability.SCRATCH
        ).unwrap()
        return r[Path].ok(config_path)

    @staticmethod
    def semantic_not_executed() -> bool:
        """Whether the embedding pass is NOT EXECUTED in this context.

        The CI context has no embeddings host, so the pass is typed NOT
        EXECUTED there with its reason in the gate output; it is never a
        green result and never replaced by another classifier.

        Returns:
            Whether the invocation runs in the declared CI context.

        """
        ci = config.Infra.codegen.make.ci
        return (u.Infra.env_lookup(ci.variable) or "").strip() == ci.value

    @classmethod
    def semantic_host_unreachable(cls) -> str | None:
        """Probe the declared embeddings host transport once; never a fetch.

        An accepted TCP connection proves the configured host answers; only
        a bounded transport failure names it unreachable. The result decides
        whether ``--semantic`` runs locally, never a silent pass: an
        unreachable host is recorded NOT EXECUTED beside the receipt.

        Returns:
            The transport failure reason, or None when the host answered.

        """
        semantic = config.Infra.tooling.tools.jscpd.semantic
        parsed = urlsplit(semantic.url)
        if not parsed.hostname:
            return f"invalid embeddings host URL: {semantic.url}"
        try:
            with socket.create_connection(
                (parsed.hostname, parsed.port or 80),
                timeout=cls.semantic_probe_timeout_seconds,
            ):
                return None
        except OSError as exc:
            return f"{type(exc).__name__}: {exc}"

    def _semantic_not_executed_reason(self) -> str:
        """Name the declared reason the semantic pass will not run.

        Returns:
            The typed NOT EXECUTED note, or an empty string when it runs.

        """
        if self.semantic_not_executed():
            return (
                "jscpd semantic pass NOT EXECUTED: the CI context has no "
                "embeddings host"
            )
        unreachable = self.semantic_host_unreachable()
        if unreachable is not None:
            return (
                "jscpd semantic pass NOT EXECUTED: the embeddings host is "
                f"unreachable ({unreachable})"
            )
        return ""

    @staticmethod
    def _comparison_roots(
        overrides: p.Infra.ProjectDuplicationOverrides,
    ) -> tuple[Sequence[Path], Sequence[str]]:
        """Resolve declared external comparison roots against the filesystem.

        Returns:
            The present directories and the declared-but-absent entries.

        """
        present: list[Path] = []
        absent: list[str] = []
        for entry in overrides.comparison_roots:
            path = Path(entry)
            if path.is_dir():
                present.append(path)
            else:
                absent.append(entry)
        return tuple(present), tuple(absent)

    def _absent_comparison_note(self, project_dir: Path) -> str:
        """Record declared-but-absent comparison roots in the gate output.

        A missing root degrades the scan, exactly like a standalone fleet
        checkout; degradation is recorded, never silent, so a path typo in
        the declaring manifest stays visible beside the receipt.

        Returns:
            The degradation note, or an empty string when all roots exist.

        """
        project_config = self._read_project_config(project_dir)
        if project_config.failure:
            return ""
        _present, absent = self._comparison_roots(project_config.value)
        if not absent:
            return ""
        return "jscpd comparison roots skipped (absent): " + ", ".join(absent)

    def _derived_ignore_patterns(self) -> Sequence[str]:
        """Derive the complete jscpd ignore list from declared owners.

        Every pattern names a declared semantic fact, never a hand-maintained
        exception: the ast-grep corpus topology read from the declared
        sgconfig fixtures (provider resource and the repository-local delta
        when declared), the declared ast-grep snapshot directory,
        and resolver-owned lockfile emission. Case directories, part
        directories and helper filenames do not establish ownership exemptions.
        Owned generated sources remain subject to clone analysis.

        Returns:
            The resulting ``Sequence[str]``.

        """
        globs: list[str] = []
        corpus_root_rel = c.Infra.CODEMOD_CONFIG_RELPATH.parent.as_posix()
        # The same relative corpus path names the governed checkout's
        # catalog and the copy the distribution ships as <pkg>/config, so
        # the packaged provider root resolves beside its packaged config
        # directory.
        provider_root = config.ssot_config_dir().parent / corpus_root_rel
        if (provider_root / c.Infra.CODEMOD_CONFIG_FILENAME).is_file():
            globs.extend(
                self._sgconfig_fixture_globs(corpus_root_rel, provider_root),
            )
        local_root = self._repository_root / corpus_root_rel
        if (local_root / c.Infra.CODEMOD_CONFIG_FILENAME).is_file():
            globs.extend(self._sgconfig_fixture_globs(corpus_root_rel, local_root))
        globs.append(f"**/{c.Infra.CODEMOD_SNAPSHOT_DIRNAME}/**")
        globs.extend(f"**/{name}" for name in config.Infra.codegen.resolver_owned_files)
        return tuple(dict.fromkeys(globs))

    @staticmethod
    def _sgconfig_fixture_globs(
        corpus_root_rel: str,
        config_root: Path,
    ) -> Sequence[str]:
        """Derive corpus globs from one declared sgconfig's fixture topology.

        Returns:
            The resulting ``Sequence[str]``.

        """
        fixtures = FlextInfraCodemodSnapshotReconciler.fixture_directories(config_root)
        return tuple(
            f"**/{corpus_root_rel}/{directory.name}/**"
            for directory in sorted({*fixtures.rule_dirs, *fixtures.test_dirs})
        )

    @staticmethod
    def _load_report(
        report_dir: Path,
        result: p.Cli.CommandOutput,
    ) -> p.Cli.CommandOutput:
        """Load the JSON report jscpd writes to disk; stdout carries console noise only.

        Returns:
            The resulting ``p.Cli.CommandOutput``.

        """
        if (
            result.outcome.timed_out
            or result.outcome.forwarded_signal is not None
            or result.outcome.raw_return_code < 0
        ):
            return result
        report_path = report_dir / c.Infra.JSCPD_REPORT_FILENAME
        if not report_path.is_file():
            return result
        return m.Cli.CommandOutput(
            stdout=report_path.read_text(encoding="utf-8"),
            stderr=result.stderr,
            outcome=m.Cli.ProcessOutcome(
                raw_return_code=result.outcome.raw_return_code,
                timed_out=result.outcome.timed_out,
                forwarded_signal=result.outcome.forwarded_signal,
            ),
        )


__all__: list[str] = ["FlextInfraGatesDuplication"]
