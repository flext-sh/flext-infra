"""Rule planning distinguishes repeated search paths from duplicate installs.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import flext_infra
from flext_infra import FlextInfraSettings
from tests import c, m, tm, u


class TestsFlextInfraDistributionIdentity:
    """Exercise real installed metadata through the public rule planner."""

    @staticmethod
    def distribution(root: Path) -> None:
        """Provide ``distribution``."""
        metadata = root / "rule_identity_fixture-1.0.dist-info"
        metadata.mkdir(parents=True)
        (metadata / "METADATA").write_text(
            "Metadata-Version: 2.1\nName: rule-identity-fixture\nVersion: 1.0\n",
            encoding="utf-8",
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repeated_directory_is_one_installation(
        self,
        tmp_path: Path,
        target_site_packages: Path,
    ) -> None:
        """Test repeated directory is one installation."""
        site = tmp_path / "site"
        self.distribution(site)
        alias = tmp_path / "site-alias"
        alias.symlink_to(site, target_is_directory=True)
        (target_site_packages / "identity-fixture.pth").write_text(
            f"{site}\n{alias}\n", encoding=c.DEFAULT_ENCODING
        )
        observed = tm.ok(u.Infra.codemod_target_environment(tmp_path))
        tm.that(set(observed.import_paths), has=[site, alias])
        with u.Infra.codemod_workspace_snapshot(tmp_path) as snapshot:
            planned = u.Infra.codemod_compose_rule_plan(
                tmp_path, {tmp_path: None}, snapshot=snapshot, catalogs={}
            )
        tm.that(planned.success, truth=True, msg=planned.error)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_distinct_duplicate_installations_are_rejected(
        self,
        tmp_path: Path,
        target_site_packages: Path,
    ) -> None:
        """Test distinct duplicate installations are rejected."""
        sites: list[str] = []
        for name in ("first", "second"):
            site = tmp_path / name
            self.distribution(site)
            sites.append(str(site))
        (target_site_packages / "identity-fixture.pth").write_text(
            "\n".join(sites) + "\n", encoding=c.DEFAULT_ENCODING
        )
        with (
            flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="duplicate installed distribution"
            ),
            u.Infra.codemod_workspace_snapshot(tmp_path) as snapshot,
        ):
            _ = u.Infra.codemod_compose_rule_plan(
                tmp_path, {tmp_path: None}, snapshot=snapshot, catalogs={}
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_selected_provider_cycle_escapes_without_normalization(
        tmp_path: Path,
        target_site_packages: Path,
    ) -> None:
        """The installed providers retain the dependency owner's cycle failure."""
        site = tmp_path / "site"
        providers = ("catalog-cycle-first", "catalog-cycle-second")
        for name, dependency in zip(providers, reversed(providers), strict=True):
            metadata = site / f"{name.replace('-', '_')}-1.0.dist-info"
            metadata.mkdir(parents=True)
            (metadata / "METADATA").write_text(
                f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n"
                f"Requires-Dist: {dependency}\n",
                encoding=c.DEFAULT_ENCODING,
            )
            package = site / name.replace("-", "_")
            catalogue = package / c.Infra.CODEMOD_CONFIG_RELPATH
            catalogue.parent.mkdir(parents=True)
            (package / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
            catalogue.write_text(
                f"{c.Infra.CODEMOD_SCOPE_KEY}: {c.Infra.CODEMOD_SCOPE_UNIVERSAL}\n",
                encoding=c.DEFAULT_ENCODING,
            )
        (target_site_packages / "identity-fixture.pth").write_text(
            f"{site}\n", encoding=c.DEFAULT_ENCODING
        )
        with (
            flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError,
                match=(
                    r"^cyclic dependency graph: catalog-cycle-first -> "
                    r"catalog-cycle-second -> catalog-cycle-first$"
                ),
            ),
            u.Infra.codemod_workspace_snapshot(tmp_path) as snapshot,
        ):
            _ = u.Infra.codemod_compose_rule_plan(
                tmp_path, {tmp_path: None}, snapshot=snapshot, catalogs={}
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_root_without_manifest_fails_as_a_typed_result(tmp_path: Path) -> None:
        """A repository with no ``pyproject.toml`` fails typed before rendering."""
        root = u.Tests.git_repository(tmp_path)
        (root / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            planned = u.Infra.codemod_rule_plan(snapshot)
        tm.fail(planned, has=str(root / c.PYPROJECT_FILENAME))


@flext_infra.FlextInfraTestRunner.nodes.fixture
def target_site_packages(tmp_path: Path) -> Generator[Path]:
    """Provision a physical target runtime for installed-metadata tests.

    Yields:
        The site-packages directory of the declared target runtime.

    """
    (tmp_path / c.PYPROJECT_FILENAME).write_text(
        '[project]\nname = "metadata-consumer"\ndependencies = []\n',
        encoding=c.DEFAULT_ENCODING,
    )
    u.Tests.provision_checkout(tmp_path)
    probe = tm.ok(
        u.Cli.run(
            (
                str(u.Infra.runtime_python(tmp_path)),
                "-I",
                "-c",
                'import sysconfig; print(sysconfig.get_path("purelib"))',
            ),
            m.Cli.RunRequest(cwd=tmp_path),
        )
    )
    prior = FlextInfraSettings.fetch_global().Infra.runtime_root
    FlextInfraSettings.update_global(Infra={"RUNTIME_ROOT": str(tmp_path)})
    try:
        yield Path(probe.stdout.strip())
    finally:
        FlextInfraSettings.update_global(
            Infra={"RUNTIME_ROOT": None if prior is None else str(prior)}
        )
