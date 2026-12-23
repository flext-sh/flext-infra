"""Tests for private-fixture isolation in public lazy-init generation.

The generated public root must never re-export private ``_fixtures`` symbols.
Configuration and settings remain direct singleton exports from their canonical
foundation modules.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from flext_infra import FlextInfraTestRunner
from tests import c, tm, u

if TYPE_CHECKING:
    from pathlib import Path


def _run_lazy_init_and_read_mapping(
    repository_root: Path,
    package_root: Path,
) -> tuple[str, tuple[tuple[str, Sequence[str]], ...]]:
    """Generate lazy init and return its content with the elected mapping.

    Returns:
        The generated initializer text and the parsed module-to-exports map.

    """
    result = u.Tests.run_lazy_init(repository_root)
    init_content = (package_root / c.Infra.INIT_PY).read_text(
        encoding=c.DEFAULT_ENCODING,
    )
    tm.that(result, eq=0)
    entries, _refs = u.Infra.lazy_import_mapping_source(init_content)
    return init_content, entries


class TestsFlextInfraLazyInitFixtureSettingsCollision:
    """Private fixtures never widen the generated public root."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_root_excludes_private_fixtures_and_keeps_runtime_singletons(
        tmp_path: Path,
    ) -> None:
        """The public root keeps direct singletons without private fixture exports."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(tmp_path)
        fixtures_dir = package_root / "_fixtures"
        fixtures_dir.mkdir()
        (fixtures_dir / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        (fixtures_dir / "settings.py").write_text(
            '"""Test fixtures."""\n\n'
            "def settings() -> str:\n"
            '    return "fixture"\n\n'
            "def reset_settings() -> None:\n"
            '    """Keep the non-colliding fixture public."""\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (package_root / "_config.py").write_text(
            "class _FlextSampleConfig:\n"
            '    """Private loader class."""\n\n'
            "config = _FlextSampleConfig()\n"
            '__all__ = ["config"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (package_root / "_settings.py").write_text(
            "class _FlextSampleSettings:\n"
            '    """Private loader class."""\n\n'
            "settings = _FlextSampleSettings()\n"
            '__all__ = ["settings"]\n',
            encoding=c.DEFAULT_ENCODING,
        )

        init_content, entries = _run_lazy_init_and_read_mapping(
            repository_root,
            package_root,
        )
        tm.that(dict(entries).get("._config", ()), has="config")
        tm.that(dict(entries).get("._settings", ()), has="settings")
        tm.that(dict(entries), lacks="._fixtures.settings")
        tm.that(init_content, lacks='"reset_settings"')
        # Explicit identity aliases declare static reexports without eagerly
        # loading the runtime singleton modules.
        tm.that(
            init_content,
            contains=f"from {package_root.name}._config import config",
        )
        tm.that(
            init_content,
            contains=f"from {package_root.name}._settings import settings",
        )
        tm.that(init_content, lacks="config as config")
        tm.that(init_content, lacks="settings as settings")
        tm.that(init_content, lacks="_fixtures.settings")
        tm.that(init_content, lacks="reset_settings as reset_settings")
        tm.that(init_content, lacks="FlextSampleConfig")
        tm.that(init_content, lacks="FlextSampleSettings")
        compile(init_content, "__init__.py", "exec")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_private_fixture_never_displaces_declared_settings_singleton(
        tmp_path: Path,
    ) -> None:
        """A colliding private fixture never costs the root its declared singleton."""
        repository_root, package_root = u.Tests.create_lazy_init_workspace(tmp_path)
        fixtures_dir = package_root / "_fixtures"
        fixtures_dir.mkdir()
        (fixtures_dir / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        (fixtures_dir / "settings.py").write_text(
            '"""Test fixtures."""\n\n'
            "def settings() -> str:\n"
            '    """Fixture colliding with the public singleton."""\n'
            '    return "fixture"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (package_root / "_settings.py").write_text(
            "class FlextSampleSettings:\n"
            '    """Public settings class."""\n\n'
            "settings = FlextSampleSettings()\n"
            '__all__ = ["FlextSampleSettings", "settings"]\n',
            encoding=c.DEFAULT_ENCODING,
        )

        init_content, entries = _run_lazy_init_and_read_mapping(
            repository_root,
            package_root,
        )
        tm.that(
            dict(entries).get("._settings", ()),
            eq=("FlextSampleSettings", "settings"),
        )
        tm.that(
            init_content,
            contains=(
                "_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {\n"
                '    "FlextSampleSettings": "._settings",\n'
                '    "settings": "._settings",\n'
                "}"
            ),
        )
        tm.that(init_content, lacks="_fixtures.settings")
        compile(init_content, "__init__.py", "exec")
