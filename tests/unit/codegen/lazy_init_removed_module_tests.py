"""A deleted family module leaves the generated initializer it published.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import c, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraLazyInitRemovedModule:
    """Regenerate a package initializer after one of its modules is deleted."""

    @staticmethod
    def test_deleted_module_export_is_retired(tmp_path: Path) -> None:
        """The regenerated initializer no longer exports the deleted module."""
        repository, package = u.Tests.demo_lazy_init_workspace(tmp_path)
        family = package / "services"
        family.mkdir()
        kept = family / "kept.py"
        removed = family / "removed.py"
        kept.write_text(
            "class Kept: pass\n__all__ = ['Kept']\n", encoding=c.DEFAULT_ENCODING
        )
        removed.write_text(
            "class Removed: pass\n__all__ = ['Removed']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(repository), eq=0)
        initializer = family / "__init__.py"
        tm.that(initializer.read_text(encoding=c.DEFAULT_ENCODING), has="Removed")

        removed.unlink()
        tm.that(u.Tests.run_lazy_init(repository), eq=0)

        text = initializer.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(text, has="Kept")
        tm.that(text, lacks="Removed")
        tm.that(u.Tests.run_lazy_init(repository, check_only=True), eq=0)
