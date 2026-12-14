"""Public planning contracts for immutable Rope family flattening.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import infra
from tests import c, tm, u

if TYPE_CHECKING:
    from pathlib import Path


@dataclasses.dataclass(frozen=True)
class ComposedFacadeFixture:
    """The seeded wrapper, composed facade, consumer, and their sources."""

    root: Path
    path: Path
    facade_path: Path
    consumer: Path
    source: str
    facade: str
    references: str
    project: str


@dataclasses.dataclass(frozen=True)
class WrapperFamilyFixture:
    """The seeded wrapper family and every source its consumers declare."""

    root: Path
    path: Path
    consumer: Path
    homonym: Path
    source: str
    references: str
    unrelated: str


class TestsFlextInfraFamilyFlatten:
    """Exercise the real module graph, not mocked semantic identities."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_source_family_uses_ancestry_without_electing_external_homonyms(
        tmp_path: Path,
    ) -> None:
        """All registered families share one boundary-aware source classification."""
        for letter, family in u.Infra.facade_families().items():
            source = tmp_path / family.directory / "domain" / "payload.py"
            tm.that(
                u.Infra.facade_family_of_source(source.relative_to(tmp_path)),
                eq=letter,
            )
            helper = tmp_path / "helpers" / f"{family.module}_payload.py"
            tm.that(
                u.Infra.facade_family_of_source(helper.relative_to(tmp_path)),
                none=True,
            )
            root = tmp_path / family.directory / "repository"
            external = root / "helpers" / "payload.py"
            tm.that(
                u.Infra.facade_family_of_source(external.relative_to(root)),
                none=True,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_duplicate_facade_namespace_uses_declared_inherited_owner(
        tmp_path: Path,
    ) -> None:
        """Consolidate consumers without publishing or altering a homonym."""
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        tier = root / "tests"
        tier.mkdir()
        (tier / "__init__.py").write_text(
            "from tests.utilities import u\n", encoding="utf-8"
        )
        directory = (
            tier / u.Infra.facade_family_declared_by(c.Infra.UTILITIES_PY).directory
        )
        directory.mkdir()
        (directory / "__init__.py").write_text("", encoding="utf-8")
        declaration = directory / "support.py"
        declaration.write_text(
            "class Support:\n    pass\n\n__all__ = ['Support']\n",
            encoding="utf-8",
        )
        owner = f"Tests{u.derive_class_stem(root.name)}Utilities"
        path = tier / "utilities.py"
        path.write_text(
            "import tests._utilities.support\n\n"
            f"class {owner}:\n"
            "    class Support:\n"
            "        class Entity:\n"
            "            VALUE = 'payload'\n"
            "    class Tests(tests._utilities.support.Support):\n"
            "        pass\n\n"
            f"u = {owner}\n__all__ = ['{owner}', 'u']\n",
            encoding="utf-8",
        )
        consumer = tier / "consumer.py"
        consumer.write_text(
            "from tests import c, r, u\n\n"
            "class Consumer(u.Support):\n    pass\n"
            "VALUE = u.Support.Entity.VALUE\n",
            encoding="utf-8",
        )
        sources = {
            item: item.read_text(encoding="utf-8")
            for item in (path, declaration, consumer, tier / "__init__.py")
        }
        with infra.rope_workspace(root) as rope:
            result = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources=sources,
            )
            tm.ok(result)
            proposed = dict(sources)
            proposed.update({
                edit.file_path: edit.updated_source for edit in result.value
            })
            tm.that(proposed[consumer], has="class Consumer(u.Tests):")
            # The moved single wrapper then follows the family flatten law.
            tm.that(proposed[consumer], has="VALUE = u.Tests.EntityVALUE")
            tm.that(proposed[declaration], has="EntityVALUE = 'payload'")
            tm.that(proposed[path], lacks="class Support:")
        for item, original in sources.items():
            tm.that(item.read_text(encoding="utf-8"), eq=original)

    @staticmethod
    def _seed_wrapper_family(
        tmp_path: Path,
        *,
        collision: bool,
        subdirectory: str,
    ) -> WrapperFamilyFixture:
        """Seed the wrapper family, its consumers, and one unrelated homonym.

        Imports and MRO must resolve the proposed wrapper, not its disk name.

        Returns:
            The seeded wrapper family fixture.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        directory = u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        family = package / directory
        family.mkdir()
        (family / "__init__.py").write_text("", encoding="utf-8")
        for component in subdirectory.split("/") if subdirectory else ():
            family /= component
            family.mkdir()
            (family / "__init__.py").write_text("", encoding="utf-8")
        path = family / "payload.py"
        owner = f"{u.derive_class_stem(root.name)}ModelsPayload"
        parent = package / "entities.py"
        parent.write_text("class Parent:\n    Entity = 'inherited'\n", encoding="utf-8")
        inheritance = "(Parent)" if collision else ""
        source = (
            "from enum import Enum\n"
            f"from {package.name}.entities import Parent\n\n"
            f"class {owner}{inheritance}:\n"
            "    class Wrapper:\n"
            "        class Entity(Enum):\n"
            "            VALUE = 'member'\n"
            "        TEXT = '''first\n        literal indentation\n        last'''\n"
            f"\n__all__ = ['{owner}']\n"
        )
        path.write_text(source, encoding="utf-8")
        consumer = package / "consumer.py"
        module = ".".join(path.relative_to(package).with_suffix("").parts)
        references = (
            f"from {package.name}.{module} import {owner} as Part\n\n"
            "class Public(Part):\n"
            "    TEXT = Part.Wrapper.TEXT\n\n"
            "    @staticmethod\n"
            "    def value() -> str:\n"
            "        return Public.Wrapper.Entity.VALUE\n"
        )
        consumer.write_text(references, encoding="utf-8")
        homonym = package / "unrelated.py"
        unrelated = (
            "class Other:\n    class Wrapper:\n        TEXT = 'unrelated'\n"
            "    VALUE = Wrapper.TEXT\n"
        )
        homonym.write_text(unrelated, encoding="utf-8")
        return WrapperFamilyFixture(
            root=root,
            path=path,
            consumer=consumer,
            homonym=homonym,
            source=source,
            references=references,
            unrelated=unrelated,
        )

    @staticmethod
    def _seed_composed_facade(
        tmp_path: Path,
    ) -> ComposedFacadeFixture:
        """Seed the nested wrapper, its composed facade, and one consumer.

        Returns:
            The composed facade fixture.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        directory = u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        family = package / directory
        family.mkdir()
        (family / "__init__.py").write_text("", encoding="utf-8")
        path = family / "payload.py"
        owner = f"{u.derive_class_stem(root.name)}ModelsPayload"
        source = (
            f"class {owner}:\n"
            "    class VerbReceipt:\n"
            "        class Stage:\n"
            "            pass\n"
            "        class Report:\n"
            "            pass\n"
            f"\n__all__ = ['{owner}']\n"
        )
        path.write_text(source, encoding="utf-8")
        facade_name = f"{u.derive_class_stem(root.name)}Models"
        project = u.derive_class_stem(root.name)
        facade = (
            f"from {package.name}.{directory}.payload import {owner}\n\n"
            f"class {facade_name}:\n"
            f"    class {project}({owner}):\n"
            "        pass\n\n"
            f"m = {facade_name}\n"
            f"__all__ = ['{facade_name}', 'm']\n"
        )
        facade_path = package / "models.py"
        facade_path.write_text(facade, encoding="utf-8")
        consumer = package / "consumer.py"
        references = (
            "from __future__ import annotations\n"
            f"from {package.name} import m\n\n"
            f"def render() -> p.{project}.VerbReceipt.Stage:\n"
            f"    return m.{project}.VerbReceipt.Stage()\n"
        )
        consumer.write_text(references, encoding="utf-8")
        return ComposedFacadeFixture(
            root=root,
            path=path,
            facade_path=facade_path,
            consumer=consumer,
            source=source,
            facade=facade,
            references=references,
            project=project,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("collision", [False, True])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "subdirectory", ["", "domain", "domain/split"]
    )
    def test_snapshot_rewrites_alias_and_inherited_consumers_without_effects(
        tmp_path: Path,
        subdirectory: str,
        *,
        collision: bool,
    ) -> None:
        """Test snapshot rewrites alias and inherited consumers without effects."""
        fixture = TestsFlextInfraFamilyFlatten._seed_wrapper_family(
            tmp_path,
            collision=collision,
            subdirectory=subdirectory,
        )
        root = fixture.root
        path = fixture.path
        consumer = fixture.consumer
        homonym = fixture.homonym
        unrelated = fixture.unrelated
        sources = {
            path: fixture.source,
            consumer: fixture.references,
            homonym: unrelated,
        }
        # Imports and MRO must resolve the proposed wrapper, not its disk name.
        sources[path] = fixture.source.replace("class Wrapper:", "class Grouping:")
        sources[consumer] = fixture.references.replace(".Wrapper.", ".Grouping.")
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources=sources,
            )
            tm.ok(planned)
            proposed = dict(sources)
            proposed.update({
                edit.file_path: edit.updated_source for edit in planned.value
            })
            expected_member = "GroupingEntity"
            tm.that(proposed[path], has=f"    class {expected_member}(Enum):")
            tm.that(
                proposed[path],
                has="'''first\n        literal indentation\n        last'''",
            )
            tm.that(proposed[consumer], has=f"return Public.{expected_member}.VALUE")
            tm.that(proposed[consumer], has="TEXT = Part.GroupingTEXT")
            tm.that(proposed[homonym], eq=unrelated)
            remaining = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources=proposed,
            )
            tm.ok(remaining)
            tm.that(remaining.value, empty=True)
        for file_path, original in {
            path: fixture.source,
            consumer: fixture.references,
            homonym: unrelated,
        }.items():
            tm.that(file_path.read_text(encoding="utf-8"), eq=original)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "entity",
        [
            "class Entity(Enum):\n        VALUE = 'one'",
            "class Entity:\n        def value(self) -> int:\n            return 1",
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "subdirectory", ["", "domain", "domain/split"]
    )
    def test_entity_classes_are_not_namespace_wrappers(
        tmp_path: Path,
        entity: str,
        subdirectory: str,
    ) -> None:
        """Test entity classes are not namespace wrappers."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        family = (
            package / u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        )
        family.mkdir()
        (family / "__init__.py").write_text("", encoding="utf-8")
        for component in subdirectory.split("/") if subdirectory else ():
            family /= component
            family.mkdir()
            (family / "__init__.py").write_text("", encoding="utf-8")
        path = family / "payload.py"
        owner = f"{u.derive_class_stem(root.name)}ModelsPayload"
        source = (
            f"from enum import Enum\nclass {owner}:\n    {entity}\n\n"
            f"__all__ = ['{owner}']\n"
        )
        path.write_text(source, encoding="utf-8")
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources={path: source},
            )
        tm.ok(planned)
        tm.that(planned.value, empty=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "reference",
        [
            "ALIAS = Wrapper",
            "different_name = Wrapper",
            "first = Wrapper\n    second = first",
            "instance = Wrapper()",
            'alias: "Wrapper"',
        ],
    )
    def test_wrapper_used_as_an_entity_is_preserved_without_edits(
        tmp_path: Path,
        reference: str,
    ) -> None:
        """Test wrapper used as an entity is preserved without edits."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        directory = u.Infra.facade_family_declared_by(c.Infra.CONSTANTS_PY).directory
        family = package / directory
        family.mkdir()
        (family / "__init__.py").write_text("", encoding="utf-8")
        path = family / "payload.py"
        owner = f"{u.derive_class_stem(root.name)}ConstantsPayload"
        source = (
            f"class {owner}:\n    class Wrapper:\n        VALUE = 1\n\n"
            f"    {reference}\n\n__all__ = ['{owner}']\n"
        )
        path.write_text(source, encoding="utf-8")
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources={path: source},
            )
        tm.ok(planned)
        tm.that(planned.value, empty=True)
        tm.that(path.read_text(encoding="utf-8"), eq=source)

    @staticmethod
    def _seed_docstring_wrapper_fixture(
        root: Path,
        package: Path,
    ) -> tuple[Path, Path, str, str]:
        """Seed the models payload wrapper and its aliased consumer.

        Returns:
            The payload path, the consumer path, and both sources.

        """
        directory = u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        family = package / directory
        family.mkdir()
        (family / c.Infra.INIT_PY).write_text("", encoding="utf-8")
        path = family / "payload.py"
        owner = f"{u.derive_class_stem(root.name)}ModelsPayload"
        source = (
            "from enum import Enum\n\n"
            f"class {owner}:\n"
            '    """Owner doc."""\n'
            "    class Wrapper:\n"
            '        """Wrapper doc."""\n'
            "        class Entity(Enum):\n"
            "            VALUE = 'member'\n"
            "        type Grouped = Entity\n"
            f"\n__all__ = ['{owner}']\n"
        )
        path.write_text(source, encoding="utf-8")
        consumer = package / "consumer.py"
        references = (
            f"from {package.name}.{directory}.payload import "
            f"{owner} as Part\n\nmember: Part.Wrapper.Grouped\n"
        )
        consumer.write_text(references, encoding="utf-8")
        return path, consumer, source, references

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_flatten_removes_wrapper_docstring_and_promotes_alias_member(
        tmp_path: Path,
    ) -> None:
        """Test flatten removes wrapper docstring and promotes alias member."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path, consumer, source, references = (
            TestsFlextInfraFamilyFlatten._seed_docstring_wrapper_fixture(
                root,
                package,
            )
        )
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources={path: source, consumer: references},
            )
        tm.ok(planned)
        flattened = {path: source, consumer: references}
        flattened.update({
            edit.file_path: edit.updated_source for edit in planned.value
        })
        tm.that(flattened[path], has='"""Owner doc."""')
        tm.that(flattened[path], has="type WrapperGrouped = WrapperEntity")
        tm.that(flattened[consumer], has="member: Part.WrapperGrouped")
        tm.that(flattened[path], lacks='"""Wrapper doc."""')

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_composed_facade_keeps_the_wrapper_callers_still_use(
        tmp_path: Path,
    ) -> None:
        """A facade alias that still names the wrapper is not flattened away."""
        fixture = TestsFlextInfraFamilyFlatten._seed_composed_facade(tmp_path)
        root = fixture.root
        path = fixture.path
        consumer = fixture.consumer
        references = fixture.references
        project = fixture.project
        sources = {
            path: fixture.source,
            fixture.facade_path: fixture.facade,
            consumer: references,
        }
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources=sources,
            )
        tm.ok(planned)
        updated = dict(sources)
        updated.update({edit.file_path: edit.updated_source for edit in planned.value})
        tm.that(updated[path], has="class VerbReceipt:")
        tm.that(updated[consumer], has=f"m.{project}.VerbReceipt.Stage")
        tm.that(consumer.read_text(encoding="utf-8"), eq=references)
