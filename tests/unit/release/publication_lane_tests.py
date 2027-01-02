"""Publication lane behavior: what a step produces reaches one pull request.

The lane is the canonical owner release and member propagation share: from a
clean integration checkout, ``u.Infra.git_publish_lane`` enters the lane,
runs the producing step, commits exactly the paths it produced, pushes the
lane and opens or refreshes its pull request.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, m, p, r, tm, u

# Real publication-lane work dominates this module; measured up to 3.37 s at
# load5 55 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from collections.abc import Callable, Generator


class TestsFlextInfraReleasePublicationLane:
    """Behavior contract for the shared publication lane."""

    LANE = "lane/propagation"
    SUBJECT = "chore(deps): propagate the integrated infrastructure"
    _FULL = f"{c.Infra.GENERATED_KEY} full"

    @contextmanager
    def _lane(
        self,
        tmp_path: Path,
    ) -> Generator[tuple[Path, p.Infra.GitLaneRequest, Path]]:
        """Yield a clean integration checkout, its lane request and the ``gh`` log.

        Yields:
            Each ``tuple[Path, m.Infra.GitLaneRequest, Path]``.

        """
        repo = u.Tests.git_repository(tmp_path)
        base = u.Tests.checkout_integration(repo)
        u.Tests.configure_local_origin(repo, tmp_path / "remote")
        # The fixture owner declares the standalone repository; the lane test
        # only binds its integration line to the checkout's base.
        u.Tests.write_standalone_workspace_manifest(repo, repo.name)
        manifest = tm.ok(u.Infra.load_workspace_manifest(repo))[0]
        declared = manifest.model_copy(
            update={
                "integration": m.Infra.WorkspaceIntegrationSpec(
                    provider=manifest.repository.provider,
                    branch=base,
                ),
            }
        )
        u.Infra.workspace_manifest_path(repo).parent.mkdir(exist_ok=True)
        tm.ok(
            u.Cli.yaml_dump(
                u.Infra.workspace_manifest_path(repo),
                declared.model_dump(mode="json"),
            )
        )
        u.Tests.commit_git_changes(repo, "declare integration owner")
        u.Tests.git_run(repo, "push", c.Infra.GIT_ORIGIN, base)
        body = tmp_path / "body.md"
        body.write_text("# Propagation\n", encoding="utf-8")
        gh_log = u.Tests.cli_shim(tmp_path / "bin", c.Infra.GH)
        shim_path = f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}"
        request = m.Infra.GitLaneRequest(
            repo_root=repo,
            branch=self.LANE,
            base=base,
            subject=self.SUBJECT,
            body_file=body,
        )
        with u.Tests.env_vars_context(env_vars={"PATH": shim_path}):
            yield repo, request, gh_log

    @staticmethod
    def _produce(
        target: Path,
        content: str = "produced\n",
    ) -> Callable[[], p.Result[bool]]:
        """Return a producing step that writes ``target``.

        Returns:
            A producing step that writes ``target``.

        """
        return lambda: u.Cli.files_write_text(target, content)

    def _published(self, tmp_path: Path) -> str:
        """Return the lane branch the bare origin carries, or an empty string.

        Returns:
            The lane branch the bare origin carries, or an empty string.

        """
        return u.Tests.git_capture(
            tmp_path / "remote" / "origin.git",
            "branch",
            "--list",
            self.LANE,
        ).strip()

    @FlextInfraTestRunner.nodes.mark.slow
    def test_lane_publishes_from_a_clean_base(
        self,
        tmp_path: Path,
    ) -> None:
        """A clean integration checkout carries its production to one lane.

        A clean checkout on the declared base enters the lane, commits exactly
        the produced path, pushes the lane and opens its pull request.
        """
        with self._lane(tmp_path) as (repo, request, gh_log):
            result = u.Infra.git_publish_lane(
                request, self._produce(repo / "produced.txt")
            )

            tm.ok(result, eq=True)
            tm.that(u.Tests.git_ref_exists(repo, f"refs/heads/{self.LANE}"), eq=True)
            tm.that(self._published(tmp_path), has=self.LANE)
            tm.that(
                u.Tests.git_capture(
                    repo, "show", "--name-only", "--format=%s", self.LANE
                ),
                has=[self.SUBJECT, "produced.txt"],
            )
            tm.that(gh_log.exists(), eq=True)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_body_beyond_github_ceiling_fails_before_publication(
        self,
        tmp_path: Path,
    ) -> None:
        """A body GitHub would reject fails loud: nothing pushed or written."""
        with self._lane(tmp_path) as (repo, request, gh_log):
            request.body_file.write_text(
                "x" * (c.Infra.GH_PULL_REQUEST_BODY_MAX_CHARS + 1),
                encoding="utf-8",
            )

            result = u.Infra.git_publish_lane(
                request, self._produce(repo / "produced.txt")
            )

            tm.fail(result)
            tm.that(result.error or "", has=str(request.body_file))
            tm.that(self._published(tmp_path), eq="")
            tm.that(gh_log.read_text(encoding="utf-8"), lacks="--method")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("open_numbers", "expected"),
        [
            ("", "api --method POST repos/{owner}/{repo}/pulls "),
            ("7\n", "api --method PATCH repos/{owner}/{repo}/pulls/7 "),
            ("7\n8\n", None),
        ],
    )
    def test_only_an_open_pull_request_is_refreshed(
        self,
        tmp_path: Path,
        open_numbers: str,
        expected: str | None,
    ) -> None:
        """The lane edits its one open pull request, else opens a new one.

        A merged or closed pull request on the same head (the previous
        release) is never edited; several open ones fail loud.
        """
        with self._lane(tmp_path) as (repo, request, gh_log):
            (gh_log.parent / f"{c.Infra.GH}.open").write_text(
                open_numbers, encoding="utf-8"
            )

            result = u.Infra.git_publish_lane(
                request, self._produce(repo / "produced.txt")
            )

            calls = gh_log.read_text(encoding="utf-8")
            tm.that(calls, has="pulls?state=open&head={owner}:lane%2Fpropagation&")
            if expected is None:
                tm.fail(result)
                tm.that(result.error or "", has="several open pull requests")
                tm.that(calls, lacks="--method")
                tm.that(self._published(tmp_path), eq="")
            else:
                tm.ok(result, eq=True)
                tm.that(calls.count("--method"), eq=1)
                write = calls.splitlines()[-1]
                tm.that(
                    write,
                    has=[
                        expected,
                        f"-f title={self.SUBJECT}",
                        f"-F body=@{request.body_file}",
                    ],
                )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_dirty_checkout_is_refused(self, tmp_path: Path) -> None:
        """A lane never absorbs changes it did not produce, nor runs its producer."""
        with self._lane(tmp_path) as (repo, request, gh_log):
            (repo / "stray.txt").write_text("wip\n", encoding="utf-8")
            produced = repo / "produced.txt"

            tm.fail(
                u.Infra.git_publish_lane(request, self._produce(produced)),
                has="requires a clean checkout",
            )
            tm.fail(produced.exists())
            tm.fail(u.Tests.git_ref_exists(repo, f"refs/heads/{self.LANE}"))
            tm.fail(gh_log.exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_checkout_off_its_base_is_refused(self, tmp_path: Path) -> None:
        """A lane starts only from the branch its pull request targets."""
        with self._lane(tmp_path) as (repo, request, gh_log):
            tm.ok(u.Tests.git_run(repo, "switch", "--create", "elsewhere"))
            produced = repo / "produced.txt"

            result = u.Infra.git_publish_lane(request, self._produce(produced))

            tm.fail(result, has=f"starts from {request.base}")
            tm.fail(produced.exists())
            tm.fail(u.Tests.git_ref_exists(repo, f"refs/heads/{self.LANE}"))
            tm.fail(gh_log.exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_failed_production_publishes_nothing(self, tmp_path: Path) -> None:
        """The first failure of the producing step ends the lane unpushed."""
        with self._lane(tmp_path) as (_repo, request, gh_log):
            result = u.Infra.git_publish_lane(
                request,
                lambda: r[bool].fail("production failed"),
            )

            tm.fail(result)
            tm.that(self._published(tmp_path), eq="")
            tm.that(gh_log.read_text(encoding="utf-8"), lacks="--method")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "cause", ["", "gh: Bad credentials (HTTP 401)\n"], ids=("absent", "refused")
    )
    def test_an_unusable_gh_fails_before_the_lane_begins(
        self, tmp_path: Path, cause: str
    ) -> None:
        """Without GitHub access nothing is produced, committed or pushed."""
        with self._lane(tmp_path) as (repo, request, gh_log):
            produced = repo / "produced.txt"
            shims = gh_log.parent
            search = {"PATH": os.environ["PATH"]}
            if cause:
                (shims / f"{c.Infra.GH}.refused").write_text(cause, encoding="utf-8")
            else:
                (shims / c.Infra.GH).unlink()
                (shims / c.Infra.GIT).symlink_to(shutil.which(c.Infra.GIT) or "")
                search = {"PATH": str(shims)}
            with u.Tests.env_vars_context(env_vars=search):
                result = u.Infra.git_publish_lane(request, self._produce(produced))

            tm.fail(result, has=cause.strip() or c.Infra.GH)
            tm.that(produced.exists(), eq=False)
            tm.that(u.Tests.git_ref_exists(repo, f"refs/heads/{self.LANE}"), eq=False)
            tm.that(
                u.Tests.git_capture(repo, "branch", "--show-current").strip(),
                eq=request.base,
            )
            tm.that(self._published(tmp_path), eq="")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_rerun_opens_the_pull_request_a_read_only_token_could_not(
        self, tmp_path: Path
    ) -> None:
        """No read shows write permission, so a refused write must be resumable.

        The refusal keeps its native cause; the rerun with a proper token
        opens the pull request of the same commit.
        """
        cause = "gh: Resource not accessible by personal access token (HTTP 403)"
        with self._lane(tmp_path) as (repo, request, gh_log):
            readonly = gh_log.parent / f"{c.Infra.GH}.readonly"
            readonly.write_text(f"{cause}\n", encoding="utf-8")
            produce = self._produce(repo / "produced.txt")

            tm.fail(u.Infra.git_publish_lane(request, produce), has=cause)

            pushed = u.Tests.git_capture(repo, "rev-parse", self.LANE)
            readonly.unlink()
            u.Tests.git_run(repo, "switch", request.base)
            tm.ok(u.Infra.git_publish_lane(request, produce), eq=True)
            tm.that(u.Tests.git_capture(repo, "rev-parse", self.LANE), eq=pushed)
            tm.that(
                gh_log.read_text(encoding="utf-8").splitlines()[-1],
                has="api --method POST repos/{owner}/{repo}/pulls ",
            )

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("refresh", [True, False])
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("local", "expected"),
        [("behind", "2.0.0"), ("diverged", "2.0.0"), ("ahead", "3.0.0")],
    )
    def test_the_published_lane_answers_unless_the_local_one_continues_it(
        self, tmp_path: Path, local: str, expected: str, *, refresh: bool
    ) -> None:
        """A local lane left behind never hides what the remote one was asked for."""
        key = c.Infra.RELEASE_REQUEST_TRAILER
        with self._lane(tmp_path) as (repo, request, _):

            def ask(version: str) -> None:
                u.Tests.git_run(
                    repo, "commit", "--allow-empty", "-m", f"ask\n\n{key}: {version}"
                )

            u.Tests.git_run(repo, "switch", "--create", self.LANE)
            ask("1.0.0")
            asked = u.Tests.git_capture(repo, "rev-parse", "HEAD").strip()
            ask("2.0.0")
            u.Tests.git_run(repo, "push", c.Infra.GIT_ORIGIN, self.LANE)
            if local != "ahead":
                u.Tests.git_run(repo, "switch", request.base)
                u.Tests.git_run(repo, "branch", "--force", self.LANE, asked)
                u.Tests.git_run(repo, "switch", self.LANE)
            if local != "behind":
                ask("3.0.0")
            u.Tests.git_run(repo, "switch", request.base)

            held = u.Infra.git_lane_trailer(
                m.Infra.GitRemoteBranchRequest(repo_root=repo, branch=self.LANE),
                request.base,
                key,
                refresh=refresh,
            )

            tm.ok(held, eq=expected)
            if local != "ahead":
                produced = repo / "produced.txt"
                tm.fail(
                    u.Infra.git_publish_lane(request, self._produce(produced)),
                    has=[self.LANE, "lacks commits of the published lane"],
                )
                tm.that(produced.exists(), eq=False)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("local", [True, False])
    def test_a_rerun_continues_the_lane_of_a_single_branch_clone(
        self, tmp_path: Path, *, local: bool
    ) -> None:
        """A provisioned member fetches one branch and tracks no lane ref."""
        with self._lane(tmp_path) as (repo, request, _):
            u.Tests.git_run(
                repo,
                "config",
                "--replace-all",
                f"remote.{c.Infra.GIT_ORIGIN}.fetch",
                f"+refs/heads/{request.base}:"
                f"refs/remotes/{c.Infra.GIT_ORIGIN}/{request.base}",
            )
            produce = self._produce(repo / "produced.txt")
            tm.ok(u.Infra.git_publish_lane(request, produce), eq=True)
            published = u.Tests.git_capture(repo, "rev-parse", self.LANE)
            tm.that(
                u.Tests.git_ref_exists(
                    repo, f"refs/remotes/{c.Infra.GIT_ORIGIN}/{self.LANE}"
                ),
                eq=False,
            )
            u.Tests.git_run(repo, "switch", request.base)
            if not local:
                u.Tests.git_run(repo, "branch", "--delete", "--force", self.LANE)

            tm.ok(u.Infra.git_publish_lane(request, produce), eq=True)
            tm.that(u.Tests.git_capture(repo, "rev-parse", self.LANE), eq=published)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("refresh", [True, False])
    def test_an_unreadable_checkout_is_never_an_absent_lane(
        self, tmp_path: Path, *, refresh: bool
    ) -> None:
        """A ref Git cannot look up is a failure, not an empty answer."""
        tm.fail(
            u.Infra.git_lane_trailer(
                m.Infra.GitRemoteBranchRequest(repo_root=tmp_path, branch=self.LANE),
                c.Infra.GIT_HEAD,
                c.Infra.RELEASE_REQUEST_TRAILER,
                refresh=refresh,
            )
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "scenario", ["stamp", "dependency", "mixed", "removed", "wrong-root"]
    )
    def test_release_replays_only_its_own_lock_stamp(
        self, tmp_path: Path, scenario: str
    ) -> None:
        """Keep upstream dependency updates and refuse every non-stamp edit."""
        name = c.Infra.UV_LOCK_FILENAME
        seed = (
            '[[package]]\nname = "application"\nversion = "1.0.0"\n'
            'source = { editable = "." }\n'
            '[[package]]\nname = "library"\nversion = "2.0.0"\n'
        )
        base = seed.replace("2.0.0", "2.1.0")
        lane = seed.replace("1.0.0", "1.0.1")
        if scenario == "dependency":
            lane = lane.replace("2.0.0", "2.0.2")
        if scenario == "wrong-root":
            base = base.replace("application", "another")
        with self._lane(tmp_path) as (repo, request, _):
            lock = repo / name
            authored = repo / "notes.txt"
            (repo / ".gitattributes").write_text(f"/{name} -merge\n", encoding="utf-8")
            lock.write_text(seed, encoding="utf-8")
            authored.write_text("original\n", encoding="utf-8")
            u.Tests.commit_git_changes(repo, "seed the release lock")

            def produce() -> p.Result[bool]:
                if scenario == "mixed":
                    authored.write_text("lane\n", encoding="utf-8")
                return u.Cli.files_write_text(lock, lane)

            tm.ok(u.Infra.git_publish_lane(request, produce))
            u.Tests.git_run(repo, "switch", request.base)
            if scenario == "removed":
                lock.unlink()
            else:
                lock.write_text(base, encoding="utf-8")
            authored.write_text("base\n", encoding="utf-8")
            u.Tests.commit_git_changes(repo, "update the integration dependencies")

            def stamp(content: bytes) -> p.Result[bytes]:
                return u.Infra.render_release_lock(content, "application", "1.0.1")

            def reproduce() -> p.Result[bool]:
                tm.that(lock.read_bytes(), eq=base.encode())
                return stamp(lock.read_bytes()).flat_map(
                    lambda data: u.Cli.files_write_text(lock, data.decode())
                )

            result = u.Infra.git_publish_lane(request, reproduce, replay={name: stamp})
            if scenario == "stamp":
                tm.ok(result)
                tm.that(lock.read_bytes(), eq=base.replace("1.0.0", "1.0.1").encode())
                tm.that(authored.read_text(encoding="utf-8"), eq="base\n")
            else:
                tm.fail(result)
                unresolved = tm.ok(
                    u.Infra.git_conflicted_paths(m.Infra.GitRepoRequest(repo_root=repo))
                )
                tm.ok(name in unresolved)
                if scenario == "mixed":
                    tm.ok(authored.name in unresolved)

    def _diverge(self, repo: Path, request: p.Infra.GitLaneRequest, name: str) -> None:
        """Publish ``name`` on the lane, then advance ``name`` on the base."""
        tm.ok(
            u.Infra.git_publish_lane(request, self._produce(repo / name, "lane\n")),
            eq=True,
        )
        u.Tests.git_run(repo, "switch", request.base)
        (repo / name).write_text("base\n", encoding="utf-8")
        u.Tests.commit_git_changes(repo, "advance the base")

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("name", "header", "mode", "published"),
        [
            ("page.md", f"# Title\n\n<!-- {_FULL} -->\n\n", 0o644, True),
            ("hook.sh", f"#!/bin/sh\n# {_FULL}\n", 0o755, True),
            ("data.json", f'{{\n  "description": "{_FULL}",\n', 0o644, True),
            ("__init__.py", f"{c.Infra.AUTOGEN_HEADER}\n", 0o644, True),
            ("page.md", f"<!-- {c.Infra.GENERATED_KEY} merge -->\n", 0o644, False),
            ("page.md", "", 0o644, False),
            ("page.md", f"# Files marked `{_FULL}`\n\n", 0o644, False),
            ("page.md", f"# Title\n\n```yaml\n# {_FULL}\n```\n", 0o644, False),
        ],
    )
    def test_a_conflict_follows_the_policy_the_base_file_declares(
        self, tmp_path: Path, name: str, header: str, mode: int, *, published: bool
    ) -> None:
        """A file the base declares ``full`` is regenerated without attributes.

        Only flext-infra lists its projections in ``.gitattributes``; every
        other repository declares them in the file itself. Text that only
        quotes the declaration stays authored.
        """
        with self._lane(tmp_path) as (repo, request, _):
            page = repo / name
            page.write_text("# Title\n\nseed\n", encoding="utf-8")
            page.chmod(mode)
            u.Tests.commit_git_changes(repo, "add the page")
            tm.ok(u.Infra.git_publish_lane(request, self._produce(page, "lane\n")))
            u.Tests.git_run(repo, "switch", request.base)
            page.write_text(f"{header}base\n", encoding="utf-8")
            u.Tests.commit_git_changes(repo, "advance the base")

            result = u.Infra.git_publish_lane(
                request, self._produce(page, f"{header}regenerated\n")
            )

            if published:
                tm.ok(result, eq=True)
                tm.that(
                    u.Tests.git_capture(repo, "show", f"{self.LANE}:{name}"),
                    has="regenerated",
                )
            else:
                tm.fail(result, has=name)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("attributes", "published"),
        [("-merge linguist-generated", True), ("", False)],
    )
    def test_rerun_regenerates_only_conflicting_projections(
        self,
        tmp_path: Path,
        attributes: str,
        *,
        published: bool,
    ) -> None:
        """A projection conflict takes the base and is regenerated; others fail.

        ``.gitattributes`` declares a full projection ``-merge
        linguist-generated``: the rerun concludes the merge with the base's
        rendering and commits what the producer regenerates from it. A
        conflict on any other path keeps the merge state and fails loud.
        """
        name = "projection.md"
        with self._lane(tmp_path) as (repo, request, _):
            (repo / ".gitattributes").write_text(
                f"/{name} {attributes}\n", encoding="utf-8"
            )
            (repo / name).write_text("seed\n", encoding="utf-8")
            u.Tests.commit_git_changes(repo, "declare the projection")
            self._diverge(repo, request, name)

            result = u.Infra.git_publish_lane(
                request, self._produce(repo / name, "regenerated\n")
            )

            if published:
                tm.ok(result, eq=True)
                tm.that(
                    u.Tests.git_capture(repo, "show", f"{self.LANE}:{name}"),
                    eq="regenerated",
                )
            else:
                tm.fail(result)
                tm.that(result.error or "", has=name)
