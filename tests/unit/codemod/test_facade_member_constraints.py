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

from flext_infra import config
from tests import c, t, tm, u

pytestmark = c.Tests.MARK.slow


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
    @c.Tests.MARK.parametrize("core_project", ["flext_cli"], indirect=True)
    def test_lazy_facade_import_keeps_source_kind(core_project: Path) -> None:
        """Classify a real lazy export through its declared source class."""
        with u.Infra.codemod_workspace_snapshot(core_project) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine, sources={}
            )
            module = u.Infra.require_semantic_module(
                snapshot.engine.get_module("flext_cli.utilities")
            )
            binding = module.get_attributes()["FlextCliUtilitiesAtomicFileCleanup"]
            tm.that(
                u.Infra.facade_member_kind(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=c.Infra.FacadeMemberKind.TYPE,
            )
            tm.that(
                u.Infra.facade_member_owner(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq="t",
            )

    @classmethod
    def test_binary_stub_exception_keeps_source_kind(cls, core_project: Path) -> None:
        """Use the installed Pydantic core stub, not the binary's unknown Rope type."""
        with u.Infra.codemod_workspace_snapshot(core_project) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine, sources={}
            )
            module = u.Infra.require_semantic_module(
                snapshot.engine.get_module("flext_core._constants.pydantic")
            )
            owner = module.get_attributes()["FlextConstantsPydantic"].get_object()
            binding = owner.get_attributes()["ValidationError"]
            tm.that(
                u.Infra.facade_member_kind(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=c.Infra.FacadeMemberKind.EXCEPTION,
            )
            tm.that(
                u.Infra.facade_member_owner(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq="c",
            )

    @classmethod
    def test_source_exception_alias_keeps_native_ancestor(
        cls, core_project: Path
    ) -> None:
        """Follow the source alias and the original native builtin exception."""
        with u.Infra.codemod_workspace_snapshot(core_project) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine, sources={}
            )
            module = u.Infra.require_semantic_module(
                snapshot.engine.get_module("flext_core._constants.pydantic")
            )
            owner = module.get_attributes()["FlextConstantsPydantic"].get_object()
            binding = owner.get_attributes()["PydanticImportError"]
            tm.that(
                u.Infra.facade_member_kind(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=c.Infra.FacadeMemberKind.EXCEPTION,
            )
            tm.that(
                u.Infra.facade_member_owner(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq="c",
            )

    @classmethod
    def test_pep695_validation_error_keeps_type_owner(cls, core_project: Path) -> None:
        """Keep the source alias kind without confusing its runtime exception class."""
        with u.Infra.codemod_workspace_snapshot(core_project) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine, sources={}
            )
            module = u.Infra.require_semantic_module(
                snapshot.engine.get_module("flext_core._typings.pydantic")
            )
            owner = module.get_attributes()["FlextTypesPydantic"].get_object()
            alias = owner.get_attributes()["ValidationError"]
            tm.that(
                u.Infra.facade_member_kind(
                    alias,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=c.Infra.FacadeMemberKind.TYPE,
            )
            tm.that(
                u.Infra.facade_member_owner(
                    alias,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=config.Infra.tooling.facade_members.owners[
                    c.Infra.FacadeMemberKind.TYPE
                ],
            )

    @classmethod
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
                tm.that(
                    u.Infra.facade_member_kind(
                        binding,
                        resolver_factory=resolver_factory,
                        source_project=snapshot.engine,
                    ),
                    eq=kind,
                )

    @classmethod
    def test_installed_strict_string_keeps_its_annotation_owner(
        cls, core_project: Path
    ) -> None:
        """The real Pydantic Annotated assignment keeps its configured type owner."""
        with u.Infra.codemod_workspace_snapshot(core_project) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine, sources={}
            )
            binding = u.Infra.require_semantic_module(
                snapshot.engine.get_module("pydantic.types")
            ).get_attributes()["StrictStr"]
            tm.that(
                u.Infra.facade_member_kind(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=c.Infra.FacadeMemberKind.TYPE,
            )
            tm.that(
                u.Infra.facade_member_owner(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=config.Infra.tooling.facade_members.owners[
                    c.Infra.FacadeMemberKind.TYPE
                ],
            )

    @classmethod
    def test_facade_strict_string_alias_keeps_its_annotation_owner(
        cls, core_project: Path
    ) -> None:
        """Classify the real facade alias through its imported Annotated assignment."""
        with u.Infra.codemod_workspace_snapshot(core_project) as snapshot:
            resolver_factory = u.Infra.source_member_resolver_factory(
                snapshot.engine, sources={}
            )
            facade = u.Infra.facade_source_classes(
                cls.PACKAGE, ("t",), source_project=snapshot.engine
            )["t"]
            binding = u.Infra.facade_source_members(
                facade, source_project=snapshot.engine
            )["StrictStr"]
            tm.that(
                u.Infra.facade_member_kind(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=c.Infra.FacadeMemberKind.TYPE,
            )
            tm.that(
                u.Infra.facade_member_owner(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=config.Infra.tooling.facade_members.owners[
                    c.Infra.FacadeMemberKind.TYPE
                ],
            )

    @staticmethod
    @c.Tests.MARK.parametrize("name", ["expected_alias", "expected_family"])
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
            binding = u.Infra.facade_source_members(
                policy, source_project=snapshot.engine
            )[name]
            tm.that(
                u.Infra.facade_member_kind(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=c.Infra.FacadeMemberKind.CONSTANT,
            )
            tm.that(
                u.Infra.facade_member_owner(
                    binding,
                    resolver_factory=resolver_factory,
                    source_project=snapshot.engine,
                ),
                eq=config.Infra.tooling.facade_members.owners[
                    c.Infra.FacadeMemberKind.CONSTANT
                ],
            )
        # The import block (a None entry) is still in place: nothing loaded it.
        tm.that(sys.modules.get(module_name, sys), none=True)

    @staticmethod
    @c.Tests.MARK.parametrize("annotation_module", ["typing", "typing_extensions"])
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
    @c.Tests.MARK.parametrize(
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
            with u.Tests.raises(ValueError, match="unknown facade member kind:"):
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
