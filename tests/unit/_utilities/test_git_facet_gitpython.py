"""Public u.Infra Git facet — GitPython-backed behavior.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shlex
from pathlib import Path

from tests import FlextInfraTestRunner, c, m, tm, u

# Real Git subprocesses dominate this module; measured up to 2.13 s at load5 38
# against the 2 s ordinary budget (flext-0eqr6).
pytestmark = FlextInfraTestRunner.nodes.mark.slow


class _NativeGitHistory:
    """Observe and create commits in disposable repositories."""

    @staticmethod
    def _tip(repository: Path, revision: str) -> str:
        """Resolve ``revision`` to its object id in a real fixture repository.

        Returns:
            The object id Git resolves for ``revision``.

        """
        return u.Tests.git_capture(repository, "rev-parse", revision).strip()

    @staticmethod
    def _sibling_commit(repository: Path) -> str:
        """Write one commit on top of HEAD that no ref of the checkout names.

        Returns:
            The new commit's object id.

        """
        return u.Tests.git_capture(
            repository,
            "commit-tree",
            "HEAD^{tree}",
            "-p",
            "HEAD",
            "-m",
            "test: sibling history",
        ).strip()


class TestsFlextInfraGitFacet(_NativeGitHistory):
    """Exercise the public Git facade against a real repository worktree."""

    @staticmethod
    def _cat_file_children() -> set[str]:
        """Find this process's Git object readers in the native POSIX process table.

        Returns:
            The resulting ``set[str]``.

        """
        processes = tm.ok(u.Cli.run(["ps", "-A", "-o", "ppid=,pid=,args="]))
        owner = str(os.getpid())
        readers: set[str] = set()
        for line in processes.stdout.splitlines():
            parent, pid, *arguments = line.split()
            if parent == owner and arguments[1:2] == ["cat-file"]:
                readers.add(pid)
        return readers

    @classmethod
    def test_head_and_identity_release_their_object_readers(
        cls, real_git_repo: Path
    ) -> None:
        """Neither public Git read keeps a new git cat-file process alive."""
        request = m.Infra.GitRepoRequest(repo_root=real_git_repo)
        original = cls._cat_file_children()
        tm.ok(u.Infra.git_repository_head(request))
        tm.that(cls._cat_file_children() - original, eq=set())
        tm.ok(u.Infra.git_identity(request))
        tm.that(cls._cat_file_children() - original, eq=set())

    @staticmethod
    def test_inside_work_tree_uses_requested_directory(tmp_path: Path) -> None:
        """Control storage and its previews are outside the working tree."""
        repository = u.Tests.git_repository(tmp_path, "consumer")
        nested = repository / "nested"
        nested.mkdir()
        control = repository / ".git"
        preview = control / "source-preview"
        preview.mkdir()
        bare = tmp_path / "bare.git"
        u.Tests.git_run(repository, "init", "--bare", str(bare))
        outside = tmp_path / "outside"
        outside.mkdir()
        for path in (repository, nested, control, preview, bare):
            native = u.Tests.git_capture(
                path, "rev-parse", "--is-inside-work-tree"
            ).strip()
            report = tm.ok(
                u.Infra.git_is_inside_work_tree(m.Infra.GitRepoRequest(repo_root=path))
            )
            tm.that(report.value, eq=native == "true")
        for path in (control, preview, bare, outside, outside / "absent"):
            report = tm.ok(
                u.Infra.git_is_inside_work_tree(m.Infra.GitRepoRequest(repo_root=path))
            )
            tm.that(report.value, eq=False)
        undiscovered = tm.ok(
            u.Infra.git_is_inside_work_tree(
                m.Infra.GitRepoRequest(repo_root=nested),
                search_parent_directories=False,
            )
        )
        tm.that(undiscovered.value, eq=False)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "index_mode", ["ordinary", "v4", "split"]
    )
    def test_retire_index_artifact_preserves_live_and_staged_siblings(
        tmp_path: Path,
        index_mode: str,
    ) -> None:
        """Native Git retains the other index entries and every working file."""
        repository = u.Tests.git_repository(tmp_path, "consumer")
        artifact = repository / "runtime.json"
        sibling = repository / "source.py"
        artifact.write_text('{"portable": true}\n', encoding=c.DEFAULT_ENCODING)
        sibling.write_text("value = 1\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(repository, "add", "--", artifact.name, sibling.name)
        u.Tests.git_run(repository, "commit", "-m", "test: track fixture artifacts")
        sibling.write_text("value = 2\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(repository, "add", "--", sibling.name)
        sibling.write_text("value = 3\n", encoding=c.DEFAULT_ENCODING)
        artifact.write_text('{"operator": true}\n', encoding=c.DEFAULT_ENCODING)
        if index_mode == "v4":
            u.Tests.git_run(repository, "update-index", "--index-version=4")
        elif index_mode == "split":
            u.Tests.git_run(repository, "update-index", "--split-index")
        original_artifact = artifact.read_bytes()
        original_sibling = sibling.read_bytes()
        captured_sibling = tm.ok(
            u.Infra.git_capture_index_file(
                m.Infra.GitRelativePathRequest(
                    repo_root=repository,
                    relative_path=sibling.name,
                ),
            ),
        )
        captured = tm.ok(
            u.Infra.git_capture_index_file(
                m.Infra.GitRelativePathRequest(
                    repo_root=repository,
                    relative_path=artifact.name,
                ),
            ),
        )
        entry = tm.not_none(captured.entry)
        tm.ok(
            u.Infra.git_retire_index_file(
                m.Infra.GitIndexRetirementRequest.model_validate({
                    "repo_root": repository,
                    "entry": entry,
                }),
            ),
        )
        observed_sibling = tm.ok(
            u.Infra.git_capture_index_file(
                m.Infra.GitRelativePathRequest(
                    repo_root=repository,
                    relative_path=sibling.name,
                ),
            ),
        )
        tm.that(observed_sibling, eq=captured_sibling)
        tm.that(artifact.read_bytes(), eq=original_artifact)
        tm.that(sibling.read_bytes(), eq=original_sibling)
        removed = tm.ok(
            u.Infra.git_is_tracked(
                m.Infra.GitRelativePathRequest(
                    repo_root=repository,
                    relative_path=artifact.name,
                ),
            ),
        )
        tm.fail(removed.value)
        native_tree = tm.ok(
            u.Cli.run((c.Infra.GIT, "write-tree"), m.Cli.RunRequest(cwd=repository)),
        ).stdout.strip()
        native_artifact = tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "ls-tree", native_tree, "--", artifact.name),
                m.Cli.RunRequest(cwd=repository),
            ),
        )
        tm.that(native_artifact.stdout, eq="")

    def test_retire_index_artifact_refuses_changed_preimage(
        self,
        tmp_path: Path,
    ) -> None:
        """An outside staging operation leaves new index bytes and live data intact."""
        repository = u.Tests.git_repository(tmp_path, "consumer")
        artifact = repository / "runtime.json"
        artifact.write_text('{"initial": true}\n', encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(repository, "add", "--", artifact.name)
        captured = tm.ok(
            u.Infra.git_capture_index_file(
                m.Infra.GitRelativePathRequest(
                    repo_root=repository,
                    relative_path=artifact.name,
                ),
            ),
        )
        entry = tm.not_none(captured.entry)
        artifact.write_text('{"new": true}\n', encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(repository, "add", "--", artifact.name)
        before = self._lane_bytes(repository)
        rejected = u.Infra.git_retire_index_file(
            m.Infra.GitIndexRetirementRequest.model_validate({
                "repo_root": (repository),
                "entry": (entry),
            }),
        )
        tm.fail(rejected)
        tm.that(rejected.exception, is_=ValueError)
        tm.that(self._lane_bytes(repository), eq=before)

    def test_retire_index_artifact_preserves_another_writer_lock(
        self,
        tmp_path: Path,
    ) -> None:
        """A busy index lock preserves its owner and every repository byte."""
        repository = u.Tests.git_repository(tmp_path, "consumer")
        artifact = repository / "runtime.json"
        artifact.write_text('{"initial": true}\n', encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(repository, "add", "--", artifact.name)
        captured = tm.ok(
            u.Infra.git_capture_index_file(
                m.Infra.GitRelativePathRequest(
                    repo_root=repository,
                    relative_path=artifact.name,
                ),
            ),
        )
        entry = tm.not_none(captured.entry)
        index = Path(
            u.Tests.git_capture(
                repository,
                "rev-parse",
                "--path-format=absolute",
                "--git-path",
                "index",
            ).strip(),
        )
        index.with_name(f"{index.name}.lock").write_bytes(
            b"another writer owns this lock\n"
        )
        before = self._lane_bytes(repository)
        rejected = u.Infra.git_retire_index_file(
            m.Infra.GitIndexRetirementRequest.model_validate({
                "repo_root": (repository),
                "entry": (entry),
            }),
        )
        tm.fail(rejected)
        tm.that(rejected.exception, is_=OSError)
        tm.that(self._lane_bytes(repository), eq=before)

    @staticmethod
    def _lane_bytes(repository: Path) -> tuple[tuple[str, bytes], ...]:
        """Observe fixture bytes, including the Git index, refs, and reflogs.

        Returns:
            Every regular fixture file's relative path and exact contents.

        """
        return tuple(
            (path.relative_to(repository).as_posix(), path.read_bytes())
            for path in sorted(repository.rglob("*"))
            if path.is_file()
        )

    @staticmethod
    def _enable_tag_following(repository: Path) -> None:
        u.Tests.git_run(repository, "config", "push.followTags", "true")
        u.Tests.git_run(repository, "tag", "-a", "local-only", "-m", "private", "HEAD")

    def test_push_upstream_publishes_and_never_forces(
        self,
        git_lane_repository: tuple[Path, Path, str],
    ) -> None:
        """A push publishes HEAD; a remote branch that moved rejects the next one.

        The incident ``refs/stash`` is seeded by ``update-ref`` and refuses
        nothing: the push is the native Git operation.
        """
        repository, remote, _ = git_lane_repository
        u.Tests.git_run(repository, "update-ref", "refs/stash", "HEAD")
        self._enable_tag_following(repository)
        reference = f"{c.Infra.GIT_REFS_HEADS}publication-candidate"
        request = m.Infra.GitPushRequest(
            repo_root=repository,
            branch="publication-candidate",
        )

        tm.ok(u.Infra.git_push_upstream(request))

        tm.that(u.Tests.git_capture(remote, "tag", "--list").strip(), eq="")
        tm.that(self._tip(remote, reference), eq=self._tip(repository, "HEAD"))
        moved = self._sibling_commit(repository)
        u.Tests.git_run(
            repository,
            "push",
            "--no-follow-tags",
            c.Infra.GIT_DEFAULT_REMOTE,
            f"{moved}:{reference}",
        )

        tm.fail(u.Infra.git_push_upstream(request))

        tm.that(self._tip(remote, reference), eq=moved)
        tm.that(u.Tests.git_capture(remote, "tag", "--list").strip(), eq="")

    def test_create_branch_creates_at_start_and_refuses_duplicates(
        self,
        tmp_path: Path,
    ) -> None:
        """A new name is created at its start point; an existing name is refused."""
        repository = u.Tests.git_repository(tmp_path)
        request = m.Infra.GitBranchCreateRequest(
            repo_root=repository,
            branch="candidate",
        )

        tm.ok(u.Infra.git_create_branch(request))

        head = self._tip(repository, "HEAD")
        tm.that(self._tip(repository, "refs/heads/candidate"), eq=head)
        moved = self._sibling_commit(repository)
        tm.fail(
            u.Infra.git_create_branch(
                m.Infra.GitBranchCreateRequest(
                    repo_root=repository,
                    branch="candidate",
                    start=moved,
                ),
            ),
        )
        tm.that(self._tip(repository, "refs/heads/candidate"), eq=head)

    @staticmethod
    def test_create_branch_switch_carries_changes_and_refuses_duplicates(
        tmp_path: Path,
    ) -> None:
        """Switching onto the new branch keeps uncommitted bytes; a repeat fails."""
        repository = u.Tests.git_repository(tmp_path)
        carried = repository / "carried.txt"
        carried.write_text("uncommitted\n", encoding="utf-8")
        request = m.Infra.GitBranchCreateRequest(
            repo_root=repository,
            branch="carrying",
            switch=True,
        )

        tm.ok(u.Infra.git_create_branch(request))

        tm.that(
            tm.ok(
                u.Infra.git_current_branch(
                    m.Infra.GitRepoRequest(repo_root=repository),
                ),
            ).text,
            eq="carrying",
        )
        tm.that(carried.read_text(encoding="utf-8"), eq="uncommitted\n")
        tm.fail(u.Infra.git_create_branch(request))

    def test_delete_ref_is_a_compare_and_swap_on_the_expected_oid(
        self,
        tmp_path: Path,
    ) -> None:
        """A ref is deleted only while it still names the expected object."""
        repository = u.Tests.git_repository(tmp_path)
        u.Tests.git_run(repository, "branch", "retired")
        reference = f"{c.Infra.GIT_REFS_HEADS}retired"
        head = self._tip(repository, reference)

        stale = u.Infra.git_delete_ref(
            m.Infra.GitDeleteRefRequest(
                repo_root=repository,
                reference=reference,
                expected_oid=self._sibling_commit(repository),
            ),
        )

        tm.fail(stale)
        tm.that(self._tip(repository, reference), eq=head)
        tm.ok(
            u.Infra.git_delete_ref(
                m.Infra.GitDeleteRefRequest(
                    repo_root=repository,
                    reference=reference,
                    expected_oid=head,
                ),
            ),
        )
        tm.that(u.Tests.git_ref_exists(repository, reference), eq=False)

        lane = u.Tests.git_linked_lane(tmp_path, repository, "observed")
        checked_out = f"{c.Infra.GIT_REFS_HEADS}observed"
        tm.fail(
            u.Infra.git_delete_ref(
                m.Infra.GitDeleteRefRequest(
                    repo_root=repository, reference=checked_out, expected_oid=head
                )
            ),
            has=str(lane),
        )
        transient = "refs/checkpoints/temporary"
        exclusive = self._sibling_commit(repository)
        u.Tests.git_run(repository, "update-ref", transient, exclusive)
        tm.ok(
            u.Infra.git_delete_ref(
                m.Infra.GitDeleteRefRequest(
                    repo_root=repository, reference=transient, expected_oid=exclusive
                )
            )
        )
        tm.that(u.Tests.git_ref_exists(repository, transient), eq=False)

    def test_delete_remote_branch_requires_and_honours_its_lease(
        self,
        git_lane_repository: tuple[Path, Path, str],
    ) -> None:
        """No observed identity or a moved remote tip keeps the remote branch."""
        repository, remote, _ = git_lane_repository
        head = self._tip(repository, "HEAD")
        tm.ok(
            u.Infra.git_push_upstream(
                m.Infra.GitPushRequest(
                    repo_root=repository,
                    branch="publication-candidate",
                ),
            ),
        )
        self._enable_tag_following(repository)
        unleased = m.Infra.GitRemoteBranchRequest(
            repo_root=repository,
            branch="publication-candidate",
        )

        tm.fail(
            u.Infra.git_delete_remote_branch(unleased),
            has="requires its observed object identity",
        )
        tm.fail(
            u.Infra.git_delete_remote_branch(
                m.Infra.GitRemoteBranchRequest(
                    repo_root=repository,
                    branch="publication-candidate",
                    expected_oid=self._sibling_commit(repository),
                ),
            ),
        )
        tm.that(tm.ok(u.Infra.git_remote_branch_oid(unleased)).text, eq=head)

        tm.ok(
            u.Infra.git_delete_remote_branch(
                m.Infra.GitRemoteBranchRequest(
                    repo_root=repository,
                    branch="publication-candidate",
                    expected_oid=head,
                ),
            ),
        )
        tm.that(tm.ok(u.Infra.git_remote_branch_oid(unleased)).text, eq="")
        tm.that(u.Tests.git_capture(remote, "tag", "--list").strip(), eq="")

    @FlextInfraTestRunner.nodes.mark.parametrize("origin", ["new", "local", "remote"])
    def test_add_lane_worktree_checks_out_the_lane_branch(
        self,
        tmp_path: Path,
        origin: str,
    ) -> None:
        """A lane is added for a new, an existing local, or a remote-tracked branch.

        A branch a worktree already checks out is refused by Git itself.
        """
        repository = u.Tests.git_repository(tmp_path)
        head = self._tip(repository, "HEAD")
        if origin == "local":
            u.Tests.git_run(repository, "branch", "candidate")
        elif origin == "remote":
            u.Tests.git_run(
                repository,
                "update-ref",
                f"refs/remotes/{c.Infra.GIT_DEFAULT_REMOTE}/candidate",
                "HEAD",
            )
        lane = tmp_path / "candidate-lane"
        request = m.Infra.GitWorktreeAddRequest(
            repo_root=repository,
            lane=lane,
            branch="candidate",
            base="HEAD",
            local_branch_exists=origin == "local",
            track_remote=origin == "remote",
        )

        tm.ok(u.Infra.git_add_lane_worktree(request))

        tm.that(
            tm.ok(
                u.Infra.git_current_branch(m.Infra.GitRepoRequest(repo_root=lane)),
            ).text,
            eq="candidate",
        )
        tm.that(self._tip(lane, "HEAD"), eq=head)
        second = tmp_path / "second-lane"
        tm.fail(
            u.Infra.git_add_lane_worktree(
                request.model_copy(update={"lane": second}),
            ),
        )
        tm.that(second.exists(), truth=False)

    @staticmethod
    def test_tracked_scope_preserves_literal_names_across_index_states(
        tmp_path: Path,
    ) -> None:
        repository = u.Tests.git_repository(tmp_path)
        scope = repository / "literal names"
        scope.mkdir()
        tracked = scope / ' tracked "name"\n.csv '
        raw_name = scope / os.fsdecode(b"tracked-\xff.csv")
        removed = scope / "removed.csv"
        renamed = scope / "rename -> source.csv"
        for path in (tracked, raw_name, removed, renamed):
            path.write_text("column\nvalue\n", encoding="utf-8")
        u.Tests.git_run(repository, "add", "--", scope.name)
        u.Tests.git_run(repository, "commit", "-m", "literal tracked paths")
        destination = scope / ' rename -> target\n".csv '
        u.Tests.git_run(repository, "mv", "--", str(renamed), str(destination))
        u.Tests.git_run(repository, "rm", "--cached", "--", str(removed))
        (repository / ".ignore").write_text("removed.csv\n", encoding="utf-8")
        untracked = scope / ' new\n" -> file.csv '
        untracked.write_text("column\nnew\n", encoding="utf-8")

        paths = tm.not_none(u.Infra.git_tracked_scope_paths(scope))

        # Tracked authority: index plus dirty tracked paths only. The staged
        # deletion stays (rm --cached), the ignored file stays (force-indexed),
        # and the untracked file never enters the inventory.
        tm.that(set(paths), eq={tracked, raw_name, removed, destination})
        tm.fail(untracked in paths)

    @staticmethod
    def test_tracked_scope_propagates_corrupt_index_failure(
        tmp_path: Path,
    ) -> None:
        repository = u.Tests.git_repository(tmp_path)
        (repository / c.GIT_DIR_NAME / "index").write_bytes(b"invalid index")

        with FlextInfraTestRunner.nodes.raises(Exception, match="index"):
            u.Infra.git_tracked_scope_paths(repository)

    @staticmethod
    def test_identity_marks_only_a_missing_symbolic_branch_as_unborn(
        tmp_path: Path,
    ) -> None:
        repository = tmp_path / "unborn"
        repository.mkdir()
        u.Tests.git_run(repository, "init", "--initial-branch=initial")
        request = m.Infra.GitRepoRequest(repo_root=repository)

        unborn = u.Infra.git_identity(request)

        tm.ok(unborn)
        branch_ref = repository / c.GIT_DIR_NAME / "refs" / "heads" / "initial"
        branch_ref.write_text("invalid object identifier\n", encoding="utf-8")

        corrupted = u.Infra.git_identity(request)

        tm.fail(corrupted)
        tm.not_none(corrupted.exception)

    @staticmethod
    def test_identity_index_failure_is_not_unborn(tmp_path: Path) -> None:
        repository = u.Tests.git_repository(tmp_path)
        (repository / c.GIT_DIR_NAME / "index").write_bytes(b"invalid index")

        result = u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=repository))

        tm.fail(result)
        tm.not_none(result.exception)

    @staticmethod
    def test_tracked_scope_refreshes_after_index_mutation(
        tmp_path: Path,
    ) -> None:
        """Only indexed files enter tracked scope, with no stale index inventory."""
        repository = u.Tests.git_repository(tmp_path)
        scope = repository / "src"
        scope.mkdir()

        tm.that(u.Infra.git_tracked_scope_paths(scope), eq=[])
        created = scope / "created.py"
        created.write_text("VALUE = 1\n", encoding="utf-8")

        tm.that(u.Infra.git_tracked_scope_paths(scope), eq=[])
        _ = u.Tests.git_run(repository, "add", "--", "src/created.py")
        tm.that(u.Infra.git_tracked_scope_paths(scope), eq=[created])
        names = tm.not_none(u.Infra.git_tracked_top_level_dir_names(repository))
        tm.that(scope.name in names, eq=True)
        _ = u.Tests.git_run(repository, "commit", "-m", "tracked folder")
        # A staged deletion ends the folder, whatever ignored leftover stays in it.
        _ = u.Tests.git_run(repository, "rm", "--", "src/created.py")
        (scope / "__pycache__").mkdir(parents=True)
        tm.that(u.Infra.git_tracked_scope_paths(scope), eq=[])
        names = tm.not_none(u.Infra.git_tracked_top_level_dir_names(repository))
        tm.that(scope.name in names, eq=False)

    @staticmethod
    def test_source_scope_refreshes_after_filesystem_mutation(
        tmp_path: Path,
    ) -> None:
        """Source inventory includes unpublished files without staging them."""
        repository = u.Tests.git_repository(tmp_path)
        scope = repository / "src"
        scope.mkdir()
        tm.that(u.Infra.git_source_scope_paths(scope), eq=())

        created = scope / "created.py"
        created.write_text("VALUE = 1\n", encoding="utf-8")

        tm.that(u.Infra.git_source_scope_paths(scope), eq=(created,))
        tm.that(u.Infra.git_tracked_scope_paths(scope), eq=[])

        u.Tests.git_run(repository, "add", "--", "src/created.py")
        captured = tm.ok(u.Cli.atomic_read_binary_file_state(created, required=True))
        tm.that(u.Infra.git_tracked_scope_paths(scope), eq=[created])
        created.unlink()

        tm.fail(u.Cli.atomic_verify_binary_file_states((captured,)))
        tm.that(u.Infra.git_source_scope_paths(scope), eq=())
        tm.that(u.Infra.git_tracked_scope_paths(scope), eq=[])
        tm.that(
            u.Tests.git_capture(repository, "ls-files", "--", "src/created.py").strip(),
            eq="src/created.py",
        )

    @staticmethod
    def test_invalid_nested_git_marker_matches_native_tracked_scope(
        tmp_path: Path,
    ) -> None:
        """An empty Git marker never turns untracked files into tracked sources."""
        repository = u.Tests.git_repository(tmp_path)
        project = repository / "project"
        project.mkdir()
        (project / c.GIT_DIR_NAME).mkdir()
        source = project / "src" / "package"
        source.mkdir(parents=True)
        created = source / "module.py"
        created.write_text("VALUE = 1\n", encoding="utf-8")
        sibling = repository / "tracked.py"
        sibling.write_text("VALUE = 2\n", encoding="utf-8")
        _ = u.Tests.git_run(repository, "add", "--", sibling.name)
        native = u.Tests.git_capture(repository, "ls-files", "--", "project/src")

        tracked = u.Infra.git_tracked_scope_paths(project / "src")

        tm.that(native.strip(), eq="")
        tm.that(tracked, eq=[])

    @staticmethod
    def test_tracked_scope_does_not_borrow_an_ignoring_parent_repository(
        tmp_path: Path,
    ) -> None:
        """An explicitly selected ignored scope remains excluded by its repository."""
        repository = u.Tests.git_repository(tmp_path)
        (repository / ".ignore").write_text("scratch/\n", encoding="utf-8")
        ignored_scope = repository / "scratch" / "project"
        ignored_scope.mkdir(parents=True)
        (ignored_scope / "README.md").write_text("# Project\n", encoding="utf-8")

        tracked = u.Infra.git_tracked_scope_paths(ignored_scope)

        tm.that(tracked, eq=[])

    @staticmethod
    def test_merge_no_edit_requires_a_non_fast_forward_merge(
        tmp_path: Path,
    ) -> None:
        repository = u.Tests.git_repository(tmp_path)
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "branch", "topic"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True)
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", "topic"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True)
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
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", "main"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True)
        )
        tm.ok(
            u.Infra.git_merge_no_edit(
                m.Infra.GitCommitishRequest(repo_root=repository, commitish=topic),
            ),
        )
        parents = tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "rev-list",
                    "--parents",
                    "-n",
                    c.ParserBooleanToken.ONE,
                    "HEAD",
                ],
                m.Cli.RunRequest(cwd=repository),
            ).map(lambda output: output.stdout.strip()),
        ).split()
        tm.that(parents, length=3)


@FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraBranchRetirement(_NativeGitHistory):
    """Exercise branch retention while native Git writers contend."""

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "position", ["tip", "old-side", "new-side"]
    )
    def test_unchecked_branch_keeps_every_unpreserved_commit(
        self, tmp_path: Path, position: str
    ) -> None:
        """A branch and its aliases cannot preserve the branch's own history."""
        repository = u.Tests.git_repository(tmp_path)
        lane = u.Tests.git_linked_lane(tmp_path, repository, "observer")
        reference = f"{c.Infra.GIT_REFS_HEADS}retiring"
        baseline = self._tip(repository, "HEAD")
        exclusive = self._sibling_commit(repository)
        u.Tests.git_run(
            repository, "update-ref", "--create-reflog", reference, exclusive
        )
        if position != "tip":
            u.Tests.git_run(repository, "update-ref", reference, baseline, exclusive)
            entry = 1 if position == "old-side" else 0
            u.Tests.git_run(repository, "reflog", "delete", f"{reference}@{{{entry}}}")
        u.Tests.git_run(
            repository, "symbolic-ref", "refs/remotes/origin/HEAD", reference
        )
        request = m.Infra.GitDeleteRefRequest(
            repo_root=lane, reference=reference, expected_oid=self._tip(lane, reference)
        )
        tm.fail(u.Infra.git_delete_ref(request), has=exclusive)
        tm.that(self._tip(repository, reference), eq=request.expected_oid)
        u.Tests.git_run(repository, "branch", "preserved", exclusive)
        tm.ok(u.Infra.git_delete_ref(request))
        tm.that(u.Tests.git_ref_exists(repository, reference), eq=False)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "contender", ["branch", "witness", "checkout"]
    )
    def test_retirement_rechecks_native_transaction(
        self, tmp_path: Path, contender: str
    ) -> None:
        """The prepared Git transaction protects reflog and witness until commit."""
        repository = u.Tests.git_repository(tmp_path)
        lane = u.Tests.git_linked_lane(tmp_path, repository, "observer")
        target = "refs/heads/retiring"
        witness = "refs/heads/archive"
        exclusive = self._sibling_commit(repository)
        for ref in (target, witness):
            u.Tests.git_run(repository, "update-ref", ref, exclusive)
        if contender == "checkout":
            # The outer hook holds packed-refs until this switch returns.
            # HEAD can move immediately; its optional cleanup must not wait
            # for the same outer hook.
            command = [
                "git",
                "-C",
                str(lane),
                "-c",
                "core.packedRefsTimeout=0",
                "switch",
                "retiring",
            ]
        else:
            ref = target if contender == "branch" else witness
            command = ["git", "-C", str(repository), "update-ref", ref, "HEAD"]
        result_file = tmp_path / "contender-status"
        hooks = tmp_path / "branch-hooks"
        hooks.mkdir()
        hook = hooks / "reference-transaction"
        hook.write_text(
            '#!/bin/sh\n[ "$1" = prepared ] || exit 0\n'
            "dd if=/dev/zero bs=4096 count=64 >&2 2>/dev/null\n"
            "unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR\n"
            "while read -r old new ref; do\n"
            f'  [ "$ref" = {target} ] || continue\n'
            '  case "$new" in *[!0]*) continue;; esac\n'
            f"  {shlex.join(command)} >/dev/null 2>&1\n"
            f"  echo $? > {shlex.quote(str(result_file))}\n"
            "done\n",
            encoding="utf-8",
        )
        hook.chmod(0o755)
        u.Tests.git_run(repository, "config", "core.hooksPath", str(hooks))

        retirement = u.Infra.git_delete_ref(
            m.Infra.GitDeleteRefRequest(
                repo_root=repository, reference=target, expected_oid=exclusive
            )
        )
        status = int(result_file.read_text(encoding="utf-8"))
        if contender == "checkout":
            tm.that(status, eq=0)
            tm.fail(retirement, has=str(lane))
            tm.that(self._tip(repository, target), eq=exclusive)
        else:
            tm.that(status != 0, eq=True)
            tm.ok(retirement)
            tm.that(u.Tests.git_ref_exists(repository, target), eq=False)
        tm.that(self._tip(repository, witness), eq=exclusive)
