"""Public release utilities and artifact-boundary behavior tests.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import flext_infra
from flext_infra.gates import FlextInfraGatesMarkdownFormat
from flext_infra.release import FlextInfraReleaseRelease
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraReleaseHelpers:
    """Behavior contract for public release helpers and strict boundaries."""

    class TestsReleaseNotes:
        """Release-note behavior."""

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_generate_notes_writes_release_document(tmp_path: Path) -> None:
            """Generate notes containing projects and verification lines."""
            notes_path = tmp_path / "release" / c.Infra.RELEASE_NOTES_FILENAME
            project = u.Tests.create_project_info(tmp_path / "flext-a", name="flext-a")

            result = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [project],
                c.Tests.RELEASE_NOTES_CHANGE_LINE,
                notes_path,
            )

            notes = notes_path.read_text(encoding="utf-8")
            tm.ok(result)
            tm.that(notes, has=c.Tests.RELEASE_NOTES_HEADING)
            tm.that(notes, has="- root")
            tm.that(notes, has="- flext-a")
            tm.that(notes, has=c.Tests.RELEASE_NOTES_CHANGE_LINE)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_generate_notes_collapses_untrusted_whitespace(
            tmp_path: Path,
        ) -> None:
            """A commit subject with repeated spaces cannot fail the markdown gate."""
            notes_path = tmp_path / "release" / c.Infra.RELEASE_NOTES_FILENAME
            project = u.Tests.create_project_info(tmp_path / "flext-a", name="flext-a")
            subject = "fix(release): fleet closure lanes  core regen  flext core (#515)"

            result = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [project],
                subject,
                notes_path,
            )

            notes = notes_path.read_text(encoding="utf-8")
            tm.ok(result)
            tm.that(
                notes,
                has="- fix(release): fleet closure lanes core regen flext core (#515)",
            )
            tm.fail(
                any(
                    "  " in line for line in notes.splitlines() if line.startswith("- ")
                ),
            )

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_generate_notes_lists_only_conventional_subjects(
            tmp_path: Path,
        ) -> None:
            """A merge subject without a Conventional title never reaches the notes."""
            notes_path = tmp_path / "release" / c.Infra.RELEASE_NOTES_FILENAME
            kept = "feat(cli): add a flag (#2)"
            dropped = "Wip/sweep preserve/some-lane updated at 20261108 416ea732 (#1)"

            result = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [],
                f"{dropped}\n{kept}",
                notes_path,
            )

            notes = notes_path.read_text(encoding="utf-8")
            tm.ok(result)
            tm.that(notes, has=f"- {kept}")
            tm.that(notes, lacks="some-lane")

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_generate_notes_is_formatter_stable(tmp_path: Path) -> None:
            """The canonical formatter leaves generated notes byte-identical."""
            notes_path = tmp_path / "release" / c.Infra.RELEASE_NOTES_FILENAME
            first_subject = (
                "fix(release): *.owner-prior-* marker and a subject long enough to "
                "cross the print budget and wrap onto a continuation line"
            )
            second_subject = "feat(x): add [link](x) and `code` and _em_ and ~tilde~"
            changes = f"{first_subject}\n{second_subject}"

            first = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [],
                changes,
                notes_path,
            )
            second = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [],
                changes,
                notes_path,
            )
            tm.ok(first)
            tm.ok(second)
            config_dir = Path(__file__).resolve().parents[3]
            release_dir = notes_path.parent
            (release_dir / c.Infra.MARKDOWN_CONFIG_FILENAME).write_text(
                (config_dir / c.Infra.MARKDOWN_CONFIG_FILENAME).read_text(
                    encoding="utf-8",
                ),
                encoding="utf-8",
            )
            checked = u.Tests.run_gate_check(
                FlextInfraGatesMarkdownFormat,
                tmp_path,
                release_dir,
            )
            tm.ok(checked.result.passed)
            tm.that(len(checked.issues), eq=0)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_pull_request_body_summarizes_any_release_range(
            tmp_path: Path,
        ) -> None:
            """The body stays under GitHub's ceiling while the notes keep every PR."""
            release_dir = tmp_path / "release"
            subject = f"{c.Tests.RELEASE_NOTES_CHANGE_LINE} " + "x" * 60
            merged = c.Infra.GH_PULL_REQUEST_BODY_MAX_CHARS // len(subject) + 1
            changes = "\n".join([subject] * merged)
            notes_path = release_dir / c.Infra.RELEASE_NOTES_FILENAME
            body_path = release_dir / c.Infra.RELEASE_PULL_REQUEST_BODY_FILENAME

            tm.ok(
                u.Infra.generate_notes(
                    c.Tests.RELEASE_VERSION_TARGET,
                    c.Tests.RELEASE_TAG_TARGET,
                    [],
                    changes,
                    notes_path,
                )
            )
            tm.ok(
                u.Infra.generate_pull_request_body(
                    c.Tests.RELEASE_VERSION_TARGET,
                    c.Tests.RELEASE_TAG_TARGET,
                    [],
                    merged,
                    body_path,
                )
            )

            notes = notes_path.read_text(encoding="utf-8")
            body = body_path.read_text(encoding="utf-8")
            tm.that(len(notes), gt=c.Infra.GH_PULL_REQUEST_BODY_MAX_CHARS)
            tm.that(notes.count("\n- fix: release flow"), eq=merged)
            tm.that(len(body), lt=c.Infra.GH_PULL_REQUEST_BODY_MAX_CHARS)
            tm.that(
                body,
                has=[
                    f"{merged} pull requests",
                    f"docs/releases/{c.Tests.RELEASE_TAG_TARGET}.md",
                ],
            )

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_notes_beyond_github_release_ceiling_fail_loud(
            tmp_path: Path,
        ) -> None:
            """Notes GitHub would refuse as the release body fail at generation."""
            notes_path = tmp_path / "release" / c.Infra.RELEASE_NOTES_FILENAME
            subject = f"{c.Tests.RELEASE_NOTES_CHANGE_LINE} " + "x" * 60
            merged = c.Infra.GH_RELEASE_BODY_MAX_CHARS // len(subject) + 1

            result = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [],
                "\n".join([subject] * merged),
                notes_path,
            )

            tm.fail(result)
            tm.that(result.error or "", has=str(c.Infra.GH_RELEASE_BODY_MAX_CHARS))
            tm.fail(u.Infra.release_body_admitted(notes_path))

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_generate_notes_failure_returns_result_error(tmp_path: Path) -> None:
            """Return a typed failure when the note path is a directory."""
            notes_path = tmp_path / "release" / c.Infra.RELEASE_NOTES_FILENAME
            notes_path.mkdir(parents=True, exist_ok=True)
            result = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [],
                "",
                notes_path,
            )

            tm.fail(result)
            tm.that(result.error or "", has="failed to write release notes")

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_generate_pull_request_body_failure_names_the_body(
            tmp_path: Path,
        ) -> None:
            """A failed PR-body write is reported as the body, not the notes."""
            body_path = tmp_path / "release" / "pull-request-body.md"
            body_path.mkdir(parents=True, exist_ok=True)

            result = u.Infra.generate_pull_request_body(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [],
                0,
                body_path,
            )

            tm.fail(result)
            tm.that(
                result.error or "",
                has="failed to write release pull request body",
            )

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_generate_notes_escapes_subject_markdown(tmp_path: Path) -> None:
            """Escape inline punctuation so an untrusted subject stays literal."""
            notes_path = tmp_path / "release" / c.Infra.RELEASE_NOTES_FILENAME

            result = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [],
                "- chore(deps): bump *.owner-prior-* and _underscore_",
                notes_path,
            )

            notes = notes_path.read_text(encoding="utf-8")
            tm.ok(result)
            tm.that(notes, has=r"\*.owner-prior-\*")
            tm.that(notes, has=r"\_underscore\_")

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_generate_notes_wraps_within_the_markdown_ceiling(
            tmp_path: Path,
        ) -> None:
            """Wrap an overlong subject so no line overruns the markdown ceiling."""
            notes_path = tmp_path / "release" / c.Infra.RELEASE_NOTES_FILENAME
            subject = "feat(x): " + " and ".join("segment" for _ in range(30))

            result = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [],
                f"- {subject}",
                notes_path,
            )

            notes = notes_path.read_text(encoding="utf-8")
            tm.ok(result)
            widest = max(len(line) for line in notes.splitlines())
            tm.ok(widest <= c.Infra.RELEASE_NOTES_LINE_LENGTH)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_generate_notes_is_deterministic(tmp_path: Path) -> None:
            """Re-stamping an unchanged subject set produces byte-identical notes."""
            first = tmp_path / "first" / c.Infra.RELEASE_NOTES_FILENAME
            second = tmp_path / "second" / c.Infra.RELEASE_NOTES_FILENAME
            changes = "- fix: *.owner-prior-* and a long trailing subject that wraps"

            first_result = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [],
                changes,
                first,
            )
            second_result = u.Infra.generate_notes(
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                [],
                changes,
                second,
            )

            tm.ok(first_result)
            tm.ok(second_result)
            tm.that(
                first.read_text(encoding="utf-8") == second.read_text(encoding="utf-8"),
                eq=True,
            )

    class TestsChangelog:
        """Changelog behavior."""

        @staticmethod
        def write_notes(workspace: Path) -> Path:
            """Write the release-notes fixture the changelog updates consume.

            Returns:
                The resulting ``Path``.

            """
            notes_path = workspace / "notes.md"
            notes_path.parent.mkdir(parents=True, exist_ok=True)
            notes_path.write_text(
                c.Tests.RELEASE_NOTES_HEADING + "\n",
                encoding="utf-8",
            )
            return notes_path

        @staticmethod
        def update_changelog_at(workspace: Path, notes_path: Path) -> p.Result[bool]:
            """Run the public changelog update at the canonical release targets.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            return u.Infra.update_changelog(
                workspace,
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                notes_path,
            )

        @staticmethod
        def update_changelog_from_seed(workspace: Path, changelog_text: str) -> str:
            """Seed one existing changelog, update it, and return the rewritten text.

            Returns:
                The resulting ``str``.

            """
            docs_dir = workspace / "docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            (docs_dir / "CHANGELOG.md").write_text(changelog_text, encoding="utf-8")
            notes_path = TestsFlextInfraReleaseHelpers.TestsChangelog.write_notes(
                workspace,
            )
            result = TestsFlextInfraReleaseHelpers.TestsChangelog.update_changelog_at(
                workspace,
                notes_path,
            )
            tm.ok(result)
            return (docs_dir / "CHANGELOG.md").read_text(encoding="utf-8")

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_update_changelog_creates_expected_files(tmp_path: Path) -> None:
            """Create changelog, latest and versioned release documents."""
            workspace = tmp_path / "workspace"
            notes_path = TestsFlextInfraReleaseHelpers.TestsChangelog.write_notes(
                workspace,
            )

            result = TestsFlextInfraReleaseHelpers.TestsChangelog.update_changelog_at(
                workspace,
                notes_path,
            )

            tm.ok(result)
            tm.ok((workspace / "docs" / "CHANGELOG.md").is_file())
            # The markdown gate (MD012) rejects a trailing blank line, so a
            # first changelog ends with exactly one newline.
            changelog = (workspace / "docs" / "CHANGELOG.md").read_text(
                encoding="utf-8",
            )
            tm.ok(changelog.endswith("\n"))
            tm.fail(changelog.endswith("\n\n"))
            tm.ok((workspace / "docs" / "releases" / "latest.md").is_file())
            tm.that(
                (
                    workspace / "docs" / "releases" / f"{c.Tests.RELEASE_TAG_TARGET}.md"
                ).is_file(),
                eq=True,
            )

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_update_changelog_is_idempotent(tmp_path: Path) -> None:
            """Keep one release heading across repeated public updates."""
            workspace = tmp_path / "workspace"
            notes_path = TestsFlextInfraReleaseHelpers.TestsChangelog.write_notes(
                workspace,
            )

            update = TestsFlextInfraReleaseHelpers.TestsChangelog.update_changelog_at
            first_result = update(workspace, notes_path)
            second_result = update(workspace, notes_path)

            changelog = (workspace / "docs" / "CHANGELOG.md").read_text(
                encoding="utf-8",
            )
            tm.ok(first_result)
            tm.ok(second_result)
            tm.that(changelog.count(f"## {c.Tests.RELEASE_VERSION_TARGET} - "), eq=1)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_update_changelog_normalizes_an_existing_trailing_blank_line(
            tmp_path: Path,
        ) -> None:
            """A rerun repairs a changelog written before the newline normalization.

            The release lane keeps the changelog a previous stamp wrote; the
            markdown gate (MD012) rejects its trailing blank line, so the rerun
            must rewrite it even though the release section already exists.
            """
            workspace = tmp_path / "workspace"
            changelog = (
                TestsFlextInfraReleaseHelpers.TestsChangelog.update_changelog_from_seed(
                    workspace,
                    f"# Changelog\n\n## {c.Tests.RELEASE_VERSION_TARGET} - "
                    f"2026-01-01\n\n"
                    f"- Release tag: `{c.Tests.RELEASE_TAG_TARGET}`\n\n"
                    f"Full notes: `docs/releases/{c.Tests.RELEASE_TAG_TARGET}.md`"
                    "\n\n\n",
                )
            )
            tm.that(changelog.count(f"## {c.Tests.RELEASE_VERSION_TARGET} - "), eq=1)
            tm.ok(changelog.endswith("\n"))
            tm.fail(changelog.endswith("\n\n"))

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_update_changelog_adds_default_header(tmp_path: Path) -> None:
            """Add the canonical header when an existing file lacks it."""
            workspace = tmp_path / "workspace"
            changelog = (
                TestsFlextInfraReleaseHelpers.TestsChangelog.update_changelog_from_seed(
                    workspace,
                    "Existing notes only\n",
                )
            )
            tm.that(changelog, starts=c.Tests.RELEASE_CHANGELOG_HEADER)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_update_changelog_missing_notes_returns_failure(tmp_path: Path) -> None:
            """Return a typed failure when source release notes are absent."""
            workspace = tmp_path / "workspace"

            result = u.Infra.update_changelog(
                workspace,
                c.Tests.RELEASE_VERSION_TARGET,
                c.Tests.RELEASE_TAG_TARGET,
                workspace / "missing-notes.md",
            )

            tm.fail(result)
            tm.that(result.error or "", has="changelog update failed")

    class TestsBuildArtifacts:
        """Successful artifact behavior."""

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_duplicate_project_selectors_build_once(tmp_path: Path) -> None:
            """Build each selected project once with strict modeled artifacts."""
            project_name = "flext-a"
            workspace = u.Tests.release_internal_workspace(tmp_path, project_name)

            result = u.Tests.run_release_main(
                workspace,
                "--phase",
                c.Tests.RELEASE_PHASE_BUILD,
                "--projects",
                project_name,
                "--projects",
                project_name,
                "--apply",
            )

            report = u.Tests.release_build_report(workspace)
            tm.that(result, eq=0)
            tm.that(report.total, eq=1)
            tm.that([record.project for record in report.records], eq=[project_name])
            record = report.records[0]
            tm.that(
                sorted(artifact.kind for artifact in record.artifacts),
                eq=["sdist", "wheel"],
            )
            for artifact in record.artifacts:
                artifact_path = Path(artifact.path)
                tm.ok(artifact_path.is_file())
                tm.that(len(artifact.sha256), eq=64)
                tm.that(
                    hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
                    eq=artifact.sha256,
                )
            staged_metadata = (
                u.Tests.release_report_dir(workspace, c.Tests.RELEASE_VERSION_BASE)
                / "metadata"
                / f"{project_name}-pyproject.toml"
            ).read_text(encoding="utf-8")
            # Siblings are pinned to the compatible range of the version their
            # own pyproject declares, never to this project's release version.
            tm.that(staged_metadata, has=f"flext-core~={c.Tests.RELEASE_VERSION_BASE}")
            tm.that(staged_metadata, has=f"flext-tests~={c.Tests.RELEASE_VERSION_BASE}")
            tm.that(staged_metadata, lacks="git+")
            tm.that(staged_metadata, lacks="[tool.uv")

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_repository_namespace_package_builds_into_wheel_and_sdist(
            tmp_path: Path,
        ) -> None:
            """Admit a declared repository namespace package in the built wheel."""
            project_name = "flext-a"
            workspace = u.Tests.release_internal_workspace(tmp_path, project_name)
            project = workspace / project_name
            pyproject = project / c.PYPROJECT_FILENAME
            pyproject.write_text(
                pyproject
                .read_text(encoding="utf-8")
                .replace(
                    'only-include = ["src/flext_a"]',
                    'only-include = ["infra", "src/flext_a"]',
                )
                .replace(
                    '"src/flext_a" = "flext_a"',
                    '"infra" = "infra"\n"src/flext_a" = "flext_a"',
                ),
                encoding="utf-8",
            )
            infra_dir = project / "infra"
            infra_dir.mkdir(parents=True, exist_ok=True)
            (infra_dir / "__init__.py").write_text("", encoding="utf-8")
            u.Tests.commit_git_changes(project, "declare infra namespace package")

            result = u.Tests.run_release_build(workspace, project_name)

            tm.that(result, eq=0)

    class TestsStrictModels:
        """Release report model boundary behavior."""

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_artifact_rejects_relative_path() -> None:
            """Reject a relative artifact path at the public model boundary."""
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                c.ValidationError
            ) as exc_info:
                m.Infra.BuildArtifact(
                    path="dist/flext_a-1.0.0-py3-none-any.whl",
                    kind="wheel",
                    sha256="a" * 64,
                )
            tm.that(exc_info.value.errors()[0]["type"], eq="string_pattern_mismatch")
            tm.that(exc_info.value.errors()[0]["loc"], eq=("path",))

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_build_record_accepts_negative_exit_and_rejects_string(
            tmp_path: Path,
        ) -> None:
            """Retain signal exits as strict integers without coercing strings."""
            record = m.Infra.BuildRecord(
                project="flext-a",
                path=str(tmp_path.resolve()),
                exit_code=-9,
                log=str((tmp_path / "build.log").resolve()),
                artifacts=(),
            )

            tm.that(record.exit_code, eq=-9)
            with flext_infra.FlextInfraTestRunner.nodes.raises(c.ValidationError):
                m.Infra.BuildRecord.model_validate({
                    "project": "flext-a",
                    "path": str(tmp_path.resolve()),
                    "exit_code": "-9",
                    "log": str((tmp_path / "build.log").resolve()),
                })

    class TestsArtifactPersistence:
        """Atomic immutable artifact-set behavior."""

        # Why (flext-oftik class): builds a real artifact twice (uv build); the
        # SSOT slow budget (flext_slow_timeout_seconds) owns its ceiling.
        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_collision_preserves_complete_existing_set(tmp_path: Path) -> None:
            """Fail on immutable collision without partial or temporary output."""
            project_name = "flext-a"
            workspace = u.Tests.release_internal_workspace(tmp_path, project_name)
            artifact_dir = u.Tests.release_artifact_dir(
                workspace,
                c.Tests.RELEASE_VERSION_BASE,
                project_name,
            )
            first_result = u.Tests.run_release_build(workspace, project_name)
            original_artifacts = {
                path.name: path.read_bytes() for path in artifact_dir.iterdir()
            }
            collided_artifact = min(artifact_dir.iterdir())
            collision_bytes = b"immutable collision\n"
            collided_artifact.write_bytes(collision_bytes)
            expected_artifacts = original_artifacts | {
                collided_artifact.name: collision_bytes,
            }

            second_result = u.Tests.run_release_build(workspace, project_name)

            current_artifacts = {
                path.name: path.read_bytes() for path in artifact_dir.iterdir()
            }
            build_log = u.Tests.release_build_log_text(workspace, project_name)
            tm.that(first_result, eq=0)
            tm.that(second_result, eq=1)
            tm.that(current_artifacts, eq=expected_artifacts)
            tm.that(build_log, has="immutable artifact collision")

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_unexpected_uv_output_is_rejected_without_artifacts(
            tmp_path: Path,
        ) -> None:
            """Reject a real Hatch build that emits a third output entry."""
            project_name = "flext-a"
            workspace = u.Tests.release_internal_workspace(tmp_path, project_name)
            project = workspace / project_name
            pyproject = project / c.PYPROJECT_FILENAME
            wheel_target = "[tool.hatch.build.targets.sdist]"
            pyproject.write_text(
                pyproject.read_text(encoding="utf-8").replace(
                    wheel_target,
                    "[tool.hatch.build.hooks.custom]\n"
                    'path = "src/flext_a/build_hook.py"\n\n'
                    f"{wheel_target}",
                ),
                encoding="utf-8",
            )
            (project / "src" / "flext_a" / "build_hook.py").write_text(
                "from pathlib import Path\n"
                "from hatchling.builders.hooks.plugin.interface import "
                "BuildHookInterface\n\n"
                "class CustomBuildHook(BuildHookInterface):\n"
                '    PLUGIN_NAME = "custom"\n\n'
                "    def finalize(self, version, build_data, artifact_path):\n"
                "        Path(self.directory, 'unexpected.txt').write_text("
                "'unexpected\\n', encoding='utf-8')\n",
                encoding="utf-8",
            )
            u.Tests.commit_git_changes(project, "emit unexpected build output")

            result = u.Tests.run_release_build(workspace, project_name)

            build_log = u.Tests.release_build_log_text(workspace, project_name)
            tm.that(result, eq=1)
            tm.that(build_log, has="uv build emitted unexpected output")
            tm.that(build_log, has="unexpected.txt")
            tm.that(
                u.Tests.release_artifact_dir(
                    workspace,
                    c.Tests.RELEASE_VERSION_BASE,
                    project_name,
                ).exists(),
                eq=False,
            )

    class TestsInternalLockedVersions:
        """The internal-versions map reads the runtime's elected lock."""

        @staticmethod
        def write_lock(workspace: Path, body: str) -> Path:
            """Write one uv.lock body at the public runtime's elected path.

            Returns:
                The resulting ``Path``.

            """
            lock = tm.ok(
                FlextInfraWorkspaceDetector.resolution_context(workspace)
            ).lock_path
            lock.parent.mkdir(parents=True, exist_ok=True)
            lock.write_text(body, encoding="utf-8")
            return lock

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_reads_internal_git_versions_and_skips_the_rest(tmp_path: Path) -> None:
            """Internal git entries seed the map; other names and sources do not."""
            u.Tests.initialize_git_repo(tmp_path)
            lock_body = """
[[package]]
name = "flext-api"
version = "0.12.0"
source = { git = "https://example/flext-api.git?rev=0.12.0-dev#df73a089" }

[[package]]
name = "flext-core"
version = "0.12.0"
source = { editable = "vendor/flext-core" }

[[package]]
name = "pyyaml"
version = "6.0.0"
source = { registry = "https://pypi.org/simple" }
"""
            TestsFlextInfraReleaseHelpers.TestsInternalLockedVersions.write_lock(
                tmp_path,
                lock_body,
            )

            result = FlextInfraReleaseRelease.internal_locked_versions(tmp_path)

            tm.ok(result, eq={"flext-api": "0.12.0"})

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_missing_lock_fails_loud(tmp_path: Path) -> None:
            """Release pins require the lock owned by dependency resolution."""
            u.Tests.initialize_git_repo(tmp_path)
            result = FlextInfraReleaseRelease.internal_locked_versions(tmp_path)

            tm.fail(result)
            tm.that(result.error or "", has=c.Infra.UV_LOCK_FILENAME)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_invalid_lock_fails_loud(tmp_path: Path) -> None:
            """A corrupt lock is a typed failure, never a silently empty map."""
            u.Tests.initialize_git_repo(tmp_path)
            TestsFlextInfraReleaseHelpers.TestsInternalLockedVersions.write_lock(
                tmp_path,
                "not [ valid toml",
            )

            result = FlextInfraReleaseRelease.internal_locked_versions(tmp_path)

            tm.fail(result)
            tm.that(result.error or "", has=c.Infra.UV_LOCK_FILENAME)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_invalid_package_preserves_validation_failure(tmp_path: Path) -> None:
            """A parseable lock with an invalid package is never partly consumed."""
            u.Tests.initialize_git_repo(tmp_path)
            TestsFlextInfraReleaseHelpers.TestsInternalLockedVersions.write_lock(
                tmp_path,
                '[[package]]\nname = "flext-api"\nversion = 1\nsource = {git = "repo"}',
            )

            with flext_infra.FlextInfraTestRunner.nodes.raises(c.ValidationError):
                FlextInfraReleaseRelease.internal_locked_versions(tmp_path)
