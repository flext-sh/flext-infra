"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import c
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitStateFiles

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesGitSemanticIndex(FlextInfraUtilitiesGitStateFiles):
    """Own semantic index operations."""

    @classmethod
    def git_committed_directory_blobs(
        cls,
        repo_root: Path,
        relative_dir: str,
        *,
        revision: str = c.Infra.GIT_HEAD,
    ) -> flext_infra.p.Result[Mapping[str, bytes]]:
        """Read every blob directly under ``relative_dir`` at a native revision.

        Git objects are immutable, so the content is returned by name without
        a physical source state. A directory absent from the revision is the typed
        empty mapping; an unreadable repository or object fails loud.
        The default is HEAD; an explicit revision never selects another object
        after a resolution failure.

        Returns:
            The resulting ``p.Result[Mapping[str, bytes]]``.

        """
        opened = cls._open_repo(repo_root)
        if opened.failure:
            return flext_infra.r[Mapping[str, bytes]].from_failure(opened)
        with opened.value as repo:
            try:
                tree = repo.commit(revision).tree / relative_dir
            except KeyError:
                # GitPython's only signal for a path absent from the tree.
                return flext_infra.r[Mapping[str, bytes]].ok({})
            try:
                return flext_infra.r[Mapping[str, bytes]].ok({
                    blob.name: cls._state_blob_payload(repo_root, blob.hexsha)
                    for blob in tree.blobs
                })
            except (OSError, ValueError) as exc:
                return flext_infra.r[Mapping[str, bytes]].fail_op(
                    f"read committed blobs {relative_dir} at {repo_root}",
                    exc,
                )

    @classmethod
    def git_head_numstat(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitNumstatReport]:
        """Capture HEAD subject and ``HEAD~1..HEAD`` numstat.

        Returns:
            The resulting ``p.Result[p.Infra.GitNumstatReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            subject = repo.git.log("-1", "--format=%s")
            numstat = repo.git.diff("--numstat", "HEAD~1", c.Infra.GIT_HEAD)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitNumstatReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitNumstatReport].fail(
                f"git numstat read failed: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitNumstatReport].ok(
            flext_infra.m.Infra.GitNumstatReport(
                subject=subject.strip(), numstat=numstat
            ),
        )

    @classmethod
    def git_fingerprint_inputs(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitFingerprintInputsReport]:
        """Capture byte-exact fingerprint inputs for one worktree.

        Returns:
            The resulting ``p.Result[p.Infra.GitFingerprintInputsReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            paths_z, index_z, head = cls._git_capture_fingerprint(repo)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitFingerprintInputsReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitFingerprintInputsReport].fail(
                f"failed to capture fingerprint inputs: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitFingerprintInputsReport].ok(
            flext_infra.m.Infra.GitFingerprintInputsReport(
                paths_z=paths_z,
                index_z=index_z,
                head=head,
            ),
        )

    @staticmethod
    def _git_capture_fingerprint(
        repo: _git.FlextInfraGitNative.git.Repo,
    ) -> tuple[bytes, bytes, bytes]:
        """Capture (paths_z, index_z, head) bytes for fingerprinting.

        Returns:
            The resulting ``tuple[bytes, bytes, bytes]``.

        """
        paths_z = repo.git.ls_files(
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
        ).encode(c.DEFAULT_ENCODING)
        index_z = repo.git.ls_files("--stage", "-z").encode(c.DEFAULT_ENCODING)
        # An unborn HEAD has no commit; its fingerprint input is the typed
        # unborn marker instead of an oid.
        head = (
            repo.head.commit.hexsha
            if repo.head.is_valid()
            else c.Infra.GIT_UNBORN_HEAD_MARKER
        ).encode(c.DEFAULT_ENCODING)
        return paths_z, index_z, head

    @classmethod
    def git_update_index_gitlink(
        cls,
        request: flext_infra.p.Infra.GitUpdateIndexGitlinkRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Stage one gitlink (mode 160000) into the index.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.git.update_index(
                "--add",
                "--cacheinfo",
                c.Infra.GIT_GITLINK_MODE_TEXT,
                request.oid,
                request.relative_path,
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to update-index gitlink: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_staged_gitlink_oid(
        cls,
        request: flext_infra.p.Infra.GitRefRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitOidReport]:
        """Return the gitlink OID the index records for one submodule path.

        The ``ls-files --stage`` entry is validated structurally: gitlink
        mode, normal stage, and an exact path match.

        Returns:
            The gitlink OID the index records for one submodule path.

        """
        try:
            repo = cls._repo(request.repo_root)
            staged = repo.git.ls_files("--stage", "--", request.reference)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                f"failed to read the staged gitlink for {request.reference}: {exc}",
                exception=exc,
            )
        if not staged.strip():
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                f"governed gitlink is absent from the index: {request.reference}",
            )
        match staged.split(maxsplit=c.Infra.GIT_LS_FILES_STAGE_FIELDS - 1):
            case [mode, oid, stage, indexed_path] if (
                mode == c.Infra.GIT_GITLINK_MODE_TEXT
                and stage == str(c.Infra.GIT_STAGE_NORMAL)
                and indexed_path == request.reference
            ):
                return flext_infra.r[flext_infra.p.Infra.GitOidReport].ok(
                    flext_infra.m.Infra.GitOidReport(oid=oid)
                )
            case _:
                return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                    f"Git gitlink entry is malformed: {request.reference}",
                )

    @classmethod
    def git_index_gitlink_paths(
        cls, repository_root: Path
    ) -> flext_infra.p.Result[Sequence[str]]:
        """Return every path the index records as a gitlink (mode ``160000``).

        Git records a directory that contains its own ``.git`` as a gitlink the
        moment it is staged, with no warning and no ``.gitmodules`` entry. The
        index is therefore the only place that knows the complete set; reading
        it is how a caller compares what is recorded against what the
        repository declares.

        Returns:
            Every path the index records as a gitlink (mode ``160000``).

        """
        try:
            repo = cls._repo(repository_root)
            staged = repo.git.ls_files("--stage")
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            _git.FlextInfraGitNative.git.InvalidGitRepositoryError,
            _git.FlextInfraGitNative.git.NoSuchPathError,
        ) as exc:
            return flext_infra.r[Sequence[str]].fail(
                f"failed to read the Git index: {exc}",
                exception=exc,
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[Sequence[str]].fail(
                f"failed to read the Git index: {exc}",
                exception=exc,
            )
        fields_per_record = c.Infra.GIT_LS_FILES_STAGE_FIELDS
        records = tuple(
            line.split(maxsplit=fields_per_record - 1) for line in staged.splitlines()
        )
        paths = tuple(
            fields[-1]
            for fields in records
            if len(fields) == fields_per_record
            and fields[0] == c.Infra.GIT_GITLINK_MODE_TEXT
        )
        return flext_infra.r[Sequence[str]].ok(paths)


__all__: list[str] = ["FlextInfraUtilitiesGitSemanticIndex"]
