"""Public functional contract for new and existing project conformance.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from difflib import unified_diff
from fnmatch import fnmatchcase
from pathlib import Path

from flext_infra import config, infra
from flext_infra.codegen import FlextInfraCodegenConform
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, p, tm, u


class TestsFlextInfraConformSupport:
    """Shared project fixtures for conformance and Make runtime contracts."""

    @staticmethod
    def declare_release_workspace(
        root: Path,
        *,
        publishes_release: bool,
    ) -> p.Infra.WorkspaceSpec:
        """Declare release capability through the real repository manifest.

        Returns:
            The resulting ``m.Infra.WorkspaceSpec``.

        """
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        manifest_path = u.Tests.write_standalone_workspace_manifest(
            root,
            config.Infra.name,
        )
        (manifest,) = tm.ok(u.Infra.load_workspace_manifest(root))
        manifest = manifest.model_copy(
            update={
                "repository": manifest.repository.model_copy(
                    update={"publishes_release": publishes_release},
                ),
            },
        )
        tm.ok(u.Cli.yaml_dump(manifest_path, manifest.model_dump(mode="json")))
        declaration = m.Infra.RepositoryDeltaSpec.model_validate({
            "publishes_release": publishes_release,
            "project": manifest.project,
        })
        tm.ok(
            u.Cli.yaml_dump(
                manifest_path.with_name(c.Infra.CODEGEN_CONFIG_FILENAME),
                {
                    "Infra": {
                        "codegen": {
                            "repository": declaration.model_dump(
                                mode="json",
                                exclude_unset=True,
                            ),
                        },
                    },
                },
            ),
        )
        return tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))

    @staticmethod
    def activation_checkout(tmp_path: Path, template: Path) -> Path:
        """Copy and activate the template at its new physical root.

        Returns:
            The isolated checkout with its own Mise and direnv approval.

        """
        root = u.Tests.resolved_make_checkout(
            template, tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        u.Tests.copy_tracked_mise_seeds(root, source_root=template)
        tm.ok(
            u.Cli.run(["direnv", "allow", str(root)], m.Cli.RunRequest(cwd=root)).map(
                lambda _: True
            )
        )
        return root

    @staticmethod
    def rejected_setup_environment(root: Path) -> dict[str, str]:
        """Stop real setup at network admission before installing any tool.

        Returns:
            An isolated Git configuration with a forbidden URL rewrite.

        """
        global_config = root / "isolated.gitconfig"
        global_config.write_text(
            '[url "https://fixture-user:fixture-credential-sentinel@github.com/"]\n'
            "\tinsteadOf = git@github.com:\n",
            encoding="utf-8",
        )
        return {
            "GIT_CONFIG_GLOBAL": str(global_config),
            "GIT_CONFIG_NOSYSTEM": c.ParserBooleanToken.ONE,
        }

    @staticmethod
    def assert_unprovisioned_failure(
        root: Path, stderr: str, *, in_ci: bool = False
    ) -> None:
        """CI requires its interpreter. Local Make first runs frozen setup."""
        report_path = root / c.Infra.WORKSPACE_BOOTSTRAP_REPORT_RELATIVE_PATH
        if in_ci:
            tm.that(
                stderr,
                has=["missing environment interpreter", "make setup creates it"],
            )
            tm.fail(report_path.exists())
            return
        tm.that(stderr, has="Global Git URL rewrite configuration embeds credentials")
        tm.that(stderr, lacks="fixture-credential-sentinel")
        report = m.Infra.WorkspaceOperationReport.model_validate_json(
            report_path.read_bytes()
        )
        (receipt,) = report.receipts
        tm.that(receipt.stage, eq="network-auth")
        tm.that(receipt.native_exit_code, eq=2)
        tm.that(receipt.completed, eq=False)

    @staticmethod
    def declare_new_project(
        root: Path, name: str, project: p.Infra.ProjectSpec
    ) -> None:
        """Prepare Git and the target's typed declaration before initialization."""
        root.mkdir(parents=True, exist_ok=True)
        repository = u.Tests.repository_ref(
            name,
            role=c.Infra.MakeProfile.STANDALONE,
        )
        integration = u.Tests.integration()
        u.Tests.initialize_unborn_git_repo(
            root,
            origin_url=repository.url,
            branch=integration.branch,
        )
        u.Tests.copy_tracked_mise_seeds(root)
        declaration = m.Infra.RepositoryDeltaSpec.model_validate({
            "project": project,
            "integration": integration,
        })
        tm.ok(
            u.Cli.yaml_dump(
                root / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME,
                {
                    "Infra": {
                        "codegen": {
                            "repository": declaration.model_dump(
                                mode="json", exclude_unset=True
                            ),
                        },
                    },
                },
            )
        )

    @staticmethod
    def conform_target(
        root: Path,
        repository: p.Infra.RepositoryRef,
        *,
        make_profile: c.Infra.MakeProfile,
    ) -> p.Infra.RepositoryConformTarget:
        """Build the current public target without retired branch-policy fields.

        Returns:
            The resulting ``m.Infra.RepositoryConformTarget``.

        """
        return m.Infra.RepositoryConformTarget.model_validate({
            "repository": (repository),
            "root": (root),
            "toolchain_root": (root),
            "make_profile": (make_profile),
            "canonical_project_name": (repository.distribution),
            "ci_enabled": (True),
        })

    @staticmethod
    def standalone_workspace(root: Path) -> p.Infra.WorkspaceSpec:
        """Load the smallest repository-local topology for conform tests.

        Returns:
            The resulting ``m.Infra.WorkspaceSpec``.

        """
        return u.Tests.standalone_workspace(root)

    @staticmethod
    def conform_in_workspace(
        request: p.Infra.CodegenConformRequest,
        workspace: p.Infra.WorkspaceSpec,
    ) -> p.Result[p.Infra.CodegenResult]:
        """Execute one conform request against a pre-declared workspace topology.

        Returns:
            The conformance outcome of the bound executor.

        """
        return FlextInfraCodegenConform.Generate(
            state=m.Infra.CodegenConformState(
                repository_root=request.root,
                request=request,
                initial_workspace=workspace,
                ports=infra.codegen_conform_collaborators(),
            ),
            runtime_settings=infra.settings,
            initial_context=infra.context,
        ).execute()

    @staticmethod
    def apply_conform_surface(
        root: Path,
        workspace: p.Infra.WorkspaceSpec,
        surface: c.Infra.CodegenConformSurface,
    ) -> None:
        """Materialize one exact public conform surface for a focused test."""
        request = u.Tests.conform_request(
            root,
            what=surface,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        tm.ok(
            TestsFlextInfraConformSupport.conform_in_workspace(request, workspace),
        )

    @staticmethod
    def project_tree(root: Path) -> tuple[tuple[str, bytes], ...]:
        """Return the versionable project tree independently of Git test fixtures.

        Returns:
            The versionable project tree independently of Git test fixtures.

        """
        ignored_directories = tuple(
            artifact.name
            for artifact in config.Infra.codegen.artifacts
            if artifact.gitignore and not artifact.generated_source and artifact.is_dir
        )
        ignored_files = tuple(
            artifact.name
            for artifact in config.Infra.codegen.artifacts
            if artifact.gitignore
            and not artifact.generated_source
            and not artifact.is_dir
        )
        return tuple(
            sorted(
                (path.relative_to(root).as_posix(), path.read_bytes())
                for path in root.rglob("*")
                if path.is_file()
                and c.GIT_DIR_NAME not in path.relative_to(root).parts
                and ".infra-baseline" not in path.relative_to(root).parts
                and c.Infra.TRANSACTION_STATE_DIRNAME
                not in path.relative_to(root).parts
                and not any(
                    fnmatchcase(part, pattern)
                    for part in path.relative_to(root).parts[:-1]
                    for pattern in ignored_directories
                )
                and not any(
                    fnmatchcase(path.name, pattern) for pattern in ignored_files
                )
            ),
        )

    @staticmethod
    def project_tree_diff(
        expected: tuple[tuple[str, bytes], ...],
        actual: tuple[tuple[str, bytes], ...],
    ) -> str:
        """Render only differing generated files when a fixed-point contract fails.

        Returns:
            The resulting ``str``.

        """
        expected_files = dict(expected)
        actual_files = dict(actual)
        return "\n".join(
            line
            for path in sorted(expected_files.keys() | actual_files.keys())
            if expected_files.get(path) != actual_files.get(path)
            for line in unified_diff(
                expected_files
                .get(path, b"")
                .decode(errors=c.MergeStrategy.REPLACE)
                .splitlines(),
                actual_files
                .get(path, b"")
                .decode(errors=c.MergeStrategy.REPLACE)
                .splitlines(),
                fromfile=f"created/{path}",
                tofile=f"conformed/{path}",
                lineterm="",
            )
        )

    @staticmethod
    def seed_infra_package_tree(root: Path) -> None:
        """Seed the minimal flext-infra tree (pyproject, src, tests, Mise seeds).

        The conform templates materialize tests/fixtures/ci/docker/*, and the
        existing-tree tooling render discovers python roots from directories that
        exist on disk (env_dirs). Seeding tests/ makes the first render match the
        post-apply fixed point.
        """
        dist = u.Tests.repository_ref(config.Infra.name).distribution
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / c.PYPROJECT_FILENAME,
                f'[project]\nname = "{dist}"\nversion = "0.12.0.dev0"\n'
                'description = "Existing repository fixture"\n'
                f"requires-python = "
                f'"{config.Infra.codegen.toolchain.python_required_version}"\n'
                'authors = [{name = "FLEXT Team", email = "team@flext.dev"}]\n'
                f'license = "{u.Tests.project_spec(dist).license}"\n'
                'dependencies = ["flext-cli"]\n',
            ),
        )
        package_init = root / "src" / "flext_infra" / "__init__.py"
        package_init.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(u.Cli.atomic_write_text_file(package_init, ""))
        tests_init = root / "tests" / "__init__.py"
        tests_init.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(u.Cli.atomic_write_text_file(tests_init, ""))
        # Native formatting authenticates the committed declaration and its lock
        # together before conform can render a replacement declaration.
        u.Tests.copy_tracked_mise_seeds(root)

    @staticmethod
    def self_check_conform_service(
        root: Path,
    ) -> tuple[FlextInfraCodegenConform.Generate, p.Infra.CodegenConformRequest]:
        """Materialize the standalone root fixture and its CHECK-mode conform service.

        Returns:
            The resulting ``tuple[FlextInfraCodegenConform.Generate,
                m.Infra.CodegenConformRequest]``.

        """
        workspace = u.Tests.standalone_workspace(root, config.Infra.name)
        u.Tests.copy_tracked_mise_seeds(root)
        return TestsFlextInfraConformSupport.check_conform_service(root, workspace)

    @staticmethod
    def check_conform_service(
        root: Path,
        workspace: p.Infra.WorkspaceSpec,
        *,
        what: c.Infra.CodegenConformSurface = c.Infra.CodegenConformSurface.ALL,
    ) -> tuple[FlextInfraCodegenConform.Generate, p.Infra.CodegenConformRequest]:
        """Build the CHECK-mode conform service bound to one declared workspace.

        Returns:
            The resulting ``tuple[FlextInfraCodegenConform.Generate,
                m.Infra.CodegenConformRequest]``.

        """
        request = u.Tests.conform_request(
            root,
            what=what,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.CHECK,
        )
        service = FlextInfraCodegenConform.Generate(
            repository_root=root,
            state=m.Infra.CodegenConformState(
                repository_root=root,
                request=request,
                initial_workspace=workspace,
                ports=infra.codegen_conform_collaborators(),
            ),
            runtime_settings=infra.settings,
            initial_context=infra.context,
        )
        return service, request


__all__: list[str] = ["TestsFlextInfraConformSupport"]
