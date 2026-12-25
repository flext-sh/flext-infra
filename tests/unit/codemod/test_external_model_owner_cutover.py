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
        ("type_import", "type_export", "public_exports"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                "", "", "('MyAppModelPipeline',)", id="lazy-only"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from typing import TYPE_CHECKING\n",
                "if TYPE_CHECKING:\n"
                "    from .model_pipeline import MyAppModelPipeline\n"
                "__all__ = ('MyAppModelPipeline',)\n",
                "__all__",
                id="type-checking",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "", "", None, id="native-renderer"
            ),
        ],
    )
    def test_external_model_holder_renames_consumers_and_lazy_export(
        tmp_path: Path,
        type_import: str,
        type_export: str,
        public_exports: str | None,
    ) -> None:
        """Rope rewires imports and the lazy export while preserving a fixed point."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="my-app", package_name="my_app"
        )
        protocols = package / "protocols"
        tm.ok(u.Cli.ensure_dir(protocols))
        module = protocols / "model_pipeline.py"
        consumer = package / "consumer.py"
        initializer = protocols / c.Infra.INIT_PY
        sources = {
            module: "class MyAppModelPipeline:\n    pass\n",
            consumer: (
                "from my_app.protocols.model_pipeline import MyAppModelPipeline\n"
                "value = MyAppModelPipeline()\n"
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
                    "    MappingProxyType({'MyAppModelPipeline': '.model_pipeline'}),\n"
                    f"    public_exports={public_exports},\n"
                    ")\n"
                )
            ),
        }
        invalid = {
            package / "_models" / "model_pipeline.py": (
                "class MyAppModelPipeline:\n    pass\n"
            ),
            package / "models.py": (
                "from flext_infra import FlextInfraModels\n"
                "class MyAppModels(FlextInfraModels):\n    pass\n"
                "class MyAppModelPipeline:\n    pass\n"
                "m = MyAppModels\n"
                "__all__ = ('MyAppModels', 'm')\n"
            ),
            package / "collision.py": (
                "class MyAppModelCollision:\n    pass\n"
                "class MyAppCollision:\n    pass\n"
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
                exports=("MyAppModelPipeline",),
                lazy_map={
                    "MyAppModelPipeline": (
                        f"{package.name}.{protocols.name}.{module.stem}",
                        "MyAppModelPipeline",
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
        tm.that(updated[module], has="class MyAppProtocolsModelPipeline:")
        tm.that(updated[consumer], has="MyAppProtocolsModelPipeline")
        tm.that(updated[initializer], has="MyAppProtocolsModelPipeline")
        tm.that(updated[initializer], lacks="MyAppModelPipeline")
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
    ) -> tuple[Path, Path]:
        """Publish the verified cutover to a fresh native consumer checkout.

        Returns:
            The repository and package roots for the cold-import proof.

        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="my-app", package_name="my_app"
        )
        module = package / "protocols" / "model_pipeline.py"
        initializer = module.parent / c.Infra.INIT_PY
        foreign = package / "_models" / "foreign.py"
        foreign_initializer = package / "foreign" / c.Infra.INIT_PY
        sources = {
            package / c.Infra.INIT_PY: (
                f"{installer_import}\n"
                "import my_app._models.foreign as other_module\n"
                "other_alias = other_module\n"
                "other_alias.install_lazy_exports = False\n"
                "__all__ = ('MyAppModelPipeline',)\n"
                "literal_exports = __all__\n"
                f"{installer_call}(\n"
                "    module_name=__name__, module_globals=globals(),\n"
                "    lazy_imports={'MyAppModelPipeline': '.protocols'},\n"
                "    public_exports=('MyAppModelPipeline',),\n"
                ")\n"
            ),
            foreign.parent / c.Infra.INIT_PY: "",
            foreign.parent / "bridge.py": (
                "from my_app.protocols.model_pipeline "
                "import MyAppModelPipeline as _Target\n"
                "MyAppModelPipeline = _Target\n"
            ),
            module: "class MyAppModelPipeline:\n    marker = 'pipeline'\n",
            foreign: "class MyAppModelPipeline:\n    pass\n",
            initializer: (
                "from types import MappingProxyType\n"
                "from flext_core.lazy import install_lazy_exports as publish\n"
                "label = 'MyAppModelPipeline'\n"
                "exports = MappingProxyType({\n"
                "    'MyAppModelPipeline': '.model_pipeline',\n"
                "    'StablePipeline': ('.model_pipeline', 'MyAppModelPipeline'),\n"
                "    'StableBridge': ('.._models.bridge', 'MyAppModelPipeline'),\n"
                "    'ForeignPipeline': ('.._models.foreign', 'MyAppModelPipeline'),\n"
                "})\n"
                "__all__ = ('MyAppModelPipeline', 'StablePipeline', "
                "'StableBridge', 'ForeignPipeline')\n"
                "publish(\n"
                "    __name__, globals(), exports, public_exports=__all__,\n"
                ")\n"
                "def literal_local():\n"
                "    __all__ = ('MyAppModelPipeline',)\n"
                "    return __all__\n"
            ),
            foreign_initializer: (
                "from flext_core.lazy import install_lazy_exports\n"
                "install_lazy_exports(\n"
                "    __name__, globals(),\n"
                "    {'MyAppModelPipeline': '.._models.foreign'},\n"
                "    public_exports=('MyAppModelPipeline',),\n"
                ")\n"
            ),
        }
        for path, source in sources.items():
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))

        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            "import my_app\n"
            "from my_app import protocols, foreign\n"
            "assert my_app.MyAppModelPipeline is protocols.MyAppModelPipeline\n"
            "assert my_app.MyAppModelPipeline.marker == 'pipeline'\n"
            "assert foreign.MyAppModelPipeline "
            "is my_app.other_module.MyAppModelPipeline\n",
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
    ) -> None:
        """Native consumers retain explicit aliases, homonyms and literal payloads."""
        root, package = independent_publication_checkout
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            "import my_app\n"
            "from my_app import protocols, foreign\n"
            "from my_app.protocols.model_pipeline import MyAppProtocolsModelPipeline\n"
            "from my_app._models.foreign import MyAppModelPipeline as ForeignPipeline\n"
            "assert set(protocols.__all__) == {\n"
            "    'MyAppProtocolsModelPipeline', 'StablePipeline', "
            "'StableBridge', 'ForeignPipeline',\n"
            "}\n"
            "assert protocols.MyAppProtocolsModelPipeline is "
            "MyAppProtocolsModelPipeline\n"
            "assert protocols.StablePipeline is MyAppProtocolsModelPipeline\n"
            "assert protocols.StableBridge is MyAppProtocolsModelPipeline\n"
            "assert my_app.MyAppProtocolsModelPipeline "
            "is protocols.MyAppProtocolsModelPipeline\n"
            "assert protocols.ForeignPipeline is ForeignPipeline\n"
            "assert protocols.label == 'MyAppModelPipeline'\n"
            "assert protocols.literal_local() == ('MyAppModelPipeline',)\n"
            "assert my_app.literal_exports == ('MyAppModelPipeline',)\n"
            "assert my_app.other_alias is my_app.other_module\n"
            "assert my_app.other_alias.install_lazy_exports is False\n"
            "assert foreign.MyAppModelPipeline is ForeignPipeline\n"
            "assert not hasattr(protocols, 'MyAppModelPipeline')\n"
            "assert not hasattr(my_app, 'MyAppModelPipeline')\n",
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
                "        'MyAppModelPipeline': '.model_pipeline',\n"
                "        'MyAppProtocolsModelPipeline': "
                "('.._models.foreign', 'MyAppModelPipeline'),\n"
                "    },\n"
                ")\n",
                "destination is occupied",
                True,
                id="published-destination",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from .._models.foreign import MyAppModelPipeline "
                "as MyAppProtocolsModelPipeline\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                "    public_exports=('MyAppModelPipeline', "
                "'MyAppProtocolsModelPipeline'),\n"
                ")\n",
                "destination is occupied",
                True,
                id="namespace-destination",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "routes = {'MyAppModelPipeline': '.model_pipeline'}\n"
                "payload = routes\n"
                "install_lazy_exports(__name__, globals(), routes)\n",
                "literal is shared",
                True,
                id="shared-mapping",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "names = ('MyAppModelPipeline',)\n"
                "payload = names\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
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
                "    lazy_imports={'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "current module namespace",
                True,
                id="foreign-namespace",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    'foreign', globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "current module namespace",
                True,
                id="foreign-module-name",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "__name__ = 'foreign'\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "current module namespace",
                True,
                id="shadowed-module-name",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "def globals():\n"
                "    return {}\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "current module namespace",
                True,
                id="shadowed-globals",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    __name__, globals(),\n"
                "    {'MyAppModel' + 'Pipeline': '.model_pipeline'},\n"
                ")\n",
                "ambiguous native mapping",
                True,
                id="opaque-mapping-key",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "exports_enabled = True\n"
                "if exports_enabled:\n"
                "    __all__ = ('MyAppModelPipeline',)\n",
                "__all__ has a separate later owner",
                True,
                id="later-conditional-all",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "del __all__\n",
                "__all__ has a separate later owner",
                True,
                id="later-deleted-all",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "def finish():\n"
                "    global __all__\n"
                "    __all__ = ('MyAppModelPipeline',)\n"
                "finish()\n",
                "__all__ has a separate later owner",
                True,
                id="later-global-all-without-source-binding",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "__all__ = ('MyAppModelPipeline',)\n"
                "def finish():\n"
                "    global __all__\n"
                "    __all__ = ('MyAppModelPipeline',)\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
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
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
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
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n"
                "from flext_core.lazy import install_lazy_exports as publish\n",
                "preceding installer binding",
                True,
                id="installer-imported-after-shadowed-call",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from flext_core.lazy import install_lazy_exports as publish\n"
                "publish(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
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
                    "{'MyAppModelPipeline': '.model_pipeline'},\n"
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
                    "{'MyAppModelPipeline': '.model_pipeline'},\n"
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
                    "{'MyAppModelPipeline': '.model_pipeline'},\n"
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
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "preceding installer binding",
                True,
                id="installer-member-rebound-through-module-alias",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import flext_core as lazy\n"
                "import my_app._models.foreign as foreign\n"
                "provider_alias = lazy\n"
                "provider_alias.install_lazy_exports = False\n"
                "provider_alias = foreign\n"
                "lazy.install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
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
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "preceding installer binding",
                True,
                id="installer-member-write-in-helper",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import flext_core as publication\n"
                "publication.install_lazy_exports = False\n"
                "publication.install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "preceding installer binding",
                True,
                id="from-imported-installer-module-member-rebound",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import flext_core as publication\n"
                "import my_app._models.foreign as foreign\n"
                "publication = foreign\n"
                "publication.install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "preceding installer binding",
                True,
                id="from-imported-installer-module-rebound",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from .._models.foreign import *\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                (
                    r"^Star import has no explicit class binding in "
                    r"my_app\.protocols(?:\n|$)"
                ),
                True,
                id="wildcard-namespace-destination",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from .._models.foreign import MyAppModelPipeline\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                "masks a different binding",
                True,
                id="masked-foreign-original",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "from flext_core.lazy import *\n"
                "install_lazy_exports(\n"
                "    __name__, globals(), {'MyAppModelPipeline': '.model_pipeline'},\n"
                ")\n",
                (
                    r"^Star import has no explicit class binding in "
                    r"my_app\.protocols(?:\n|$)"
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
            tmp_path, project_name="my-app", package_name="my_app"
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
            module: "class MyAppModelPipeline:\n    pass\n",
            foreign: (
                "class MyAppModelPipeline:\n    pass\n"
                "class MyAppProtocolsModelPipeline:\n    pass\n"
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
            tmp_path, project_name="my-app", package_name="my_app"
        )
        receiver, receiver_package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="ai-consumer", package_name="ai_consumer"
        )
        module = package / "protocols" / "model_pipeline.py"
        sources = {
            module: "class MyAppModelPipeline:\n    pass\n",
            module.parent / c.Infra.INIT_PY: (
                "from flext_core.lazy import install_lazy_exports\n"
                "routes = {'MyAppModelPipeline': '.model_pipeline'}\n"
                "install_lazy_exports(__name__, globals(), routes)\n"
            ),
            receiver_package / "consumer.py": (
                "from my_app.protocols import routes as incoming\nsaved = incoming\n"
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
                rope, "my_app.protocols.model_pipeline.MyAppModelPipeline"
            )
            decision = m.Infra.SemanticRenameDecision(
                declaration=declaration,
                replacement_name="MyAppProtocolsModelPipeline",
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
