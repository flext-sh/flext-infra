"""Public lazy-init behavior for nested private ``_<facade>/`` directories.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import c, tm, u


class TestsFlextInfraCodegenLazyInitPrivateFacade:
    """Private declarations are published by their immediate initializer."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_nested_private_facade_publishes_its_immediate_module(
        tmp_path: Path,
    ) -> None:
        """The private initializer publishes its owner at the nearest boundary."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(tmp_path)
        services_root = package_root / "services"
        facade_dir = services_root / "_acl"
        facade_dir.mkdir(parents=True)
        services_root.joinpath(c.Infra.INIT_PY).write_text(
            "",
            encoding=c.DEFAULT_ENCODING,
        )
        facade_dir.joinpath(c.Infra.INIT_PY).write_text(
            "",
            encoding=c.DEFAULT_ENCODING,
        )
        facade_dir.joinpath("convert.py").write_text(
            'class FlextTestsAclConvertService:\n    """ACL conversion owner."""\n\n'
            '__all__ = ["FlextTestsAclConvertService"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        tm.that(
            u.Tests.generated_init(facade_dir),
            has='"FlextTestsAclConvertService": ".convert"',
        )
        tm.that(
            u.Tests.generated_init(services_root), lacks="FlextTestsAclConvertService"
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_nested_package_publishes_only_its_direct_exports(tmp_path: Path) -> None:
        """Direct service and private planner owners keep separate export surfaces."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(tmp_path)
        services_root = package_root / "services"
        facade_dir = services_root / "_codegen"
        facade_dir.mkdir(parents=True)
        services_root.joinpath("runner.py").write_text(
            'class FlextTestsRunner:\n    """Direct services export."""\n\n'
            '__all__ = ["FlextTestsRunner"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        facade_dir.joinpath("planner.py").write_text(
            'class FlextTestsPlanner:\n    """Private child export."""\n\n'
            '__all__ = ["FlextTestsPlanner"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)

        generated_services = u.Tests.generated_init(services_root)
        generated_root = u.Tests.generated_init(package_root)

        tm.that(generated_services, has='"FlextTestsRunner": ".runner"')
        tm.that(generated_services, lacks=["FlextTestsPlanner", '"_codegen"'])
        tm.that(
            u.Tests.generated_init(facade_dir),
            has='"FlextTestsPlanner": ".planner"',
        )
        tm.that(
            generated_root,
            lacks=['"services"', "FlextTestsPlanner", "FlextTestsRunner"],
        )
        tm.that(u.Tests.run_lazy_init(repository_root, check_only=True), eq=0)
        tm.that(
            u.Tests.run_lazy_init_probe(
                f"from {package_root.name}.services._codegen import FlextTestsPlanner\n"
                f"from {package_root.name}.services._codegen.planner import "
                "FlextTestsPlanner as declared\n"
                "print(FlextTestsPlanner is declared)\n",
                python_paths=(str(package_root.parent),),
                cwd=repository_root,
            ),
            eq=["True"],
        )
