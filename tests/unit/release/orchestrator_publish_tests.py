"""Public release receipt validation using real builds and artifact bytes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from json import dumps
from pathlib import Path

import flext_infra
from flext_infra import config
from flext_infra.release import FlextInfraReleaseRelease
from tests import c, m, p, r, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraReleasePublish:
    """Behavior contract for the public release publish phase."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dry_run_verifies_the_receipt_without_effects(tmp_path: Path) -> None:
        """Receipt validation preserves the artifacts produced by a real build."""
        workspace, report = u.Tests.create_tagged_release_build(tmp_path)
        artifacts = {
            Path(artifact.path): Path(artifact.path).read_bytes()
            for record in report.records
            for artifact in record.artifacts
        }

        tm.that(u.Tests.run_release_main(workspace, "--phase", "publish"), eq=0)
        for path, content in artifacts.items():
            tm.that(path.read_bytes(), eq=content)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tampered_artifact_is_refused(tmp_path: Path) -> None:
        """An artifact whose bytes no longer match the receipt never leaves."""
        workspace, report = u.Tests.create_tagged_release_build(tmp_path)
        artifact = Path(report.records[0].artifacts[0].path)
        artifact.write_bytes(artifact.read_bytes() + b"\n")

        tm.that(
            u.Tests.run_release_main(workspace, "--phase", "publish", "--apply"),
            ne=0,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_member_sources_remain_bound_after_head_and_wip_advance(
        tmp_path: Path,
    ) -> None:
        """A workspace tag attests multiple independently versioned gitlinks."""
        workspace, report = u.Tests.create_tagged_release_build(
            tmp_path,
            projects=("flext-a", "flext-b"),
        )
        for record in report.records:
            project = Path(record.path)
            changed = project / "release-wip.txt"
            changed.write_text("committed after candidate\n", encoding="utf-8")
            u.Tests.commit_git_changes(project, "advance member after candidate")
            changed.write_text("uncommitted member WIP\n", encoding="utf-8")
        root_wip = workspace / "root-wip.txt"
        root_wip.write_text("committed after candidate\n", encoding="utf-8")
        u.Tests.commit_git_changes(workspace, "advance workspace after candidate")
        root_wip.write_text("uncommitted workspace WIP\n", encoding="utf-8")

        tm.that(u.Tests.run_release_main(workspace, "--phase", "publish"), eq=0)
        tm.that(root_wip.read_text(encoding="utf-8"), eq="uncommitted workspace WIP\n")
        for record in report.records:
            tm.that(
                (Path(record.path) / "release-wip.txt").read_text(encoding="utf-8"),
                eq="uncommitted member WIP\n",
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_retargeted_tag_refuses_receipt_before_remote_effects(
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Changing a candidate gitlink cannot publish an older member receipt."""
        workspace, report = u.Tests.create_tagged_release_build(tmp_path)
        record = report.records[0]
        project = Path(record.path)
        (project / "next.txt").write_text("next candidate\n", encoding="utf-8")
        u.Tests.commit_git_changes(project, "advance member")
        oid = u.Tests.git_capture(project, "rev-parse", "HEAD^{commit}").strip()
        u.Tests.git_bootstrap(
            workspace,
            ("update-index", "--cacheinfo", f"160000,{oid},{record.project}"),
        )
        u.Tests.git_bootstrap(workspace, ("commit", "-m", "advance candidate gitlink"))
        u.Tests.git_bootstrap(
            workspace,
            ("tag", "-f", c.Infra.TAG_FORMAT.format(version=report.version)),
        )

        tm.that(
            u.Tests.run_release_main(workspace, "--phase", "publish", "--apply"),
            ne=0,
        )
        output = capsys.readouterr()
        tm.that(output.out + output.err, has="release source commit differs from tag")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "digest", [None, "sha256:" + "a" * 64]
    )
    def test_native_asset_inventory_accepts_nullable_digest(digest: str | None) -> None:
        """GitHub's absent native digest remains explicit, not a verified hash."""
        inventory = m.Infra.GithubReleaseAssets.model_validate_json(
            dumps({
                "assets": [
                    {
                        "id": 1,
                        "name": "package.whl",
                        "state": "uploaded",
                        "digest": digest,
                    }
                ],
            })
        )
        tm.that(inventory.assets[0].digest, eq=digest)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_missing_receipt_is_refused(tmp_path: Path) -> None:
        """Publishing without a build receipt has nothing attested to upload."""
        workspace = u.Tests.create_release_workspace(tmp_path)

        tm.that(
            u.Tests.run_release_main(workspace, "--phase", "publish", "--apply"),
            ne=0,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_index_request_cannot_override_policy(
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """The public manual route rejects a forbidden destination before receipts."""
        workspace = u.Tests.create_release_workspace(tmp_path)
        tm.that(
            u.Tests.run_release_main(
                workspace,
                "--phase",
                "publish",
                "--apply",
                "--index",
            ),
            ne=0,
        )
        captured = capsys.readouterr()
        tm.that(
            "package index publication is disabled by release policy"
            in captured.out + captured.err,
            eq=not config.Infra.release.publish_index,
        )


class _RecordingReleaseForge:
    """Serve draft identities from a scripted sequence and record effects."""

    def __init__(
        self,
        identities: tuple[tuple[m.Infra.GithubReleaseIdentity, ...], ...],
        head: str,
    ) -> None:
        self._identities = list(identities)
        self._head = head
        self.created = 0
        self.release_reads = 0

    @staticmethod
    def release_forge_pr_title(root: Path, head: str) -> p.Result[str]:
        """A publish phase must never look up the plan title.

        Returns:
            A failed result for this unexpected operation.

        """
        _ = root, head
        return r[str].fail("Unexpected title lookup during publication")

    def release_forge_tag_commit(self, root: Path, tag: str) -> p.Result[str]:
        """Return the candidate commit the remote tag resolves to."""
        _ = root, tag
        return r[str].ok(self._head)

    def release_forge_releases(
        self,
        root: Path,
    ) -> p.Result[p.Infra.GithubReleaseInventory]:
        """Return the next scripted release inventory."""
        _ = root
        self.release_reads += 1
        releases = self._identities.pop(0) if self._identities else ()
        return r[m.Infra.GithubReleaseInventory].ok(
            m.Infra.GithubReleaseInventory(releases=releases),
        )

    @staticmethod
    def release_forge_assets(
        root: Path,
        release_id: int,
    ) -> p.Result[p.Infra.GithubReleaseAssets]:
        """Return a draft with no uploaded assets.

        Returns:
            An empty asset inventory.

        """
        _ = root, release_id
        return r[m.Infra.GithubReleaseAssets].ok(
            m.Infra.GithubReleaseAssets(assets=()),
        )

    @staticmethod
    def release_forge_download(
        root: Path,
        asset_id: int,
        destination: Path,
    ) -> p.Result[bool]:
        """Downloading is not exercised by an asset-free receipt.

        Returns:
            Success without writing.

        """
        _ = root, asset_id, destination
        return r[bool].ok(value=True)

    def release_forge_create_draft(
        self,
        root: Path,
        tag: str,
        title: str,
        notes: Path,
    ) -> p.Result[bool]:
        """Record the single draft creation.

        Returns:
            Success after the draft is recorded.

        """
        _ = root, tag, title, notes
        self.created += 1
        return r[bool].ok(value=True)

    @staticmethod
    def release_forge_upload(
        root: Path,
        release_id: int,
        paths: Sequence[str],
    ) -> p.Result[bool]:
        """Accept the upload of an asset-free receipt.

        Returns:
            Success without a remote effect.

        """
        _ = root, release_id, paths
        return r[bool].ok(value=True)

    @staticmethod
    def release_forge_publish(root: Path, tag: str, release_id: int) -> p.Result[bool]:
        """Publish the draft once its identity is observed.

        Returns:
            Success without a remote effect.

        """
        _ = root, tag, release_id
        return r[bool].ok(value=True)


def _publish_fixture(tmp_path: Path) -> tuple[Path, p.Infra.ReleasePhaseDispatchConfig]:
    """Return a tagged repository and its publish dispatch context."""
    repository = u.Tests.git_repository(tmp_path / "repository")
    tm.ok(
        u.Cli.run(
            [c.Infra.GIT, "tag", "-a", "v0.1.0", "-m", "v0.1.0"],
            m.Cli.RunRequest(cwd=repository),
        ).map(lambda _: True),
    )
    notes = repository / "docs" / "releases" / "v0.1.0.md"
    notes.parent.mkdir(parents=True)
    notes.write_text("# Release v0.1.0\n", encoding="utf-8")
    context = m.Infra.ReleasePhaseDispatchConfig(
        repository_root=repository,
        version=c.Tests.RELEASE_VERSION_BASE,
        tag="v0.1.0",
        phase=c.Infra.ReleasePhase.PUBLISH,
    )
    return repository, context


def _empty_build_report() -> p.Infra.BuildReport:
    """Return a receipt with no artifacts, enough to exercise the release flow."""
    return m.Infra.BuildReport.model_construct(
        version=c.Tests.RELEASE_VERSION_BASE,
        total=1,
        failures=0,
        records=(),
        dry_run=True,
        build_constraints_sha256="0" * 64,
        gitleaks_policy_sha256="0" * 64,
    )


class TestsFlextInfraReleaseDraftIdentity:
    """The publish phase re-reads a draft identity until GitHub reports it."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_draft_identity_is_re_read_until_github_reports_it(
        tmp_path: Path,
    ) -> None:
        """A draft visible after an initial miss is published exactly once."""
        repository, context = _publish_fixture(tmp_path)
        head = u.Tests.git_capture(repository, "rev-parse", "HEAD")
        draft = m.Infra.GithubReleaseIdentity(id=7, tag_name="v0.1.0", draft=True)
        forge = _RecordingReleaseForge(((), (), (draft,)), head)

        result = FlextInfraReleaseRelease.github_release(
            context,
            _empty_build_report(),
            forge,
        )

        tm.ok(result)
        tm.that(forge.created, eq=1)
        tm.that(forge.release_reads, eq=3)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_missing_draft_identity_exhausts_the_retry_budget(
        tmp_path: Path,
    ) -> None:
        """A draft GitHub never reports fails after the bounded re-read."""
        repository, context = _publish_fixture(tmp_path)
        head = u.Tests.git_capture(repository, "rev-parse", "HEAD")
        forge = _RecordingReleaseForge(((), (), (), (), (), ()), head)

        result = FlextInfraReleaseRelease.github_release(
            context,
            _empty_build_report(),
            forge,
        )

        tm.fail(result)
        tm.that(result.error or "", has="draft release was not created")
        tm.that(forge.created, eq=1)
        tm.that(forge.release_reads, eq=6)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("draft", [True, False])
    def test_existing_release_is_completed_without_a_new_draft(
        tmp_path: Path,
        *,
        draft: bool,
    ) -> None:
        """A release GitHub already reports is never re-created."""
        repository, context = _publish_fixture(tmp_path)
        head = u.Tests.git_capture(repository, "rev-parse", "HEAD")
        existing = m.Infra.GithubReleaseIdentity(id=7, tag_name="v0.1.0", draft=draft)
        forge = _RecordingReleaseForge(((existing,), (existing,)), head)

        result = FlextInfraReleaseRelease.github_release(
            context,
            _empty_build_report(),
            forge,
        )

        tm.ok(result)
        tm.that(forge.created, eq=0)
