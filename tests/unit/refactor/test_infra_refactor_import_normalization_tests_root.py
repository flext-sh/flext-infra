"""Import-law engine: tests tier root fixed points.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, tm, u
from tests.unit.refactor import TestsFlextInfraRefactorImportNormalizationSupport

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraRefactorImportNormalizationTestsRoot(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """The tests tier root and its family letters reach a fixed point."""

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_tests_family_letter_binds_upstream_not_tier_root(
        cls, tmp_path: Path
    ) -> None:
        """A tests family module keeps its own letter from the upstream facade."""
        project, _ = cls._project(tmp_path)
        tier = project / "tests"
        cls._lazy_init(tier, {"u": ".utilities"})
        (tier / "utilities.py").write_text(
            "from demo_pkg import u as upstream_u\n"
            "class u(upstream_u):\n"
            "    pass\n"
            "__all__: list[str] = ['u']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        cls._lazy_init(tier / "_utilities", {"DemoTools": ".tools"})
        target = tier / "_utilities" / "tools.py"
        source = (
            "from demo_pkg import u\n"
            "\n"
            "\n"
            "def render(value: str) -> str:\n"
            "    return u.render(value)\n"
        )
        first = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=target,
                source=source,
            )
        )
        second = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=target,
                source=first,
            )
        )
        tm.that(first, has="from demo_pkg import u")
        tm.that(first, lacks="from tests import u")
        tm.that(second, eq=first)

    @staticmethod
    def _letter_source(
        provider: str, letter: str, member: str, *, guarded: bool = False
    ) -> str:
        """Write a family module that reads one upstream member.

        Returns:
            A module reading the member as a base, or as an annotation when the
            import is guarded.

        """
        if guarded:
            return (
                "from __future__ import annotations\n\n"
                "from typing import TYPE_CHECKING\n\n"
                f"if TYPE_CHECKING:\n    from {provider} import {letter}\n\n\n"
                f"class DemoClient:\n    value: {letter}.{member}\n\n\n"
                "__all__: list[str] = ['DemoClient']\n"
            )
        return (
            f"from {provider} import {letter}\n\n\n"
            f"class DemoClient:\n    class Inner({letter}.{member}):\n"
            "        pass\n\n\n"
            "__all__: list[str] = ['DemoClient']\n"
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("guarded", [False, True])
    @FlextInfraTestRunner.nodes.mark.parametrize("letter", ["p", "u"])
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("graph", "route"),
        [
            ((("mid_pkg",), ""), ("Result", "base_pkg", "mid_pkg")),
            ((("solo_pkg", "deep_pkg"), ""), ("Result", "base_pkg", "deep_pkg")),
            (
                (("solo_pkg", "deep_pkg"), "solo_pkg"),
                ("Result", "base_pkg", "solo_pkg"),
            ),
            (
                (("solo_pkg", "deep_pkg"), "solo_pkg"),
                ("Extra", "mid_pkg", "deep_pkg"),
            ),
            ((("solo_pkg", "deep_pkg"), ""), ("Result", "deep_pkg", "deep_pkg")),
            ((("solo_pkg", "deep_pkg"), ""), ("Solo", "solo_pkg", "solo_pkg")),
        ],
        ids=[
            "ancestor-to-direct-parent",
            "longer-chain",
            "declared-primary",
            "primary-lacks-member",
            "already-elected",
            "only-parent-with-member",
        ],
    )
    def test_family_letter_comes_from_the_elected_direct_parent(
        cls,
        tmp_path: Path,
        graph: tuple[tuple[str, ...], str],
        route: tuple[str, str, str],
        letter: str,
        *,
        guarded: bool,
    ) -> None:
        """An own or later letter moves to the one elected parent, in place."""
        member, imported, elected = route
        project, package = cls._election_project(tmp_path, letter, *graph)
        module = package / u.Infra.facade_families()["p"].directory / "client.py"
        module.parent.mkdir()
        source = cls._letter_source(imported, letter, member, guarded=guarded)
        expected = cls._letter_source(elected, letter, member, guarded=guarded)

        for current in (source, expected):
            tm.ok(
                u.Infra.normalize_import_source(
                    project_root=project, file_path=module, source=current
                ),
                eq=expected,
            )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("parents", "finding"),
        [
            (("mid_pkg",), "letter p comes from mid_pkg, not base_pkg"),
            (("solo_pkg", "mid_pkg"), "['mid_pkg', 'solo_pkg'] tie"),
        ],
        ids=["elected-elsewhere", "tie"],
    )
    def test_undeclared_project_is_only_warned(
        cls,
        tmp_path: Path,
        capsys: FlextInfraTestRunner.nodes.CaptureFixture[str],
        parents: tuple[str, ...],
        finding: str,
    ) -> None:
        """A project without its own severity keeps the import and sees why."""
        project, package = cls._election_project(tmp_path, "p", parents, severity="")
        module = package / u.Infra.facade_families()["p"].directory / "client.py"
        module.parent.mkdir()
        source = cls._letter_source("base_pkg", "p", "Result")

        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            eq=source,
        )
        captured = capsys.readouterr()
        tm.that("".join((captured.out + captured.err).split("\n")), has=finding)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_facade_module_keeps_the_parents_it_declares(cls, tmp_path: Path) -> None:
        """The module that declares the parents is never rerouted by them."""
        project, package = cls._election_project(tmp_path, "p", ("mid_pkg",))
        module = package / f"{u.Infra.facade_families()['p'].module}.py"
        source = (
            "from base_pkg import p as base_p\n"
            "from mid_pkg import p as mid_p\n\n\n"
            "class DemoFacade(mid_p):\n"
            "    class Nested(base_p.Result):\n        pass\n\n\n"
            "p = DemoFacade\n"
            "__all__: list[str] = ['DemoFacade', 'p']\n"
        )
        module.write_text(source, encoding=c.DEFAULT_ENCODING)

        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            eq=source,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("parents", "cyclic", "refusal"),
        [
            (
                ("solo_pkg", "mid_pkg"),
                False,
                [
                    "client.py: letter p",
                    "['mid_pkg', 'solo_pkg'] tie",
                    "Infra.tooling.import-law.primary-upstream",
                ],
            ),
            (("mid_pkg",), True, ["cycle", "demo_pkg._protocols.client"]),
        ],
        ids=["tie", "cycle"],
    )
    def test_refused_election_keeps_the_source(
        cls,
        tmp_path: Path,
        parents: tuple[str, ...],
        refusal: list[str],
        *,
        cyclic: bool,
    ) -> None:
        """A tie or a repair that closes a cycle is reported, never written."""
        project, package = cls._election_project(tmp_path, "p", parents)
        family = u.Infra.facade_families()["p"]
        module = package / family.directory / "client.py"
        module.parent.mkdir()
        source = cls._letter_source("base_pkg", "p", "Result")
        module.write_text(source, encoding=c.DEFAULT_ENCODING)
        if cyclic:
            parent = package.parent / "mid_pkg" / f"{family.module}.py"
            parent.write_text(
                "from demo_pkg._protocols.client import DemoClient\n"
                + parent.read_text(encoding=c.DEFAULT_ENCODING),
                encoding=c.DEFAULT_ENCODING,
            )

        tm.fail(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            has=refusal,
        )
        tm.that(module.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
