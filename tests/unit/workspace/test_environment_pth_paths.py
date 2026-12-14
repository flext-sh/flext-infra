"""Native path-hook provenance through the public local-installation boundary.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import flext_infra
from tests import FlextInfraWorkspaceEnvironmentProvenance, c, m, p, tm, u


class TestsFlextInfraEnvironmentPthPaths:
    """Validate real distribution metadata without installing or importing it."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("case", "accepted"),
        [
            ("absolute_inside", True),
            ("relative_inside", True),
            ("absolute_outside", False),
            ("relative_outside", False),
            ("bom_absolute_outside", False),
            ("symlink_inside", True),
            ("symlink_outside", False),
            ("environment_alias", True),
            ("undeclared_alias", True),
            ("lexical_inside_before_symlink", True),
            ("lexical_outside_before_symlink", False),
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_path_hooks_remain_inside_the_declared_environment(
        tmp_path: Path,
        fixture_tree: p.Tests.FixtureTree,
        case: str,
        *,
        accepted: bool,
    ) -> None:
        """Validate native path forms against their final physical destination."""
        environment = u.Infra.runtime_environment_dir(tmp_path, runtime_root=tmp_path)
        internal = environment / "owned"
        internal.mkdir(parents=True)
        external = tmp_path / "external"
        external.mkdir()
        selected = environment
        target = (
            external
            if case
            in {
                "absolute_outside",
                "bom_absolute_outside",
                "relative_outside",
                "symlink_outside",
                "lexical_inside_before_symlink",
            }
            else internal
        )
        if case in {
            "symlink_inside",
            "symlink_outside",
            "lexical_inside_before_symlink",
            "lexical_outside_before_symlink",
        }:
            if case == "lexical_outside_before_symlink":
                target = internal / "nested"
                target.mkdir()
            link = environment / "link"
            link.symlink_to(target, target_is_directory=True)
            target = link
            if case == "lexical_inside_before_symlink":
                target = link / ".." / internal.name
            elif case == "lexical_outside_before_symlink":
                target = link / ".." / ".."
        elif case == "environment_alias":
            selected = tmp_path / "environment-alias"
            selected.symlink_to(environment, target_is_directory=True)
            target = selected / internal.name
        elif case == "undeclared_alias":
            target = tmp_path / "undeclared-alias"
            target.symlink_to(internal, target_is_directory=True)

        site_packages = selected / "site-packages"
        site_packages.mkdir(parents=True)
        line = (
            os.path.relpath(target, site_packages)
            if case.startswith("relative_")
            else str(target)
        )
        native_targets = {
            "bom_absolute_outside": external,
            "lexical_inside_before_symlink": internal,
            "lexical_outside_before_symlink": environment.parent,
        }
        hooks = (
            ""
            if case in native_targets
            else (fixture_tree("environment-pth-paths") / "hooks.pth").read_text(
                encoding="utf-8"
            )
        )
        (site_packages / "owned.pth").write_text(
            f"\ufeff{line}\n" + hooks
            if case == "bom_absolute_outside"
            else hooks + f"{line}   \n",
            encoding="utf-8",
        )
        if case in native_targets:
            TestsFlextInfraEnvironmentPthPaths._assert_native_path(
                site_packages, fixture_tree, tmp_path, native_targets[case]
            )
        result = TestsFlextInfraEnvironmentPthPaths._local_verdict(
            tmp_path, selected, record_path="owned.pth"
        )
        if accepted:
            tm.ok(result)
        else:
            tm.that(tm.fail(result), has="CI artifact exposes an external source path")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("case", "accepted"),
        [("inside", True), ("outside", False), ("cycle", False)],
    )
    def test_path_hooks_resolve_external_alias_chains(
        tmp_path: Path, case: str, *, accepted: bool
    ) -> None:
        """Follow returning external chains and refuse external targets or cycles."""
        environment = u.Infra.runtime_environment_dir(tmp_path, runtime_root=tmp_path)
        internal = environment / "owned"
        internal.mkdir(parents=True)
        external = tmp_path / "external"
        external.mkdir()
        alias = external / "alias"
        link = environment / "link"
        target = internal if accepted else external
        if case == "cycle":
            target = link
        alias.symlink_to(target, target_is_directory=True)
        link.symlink_to(alias, target_is_directory=True)
        site_packages = environment / "site-packages"
        site_packages.mkdir()
        (site_packages / "owned.pth").write_text(f"{link}\n", encoding="utf-8")

        result = TestsFlextInfraEnvironmentPthPaths._local_verdict(
            tmp_path, environment, record_path="owned.pth"
        )
        if accepted:
            tm.ok(result)
        else:
            tm.that(tm.fail(result), has="CI artifact exposes an external source path")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("route", "accepted"),
        [
            ("absolute", False),
            ("relative", False),
            ("symlink_outside", False),
            ("symlink_inside", True),
            ("external_alias_inside", True),
            ("external_alias_outside", False),
        ],
    )
    def test_record_path_hooks_remain_inside_the_declared_environment(
        tmp_path: Path,
        fixture_tree: p.Tests.FixtureTree,
        route: str,
        *,
        accepted: bool,
    ) -> None:
        """Reject external hook files and retain an owned alias's relative base."""
        environment = u.Infra.runtime_environment_dir(tmp_path, runtime_root=tmp_path)
        (environment / "owned").mkdir(parents=True)
        site_packages = environment / "site-packages"
        site_packages.mkdir()
        hook = environment / "source.pth" if accepted else tmp_path / "external.pth"
        if accepted:
            hook.write_text(
                (fixture_tree("environment-pth-paths") / "hooks.pth").read_text(
                    encoding="utf-8"
                )
                + (
                    f"{environment / 'owned'}\n"
                    if route == "external_alias_inside"
                    else "../owned\n"
                ),
                encoding="utf-8",
            )
        else:
            hook.write_bytes(b"\xff")
        if route.startswith("symlink_"):
            (site_packages / "owned.pth").symlink_to(hook)
            record_path = "owned.pth"
        elif route.startswith("external_alias_"):
            alias = tmp_path / "external-alias.pth"
            alias.symlink_to(hook)
            record_path = str(alias)
        elif route == "relative":
            record_path = os.path.relpath(hook, site_packages)
        else:
            record_path = str(hook)
        result = TestsFlextInfraEnvironmentPthPaths._local_verdict(
            tmp_path, environment, record_path=record_path
        )
        if accepted:
            tm.ok(result)
        else:
            tm.that(tm.fail(result), has="CI artifact records an external path hook")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_path_hooks_reject_nul_entries(tmp_path: Path) -> None:
        """Reject invalid literal paths in an existing recorded hook."""
        environment = u.Infra.runtime_environment_dir(tmp_path, runtime_root=tmp_path)
        site_packages = environment / "site-packages"
        site_packages.mkdir(parents=True)
        (site_packages / "owned.pth").write_text(
            "invalid\x00\n",
            encoding="utf-8",
        )
        result = TestsFlextInfraEnvironmentPthPaths._local_verdict(
            tmp_path, environment, record_path="owned.pth"
        )
        tm.that(tm.fail(result), has="CI artifact exposes an external source path")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_inventory_omits_nul_record_paths(tmp_path: Path) -> None:
        """Keep native metadata filtering of paths no filesystem can contain."""
        environment = u.Infra.runtime_environment_dir(tmp_path, runtime_root=tmp_path)
        site_packages = environment / "site-packages"
        site_packages.mkdir(parents=True)
        result = TestsFlextInfraEnvironmentPthPaths._local_verdict(
            tmp_path,
            environment,
            record_path="invalid\x00.pth",
        )
        inventory = u.installed_distributions(
            name="sample-package", path=(str(site_packages),)
        )[0].files
        tm.that(bool(inventory), eq=True)
        tm.that(any("\x00" in str(path) for path in inventory or ()), eq=False)
        tm.ok(result)

    @staticmethod
    def _assert_native_path(
        site_packages: Path,
        fixture_tree: p.Tests.FixtureTree,
        tmp_path: Path,
        expected: Path,
    ) -> None:
        """Observe the actual site loader without executing import hooks."""
        observation = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-I",
                    "-S",
                    str(fixture_tree("environment-pth-paths") / "site_probe.py"),
                    str(site_packages),
                ),
                m.Cli.RunRequest(check=False, cwd=tmp_path),
            )
        )
        tm.that(
            u.Cli.process_succeeded(observation.outcome),
            eq=True,
            msg=observation.stdout + observation.stderr,
        )
        tm.that(observation.stdout.splitlines(), has=str(expected))

    @staticmethod
    def _local_verdict(
        tmp_path: Path, environment: Path, *, record_path: str
    ) -> p.Result[bool]:
        """Authenticate real metadata through the public installation boundary.

        Returns:
            The installed package's native provenance verdict.

        """
        site_packages = environment / "site-packages"
        metadata = site_packages / "sample_package-1.0.dist-info"
        metadata.mkdir()
        (metadata / "METADATA").write_text(
            "Metadata-Version: 2.1\nName: sample-package\nVersion: 1.0\n",
            encoding="utf-8",
        )
        source = tmp_path / "source"
        source.mkdir()
        (metadata / c.Infra.DISTRIBUTION_DIRECT_URL_FILE).write_text(
            m.Infra.DirectUrlReceipt(
                url=source.as_uri(), dir_info=m.Infra.DirectUrlDirectoryInfo()
            ).model_dump_json(),
            encoding="utf-8",
        )
        (metadata / "RECORD").write_text(
            f"{record_path},,\n"
            f"{metadata.name}/METADATA,,\n"
            f"{metadata.name}/{c.Infra.DISTRIBUTION_DIRECT_URL_FILE},,\n"
            f"{metadata.name}/RECORD,,\n",
            encoding="utf-8",
        )
        installed = u.installed_distributions(
            name="sample-package", path=(str(site_packages),)
        )
        tm.that(len(installed), eq=1)
        item = m.Infra.LockedPackage(
            name="sample-package",
            version="1.0",
            source=m.Infra.LockedPackageSource(directory=str(source)),
        )
        context = m.Infra.WorkspaceRuntimeContext(
            project_root=tmp_path,
            runtime_root=tmp_path,
            resolution_root=tmp_path,
            pyproject_path=tmp_path / c.PYPROJECT_FILENAME,
            lock_path=tmp_path / c.Infra.UV_LOCK_FILENAME,
            environment_path=environment,
            standalone=True,
        )
        return FlextInfraWorkspaceEnvironmentProvenance.validate_local_installation(
            item, context, installed[0], observation=None, repository=None
        )
