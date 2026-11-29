"""Focused native cutover evidence for external model-holder ownership.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import infra
from tests import c, m, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraExternalModelOwnerCutover:
    """Only eligible external holders receive a path-derived native rename."""

    @staticmethod
    def test_external_model_holder_renames_consumers_and_lazy_export(
        tmp_path: Path,
    ) -> None:
        """Rope rewires imports and the lazy export while preserving a fixed point."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="ai-hub", package_name="ai_hub"
        )
        protocols = package / "protocols"
        tm.ok(u.Cli.ensure_dir(protocols))
        module = protocols / "model_pipeline.py"
        consumer = package / "consumer.py"
        initializer = protocols / c.Infra.INIT_PY
        sources = {
            module: "class AiHubModelPipeline:\n    pass\n",
            consumer: (
                "from ai_hub.protocols.model_pipeline import AiHubModelPipeline\n"
                "value = AiHubModelPipeline()\n"
            ),
            initializer: "",
        }
        invalid = {
            package / "_models" / "model_pipeline.py": (
                "class AiHubModelPipeline:\n    pass\n"
            ),
            package / "models.py": (
                "from flext_infra import FlextInfraModels\n"
                "class AiHubModels(FlextInfraModels):\n    pass\n"
                "class AiHubModelPipeline:\n    pass\n"
                "m = AiHubModels\n"
                "__all__ = ('AiHubModels', 'm')\n"
            ),
            package / "collision.py": (
                "class AiHubModelCollision:\n    pass\n"
                "class AiHubCollision:\n    pass\n"
            ),
        }
        for path, source in {**sources, **invalid}.items():
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))

        plan = m.Infra.LazyInitPlan(
            context=m.Infra.LazyInitPackageContext(
                pkg_dir=protocols,
                init_path=initializer,
                current_pkg=f"{package.name}.{protocols.name}",
                surface=package.name,
                importable=True,
            ),
            action=c.Infra.LazyInitAction.WRITE,
            exports=("AiHubModelPipeline",),
            lazy_map={
                "AiHubModelPipeline": (
                    f"{package.name}.{protocols.name}.{module.stem}",
                    "AiHubModelPipeline",
                ),
            },
            eager_dunders={},
        )
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            model = u.Infra.lazy_init_run(
                snapshot.engine,
                u.Infra.index_rope_workspace(snapshot, root),
                root=root,
                scoped=True,
            ).model
            sources[initializer] = u.Infra.lazy_init_render(
                plan, model=model, first_party=frozenset({package.name})
            )
        tm.ok(u.Cli.atomic_write_text_file(initializer, sources[initializer]))

        phase = c.Infra.SemanticCutoverPhase.EXTERNAL_MODEL_OWNER
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=rope, sources={**sources, **invalid}
                )
            )
            updated = {
                **sources,
                **invalid,
                **{edit.file_path: edit.updated_source for edit in planned},
            }
            fixed = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=rope, sources=updated
                )
            )

        tm.that(
            {edit.file_path for edit in planned}, eq={module, consumer, initializer}
        )
        tm.that(updated[module], has="class AiHubProtocolsModelPipeline:")
        tm.that(updated[consumer], has="AiHubProtocolsModelPipeline")
        tm.that(updated[initializer], has="AiHubProtocolsModelPipeline")
        tm.that(updated[initializer], lacks="AiHubModelPipeline")
        for path, source in invalid.items():
            tm.that(updated[path], eq=source)
        tm.that(fixed, empty=True)
