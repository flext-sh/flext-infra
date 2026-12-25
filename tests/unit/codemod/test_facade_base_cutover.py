"""Public utility evidence for the facade-base semantic cutover.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, MutableMapping, Sequence
from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, infra, m, p, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraFacadeBaseCutover:
    """Exercise the facade-base phase only through ``u.Infra``."""

    installed: Path
    PARENT_CLASS = "ParentDeclaredModelFacade"
    OTHER_CLASS = "OtherDeclaredModelFacade"

    @staticmethod
    def _lazy_publication(submodule: str, *names: str) -> str:
        """Render the lazy publication a generated package ``__init__`` carries.

        Generated initializers publish every name through one
        ``install_lazy_exports(__name__, globals(), MappingProxyType({...}))``
        call mapping each name to its provider submodule.

        Returns:
            The publication statements for ``names``.

        """
        entries = "".join(f'        "{name}": "{submodule}",\n' for name in names)
        return (
            "from types import MappingProxyType\n"
            "from flext_core.lazy import install_lazy_exports\n"
            "install_lazy_exports(\n"
            "    __name__,\n"
            "    globals(),\n"
            "    MappingProxyType({\n"
            f"{entries}"
            "    }),\n"
            ")\n"
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("statement", "base", "rebind"),
        [
            ("from parent_pkg import m", "m", "m = FlextChildModels"),
            (
                "from parent_pkg import ParentDeclaredModelFacade as m",
                "m",
                "m = FlextChildModels",
            ),
            (
                "from parent_pkg import ParentDeclaredModelFacade as m",
                "m",
                "m: type[FlextChildModels] = FlextChildModels",
            ),
            (
                "from parent_pkg import m as _parent_m",
                "_parent_m",
                "m: type[FlextChildModels] = FlextChildModels",
            ),
        ],
    )
    # Why (suite budget): each case opens Rope workspaces and replans the edits
    # twice; a loaded host measured 2.22 s in the call phase against the 2 s
    # ordinary budget.
    @FlextInfraTestRunner.nodes.mark.slow
    def test_rebound_letter_base_extends_the_declared_class(
        self,
        tmp_path: Path,
        statement: str,
        base: str,
        rebind: str,
    ) -> None:
        """Test rebound letter base extends the declared class."""
        child, sources = self._workspace(
            tmp_path,
            f"{statement}\n\n\nclass FlextChildModels({base}):\n"
            f"    pass\n\n\n{rebind}\n",
        )
        edits = self._edits(tmp_path, sources, child)
        tm.that(tuple(edit.file_path for edit in edits), eq=(child.resolve(),))
        updated = edits[0].updated_source
        tm.that(updated, has=f"from parent_pkg import {self.PARENT_CLASS}\n")
        tm.that(updated, has=f"class FlextChildModels({self.PARENT_CLASS}):")
        tm.that(updated, has="\nm = FlextChildModels\n")
        tm.that(updated, lacks="import m")
        tm.that(updated, lacks="type[FlextChildModels]")
        replanned = self._edits(tmp_path, {**sources, child: updated}, child)
        tm.that(replanned, empty=True)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_eager_letter_reads_spell_the_parent_class(self, tmp_path: Path) -> None:
        """Test eager letter reads spell the parent class."""
        child, sources = self._workspace(
            tmp_path,
            "from parent_pkg import m\n\n\nclass FlextChildModels(m):\n"
            "    base = m.BaseModel\n\n"
            "    def later(self) -> object:\n        return m.BaseModel\n\n\n"
            "m = FlextChildModels\n",
        )
        updated = self._edits(tmp_path, sources, child)[0].updated_source
        tm.that(updated, has=f"    base = {self.PARENT_CLASS}.BaseModel\n")
        tm.that(updated, has="        return m.BaseModel\n")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("source", "expected"),
        [
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import m, Other\n\n\n"
                "def early(value: m.A, size: object = m.B) -> m.C:\n"
                "    return m.D\n\n\n"
                "class FlextChildModels(m, Other):\n    base = m.E  # caf\u00e9\n\n\n"
                "m = FlextChildModels\nlater = m.F\n",
                "from parent_pkg import {owner}, Other\n\n\n"
                "def early(value: {owner}.A, size: object = {owner}.B) "
                "-> {owner}.C:\n"
                "    return m.D\n\n\n"
                "class FlextChildModels({owner}, Other):\n"
                "    base = {owner}.E  # caf\u00e9\n\n\n"
                "m = FlextChildModels\nlater = m.F\n",
                id="letter-bound-twice",
            ),
            FlextInfraTestRunner.nodes.param(
                "from __future__ import annotations\n\n"
                "from parent_pkg import m\n\n\n"
                "def early(value: m.A, size: object = m.B) -> m.C:\n"
                "    return m.D\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n",
                "from __future__ import annotations\n\n"
                "from parent_pkg import {owner}\n\n\n"
                "def early(value: m.A, size: object = {owner}.B) -> m.C:\n"
                "    return m.D\n\n\n"
                "class FlextChildModels({owner}):\n    pass\n\n\n"
                "m = FlextChildModels\n",
                id="postponed-annotations-keep-the-letter",
            ),
            FlextInfraTestRunner.nodes.param(
                "from typing import TYPE_CHECKING\n\nfrom parent_pkg import m\n\n"
                "if TYPE_CHECKING:\n    from parent_pkg import {owner}\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n",
                "from typing import TYPE_CHECKING\n\n"
                "from parent_pkg import {owner}\n\n"
                "if TYPE_CHECKING:\n    from parent_pkg import {owner}\n\n\n"
                "class FlextChildModels({owner}):\n    pass\n\n\n"
                "m = FlextChildModels\n",
                id="type-only-owner-gains-its-runtime-import",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import m\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n"
                "from parent_pkg import {owner}\n",
                "from parent_pkg import {owner}\n\n\n"
                "class FlextChildModels({owner}):\n    pass\n\n\n"
                "m = FlextChildModels\nfrom parent_pkg import {owner}\n",
                id="owner-imported-after-its-use",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import {owner}\n"
                "from parent_pkg import m  # the parent letter\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n",
                "from parent_pkg import {owner}\n\n\n"
                "class FlextChildModels({owner}):\n    pass\n\n\n"
                "m = FlextChildModels\n",
                id="dropped-import-takes-its-comment",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import {owner}\n"
                "size = 1; from parent_pkg import m; other = 2\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n",
                "from parent_pkg import {owner}\nsize = 1; other = 2\n\n\n"
                "class FlextChildModels({owner}):\n    pass\n\n\n"
                "m = FlextChildModels\n",
                id="dropped-import-shares-its-line",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import {owner}\n"
                "size = 1; from parent_pkg import m; from parent_pkg import m\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n",
                "from parent_pkg import {owner}\nsize = 1\n\n\n"
                "class FlextChildModels({owner}):\n    pass\n\n\n"
                "m = FlextChildModels\n",
                id="two-dropped-imports-share-one-line",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import {owner}\n"
                "from parent_pkg import (\n    Other,  # kept\n    m,\n)\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n",
                "from parent_pkg import {owner}\n"
                "from parent_pkg import (\n    Other,  # kept\n)\n\n\n"
                "class FlextChildModels({owner}):\n    pass\n\n\n"
                "m = FlextChildModels\n",
                id="dropped-alias-after-a-commented-one",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import m\n\ntype Early = m.A\n\n\n"
                "class Generic[T: m.B](m.C):\n    pass\n\n\n"
                "class FlextChildModels[T](m):\n    type Nested = m.D\n\n"
                "    def later[V: m.E](self, value: V) -> m.F:\n"
                "        return m.G\n\n\n"
                "m = FlextChildModels\ntype Late = m.H\n",
                "from parent_pkg import {owner}\n\ntype Early = {owner}.A\n\n\n"
                "class Generic[T: {owner}.B]({owner}.C):\n    pass\n\n\n"
                "class FlextChildModels[T]({owner}):\n    type Nested = {owner}.D\n\n"
                "    def later[V: m.E](self, value: V) -> {owner}.F:\n"
                "        return m.G\n\n\n"
                "m = FlextChildModels\ntype Late = m.H\n",
                id="letter-in-type-parameters",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import m as parent_m\n\ntype Early = parent_m.A\n\n\n"
                "class FlextChildModels[T: parent_m.B](parent_m):\n"
                "    def later[V: parent_m.C](self, value: V) -> parent_m.D:\n"
                "        return parent_m.E\n\n\n"
                "m: type[FlextChildModels] = FlextChildModels\n",
                "from parent_pkg import {owner}\n\ntype Early = {owner}.A\n\n\n"
                "class FlextChildModels[T: {owner}.B]({owner}):\n"
                "    def later[V: {owner}.C](self, value: V) -> {owner}.D:\n"
                "        return {owner}.E\n\n\n"
                "m = FlextChildModels\n",
                id="private-alias-in-type-parameters",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import {owner}, m\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n",
                "from parent_pkg import {owner}\n\n\n"
                "class FlextChildModels({owner}):\n    pass\n\n\n"
                "m = FlextChildModels\n",
                id="owner-already-imported",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import {owner}\nfrom parent_pkg import m\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n",
                "from parent_pkg import {owner}\n\n\n"
                "class FlextChildModels({owner}):\n    pass\n\n\n"
                "m = FlextChildModels\n",
                id="owner-already-imported-by-another-statement",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import (\n    Other,  # kept\n    m,\n)\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n",
                "from parent_pkg import (\n    Other,  # kept\n    {owner},\n)\n\n\n"
                "class FlextChildModels({owner}):\n    pass\n\n\n"
                "m = FlextChildModels\n",
                id="import-comment-survives",
            ),
            FlextInfraTestRunner.nodes.param(
                "from parent_pkg import m as parent_m\n\n\n"
                "class FlextChildModels(parent_m):\n"
                "    def later(self, parent_m: str) -> str:\n"
                "        return parent_m\n\n\n"
                "m = FlextChildModels\n",
                "from parent_pkg import {owner}\n\n\n"
                "class FlextChildModels({owner}):\n"
                "    def later(self, parent_m: str) -> str:\n"
                "        return parent_m\n\n\n"
                "m = FlextChildModels\n",
                id="parameter-shadows-the-private-alias",
            ),
        ],
    )
    def test_each_read_follows_the_binding_it_evaluates(
        self, tmp_path: Path, source: str, expected: str
    ) -> None:
        """Reads that run before the rebind name the parent; later ones do not."""
        child, sources = self._workspace(
            tmp_path, source.replace("{owner}", self.PARENT_CLASS)
        )
        updated = self._edits(tmp_path, sources, child)[0].updated_source
        tm.that(updated, eq=expected.replace("{owner}", self.PARENT_CLASS))
        runtime = tmp_path / "runtime"
        runtime.mkdir()
        (runtime / "parent_pkg.py").write_text(
            "class Members(type):\n"
            "    def __getattr__(cls, name):\n"
            "        if name.startswith('_'):\n"
            "            raise AttributeError(name)\n"
            "        return type(name, (), {})\n\n\n"
            f"class {self.PARENT_CLASS}(metaclass=Members):\n    pass\n\n\n"
            f"m = {self.PARENT_CLASS}\n\n\n"
            "class Other(metaclass=Members):\n    pass\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (runtime / "candidate.py").write_text(updated, encoding=c.DEFAULT_ENCODING)
        tm.ok(
            u.Cli.run(
                (sys.executable, "-c", "import candidate"),
                m.Cli.RunRequest(
                    cwd=runtime,
                    env={c.Infra.ORCHESTRATOR_ENV_PYTHONPATH: str(runtime)},
                ),
            )
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_owner_name_bound_to_something_else_is_refused(
        self, tmp_path: Path
    ) -> None:
        """A name the module already gives another meaning is refused by its line."""
        child, sources = self._workspace(
            tmp_path,
            f"from parent_pkg import m\n\n\nclass {self.PARENT_CLASS}:\n    pass\n\n\n"
            "class FlextChildModels(m):\n    pass\n\n\nm = FlextChildModels\n",
        )
        with FlextInfraTestRunner.nodes.raises(
            ValueError,
            match=rf"models\.py:4: {self.PARENT_CLASS} is already bound locally",
        ):
            self._plan(tmp_path, sources, child)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_module_alias_uses_the_binding_before_assignment(
        self,
        tmp_path: Path,
    ) -> None:
        """Resolve an imported module alias through its actual source identity."""
        child, sources = self._workspace(
            tmp_path,
            """from parent_pkg import m

class FlextChildModels(m):
    pass

m = FlextChildModels
""",
        )
        parent = tmp_path / "parent/src/parent_pkg"
        sources[parent / "prior.py"] = """class DeclaredAncestor:
    pass

__all__ = ['DeclaredAncestor']
"""
        sources[parent / "models.py"] = f"""from parent_pkg import prior

previous = prior

class {self.PARENT_CLASS}(previous.DeclaredAncestor):
    pass

m = {self.PARENT_CLASS}
__all__ = [{self.PARENT_CLASS!r}, 'm']
"""
        updated = self._edits(tmp_path, sources, child)[0].updated_source
        tm.that(updated, has=f"class FlextChildModels({self.PARENT_CLASS}):")
        sources[child] = updated
        for path, source in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, source))
        consumer = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from child_pkg.models import FlextChildModels; "
                        "from parent_pkg.prior import DeclaredAncestor; "
                        "assert isinstance(FlextChildModels(), DeclaredAncestor)"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=tmp_path,
                    env={
                        "PYTHONPATH": os.pathsep.join(
                            (str(parent.parent), str(child.parent.parent)),
                        ),
                    },
                ),
            ),
        )
        tm.that(u.Cli.process_succeeded(consumer.outcome), eq=True, msg=consumer.stderr)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_every_letter_base_of_a_composed_facade_extends_its_own_parent(
        self,
        tmp_path: Path,
    ) -> None:
        """A facade composing two parents by letter rewires each to its class."""
        child, sources = self._workspace(
            tmp_path,
            "from other_pkg import m as other_m\nfrom parent_pkg import m\n\n\n"
            "class FlextChildModels(m, other_m):\n    base = m.BaseModel\n"
            "    other = other_m.BaseModel\n\n\nm = FlextChildModels\n",
        )
        other = tmp_path / "other/src/other_pkg"
        sources[other / "__init__.py"] = (
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            f"    from .models import {self.OTHER_CLASS}, m\n"
            f"{self._lazy_publication('.models', self.OTHER_CLASS, 'm')}"
            f"__all__ = [{self.OTHER_CLASS!r}, 'm']\n"
        )
        sources[other / "models.py"] = (
            "from base_pkg import m\n"
            f"class {self.OTHER_CLASS}(m):\n    pass\n"
            f"m = {self.OTHER_CLASS}\n"
            f"__all__ = [{self.OTHER_CLASS!r}, 'm']\n"
        )
        edits = self._edits(tmp_path, sources, child)
        tm.that(tuple(edit.file_path for edit in edits), eq=(child.resolve(),))
        updated = edits[0].updated_source
        tm.that(updated, has=f"from other_pkg import {self.OTHER_CLASS}\n")
        tm.that(updated, has=f"from parent_pkg import {self.PARENT_CLASS}\n")
        tm.that(
            updated,
            has=f"class FlextChildModels({self.PARENT_CLASS}, {self.OTHER_CLASS}):",
        )
        tm.that(updated, has=f"    base = {self.PARENT_CLASS}.BaseModel\n")
        tm.that(updated, has=f"    other = {self.OTHER_CLASS}.BaseModel\n")
        tm.that(updated, has="\nm = FlextChildModels\n")
        tm.that(updated, lacks="other_m")
        tm.that(updated, lacks="import m\n")
        tm.that(
            edits[0].changes,
            eq=(
                f"extended other_pkg.{self.OTHER_CLASS} in FlextChildModels",
                f"extended parent_pkg.{self.PARENT_CLASS} in FlextChildModels",
            ),
        )
        replanned = self._edits(tmp_path, {**sources, child: updated}, child)
        tm.that(replanned, empty=True)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_letter_base_without_rebind_is_untouched(self, tmp_path: Path) -> None:
        """Test letter base without rebind is untouched."""
        child, sources = self._workspace(
            tmp_path,
            "from parent_pkg import m\n\n\nclass ChildService(m):\n    pass\n",
        )
        tm.that(self._edits(tmp_path, sources, child), empty=True)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_undeclared_letter_owner_fails_the_plan(self, tmp_path: Path) -> None:
        """Test undeclared letter owner fails the plan."""
        child, sources = self._workspace(
            tmp_path,
            "from parent_pkg import m\n\n\nclass FlextChildModels(m):\n    pass\n\n\n"
            "m = FlextChildModels\n",
            parent_exports=(self.PARENT_CLASS,),
        )
        tm.fail(self._plan(tmp_path, sources, child), has="is not declared")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_facade_classes_derive_every_published_letter(
        self,
        tmp_path: Path,
    ) -> None:
        """The declaring repository root is the only derivation surface."""
        _child, sources = self._workspace(tmp_path, "")
        parent = tmp_path / "parent"
        for path, source in sources.items():
            if path.is_relative_to(parent):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding="utf-8")
        u.Tests.initialize_git_repo(parent)
        tm.that(
            u.Infra.facade_classes("parent_pkg", source_root=parent),
            eq={"m": self.PARENT_CLASS},
        )

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("consumer", ["workspace", "member"])
    def test_facade_classes_read_a_declared_sibling_without_installation(
        self,
        tmp_path: Path,
        consumer: str,
    ) -> None:
        """Derive the parent contract from the declared workspace source graph."""
        child, sources = self._workspace(tmp_path, "")
        for path, source in sources.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        # A declared member is an import root only when it is checked out.
        for member in ("parent", "child"):
            u.Tests.initialize_git_repo(tmp_path / member)
        (tmp_path / ".gitmodules").write_text(
            '[submodule "parent"]\npath = parent\n'
            "url = https://example.org/parent.git\n"
            '[submodule "child"]\npath = child\n'
            "url = https://example.org/child.git\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(
            u.Infra.facade_classes(
                "parent_pkg",
                source_root=tmp_path if consumer == "workspace" else child.parents[2],
            ),
            eq={"m": self.PARENT_CLASS},
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_composite_facade_cuts_over_every_letter(self, tmp_path: Path) -> None:
        """A facade binding several parent letters cuts over all of them."""
        parent = tmp_path / "parent/src/parent_pkg"
        second = tmp_path / "second/src/second_pkg"
        child = tmp_path / "child/src/child_pkg/protocols.py"
        second_publication = self._lazy_publication(
            ".protocols",
            "SecondDeclaredProtocols",
            "p",
        )
        sources = {
            parent / "__init__.py": (
                "from typing import TYPE_CHECKING\n"
                "if TYPE_CHECKING:\n"
                f"    from .models import {self.PARENT_CLASS}, m\n"
                f"{self._lazy_publication('.models', self.PARENT_CLASS, 'm')}"
                f"__all__ = [{self.PARENT_CLASS!r}, 'm']\n"
            ),
            parent / "models.py": (
                "from base_pkg import m\n"
                f"class {self.PARENT_CLASS}(m):\n    pass\n"
                f"m = {self.PARENT_CLASS}\n"
                f"__all__ = [{self.PARENT_CLASS!r}, 'm']\n"
            ),
            second / "__init__.py": (
                "from typing import TYPE_CHECKING\n"
                "if TYPE_CHECKING:\n"
                "    from .protocols import SecondDeclaredProtocols, p\n"
                f"{second_publication}"
                "__all__ = ['SecondDeclaredProtocols', 'p']\n"
            ),
            second / "protocols.py": (
                "class SecondDeclaredProtocols:\n    pass\n"
                "p = SecondDeclaredProtocols\n"
                "__all__ = ['SecondDeclaredProtocols', 'p']\n"
            ),
            child: (
                "from parent_pkg import m\n"
                "from second_pkg import p\n\n\n"
                "class FlextChildProtocols(m, p):\n    pass\n\n\n"
                "m = FlextChildProtocols\n"
                "p = FlextChildProtocols\n"
                "__all__ = ['FlextChildProtocols', 'm', 'p']\n"
            ),
        }

        updated = self._edits(tmp_path, sources, child)[0].updated_source

        tm.that(
            updated,
            has=(
                f"class FlextChildProtocols({self.PARENT_CLASS}, "
                "SecondDeclaredProtocols):"
            ),
        )
        tm.that(updated, has=f"from parent_pkg import {self.PARENT_CLASS}\n")
        tm.that(updated, has="from second_pkg import SecondDeclaredProtocols\n")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_lazy_published_letter_resolves_the_declared_class(
        self,
        tmp_path: Path,
    ) -> None:
        """A letter published only through the generated lazy map resolves.

        The package binds the letter nowhere else (no TYPE_CHECKING import):
        the ``install_lazy_exports`` publication alone names its provider.
        """
        parent = tmp_path / "parent/src/parent_pkg"
        child = tmp_path / "child/src/child_pkg/models.py"
        sources = {
            parent / "__init__.py": (
                f"__all__ = [{self.PARENT_CLASS!r}, 'm']\n"
                f"{self._lazy_publication('.models', self.PARENT_CLASS, 'm')}"
            ),
            parent / "models.py": (
                "from base_pkg import m\n"
                f"class {self.PARENT_CLASS}(m):\n    pass\n"
                f"m = {self.PARENT_CLASS}\n"
                f"__all__ = [{self.PARENT_CLASS!r}, 'm']\n"
            ),
            child: (
                "from parent_pkg import m\n\n\n"
                "class FlextChildModels(m):\n    pass\n\n\n"
                "m = FlextChildModels\n"
            ),
        }

        updated = self._edits(tmp_path, sources, child)[0].updated_source

        tm.that(updated, has=f"class FlextChildModels({self.PARENT_CLASS}):")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_annotation_without_value_preserves_the_bound_facade(
        self,
        tmp_path: Path,
    ) -> None:
        """A later annotation leaves an existing Python name binding intact."""
        child, sources = self._workspace(
            tmp_path,
            "from parent_pkg import m\n\nclass FlextChildModels(m):\n    pass\n"
            "m = FlextChildModels\n",
        )
        parent = tmp_path / "parent/src/parent_pkg/models.py"
        sources[parent] += f"m: type[{self.PARENT_CLASS}]\n"

        updated = self._edits(tmp_path, sources, child)[0].updated_source

        tm.that(updated, has=f"class FlextChildModels({self.PARENT_CLASS}):")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("guard_import", "guard"),
        [
            ("from typing import TYPE_CHECKING", "TYPE_CHECKING"),
            ("import typing", "typing.TYPE_CHECKING"),
            ("import typing_extensions", "typing_extensions.TYPE_CHECKING"),
        ],
    )
    def test_type_only_self_import_does_not_override_lazy_publication(
        self,
        tmp_path: Path,
        guard_import: str,
        guard: str,
    ) -> None:
        """Static self-imports do not create runtime facade binding cycles."""
        _child, sources = self._workspace(tmp_path, "")
        parent = tmp_path / "parent"
        sources[parent / "src/parent_pkg/__init__.py"] = (
            f"{guard_import}\n"
            f"{self._lazy_publication('.models', self.PARENT_CLASS, 'm')}"
            f"if {guard}:\n"
            f"    from parent_pkg import {self.PARENT_CLASS}, m\n"
            f"__all__ = [{self.PARENT_CLASS!r}, 'm']\n"
        )
        for path, source in sources.items():
            if path.is_relative_to(parent):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding="utf-8")
        u.Tests.initialize_git_repo(parent)

        tm.that(
            u.Infra.facade_classes("parent_pkg", source_root=parent),
            eq={"m": self.PARENT_CLASS},
        )

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "runtime_binding",
        [
            "from .models import {owner}, m\n",
            "class {owner}:\n    pass\nm = {owner}\n",
            "from .models import {owner}\nm: type[{owner}] = {owner}\n",
        ],
    )
    def test_type_checking_else_preserves_runtime_class_bindings(
        self,
        tmp_path: Path,
        runtime_binding: str,
    ) -> None:
        """Only the runtime else arm supplies imports, classes, and aliases."""
        child, sources = self._workspace(
            tmp_path,
            "from parent_pkg import m\nclass FlextChildModels(m):\n    pass\n"
            "m = FlextChildModels\n",
        )
        runtime = runtime_binding.format(owner=self.PARENT_CLASS)
        sources[tmp_path / "parent/src/parent_pkg/__init__.py"] = (
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            f"    from parent_pkg import {self.PARENT_CLASS}, m\n"
            "else:\n"
            + "".join(f"    {line}\n" for line in runtime.splitlines())
            + f"__all__ = [{self.PARENT_CLASS!r}, 'm']\n"
        )

        updated = self._edits(tmp_path, sources, child)[0].updated_source

        tm.that(updated, has=f"class FlextChildModels({self.PARENT_CLASS}):")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("after_lazy_map", [False, True])
    def test_runtime_self_import_still_fails_with_lazy_publication(
        self,
        tmp_path: Path,
        *,
        after_lazy_map: bool,
    ) -> None:
        """A lazy entry never hides a real module-scope circular binding."""
        child, sources = self._workspace(
            tmp_path,
            "from parent_pkg import m\nclass FlextChildModels(m):\n    pass\n"
            "m = FlextChildModels\n",
        )
        init = tmp_path / "parent/src/parent_pkg/__init__.py"
        binding = f"from parent_pkg import {self.PARENT_CLASS}, m\n"
        sources[init] = (
            sources[init] + binding if after_lazy_map else binding + sources[init]
        )

        tm.fail(self._plan(tmp_path, sources, child), has="cyclic facade binding")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "last_binding",
        [
            "m = {owner}\n",
            "m: type[{owner}] = {owner}\n",
            "if runtime_condition:\n    m = {owner}\n",
        ],
    )
    def test_last_runtime_binding_wins_over_earlier_binding(
        self,
        tmp_path: Path,
        last_binding: str,
    ) -> None:
        """Imports, classes, aliases, and ordinary guards keep their ordering."""
        child, sources = self._workspace(
            tmp_path,
            "from parent_pkg import m\nclass FlextChildModels(m):\n    pass\n"
            "m = FlextChildModels\n",
        )
        sources[tmp_path / "parent/src/parent_pkg/__init__.py"] = (
            "from typing import TYPE_CHECKING\n"
            "from parent_pkg import m\n"
            f"class {self.PARENT_CLASS}:\n    pass\n"
            f"class {self.OTHER_CLASS}:\n    pass\n"
            f"m = {self.PARENT_CLASS}\n"
            + last_binding.format(owner=self.OTHER_CLASS)
            + "if TYPE_CHECKING:\n"
            f"    m = {self.PARENT_CLASS}\n"
            f"__all__ = [{self.PARENT_CLASS!r}, {self.OTHER_CLASS!r}, 'm']\n"
        )

        updated = self._edits(tmp_path, sources, child)[0].updated_source

        tm.that(updated, has=f"class FlextChildModels({self.OTHER_CLASS}):")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_type_only_publication_without_runtime_owner_fails(
        self,
        tmp_path: Path,
    ) -> None:
        """Static declarations alone cannot publish a runtime facade owner."""
        child, sources = self._workspace(
            tmp_path,
            "from parent_pkg import m\nclass FlextChildModels(m):\n    pass\n"
            "m = FlextChildModels\n",
        )
        sources[tmp_path / "parent/src/parent_pkg/__init__.py"] = (
            "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n"
            f"    from .models import {self.PARENT_CLASS}, m\n"
            f"__all__ = [{self.PARENT_CLASS!r}, 'm']\n"
        )

        tm.fail(self._plan(tmp_path, sources, child), has="is not declared")

    def _workspace(
        self,
        tmp_path: Path,
        child_source: str,
        *,
        parent_exports: Sequence[str] = (),
    ) -> tuple[Path, MutableMapping[Path, str]]:
        """Declare a parent whose class name no package naming could infer.

        Returns:
            The resulting ``tuple[Path, MutableMapping[Path, str]]``.

        """
        exports = parent_exports or (self.PARENT_CLASS, "m")
        parent = tmp_path / "parent/src/parent_pkg"
        child = tmp_path / "child/src/child_pkg/models.py"
        return child, {
            parent / "__init__.py": (
                "from typing import TYPE_CHECKING\n"
                "if TYPE_CHECKING:\n"
                f"    from .models import {self.PARENT_CLASS}, m\n"
                f"{self._lazy_publication('.models', self.PARENT_CLASS, 'm')}"
                f"__all__ = [{self.PARENT_CLASS!r}, 'm']\n"
            ),
            parent / "models.py": (
                "from base_pkg import m\n"
                f"class {self.PARENT_CLASS}(m):\n    pass\n"
                f"m = {self.PARENT_CLASS}\n"
                f"__all__ = {list(exports)!r}\n"
            ),
            child: child_source,
        }

    @FlextInfraTestRunner.nodes.fixture(autouse=True)
    def _installed(self, installed_dependency_path: Path) -> None:
        """Expose the import root where the parent package is installed."""
        self.installed = installed_dependency_path

    def _plan(
        self,
        tmp_path: Path,
        sources: Mapping[Path, str],
        child: Path,
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan the facade-base phase the native detector selects for ``child``.

        The child project is the scope, as in production: its sources are
        committed checkout files (Git owns the inventory) and the parent is an
        installed dependency, never a sibling tree inside the scope.

        Returns:
            The originating immutable result view of semantic migration edits.

        """
        root = tmp_path / "child"
        consumer: dict[Path, str] = {}
        for path, source in sources.items():
            if path.is_relative_to(root):
                consumer[path] = source
                target = path
            else:
                # Every other project is a dependency: install it from its src.
                dependency = path.relative_to(tmp_path)
                target = self.installed.joinpath(*dependency.parts[2:])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding=c.DEFAULT_ENCODING)
        package_init = child.parent / c.Infra.INIT_PY
        if package_init not in consumer:
            package_init.write_text("", encoding=c.DEFAULT_ENCODING)
        u.Tests.initialize_git_repo(root)
        with infra.rope_workspace(root) as rope:
            return u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.FACADE_BASE,
                rope_workspace=rope,
                sources=consumer,
            )

    def _edits(
        self,
        tmp_path: Path,
        sources: Mapping[Path, str],
        child: Path,
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Return the successful plan's edits.

        Returns:
            The successful plan's edits.

        """
        planned = self._plan(tmp_path, sources, child)
        tm.ok(planned)
        return planned.value
