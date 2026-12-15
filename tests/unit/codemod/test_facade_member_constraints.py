"""Facade-member census and ownership rules derive exactly from the real core facades.

The generated native rules constrain their metavariables through the census
instead of an engine predicate, so every alternative must be a name the
declaring letter really binds foreign to it, each document is scoped to that
letter's family files, and nothing the owner itself binds may match.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
import sys
from collections.abc import Mapping, Sequence
from contextlib import closing
from pathlib import Path

import pytest

import flext_infra
from flext_infra import config
from tests import c, p, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


def _member_search_paths() -> Sequence[str]:
    """Resolve every governed workspace member's own source directory.

    Returns:
        The resulting ``Sequence[str]``.

    """
    workspace = Path(__file__).resolve().parents[4]
    return tuple(
        str(path / c.Infra.DEFAULT_SRC_DIR)
        for path in sorted(workspace.iterdir())
        if (path / c.Infra.DEFAULT_SRC_DIR).is_dir()
    )


class TestsFlextInfraFacadeMemberConstraints:
    """``u.Infra.facade_member_census`` and its ownership rules over flext-core."""

    PACKAGE: str = "flext_core"

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_namespace_ancestor_keeps_publisher_and_member_owner(
        tmp_path: Path,
    ) -> None:
        """Use declared provider identities across a missing namespace initializer."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        leaf = package / "namespace" / "leaf"
        leaf.mkdir(parents=True)
        (leaf / "__init__.py").write_text(
            "from .constants import LeafConstants, c\n"
            '__all__ = ["LeafConstants", "c"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (leaf / "constants.py").write_text(
            "class LeafConstants:\n"
            "    class Capability:\n"
            "        VALUE = 1\n"
            "c = LeafConstants\n"
            '__all__ = ["LeafConstants", "c"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        publisher = f"{package.name}.namespace.leaf"
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            provider = u.Infra.require_semantic_module(
                snapshot.engine.get_module(f"{publisher}.constants")
            )
            tm.that(
                u.Infra.module_name_for_provider(
                    provider, source_project=snapshot.engine
                ),
                eq=f"{publisher}.constants",
            )
            lineage = u.Infra.facade_member_lineage(
                publisher, ("c",), source_project=snapshot.engine
            )
            tm.that(publisher in lineage, eq=True)
            tm.that("leaf" in lineage, eq=False)
            facade = u.Infra.facade_source_classes(
                publisher, ("c",), source_project=snapshot.engine
            )["c"]
            tm.that(
                u.Infra.declared_by_package(
                    facade, "Capability", publisher, source_project=snapshot.engine
                ),
                eq=True,
            )
            tm.that(
                u.Infra.module_name_for_provider(
                    u.Infra.require_semantic_module(snapshot.engine.get_module("sys")),
                    source_project=snapshot.engine,
                ),
                eq="sys",
            )

    @staticmethod
    def _assert_classified(
        binding: p.Infra.RopePyName,
        kind: c.Infra.FacadeMemberKind,
        *,
        source_project: t.Infra.RopeProject,
        resolver_factory: t.Infra.RopeSourceMemberResolverFactory,
    ) -> None:
        """Assert the member kind and the configured owner derived from it."""
        tm.that(
            u.Infra.facade_member_kind(
                binding,
                resolver_factory=resolver_factory,
                source_project=source_project,
            ),
            eq=kind,
        )
        tm.that(
            u.Infra.facade_member_owner(
                binding,
                resolver_factory=resolver_factory,
                source_project=source_project,
            ),
            eq=config.Infra.tooling.facade_members.owners[kind],
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("core_project", "module_name", "holder", "member", "kind"),
        [
            (
                "flext_cli",
                "flext_cli.utilities",
                None,
                "FlextCliUtilitiesAtomicFileCleanup",
                c.Infra.FacadeMemberKind.TYPE,
            ),
            (
                "flext_core",
                "flext_core._constants.pydantic",
                "FlextConstantsPydantic",
                "ValidationError",
                c.Infra.FacadeMemberKind.EXCEPTION,
            ),
            (
                "flext_core",
                "flext_core._constants.pydantic",
                "FlextConstantsPydantic",
                "PydanticImportError",
                c.Infra.FacadeMemberKind.EXCEPTION,
            ),
            (
                "flext_core",
                "flext_core._typings.pydantic",
                "FlextTypesPydantic",
                "ValidationError",
                c.Infra.FacadeMemberKind.TYPE,
            ),
            (
                "flext_core",
                "pydantic.types",
                None,
                "StrictStr",
                c.Infra.FacadeMemberKind.TYPE,
            ),
        ],
        ids=[
            "lazy-facade-import",
            "binary-stub-exception",
            "source-exception-alias",
            "pep695-validation-error-alias",
            "installed-annotated-strict-string",
        ],
        indirect=["core_project"],
    )
    def test_declared_binding_keeps_its_source_kind_and_owner(
        cls,
        core_project: Path,
        module_name: str,
        holder: str | None,
        member: str,
        kind: c.Infra.FacadeMemberKind,
    ) -> None:
        """Classify a real binding by its native declaration, not its runtime type.

        Lazy exports keep their declared source class, binary stubs keep the
        installed stub kind, source exception aliases follow the native builtin
        ancestor, PEP 695 aliases keep the alias kind, and Annotated assignments
        keep their type kind; the owner is always the one configured for the kind.
        """
        with u.Infra.codemod_workspace_snapshot(core_project) as snapshot:
            module = u.Infra.require_semantic_module(
                snapshot.engine.get_module(module_name)
            )
            scope = (
                module
                if holder is None
                else module.get_attributes()[holder].get_object()
            )
            cls._assert_classified(
                scope.get_attributes()[member],
                kind,
                source_project=snapshot.engine,
                resolver_factory=u.Infra.source_member_resolver_factory(
                    snapshot.engine, sources={}
                ),
            )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_value_origin_classification_preserves_declarations(
        cls, core_project: Path
    ) -> None:
        """Keep value bindings while classifying their authenticated declarations."""
        with u.Infra.codemod_workspace_snapshot(core_project) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine, sources={}
            )
            module = u.Infra.require_semantic_module(
                snapshot.engine.get_module("flext_core._constants.pydantic")
            )
            owner = module.get_attributes()["FlextConstantsPydantic"].get_object()
            for name, kind in (
                ("PydanticErrorCodes", c.Infra.FacadeMemberKind.TYPE),
                ("PYDANTIC_UNDEFINED", c.Infra.FacadeMemberKind.CONSTANT),
            ):
                binding = owner.get_attributes()[name]
                tm.that(u.Infra.class_assignment_binding(binding) is binding, eq=True)
                cls._assert_classified(
                    binding,
                    kind,
                    source_project=snapshot.engine,
                    resolver_factory=resolver_factory,
                )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_facade_strict_string_alias_keeps_its_annotation_owner(
        cls, core_project: Path
    ) -> None:
        """Classify the real facade alias through its imported Annotated assignment."""
        with u.Infra.codemod_workspace_snapshot(core_project) as snapshot:
            facade = u.Infra.facade_source_classes(
                cls.PACKAGE, ("t",), source_project=snapshot.engine
            )["t"]
            cls._assert_classified(
                u.Infra.facade_source_members(facade, source_project=snapshot.engine)[
                    "StrictStr"
                ],
                c.Infra.FacadeMemberKind.TYPE,
                source_project=snapshot.engine,
                resolver_factory=u.Infra.source_member_resolver_factory(
                    snapshot.engine, sources={}
                ),
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "name", ["expected_alias", "expected_family"]
    )
    def test_optional_annotated_none_field_keeps_constant_kind(
        name: str, monkeypatch: t.Tests.MonkeyPatch
    ) -> None:
        """Classify real optional fields without importing their metadata owner."""
        module_name = "flext_infra._models._codegen.fix"
        package_dir = tm.not_none(
            u.Infra.declared_package_dir(
                "flext_infra",
                search_paths=_member_search_paths(),
            )
        )
        monkeypatch.setitem(sys.modules, module_name, None)
        with u.Infra.codemod_workspace_snapshot(package_dir.parent.parent) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine, sources={}
            )
            module = u.Infra.require_semantic_module(
                snapshot.engine.get_module(module_name)
            )
            owner = module.get_attributes()["FlextInfraModelsCodegenFix"].get_object()
            policy = owner.get_attributes()["NamespaceModulePolicy"].get_object()
            if not u.Infra.abstract_class(policy):
                pytest.fail("NamespaceModulePolicy must resolve to a native class")
            TestsFlextInfraFacadeMemberConstraints._assert_classified(
                u.Infra.facade_source_members(policy, source_project=snapshot.engine)[
                    name
                ],
                c.Infra.FacadeMemberKind.CONSTANT,
                source_project=snapshot.engine,
                resolver_factory=resolver_factory,
            )
        # The import block (a None entry) is still in place: nothing loaded it.
        tm.that(sys.modules.get(module_name, sys), none=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "annotation_module", ["typing", "typing_extensions"]
    )
    def test_annotated_classification_does_not_execute_metadata(
        tmp_path: Path, annotation_module: str
    ) -> None:
        """Resolve native annotation identity without calling its raising metadata."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        (package / "annotations.py").write_text(
            f"from {annotation_module} import Annotated\n"
            "def metadata():\n"
            "    raise RuntimeError('annotation metadata must not execute')\n"
            "Strict = Annotated[str, metadata()]\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with closing(u.Infra.init_rope_project(root)) as project:
            resolver_factory = u.Infra.source_member_resolver_factory(
                project, sources={}
            )
            binding = u.Infra.require_semantic_module(
                project.get_module(f"{package.name}.annotations")
            ).get_attributes()["Strict"]
            tm.that(
                u.Infra.facade_member_kind(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=project,
                ),
                eq=c.Infra.FacadeMemberKind.TYPE,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "declaration",
        [
            "class Annotated: pass\nStrict = Annotated[str, metadata()]\n",
            "operand = object()\nStrict = Annotated[operand, metadata()]\n",
            "Strict = Annotated[Missing, metadata()]\n",
            (
                "Strict = Annotated[str, metadata()]\n"
                "Strict = Annotated[int, metadata()]\n"
            ),
            "Strict = Annotated[str]\n",
        ],
        ids=["shadowed", "nonclass", "unresolved", "reassigned", "no-metadata"],
    )
    def test_unproven_annotated_assignments_keep_the_unknown_failure(
        tmp_path: Path, declaration: str
    ) -> None:
        """Unknown operands and constructors cannot acquire a type classification."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        (package / "annotations.py").write_text(
            "from typing import Annotated\n"
            "def metadata():\n"
            "    raise RuntimeError('annotation metadata must not execute')\n"
            + declaration,
            encoding=c.DEFAULT_ENCODING,
        )
        with closing(u.Infra.init_rope_project(root)) as project:
            resolver_factory = u.Infra.source_member_resolver_factory(
                project, sources={}
            )
            binding = u.Infra.require_semantic_module(
                project.get_module(f"{package.name}.annotations")
            ).get_attributes()["Strict"]
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="unknown facade member kind:"
            ):
                u.Infra.facade_member_kind(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=project,
                )

    @classmethod
    def _ownership_rules(cls, project: Path) -> Mapping[str, t.JsonMapping]:
        with u.Infra.codemod_workspace_snapshot(project) as snapshot:
            return u.Infra.codemod_facade_member_ownership_rules(
                snapshot,
                project,
                u.Infra.codemod_facade_census_facts(snapshot, project),
            )

    @staticmethod
    def _alternatives(pattern: str) -> tuple[str, ...]:
        body = pattern.removeprefix("^(?:").removesuffix(")$")
        tm.that(f"^(?:{body})$", eq=pattern)
        return tuple(re.sub(r"\\(.)", r"\1", text) for text in body.split("|"))

    @classmethod
    def _by_shape(cls, project: Path, shape: str) -> dict[str, tuple[str, ...]]:
        rules = cls._ownership_rules(project)
        separator = c.Infra.CODEMOD_GENERATED_ID_SEPARATOR
        found: dict[str, tuple[str, ...]] = {}
        for rule_id, rule in rules.items():
            rule_shape, _package, letter = rule_id.split(separator)
            if rule_shape != shape:
                continue
            constraints = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
                rule["constraints"]
            )
            constraint = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
                constraints[c.Infra.FACADE_MEMBER_NAME_VAR]
            )
            found[letter] = cls._alternatives(str(constraint["regex"]))
        return found

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_relocations_name_only_foreign_references(cls, core_project: Path) -> None:
        """Each census reference is a non-owner reference bound to its owner."""
        project = core_project
        with u.Infra.codemod_workspace_snapshot(project) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine,
                sources=u.Infra.project_captured_sources(snapshot.engine),
            )
            _lineage, relocations, _names = u.Infra.facade_member_census(
                project,
                source_project=snapshot.engine,
                resolver_factory=resolver_factory,
            )
            tm.that(relocations, empty=False)
            for owner, references in relocations.items():
                for reference in references:
                    letter, member = reference.split(".")
                    value = resolver_factory()(f"{cls.PACKAGE}.{owner}.{member}")
                    tm.that(
                        u.Infra.facade_member_owner(
                            value,
                            resolver_factory=resolver_factory,
                            source_project=snapshot.engine,
                        ),
                        eq=owner,
                    )
                    tm.that(letter, ne=owner, msg=f"{owner}: {reference}")
                    tm.that(f"{owner}.{member}" in references, eq=False)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_retirements_match_their_relocations(cls, core_project: Path) -> None:
        """Every retired name of the package is a relocated reference of its letter.

        Relocation also covers receivers that bind no object under the
        owner's name, so retirements are a subset of the references.
        """
        project = core_project
        with u.Infra.codemod_workspace_snapshot(project) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine,
                sources=u.Infra.project_captured_sources(snapshot.engine),
            )
            _lineage, relocations, _names = u.Infra.facade_member_census(
                project,
                source_project=snapshot.engine,
                resolver_factory=resolver_factory,
            )
        references = {
            reference for found in relocations.values() for reference in found
        }
        retirements = cls._by_shape(core_project, c.Infra.FACADE_MEMBER_RETIRE_SHAPE)
        retired = {
            f"{letter}.{name}"
            for letter, names in retirements.items()
            for name in names
        }
        tm.that(retired, empty=False)
        tm.that(retired - references, empty=True)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_wrong_layer_names_are_unbound_by_their_owner(
        cls, core_project: Path
    ) -> None:
        """A wrong-layer name is declared by its letter and absent from its owner."""
        misplaced = cls._by_shape(core_project, c.Infra.FACADE_MEMBER_WRONG_LAYER_SHAPE)
        retirements = cls._by_shape(core_project, c.Infra.FACADE_MEMBER_RETIRE_SHAPE)
        with u.Infra.codemod_workspace_snapshot(core_project) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine, sources={}
            )
            for letter, names in misplaced.items():
                for name in names:
                    owner = u.Infra.facade_member_owner(
                        resolver_factory()(f"{cls.PACKAGE}.{letter}.{name}"),
                        resolver_factory=resolver_factory,
                        source_project=snapshot.engine,
                    )
                    holder = u.Infra.facade_source_classes(
                        cls.PACKAGE, (owner,), source_project=snapshot.engine
                    )[owner]
                    tm.that(name in holder.get_attributes(), eq=False)
                    tm.that(name in retirements.get(letter, ()), eq=False)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_documents_scope_their_letter_family(cls, core_project: Path) -> None:
        """Every document lists only files of its declaring letter's family."""
        rules = cls._ownership_rules(core_project)
        tm.that(rules, empty=False)
        for rule_id, rule in rules.items():
            letter = rule_id.rsplit(c.Infra.CODEMOD_GENERATED_ID_SEPARATOR, 1)[1]
            for pattern in u.Cli.JSON_LIST_ADAPTER.validate_python(rule["files"]):
                relative = Path(str(pattern).removeprefix("**/"))
                tm.that(u.Infra.facade_family_of_source(relative), eq=letter)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_derivation_is_a_fixed_point(cls, core_project: Path) -> None:
        """Two derivations publish identical rules and census."""
        first = cls._ownership_rules(core_project)
        tm.that(cls._ownership_rules(core_project), eq=first)
        project = core_project
        with u.Infra.codemod_workspace_snapshot(project) as snapshot:
            sources = u.Infra.project_captured_sources(snapshot.engine)
            census = u.Infra.facade_member_census(
                project,
                source_project=snapshot.engine,
                resolver_factory=u.Infra.source_member_resolver_factory(
                    snapshot.engine, sources=sources
                ),
            )
            tm.that(
                u.Infra.facade_member_census(
                    project,
                    source_project=snapshot.engine,
                    resolver_factory=u.Infra.source_member_resolver_factory(
                        snapshot.engine, sources=sources
                    ),
                ),
                eq=census,
            )
            unreferenced = u.Infra.facade_member_census(
                project,
                source_project=snapshot.engine,
                resolver_factory=u.Infra.source_member_resolver_factory(
                    snapshot.engine, sources=sources
                ),
                referenced=frozenset(),
            )
            tm.that(unreferenced[0], eq=census[0])
            tm.that(unreferenced[1], empty=True)
            tm.that(unreferenced[2], eq=census[2])
