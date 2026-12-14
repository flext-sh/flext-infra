"""Behavior tests for the index tree a gate receipt binds.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from tests import c, m, p, tm, u
from tests.fixtures import FlextInfraGitAttestationFixtures

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraGateReceiptTree(FlextInfraGitAttestationFixtures):
    """The receipt binds the index tree the commit hook is about to write."""

    def _capture_receipt(self, root: Path) -> p.Infra.GateCommandEvidence:
        captured = tm.ok(
            u.Infra.git_capture_gate(
                m.Infra.GateCaptureRequest(repository_root=root),
                inputs=tm.ok(u.Infra.load_codegen_inputs(root)),
                load_inputs=u.Infra.load_codegen_inputs,
                read_runtime_identity=self._runtime_identity,
            )
        )
        return m.Infra.GateCommandEvidence.model_validate_json(
            tm.not_none(captured.receipt).read_bytes(),
        )

    def test_receipt_records_index_tree(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A staged change is tested and recorded as the tree it will commit."""
        signed_repository_factory(tmp_path)
        (tmp_path / "tracked.txt").write_text("staged\n", encoding="utf-8")
        tm.ok(
            u.Infra.git_add_paths(
                m.Infra.GitPathsRequest(repo_root=tmp_path, paths=("tracked.txt",)),
            ),
        )
        evidence = self._capture_receipt(tmp_path)
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(repo_root=tmp_path, message="test: commit"),
            ),
        )
        committed = self._rev_parse(tmp_path, "HEAD^{tree}")
        tm.that(evidence.tree_sha, eq=committed)
        tm.that(evidence.after_tree_sha, eq=committed)
        tm.that(evidence.dirty, eq=False)
        tm.that(evidence.after_dirty, eq=False)

    def test_unstaged_source_change_marks_the_receipt_dirty(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A change outside the index is not what the commit will contain."""
        signed_repository_factory(tmp_path)
        (tmp_path / "tracked.txt").write_text("unstaged\n", encoding="utf-8")
        evidence = self._capture_receipt(tmp_path)
        tm.that(evidence.dirty, eq=True)
        tm.that(evidence.tree_sha, eq=self._rev_parse(tmp_path, "HEAD^{tree}"))

    def test_untracked_file_marks_the_receipt_dirty(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """An untracked file is outside the index, so it is not the candidate."""
        signed_repository_factory(tmp_path)
        (tmp_path / "untracked.txt").write_text("untracked\n", encoding="utf-8")
        evidence = self._capture_receipt(tmp_path)
        tm.that(evidence.dirty, eq=True)

    def test_unmerged_index_records_no_tree(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A conflicted merge has no committable tree, so the receipt binds none."""
        signed_repository_factory(tmp_path)
        u.Tests.git_bootstrap(tmp_path, ("checkout", "-q", "-b", "side"))
        (tmp_path / "tracked.txt").write_text("side\n", encoding="utf-8")
        u.Tests.git_bootstrap(tmp_path, ("commit", "-qam", "side"))
        u.Tests.git_bootstrap(tmp_path, ("checkout", "-q", c.Infra.GIT_MAIN))
        (tmp_path / "tracked.txt").write_text("main\n", encoding="utf-8")
        u.Tests.git_bootstrap(tmp_path, ("commit", "-qam", "main"))
        tm.fail(
            u.Cli.run_checked(("git", "merge", "-q", "side"), cwd=tmp_path),
        )
        evidence = self._capture_receipt(tmp_path)
        tm.that(evidence.tree_sha, eq=None)
        tm.that(evidence.dirty, eq=True)

    def test_index_without_committable_tree_fails_the_capture(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A merged index whose tree cannot be written fails instead of binding none."""
        signed_repository_factory(tmp_path)
        u.Tests.git_bootstrap(
            tmp_path,
            (
                "update-index",
                "--add",
                "--cacheinfo",
                f"100644,{'1' * 40},ghost.txt",
            ),
        )
        with u.Tests.raises(Exception, match="write-tree"):
            self._capture_receipt(tmp_path)
