"""Project identity and spec fixture test utilities for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping, Sequence
from pathlib import Path

from packaging.utils import canonicalize_name

from flext_infra import u
from tests import c, config, m, p, t, tm

# Fixture scenario data, declared here and nowhere else: flext-infra ships no
# provider registry, so a test that needs a provider declares the one it means
# instead of reading a catalog. These constants describe the fixture fleet only.
FIXTURE_PROVIDER_NAME = "flext-sh"
FIXTURE_PROVIDER_ORGANIZATION = "flext-sh"
FIXTURE_PROVIDER_BASE_URL = "https://github.com/flext-sh"
WORKSPACE_MANIFEST_VERSION = 3


class TestsFlextInfraUtilitiesProjectFixture:
    """Typed project identity, spec, and manifest-seed fixture helpers."""

    @dataclasses.dataclass(frozen=True)
    class ProjectInfoTraits:
        """Optional project-info knobs grouped into one fixture contract."""

        stack: str = "python"
        has_tests: bool = False
        has_src: bool = True
        project_class: str = "FlextTestProject"
        make_profile: c.Infra.MakeProfile = c.Infra.MakeProfile.STANDALONE
        declared_subproject: bool = False

    @dataclasses.dataclass(frozen=True)
    class BeadsIdentity:
        """Ledger-owned identity strings a fixture checkout carries as plain input.

        flext-infra reads and projects none of them (operator order
        2026-12-17); fixtures keep the bytes only so conform is proven to leave
        them untouched.
        """

        workspace: str
        database: str
        issue_prefix: str

    @staticmethod
    def create_project_info(
        project_root: Path,
        *,
        name: str = "test-project",
        package_name: str = "test_project",
        traits: ProjectInfoTraits | None = None,
    ) -> p.Infra.ProjectInfo:
        """Provide the typed test helper `create_project_info`.

        Returns:
            The resulting ``m.Infra.ProjectInfo``.

        """
        fixture = TestsFlextInfraUtilitiesProjectFixture
        resolved_traits = fixture.ProjectInfoTraits() if traits is None else traits
        return m.Infra.ProjectInfo(
            name=name,
            path=project_root,
            stack=resolved_traits.stack,
            has_tests=resolved_traits.has_tests,
            has_src=resolved_traits.has_src,
            project_class=resolved_traits.project_class,
            package_name=package_name,
            make_profile=resolved_traits.make_profile,
            declared_subproject=resolved_traits.declared_subproject,
        )

    @staticmethod
    def provider(name: str = FIXTURE_PROVIDER_NAME) -> p.Infra.ProviderIdentitySpec:
        """Return the declared fixture provider identity for one provider key.

        Returns:
            The declared fixture provider identity for one provider key.

        """
        return m.Infra.ProviderIdentitySpec(
            name=name,
            organization=FIXTURE_PROVIDER_ORGANIZATION,
            base_url=FIXTURE_PROVIDER_BASE_URL,
        )

    @staticmethod
    def provider_branch() -> str:
        """Return the declared fixture integration branch.

        The fixture fleet integrates on the workspace's declared versioned
        line: one SSOT (``codegen.branch_policy.integration_branch``) owns
        the branch name that fixtures publish and resolution checks.

        Returns:
            The declared fixture integration branch.

        """
        return config.Infra.codegen.branch_policy.integration_branch

    @staticmethod
    def flext_source(distribution: str | None = None) -> str:
        """Declare one internal distribution's direct Git source for a fixture.

        Defaults to the infrastructure distribution; every internal flext
        requirement a governed checkout declares carries its own source. The
        name is PEP 503-canonicalized, so a project spec's upstream import name
        (``flext_core``) and its distribution (``flext-core``) declare the same
        repository.

        Returns:
            The resulting ``str``.

        """
        fixture = TestsFlextInfraUtilitiesProjectFixture
        if distribution is None:
            distribution = config.Infra.codegen.infra_repository.distribution
        distribution = canonicalize_name(distribution)
        return (
            f"{distribution} @ git+{fixture.provider().base_url.rstrip('/')}/"
            f"{distribution}.git@{fixture.provider_branch()}"
        )

    @staticmethod
    def integration() -> p.Infra.WorkspaceIntegrationSpec:
        """Return the fixture's declared integration line (provider + branch).

        Returns:
            The fixture's declared integration line (provider + branch).

        """
        provider = TestsFlextInfraUtilitiesProjectFixture.provider()
        return m.Infra.WorkspaceIntegrationSpec(
            provider=provider.name,
            branch=TestsFlextInfraUtilitiesProjectFixture.provider_branch(),
            base_url=provider.base_url,
        )

    @staticmethod
    def workspace_spec(
        repository: p.Infra.RepositoryRef,
        *,
        project: p.Infra.ProjectSpec | None = None,
        subprojects: tuple[p.Infra.RepositoryRef, ...] = (),
    ) -> p.Infra.WorkspaceSpec:
        """Build the workspace one fixture repository declares.

        Identity and the integration line are derived from the
        repository reference and the declared fixture provider; a test never
        restates them. ``project`` is the scaffold metadata only a
        materializing test needs.

        Returns:
            The resulting ``m.Infra.WorkspaceSpec``.

        """
        fixture = TestsFlextInfraUtilitiesProjectFixture
        return m.Infra.WorkspaceSpec.model_validate({
            "name": (repository.name),
            "repository": (repository),
            "project": (project),
            "flext_source": (
                m.Infra.CodegenBootstrapSource(
                    url=fixture.repository_ref(config.Infra.name).url,
                    ref=fixture.provider_branch(),
                )
            ),
            "subprojects": (subprojects),
            "integration": (fixture.integration()),
        })

    @staticmethod
    def repository_ref(
        name: str,
        *,
        role: c.Infra.MakeProfile | None = None,
        path: Path | None = None,
    ) -> p.Infra.RepositoryRef:
        """Build a repository reference from the declared fixture provider.

        flext-infra owns no catalog of projects, so a test that needs a
        repository declares the one it means instead of borrowing a row
        from a registry. Only the fixture's own declared provider identity
        is consulted, which keeps the fixture valid for any provider.

        A non-empty path denotes the workspace's view of one composed
        project. That project is standalone in its own right; being composed
        is carried by ``editable``, a fact of the parent's Git tree.

        Returns:
            The resulting ``m.Infra.RepositoryRef``.

        """
        provider = TestsFlextInfraUtilitiesProjectFixture.provider()
        resolved_path = Path() if path is None else path
        is_declared_repository = bool(resolved_path.parts)
        resolved_role = role or (
            c.Infra.MakeProfile.STANDALONE
            if is_declared_repository
            else c.Infra.MakeProfile.WORKSPACE
        )
        return m.Infra.RepositoryRef(
            name=name,
            distribution=name,
            url=f"{provider.base_url.rstrip('/')}/{name}.git",
            path=resolved_path,
            role=resolved_role,
            provider=provider.name,
            kind=c.Infra.ProjectKind.INTERNAL_FLEXT,
            codegen=c.Infra.CodegenKind.CONFORM,
            package=True,
            editable=is_declared_repository,
            read_only=False,
        )

    @staticmethod
    def beads_project(
        name: str,
    ) -> TestsFlextInfraUtilitiesProjectFixture.BeadsIdentity:
        """Build the plain ledger identity one repository fixture carries.

        Returns:
            The name-derived fixture identity.

        """
        return TestsFlextInfraUtilitiesProjectFixture.BeadsIdentity(
            workspace=name,
            database=name.replace("-", "_"),
            issue_prefix=name,
        )

    @staticmethod
    def project_spec(name: str, *, cli_module: bool = True) -> p.Infra.ProjectSpec:
        """Build deterministic scaffold metadata for one project fixture.

        Returns:
            The resulting ``m.Infra.ProjectSpec``.

        """
        package_name = name.replace("-", "_")
        class_stem = u.derive_class_stem(name)
        homepage = (
            f"{TestsFlextInfraUtilitiesProjectFixture.provider().base_url.rstrip('/')}/"
            f"{name}"
        )
        return m.Infra.ProjectSpec(
            flext_source=TestsFlextInfraUtilitiesProjectFixture.flext_source(),
            package_name=package_name,
            class_stem=class_stem,
            namespace=class_stem.removeprefix("Flext") or class_stem,
            constant_name=name,
            namespace_attribute=package_name,
            alias=u.Infra.package_alias(package_name=package_name),
            environment_prefix=f"{package_name.upper()}_",
            description=f"{class_stem} test project",
            license=config.Infra.codegen.scaffold.project.supported_licenses[0],
            author_name="FLEXT Team",
            author_email="team@flext.dev",
            upstream=(config.Infra.codegen.scaffold.project.config_bases[-1].module),
            homepage=homepage,
            documentation=homepage,
            repository_root_rel=".",
            year=config.Infra.codegen.scaffold.project.copyright_year,
            cli_module=cli_module,
        )

    @staticmethod
    def write_beads_project(
        repository: Path,
        *,
        workspace: str,
        database: str,
        issue_prefix: str,
    ) -> Path:
        """Write a plain ledger-identity input file the planner never reads.

        Returns:
            The resulting ``Path``.

        """
        path = repository / "config" / "beads.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        workspace_dump = u.Cli.json_dumps(workspace)
        database_dump = u.Cli.json_dumps(database)
        prefix_dump = u.Cli.json_dumps(issue_prefix)
        tm.ok(workspace_dump)
        tm.ok(database_dump)
        tm.ok(prefix_dump)
        path.write_text(
            "version: 1\n"
            f"workspace: {workspace_dump.value}\n"
            f"database: {database_dump.value}\n"
            f"issue_prefix: {prefix_dump.value}\n\n",
            encoding="utf-8",
        )
        return path

    @staticmethod
    def write_workspace_manifest(
        repository: Path,
        distribution: str,
        *,
        role: c.Infra.MakeProfile = c.Infra.MakeProfile.STANDALONE,
        url: str | None = None,
    ) -> Path:
        """Declare the repository's own provider identity in its manifest.

        The workspace manifest is the authority a governed repository uses to
        declare its provider key and canonical URL; the detector fails loudly
        without it, so every governed fixture carries one exactly as a real
        checkout does.

        Returns:
            The resulting ``Path``.

        """
        provider = TestsFlextInfraUtilitiesProjectFixture.provider()
        manifest = repository / "config" / "workspace.yaml"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        resolved_url = url or (f"{provider.base_url.rstrip('/')}/{distribution}.git")
        manifest.write_text(
            f"version: {WORKSPACE_MANIFEST_VERSION}\n"
            f"name: {distribution}\n"
            "repository:\n"
            f"  name: {distribution}\n"
            f"  distribution: {distribution}\n"
            f"  provider: {provider.name}\n"
            f"  url: {resolved_url}\n"
            "  path: .\n"
            f"  role: {role.value}\n"
            "  state: active\n"
            f"  kind: {c.Infra.ProjectKind.INTERNAL_FLEXT.value}\n"
            "  codegen: conform\n"
            "  package: true\n"
            "  editable: false\n"
            "  read_only: false\n",
            encoding="utf-8",
        )
        return manifest

    @staticmethod
    def override_repository_declaration(
        repository: Path,
        updates: Mapping[str, t.JsonValue],
    ) -> None:
        """Merge ``updates`` into the repository's own codegen declaration.

        The repository layer of ``Infra.codegen.repository`` is the only
        authored repository policy; Git and project metadata own identity.
        """
        path = repository / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        empty: t.JsonMapping = {}
        current = tm.ok(u.Cli.yaml_safe_load(path)) if path.is_file() else empty
        infra = dict(u.Cli.toml_mapping_child(current, "Infra") or {})
        codegen = dict(u.Cli.toml_mapping_child(infra, "codegen") or {})
        declared = dict(u.Cli.toml_mapping_child(codegen, "repository") or {})
        declared.update(updates)
        codegen["repository"] = declared
        infra["codegen"] = codegen
        tm.ok(u.Cli.yaml_dump(path, {**current, "Infra": infra}))

    @staticmethod
    def declare_host_inventory(repository: Path, checkouts: Mapping[Path, str]) -> None:
        """Declare a host inventory of governing checkouts and their branches."""
        inventory = m.Infra.HostWorkspaceInventory(
            entries=tuple(
                m.Infra.HostWorkspaceInventoryEntry(
                    project_id=checkout.name,
                    owner="fixture",
                    path=checkout,
                    checkout_id=str(checkout),
                    governing_checkout_id=str(checkout),
                    project_profile=c.Infra.ProjectKind.INTERNAL_FLEXT,
                    upstream_project_id=None,
                    effective_ref=branch,
                )
                for checkout, branch in checkouts.items()
            )
        )
        TestsFlextInfraUtilitiesProjectFixture.override_repository_declaration(
            repository,
            {
                "workspace_inventory_command": [
                    "printf",
                    "%s",
                    inventory.model_dump_json(),
                ]
            },
        )

    @staticmethod
    def declare_workspace_projects(repository: Path, projects: Sequence[str]) -> Path:
        """Declare the exact governed projects in this root's ``.gitmodules``.

        Returns:
            The resulting ``Path``.

        """
        fixture = TestsFlextInfraUtilitiesProjectFixture
        provider = fixture.provider()
        path = repository / c.Infra.GITMODULES
        path.write_text(
            "".join(
                f'[submodule "{project}"]\n'
                f"\tpath = {project}\n"
                f"\turl = {provider.base_url.rstrip('/')}/{Path(project).name}.git\n"
                f"\tbranch = {fixture.provider_branch()}\n"
                for project in projects
            ),
            encoding="utf-8",
        )
        return path

    @staticmethod
    def write_project_beads_config(project_dir: Path, name: str) -> Path:
        """Write a standalone project's required local topology input.

        Returns:
            The resulting ``Path``.

        """
        return TestsFlextInfraUtilitiesProjectFixture.write_beads_project(
            project_dir,
            workspace=name,
            database=name,
            issue_prefix=name,
        )

    @staticmethod
    def write_member_package(project_dir: Path, name: str) -> None:
        """Give one declared member its empty import package and topology input."""
        package = project_dir / "src" / name.replace("-", "_")
        package.mkdir(parents=True, exist_ok=True)
        (package / "__init__.py").write_text("", encoding="utf-8")
        TestsFlextInfraUtilitiesProjectFixture.write_project_beads_config(
            project_dir,
            name,
        )

    @staticmethod
    def is_project_valid(project_name: str) -> bool:
        """Validate the lightweight project-name fixture contract.

        Returns:
            The resulting ``bool``.

        """
        return (
            bool(project_name)
            and project_name.replace("-", "").replace("_", "").isalnum()
        )


__all__: list[str] = ["TestsFlextInfraUtilitiesProjectFixture"]
