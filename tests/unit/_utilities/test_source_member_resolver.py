"""Captured member resolution and ordering through the public native boundary.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from contextlib import closing
from pathlib import Path

import flext_infra
from tests import c, m, tm, u


class TestsFlextInfraSourceMemberResolver:
    """A bound source resolver retains its capture across member and C3 queries."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("statement", "accepted"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.install_lazy_exports = False\n",
                True,
                id="unrelated-module-homonym",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.flag = False\n", True, id="module-data-member"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.new_hook = foreign.hook\n",
                True,
                id="module-function-value",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.flag = False\nreceiver = foreign.Published\n",
                True,
                id="receiver-rebound-after-value-store",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "replacement = False\nreceiver.flag = replacement\n"
                "replacement = foreign.Published\n",
                True,
                id="value-rebound-after-store",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import lazy_provider\nreceiver = lazy_provider\n"
                "receiver.independent_value = False\n",
                True,
                id="independent-member-of-lazy-package",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.Published = False\n", False, id="class-destination"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.new_member = foreign.Published\n",
                False,
                id="class-value",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.child_module = False\n", False, id="module-destination"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.flag = foreign\n", False, id="module-value"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.opaque = False\n", False, id="unknown-destination"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.flag = missing_value\n", False, id="unknown-value"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "replacement = False\nreceiver.flag = replacement[0]\n",
                False,
                id="indexed-boolean-is-not-a-value-reference",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                (
                    "replacement = False\nindexed = replacement[0]\n"
                    "receiver.flag = indexed\n"
                ),
                False,
                id="indexed-boolean-alias-is-not-a-value-reference",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "receiver.Published = False\nreceiver = 1\n",
                False,
                id="receiver-rebound-after-class-store",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "replacement = foreign.Published\nreceiver.flag = replacement\n"
                "replacement = False\n",
                False,
                id="class-value-rebound-after-store",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import lazy_provider\nreceiver = lazy_provider\n"
                "receiver.LazyClass = False\n",
                False,
                id="lazy-class-destination",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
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
                with flext_infra.FlextInfraTestRunner.nodes.raises(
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
            flext_infra.FlextInfraTestRunner.nodes.raises(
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
            with flext_infra.FlextInfraTestRunner.nodes.raises(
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
                with flext_infra.FlextInfraTestRunner.nodes.raises(
                    ValueError, match="Ambiguous captured source owner:"
                ) as failure:
                    ambiguous(child)
                tm.that(
                    str(failure.value),
                    eq=f"Ambiguous captured source owner: {source}",
                )
