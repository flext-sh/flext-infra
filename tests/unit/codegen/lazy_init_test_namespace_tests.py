"""Behaviour tests for the generated test namespace.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import c, tm, u


class TestsFlextInfraLazyInitTestNamespace:
    """The tests facade publishes the public ``src`` API, never test modules."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tests_root_publishes_src_publics_only(
        tmp_path: Path,
    ) -> None:
        """The tests facade re-exports ``src`` publics, never scripts or examples.

        Each tier owns its own namespace: the tests root inherits only the
        public ``src`` names it does not redeclare, and omits test modules.
        """
        repository_root, package_root = u.Tests.demo_lazy_init_workspace(tmp_path)
        package_root.joinpath("version.py").write_text(
            '__all__: list[str] = ["__version__"]\n__version__ = "0.1.0"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.write_lazy_init_namespace_module(
            package_root / "models.py",
            class_name="FlextDemoPublic",
            alias="demo_public",
        )
        scripts_root = repository_root / c.Infra.DIR_SCRIPTS
        scripts_root.mkdir()
        scripts_root.joinpath(c.Infra.INIT_PY).write_text(
            "", encoding=c.DEFAULT_ENCODING
        )
        u.Tests.write_lazy_init_namespace_module(
            scripts_root / "constants.py",
            class_name="ScriptsPublic",
            alias="scripts_public",
        )
        examples_root = repository_root / c.Infra.DIR_EXAMPLES
        examples_root.mkdir()
        examples_root.joinpath(c.Infra.INIT_PY).write_text(
            "", encoding=c.DEFAULT_ENCODING
        )
        u.Tests.write_lazy_init_namespace_module(
            examples_root / "constants.py",
            class_name="ExamplesPublic",
            alias="examples_public",
        )
        tests_root = repository_root / c.Infra.DIR_TESTS
        tests_root.mkdir()
        tests_root.joinpath(c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        tests_root.joinpath("test_namespace_leak.py").write_text(
            "from __future__ import annotations\n\n"
            "class TestsNamespaceLeak:\n"
            "    pass\n\n"
            '__all__: list[str] = ["TestsNamespaceLeak"]\n',
            encoding=c.DEFAULT_ENCODING,
        )

        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        init_content = u.Tests.generated_init(tests_root)

        tm.that(init_content, has='"FlextDemoPublic"')
        tm.that(init_content, lacks="ScriptsPublic")
        tm.that(init_content, lacks="ExamplesPublic")
        tm.that(init_content, lacks='"__version__"')
        tm.that(init_content, lacks='"TestsNamespaceLeak"')
        compile(init_content, "tests/__init__.py", "exec")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tests_root_reads_the_planned_root_exports_in_one_run(
        tmp_path: Path,
    ) -> None:
        """A stale root initializer never reaches the tests facade.

        Premise: a class moved out of the package, so the previous generated
        root initializer still publishes it. One run must plan the tests
        facade from the root exports planned in the same run, and a second
        run must be a no-op.
        """
        repository_root, package_root = u.Tests.demo_lazy_init_workspace(tmp_path)
        u.Tests.write_lazy_init_namespace_module(
            package_root / "models.py",
            class_name="FlextDemoPublic",
            alias="demo_public",
        )
        package_root.joinpath(c.Infra.INIT_PY).write_text(
            f"{c.Infra.AUTOGEN_HEADER}\n"
            '"""Previous root projection."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_core.lazy import install_lazy_exports\n\n"
            '__all__: tuple[str, ...] = ("FlextDemoMoved", "FlextDemoPublic")\n\n'
            "install_lazy_exports(\n"
            "    __name__,\n"
            "    globals(),\n"
            '    {"FlextDemoMoved": ".moved", "FlextDemoPublic": ".models"},\n'
            "    public_exports=__all__,\n"
            ")\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tests_root = repository_root / c.Infra.DIR_TESTS
        tests_root.mkdir()
        tests_root.joinpath(c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)

        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        first = u.Tests.generated_init(tests_root)
        tm.that(first, has='"FlextDemoPublic"')
        tm.that(first, lacks='"FlextDemoMoved"')
        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        tm.that(u.Tests.generated_init(tests_root), eq=first)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tests_root_inherits_public_src_subpackage_names(
        tmp_path: Path,
    ) -> None:
        """Public src subpackages serve the tests root; others never do.

        Private, tests-child and same-depth ambiguous names stay out.
        """
        repository_root, package_root = u.Tests.demo_lazy_init_workspace(tmp_path)
        tests_root = repository_root / c.Infra.DIR_TESTS
        modules = {
            package_root / "models.py": "FlextDemoA",
            package_root / "services" / "runner.py": "FlextDemoService",
            package_root / "services" / "shared.py": "FlextDemoShared",
            package_root / "workers" / "shared.py": "FlextDemoShared",
            package_root / "_models" / "part.py": "FlextDemoModelsPart",
            tests_root / "helpers" / "harness.py": "DemoHelper",
        }
        for module, class_name in modules.items():
            module.parent.mkdir(parents=True, exist_ok=True)
            module.parent.joinpath(c.Infra.INIT_PY).touch(exist_ok=True)
            u.Tests.write_lazy_init_namespace_module(
                module, class_name=class_name, alias=class_name.lower()
            )
        tests_root.joinpath(c.Infra.INIT_PY).touch(exist_ok=True)

        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        first = u.Tests.generated_init(tests_root)
        tm.that(first, has='"FlextDemoA": "flext_demo"')
        tm.that(first, has='"FlextDemoService": "flext_demo.services"')
        tm.that(first, lacks="FlextDemoShared")
        tm.that(first, lacks="FlextDemoModelsPart")
        tm.that(first, lacks="DemoHelper")
        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        tm.that(u.Tests.generated_init(tests_root), eq=first)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tests_subpackage_drops_a_name_removed_from_its_module(
        tmp_path: Path,
    ) -> None:
        """A tests subpackage initializer follows its modules' ``__all__``."""
        repository_root, _ = u.Tests.demo_lazy_init_workspace(tmp_path)
        tests_root = repository_root / c.Infra.DIR_TESTS
        helpers_root = tests_root / "helpers"
        helpers_root.mkdir(parents=True)
        tests_root.joinpath(c.Infra.INIT_PY).touch()
        helpers_root.joinpath(c.Infra.INIT_PY).touch()
        module = helpers_root / "harness.py"
        u.Tests.write_lazy_init_namespace_module(
            module, class_name="DemoHelper", alias="demo_helper"
        )

        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        tm.that(u.Tests.generated_init(helpers_root), has='"demo_helper"')
        module.write_text(
            module.read_text(encoding=c.DEFAULT_ENCODING).replace(
                '"DemoHelper", "demo_helper"', '"DemoHelper"'
            ),
            encoding=c.DEFAULT_ENCODING,
        )

        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        generated = u.Tests.generated_init(helpers_root)
        tm.that(generated, has='"DemoHelper"')
        tm.that(generated, lacks='"demo_helper"')


__all__: list[str] = ["TestsFlextInfraLazyInitTestNamespace"]
