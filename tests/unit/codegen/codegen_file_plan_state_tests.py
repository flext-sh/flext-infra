"""Atomic file state comparison preserves exact bytes and file presence.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import flext_infra
from tests import c, m, p, tm, u


class TestsFlextInfraCodegenFilePlanState:
    """Equal binary states converge; content, presence, and mode deltas do not."""

    _GATES: Mapping[str, Mapping[str, int]] = {"lint": {"time-seconds": 30}}

    @staticmethod
    def _observed_state(root: Path, *, content: bytes) -> p.Cli.AtomicFileState:
        """Read one real file through the canonical binary state owner.

        Returns:
            The resulting ``m.Cli.AtomicFileState``.

        """
        target = root / "member" / c.PYPROJECT_FILENAME
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        state = u.Cli.atomic_read_binary_file_state(target, required=True)
        if state.failure:
            tm.reject(state.error)
        return state.value

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "content", [b"", b'name = "demo"\n', b"\xff\n"]
    )
    def test_equal_binary_content_is_not_drift(
        self,
        tmp_path: Path,
        content: bytes,
    ) -> None:
        """Test equal binary content is not drift."""
        before = self._observed_state(tmp_path, content=content)

        differs = u.Infra.atomic_file_state_differs(
            before,
            desired_content=content,
            desired_mode=before.mode,
        )

        tm.that(differs, eq=False)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("content", "desired_content"),
        [
            (b'name = "demo"\n', b'name = "other"\n'),
            (b'name = "demo"', b'name = "demo"\n'),
            (b'name = "demo"\r\n', b'name = "demo"\n'),
            (b"\xff\n", b"\xfe\n"),
            (b"\xff\n", b"\xef\xbf\xbd\n"),
        ],
    )
    def test_real_content_delta_still_differs(
        self,
        tmp_path: Path,
        content: bytes,
        desired_content: bytes,
    ) -> None:
        """Test real content delta still differs."""
        before = self._observed_state(tmp_path, content=content)

        differs = u.Infra.atomic_file_state_differs(
            before,
            desired_content=desired_content,
            desired_mode=before.mode,
        )

        tm.that(differs, eq=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_mode_delta_differs_even_with_equal_content(self, tmp_path: Path) -> None:
        """Test mode delta differs even with equal content."""
        before = self._observed_state(tmp_path, content=b'name = "demo"\n')

        drifted = u.Infra.atomic_file_state_differs(
            before,
            desired_content=before.content,
            desired_mode=0o755,
        )

        tm.that(drifted, eq=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_absent_file_is_not_an_empty_file(tmp_path: Path) -> None:
        """Test absent file is not an empty file."""
        state = u.Cli.atomic_read_binary_file_state(
            tmp_path / c.PYPROJECT_FILENAME,
            required=False,
        )
        if state.failure:
            tm.reject(state.error)

        tm.that(
            u.Infra.atomic_file_state_differs(
                state.value, desired_content=b"", desired_mode=state.value.mode
            ),
            truth=True,
        )
        tm.that(
            u.Infra.atomic_file_state_differs(
                state.value, desired_content=None, desired_mode=state.value.mode
            ),
            truth=False,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_empty_file_requires_deletion(self, tmp_path: Path) -> None:
        """Test empty file requires deletion."""
        before = self._observed_state(tmp_path, content=b"")

        tm.that(
            u.Infra.atomic_file_state_differs(
                before, desired_content=None, desired_mode=None
            ),
            truth=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "content", [b"", b"def load() -> bytes: ...\n", b"invalid [\n"]
    )
    def test_stub_output_is_rejected_at_the_plan_model(
        tmp_path: Path,
        content: bytes,
    ) -> None:
        """A first-party stub write cannot even be planned; live bytes stay."""
        target = tmp_path / "boundary.pyi"
        target.write_bytes(content)
        before = tm.ok(u.Cli.atomic_read_binary_file_state(target, required=True))
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match=r"\.pyi publication is forbidden"
        ):
            m.Infra.CodegenFilePlan(
                project=tmp_path,
                path=target,
                before=before,
                desired_content=content,
                desired_mode=before.mode,
            )
        tm.that(target.read_bytes(), eq=content)
        tm.that(tuple(tmp_path.iterdir()), eq=(target,))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_stub_retirement_uses_the_real_absent_state(tmp_path: Path) -> None:
        """The publication law permits guarded removal, not empty stub replacement."""
        target = tmp_path / "boundary.pyi"
        target.write_bytes(b"value: int\n")
        u.Tests.initialize_git_repo(tmp_path)
        before = tm.ok(u.Cli.atomic_read_binary_file_state(target, required=True))
        plan = m.Infra.CodegenFilePlan(
            project=tmp_path,
            path=target,
            before=before,
            desired_content=None,
            desired_mode=None,
        )
        tm.ok(u.Infra.publish_codegen_plans(tmp_path, (plan,)))
        tm.that(target.exists(), eq=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_retirement_removes_only_the_parents_it_emptied(tmp_path: Path) -> None:
        """Deleted projections leave no empty parent; shared parents remain."""
        kept = tmp_path / "retired" / "kept.txt"
        target = tmp_path / "retired" / "emptied" / "deep" / "generated.txt"
        target.parent.mkdir(parents=True)
        target.write_bytes(b"generated\n")
        kept.write_bytes(b"authored\n")
        u.Tests.initialize_git_repo(tmp_path)
        before = tm.ok(u.Cli.atomic_read_binary_file_state(target, required=True))
        plan = m.Infra.CodegenFilePlan(
            project=tmp_path,
            path=target,
            before=before,
            desired_content=None,
            desired_mode=None,
        )
        tm.ok(u.Infra.publish_codegen_plans(tmp_path, (plan,)))
        tm.that((tmp_path / "retired" / "emptied").exists(), eq=False)
        tm.that(kept.read_bytes(), eq=b"authored\n")
        tm.that(tmp_path.is_dir(), eq=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "name", ["py.typed", "typings.py", "protocols.py"]
    )
    def test_legitimate_typing_surfaces_remain_publishable(
        tmp_path: Path,
        name: str,
    ) -> None:
        """Only stub output paths are prohibited, not ordinary typed declarations."""
        target = tmp_path / name
        content = (
            b""
            if name == "py.typed"
            else b"from typing import Protocol\nclass Port(Protocol):\n"
            b"    def load(self) -> bytes: ...\n"
        )
        plan = m.Infra.CodegenFilePlan(
            project=tmp_path,
            path=target,
            before=tm.ok(u.Cli.atomic_read_binary_file_state(target)),
            desired_content=content,
            desired_mode=0o644,
        )
        tm.ok(
            u.Cli.publish_file_changes(
                (plan,), lock_path=u.Infra.mutation_lock_path(plan.project).unwrap()
            )
        )
        tm.that(target.read_bytes(), eq=content)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("content", "desired_content"),
        [
            (b'name = "demo"', b'name = "demo"\n'),
            (b'name = "demo"\r\n', b'name = "demo"\n'),
            (b"\xff\n", b"\xfe\n"),
        ],
    )
    def test_drift_report_exposes_exact_byte_delta(
        self,
        tmp_path: Path,
        content: bytes,
        desired_content: bytes,
    ) -> None:
        """Test drift report exposes exact byte delta."""
        before = self._observed_state(tmp_path, content=content)
        planned = m.Infra.CodegenFilePlan(
            project=tmp_path,
            path=before.path,
            before=before,
            desired_content=desired_content,
            desired_mode=before.mode,
        )

        report = u.Infra.codegen_file_drift_report((planned,))

        tm.that(report, has=repr(content))
        tm.that(report, has=repr(desired_content))
        tm.that(report, has=f"observed_digest=sha256:{u.Cli.sha256_bytes(content)}")
        tm.that(
            report,
            has=f"desired_digest=sha256:{u.Cli.sha256_bytes(desired_content)}",
        )
        tm.that(report, has="diff_truncated=false")
        tm.that(report, lacks="mode-only drift")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_drift_report_names_mode_only_delta(self, tmp_path: Path) -> None:
        """Test drift report names mode only delta."""
        before = self._observed_state(tmp_path, content=b'name = "demo"\n')
        planned = m.Infra.CodegenFilePlan(
            project=tmp_path,
            path=before.path,
            before=before,
            desired_content=before.content,
            desired_mode=0o755,
        )

        report = u.Infra.codegen_file_drift_report((planned,))

        tm.that(report, has="mode-only drift")
        tm.that(report, has="desired=0o755")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "limit, completeness, rendered_lines",
        [(4, "diff_truncated=true limit=4", 0), (100, "diff_truncated=false", 20)],
    )
    def test_drift_report_marks_truncation_without_truncating_digests(
        self, tmp_path: Path, limit: int, completeness: str, rendered_lines: int
    ) -> None:
        """Partial diffs are explicit and retain the complete byte identities."""
        content = b"observed\n" * 20
        desired_content = b"rendered\n" * 20
        before = self._observed_state(tmp_path, content=content)
        planned = m.Infra.CodegenFilePlan(
            project=tmp_path,
            path=before.path,
            before=before,
            desired_content=desired_content,
            desired_mode=before.mode,
        )

        report = u.Infra.codegen_file_drift_report((planned,), limit=limit)

        tm.that(report, has=f"observed_digest=sha256:{u.Cli.sha256_bytes(content)}")
        tm.that(
            report,
            has=f"desired_digest=sha256:{u.Cli.sha256_bytes(desired_content)}",
        )
        tm.that(report, has=completeness)
        tm.that(report.count("+b'rendered\\n'"), eq=rendered_lines)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("retire", [False, True])
    def test_drift_report_distinguishes_absence_from_empty_bytes(
        tmp_path: Path, *, retire: bool
    ) -> None:
        """An absent side never carries the SHA256 of an existing empty file."""
        target = tmp_path / "empty.txt"
        if retire:
            target.write_bytes(b"")
        before = tm.ok(u.Cli.atomic_read_binary_file_state(target))
        planned = m.Infra.CodegenFilePlan(
            project=tmp_path,
            path=target,
            before=before,
            desired_content=None if retire else b"",
            desired_mode=None if retire else 0o644,
        )

        report = u.Infra.codegen_file_drift_report((planned,))
        empty = f"sha256:{u.Cli.sha256_bytes(b'')}"

        tm.that(report, has=f"observed_digest={empty if retire else 'absent'}")
        tm.that(report, has=f"desired_digest={'absent' if retire else empty}")
        tm.that(report, has="file presence differs")
        tm.that(report, lacks="mode-only drift")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("limit", [0, -1])
    def test_drift_report_rejects_non_positive_limit(limit: int) -> None:
        """Test drift report rejects non positive limit."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="limit must be positive"
        ):
            u.Infra.codegen_file_drift_report(
                (),
                limit=limit,
            )
