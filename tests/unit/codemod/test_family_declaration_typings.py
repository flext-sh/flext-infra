"""Rope-native loose typing declaration relocation contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, infra, p, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow

_RULE_ID = "ban-manual-typing-alias-outside-typings"


class TestsFlextInfraFamilyDeclarationTypings:
    """Move loose typing declarations to family ``t`` through Rope."""

    @staticmethod
    def _rule(root: Path) -> p.Infra.RopeContractRule:
        """Return the one declared typing relocation rule.

        Returns:
            The selected Rope contract rule.

        """
        return next(
            rule
            for rule in u.Infra.declared_contract_rules(root)
            if rule.id == _RULE_ID
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_module_level_alias_moves_to_family_t_and_rewires_consumers(
        tmp_path: Path,
    ) -> None:
        """A loose module alias becomes a public t member and its reader follows."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        origin = package / "_utilities" / "reliability.py"
        origin.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "type _Handled = tuple[type[Exception], ...]\n\n\n"
            "class FlextTestProjectUtilitiesReliability:\n"
            '    """Reliability helpers."""\n\n'
            "    @staticmethod\n"
            "    def resolve() -> _Handled:\n"
            "        return (ValueError,)\n"
        )
        origin.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, {origin: source}, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        target = package / "_typings" / "reliability.py"
        tm.that(target in by_path, eq=True)
        target_edit = by_path[target]
        tm.that(target_edit.original_source, eq=None)
        tm.that(
            target_edit.updated_source,
            contains="class FlextTestProjectTypesReliability:",
        )
        tm.that(
            target_edit.updated_source,
            contains="type Handled = tuple[type[Exception], ...]",
        )
        origin_edit = by_path[origin]
        tm.that(origin_edit.updated_source, lacks="type _Handled")
        tm.that(origin_edit.updated_source, contains="-> t.Handled:")
        tm.that(origin_edit.updated_source, contains="from flext_test_project import t")
        proposed = dict(by_path)
        with infra.rope_workspace(root) as rope:
            remaining = tm.ok(
                u.Infra.plan_contract_rules(
                    rope,
                    {path: edit.updated_source for path, edit in proposed.items()},
                    (rule,),
                )
            )
        tm.that(remaining, empty=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_typevar_imports_move_with_the_declaration_and_references_follow(
        tmp_path: Path,
    ) -> None:
        """A module TypeVar becomes a public t member and its annotation follows."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        origin = package / "_protocols" / "result.py"
        origin.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "from typing import Protocol, TypeVar, runtime_checkable\n\n"
            "from flext_test_project import t\n\n"
            "_T_co = TypeVar('_T_co', covariant=True)\n\n\n"
            "class FlextTestProjectProtocolsResult:\n"
            '    """Result protocols."""\n\n'
            "    @runtime_checkable\n"
            "    class View(Protocol[_T_co]):\n"
            '        """Read-only view."""\n\n'
            "        @property\n"
            "        def value(self) -> _T_co: ...\n"
        )
        origin.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, {origin: source}, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        target = package / "_typings" / "result.py"
        tm.that(target in by_path, eq=True)
        target_source = by_path[target].updated_source
        tm.that(target_source, contains="from typing import TypeVar")
        tm.that(target_source, contains="T_co = TypeVar('T_co', covariant=True)")
        tm.that(target_source, lacks="_T_co")
        tm.that(
            target_source,
            contains="class FlextTestProjectTypesResult:",
        )
        origin_source = by_path[origin].updated_source
        tm.that(origin_source, lacks="TypeVar")
        tm.that(origin_source, contains="Protocol[t.T_co]")
        tm.that(origin_source, contains="def value(self) -> t.T_co: ...")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_tests_tier_alias_moves_into_tests_typings_facade(
        tmp_path: Path,
    ) -> None:
        """A test-module alias joins the tests ``t.Tests`` owner."""
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        tests_root = root / "tests"
        tests_root.mkdir(parents=True)
        (tests_root / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        typings = tests_root / "typings.py"
        typings.write_text(
            "from __future__ import annotations\n\n"
            "from flext_tests import FlextTestsTypes\n\n\n"
            "class TestsFlextTypes(FlextTestsTypes):\n"
            '    """Test types."""\n\n'
            "    class Tests(FlextTestsTypes.Tests):\n"
            '        """Test aliases."""\n\n'
            "t = TestsFlextTypes\n",
            encoding=c.DEFAULT_ENCODING,
        )
        unit = tests_root / "unit"
        unit.mkdir()
        (unit / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        origin = unit / "test_utilities.py"
        source = (
            "from __future__ import annotations\n\n"
            "from tests import t\n\n"
            "type _ConvValue = str | int\n\n\n"
            "class TestsFlextUtilities:\n"
            '    """Utilities tests."""\n\n'
            "    @staticmethod\n"
            "    def check(value: _ConvValue) -> _ConvValue:\n"
            "        return value\n"
        )
        origin.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, {origin: source}, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        tm.that(typings in by_path, eq=True)
        tm.that(by_path[typings].updated_source, contains="type ConvValue = str | int")
        origin_source = by_path[origin].updated_source
        tm.that(origin_source, lacks="type _ConvValue")
        tm.that(origin_source, contains="value: t.Tests.ConvValue")
        tm.that(origin_source, contains="-> t.Tests.ConvValue:")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_existing_target_alias_is_reused_and_conflict_is_refused(
        tmp_path: Path,
    ) -> None:
        """An equivalent owner is reused and a different contract aborts."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        target = package / "_typings" / "sample.py"
        target.parent.mkdir(parents=True)
        (target.parent / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        consumer = package / "_models" / "sample.py"
        consumer.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "type _Payload = str\n\n\n"
            "class FlextTestProjectModelsSample:\n"
            '    """Sample model."""\n\n'
            "    value: _Payload\n"
        )
        consumer.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        target.write_text(
            "from __future__ import annotations\n\n\n"
            "class FlextTestProjectTypesSample:\n"
            '    """Sample types."""\n\n'
            "    type Payload = str\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(
                u.Infra.plan_contract_rules(rope, {consumer: source}, (rule,))
            )
        by_path = {edit.file_path: edit for edit in edits}
        tm.that(target in by_path, eq=False)
        tm.that(by_path[consumer].updated_source, contains="value: t.Payload")
        target.write_text(
            "from __future__ import annotations\n\n\n"
            "class FlextTestProjectTypesSample:\n"
            '    """Sample types."""\n\n'
            "    type Payload = int\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with infra.rope_workspace(root) as rope:
            tm.fail(
                u.Infra.plan_contract_rules(rope, {consumer: source}, (rule,)),
                has="conflicts with",
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_type_alias_annotation_moves_and_keeps_reader_working(
        tmp_path: Path,
    ) -> None:
        """A PEP 613 TypeAlias annotation is rewritten to family t."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        origin = package / "_models" / "sample.py"
        origin.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "from collections.abc import Callable\n"
            "from typing import TypeAlias\n\n"
            "type _Factory: TypeAlias = Callable[[], str]\n"
        )
        # Use the PEP 613 spelling.
        source = source.replace(
            "type _Factory: TypeAlias = Callable[[], str]",
            "_Factory: TypeAlias = Callable[[], str]",
        )
        origin.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, {origin: source}, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        target = package / "_typings" / "sample.py"
        tm.that(target in by_path, eq=True)
        tm.that(
            by_path[target].updated_source,
            contains="type Factory = Callable[[], str]",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_self_referential_alias_renames_its_value(tmp_path: Path) -> None:
        """A recursive alias moves with its private self-reference renamed."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        origin = package / "_models" / "sample.py"
        origin.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "type _Json = dict[str, _Json]\n"
            '"""JSON object value."""\n\n\n'
            "class FlextTestProjectModelsSample:\n"
            '    """Sample model."""\n\n'
            "    value: _Json\n"
        )
        origin.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, {origin: source}, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        target = package / "_typings" / "sample.py"
        tm.that(by_path[target].updated_source, contains="type Json = dict[str, Json]")
        tm.that(
            by_path[target].updated_source,
            contains='"""JSON object value."""',
        )
        tm.that(by_path[origin].updated_source, contains="value: t.Json")
        tm.that(by_path[origin].updated_source, lacks="JSON object value.")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_type_checking_only_alias_removes_empty_guard(tmp_path: Path) -> None:
        """Removing the only guarded alias never leaves an empty guard."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        origin = package / "_models" / "sample.py"
        origin.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "from typing import TYPE_CHECKING\n\n"
            "if TYPE_CHECKING:\n"
            "    from collections.abc import Callable\n\n"
            "    type _Factory = Callable[[], int]\n"
        )
        origin.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, {origin: source}, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        tm.that(
            by_path[package / "_typings" / "sample.py"].updated_source,
            contains="from collections.abc import Callable",
        )
        origin_source = by_path[origin].updated_source
        tm.that(origin_source, lacks="if TYPE_CHECKING:")
        tm.that(origin_source, lacks="TYPE_CHECKING")
        tm.that(origin_source, lacks="Callable")
        tm.that(origin_source, lacks="type _Factory")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_moved_alias_runtime_resolves_through_t(tmp_path: Path) -> None:
        """The planned destination and consumer keep the public t alias working."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        target = package / "_typings" / "sample.py"
        target.parent.mkdir(parents=True)
        (target.parent / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        target.write_text(
            "from __future__ import annotations\n\n\n"
            "class FlextTestProjectTypesSample:\n"
            '    """Sample types."""\n\n\n'
            "class UnrelatedTypes:\n"
            '    """Unrelated types."""\n\n'
            '    _Payload = "kept"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        package.joinpath("typings.py").write_text(
            "from __future__ import annotations\n\n"
            "from flext_test_project._typings.sample import "
            "FlextTestProjectTypesSample\n\n\n"
            "class FlextTestProjectTypes(FlextTestProjectTypesSample):\n"
            '    """Project types."""\n\n\n'
            "t = FlextTestProjectTypes\n"
            '__all__ = ["FlextTestProjectTypes", "t"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        package.joinpath("__init__.py").write_text(
            'from flext_test_project.typings import t\n__all__ = ["t"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        consumer = package / "_models" / "sample.py"
        consumer.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "type _Payload = str\n\n\n"
            "class FlextTestProjectModelsSample:\n"
            '    """Sample model."""\n\n'
            "    value: _Payload\n"
        )
        consumer.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(
                u.Infra.plan_contract_rules(rope, {consumer: source}, (rule,))
            )
        by_path = {edit.file_path: edit for edit in edits}
        tm.that(by_path[target].updated_source, contains="type Payload = str")
        tm.that(by_path[target].updated_source, contains='_Payload = "kept"')
        for edit in edits:
            edit.file_path.write_text(edit.updated_source, encoding=c.DEFAULT_ENCODING)
        probe = u.Tests.run_lazy_init_probe(
            "from flext_test_project import t\n"
            "from flext_test_project._models.sample import "
            "FlextTestProjectModelsSample\n"
            "print(t.Payload.__value__ is str)\n"
            "print(FlextTestProjectModelsSample.__name__)\n",
            python_paths=(str(package.parent),),
        )
        tm.that(probe, eq=["True", "FlextTestProjectModelsSample"])

    @staticmethod
    def _sources(root: Path) -> dict[Path, str]:
        """Read every Python source of a test workspace.

        Returns:
            The source text by resolved path.

        """
        return {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in root.rglob("*.py")
        }

    @staticmethod
    def _workspace_mro(tmp_path: Path) -> tuple[Path, dict[str, Path]]:
        """Seed a workspace with flext-core, flext-meltano and flext-tap-ldif.

        Returns:
            The workspace root and the loose source files by project.

        """
        root, _package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-workspace",
            package_name="flext_workspace",
        )
        names = ("flext-core", "flext-meltano", "flext-tap-ldif")
        for name in names:
            u.Tests.mk_project(
                root,
                name,
                pyproject=f'[project]\nname = "{name}"\nversion = "0.1.0"\n',
                with_src=True,
            )
        core_typings = root / "flext-core" / "src" / "flext_core" / "_typings"
        core_typings.mkdir(parents=True)
        (core_typings / "__init__.py").write_text(
            "# AUTO-GENERATED FILE — Regenerate with: make check\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (core_typings / "base.py").write_text(
            "from __future__ import annotations\n\n\n"
            "class FlextCoreTypesBase:\n"
            '    """Core base types."""\n',
            encoding=c.DEFAULT_ENCODING,
        )
        core_t = root / "flext-core" / "src" / "flext_core" / "typings.py"
        core_t.write_text(
            "# AUTO-GENERATED FILE — Regenerate with: make check\n"
            "from __future__ import annotations\n\n"
            "from flext_core._typings import FlextCoreTypesBase\n\n\n"
            "class FlextCoreTypes(FlextCoreTypesBase):\n"
            '    """Core types."""\n\n\n'
            "t = FlextCoreTypes\n"
            '__all__ = ["FlextCoreTypes", "t"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (core_t.parent / "__init__.py").write_text(
            "from flext_core.typings import FlextCoreTypes\n"
            '__all__ = ["FlextCoreTypes"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        meltano_t = root / "flext-meltano" / "src" / "flext_meltano" / "typings.py"
        meltano_t.write_text(
            "from __future__ import annotations\n\n"
            "from flext_core import FlextCoreTypes\n\n\n"
            "class FlextMeltanoTypes(FlextCoreTypes):\n"
            '    """Meltano types."""\n\n\n'
            "t = FlextMeltanoTypes\n"
            '__all__ = ["FlextMeltanoTypes", "t"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (meltano_t.parent / "__init__.py").write_text(
            "from flext_meltano.typings import FlextMeltanoTypes\n"
            '__all__ = ["FlextMeltanoTypes"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        tap_t = root / "flext-tap-ldif" / "src" / "flext_tap_ldif" / "typings.py"
        tap_t.write_text(
            "from __future__ import annotations\n\n"
            "from flext_meltano import FlextMeltanoTypes\n\n\n"
            "class FlextTapLdifTypes(FlextMeltanoTypes):\n"
            '    """Tap LDIF types."""\n\n\n'
            "t = FlextTapLdifTypes\n"
            '__all__ = ["FlextTapLdifTypes", "t"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (tap_t.parent / "__init__.py").write_text(
            "from flext_tap_ldif.typings import FlextTapLdifTypes\n"
            '__all__ = ["FlextTapLdifTypes"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.declare_workspace_projects(root, names)
        loose = {
            "flext-core": (
                root / "flext-core" / "src" / "flext_core" / "_models" / "shared.py"
            ),
            "flext-meltano": (
                root
                / "flext-meltano"
                / "src"
                / "flext_meltano"
                / "_models"
                / "shared.py"
            ),
            "flext-tap-ldif": (
                root
                / "flext-tap-ldif"
                / "src"
                / "flext_tap_ldif"
                / "_models"
                / "shared.py"
            ),
        }
        for path in loose.values():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                "from __future__ import annotations\n\n"
                "type _Shared = str\n\n\n"
                "class Model:\n"
                '    """Consumer model."""\n\n'
                "    value: _Shared\n",
                encoding=c.DEFAULT_ENCODING,
            )
        for project_dir in (root, *(root / name for name in names)):
            u.Tests.git_bootstrap(project_dir, ("add", "-A"))
        return root, loose

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_mro_reuses_ancestor_and_removes_descendants(
        tmp_path: Path,
    ) -> None:
        """The highest MRO owner wins across flext-packages in a workspace."""
        root, loose = TestsFlextInfraFamilyDeclarationTypings._workspace_mro(tmp_path)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        sources = TestsFlextInfraFamilyDeclarationTypings._sources(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, sources, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        target = root / "flext-core" / "src" / "flext_core" / "_typings" / "base.py"
        tm.that(target in by_path, eq=True)
        tm.that(by_path[target].updated_source, contains="type Shared = str")
        for project, path in loose.items():
            tm.that(by_path[path].updated_source, contains="value: t.Shared")
            tm.that(by_path[path].updated_source, lacks="type _Shared")
            tm.that(
                by_path[path].updated_source,
                contains=f"from {project.replace('-', '_')} import t",
            )
        tm.that(
            tuple(path for path in by_path if path.parent.name == "_typings"),
            eq=(target,),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_mro_removes_existing_descendant_owner_with_imports(
        tmp_path: Path,
    ) -> None:
        """An ancestor declaration removes a descendant t duplicate and import."""
        root, loose = TestsFlextInfraFamilyDeclarationTypings._workspace_mro(tmp_path)
        for loose_path in loose.values():
            loose_path.write_text(
                "from __future__ import annotations\n\n"
                "from typing import TypeVar\n\n"
                "_Shared = TypeVar('_Shared')\n\n\n"
                "class Model:\n"
                '    """Consumer model."""\n\n'
                "    value: _Shared\n",
                encoding=c.DEFAULT_ENCODING,
            )
        meltano_base = (
            root / "flext-meltano" / "src" / "flext_meltano" / "_typings" / "base.py"
        )
        meltano_base.parent.mkdir(parents=True)
        meltano_base.write_text(
            "from __future__ import annotations\n\n"
            "from typing import TypeVar\n\n\n"
            "class FlextMeltanoTypesBase:\n"
            '    """Meltano base types."""\n\n'
            "    Shared = TypeVar('Shared')\n",
            encoding=c.DEFAULT_ENCODING,
        )
        meltano_t = root / "flext-meltano" / "src" / "flext_meltano" / "typings.py"
        meltano_t.write_text(
            "from __future__ import annotations\n\n"
            "from flext_core import FlextCoreTypes\n"
            "from flext_meltano._typings.base import FlextMeltanoTypesBase\n\n\n"
            "class FlextMeltanoTypes(FlextCoreTypes, FlextMeltanoTypesBase):\n"
            '    """Meltano types."""\n\n\n'
            "t = FlextMeltanoTypes\n"
            '__all__ = ["FlextMeltanoTypes", "t"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        sources = TestsFlextInfraFamilyDeclarationTypings._sources(root)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, sources, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        tm.that(by_path[meltano_base].updated_source, lacks="Shared")
        tm.that(by_path[meltano_base].updated_source, lacks="TypeVar")
        core_target = (
            root / "flext-core" / "src" / "flext_core" / "_typings" / "base.py"
        )
        tm.that(
            by_path[core_target].updated_source,
            contains="Shared = TypeVar('Shared')",
        )
        tm.that(loose["flext-tap-ldif"] in by_path, eq=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_mro_conflict_is_refused(tmp_path: Path) -> None:
        """A descendant redeclaring the same public name with another body fails."""
        root, loose = TestsFlextInfraFamilyDeclarationTypings._workspace_mro(tmp_path)
        meltano = loose["flext-meltano"]
        meltano.write_text(
            meltano.read_text(encoding=c.DEFAULT_ENCODING).replace(
                "type _Shared = str",
                "type _Shared = int",
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        sources = TestsFlextInfraFamilyDeclarationTypings._sources(root)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            tm.fail(
                u.Infra.plan_contract_rules(rope, sources, (rule,)),
                has="conflicts with",
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_type_checking_imports_stay_guarded_in_family_t(
        tmp_path: Path,
    ) -> None:
        """Own-package imports move under TYPE_CHECKING, never as a runtime cycle."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        origin = package / "_utilities" / "_git" / "semantic_lane.py"
        origin.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "from typing import TYPE_CHECKING\n\n"
            "if TYPE_CHECKING:\n"
            "    from collections.abc import Callable, Mapping\n\n"
            "    from flext_test_project import p\n\n"
            "type _Replay = Mapping[str, Callable[[bytes], p.Result[bytes]]]\n\n\n"
            "class FlextTestProjectUtilitiesGitSemanticLane:\n"
            '    """Semantic lane."""\n\n'
            "    replay: _Replay\n"
        )
        origin.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, {origin: source}, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        target = package / "_typings" / "semantic_lane.py"
        target_source = by_path[target].updated_source
        tm.that(
            target_source,
            contains="from collections.abc import Callable, Mapping",
        )
        tm.that(
            target_source,
            contains="if TYPE_CHECKING:\n    from flext_test_project import p",
        )
        tm.that(target_source, contains="from typing import TYPE_CHECKING")
        tm.that(target_source, contains="type Replay =")
        origin_source = by_path[origin].updated_source
        tm.that(origin_source, contains="replay: t.Replay")
        tm.that(origin_source, contains="from flext_test_project import t")
        tm.that(origin_source, lacks="from flext_test_project import p")
        tm.that(origin_source, lacks="TYPE_CHECKING")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_generated_loose_declaration_reports_generator_defect(
        tmp_path: Path,
    ) -> None:
        """A loose declaration in an AUTO-GENERATED file is never skipped."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        generated = package / "legacy.py"
        generated.write_text(
            "# AUTO-GENERATED FILE — Regenerate with: make check\n"
            "from __future__ import annotations\n\n"
            "type Loose = str\n",
            encoding=c.DEFAULT_ENCODING,
        )
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            tm.fail(
                u.Infra.plan_contract_rules(
                    rope,
                    {generated: generated.read_text(encoding=c.DEFAULT_ENCODING)},
                    (rule,),
                ),
                has="fix its generator",
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_installed_t_ancestor_owner_is_found(tmp_path: Path) -> None:
        """An inherited alias from an installed FLEXT t is reused, not shadowed."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        package.joinpath("typings.py").write_text(
            "from __future__ import annotations\n\n"
            "from flext_core import FlextTypes\n\n\n"
            "class FlextTestProjectTypes(FlextTypes):\n"
            '    """Project types."""\n\n\n'
            "t = FlextTestProjectTypes\n"
            '__all__ = ["FlextTestProjectTypes", "t"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        origin = package / "_models" / "loose.py"
        origin.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "type JsonValue = pydantic.JsonValue\n\n\n"
            "class Model:\n"
            '    """Model using the inherited alias."""\n\n'
            "    value: JsonValue\n"
        )
        origin.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, {origin: source}, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        tm.that(package / "_typings" / "loose.py" in by_path, eq=False)
        tm.that(by_path[origin].updated_source, contains="value: t.JsonValue")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_guarded_imports_merge_into_one_type_checking_block(
        tmp_path: Path,
    ) -> None:
        """Two moved aliases needing guarded imports produce one deduplicated block."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        origin = package / "_models" / "sample.py"
        origin.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "from typing import TYPE_CHECKING, TypeVar\n\n"
            "if TYPE_CHECKING:\n"
            "    from flext_test_project import e, p\n\n"
            "type _First = p.One\n"
            "type _Second = e.Two\n"
            "_T = TypeVar('_T')\n\n\n"
            "class Model:\n"
            '    """Sample model."""\n\n'
            "    first: _First\n"
            "    second: _Second\n"
            "    generic: _T\n"
        )
        origin.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, {origin: source}, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        target = package / "_typings" / "sample.py"
        target_source = by_path[target].updated_source
        tm.that(target_source.count("if TYPE_CHECKING:"), eq=1)
        tm.that(target_source.count("from typing import"), eq=1)
        tm.that(target_source, contains="TYPE_CHECKING, TypeVar")
        tm.that(
            target_source,
            contains="from flext_test_project import e, p",
        )
        tm.that(target_source, lacks="pass")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_origin_moves_t_to_top_level_without_duplicate_or_empty_guard(
        tmp_path: Path,
    ) -> None:
        """A needed t binding becomes a top-level import with no empty guard."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        origin = package / "_models" / "sample.py"
        origin.parent.mkdir(parents=True)
        source = (
            "from __future__ import annotations\n\n"
            "from typing import TYPE_CHECKING\n\n"
            "if TYPE_CHECKING:\n"
            "    from flext_test_project import t\n\n"
            "type _Alias = t.JsonValue\n\n\n"
            "class Model:\n"
            '    """Sample model."""\n\n'
            "    value: _Alias\n"
        )
        origin.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(u.Infra.plan_contract_rules(rope, {origin: source}, (rule,)))
        by_path = {edit.file_path: edit for edit in edits}
        origin_source = by_path[origin].updated_source
        tm.that(origin_source.count("from flext_test_project import t"), eq=1)
        tm.that(origin_source, contains="from flext_test_project import t\n")
        tm.that(origin_source, lacks="if TYPE_CHECKING:")
        tm.that(origin_source, lacks="TYPE_CHECKING")
        tm.that(origin_source, contains="value: t.Alias")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_valid_typing_forms_are_not_findings(tmp_path: Path) -> None:
        """Class-local and value bindings are outside the loose-declaration law."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        source_file = package / "consumer.py"
        source = (
            "from __future__ import annotations\n\n"
            "from typing import TypeAlias, TypeVar\n\n"
            "VALUE: int = 1\n"
            "NoValue: TypeAlias\n"
            "result = factory('T')\n\n\n"
            "class Consumer:\n"
            "    type Inner = int\n"
            "    Alias: TypeAlias = str\n"
            "    T = TypeVar('T')\n\n"
            "    @staticmethod\n"
            "    def local() -> type[Inner]:\n"
            "        T = TypeVar('T')\n"
            "        return Inner\n"
        )
        source_file.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = TestsFlextInfraFamilyDeclarationTypings._rule(root)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(
                u.Infra.plan_contract_rules(rope, {source_file: source}, (rule,))
            )
        tm.that(edits, empty=True)
