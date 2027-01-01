"""Native Rope relocation of constants declared outside the c family.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from tests import FlextInfraCli, FlextInfraTestRunner, c, infra, m, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraConstantRelocation:
    """Constants move to their own domain in the c family through Rope."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("placement", ["class", "module"])
    def test_constant_outside_c_family_moves_to_its_domain(
        tmp_path: Path,
        placement: str,
    ) -> None:
        """A constant leaves its non-c module and every read reaches c."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        constants = package / c.Infra.CONSTANTS_PY
        source_path = package / "_utilities" / "sample.py"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        (source_path.parent / c.Infra.INIT_PY).write_text(
            '"""Sample utilities."""\n', encoding="utf-8"
        )
        constants.write_text(
            "from __future__ import annotations\n"
            "from typing import ClassVar\n"
            "class FlextTestProjectConstants:\n"
            '    EXISTING: ClassVar[str] = "existing"\n'
            "c = FlextTestProjectConstants\n"
            '__all__ = ["FlextTestProjectConstants", "c"]\n',
            encoding="utf-8",
        )
        (package / c.Infra.INIT_PY).write_text(
            'from .constants import c\n__all__ = ["c"]\n',
            encoding="utf-8",
        )
        source = (
            "from __future__ import annotations\n"
            "from typing import ClassVar\n\n\n"
            "class UsesToken:\n"
            '    TOKEN: ClassVar[str] = "domain-token"\n\n'
            "    @staticmethod\n"
            "    def read() -> str:\n"
            "        return UsesToken.TOKEN\n"
            if placement == "class"
            else 'TOKEN = "domain-token"\n\n\ndef read() -> str:\n    return TOKEN\n'
        )
        source_path.write_text(source, encoding="utf-8")
        sources = {
            constants: constants.read_text(encoding="utf-8"),
            package / c.Infra.INIT_PY: (package / c.Infra.INIT_PY).read_text(
                encoding="utf-8"
            ),
            source_path: source,
        }
        phase = c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                phase,
                rope_workspace=rope,
                sources=sources,
            )
        edits = tm.ok(planned)
        by_path = {edit.file_path: edit.updated_source for edit in edits}
        tm.that(source_path in by_path, truth=True)
        destination = package / "_constants" / "sample.py"
        tm.that(destination in by_path, truth=True)
        rewritten = by_path[source_path]
        tm.that(rewritten, has=f"from {package.name} import c")
        tm.that(rewritten, has="return c.TOKEN")
        tm.that(rewritten, lacks="domain-token")
        created = by_path[destination]
        tm.that(created, has="class FlextTestProjectConstantsSample:")
        tm.that(
            created,
            has='    TOKEN: ClassVar[str] = "domain-token"',
        )
        proposed = {**sources, **by_path}
        with infra.rope_workspace(root) as rope:
            remaining = u.Infra.plan_semantic_cutover(
                phase,
                rope_workspace=rope,
                sources=proposed,
            )
        tm.that(tm.ok(remaining), empty=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_constant_deduplicates_with_inherited_c_owner(
        tmp_path: Path,
    ) -> None:
        """A derived duplicate is removed and every read uses the base c owner."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        family = package / "_constants"
        family.mkdir()
        constants = package / c.Infra.CONSTANTS_PY
        source_path = package / "_utilities" / "sample.py"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        (source_path.parent / c.Infra.INIT_PY).write_text(
            '"""Sample utilities."""\n', encoding="utf-8"
        )
        (family / c.Infra.INIT_PY).write_text(
            '"""Constants family."""\n', encoding="utf-8"
        )
        base = family / "base.py"
        base.write_text(
            "from __future__ import annotations\n"
            "from typing import ClassVar\n"
            "class FlextTestProjectConstantsBase:\n"
            '    TOKEN: ClassVar[str] = "domain-token"\n',
            encoding="utf-8",
        )
        constants.write_text(
            "from __future__ import annotations\n"
            "from flext_test_project._constants.base import "
            "FlextTestProjectConstantsBase\n"
            "class FlextTestProjectConstants(FlextTestProjectConstantsBase):\n"
            "    pass\n"
            "c = FlextTestProjectConstants\n"
            '__all__ = ["FlextTestProjectConstants", "c"]\n',
            encoding="utf-8",
        )
        (package / c.Infra.INIT_PY).write_text(
            'from .constants import c\n__all__ = ["c"]\n',
            encoding="utf-8",
        )
        source = 'TOKEN = "domain-token"\n\ndef read() -> str:\n    return TOKEN\n'
        source_path.write_text(source, encoding="utf-8")
        sources = {
            family / c.Infra.INIT_PY: (family / c.Infra.INIT_PY).read_text(
                encoding="utf-8"
            ),
            base: base.read_text(encoding="utf-8"),
            constants: constants.read_text(encoding="utf-8"),
            package / c.Infra.INIT_PY: (package / c.Infra.INIT_PY).read_text(
                encoding="utf-8"
            ),
            source_path: source,
        }
        phase = c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                phase, rope_workspace=rope, sources=sources
            )
        edits = tm.ok(planned)
        by_path = {edit.file_path: edit.updated_source for edit in edits}
        tm.that(tuple(by_path), eq=(source_path,))
        tm.that(by_path[source_path], has="return c.TOKEN")
        tm.that(by_path[source_path], lacks="domain-token")
        proposed = {**sources, **by_path}
        with infra.rope_workspace(root) as rope:
            remaining = u.Infra.plan_semantic_cutover(
                phase, rope_workspace=rope, sources=proposed
            )
        tm.that(tm.ok(remaining), empty=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_existing_destination_and_cross_module_import_are_rewritten(
        tmp_path: Path,
    ) -> None:
        """An existing c part receives the constant and importers read c."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        constants = package / c.Infra.CONSTANTS_PY
        destination = package / "_constants" / "sample.py"
        destination.parent.mkdir()
        source_path = package / "_utilities" / "sample.py"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        (source_path.parent / c.Infra.INIT_PY).write_text(
            '"""Sample utilities."""\n', encoding="utf-8"
        )
        consumer = package / "consumer.py"
        constants.write_text(
            "from __future__ import annotations\n"
            "class FlextTestProjectConstants:\n"
            "    pass\n"
            "c = FlextTestProjectConstants\n"
            '__all__ = ["FlextTestProjectConstants", "c"]\n',
            encoding="utf-8",
        )
        (package / c.Infra.INIT_PY).write_text(
            'from .constants import c\n__all__ = ["c"]\n', encoding="utf-8"
        )
        destination.write_text(
            "from __future__ import annotations\n"
            "from typing import ClassVar\n"
            "class FlextTestProjectConstantsSample:\n"
            '    OTHER: ClassVar[str] = "other"\n',
            encoding="utf-8",
        )
        source_path.write_text('TOKEN = "domain-token"\n', encoding="utf-8")
        consumer.write_text(
            "from __future__ import annotations\n"
            "from flext_test_project._utilities.sample import TOKEN\n\n\n"
            "def read() -> str:\n"
            "    return TOKEN\n",
            encoding="utf-8",
        )
        sources = {
            constants: constants.read_text(encoding="utf-8"),
            package / c.Infra.INIT_PY: (package / c.Infra.INIT_PY).read_text(
                encoding="utf-8"
            ),
            destination: destination.read_text(encoding="utf-8"),
            source_path: 'TOKEN = "domain-token"\n',
            consumer: consumer.read_text(encoding="utf-8"),
        }
        phase = c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS
        with infra.rope_workspace(root) as rope:
            by_path = {
                edit.file_path: edit.updated_source
                for edit in tm.ok(
                    u.Infra.plan_semantic_cutover(
                        phase, rope_workspace=rope, sources=sources
                    )
                )
            }
        tm.that(by_path[source_path], lacks="domain-token")
        tm.that(by_path[destination], has='OTHER: ClassVar[str] = "other"')
        tm.that(
            by_path[destination],
            has='TOKEN: ClassVar[str] = "domain-token"',
        )
        tm.that(by_path[consumer], has=f"from {package.name} import c")
        tm.that(by_path[consumer], has="return c.TOKEN")
        tm.that(by_path[consumer], lacks="import TOKEN")
        with infra.rope_workspace(root) as rope:
            tm.that(
                tm.ok(
                    u.Infra.plan_semantic_cutover(
                        phase,
                        rope_workspace=rope,
                        sources={**sources, **by_path},
                    )
                ),
                empty=True,
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
    def test_mod_selector_runs_only_the_constants_family(
        tmp_path: Path,
    ) -> None:
        """The typed selector runs the constants engine in dry-run without edits."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        family = package / "_constants"
        family.mkdir()
        constants = package / c.Infra.CONSTANTS_PY
        constants.write_text(
            "from __future__ import annotations\n"
            "class FlextTestProjectConstants:\n"
            "    pass\n"
            "c = FlextTestProjectConstants\n"
            '__all__ = ["FlextTestProjectConstants", "c"]\n',
            encoding="utf-8",
        )
        (package / c.Infra.INIT_PY).write_text(
            TestsFlextInfraConstantRelocation._lazy_init(package.name),
            encoding="utf-8",
        )
        source_path = package / "_utilities" / "sample.py"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        (source_path.parent / c.Infra.INIT_PY).write_text(
            '"""Sample utilities."""\n', encoding="utf-8"
        )
        source = 'TOKEN = "domain-token"\n'
        source_path.write_text(source, encoding="utf-8")
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(root),
            "--rule",
            "constant-consumers",
            "--dry-run",
        ])
        tm.that(exit_code, ne=0)
        tm.that(source_path.read_text(encoding="utf-8"), eq=source)

    @staticmethod
    def _lazy_init(package: str) -> str:
        """Render the generated lazy initializer publishing ``c``.

        Returns:
            The initializer source.

        """
        return (
            f"{c.Infra.AUTOGEN_MARKER}\n"
            "from typing import TYPE_CHECKING\n\n"
            "from flext_core.lazy import install_lazy_exports\n\n"
            "if TYPE_CHECKING:\n"
            f"    from {package}.constants import c\n\n"
            '_LAZY_IMPORTS = {"c": ".constants"}\n'
            '__all__ = ("c",)\n'
            "install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)\n"
        )

    @staticmethod
    def _applied_consumer(tmp_path: Path, scope: str, tail: str) -> tuple[Path, Path]:
        """Declare one misplaced constant in the given scope with its c facade.

        Returns:
            The repository root and the consumer module.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        owner = f"{u.derive_class_stem(root.name)}Constants"
        header = (
            '"""Module.\n\nCopyright (c) 2026 FLEXT Team. All rights reserved.\n'
            'SPDX-License-Identifier: MIT\n"""\n\n'
        )
        sources = {
            package / c.Infra.CONSTANTS_PY: (
                f"{header}from __future__ import annotations\n\n\n"
                f"class {owner}:\n"
                '    """Project constants."""\n\n\n'
                f"c = {owner}\n"
                f'__all__ = ["{owner}", "c"]\n'
            ),
            package / c.Infra.INIT_PY: (
                TestsFlextInfraConstantRelocation._lazy_init(package.name)
            ),
        }
        if scope == c.Infra.DIR_TESTS:
            sources |= {
                root / scope / c.Infra.CONSTANTS_PY: (
                    f"{header}from __future__ import annotations\n\n"
                    f"from {package.name}.constants import {owner}\n\n\n"
                    f"class Tests{owner}({owner}):\n"
                    '    """Test constants."""\n\n\n'
                    f"c = Tests{owner}\n"
                    f'__all__ = ["Tests{owner}", "c"]\n'
                ),
                root / scope / c.Infra.INIT_PY: (
                    TestsFlextInfraConstantRelocation._lazy_init(scope)
                ),
            }
            consumer = root / scope / "sample.py"
        else:
            consumer = package / "_utilities" / "sample.py"
            sources[consumer.parent / c.Infra.INIT_PY] = header
        sources[consumer] = (
            f"{header}from __future__ import annotations\n\n"
            'TOPIC = "domain-topic"\n\n\n'
            "def read() -> str:\n"
            '    """Read the topic.\n\n'
            "    Returns:\n"
            "        The topic.\n\n"
            '    """\n'
            "    return TOPIC\n" + tail
        )
        for path, source in sources.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        return root, consumer

    @staticmethod
    def _apply_constants(root: Path) -> int:
        """Apply the constants family through the public CLI.

        Returns:
            The process exit code.

        """
        return FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(root),
            "--rule",
            "constant-consumers",
        ])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
    @FlextInfraTestRunner.nodes.mark.parametrize("scope", ["src", "tests"])
    def test_applied_consumer_reads_the_composed_facade(
        tmp_path: Path,
        scope: str,
    ) -> None:
        """The published consumer imports and reads its constant at runtime."""
        root, consumer = TestsFlextInfraConstantRelocation._applied_consumer(
            tmp_path, scope, ""
        )
        tm.that(TestsFlextInfraConstantRelocation._apply_constants(root), eq=0)
        base = root / scope if scope == c.Infra.DEFAULT_SRC_DIR else root
        module = ".".join(consumer.relative_to(base).with_suffix("").parts)
        evidence = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-I",
                    "-c",
                    (
                        "import sys; sys.path[:0] = sys.argv[1:]; "
                        f"from {module} import read; print(read())"
                    ),
                    str(root / c.Infra.DEFAULT_SRC_DIR),
                    str(root),
                ),
                m.Cli.RunRequest(cwd=root),
            )
        )
        tm.that(evidence.stdout.strip(), eq="domain-topic")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
    def test_red_candidate_publishes_nothing(tmp_path: Path) -> None:
        """A candidate that fails its gates leaves every source untouched."""
        root, consumer = TestsFlextInfraConstantRelocation._applied_consumer(
            tmp_path, "src", "\n\nbroken: str = 1\n"
        )
        before = consumer.read_bytes()
        tm.that(TestsFlextInfraConstantRelocation._apply_constants(root), ne=0)
        tm.that(consumer.read_bytes(), eq=before)
        tm.that((consumer.parent.parent / "_constants").exists(), eq=False)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_constant_conflict_with_different_value_is_not_overwritten(
        tmp_path: Path,
    ) -> None:
        """Conflicting values for the same constant name are not silently merged."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        constants = package / c.Infra.CONSTANTS_PY
        destination = package / "_constants" / "sample.py"
        destination.parent.mkdir()
        source_path = package / "_utilities" / "sample.py"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        (source_path.parent / c.Infra.INIT_PY).write_text(
            '"""Sample utilities."""\n', encoding="utf-8"
        )
        constants.write_text(
            "from __future__ import annotations\n"
            "from flext_test_project._constants.sample import (\n"
            "    FlextTestProjectConstantsSample,\n"
            ")\n"
            "class FlextTestProjectConstants(FlextTestProjectConstantsSample):\n"
            "    pass\n"
            "c = FlextTestProjectConstants\n"
            '__all__ = ["FlextTestProjectConstants", "c"]\n',
            encoding="utf-8",
        )
        (package / c.Infra.INIT_PY).write_text(
            'from .constants import c\n__all__ = ["c"]\n', encoding="utf-8"
        )
        destination.write_text(
            "from __future__ import annotations\n"
            "from typing import ClassVar\n"
            "class FlextTestProjectConstantsSample:\n"
            '    TOKEN: ClassVar[str] = "canonical-token"\n',
            encoding="utf-8",
        )
        source_path.write_text('TOKEN = "conflicting-token"\n', encoding="utf-8")
        sources = {
            constants: constants.read_text(encoding="utf-8"),
            package / c.Infra.INIT_PY: (package / c.Infra.INIT_PY).read_text(
                encoding="utf-8"
            ),
            destination: destination.read_text(encoding="utf-8"),
            source_path: 'TOKEN = "conflicting-token"\n',
        }
        phase = c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                phase, rope_workspace=rope, sources=sources
            )
        edits = tm.ok(planned)
        by_path = {edit.file_path: edit.updated_source for edit in edits}
        tm.that(destination not in by_path, truth=True)
        tm.that(source_path not in by_path, truth=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_value_constant_is_not_relocated(tmp_path: Path) -> None:
        """Runtime objects such as object() sentinels are not moved into c."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        constants = package / c.Infra.CONSTANTS_PY
        source_path = package / "_utilities" / "sample.py"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        (source_path.parent / c.Infra.INIT_PY).write_text(
            '"""Sample utilities."""\n', encoding="utf-8"
        )
        constants.write_text(
            "from __future__ import annotations\n"
            "class FlextTestProjectConstants:\n"
            "    pass\n"
            "c = FlextTestProjectConstants\n"
            '__all__ = ["FlextTestProjectConstants", "c"]\n',
            encoding="utf-8",
        )
        (package / c.Infra.INIT_PY).write_text(
            'from .constants import c\n__all__ = ["c"]\n', encoding="utf-8"
        )
        source_path.write_text("SENTINEL = object()\n", encoding="utf-8")
        sources = {
            constants: constants.read_text(encoding="utf-8"),
            package / c.Infra.INIT_PY: (package / c.Infra.INIT_PY).read_text(
                encoding="utf-8"
            ),
            source_path: "SENTINEL = object()\n",
        }
        phase = c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                phase, rope_workspace=rope, sources=sources
            )
        tm.that(tm.ok(planned), empty=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_empty_class_gets_pass_and_unused_import_is_removed(
        tmp_path: Path,
    ) -> None:
        """Emptying a class keeps valid syntax and drops unused imports."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        constants = package / c.Infra.CONSTANTS_PY
        source_path = package / "_utilities" / "sample.py"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        (source_path.parent / c.Infra.INIT_PY).write_text(
            '"""Sample utilities."""\n', encoding="utf-8"
        )
        unused_consumer = package / "unused_consumer.py"
        constants.write_text(
            "from __future__ import annotations\n"
            "class FlextTestProjectConstants:\n"
            "    class Nested:\n"
            '        A = "a"\n'
            '        B = "b"\n'
            "c = FlextTestProjectConstants\n"
            '__all__ = ["FlextTestProjectConstants", "c"]\n',
            encoding="utf-8",
        )
        (package / c.Infra.INIT_PY).write_text(
            'from .constants import c\n__all__ = ["c"]\n', encoding="utf-8"
        )
        source_path.write_text(
            "from __future__ import annotations\n"
            "from typing import ClassVar\n\n\n"
            "class OnlyConstant:\n"
            '    TOKEN: ClassVar[str] = "only-token"\n\n'
            'MODULE_TOKEN = "module-token"\n',
            encoding="utf-8",
        )
        unused_consumer.write_text(
            "from __future__ import annotations\n"
            "from flext_test_project._utilities.sample import MODULE_TOKEN\n",
            encoding="utf-8",
        )
        sources = {
            constants: constants.read_text(encoding="utf-8"),
            package / c.Infra.INIT_PY: (package / c.Infra.INIT_PY).read_text(
                encoding="utf-8"
            ),
            source_path: source_path.read_text(encoding="utf-8"),
            unused_consumer: unused_consumer.read_text(encoding="utf-8"),
        }
        phase = c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS
        with infra.rope_workspace(root) as rope:
            by_path = {
                edit.file_path: edit.updated_source
                for edit in tm.ok(
                    u.Infra.plan_semantic_cutover(
                        phase, rope_workspace=rope, sources=sources
                    )
                )
            }
        tm.that(by_path[source_path], has="class OnlyConstant:\n    pass\n")
        tm.that(by_path[unused_consumer], lacks="MODULE_TOKEN")
        destination = package / "_constants" / "sample.py"
        tm.that(destination in by_path, truth=True)
        tm.that(
            by_path[destination].count("from typing import ClassVar"),
            eq=1,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_cross_module_class_and_module_aliases_are_rewritten(
        tmp_path: Path,
    ) -> None:
        """Imported class and module alias reads rewrite to c and drop dead imports."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        constants = package / c.Infra.CONSTANTS_PY
        source_path = package / "_utilities" / "sample.py"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        (source_path.parent / c.Infra.INIT_PY).write_text(
            '"""Sample utilities."""\n', encoding="utf-8"
        )
        class_consumer = package / "class_consumer.py"
        module_consumer = package / "module_consumer.py"
        constants.write_text(
            "from __future__ import annotations\n"
            "class FlextTestProjectConstants:\n"
            "    pass\n"
            "c = FlextTestProjectConstants\n"
            '__all__ = ["FlextTestProjectConstants", "c"]\n',
            encoding="utf-8",
        )
        (package / c.Infra.INIT_PY).write_text(
            'from .constants import c\n__all__ = ["c"]\n', encoding="utf-8"
        )
        source_text = (
            "from __future__ import annotations\n"
            "from typing import ClassVar\n\n\n"
            "class Owner:\n"
            '    TOKEN: ClassVar[str] = "class-token"\n\n'
            'MOD_TOKEN = "mod-token"\n'
        )
        source_path.write_text(source_text, encoding="utf-8")
        class_consumer.write_text(
            "from __future__ import annotations\n"
            "from flext_test_project._utilities.sample import Owner\n\n\n"
            "def read() -> str:\n"
            "    return Owner.TOKEN\n",
            encoding="utf-8",
        )
        module_consumer.write_text(
            "from __future__ import annotations\n"
            "import flext_test_project._utilities.sample as sample_mod\n\n\n"
            "def read() -> str:\n"
            "    return sample_mod.MOD_TOKEN\n",
            encoding="utf-8",
        )
        sources = {
            constants: constants.read_text(encoding="utf-8"),
            package / c.Infra.INIT_PY: (package / c.Infra.INIT_PY).read_text(
                encoding="utf-8"
            ),
            source_path: source_text,
            class_consumer: class_consumer.read_text(encoding="utf-8"),
            module_consumer: module_consumer.read_text(encoding="utf-8"),
        }
        phase = c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS
        with infra.rope_workspace(root) as rope:
            by_path = {
                edit.file_path: edit.updated_source
                for edit in tm.ok(
                    u.Infra.plan_semantic_cutover(
                        phase, rope_workspace=rope, sources=sources
                    )
                )
            }
        tm.that(by_path[class_consumer], has="return c.TOKEN")
        tm.that(by_path[class_consumer], lacks="import Owner")
        tm.that(by_path[module_consumer], has="return c.MOD_TOKEN")
        tm.that(by_path[module_consumer], lacks="import flext_test_project")
