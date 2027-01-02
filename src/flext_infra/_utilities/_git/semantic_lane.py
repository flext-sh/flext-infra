"""Canonical publication lane for ``u.Infra``: produced paths to one pull request.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from flext_cli import u

from flext_infra import c, m, r, t
from flext_infra._utilities import FlextInfraUtilitiesGithubRest
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitSemanticPaths,
    FlextInfraUtilitiesGitSemanticPublish,
    FlextInfraUtilitiesGitSemanticRefs,
    FlextInfraUtilitiesGitWorktreeStatus,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from flext_infra import p


class FlextInfraUtilitiesGitSemanticLane:
    """Own the lane every repository publication shares (release, propagation)."""

    @classmethod
    def _verified_lane_base(cls, request: p.Infra.GitLaneRequest) -> p.Result[Path]:
        """Require a clean checkout on the lane base and return the repo root.

        Returns:
            The resulting ``p.Result[Path]``.

        """
        root = request.repo_root
        status = FlextInfraUtilitiesGitWorktreeStatus.git_status(
            m.Infra.GitStatusRequest(repo_root=root)
        )
        if status.failure:
            return r[Path].from_failure(status)
        if status.value.dirty:
            return r[Path].fail(
                f"lane {request.branch} requires a clean checkout: {root}\n"
                f"{status.value.porcelain}",
            )
        current = FlextInfraUtilitiesGitSemanticRefs.git_current_branch(
            m.Infra.GitRepoRequest(repo_root=root)
        )
        if current.failure:
            return r[Path].from_failure(current)
        if current.value.text != request.base:
            return r[Path].fail(
                f"lane {request.branch} starts from {request.base}, "
                f"not {current.value.text}",
            )
        return r[Path].ok(root)

    @classmethod
    def git_publish_lane(
        cls,
        request: p.Infra.GitLaneRequest,
        produce: Callable[[], p.Result[bool]],
        *,
        replay: Mapping[str, Callable[[bytes], p.Result[bytes]]] | None = None,
    ) -> p.Result[bool]:
        """Carry what ``produce`` writes from ``base`` to a pull request on ``branch``.

        GitHub must answer for the lane's pull request before anything is
        written, locally or remotely. That read proves authentication and
        reachability, not permission to write: a refused write fails with its
        cause and a rerun continues the lane. The checkout must be clean on
        ``base``, so every path the status lists after ``produce`` was produced
        by it; exactly those paths are committed under ``subject``, the lane is
        pushed, and its pull request is opened or updated. A rerun continues the
        open lane (local or remote), merges ``base`` in, reproduces identical
        bytes and commits nothing. A lane that carries nothing beyond
        ``base`` publishes nothing: the checkout
        returns to ``base``, the empty lane branch is removed, and the result
        is ``False``.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        base = cls._verified_lane_base(request)
        if base.failure:
            return r[bool].from_failure(base)
        admitted = cls._open_pull_request_numbers(request)
        if admitted.failure:
            return r[bool].from_failure(admitted)
        produced = (
            cls
            ._git_enter_lane(request, replay)
            .flat_map(lambda _: produce())
            .flat_map(lambda _: cls._git_commit_produced(request))
        )
        if produced.failure:
            return produced
        ahead = u.Cli.run(
            [c.Infra.GIT, "rev-list", "--count", f"{request.base}..{request.branch}"],
            m.Cli.RunRequest(cwd=base.value),
        ).map(lambda output: output.stdout.strip())
        if ahead.failure:
            return r[bool].from_failure(ahead)
        return (
            cls._git_discard_empty_lane(request)
            if ahead.value.strip() == c.ParserBooleanToken.ZERO
            else cls._git_open_pull_request(request)
        )

    @classmethod
    def _git_discard_empty_lane(cls, request: p.Infra.GitLaneRequest) -> p.Result[bool]:
        """Return to ``base`` and remove the lane branch that carries nothing.

        Returns:
            To ``base`` and remove the lane branch that carries nothing.

        """
        root = request.repo_root
        for command in (
            [c.Infra.GIT, "switch", request.base],
            [c.Infra.GIT, "branch", "--delete", request.branch],
        ):
            outcome = u.Cli.run(command, m.Cli.RunRequest(cwd=root)).map(lambda _: True)
            if outcome.failure:
                return outcome
        return r[bool].ok(value=False)

    @staticmethod
    def _git_has_ref(root: Path, ref: str) -> p.Result[bool]:
        """Whether the checkout already holds ``ref``.

        Returns:
            Whether ``ref`` exists, or the failure to read it.

        """
        return FlextInfraUtilitiesGitSemanticRefs.git_ref_exists(
            m.Infra.GitRefRequest(repo_root=root, reference=ref)
        ).map(lambda report: report.value)

    @staticmethod
    def _git_refresh_lane(request: p.Infra.GitRemoteBranchRequest) -> p.Result[str]:
        """Ask the remote for the lane and fetch it when published.

        The commit answers, not the remote-tracking ref: a single-branch clone
        fetches the lane without ever writing that ref.

        Returns:
            The published tip, ``""`` when absent, or the remote's failure.

        """
        return FlextInfraUtilitiesGitSemanticRefs.git_remote_branch_oid(
            request
        ).flat_map(
            lambda tip: (
                FlextInfraUtilitiesGitSemanticPublish.git_fetch_remote_branch(
                    request
                ).map(lambda _: tip.text)
                if tip.text
                else r[str].ok("")
            )
        )

    @classmethod
    def _lane_ref(cls, root: Path, branch: str, *, refresh: bool) -> p.Result[str]:
        """Name what continues the lane: the local branch, the remote one, or none.

        The published lane answers unless the local branch already contains it.
        ``refresh`` asks the remote and fetches; without it the checkout's
        remote-tracking ref answers, so no credential is needed.

        Returns:
            The commit-ish the lane continues from, ``""`` for a new lane; a
            checkout, or a refreshed remote, that cannot answer is a failure,
            never an absent lane.

        """
        tracking = f"refs/remotes/{c.Infra.GIT_ORIGIN}/{branch}"
        request = m.Infra.GitRemoteBranchRequest(repo_root=root, branch=branch)
        published = (
            cls._git_refresh_lane(request)
            if refresh
            else cls._git_has_ref(root, tracking).map(
                lambda held: tracking if held else ""
            )
        )
        if published.failure:
            return published
        remote = published.value
        local = cls._git_has_ref(root, f"refs/heads/{branch}")
        if local.failure or not (local.value and remote):
            return local.map(lambda held: branch if held else remote)
        # A local lane without every published commit is a stale or foreign copy.
        return FlextInfraUtilitiesGitSemanticRefs.git_is_ancestor(
            m.Infra.GitAncestryRequest(
                repo_root=root, ancestor=remote, descendant=f"refs/heads/{branch}"
            )
        ).map(lambda contained: branch if contained.value else remote)

    @classmethod
    def git_lane_trailer(
        cls,
        request: p.Infra.GitRemoteBranchRequest,
        base: str,
        key: str,
        *,
        refresh: bool = True,
    ) -> p.Result[str]:
        """Read the newest ``key`` trailer among what the lane adds to ``base``.

        Returns:
            The value, or ``""`` for no lane and no trailer.

        """
        resolved = cls._lane_ref(request.repo_root, request.branch, refresh=refresh)
        if resolved.failure or not resolved.value:
            return resolved
        return u.Cli.run(
            [
                c.Infra.GIT,
                "log",
                "--topo-order",
                f"--format=%(trailers:key={key},valueonly)",
                f"{base}..{resolved.value}",
            ],
            m.Cli.RunRequest(cwd=request.repo_root),
        ).map(lambda output: next(iter(output.stdout.split()), ""))

    @classmethod
    def _git_record_trailer(
        cls, request: p.Infra.GitLaneRequest, message: str
    ) -> p.Result[bool]:
        """Record a trailer that came with no file change, once.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        key, _, value = request.trailer.partition(": ")
        lane = m.Infra.GitRemoteBranchRequest(
            repo_root=request.repo_root, branch=request.branch
        )
        return cls.git_lane_trailer(lane, request.base, key).flat_map(
            lambda recorded: (
                r[bool].ok(value=True)
                if recorded == value
                else u.Cli.run(
                    [c.Infra.GIT, "commit", "--allow-empty", "-m", message],
                    m.Cli.RunRequest(cwd=request.repo_root),
                ).map(lambda _: True)
            )
        )

    @classmethod
    def _git_enter_lane(
        cls, request: p.Infra.GitLaneRequest, replay: t.Infra.Replay | None
    ) -> p.Result[bool]:
        """Continue the lane ``_lane_ref`` names, else start at HEAD.

        A local branch that lacks published commits is never continued or moved.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        root, branch = request.repo_root, request.branch
        resolved = cls._lane_ref(root, branch, refresh=True)
        if resolved.failure:
            return r[bool].from_failure(resolved)
        ref = resolved.value
        local = cls._git_has_ref(root, f"refs/heads/{branch}")
        if local.failure:
            return local
        if local.value and ref != branch:
            return r[bool].fail(
                f"local branch {branch} in {root} lacks commits of the published "
                "lane; update or remove it, then run again"
            )
        arguments = (
            (branch,)
            if ref == branch
            else ("--create", branch, ref)
            if ref
            else ("--create", branch)
        )
        switched = u.Cli.run(
            [c.Infra.GIT, "switch", *arguments], m.Cli.RunRequest(cwd=root)
        ).map(lambda _: True)
        if not ref or switched.failure:
            return switched
        merged = FlextInfraUtilitiesGitSemanticPublish.git_merge_no_edit(
            m.Infra.GitCommitishRequest(repo_root=root, commitish=request.base),
        )
        if merged.success:
            return r[bool].ok(value=True)
        return cls._git_take_base_projections(request, merged.error or "", replay)

    @classmethod
    def _declared_projections(
        cls, root: Path, paths: Sequence[str]
    ) -> p.Result[frozenset[str]]:
        """Select the conflicted paths the merged sources reproduce whole.

        A full projection declares itself in its own header, and a generated
        initializer in its first line; a format without comments is listed in
        ``.gitattributes`` as ``-merge linguist-generated``.

        Returns:
            The paths declared as full projections.

        """
        result_type = r[frozenset[str]]
        attributes = u.Cli.run(
            [
                c.Infra.GIT,
                "check-attr",
                "-z",
                *c.Infra.GIT_PROJECTION_ATTRIBUTES,
                "--",
                *paths,
            ],
            m.Cli.RunRequest(cwd=root),
        ).map(lambda output: output.stdout.strip())
        if attributes.failure:
            return result_type.from_failure(attributes)
        fields = attributes.value.removesuffix("\0").split("\0")
        if len(fields) % 3:
            return result_type.fail("incomplete git check-attr record")
        declared = set(zip(fields[::3], fields[1::3], fields[2::3], strict=True))
        regenerated = {
            path
            for path in paths
            if all(
                (path, name, value) in declared
                for name, value in c.Infra.GIT_PROJECTION_ATTRIBUTES.items()
            )
        }
        for path in sorted(set(paths) - regenerated):
            declares = FlextInfraUtilitiesGitSemanticPaths.git_base_declares_projection(
                root, path
            )
            if declares.failure:
                return result_type.from_failure(declares)
            if declares.value:
                regenerated.add(path)
        return result_type.ok(frozenset(regenerated))

    @classmethod
    def _git_take_base_projections(
        cls,
        request: p.Infra.GitLaneRequest,
        merge_error: str,
        replay: t.Infra.Replay | None,
    ) -> p.Result[bool]:
        """Conclude a merge only after every conflicted path is reproducible.

        The lane's earlier rendering of a full projection conflicts with the
        base's, so the merge takes the base's and the producing step
        regenerates it from the merged sources. A producer's explicit replay
        policy requires byte verification even for a projection.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        root = request.repo_root
        listed = FlextInfraUtilitiesGitSemanticPublish.git_conflicted_paths(
            m.Infra.GitRepoRequest(repo_root=root),
        )
        if listed.failure:
            return r[bool].from_failure(listed)
        conflicted = listed.value
        if not conflicted:
            return r[bool].fail(merge_error)
        projections = cls._declared_projections(root, conflicted)
        if projections.failure:
            return r[bool].from_failure(projections)
        regenerated = set(projections.value)
        policies = replay or {}
        for path in sorted(set(conflicted).intersection(policies)):
            verified = FlextInfraUtilitiesGitSemanticPaths.git_verify_replay(
                root, path, policies[path]
            )
            if verified.failure:
                merge_error = f"{merge_error}\n{path}: {verified.error}"
            if verified.success and verified.value:
                regenerated.add(path)
            else:
                regenerated.discard(path)
        foreign = sorted(set(conflicted) - regenerated)
        if foreign:
            return r[bool].fail(
                f"{merge_error}\nconflicts outside generated projections: "
                + ", ".join(foreign),
            )
        paths = m.Infra.GitPathsRequest(repo_root=root, paths=conflicted)
        return (
            FlextInfraUtilitiesGitSemanticPublish
            .git_checkout_theirs(paths)
            .flat_map(
                lambda _taken: FlextInfraUtilitiesGitSemanticPublish.git_merge_conclude(
                    paths,
                ),
            )
            .map(lambda _concluded: True)
        )

    @classmethod
    def _git_commit_produced(cls, request: p.Infra.GitLaneRequest) -> p.Result[bool]:
        """Commit exactly the paths the status lists; nothing produced commits nothing.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        root = request.repo_root
        status = FlextInfraUtilitiesGitWorktreeStatus.git_status(
            m.Infra.GitStatusRequest(repo_root=root)
        )
        if status.failure:
            return r[bool].from_failure(status)
        # The status code and the path are whitespace-separated; the first
        # line arrives without its leading status padding.
        produced = tuple(
            line.split(maxsplit=1)[1]
            for line in status.value.porcelain.splitlines()
            if line.strip()
        )
        message = "\n\n".join(filter(None, (request.subject, request.trailer)))
        if not produced:
            return (
                cls._git_record_trailer(request, message)
                if request.trailer
                else r[bool].ok(value=True)
            )
        staged = FlextInfraUtilitiesGitSemanticPaths.git_add_paths(
            m.Infra.GitPathsRequest(repo_root=root, paths=produced),
        )
        if staged.failure:
            return r[bool].from_failure(staged)
        return FlextInfraUtilitiesGitSemanticPaths.git_commit(
            m.Infra.GitCommitRequest(repo_root=root, message=message),
        ).map(lambda _report: True)

    @classmethod
    def _git_open_pull_request(cls, request: p.Infra.GitLaneRequest) -> p.Result[bool]:
        """Push the lane, then refresh its open pull request or open a new one.

        The pull request is resolved by head, base and ``open`` state: once the
        previous one merged, the lane opens a new one. Several open pull
        requests on one lane, or a body beyond GitHub's ceiling, fail loud.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        root, branch = request.repo_root, request.branch
        body = u.Cli.files_read_text(request.body_file)
        if body.failure:
            return r[bool].from_failure(body)
        if len(body.value) > c.Infra.GH_PULL_REQUEST_BODY_MAX_CHARS:
            return r[bool].fail(
                f"pull request body {request.body_file} has {len(body.value)} "
                f"characters; GitHub accepts {c.Infra.GH_PULL_REQUEST_BODY_MAX_CHARS}",
            )
        # Resolved again next to the write: the one seen before the producing
        # step can have merged meanwhile, and history is never edited.
        numbers = cls._open_pull_request_numbers(request)
        if numbers.failure:
            return r[bool].from_failure(numbers)
        pushed = FlextInfraUtilitiesGitSemanticPublish.git_push_upstream(
            m.Infra.GitPushRequest(repo_root=root, branch=branch),
        )
        if pushed.failure:
            return r[bool].from_failure(pushed)
        pulls = f"{c.Infra.GH_REPOSITORY_ENDPOINT}/pulls"
        content = (
            "-f",
            f"title={request.subject}",
            "-F",
            f"body=@{request.body_file}",
        )
        if numbers.value:
            return FlextInfraUtilitiesGithubRest.github_rest_write(
                root, "PATCH", f"{pulls}/{numbers.value[0]}", *content
            )
        return FlextInfraUtilitiesGithubRest.github_rest_write(
            root,
            "POST",
            pulls,
            "-f",
            f"base={request.base}",
            "-f",
            f"head={branch}",
            *content,
        )

    @staticmethod
    def _open_pull_request_numbers(
        request: p.Infra.GitLaneRequest,
    ) -> p.Result[tuple[str, ...]]:
        """Read the lane's open pull request, which proves GitHub answers.

        Only an open pull request is the lane's: a merged or closed one on
        the same head (the previous release) is history and never edited.

        Returns:
            At most one pull request number, or the first failure.

        """
        listed = FlextInfraUtilitiesGithubRest.github_open_pull_requests(
            request.repo_root, request.branch, ".[].number", base=request.base
        )
        if listed.failure:
            return r[tuple[str, ...]].from_failure(listed)
        if len(listed.value) > 1:
            return r[tuple[str, ...]].fail(
                f"lane {request.branch} has several open pull requests: "
                f"{', '.join(listed.value)}",
            )
        return listed


__all__: list[str] = ["FlextInfraUtilitiesGitSemanticLane"]
