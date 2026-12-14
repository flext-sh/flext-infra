"""Normalized artifact inventory and destination planning for generated docs.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import p, t
from flext_infra._utilities import _docs
from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGenerateSources

if TYPE_CHECKING:
    from collections.abc import Sequence


class FlextInfraUtilitiesDocsGeneratePlan(
    FlextInfraUtilitiesDocsGenerateSources,
):
    """Normalize rendered artifacts and bind them to exact destination states."""

    @staticmethod
    def docs_normalize_artifacts(
        artifacts: Sequence[t.Infra.DocsRenderedArtifactTuple],
    ) -> p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Validate one unique lexical owner and target without dereferencing.

        Returns:
            The resulting
                ``p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]``.

        """
        normalized: list[t.Infra.DocsRenderedArtifactTuple] = []
        targets: set[Path] = set()
        for project, target, content in artifacts:
            if (
                not project.is_absolute()
                or not target.is_absolute()
                or ".." in project.parts
                or ".." in target.parts
            ):
                return flext_infra.r[
                    tuple[t.Infra.DocsRenderedArtifactTuple, ...]
                ].fail(
                    f"docs publication paths must be absolute and lexical: {target}",
                )
            if not target.is_relative_to(project):
                return flext_infra.r[
                    tuple[t.Infra.DocsRenderedArtifactTuple, ...]
                ].fail(
                    f"docs publication target escapes project {project}: {target}",
                )
            if target in targets:
                return flext_infra.r[
                    tuple[t.Infra.DocsRenderedArtifactTuple, ...]
                ].fail(
                    f"duplicate docs publication target: {target}",
                )
            targets.add(target)
            normalized.append((project, target, content))
        return flext_infra.r[tuple[t.Infra.DocsRenderedArtifactTuple, ...]].ok(
            tuple(normalized),
        )

    @staticmethod
    def docs_file_plans(
        bundle: p.Infra.DocsGenerationBundle,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Snapshot targets from the canonical rendered artifact inventory.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.CodegenFilePlan, ...]]``.

        """
        plans: list[p.Infra.CodegenFilePlan] = []
        for scoped in bundle.scopes:
            presentation_inputs = tuple(
                state
                for declaration in scoped.scope.declared_files
                for state in (declaration.before, *declaration.inputs)
            )
            for artifact in scoped.artifacts:
                planned = _docs.FlextInfraUtilitiesDocsContract.docs_file_plan(
                    scoped.scope.path,
                    scoped.scope.path / artifact.relative_path,
                    artifact.desired_content,
                    desired_mode=artifact.desired_mode,
                    inputs=presentation_inputs,
                )
                if planned.failure:
                    return flext_infra.r[
                        tuple[p.Infra.CodegenFilePlan, ...]
                    ].from_failure(planned)
                plans.append(planned.value)
        return flext_infra.r[tuple[p.Infra.CodegenFilePlan, ...]].ok((
            *plans,
            *bundle.metadata_files,
        ))

    @staticmethod
    def _prune_generated_tree_artifacts(
        project: Path,
        root: Path,
        rendered: Sequence[tuple[Path, str]],
    ) -> p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Describe stale files owned by one generated tree as absent artifacts.

        Returns:
            The resulting
                ``p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]``.

        """
        planned = u.Cli.atomic_plan_directory_chain(root)
        if planned.failure:
            return flext_infra.r[
                tuple[t.Infra.DocsRenderedArtifactTuple, ...]
            ].from_failure(
                planned,
            )
        if planned.value.directories:
            return flext_infra.r[tuple[t.Infra.DocsRenderedArtifactTuple, ...]].ok(())
        inventory = u.Cli.atomic_inventory_physical_tree(root)
        if inventory.failure:
            return flext_infra.r[
                tuple[t.Infra.DocsRenderedArtifactTuple, ...]
            ].from_failure(
                inventory,
            )
        expected_paths = {
            path for path, _content in rendered if path.is_relative_to(root)
        }
        return flext_infra.r[tuple[t.Infra.DocsRenderedArtifactTuple, ...]].ok(
            tuple(
                (project, entry.path, None)
                for entry in inventory.value.entries
                if entry.kind == "file"
                and entry.path.suffix == ".md"
                and entry.path not in expected_paths
            ),
        )


__all__: list[str] = ["FlextInfraUtilitiesDocsGeneratePlan"]
