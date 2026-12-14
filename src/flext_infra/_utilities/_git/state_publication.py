"""Credential-safe remote retention receipts for worktree checkpoints.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitStateCheckpoint

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesGitStatePublication(
    FlextInfraUtilitiesGitStateCheckpoint,
):
    """Bind retained history to one configured credential-free Git endpoint."""

    @classmethod
    def git_checkpoint_endpoint(
        cls, root: Path, remote: str, *, timeout: int
    ) -> flext_infra.p.Result[str]:
        """Resolve one credential-free fetch and push endpoint.

        Returns:
            The shared literal URL or a refusal before any publication.

        """
        try:
            endpoint = cls._state_remote_url(root, remote, timeout=timeout)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[str].fail(str(exc), exception=exc)
        return flext_infra.r[str].ok(endpoint)

    @staticmethod
    def _state_remote_url(
        root: Path, remote: str, *, timeout: int | None = None
    ) -> str:
        git = _git.FlextInfraGitNative.git.Git(root)
        fetch = git.remote(
            "get-url", "--all", remote, kill_after_timeout=timeout
        ).splitlines()
        push = git.remote(
            "get-url", "--push", "--all", remote, kill_after_timeout=timeout
        ).splitlines()
        match fetch, push:
            case [str() as url], [str() as push_url] if url == push_url:
                if _git.FlextInfraUtilitiesGitRemote.redact_origin_remote(url) != url:
                    msg = "checkpoint remote must not embed credentials"
                    raise ValueError(msg)
                return url
            case _:
                msg = (
                    "checkpoint publication requires one identical "
                    "fetch and push endpoint"
                )
                raise ValueError(msg)

    @staticmethod
    def _state_advertised(
        root: Path, remote: str, reference: str, *, timeout: int | None = None
    ) -> str:
        output = _git.FlextInfraGitNative.git.Git(root).ls_remote(
            "--refs", "--", remote, reference, kill_after_timeout=timeout
        )

        if not isinstance(output, str):
            msg = "git ls-remote did not return text"
            raise TypeError(msg)
        return output

    @classmethod
    def _state_verify_remote(
        cls,
        root: Path,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
    ) -> None:
        if (
            cls._state_remote_url(root, publication.remote_name)
            != publication.remote_url
        ):
            msg = "checkpoint remote endpoint changed since publication"
            raise ValueError(msg)
        if cls._state_advertised(
            root, publication.remote_name, publication.checkpoint_ref
        ).splitlines() != [
            f"{publication.checkpoint_oid}\t{publication.checkpoint_ref}"
        ]:
            msg = "remote no longer advertises the retained checkpoint"
            raise ValueError(msg)

    @classmethod
    def _state_read_publication(
        cls,
        root: Path,
        reference: str,
        remote: str,
    ) -> flext_infra.p.Infra.GitWorktreeCheckpointPublication:
        cls._state_checkpoint_reference(root, reference)
        endpoint = cls._state_remote_url(root, remote)
        advertised = cls._state_advertised(root, remote, reference).splitlines()
        if len(advertised) != 1:
            msg = f"remote must advertise exactly one checkpoint: {reference}"
            raise ValueError(msg)
        oid, separator, found = advertised[0].partition("\t")
        if not oid or not separator or found != reference:
            msg = f"invalid checkpoint advertisement: {reference}"
            raise ValueError(msg)
        publication = flext_infra.m.Infra.GitWorktreeCheckpointPublication(
            remote_name=remote,
            remote_url=endpoint,
            checkpoint_ref=reference,
            checkpoint_oid=oid,
        )
        cls._state_verify_remote(root, publication)
        return publication

    @classmethod
    def git_read_worktree_checkpoint_publication(
        cls,
        repo_root: Path,
        reference: str,
        remote: str,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitWorktreeCheckpointPublication]:
        """Read the exact checkpoint advertisement from its credential-free endpoint.

        The receipt records the configured endpoint and advertised identity.
        Recovery validates the captured content before publishing a local ref.
        Reading preserves local references, index entries and working bytes.

        Returns:
            The advertised publication receipt or the original refusal.

        """
        try:
            publication = cls._state_read_publication(repo_root, reference, remote)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[
                flext_infra.p.Infra.GitWorktreeCheckpointPublication
            ].fail(str(exc), exception=exc)
        return flext_infra.r[flext_infra.p.Infra.GitWorktreeCheckpointPublication].ok(
            publication
        )

    @classmethod
    def _state_verify_publication(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
    ) -> None:
        cls._state_validate_checkpoint(checkpoint)
        if (publication.checkpoint_ref, publication.checkpoint_oid) != (
            checkpoint.checkpoint_ref,
            checkpoint.worktree_commit,
        ):
            msg = "publication receipt belongs to a different checkpoint"
            raise ValueError(msg)
        cls._state_verify_remote(checkpoint.snapshot.repo_root, publication)

    @classmethod
    def _state_publish(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        remote: str,
        *,
        endpoint: str | None = None,
        timeout: int | None = None,
    ) -> flext_infra.p.Infra.GitWorktreeCheckpointPublication:
        cls._state_validate_checkpoint(checkpoint)
        root = checkpoint.snapshot.repo_root
        url = cls._state_remote_url(root, remote, timeout=timeout)
        if endpoint is not None and endpoint != url:
            msg = "checkpoint remote endpoint changed before publication"
            raise ValueError(msg)
        destination = remote if endpoint is None else endpoint
        publication = flext_infra.m.Infra.GitWorktreeCheckpointPublication(
            remote_name=remote,
            remote_url=url,
            checkpoint_ref=checkpoint.checkpoint_ref,
            checkpoint_oid=checkpoint.worktree_commit,
        )
        advertised = cls._state_advertised(
            root,
            destination,
            checkpoint.checkpoint_ref,
            timeout=timeout,
        ).splitlines()
        if advertised and advertised != [
            f"{checkpoint.worktree_commit}\t{checkpoint.checkpoint_ref}",
        ]:
            msg = "remote checkpoint reference belongs to a different capture"
            raise ValueError(msg)
        if not advertised:
            _git.FlextInfraGitNative.git.Git(root).push(
                "--atomic",
                "--",
                destination,
                f"{checkpoint.worktree_commit}:{checkpoint.checkpoint_ref}",
                kill_after_timeout=timeout,
            )
        cls._state_verify_publication(checkpoint, publication)
        return publication

    @classmethod
    def _state_fetch_checkpoint(
        cls,
        snapshot: flext_infra.p.Infra.GitWorktreeStateSnapshot,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
    ) -> flext_infra.p.Infra.GitWorktreeStateCheckpoint:
        root = snapshot.repo_root
        reference = publication.checkpoint_ref
        oid = publication.checkpoint_oid
        cls._state_require_original(snapshot)
        cls._state_checkpoint_reference(root, reference)
        cls._state_verify_remote(root, publication)
        repo = cls._repo(root)
        local = {
            name: value
            for name, _, value in (
                line.partition("\t")
                for line in repo.git.for_each_ref(
                    "--format=%(refname)%09%(objectname)", reference
                ).splitlines()
            )
        }
        if reference in local and local[reference] != oid:
            msg = "local checkpoint reference belongs to a different capture"
            raise ValueError(msg)
        repo.git.fetch(
            "--no-tags",
            "--no-prune",
            "--recurse-submodules=no",
            "--no-write-fetch-head",
            "--refmap=",
            publication.remote_name,
            reference,
        )
        checkpoint = cls._state_checkpoint_at(snapshot, reference, oid)
        cls._state_validate_checkpoint_content(checkpoint)
        cls._state_require_original(snapshot)
        if reference not in local:
            repo.git.update_ref("--no-deref", reference, oid, "")
        cls._state_verify_publication(checkpoint, publication)
        return checkpoint

    @classmethod
    def git_fetch_worktree_checkpoint(
        cls,
        snapshot: flext_infra.p.Infra.GitWorktreeStateSnapshot,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitWorktreeStateCheckpoint]:
        """Recover a retained checkpoint ref after proving its exact captured content.

        Fetching objects leaves source files and index intact. The reference is
        created by compare-and-swap only after native checkpoint validation.
        An existing reference must already identify the retained object.

        Returns:
            The authenticated checkpoint or the original refusal.

        """
        result = flext_infra.r[flext_infra.p.Infra.GitWorktreeStateCheckpoint]
        try:
            with cls.state_leases((snapshot.repo_root,)):
                checkpoint = cls._state_fetch_checkpoint(snapshot, publication)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return result.fail(str(exc), exception=exc)
        return result.ok(checkpoint)

    @classmethod
    def git_publish_worktree_checkpoint(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        remote: str,
        *,
        endpoint: str | None = None,
        timeout: int | None = None,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitWorktreeCheckpointPublication]:
        """Publish once by ordinary atomic push and return its exact remote proof.

        Returns:
            The resulting ``p.Result[p.Infra.GitWorktreeCheckpointPublication]``.

        """
        try:
            publication = cls._state_publish(
                checkpoint, remote, endpoint=endpoint, timeout=timeout
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[
                flext_infra.p.Infra.GitWorktreeCheckpointPublication
            ].fail(
                str(exc),
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitWorktreeCheckpointPublication].ok(
            publication
        )

    @classmethod
    def git_verify_worktree_checkpoint_publication(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
    ) -> flext_infra.p.Result[bool]:
        """Revalidate endpoint identity and retained remote reference without writes.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        try:
            cls._state_verify_publication(checkpoint, publication)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail(str(exc), exception=exc)
        return flext_infra.r[bool].ok(value=True)

    @classmethod
    def _state_checkpoint_branch_ref(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> str:
        cls._state_verify_publication(checkpoint, publication)
        reference = f"{flext_infra.c.Infra.GIT_REFS_HEADS}{branch}"
        cls._repo(checkpoint.snapshot.repo_root).git.check_ref_format(reference)
        return reference

    @classmethod
    def git_create_checkpoint_branch(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> flext_infra.p.Result[bool]:
        """Create an immutable recovery alias, never switch or carry unknown WIP.

        The live published checkpoint authenticates the captured index and raw
        working scope. The branch points to that retained commit, not HEAD or a
        caller-selected start. This is preservation only.

        Returns:
            Successful CAS creation or an unchanged-source refusal.

        """
        root = checkpoint.snapshot.repo_root
        try:
            with cls.state_leases((root,)):
                reference = cls._state_checkpoint_branch_ref(
                    checkpoint,
                    publication,
                    branch,
                )
                cls._state_require_original(checkpoint.snapshot)
                cls._repo(root).git.update_ref(
                    "--no-deref",
                    reference,
                    checkpoint.worktree_commit,
                    "",
                )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail(str(exc), exception=exc)
        return flext_infra.r[bool].ok(value=True)

    @classmethod
    def _state_push_checkpoint_branch(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> None:
        root = checkpoint.snapshot.repo_root
        reference = cls._state_checkpoint_branch_ref(checkpoint, publication, branch)
        repo = cls._repo(root)
        if repo.commit(reference).hexsha != checkpoint.worktree_commit:
            msg = "recovery branch no longer names the retained checkpoint"
            raise ValueError(msg)
        prior = cls._state_advertised(
            root, publication.remote_name, reference
        ).splitlines()
        if prior and prior != [f"{checkpoint.worktree_commit}\t{reference}"]:
            msg = "remote recovery reference belongs to different history"
            raise ValueError(msg)
        if not prior:
            # The empty lease permits creation only, never rewriting a live ref.
            repo.git.push(
                "--atomic",
                f"--force-with-lease={reference}:",
                publication.remote_name,
                f"{checkpoint.worktree_commit}:{reference}",
            )
        advertised = cls._state_advertised(
            root,
            publication.remote_name,
            reference,
        ).splitlines()
        if advertised != [f"{checkpoint.worktree_commit}\t{reference}"]:
            msg = "remote does not advertise the published recovery branch"
            raise ValueError(msg)

    @classmethod
    def git_publish_checkpoint_branch(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> flext_infra.p.Result[bool]:
        """Publish only an alias of the independently retained checkpoint.

        Returns:
            A live remote identity proof, without changing source bytes or index.

        """
        root = checkpoint.snapshot.repo_root
        try:
            with cls.state_leases((root,)):
                cls._state_push_checkpoint_branch(checkpoint, publication, branch)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail(str(exc), exception=exc)
        return flext_infra.r[bool].ok(value=True)

    @classmethod
    def _state_delete_checkpoint_branch(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
        expected_oid: str,
    ) -> None:
        root = checkpoint.snapshot.repo_root
        reference = cls._state_checkpoint_branch_ref(checkpoint, publication, branch)
        if expected_oid != checkpoint.worktree_commit:
            msg = "recovery deletion lease is not the retained checkpoint"
            raise ValueError(msg)
        cls._repo(root).git.push(
            f"--force-with-lease={reference}:{expected_oid}",
            publication.remote_name,
            f":{reference}",
        )
        cls._state_verify_publication(checkpoint, publication)
        if cls._state_advertised(root, publication.remote_name, reference):
            msg = "remote still advertises the recovery alias"
            raise ValueError(msg)

    @classmethod
    def git_delete_checkpoint_branch(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        publication: flext_infra.p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
        expected_oid: str,
    ) -> flext_infra.p.Result[bool]:
        """CAS-delete a remote alias while its independent checkpoint stays live.

        This does not retire the checkpoint or authorize managed lane retirement.

        Returns:
            Successful alias deletion or a stale-object/retention refusal.

        """
        root = checkpoint.snapshot.repo_root
        try:
            with cls.state_leases((root,)):
                cls._state_delete_checkpoint_branch(
                    checkpoint,
                    publication,
                    branch,
                    expected_oid,
                )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail(str(exc), exception=exc)
        return flext_infra.r[bool].ok(value=True)


__all__: list[str] = ["FlextInfraUtilitiesGitStatePublication"]
