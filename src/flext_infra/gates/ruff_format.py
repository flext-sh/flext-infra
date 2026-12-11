"""Ruff format gate implementation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableSequence, Sequence
from typing import TYPE_CHECKING, ClassVar, override

from flext_infra import c, config, m, r, t, u
from flext_infra.gates import FlextInfraGatesRuffGate

if TYPE_CHECKING:
    from pathlib import Path

    from flext_infra import p


class FlextInfraGatesRuffFormat(FlextInfraGatesRuffGate):
    """Gate for Ruff formatter checks and fixes."""

    gate_id: ClassVar[str] = c.Infra.FORMAT
    gate_name: ClassVar[str] = "Ruff Format"
    can_fix: ClassVar[bool] = True
    union_capable: ClassVar[bool] = True

    @override
    def _build_check_command(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
        check_dirs: Sequence[str],
    ) -> Sequence[str]:
        """Build the format verdict command from the config-owned flags.

        Returns:
            The resulting ``Sequence[str]``.

        """
        _ = project_dir, ctx
        return self._python_module_command(
            c.Infra.RUFF,
            c.Infra.FORMAT,
            *config.Infra.codegen.make.ruff.format_check,
            *check_dirs,
        )

    @override
    def _get_check_dirs(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> Sequence[str]:
        """Format every project-owned Python root, or the project itself.

        Returns:
            The owned Python roots, falling back to the project directory.

        """
        del ctx
        return self._existing_check_dirs(project_dir) or ["."]

    @override
    def _parse_check_output(
        self,
        result: p.Cli.CommandOutput,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> tuple[bool, Sequence[p.Infra.Issue]]:
        """Report each file Ruff would reformat once, from its check listing.

        Returns:
            The run's verdict and one finding per file left unformatted.

        """
        del ctx
        issues: MutableSequence[p.Infra.Issue] = []
        if not u.Cli.process_succeeded(result.outcome) and result.stdout.strip():
            seen: t.Infra.StrSet = set()
            for line in result.stdout.strip().splitlines():
                raw = line.strip()
                if not raw:
                    continue
                match = c.Infra.RUFF_FORMAT_FILE_RE.match(raw)
                resolved = match.group(1).strip() if match else raw
                if not resolved or resolved in seen:
                    continue
                if match or (
                    resolved.endswith(c.Infra.EXT_PYTHON) and " " not in resolved
                ):
                    seen.add(resolved)
                    issues.append(
                        m.Infra.Issue(
                            file=resolved,
                            line=0,
                            column=0,
                            code=c.Infra.FORMAT,
                            message="Would be reformatted",
                        ),
                    )
        stderr = "\n".join(
            line
            for line in result.stderr.splitlines()
            if "No Python files found" not in line
        ).strip()
        if stderr:
            issues.append(self._native_error_issue(project_dir, stderr))
        return u.Cli.process_succeeded(result.outcome) and not issues, issues

    @staticmethod
    @override
    def _findings_exit_codes() -> tuple[int, ...]:
        """Exit statuses with which Ruff format reports unformatted files.

        Returns:
            The findings statuses declared for Ruff in the tooling config.

        """
        return config.Infra.tooling.tools.ruff.findings_exit_codes

    @override
    def _build_fix_command(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
        targets: Sequence[str],
    ) -> Sequence[str]:
        """Build fix command.

        Returns:
            The resulting ``Sequence[str]``.

        """
        _ = project_dir, ctx
        return self._python_module_command(
            c.Infra.RUFF,
            c.Infra.FORMAT,
            *config.Infra.codegen.make.ruff.format_apply,
            *targets,
        )

    @classmethod
    def format_files(
        cls,
        repository_root: Path,
        paths: Sequence[Path],
    ) -> p.Result[bool]:
        """Format an explicit path list with the config-owned apply flags.

        One batched invocation over exactly the rewritten files: a rewrite
        publisher (``make mod``) needs its output formatter-clean at write
        time, because the mod circuit enforces canonical formatting on the
        first pass after applying instead of deferring to a project-wide
        ``make check`` sweep.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        if not paths:
            return r[bool].ok(value=True)
        command = cls._python_module_command(
            c.Infra.RUFF,
            c.Infra.FORMAT,
            *config.Infra.codegen.make.ruff.format_apply,
            *(str(path) for path in paths),
        )
        run = u.Cli.run(
            command, m.Cli.RunRequest(cwd=repository_root, check=False)
        )
        if run.failure:
            return r[bool].from_failure(run)
        if not u.Cli.process_succeeded(run.value.outcome) or run.value.stderr.strip():
            return r[bool].fail(cls._raw_output(run.value))
        return r[bool].ok(value=True)


__all__: list[str] = ["FlextInfraGatesRuffFormat"]
