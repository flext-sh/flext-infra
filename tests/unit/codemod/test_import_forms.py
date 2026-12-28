"""Every import outside the canonical lazy form is a named violation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from tests import FlextInfraTestRunner, c, config, t, tm, u


class TestsFlextInfraCodemodImportForms:
    """The verdict names the forbidden form and never the canonical one."""

    METHOD_IMPORT: ClassVar[str] = (
        "class Git:\n    @staticmethod\n    def read() -> type:\n"
        "        from PACKAGE._utilities._git import Refs\n\n        return Refs\n"
    )
    SUBFACADE: ClassVar[str] = f"{c.Infra.AUTOGEN_MARKER}\n{METHOD_IMPORT}"

    @staticmethod
    def _violations(tmp_path: Path, reader: str, source: str) -> tuple[str, ...]:
        """Judge one reader module of a package that publishes real exports.

        Returns:
            The message of every violation, all of them in the reader.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        name = package.name
        published = {
            "__init__.py": {"Owner": ".owner", "Service": ".services"},
            "services/__init__.py": {"Service": ".service"},
            "_utilities/__init__.py": {"Part": ".part"},
            "_utilities/_git/__init__.py": {"Refs": ".refs"},
        }
        modules = {
            "owner.py": "class Owner: ...\n",
            "services/service.py": "class Service: ...\n",
            "_utilities/part.py": "class Part: ...\n",
            "_utilities/_git/refs.py": "class Refs: ...\n",
            reader: source.replace("PACKAGE", name),
        }
        for relative, exports in published.items():
            target = package / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                "from flext_core.lazy import install_lazy_exports\n\n"
                f"_LAZY_IMPORTS: dict[str, str] = {exports!r}\n"
                f"__all__ = {tuple(exports)!r}\n\n"
                "install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)\n",
                encoding=c.DEFAULT_ENCODING,
            )
        for relative, text in modules.items():
            target = package / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding=c.DEFAULT_ENCODING)
        with (root / c.PYPROJECT_FILENAME).open(
            "a", encoding=c.DEFAULT_ENCODING
        ) as manifest:
            manifest.write(
                f"\n[project.entry-points.{c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP}]\n"
                f'own = "{name}.plugin : Plugin"\n'
            )
        issues = u.Infra.codemod_import_form_issues(root)
        tm.that(
            {issue.file for issue in issues}
            <= {(package / reader).resolve().relative_to(root.resolve()).as_posix()},
            eq=True,
        )
        tm.that(
            {(issue.code, issue.severity) for issue in issues}
            <= {
                (
                    c.Infra.CODEMOD_IMPORT_FORM_CODE,
                    c.Infra.GateSeverity.WARNING.value,
                )
            },
            eq=True,
        )
        # The form warns until the codemod converts every project.
        tm.that(u.Infra.codemod_import_law_issues(root), empty=True)
        return tuple(issue.message for issue in issues)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("reader", "source", "form"),
        [
            ("reader.py", "import PACKAGE\n", "binds a package object"),
            ("reader.py", "from PACKAGE import owner\n", "module object"),
            ("reader.py", "from PACKAGE import *\n", "star import"),
            ("reader.py", "from PACKAGE.owner import Owner\n", "is a module path"),
            ("reader.py", "from .owner import Owner\n", "relative import"),
            (
                "reader.py",
                "def read() -> None:\n    from PACKAGE import Owner\n",
                "outside the module header",
            ),
            *(
                ("reader.py", source, "loads a module by itself")
                for source in (
                    "import importlib\n\nimportlib.import_module('PACKAGE.owner')\n",
                    "import importlib as i\n\ni.import_module('PACKAGE.owner')\n",
                    "from importlib import import_module\n\nimport_module('x')\n",
                    "from importlib import import_module as load\n\nload('x')\n",
                    "from pkgutil import resolve_name\n",
                    "__import__('x')\n",
                    "import builtins\n\nbuiltins.__import__('x')\n",
                )
            ),
            (
                "reader.py",
                "def __getattr__(name: str) -> str:\n    return name\n",
                "replaces the lazy exports",
            ),
            ("reader.py", "class FlextLazyMember: ...\n", "is a stand-in"),
            ("reader.py", "def defer_lazy_bases() -> None: ...\n", "is a stand-in"),
            ("reader.py", "print(public_exports=())\n", "is a stand-in"),
            ("reader.py", "print(int.deferred_members)\n", "is a stand-in"),
            ("_config.py", "from PACKAGE import Service\n", "belongs to a later layer"),
            (
                "reader.py",
                "from PACKAGE import Owner as standin\n",
                "a stand-in for its name",
            ),
            (
                "reader.py",
                "from PACKAGE._utilities import Part\n",
                "belongs to another family or package",
            ),
            *(
                (
                    reader,
                    "from PACKAGE._utilities._git import Refs\n",
                    "belongs to another family or package",
                )
                for reader in (
                    "_utilities/reader.py",
                    "_utilities/_deep/reader.py",
                    "utilities.py",
                )
            ),
            ("services/other.py", "import yaml\n", "external library"),
            *(
                (reader, source, "external library `pytest`")
                for reader, source in (
                    ("services/other.py", "import pytest\n"),
                    ("services/conftest.py", "import pytest\n"),
                    ("_utilities/reader.py", "import pytest\n"),
                    ("../../tests/unit/reader.py", "from pytest import raises\n"),
                    ("../../tests/unit/reader.py", "import pytest as runner\n"),
                )
            ),
            ("../../tests/unit/reader.py", "import yaml\n", "external library"),
            (
                "_utilities/reader.py",
                "from PACKAGE import Service\n",
                "belongs to a later layer",
            ),
            ("_utilities/git.py", METHOD_IMPORT, "outside the module header"),
            (
                "_utilities/git.py",
                SUBFACADE.replace("._git import Refs", " import Part"),
                "outside the module header",
            ),
            (
                "_utilities/git.py",
                (
                    f"{SUBFACADE}\n\nif __debug__:\n"
                    "    from PACKAGE._utilities import Part\n"
                ),
                "outside the module header",
            ),
        ],
    )
    def test_forbidden_form_is_named(
        self, tmp_path: Path, reader: str, source: str, form: str
    ) -> None:
        """Each forbidden form is one violation that names itself."""
        messages = self._violations(tmp_path, reader, source)

        tm.that(len(messages), eq=1, msg=repr(messages))
        tm.that(messages[0], has=form)

    def test_a_subfacade_method_never_names_a_module(self, tmp_path: Path) -> None:
        """The module path keeps both refusals inside a generated subfacade."""
        messages = self._violations(
            tmp_path,
            "_utilities/git.py",
            self.SUBFACADE.replace("_git import", "_git.refs import"),
        )

        tm.that(len(messages), eq=2, msg=repr(messages))
        tm.that(messages[0], has="outside the module header")
        tm.that(messages[1], has="is a module path")

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("reader", "source"),
        [
            ("_utilities/git.py", SUBFACADE),
            ("../../tests/unit/reader.py", "import pytest\n"),
            ("../../tests/conftest.py", "import pytest\n"),
            ("../../conftest.py", "import pytest\n"),
            ("plugin.py", "import pytest\n"),
            (f"../{c.Infra.FRESH_IMPORT_PYTEST_PACKAGE}/reader.py", "import pytest\n"),
            ("reader.py", "from pathlib import Path\n\nfrom PACKAGE import Owner\n"),
            ("utilities.py", "from PACKAGE._utilities import Part\n"),
            ("_utilities/_git/other.py", "from PACKAGE._utilities._git import Refs\n"),
            ("_utilities/_deep/reader.py", "from PACKAGE._utilities import Part\n"),
            ("_config.py", "from PACKAGE._utilities import Part\n"),
            ("_config.py", "from PACKAGE._utilities._git import Refs\n"),
            ("__main__.py", "from PACKAGE import Service\n"),
            (
                "_utilities/reader.py",
                (
                    "import typing_extensions\n\nif typing_extensions.TYPE_CHECKING:\n"
                    "    from PACKAGE import Service\n"
                ),
            ),
            ("reader.py", "public_exports = ()\nprint(public_exports)\n"),
            (
                "reader.py",
                "from importlib.metadata import version\n\nNOTE = 'import_module'\n",
            ),
            (
                "reader.py",
                (
                    "class Reader:\n    def __getattr__(self, name: str) -> str:\n"
                    "        return name\n"
                ),
            ),
            (
                "reader.py",
                (
                    "from PACKAGE import Owner\n\n\n"
                    "def __getattr__(name: str) -> Owner:\n"
                    "    if name == 'owner':\n        return Owner.fetch_global()\n"
                    "    raise AttributeError(name)\n"
                ),
            ),
            (
                "_utilities/reader.py",
                (
                    "from typing import TYPE_CHECKING\n\n"
                    "if TYPE_CHECKING:\n    from PACKAGE import Service\n"
                ),
            ),
            (
                "_utilities/reader.py",
                (
                    "import typing\n\n"
                    "if typing.TYPE_CHECKING:\n    from PACKAGE import Service\n"
                ),
            ),
        ],
    )
    def test_canonical_form_is_admitted(
        self, tmp_path: Path, reader: str, source: str
    ) -> None:
        """The name from the lazy package that publishes it is never reported."""
        tm.that(self._violations(tmp_path, reader, source), empty=True)

    @staticmethod
    def test_an_indirect_map_of_an_installed_package_is_refused(
        tmp_path: Path, monkeypatch: t.Tests.MonkeyPatch
    ) -> None:
        """What an installed package publishes is never guessed from an unread map."""
        installed = tmp_path / "installed" / "indirect_lazy_probe"
        installed.mkdir(parents=True)
        (installed / c.Infra.INIT_PY).write_text(
            "from flext_core.lazy import install_lazy_exports\n\n"
            "_LAZY_IMPORTS = dict(Owner='.owner')\n\n"
            "install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        monkeypatch.syspath_prepend(installed.parent)
        root, package = u.Tests.create_lazy_init_workspace(tmp_path / "workspace")
        (package / "reader.py").write_text(
            f"from {installed.name} import Owner\n", encoding=c.DEFAULT_ENCODING
        )

        with FlextInfraTestRunner.nodes.raises(
            ValueError, match="lazy map is declared through _LAZY_IMPORTS"
        ):
            u.Infra.codemod_import_form_issues(root)

    @staticmethod
    def test_a_selection_is_judged_alone(tmp_path: Path) -> None:
        """An edit is judged by the sources it writes, with the same verdict."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        written, other = (package / name for name in ("written.py", "other.py"))
        for path in (written, other):
            path.write_text(f"import {package.name}\n", encoding=c.DEFAULT_ENCODING)

        whole = u.Infra.codemod_import_form_issues(root)
        selected = u.Infra.codemod_import_form_issues(root, (written,))

        tm.that(len(whole), eq=2)
        tm.that(selected, eq=tuple(i for i in whole if i.file.endswith("/written.py")))
        tm.that(u.Infra.codemod_import_form_issues(root, ()), empty=True)

    @staticmethod
    def test_scenario_data_is_not_a_reader(tmp_path: Path) -> None:
        """A scenario tree is data; a module directly in its root is a reader."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        (scenario_root,) = config.Infra.codegen.exclusions.scenario_data_roots
        for name in ("direct.py", "case/module.py"):
            target = root / scenario_root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(f"import {package.name}\n", encoding=c.DEFAULT_ENCODING)

        tm.that(
            [issue.file for issue in u.Infra.codemod_import_form_issues(root)],
            eq=[f"{scenario_root}/direct.py"],
        )


__all__: list[str] = ["TestsFlextInfraCodemodImportForms"]
