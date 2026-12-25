"""Codemod enforcement quality gate.

Runs the same ``refactor mod --check`` route ``make mod`` rewrites from
(ADR-028 Decision 18): every source an unpublished Rope candidate would write
is a blocking finding, beside the import-law verdict of the project. The
warnings that route prints stay in the receipt without failing the gate.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import difflib
import time
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar, override

from flext_infra import c, m, p, u
from flext_infra.gates import FlextInfraGates


class FlextInfraGatesCodemod(FlextInfraGates):
    """Report pending Rope publications for the selected repository."""

    gate_id: ClassVar[str] = "codemod"
    gate_name: ClassVar[str] = "Codemod Enforcement"
    can_fix: ClassVar[bool] = False
    check_timeout: ClassVar[int] = c.Infra.TIMEOUT_LONG
    tool_name: ClassVar[str] = c.Infra.SARIF_TOOL_INFO["codemod"][0]
    tool_url: ClassVar[str] = c.Infra.SARIF_TOOL_INFO["codemod"][1]

    @override
    def check(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> p.Infra.GateExecution:
        """Run the codemod check over the whole repository.

        Returns:
            The resulting ``m.Infra.GateExecution``.

        """
        return self._execute_check_command(project_dir, ctx, (), time.monotonic())

    @override
    def check_files(
        self,
        files: Sequence[Path],
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> p.Infra.GateExecution:
        """Check the import law of the requested files only.

        Names and rewrites that span modules stay in the whole-repository
        ``check``.

        Returns:
            The resulting ``m.Infra.GateExecution``.

        Raises:
            FileNotFoundError: If a requested file does not exist.

        """
        started = time.monotonic()
        for path in files:
            if not path.is_file():
                raise FileNotFoundError(path)
        issues = tuple(
            m.Infra.Issue(
                file=path.relative_to(project_dir).as_posix(),
                line=line,
                column=1,
                code=c.Infra.CODEMOD_PENDING_PUBLICATION_CODE,
                message=message,
                severity=c.Infra.GateSeverity.ERROR.value,
            )
            for path in files
            for line, message in self._import_findings(project_dir, path)
        )
        return self._build_gate_execution(
            m.Infra.GateExecutionParams(
                project_dir=project_dir,
                verdict=not issues,
                issues=issues,
                raw_output="\n".join(issue.formatted for issue in issues),
                started=started,
            ),
            ctx,
        )

    @staticmethod
    def _import_findings(
        project_dir: Path,
        path: Path,
    ) -> tuple[tuple[int, str], ...]:
        """Compare one source with the form the import law gives it.

        Returns:
            The line and the canonical replacement of each changed block, or
            the typed failure of the normalization.

        """
        source = path.read_text(encoding=c.DEFAULT_ENCODING)
        normalized = u.Infra.normalize_import_source(
            project_root=project_dir,
            file_path=path,
            source=source,
        )
        if normalized.failure:
            return ((1, str(normalized.error)),)
        current = source.splitlines()
        canonical = normalized.value.splitlines()
        blocks = difflib.SequenceMatcher(
            None, current, canonical, autojunk=False
        ).get_opcodes()
        return tuple(
            (
                min(start + 1, max(len(current), 1)),
                "\n".join((
                    "import law requires:",
                    *(f"- {line}" for line in current[start:stop]),
                    *(f"+ {line}" for line in canonical[new_start:new_stop]),
                )),
            )
            for tag, start, stop, new_start, new_stop in blocks
            if tag != "equal"
        )

    @override
    def _build_check_command(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
        check_dirs: Sequence[str],
    ) -> Sequence[str]:
        """Build the public ``refactor mod --check`` invocation.

        Returns:
            The resulting ``Sequence[str]``.

        """
        del ctx, check_dirs
        return self._python_module_command(
            "flext_infra",
            "refactor",
            "mod",
            "--check",
            "--repository-root",
            str(project_dir),
        )

    @override
    def _parse_check_output(
        self,
        result: p.Cli.CommandOutput,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> tuple[bool, Sequence[p.Infra.Issue]]:
        """Report each pending publication and the import-law verdict.

        Returns:
            Whether the check passed, and its issues.

        Raises:
            RuntimeError: If the check failed without naming a pending source.

        """
        del ctx
        prefix = c.Infra.CODEMOD_PENDING_PUBLICATION_PREFIX
        pending = tuple(
            m.Infra.Issue(
                file=line.removeprefix(prefix).strip(),
                line=1,
                column=1,
                code=c.Infra.CODEMOD_PENDING_PUBLICATION_CODE,
                message="refactor mod would rewrite this source",
                severity=str(c.Infra.GateSeverity.ERROR.value),
            )
            for line in result.stdout.splitlines()
            if line.startswith(prefix)
        )
        if not (pending or u.Cli.process_succeeded(result.outcome)):
            raise RuntimeError(result.stderr or result.stdout)
        issues = (*pending, *u.Infra.codemod_import_law_issues(project_dir))
        return (not issues, issues)


__all__: list[str] = ["FlextInfraGatesCodemod"]
