"""Workspace and project-layout fixture test utilities for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import dataclasses
import os
import runpy
from collections.abc import Mapping, Sequence
from pathlib import Path

from flext_infra import u
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import FlextInfraWorktreeService, c, config, infra, m, p, t, tm
from tests._utilities import (
    TestsFlextInfraUtilitiesCodegen,
    TestsFlextInfraUtilitiesGit,
    TestsFlextInfraUtilitiesProjectFixture,
    TestsFlextInfraUtilitiesToolingFixture,
)


class TestsFlextInfraUtilitiesWorkspaceFixture:
    """Typed workspace and project-layout fixture helpers."""

    @staticmethod
    def contract_rule_targets(
        rule_id: str,
    ) -> tuple[p.Infra.RopeContractScopeTarget | None, ...]:
        """Return every declared scope target, or the explicit unscoped case.

        Returns:
            The native catalog's complete nonempty fixture matrix.

        """
        root = tm.not_none(u.Infra.project_root(Path(__file__)))
        (rule,) = (
            rule for rule in u.Infra.declared_contract_rules(root) if rule.id == rule_id
        )
        return (None,) if rule.scope is None else tuple(rule.scope.targets)

    @staticmethod
    def prove_contract_migration(
        consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
        source: str,
        *,
        expect_change: bool = True,
    ) -> None:
        """Prove public runtime equivalence, atomic planning and convergence."""
        workspace, path = consumer
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        before = runpy.run_path(str(path))["evidence"]
        edits = tm.ok(
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                rope_workspace=workspace,
                sources={path: source},
            ),
        )
        if not expect_change:
            tm.that(tuple(edit.updated_source for edit in edits), empty=True)
        tm.that(len(edits), eq=int(expect_change))
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        updated = edits[0].updated_source if edits else source
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        tm.that(runpy.run_path(str(path))["evidence"], eq=before)
        tm.that(
            tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                    rope_workspace=workspace,
                    sources={path: updated},
                ),
            ),
            empty=True,
        )

    @dataclasses.dataclass(frozen=True)
    class BeadsIdentity:
        """The three Beads identity strings one governed fixture declares."""

        workspace: str
        database: str
        issue_prefix: str

    @dataclasses.dataclass(frozen=True)
    class StandaloneManifestDeclaration:
        """Optional standalone-manifest declaration knobs in one contract."""

        upstream: str | None = None
        inherited_facets: Sequence[str] = ()
        root_modules: Sequence[str] = ()
        root_packages: Sequence[str] = ()
        repository_namespace_packages: Sequence[str] = ()
        packaged_data_paths: Sequence[str] = ()
        packaged_data_excludes: Sequence[str] = ()
        gascity_enabled: bool | None = None
        cli_module: bool | None = None

    @staticmethod
    def mk_project(
        root: Path,
        name: str,
        *,
        pyproject: str = "[tool]\n",
        markdown_config: str | None = None,
        with_src: bool = False,
    ) -> Path:
        """Provide the typed test helper `mk_project`.

        Returns:
            The resulting ``Path``.

        """
        project_dir = root / name
        project_dir.mkdir(parents=True, exist_ok=True)
        (project_dir / c.PYPROJECT_FILENAME).write_text(pyproject, encoding="utf-8")
        TestsFlextInfraUtilitiesGit.git_bootstrap(
            project_dir, ("init", "--quiet", "-b", c.Infra.GIT_MAIN)
        )
        if markdown_config is not None:
            (project_dir / c.Infra.MARKDOWN_CONFIG_FILENAME).write_text(
                markdown_config, encoding="utf-8"
            )
        if with_src:
            package_dir = project_dir / "src" / name.replace("-", "_")
            package_dir.mkdir(parents=True, exist_ok=True)
            # FLEXT: with_src means a discoverable package, not an empty marker.
            (package_dir / "__init__.py").write_text("", encoding="utf-8")
        TestsFlextInfraUtilitiesProjectFixture.write_project_beads_config(
            project_dir,
            name,
        )
        # A real project is a Git checkout; the checker elects its runtime
        # from Git and refuses a plain directory.
        TestsFlextInfraUtilitiesGit.initialize_git_repo(project_dir)
        TestsFlextInfraUtilitiesGit.git_bootstrap(project_dir, ("add", "-A"))
        return project_dir

    @staticmethod
    def demo_project(root: Path, *, name: str = "demo-project") -> tuple[Path, Path]:
        """Create one minimal buildable project; return its root and package dir.

        Returns:
            The resulting ``tuple[Path, Path]``.

        """
        project = root / name
        package_dir = project / "src" / name.replace("-", "_")
        package_dir.mkdir(parents=True)
        (project / c.PYPROJECT_FILENAME).write_text(
            f"[project]\nname='{name}'\nversion='0.1.0'\nlicense='MIT'\n"
            "authors=[{name='FLEXT Team'}]\n",
            encoding="utf-8",
        )
        (project / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
        (package_dir / "__init__.py").write_text("", encoding="utf-8")
        return project, package_dir

    @staticmethod
    def src_package(project_dir: Path, package_name: str, *, pyproject: str) -> Path:
        """Create one ``src``-layout package plus its ``pyproject.toml``.

        The distribution name a scan resolves is part of the fixture's
        contract, so ``pyproject`` is declared by the caller and never
        derived from the directory name.

        Returns:
            The resulting ``Path``.

        """
        package_dir = project_dir / "src" / package_name
        package_dir.mkdir(parents=True, exist_ok=True)
        (package_dir / "__init__.py").write_text("", encoding="utf-8")
        (project_dir / c.PYPROJECT_FILENAME).write_text(pyproject, encoding="utf-8")
        # Git owns Python source discovery: the project is a real checkout. The
        # branch is pinned: a later ``init -b`` on an existing repository is
        # ignored, so the host's init.defaultBranch must never decide it.
        TestsFlextInfraUtilitiesGit.git_bootstrap(
            project_dir, ("init", "--quiet", "-b", c.Infra.GIT_MAIN)
        )
        return package_dir

    @staticmethod
    def namespace_workspace(
        tmp_path: Path,
        *,
        project_name: str = "sample-proj",
        package_name: str = "sample_pkg",
        pyproject: str = (
            "[project]\nname='sample'\nversion='1.0.0'\nlicense='MIT'\n"
            "authors=[{name='FLEXT Team'}]\n"
        ),
        declare: bool = True,
    ) -> tuple[Path, Path, Path]:
        """Materialize the workspace tree the namespace enforcer scans.

        Returns ``(workspace, project, package)``. ``declare`` registers the
        project as a real submodule; a scan that must observe an undeclared
        project sets it to ``False``. Workspace and project both carry the
        tracked Mise seeds, as governed repositories do: the rule engine runs
        ast-grep through the scanned repository's pinned lock, and a bare
        fixture resolved only a host-global binary (none on CI runners).

        Returns:
            The resulting ``tuple[Path, Path, Path]``.

        """
        workspace = TestsFlextInfraUtilitiesWorkspaceFixture.mk_project(
            tmp_path,
            "workspace",
            pyproject=pyproject,
        )
        project = workspace / project_name
        package = TestsFlextInfraUtilitiesWorkspaceFixture.src_package(
            project,
            package_name,
            pyproject=pyproject,
        )
        (project / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
        for governed_root in (workspace, project):
            TestsFlextInfraUtilitiesToolingFixture.copy_tracked_mise_seeds(
                governed_root,
            )
        if declare:
            # A governed member is a real gitlink: the rule engine elects each
            # target's runtime from Git, and only an attached member shares the
            # workspace environment the tests provision.
            TestsFlextInfraUtilitiesWorkspaceFixture.WorktreeFixture.register_checker_workspace(
                workspace,
                project,
            )
        return workspace, project, package

    @staticmethod
    def seed_workspace_root(
        workspace: Path,
        *,
        pyproject: str = "[project]\nname='workspace'\nversion='1.0.0'\n",
    ) -> None:
        """Make a workspace root the Git checkout governed roots are.

        The namespace and rule engines scan the workspace root: they open its
        Git checkout, read its project metadata and run ast-grep through its
        pinned Mise lock.
        """
        (workspace / c.PYPROJECT_FILENAME).write_text(pyproject, encoding="utf-8")
        TestsFlextInfraUtilitiesToolingFixture.copy_tracked_mise_seeds(workspace)
        TestsFlextInfraUtilitiesGit.initialize_git_repo(workspace)

    @staticmethod
    def write_standalone_workspace_manifest(
        project_dir: Path,
        name: str,
        *,
        extra_verbs: tuple[p.Infra.MakeVerbSpec, ...] = (),
        role: c.Infra.MakeProfile = c.Infra.MakeProfile.STANDALONE,
        declaration: StandaloneManifestDeclaration | None = None,
    ) -> Path:
        """Write the declared ``config/workspace.yaml`` of one standalone repository.

        The Makefile projection reads declarations only, so this fixture is
        the complete topology input for ``codegen conform --what makefile
        --scope self``. Every value is derived from the same typed SSOT the
        production loader validates against, never frozen by hand.

        ``extra_verbs`` declares the repository-owned public Make verbs the
        managed Makefile renders into its help block, so a caller controls
        real rendered content through the declaration the loader validates.

        ``declaration`` groups the remaining optional knobs. Its
        ``cli_module`` declares whether an existing package ships its cli
        entry module; ``None`` keeps the project model's own default. Its
        ``gascity_enabled`` declares the Gas City participation of a
        repository that participates in Beads; ``None`` writes no overlay at
        all (the fleet default). An overlay states every participation
        explicitly: its Beads default is off, and Gas City requires Beads.

        Returns:
            The resulting ``Path``.

        """
        fixture = TestsFlextInfraUtilitiesWorkspaceFixture
        resolved = (
            fixture.StandaloneManifestDeclaration()
            if declaration is None
            else declaration
        )
        repository = TestsFlextInfraUtilitiesProjectFixture.repository_ref(
            name,
            role=role,
        )
        if extra_verbs:
            repository = repository.model_copy(update={"extra_verbs": extra_verbs})
        project = TestsFlextInfraUtilitiesProjectFixture.project_spec(name)
        if resolved.upstream is not None:
            project = project.model_copy(update={"upstream": resolved.upstream})
        if resolved.inherited_facets:
            project = project.model_copy(
                update={"inherited_facets": tuple(resolved.inherited_facets)},
            )
        if resolved.cli_module is not None:
            project = project.model_copy(update={"cli_module": resolved.cli_module})
        if resolved.root_modules or resolved.root_packages:
            project = project.model_copy(
                update={
                    "root_modules": tuple(resolved.root_modules),
                    "root_packages": tuple(resolved.root_packages),
                },
            )
        if resolved.repository_namespace_packages:
            project = project.model_copy(
                update={
                    "repository_namespace_packages": tuple(
                        resolved.repository_namespace_packages,
                    ),
                },
            )
        if resolved.packaged_data_paths:
            project = project.model_copy(
                update={"packaged_data_paths": tuple(resolved.packaged_data_paths)},
            )
        if resolved.packaged_data_excludes:
            project = project.model_copy(
                update={
                    "packaged_data_excludes": tuple(resolved.packaged_data_excludes),
                },
            )
        manifest = m.Infra.WorkspaceManifestSpec.model_validate({
            "version": (c.Infra.WORKSPACE_MANIFEST_VERSION),
            "name": (name),
            "repository": (repository),
            "project": (project),
        })
        if resolved.gascity_enabled is not None:
            manifest = manifest.model_copy(
                update={
                    "repository_policy_overlays": (
                        m.Infra.RepositoryPolicyOverlaySpec(
                            project=name,
                            beads_enabled=True,
                            gascity_enabled=resolved.gascity_enabled,
                        ),
                    ),
                },
            )
        config_dir = project_dir / c.CONFIG_DIR_NAME
        config_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = config_dir / c.Infra.WORKSPACE_MANIFEST_FILENAME
        tm.ok(u.Cli.yaml_dump(manifest_path, manifest.model_dump(mode="json")))
        return manifest_path

    @staticmethod
    def declared_requirements(distribution: str) -> Sequence[str]:
        """Declare the governed tooling suppliers a fixture project depends on.

        The set derives from the scaffold dev group and the declared infra
        repository, each pinned to its fixture provider URL and line; the
        project itself is never its own supplier.

        Returns:
            The resulting ``Sequence[str]``.

        """
        fixture = TestsFlextInfraUtilitiesProjectFixture
        names = {
            config.Infra.codegen.infra_repository.distribution,
            *(
                name
                for requirement in config.Infra.codegen.scaffold.project.dev
                if (name := u.Infra.dep_name(requirement)) is not None
                and name.startswith("flext-")
            ),
        } - {distribution}
        return tuple(
            f"{name} @ git+{fixture.repository_ref(name).url}@"
            f"{fixture.provider_branch()}"
            for name in sorted(names)
        )

    @staticmethod
    def standalone_workspace(
        project_dir: Path,
        name: str = "flext-demo",
    ) -> p.Infra.WorkspaceSpec:
        """Materialize and load the canonical minimal standalone fixture.

        Returns:
            The resulting ``m.Infra.WorkspaceSpec``.

        """
        fixture = TestsFlextInfraUtilitiesWorkspaceFixture
        dev = ", ".join(f'"{item}"' for item in fixture.declared_requirements(name))
        # The governed notice names the manifest's first author, so the
        # minimal project declares the fixture's own scaffold identity.
        spec = TestsFlextInfraUtilitiesProjectFixture.project_spec(name)
        python_required = config.Infra.codegen.toolchain.python_required_version
        upstream_source = TestsFlextInfraUtilitiesProjectFixture.flext_source(
            spec.upstream,
        )
        package_root = project_dir / "src" / name.replace("-", "_")
        package_root.mkdir(parents=True, exist_ok=True)
        (package_root / "__init__.py").write_text("", encoding="utf-8")
        project_spec = TestsFlextInfraUtilitiesProjectFixture.project_spec(name)
        (project_dir / c.PYPROJECT_FILENAME).write_text(
            "[project]\n"
            f'name = "{name}"\n'
            f'authors = [{{name = "{project_spec.author_name}", '
            f'email = "{project_spec.author_email}"}}]\n'
            f'license = "{project_spec.license}"\n'
            'version = "0.1.0"\n'
            f'requires-python = "{python_required}"\n'
            f'dependencies = ["{upstream_source}"]\n'
            "[dependency-groups]\n"
            f"dev = [{dev}]\n",
            encoding="utf-8",
        )
        TestsFlextInfraUtilitiesProjectFixture.write_project_beads_config(
            project_dir,
            name,
        )
        # Provider identity is declared, never a checkout path: the governed
        # HTTPS URL is the origin the manifest carries, so the workspace the
        # detector loads satisfies the canonical-HTTPS provider gate (a bare
        # ``str(root)`` origin reads as a path, not an identity).
        TestsFlextInfraUtilitiesGit.initialize_git_repo(
            project_dir,
            origin_url=(
                f"{TestsFlextInfraUtilitiesProjectFixture.provider().base_url.rstrip('/')}/"
                f"{name}.git"
            ),
        )
        origin = tm.ok(
            u.Infra.git_remote_url(
                m.Infra.GitRemoteUrlRequest(
                    repo_root=project_dir,
                    remote=c.Infra.GIT_ORIGIN,
                ),
            ),
        )
        TestsFlextInfraUtilitiesProjectFixture.write_workspace_manifest(
            project_dir,
            name,
            url=origin.text.strip(),
        )
        workspace = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(project_dir))
        return workspace.model_copy(
            update={
                "project": TestsFlextInfraUtilitiesProjectFixture.project_spec(
                    name,
                ),
            },
        )

    @staticmethod
    def required_beads(workspace: p.Infra.WorkspaceSpec) -> p.Infra.BeadsProjectSpec:
        """Return the ledger identity the observed loader must always resolve.

        Callers use this only for fixtures that explicitly enable Beads.

        Returns:
            The ledger identity the observed loader must always resolve.

        Raises:
            ValueError: If test fixture requires Beads participation.

        """
        if workspace.beads is None:
            msg = "test fixture requires Beads participation"
            raise ValueError(msg)
        return workspace.beads

    @staticmethod
    def to_pascal(snake: str) -> str:
        """Convert a snake-case fixture name to PascalCase.

        Returns:
            The resulting ``str``.

        """
        return "".join(part.title() for part in snake.split("_"))

    @staticmethod
    def create_codegen_project(
        *,
        tmp_path: Path,
        name: str,
        pkg_name: str,
        files: Mapping[str, str],
    ) -> Path:
        """Provide the typed test helper `create_codegen_project`.

        Returns:
            The resulting ``Path``.

        """
        project = tmp_path / name
        project.mkdir()
        (project / "Makefile").touch()
        spec = TestsFlextInfraUtilitiesProjectFixture.project_spec(name)
        (project / c.PYPROJECT_FILENAME).write_text(
            (
                f"[project]\nname='{name}'\nversion='0.1.0'\n"
                'authors = [{name = "FLEXT Team", email = "team@flext.dev"}]\n'
                f'license = "{spec.license}"\n'
                "dependencies=['flext-core>=0.1.0']\n"
            ),
            encoding="utf-8",
        )
        TestsFlextInfraUtilitiesProjectFixture.write_project_beads_config(
            project,
            name,
        )
        pkg = project / "src" / pkg_name
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").touch()
        pascal_name = TestsFlextInfraUtilitiesWorkspaceFixture.to_pascal(pkg_name)
        (pkg / "typings.py").write_text(
            "from __future__ import annotations\n\n"
            "from flext_core import FlextTypes\n\n"
            f"class {pascal_name}Types(FlextTypes):\n    pass\n\n"
            f"t = {pascal_name}Types\n\n"
            f'__all__: list[str] = ["{pascal_name}Types", "t"]\n',
            encoding="utf-8",
        )
        (pkg / "constants.py").write_text(
            "from __future__ import annotations\n\n"
            "from flext_core import FlextConstants\n\n"
            f"class {pascal_name}Constants(FlextConstants):\n    pass\n\n"
            f"c = {pascal_name}Constants\n\n"
            f'__all__: list[str] = ["{pascal_name}Constants", "c"]\n',
            encoding="utf-8",
        )
        for filename, content in files.items():
            (pkg / filename).write_text(content, encoding="utf-8")
        TestsFlextInfraUtilitiesGit.initialize_git_repo(project)
        return project

    @staticmethod
    def create_scaffolder_test_project(
        *,
        tmp_path: Path,
        with_all_modules: bool,
    ) -> Path:
        """Create a project fixture for scaffolder tests.

        Returns:
            The resulting ``Path``.

        """
        project = tmp_path / "test-project"
        project.mkdir()
        (project / "Makefile").touch()
        (project / c.PYPROJECT_FILENAME).write_text(
            ("[project]\nname='test-project'\ndependencies=['flext-core>=0.1.0']\n"),
            encoding="utf-8",
        )
        (project / c.GIT_DIR_NAME).mkdir()
        TestsFlextInfraUtilitiesProjectFixture.write_project_beads_config(
            project,
            "test-project",
        )
        pkg = project / "src" / "test_project"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").touch()
        if with_all_modules:
            for mod, _suffix, _base, _description in c.Infra.SRC_MODULES:
                (pkg / mod).write_text(
                    f"class TestProject{mod.split('.')[0].title()}:\n    pass\n",
                    encoding="utf-8",
                )
        return project

    class WorktreeFixture:
        """Provide one repository and lane-path contract without collecting tests."""

        @staticmethod
        def native_lane(
            repository: Path,
            branch: str,
            *,
            epic_lane: Path | None = None,
        ) -> Path:
            """Register ``branch`` as a native linked worktree at its canonical path.

            A test whose subject is an existing lane obtains it the way Git
            itself can: ``git worktree add -b`` at the path the production
            topology owner reserves for the branch.

            Returns:
                The registered lane path.

            """
            lane = tm.ok(
                FlextInfraWorktreeService.canonical_lane_path(
                    repository,
                    branch,
                    epic_lane,
                ),
            )
            tm.ok(
                u.Cli.run_checked(
                    [
                        c.Infra.GIT,
                        "worktree",
                        "add",
                        "-b",
                        branch,
                        str(lane),
                        c.Infra.GIT_HEAD,
                    ],
                    cwd=repository,
                ),
            )
            return lane

        @staticmethod
        def refused_lane(
            repository: Path,
            branch: str,
            *,
            reason: str,
            base: str = "HEAD",
            epic_lane: Path | None = None,
        ) -> Path:
            """Request ``ADD`` and prove the refusal left Git and disk untouched.

            The refusal must carry ``reason``, the canonical lane path must
            not exist, and the refs and worktree registry must equal their
            state before the request.

            Returns:
                The canonical lane path the refused request would have used.

            """
            state = (
                tm.ok(u.Cli.capture([c.Infra.GIT, "show-ref"], cwd=repository)),
                tm.ok(
                    u.Infra.git_list_worktrees(
                        m.Infra.GitRepoRequest(repo_root=repository),
                    ),
                ).porcelain,
            )
            result = FlextInfraWorktreeService(
                repository_root=repository,
                operation=c.Infra.WorktreeOperation.ADD,
                branch=branch,
                base=base,
                epic_lane=epic_lane,
                apply_changes=True,
            ).execute()
            tm.fail(result, has=reason)
            lane = tm.ok(
                FlextInfraWorktreeService.canonical_lane_path(
                    repository,
                    branch,
                    epic_lane,
                ),
            )
            tm.that(lane.exists(), truth=False)
            tm.that(
                (
                    tm.ok(u.Cli.capture([c.Infra.GIT, "show-ref"], cwd=repository)),
                    tm.ok(
                        u.Infra.git_list_worktrees(
                            m.Infra.GitRepoRequest(repo_root=repository),
                        ),
                    ).porcelain,
                ),
                eq=state,
            )
            return lane

        @classmethod
        def attach_member_child(cls, root: Path) -> Path:
            """Initialize the standard child member and link it to the root ledger.

            Returns:
                The resulting ``Path``.

            """
            child = root / "fixture-child"
            cls.initialize_governed_project(
                child,
                "fixture-child",
                beads=TestsFlextInfraUtilitiesWorkspaceFixture.BeadsIdentity(
                    workspace="fixture-child",
                    database="fixture_child",
                    issue_prefix="fixture-child",
                ),
                beads_owner=False,
            )
            cls.link_member_beads(
                child,
                root,
                workspace_name="fixture-workspace",
                database="fixture_workspace",
                issue_prefix="fixture-workspace",
            )
            return child

        @classmethod
        def copied_member(
            cls,
            parent: Path,
            distribution: str,
            *,
            workspace: str,
            database: str,
            issue_prefix: str,
        ) -> Path:
            """Initialize ``parent`` and copy a ledger-less governed member into it.

            The caller declares the member's Beads route and attaches it.

            Returns:
                The copied member checkout at ``apps/member``.

            """
            source = parent.parent / "child-source"
            cls.initialize_governed_project(
                source,
                "fixture-member",
                beads=TestsFlextInfraUtilitiesWorkspaceFixture.BeadsIdentity(
                    workspace="member-workspace",
                    database="member-database",
                    issue_prefix="member-prefix",
                ),
                beads_owner=False,
            )
            cls.initialize_governed_project(
                parent,
                distribution,
                beads=TestsFlextInfraUtilitiesWorkspaceFixture.BeadsIdentity(
                    workspace=workspace,
                    database=database,
                    issue_prefix=issue_prefix,
                ),
            )
            member = parent / "apps" / "member"
            member.parent.mkdir(parents=True, exist_ok=True)
            TestsFlextInfraUtilitiesToolingFixture.reflink_copy_tree(source, member)
            return member

        @staticmethod
        def _repository(tmp_path: Path) -> Path:
            repository = tmp_path / "repository"
            repository.mkdir()
            (repository / "README.md").write_text("fixture\n", encoding="utf-8")
            (repository / c.PYPROJECT_FILENAME).write_text(
                '[project]\nname = "fixture"\nversion = "0.1.0"\n'
                'description = "A standard PEP 621 description string"\n',
                encoding="utf-8",
            )
            (repository / "Makefile").write_text(
                ".PHONY: setup\n"
                "setup:\n"
                '\t@test "$(WORKSPACE)" = "$(CURDIR)"\n'
                '\t@grep -q "^\\[project\\]" "$(WORKSPACE)/pyproject.toml"\n'
                '\t@printf "setting up %s\\n" "$(WORKSPACE)"\n',
                encoding="utf-8",
            )
            # The fixture declares a governed manifest and its Beads project,
            # exactly as a real checkout does.
            TestsFlextInfraUtilitiesProjectFixture.write_workspace_manifest(
                repository,
                "fixture",
            )
            TestsFlextInfraUtilitiesWorkspaceFixture.WorktreeFixture.write_beads_project(
                repository,
                workspace="fixture",
                database="fixture-database",
                issue_prefix="fixture-prefix",
            )
            TestsFlextInfraUtilitiesGit.initialize_git_repo(repository)
            remote = tmp_path / "integration.git"
            git = TestsFlextInfraUtilitiesGit
            # A forge remote's HEAD declares its default branch.
            git.git_bootstrap(
                tmp_path,
                (
                    "init",
                    "--bare",
                    "-b",
                    TestsFlextInfraUtilitiesProjectFixture.provider_branch(),
                    str(remote),
                ),
            )
            git.git_bootstrap(
                repository,
                ("remote", "set-url", c.Infra.GIT_ORIGIN, str(remote)),
            )
            git.git_bootstrap(
                repository,
                (
                    "push",
                    c.Infra.GIT_ORIGIN,
                    "HEAD:refs/heads/"
                    + TestsFlextInfraUtilitiesProjectFixture.provider_branch(),
                ),
            )
            git.git_bootstrap(
                remote,
                (
                    "symbolic-ref",
                    "HEAD",
                    "refs/heads/"
                    + TestsFlextInfraUtilitiesProjectFixture.provider_branch(),
                ),
            )
            return repository

        @staticmethod
        def _commit_fixture(repository: Path, message: str) -> None:
            """Commit one deliberate fixture mutation."""
            tm.ok(
                u.Cli.run_checked(
                    [c.Infra.GIT, "add", "Makefile", c.PYPROJECT_FILENAME, "config"],
                    cwd=repository,
                ),
            )
            tm.ok(
                u.Cli.run_checked(
                    [c.Infra.GIT, "commit", "-m", message],
                    cwd=repository,
                ),
            )
            TestsFlextInfraUtilitiesGit.git_bootstrap(
                repository,
                (
                    "push",
                    c.Infra.GIT_ORIGIN,
                    "HEAD:refs/heads/"
                    + TestsFlextInfraUtilitiesProjectFixture.provider_branch(),
                ),
            )

        @classmethod
        def conformed_root(
            cls, tmp_path: Path, session_runtime: p.Tests.SessionRuntime
        ) -> Path:
            """Materialize one governed project and conform it to a fixed point.

            Returns:
                The resulting ``Path``.

            """
            root = tmp_path / "repo"
            cls.initialize_governed_project(
                root,
                "fixture-project",
                beads=TestsFlextInfraUtilitiesWorkspaceFixture.BeadsIdentity(
                    workspace="fixture-workspace",
                    database="fixture-database",
                    issue_prefix="fixture-prefix",
                ),
            )
            TestsFlextInfraUtilitiesGit.commit_git_changes(
                root,
                "Declare project identity",
            )
            tm.ok(
                TestsFlextInfraUtilitiesToolingFixture.create_python_environment(
                    root,
                    dependency_projects=(
                        TestsFlextInfraUtilitiesToolingFixture.python_dependency_projects(
                            root
                        )
                    ),
                    session_runtime=session_runtime,
                )
            )
            tm.ok(
                infra.codegen_conform(
                    TestsFlextInfraUtilitiesCodegen.conform_request(
                        root,
                        scope=c.Infra.CodegenConformScope.SELF,
                        mode=c.Infra.CodegenConformMode.APPLY,
                    ),
                ),
            )
            return root

        @classmethod
        def write_python_project(
            cls,
            root: Path,
            distribution: str,
            runtime_requirements: tuple[str, ...] = (),
        ) -> Path:
            """Write the minimum typed project used by real Git fixtures.

            The internal dependency declares its own direct Git source: the
            requirement line is the authority conform canonicalizes, and a
            source-less internal dependency fails loudly.

            Returns:
                The resulting ``Path``.

            """
            root.mkdir(parents=True, exist_ok=True)
            pyproject = root / c.PYPROJECT_FILENAME
            repository_url = cls.governed_repository_url(distribution)
            provider = TestsFlextInfraUtilitiesProjectFixture.provider()
            internal_source = (
                f"git+{provider.base_url.rstrip('/')}/flext-core.git@"
                f"{TestsFlextInfraUtilitiesProjectFixture.provider_branch()}"
            )
            workspace_fixture = TestsFlextInfraUtilitiesWorkspaceFixture
            tooling_requirements = ", ".join(
                f'"{item}"'
                for item in workspace_fixture.declared_requirements(distribution)
            )
            tooling = f"\n[dependency-groups]\ndev = [{tooling_requirements}]\n"
            # A governed project always declares its description: the derived
            # render identity reads it and rejects an empty one, exactly as it
            # does for a real checkout.
            # Why: conform's existing-checkout ProjectSpec derives authors, the
            # license and upstream from live PEP 621 metadata (no fabricated
            # spec) — every governed fixture must declare all three.
            python_required = config.Infra.codegen.toolchain.python_required_version
            spec = TestsFlextInfraUtilitiesProjectFixture.project_spec(
                distribution,
            )
            dependencies = ", ".join(
                f'"{item}"'
                for item in (f"flext-core @ {internal_source}", *runtime_requirements)
            )
            pyproject.write_text(
                f'[project]\nname = "{distribution}"\n'
                f'version = "{config.Infra.initial_project_version}"\n'
                f'description = "{distribution} governed fixture"\n'
                f'requires-python = "{python_required}"\n'
                'authors = [{name = "FLEXT Team", email = "team@flext.dev"}]\n'
                f'license = "{spec.license}"\n'
                f"dependencies = [{dependencies}]\n"
                f'[project.urls]\nRepository = "{repository_url}"\n{tooling}',
                encoding="utf-8",
            )
            package = root / "src" / distribution.replace("-", "_")
            package.mkdir(parents=True)
            (package / "__init__.py").write_text("", encoding="utf-8")
            return pyproject

        @staticmethod
        def governed_repository_url(distribution: str) -> str:
            """Build a fixture repository URL from the declared fixture provider.

            Returns:
                The resulting ``str``.

            """
            provider = TestsFlextInfraUtilitiesProjectFixture.provider()
            return f"{provider.base_url.rstrip('/')}/{distribution}.git"

        @classmethod
        def link_member_beads(
            cls,
            member: Path,
            workspace: Path,
            *,
            workspace_name: str,
            database: str,
            issue_prefix: str,
        ) -> Path:
            """Create the checked-in member route to the workspace-owned ledger.

            Returns:
                The resulting ``Path``.

            """
            member.mkdir(parents=True, exist_ok=True)
            route = member / ".beads"
            route.symlink_to(os.path.relpath(workspace / ".beads", member))
            cls.write_beads_project(
                member,
                workspace=workspace_name,
                database=database,
                issue_prefix=issue_prefix,
            )
            return route

        @staticmethod
        def write_beads_project(
            root: Path,
            *,
            workspace: str,
            database: str,
            issue_prefix: str,
            custom_issue_types: tuple[str, ...] = (),
        ) -> Path:
            """Write one repository-local Beads identity input.

            Returns:
                The resulting ``Path``.

            """
            path = root / "config" / "beads.yaml"
            payload: t.JsonDict = {
                "version": 1,
                "workspace": workspace,
                "database": database,
                "issue_prefix": issue_prefix,
            }
            if custom_issue_types:
                payload["custom_issue_types"] = [*custom_issue_types]
            tm.ok(u.Cli.yaml_dump(path, payload))
            return path

        @classmethod
        def register_checker_workspace(cls, root: Path, *projects: Path) -> None:
            """Make ``root`` a checkout and each project a registered submodule.

            The checker elects every project's runtime from Git, as in a real
            workspace, so plain project directories under a non-Git root fail.
            """
            for project in projects:
                TestsFlextInfraUtilitiesGit.initialize_git_repo(
                    project,
                    origin_url=cls.governed_repository_url(project.name),
                )
            # The root is initialized after its members, so it records them
            # as gitlinks rather than as tracked files.
            TestsFlextInfraUtilitiesGit.initialize_git_repo(root)
            for project in projects:
                cls.attach_submodule(
                    root,
                    project,
                    distribution=project.name,
                    relative_path=project.relative_to(root).as_posix(),
                )

        @classmethod
        def attach_submodule(
            cls,
            parent: Path,
            member: Path,
            *,
            distribution: str,
            relative_path: str,
        ) -> None:
            """Declare and commit ``member`` as a real gitlink of ``parent``."""
            _ = TestsFlextInfraUtilitiesProjectFixture.provider()
            for key, value in (
                ("path", relative_path),
                ("url", cls.governed_repository_url(distribution)),
                (
                    "branch",
                    TestsFlextInfraUtilitiesProjectFixture.provider_branch(),
                ),
            ):
                _ = TestsFlextInfraUtilitiesGit.git_run(
                    parent,
                    "config",
                    "--file",
                    c.Infra.GITMODULES,
                    f"submodule.{distribution}.{key}",
                    value,
                )
            # A workspace parent declares its own role as workspace: the
            # manifest must agree with the topology the detector observes.
            TestsFlextInfraUtilitiesProjectFixture.write_workspace_manifest(
                parent,
                cls.declared_manifest_name(parent),
                role=c.Infra.MakeProfile.WORKSPACE,
            )
            member_head = TestsFlextInfraUtilitiesGit.git_capture(
                member,
                "rev-parse",
                c.Infra.GIT_HEAD,
            )
            _ = TestsFlextInfraUtilitiesGit.git_run(
                parent,
                "add",
                c.Infra.GITMODULES,
            )
            _ = TestsFlextInfraUtilitiesGit.git_run(
                parent,
                "update-index",
                "--add",
                "--cacheinfo",
                f"160000,{member_head.strip()},{relative_path}",
            )
            _ = TestsFlextInfraUtilitiesGit.git_run(
                parent,
                "commit",
                "--quiet",
                "-m",
                "attach member",
            )

        @classmethod
        def governed_workspace(
            cls,
            parent: Path,
            directory: str,
            *,
            distribution: str = "fixture-workspace",
            beads: TestsFlextInfraUtilitiesWorkspaceFixture.BeadsIdentity | None = None,
        ) -> Path:
            """Initialize one governed checkout at ``parent/directory`` and return it.

            Returns:
                The resulting ``Path``.

            """
            fixture = TestsFlextInfraUtilitiesWorkspaceFixture
            resolved = (
                fixture.BeadsIdentity(
                    workspace="fixture-workspace",
                    database="fixture_workspace",
                    issue_prefix="fixture-workspace",
                )
                if beads is None
                else beads
            )
            root = parent / directory
            _ = cls.initialize_governed_project(
                root,
                distribution,
                beads=resolved,
            )
            return root

        @classmethod
        def self_named_project(cls, root: Path, name: str) -> Path:
            """Initialize one governed repository with a name-derived Beads identity.

            Returns:
                The initialized repository root.

            """
            _ = cls.initialize_governed_project(
                root,
                name,
                beads=TestsFlextInfraUtilitiesWorkspaceFixture.BeadsIdentity(
                    workspace=f"{name}-workspace",
                    database=f"{name}-database",
                    issue_prefix=f"{name}-prefix",
                ),
            )
            return root

        @classmethod
        def governed_workspace_with_member(
            cls,
            root: Path,
            *,
            workspace: str = "sample-workspace",
            member: str = "sample-member",
            database: str = "sample_workspace",
            issue_prefix: str = "sample",
        ) -> Path:
            """Compose one governed workspace root with one attached member.

            The root declares its own project with the workspace role, exactly
            as the real composed root does, and the member is a real gitlink
            declared in the root's ``.gitmodules``.

            Returns:
                The attached member checkout path.

            """
            fixture = TestsFlextInfraUtilitiesWorkspaceFixture
            identity = fixture.BeadsIdentity(
                workspace=workspace,
                database=database,
                issue_prefix=issue_prefix,
            )
            for checkout, distribution in ((root, workspace), (root / member, member)):
                _ = cls.initialize_governed_project(
                    checkout,
                    distribution,
                    beads=identity,
                )
            cls.attach_submodule(
                root,
                root / member,
                distribution=member,
                relative_path=member,
            )
            fixture = TestsFlextInfraUtilitiesWorkspaceFixture
            _ = fixture.write_standalone_workspace_manifest(
                root,
                workspace,
                role=c.Infra.MakeProfile.WORKSPACE,
            )
            return root / member

        @classmethod
        def initialize_governed_project(
            cls,
            root: Path,
            distribution: str,
            *,
            beads: TestsFlextInfraUtilitiesWorkspaceFixture.BeadsIdentity,
            custom_issue_types: tuple[str, ...] = (),
            beads_owner: bool = True,
        ) -> Path:
            """Create one self-identifying governed project with a real Git origin.

            Every governed repository commits its own checksum-verified Mise seeds;
            ``codegen conform`` validates them and never mints them, so the fixture
            carries them exactly as a real checkout does.

            Returns:
                The resulting ``Path``.

            """
            pyproject = cls.write_python_project(root, distribution)
            TestsFlextInfraUtilitiesToolingFixture.copy_tracked_mise_seeds(root)
            if beads_owner:
                cls.write_beads_project(
                    root,
                    workspace=beads.workspace,
                    database=beads.database,
                    issue_prefix=beads.issue_prefix,
                    custom_issue_types=custom_issue_types,
                )
            TestsFlextInfraUtilitiesProjectFixture.write_workspace_manifest(
                root,
                distribution,
            )
            TestsFlextInfraUtilitiesGit.initialize_git_repo(
                root,
                origin_url=cls.governed_repository_url(distribution),
            )
            baseline = tm.ok(
                u.Cli.capture([c.Infra.GIT, "rev-parse", "HEAD"], cwd=root),
            )
            tm.ok(
                u.Cli.run_checked(
                    [
                        c.Infra.GIT,
                        "config",
                        "remote.origin.skipDefaultUpdate",
                        c.ParserBooleanToken.TRUE,
                    ],
                    cwd=root,
                ),
            )
            tm.ok(
                u.Cli.run_checked(
                    [
                        c.Infra.GIT,
                        "update-ref",
                        (
                            "refs/remotes/origin/"
                            f"{TestsFlextInfraUtilitiesProjectFixture.provider_branch()}"
                        ),
                        baseline,
                    ],
                    cwd=root,
                ),
            )
            return pyproject

        @staticmethod
        def declared_manifest_name(root: Path) -> str:
            """Return the name the root's manifest already declares.

            The Git origin was minted from that distribution; the checkout
            directory name is arbitrary in tmp fixtures and never the identity.

            Returns:
                The name the root's manifest already declares.

            """
            existing = root / "config" / "workspace.yaml"
            if not existing.is_file():
                return root.name
            loaded = tm.ok(u.Cli.config_load(existing, expand_env=False))
            loaded_name = loaded.data.get("name")
            if isinstance(loaded_name, str) and loaded_name:
                return loaded_name
            return root.name

        @classmethod
        def write_gitmodules(cls, root: Path, projects: tuple[str, ...]) -> Path:
            """Declare governed subprojects with the declared fixture contract.

            Returns:
                The resulting ``Path``.

            """
            _ = TestsFlextInfraUtilitiesProjectFixture.provider()
            path = root / c.Infra.GITMODULES
            path.write_text(
                "".join(
                    (
                        f'[submodule "{project}"]\n'
                        f"\tpath = {project}\n"
                        f"\turl = {cls.governed_repository_url(project)}\n"
                        "\tbranch = "
                        f"{TestsFlextInfraUtilitiesProjectFixture.provider_branch()}\n"
                    )
                    for project in projects
                ),
                encoding="utf-8",
            )
            # Declaring members makes this root a workspace: its own manifest
            # must declare the same role or the detector rejects the drift. The
            # rewrite keeps the distribution the root already declared (its Git
            # origin was minted from it); the checkout directory name is
            # arbitrary in tmp fixtures and must never become the identity. A
            # .gitmodules without members declares no topology change, so the
            # root stays standalone.
            declared = cls.declared_manifest_name(root)
            role = (
                c.Infra.MakeProfile.WORKSPACE
                if projects
                else c.Infra.MakeProfile.STANDALONE
            )
            TestsFlextInfraUtilitiesProjectFixture.write_workspace_manifest(
                root,
                declared,
                role=role,
            )
            return path

        @staticmethod
        def repository_snapshot(
            root: Path,
        ) -> tuple[tuple[tuple[str, bytes], ...], str]:
            """Capture all repository bytes and porcelain status.

            Git metadata is excluded; every runtime-state owner lives outside the
            repository checkout by construction.

            Returns:
                The resulting ``tuple[tuple[tuple[str, bytes], ...], str]``.

            """
            excluded_roots = frozenset({c.Infra.GIT_DIR})
            tree = tuple(
                sorted(
                    (path.relative_to(root).as_posix(), path.read_bytes())
                    for path in root.rglob("*")
                    if path.is_file()
                    and not excluded_roots.intersection(path.relative_to(root).parts)
                ),
            )
            status = tm.ok(
                u.Cli.capture(
                    [c.Infra.GIT, "status", "--porcelain=v1", "--untracked-files=all"],
                    cwd=root,
                ),
            )
            return tree, status


__all__: list[str] = ["TestsFlextInfraUtilitiesWorkspaceFixture"]
