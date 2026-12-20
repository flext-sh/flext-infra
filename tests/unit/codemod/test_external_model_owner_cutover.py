"""Focused native cutover evidence for external model-holder ownership.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra import infra
from tests import c, m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


@flext_infra.FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraExternalModelOwnerCutover:
    """Only eligible external holders receive a path-derived native rename."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("type_import", "type_export", "public_exports", "deferred_exports"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                "", "", "('AiHubModelPipeline',)", "", id="lazy-only-eager"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "",
                "",
                "('AiHubModelPipeline',)",
                "    deferred_members=('AiHubModelPipeline',),\n",
                id="lazy-only-deferred",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from typing import TYPE_CHECKING\n",
                "if TYPE_CHECKING:\n"
                "    from .model_pipeline import AiHubModelPipeline\n"
                "__all__ = ('AiHubModelPipeline',)\n",
                "__all__",
                "",
                id="type-checking-eager",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from typing import TYPE_CHECKING\n",
                "if TYPE_CHECKING:\n"
                "    from .model_pipeline import AiHubModelPipeline\n"
                "__all__ = ('AiHubModelPipeline',)\n",
                "__all__",
                "    deferred_members=('AiHubModelPipeline',),\n",
                id="type-checking-deferred",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "", "", None, "", id="native-renderer"
            ),
        ],
    )
    def test_external_model_holder_renames_consumers_and_lazy_export(
        tmp_path: Path,
        type_import: str,
        type_export: str,
        public_exports: str | None,
        deferred_exports: str,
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
            initializer: (
                ""
                if public_exports is None
                else (
                    "from types import MappingProxyType\n"
                    f"{type_import}"
                    "from flext_core.lazy import install_lazy_exports\n"
                    f"{type_export}"
                    "install_lazy_exports(\n"
                    "    __name__, globals(),\n"
                    "    MappingProxyType({'AiHubModelPipeline': '.model_pipeline'}),\n"
                    f"    public_exports={public_exports},\n"
                    f"{deferred_exports}"
                    ")\n"
                )
            ),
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

        if public_exports is None:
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
            )
            with u.Infra.workspace_snapshot(root, (root,)) as snapshot:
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

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def independent_publication_checkout(
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
        installer_import: str,
        installer_call: str,
        *,
        deferred: bool,
    ) -> tuple[Path, Path]:
        """Publish the verified cutover to a fresh native consumer checkout.

        Returns:
            The repository and package roots for the cold-import proof.

        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="ai-hub", package_name="ai_hub"
        )
        module = package / "protocols" / "model_pipeline.py"
        initializer = module.parent / c.Infra.INIT_PY
        foreign = package / "_models" / "foreign.py"
        foreign_initializer = package / "foreign" / c.Infra.INIT_PY
        deferred_exports = (
            "    deferred_members=('AiHubModelPipeline',),\n" if deferred else ""
        )
        sources = {
            package / c.Infra.INIT_PY: (
                f"{installer_import}\n"
                "import ai_hub._models.foreign as other_module\n"
                "other_alias = other_module\n"
                "other_alias.install_lazy_exports = False\n"
                "__all__ = ('AiHubModelPipeline',)\n"
                "literal_exports = __all__\n"
                f"{installer_call}(\n"
                "    module_name=__name__, module_globals=globals(),\n"
                "    lazy_imports={'AiHubModelPipeline': '.protocols'},\n"
                "    public_exports=('AiHubModelPipeline',),\n"
                ")\n"
            ),
            foreign.parent / c.Infra.INIT_PY: "",
            foreign.parent / "bridge.py": (
                "from ai_hub.protocols.model_pipeline "
                "import AiHubModelPipeline as _Target\n"
                "AiHubModelPipeline = _Target\n"
            ),
            module: "class AiHubModelPipeline:\n    marker = 'pipeline'\n",
            foreign: "class AiHubModelPipeline:\n    pass\n",
            initializer: (
                "from types import MappingProxyType\n"
                "from flext_core.lazy import install_lazy_exports as publish\n"
                "label = 'AiHubModelPipeline'\n"
                "exports = MappingProxyType({\n"
                "    'AiHubModelPipeline': '.model_pipeline',\n"
                "    'StablePipeline': ('.model_pipeline', 'AiHubModelPipeline'),\n"
                "    'StableBridge': ('.._models.bridge', 'AiHubModelPipeline'),\n"
                "    'ForeignPipeline': ('.._models.foreign', 'AiHubModelPipeline'),\n"
                "})\n"
                "__all__ = ('AiHubModelPipeline', 'StablePipeline', "
                "'StableBridge', 'ForeignPipeline')\n"
                "publish(\n"
                "    __name__, globals(), exports, public_exports=__all__,\n"
                f"{deferred_exports}"
                ")\n"
                "def literal_local():\n"
                "    __all__ = ('AiHubModelPipeline',)\n"
                "    return __all__\n"
            ),
            foreign_initializer: (
                "from flext_core.lazy import install_lazy_exports\n"
                "install_lazy_exports(\n"
                "    __name__, globals(),\n"
                "    {'AiHubModelPipeline': '.._models.foreign'},\n"
                "    public_exports=('AiHubModelPipeline',),\n"
                ")\n"
            ),
        }
        for path, source in sources.items():
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))

        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            "import ai_hub\n"
            "from ai_hub import protocols, foreign\n"
            "assert ai_hub.AiHubModelPipeline is protocols.AiHubModelPipeline\n"
            "assert ai_hub.AiHubModelPipeline.marker == 'pipeline'\n"
            "assert foreign.AiHubModelPipeline "
            "is ai_hub.other_module.AiHubModelPipeline\n",
            cwd=root,
        )

        phase = c.Infra.SemanticCutoverPhase.EXTERNAL_MODEL_OWNER
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=rope, sources=sources
                )
            )
            updated = {
                **sources,
                **{edit.file_path: edit.updated_source for edit in planned},
            }
            fixed = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=rope, sources=updated
                )
            )

        tm.that(
            {edit.file_path for edit in planned},
            eq={
                module,
                initializer,
                package / c.Infra.INIT_PY,
                foreign.parent / "bridge.py",
            },
        )
        tm.that(fixed, empty=True)
        tm.that(updated[foreign], eq=sources[foreign])
        tm.that(updated[foreign_initializer], eq=sources[foreign_initializer])
        for edit in planned:
            tm.ok(u.Cli.atomic_write_text_file(edit.file_path, edit.updated_source))
        return root, package

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "deferred", [False, True], ids=["eager", "deferred"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("installer_import", "installer_call"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import flext_core as publication",
                "publication.install_lazy_exports",
                id="root-module",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from flext_core import install_lazy_exports",
                "install_lazy_exports",
                id="direct-function",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from flext_core.lazy import install_lazy_exports as publish",
                "publish",
                id="function-alias",
            ),
        ],
    )
    def test_external_model_rename_preserves_independent_lazy_publications(
        independent_publication_checkout: tuple[Path, Path],
        native_consumer: p.Tests.NativeConsumer,
        *,
        deferred: bool,
    ) -> None:
        """Native consumers retain explicit aliases, homonyms and literal payloads."""
        root, package = independent_publication_checkout
        deferred_evidence = (
            "provider = 'ai_hub.protocols.model_pipeline'\n"
            "assert provider not in sys.modules\n"
            "standin = protocols.AiHubProtocolsModelPipeline\n"
            "assert provider not in sys.modules\n"
            "assert standin.marker == 'pipeline'\n"
            "assert provider in sys.modules\n"
            if deferred
            else ""
        )
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            "import ai_hub\n"
            "from ai_hub import protocols, foreign\n"
            f"{deferred_evidence}"
            "from ai_hub.protocols.model_pipeline import AiHubProtocolsModelPipeline\n"
            "from ai_hub._models.foreign import AiHubModelPipeline as ForeignPipeline\n"
            "assert set(protocols.__all__) == {\n"
            "    'AiHubProtocolsModelPipeline', 'StablePipeline', "
            "'StableBridge', 'ForeignPipeline',\n"
            "}\n"
            f"assert protocols.AiHubProtocolsModelPipeline is "
            f"{'standin' if deferred else 'AiHubProtocolsModelPipeline'}\n"
            "assert protocols.StablePipeline is AiHubProtocolsModelPipeline\n"
            "assert protocols.StableBridge is AiHubProtocolsModelPipeline\n"
            "assert ai_hub.AiHubProtocolsModelPipeline "
            "is protocols.AiHubProtocolsModelPipeline\n"
            "assert protocols.ForeignPipeline is ForeignPipeline\n"
            "assert protocols.label == 'AiHubModelPipeline'\n"
            "assert protocols.literal_local() == ('AiHubModelPipeline',)\n"
            "assert ai_hub.literal_exports == ('AiHubModelPipeline',)\n"
            "assert ai_hub.other_alias is ai_hub.other_module\n"
            "assert ai_hub.other_alias.install_lazy_exports is False\n"
            "assert foreign.AiHubModelPipeline is ForeignPipeline\n"
            "assert not hasattr(protocols, 'AiHubModelPipeline')\n"
            "assert not hasattr(ai_hub, 'AiHubModelPipeline')\n",
            cwd=root,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("initializer_source", "refusal", "import_installer"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    __name__, globals(), {\n"
                "        'AiHubModelPipeline': '.model_pipeline',\n"
                "        'AiHubProtocolsModelPipeline': "
                "('.._models.foreign', 'AiHubModelPipeline'),\n"
                "    },\n"
                ")\n",
                "destination is occupied",
                True,
                id="published-destination",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from .._models.foreign import AiHubModelPipeline "
                "as AiHubProtocolsModelPipeline\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                "    public_exports=('AiHubModelPipeline', "
                "'AiHubProtocolsModelPipeline'),\n"
                ")\n",
                "destination is occupied",
                True,
                id="namespace-destination",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "routes = {'AiHubModelPipeline': '.model_pipeline'}\n"
                "payload = routes\n"
                "install_lazy_exports(__name__, globals(), routes)\n",
                "literal is shared",
                True,
                id="shared-mapping",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "names = ('AiHubModelPipeline',)\n"
                "payload = names\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                "    public_exports=names,\n"
                ")\n",
                "literal is shared",
                True,
                id="shared-metadata",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "outside = {}\n"
                "install_lazy_exports(\n"
                "    module_name=__name__, module_globals=outside,\n"
                "    lazy_imports={'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "current module namespace",
                True,
                id="foreign-namespace",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    'foreign', globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "current module namespace",
                True,
                id="foreign-module-name",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "__name__ = 'foreign'\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "current module namespace",
                True,
                id="shadowed-module-name",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "def globals():\n"
                "    return {}\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "current module namespace",
                True,
                id="shadowed-globals",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    __name__, globals(),\n"
                "    {'AiHubModel' + 'Pipeline': '.model_pipeline'},\n"
                ")\n",
                "ambiguous native mapping",
                True,
                id="opaque-mapping-key",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "exports_enabled = True\n"
                "if exports_enabled:\n"
                "    __all__ = ('AiHubModelPipeline',)\n",
                "__all__ has a separate later owner",
                True,
                id="later-conditional-all",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "del __all__\n",
                "__all__ has a separate later owner",
                True,
                id="later-deleted-all",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "def finish():\n"
                "    global __all__\n"
                "    __all__ = ('AiHubModelPipeline',)\n"
                "finish()\n",
                "__all__ has a separate later owner",
                True,
                id="later-global-all-without-source-binding",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "__all__ = ('AiHubModelPipeline',)\n"
                "def finish():\n"
                "    global __all__\n"
                "    __all__ = ('AiHubModelPipeline',)\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "finish()\n",
                "__all__ has a separate later owner",
                True,
                id="earlier-helper-writes-installed-all",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "def globals():\n"
                "    return {}\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "from builtins import globals\n",
                "current module namespace",
                True,
                id="globals-imported-after-use",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "def publish(*args):\n"
                "    return args\n"
                "publish(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "from flext_core.lazy import install_lazy_exports as publish\n",
                "preceding installer binding",
                True,
                id="installer-imported-after-shadowed-call",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from flext_core.lazy import install_lazy_exports as publish\n"
                "publish(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "def publish(*args):\n"
                "    return args\n",
                "preceding installer binding",
                True,
                id="installer-rebound-after-use",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                (
                    "import flext_core.lazy as lazy\n"
                    "lazy.install_lazy_exports(\n"
                    "    __name__, globals(), "
                    "{'AiHubModelPipeline': '.model_pipeline'},\n"
                    ")\n"
                ),
                "preceding installer binding",
                False,
                id="singleton-import-module",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                (
                    "from flext_core import lazy\n"
                    "lazy.install_lazy_exports(\n"
                    "    __name__, globals(), "
                    "{'AiHubModelPipeline': '.model_pipeline'},\n"
                    ")\n"
                ),
                "preceding installer binding",
                False,
                id="singleton-from-module",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                (
                    "from flext_core import lazy as publication\n"
                    "publication.install_lazy_exports(\n"
                    "    __name__, globals(), "
                    "{'AiHubModelPipeline': '.model_pipeline'},\n"
                    ")\n"
                ),
                "preceding installer binding",
                False,
                id="singleton-from-module-alias",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import flext_core as lazy\n"
                "provider_alias = lazy\n"
                "def foreign_install(*args, **kwargs):\n"
                "    return None\n"
                "provider_alias.install_lazy_exports = foreign_install\n"
                "lazy.install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "preceding installer binding",
                True,
                id="installer-member-rebound-through-module-alias",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import flext_core as lazy\n"
                "import ai_hub._models.foreign as foreign\n"
                "provider_alias = lazy\n"
                "provider_alias.install_lazy_exports = False\n"
                "provider_alias = foreign\n"
                "lazy.install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "preceding installer binding",
                True,
                id="installer-member-receiver-rebound-after-write",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import flext_core as lazy\n"
                "provider_alias = lazy\n"
                "def replace_installer():\n"
                "    provider_alias.install_lazy_exports = False\n"
                "replace_installer()\n"
                "lazy.install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "preceding installer binding",
                True,
                id="installer-member-write-in-helper",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import flext_core as publication\n"
                "publication.install_lazy_exports = False\n"
                "publication.install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "preceding installer binding",
                True,
                id="from-imported-installer-module-member-rebound",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import flext_core as publication\n"
                "import ai_hub._models.foreign as foreign\n"
                "publication = foreign\n"
                "publication.install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "preceding installer binding",
                True,
                id="from-imported-installer-module-rebound",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from .._models.foreign import *\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                (
                    r"^Star import has no explicit class binding in "
                    r"ai_hub\.protocols(?:\n|$)"
                ),
                True,
                id="wildcard-namespace-destination",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from .._models.foreign import AiHubModelPipeline\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "masks a different binding",
                True,
                id="masked-foreign-original",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from flext_core.lazy import *\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'AiHubModelPipeline': '.model_pipeline'},\n"
                ")\n",
                (
                    r"^Star import has no explicit class binding in "
                    r"ai_hub\.protocols(?:\n|$)"
                ),
                False,
                id="wildcard-only-installer",
            ),
        ],
    )
    def test_external_model_rename_rejects_unsafe_lazy_publication(
        tmp_path: Path,
        initializer_source: str,
        refusal: str,
        *,
        import_installer: bool,
    ) -> None:
        """Refuse a competing destination or shared data before any source effect."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="ai-hub", package_name="ai_hub"
        )
        module = package / "protocols" / "model_pipeline.py"
        initializer = module.parent / c.Infra.INIT_PY
        foreign = package / "_models" / "foreign.py"
        installer_import = (
            "from flext_core.lazy import install_lazy_exports\n"
            if import_installer
            else ""
        )
        sources = {
            module: "class AiHubModelPipeline:\n    pass\n",
            foreign: (
                "class AiHubModelPipeline:\n    pass\n"
                "class AiHubProtocolsModelPipeline:\n    pass\n"
            ),
            initializer: f"{installer_import}{initializer_source}",
        }
        for path, source in sources.items():
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))

        with (
            infra.rope_workspace(root) as rope,
            flext_infra.FlextInfraTestRunner.nodes.raises(ValueError, match=refusal),
        ):
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.EXTERNAL_MODEL_OWNER,
                rope_workspace=rope,
                sources=sources,
            )
        for path, source in sources.items():
            tm.that(path.read_bytes(), eq=source.encode(c.DEFAULT_ENCODING))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_external_model_rename_preserves_literal_shared_by_another_project(
        tmp_path: Path,
    ) -> None:
        """Refuse to edit a literal another elected project imports by binding.

        Raises:
            ValueError: The test workspace cannot supply its native rename planner.

        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="ai-hub", package_name="ai_hub"
        )
        receiver, receiver_package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="ai-consumer", package_name="ai_consumer"
        )
        module = package / "protocols" / "model_pipeline.py"
        sources = {
            module: "class AiHubModelPipeline:\n    pass\n",
            module.parent / c.Infra.INIT_PY: (
                "from flext_core.lazy import install_lazy_exports\n"
                "routes = {'AiHubModelPipeline': '.model_pipeline'}\n"
                "install_lazy_exports(__name__, globals(), routes)\n"
            ),
            receiver_package / "consumer.py": (
                "from ai_hub.protocols import routes as incoming\nsaved = incoming\n"
            ),
        }
        for path, source in sources.items():
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))

        with (
            infra.rope_workspace(root) as rope,
            u.Infra.open_project(receiver) as consumer,
        ):
            consumer.get_prefs().add("python_path", str(package.parent))
            planner = rope.semantic_rename_planner
            if planner is None:
                msg = "Native rename planner is required for this workspace"
                raise ValueError(msg)
            declaration = planner.inventoried_declaration(
                rope, "ai_hub.protocols.model_pipeline.AiHubModelPipeline"
            )
            decision = m.Infra.SemanticRenameDecision(
                declaration=declaration,
                replacement_name="AiHubProtocolsModelPipeline",
                reason="Use the owning protocols namespace in the class name",
            )
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="literal is shared"
            ):
                planner.plan_native_candidates(
                    (rope.rope_project, consumer), sources, (decision,)
                )
        for path, source in sources.items():
            tm.that(path.read_bytes(), eq=source.encode(c.DEFAULT_ENCODING))
