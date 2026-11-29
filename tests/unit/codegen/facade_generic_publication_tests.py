"""Facade composition preserves inherited generic classes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import c, m, p, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFacadeGenericPublication:
    """A generic member keeps its native class identity and parameters."""

    @staticmethod
    def _part() -> str:
        """Declare one generic summary beside a plain entry.

        Returns:
            The part module source.

        """
        return (
            "from flext_core import m\n\n\n"
            "class ModelsLedger:\n"
            '    """Ledger records."""\n\n'
            "    class Entry(m.BaseModel):\n"
            '        """One ledger entry."""\n\n'
            "        amount: int = 0\n\n"
            "    class Summary[V](m.RootModel[dict[str, V]]):\n"
            '        """One value per ledger file."""\n\n\n'
            "__all__: list[str] = ['ModelsLedger']\n"
        )

    @staticmethod
    def _workspace(tmp_path: Path) -> tuple[Path, Path, Path]:
        """Build one package with a model part and its generated facade.

        Returns:
            The repository root, the package directory and the facade path.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        sources = {
            "__init__.py": "",
            "_models/__init__.py": "",
            "_models/ledger.py": TestsFacadeGenericPublication._part(),
            "models.py": "",
            "_protocols/__init__.py": "",
            "protocols.py": (
                "class Protocols:\n    pass\n\n\n"
                "p = Protocols\n\n__all__: list[str] = ['Protocols', 'p']\n"
            ),
        }
        for relative, source in sources.items():
            path = package / relative
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        facade = package / "models.py"
        tm.ok(
            u.Cli.atomic_write_text_file(
                facade,
                f"{c.Infra.AUTOGEN_HEADER}\n"
                '"""Model facade."""\n\n'
                "from __future__ import annotations\n\n"
                "from flext_core import FlextModels\n\n"
                f"from {package.name}._models import ModelsLedger\n\n\n"
                "class Models(FlextModels):\n"
                '    """Models."""\n\n'
                "    class Ledger(ModelsLedger):\n"
                '        """Ledger namespace."""\n\n\n'
                "m = Models\n\n"
                "__all__: list[str] = ['Models', 'm']\n",
            )
        )
        return root, package, facade

    @classmethod
    def _rendered(cls, package: Path, facade: Path) -> str:
        """Render the facade twice, proving the second render is a no-op.

        Returns:
            The rendered facade source.

        """
        rendered = tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="m"))
        )
        tm.ok(u.Cli.atomic_write_text_file(facade, rendered))
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="m")),
            eq=rendered,
        )
        return rendered

    @classmethod
    def test_generic_member_keeps_its_identity_through_inheritance(
        cls, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """Specialize the same class through the composed runtime facade."""
        root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        tm.that(rendered, lacks="TypeAlias")
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name}.models import m\n"
            f"from {package.name}._models.ledger import ModelsLedger\n"
            "assert m.Ledger.Summary is ModelsLedger.Summary\n"
            "assert 'Summary' not in vars(m.Ledger)\n"
            "assert m.Ledger.Entry is ModelsLedger.Entry\n"
            "assert m.Ledger.Summary[int]({'a.csv': 1}).root == {'a.csv': 1}\n",
            cwd=root,
        )

    @classmethod
    def test_obsolete_type_only_publication_retires(cls, tmp_path: Path) -> None:
        """Discard a previously generated alias without removing its base."""
        _root, package, facade = cls._workspace(tmp_path)
        with_alias = (
            facade
            .read_text(encoding=c.DEFAULT_ENCODING)
            .replace(
                "from __future__ import annotations\n",
                "from __future__ import annotations\n\n"
                "from typing import TYPE_CHECKING, TypeAlias\n",
            )
            .replace(
                '        """Ledger namespace."""\n',
                '        """Ledger namespace."""\n\n'
                "        if TYPE_CHECKING:\n"
                "            Summary: TypeAlias = ModelsLedger.Summary\n",
            )
        )
        tm.ok(u.Cli.atomic_write_text_file(facade, with_alias))
        rendered = cls._rendered(package, facade)
        tm.that(rendered, lacks="TypeAlias")
        tm.that(rendered, has="class Ledger(ModelsLedger):")

    @staticmethod
    def test_real_facade_generic_member_subscripts_and_calls() -> None:
        """The published generic member types and runs through ``m.Infra``."""
        counts = m.Infra.ModScanCounts[m.Infra.ModScanFinding](entries=())
        tm.that(counts.findings, eq=0)
        tm.that(isinstance(counts, p.Infra.ModScanCounts), eq=True)
