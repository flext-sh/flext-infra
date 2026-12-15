"""Exercise conflict detection through the public registry and real Git files.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.check import FlextInfraGateRegistry
from tests import c, m, tm, u


class TestsFlextInfraConflictMarkerGate:
    """Unpublished files, source failures and native severities remain blocking."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "conflicted", [False, True]
    )
    def test_sealed_inventory_checks_candidate_bytes_without_git(
        tmp_path: Path, *, conflicted: bool
    ) -> None:
        """The candidate manifest owns admission, not a synthetic Git repository."""
        source = tmp_path / "candidate.py"
        content = (
            c.Infra.MERGE_CONFLICT_CONTROLS[0][1] + " candidate\n"
            if conflicted
            else "value = 1\n"
        )
        source.write_text(content, encoding="utf-8")
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(c.Infra.CONFLICT_MARKERS, tmp_path)
        )
        result = gate.check(
            tmp_path,
            m.Infra.GateContext(
                repository_root=tmp_path,
                reports_dir=tmp_path,
                runtime_root=tmp_path,
                candidate_files=(source,),
            ),
        )
        tm.that(result.result.passed, eq=not conflicted)
        if conflicted:
            tm.that(result.issues[0].file, eq=str(source))
        tm.that(source.read_text(encoding="utf-8"), eq=content)

    @staticmethod
    def _root(tmp_path: Path) -> Path:
        root = tmp_path / "repository"
        root.mkdir()
        (root / "README.md").write_text("# Native repository\n", encoding="utf-8")
        u.Tests.initialize_git_repo(root)
        return root

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_owner_does_not_replace_the_git_inventory(tmp_path: Path) -> None:
        """A physical runtime and an absent candidate retain the real Git scope."""
        root = TestsFlextInfraConflictMarkerGate._root(tmp_path)
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(c.Infra.CONFLICT_MARKERS, root)
        )
        context = m.Infra.GateContext(
            repository_root=root, reports_dir=root, runtime_root=root
        )
        tm.ok(gate.check(root, context).result.passed)
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="nonempty source inventory"
        ):
            gate.check(root, context.model_copy(update={"candidate_files": ()}))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "control", c.Infra.MERGE_CONFLICT_CONTROLS
    )
    def test_untracked_control_line_blocks(
        tmp_path: Path, control: tuple[str, ...]
    ) -> None:
        """The real index/status inventory includes a new unpublished file."""
        root = TestsFlextInfraConflictMarkerGate._root(tmp_path)
        kind, token = control
        source = root / "unpublished.txt"
        marker = (
            token
            if kind == c.Infra.MergeConflictControl.SEPARATOR
            else f"{token}native conflict"
        )
        content = f"ordinary source\n{marker}\n"
        source.write_text(content, encoding="utf-8")
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(c.Infra.CONFLICT_MARKERS, root)
        )

        result = gate.check(
            root, m.Infra.GateContext(repository_root=root, reports_dir=root)
        )

        tm.fail(result.result.passed)
        tm.that(result.issues[0].file, eq=str(source))
        tm.that(result.issues[0].line, eq=2)
        tm.that(result.issues[0].code, eq=f"{c.Infra.CONFLICT_MARKERS}-{kind}")
        tm.that(source.read_text(encoding="utf-8"), eq=content)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_decorative_separator_is_not_a_git_conflict(tmp_path: Path) -> None:
        """Long equals lines remain ordinary source through the public gate."""
        root = TestsFlextInfraConflictMarkerGate._root(tmp_path)
        separator = next(
            token
            for kind, token in c.Infra.MERGE_CONFLICT_CONTROLS
            if kind == c.Infra.MergeConflictControl.SEPARATOR
        )
        content = f"{separator}=\n{separator} section\n"
        (root / "sections.txt").write_text(content, encoding="utf-8")
        tm.that(u.Infra.first_merge_conflict_marker(content), eq=None)
        tm.that(
            u.Infra.first_merge_conflict_marker(f"{content}{separator}\n"),
            eq=separator,
        )
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(c.Infra.CONFLICT_MARKERS, root)
        )
        result = gate.check(
            root, m.Infra.GateContext(repository_root=root, reports_dir=root)
        )
        tm.ok(result.result.passed)
        tm.that(result.issues, eq=())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_binary_and_literal_symlink_are_not_followed(tmp_path: Path) -> None:
        """The scanner reads bytes and never follows a source link outside Git."""
        root = TestsFlextInfraConflictMarkerGate._root(tmp_path)
        (root / "binary.bin").write_bytes(b"\x89PNG\x00\xff\nbinary payload\n")
        outside = tmp_path / "outside.txt"
        token = c.Infra.MERGE_CONFLICT_CONTROLS[0][1]
        outside.write_text(f"{token} outside source\n", encoding="utf-8")
        (root / "literal-link").symlink_to(outside)
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(c.Infra.CONFLICT_MARKERS, root)
        )

        result = gate.check(
            root, m.Infra.GateContext(repository_root=root, reports_dir=root)
        )

        tm.ok(result.result.passed)
        tm.that(result.issues, eq=())
        tm.that(result.raw_output, has="checked=")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_scoped_path_cannot_escape_the_owner(tmp_path: Path) -> None:
        """Parent traversal is rejected before the foreign file is read."""
        root = TestsFlextInfraConflictMarkerGate._root(tmp_path)
        outside = tmp_path / "outside.txt"
        outside.write_text("foreign content\n", encoding="utf-8")
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(c.Infra.CONFLICT_MARKERS, root)
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="outside the project"
        ):
            gate.check_files(
                (root / ".." / outside.name,),
                root,
                m.Infra.GateContext(repository_root=root, reports_dir=root),
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "severity", list(c.Infra.GateSeverity)
    )
    def test_no_finding_severity_becomes_approval(
        severity: c.Infra.GateSeverity,
    ) -> None:
        """Warning and note classifications preserve their blocking findings."""
        issue = m.Infra.Issue(
            file="native.txt",
            line=1,
            column=1,
            code="native-finding",
            message="Native checker finding",
            severity=severity.value,
        )
        tm.that(u.Infra.blocking_gate_findings((issue,)), eq=(issue,))
