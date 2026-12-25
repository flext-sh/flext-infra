"""Own-package import aliases that a module publishes stay a contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import infra, p, tm, u


class TestsFlextInfraOwnPackageAliasPublication:
    """Unaliasing never renames a name that ``__all__`` publishes."""

    @staticmethod
    def _unalias(tmp_path: Path, source: str) -> p.Result[str]:
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        tm.ok(
            u.Cli.atomic_write_text_file(
                package / "core.py", "class Original:\n    pass\n"
            )
        )
        consumer = package / "consumer.py"
        tm.ok(u.Cli.atomic_write_text_file(consumer, source))
        with infra.rope_workspace(root) as rope:
            project = rope.rope_project
            module = u.Infra.resolve_pymodule(
                project, u.Infra.file_resource_at(project, consumer)
            )
            return u.Infra.unalias_own_package_imports(
                module, package=package.name, source=source
            )

    def test_a_published_alias_refuses_the_unalias(self, tmp_path: Path) -> None:
        """The published alias is the public name: the rename is refused loudly."""
        package = u.Tests.create_lazy_init_workspace(tmp_path / "probe")[1].name
        source = (
            f"from {package}.core import Original as Publico\n"
            '__all__ = ("Publico",)\n'
            "VALUE = Publico\n"
        )
        result = self._unalias(tmp_path / "work", source)
        tm.fail(result, has="Publico")
        tm.fail(result, has="__all__")

    def test_a_computed_export_list_refuses_the_unalias(self, tmp_path: Path) -> None:
        """Without a literal ``__all__`` the public names are unproven: refuse."""
        package = u.Tests.create_lazy_init_workspace(tmp_path / "probe")[1].name
        source = (
            f"from {package}.core import Original as Publico\n"
            '__all__ = ["Pub" + "lico"]\n'
            "VALUE = Publico\n"
        )
        result = self._unalias(tmp_path / "work", source)
        tm.fail(result, has="needs a literal __all__")

    def test_an_unpublished_alias_still_unaliases(self, tmp_path: Path) -> None:
        """A private alias keeps the native rename to the original binding."""
        package = u.Tests.create_lazy_init_workspace(tmp_path / "probe")[1].name
        source = f"from {package}.core import Original as Local\nVALUE = Local\n"
        result = self._unalias(tmp_path / "work", source)
        tm.ok(result)
        tm.that(
            result.value,
            eq=f"from {package}.core import Original\nVALUE = Original\n",
        )
