"""Centralized constants for the release subpackage.

The release protocol derives every version bump from the Conventional Commits
subject that a merged pull request leaves on its merge commit, writes the
version only through the protocol, and identifies a release by one tag shape.
These are external contracts (Conventional Commits, PEP 440, Git), so they are
constants rather than configuration.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar

from flext_core import c

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsRelease:
    """Release infrastructure constants."""

    VERSION_RELEASE_SEGMENTS: ClassVar[int] = 3

    class ReleasePhase(StrEnum):
        """Canonical release phases; each one is one Make ``WHAT`` selector."""

        PLAN = "plan"
        VERSION = "version"
        TAG = "tag"
        BUILD = "build"
        PUBLISH = "publish"

    class VersionBump(StrEnum):
        """Canonical semantic-version bump kinds, ordered by significance."""

        NONE = "none"
        PATCH = "patch"
        MINOR = "minor"
        MAJOR = "major"

    CONVENTIONAL_SUBJECT_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(?P<type>[a-z]+)(?:\([^)]+\))?(?P<breaking>!)?: \S",
    )
    "Conventional Commits subject: ``type(scope)!: description``."
    PULL_REQUEST_MERGE_SUBJECT_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^Merge pull request #\d+\b",
    )
    "GitHub's default merge subject, which carries no release information."
    PULL_REQUEST_TEST_MERGE_SUBJECT_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^Merge [0-9a-f]+ into [0-9a-f]+$",
    )
    "The synthetic merge CI checks out for a pull request; it lands nothing."
    TAG_PREFIX: ClassVar[str] = "v"
    "Literal prefix of every version tag; ``TAG_FORMAT`` appends the version."
    TAG_FORMAT: ClassVar[str] = f"{TAG_PREFIX}{{version}}"
    RELEASE_BRANCH: ClassVar[str] = "release/next"
    "One bot-owned lane per repository; the open release pull request lives here."
    RELEASE_REQUEST_TRAILER: ClassVar[str] = "Release-Requested"
    "Lane commit trailer naming the version the operator asked for."
    RELEASE_COMMIT_SUBJECT_PREFIX: ClassVar[str] = f"chore(release): {TAG_PREFIX}"
    "Literal prefix of every release commit subject; the version follows it."
    RELEASE_COMMIT_SUBJECT: ClassVar[str] = (
        f"{RELEASE_COMMIT_SUBJECT_PREFIX}{{version}}"
    )
    PULL_REQUEST_SUFFIX_PATTERN: ClassVar[str] = r" \(#\d+\)"
    "GitHub's pull-request number at the end of a merged title."
    PULL_REQUEST_SUFFIX_RE: ClassVar[t.RegexPattern] = re.compile(
        rf"{PULL_REQUEST_SUFFIX_PATTERN}$",
    )
    RELEASE_COMMIT_SUBJECT_RE: ClassVar[t.RegexPattern] = re.compile(
        rf"^{re.escape(RELEASE_COMMIT_SUBJECT_PREFIX)}(?P<version>\S+?)(?:{PULL_REQUEST_SUFFIX_PATTERN})?$",
    )
    "The release commit as Git carries it: GitHub appends ` (#N)` when merging."
    RELEASE_PLAN_FILENAME: ClassVar[str] = "plan.json"
    RELEASE_NOTES_FILENAME: ClassVar[str] = "RELEASE_NOTES.md"
    RELEASE_PULL_REQUEST_BODY_FILENAME: ClassVar[str] = "PULL_REQUEST.md"
    "Summary body of the release pull request; the full notes ship in the commit."
    RELEASE_NOTES_CONFIG: ClassVar[str] = "towncrier.toml"
    "Its presence turns on the release-notes gate and the notes the release reads."
    RELEASE_NOTES_DIRECTORY: ClassVar[str] = "changelog.d"
    "One note per pull request, ``+<name>.<type>.md``."
    RELEASE_NOTES_FRAGMENT_RE: ClassVar[t.RegexPattern] = re.compile(
        r"\.(?P<type>breaking|feat|fix|internal)(\.\w+)*$",
    )
    """A note file, as towncrier names it; any other file there is left alone.

    An ``internal`` note declares there is nothing to tell a user.
    """
    RELEASE_NOTES_HINT: ClassVar[str] = (
        "Write one and stage it: towncrier create +my-change.fix.md "
        "-c 'What a user reads, and what a consumer must change.' && "
        "git add changelog.d (types: breaking, feat, fix; internal declares "
        "there is no note)"
    )
    RELEASE_NOTES_LINE_LENGTH: ClassVar[int] = 88
    "Markdown line ceiling the notes satisfy (MD013 line_length)."
    RELEASE_NOTES_CONTINUATION_INDENT: ClassVar[str] = "  "
    "Continuation indent aligning a wrapped bullet's text under its marker."
    MARKDOWN_INLINE_ESCAPE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"([\\`*_\[\]<>~|])",
    )
    "Inline markdown punctuation escaped so an untrusted subject renders literally."
    RELEASE_REPORT_FILENAME: ClassVar[str] = "build-report.json"
    PYPI_UPLOAD_URL: ClassVar[str] = "https://upload.pypi.org/legacy/"
    "Canonical verified-artifact upload endpoint."
    GH: ClassVar[str] = "gh"
    GH_REPOSITORY_ENDPOINT: ClassVar[str] = "repos/{owner}/{repo}"
    "REST path of the checkout's repository; ``gh api`` fills the placeholders."
    GH_UPLOADS_ENDPOINT: ClassVar[str] = (
        f"https://uploads.github.com/{GH_REPOSITORY_ENDPOINT}/releases"
    )
    "Releases on the host GitHub reserves for asset uploads."
    GH_HTTP_STATUS_RE: ClassVar[t.RegexPattern] = re.compile(r"^HTTP/\S+ (\d{3})\b")
    "Status line that ``gh api --include`` prints before an answer."
    GH_REFUSED_STATUSES: ClassVar[frozenset[int]] = frozenset({401, 403, 407})
    "Answers that deny the caller, or that a network policy gives for the host."
    GH_SERVER_ERROR_STATUS: ClassVar[int] = 500
    "First HTTP status that reports a server unable to serve."
    GH_PULL_REQUEST_BODY_MAX_CHARS: ClassVar[int] = 65536
    "GitHub's pull-request body ceiling; a longer body fails ``Body is too long``."
    GH_RELEASE_BODY_MAX_CHARS: ClassVar[int] = 125000
    """GitHub's release body ceiling, from its API error.

    The release create call answers ``body is too long (maximum is 125000
    characters)``; GitHub's REST reference states no number.
    """
    RELEASE_LICENSE_NAMES: ClassVar[frozenset[str]] = frozenset({
        "copying",
        "copying.md",
        "copying.txt",
        "license",
        "license.md",
        "license.txt",
    })
    "Casefolded basenames a release accepts as the project's single license."
    RELEASE_OPERATIONAL_ROOTS: ClassVar[frozenset[str]] = frozenset({
        c.GIT_DIR_NAME,
        ".github",
        ".reports",
    })
    "Repository-operational trees rejected at an archive's content root."
    RELEASE_SENSITIVE_PARTS: ClassVar[frozenset[str]] = frozenset({
        ".env",
        ".secrets.baseline",
        "__pycache__",
    })
    RELEASE_SENSITIVE_PREFIXES: ClassVar[tuple[str, ...]] = (".env.", ".gitleaks")
    RELEASE_SENSITIVE_SUFFIXES: ClassVar[tuple[str, ...]] = (
        ".jks",
        ".key",
        ".keystore",
        ".p12",
        ".pem",
        ".pfx",
    )
    "Path parts that never ship, at any depth, unless codegen owns the file."
    RELEASE_SDIST_ROOT_DIRS: ClassVar[frozenset[str]] = frozenset({"config", "src"})
    RELEASE_SDIST_ROOT_FILES: ClassVar[frozenset[str]] = frozenset({
        ".gitignore",
        # A project may ship its governance agent manifests as declared
        # runtime assets at the sdist root (a consumer may embed AGENTS.md
        # and CLAUDE.md for the agents it deploys); the build hook
        # force-includes them by name.
        "agents.md",
        "claude.md",
        "pkg-info",
        c.PYPROJECT_FILENAME,
    })
    "The public sdist boundary besides the license and README files."


__all__: list[str] = ["FlextInfraConstantsRelease"]
