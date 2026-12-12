"""Tests for public workspace path resolution utilities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import m, tm, u


class TestsFlextInfraInfraPaths:
    """Verify workspace path resolution through the public utility."""

    @staticmethod
    def test_resolve_repository_root_with_current_directory() -> None:
        """Test resolve repository root with current directory."""
        result = u.Infra.resolve_repository_root_or_cwd(None)
        tm.ok(result.is_absolute())

    @staticmethod
    def test_resolve_repository_root_with_absolute_path(tmp_path: Path) -> None:
        """Test resolve repository root with absolute path."""
        result = u.Infra.resolve_repository_root_or_cwd(tmp_path)
        tm.ok(result.is_absolute())

    @staticmethod
    def test_resolve_repository_root_returns_resolved_path(
        tmp_path: Path,
    ) -> None:
        """Test resolve repository root returns resolved path."""
        result = u.Infra.resolve_repository_root_or_cwd(tmp_path)
        tm.that(result, eq=tmp_path.resolve())

    @staticmethod
    def test_resolve_repository_root_with_none_uses_cwd() -> None:
        """Test resolve repository root with none uses cwd."""
        result = u.Infra.resolve_repository_root_or_cwd(None)
        tm.that(result, eq=Path.cwd().resolve())

    @staticmethod
    def test_resolve_repository_root_with_file_returns_parent(
        tmp_path: Path,
    ) -> None:
        """Test resolve repository root with file returns parent."""
        file_path = tmp_path / "some_file.txt"
        file_path.write_text("", encoding="utf-8")
        result = u.Infra.resolve_repository_root_or_cwd(file_path)
        tm.that(result, eq=tmp_path.resolve())

    @staticmethod
    def test_member_checkout_never_escalates_to_its_superproject(
        tmp_path: Path,
    ) -> None:
        """Invoking inside a member scopes the run to that member only.

        Scope follows the invocation point: run it in the workspace and it
        works on the whole active workspace; run it in a project and it works
        on that project alone. Escalating a member checkout to its enclosing
        superproject inverts that rule -- a verb invoked in one project would
        silently operate relative to a root shared by every sibling worktree.

        The existing cases above only pass because ``tmp_path`` is never a
        submodule, so the escalation branch stays dormant. This builds a real
        superproject/member pair so the branch is actually exercised.
        """
        superproject = tmp_path / "workspace"
        member = superproject / "member"
        member.mkdir(parents=True)
        u.Cli.run(
            ["git", "init", "-q"], m.Cli.RunRequest(check=False, cwd=member)
        ).unwrap()
        u.Cli.run(
            ["git", "config", "user.email", "tests@flext.sh"],
            m.Cli.RunRequest(
                check=False,
                cwd=member,
            ),
        ).unwrap()
        u.Cli.run(
            ["git", "config", "user.name", "FLEXT Tests"],
            m.Cli.RunRequest(
                check=False,
                cwd=member,
            ),
        ).unwrap()
        (member / "tracked.txt").write_text("fixture\n", encoding="utf-8")
        u.Cli.run(
            ["git", "add", "tracked.txt"], m.Cli.RunRequest(check=False, cwd=member)
        ).unwrap()
        u.Cli.run(
            ["git", "commit", "-q", "-m", "fixture"],
            m.Cli.RunRequest(check=False, cwd=member),
        ).unwrap()
        u.Cli.run(
            ["git", "init", "-q"], m.Cli.RunRequest(check=False, cwd=superproject)
        ).unwrap()
        u.Cli.run(
            ["git", "config", "user.email", "tests@flext.sh"],
            m.Cli.RunRequest(
                check=False,
                cwd=superproject,
            ),
        ).unwrap()
        u.Cli.run(
            ["git", "config", "user.name", "FLEXT Tests"],
            m.Cli.RunRequest(
                check=False,
                cwd=superproject,
            ),
        ).unwrap()
        u.Cli.run(
            [
                "git",
                "-c",
                "protocol.file.allow=always",
                "submodule",
                "add",
                "-q",
                "./member",
                "member",
            ],
            m.Cli.RunRequest(
                check=False,
                cwd=superproject,
            ),
        ).unwrap()

        result = u.Infra.resolve_repository_root_or_cwd(member)

        tm.that(result, eq=member.resolve())
