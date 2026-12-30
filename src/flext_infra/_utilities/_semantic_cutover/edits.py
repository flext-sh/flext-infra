"""Shared edit plumbing for every semantic ``make mod`` cutover planner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from flext_infra import c, e, m, p, r, t

if TYPE_CHECKING:
    from collections.abc import Callable


class FlextInfraUtilitiesSemanticCutoverEdits:
    """Turn per-module rewrites into edits while keeping every module failure."""

    @staticmethod
    def _editable_sources(
        sources: Mapping[Path, str],
    ) -> tuple[tuple[Path, str], ...]:
        """Return resolved hand-written sources in stable path order.

        Returns:
            Resolved hand-written sources in stable path order.

        """
        return tuple(
            sorted(
                (path.resolve(), source)
                for path, source in sources.items()
                if not source.startswith(c.Infra.AUTOGEN_MARKER)
            ),
        )

    @staticmethod
    def _semantic_edits(
        items: Iterable[tuple[Path, str]],
        rewrite: Callable[[Path, str], t.Infra.TransformResult],
        *,
        retired: Collection[Path] = (),
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan one edit per module and refuse every module that has none.

        A module that refuses its own rewrite never hides the refusal of
        another one (ADR-028 Decision 21 item 5). Any other failure escapes at
        once.

        Returns:
            One edit per changed module.

        Raises:
            e.ValidationError: The refusal of the only module that has one, else
                one failure whose context maps each module to its cause.

        """
        edits: list[p.Infra.SemanticMigrationEdit] = []
        refused: dict[str, e.ValidationError] = {}
        for path, source in items:
            try:
                updated, changes = rewrite(path, source)
            except e.ValidationError as refusal:
                module = refusal.metadata.attributes.get(c.Infra.MOD_FAILURE_MODULE_KEY)
                if not isinstance(module, str):
                    raise
                refused[module] = refusal
                continue
            if updated != source or path in retired:
                edits.append(
                    m.Infra.SemanticMigrationEdit(
                        file_path=path,
                        original_source=source,
                        updated_source=updated,
                        retire_file=path in retired,
                        changes=tuple(changes),
                    ),
                )
        if refused:
            first, *others = refused.values()
            if not others:
                raise first
            causes: dict[str, t.JsonValue] = {
                module: str(refusal) for module, refusal in refused.items()
            }
            raise e.ValidationError(
                "; ".join(refusal.message for refusal in refused.values()),
                context={c.Infra.MOD_FAILURE_CAUSES_KEY: causes},
            )
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(tuple(edits))

    @classmethod
    def _semantic_checked_edits(
        cls,
        items: Sequence[tuple[Path, str]],
        rewrite: Callable[[Path, str], p.Result[t.Infra.TransformResult]],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Admit typed rewrites before constructing the complete coherent edits.

        Returns:
            Complete edits or the unchanged first failed Result.

        """

        def planned(
            values: Sequence[t.Infra.TransformResult],
        ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
            ordered = iter(values)
            return cls._semantic_edits(items, lambda _path, _source: next(ordered))

        return r.traverse(items, lambda item: rewrite(*item)).flat_map(planned)


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverEdits"]
