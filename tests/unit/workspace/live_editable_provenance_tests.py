"""Real editable imports retain their physical origin while member HEAD advances.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli, config
from flext_infra.workspace import (
    FlextInfraBindingService,
    FlextInfraWorkspaceDetector,
    FlextInfraWorkspaceFlextEditable,
)
from tests import c, m, p, t, tm, u
from tests.unit.codegen.test_make_bootstrap_publication import (
    TestsMakeBootstrapPublication as _BootstrapWorkspace,
)

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsLiveEditableProvenance:
    """Local editable provenance authenticates the live checkout independently."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture(scope="session")
    @staticmethod
    def editable_session_runtime(
        tmp_path_factory: t.Tests.TempPathFactory,
        scratch_root: Path,
    ) -> Iterator[p.Tests.SessionRuntime]:
        """Own the physical editable workspace for this worker session.

        Yields:
            The runtime that restores each case's sources, Git and environment.

        """
        runtime = u.Tests.SessionRuntime(
            tmp_path_factory.mktemp("live-editable"), storage=scratch_root
        )
        try:
            yield runtime
        finally:
            runtime.close()

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def editable_workspace(
        editable_session_runtime: p.Tests.SessionRuntime,
    ) -> Iterator[tuple[Path, tuple[Path, ...]]]:
        """Lease one native installation at its authenticated stable source path.

        Yields:
            The isolated workspace root and its declared members.

        """
        with editable_session_runtime.lease(
            TestsLiveEditableProvenance._workspace, mutable_environment=True
        ) as root:
            spec = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))
            yield root, tuple(root / member.path for member in spec.subprojects)

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def selected_workspace(
        editable_workspace: tuple[Path, tuple[Path, ...]],
    ) -> tuple[Path, tuple[Path, ...]]:
        """Prepare the real selected installation consumed by mutation scenarios.

        Returns:
            The workspace with its successfully published selection receipt.

        """
        root, _ = editable_workspace
        baseline = TestsLiveEditableProvenance._verify(root)
        tm.that(u.Cli.process_succeeded(baseline.outcome), eq=True, msg=baseline.stderr)
        tm.that(TestsLiveEditableProvenance._select(root), eq=0)
        return editable_workspace

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def selected_probe_workspace(
        selected_workspace: tuple[Path, tuple[Path, ...]],
    ) -> tuple[Path, Path, Path, str]:
        """Prepare a real refreshed module before testing failed-build recovery.

        Returns:
            The workspace, member, installed probe path and expected probe value.

        """
        root, members = selected_workspace
        member = members[0]
        module, value = TestsLiveEditableProvenance._probe(member)
        tm.that(TestsLiveEditableProvenance._select(root), eq=0)
        return root, member, module, value

    @staticmethod
    def _probe(member: Path) -> tuple[Path, str]:
        package = u.Infra.project_package_name(member)
        module = member / "src" / package / "live_probe.py"
        value = "strict-membership-source"
        module.write_text(f"LIVE_VALUE = {value!r}\n", encoding=c.DEFAULT_ENCODING)
        excluded = member / "excluded_source"
        excluded.mkdir()
        (excluded / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        return module, value

    @staticmethod
    def _workspace(parent: Path) -> Path:
        workspace, members = _BootstrapWorkspace.workspace(parent)
        u.Tests.git_run(workspace, "submodule", "absorbgitdirs")
        manifest = workspace / c.PYPROJECT_FILENAME
        document = u.Tests.toml_doc(manifest.read_text(encoding=c.DEFAULT_ENCODING))
        document["build-system"] = {
            "requires": ["setuptools"],
            "build-backend": "setuptools.build_meta",
        }
        tool = u.Cli.toml_ensure_table(document, "tool")
        setuptools = u.Cli.toml_ensure_table(tool, "setuptools")
        packages = u.Cli.toml_ensure_table(setuptools, "packages")
        find = u.Cli.toml_ensure_table(packages, "find")
        find["where"] = ["src"]
        uv_workspace = u.Cli.toml_ensure_table(
            u.Cli.toml_ensure_table(tool, "uv"), "workspace"
        )
        uv_workspace["members"] = [
            member.relative_to(workspace).as_posix() for member in members
        ]
        tm.ok(u.Cli.atomic_write_text_file(manifest, u.Cli.toml_dumps(document)))
        u.Tests.git_run(workspace, "add", c.PYPROJECT_FILENAME)
        u.Tests.git_run(
            workspace,
            "commit",
            "-qm",
            "declare real editable workspace build",
        )
        uv = u.Tests.managed_uv()
        # This integration fixture owns its full installed graph; recreate the
        # bootstrap environment so no generator-runtime path hook survives sync.
        for command in (
            (
                uv,
                "venv",
                "--clear",
                "--python",
                sys.executable,
                str(u.Infra.runtime_environment_dir(workspace)),
            ),
            (
                uv,
                "sync",
                "--all-packages",
                "--link-mode",
                config.Infra.codegen.toolchain.uv_link_mode,
            ),
        ):
            tm.ok(
                u.Cli.run(
                    command,
                    m.Cli.RunRequest(
                        cwd=workspace,
                        output=c.Cli.ProcessOutputMode.INHERIT,
                        remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                    ),
                ).map(lambda _: True),
            )
        return workspace

    @staticmethod
    def _verify(root: Path) -> p.Cli.CommandOutput:
        outcome = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    c.Infra.CLI_GROUP_WORKSPACE,
                    "verify-environment",
                    "--repository-root",
                    str(root),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=root,
                    env={c.Infra.ENV_VAR_GITHUB_ACTIONS: ""},
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            ),
        )
        u.Cli.emit_raw(outcome.stdout)
        u.Cli.emit_raw(outcome.stderr)
        return outcome

    @staticmethod
    def _import(root: Path, member: Path, expected: str) -> None:
        package = f"{u.Infra.project_package_name(member)}.live_probe"
        observation = tm.ok(
            u.Cli.run(
                (
                    str(u.Infra.runtime_python(root)),
                    "-I",
                    "-c",
                    (
                        "import importlib,pathlib,sys; "
                        "module=importlib.import_module(sys.argv[1]); "
                        "print(module.LIVE_VALUE); "
                        "print(pathlib.Path(module.__file__).resolve())"
                    ),
                    package,
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=root,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(observation.outcome),
            eq=True,
            msg=observation.stdout + observation.stderr,
        )
        lines = observation.stdout.splitlines()
        tm.that(lines[0], eq=expected)
        tm.ok(Path(lines[1]).is_relative_to(member.resolve()))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_live_member_commit_does_not_invalidate_correct_editable_origin(
        self,
        editable_workspace: tuple[Path, tuple[Path, ...]],
    ) -> None:
        """The installed editable imports new committed code.

        The import succeeds before the superproject promotes the member gitlink.
        """
        root, members = editable_workspace
        member = members[0]
        package = u.Infra.project_package_name(member)
        module = member / "src" / package / "live_probe.py"
        before = self._verify(root)
        tm.that(u.Cli.process_succeeded(before.outcome), eq=True, msg=before.stderr)
        gitlink_before = u.Tests.git_capture(
            root,
            "rev-parse",
            f"{c.Infra.GIT_HEAD}:{member.relative_to(root).as_posix()}",
        ).strip()
        index_before = u.Tests.git_capture(
            root,
            "ls-files",
            "--stage",
            "--",
            member.relative_to(root).as_posix(),
        )
        value = "live-member-next-commit"
        module.write_text(f"LIVE_VALUE = {value!r}\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.commit_git_changes(member, "advance live editable code")
        member_head = u.Tests.git_capture(member, "rev-parse", c.Infra.GIT_HEAD).strip()
        tm.fail(member_head == gitlink_before)
        self._import(root, member, value)
        tm.that(
            u.Tests.git_capture(
                root,
                "rev-parse",
                f"{c.Infra.GIT_HEAD}:{member.relative_to(root).as_posix()}",
            ).strip(),
            eq=gitlink_before,
        )
        tm.that(
            u.Tests.git_capture(
                root,
                "ls-files",
                "--stage",
                "--",
                member.relative_to(root).as_posix(),
            ),
            eq=index_before,
        )
        after = self._verify(root)
        tm.that(
            u.Cli.process_succeeded(after.outcome),
            eq=True,
            msg=after.stdout + after.stderr,
        )

    @staticmethod
    def _select(root: Path) -> int:
        """Run the public editable selection against the real workspace.

        Returns:
            The unchanged exit code from the public selection command.

        """
        return FlextInfraCli.infra_main([
            "workspace",
            c.Infra.FLEXT_EDITABLE_ROUTE_NAME,
            "--repository-root",
            str(root),
            "--flext-root",
            str(root),
        ])

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_selection_admits_installed_sources(
        self,
        editable_workspace: tuple[Path, tuple[Path, ...]],
    ) -> None:
        """Native selection publishes sources with verified installed provenance."""
        root, _ = editable_workspace
        tm.that(self._select(root), eq=0)
        tm.ok(
            FlextInfraWorkspaceFlextEditable.admitted_sources(
                root, verify_installation=True
            )
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_strict_selection_refreshes_membership(
        self,
        selected_workspace: tuple[Path, tuple[Path, ...]],
    ) -> None:
        """Native selection refreshes strict links for newly added source files."""
        root, members = selected_workspace
        member = members[0]
        _, value = self._probe(member)
        tm.that(self._select(root), eq=0)
        self._import(root, member, value)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_strict_selection_preserves_install_through_failure_and_refresh(
        self,
        selected_probe_workspace: tuple[Path, Path, Path, str],
    ) -> None:
        """A failed native build retains the install until a repaired refresh."""
        root, member, module, value = selected_probe_workspace
        package = u.Infra.project_package_name(member)
        receipt = root / c.Infra.FLEXT_EDITABLE_SELECTION_RELATIVE_PATH
        admitted = receipt.read_bytes()
        setup = member / "setup.py"
        tm.that(setup.exists(), eq=False)
        setup.write_text(
            "raise RuntimeError('native editable build refused')\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(self._select(root), ne=0)
        tm.that(receipt.read_bytes(), eq=admitted)
        self._import(root, member, value)
        setup.unlink()
        module.unlink()
        tm.that(self._select(root), eq=0)
        observation = tm.ok(
            u.Cli.run(
                (
                    str(u.Infra.runtime_python(root)),
                    "-I",
                    "-c",
                    (
                        "import importlib.util,sys; "
                        "assert importlib.util.find_spec(sys.argv[1]) is None; "
                        "assert importlib.util.find_spec('excluded_source') is None; "
                        "assert importlib.util.find_spec('setuptools') is None"
                    ),
                    f"{package}.live_probe",
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=root,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )
        tm.that(
            u.Cli.process_succeeded(observation.outcome),
            eq=True,
            msg=observation.stdout + observation.stderr,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_selected_distribution_missing_dependency_blocks_receipt_publication(
        self,
        selected_workspace: tuple[Path, tuple[Path, ...]],
        capfd: t.Tests.CaptureFixture[str],
    ) -> None:
        """A receipt-bound requirement owner cannot excuse a missing dependency."""
        root, members = selected_workspace
        receipt = root / c.Infra.FLEXT_EDITABLE_SELECTION_RELATIVE_PATH
        admitted = receipt.read_bytes()
        manifest = members[0] / c.PYPROJECT_FILENAME
        document = u.Tests.toml_doc(manifest.read_text(encoding=c.DEFAULT_ENCODING))
        project = u.Cli.toml_ensure_table(document, "project")
        missing = f"{members[0].name}-missing-dependency"
        project[c.Infra.DEPENDENCIES] = [missing]
        tm.ok(u.Cli.atomic_write_text_file(manifest, u.Cli.toml_dumps(document)))
        tm.that(self._select(root), ne=0)
        capture = capfd.readouterr()
        tm.that(
            capture.out + capture.err,
            has=f"requires `{missing}`, but it's not installed",
        )
        tm.that(receipt.read_bytes(), eq=admitted)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_selection_rejects_duplicate_native_metadata_without_rebinding(
        self,
        editable_workspace: tuple[Path, tuple[Path, ...]],
    ) -> None:
        """Two real installed metadata records never authorize source replacement."""
        root, members = editable_workspace
        tm.that(self._select(root), eq=0)
        observed = tm.ok(
            FlextInfraBindingService.consumer_package_environment(
                consumer_root=root,
                python=u.Infra.runtime_python(root),
                packages=(),
            )
        )
        paths = tuple(str(path) for path in observed.metadata_paths)
        installed = u.installed_distributions(name=members[0].name, path=paths)
        tm.that(len(installed), eq=1)
        metadata = next(
            Path(str(installed[0].locate_file(file)))
            for file in tm.not_none(installed[0].files)
            if file.name == "METADATA"
        )
        duplicate = metadata.parent.with_name(
            metadata.parent.name.removesuffix(c.Infra.DIST_INFO_SUFFIX)
            + "-duplicate"
            + c.Infra.DIST_INFO_SUFFIX
        )
        states = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
            for path in (
                metadata,
                root / c.Infra.FLEXT_EDITABLE_SELECTION_RELATIVE_PATH,
            )
        )
        u.Tests.reflink_copy_tree(metadata.parent, duplicate)
        try:
            tm.that(
                len(u.installed_distributions(name=members[0].name, path=paths)),
                eq=2,
            )
            tm.that(self._select(root), ne=0)
            tm.ok(u.Cli.atomic_verify_binary_file_states(states))
        finally:
            shutil.rmtree(duplicate)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "defect", ["origin", "backpointer", "foreign_editable"]
    )
    def test_live_editable_origin_still_rejects_foreign_identity(
        self,
        tmp_path: Path,
        selected_workspace: tuple[Path, tuple[Path, ...]],
        defect: str,
    ) -> None:
        """A valid baseline cannot authorize a foreign URL, Git store or install."""
        root, members = selected_workspace
        member = members[0]
        tm.ok(
            FlextInfraWorkspaceFlextEditable.admitted_sources(
                root, verify_installation=True
            )
        )
        if defect == "origin":
            u.Tests.git_run(
                member,
                "remote",
                "set-url",
                c.Infra.GIT_ORIGIN,
                u.Tests.repository_ref("foreign-origin").url,
            )
        elif defect == "backpointer":
            marker = member / c.Infra.GIT_DIR
            tm.ok(marker.is_file())
            marker.write_text(
                f"gitdir: {tmp_path / 'missing-git-metadata'}\n",
                encoding=c.DEFAULT_ENCODING,
            )
        else:
            foreign = tmp_path / "foreign-member"
            tm.ok(
                u.Cli.run(
                    (c.Infra.GIT, "clone", str(member), str(foreign)),
                    m.Cli.RunRequest(cwd=root),
                ).map(lambda _: True),
            )
            uv = u.Tests.managed_uv()
            tm.ok(
                u.Cli.run(
                    (
                        uv,
                        "pip",
                        "install",
                        "--no-deps",
                        "--link-mode",
                        config.Infra.codegen.toolchain.uv_link_mode,
                        "--reinstall",
                        "--python",
                        str(u.Infra.runtime_python(root)),
                        "--editable",
                        str(foreign),
                    ),
                    m.Cli.RunRequest(cwd=root),
                ).map(lambda _: True),
            )
        result = self._verify(root)
        tm.ok(result.outcome.raw_return_code != 0)
        tm.ok(bool(result.stderr.strip() or result.stdout.strip()))
        tm.fail(
            FlextInfraWorkspaceFlextEditable.admitted_sources(
                root, verify_installation=True
            )
        )
