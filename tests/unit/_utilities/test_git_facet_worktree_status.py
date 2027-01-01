"""Public u.Infra Git facet — status, ancestry, and worktree removal behavior.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib.util import cache_from_source
from pathlib import Path

from tests import FlextInfraGitService, FlextInfraTestRunner, c, m, p, t, tm, u

# Real Git subprocesses dominate every case: the removal receipt measured
# 0.64 s at load5 14 (junit), the slowest cases 1.4-1.6 s, and two setups
# alone reached 2.17-2.34 s, over the 2 s ordinary limit (flext-0eqr6). The
# whole module is slow-marked because the overrun follows load variance, not
# one case.
pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitInventory:
    """Distinguish tracked files, ignore rules and worktree counts."""

    @staticmethod
    def test_tracked_inventory_preserves_names_and_attributes(
        real_git_repo: Path,
    ) -> None:
        """Index membership and Git's text classification are distinct facts."""
        name = "tab\tand\nnewline.txt"
        (real_git_repo / name).write_text("text", encoding="utf-8")
        (real_git_repo / "file.bin").write_text("text", encoding="utf-8")
        (real_git_repo / ".gitattributes").write_text("*.bin -diff\n", encoding="utf-8")
        u.Tests.git_run(real_git_repo, "add", "--", name, "file.bin", ".gitattributes")
        (real_git_repo / "untracked").touch()
        entries, texts = tm.ok(u.Infra.git_tracked_inventory(real_git_repo))
        paths = {entry.path.as_posix() for entry in entries}
        tm.that(name in paths and name in texts, truth=True)
        tm.that("file.bin" in paths and "file.bin" not in texts, truth=True)
        tm.that("untracked" not in paths, truth=True)

    @staticmethod
    def test_worktree_counts_distinguish_unknown_from_zero(real_git_repo: Path) -> None:
        """Only a proven baseline permits zero unpublished commits."""
        counts = u.Infra.git_worktree_counts
        tm.that(counts(real_git_repo.parent), eq=(None, None))
        tm.that(counts(real_git_repo), eq=(0, None))
        u.Tests.git_run(real_git_repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        tm.that(counts(real_git_repo), eq=(0, 0))
        u.Tests.git_run(real_git_repo, "commit", "--allow-empty", "-m", "Local")
        (real_git_repo / "dirty file").touch()
        tm.that(counts(real_git_repo), eq=(1, 1))
        u.Tests.git_run(real_git_repo, "branch", "baseline")
        u.Tests.git_run(real_git_repo, "branch", "--set-upstream-to=baseline")
        tm.that(counts(real_git_repo), eq=(1, 0))

    @staticmethod
    def test_ignore_respects_tracked_content(real_git_repo: Path) -> None:
        """An ignore pattern cannot grant permission to overwrite a tracked file."""
        request = m.Infra.GitRelativePathRequest(
            repo_root=real_git_repo, relative_path="managed"
        )
        tm.that(tm.ok(u.Infra.git_is_ignored(request)).value, eq=False)
        (real_git_repo / ".gitignore").write_text("managed\n", encoding="utf-8")
        tm.that(tm.ok(u.Infra.git_is_ignored(request)).value, eq=True)
        (real_git_repo / "managed").touch()
        u.Tests.git_run(real_git_repo, "add", "-f", "--", "managed")
        tm.that(tm.ok(u.Infra.git_is_tracked(request)).value, eq=True)
        tm.that(tm.ok(u.Infra.git_is_ignored(request)).value, eq=False)


class TestsFlextInfraGitFacetWorktreeStatus:
    """Exercise status, ancestry, and worktree removal on real repositories."""

    @staticmethod
    def test_repository_head_and_status_and_service(real_git_repo: Path) -> None:
        """Head, porcelain status, and FlextInfraGitService share one typed path."""
        head = u.Infra.git_repository_head(
            m.Infra.GitRepoRequest(repo_root=real_git_repo),
        )
        tm.that(head.success, truth=True)
        tm.that(head.value.oid, length=c.Infra.GIT_OID_HEX_LENGTH_SHA1)
        status = u.Infra.git_status(m.Infra.GitStatusRequest(repo_root=real_git_repo))
        tm.that(status.success, truth=True)
        tm.that(status.value.porcelain, is_=str)
        tm.that(status.value.dirty, eq=False)
        primary = u.Infra.git_primary_worktree_root(
            m.Infra.GitRepoRequest(repo_root=real_git_repo),
        )
        tm.that(primary.success, truth=True)
        tm.that(primary.value.primary_root == real_git_repo.resolve(), truth=True)
        report = FlextInfraGitService(repository_root=real_git_repo).execute()
        tm.that(report.success, truth=True)
        tm.that(report.value, is_=m.Infra.GitStatusReport)
        tm.that(report.value.repo_root == real_git_repo.resolve(), truth=True)
        tm.that(report.value.dirty, eq=False)

    @staticmethod
    def test_git_init_bare_on_non_repo_cwd(tmp_path: Path) -> None:
        """cwd-bound execute must allow git init --bare outside a worktree."""
        bare_root = tmp_path / "bare"
        bare_root.mkdir()
        init_result = u.Cli.run(
            [c.Infra.GIT, "init", "--bare"], m.Cli.RunRequest(cwd=bare_root)
        ).map(lambda _: True)
        tm.that(init_result.success, truth=True)
        tm.that((bare_root / "HEAD").is_file(), truth=True)
        captured = u.Cli.run(
            [c.Infra.GIT, "rev-parse", "--git-dir"], m.Cli.RunRequest(cwd=bare_root)
        ).map(lambda output: output.stdout.strip())
        tm.that(captured.success, truth=True)
        tm.that(captured.value.strip() in {".", str(bare_root.resolve())}, truth=True)

    @staticmethod
    def test_service_status_reports_dirty_tree(real_git_repo: Path) -> None:
        """The status-only service flips dirty when the worktree changes."""
        clean = tm.ok(FlextInfraGitService(repository_root=real_git_repo).execute())
        tm.that(clean.dirty, eq=False)
        (real_git_repo / "dirty.txt").write_text("x", encoding="utf-8")
        dirty = tm.ok(FlextInfraGitService(repository_root=real_git_repo).execute())
        tm.that(dirty.dirty, eq=True)
        tm.that(dirty.porcelain, has="dirty.txt")

    @staticmethod
    def test_service_preserves_porcelain_status_columns(real_git_repo: Path) -> None:
        """An unstaged tracked edit retains Git's initial empty index column."""
        changed_path = real_git_repo / "tracked.txt"
        changed_path.write_text("committed\n", encoding="utf-8")
        u.Tests.git_run(real_git_repo, "add", changed_path.name)
        u.Tests.git_run(real_git_repo, "commit", "-m", "Track status protocol input")
        changed_path.write_text("modified\n", encoding="utf-8")

        report = tm.ok(FlextInfraGitService(repository_root=real_git_repo).execute())

        tm.that(report.porcelain, eq=f" M {changed_path.name}")
        tm.that(
            report.porcelain[c.Infra.GIT_PORCELAIN_PATH_OFFSET :],
            eq=changed_path.name,
        )
        identity = tm.ok(
            u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=real_git_repo))
        )
        tm.that(identity.porcelain, eq=report.porcelain)

    @staticmethod
    def test_git_changed_paths_reports_tracked_and_untracked_files(
        real_git_repo: Path,
    ) -> None:
        """The public Git facade returns the complete existing worktree delta."""
        readme = real_git_repo / "README.md"
        readme.write_text("changed\n", encoding="utf-8")
        created = real_git_repo / "created.py"
        created.write_text("VALUE = 1\n", encoding="utf-8")

        changed = tm.ok(
            u.Infra.git_changed_paths(m.Infra.GitRepoRequest(repo_root=real_git_repo)),
        )

        tm.that(set(changed), eq={readme.resolve(), created.resolve()})

    @staticmethod
    def test_a_commit_range_names_both_sides_of_a_move(real_git_repo: Path) -> None:
        """A moved file is one removal and one addition, never the new name alone."""
        for arguments in (
            ("mv", "README.md", "MOVED.md"),
            ("commit", "-q", "-m", "move one file"),
        ):
            tm.ok(
                u.Cli.run(
                    [c.Infra.GIT, *arguments], m.Cli.RunRequest(cwd=real_git_repo)
                )
            )

        changed = tm.ok(
            u.Infra.git_range_changed_paths(
                m.Infra.GitRepoRequest(repo_root=real_git_repo), "HEAD~1", "HEAD"
            )
        )

        tm.that(set(changed), eq={"README.md", "MOVED.md"})

    @staticmethod
    def test_status_classifies_registered_nested_worktrees_as_administrative(
        tmp_path: Path,
    ) -> None:
        repository = u.Tests.git_repository(tmp_path)
        container = repository / ".worktrees"
        first = container / "first"
        second = container / "second"
        container.mkdir()
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "branch", "first"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True)
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "branch", "second"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True)
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "worktree", "add", str(first), "first"],
                m.Cli.RunRequest(cwd=repository),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "worktree", "add", str(second), "second"],
                m.Cli.RunRequest(cwd=repository),
            ).map(lambda _: True),
        )
        clean = tm.ok(
            u.Infra.git_status(m.Infra.GitStatusRequest(repo_root=repository)),
        )
        tm.that(clean.dirty, eq=False)
        (repository / "rogue.txt").write_text("rogue", encoding="utf-8")
        rogue = tm.ok(
            u.Infra.git_status(m.Infra.GitStatusRequest(repo_root=repository)),
        )
        tm.that(rogue.dirty, eq=True)
        (repository / "rogue.txt").unlink()
        (container / "rogue.txt").write_text("rogue", encoding="utf-8")
        nested_rogue = tm.ok(
            u.Infra.git_status(m.Infra.GitStatusRequest(repo_root=repository)),
        )
        tm.that(nested_rogue.dirty, eq=True)
        (container / "rogue.txt").unlink()
        (repository / "README.md").write_text("changed", encoding="utf-8")
        tracked = tm.ok(
            u.Infra.git_status(m.Infra.GitStatusRequest(repo_root=repository)),
        )
        tm.that(tracked.dirty, eq=True)
        (repository / "README.md").write_text("# Test Repository\n", encoding="utf-8")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "worktree", "remove", str(second)],
                m.Cli.RunRequest(cwd=repository),
            ).map(lambda _: True),
        )
        second.mkdir(parents=True)
        (second / "stale.txt").write_text("stale", encoding="utf-8")
        stale = tm.ok(
            u.Infra.git_status(m.Infra.GitStatusRequest(repo_root=repository)),
        )
        tm.that(stale.dirty, eq=True)


class TestsFlextInfraGitFacetWorktreeStatusFailures:
    """Prove the worktree facet fails closed and retires only clean lanes."""

    @staticmethod
    def test_missing_git_binary_fails_closed(tmp_path: Path) -> None:
        """A Git binary that leaves PATH after first use must Result.fail.

        The facet is used once first, so the scenario does not depend on which
        test happens to load the Git library first in its worker.
        """
        tm.ok(u.Infra.refresh_binary())
        empty_path = tmp_path / "empty-path"
        empty_path.mkdir()
        with tm.scope(env={"PATH": str(empty_path)}):
            result = u.Infra.git_status(m.Infra.GitStatusRequest(repo_root=tmp_path))
        tm.that(result.failure, truth=True)
        tm.that(tm.not_none(result.error), has="git executable not found")

    @staticmethod
    def test_refresh_binary_reports_the_resolved_executable() -> None:
        """The public facet refreshes the Git binary it will then use."""
        refreshed = u.Infra.refresh_binary()
        tm.ok(refreshed)
        tm.ok(refreshed.value)


class TestsFlextInfraGitWorktreeRemoval:
    """Exercise lane removal, retention, ancestry and staging on real repositories."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("private_commit", [False, True])
    def test_remove_clean_worktree_retires_a_clean_superproject_lane(
        git_submodule_lane: tuple[Path, Path],
        *,
        private_commit: bool,
    ) -> None:
        """A proven-clean lane with submodules retires; the primary is untouched."""
        repository, lane = git_submodule_lane
        gitmodules = (repository / ".gitmodules").read_text(encoding="utf-8")
        gitlink = tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "ls-files", "--stage", "member"),
                m.Cli.RunRequest(cwd=repository),
            ).map(lambda output: output.stdout.strip()),
        )
        configured = tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "config", "--get", "submodule.member.url"),
                m.Cli.RunRequest(cwd=repository),
            ).map(lambda output: output.stdout.strip()),
        )

        if private_commit:
            member = lane / "member"
            peer = repository / "member"
            u.Tests.configure_git_identity(member)
            u.Tests.git_run(member, "commit", "--allow-empty", "-m", "Only private")
            private = u.Tests.git_capture(member, "rev-parse", "HEAD")
            u.Tests.git_run(
                member, "update-ref", "refs/remotes/origin/obsolete", private
            )
            u.Tests.git_run(member, "switch", "--detach", "HEAD^")
            tm.fail(u.Infra.git_remove_clean_worktree(repository, lane), has=private)
            # FETCH_HEAD and an object in the peer still give no durable shared ref.
            u.Tests.git_run(peer, "fetch", str(member), private)
            tm.fail(u.Infra.git_remove_clean_worktree(repository, lane), has=private)
            u.Tests.git_run(peer, "update-ref", "refs/wip/checkpoint/member", private)
        tm.ok(u.Infra.git_remove_clean_worktree(repository, lane))

        tm.that(lane.exists(), truth=False)
        tm.that((repository / "member").is_dir(), truth=True)
        tm.that(
            (repository / ".gitmodules").read_text(encoding="utf-8") == gitmodules,
            truth=True,
        )
        tm.that(
            tm.ok(
                u.Cli.run(
                    (c.Infra.GIT, "ls-files", "--stage", "member"),
                    m.Cli.RunRequest(cwd=repository),
                ).map(lambda output: output.stdout.strip())
            ),
            eq=gitlink,
        )
        tm.that(
            tm.ok(
                u.Cli.run(
                    (c.Infra.GIT, "config", "--get", "submodule.member.url"),
                    m.Cli.RunRequest(cwd=repository),
                ).map(lambda output: output.stdout.strip())
            ),
            eq=configured,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("ignored", [False, True])
    @FlextInfraTestRunner.nodes.mark.parametrize("preflight", [False, True])
    def test_remove_clean_worktree_refuses_dirty_nested_submodule(
        git_nested_submodule_lane: tuple[Path, Path],
        *,
        ignored: bool,
        preflight: bool,
    ) -> None:
        repository, lane = git_nested_submodule_lane
        (lane / "member" / "nested" / "dirty.txt").write_text(
            "dirty\n",
            encoding="utf-8",
        )

        result = (
            u.Infra.git_preflight_worktree_removal(
                repository, lane, allow_dirty_root=True
            )
            if preflight
            else u.Infra.git_remove_clean_worktree(repository, lane)
        )

        tm.fail(result, has="ignored file" if ignored else "dirty nested submodule")
        tm.that(lane.is_dir(), truth=True)

    @staticmethod
    def test_remove_clean_worktree_refuses_locked_worktree(
        tmp_path: Path,
    ) -> None:
        repository = u.Tests.git_repository(tmp_path)
        lane = u.Tests.git_linked_lane(tmp_path, repository, "locked-lane")
        _ = u.Tests.git_run(repository, "worktree", "lock", str(lane))

        result = u.Infra.git_remove_clean_worktree(repository, lane)

        tm.fail(result, has="locked worktree")
        tm.that(lane.is_dir(), truth=True)

    @staticmethod
    def test_remove_clean_worktree_removes_a_clean_registered_lane(
        tmp_path: Path,
    ) -> None:
        """A registered, unlocked, clean lane is removed; its branch stays."""
        repository = u.Tests.git_repository(tmp_path)
        (repository / ".gitignore").write_text("tool-cache/\n", encoding="utf-8")
        u.Tests.git_run(repository, "add", ".gitignore")
        u.Tests.git_run(repository, "commit", "-m", "Ignore the producer cache")
        lane = u.Tests.git_linked_lane(tmp_path, repository, "clean-lane")
        cache = lane / "tool-cache"
        cache.mkdir()
        (cache / "CACHEDIR.TAG").write_bytes(
            b"Signature: 8a477f597d28d172789f06886806bc55\n"
        )
        (cache / "index").write_bytes(b"derived")

        tm.ok(u.Infra.git_remove_clean_worktree(repository, lane))

        tm.that(lane.exists(), truth=False)
        tm.that(u.Tests.git_ref_exists(repository, "refs/heads/clean-lane"), eq=True)
        tm.that(
            tm.ok(
                u.Infra.git_list_worktrees(
                    m.Infra.GitRepoRequest(repo_root=repository),
                ),
            ).porcelain.count("worktree "),
            eq=1,
        )

    @staticmethod
    def test_native_ref_update_binds_symbolic_head(tmp_path: Path) -> None:
        """Qualify the installed Git ref transaction on a disposable repository."""
        repo = u.Tests.git_repository(tmp_path)
        reference = u.Tests.git_capture(repo, "symbolic-ref", "HEAD")
        old = u.Tests.git_capture(repo, "rev-parse", "HEAD")
        u.Tests.git_run(repo, "switch", "-c", "candidate")
        u.Tests.git_run(repo, "commit", "--allow-empty", "-m", "Candidate")
        candidate = u.Tests.git_capture(repo, "rev-parse", "HEAD")
        u.Tests.git_run(repo, "switch", "-")
        commands = f"start\0update HEAD\0{candidate}\0{old}\0prepare\0commit\0"
        tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "update-ref", "--stdin", "-z"),
                m.Cli.RunRequest(
                    cwd=repo, input_data=commands.encode(c.DEFAULT_ENCODING)
                ),
            )
        )
        tm.that(u.Tests.git_capture(repo, "rev-parse", "HEAD"), eq=candidate)
        tm.that(u.Tests.git_capture(repo, "symbolic-ref", "HEAD"), eq=reference)
        verification = f"start\0verify HEAD\0{candidate}\0prepare\0commit\0"
        tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "update-ref", "--stdin", "-z"),
                m.Cli.RunRequest(
                    cwd=repo, input_data=verification.encode(c.DEFAULT_ENCODING)
                ),
            )
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "bytecode",
        ["mod.cpython-313.pyc", "mod.cpython-313-pytest-9.2.0.pyc"],
    )
    def test_remove_clean_worktree_retires_bytecode_of_tracked_source(
        tmp_path: Path,
        bytecode: str,
    ) -> None:
        """Interpreter and pytest-rewritten bytecode of a tracked module regenerate."""
        repository = u.Tests.git_repository(tmp_path)
        (repository / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
        (repository / "mod.py").write_text("VALUE = 1\n", encoding="utf-8")
        u.Tests.git_run(repository, "add", ".gitignore", "mod.py")
        u.Tests.git_run(repository, "commit", "-m", "Add a module")
        lane = u.Tests.git_linked_lane(tmp_path, repository, "bytecode-lane")
        cache = lane / "__pycache__"
        cache.mkdir()
        (cache / bytecode).write_bytes(b"bytecode")

        tm.ok(u.Infra.git_remove_clean_worktree(repository, lane))

        tm.that(lane.exists(), truth=False)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "layer", ["untracked", "staged", "ignored"]
    )
    def test_remove_clean_worktree_refuses_dirty_worktree(
        tmp_path: Path,
        layer: str,
    ) -> None:
        """Uncommitted bytes in any layer keep the lane and its content."""
        repository = u.Tests.git_repository(tmp_path)
        lane = u.Tests.git_linked_lane(tmp_path, repository, "dirty-lane")
        retained = lane / "retained.txt"
        retained.write_text("retained WIP\n", encoding="utf-8")
        if layer == "staged":
            _ = u.Tests.git_run(lane, "add", "--", retained.name)
        if layer == "ignored":
            exclude = repository / ".git" / "info" / "exclude"
            exclude.write_text(f"{retained.name}\n", encoding="utf-8")

        result = u.Infra.git_remove_clean_worktree(repository, lane)

        tm.fail(result, has="ignored file" if layer == "ignored" else "dirty worktree")
        tm.that(retained.read_text(encoding="utf-8"), eq="retained WIP\n")

    @staticmethod
    def test_remove_clean_worktree_refuses_unregistered_directory(
        tmp_path: Path,
    ) -> None:
        """A directory Git does not register as a worktree is never removed."""
        repository = u.Tests.git_repository(tmp_path)
        plain = tmp_path / "plain-directory"
        plain.mkdir()

        result = u.Infra.git_remove_clean_worktree(repository, plain)

        tm.fail(result, has="unregistered worktree")
        tm.that(plain.is_dir(), truth=True)

    @staticmethod
    def test_is_ancestor_proves_any_pair_and_defaults_to_head(
        tmp_path: Path,
    ) -> None:
        """One owner proves ancestry for a pair and for the HEAD-bound case."""
        repository = u.Tests.git_repository(tmp_path)
        base = tm.ok(
            u.Infra.git_repository_head(m.Infra.GitRepoRequest(repo_root=repository)),
        ).oid
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", "-c", "topic"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True),
        )
        (repository / "topic.txt").write_text("topic\n", encoding="utf-8")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "add", "topic.txt"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True)
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-m", "topic"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True),
        )
        topic = tm.ok(
            u.Infra.git_repository_head(m.Infra.GitRepoRequest(repo_root=repository)),
        ).oid

        ancestor = tm.ok(
            u.Infra.git_is_ancestor(
                m.Infra.GitAncestryRequest(
                    repo_root=repository,
                    ancestor=base,
                    descendant=topic,
                ),
            ),
        )
        reverse = tm.ok(
            u.Infra.git_is_ancestor(
                m.Infra.GitAncestryRequest(
                    repo_root=repository,
                    ancestor=topic,
                    descendant=base,
                ),
            ),
        )
        defaulted = tm.ok(
            u.Infra.git_is_ancestor(
                m.Infra.GitAncestryRequest(repo_root=repository, ancestor=base),
            ),
        )

        tm.ok(ancestor.value)
        tm.fail(reverse.value)
        tm.ok(defaulted.value)

    @staticmethod
    def test_merge_incoming_paths_name_both_sides_of_a_rename(
        tmp_path: Path,
    ) -> None:
        """A file the merged-in side moved is listed where it was and where it is."""
        repository = u.Tests.git_repository(tmp_path)
        (repository / "before.txt").write_text("same content\n", encoding="utf-8")
        (repository / "shared.txt").write_text("base\n", encoding="utf-8")
        _ = u.Tests.git_run(repository, "add", "before.txt", "shared.txt")
        _ = u.Tests.git_run(repository, "commit", "-m", "base")
        _ = u.Tests.git_run(repository, "switch", "-c", "incoming")
        _ = u.Tests.git_run(repository, "mv", "before.txt", "after.txt")
        (repository / "shared.txt").write_text("incoming\n", encoding="utf-8")
        _ = u.Tests.git_run(repository, "commit", "-am", "incoming")
        _ = u.Tests.git_run(repository, "switch", "-")
        (repository / "shared.txt").write_text("local\n", encoding="utf-8")
        _ = u.Tests.git_run(repository, "commit", "-am", "local")
        tm.fail(
            u.Infra.git_merge_no_edit(
                m.Infra.GitCommitishRequest(repo_root=repository, commitish="incoming"),
            ),
        )

        incoming = tm.ok(
            u.Infra.git_merge_incoming_paths(
                m.Infra.GitRepoRequest(repo_root=repository),
            ),
        )

        tm.that(set(incoming), eq={"before.txt", "after.txt", "shared.txt"})

    @staticmethod
    def test_merge_conflict_is_listed_aborted_or_concluded_as_a_merge(
        tmp_path: Path,
    ) -> None:
        """An open merge is listed, aborted cleanly, or concluded with two parents."""
        repository = u.Tests.git_repository(tmp_path)
        shared = repository / "shared.txt"
        shared.write_text("base\n", encoding="utf-8")
        _ = u.Tests.git_run(repository, "add", "shared.txt")
        _ = u.Tests.git_run(repository, "commit", "-m", "base")
        _ = u.Tests.git_run(repository, "switch", "-c", "incoming")
        shared.write_text("incoming\n", encoding="utf-8")
        _ = u.Tests.git_run(repository, "commit", "-am", "incoming")
        _ = u.Tests.git_run(repository, "switch", "-")
        shared.write_text("local\n", encoding="utf-8")
        _ = u.Tests.git_run(repository, "commit", "-am", "local")
        local = tm.ok(
            u.Infra.git_repository_head(m.Infra.GitRepoRequest(repo_root=repository)),
        ).oid
        request = m.Infra.GitRepoRequest(repo_root=repository)
        merge = m.Infra.GitCommitishRequest(repo_root=repository, commitish="incoming")

        tm.that(tm.ok(u.Infra.git_merge_incoming_paths(request)), eq=())
        tm.fail(u.Infra.git_merge_no_edit(merge))
        tm.that(tm.ok(u.Infra.git_conflicted_paths(request)), eq=("shared.txt",))
        tm.that(tm.ok(u.Infra.git_merge_incoming_paths(request)), eq=("shared.txt",))
        tm.ok(u.Infra.git_merge_abort(request))
        tm.that(tm.ok(u.Infra.git_conflicted_paths(request)), eq=())
        tm.that(tm.ok(u.Infra.git_merge_incoming_paths(request)), eq=())
        tm.that(shared.read_text(encoding="utf-8"), eq="local\n")

        tm.fail(u.Infra.git_merge_no_edit(merge))
        paths = m.Infra.GitPathsRequest(repo_root=repository, paths=("shared.txt",))
        tm.ok(u.Infra.git_checkout_theirs(paths))
        tm.ok(u.Infra.git_merge_conclude(paths))

        tm.that(shared.read_text(encoding="utf-8"), eq="incoming\n")
        parents = tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "rev-list", "--parents", "-n", "1", "HEAD"),
                m.Cli.RunRequest(cwd=repository),
            ).map(lambda output: output.stdout.strip()),
        ).split()
        tm.that(len(parents), eq=3)
        tm.that(parents[1], eq=local)

    @staticmethod
    def test_prepared_merge_hook_proves_the_isolated_tree(tmp_path: Path) -> None:
        """Prove the two-parent candidate without reading the source's staged bytes."""
        source = u.Tests.git_repository(tmp_path)
        incoming = source / "incoming.txt"
        u.Tests.git_run(source, "switch", "-c", "incoming")
        incoming.write_text("peer\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(source, "add", "incoming.txt")
        u.Tests.git_run(source, "commit", "-m", "Incoming change")
        peer = u.Tests.git_capture(source, "rev-parse", "HEAD")
        u.Tests.git_run(source, "switch", "-")
        u.Tests.git_run(source, "commit", "--allow-empty", "-m", "Local change")
        first = u.Tests.git_capture(source, "rev-parse", "HEAD")
        u.Tests.git_run(source, "merge", "--no-ff", "--no-commit", "incoming")
        incoming.write_text("foreign staged\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(source, "add", "incoming.txt")
        incoming.write_text("foreign unstaged\n", encoding=c.DEFAULT_ENCODING)
        index = (
            Path(u.Tests.git_capture(source, "rev-parse", "--absolute-git-dir"))
            / "index"
        )
        preserved = index.read_bytes()
        lane = tmp_path / "merge-candidate"
        u.Tests.git_run(source, "worktree", "add", "--detach", str(lane), first)
        receipt = TestsFlextInfraGitWorktreeRemoval._pre_commit_tree_receipt(lane)

        tm.ok(
            u.Infra.git_merge_no_edit(
                m.Infra.GitCommitishRequest(repo_root=lane, commitish=peer),
                prepare_only=True,
            ),
        )
        tm.that(u.Tests.git_capture(lane, "rev-parse", "HEAD"), eq=first)
        tm.that(
            (receipt.parent / "MERGE_MODE")
            .read_text(encoding=c.DEFAULT_ENCODING)
            .strip(),
            eq="no-ff",
        )
        tm.that(receipt.exists(), eq=False)
        merged = tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(
                    repo_root=lane, message="Qualified merge candidate"
                ),
            ),
        )

        tm.that(
            u.Tests.git_capture(lane, "show", "-s", "--format=%P", merged.oid).split(),
            eq=[first, peer],
        )
        tm.that(
            receipt.read_text(encoding=c.DEFAULT_ENCODING).strip(),
            eq=u.Tests.git_capture(lane, "rev-parse", f"{merged.oid}^{{tree}}"),
        )
        tm.that(
            u.Tests.git_capture(lane, "show", f"{merged.oid}:incoming.txt"), eq="peer"
        )
        tm.that(
            u.Tests.git_capture(source, "rev-parse", "HEAD", "MERGE_HEAD").split(),
            eq=[first, peer],
        )
        tm.that(index.read_bytes(), eq=preserved)
        tm.that(
            u.Tests.git_capture(source, "show", ":incoming.txt"), eq="foreign staged"
        )
        tm.that(
            incoming.read_text(encoding=c.DEFAULT_ENCODING),
            eq="foreign unstaged\n",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "drift",
        (
            "none",
            "index",
            "reference",
            "stage-zero",
            "staged",
            "mode",
            "cleanup",
            "post-ref",
            "retarget",
            "retarget-marker",
            "divergent-parent",
        ),
    )
    def test_adopt_qualified_merge_preserves_staged_work(
        tmp_path: Path, drift: str
    ) -> None:
        """Adopt only the qualified tree, or refuse a changed index preimage."""
        adoption = TestsFlextInfraGitWorktreeRemoval._qualified_deletion(
            tmp_path,
            staged=drift == "staged",
            descendant=drift in {"retarget", "retarget-marker"},
            divergent=drift == "divergent-parent",
        )
        source = adoption.repo_root
        metadata = Path(u.Tests.git_capture(source, "rev-parse", "--absolute-git-dir"))
        index, marker = metadata / "index", metadata / "MERGE_HEAD"
        adoption = TestsFlextInfraGitWorktreeRemoval._prepare_adoption_case(
            adoption, index, drift
        )
        before_index, before_mode = index.read_bytes(), index.stat().st_mode
        before_merge = marker.read_bytes()
        adopted = u.Infra.git_adopt_merge_candidate(adoption)
        refusal = {
            "index": "index changed",
            "reference": "reference changed",
            "stage-zero": "stage-zero index entry",
            "retarget-marker": "source MERGE_HEAD changed",
            "divergent-parent": "candidate merge head does not descend",
        }.get(drift)
        if refusal is not None:
            tm.that(tm.fail(adopted), has=refusal)
            tm.that(index.read_bytes(), eq=before_index)
            tm.that(marker.read_bytes(), eq=before_merge)
        else:
            if drift == "cleanup":
                tm.that(tm.fail(adopted), has="close native merge")
                adopted = u.Infra.git_adopt_merge_candidate(adoption)
            if drift == "post-ref":
                tm.that(tm.fail(adopted), has="symbolic source reference changed")
                tm.that(index.read_bytes(), eq=before_index)
                tm.that(marker.read_bytes(), eq=before_merge)
                tm.that(
                    u.Tests.git_capture(source, "symbolic-ref", "HEAD"),
                    eq="refs/heads/shadow",
                )
                u.Tests.git_run(
                    source, "symbolic-ref", "HEAD", adoption.expected_reference
                )
                adopted = u.Infra.git_adopt_merge_candidate(adoption)
            tm.that(tm.ok(adopted).oid, eq=adoption.candidate_oid)
            if drift == "none":
                tm.that((metadata / "concurrent-writes-blocked").exists(), eq=True)
                tm.that((metadata / "verified-writes-blocked").exists(), eq=True)
                receipt_path = metadata / (
                    f"{c.Infra.GIT_MERGE_ADOPTION_RECEIPT_PREFIX}"
                    f"{adoption.candidate_oid}.json"
                )
                receipt = m.Infra.GitMergeAdoptionReceipt.model_validate_json(
                    receipt_path.read_bytes()
                )
                receipt_path.write_text(
                    receipt.model_dump_json(
                        exclude={"request": {"candidate_merge_head"}}
                    ),
                    encoding=c.DEFAULT_ENCODING,
                )
                published = index.read_bytes()
                # Recreate the after-ref, before-index state in the disposable source.
                index.write_bytes(before_index)
                marker.write_bytes(before_merge)
                tm.ok(u.Infra.git_adopt_merge_candidate(adoption))
                tm.that(index.read_bytes(), eq=published)
            tm.that(marker.exists(), eq=False)
            tm.that((metadata / "AUTO_MERGE").exists(), eq=False)
            tm.that(
                u.Tests.git_capture(source, "diff", "--name-only", "--cached"),
                eq="incoming.txt",
            )
            tm.that(
                u.Tests.git_capture(source, "show", "HEAD:incoming.txt"),
                eq="new integration tip" if drift == "retarget" else "peer",
            )
            if drift == "retarget":
                tm.that(
                    u.Tests.git_capture(source, "rev-parse", "HEAD^2"),
                    eq=adoption.candidate_merge_head,
                )
                tm.ok(u.Infra.git_adopt_merge_candidate(adoption))
                tampered = adoption.model_copy(
                    update={"expected_merge_head": adoption.candidate_merge_head}
                )
                tm.that(
                    tm.fail(u.Infra.git_adopt_merge_candidate(tampered)),
                    has="merge adoption receipt belongs to different source state",
                )
        tm.that(index.stat().st_mode, eq=before_mode)
        tm.that(
            u.Tests.git_capture(source, "rev-parse", "HEAD"),
            eq=adoption.expected_head if refusal else adoption.candidate_oid,
        )
        tm.that(
            u.Tests.git_capture(source, "show", ":incoming.txt"), eq="foreign staged"
        )
        tm.that(
            (source / "incoming.txt").read_text(encoding=c.DEFAULT_ENCODING),
            eq="foreign unstaged\n",
        )

    @staticmethod
    def _prepare_adoption_case(
        request: m.Infra.GitMergeAdoptionRequest, index: Path, drift: str
    ) -> m.Infra.GitMergeAdoptionRequest:
        """Arrange competing writes or a different source before adoption.

        Returns:
            The request, extended only for the stage-zero refusal.

        """
        source = request.repo_root
        if drift == "index":
            (source / "raced.txt").write_text(
                "later staged\n", encoding=c.DEFAULT_ENCODING
            )
            u.Tests.git_run(source, "add", "raced.txt")
        if drift == "reference":
            u.Tests.git_run(source, "branch", "shadow", request.expected_head)
            u.Tests.git_run(source, "symbolic-ref", "HEAD", "refs/heads/shadow")
        if drift == "mode":
            index.chmod(0o600)
        if drift == "none":
            TestsFlextInfraGitWorktreeRemoval._arm_adoption_race(request)
        if drift == "cleanup":
            TestsFlextInfraGitWorktreeRemoval._arm_cleanup_rejection(source)
        if drift == "post-ref":
            TestsFlextInfraGitWorktreeRemoval._arm_post_ref_switch(request)
        if drift == "retarget-marker":
            (index.parent / "MERGE_HEAD").write_text(
                f"{request.candidate_merge_head}\n", encoding=c.DEFAULT_ENCODING
            )
        if drift == "stage-zero":
            return request.model_copy(
                update={"paths": (*request.paths, "incoming.txt")},
            )
        return request

    @staticmethod
    def _qualified_deletion(
        tmp_path: Path,
        *,
        staged: bool,
        descendant: bool = False,
        divergent: bool = False,
    ) -> m.Infra.GitMergeAdoptionRequest:
        """Prepare a hook-qualified deletion and its independent staged source.

        Returns:
            The exact observed inputs for adoption in the source repository.

        """
        source = u.Tests.git_repository(tmp_path)
        source_branch = u.Tests.git_capture(source, "symbolic-ref", "--short", "HEAD")
        resolution = "resolution.txt"
        (source / resolution).write_text("base\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(source, "add", resolution)
        u.Tests.git_run(source, "commit", "-m", "Resolution baseline")
        u.Tests.git_run(source, "switch", "-c", "incoming")
        u.Tests.git_run(source, "rm", resolution)
        (source / "incoming.txt").write_text("peer\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(source, "add", "incoming.txt")
        u.Tests.git_run(source, "commit", "-m", "Incoming tree")
        peer = u.Tests.git_capture(source, "rev-parse", "HEAD")
        if descendant:
            (source / "incoming.txt").write_text(
                "new integration tip\n", encoding=c.DEFAULT_ENCODING
            )
            u.Tests.git_run(source, "commit", "-am", "Advance the integration tip")
        if divergent:
            u.Tests.git_run(source, "switch", "-c", "divergent", f"{peer}^")
            u.Tests.git_run(source, "cherry-pick", "--no-commit", peer)
            u.Tests.git_run(source, "commit", "-m", "Unrelated second parent")
        candidate_peer = u.Tests.git_capture(source, "rev-parse", "HEAD")
        u.Tests.git_run(source, "switch", source_branch)
        (source / resolution).write_text("local\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(source, "commit", "-am", "Local tree")
        first = u.Tests.git_capture(source, "rev-parse", "HEAD")
        lane = tmp_path / "merge-candidate"
        u.Tests.git_run(source, "worktree", "add", "--detach", str(lane), first)
        for checkout, merge_head in ((source, peer), (lane, candidate_peer)):
            tm.fail(
                u.Infra.git_merge_no_edit(
                    m.Infra.GitCommitishRequest(
                        repo_root=checkout, commitish=merge_head
                    ),
                    prepare_only=True,
                )
            )
            (checkout / resolution).unlink()
        receipt = TestsFlextInfraGitWorktreeRemoval._pre_commit_tree_receipt(lane)
        u.Tests.git_run(lane, "add", "--", resolution)
        candidate = tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(repo_root=lane, message="Qualified deletion")
            )
        ).oid
        tree = receipt.read_text(encoding=c.DEFAULT_ENCODING).strip()
        tm.that(
            tree, eq=u.Tests.git_capture(lane, "rev-parse", f"{candidate}^{{tree}}")
        )
        incoming = source / "incoming.txt"
        incoming.write_text("foreign staged\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(source, "add", "incoming.txt")
        incoming.write_text("foreign unstaged\n", encoding=c.DEFAULT_ENCODING)
        if staged:
            u.Tests.git_run(source, "add", "--", resolution)
        metadata = Path(u.Tests.git_capture(source, "rev-parse", "--absolute-git-dir"))
        return m.Infra.GitMergeAdoptionRequest(
            repo_root=source,
            candidate_oid=candidate,
            expected_reference=u.Tests.git_capture(source, "symbolic-ref", "HEAD"),
            expected_head=first,
            expected_merge_head=peer,
            expected_tree=tree,
            expected_index_sha256=u.Cli.sha256_file(metadata / "index"),
            paths=(resolution,),
            candidate_merge_head=candidate_peer if candidate_peer != peer else None,
        )

    @staticmethod
    def _arm_adoption_race(request: p.Infra.GitMergeAdoptionRequest) -> None:
        """Try normal competing Git writes while the ref transaction is prepared."""
        source = request.repo_root
        u.Tests.git_run(source, "branch", "shadow", request.expected_head)
        (source / "race.txt").touch()
        hooks = Path(u.Tests.git_capture(source, "config", "core.hooksPath"))
        hook = hooks / "reference-transaction"
        hook.write_text(
            "#!/bin/sh\nset -eu\n"
            '[ "$1" = prepared ] && [ "${FLEXT_ADOPTION_PROBE:-}" = "" ] || exit 0\n'
            "export FLEXT_ADOPTION_PROBE=1\n"
            "while read -r old new ref; do\n"
            f'  if [ "$old" = "{request.candidate_oid}" ]; then\n'
            "    proof=verified-writes-blocked\n"
            f'  elif [ "$new" = "{request.candidate_oid}" ]; then\n'
            "    proof=concurrent-writes-blocked\n"
            "  else\n    continue\n  fi\n"
            "  if git symbolic-ref HEAD refs/heads/shadow; then exit 1; fi\n"
            "  if git add -- race.txt; then exit 1; fi\n"
            '  touch "$(git rev-parse --absolute-git-dir)/$proof"\n'
            "  break\ndone\n",
            encoding=c.DEFAULT_ENCODING,
        )
        hook.chmod(0o755)

    @staticmethod
    def _arm_cleanup_rejection(source: Path) -> None:
        """Veto cleanup once, after the approved ref and index were published."""
        hooks = Path(u.Tests.git_capture(source, "config", "core.hooksPath"))
        hook = hooks / "reference-transaction"
        hook.write_text(
            "#!/bin/sh\nset -eu\n"
            '[ "$1" = prepared ] || exit 0\n'
            'marker="$(git rev-parse --absolute-git-dir)/cleanup-rejected"\n'
            "while read -r old new ref; do\n"
            '  [ "$ref" = AUTO_MERGE ] && [ ! -e "$marker" ] || continue\n'
            '  touch "$marker"\n  exit 1\ndone\n',
            encoding=c.DEFAULT_ENCODING,
        )
        hook.chmod(0o755)

    @staticmethod
    def _arm_post_ref_switch(request: p.Infra.GitMergeAdoptionRequest) -> None:
        """Change symbolic HEAD on the gap following the initial ref commit."""
        source = request.repo_root
        u.Tests.git_run(source, "branch", "shadow", request.candidate_oid)
        hooks = Path(u.Tests.git_capture(source, "config", "core.hooksPath"))
        hook = hooks / "reference-transaction"
        hook.write_text(
            "#!/bin/sh\nset -eu\n"
            '[ "$1" = committed ] || exit 0\n'
            "while read -r old new ref; do\n"
            f'  [ "$old" = "{request.expected_head}" ] || continue\n'
            f'  [ "$new" = "{request.candidate_oid}" ] || continue\n'
            "  git symbolic-ref HEAD refs/heads/shadow\n"
            "  break\ndone\n",
            encoding=c.DEFAULT_ENCODING,
        )
        hook.chmod(0o755)

    @staticmethod
    def _pre_commit_tree_receipt(lane: Path) -> Path:
        """Install a native hook that writes the candidate index tree.

        Returns:
            The receipt path the hook will write.

        """
        hooks = lane.parent / "candidate-hooks"
        hooks.mkdir()
        hook = hooks / "pre-commit"
        hook.write_text(
            "#!/bin/sh\nset -eu\ngit write-tree > "
            '"$(git rev-parse --absolute-git-dir)/hook-tree"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        hook.chmod(0o755)
        u.Tests.git_run(lane, "config", "core.hooksPath", str(hooks))
        metadata = Path(u.Tests.git_capture(lane, "rev-parse", "--absolute-git-dir"))
        return metadata / "hook-tree"


class TestsFlextInfraGitWorktreePreservation:
    """Exercise the last surviving copy of a file or commit at retirement."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "position", ["head", "reflog", "old-side"]
    )
    def test_detached_commit_survives_until_referenced(
        tmp_path: Path,
        position: str,
    ) -> None:
        """A detached commit needs a surviving ref even after HEAD moves back."""
        repository = u.Tests.git_repository(tmp_path)
        lane = tmp_path / "detached"
        u.Tests.git_run(repository, "worktree", "add", "--detach", str(lane), "HEAD")
        u.Tests.git_run(lane, "commit", "--allow-empty", "-m", "Exclusive lane work")
        oid = u.Tests.git_capture(lane, "rev-parse", "HEAD")
        if position == "old-side":
            u.Tests.git_run(lane, "reflog", "expire", "--expire=all", "HEAD")
        if position != "head":
            u.Tests.git_run(lane, "switch", "--detach", "HEAD^")

        tm.fail(u.Infra.git_remove_clean_worktree(repository, lane), has=oid)
        tm.that(lane.is_dir(), truth=True)
        u.Tests.git_run(repository, "update-ref", "refs/wip/checkpoint/recovered", oid)
        tm.ok(u.Infra.git_remove_clean_worktree(repository, lane))
        tm.that(lane.exists(), truth=False)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "resource", ["receipt", "orphan-bytecode"]
    )
    def test_cache_tag_protects_evidence_and_orphan_code(
        tmp_path: Path,
        resource: str,
    ) -> None:
        """A tagged cache cannot dispose of a nested receipt or sourceless code."""
        repository = u.Tests.git_repository(tmp_path)
        exclude = repository / ".git" / "info" / "exclude"
        exclude.write_text("cache/\n", encoding="utf-8")
        lane = u.Tests.git_linked_lane(tmp_path, repository, "cached-lane")
        cache = lane / "cache"
        cache.mkdir()
        (cache / "CACHEDIR.TAG").write_bytes(
            b"Signature: 8a477f597d28d172789f06886806bc55\n"
        )
        if resource == "receipt":
            retained = cache / c.Infra.REPORTS_DIR_NAME / "native.json"
        else:
            retained = Path(cache_from_source(str(cache / "missing.py")))
        retained.parent.mkdir(parents=True)
        retained.write_bytes(b"only copy")

        tm.fail(u.Infra.git_remove_clean_worktree(repository, lane), has=str(retained))
        tm.that(retained.read_bytes(), eq=b"only copy")


class TestsFlextInfraGitWorktreeRetirementReceipt:
    """Worktree retirement accounts for every ignored path it removes."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("blocking", [False, True])
    def test_remove_clean_worktree_receipt_balances_every_ignored_path(
        tmp_path: Path,
        *,
        blocking: bool,
    ) -> None:
        """Every ignored path is counted; small blocker lists identify all paths."""
        repository = u.Tests.git_repository(tmp_path)
        (repository / ".gitignore").write_text(
            "__pycache__/\ntool-cache/\n*.local\n", encoding="utf-8"
        )
        (repository / "mod.py").write_text("VALUE = 1\n", encoding="utf-8")
        u.Tests.git_run(repository, "add", ".gitignore", "mod.py")
        u.Tests.git_run(repository, "commit", "-m", "Add a module")
        lane = u.Tests.git_linked_lane(tmp_path, repository, "balance-lane")
        (lane / "__pycache__").mkdir()
        for name in ("mod.cpython-313.pyc", "mod.cpython-313-pytest-9.2.0.pyc"):
            (lane / "__pycache__" / name).write_bytes(b"bytecode")
        cache = lane / "tool-cache"
        cache.mkdir()
        (cache / "CACHEDIR.TAG").write_bytes(
            b"Signature: 8a477f597d28d172789f06886806bc55\n"
        )
        (cache / "index").write_bytes(b"derived")
        if blocking:
            for name in ("a.local", "b.local"):
                (lane / name).write_text("operator data\n", encoding="utf-8")

        result = u.Infra.git_remove_clean_worktree(repository, lane)

        if blocking:
            tm.fail(result, has="2 of 6 ignored files require preservation")
            tm.that(tm.not_none(result.error), has=str(lane / "a.local"))
            tm.that(tm.not_none(result.error), has=str(lane / "b.local"))
            tm.that(lane.exists(), eq=True)
            return
        (receipt,) = tm.ok(result)
        tm.that(receipt.ignored, eq=4)
        tm.that(receipt.regenerable_bytecode, eq=2)
        tm.that(receipt.regenerable_cache, eq=2)
        tm.that(receipt.preserved, eq=())
        tm.that(
            receipt.summary,
            eq=f"{lane}: 4 ignored = 2 bytecode + 2 cache-tag removed + 0 preserved",
        )
        tm.that(lane.exists(), truth=False)

    @staticmethod
    def test_remove_clean_worktree_bounds_the_ignored_preservation_diagnostic(
        tmp_path: Path,
    ) -> None:
        """Keep all unclassified files while returning a short blocker sample."""
        repository = u.Tests.git_repository(tmp_path)
        (repository / ".git" / "info" / "exclude").write_text(
            "*.local\n",
            encoding="utf-8",
        )
        lane = u.Tests.git_linked_lane(tmp_path, repository, "ignored-lane")
        paths = tuple(lane / f"{index:02}.local" for index in range(12))
        for path in paths:
            path.write_text("operator data\n", encoding="utf-8")

        result = u.Infra.git_remove_clean_worktree(repository, lane)

        tm.fail(result, has="12 of 12 ignored files require preservation")
        diagnostic = tm.not_none(result.error)
        tm.that(diagnostic, has=str(paths[0]))
        tm.that(diagnostic, has="4 more")
        tm.that(str(paths[-1]) in diagnostic, eq=False)
        tm.that(
            [path.read_text(encoding="utf-8") for path in paths],
            eq=["operator data\n"] * len(paths),
        )

    @staticmethod
    def test_retirement_rechecks_private_copies_before_removal(tmp_path: Path) -> None:
        """Only a surviving byte-identical peer can protect an ignored file."""
        repository = u.Tests.git_repository(tmp_path)
        (repository / ".git" / "info" / "exclude").write_text(
            "session.dat\n", encoding="utf-8"
        )
        lane = u.Tests.git_linked_lane(tmp_path, repository, "session-lane")
        original = lane / "session.dat"
        original.write_bytes(b"private")
        primary = repository / original.name
        primary.write_bytes(b"primary")
        archive = tmp_path / "archive"
        archive.mkdir()
        copy = archive / original.name
        roots = (repository, lane, archive)
        for invalid in (Path(archive.name), archive / "missing"):
            tm.fail(
                u.Infra.git_remove_clean_worktree(
                    repository, lane, accept_retained_ignored=(archive, invalid)
                ),
                has=f"existing absolute directories: {invalid}",
            )
        tm.fail(
            u.Infra.git_preflight_worktree_removal(
                repository, lane, accept_retained_ignored=roots
            ),
            has=original.name,
        )
        primary.write_bytes(original.read_bytes())
        tm.fail(
            u.Infra.git_preflight_worktree_removal(
                repository, lane, accept_retained_ignored=(archive,)
            ),
            has=original.name,
        )
        primary.write_bytes(b"primary")
        copy.write_bytes(original.read_bytes())
        (receipt,) = tm.ok(
            u.Infra.git_preflight_worktree_removal(
                repository, lane, accept_retained_ignored=roots
            )
        )
        tm.that(receipt.retained_elsewhere, eq=1)
        copy.write_bytes(b"changed")
        tm.fail(
            u.Infra.git_remove_clean_worktree(
                repository, lane, accept_retained_ignored=roots
            ),
            has=original.name,
        )
        tm.that(original.read_bytes(), eq=b"private")
        copy.write_bytes(original.read_bytes())
        (removed,) = tm.ok(
            u.Infra.git_remove_clean_worktree(
                repository, lane, accept_retained_ignored=roots
            )
        )
        tm.that(removed.retained_elsewhere, eq=1)
        tm.that(primary.read_bytes(), eq=b"primary")
        tm.that(copy.read_bytes(), eq=b"private")
        tm.that(lane.exists(), eq=False)

    @staticmethod
    def test_retirement_classifies_the_intact_checkout_before_any_removal(
        tmp_path: Path,
    ) -> None:
        """A refusal leaves copies, bytecode, reports, and unknown data in place."""
        repository = u.Tests.git_repository(tmp_path)
        (repository / ".git" / "info" / "exclude").write_text(
            "env/\n.reports/\n",
            encoding="utf-8",
        )
        lane = u.Tests.git_linked_lane(tmp_path, repository, "runtime-lane")
        relative_source = Path("env/module.py")
        for checkout in (repository, lane):
            source = checkout / relative_source
            source.parent.mkdir()
            source.write_bytes(b"VALUE = 1\n")
        bytecode = Path(cache_from_source(str(lane / relative_source)))
        bytecode.parent.mkdir()
        bytecode.write_bytes(b"bytecode")
        report = lane / ".reports" / "evidence.json"
        report.parent.mkdir()
        report.write_bytes(b"receipt")
        unknown = lane / "env" / "operator.dat"
        unknown.write_bytes(b"unknown")
        artifacts = (lane / relative_source, bytecode, report, unknown)
        before = tuple(path.read_bytes() for path in artifacts)

        refused = u.Infra.git_remove_clean_worktree(
            repository,
            lane,
            accept_retained_ignored=True,
        )

        tm.fail(refused, has="2 of 4 ignored files require preservation")
        tm.that(tuple(path.read_bytes() for path in artifacts), eq=before)
        backup = tmp_path / "preserved"
        backup.mkdir()
        report.rename(backup / report.name)
        unknown.rename(backup / unknown.name)

        (receipt,) = tm.ok(
            u.Infra.git_remove_clean_worktree(
                repository,
                lane,
                accept_retained_ignored=True,
            )
        )

        tm.that(receipt.regenerable_bytecode, eq=1)
        tm.that(receipt.retained_elsewhere, eq=1)
        tm.that((repository / relative_source).read_bytes(), eq=before[0])
        tm.that((backup / report.name).read_bytes(), eq=b"receipt")
        tm.that((backup / unknown.name).read_bytes(), eq=b"unknown")
        tm.that(lane.exists(), eq=False)

    @staticmethod
    def test_declared_retirement_keeps_independent_repos_and_unknown_files(
        tmp_path: Path,
    ) -> None:
        """Only the declared file can retire, after both blockers are preserved."""
        repository = u.Tests.git_repository(tmp_path)
        (repository / ".git" / "info" / "exclude").write_text(
            ".reports/\n*.local\n", encoding="utf-8"
        )
        lane = u.Tests.git_linked_lane(tmp_path, repository, "declared-lane")
        report = lane / ".reports" / "derived.json"
        nested = report.parent / "independent"
        nested.mkdir(parents=True)
        u.Tests.git_run(nested, "init")
        owned = nested / "actor.txt"
        owned.write_bytes(b"staged")
        u.Tests.git_run(nested, "add", owned.name)
        index = (nested / ".git" / "index").read_bytes()
        owned.write_bytes(b"working")
        report.write_bytes(b"derived")
        other = lane / "private.local"
        other.write_bytes(b"undeclared")

        def declared(relative: str) -> bool:
            return relative.startswith(".reports/")

        refused = u.Infra.git_remove_clean_worktree(
            repository, lane, declared_ignored=declared
        )

        tm.fail(refused, has="2 of 3 ignored files require preservation")
        tm.that(report.read_bytes(), eq=b"derived")
        tm.that(owned.read_bytes(), eq=b"working")
        tm.that((nested / ".git" / "index").read_bytes(), eq=index)
        tm.that(other.read_bytes(), eq=b"undeclared")

        preserved = nested.rename(tmp_path / "preserved-repository")
        retained = other.rename(tmp_path / other.name)
        (receipt,) = tm.ok(
            u.Infra.git_remove_clean_worktree(
                repository, lane, declared_ignored=declared
            )
        )

        tm.that(receipt.ignored, eq=1)
        tm.that(receipt.regenerable_declared, eq=1)
        tm.that((preserved / owned.name).read_bytes(), eq=b"working")
        tm.that((preserved / ".git" / "index").read_bytes(), eq=index)
        tm.that(retained.read_bytes(), eq=b"undeclared")
        tm.that(lane.exists(), eq=False)

    @staticmethod
    def test_retirement_retains_live_external_report_symlink_targets(
        tmp_path: Path,
    ) -> None:
        """Only opted-in report links with surviving targets can retire."""
        repository = u.Tests.git_repository(tmp_path)
        (repository / ".git" / "info" / "exclude").write_text(
            ".reports\n", encoding="utf-8"
        )
        lane = u.Tests.git_linked_lane(tmp_path, repository, "report-links")
        external = tmp_path / "retained.json"
        external.write_bytes(b"retained")
        root_link = lane / ".reports"
        root_link.symlink_to(external)
        nested_link = lane / ".hypothesis" / ".reports"
        nested_link.parent.mkdir()
        nested_link.symlink_to(Path("../../retained.json"))

        regular = lane / "cache" / ".reports" / "evidence.json"
        regular.parent.mkdir(parents=True)
        regular.write_bytes(b"evidence")
        peer = repository / regular.relative_to(lane)
        peer.parent.mkdir(parents=True)
        peer.write_bytes(b"evidence")
        internal = regular.with_name("internal.json")
        internal.symlink_to(regular)
        broken = regular.with_name("broken.json")
        broken.symlink_to(tmp_path / "missing.json")

        tm.fail(
            u.Infra.git_remove_clean_worktree(repository, lane),
            has="5 of 5 ignored files require preservation",
        )

        def declared(relative: str) -> bool:
            return relative in {
                internal.relative_to(lane).as_posix(),
                broken.relative_to(lane).as_posix(),
            }

        refused = u.Infra.git_remove_clean_worktree(
            repository,
            lane,
            accept_retained_ignored=True,
            declared_ignored=declared,
        )
        tm.fail(refused, has="3 of 5 ignored files require preservation")
        for blocker in (regular, internal, broken):
            tm.that(str(blocker) in (refused.error or ""), truth=True)
        tm.that(regular.read_bytes(), eq=b"evidence")
        tm.that(internal.readlink(), eq=regular)
        tm.that(broken.readlink(), eq=tmp_path / "missing.json")
        tm.that(root_link.read_bytes(), eq=b"retained")
        tm.that(nested_link.read_bytes(), eq=b"retained")

        regular.rename(tmp_path / regular.name)
        internal.unlink()
        broken.unlink()
        (receipt,) = tm.ok(
            u.Infra.git_remove_clean_worktree(
                repository, lane, accept_retained_ignored=True
            )
        )
        tm.that(receipt.ignored, eq=2)
        tm.that(receipt.retained_elsewhere, eq=2)
        tm.that(lane.exists(), eq=False)
        tm.that(external.read_bytes(), eq=b"retained")

    @staticmethod
    def test_retirement_receipt_refuses_an_unbalanced_account(tmp_path: Path) -> None:
        """A receipt whose classes do not sum to the ignored total cannot exist."""
        with FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match="unbalanced retirement receipt"
        ):
            m.Infra.GitIgnoredRetirementReceipt(
                root=tmp_path,
                ignored=3,
                regenerable_bytecode=1,
                regenerable_cache=1,
                preserved=(),
            )

    @staticmethod
    def test_retirement_receipt_refuses_a_repeated_blocker(tmp_path: Path) -> None:
        """A repeated blocker cannot stand in for an ignored path left unclassified."""
        with FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match="duplicate preserved path"
        ):
            m.Infra.GitIgnoredRetirementReceipt(
                root=tmp_path,
                ignored=2,
                regenerable_bytecode=0,
                regenerable_cache=0,
                preserved=("a.local", "a.local"),
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "inside_git", [True, False], ids=["git", "plain"]
    )
    def test_files_matching_selects_visible_files_by_pattern(
        tmp_path: Path,
        monkeypatch: t.Tests.MonkeyPatch,
        *,
        inside_git: bool,
    ) -> None:
        """Git-ignored files are never selected; patterns filter the rest."""
        # The redirected make-test TMPDIR can sit inside the superproject
        # worktree; ceiling the discovery at the case root so the plain case
        # exercises the documented outside-a-worktree path.
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
        for name in c.Infra.GIT_REPOSITORY_ENV_KEYS:
            monkeypatch.delenv(name, raising=False)
        if inside_git:
            tm.ok(u.Infra.git_init(m.Infra.GitRepoRequest(repo_root=tmp_path)))
        for relative in ("pkg/mod.py", "pkg/notes.txt", "build/gen.py", "tests/t.py"):
            tm.ok(u.Cli.ensure_dir((tmp_path / relative).parent))
            tm.ok(u.Cli.files_write_text(tmp_path / relative, ""))
        tm.ok(u.Cli.files_write_text(tmp_path / ".gitignore", "build/\n"))

        result = u.Infra.git_files_matching(
            tmp_path, includes=["*.py"], excludes=["tests/*"]
        )

        tm.ok(result)
        visible = ["pkg/mod.py"] if inside_git else ["build/gen.py", "pkg/mod.py"]
        tm.that(
            [path.relative_to(tmp_path.resolve()).as_posix() for path in result.value],
            eq=visible,
        )

    @staticmethod
    def test_files_matching_root_ignores_a_foreign_repository(
        tmp_path: Path,
        monkeypatch: t.Tests.MonkeyPatch,
    ) -> None:
        """A foreign GIT_DIR cannot redirect a root-scoped selection."""
        foreign = tmp_path / "foreign"
        tm.ok(u.Cli.ensure_dir(foreign))
        tm.ok(u.Infra.git_init(m.Infra.GitRepoRequest(repo_root=foreign)))
        tm.ok(u.Cli.files_write_text(foreign / "only.py", ""))
        root = tmp_path / "root"
        tm.ok(u.Cli.ensure_dir(root / "pkg"))
        tm.ok(u.Cli.files_write_text(root / "pkg" / "mod.py", ""))
        monkeypatch.setenv("GIT_DIR", str(foreign / ".git"))
        monkeypatch.setenv("GIT_WORK_TREE", str(foreign))
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(root.parent))

        result = u.Infra.git_files_matching(root, includes=["*.py"])

        tm.ok(result)
        tm.that(
            [path.relative_to(root.resolve()).as_posix() for path in result.value],
            eq=["pkg/mod.py"],
        )

    @staticmethod
    def test_files_matching_fails_for_missing_root(tmp_path: Path) -> None:
        """A root that is not a directory fails instead of selecting nothing."""
        tm.fail(u.Infra.git_files_matching(tmp_path / "missing", includes=["*.py"]))
