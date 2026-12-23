"""Repair the sources one refactor touched through their destination's gates.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, MutableMapping
from functools import partial
from pathlib import Path

from flext_infra import c, m, p, r, u
from flext_infra.codegen import FlextInfraStagedPackage
from flext_infra.gates import FlextInfraGatesRuffFormat, FlextInfraGatesRuffLint


class FlextInfraTouchedSources:
    """Prepare touched sources with their complete destination repair policy."""

    @classmethod
    def normalize(cls, paths: Iterable[Path], repository_root: Path) -> p.Result[bool]:
        """Repair every existing touched source and publish only what changed.

        Returns:
            Whether any source changed, or the first read, repair or write failure.

        """
        originals: dict[Path, p.Cli.AtomicFileState] = {}
        sources: dict[Path, str | None] = {}
        for path in sorted({path.resolve() for path in paths if path.is_file()}):
            state = u.Cli.atomic_read_binary_file_state(path, required=True)
            if state.failure:
                return r[bool].from_failure(state)
            if state.value.content is not None:
                originals[path] = state.value
                sources[path] = state.value.content.decode(c.DEFAULT_ENCODING)
        if not sources:
            return r[bool].ok(value=False)
        prepared = FlextInfraStagedPackage.plan_sources(
            repository_root, sources
        ).flat_map(
            partial(FlextInfraStagedPackage.prepare_sources, preparer=cls._repair)
        )
        if prepared.failure:
            return r[bool].from_failure(prepared)
        changed = {
            path: content
            for path, content in prepared.value.items()
            if content != sources[path]
        }
        for path, content in changed.items():
            if content is None:
                return r[bool].fail(
                    f"touched source preparation retired a file: {path}"
                )
            written = u.Cli.atomic_write_text_file_guarded(originals[path], content)
            if written.failure:
                return r[bool].from_failure(written)
        return r[bool].ok(value=bool(changed))

    @staticmethod
    def _repair(root: Path, candidates: Mapping[Path, Path]) -> p.Result[bool]:
        """Delegate every repair phase to the native gates, never copy recipes.

        Returns:
            Acceptance only when lint and format both confirm the prepared bytes.

        """
        grouped: MutableMapping[Path, list[Path]] = {}
        for path in candidates.values():
            grouped.setdefault(u.Infra.project_root(path) or root, []).append(path)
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
