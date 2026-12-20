"""Git floor preflight for the strict docs build.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import flext_infra
from tests import c, m, tm, u


class TestsFlextInfraDocsGitFloor:
    """The strict docs build rejects a Git older than its declared floor."""

    @staticmethod
    @contextmanager
    def _git_reporting(tmp_path: Path, version: str) -> Generator[None]:
        """Put an executable ``git`` reporting ``version`` first on ``PATH``."""
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        shim = bin_dir / c.Infra.GIT
        shim.write_text(
            f'#!/bin/sh\necho "git version {version}"\n', encoding="utf-8"
        )
        shim.chmod(0o755)
        path = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"
        with u.Tests.env_vars_context(env_vars={"PATH": path}):
            yield

    @staticmethod
    def _release_before(version: str) -> str:
        """Return the newest patch release of the minor before ``version``."""
        major, minor, _ = (int(part) for part in version.split("."))
        return f"{major}.{minor - 1}.9"

    def test_older_git_fails_before_any_build_effect(self, tmp_path: Path) -> None:
        """An old Git escapes with both versions before the site is created."""
        minimum = c.Infra.DOCS_GIT_MINIMUM_VERSION
        older = self._release_before(minimum)
        (tmp_path / "mkdocs.yml").write_text(
            "site_name: Git floor fixture\n", encoding=c.DEFAULT_ENCODING
        )
        scope = m.Infra.DocScope(
            name="git-floor-fixture",
            path=tmp_path,
            report_dir=tmp_path / "reports",
        )
        with (
            self._git_reporting(tmp_path, older),
            flext_infra.FlextInfraTestRunner.nodes.raises(
                RuntimeError, match=f"Git >= {minimum}"
            ) as caught,
        ):
            u.Infra.docs_run_mkdocs(scope)
        tm.that(str(caught.value), has=older)
        tm.fail((tmp_path / c.Infra.DEFAULT_DOCS_OUTPUT_DIR).exists())

    def test_minimum_and_vendor_suffixed_git_pass(self, tmp_path: Path) -> None:
        """The floor itself and a vendor-suffixed newer report are accepted."""
        minimum = c.Infra.DOCS_GIT_MINIMUM_VERSION
        for index, reported in enumerate((minimum, f"{minimum}.1 (Apple Git-1)")):
            case = tmp_path / str(index)
            case.mkdir()
            with self._git_reporting(case, reported):
                u.Infra.docs_require_git_floor(case)
