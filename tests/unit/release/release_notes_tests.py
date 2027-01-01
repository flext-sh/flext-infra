"""Release notes per pull request: the gate and what the release reads.

Every case runs the real towncrier over a real Git repository.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraGateRegistry, FlextInfraTestRunner, c, m, tm, u


class TestsFlextInfraReleaseNotes:
    """A lane brings a note; the release prints it once and deletes it."""

    CONFIG = Path(__file__).parents[3] / c.Infra.RELEASE_NOTES_CONFIG

    @classmethod
    def _project(cls, tmp_path: Path) -> Path:
        """Publish an integration branch of a project that keeps notes.

        Returns:
            The checkout, switched to a lane branch.

        """
        root = tmp_path / "project"
        root.mkdir()
        (root / c.Infra.RELEASE_NOTES_CONFIG).write_text(
            cls.CONFIG.read_text(encoding="utf-8"), encoding="utf-8"
        )
        u.Tests.initialize_git_repo(root)
        u.Tests.checkout_integration(root)
        u.Tests.configure_local_origin(root, tmp_path / "remote")
        u.Tests.git_run(root, "switch", "--create", "lane")
        (root / "module.py").write_text("value = 1\n", encoding="utf-8")
        u.Tests.commit_git_changes(root, "feat: add a value")
        return root

    @staticmethod
    def _note(root: Path, name: str, text: str) -> Path:
        note = root / c.Infra.RELEASE_NOTES_DIRECTORY / name
        note.parent.mkdir(exist_ok=True)
        note.write_text(f"{text}\n", encoding="utf-8")
        return note

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("name", [None, "+a.internal.md"])
    def test_the_gate_asks_the_lane_for_a_note(
        cls, tmp_path: Path, name: str | None
    ) -> None:
        """A staged note admits the lane; without one the refusal says how."""
        root = cls._project(tmp_path)
        if name is not None:
            cls._note(root, name, "Internal.")
            u.Tests.git_run(root, "add", "--all")
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(c.Infra.RELEASE_NOTES_GATE, root)
        )
        context = m.Infra.GateContext(
            repository_root=root, reports_dir=tmp_path, runtime_root=root
        )

        tm.that(gate.selected_for(root, context), eq=True)
        checked = gate.check(root, context)

        tm.that(checked.result.passed, eq=name is not None)
        if name is None:
            tm.that(checked.issues[0].message, has="towncrier create")

    @classmethod
    def test_a_project_without_the_configuration_is_not_held_to_notes(
        cls, tmp_path: Path
    ) -> None:
        """The gate and the release read notes only where they are kept."""
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(
                c.Infra.RELEASE_NOTES_GATE, tmp_path
            )
        )
        context = m.Infra.GateContext(repository_root=tmp_path, reports_dir=tmp_path)

        tm.that(gate.selected_for(tmp_path, context), eq=False)
        tm.that(tm.ok(u.Infra.release_take_notes(tmp_path, "HEAD", "1.0.0")), eq="")

    @classmethod
    def test_the_release_takes_the_notes_and_a_rerun_reads_them_again(
        cls, tmp_path: Path
    ) -> None:
        """Written notes are rendered, internal ones are not, both are deleted."""
        root = cls._project(tmp_path)
        fix = cls._note(root, "+b.fix.md", "The value is set.")
        internal = cls._note(root, "+c.internal.md", "Nothing to tell.")
        u.Tests.commit_git_changes(root, "docs: write the notes")

        first = tm.ok(u.Infra.release_take_notes(root, "HEAD", "1.0.1"))

        tm.that(first, has="The value is set.")
        tm.that(first, lacks="Nothing to tell.")
        tm.that(fix.exists() or internal.exists(), eq=False)
        u.Tests.commit_git_changes(root, "chore(release): 1.0.1")
        tm.that(tm.ok(u.Infra.release_take_notes(root, "HEAD~1", "1.0.1")), eq=first)

    @classmethod
    def test_written_notes_replace_the_titles_they_cover(cls, tmp_path: Path) -> None:
        """A range fully covered by notes lists no pull request title."""
        notes = tmp_path / "notes.md"

        tm.ok(
            u.Infra.generate_notes(
                "v1.0.1", [], "", notes, written="### Fixes\n\n- The value is set."
            )
        )

        text = notes.read_text(encoding="utf-8")
        tm.that(text, has="## Changes")
        tm.that(text, has="- The value is set.")
        tm.that(text, lacks="## Pull requests since last release")
        tm.that(text, lacks="Initial tagged release")
