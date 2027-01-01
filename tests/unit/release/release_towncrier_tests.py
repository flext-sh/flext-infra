"""Behaviour the release notes need from the towncrier CLI.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from tests import c, m, p, tm, u


class TestsFlextInfraReleaseTowncrier:
    """One note per pull request, and one changelog section per version."""

    CONFIG = r"""[tool.towncrier]
directory = "changes"
filename = "CHANGELOG.md"
start_string = "<!-- notes -->\n"
title_format = "## [{version}]"
underlines = ["", "", ""]
"""
    # towncrier refuses a dot in the name, so a dotted Bead id cannot be one.
    NOTE = "flext-1wjg1-17.bugfix.md"
    DOTTED = "flext-1wjg1.17.bugfix.md"

    @staticmethod
    def _towncrier(root: Path, *arguments: str) -> p.Result[p.Cli.CommandOutput]:
        """Run the installed towncrier in ``root``, free of a caller's git scope.

        Returns:
            The native command result.

        """
        return u.Cli.run(
            [sys.executable, "-m", "towncrier", *arguments],
            m.Cli.RunRequest(cwd=root, remove_env_keys=u.Tests.isolated_git_keys()),
        )

    @classmethod
    def _repository(cls, root: Path) -> None:
        """Commit a configured towncrier project on ``main``."""
        u.Tests.git_bootstrap(root, ("init", "--initial-branch=main"))
        u.Tests.configure_git_identity(root)
        (root / "towncrier.toml").write_text(cls.CONFIG, encoding=c.DEFAULT_ENCODING)
        (root / "CHANGELOG.md").write_text(
            "<!-- notes -->\n",
            encoding=c.DEFAULT_ENCODING,
        )
        cls._commit(root, "chore: base")

    @staticmethod
    def _commit(root: Path, subject: str) -> None:
        """Commit every current change of the fixture."""
        u.Tests.git_bootstrap(root, ("add", "--all"))
        u.Tests.git_bootstrap(root, ("commit", "--message", subject))

    def test_a_pull_request_without_a_note_is_refused(self, tmp_path: Path) -> None:
        """``check`` fails a branch until it carries its own note."""
        self._repository(tmp_path)
        u.Tests.git_bootstrap(tmp_path, ("switch", "--create", "pr"))
        (tmp_path / "change.txt").write_text("change\n", encoding=c.DEFAULT_ENCODING)
        self._commit(tmp_path, "fix: change")

        tm.fail(
            self._towncrier(tmp_path, "check", "--compare-with", "main"),
            has="No new newsfragments found",
        )

        tm.ok(self._towncrier(tmp_path, "create", self.NOTE, "--content", "One."))
        self._commit(tmp_path, "docs: note")
        tm.ok(self._towncrier(tmp_path, "check", "--compare-with", "main"))

    def test_a_repeated_lane_keeps_every_note(self, tmp_path: Path) -> None:
        """Two notes under one lane name are both rendered; a dot is refused."""
        self._repository(tmp_path)
        tm.fail(
            self._towncrier(tmp_path, "create", self.DOTTED, "--content", "One."),
            has="must not contain '.'",
        )
        for note in ("First landing.", "Second landing."):
            tm.ok(
                self._towncrier(tmp_path, "create", self.NOTE, "--content", note),
            )

        draft = tm.ok(
            self._towncrier(tmp_path, "build", "--draft", "--version", "1.0.0"),
        )

        tm.that(draft.stdout, has=["First landing.", "Second landing."])

    def test_a_version_already_in_the_changelog_is_refused(
        self,
        tmp_path: Path,
    ) -> None:
        """A second build of one version, on another day, writes nothing."""
        self._repository(tmp_path)
        build = ("build", "--yes", "--version", "1.0.0", "--date")
        tm.ok(self._towncrier(tmp_path, "create", self.NOTE, "--content", "One."))
        tm.ok(self._towncrier(tmp_path, *build, "2027-01-01"))
        changelog = tmp_path / "CHANGELOG.md"
        released = changelog.read_text(encoding=c.DEFAULT_ENCODING)
        tm.ok(self._towncrier(tmp_path, "create", self.NOTE, "--content", "Two."))

        tm.fail(
            self._towncrier(tmp_path, *build, "2027-01-02"),
            has="already produced newsfiles",
        )

        tm.that(changelog.read_text(encoding=c.DEFAULT_ENCODING), eq=released)
        tm.that((tmp_path / "changes" / self.NOTE).is_file(), eq=True)

    def test_a_final_version_follows_its_release_candidate(
        self,
        tmp_path: Path,
    ) -> None:
        """The bracketed title keeps ``1.0.0`` apart from ``1.0.0rc1``."""
        self._repository(tmp_path)
        build = ("build", "--yes", "--date", "2027-01-01", "--version")
        for version in ("1.0.0rc1", "1.0.0"):
            tm.ok(
                self._towncrier(tmp_path, "create", self.NOTE, "--content", "One."),
            )
            tm.ok(self._towncrier(tmp_path, *build, version))
