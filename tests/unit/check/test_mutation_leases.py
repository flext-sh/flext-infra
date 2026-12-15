"""Real formatter effects share one Git-scoped mutation lock.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.gates import FlextInfraGatesRuffFormat
from tests import c, m, tm, u

# Real gate work under file locks dominates this module; measured up to 3.67 s
# at load5 38 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraMutationLeases:
    """Public formatter behavior respects exact shared writer ownership."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("git_owned", [False, True])
    def test_mutation_lock_lives_outside_the_worktree(
        tmp_path: Path,
        *,
        git_owned: bool,
    ) -> None:
        """Every writer of one scope shares a lock that never dirties the tree."""
        root = u.Tests.git_repository(tmp_path) if git_owned else tmp_path
        lock = tm.ok(u.Infra.mutation_lock_path(root))
        nested = root / "nested"
        nested.mkdir()
        if git_owned:
            identity = tm.ok(
                u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=root))
            )
            tm.that(lock.parent, eq=Path(identity.git_dir).resolve())
            tm.that(tm.ok(u.Infra.mutation_lock_path(nested)), eq=lock)
        else:
            tm.that(lock.parent, eq=root.resolve() / c.Infra.TRANSACTION_STATE_DIRNAME)
        with u.Cli.file_changes_lock(lock):
            tm.that(lock.parent.is_dir(), eq=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("git_owned", [False, True])
    def test_format_waits_for_scope_writer_and_does_not_apply_lint(
        tmp_path: Path,
        *,
        git_owned: bool,
    ) -> None:
        """Test format waits for scope writer and does not apply lint."""
        root = u.Tests.git_repository(tmp_path) if git_owned else tmp_path / "files"
        root.mkdir(exist_ok=True)
        (root / c.PYPROJECT_FILENAME).write_text("[tool.ruff]\n", encoding="utf-8")
        source = root / "src"
        source.mkdir()
        target = source / "sample.py"
        before = "import os\n\nvalue=[1,2,3]\n"
        target.write_text(before, encoding="utf-8")
        gate = FlextInfraGatesRuffFormat(root)
        context = m.Infra.GateContext(
            repository_root=root,
            reports_dir=root / "reports",
            apply_fixes=True,
            selected_files=(target,) if not git_owned else (),
        )
        with u.Infra.bounded_pool(1) as pool:
            with u.Cli.file_changes_lock(u.Infra.mutation_lock_path(root).unwrap()):
                applied = pool.submit(gate.fix, root, context)
                with flext_infra.FlextInfraTestRunner.nodes.raises(TimeoutError):
                    applied.result(timeout=0.2)
                tm.that(target.read_text(encoding="utf-8"), eq=before)
            tm.ok(applied.result().result.passed)
        tm.that(target.read_text(encoding="utf-8"), ne=before)
        tm.that(target.read_text(encoding="utf-8"), has="import os")
        tm.ok(gate.check_files(context.selected_files, root, context).result.passed)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_malformed_git_marker_is_not_a_file_scope(tmp_path: Path) -> None:
        """Test malformed git marker is not a file scope."""
        marker = tmp_path / c.Infra.GIT_DIR
        marker.mkdir()
        request = m.Infra.GitRepoRequest(repo_root=tmp_path)

        tm.ok(u.Infra.git_mutation_scope(request).failure)
        tm.fail((tmp_path / c.Infra.TRANSACTION_STATE_DIRNAME).exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_nested_git_scope_uses_original_worktree_git_dir(
        tmp_path: Path,
    ) -> None:
        """Test nested git scope uses original worktree git dir."""
        root = u.Tests.git_repository(tmp_path)
        nested = root / "nested"
        nested.mkdir()
        scope = tm.ok(
            u.Infra.git_mutation_scope(m.Infra.GitRepoRequest(repo_root=nested)),
        )
        identity = tm.ok(u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=root)))

        tm.that(scope.git_dir, eq=identity.git_dir)
        tm.that(scope.root, eq=nested.resolve())


__all__: list[str] = ["TestsFlextInfraMutationLeases"]
