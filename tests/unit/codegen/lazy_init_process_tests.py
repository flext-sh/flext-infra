"""End-to-end tests for canonical package initializer generation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from pathlib import Path

import flext_infra
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraLazyInitProcessing:
    """Validate recursive generation through the public service surface."""

    @staticmethod
    def _read(package_dir: Path) -> str:
        """Read one generated package initializer.

        Returns:
            The resulting ``str``.

        """
        return package_dir.joinpath(c.Infra.INIT_PY).read_text(
            encoding=c.DEFAULT_ENCODING,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_apply_generates_inline_lazy_public_root(self, tmp_path: Path) -> None:
        """Generate the sole PEP 562 initializer at the production root."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(tmp_path)
        u.Tests.write_lazy_init_namespace_module(
            package_root / "models.py",
            class_name="FlextTestsModels",
            alias="m",
            docstring="Models.",
        )

        result = u.Tests.run_lazy_init(repository_root)
        content = self._read(package_root)

        tm.that(result, eq=0)
        tm.that(content, contains='"m": ".models"')
        tm.that(content, contains="install_lazy_exports(")
        tm.that(content, contains='__all__ = ("FlextTestsModels", "m")')
        compile(content, "__init__.py", "exec")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_check_only_reports_drift_without_writing(tmp_path: Path) -> None:
        """Report initializer drift while preserving every source byte."""
        _, _, init_path, service = u.Tests.lazy_init_scenario(tmp_path)
        original = init_path.read_bytes()

        result = service.plan_files()

        tm.that(init_path.read_bytes(), eq=original)
        tm.that(u.Tests.lazy_init_effects(result), has=str(init_path))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_regeneration_follows_renamed_module_without_renaming_class(
        tmp_path: Path,
    ) -> None:
        """A moved declaration keeps its class and gains its real import path."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(tmp_path)
        utilities = package_root / "_utilities"
        utilities.mkdir()
        helpers = utilities / "_acl"
        helpers.mkdir()
        old_source = helpers / "acl_formatting.py"
        declaration = (
            "class FlextTestsUtilitiesAclFormatting: pass\n"
            "__all__ = ('FlextTestsUtilitiesAclFormatting',)\n"
        )
        old_source.write_text(declaration, encoding=c.DEFAULT_ENCODING)
        service = u.Tests.create_lazy_init_service(repository_root)
        tm.ok(u.Tests.materialize_lazy_init(service))
        source = old_source.rename(helpers / "formatting.py")

        planned = service.plan_files()
        initializer = helpers / c.Infra.INIT_PY
        tm.that(u.Tests.lazy_init_effects(planned), has=str(initializer))
        tm.ok(u.Tests.materialize_codegen_plans(planned))
        tm.that(source.read_text(encoding=c.DEFAULT_ENCODING), eq=declaration)
        tm.that(
            u.Tests.run_lazy_init_probe(
                f"from {package_root.name}._utilities._acl import "
                "FlextTestsUtilitiesAclFormatting as exported\n"
                f"from {package_root.name}._utilities._acl.formatting import "
                "FlextTestsUtilitiesAclFormatting as declared\n"
                "print(exported is declared)\n"
                "print(exported.__module__)\n",
                python_paths=(str(package_root.parent),),
                cwd=repository_root,
            ),
            eq=["True", f"{package_root.name}._utilities._acl.formatting"],
        )
        generated = initializer.read_bytes()
        tm.ok(u.Tests.materialize_lazy_init(service))
        tm.that(initializer.read_bytes(), eq=generated)
        tm.that(u.Tests.lazy_init_effects(service.plan_files()), empty=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_every_nested_level_is_lazy_formatted_and_idempotent(
        tmp_path: Path,
    ) -> None:
        """Generate lazy facades at every importable package level."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(tmp_path)
        level_two = package_root / "services"
        level_three = level_two / "_parts"
        level_four = level_three / "runtime"
        for package_dir in (level_two, level_three, level_four):
            package_dir.mkdir()
            package_dir.joinpath(c.Infra.INIT_PY).write_text(
                "",
                encoding=c.DEFAULT_ENCODING,
            )
        u.Tests.write_lazy_init_namespace_module(
            level_four / "worker.py",
            class_name="FlextTestsWorker",
            alias="worker",
            docstring="Worker.",
        )
        apply_result = u.Tests.run_lazy_init(repository_root)
        generated_paths = tuple(
            package_dir / c.Infra.INIT_PY
            for package_dir in (level_two, level_three, level_four)
        )
        before = tuple(path.read_bytes() for path in generated_paths)
        contents = tuple(
            path.read_text(encoding=c.DEFAULT_ENCODING) for path in generated_paths
        )
        u.Cli.run(
            [
                c.Infra.RUFF,
                c.Infra.FORMAT,
                "--check",
                *(str(path) for path in generated_paths),
            ],
            m.Cli.RunRequest(check=False, cwd=repository_root),
        ).unwrap()
        u.Cli.run(
            [
                c.Infra.RUFF,
                c.Infra.CHECK,
                "--no-fix",
                *(str(path) for path in generated_paths),
            ],
            m.Cli.RunRequest(check=False, cwd=repository_root),
        ).unwrap()
        check_result = u.Tests.run_lazy_init(repository_root, check_only=True)
        after = tuple(path.read_bytes() for path in generated_paths)

        tm.that(apply_result, eq=0)
        for content in contents:
            tm.that(content, contains="install_lazy_exports(")
            tm.that(content, contains="__all__ = (")
        level_four_imports = {
            (node.module, alias.name)
            for node in ast.walk(ast.parse(contents[-1]))
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
        }
        worker_import = (
            f"{package_root.name}.services._parts.runtime.worker",
            "FlextTestsWorker",
        )
        tm.ok(worker_import in level_four_imports)
        tm.that(contents[-1], contains="FlextTestsWorker")
        tm.that(contents[-1], contains='"worker"')
        for ancestor in contents[:-1]:
            tm.that(ancestor, lacks="FlextTestsWorker")
        namespace = f"{package_root.name}.services._parts.runtime"
        tm.that(
            u.Tests.run_lazy_init_probe(
                f"import {namespace} as runtime\n"
                f"from {namespace}.worker import FlextTestsWorker\n"
                "print(runtime.FlextTestsWorker is FlextTestsWorker)\n",
                python_paths=(str(package_root.parent),),
                cwd=repository_root,
            ),
            eq=["True"],
        )
        tm.that(check_result, eq=0)
        tm.that(after, eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_manual_private_initializer_exports_survive_adoption(
        tmp_path: Path,
    ) -> None:
        """Retain the authored private facade and its public runtime export."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(tmp_path)
        private_dir = package_root / "_facade"
        private_dir.mkdir()
        private_dir.joinpath("runtime.py").write_text(
            'class FlextTestsRuntime:\n    """Private runtime owner."""\n',
            encoding=c.DEFAULT_ENCODING,
        )
        init_path = private_dir / c.Infra.INIT_PY
        init_path.write_text(
            '"""Authored static private facade."""\n\n'
            "from .runtime import FlextTestsRuntime\n\n"
            '__all__ = ["FlextTestsRuntime"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        authored = init_path.read_bytes()
        result = u.Tests.run_lazy_init(repository_root)

        tm.that(result, eq=0)
        tm.that(init_path.read_bytes(), eq=authored)
        tm.that(
            u.Tests.run_lazy_init_probe(
                f"from {package_root.name}._facade import "
                "FlextTestsRuntime as exported\n"
                f"from {package_root.name}._facade.runtime import "
                "FlextTestsRuntime as declared\n"
                "print(exported is declared)\n",
                python_paths=(str(package_root.parent),),
                cwd=repository_root,
            ),
            eq=["True"],
        )
        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        tm.that(init_path.read_bytes(), eq=authored)
