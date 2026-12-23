"""Workspace composition read only from the committed ``.gitmodules``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import c, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitSubmoduleComposition:
    """One ``.gitmodules`` owner, its recorded gitlinks and its back edges."""

    @staticmethod
    def _member(
        root: Path,
        name: str,
        runtime: Sequence[str],
        groups: Sequence[str],
    ) -> Path:
        """Create one committed member repository declaring its own deps.

        Returns:
            The member repository root.

        """
        member = root / name
        member.mkdir(parents=True)
        u.Tests.initialize_git_repo(member)
        TestsFlextInfraGitSubmoduleComposition._manifest(member, runtime, groups)
        u.Tests.commit_git_changes(member, f"declare {name}")
        return member

    @staticmethod
    def _manifest(member: Path, runtime: Sequence[str], groups: Sequence[str]) -> None:
        """Write one member's own PEP 621 runtime and group dependencies."""
        quoted_runtime = ", ".join(f'"{item}"' for item in runtime)
        quoted_groups = ", ".join(f'"{item}"' for item in groups)
        (member / c.PYPROJECT_FILENAME).write_text(
            f'[project]\nname = "{member.name}"\n'
            f"dependencies = [{quoted_runtime}]\n\n"
            f"[dependency-groups]\ndev = [{quoted_groups}]\n",
            encoding=c.DEFAULT_ENCODING,
        )

    @classmethod
    def _declared_members(
        cls,
        tmp_path: Path,
        graph: Mapping[str, tuple[Sequence[str], Sequence[str]]],
    ) -> Path:
        """Declare materialized members whose manifests carry ``graph``.

        The dependency graph reads only the ``.gitmodules`` declarations and
        each materialized member's ``pyproject.toml``; recorded gitlinks and
        commits are not part of it, so nothing is cloned or committed.

        Returns:
            The superproject root.

        """
        parent = tmp_path / "workspace"
        parent.mkdir()
        u.Tests.git_run(parent, "init", "--quiet")
        sections: list[str] = []
        for name, (runtime, groups) in graph.items():
            member = parent / name
            member.mkdir()
            u.Tests.git_run(member, "init", "--quiet")
            cls._manifest(member, runtime, groups)
            sections.append(
                f'[submodule "{name}"]\n\tpath = {name}\n'
                f"\turl = https://example.test/fleet/{name}.git\n"
            )
        (parent / c.Infra.GITMODULES).write_text(
            "".join(sections), encoding=c.DEFAULT_ENCODING
        )
        return parent

    @classmethod
    def _workspace(
        cls,
        tmp_path: Path,
        graph: Mapping[str, tuple[Sequence[str], Sequence[str]]],
    ) -> Path:
        """Compose a real superproject whose submodules declare ``graph``.

        Returns:
            The superproject root with every gitlink committed.

        """
        parent = tmp_path / "workspace"
        parent.mkdir()
        u.Tests.initialize_git_repo(parent)
        for name, (runtime, groups) in graph.items():
            member = cls._member(tmp_path / "origins", name, runtime, groups)
            u.Tests.git_run(
                parent,
                "-c",
                "protocol.file.allow=always",
                "submodule",
                "add",
                "--quiet",
                "-b",
                c.Infra.GIT_MAIN,
                str(member),
                name,
            )
            u.Tests.git_run(
                parent,
                "config",
                "--file",
                c.Infra.GITMODULES,
                f"submodule.{name}.url",
                f"https://example.test/fleet/{name}.git",
            )
        u.Tests.commit_git_changes(parent, "compose members")
        return parent

    @staticmethod
    def test_declarations_carry_path_url_branch_and_managed_flag(
        tmp_path: Path,
    ) -> None:
        """Every section is parsed once, with the opt-out flag kept typed."""
        parent = u.Tests.git_repository(tmp_path, "workspace")
        (parent / c.Infra.GITMODULES).write_text(
            '[submodule "alpha"]\n'
            "\tpath = alpha\n"
            "\turl = https://example.test/fleet/alpha.git\n"
            f"\tbranch = {c.Infra.GIT_MAIN}\n"
            '[submodule "beta"]\n'
            "\tpath = beta\n"
            "\turl = https://example.test/fleet/beta.git\n"
            f"\tbranch = {c.Infra.GIT_MAIN}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.git_run(
            parent,
            "config",
            "--file",
            c.Infra.GITMODULES,
            f"submodule.beta.{c.Infra.GITMODULE_MANAGED_KEY}",
            c.ParserBooleanToken.FALSE,
        )
        declared = tm.ok(u.Infra.git_submodule_declarations(parent))
        tm.that([item.path for item in declared], eq=[Path("alpha"), Path("beta")])
        tm.that(
            [item.url for item in declared],
            eq=[
                "https://example.test/fleet/alpha.git",
                "https://example.test/fleet/beta.git",
            ],
        )
        tm.that({item.branch for item in declared}, eq={c.Infra.GIT_MAIN})
        tm.that([item.managed for item in declared], eq=[None, False])

    @staticmethod
    def test_repository_without_gitmodules_declares_no_members(
        tmp_path: Path,
    ) -> None:
        """A standalone repository composes nothing."""
        standalone = tmp_path / "standalone"
        standalone.mkdir()
        u.Tests.initialize_git_repo(standalone)
        tm.that(tm.ok(u.Infra.git_submodule_declarations(standalone)), eq=())

    @staticmethod
    def test_malformed_gitmodules_fails_closed(tmp_path: Path) -> None:
        """Git's own parser rejects the file and the owner propagates it."""
        root = tmp_path / "broken"
        root.mkdir()
        u.Tests.initialize_git_repo(root)
        (root / c.Infra.GITMODULES).write_text(
            '[submodule "alpha"\n\tpath = alpha\n',
            encoding=c.DEFAULT_ENCODING,
        )
        tm.fail(
            u.Infra.git_submodule_declarations(root),
            has="failed to read Git submodule declarations",
        )

    @staticmethod
    def test_duplicated_path_fails_closed(tmp_path: Path) -> None:
        """Two sections claiming one path are a declaration defect."""
        root = tmp_path / "duplicated"
        root.mkdir()
        u.Tests.initialize_git_repo(root)
        (root / c.Infra.GITMODULES).write_text(
            '[submodule "alpha"]\n\tpath = shared\n'
            '[submodule "beta"]\n\tpath = shared\n',
            encoding=c.DEFAULT_ENCODING,
        )
        tm.fail(
            u.Infra.git_submodule_declarations(root),
            has="duplicate Git submodule path",
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_recorded_sources_follow_the_committed_gitlink_only(
        self,
        tmp_path: Path,
    ) -> None:
        """A staged but uncommitted gitlink move is not a recorded position."""
        parent = self._workspace(tmp_path, {"alpha": ((), ())})
        committed = u.Tests.git_capture(parent, "rev-parse", "HEAD:alpha")
        member = parent / "alpha"
        u.Tests.configure_git_identity(member)
        (member / "CHANGELOG.md").write_text(
            "moved\n",
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.commit_git_changes(member, "advance member")
        u.Tests.git_run(parent, "add", "alpha")
        staged = u.Tests.git_capture(parent, "rev-parse", ":alpha")
        tm.ok(staged != committed)
        sources = tm.ok(u.Infra.recorded_member_sources(parent))
        tm.that(
            [(source.distribution, source.url, source.commit) for source in sources],
            eq=[("alpha", "https://example.test/fleet/alpha.git", committed)],
        )

    def test_back_edges_are_derived_from_member_pyprojects(
        self,
        tmp_path: Path,
    ) -> None:
        """Group edges into a dependent's runtime closure are the back edges."""
        parent = self._declared_members(
            tmp_path,
            {
                "alpha": ((), ("gamma",)),
                "beta": (("alpha",), ("gamma",)),
                "gamma": (("beta",), ("alpha",)),
            },
        )
        edges = tm.ok(u.Infra.flext_back_edges(parent))
        tm.that(
            [(edge.dependent, edge.dependency) for edge in edges],
            eq=[("alpha", "gamma"), ("beta", "gamma")],
        )

    def test_runtime_cycle_without_back_edge_fails_loudly(
        self,
        tmp_path: Path,
    ) -> None:
        """A cycle no group edge closes cannot be ordered and is RED."""
        parent = self._declared_members(
            tmp_path,
            {"alpha": (("beta",), ()), "beta": (("alpha",), ())},
        )
        tm.fail(
            u.Infra.flext_back_edges(parent),
            has="workspace dependency cycle is not broken by a back edge: alpha, beta",
        )
