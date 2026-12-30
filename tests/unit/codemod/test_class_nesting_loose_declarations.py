"""Class nesting nests loose Protocol and model declarations under one owner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, config, infra, tm, u

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraClassNestingLooseDeclarations:
    """Loose protocols and models become nested declarations of their module owner."""

    @staticmethod
    def _family_module(
        tmp_path: Path, family_file: str, stem: str, source: str
    ) -> tuple[Path, Path, str]:
        """Write one module into the elected private family of a fresh workspace.

        Returns:
            The repository root, the written module path and the derived owner.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        family = u.Infra.facade_family_declared_by(family_file)
        directory = package / family.directory
        tm.ok(u.Cli.ensure_dir(directory))
        tm.ok(u.Cli.atomic_write_text_file(directory / "__init__.py", ""))
        module = directory / f"{stem}.py"
        owner = (
            f"{u.derive_class_stem(root.name)}"
            f"{family.suffix}{u.derive_class_stem(stem)}"
        )
        source = source.replace("{owner}", owner)
        tm.ok(u.Cli.atomic_write_text_file(module, source))
        return root, module, owner

    @staticmethod
    def _plan(root: Path, sources: dict[Path, str]) -> tuple[dict[Path, str], object]:
        """Plan class nesting and replan its result.

        Returns:
            The planned sources and the replanned residue.

        """
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                    rope_workspace=rope,
                    sources=sources,
                ),
            )
            updated = dict(sources)
            updated.update((edit.file_path, edit.updated_source) for edit in planned)
            replanned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources=updated,
            )
        residue = (
            replanned.error or ""
            if replanned.failure
            else {edit.file_path: edit.updated_source for edit in replanned.value}
        )
        return updated, residue

    @staticmethod
    def _assert_definition_time_clean(module: Path, source: str) -> None:
        """Prove the planned source compiles and has no definition-time NameError."""
        compile(source, str(module), "exec")
        tm.that(u.Infra.definition_time_name_errors(source), eq=())

    def test_loose_model_base_nests_under_family_namespace(
        self, tmp_path: Path
    ) -> None:
        """A top-level model base beside a family namespace moves inside it."""
        source = (
            '"""Report models."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_core import m\n\n\n"
            "class _Normalized(m.FrozenModel):\n"
            '    """Frozen base."""\n\n\n'
            "class {owner}:\n"
            '    """Report family."""\n\n'
            "    class ReportItem(_Normalized):\n"
            '        """One item."""\n\n'
            "        item: str\n\n\n"
            '__all__: list[str] = ["{owner}"]\n'
        )
        root, module, owner = self._family_module(
            tmp_path, c.Infra.MODELS_PY, "report", source
        )
        updated, residue = self._plan(root, {module: source.replace("{owner}", owner)})
        nested = updated[module]
        tm.that(nested, has=f"class {owner}:")
        tm.that(nested, has="    class _Normalized(m.FrozenModel):")
        tm.that(nested, has="    class ReportItem(_Normalized):")
        self._assert_definition_time_clean(module, nested)
        tm.that(residue, eq={})

    def test_loose_protocol_nests_under_family_namespace(self, tmp_path: Path) -> None:
        """A top-level Protocol beside a family namespace moves inside it."""
        source = (
            '"""Report protocols."""\n\n'
            "from __future__ import annotations\n\n"
            "from typing import Protocol, runtime_checkable\n\n\n"
            "class _Marker(Protocol):\n"
            '    """Marker protocol."""\n\n'
            "    value: int\n\n\n"
            "class {owner}:\n"
            '    """Protocol family."""\n\n'
            "    @runtime_checkable\n"
            "    class Item(_Marker, Protocol):\n"
            '        """Item protocol."""\n\n\n'
            '__all__: list[str] = ["{owner}"]\n'
        )
        root, module, owner = self._family_module(
            tmp_path, c.Infra.PROTOCOLS_PY, "report", source
        )
        updated, residue = self._plan(root, {module: source.replace("{owner}", owner)})
        nested = updated[module]
        tm.that(nested, has=f"class {owner}:")
        tm.that(nested, has="    class _Marker(Protocol):")
        tm.that(nested, has="    class Item(_Marker, Protocol):")
        self._assert_definition_time_clean(module, nested)
        tm.that(residue, eq={})

    def test_loose_protocol_with_functions_creates_family_owner(
        self, tmp_path: Path
    ) -> None:
        """A loose Protocol and helpers become members of their derived family owner."""
        source = (
            '"""Runtime helpers."""\n\n'
            "from __future__ import annotations\n\n"
            "from typing import Protocol\n\n\n"
            "class SpawnOptions(Protocol):\n"
            '    """Resolved options."""\n\n'
            "    capture: bool\n\n\n"
            "def spawn(options: SpawnOptions) -> bool:\n"
            '    """Read the capture flag."""\n'
            "    return options.capture\n\n\n"
            '__all__: list[str] = ["SpawnOptions", "spawn"]\n'
        )
        root, module, owner = self._family_module(
            tmp_path, c.Infra.UTILITIES_PY, "runtime", source
        )
        updated, residue = self._plan(root, {module: source})
        nested = updated[module]
        tm.that(nested, has=f"class {owner}:")
        tm.that(nested, has="    class SpawnOptions(Protocol):")
        tm.that(nested, has="    @staticmethod\n    def spawn(")
        tm.that(nested, has=f"options: {owner}.SpawnOptions")
        self._assert_definition_time_clean(module, nested)
        tm.that(residue, eq={})

    def test_single_loose_model_in_family_subdirectory_wraps(
        self, tmp_path: Path
    ) -> None:
        """A sole top-level model in a nested family directory gets its namespace."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        family = (
            package / u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        )
        directory = family / "_project_metadata"
        tm.ok(u.Cli.ensure_dir(directory))
        tm.ok(u.Cli.atomic_write_text_file(directory / "__init__.py", ""))
        module = directory / "contract.py"
        owner = (
            f"{u.derive_class_stem(root.name)}"
            f"{u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).suffix}Contract"
        )
        source = (
            '"""Project metadata model parts."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_core._models import FlextModelsPydantic\n\n\n"
            f"class {owner}(FlextModelsPydantic.BaseModel):\n"
            '    """Frozen declaration base."""\n\n'
            "    model_config = FlextModelsPydantic.ConfigDict(frozen=True)\n\n\n"
            f'__all__: list[str] = ["{owner}"]\n'
        )
        tm.ok(u.Cli.atomic_write_text_file(module, source))
        updated, residue = self._plan(root, {module: source})
        nested = updated[module]
        tm.that(nested, has=f"class {owner}:")
        tm.that(
            nested,
            has=f"    class {owner}(FlextModelsPydantic.BaseModel):",
        )
        self._assert_definition_time_clean(module, nested)
        tm.that(residue, eq={})

    def test_shared_test_helper_module_derives_test_owner(self, tmp_path: Path) -> None:
        """A non-collected test helper nests its classes under a derived owner."""
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        directory = root / c.Infra.DIR_TESTS
        tm.ok(u.Cli.ensure_dir(directory))
        tm.ok(u.Cli.atomic_write_text_file(directory / "__init__.py", ""))
        path = directory / "_result_scenarios.py"
        source = (
            '"""Shared test scenarios."""\n\n'
            "from __future__ import annotations\n\n"
            "from enum import StrEnum\n\n"
            "from flext_core import m\n\n\n"
            "class TestsScenarioKind(StrEnum):\n"
            '    """Scenario kind."""\n\n'
            '    BASIC = "basic"\n\n\n'
            "class ScenarioPayload(m.BaseModel):\n"
            '    """Scenario payload."""\n\n'
            "    value: int\n\n\n"
            "SCENARIOS = (ScenarioPayload(value=1),)\n"
        )
        tm.ok(u.Cli.atomic_write_text_file(path, source))
        updated, residue = self._plan(root, {path: source})
        nested = updated[path]
        owner = f"Tests{u.derive_class_stem(root.name)}ResultScenarios"
        tm.that(nested, has=f"class {owner}:")
        tm.that(nested, has="    class ScenarioPayload(m.BaseModel):")
        tm.that(nested, has="    class TestsScenarioKind(StrEnum):")
        tm.that(residue, eq={})

    def test_loose_model_in_test_module_nests_under_test_owner(
        self, tmp_path: Path
    ) -> None:
        """A test helper model nests under its collected test class."""
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        native = u.Infra.native_tool_settings(
            config.Infra.tooling, "pytest.ini_options"
        )
        python_files = u.Tests.strings(native["python_files"])
        python_classes = u.Tests.strings(native["python_classes"])
        project_file = root / c.PYPROJECT_FILENAME
        project_file.write_text(
            project_file.read_text(encoding=c.Infra.ENCODING_DEFAULT)
            + "\n[tool.pytest.ini_options]\n"
            + f"python_files = {list(python_files)!r}\n"
            + f"python_classes = {list(python_classes)!r}\n"
            + "python_functions = ['test_*']\n",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        directory = root / c.Infra.DIR_TESTS
        tm.ok(u.Cli.ensure_dir(directory))
        tm.ok(u.Cli.atomic_write_text_file(directory / "__init__.py", ""))
        path = directory / python_files[0].replace("*", "loose_declarations")
        source = (
            '"""Loose test declarations."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_core import m\n\n\n"
            "class TestsLooseDeclarations:\n"
            '    """Loose test owner."""\n\n'
            "    @staticmethod\n"
            "    def test_payload() -> None:\n"
            '        """Build the payload."""\n'
            "        payload = _Payload(value=3)\n"
            "        assert payload.value == 3\n\n\n"
            "class _Payload(m.BaseModel):\n"
            '    """Loose payload."""\n\n'
            "    value: int\n"
        )
        tm.ok(u.Cli.atomic_write_text_file(path, source))
        updated, residue = self._plan(root, {path: source})
        nested = updated[path]
        prefix = f"Tests{u.derive_class_stem(root.name)}"
        tm.that(nested, has=f"class {prefix}LooseDeclarationsModule:")
        tm.that(nested, has=f"    class {prefix}Payload(m.BaseModel):")
        tm.that(
            nested,
            has=f"{prefix}LooseDeclarationsModule.{prefix}Payload(value=3)",
        )
        self._assert_definition_time_clean(path, nested)
        tm.that(residue, eq={})

    def test_entity_owner_is_refused_even_with_helper(self, tmp_path: Path) -> None:
        """A model elected as the owner cannot own nested utility behavior."""
        source = (
            '"""Report models."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_core import m\n\n\n"
            "class {owner}(m.FrozenModel):\n"
            '    """Report model."""\n\n'
            "    value: int\n\n\n"
            "class Helper:\n"
            '    """Utility helper."""\n\n\n'
            '__all__: list[str] = ["{owner}", "Helper"]\n'
        )
        root, module, owner = self._family_module(
            tmp_path, c.Infra.MODELS_PY, "report", source
        )
        source = source.replace("{owner}", owner)
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources={module: source},
            )
        tm.fail(planned, has="requires canonical declaration relocation")
        tm.fail(planned, has=f"{owner}@")

    def test_inheritance_bound_namespace_stays_at_module_level(
        self, tmp_path: Path
    ) -> None:
        """Inheritance-bound siblings remain at module level when nothing else moves."""
        source = (
            '"""Helpers."""\n\n'
            "from __future__ import annotations\n\n\n"
            "class {owner}:\n"
            '    """Owner."""\n\n'
            "class Bound({owner}):\n"
            '    """Inheritance-bound sibling."""\n\n\n'
            '__all__: list[str] = ["{owner}"]\n'
        )
        root, module, owner = self._family_module(
            tmp_path, c.Infra.UTILITIES_PY, "helpers", source
        )
        source = source.replace("{owner}", owner)
        updated, residue = self._plan(root, {module: source})
        tm.that(updated[module], eq=source)
        tm.that(residue, eq={})

    def test_movable_member_referencing_inheritance_bound_class_is_refused(
        self, tmp_path: Path
    ) -> None:
        """A member reading an inheritance-bound sibling is never nested early."""
        source = (
            '"""Helpers."""\n\n'
            "from __future__ import annotations\n\n\n"
            "class {owner}:\n"
            '    """Owner."""\n\n'
            "class Bound({owner}):\n"
            '    """Inheritance-bound sibling."""\n\n'
            "class Helper:\n"
            '    """Movable helper."""\n\n'
            "    value = Bound\n\n\n"
            '__all__: list[str] = ["{owner}"]\n'
        )
        root, module, owner = self._family_module(
            tmp_path, c.Infra.UTILITIES_PY, "helpers", source
        )
        source = source.replace("{owner}", owner)
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources={module: source},
            )
        tm.fail(planned, has="definition-time dependencies pin Bound")
        tm.fail(planned, has=str(module))

    @staticmethod
    def test_plan_singleton_model_nesting_reaches_nested_family_directory(
        tmp_path: Path,
    ) -> None:
        """The singleton-model route recognizes a nested domain under _models."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        family = (
            package / u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        )
        directory = family / "_project_metadata"
        tm.ok(u.Cli.ensure_dir(directory))
        tm.ok(u.Cli.atomic_write_text_file(directory / "__init__.py", ""))
        module = directory / "contract.py"
        owner = (
            f"{u.derive_class_stem(root.name)}"
            f"{u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).suffix}Contract"
        )
        source = (
            '"""Project metadata model parts."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_core._models import FlextModelsPydantic\n\n\n"
            f"class {owner}(FlextModelsPydantic.BaseModel):\n"
            '    """Frozen declaration base."""\n\n'
            "    model_config = FlextModelsPydantic.ConfigDict(frozen=True)\n\n\n"
            f'__all__: list[str] = ["{owner}"]\n'
        )
        tm.ok(u.Cli.atomic_write_text_file(module, source))
        with infra.rope_workspace(root) as rope:
            codegen = tm.ok(u.Infra.load_codegen_inputs(root)).spec
            edits = tm.ok(
                u.Infra.plan_singleton_model_nesting(
                    rope, {module: source}, codegen, model_root=root
                )
            )
        tm.that(len(edits), eq=1)
        tm.that(
            edits[0].updated_source,
            has=f"    class {owner}(FlextModelsPydantic.BaseModel):",
        )

    def test_model_namespace_in_nested_family_directory_is_normalized(
        self, tmp_path: Path
    ) -> None:
        """A fieldless model namespace under _models/<domain>/ drops its preset base."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        family = (
            package / u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        )
        directory = family / "_project_metadata"
        tm.ok(u.Cli.ensure_dir(directory))
        tm.ok(u.Cli.atomic_write_text_file(directory / "__init__.py", ""))
        module = directory / "contract.py"
        owner = (
            f"{u.derive_class_stem(root.name)}"
            f"{u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).suffix}Contract"
        )
        source = (
            '"""Project metadata model parts."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_core import m\n\n\n"
            f"class {owner}(m.ArbitraryTypesModel):\n"
            '    """Fieldless model namespace."""\n\n'
            "    class Item(m.FrozenModel):\n"
            '        """Item."""\n\n'
            "        value: int\n\n\n"
            f'__all__: list[str] = ["{owner}"]\n'
        )
        tm.ok(u.Cli.atomic_write_text_file(module, source))
        updated, residue = self._plan(root, {module: source})
        nested = updated[module]
        tm.that(nested, has=f"class {owner}:")
        tm.that(nested, lacks="(m.ArbitraryTypesModel)")
        tm.that(nested, has="    class Item(m.FrozenModel):")
        tm.that(residue, eq={})
