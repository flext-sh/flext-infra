# AUTO-GENERATED FILE — Regenerate with: make check
"""Test utilities for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import dataclasses
import os
import shutil
from collections.abc import Mapping
from pathlib import Path

from flext_tests import u as flext_tests_u

from flext_infra import FlextInfraConfig, FlextInfraUtilities, config
from tests import c, m, p, r, t, tm
from tests._utilities import (
    TestsFlextInfraUtilitiesCodegen,
    TestsFlextInfraUtilitiesDeps,
    TestsFlextInfraUtilitiesDocsFixture,
    TestsFlextInfraUtilitiesGates,
    TestsFlextInfraUtilitiesGit,
    TestsFlextInfraUtilitiesHermeticGit,
    TestsFlextInfraUtilitiesModuleMoves,
    TestsFlextInfraUtilitiesProjectFixture,
    TestsFlextInfraUtilitiesPromoted,
    TestsFlextInfraUtilitiesRelease,
    TestsFlextInfraUtilitiesSemanticCutover,
    TestsFlextInfraUtilitiesToml,
    TestsFlextInfraUtilitiesToolingFixture,
    TestsFlextInfraUtilitiesWorkspaceEnv,
    TestsFlextInfraUtilitiesWorkspaceFixture,
)


class TestsFlextInfraUtilities(FlextInfraUtilities):
    """Typed test utilities for flext-infra."""

    class Tests(
        flext_tests_u.Tests,
        TestsFlextInfraUtilitiesCodegen,
        TestsFlextInfraUtilitiesDeps,
        TestsFlextInfraUtilitiesDocsFixture,
        TestsFlextInfraUtilitiesProjectFixture,
        TestsFlextInfraUtilitiesToolingFixture,
        TestsFlextInfraUtilitiesWorkspaceFixture,
        TestsFlextInfraUtilitiesGates,
        TestsFlextInfraUtilitiesGit,
        TestsFlextInfraUtilitiesHermeticGit,
        TestsFlextInfraUtilitiesPromoted,
        TestsFlextInfraUtilitiesRelease,
        TestsFlextInfraUtilitiesSemanticCutover,
        TestsFlextInfraUtilitiesToml,
        TestsFlextInfraUtilitiesWorkspaceEnv,
        TestsFlextInfraUtilitiesModuleMoves,
    ):
        """Canonical test helper namespace."""

        class Ci:
            """Construct GitHub workflow render contracts from canonical config."""

            @dataclasses.dataclass(frozen=True)
            class WorkflowRenderOverrides:
                """Optional workflow render knobs grouped into one contract."""

                system_packages: tuple[t.NonEmptyStr, ...] = ()
                packages_read: bool = False
                docs_site_publish: bool = True
                custom_steps: str = ""
                custom_post_steps: str = ""
                has_devcontainer: bool = False
                workspace_repositories: tuple[p.Infra.RepositoryRef, ...] = ()
                cooldown_excluded_dependencies: tuple[t.NonEmptyStr, ...] = ()

            @staticmethod
            def ci_trigger_branches(repository_branch: str) -> tuple[str, ...]:
                """Derive the repository trigger set from the configured policy.

                Returns:
                    The resulting ``tuple[str, ...],``.

                """
                return tuple(
                    dict.fromkeys((
                        *config.Infra.codegen.branch_policy.ci_trigger_branches,
                        repository_branch,
                    )),
                )

            @staticmethod
            def synthetic_private_submodules() -> p.Infra.CiPrivateSubmodulesSpec:
                """One schema-valid deploy-key contract carrying zero org data.

                The private-submodule init mechanism is proven against this
                synthetic contract instead of any real workspace entry: real
                deploy-key contracts are operator-private config living in the
                ignored local override layer, never in this public repository.

                Returns:
                    The resulting ``m.Infra.CiPrivateSubmodulesSpec``.

                """
                variable_name = "EXAMPLE_SIBLING_DEPLOY_KEY"
                key = m.Infra.CiPrivateSubmoduleDeployKeySpec.model_validate({
                    "secret": variable_name,
                    "submodule": "example-sibling",
                    "path": "libs/example-sibling",
                    "remote": "git@github.com:example-org/example-sibling.git",
                })
                return m.Infra.CiPrivateSubmodulesSpec(
                    known_hosts=("github.com ssh-ed25519 AAAA-public-host-key-line",),
                    paths=("libs/example-sibling",),
                    deploy_keys=(key,),
                )

            @staticmethod
            def workflow_spec(
                *,
                dist: t.NonEmptyStr,
                make_profile: c.Infra.MakeProfile,
                repository_branch: t.NonEmptyStr,
                ci_trigger_branches: tuple[t.NonEmptyStr, ...],
                overrides: WorkflowRenderOverrides | None = None,
            ) -> p.Infra.GithubWorkflowRenderSpec:
                """Build the common strictly typed workflow rendering contract.

                Returns:
                    The resulting ``m.Infra.GithubWorkflowRenderSpec``.

                """
                overrides = (
                    u.CodegenTestSupport.Ci.WorkflowRenderOverrides()
                    if overrides is None
                    else overrides
                )
                codegen = config.Infra.codegen
                return m.Infra.GithubWorkflowRenderSpec.model_validate({
                    "dist": dist,
                    "gate_original_receipt_filename": (
                        c.Infra.GATE_ORIGINAL_RECEIPT_FILENAME
                    ),
                    "setup_operations_report_directory": (
                        c.Infra.WORKSPACE_OPERATION_REPORT_DIRECTORY
                    ),
                    "make_profile": make_profile,
                    "repository_branch": repository_branch,
                    "ci_trigger_branches": ci_trigger_branches,
                    "system_packages": overrides.system_packages,
                    "packages_read": overrides.packages_read,
                    "infra_maintenance": dist in codegen.ci_infra_maintenance,
                    "docs_only_globs": codegen.docs_only_globs,
                    "docs_site_publish": overrides.docs_site_publish,
                    "python_version": codegen.toolchain.python_version,
                    "github_actions": codegen.github_actions,
                    "toolchain": codegen.toolchain,
                    "make": codegen.make,
                    "workspace_repositories": overrides.workspace_repositories,
                    "checkout_submodules": codegen.checkout_submodules,
                    "custom_steps": overrides.custom_steps,
                    "custom_post_steps": overrides.custom_post_steps,
                    "has_devcontainer": overrides.has_devcontainer,
                    "dependency_cooldown_days": (
                        codegen.toolchain.dependency_cooldown_days
                    ),
                    "cooldown_excluded_dependencies": (
                        overrides.cooldown_excluded_dependencies
                    ),
                })

            @staticmethod
            def ci_job_steps(rendered: str) -> tuple[t.JsonMapping, ...]:
                """Parse the rendered ci workflow into its ordered job steps.

                One owner for the YAML parse and the jobs/ci/steps navigation every
                CI-contract test shares; consumers assert on the returned steps.

                Returns:
                    The resulting ``tuple[t.JsonMapping, ...],``.

                Raises:
                    TypeError: If workflow job steps must be a sequence.

                """
                document = u.json_mapping_adapter().validate_python(
                    tm.ok(u.Cli.yaml_parse(rendered)),
                )
                jobs = u.json_mapping_adapter().validate_python(document["jobs"])
                job = u.json_mapping_adapter().validate_python(jobs["ci"])
                steps = job["steps"]
                if not isinstance(steps, list):
                    msg = "workflow job steps must be a sequence"
                    raise TypeError(msg)
                return tuple(
                    u.json_mapping_adapter().validate_python(step) for step in steps
                )

        @staticmethod
        def number(value: t.JsonValue) -> float:
            """Narrow one parsed payload value to a real number.

            Returns:
                The resulting ``float``.

            Raises:
                TypeError: If payload value is not a number.

            """
            if not isinstance(value, (int, float)):
                msg = "payload value is not a number"
                raise TypeError(msg)
            return float(value)

        @staticmethod
        def json_payload(content: str) -> t.JsonMapping:
            """Parse JSON text through the canonical reader and narrow it.

            Returns:
                The resulting ``t.JsonMapping``.

            """
            return TestsFlextInfraUtilitiesToml.toml_mapping(
                tm.ok(u.Cli.json_loads(content)),
            )

        @staticmethod
        def toml_payload(content: str) -> t.JsonMapping:
            """Parse TOML text through the canonical reader, never ``tomllib``.

            The facade returns an absent mapping for unparseable text; a test
            that asked for a payload has already decided the text is one, so
            the absence is a defect rather than a value to carry forward.

            Returns:
                The resulting ``t.JsonMapping``.

            Raises:
                ValueError: If TOML payload is not parseable.

            """
            parsed = u.Cli.toml_mapping_from_text(content)
            if parsed is None:
                msg = "TOML payload is not parseable"
                raise ValueError(msg)
            return parsed

        @dataclasses.dataclass(frozen=True)
        class MakeEnvironmentShape:
            """Repository-shape knobs for the generated Make fixture."""

            project_name: str = "fixture-project"
            package: bool = True
            examples_module: str | None = None
            extra_verbs: tuple[p.Infra.MakeVerbSpec, ...] = ()
            script_dispatch: p.Infra.ScriptDispatchSpec | None = None
            verb_groups: tuple[p.Infra.MakeVerbGroupSpec, ...] = ()
            version: str | None = None
            # Repository-relative promoted command files and their header
            # tables, written before rendering because headers declare verbs.
            commands: tuple[tuple[str, t.JsonMapping], ...] = ()
            # make.admission keys of the fixture's untracked local layer,
            # merged over the fabric's host_load_gate: false.
            local_admission: t.JsonMapping = dataclasses.field(default_factory=dict)

        @staticmethod
        def render_make_environment(
            tmp_path: Path,
            profile: c.Infra.MakeProfile,
            *,
            bootstrap: bool = False,
            makefile_only: bool = False,
            shape: MakeEnvironmentShape | None = None,
        ) -> tuple[Path, Path]:
            """Build the generated Make and activation fixture consumed by real verbs.

            Returns:
                The resulting ``tuple[Path, Path]``.

            Raises:
                ValueError: If the declared bootstrap source package is absent.

            """
            shape = u.Tests.MakeEnvironmentShape() if shape is None else shape
            role = c.Infra.MakeProfile(profile.value)
            repository = u.Tests.repository_ref(
                shape.project_name,
                role=role,
            ).model_copy(
                update={
                    "editable": True,
                    "package": shape.package,
                    "examples_module": shape.examples_module,
                    "extra_verbs": shape.extra_verbs,
                    "script_dispatch": shape.script_dispatch,
                    "verb_groups": shape.verb_groups,
                },
            )
            project_root = tmp_path / profile.value / shape.project_name
            u.Tests.WorktreeFixture.write_python_project(
                project_root,
                repository.distribution,
                package=shape.package,
            )
            for relative, command in shape.commands:
                u.Tests.write_promoted_command(project_root / relative, command)
            if shape.version is not None:
                tm.ok(u.Infra.replace_project_version(project_root, shape.version))
            # The generated Makefile consumes the tracked Mise launcher for every
            # verb (setup/check/fix/...), not only at bootstrap: the
            # fixture must carry the governed toolchain seeds exactly as a managed
            # repository does, or the very first mise exec dies with exit 127.
            u.Tests.copy_tracked_mise_seeds(project_root)
            if bootstrap:
                tm.ok(
                    u.Cli.atomic_write_text_file(
                        project_root / config.Infra.codegen.scaffold.project.readme,
                        "# Bootstrap environment contract\n",
                    ),
                )
            beads = u.Tests.beads_project(repository.distribution)
            u.Tests.write_beads_project(
                project_root,
                workspace=beads.workspace,
                database=beads.database,
                issue_prefix=beads.issue_prefix,
            )
            u.Tests.initialize_git_repo(project_root, origin_url=repository.url)
            u.Tests.provider(repository.provider)
            baseline = tm.ok(
                u.Cli.run(
                    ["git", "rev-parse", "HEAD"],
                    m.Cli.RunRequest(cwd=project_root),
                ).map(lambda output: output.stdout.strip()),
            )
            tm.ok(
                u.Cli.run(
                    [
                        "git",
                        "config",
                        "remote.origin.skipDefaultUpdate",
                        c.ParserBooleanToken.TRUE,
                    ],
                    m.Cli.RunRequest(cwd=project_root),
                ).map(lambda _: True),
            )
            tm.ok(
                u.Cli.run(
                    [
                        "git",
                        "update-ref",
                        f"refs/remotes/origin/{u.Tests.provider_branch()}",
                        baseline,
                    ],
                    m.Cli.RunRequest(cwd=project_root),
                ).map(lambda _: True),
            )
            repository_root = project_root
            workspace = u.Tests.workspace_spec(
                repository,
                project=u.Tests.project_spec(shape.project_name),
            )
            # A fixture's verbs run inside the admitted test verb: its untracked
            # local layer renders the Makefile without the host load gate
            # (ADR-032; a tracked project layer cannot declare it).
            tm.ok(
                u.Cli.yaml_dump(
                    FlextInfraConfig.config_layer_paths_for_repository(
                        project_root, filename=c.Infra.CODEGEN_CONFIG_FILENAME
                    )[-1],
                    {
                        "Infra": {
                            "codegen": {
                                "make": {
                                    "admission": {
                                        "host_load_gate": False,
                                        **shape.local_admission,
                                    },
                                },
                            },
                        },
                    },
                )
            )
            if makefile_only:
                tm.ok(
                    u.Cli.atomic_write_text_file(
                        project_root / c.Infra.MAKEFILE_FILENAME,
                        u.Tests.conform_makefile_text(project_root, workspace),
                    )
                )
                return project_root, repository_root
            plan = u.Tests.conform_plan(
                project_root,
                workspace,
                what=(
                    c.Infra.CodegenConformSurface.ALL
                    if bootstrap
                    else c.Infra.CodegenConformSurface.MAKEFILE
                ),
                executor_root=repository_root,
            )
            # Materialize the complete activation contract through its guarded
            # publisher. The Mise lock publisher scripts retired with Mise
            # self-management (config/codegen.yaml retired_projections).
            paths = {
                project_root / c.Infra.MAKEFILE_FILENAME,
                project_root / c.Infra.ENVRC_FILENAME,
            }
            if bootstrap:
                paths.update(
                    project_root / name
                    for name in (c.PYPROJECT_FILENAME, c.Infra.MISE_TOML_FILENAME)
                )
                if shape.package:
                    layout = u.Infra.layout(project_root)
                    if layout is None:
                        msg = f"bootstrap fixture has no source package: {project_root}"
                        raise ValueError(msg)
                    paths.update(
                        file.path
                        for file in plan.files
                        if file.path.is_relative_to(layout.package_dir)
                    )
            artifacts = tuple(file for file in plan.files if file.path in paths)
            tm.that(paths <= {file.path for file in artifacts}, truth=True)
            tm.ok(
                u.Tests.materialize_codegen_plans(
                    r[tuple[p.Infra.CodegenFilePlan, ...]].ok(artifacts),
                ),
            )
            if bootstrap:
                # Exercise the documented custom-handler/hook boundary with real
                # Python and installed metadata, never a substitute tool executable.
                tm.ok(
                    u.Cli.atomic_write_text_file(
                        project_root / "custom.mk",
                        ".PHONY: pre-setup post-setup _custom-status\n"
                        "pre-setup:\n"
                        '\t@test ! -L "$(RUNTIME_VENV)"\n'
                        "post-setup:\n"
                        # CI provisions without direnv, so only a host proves it.
                        '\t@test "$(CI)" = Y || '
                        'test "$$MAKE_ACTIVATION_PROOF" = "$(PROJECT_ROOT)"\n'
                        '\t@test -x "$(MAKE_COMMAND)"\n'
                        '\t@test "$(MAKE_COMMAND)" = "$(SELF_MAKE_EXECUTABLE)"\n'
                        "\t@$(UV_RUN) python -c 'import importlib.metadata, sys; "
                        "from pathlib import Path; import tomllib; "
                        "project = tomllib.loads(Path("
                        f'"{c.PYPROJECT_FILENAME}").read_text())'
                        '["project"]; '
                        'assert Path(sys.prefix) == Path("$(RUNTIME_VENV)"); '
                        'assert importlib.metadata.version(project["name"]) == '
                        'project["version"]; print("installed-runtime-verified")'
                        "'\n"
                        "_custom-status:\n"
                        "\t@printf '%s\\n' "
                        "'FLEXT_INFRA_PYTHON=$(FLEXT_INFRA_PYTHON)' "
                        "'UV_PROJECT_ENVIRONMENT=$(UV_PROJECT_ENVIRONMENT)' "
                        "'VIRTUAL_ENV=$(VIRTUAL_ENV)' 'PATH=$(PATH)'\n"
                        "\t@command -v python\n"
                        "\t@$(UV_RUN) python -c 'import os, sys; "
                        'print(sys.prefix); print(os.environ["UV_PROJECT_ENVIRONMENT"])'
                        "'\n",
                    ),
                )
                (project_root / ".envrc.local").write_text(
                    'export MAKE_ACTIVATION_PROOF="$PROJECT_ROOT"\n',
                    encoding="utf-8",
                )
            else:
                tm.ok(
                    u.Cli.run(
                        ["direnv", "allow", str(project_root)],
                        m.Cli.RunRequest(cwd=project_root),
                    ).map(lambda _: True),
                )
            return project_root, repository_root

        @staticmethod
        def resolved_make_checkout(
            template: Path,
            parent: Path,
            profile: c.Infra.MakeProfile,
        ) -> Path:
            """Check out a resolved ``make upg`` template as a fresh repository.

            The checkout carries the source and locks the upgrade wrote, never
            the template's environment or Git store; frozen setup provisions
            its own environment from those locks.

            Returns:
                The resulting ``Path``.

            """
            root = parent / profile.value / template.name
            shutil.copytree(
                template,
                root,
                symlinks=True,
                ignore=shutil.ignore_patterns(".venv", c.GIT_DIR_NAME),
            )
            u.Tests.initialize_git_repo(
                root,
                origin_url=u.Tests.repository_ref(root.name, role=profile).url,
            )
            tm.ok(
                u.Cli.run(
                    [
                        "git",
                        "config",
                        "remote.origin.skipDefaultUpdate",
                        c.ParserBooleanToken.TRUE,
                    ],
                    m.Cli.RunRequest(cwd=root),
                ).map(lambda _: True),
            )
            tm.that((root / ".venv").exists(), truth=False)
            return root

        @staticmethod
        def hostile_uv_environment(hostile_venv: Path) -> Mapping[str, str]:
            """Point every uv and interpreter selector at a foreign environment.

            Returns:
                The resulting ``Mapping[str, str]``.

            """
            hostile_bin = hostile_venv / "bin"
            return {
                "PATH": f"{hostile_bin}:{os.environ['PATH']}",
                "UV": str(hostile_bin / "uv"),
                "UV_BIN": str(hostile_bin / "uv"),
                "UV_PROJECT": str(hostile_venv.parent),
                "UV_PROJECT_ENVIRONMENT": str(hostile_venv),
                "FLEXT_INFRA_PYTHON": str(hostile_bin / "python"),
                "VIRTUAL_ENV": str(hostile_venv),
            }

        @staticmethod
        def command_receipt(path: Path) -> p.Cli.CommandOutput:
            """Read one recorded provisioning command outcome.

            Returns:
                The resulting ``m.Cli.CommandOutput``.

            """
            return m.Cli.CommandOutput.model_validate_json(
                path.read_text(encoding="utf-8"),
            )

        @staticmethod
        def infra_source_checkout(parent: Path) -> Path:
            """Copy this repository's Git-visible inputs into a fresh Git checkout.

            Returns:
                The resulting ``Path``.

            """
            source = Path(__file__).resolve().parents[1]
            root = parent / config.Infra.name
            paths = tm.not_none(u.Infra.git_tracked_scope_paths(source))
            tm.that(bool(paths), truth=True)
            root.mkdir(parents=True)
            # One process clones the extents where the filesystem can, as
            # ``reflink_copy_tree`` does; a copy per file wrote every byte again.
            tm.ok(
                u.Cli.run(
                    (
                        "cp",
                        "--archive",
                        "--parents",
                        "--reflink=auto",
                        f"--target-directory={root}",
                        "--",
                        *(str(path.relative_to(source)) for path in paths),
                    ),
                    m.Cli.RunRequest(cwd=source),
                ).map(lambda _: True)
            )
            tm.that((root / ".venv").exists(), truth=False)
            u.Tests.initialize_git_repo(
                root,
                origin_url=u.Tests.repository_ref(config.Infra.name).url,
            )
            return root

        @staticmethod
        def materialize_docs_bundle(
            bundle: p.Infra.DocsGenerationBundle,
        ) -> p.Result[bool]:
            """Publish one immutable docs bundle through the shared file-change owner.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            return TestsFlextInfraUtilities.Tests.materialize_codegen_plans(
                u.Infra.docs_file_plans(bundle),
            )

        @staticmethod
        def write_package_init(directory: Path, content: str) -> Path:
            """Materialize one importable package initializer under a test root.

            Returns:
                The resulting ``Path``.

            """
            directory.mkdir(parents=True, exist_ok=True)
            init_file = directory / c.Infra.INIT_PY
            init_file.write_text(content, encoding=c.Infra.ENCODING_DEFAULT)
            return init_file

    CodegenTestSupport = Tests


u = TestsFlextInfraUtilities

__all__: list[str] = ["TestsFlextInfraUtilities", "u"]
