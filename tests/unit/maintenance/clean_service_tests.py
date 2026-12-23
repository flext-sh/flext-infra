"""Public behavior tests for disposable-artifact cleanup.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import FlextInfraTestRunner, config
from flext_infra.maintenance import FlextInfraMaintenanceClean
from tests import c, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraCleanService:
    """Validate cleanup through its public service contract."""

    @staticmethod
    def _gitignore_disposables(root: Path) -> None:
        """Ignore declared disposables so Git classifies them as non-source."""
        policy = config.Infra.codegen.make.clean
        lines = [
            *(f"{name}/" for name in (*policy.cache_dirs, *policy.root_dirs)),
            *policy.root_files,
            *policy.trace_globs,
        ]
        (root / ".gitignore").write_text("\n".join(lines) + "\n")

    @staticmethod
    def test_apply_preserves_broken_worktree_links(tmp_path: Path) -> None:
        """Disposable cleanup leaves worktree lifecycle to its Git owner."""
        u.Tests.initialize_git_repo(tmp_path)
        worktrees = tmp_path / c.Infra.WORKTREES_DIRNAME
        worktrees.mkdir()
        broken = worktrees / "broken-lane"
        broken.symlink_to(tmp_path / "missing-lane", target_is_directory=True)

        result = FlextInfraMaintenanceClean(
            repository_root=tmp_path,
            apply_changes=True,
        ).execute()

        tm.ok(result.success)
        tm.ok(broken.is_symlink())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_apply_removes_member_disposables(tmp_path: Path) -> None:
        """The selector-free verb covers every declared member, not only the root."""
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(tmp_path)
        cache = config.Infra.codegen.make.clean.cache_dirs[0]
        (tmp_path / cache).mkdir()
        (member / cache).mkdir()

        result = FlextInfraMaintenanceClean(
            repository_root=tmp_path,
            apply_changes=True,
        ).execute()

        tm.ok(result.success)
        tm.fail((tmp_path / cache).exists())
        tm.fail((member / cache).exists())

    @staticmethod
    def test_without_apply_reports_and_removes_nothing(tmp_path: Path) -> None:
        """The default request is a dry run: selection only, no removal."""
        u.Tests.initialize_git_repo(tmp_path)
        TestsFlextInfraCleanService._gitignore_disposables(tmp_path)
        cache = tmp_path / config.Infra.codegen.make.clean.cache_dirs[0]
        cache.mkdir()
        (cache / "stale.bin").write_bytes(b"x")

        result = FlextInfraMaintenanceClean(repository_root=tmp_path).execute()

        tm.ok(result.success)
        tm.ok((cache / "stale.bin").exists())

    @staticmethod
    def test_apply_refuses_cache_holding_authored_source(tmp_path: Path) -> None:
        """A cache directory that holds unpublished source is never removed."""
        u.Tests.initialize_git_repo(tmp_path)
        cache = tmp_path / config.Infra.codegen.make.clean.cache_dirs[0]
        cache.mkdir()
        kept = cache / "kept.py"
        kept.write_text("value = 1\n")

        with FlextInfraTestRunner.nodes.raises(
            ValueError, match="authored or unpublished source"
        ):
            FlextInfraMaintenanceClean(
                repository_root=tmp_path,
                apply_changes=True,
            ).execute()

        tm.ok(kept.exists())

    @staticmethod
    def test_apply_removes_root_files_and_trace_globs(tmp_path: Path) -> None:
        """Root files and trace globs are removed exactly as declared."""
        u.Tests.initialize_git_repo(tmp_path)
        TestsFlextInfraCleanService._gitignore_disposables(tmp_path)
        policy = config.Infra.codegen.make.clean
        root_file = tmp_path / policy.root_files[0]
        root_file.write_bytes(b"x")
        trace = tmp_path / "run.pstats"
        trace.write_bytes(b"x")

        result = FlextInfraMaintenanceClean(
            repository_root=tmp_path,
            apply_changes=True,
        ).execute()

        tm.ok(result.success)
        tm.fail(root_file.exists())
        tm.fail(trace.exists())

    @staticmethod
    def test_apply_removes_a_stale_lock_inside_a_disposable_directory(
        tmp_path: Path,
    ) -> None:
        """A tool lock inside a disposable owner belongs to that owner."""
        u.Tests.initialize_git_repo(tmp_path)
        TestsFlextInfraCleanService._gitignore_disposables(tmp_path)
        reports = tmp_path / config.Infra.codegen.make.clean.root_dirs[0]
        reports.mkdir()
        (reports / "latest.txt.lock").write_bytes(b"")

        result = FlextInfraMaintenanceClean(
            repository_root=tmp_path,
            apply_changes=True,
        ).execute()

        tm.ok(result.success)
        tm.fail(reports.exists())

    @staticmethod
    def test_apply_is_idempotent(tmp_path: Path) -> None:
        """A second sweep over the cleaned tree succeeds and removes nothing."""
        u.Tests.initialize_git_repo(tmp_path)
        cache = tmp_path / config.Infra.codegen.make.clean.cache_dirs[0]
        cache.mkdir()
        first = FlextInfraMaintenanceClean(
            repository_root=tmp_path,
            apply_changes=True,
        ).execute()
        second = FlextInfraMaintenanceClean(
            repository_root=tmp_path,
            apply_changes=True,
        ).execute()

        tm.ok(first.success)
        tm.ok(second.success)
        tm.fail(cache.exists())
