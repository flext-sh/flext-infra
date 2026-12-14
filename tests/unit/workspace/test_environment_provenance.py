"""Behavior tests for fail-closed workspace editable provenance.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from json import dumps
from pathlib import Path
from sys import executable, getrecursionlimit
from tempfile import TemporaryDirectory

import flext_infra
from flext_infra import FlextInfraGitService, config
from flext_infra.workspace import (
    FlextInfraWorkspaceDetector,
    FlextInfraWorkspaceEnvironmentProvenance,
)
from tests import c, m, p, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class _LockedProvenanceFixture:
    """Build governed workspaces and installed metadata for provenance tests."""

    @staticmethod
    def _owned_environment(root: Path) -> Path:
        """Return the physical environment the checkout at ``root`` owns.

        A fixture checkout is its own runtime root, so the same owner that
        validation consults places installed metadata inside that environment.

        Returns:
            The checkout-owned environment directory.

        """
        return u.Infra.runtime_environment_dir(root, runtime_root=root)

    @staticmethod
    def _locked_root(tmp_path: Path) -> Path:
        """Return where ``_locked_workspace`` declares its workspace.

        Returns:
            The workspace root below ``tmp_path``.

        """
        return tmp_path / "workspace"

    @staticmethod
    def _lock_path(root: Path) -> Path:
        context = tm.ok(FlextInfraWorkspaceDetector.resolution_context(root))
        tm.ok(u.Cli.ensure_dir(context.lock_path.parent))
        return context.lock_path

    @staticmethod
    def _workspace(root: Path, distribution: str = "sample-member") -> Path:
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            "sample",
            beads=u.Tests.BeadsIdentity(
                workspace="sample-workspace",
                database="sample-database",
                issue_prefix="sample-prefix",
            ),
        )
        member = root / distribution
        u.Tests.WorktreeFixture.initialize_governed_project(
            member,
            distribution,
            beads=u.Tests.BeadsIdentity(
                workspace=f"{distribution}-workspace",
                database=f"{distribution}-database",
                issue_prefix=f"{distribution}-prefix",
            ),
            beads_owner=False,
        )
        u.Tests.WorktreeFixture.link_member_beads(
            member,
            root,
            workspace_name="sample-workspace",
            database="sample-database",
            issue_prefix="sample-prefix",
        )
        u.Tests.WorktreeFixture.write_gitmodules(root, (distribution,))
        return root

    @staticmethod
    def _installed_editable(
        site_packages: Path,
        distribution: str,
        *,
        direct_root: Path,
        source_root: Path,
        pth_content: str | None = None,
    ) -> None:
        site_packages.mkdir(parents=True)
        normalized = distribution.replace("-", "_")
        dist_info = site_packages / f"{normalized}-1.0.dist-info"
        dist_info.mkdir()
        pth_name = f"_editable_impl_{normalized}.pth"
        (site_packages / pth_name).write_text(
            f"{source_root}\n" if pth_content is None else pth_content,
            encoding="utf-8",
        )
        (dist_info / "METADATA").write_text(
            f"Metadata-Version: 2.4\nName: {distribution}\nVersion: 1.0\n",
            encoding="utf-8",
        )
        (dist_info / "direct_url.json").write_text(
            (f'{{"url":"{direct_root.as_uri()}","dir_info":{{"editable":true}}}}\n'),
            encoding="utf-8",
        )
        (dist_info / "RECORD").write_text(
            (
                f"{pth_name},,\n"
                f"{dist_info.name}/METADATA,,\n"
                f"{dist_info.name}/direct_url.json,,\n"
                f"{dist_info.name}/RECORD,,\n"
            ),
            encoding="utf-8",
        )

    def _locked_workspace(self, tmp_path: Path) -> Path:
        """Declare a virtual root and commit its member's exact native gitlink.

        Returns:
            The governed workspace root.

        """
        workspace = self._workspace(self._locked_root(tmp_path))
        member = workspace / "sample-member"
        # Package participation is the member's native build declaration, the
        # same backend production scaffolds; no workspace roster declares it.
        build = config.Infra.codegen.scaffold.build
        pyproject = member / c.PYPROJECT_FILENAME
        pyproject.write_text(
            "[build-system]\n"
            f"requires = {dumps(list(build.requirements))}\n"
            f"build-backend = {dumps(build.backend)}\n\n"
            + pyproject.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        u.Tests.commit_git_changes(member, "declare member ledger route")
        u.Tests.WorktreeFixture.attach_submodule(
            workspace,
            member,
            distribution="sample-member",
            relative_path="sample-member",
        )
        manifest = tm.ok(u.Infra.load_workspace_manifest(workspace))[0]
        repository = u.Tests.repository_ref(
            "sample-member",
            path=Path("sample-member"),
        ).model_copy(update={"checkout": c.Infra.CheckoutKind.SUBMODULE.value})
        declared = manifest.model_copy(
            update={
                "repository": manifest.repository.model_copy(update={"package": False}),
                "members": (repository,),
            },
        )
        tm.ok(
            u.Cli.yaml_dump(
                u.Infra.workspace_manifest_path(workspace),
                declared.model_dump(mode="json"),
            ),
        )
        lock = self._lock_path(workspace)
        relative = Path(os.path.relpath(member, lock.parent)).as_posix()
        lock.write_text(
            '[[package]]\nname = "sample-member"\nversion = "1.0"\n'
            f'source = {{ editable = "{relative}" }}\n',
            encoding="utf-8",
        )
        u.Tests.commit_git_changes(workspace, "declare locked workspace")
        return workspace

    def _locked_verdict(
        self,
        workspace: Path,
        *,
        direct_root: Path | None = None,
        source_root: Path | None = None,
        receipt: p.Infra.DirectUrlReceipt | None = None,
        pth_content: str | None = None,
    ) -> p.Result[int]:
        """Read real distribution metadata without changing the active environment.

        Returns:
            The public locked-provenance verdict.

        """
        member = workspace / "sample-member"
        owned = self._owned_environment(workspace)
        owned.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=owned) as temporary:
            site_packages = Path(temporary) / "site-packages"
            self._installed_editable(
                site_packages,
                "sample-member",
                direct_root=member if direct_root is None else direct_root,
                source_root=owned if source_root is None else source_root,
                pth_content=pth_content,
            )
            build_origin = (
                m.Infra.DirectUrlReceipt(
                    url=(member if direct_root is None else direct_root).as_uri(),
                    dir_info=m.Infra.DirectUrlDirectoryInfo(),
                )
                if receipt is None
                else receipt
            )
            direct_url = (
                site_packages / "sample_member-1.0.dist-info" / "direct_url.json"
            )
            direct_url.write_text(
                build_origin.model_dump_json(),
                encoding="utf-8",
            )
            return FlextInfraWorkspaceEnvironmentProvenance.validate_locked(
                workspace,
                metadata_paths=(str(site_packages),),
            )


class TestsFlextInfraWorkspaceEnvironmentProvenance(_LockedProvenanceFixture):
    """Validate real PEP 610 and distribution file metadata."""

    @staticmethod
    def _toolchain_identity(site_packages: Path, *, error: str | None = None) -> str:
        """Read real installed metadata in a fresh process's public search path.

        Returns:
            The fingerprint, or empty stdout after the expected refusal.

        """
        outcome = tm.ok(
            u.Cli.run(
                (
                    executable,
                    "-c",
                    (
                        "from flext_infra.workspace import "
                        "FlextInfraWorkspaceEnvironmentProvenance\n"
                        "print(FlextInfraWorkspaceEnvironmentProvenance"
                        ".installed_toolchain_identity())\n"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=site_packages.parent,
                    env={"PYTHONPATH": str(site_packages)},
                ),
            ),
        )
        u.Tests.record_dependency_command_output(outcome)
        tm.that(
            u.Cli.process_succeeded(outcome.outcome),
            eq=error is None,
            msg=outcome.stdout + outcome.stderr,
        )
        if error is not None:
            tm.that(outcome.stderr, has=f"ValueError: {error}")
            tm.that(outcome.stdout, eq="")
        return outcome.stdout.strip()

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_toolchain_identity_excludes_editable_checkout_paths(
        self,
        tmp_path: Path,
    ) -> None:
        """Two live checkouts of the same installed packages share one identity."""
        identities: list[str] = []
        for name in ("first-checkout", "second-checkout"):
            site_packages = tmp_path / name
            source = tmp_path / f"{name}-source"
            self._installed_editable(
                site_packages,
                "sample-member",
                direct_root=source,
                source_root=source,
            )
            identities.append(self._toolchain_identity(site_packages))
        tm.that(identities[0], eq=identities[1])

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("origin", "records", "reidentified"),
        (
            ("git", ("sample.py,sha256=AAAA,1\n",) * 2, True),
            (
                "directory",
                ("sample.py,sha256=AAAA,1\n", "sample.py,sha256=BBBB,1\n"),
                True,
            ),
            ("directory", ("sample.py,sha256=AAAA,1\n",) * 2, False),
            (
                "editable",
                ("sample.py,sha256=AAAA,1\n", None),
                False,
            ),
            (
                "registry",
                ("sample.py,sha256=AAAA,1\n", None),
                False,
            ),
            ("directory", (None,), None),
            ("directory", ("",), None),
        ),
        ids=(
            "git-revision",
            "local-rebuild",
            "local-unchanged",
            "editable",
            "registry",
            "missing-record",
            "empty-record",
        ),
    )
    def test_toolchain_identity_observes_native_installation_provenance(
        self,
        tmp_path: Path,
        origin: str,
        records: tuple[str | None, ...],
        *,
        reidentified: bool | None,
    ) -> None:
        """Native receipts identify same-version builds or refuse missing proof."""
        site_packages = tmp_path / "installed"
        self._installed_editable(
            site_packages,
            "sample-member",
            direct_root=tmp_path,
            source_root=tmp_path,
        )
        metadata = site_packages / "sample_member-1.0.dist-info"
        direct_url = metadata / c.Infra.DISTRIBUTION_DIRECT_URL_FILE
        if origin == "registry":
            direct_url.unlink()
        identities: list[str] = []
        for ordinal, record in enumerate(records):
            if origin != "registry":
                receipt = m.Infra.DirectUrlReceipt(
                    url=(
                        u.Tests.WorktreeFixture.governed_repository_url("sample-member")
                        if origin == "git"
                        else tmp_path.as_uri()
                    ),
                    vcs_info=(
                        m.Infra.DirectUrlVcsInfo(
                            vcs="git", commit_id=("a", "b")[ordinal] * 40
                        )
                        if origin == "git"
                        else None
                    ),
                    dir_info=(
                        None
                        if origin == "git"
                        else m.Infra.DirectUrlDirectoryInfo(
                            editable=origin == "editable"
                        )
                    ),
                )
                direct_url.write_text(receipt.model_dump_json(), encoding="utf-8")
            record_path = metadata / "RECORD"
            if record is None:
                record_path.unlink()
            else:
                record_path.write_text(record, encoding="utf-8")
            before = {
                path: path.read_bytes() if path.exists() else None
                for path in (metadata / "METADATA", direct_url, record_path)
            }
            identities.append(
                self._toolchain_identity(
                    site_packages,
                    error=(
                        "installed local distribution requires a nonempty RECORD "
                        "for toolchain identity: sample-member"
                        if reidentified is None
                        else None
                    ),
                )
            )
            tm.that(
                {path: path.read_bytes() if path.exists() else None for path in before},
                eq=before,
            )
        if reidentified is not None:
            tm.that(identities[0] != identities[1], eq=reidentified)

    @staticmethod
    def pytest_generate_tests(metafunc: t.Tests.Metafunc) -> None:
        """Derive independent runtime probes from the real typed topology."""
        if "live_repository" not in metafunc.fixturenames:
            return
        runtime = tm.ok(
            u.Infra.git_repository_root(
                m.Infra.GitRepoRequest(repo_root=Path(__file__).parent),
            ),
        ).repository_root
        workspace = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(runtime))
        repositories = tuple(
            repository
            for repository in (workspace.repository, *workspace.subprojects)
            if repository.package and repository.editable
        )
        metafunc.parametrize(
            "live_repository",
            repositories,
            ids=tuple(repository.distribution for repository in repositories),
        )

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def ci_mode() -> bool:
        """Read the hosted-runner contract used by the public consumer.

        Returns:
            Whether this test invocation selects locked CI provenance.

        """
        return (
            u.Infra.env_value(c.Infra.ENV_VAR_GITHUB_ACTIONS).strip()
            == c.ParserBooleanToken.TRUE
        )

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def site_packages(
        tmp_path: Path,
    ) -> Path:
        """Isolate metadata inside the locked workspace's owned environment.

        Returns:
            The metadata directory within the workspace environment.

        """
        owned = TestsFlextInfraWorkspaceEnvironmentProvenance._owned_environment(
            TestsFlextInfraWorkspaceEnvironmentProvenance._locked_root(tmp_path),
        )
        return owned / "site-packages"

    def _stale_checkout(self, tmp_path: Path) -> tuple[Path, Path, Path]:
        """Create the governed workspace, its member, and one stale checkout tree.

        Returns:
            The resulting ``tuple[Path, Path, Path]``.

        """
        workspace = self._locked_workspace(tmp_path)
        member = workspace / "sample-member"
        stale = tmp_path / "stale" / "sample-member"
        (stale / "src").mkdir(parents=True)
        return workspace, member, stale

    @staticmethod
    def _provenance_failure(workspace: Path, site_packages: Path) -> str:
        """Validate provenance once and return its typed failure message.

        Returns:
            The resulting ``str``.

        """
        result = FlextInfraWorkspaceEnvironmentProvenance.validate(
            workspace,
            metadata_paths=(str(site_packages),),
        )
        return tm.fail(result)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_accepts_exact_live_editable(
        self,
        tmp_path: Path,
        site_packages: Path,
        *,
        ci_mode: bool,
    ) -> None:
        """Accept one exact PEP 610 editable installed from the live member."""
        workspace = self._locked_workspace(tmp_path)
        member = workspace / "sample-member"
        self._installed_editable(
            site_packages,
            "sample-member",
            direct_root=member,
            source_root=member / "src",
        )

        result = FlextInfraWorkspaceEnvironmentProvenance.validate(
            workspace,
            metadata_paths=(str(site_packages),),
        )

        if ci_mode:
            tm.that(tm.fail(result), has="CI dependency is editable")
        else:
            tm.ok(result, eq=1)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_member_eligibility_reads_installed_editable_independently_of_ci(
        self,
        tmp_path: Path,
        site_packages: Path,
    ) -> None:
        """Changing the invocation context never changes a live source election."""
        workspace = self._locked_workspace(tmp_path)
        member = workspace / "sample-member"
        self._installed_editable(
            site_packages,
            "sample-member",
            direct_root=member,
            source_root=member / "src",
        )
        ci = config.Infra.codegen.make.ci
        for token in ("", ci.value):
            with u.Tests.env_vars_context(env_vars={ci.variable: token}):
                selected = tm.ok(
                    FlextInfraWorkspaceEnvironmentProvenance.editable_members(
                        workspace,
                        metadata_paths=(str(site_packages),),
                    ),
                )
            tm.that(tuple(item.path for item in selected), eq=(Path("sample-member"),))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_frozen_member_remains_a_library_when_its_checkout_is_present(
        self,
        tmp_path: Path,
        site_packages: Path,
    ) -> None:
        """A native noneditable PEP 610 receipt authorizes no member mutation."""
        workspace = self._locked_workspace(tmp_path)
        member = workspace / "sample-member"
        self._installed_editable(
            site_packages,
            "sample-member",
            direct_root=member,
            source_root=member / "src",
        )
        direct_url = site_packages / "sample_member-1.0.dist-info/direct_url.json"
        receipt = m.Infra.DirectUrlReceipt.model_validate_json(direct_url.read_bytes())
        tm.ok(receipt.dir_info is not None)
        if receipt.dir_info is not None:
            frozen = receipt.model_copy(
                update={
                    "dir_info": receipt.dir_info.model_copy(update={"editable": False}),
                },
            )
            direct_url.write_text(frozen.model_dump_json(), encoding=c.DEFAULT_ENCODING)
        selected = tm.ok(
            FlextInfraWorkspaceEnvironmentProvenance.editable_members(
                workspace,
                metadata_paths=(str(site_packages),),
            ),
        )
        tm.that(selected, empty=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_rejects_stale_direct_url(
        self,
        tmp_path: Path,
        site_packages: Path,
        *,
        ci_mode: bool,
    ) -> None:
        """Reject an editable whose direct URL targets an obsolete checkout."""
        workspace, member, stale = self._stale_checkout(tmp_path)
        self._installed_editable(
            site_packages,
            "sample-member",
            direct_root=stale,
            source_root=member / "src",
        )
        error = self._provenance_failure(workspace, site_packages)
        if ci_mode:
            tm.that(error, has="CI dependency is editable")
        else:
            tm.that(error, has="direct_url mismatch")
            tm.that(error, has=f"expected={member}")
            tm.that(error, has=f"actual={stale.as_uri()}")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_rejects_stale_pth_source(
        self,
        tmp_path: Path,
        site_packages: Path,
        *,
        ci_mode: bool,
    ) -> None:
        """Reject an editable path file that exposes an obsolete source tree."""
        workspace, member, stale = self._stale_checkout(tmp_path)
        self._installed_editable(
            site_packages,
            "sample-member",
            direct_root=member,
            source_root=stale / "src",
        )
        error = self._provenance_failure(workspace, site_packages)
        if ci_mode:
            tm.that(error, has="CI dependency is editable")
        else:
            tm.that(error, has="pth mismatch")
            tm.that(error, has=f"expected_root={member}")
            tm.that(error, has=f"actual={stale / 'src'}")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_rejects_missing_distribution(
        self,
        tmp_path: Path,
        site_packages: Path,
    ) -> None:
        """Fail loud when a declared editable distribution is not installed."""
        workspace = self._locked_workspace(tmp_path)
        site_packages.mkdir(parents=True)

        error = self._provenance_failure(workspace, site_packages)
        tm.that(error, has="distribution")
        tm.that(error, has="sample-member")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("root_name", "branch"),
        [("candidate one", "integration/alpha"), ("candidate-two", "release/beta")],
    )
    def test_locked_accepts_declared_workspace_gitlink(
        self,
        tmp_path: Path,
        root_name: str,
        branch: str,
    ) -> None:
        """A noneditable local build retains its declared immutable gitlink proof."""
        workspace = self._locked_workspace(tmp_path / root_name)
        u.Tests.git_run(workspace / "sample-member", "checkout", "-b", branch)
        tm.ok(self._locked_verdict(workspace), eq=1)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "surface", ["direct_url", "pth"]
    )
    def test_locked_rejects_stale_build_identity(
        self,
        tmp_path: Path,
        surface: str,
    ) -> None:
        """The locked-local build retains origin and environment path confinement."""
        workspace = self._locked_workspace(tmp_path)
        stale = tmp_path / "stale"
        stale.mkdir()
        result = self._locked_verdict(
            workspace,
            direct_root=stale if surface == "direct_url" else None,
            source_root=stale if surface == "pth" else None,
        )
        diagnostic = (
            "direct_url mismatch"
            if surface == "direct_url"
            else "CI artifact exposes an external source path"
        )
        tm.that(tm.fail(result), has=diagnostic)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "defect",
        ["editable", "missing_directory", "vcs", "remote", "relative"],
    )
    def test_locked_rejects_invalid_workspace_build_receipt(
        self,
        tmp_path: Path,
        defect: str,
    ) -> None:
        """A declared member cannot authorize editable or fabricated build metadata."""
        workspace = self._locked_workspace(tmp_path)
        member = workspace / "sample-member"
        identity = tm.ok(
            u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=member)),
        )
        receipt = m.Infra.DirectUrlReceipt(
            url=(
                u.Tests.WorktreeFixture.governed_repository_url("sample-member")
                if defect == "remote"
                else "file:sample-member"
                if defect == "relative"
                else member.as_uri()
            ),
            dir_info=(
                None
                if defect == "missing_directory"
                else m.Infra.DirectUrlDirectoryInfo(editable=defect == "editable")
            ),
            vcs_info=(
                m.Infra.DirectUrlVcsInfo(
                    vcs="git", commit_id=tm.not_none(identity.head_oid)
                )
                if defect == "vcs"
                else None
            ),
        )
        result = self._locked_verdict(workspace, receipt=receipt)
        tm.that(
            tm.fail(result),
            has=(
                "editable provenance pth mismatch"
                if defect == "editable"
                else "direct_url mismatch"
            ),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_locked_accepts_declared_noneditable_directory(
        self,
        tmp_path: Path,
    ) -> None:
        """Directory locks require the same declaration and committed Git identity."""
        workspace = self._locked_workspace(tmp_path)
        manifest = tm.ok(u.Infra.load_workspace_manifest(workspace))[0]
        declared = manifest.model_copy(
            update={
                "members": (
                    manifest.members[0].model_copy(update={"editable": False}),
                ),
            },
        )
        tm.ok(
            u.Cli.yaml_dump(
                u.Infra.workspace_manifest_path(workspace),
                declared.model_dump(mode="json"),
            ),
        )
        lock = self._lock_path(workspace)
        lock.write_text(
            lock.read_text(encoding="utf-8").replace("editable =", "directory ="),
            encoding="utf-8",
        )
        u.Tests.commit_git_changes(workspace, "declare noneditable local source")
        tm.ok(self._locked_verdict(workspace), eq=len(declared.members))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_locked_accepts_standalone_root_build(
        self,
        tmp_path: Path,
    ) -> None:
        """A standalone root authenticates its own noneditable build of the checkout."""
        root = tmp_path / "standalone"
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            "sample-root",
            beads=u.Tests.BeadsIdentity(
                workspace="sample-root-workspace",
                database="sample-root-database",
                issue_prefix="sample-root-prefix",
            ),
        )
        manifest = tm.ok(u.Infra.load_workspace_manifest(root))[0]
        tm.ok(
            u.Cli.yaml_dump(
                u.Infra.workspace_manifest_path(root),
                manifest.model_copy(
                    update={
                        "repository": manifest.repository.model_copy(
                            update={"editable": True},
                        ),
                    },
                ).model_dump(mode="json"),
            ),
        )
        lock = self._lock_path(root)
        relative = Path(os.path.relpath(root, lock.parent)).as_posix()
        lock.write_text(
            '[[package]]\nname = "sample-root"\nversion = "1.0"\n'
            f'source = {{ editable = "{relative}" }}\n',
            encoding="utf-8",
        )
        u.Tests.commit_git_changes(root, "declare standalone root lock")
        owned = self._owned_environment(root)
        owned.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=owned) as temporary:
            site_packages = Path(temporary) / "site-packages"
            self._installed_editable(
                site_packages,
                "sample-root",
                direct_root=root,
                source_root=owned,
            )
            (
                site_packages / "sample_root-1.0.dist-info" / "direct_url.json"
            ).write_text(
                m.Infra.DirectUrlReceipt(
                    url=root.as_uri(),
                    dir_info=m.Infra.DirectUrlDirectoryInfo(),
                ).model_dump_json(),
                encoding="utf-8",
            )
            tm.ok(
                FlextInfraWorkspaceEnvironmentProvenance.validate_locked(
                    root,
                    metadata_paths=(str(site_packages),),
                ),
                eq=1,
            )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_locked_provenance_keeps_independent_git_changes(
        self,
        tmp_path: Path,
    ) -> None:
        """Installation provenance accepts and preserves independent Git work."""
        workspace = self._locked_workspace(tmp_path)
        member = workspace / "sample-member"
        unrelated = member / "independent-note.txt"
        tm.ok(u.Cli.atomic_write_text_file(unrelated, "independent change\n"))
        manifest = tm.ok(u.Infra.load_workspace_manifest(workspace))[0]
        tm.ok(self._locked_verdict(workspace), eq=len(manifest.members))
        report = tm.ok(FlextInfraGitService(repository_root=member).execute())
        tm.that(report.dirty, eq=True)
        tm.that(report.porcelain, has=unrelated.name)
        tm.that(unrelated.read_text(encoding="utf-8"), eq="independent change\n")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("defect", "diagnostic"),
        [
            ("lock_path", "locked workspace source differs"),
            ("origin", "subproject origin differs from its .gitmodules URL"),
            ("head", "workspace checkout differs from locked gitlink"),
            ("gitlink", "governed gitlink is absent"),
            ("staged_gitlink", "workspace checkout differs from locked gitlink"),
        ],
    )
    def test_locked_rejects_unproven_local_source(
        self,
        tmp_path: Path,
        defect: str,
        diagnostic: str,
    ) -> None:
        """A local source cannot replace declared checkout and revision provenance."""
        workspace = self._locked_workspace(tmp_path)
        member = workspace / "sample-member"
        if defect == "lock_path":
            lock = self._lock_path(workspace)
            relative = Path(os.path.relpath(member, lock.parent)).as_posix()
            lock.write_text(
                lock.read_text(encoding="utf-8").replace(
                    f'editable = "{relative}"',
                    'editable = "elsewhere"',
                ),
                encoding="utf-8",
            )
        elif defect == "origin":
            u.Tests.git_run(
                member,
                "remote",
                "set-url",
                "origin",
                u.Tests.WorktreeFixture.governed_repository_url("different-provider"),
            )
        elif defect == "head":
            (member / "changed.txt").write_text("changed\n", encoding="utf-8")
            u.Tests.commit_git_changes(member, "advance member without gitlink")
        elif defect == "gitlink":
            u.Tests.git_run(
                workspace,
                "update-index",
                "--force-remove",
                "sample-member",
            )
        elif defect == "staged_gitlink":
            root_identity = tm.ok(
                u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=workspace)),
            )
            tm.ok(
                u.Infra.git_update_index_gitlink(
                    m.Infra.GitUpdateIndexGitlinkRequest(
                        repo_root=workspace,
                        oid=tm.not_none(root_identity.head_oid),
                        relative_path="sample-member",
                    ),
                ),
            )
        # Checkout identity and gitlink proof gate immutable CI builds only.
        ci = config.Infra.codegen.make.ci
        with u.Tests.env_vars_context(env_vars={ci.variable: ci.value}):
            tm.that(tm.fail(self._locked_verdict(workspace)), has=diagnostic)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "defect",
        ["none", "revision", "remote", "vcs", "editable", "missing"],
    )
    def test_locked_external_git_keeps_exact_revision(
        self,
        tmp_path: Path,
        defect: str,
    ) -> None:
        """An external noneditable provider still requires its locked Git receipt."""
        workspace = self._locked_workspace(tmp_path)
        manifest = tm.ok(u.Infra.load_workspace_manifest(workspace))[0]
        tm.ok(
            u.Cli.yaml_dump(
                u.Infra.workspace_manifest_path(workspace),
                manifest.model_copy(update={"members": ()}).model_dump(mode="json"),
            ),
        )
        identity = tm.ok(
            u.Infra.git_identity(
                m.Infra.GitRepoRequest(repo_root=workspace / "sample-member"),
            ),
        )
        url = u.Tests.WorktreeFixture.governed_repository_url("sample-member")
        self._lock_path(workspace).write_text(
            '[[package]]\nname = "sample-member"\nversion = "1.0"\n'
            f'source = {{ git = "{url}#{identity.head_oid}" }}\n',
            encoding="utf-8",
        )
        owned = self._owned_environment(workspace)
        owned.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=owned) as temporary:
            site_packages = Path(temporary) / "site-packages"
            self._installed_editable(
                site_packages,
                "sample-member",
                direct_root=workspace / "sample-member",
                source_root=owned,
            )
            receipt = m.Infra.DirectUrlReceipt(
                url=(
                    u.Tests.WorktreeFixture.governed_repository_url(
                        "different-provider",
                    )
                    if defect == "remote"
                    else url
                ),
                dir_info=(
                    m.Infra.DirectUrlDirectoryInfo(editable=True)
                    if defect == "editable"
                    else None
                ),
                vcs_info=m.Infra.DirectUrlVcsInfo(
                    vcs="hg" if defect == "vcs" else "git",
                    commit_id=(
                        c.ParserBooleanToken.ZERO * len(tm.not_none(identity.head_oid))
                        if defect == "revision"
                        else tm.not_none(identity.head_oid)
                    ),
                ),
            )
            direct_url = (
                site_packages / "sample_member-1.0.dist-info" / "direct_url.json"
            )
            if defect == "missing":
                direct_url.unlink()
            else:
                direct_url.write_text(
                    dumps(receipt.model_dump(mode="json")),
                    encoding="utf-8",
                )
            result = FlextInfraWorkspaceEnvironmentProvenance.validate_locked(
                workspace,
                metadata_paths=(str(site_packages),),
            )
        if defect == "none":
            tm.ok(result, eq=1)
        else:
            diagnostic = (
                "CI dependency is editable"
                if defect == "editable"
                else "lacks PEP 610 provenance"
                if defect == "missing"
                else "origin differs from committed lock"
            )
            tm.that(tm.fail(result), has=diagnostic)


class TestsFlextInfraWorkspaceLockedPathHooks(_LockedProvenanceFixture):
    """Validate path-hook confinement through the public locked provenance API."""

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "route", ["absolute", "relative", "symlink"]
    )
    def test_locked_classifies_external_aliases_by_physical_destination(
        self,
        tmp_path: Path,
        route: str,
    ) -> None:
        """Admit external aliases only when they resolve into the environment."""
        workspace = self._locked_workspace(tmp_path)
        owned = self._owned_environment(workspace)
        owned.mkdir(parents=True, exist_ok=True)
        outside = owned.parent / "outside"
        outside.mkdir()
        returning = outside / "returning"
        if route == "symlink":
            link = owned / "external-link"
            link.symlink_to(outside, target_is_directory=True)
            source = link / returning.name
        elif route == "relative":
            source = Path("../../..") / outside.name / returning.name
        else:
            source = returning
        for present in (False, True):
            if present:
                returning.symlink_to(owned, target_is_directory=True)
            verdict = self._locked_verdict(workspace, source_root=source)
            if present:
                tm.ok(verdict, eq=1)
            else:
                tm.that(
                    tm.fail(verdict),
                    has="CI artifact exposes an external source path",
                )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "route", ["absolute", "relative", "parent_after_link"]
    )
    def test_locked_accepts_environment_owned_pth_aliases(
        self,
        tmp_path: Path,
        route: str,
    ) -> None:
        """Internal aliases retain native .pth lexical normalization."""
        workspace = self._locked_workspace(tmp_path)
        owned = self._owned_environment(workspace)
        target = owned / "first" / "second"
        target.mkdir(parents=True)
        link = owned / "internal-link"
        link.symlink_to(target, target_is_directory=True)
        source = (
            Path("../..") / link.name
            if route == "relative"
            else link / ".." / "first"
            if route == "parent_after_link"
            else link
        )
        tm.ok(self._locked_verdict(workspace, source_root=source), eq=1)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "repeat_target", [False, True]
    )
    def test_locked_accepts_long_acyclic_pth_alias_graph(
        self, tmp_path: Path, *, repeat_target: bool
    ) -> None:
        """Owned aliases share resolved targets without growing the Python stack."""
        workspace = self._locked_workspace(tmp_path)
        owned = self._owned_environment(workspace)
        owned.mkdir(parents=True, exist_ok=True)
        source = owned
        for index in range(getrecursionlimit() + 1):
            link = owned / f"alias-{index}"
            target = (
                Path(source.name) / source.name
                if repeat_target and source != owned
                else source
            )
            link.symlink_to(target, target_is_directory=True)
            source = link
        tm.ok(self._locked_verdict(workspace, source_root=source), eq=1)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "route", ["cycle", "parent_after_link"]
    )
    def test_locked_rejects_pth_link_cycles_and_parent_escape(
        self,
        tmp_path: Path,
        route: str,
    ) -> None:
        """A cycle or a lexical escape cannot prove environment ownership."""
        workspace = self._locked_workspace(tmp_path)
        owned = self._owned_environment(workspace)
        owned.mkdir(parents=True, exist_ok=True)
        link = owned / "link"
        if route == "cycle":
            other = owned / "other"
            link.symlink_to(other.name, target_is_directory=True)
            other.symlink_to(link.name, target_is_directory=True)
            source = link
        else:
            link.symlink_to(owned, target_is_directory=True)
            source = link / ".." / ".." / "outside"
        tm.that(
            tm.fail(self._locked_verdict(workspace, source_root=source)),
            has="CI artifact exposes an external source path",
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_locked_preserves_pth_non_path_lines(
        self, tmp_path: Path, fixture_tree: p.Tests.FixtureTree
    ) -> None:
        """Comments, blank lines and executable hooks keep their native .pth role."""
        workspace = self._locked_workspace(tmp_path)
        tm.ok(
            self._locked_verdict(
                workspace,
                pth_content=(
                    fixture_tree("environment-pth-paths") / "hooks.pth"
                ).read_text(encoding="utf-8")
                + "../..\n",
            ),
            eq=1,
        )
