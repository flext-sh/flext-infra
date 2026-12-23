"""Repair already written sources through their project's native gates.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, MutableMapping
from pathlib import Path

from flext_infra import c, m, p, r, u
from flext_infra.codegen import FlextInfraStagedPackage
from flext_infra.gates import FlextInfraGatesRuffFormat, FlextInfraGatesRuffLint


class FlextInfraTouchedSources:
    """Prepare touched sources in a staged copy before their guarded write."""

    @classmethod
    def normalize_touched_files(
        cls,
        paths: Iterable[Path],
        repository_root: Path,
    ) -> None:
        """Prepare touched sources with their complete destination repair policy.

        Raises:
            RuntimeError: If a Ruff subprocess rejects the touched files.

        """
        states = tuple(
            u.Cli.atomic_read_binary_file_state(path.resolve(), required=True).unwrap()
            for path in sorted(set(paths))
            if path.is_file()
        )
        if not states:
            return
        sources = {
            state.path: state.content.decode(c.DEFAULT_ENCODING)
            for state in states
            if state.content is not None
        }
        prepared = cls.normalize_sources(repository_root, sources).unwrap()
        originals = {state.path: state for state in states}
        for path, content in prepared.items():
            if content is None:
                msg = f"touched source preparation retired a file: {path}"
                raise RuntimeError(msg)
            if content != sources[path]:
                u.Cli.atomic_write_text_file_guarded(originals[path], content).unwrap()

    @classmethod
    def normalize_sources(
        cls,
        repository_root: Path,
        updates: Mapping[Path, str | None],
    ) -> p.Result[Mapping[Path, str | None]]:
        """Prepare composed sources through the destination's native repair gates.

        Returns:
            Prepared updates keyed by live destination, or the first failure.

        """
        return FlextInfraStagedPackage.plan_sources(repository_root, updates).flat_map(
            lambda plan: FlextInfraStagedPackage.prepare_sources(
                plan, cls._repair_staged_sources
            )
        )

    @classmethod
    def _repair_staged_sources(
        cls,
        root: Path,
        candidates: Mapping[Path, Path],
    ) -> p.Result[bool]:
        """Delegate every repair phase to the native gates, never copy recipes.

        Returns:
            Acceptance only when lint and format both confirm the prepared bytes.

        """
        grouped: MutableMapping[Path, list[Path]] = {}
        for path in candidates.values():
            project = u.Infra.project_root(path) or root.resolve()
            grouped.setdefault(project, []).append(path)
        for project, paths in grouped.items():
            context = m.Infra.GateContext(
                repository_root=root,
                reports_dir=root,
                apply_fixes=True,
                selected_files=tuple(paths),
            )
            lint = FlextInfraGatesRuffLint(root).fix(project, context)
            if lint.outcome is c.Infra.ToolOutcome.ERROR:
                return r[bool].fail(lint.raw_output or "configured lint repair failed")
            formatted = FlextInfraGatesRuffFormat(root).fix(project, context)
            if not formatted.result.passed:
                return r[bool].fail(
                    formatted.raw_output or "configured format repair failed"
                )
            checked = FlextInfraGatesRuffLint(root).check_files(paths, project, context)
            if not checked.result.passed:
                return r[bool].fail(
                    checked.raw_output or "prepared source is not lint clean"
                )
        return r[bool].ok(value=True)


__all__: list[str] = ["FlextInfraTouchedSources"]
