"""Git constants for flext-infra project.

Centralizes git mode/stage/remote/sha constants consumed by the
``_utilities/_git/`` facet so the GitPython-backed operations never
hardcode magic numbers or strings.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from enum import StrEnum, unique
from types import MappingProxyType
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsGit:
    GITMODULES_FILENAME: ClassVar[str] = ".gitmodules"
    """Git-specific constants for the GitPython-backed facet."""

    GIT_NOT_A_REPOSITORY_EXIT_CODE: ClassVar[int] = 128
    # Repository selectors that redirect Git away from the directory under
    # inspection. A root-scoped selection removes them; ceiling, global config
    # and credential helpers remain the caller's controls.
    GIT_REPOSITORY_ENV_KEYS: ClassVar[tuple[str, ...]] = (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    )

    GIT_COMMIT_OID_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$",
    )
    "Full SHA-1 or SHA-256 commit object identity."

    GIT_COMMIT_REF_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(?:[0-9a-f]{7,40}|[0-9a-f]{64})$",
    )
    "A ref naming a commit, abbreviated or full, rather than an integration line."

    GIT_REF_MISSING_EXIT_CODE: ClassVar[int] = 2
    "The documented git show-ref --exists result for an absent reference."

    GATE_RECEIPT_SIGNATURE_NAMESPACE: ClassVar[str] = "flext-gate-receipt"
    "ssh-keygen -Y namespace binding a signature to the gate-receipt protocol."
    SSH_KEYGEN: ClassVar[str] = "ssh-keygen"
    "Native OpenSSH executable that signs and verifies gate receipts."
    GATE_ATTESTATION_REQUIRED_GATES: ClassVar[t.StrTuple] = ("check",)
    "Gates a tree must prove by default (the check verb)."
    GATE_ATTESTATION_SIGNING_FORMAT: ClassVar[str] = "ssh"
    "Only SSH signing is accepted for gate receipts."
    GIT_CONFIG_SIGNING_FORMAT: ClassVar[str] = "gpg.format"
    "Native Git setting selecting the signature format."
    GIT_CONFIG_SIGNING_KEY: ClassVar[str] = "user.signingkey"
    "Native Git setting naming the SSH signing key."
    GIT_CONFIG_ALLOWED_SIGNERS: ClassVar[str] = "gpg.ssh.allowedSignersFile"
    "Native Git setting naming the trusted SSH signers file."

    @unique
    class GateEvidenceReportKind(StrEnum):
        """Canonical producer report contracts admitted by the signed owner."""

        RECEIPT = "receipt"
        CHECK_SARIF = "check_sarif"
        PYTEST_PROCESS = "pytest_process"
        PYTEST_ACCOUNTING = "pytest_accounting"
        PYTEST_DIAGNOSTICS = "pytest_diagnostics"
        PYTEST_CONTEXT = "pytest_context"

    GATE_CAPTURE_START_FILENAME: ClassVar[str] = "capture-start.json"
    "Private original invocation and candidate checkpoint."
    GATE_ORIGINAL_RECEIPT_FILENAME: ClassVar[str] = "original-receipt.json"
    "Public candidate and original native execution facts."
    GATE_CAPTURE_RESULT_FILENAME: ClassVar[str] = "capture-result.json"
    "Local original capture outcome, including causal issue details."
    GIT_SIGNING_CONFIGURATION_KEYS: ClassVar[t.StrTuple] = (
        GIT_CONFIG_SIGNING_FORMAT,
        GIT_CONFIG_SIGNING_KEY,
        GIT_CONFIG_ALLOWED_SIGNERS,
    )
    "Native Git settings inspected by the bounded public signing identity query."

    GIT_PATH_OPTION: ClassVar[str] = "--git-path"
    "rev-parse option resolving a path inside the git directory."
    GIT_INDEX_NAME: ClassVar[str] = "index"
    "Name of the index file inside the git directory."
    GIT_MERGE_ADOPTION_RECEIPT_PREFIX: ClassVar[str] = "flext-merge-adoption-"
    "Private Git directory receipt recording a recoverable merge adoption."
    IGNORED_RETIREMENT_SAMPLE_LIMIT: ClassVar[int] = 8
    "Maximum ignored paths listed by name before counting the remainder."
    GIT_ADD_ALL: ClassVar[str] = "-A"
    "add option staging every non-ignored change, untracked files included."
    GIT_STATUS_PORCELAIN_V2: ClassVar[str] = "--porcelain=v2"
    "status option selecting the stable v2 machine format."
    GIT_STATUS_IGNORE_SUBMODULES_NONE: ClassVar[str] = "--ignore-submodules=none"
    "status option reporting every submodule change, nested ones included."
    GIT_STATUS_UNTRACKED_ALL: ClassVar[str] = "--untracked-files=all"
    "status option listing untracked files and nested repositories at any depth."
    GIT_STATUS_UNTRACKED: ClassVar[str] = "?"
    "Porcelain v2 entry kind of an untracked path."
    GIT_STATUS_ORDINARY: ClassVar[str] = "1"
    "Porcelain v2 entry kind of an ordinary changed tracked path."
    GIT_STATUS_RENAMED: ClassVar[str] = "2"
    "Porcelain v2 entry kind of a renamed or copied path."
    GIT_STATUS_UNMERGED: ClassVar[str] = "u"
    "Porcelain v2 entry kind of an unmerged path."
    GIT_STATUS_TRACKED_KINDS: ClassVar[frozenset[str]] = frozenset({
        GIT_STATUS_ORDINARY,
        GIT_STATUS_RENAMED,
        GIT_STATUS_UNMERGED,
    })
    "Porcelain v2 entry kinds that carry the submodule field."
    GIT_STATUS_NUL_OPTION: ClassVar[str] = "-z"
    "status option terminating entries with NUL, so paths are never quoted."
    GIT_DIR_ENV: ClassVar[str] = "GIT_DIR"
    "Environment variable that selects the git directory explicitly."
    GIT_BARE_MARKERS: ClassVar[t.StrTuple] = ("HEAD", "objects", "refs")
    "Entries that together mark the root of a bare repository."
    GIT_STATUS_SUBMODULE_PREFIX: ClassVar[str] = "S"
    "Porcelain v2 submodule field prefix of a gitlink entry."
    GIT_STATUS_STAGED_GITLINK: ClassVar[str] = "M. S... "
    "Porcelain v2 XY and sub fields for an index-only gitlink update."
    GIT_STATUS_ORDINARY_FIELDS: ClassVar[int] = 8
    "Fields after the ordinary record kind, including its unsplit path."

    # --- Index entry modes (git mode field, not POSIX st_mode) ---

    GIT_MODE_FILE: ClassVar[int] = 0o100644
    "Normal tracked file index mode."
    GIT_MODE_EXECUTABLE: ClassVar[int] = 0o100755
    "Executable tracked file index mode."
    GIT_MODE_GITLINK: ClassVar[int] = 0o160000
    "Submodule gitlink index mode (used by BaseIndexEntry)."
    GIT_GITLINK_MODE_TEXT: ClassVar[str] = f"{GIT_MODE_GITLINK:o}"
    "Submodule gitlink mode as Git prints it in index, tree and diff records."
    GIT_LS_FILES_STAGE_FIELDS: ClassVar[int] = 4
    "Fields of one ``ls-files --stage`` record: mode, oid, stage and path."
    # --- Index stage values ---

    GIT_STAGE_NORMAL: ClassVar[int] = 0
    "Normal (non-conflict) index stage."

    # --- SHA lengths ---

    GIT_OID_HEX_LENGTH_SHA1: ClassVar[int] = 40
    "Hex length of a SHA-1 Git object id."

    # --- Remote defaults ---

    GIT_FETCH_LOCK_NAME: ClassVar[str] = "flext-infra-fetch.lock"
    "Lock of the shared Git directory: one fetch of a repository at a time."
    GIT_DEFAULT_REMOTE: ClassVar[str] = "origin"
    "Canonical upstream remote name."
    GIT_EXIT_NEGATIVE: ClassVar[int] = 1
    "Exit status a Git predicate command documents for a negative answer."
    GIT_URL_SCHEME_PREFIX: ClassVar[str] = "git+"
    "PEP 508 direct-reference prefix that marks a Git dependency source."
    GIT_PORCELAIN_PATH_OFFSET: ClassVar[int] = 3
    "Column where the path starts in one ``git status --porcelain`` v1 line."
    GIT_REMOTE_SSH_SCHEMES: ClassVar[frozenset[str]] = frozenset({"ssh", "git+ssh"})
    "Remote URL schemes treated as SSH-style remote identifiers."
    GIT_REMOTE_SENSITIVE_QUERY_KEYS: ClassVar[frozenset[str]] = frozenset({
        "access_token",
        "api_key",
        "apikey",
        "auth",
        "authorization",
        "bearer",
        "client_secret",
        "id_token",
        "jwt",
        "key",
        "oauth_token",
        "password",
        "passwd",
        "private_key",
        "private_token",
        "refresh_token",
        "secret",
        "token",
    })
    "Remote query keys whose values are redacted from identity output."

    GIT_CHECKPOINT_PUBLIC_FORMAT: ClassVar[str] = "FLEXT checkpoint v1 sha256:"
    "Versioned prefix of the public checkpoint digest."

    GIT_CHECKPOINT_PUBLIC_SUFFIX: ClassVar[str] = "-public"
    "Sibling reference suffix of a legacy capture reissued without local metadata."

    GIT_CHECKPOINT_CANDIDATE: ClassVar[str] = r"^[[:space:]]*[{]"
    "Select possible JSON checkpoint messages before parsing their fields."

    # --- Ref prefixes ---

    GIT_REFS_HEADS: ClassVar[str] = "refs/heads/"
    "Local branch ref prefix."

    GIT_REFS_REMOTES: ClassVar[str] = "refs/remotes/"
    "Remote-tracking ref prefix."

    GIT_REFS_TAGS: ClassVar[str] = "refs/tags/"
    "Tag ref prefix."

    GIT_REV_PARSE_ABSOLUTE_PATHS: ClassVar[str] = "--path-format=absolute"
    "``git rev-parse`` option that prints the path queries following it as absolute."

    GIT_PROJECTION_ATTRIBUTES: ClassVar[Mapping[str, str]] = MappingProxyType({
        "merge": "unset",
        "linguist-generated": "set",
    })
    "``git check-attr`` values ``.gitattributes`` gives a regenerated full projection."

    # --- Linked-worktree registry (filesystem discovery, no Git subprocess) ---

    GIT_WORKTREES_DIRNAME: ClassVar[str] = "worktrees"
    "Directory under the repository's ``.git`` holding one registered entry."
    GIT_WORKTREE_SCAN_FILE_CAP: ClassVar[int] = 200_000
    "Maximum entries a bounded worktree tree walk visits before degrading."
    GIT_WORKTREE_SCAN_TIME_CAP_S: ClassVar[float] = 30.0
    "Maximum seconds a bounded worktree tree walk runs before degrading."
    SECONDS_PER_DAY: ClassVar[float] = 86400.0
    "Seconds in one day, the idle-time denominator for stale worktrees."


__all__: list[str] = ["FlextInfraConstantsGit"]
