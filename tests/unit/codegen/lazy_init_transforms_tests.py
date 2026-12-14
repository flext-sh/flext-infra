"""Tests for lazy-init transformation behavior.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import flext_infra
from tests import c, m, p, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraLazyInitTransforms:
    """Behavior tests for generated lazy-init transform output."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_private_subpackage_initializer_is_lazy(tmp_path: Path) -> None:
        """Private implementation packages retain a lazy FLEXT facade."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-demo",
            package_name="flext_demo",
        )
        utilities_dir = package_root / "_utilities"
        utilities_dir.mkdir()
        (utilities_dir / c.Infra.INIT_PY).write_text(
            "",
            encoding=c.DEFAULT_ENCODING,
        )
        (utilities_dir / "mapper.py").write_text(
            "from __future__ import annotations\n\n"
            "class FlextDemoUtilitiesMapper:\n"
            "    pass\n\n"
            "__all__ = ['FlextDemoUtilitiesMapper']\n",
            encoding=c.DEFAULT_ENCODING,
        )

        result = u.Tests.run_lazy_init(repository_root)

        init_content = (utilities_dir / c.Infra.INIT_PY).read_text(
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(result, eq=0)
        tm.that(
            init_content,
            has=(
                f"from {package_root.name}._utilities.mapper "
                "import FlextDemoUtilitiesMapper"
            ),
        )
        tm.that(init_content, has="FlextDemoUtilitiesMapper")
        tm.that(init_content, has="__all__ = (")
        tm.that(init_content, has="install_lazy_exports(")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_source_packages_exclude_test_named_modules(tmp_path: Path) -> None:
        """A parent never republishes declarations of test-named child modules."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-demo",
            package_name="flext_demo",
        )
        services_dir = package_root / "services"
        models_dir = services_dir / "_models"
        models_dir.mkdir(parents=True)
        (services_dir / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        (models_dir / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        (models_dir / "model.py").write_text(
            "from __future__ import annotations\n\nclass FlextDemoModel:\n    pass\n\n"
            "__all__ = ['FlextDemoModel']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        test_modules = (
            ("_test_tmp.py", "PrivateTestArtifact"),
            ("test_fixture.py", "PrefixedTestArtifact"),
            ("model_tests.py", "SuffixedTestArtifact"),
        )
        for filename, class_name in test_modules:
            (models_dir / filename).write_text(
                "from __future__ import annotations\n\n"
                f"class {class_name}:\n"
                "    pass\n\n"
                f"__all__ = ['{class_name}']\n",
                encoding=c.DEFAULT_ENCODING,
            )

        result = u.Tests.run_lazy_init(repository_root)
        models_content = u.Tests.generated_init(models_dir)
        parent_content = u.Tests.generated_init(services_dir)

        tm.that(result, eq=0)
        tm.that(
            models_content,
            has=[f'"{class_name}"' for _filename, class_name in test_modules],
        )
        tm.that(models_content, has='"FlextDemoModel": ".model"')
        tm.that(parent_content, lacks="FlextDemoModel")
        for _filename, class_name in test_modules:
            tm.that(parent_content, lacks=class_name)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_version_exports_are_explicit_runtime_reexports(
        tmp_path: Path,
    ) -> None:
        """Publish version declarations explicitly from the package root."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-demo",
            package_name="flext_demo",
        )
        (package_root / "version.py").write_text(
            "from __future__ import annotations\n\n"
            '__version__ = "1.0.0"\n'
            "__version_info__ = (1, 0, 0)\n\n"
            "__all__ = ['__version__', '__version_info__']\n",
            encoding=c.DEFAULT_ENCODING,
        )

        result = u.Tests.run_lazy_init(repository_root)

        content = (package_root / c.Infra.INIT_PY).read_text(
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(result, eq=0)
        source_root = repository_root / c.Infra.DEFAULT_SRC_DIR
        imported: p.Cli.CommandOutput = tm.ok(
            u.Cli.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import flext_demo; "
                        "print(f'{flext_demo.__version__}|"
                        "{flext_demo.__version_info__}')"
                    ),
                ],
                m.Cli.RunRequest(check=False, cwd=source_root),
            ),
        )
        tm.ok(u.Cli.process_succeeded(imported.outcome))
        tm.that(imported.stdout.strip(), eq="1.0.0|(1, 0, 0)")
        # flext-wkii.17 (Codex): version-only roots publish one static initializer.
        tm.that(content, has='__all__ = ("__version__", "__version_info__")')
        tm.that(content, has='"__version__"')
        tm.that(content, has='"__version_info__"')
