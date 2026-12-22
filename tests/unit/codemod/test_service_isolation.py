"""A declared project keeps its services and tests uncoupled.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from tests import FlextInfraTestRunner, c, tm, u

_MARK = FlextInfraTestRunner.nodes.mark


class TestsFlextInfraCodemodServiceIsolation:
    """The isolation law judges every import by the module that owns its name."""

    ROOT_EXPORTS: Mapping[str, str] = {
        "Settings": ".runtime_settings",
        "app": ".api",
        "c": ".constants",
        "config": ".configuration",
        "d": "flext_core",
        "main": ".cli",
        "r": "flext_core",
        "s": ".base",
        "settings": ".runtime_settings",
        "u": ".utilities",
    }

    @staticmethod
    def _initializer(exports: Mapping[str, str]) -> str:
        """Render the lazy initializer a package publishes its names through.

        Returns:
            The initializer source.

        """
        return (
            "from flext_core.lazy import install_lazy_exports\n"
            f"_LAZY_IMPORTS = {dict(exports)!r}\n"
            "install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)\n"
        )

    @classmethod
    def _project(cls, tmp_path: Path, declaration: str, **sources: str) -> Path:
        """Create a project with two services, a test tier and one declaration.

        Returns:
            The project root.

        """
        root = u.Tests.mk_project(
            tmp_path,
            "demo",
            pyproject='[project]\nname = "demo"\nversion = "0.1.0"\n',
            with_src=True,
        ).resolve()
        package = root / "src" / "demo"
        files = {
            package / "__init__.py": cls._initializer(cls.ROOT_EXPORTS),
            package / "services" / "__init__.py": cls._initializer({
                "Extract": ".extract",
                "Sync": ".sync",
            }),
            package / "services" / "extract.py": sources.get("extract", ""),
            package / "services" / "_extract" / "__init__.py": "",
            package / "services" / "_extract" / "rows.py": sources.get("rows", ""),
            package / "services" / "sync.py": "",
            root / "tests" / "__init__.py": cls._initializer({
                "Sync": "demo.services",
                "app": "demo",
                "c": ".constants",
                "tm": "flext_tests",
            }),
            root / "tests" / "test_demo.py": sources.get("test", ""),
            root / "config" / "tooling.yaml": (
                f"Infra:\n  tooling:\n{declaration}" if declaration else "Infra: {}\n"
            ),
        }
        for path, source in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        return root

    @classmethod
    def _findings(
        cls, tmp_path: Path, declaration: str, **sources: str
    ) -> tuple[tuple[str, int, str], ...]:
        """Judge one project through the public law.

        Returns:
            The file, line and code of every finding.

        """
        return tuple(
            (issue.file, issue.line, issue.code)
            for issue in u.Infra.codemod_service_isolation_issues(
                cls._project(tmp_path, declaration, **sources)
            )
        )

    GOVERNED = "    import-law:\n      pending-services: []\n      pending-tests: []\n"
    SERVICE = "src/demo/services/extract.py"
    TEST = "tests/test_demo.py"

    @classmethod
    @_MARK.slow
    @_MARK.parametrize(
        "source",
        [
            "from pathlib import Path\n",
            "from demo import Settings, c, config, r\n",
            "from demo import s, u\n",
            "from demo.services._extract import Rows\n",
            "from flext_ldif import ldif\n",
        ],
    )
    def test_service_keeps_its_admitted_imports(
        cls, tmp_path: Path, source: str
    ) -> None:
        """Layers, letters, own parts, FLEXT roots and stdlib stay silent."""
        tm.that(cls._findings(tmp_path, cls.GOVERNED, extract=source), empty=True)

    @classmethod
    @_MARK.slow
    @_MARK.parametrize(
        "source",
        [
            "from demo.services.sync import Sync\n",
            "from demo.services import Sync\n",
            "from . import sync\n",
            "from .sync import Sync\n",
            "from demo import app\n",
            "from demo import d\n",
            "from demo import missing\n",
            "import demo\n",
            "from demo.adapters import Gateway\n",
            "import ldap3\n",
            "from ldap3 import c\n",
            "from flext_ldif.servers import Server\n",
        ],
    )
    def test_service_reports_each_foreign_import(
        cls, tmp_path: Path, source: str
    ) -> None:
        """Another service, api, an adapter, a library or a deep path is named."""
        tm.that(
            cls._findings(tmp_path, cls.GOVERNED, extract=source),
            eq=((cls.SERVICE, 1, c.Infra.CODEMOD_SERVICE_ISOLATION_CODE),),
        )

    @classmethod
    @_MARK.slow
    @_MARK.parametrize(
        "source",
        [
            (
                "from typing import TYPE_CHECKING\n"
                "if TYPE_CHECKING:\n    from demo.services import Sync\n"
            ),
            "def load():\n    '''Load.'''\n    from demo.services import Sync\n",
        ],
    )
    def test_deferred_imports_are_not_an_exception(
        cls, tmp_path: Path, source: str
    ) -> None:
        """Type-only and function-local imports couple services all the same."""
        tm.that(
            cls._findings(tmp_path, cls.GOVERNED, extract=source),
            eq=((cls.SERVICE, 3, c.Infra.CODEMOD_SERVICE_ISOLATION_CODE),),
        )

    @classmethod
    @_MARK.slow
    @_MARK.parametrize(
        ("source", "admitted"),
        [
            ("from tests import app, c, tm\n", True),
            ("from demo import app, main\n", True),
            ("from tests import Sync\n", False),
            ("from demo.services.sync import Sync\n", False),
            ("import tests\n", False),
            ("import pytest\n", False),
        ],
    )
    def test_test_module_is_judged_by_the_owner_of_each_name(
        cls, tmp_path: Path, source: str, *, admitted: bool
    ) -> None:
        """A service republished by the tests root is still a service."""
        expected = (
            ()
            if admitted
            else ((cls.TEST, 1, c.Infra.CODEMOD_SERVICE_ISOLATION_CODE),)
        )
        tm.that(cls._findings(tmp_path, cls.GOVERNED, test=source), eq=expected)

    @classmethod
    @_MARK.slow
    def test_pending_service_covers_its_private_package(cls, tmp_path: Path) -> None:
        """One entry names the module and its parts, and nothing else."""
        coupled = "from demo.services import Sync\n"
        tm.that(
            cls._findings(
                tmp_path,
                "    import-law:\n      pending-services: [extract]\n",
                rows=coupled,
                test=coupled,
            ),
            empty=True,
        )

    @classmethod
    @_MARK.slow
    def test_clean_pending_entry_is_a_finding(cls, tmp_path: Path) -> None:
        """The list only shrinks: an obedient or absent entry must leave."""
        tm.that(
            cls._findings(
                tmp_path,
                "    import-law:\n      pending-services: [extract, retired]\n",
            ),
            eq=(
                ("config/tooling.yaml", 1, c.Infra.CODEMOD_SERVICE_PENDING_CODE),
                ("config/tooling.yaml", 1, c.Infra.CODEMOD_SERVICE_PENDING_CODE),
            ),
        )

    @classmethod
    @_MARK.slow
    def test_project_without_the_declaration_is_not_judged(
        cls, tmp_path: Path
    ) -> None:
        """An undeclared project keeps its current verdict."""
        coupled = "from demo.services import Sync\n"
        tm.that(cls._findings(tmp_path, "", extract=coupled, test=coupled), empty=True)


__all__: list[str] = ["TestsFlextInfraCodemodServiceIsolation"]
