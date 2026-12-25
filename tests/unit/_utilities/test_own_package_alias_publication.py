"""Own-package import aliases that a module publishes stay a contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import c, infra, p, tm, u


class TestsFlextInfraOwnPackageAliasPublication:
    """Unaliasing never renames a name that ``__all__`` publishes."""

    PACKAGE = "alias_probe"

    @classmethod
    def _unalias(cls, tmp_path: Path, source: str) -> p.Result[str]:
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, package_name=cls.PACKAGE
        )
        (package / "core.py").write_text(
            "class Original:\n    pass\n", encoding=c.DEFAULT_ENCODING
        )
        consumer = package / "consumer.py"
        consumer.write_text(source, encoding=c.DEFAULT_ENCODING)
        with infra.rope_workspace(root) as rope:
            project = rope.rope_project
            module = u.Infra.resolve_pymodule(
                project, u.Infra.file_resource_at(project, consumer)
            )
            return u.Infra.unalias_own_package_imports(
                module, package=cls.PACKAGE, source=source
            )

    def test_a_published_alias_refuses_the_unalias(self, tmp_path: Path) -> None:
        """The published alias is the public name: the rename is refused loudly."""
        source = (
            f"from {self.PACKAGE}.core import Original as Publico\n"
            '__all__ = ("Publico",)\n'
            "VALUE = Publico\n"
        )
        result = self._unalias(tmp_path, source)
        tm.fail(result, has="Publico")
        tm.fail(result, has="__all__")

    def test_a_computed_export_list_refuses_the_unalias(self, tmp_path: Path) -> None:
        """Without a literal ``__all__`` the public names are unproven: refuse."""
        source = (
            f"from {self.PACKAGE}.core import Original as Publico\n"
            '__all__ = ["Pub" + "lico"]\n'
            "VALUE = Publico\n"
        )
        result = self._unalias(tmp_path, source)
        tm.fail(result, has="needs a literal __all__")

    def test_an_unpublished_alias_still_unaliases(self, tmp_path: Path) -> None:
        """A private alias keeps the native rename to the original binding."""
        source = f"from {self.PACKAGE}.core import Original as Local\nVALUE = Local\n"
        result = self._unalias(tmp_path, source)
        tm.ok(result)
        tm.that(
            result.value,
            eq=f"from {self.PACKAGE}.core import Original\nVALUE = Original\n",
        )
