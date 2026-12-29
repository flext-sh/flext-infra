"""Captured member resolution and ordering through the public native boundary.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from contextlib import closing
from pathlib import Path

from tests import FlextInfraTestRunner, c, m, tm, u


class TestsFlextInfraSourceMemberResolver:
    """A bound source resolver retains its capture across member and C3 queries."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("statement", "accepted"),
        [
            FlextInfraTestRunner.nodes.param(
                "receiver.install_lazy_exports = False\n",
                True,
                id="unrelated-module-homonym",
            ),
            FlextInfraTestRunner.nodes.param(
                "receiver.flag = False\n", True, id="module-data-member"
            ),
            FlextInfraTestRunner.nodes.param(
                "receiver.new_hook = foreign.hook\n",
                True,
                id="module-function-value",
            ),
            FlextInfraTestRunner.nodes.param(
                "receiver.flag = False\nreceiver = foreign.Published\n",
                True,
                id="receiver-rebound-after-value-store",
            ),
            FlextInfraTestRunner.nodes.param(
                "replacement = False\nreceiver.flag = replacement\n"
                "replacement = foreign.Published\n",
                True,
                id="value-rebound-after-store",
            ),
            FlextInfraTestRunner.nodes.param(
                "import lazy_provider\nreceiver = lazy_provider\n"
                "receiver.independent_value = False\n",
                True,
                id="independent-member-of-lazy-package",
            ),
            FlextInfraTestRunner.nodes.param(
                "receiver.Published = False\n", False, id="class-destination"
            ),
            FlextInfraTestRunner.nodes.param(
                "receiver.new_member = foreign.Published\n",
                False,
                id="class-value",
            ),
            FlextInfraTestRunner.nodes.param(
                "receiver.child_module = False\n", False, id="module-destination"
            ),
            FlextInfraTestRunner.nodes.param(
                "receiver.flag = foreign\n", False, id="module-value"
            ),
            FlextInfraTestRunner.nodes.param(
                "receiver.opaque = False\n", False, id="unknown-destination"
            ),
            FlextInfraTestRunner.nodes.param(
                "receiver.flag = missing_value\n", False, id="unknown-value"
            ),
            FlextInfraTestRunner.nodes.param(
                "replacement = False\nreceiver.flag = replacement[0]\n",
                False,
                id="indexed-boolean-is-not-a-value-reference",
            ),
            FlextInfraTestRunner.nodes.param(
                (
                    "replacement = False\nindexed = replacement[0]\n"
                    "receiver.flag = indexed\n"
                ),
                False,
                id="indexed-boolean-alias-is-not-a-value-reference",
            ),
            FlextInfraTestRunner.nodes.param(
                "receiver.Published = False\nreceiver = 1\n",
                False,
                id="receiver-rebound-after-class-store",
            ),
            FlextInfraTestRunner.nodes.param(
                "replacement = foreign.Published\nreceiver.flag = replacement\n"
                "replacement = False\n",
                False,
                id="class-value-rebound-after-store",
            ),
            FlextInfraTestRunner.nodes.param(
                "import lazy_provider\nreceiver = lazy_provider\n"
                "receiver.LazyClass = False\n",
                False,
                id="lazy-class-destination",
            ),
            FlextInfraTestRunner.nodes.param(
                "import dynamic_provider\nreceiver = dynamic_provider\n"
                "receiver.unresolved = False\n",
                False,
                id="dynamic-destination",
            ),
        ],
    )
    def test_module_value_store_keeps_class_mutations_distinct(
        tmp_path: Path, statement: str, *, accepted: bool
    ) -> None:
        """Resolve through ordinary module writes while refusing class-route changes."""
        source = tmp_path / "mutation_owner.py"
        content = (
            "import foreign_module as foreign\n"
            "receiver = foreign\n"
            f"{statement}"
            "class Contract:\n    pass\n"
        )
        foreign = tmp_path / "foreign_module.py"
        foreign_content = (
            "import types as child_module\n"
            "class Published:\n    pass\n"
            "flag = True\n"
            "opaque: object\n"
            "def hook():\n    return None\n"
        )
        sources = {
            "mutation_owner": (source, content),
            "foreign_module": (foreign, foreign_content),
            "lazy_provider": (
                tmp_path / "lazy_provider" / c.Infra.INIT_PY,
                (
                    "from flext_core.lazy import install_lazy_exports\n"
                    "install_lazy_exports(\n"
                    "    __name__, globals(),\n"
                    "    {'LazyClass': ('foreign_module', 'Published')},\n"
                    ")\n"
                ),
            ),
            "dynamic_provider": (
                tmp_path / "dynamic_provider.py",
                "def __getattr__(name):\n    return unresolved(name)\n",
            ),
        }
        reference = m.Infra.SourceClassReference(
            target="mutation_owner",
            attributes=("Contract",),
            qualified_base="mutation_owner.Contract",
        )
        with (
            closing(u.Infra.init_rope_project(tmp_path)) as original,
            closing(
                u.Infra.snapshot_project(original, dict(sources.values()))
            ) as project,
        ):
            resolver = u.Infra.source_member_resolver(project, sources=sources)
            if accepted:
                declared = u.Infra.require_semantic_module(
                    project.get_module("mutation_owner")
                ).get_attributes()["Contract"]
                tm.that(
                    resolver(reference).get_object() is declared.get_object(), eq=True
                )
            else:
                with FlextInfraTestRunner.nodes.raises(
                    ValueError,
                    match="Unsupported class binding mutation in mutation_owner",
                ):
                    resolver(reference)

    @staticmethod
    def test_installed_pydantic_import_keeps_the_exact_declaring_class(
        tmp_path: Path,
    ) -> None:
        """An absent external lexical export retains its real native import origin."""
        with closing(u.Infra.init_rope_project(tmp_path)) as project:
            binding = u.Infra.source_member_binding(
                project,
                m.Infra.SourceClassReference(
                    target="pydantic",
                    attributes=("BaseModel",),
                    qualified_base="pydantic.BaseModel",
                ),
            )
            declared = u.Infra.require_semantic_module(
                project.get_module("pydantic.main")
            ).get_attributes()["BaseModel"]
            tm.that(binding.get_object() is declared.get_object(), eq=True)
            tm.that(
                binding.get_definition_location(),
                eq=declared.get_definition_location(),
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("packaged", "owned", "homonym"),
        [
            FlextInfraTestRunner.nodes.param(
                True, "dispatch.py", "dispatch.py", id="packaged"
            ),
            FlextInfraTestRunner.nodes.param(
                False, "dispatch.py", "dispatch.py", id="unpackaged"
            ),
            FlextInfraTestRunner.nodes.param(
                False, "dispatch/__init__.py", "dispatch.py", id="package-target"
            ),
            FlextInfraTestRunner.nodes.param(
                False, "dispatch.py", "unrelated.py", id="homonym-lacks-target"
            ),
        ],
    )
    def test_member_module_wins_over_parent_and_installed_homonyms(
        tmp_path: Path,
        installed_dependency_path: Path,
        *,
        packaged: bool,
        owned: str,
        homonym: str,
    ) -> None:
        """The analysed member owns its qualified name, in a package or not."""
        workspace = tmp_path / "workspace"
        member = workspace / "apps" / "consumer"
        for parent in (installed_dependency_path, workspace, member):
            scripts = parent / "scripts"
            source = scripts / (owned if parent == member else homonym)
            source.parent.mkdir(parents=True)
            source.write_text(
                "class Dispatch:\n    pass\n", encoding=c.DEFAULT_ENCODING
            )
            if packaged or parent != member:
                (scripts / c.Infra.INIT_PY).touch()
        with u.Infra.open_project(
            workspace, project_roots=(member,), consumer_root=member
        ) as project:
            binding = u.Infra.source_member_binding(
                project,
                m.Infra.SourceClassReference(
                    target="scripts.dispatch",
                    attributes=("Dispatch",),
                    qualified_base="scripts.dispatch.Dispatch",
                ),
            )
            declared = u.Infra.resolve_pymodule(
                project, project.get_file(f"apps/consumer/scripts/{owned}")
            ).get_attributes()["Dispatch"]
            tm.that(binding.get_object() is declared.get_object(), eq=True)

    @staticmethod
    def test_planned_member_deletion_elects_the_installed_module(
        tmp_path: Path, installed_dependency_path: Path
    ) -> None:
        """A member module hidden by the plan no longer owns its name."""
        member = tmp_path / "member"
        installed = installed_dependency_path / "scripts" / "dispatch.py"
        deleted = member / "scripts" / "dispatch.py"
        for source in (installed, deleted):
            source.parent.mkdir(parents=True)
            source.write_text(
                "class Dispatch:\n    flag = True\n", encoding=c.DEFAULT_ENCODING
            )
        (installed.parent / c.Infra.INIT_PY).touch()
        plan = m.Infra.CodegenFilePlan(
            project=member,
            path=deleted,
            before=tm.ok(u.Cli.atomic_read_binary_file_state(deleted)),
            desired_content=None,
            desired_mode=None,
        )
        with u.Infra.workspace_overlay_project(
            member, (member,), declared_files=(plan,)
        ) as project:
            resolver = u.Infra.source_member_resolver(project, sources={})
            binding = resolver("scripts.dispatch.Dispatch.flag")
            origin = tm.not_none(binding.get_definition_location()[0]).get_resource()
            tm.that(tm.not_none(origin).real_path, eq=str(installed))

    @staticmethod
    def test_external_bases_are_resolved_only_for_requested_lineages(
        tmp_path: Path, installed_dependency_path: Path
    ) -> None:
        """Keep final publications and inherited bindings without unrelated bases."""
        (installed_dependency_path / "selective_provider.py").write_text(
            "class Parent:\n"
            "    def inherited(self):\n        return 'native'\n"
            "class Replacement:\n    pass\n"
            "BaseAlias = Parent\n"
            "class Published(BaseAlias):\n    pass\n"
            "class Unrelated(unknown_base()):\n    pass\n"
            "BaseAlias = Replacement\n"
            "Published.Child = Replacement\n"
            "Alias = Published\n",
            encoding=c.DEFAULT_ENCODING,
        )
        root = tmp_path / "consumer"
        root.mkdir()
        with closing(u.Infra.init_rope_project(root)) as project:
            resolver = u.Infra.source_member_resolver(project, sources={})
            module = u.Infra.require_semantic_module(
                project.get_module("selective_provider")
            )
            published = resolver(
                m.Infra.SourceClassReference(
                    target="selective_provider",
                    attributes=("Alias", "Child"),
                    qualified_base="selective_provider.Alias.Child",
                )
            )
            tm.that(
                published.get_object()
                is module.get_attributes()["Replacement"].get_object(),
                eq=True,
            )
            inherited = resolver("selective_provider.Alias.inherited")
            parent = module.get_attributes()["Parent"].get_object()
            tm.that(
                inherited.get_object()
                is parent.get_attributes()["inherited"].get_object(),
                eq=True,
            )
            with FlextInfraTestRunner.nodes.raises(
                TypeError, match=r"selective_provider.*unknown_base"
            ):
                resolver(
                    m.Infra.SourceClassReference(
                        target="selective_provider",
                        attributes=("Unrelated",),
                        qualified_base="selective_provider.Unrelated",
                    )
                )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("factory", ["TypedDict", "NamedTuple"])
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "declaration",
        [
            FlextInfraTestRunner.nodes.param(("", "Record(Factory)"), id="plain"),
            FlextInfraTestRunner.nodes.param(
                (
                    "from typing import Generic, TypeVar\nT = TypeVar('T')\n",
                    "Record(Factory, Generic[T])",
                ),
                id="subscribed-generic",
            ),
            FlextInfraTestRunner.nodes.param(("", "Record[T](Factory)"), id="pep695"),
        ],
    )
    def test_external_constructed_bases_keep_the_declaring_class(
        tmp_path: Path,
        installed_dependency_path: Path,
        factory: str,
        declaration: tuple[str, str],
    ) -> None:
        """Native typing factories retain their established source identity."""
        imports, header = declaration
        (installed_dependency_path / "factory_provider.py").write_text(
            f"from typing import {factory} as Factory\n"
            f"{imports}class {header}:\n    value: str\n",
            encoding=c.DEFAULT_ENCODING,
        )
        root = tmp_path / "consumer"
        root.mkdir()
        with closing(u.Infra.init_rope_project(root)) as project:
            binding = u.Infra.source_member_binding(
                project,
                m.Infra.SourceClassReference(
                    target="factory_provider",
                    attributes=("Record",),
                    qualified_base="factory_provider.Record",
                ),
            )
            declared = u.Infra.require_semantic_module(
                project.get_module("factory_provider")
            ).get_attributes()["Record"]
            tm.that(binding.get_object() is declared.get_object(), eq=True)
            tm.that(
                binding.get_definition_location(),
                eq=declared.get_definition_location(),
            )

    @staticmethod
    def test_unresolved_external_binding_cannot_reuse_an_earlier_import(
        tmp_path: Path, installed_dependency_path: Path
    ) -> None:
        """A completed unknown assignment never forwards the stale native import."""
        (installed_dependency_path / "unresolved_provider.py").write_text(
            "from pydantic import BaseModel\nBaseModel = None\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with (
            closing(u.Infra.init_rope_project(tmp_path)) as project,
            FlextInfraTestRunner.nodes.raises(
                ValueError,
                match=(
                    r"Unresolved declared provider base: "
                    r"unresolved_provider\.BaseModel"
                ),
            ),
        ):
            u.Infra.source_member_binding(
                project,
                m.Infra.SourceClassReference(
                    target="unresolved_provider",
                    attributes=("BaseModel",),
                    qualified_base="unresolved_provider.BaseModel",
                ),
            )

    @staticmethod
    def test_bound_source_resolver_reads_a_member_before_ordering_classes(
        tmp_path: Path,
    ) -> None:
        """Keep capture ownership, C3 order and competing-owner rejection intact."""
        source = tmp_path / "resolver_port.py"
        content = (
            "from builtins import object as c\n"
            "class Base:\n"
            "    @staticmethod\n"
            "    def item() -> str:\n"
            '        return "shared"\n'
            "class Child(Base): pass\n"
            "c = Child\n"
        )
        sources = {"resolver_port": (source, content)}
        base = m.Infra.SourceClassReference(
            target="resolver_port",
            attributes=("Base",),
            qualified_base="resolver_port.Base",
        )
        child = m.Infra.SourceClassReference(
            target="resolver_port",
            attributes=("Child",),
            qualified_base="resolver_port.Child",
        )
        missing = m.Infra.SourceClassReference(
            target="resolver_port",
            attributes=("Missing",),
            qualified_base="resolver_port.Missing",
        )
        with (
            closing(u.Infra.init_rope_project(tmp_path)) as original,
            closing(u.Infra.snapshot_project(original, {source: content})) as project,
        ):
            resolver_factory = u.Infra.source_member_resolver_factory(
                project, sources=sources
            )
            sources.clear()
            resolver = resolver_factory()
            member = resolver(f"{child.qualified_base}.item")
            tm.that(
                u.Infra.require_source_object(member.get_object(), "item").get_name(),
                eq="item",
            )
            tm.that(
                resolver_factory().class_order((child, base)),
                eq=(child.qualified_base, base.qualified_base),
            )
            tm.that(
                u.Infra.require_class_object(
                    resolver_factory()(child).get_object(), child.qualified_base
                ).get_name(),
                eq="Child",
            )
            tm.that(resolver.class_reaches((), (missing,)), eq=())
            tm.that(
                resolver.class_reaches((child,), (base,)),
                eq=(frozenset({base.qualified_base}),),
            )
            with FlextInfraTestRunner.nodes.raises(
                ValueError, match=r"Unresolved planned base: resolver_port\.Missing"
            ):
                resolver.class_reaches((child,), (missing,))
            published = m.Infra.SourceClassReference(
                target=child.target,
                attributes=("c",),
                qualified_base=f"{child.target}.c",
            )
            for capture in (False, True):
                completed = u.Infra.source_member_resolver(
                    project,
                    sources={"resolver_port": (source, content)} if capture else {},
                )
                tm.that(
                    completed(published).get_object() is completed(child).get_object(),
                    eq=True,
                )
            names = ("resolver_first", "resolver_second")
            for order in (names, tuple(reversed(names))):
                ambiguous = u.Infra.source_member_resolver(
                    project,
                    sources=dict.fromkeys(order, (source, content)),
                )
                with FlextInfraTestRunner.nodes.raises(
                    ValueError, match="Ambiguous captured source owner:"
                ) as failure:
                    ambiguous(child)
                tm.that(
                    str(failure.value),
                    eq=f"Ambiguous captured source owner: {source}",
                )

    @staticmethod
    def test_captured_family_part_resolves_a_base_the_initializer_omits(
        tmp_path: Path,
    ) -> None:
        """A lagging lazy projection never hides a declared family base."""
        package = tmp_path / "demo"
        models = package / "_models"
        models.mkdir(parents=True)
        initializer = models / c.Infra.INIT_PY
        facade = package / "models.py"
        texts = {
            package / c.Infra.INIT_PY: (
                '"""Demo package."""\n\nfrom __future__ import annotations\n'
            ),
            models / "other.py": (
                '"""Other part."""\n\nfrom __future__ import annotations\n\n\n'
                "class DemoOther:\n"
                '    """Another model."""\n'
            ),
            models / "base.py": (
                '"""Base part."""\n\nfrom __future__ import annotations\n\n\n'
                "class DemoModelsBase:\n"
                '    """Project model types inherited by the facade."""\n'
            ),
            initializer: (
                '"""Demo models package."""\n\n'
                "from __future__ import annotations\n\n"
                "from types import MappingProxyType\n"
                "from typing import TYPE_CHECKING\n\n"
                "from flext_core import install_lazy_exports\n\n"
                "if TYPE_CHECKING:\n"
                "    from demo._models.base import DemoModelsBase\n"
                "    from demo._models.other import DemoOther\n\n"
                '__all__: tuple[str, ...] = ("DemoOther",)\n\n'
                "install_lazy_exports(\n"
                "    __name__,\n"
                "    globals(),\n"
                '    MappingProxyType({"DemoOther": ".other"}),\n'
                "    public_exports=__all__,\n"
                ")\n"
            ),
            facade: (
                '"""Public model facade."""\n\n'
                "from __future__ import annotations\n\n"
                "from demo._models import DemoModelsBase\n\n\n"
                "class DemoModels(DemoModelsBase):\n"
                '    """Project models composed through MRO."""\n\n'
                "    value: str\n"
            ),
        }
        for path, text in texts.items():
            path.write_text(text, encoding=c.DEFAULT_ENCODING)
        sources = {
            module: (path, texts[path])
            for module, path in {
                "demo": package / c.Infra.INIT_PY,
                "demo._models": initializer,
                "demo._models.base": models / "base.py",
                "demo._models.other": models / "other.py",
                "demo.models": facade,
            }.items()
        }
        with (
            closing(u.Infra.init_rope_project(tmp_path)) as original,
            closing(
                u.Infra.snapshot_project(original, dict(sources.values()))
            ) as project,
        ):
            resolver = u.Infra.source_member_resolver(project, sources=sources)
            tm.that(
                resolver.class_defers_annotations(
                    m.Infra.SourceClassReference(
                        target="demo.models",
                        attributes=("DemoModels",),
                        qualified_base="demo.models.DemoModels",
                    )
                ),
                eq=True,
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("base", "deferred"), [("NamedTuple", True), ("TypedDict", False)]
    )
    def test_named_tuple_fields_stay_deferred(
        tmp_path: Path, base: str, *, deferred: bool
    ) -> None:
        """Building a named tuple never evaluates its deferred annotations."""
        module = tmp_path / "demo.py"
        text = (
            '"""Demo ports."""\n\nfrom __future__ import annotations\n\n'
            f"from typing import {base}\n\n\n"
            f"class DemoPorts({base}):\n"
            '    """Ports one reduction shares."""\n\n'
            "    value: str\n"
        )
        module.write_text(text, encoding=c.DEFAULT_ENCODING)
        with (
            closing(u.Infra.init_rope_project(tmp_path)) as original,
            closing(u.Infra.snapshot_project(original, {module: text})) as project,
        ):
            resolver = u.Infra.source_member_resolver(
                project, sources={"demo": (module, text)}
            )
            tm.that(
                resolver.class_defers_annotations(
                    m.Infra.SourceClassReference(
                        target="demo", attributes=("DemoPorts",)
                    )
                ),
                eq=deferred,
            )

    @staticmethod
    def test_initializer_lazy_export_resolves_a_family_base(tmp_path: Path) -> None:
        """A base the family initializer exports lazily resolves as declared."""
        package = tmp_path / "demo"
        models = package / "_models"
        models.mkdir(parents=True)
        initializer = models / c.Infra.INIT_PY
        facade = package / "models.py"
        texts = {
            package / c.Infra.INIT_PY: (
                '"""Demo package."""\n\nfrom __future__ import annotations\n'
            ),
            models / "base.py": (
                '"""Base part."""\n\nfrom __future__ import annotations\n\n\n'
                "class DemoModelsBase:\n"
                '    """Project model types inherited by the facade."""\n'
            ),
            initializer: (
                '"""Demo models package."""\n\n'
                "from __future__ import annotations\n\n"
                "from types import MappingProxyType\n"
                "from typing import TYPE_CHECKING\n\n"
                "from flext_core import install_lazy_exports\n\n"
                "if TYPE_CHECKING:\n"
                "    from demo._models.base import DemoModelsBase\n\n"
                '__all__: tuple[str, ...] = ("DemoModelsBase",)\n\n'
                "install_lazy_exports(\n"
                "    __name__,\n"
                "    globals(),\n"
                '    MappingProxyType({"DemoModelsBase": ".base"}),\n'
                "    public_exports=__all__,\n"
                ")\n"
            ),
            facade: (
                '"""Public model facade."""\n\n'
                "from __future__ import annotations\n\n"
                "from demo._models import DemoModelsBase\n\n\n"
                "class DemoModels(DemoModelsBase):\n"
                '    """Project models composed through MRO."""\n\n'
                "    value: str\n"
            ),
        }
        for path, text in texts.items():
            path.write_text(text, encoding=c.DEFAULT_ENCODING)
        sources = {
            module: (path, texts[path])
            for module, path in {
                "demo": package / c.Infra.INIT_PY,
                "demo._models": initializer,
                "demo._models.base": models / "base.py",
                "demo.models": facade,
            }.items()
        }
        with (
            closing(u.Infra.init_rope_project(tmp_path)) as original,
            closing(
                u.Infra.snapshot_project(original, dict(sources.values()))
            ) as project,
        ):
            resolver = u.Infra.source_member_resolver(project, sources=sources)
            tm.that(
                resolver.class_defers_annotations(
                    m.Infra.SourceClassReference(
                        target="demo.models",
                        attributes=("DemoModels",),
                        qualified_base="demo.models.DemoModels",
                    )
                ),
                eq=True,
            )
