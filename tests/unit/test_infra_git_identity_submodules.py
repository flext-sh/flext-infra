"""Submodule facts reported by the canonical Git identity probe.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, m, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitIdentitySubmodules:
    """Report a superproject from the index, never from ``status --porcelain``.

    Gitlink modes (``160000``) appear only in the index listing. ``git status
    --porcelain`` emits XY status codes and paths and never a file mode, so
    deriving submodule facts from it silently reported every superproject as
    having no submodules.
    """

    @staticmethod
    def _repo(root: Path) -> Path:
        """Initialize one real Git repository carrying a single commit.

        Returns:
            The resulting ``Path``.

        """
        root.mkdir(parents=True, exist_ok=True)
        u.Tests.initialize_git_repo(root)
        return root

    @classmethod
    def _superproject(cls, tmp_path: Path) -> Path:
        """Build a real superproject whose index carries a gitlink entry.

        Returns:
            The resulting ``Path``.

        """
        child = cls._repo(tmp_path / "child")
        parent = cls._repo(tmp_path / "parent")
        tm.ok(
            u.Cli.run(
                [
                    "git",
                    "-C",
                    str(parent),
                    "-c",
                    "protocol.file.allow=always",
                    "submodule",
                    "add",
                    "--quiet",
                    str(child),
                    "vendored",
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [
                    "git",
                    "-C",
                    str(parent),
                    "commit",
                    "--quiet",
                    "-m",
                    "add submodule",
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )
        return parent

    def test_superproject_reports_its_submodules(self, tmp_path: Path) -> None:
        """A repository holding a gitlink is recognized as a superproject."""
        parent = self._superproject(tmp_path)
        identity = tm.ok(u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=parent)))
        tm.ok(identity.has_submodules)

    def test_plain_repository_reports_no_submodules(self, tmp_path: Path) -> None:
        """A repository without any gitlink reports no submodules."""
        plain = self._repo(tmp_path / "plain")
        identity = tm.ok(u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=plain)))
        tm.fail(identity.has_submodules)

    def test_identity_reports_origin_and_upstream_remotes(self, tmp_path: Path) -> None:
        """Remote facts come from the canonical Git config owner."""
        plain = self._repo(tmp_path / "plain")
        origin = "https://example.test/owner/repository.git"
        upstream = "https://example.test/upstream/repository.git"
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "-C",
                    str(plain),
                    "remote",
                    "set-url",
                    "origin",
                    origin,
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "-C",
                    str(plain),
                    "remote",
                    "set-url",
                    "origin",
                    origin,
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "-C",
                    str(plain),
                    "remote",
                    "add",
                    "upstream",
                    upstream,
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )

        identity = tm.ok(u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=plain)))

        tm.that(identity.primary_root, eq=plain.resolve())
        tm.that(identity.origin_remote, eq=origin)
        tm.that(identity.upstream_remote, eq=upstream)

    @staticmethod
    def test_unborn_repository_reports_missing_commit(tmp_path: Path) -> None:
        """An initialized repository has identity before its first commit."""
        unborn = tmp_path / "unborn"
        unborn.mkdir()
        tm.ok(
            u.Cli.run(
                ["git", "-C", str(unborn), "init", "--quiet"], m.Cli.RunRequest()
            ).map(lambda _: True)
        )

        identity = u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=unborn))

        tm.that(tm.ok(identity).head_oid, none=True)

    def test_submodule_checkout_is_not_a_superproject(self, tmp_path: Path) -> None:
        """The nested checkout is a submodule, and owns none of its own."""
        parent = self._superproject(tmp_path)
        identity = tm.ok(
            u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=parent / "vendored")),
        )
        tm.fail(identity.has_submodules)
        tm.ok(identity.is_submodule)
        tm.ok(identity.is_attached_submodule)

    @staticmethod
    def _assert_detached_lane(parent: Path, lane: Path) -> None:
        """Add a lane of the parent's ``vendored`` member and check its facts."""
        primary = parent / "vendored"
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "-C",
                    str(primary),
                    "worktree",
                    "add",
                    "--quiet",
                    "-b",
                    "identity-lane",
                    str(lane),
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )

        identity = tm.ok(u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=lane)))

        tm.that(identity.repo_root, eq=lane.resolve())
        tm.that(identity.primary_root, eq=primary.resolve())
        tm.that(identity.superproject_root, eq=parent.resolve())
        tm.ok(identity.is_worktree)
        tm.ok(identity.is_submodule)
        tm.fail(identity.is_attached_submodule)

    def test_linked_worktree_of_submodule_keeps_primary_identity(
        self,
        tmp_path: Path,
    ) -> None:
        """A linked submodule lane resolves facts through its shared Git config."""
        parent = self._superproject(tmp_path)
        self._assert_detached_lane(parent, tmp_path / "vendored-lane")

    def test_linked_worktree_inside_superproject_is_not_attached(
        self,
        tmp_path: Path,
    ) -> None:
        """A lane placed below the superproject directory is still detached.

        Attachment is Git's own superproject report for the working tree;
        a directory that merely sits inside the superproject is not a gitlink.
        """
        parent = self._superproject(tmp_path)
        self._assert_detached_lane(parent, parent / ".worktrees" / "vendored-lane")

    def test_absorbed_submodule_with_git_dir_is_still_a_submodule(
        self,
        tmp_path: Path,
    ) -> None:
        """Nested checkout with a real .git directory still reports is_submodule.

        Why (flext-infra-c3h): operator trees like a nested chart repository
        keep a full .git directory (not a gitfile) while the superproject index
        holds a gitlink. Git still reports --show-superproject-working-tree;
        ``git_identity.is_submodule`` must follow that signal.
        """
        child = self._repo(tmp_path / "child")
        parent = self._repo(tmp_path / "parent")
        member = parent / "apps" / "member"
        member.parent.mkdir()
        u.Tests.reflink_copy_tree(child, member)
        (parent / ".gitmodules").write_text(
            f"[submodule 'member']\n\tpath = apps/member\n\turl = {child.as_uri()}\n",
            encoding="utf-8",
        )
        head = (member / c.GIT_DIR_NAME / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref:"):
            ref = head.split(" ", 1)[1].strip()
            oid = (member / c.GIT_DIR_NAME / ref).read_text(encoding="utf-8").strip()
        else:
            oid = head
        tm.ok(
            u.Cli.run(
                ["git", "-C", str(parent), "add", ".gitmodules"], m.Cli.RunRequest()
            ).map(lambda _: True)
        )
        tm.ok(
            u.Cli.run(
                [
                    "git",
                    "-C",
                    str(parent),
                    "update-index",
                    "--add",
                    "--cacheinfo",
                    f"160000,{oid},apps/member",
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [
                    "git",
                    "-C",
                    str(parent),
                    "commit",
                    "--quiet",
                    "-m",
                    "absorb member",
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )
        tm.ok((member / c.GIT_DIR_NAME).is_dir())
        identity = tm.ok(u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=member)))
        tm.that(identity.superproject_root, eq=parent.resolve())
        tm.ok(identity.is_submodule)
        tm.ok(identity.is_attached_submodule)

    def test_git_identity_ascends_from_nested_path(self, tmp_path: Path) -> None:
        """Nested file/dir paths resolve through git_open_repo parent search.

        Why (flext-infra-c3h): consumers must not keep a parallel ``.git`` walk;
        ``git_identity`` owns ascent and reports ``repo_root`` at the checkout.
        """
        root = self._repo(tmp_path / "repo")
        nested = root / "src" / "pkg"
        nested.mkdir(parents=True)
        (nested / "module.py").write_text("x = 1\n", encoding="utf-8")
        identity = tm.ok(
            u.Infra.git_identity(
                m.Infra.GitRepoRequest(repo_root=nested / "module.py"),
            ),
        )
        tm.that(identity.repo_root, eq=root.resolve())
        tm.that(identity.requested_path, eq=(nested / "module.py").resolve())


class TestsGitTopology(TestsFlextInfraGitIdentitySubmodules):
    """Control storage authenticates ownership independently of mutable inventory."""

    def test_evidence_root_does_not_read_mutable_index(self, tmp_path: Path) -> None:
        """Control storage survives inventory failure without hiding that failure."""
        root = self._repo(tmp_path / "repo")
        (root / c.GIT_DIR_NAME / "index").write_bytes(b"invalid index")

        tm.that(
            tm.ok(u.Infra.refactor_report_evidence_root(root)), eq=root / c.GIT_DIR_NAME
        )
        identity = u.Infra.exact_worktree_root(root)
        tm.fail(identity)
        tm.not_none(identity.exception)

    def test_evidence_root_rejects_discovered_and_unregistered_roots(
        self, tmp_path: Path
    ) -> None:
        """Parent discovery never authenticates a nested checkout."""
        root = self._repo(tmp_path / "repo")
        nested = root / "nested"
        nested.mkdir()
        tm.fail(u.Infra.refactor_report_evidence_root(nested), has="exact")
        self._repo(nested)
        tm.fail(u.Infra.refactor_report_evidence_root(nested), has="not a registered")

    def test_evidence_root_accepts_submodule_and_linked_worktree(
        self, tmp_path: Path
    ) -> None:
        """Registered member and linked storage retain their own control roots."""
        root = self._superproject(tmp_path)
        member = root / "vendored"
        identity = tm.ok(u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=member)))
        tm.that(
            tm.ok(u.Infra.refactor_report_evidence_root(member)), eq=identity.git_dir
        )
        lane = tmp_path / "lane"
        u.Tests.git_run(member, "worktree", "add", "-b", "topology-lane", str(lane))
        lane_identity = tm.ok(
            u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=lane))
        )
        tm.that(
            tm.ok(u.Infra.refactor_report_evidence_root(lane)), eq=lane_identity.git_dir
        )

    @staticmethod
    def test_evidence_root_accepts_unborn_and_rejects_corrupt_refs(
        tmp_path: Path,
    ) -> None:
        """Unborn repositories permit evidence storage; corrupt refs fail."""
        root = tmp_path / "unborn"
        root.mkdir()
        u.Tests.git_run(root, "init", "--initial-branch=initial")
        unborn = u.Infra.refactor_report_evidence_root(root)
        tm.ok(unborn)
        (root / c.GIT_DIR_NAME / "refs" / "heads" / "initial").write_text(
            "invalid object identifier\n", encoding="utf-8"
        )
        corrupt = u.Infra.refactor_report_evidence_root(root)
        tm.fail(corrupt)
        tm.not_none(corrupt.exception)
