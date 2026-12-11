"""Census shortest-form cure phase of the codemod fixed-point loop.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from flext_infra import c, m, p, r, u
from flext_infra.refactor import FlextInfraRefactorCensus
from flext_infra.refactor._census import FlextInfraRefactorCensusCollectHelpers
from flext_infra.transformers._semantic import FlextInfraTransformersSemanticPublication


class FlextInfraCodemodLoopPhaseCensusInline:
    """Inline-cure callback: a one-call helper replaced by its own call.

    The phase rebuilds the census shortest-form rows from the shared Rope
    inventory on every iteration and cures only the rows the census itself
    proved fixable (a plain call at every site, each parameter evaluated once
    in declaration order). Rope owns the rewrite; the loop then refreshes,
    rescans and converges when no curable helper remains.
    """

    name: str = "census-inline"

    @staticmethod
    def _declaration_offset(source: str, line: int, name: str) -> int | None:
        """Resolve the character offset of one declaration name.

        Returns:
            The offset, or None when the line does not declare the name.

        """
        lines = source.splitlines(keepends=True)
        if line < 1 or line > len(lines):
            return None
        text = lines[line - 1]
        column = text.find(name)
        if column < 0:
            return None
        return sum(len(previous) for previous in lines[: line - 1]) + column

    @classmethod
    def _cure(
        cls,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        rows: tuple[
            tuple[p.Infra.AliasCensus, ...],
            tuple[p.Infra.DuplicateCensus, ...],
            tuple[p.Infra.ShortestFormCensus, ...],
        ],
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Inline every fixable helper of one classified source state.

        Returns:
            The cure file plans, or the first refusal.

        """
        _aliases, _duplicates, shortest = rows
        edits: list[p.Infra.SemanticMigrationEdit] = []
        for row in shortest:
            if not row.fixable or row.file_path is None:
                continue
            declaration = Path(row.file_path)
            source = sources.get(declaration)
            offset = (
                None
                if source is None
                else cls._declaration_offset(source, row.line, row.target)
            )
            if source is None or offset is None:
                return r[tuple[p.Infra.CodegenFilePlan, ...]].fail(
                    "helper declaration is not a captured source: "
                    f"{declaration}:{row.line}"
                )
            resource = rope_workspace.resource(declaration)
            if resource is None:
                return r[tuple[p.Infra.CodegenFilePlan, ...]].fail(
                    f"helper declaration is not a rope resource: {declaration}"
                )
            inlined = u.Infra.rope_inline_function(
                rope_workspace.rope_project, resource, offset
            )
            if inlined.failure:
                return r[tuple[p.Infra.CodegenFilePlan, ...]].from_failure(inlined)
            for changed, updated in inlined.value.items():
                original = sources.get(changed)
                if original is None or original == updated:
                    continue
                edits.append(
                    m.Infra.SemanticMigrationEdit(
                        file_path=changed,
                        original_source=original,
                        updated_source=updated,
                        changes=(f"inlined helper {row.target}",),
                    ),
                )
        if not edits:
            return r[tuple[p.Infra.CodegenFilePlan, ...]].ok(())
        return FlextInfraTransformersSemanticPublication.edit_file_plans(
            root, edits, owner=cls.name
        )

    @classmethod
    def plan(
        cls,
        root: Path,
        preflight: p.Infra.ModScanReport,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Inline every provably inlinable helper of the current source state.

        Returns:
            The cure file plans, or the first refusal.

        """
        del preflight
        objects = tuple(
            item
            for module in rope_workspace.modules()
            if FlextInfraRefactorCensusCollectHelpers.production_module(module)
            for item in rope_workspace.objects(
                module.file_path,
                include_local_scopes=False,
                include_references=True,
            )
        )
        classified = FlextInfraRefactorCensus.extermination_rows(
            sources=sources,
            objects=objects,
            duplicates=(),
            census_kinds=c.Infra.CENSUS_HELPER_SELECTORS,
            workspace=rope_workspace,
        )
        return cls._cure(root, rope_workspace, classified, sources=sources)

    @classmethod
    def apply(
        cls,
        root: Path,
        preflight: p.Infra.ModScanReport,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[bool]:
        """Publish the inline cure of the current source state.

        Returns:
            True when any source changed.

        """
        sources: dict[Path, str] = {}
        for module in rope_workspace.modules():
            path = Path(module.file_path)
            resource = rope_workspace.resource(path)
            if resource is not None:
                sources[path] = resource.read()
        return cls.plan(root, preflight, rope_workspace, sources=sources).flat_map(
            lambda plans: (
                u.Infra.publish_codegen_plans(root, plans).map(lambda _: True)
                if plans
                else r[bool].ok(value=False)
            )
        )


__all__: list[str] = ["FlextInfraCodemodLoopPhaseCensusInline"]
