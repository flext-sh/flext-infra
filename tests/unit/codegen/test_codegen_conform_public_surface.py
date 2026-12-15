"""Public surface contract of the conform verb: docs, CLI routing, dependency scope.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import difflib
import os
import shutil
import stat
from pathlib import Path

import flext_infra
from flext_infra import FlextInfraConfig, config, infra
from flext_infra.codegen import FlextInfraCodegenConform, FlextInfraCodegenMakeBootstrap
from flext_infra.services import FlextInfraCodegenRoutes
from tests import c, m, p, t, tm, u
from tests.unit.codegen.conform_support import TestsFlextInfraConformSupport

pytestmark = [flext_infra.FlextInfraTestRunner.nodes.mark.slow]


class TestsFlextInfraCodegenConformPublicSurface:
    """The conform public surface: docs bootstrap, CLI routing, dependency scope."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_all_surfaces_plan_the_workspace_root_envrc(tmp_path: Path) -> None:
        """A workspace ALL plan never drops the root repository's envrc surface."""
        plan = u.Tests.scaffold_plan(tmp_path, members=("member-a",))
        root_envrc = (tmp_path / c.Infra.ENVRC_FILENAME).resolve()
        planned = tuple(file.path.resolve() for file in plan.files)
        tm.that(
            root_envrc in planned,
            eq=True,
            msg=f"root envrc missing from the ALL plan: {root_envrc}",
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_complete_bootstrap_plans_initializers_without_removed_owners(
        infra_git_repo: Path,
    ) -> None:
        """The planned initializer exports new owners, never removed ones."""
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        package = root / c.Infra.DEFAULT_SRC_DIR / config.Infra.name.replace("-", "_")
        auxiliary = package / "admission_probe"
        auxiliary.mkdir()
        initializer = auxiliary / c.Infra.INIT_PY
        initializer.write_text(
            f"{c.Infra.AUTOGEN_HEADER}\n"
            "from .removed import Replacement\n"
            "__all__ = ['Replacement']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        provider = auxiliary / "replacement.py"
        provider.write_text(
            "class Replacement:\n    pass\n__all__ = ['Replacement']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.git_bootstrap(
            root,
            ("add", "--", str(package.relative_to(root))),
        )
        before = tm.ok(u.Cli.atomic_read_binary_file_state(initializer, required=True))
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.ALL,
            scope=c.Infra.CodegenConformScope.SELF,
        )
        plan = tm.ok(
            u.Tests.conform_plan_result(root, request),
        )
        projected = next(file for file in plan.files if file.path == initializer)
        tm.that(projected.before, eq=before)
        tm.fail(b".removed" in tm.not_none(projected.desired_content))
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(initializer, required=True)),
            eq=before,
        )
        tm.ok(u.Infra.publish_codegen_plans(root, (projected,)))
        tm.that(
            u.Tests.run_lazy_init_probe(
                f"from {package.name}.{auxiliary.name} import Replacement\n"
                "print(Replacement.__name__)\n",
                python_paths=(str(root / c.Infra.DEFAULT_SRC_DIR),),
                cwd=root,
            ),
            eq=["Replacement"],
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dependency_apply_rejects_before_creating_target(tmp_path: Path) -> None:
        """A prohibited partial publication never initializes its target."""
        root = tmp_path / "uninitialized"
        result = infra.codegen_conform(
            u.Tests.conform_request(
                root,
                what=c.Infra.CodegenConformSurface.DEPENDENCIES,
                scope=c.Infra.CodegenConformScope.SELF,
                mode=c.Infra.CodegenConformMode.APPLY,
            ),
        )
        tm.ok(result.failure)
        tm.fail(root.exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "surface", tuple(c.Infra.CodegenConformSurface)
    )
    def test_request_constraints_follow_surface_contracts(
        tmp_path: Path,
        surface: c.Infra.CodegenConformSurface,
    ) -> None:
        """Every closed surface retains its typed selectors and scope boundary."""
        module = None
        if surface in c.Infra.FILE_ONLY_SURFACES:
            module = (
                "selected"
                if surface is c.Infra.CodegenConformSurface.FACADES
                else f"selected/{c.Infra.INIT_PY}"
            )
        request = m.Infra.CodegenGenerateRequest(
            root=tmp_path,
            what=surface,
            module=module,
        )
        restored = m.Infra.CodegenGenerateRequest.model_validate_json(
            request.model_dump_json(),
        )
        tm.ok(restored.what is surface)
        tm.ok(restored.scope is request.scope)
        if surface is c.Infra.CodegenConformSurface.FACADES:
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match=r"requires.*--module"
            ):
                m.Infra.CodegenGenerateRequest(root=tmp_path, what=surface)
        if surface in c.Infra.SELF_SCOPE_SURFACES | c.Infra.FILE_ONLY_SURFACES:
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="self repository scope"
            ):
                m.Infra.CodegenGenerateRequest(
                    root=tmp_path,
                    what=surface,
                    module=module,
                    scope=c.Infra.CodegenConformScope.ALL,
                )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bootstrap_uses_detected_kind_without_authoring_a_declaration(
        infra_git_repo: Path,
    ) -> None:
        """Native bootstrap consumes project facts and preserves other owners."""
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        _library, own, _local = FlextInfraConfig.config_layer_paths_for_repository(
            root,
            filename=c.Infra.CODEGEN_CONFIG_FILENAME,
        )
        sibling = root.parent / "unselected-config.yaml"
        sibling.write_text("OtherOwner:\n  enabled: true\n", encoding="utf-8")
        sibling_before = sibling.read_bytes()

        before = tm.ok(u.Cli.atomic_read_binary_file_state(own, required=False))
        tm.ok(FlextInfraCodegenMakeBootstrap(repository_root=root).execute())

        declaration = tm.ok(u.Infra.load_repository_declaration_inputs(root))
        tm.that(declaration.kind, eq=u.Infra.detected_project_kind(root))
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(own, required=False)), eq=before
        )
        tm.that(sibling.read_bytes(), eq=sibling_before)
        tm.ok(FlextInfraCodegenMakeBootstrap(repository_root=root).execute())
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(own, required=False)), eq=before
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_make_bootstrap_check_is_repeatable_and_read_only(
        infra_git_repo: Path,
    ) -> None:
        """Init restores coherent bootstrap inputs and preserves overlays and locks."""
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        codegen = tm.ok(u.Infra.load_codegen_inputs(root)).spec
        mise = root / c.Infra.MISE_TOML_FILENAME
        mise.write_text(
            f'[tools]\n"{codegen.toolchain.mise_selector}" = "0.0.0"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        legacy_envrc = 'eval "$("${HOME}/.local/bin/mise" env --shell bash)"\n'
        (root / c.Infra.ENVRC_FILENAME).write_text(
            legacy_envrc, encoding=c.DEFAULT_ENCODING
        )
        node_version = "26"
        project_tools: t.JsonDict = {"node": {"version": node_version}}
        overlay = root / c.CONFIG_DIR_NAME / "tooling.yaml"
        overlay.parent.mkdir(exist_ok=True)
        tm.ok(
            u.Cli.yaml_dump(
                overlay, {"ManagedArtifacts": {"Mise": {"tools": project_tools}}}
            )
        )
        locked_inputs = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(root / name, required=False))
            for name in (c.Infra.MISE_LOCK_FILENAME, c.Infra.UV_LOCK_FILENAME)
        )
        tm.ok(FlextInfraCodegenMakeBootstrap(repository_root=root).execute())
        tools = u.Tests.toml_table_at(
            mise.read_text(encoding=c.DEFAULT_ENCODING), "tools"
        )
        tm.that(
            tools[codegen.toolchain.mise_selector], eq=codegen.toolchain.mise_version
        )
        tm.that(tools["node"], eq=node_version)
        tm.that(
            (root / c.Infra.ENVRC_FILENAME).read_text(encoding=c.DEFAULT_ENCODING),
            lacks=legacy_envrc,
        )
        tm.ok(u.Cli.atomic_verify_binary_file_states(locked_inputs))
        for _ in range(2):
            before = tuple(
                tm.ok(u.Cli.atomic_read_binary_file_state(root / name, required=True))
                for name in codegen.templates.artifact_closure(
                    c.Infra.MAKEFILE_BOOTSTRAP_DESTINATIONS
                )
            )
            tm.ok(
                FlextInfraCodegenMakeBootstrap(
                    repository_root=root,
                    check_only=True,
                ).execute(),
            )
            tm.ok(u.Cli.atomic_verify_binary_file_states((*locked_inputs, *before)))
            rejected = infra.codegen_conform(
                u.Tests.conform_request(
                    root,
                    what=c.Infra.CodegenConformSurface.ALL,
                    scope=c.Infra.CodegenConformScope.SELF,
                    mode=c.Infra.CodegenConformMode.CHECK,
                ),
            )
            tm.ok(rejected.failure)
            tm.ok(FlextInfraCodegenMakeBootstrap(repository_root=root).execute())
            tm.ok(u.Cli.atomic_verify_binary_file_states((*locked_inputs, *before)))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bootstrap_check_rejects_output_drift_without_republishing(
        infra_git_repo: Path,
    ) -> None:
        """Observational bootstrap rejects a drifted destination and keeps it."""
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        tm.ok(FlextInfraCodegenMakeBootstrap(repository_root=root).execute())
        target = root / c.Infra.MAKEFILE_FILENAME
        target.write_bytes(target.read_bytes() + b"\n# publication drift\n")
        before = tm.ok(u.Cli.atomic_read_binary_file_state(target, required=True))
        result = FlextInfraCodegenMakeBootstrap(
            repository_root=root,
            check_only=True,
        ).execute()
        tm.ok(result.failure)
        tm.ok(u.Cli.atomic_verify_binary_file_states((before,)))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_complete_fleet_apply_reaches_a_check_fixed_point(
        installed_artifact_consumer: Path,
    ) -> None:
        """Complete ALL publication leaves ALL and SELF checks without effects."""
        root = installed_artifact_consumer
        TestsFlextInfraConformSupport.standalone_workspace(root)
        declared = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.ALL,
            scope=c.Infra.CodegenConformScope.ALL,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        request = m.Infra.CodegenConformRequest.model_validate_json(
            declared.model_dump_json(),
        )
        tm.ok(infra.codegen_conform(request))
        before = TestsFlextInfraConformSupport.project_tree(root)
        for scope in (
            c.Infra.CodegenConformScope.ALL,
            c.Infra.CodegenConformScope.SELF,
        ):
            checked = tm.ok(
                infra.codegen_conform(
                    u.Tests.conform_request(
                        root,
                        what=c.Infra.CodegenConformSurface.ALL,
                        scope=scope,
                        mode=c.Infra.CodegenConformMode.CHECK,
                    ),
                ),
            )
            tm.that(checked.written_files, eq=())
        tm.that(TestsFlextInfraConformSupport.project_tree(root), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "marker", ["<<<<<<< HEAD", "=======", ">>>>>>> incoming"]
    )
    def test_envrc_bootstrap_preserves_other_surfaces_and_converges(
        infra_git_repo: Path,
        marker: str,
    ) -> None:
        """Recover activation without parsing dependencies or touching local inputs."""
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        destination = root / c.Infra.ENVRC_FILENAME
        tm.ok(u.Cli.atomic_write_text_file(destination, f"{marker}\n"))
        local = root / ".envrc.local"
        tm.ok(u.Cli.atomic_write_text_file(local, "export BOOTSTRAP_PROBE=preserved\n"))
        before = TestsFlextInfraConformSupport.project_tree(root)
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.ENVRC,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        result = tm.ok(infra.codegen_conform(request))
        tm.that(result.written_files, eq=(destination,))
        tm.ok(
            u.Cli.run(["bash", "-n", str(destination)], m.Cli.RunRequest(cwd=root)).map(
                lambda _: True
            )
        )
        after = TestsFlextInfraConformSupport.project_tree(root)
        tm.that(
            tuple(item for item in after if item[0] != destination.name),
            eq=tuple(item for item in before if item[0] != destination.name),
        )
        tm.that(tm.ok(infra.codegen_conform(request)).written_files, eq=())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_envrc_publication_authorizes_through_the_locked_direnv(
        infra_git_repo: Path,
        tmp_path: Path,
    ) -> None:
        """Publishing activation never selects a direnv from the host PATH."""
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        destination = root / c.Infra.ENVRC_FILENAME
        tm.ok(u.Cli.atomic_write_text_file(destination, "# stale activation\n"))
        host_bin = tmp_path / "host-bin"
        u.Tests.write_executable(
            host_bin / "direnv",
            "#!/bin/sh\nprintf 'host-direnv-selected\\n' >&2\nexit 97\n",
        )
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.ENVRC,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        with u.Tests.env_vars_context({
            "PATH": os.pathsep.join((str(host_bin), os.environ["PATH"])),
            config.Infra.codegen.make.ci.variable: "",
        }):
            result = infra.codegen_conform(request)
        tm.that(tm.ok(result).written_files, eq=(destination,))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "scope",
        [c.Infra.CodegenConformScope.DECLARED, c.Infra.CodegenConformScope.ALL],
    )
    def test_envrc_bootstrap_rejects_fleet_scope(
        scope: c.Infra.CodegenConformScope,
    ) -> None:
        """Recovery cannot widen activation publication to another checkout."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="envrc requires the self repository scope"
        ):
            u.Tests.conform_request(
                Path.cwd(),
                what=c.Infra.CodegenConformSurface.ENVRC,
                scope=scope,
                mode=c.Infra.CodegenConformMode.APPLY,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "initial_state", ["invalid", "absent", "wrong-mode"]
    )
    def test_mise_config_repairs_invalid_toml_without_touching_other_surfaces(
        infra_git_repo: Path,
        initial_state: str,
    ) -> None:
        """Repair bytes and mode through the leased transaction, then converge."""
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        destination = root / c.Infra.MISE_TOML_FILENAME
        desired_mode = next(
            item.mode
            for item in config.Infra.codegen.managed_file_specs
            if item.path == Path(destination.name)
        )
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.MISE_CONFIG,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        if initial_state == "invalid":
            tm.ok(
                u.Cli.atomic_write_text_file(
                    destination, '[tools]\npython="a"\npython="b"\n'
                )
            )
        elif initial_state == "absent" and destination.exists():
            destination.unlink()
        if initial_state == "wrong-mode":
            tm.ok(infra.codegen_conform(request))
            destination.chmod(desired_mode ^ stat.S_IWGRP)
        before = TestsFlextInfraConformSupport.project_tree(root)
        result = tm.ok(infra.codegen_conform(request))
        tm.that(result.written_files, eq=(destination,))
        tm.that(stat.S_IMODE(destination.stat().st_mode), eq=desired_mode)
        payload = u.Cli.toml_mapping_from_text(destination.read_text(encoding="utf-8"))
        tm.ok(payload is not None)
        tools = u.Tests.toml_table_at(destination.read_text(encoding="utf-8"), "tools")
        tm.that(
            set(tools),
            eq={
                "python",
                config.Infra.codegen.toolchain.mise_selector,
                *config.Infra.codegen.toolchain.tool_keys.values(),
            },
        )
        after = TestsFlextInfraConformSupport.project_tree(root)
        tm.that(
            tuple(item for item in after if item[0] != destination.name),
            eq=tuple(item for item in before if item[0] != destination.name),
        )
        tm.that(tm.ok(infra.codegen_conform(request)).written_files, eq=())
        tm.that(stat.S_IMODE(destination.stat().st_mode), eq=desired_mode)

    @staticmethod
    def _workspace_fixture(tmp_path: Path) -> tuple[Path, p.Infra.WorkspaceSpec]:
        """Scaffold the governed workspace fixture.

        Returns:
            The workspace root and its typed spec.

        """
        root_repository = u.Tests.repository_ref("flext")
        member = u.Tests.repository_ref("flext-sample", path=Path("flext-sample"))
        workspace = u.Tests.workspace_spec(
            root_repository,
            project=u.Tests.project_spec("flext"),
            subprojects=(member,),
        )
        root = tmp_path / "flext"
        root.mkdir()
        u.Tests.initialize_git_repo(root, origin_url=root_repository.url)
        u.Tests.write_standalone_workspace_manifest(
            root,
            root_repository.name,
            role=root_repository.role,
        )
        u.Tests.write_project_beads_config(root, root_repository.name)
        member_root = root / member.path
        beads = tm.not_none(workspace.beads)
        u.Tests.WorktreeFixture.initialize_governed_project(
            member_root,
            member.distribution,
            beads=u.Tests.BeadsIdentity(
                workspace=beads.workspace,
                database=beads.database,
                issue_prefix=beads.issue_prefix,
            ),
        )
        u.Tests.WorktreeFixture.attach_submodule(
            root,
            member_root,
            distribution=member.distribution,
            relative_path=member.path.as_posix(),
        )
        u.Tests.copy_tracked_mise_seeds(root)
        u.Tests.provision_runtime_environment(root)
        return root, workspace

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_view_planning_preserves_the_first_package_failure(
        tmp_path: Path,
    ) -> None:
        """A failed scaffold prerequisite cannot become a missing-root read error."""
        root, workspace = TestsFlextInfraCodegenConformPublicSurface._workspace_fixture(
            tmp_path,
        )
        member = workspace.subprojects[0]
        package = (
            root
            / member.path
            / config.Infra.tooling.tools.pyrefly.path_rules.source_dir
            / tm.not_none(u.Tests.project_spec(member.distribution).package_name)
        )
        (package / c.Infra.INIT_PY).unlink()
        u.Tests.commit_git_changes(root / member.path, "remove declared package")
        u.Tests.WorktreeFixture.attach_submodule(
            root,
            root / member.path,
            distribution=member.distribution,
            relative_path=member.path.as_posix(),
        )
        service, request = TestsFlextInfraConformSupport.check_conform_service(
            root,
            workspace,
        )

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="cannot resolve package name"
        ) as raised:
            service.plan(request)

        tm.that(str(raised.value), has=str(root / member.path))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_uv_plan_owns_root_environment_and_local_member_sources(
        tmp_path: Path,
    ) -> None:
        """Keep workspace setup data complete without Make-side re-derivation."""
        root, workspace = TestsFlextInfraCodegenConformPublicSurface._workspace_fixture(
            tmp_path
        )
        service, request = TestsFlextInfraConformSupport.check_conform_service(
            root,
            workspace,
        )
        planned = service.plan(request)
        plan = tm.ok(planned)
        evidence_text = (
            tm.ok(u.Infra.refactor_report_evidence_root(root))
            / c.Infra.CODEGEN_PLAN_REPORT_RELATIVE_PATH
        ).read_text(
            encoding="utf-8",
        )
        evidence = m.Infra.CodegenPlanningReport.model_validate_json(evidence_text)
        tm.that(
            tuple(outcome.repository for outcome in evidence.outcomes),
            eq=tuple(repository.name for repository in plan.repositories),
        )
        planned_files = {file.path: file for file in plan.files}
        for outcome in evidence.outcomes:
            for file in outcome.files:
                original = planned_files[file.path]
                tm.that(
                    file.desired_digest,
                    eq=(
                        None
                        if original.desired_content is None
                        else f"sha256:{u.Cli.sha256_bytes(original.desired_content)}"
                    ),
                )
        tm.that(
            evidence_text,
            lacks=['"desired_content":', '"before":', '"environment":'],
        )
        environment = plan.uv_environments[0]
        tm.that(environment.environment_root, eq=root.resolve())
        target = TestsFlextInfraConformSupport.conform_target(
            root.resolve(),
            plan.repositories[0],
            make_profile=workspace.repository.role,
        )
        tm.that(
            environment,
            eq=service.uv_environment_plan(
                root=root.resolve(),
                target=target,
                workspace=workspace,
                config=config.Infra.codegen,
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_docs_config_apply_materializes_an_absent_docs_parent(
        infra_git_repo: Path,
    ) -> None:
        """Bootstrapping docs-config on a checkout without ``docs/`` publishes it."""
        root = infra_git_repo
        workspace = TestsFlextInfraConformSupport.standalone_workspace(root)
        docs_dir = root / c.Infra.DIR_DOCS
        if docs_dir.exists():
            shutil.rmtree(docs_dir)

        TestsFlextInfraConformSupport.apply_conform_surface(
            root,
            workspace,
            c.Infra.CodegenConformSurface.DOCS_CONFIG,
        )

        projection = docs_dir / c.Infra.DOCS_CONFIG_FILENAME
        tm.ok(u.Cli.json_loads(projection.read_bytes()))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "mode", tuple(c.Infra.CodegenConformMode)
    )
    def test_public_cli_routes_check_and_apply_to_one_handler(
        infra_git_repo: Path,
        mode: c.Infra.CodegenConformMode,
    ) -> None:
        """Execute one public mode without changing an already conform tree."""
        root = infra_git_repo
        workspace = TestsFlextInfraConformSupport.standalone_workspace(root)
        TestsFlextInfraConformSupport.apply_conform_surface(
            root,
            workspace,
            c.Infra.CodegenConformSurface.MAKEFILE,
        )
        before = TestsFlextInfraConformSupport.project_tree(root)
        route = next(
            route
            for route in FlextInfraCodegenRoutes.codegen_routes()
            if route.name == "conform"
        )
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.MAKEFILE,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=mode,
        )
        tm.ok(route.handler(request))
        tm.that(TestsFlextInfraConformSupport.project_tree(root), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_unchanged_pyproject_apply_uses_the_authenticated_noop_path(
        infra_git_repo: Path,
    ) -> None:
        """Metadata ignores unselected ambiguous exports and reaches a no-op."""
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        package = root / "src" / "flext_infra"
        for name in ("first", "second"):
            (package / f"{name}.py").write_text(
                "class Shared: pass\n__all__ = ['Shared']\n",
                encoding=c.DEFAULT_ENCODING,
            )
        python_inputs = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
            for path in sorted(package.iterdir())
        )
        TestsFlextInfraConformSupport.standalone_workspace(root)
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.PYPROJECT,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        tm.ok(infra.codegen_conform(request))
        before = (root / c.PYPROJECT_FILENAME).read_bytes()
        tm.ok(infra.codegen_conform(request))
        tm.that((root / c.PYPROJECT_FILENAME).read_bytes(), eq=before)
        tm.ok(u.Cli.atomic_verify_binary_file_states(python_inputs))
        tm.that(
            set(package.iterdir()),
            eq={state.path for state in python_inputs},
        )

    # Integration-scale: the seed applies the complete surface on a real git
    # repository (plan, publication and its fixed-point re-plan; a pyproject
    # alone is not a fixed point, its [project.scripts] follows src/*/cli.py)
    # before the dependencies plan, so it runs in the slow phase under its
    # per-item bound. The public CLI route of the same check is proven by
    # test_public_cli_routes_check_and_apply_to_one_handler.
    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dependency_surface_excludes_unowned_managed_files(
        infra_git_repo: Path,
    ) -> None:
        """Plan only dependency metadata when another managed surface is invalid."""
        root = infra_git_repo
        workspace = TestsFlextInfraConformSupport.standalone_workspace(root)
        TestsFlextInfraConformSupport.apply_conform_surface(
            root,
            workspace,
            c.Infra.CodegenConformSurface.ALL,
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / "custom.mk",
                ".PHONY: public-handler\npublic-handler:\n\t@true\n",
            ),
        )
        u.Tests.commit_git_changes(root, "Seed generated project")
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.DEPENDENCIES,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.CHECK,
        )
        planned = FlextInfraCodegenConform.Generate(
            repository_root=root,
            state=m.Infra.CodegenConformState(repository_root=root, request=request),
        ).plan(
            request,
        )
        tm.ok(planned)
        expected = (root / c.PYPROJECT_FILENAME,)
        tm.that(tuple(file.path for file in planned.value.files), eq=expected)
        tm.that(
            tuple(
                u.Infra.codegen_file_requires_effect(file)
                for file in planned.value.files
            ),
            eq=(False,) * len(expected),
            msg="\n".join(
                line
                for file in planned.value.files
                for line in difflib.unified_diff(
                    file.path.read_text(encoding=c.DEFAULT_ENCODING).splitlines(),
                    u.Tests.codegen_file_text(file).splitlines(),
                    fromfile=str(file.path),
                    tofile=f"{file.path} (planned)",
                    lineterm="",
                )
            ),
        )
