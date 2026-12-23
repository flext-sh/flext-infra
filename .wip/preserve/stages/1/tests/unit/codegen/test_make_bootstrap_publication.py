"""Observe bootstrap coverage through real Git members and installed editables.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import flext_infra
from flext_infra import config, infra
from flext_infra.workspace import FlextInfraBindingService
from tests import c, m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsMakeBootstrapPublication:
    """Bootstrap preserves operation coverage across actual member transactions."""

    @staticmethod
    def workspace(tmp_path: Path) -> tuple[Path, tuple[Path, ...]]:
        """Create real governed members installed in their workspace environment.

        Returns:
            The workspace root and its attached, installed member paths.

        """
        root = tmp_path / "workspace"
        identity = u.Tests.BeadsIdentity(
            workspace="bootstrap-workspace",
            database="bootstrap_workspace",
            issue_prefix="bootstrap",
        )
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            "bootstrap-workspace",
            beads=identity,
        )
        members = tuple(root / name for name in ("bootstrap-one", "bootstrap-two"))
        for member in members:
            u.Tests.WorktreeFixture.initialize_governed_project(
                member,
                member.name,
                beads=identity,
            )
            pyproject = member / c.PYPROJECT_FILENAME
            pyproject.write_text(
                pyproject.read_text(encoding=c.DEFAULT_ENCODING)
                + '\n[build-system]\nrequires = ["setuptools"]\n'
                'build-backend = "setuptools.build_meta"\n'
                '[tool.setuptools.packages.find]\nwhere = ["src"]\n',
                encoding=c.DEFAULT_ENCODING,
            )
            u.Tests.commit_git_changes(member, "declare real editable package")
            u.Tests.WorktreeFixture.attach_submodule(
                root,
                member,
                distribution=member.name,
                relative_path=member.name,
            )
        tm.ok(u.Tests.create_python_environment(root))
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
                    "--python",
                    str(u.Infra.runtime_python(root)),
                    *(
                        item
                        for member in members
                        for item in ("--editable", str(member))
                    ),
                ),
                m.Cli.RunRequest(cwd=root),
            ).map(lambda _: True),
        )
        return root, members

    @staticmethod
    def _run(
        root: Path,
        *,
        check_only: bool = False,
        hosted: bool = False,
    ) -> p.Cli.CommandOutput:
        """Run the real CLI with an explicit native topology and gate partition.

        Returns:
            The completed CLI command outcome.

        """
        ci = config.Infra.codegen.make.ci
        outcome = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    c.Infra.CLI_GROUP_CODEGEN,
                    "init",
                    "--repository-root",
                    str(root),
                    *(("--check-only",) if check_only else ()),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=root,
                    env={
                        c.Infra.ENV_VAR_GITHUB_ACTIONS: (
                            c.ParserBooleanToken.TRUE.value if hosted else ""
                        ),
                        **({} if hosted else {ci.variable: ci.value}),
                    },
                    remove_env_keys=(ci.variable,) if hosted else (),
                ),
            ),
        )
        u.Cli.emit_raw(outcome.stdout)
        u.Cli.emit_raw(outcome.stderr)
        return outcome

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_bootstrap_keeps_every_actual_root_checkable(
        self,
        tmp_path: Path,
    ) -> None:
        """Every requested target publishes its own Makefile and stays checkable."""
        root, members = self.workspace(tmp_path)

        for path in (root, *members):
            tm.ok(u.Cli.process_succeeded(self._run(path).outcome))
            tm.ok((path / c.Infra.MAKEFILE_FILENAME).is_file())
            tm.that(
                u.Cli.process_succeeded(self._run(path, check_only=True).outcome),
                eq=True,
            )
            tm.ok(
                infra.codegen_conform(
                    u.Tests.conform_request(
                        path,
                        what=c.Infra.CodegenConformSurface.MAKEFILE,
                        scope=c.Infra.CodegenConformScope.SELF,
                        mode=c.Infra.CodegenConformMode.CHECK,
                    ),
                ),
            )
        tm.that(
            infra.codegen_conform(
                u.Tests.conform_request(
                    root,
                    what=c.Infra.CodegenConformSurface.ALL,
                    scope=c.Infra.CodegenConformScope.SELF,
                    mode=c.Infra.CodegenConformMode.CHECK,
                ),
            ).failure,
            eq=True,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_metadata_inventory_separates_installs_from_editable_sources(
        self,
        tmp_path: Path,
    ) -> None:
        """The elected Python resolves editable imports outside its install dirs."""
        root, members = self.workspace(tmp_path)
        package = u.Infra.project_package_name(members[0])
        facts = tm.ok(
            FlextInfraBindingService.consumer_package_environment(
                consumer_root=root,
                python=u.Infra.runtime_python(root),
                packages=(package,),
            ),
        )
        installed = u.installed_distributions(
            name=members[0].name,
            path=tuple(str(path) for path in facts.metadata_paths),
        )
        import_inventory = u.installed_distributions(
            name=members[0].name,
            path=tuple(str(path) for path in facts.import_paths),
        )
        u.Cli.emit_raw(
            f"native prefix={facts.prefix} install_metadata_count={len(installed)} "
            f"import_path_metadata_count={len(import_inventory)}\n",
        )
        for distribution in import_inventory:
            u.Cli.emit_raw(
                "native metadata location="
                f"{Path(str(distribution.locate_file(''))).resolve()}\n",
            )

        tm.that(len(installed), eq=1)
        tm.that(
            Path(str(installed[0].locate_file("")))
            .resolve()
            .is_relative_to(facts.prefix),
            eq=True,
        )
        tm.that(len(facts.package_directories[package]), eq=1)
        tm.that(
            facts.package_directories[package][0].resolve().is_relative_to(members[0]),
            eq=True,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_bootstrap_rejects_duplicate_installed_metadata(
        self,
        tmp_path: Path,
    ) -> None:
        """A second actual installed metadata directory remains a duplicate."""
        root, members = self.workspace(tmp_path)
        facts = tm.ok(
            FlextInfraBindingService.consumer_package_environment(
                consumer_root=root,
                python=u.Infra.runtime_python(root),
                packages=(u.Infra.project_package_name(members[0]),),
            ),
        )
        installed = u.installed_distributions(
            name=members[0].name,
            path=tuple(str(path) for path in facts.metadata_paths),
        )
        tm.that(len(installed), eq=1)
        metadata = next(
            item
            for item in tm.not_none(installed[0].files)
            if item.name == "METADATA" and item.parent.name.endswith(".dist-info")
        )
        directory = Path(str(installed[0].locate_file(metadata))).parent
        duplicate = directory.with_name(
            directory.name.removesuffix(".dist-info") + "-duplicate.dist-info",
        )
        u.Tests.reflink_copy_tree(directory, duplicate)

        result = self._run(root)

        tm.ok(result.outcome.raw_return_code != 0)
        tm.that(result.stderr + result.stdout, has="expected=1 actual=2")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_bootstrap_rejects_a_foreign_metadata_prefix(
        self,
        tmp_path: Path,
    ) -> None:
        """Metadata directory links cannot borrow an external installation."""
        root, members = self.workspace(tmp_path)
        facts = tm.ok(
            FlextInfraBindingService.consumer_package_environment(
                consumer_root=root,
                python=u.Infra.runtime_python(root),
                packages=(u.Infra.project_package_name(members[0]),),
            ),
        )
        directory = facts.metadata_paths[0]
        foreign = tmp_path / "foreign-install-directory"
        directory.rename(foreign)
        directory.symlink_to(foreign, target_is_directory=True)

        result = self._run(root)

        tm.ok(result.outcome.raw_return_code != 0)
        tm.that(result.stderr + result.stdout, has="outside the elected environment")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_member_failure_cannot_publish_completed_workspace_coverage(
        self,
        tmp_path: Path,
    ) -> None:
        """A failed member request cannot overwrite another target's output."""
        root, members = self.workspace(tmp_path)
        tm.ok(u.Cli.process_succeeded(self._run(root).outcome))
        root_makefile = root / c.Infra.MAKEFILE_FILENAME
        root_before = root_makefile.read_bytes()
        foreign = members[-1] / "unowned.mk"
        foreign.write_text("# authored fixture\n", encoding=c.DEFAULT_ENCODING)
        target = members[-1] / c.Infra.MAKEFILE_FILENAME
        target.symlink_to(foreign)

        result = self._run(members[-1])
        tm.ok(result.outcome.raw_return_code != 0)
        tm.that(result.stderr + result.stdout, has=str(target))
        tm.that(root_makefile.read_bytes(), eq=root_before)
        tm.that(
            foreign.read_text(encoding=c.DEFAULT_ENCODING), eq="# authored fixture\n"
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_bootstrap_rejects_an_editable_from_another_checkout(
        self,
        tmp_path: Path,
    ) -> None:
        """The elected environment cannot lend a foreign member source."""
        root, members = self.workspace(tmp_path)
        foreign = tmp_path / "foreign-member"
        tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "clone", str(members[0]), str(foreign)),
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

        result = self._run(root)

        tm.ok(result.outcome.raw_return_code != 0)
        tm.that(result.stderr + result.stdout, has="direct_url mismatch")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("hosted", [False, True])
    def test_hosted_election_is_independent_of_the_gate_partition(
        self,
        tmp_path: Path,
        *,
        hosted: bool,
    ) -> None:
        """Hosted init needs no member checkout, even when CI's gate token is absent."""
        root, members = self.workspace(tmp_path)
        if hosted:
            for member in members:
                shutil.rmtree(member)
        tm.that(
            u.Cli.process_succeeded(self._run(root, hosted=hosted).outcome), eq=True
        )
        tm.ok((root / c.Infra.MAKEFILE_FILENAME).is_file())
