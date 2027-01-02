"""Credential-safe remote retention receipts for worktree checkpoints.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from pathlib import Path, PureWindowsPath

from flext_cli import u
from git import GitCommandError

from flext_infra import c, m, p, r
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitRemote,
    FlextInfraUtilitiesGitStateCheckpoint,
    FlextInfraUtilitiesGitWorktreeDiscovery,
    FlextInfraUtilitiesGitWorktreeIO,
)


class FlextInfraUtilitiesGitStatePublication(
    FlextInfraUtilitiesGitStateCheckpoint,
):
    """Bind retained history to one configured credential-free Git endpoint."""

    @classmethod
    def _state_remote_url(cls, root: Path, remote: str) -> str:

        repo = cls._repo(root)
        fetch = repo.git.remote("get-url", "--all", remote).splitlines()
        push = repo.git.remote("get-url", "--push", "--all", remote).splitlines()
        match fetch, push:
            case [str() as url], [str() as push_url] if url == push_url:
                if FlextInfraUtilitiesGitRemote.redact_origin_remote(url) != url:
                    msg = "checkpoint remote must not embed credentials"
                    raise ValueError(msg)
                return url
            case _:
                msg = (
                    "checkpoint publication requires one identical "
                    "fetch and push endpoint"
                )
                raise ValueError(msg)

    @classmethod
    def _state_advertised(cls, root: Path, remote: str, reference: str) -> str:
        return cls._repo(root).git.execute(
            [c.Infra.GIT, "ls-remote", "--refs", remote, reference],
            with_extended_output=False,
            as_process=False,
            stdout_as_string=True,
        )

    @classmethod
    def _state_verify_remote(
        cls,
        root: Path,
        publication: p.Infra.GitWorktreeCheckpointPublication,
    ) -> None:
        configured = cls._state_remote_url(root, publication.remote_name)
        identity = FlextInfraUtilitiesGitWorktreeDiscovery.git_remote_identity
        if identity(configured) != identity(publication.remote_url):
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
    ) -> p.Infra.GitWorktreeCheckpointPublication:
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
        publication = m.Infra.GitWorktreeCheckpointPublication(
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
    ) -> p.Result[p.Infra.GitWorktreeCheckpointPublication]:
        """Read the exact checkpoint advertisement from its credential-free endpoint.

        The receipt records the configured endpoint and advertised identity.
        Recovery validates the captured content before publishing a local ref.
        Reading preserves local references, index entries and working bytes.

        Returns:
            The advertised publication receipt or the original refusal.

        """
        try:
            publication = cls._state_read_publication(repo_root, reference, remote)
        except (GitCommandError, OSError, ValueError) as exc:
            return r[p.Infra.GitWorktreeCheckpointPublication].fail(
                str(exc), exception=exc
            )
        return r[p.Infra.GitWorktreeCheckpointPublication].ok(publication)

    @classmethod
    def _state_verify_publication(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
    ) -> None:
        cls._state_validate_checkpoint(checkpoint)
        if (publication.checkpoint_ref, publication.checkpoint_oid) != (
            checkpoint.checkpoint_ref,
            checkpoint.worktree_commit,
        ):
            msg = "publication receipt belongs to a different checkpoint"
            raise ValueError(msg)
        cls._state_verify_remote(checkpoint.snapshot.repo_root, publication)

    @staticmethod
    def _state_private_message(message: str) -> bool:
        parsed = u.Cli.json_loads(message)
        if parsed.failure or not isinstance(parsed.value, dict):
            return False
        fields = parsed.value
        for name in ("repo_root", "common_dir"):
            path = fields.get(name)
            if not isinstance(path, str) or not (
                path.startswith("/") or PureWindowsPath(path).is_absolute()
            ):
                return False
        return all(
            isinstance(fields.get(key), list)
            for key in ("head_entries", "index_entries", "files")
        )

    @staticmethod
    def git_alternate_object_directory(directory: Path) -> str:
        """Encode one Git alternate without splitting a path at list separators.

        Returns:
            A C-quoted entry for GIT_ALTERNATE_OBJECT_DIRECTORIES.

        """
        escaped = str(directory).replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'

    @classmethod
    def git_verify_checkpoint_history(
        cls,
        repo_root: Path,
        revision: str,
        *,
        borrowed: Path | None = None,
    ) -> p.Result[bool]:
        """Check all visible ancestors of an exact commit for private snapshots.

        Returns:
            Success only for a readable commit with no legacy checkpoint.

        """
        return cls._state_verify_history(repo_root, revision, borrowed=borrowed)

    @classmethod
    def _state_verify_history(
        cls,
        repo_root: Path,
        revision: str,
        *,
        borrowed: Path | None = None,
        integrated: tuple[str, ...] = (),
    ) -> p.Result[bool]:
        """Check the ancestors of a commit that no ``integrated`` commit reaches.

        Returns:
            Success only for a readable commit with no legacy checkpoint left.

        """
        if not c.Infra.GIT_COMMIT_OID_RE.fullmatch(revision):
            return r[bool].fail("checkpoint history requires a full commit OID")
        try:
            repo = cls._repo(repo_root)
            with repo.git.custom_environment(
                GIT_NO_REPLACE_OBJECTS="1",
                GIT_GRAFT_FILE=os.devnull,
                GIT_ALTERNATE_OBJECT_DIRECTORIES=(
                    cls.git_alternate_object_directory(borrowed) if borrowed else None
                ),
            ):
                resolved = repo.git.rev_parse(
                    "--verify", "--end-of-options", f"{revision}^{{commit}}"
                )
                if resolved != revision:
                    return r[bool].fail("checkpoint history requires a full commit OID")
                messages = repo.git.log(
                    "--no-patch",
                    "--no-notes",
                    "--no-show-signature",
                    "--format=%B%x00",
                    "--extended-regexp",
                    f"--grep={c.Infra.GIT_CHECKPOINT_CANDIDATE}",
                    "--end-of-options",
                    revision,
                    *(f"^{oid}" for oid in integrated),
                    "--",
                )
        except (GitCommandError, OSError, ValueError) as exc:
            return r[bool].fail("cannot verify checkpoint history", exception=exc)
        if any(cls._state_private_message(item) for item in messages.split("\0")):
            return r[bool].fail("legacy checkpoint contains local metadata")
        return r[bool].ok(value=True)

    @classmethod
    def _state_reissue(
        cls, checkpoint: p.Infra.GitWorktreeStateCheckpoint
    ) -> p.Infra.GitWorktreeStateCheckpoint:
        cls._state_validate_checkpoint(checkpoint)
        snapshot = checkpoint.snapshot
        repo = cls._repo(snapshot.repo_root)
        commit = repo.commit(checkpoint.worktree_commit)
        message = cls._state_checkpoint_message(snapshot)
        if commit.message == message:
            return checkpoint
        reference = f"{checkpoint.checkpoint_ref}{c.Infra.GIT_CHECKPOINT_PUBLIC_SUFFIX}"
        cls._state_checkpoint_reference(snapshot.repo_root, reference)
        listed = repo.git.for_each_ref("--format=%(refname)", reference).splitlines()
        if reference not in listed:
            parents = tuple(
                part for parent in commit.parents for part in ("-p", parent.hexsha)
            )
            with FlextInfraUtilitiesGitWorktreeIO.git_stdin(
                message.encode(c.DEFAULT_ENCODING)
            ) as stream:
                oid = repo.git.commit_tree(
                    commit.tree.hexsha, *parents, "-F", "-", istream=stream
                )
            repo.git.update_ref("--no-deref", reference, oid, "")
        reissued = cls._state_checkpoint_at(snapshot, reference, reference)
        cls._state_validate_checkpoint(reissued)
        return reissued

    @classmethod
    def git_reissue_worktree_checkpoint(
        cls, checkpoint: p.Infra.GitWorktreeStateCheckpoint
    ) -> p.Result[p.Infra.GitWorktreeStateCheckpoint]:
        """Retain a legacy capture's exact layers under the public message.

        The new commit has the same tree and parents; only the message that
        held local paths changes. The legacy reference stays for local recovery,
        and the source checkout is never read or written. Repeating a request
        returns the same checkpoint.

        Returns:
            The public checkpoint, or the given one when it already is public.

        """
        try:
            with cls.state_leases((checkpoint.snapshot.repo_root,)):
                reissued = cls._state_reissue(checkpoint)
        except (GitCommandError, OSError, ValueError) as exc:
            return r[p.Infra.GitWorktreeStateCheckpoint].fail(str(exc), exception=exc)
        return r[p.Infra.GitWorktreeStateCheckpoint].ok(reissued)

    @classmethod
    def _state_integrated_tip(cls, root: Path, remote: str) -> tuple[str, ...]:
        """Read and fetch the commit the remote's default branch holds now.

        The endpoint check comes first: what is read is where the push goes, and
        no credential reaches a Git error. Fetching the object moves no ref.

        Returns:
            The tip's object ID, or nothing when the remote has no default branch.

        """
        cls._state_remote_url(root, remote)
        repo = cls._repo(root)
        advertised = repo.git.execute(
            [c.Infra.GIT, "ls-remote", "--symref", remote, c.Infra.GIT_HEAD],
            with_extended_output=False,
            as_process=False,
            stdout_as_string=True,
        )
        heads = tuple(
            value
            for value, _, name in (
                line.partition("\t") for line in advertised.splitlines()
            )
            if name == c.Infra.GIT_HEAD
        )
        # A detached HEAD advertises no symbolic line and names no branch.
        branch = f"ref: {c.Infra.GIT_REFS_HEADS}"
        if not any(value.startswith(branch) for value in heads):
            return ()
        tips = tuple(value for value in heads if not value.startswith("ref: "))
        for oid in tips:
            repo.git.fetch(
                "--no-tags",
                "--no-prune",
                "--recurse-submodules=no",
                "--no-write-fetch-head",
                "--refmap=",
                remote,
                oid,
            )
        return tips

    @classmethod
    def _state_require_public_history(
        cls, checkpoint: p.Infra.GitWorktreeStateCheckpoint, remote: str
    ) -> None:
        root = checkpoint.snapshot.repo_root
        repo = cls._repo(root)
        if repo.git.rev_parse("--is-shallow-repository") != "false":
            msg = "checkpoint export requires complete history"
            raise ValueError(msg)
        expected = cls._state_checkpoint_message(checkpoint.snapshot)
        if repo.commit(checkpoint.worktree_commit).message != expected:
            msg = "legacy checkpoint contains local metadata and cannot be exported"
            raise ValueError(msg)
        verified = cls.git_verify_checkpoint_history(root, checkpoint.worktree_commit)
        if verified.failure:
            # Ancestry the destination already integrated exposes nothing new.
            verified = cls._state_verify_history(
                root,
                checkpoint.worktree_commit,
                integrated=cls._state_integrated_tip(root, remote),
            )
        if verified.failure:
            raise ValueError(verified.error)

    @classmethod
    def _state_publish(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        remote: str,
    ) -> p.Infra.GitWorktreeCheckpointPublication:
        cls._state_validate_checkpoint(checkpoint)
        cls._state_require_public_history(checkpoint, remote)
        root = checkpoint.snapshot.repo_root
        publication = m.Infra.GitWorktreeCheckpointPublication(
            remote_name=remote,
            remote_url=cls._state_remote_url(root, remote),
            checkpoint_ref=checkpoint.checkpoint_ref,
            checkpoint_oid=checkpoint.worktree_commit,
        )
        advertised = cls._state_advertised(
            root,
            remote,
            checkpoint.checkpoint_ref,
        ).splitlines()
        if advertised and advertised != [
            f"{checkpoint.worktree_commit}\t{checkpoint.checkpoint_ref}",
        ]:
            msg = "remote checkpoint reference belongs to a different capture"
            raise ValueError(msg)
        if not advertised:
            cls._repo(root).git.push(
                "--atomic",
                "--no-follow-tags",
                remote,
                f"{checkpoint.worktree_commit}:{checkpoint.checkpoint_ref}",
            )
        cls._state_verify_publication(checkpoint, publication)
        return publication

    @classmethod
    def _state_fetch_checkpoint(
        cls,
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        publication: p.Infra.GitWorktreeCheckpointPublication,
    ) -> p.Infra.GitWorktreeStateCheckpoint:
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
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        publication: p.Infra.GitWorktreeCheckpointPublication,
    ) -> p.Result[p.Infra.GitWorktreeStateCheckpoint]:
        """Recover a retained checkpoint ref after proving its exact captured content.

        Fetching objects leaves source files and index intact. The reference is
        created by compare-and-swap only after native checkpoint validation.
        An existing reference must already identify the retained object.

        Returns:
            The authenticated checkpoint or the original refusal.

        """
        result = r[p.Infra.GitWorktreeStateCheckpoint]
        try:
            with cls.state_leases((snapshot.repo_root,)):
                checkpoint = cls._state_fetch_checkpoint(snapshot, publication)
        except (GitCommandError, OSError, ValueError) as exc:
            return result.fail(str(exc), exception=exc)
        return result.ok(checkpoint)

    @classmethod
    def git_publish_worktree_checkpoint(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        remote: str,
    ) -> p.Result[p.Infra.GitWorktreeCheckpointPublication]:
        """Publish once by ordinary atomic push and return its exact remote proof.

        Returns:
            The resulting ``p.Result[p.Infra.GitWorktreeCheckpointPublication]``.

        """
        try:
            publication = cls._state_publish(checkpoint, remote)
        except (GitCommandError, OSError, ValueError) as exc:
            return r[p.Infra.GitWorktreeCheckpointPublication].fail(
                str(exc),
                exception=exc,
            )
        return r[p.Infra.GitWorktreeCheckpointPublication].ok(publication)

    @classmethod
    def git_verify_worktree_checkpoint_publication(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
    ) -> p.Result[bool]:
        """Revalidate endpoint identity and retained remote reference without writes.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        try:
            cls._state_verify_publication(checkpoint, publication)
        except (GitCommandError, OSError, ValueError) as exc:
            return r[bool].fail(str(exc), exception=exc)
        return r[bool].ok(value=True)

    @classmethod
    def _state_checkpoint_branch_ref(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> str:
        cls._state_verify_publication(checkpoint, publication)
        reference = f"{c.Infra.GIT_REFS_HEADS}{branch}"
        cls._repo(checkpoint.snapshot.repo_root).git.check_ref_format(reference)
        return reference

    @classmethod
    def git_create_checkpoint_branch(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> p.Result[bool]:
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
        except (GitCommandError, OSError, ValueError) as exc:
            return r[bool].fail(str(exc), exception=exc)
        return r[bool].ok(value=True)

    @classmethod
    def _state_push_checkpoint_branch(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> None:
        root = checkpoint.snapshot.repo_root
        reference = cls._state_checkpoint_branch_ref(checkpoint, publication, branch)
        cls._state_require_public_history(checkpoint, publication.remote_name)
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
                "--no-follow-tags",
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
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> p.Result[bool]:
        """Publish only an alias of the independently retained checkpoint.

        Returns:
            A live remote identity proof, without changing source bytes or index.

        """
        root = checkpoint.snapshot.repo_root
        try:
            with cls.state_leases((root,)):
                cls._state_push_checkpoint_branch(checkpoint, publication, branch)
        except (GitCommandError, OSError, ValueError) as exc:
            return r[bool].fail(str(exc), exception=exc)
        return r[bool].ok(value=True)

    @classmethod
    def _state_delete_checkpoint_branch(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
        expected_oid: str,
    ) -> None:
        root = checkpoint.snapshot.repo_root
        reference = cls._state_checkpoint_branch_ref(checkpoint, publication, branch)
        if expected_oid != checkpoint.worktree_commit:
            msg = "recovery deletion lease is not the retained checkpoint"
            raise ValueError(msg)
        cls._repo(root).git.push(
            "--no-follow-tags",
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
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
        expected_oid: str,
    ) -> p.Result[bool]:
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
        except (GitCommandError, OSError, ValueError) as exc:
            return r[bool].fail(str(exc), exception=exc)
        return r[bool].ok(value=True)


__all__: list[str] = ["FlextInfraUtilitiesGitStatePublication"]
