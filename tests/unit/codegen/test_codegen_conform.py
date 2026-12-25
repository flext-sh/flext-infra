"""Public functional contract for new and existing project conformance.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path

import flext_infra
from flext_infra import config, infra
from flext_infra.codegen import (
    FlextInfraCodegenConform,
    FlextInfraCodegenMakeBootstrap,
    FlextInfraCodegenMiseToolchainProof,
)
from flext_infra.docs import FlextInfraDocGenerator
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, e, m, p, r, t, tm, u
from tests.unit.codegen.conform_support import TestsFlextInfraConformSupport

pytestmark = [flext_infra.FlextInfraTestRunner.nodes.mark.slow]


def _assert_conform_check_reaches_fixed_point(root: Path) -> None:
    """Run a SELF CHECK conform and assert it writes nothing new."""
    fixed_point = infra.codegen_conform(
        u.Tests.conform_request(
            root,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.CHECK,
        ),
    )
    tm.ok(fixed_point)
    tm.that(fixed_point.value.written_files, eq=())


class TestsFlextInfraCodegenConform:
    """Prove one SSOT for project creation and existing-tree conformance."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture(scope="module")
    @staticmethod
    def conformed_template(
        tmp_path_factory: t.Tests.TempPathFactory,
        session_runtime: p.Tests.SessionRuntime,
    ) -> Path:
        """Conform one real seed tree once per module; each scenario clones it.

        Every recovery scenario begins its own transaction on a fresh clone of
        this template, so the journal (which anchors inside the clone's Git
        directory), staging, and CAS state under test are always the clone's
        own; only the expensive seed apply is shared provisioning.

        Returns:
            The resulting ``Path``.

        """
        template = tmp_path_factory.mktemp("conform-template") / "conformed"
        template.mkdir()
        u.Tests.initialize_git_repo(
            template,
            origin_url=u.Tests.repository_ref(config.Infra.name).url,
        )
        TestsFlextInfraConformSupport.seed_infra_package_tree(template)
        u.Tests.standalone_workspace(template, config.Infra.name)
        tm.ok(
            u.Tests.create_python_environment(
                template,
                dependency_projects=u.Tests.python_dependency_projects(
                    template, session_runtime=session_runtime
                ),
                session_runtime=session_runtime,
            )
        )
        request = u.Tests.conform_request(
            template,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        tm.ok(infra.codegen_conform(request))
        u.Tests.commit_git_changes(template, "Seed conformed lifecycle fixture")
        return template

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def partial_repository_declarations(
        tmp_path: Path,
        conformed_template: Path,
    ) -> tuple[Path, p.Infra.WorkspaceManifestSpec]:
        """Prepare real declarations split between the canonical and legacy inputs.

        Returns:
            The checkout and its legacy declaration awaiting public migration.

        """
        root = tmp_path / "partial-declarations"
        u.Tests.reflink_copy_tree(conformed_template, root)
        u.Tests.copy_tracked_mise_seeds(root, source_root=conformed_template)
        repository = u.Tests.repository_ref(config.Infra.name).model_copy(
            update={
                "extra_verbs": tuple(
                    m.Infra.MakeVerbSpec(
                        name=f"project-{action}",
                        description=f"Run the project's {action} action.",
                    )
                    for action in ("source", "promote", "parity", "yaml", "secrets")
                ),
                "script_dispatch": m.Infra.ScriptDispatchSpec(
                    dispatcher="scripts/dispatch.py",
                    roots=("scripts",),
                ),
            },
        )
        integration = m.Infra.WorkspaceIntegrationSpec(
            provider=u.Tests.provider().name,
            branch=config.Infra.codegen.branch_policy.integration_branch,
        )
        legacy = m.Infra.WorkspaceManifestSpec.model_validate({
            "version": c.Infra.WORKSPACE_MANIFEST_VERSION,
            "name": repository.name,
            "repository": repository,
            "integration": integration,
        })
        declaration = root / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        document = tm.ok(
            u.Infra.read_codegen_config_document(declaration.read_bytes()),
        )
        infra_document = dict(u.Cli.toml_mapping_child(document, "Infra") or {})
        codegen = dict(u.Cli.toml_mapping_child(infra_document, "codegen") or {})
        codegen["repository"] = {
            "project": u.Tests.project_spec(config.Infra.name).model_dump(mode="json"),
            "integration": integration.model_dump(mode="json"),
            "read_only": False,
        }
        infra_document["codegen"] = codegen
        tm.ok(
            u.Cli.yaml_dump(declaration, {**document, "Infra": infra_document}),
        )
        tm.ok(
            u.Cli.yaml_dump(
                u.Infra.workspace_manifest_path(root),
                legacy.model_dump(mode="json", exclude_none=True),
            ),
        )
        for verb in repository.extra_verbs:
            u.Tests.write_promoted_command(
                root / "scripts" / f"{verb.name.replace('-', '_')}.py",
                {
                    "verb": verb.name,
                    "what": "all",
                    "domain": verb.name,
                    "summary": verb.description,
                    "description": verb.description,
                    "example": f"make {verb.name} WHAT=all",
                    "mutates": False,
                    "aliases": [],
                },
            )
        u.Tests.commit_git_changes(root, "Seed split repository declarations")
        return root, legacy

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_partial_repository_migration_preserves_declared_project_and_dispatch(
        partial_repository_declarations: tuple[Path, p.Infra.WorkspaceManifestSpec],
    ) -> None:
        """An absent legacy project cannot conflict with its canonical declaration."""
        root, legacy = partial_repository_declarations
        before = tm.ok(u.Infra.load_codegen_inputs(root)).spec.repository
        tm.ok(before.project is not None)
        delta = tm.ok(u.Infra.repository_declaration_delta(legacy))
        tm.that(delta.project, eq=None)
        tm.fail(
            "project"
            in delta.model_dump(exclude_unset=True, exclude_computed_fields=True),
        )
        request = u.Tests.conform_request(
            root,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )

        tm.ok(infra.codegen_conform(request))

        after = tm.ok(u.Infra.load_codegen_inputs(root)).spec.repository
        tm.that(
            after.model_dump(mode="json")["project"],
            eq=before.model_dump(mode="json")["project"],
        )
        tm.that(
            after.model_dump(mode="json")["integration"],
            eq=before.model_dump(mode="json")["integration"],
        )
        for field in ("extra_verbs", "script_dispatch"):
            tm.that(
                after.model_dump(mode="json")[field],
                eq=legacy.repository.model_dump(mode="json")[field],
            )
        tm.fail(u.Infra.workspace_manifest_path(root).exists())
        rendered = (root / c.Infra.MAKEFILE_FILENAME).read_text(
            encoding=c.DEFAULT_ENCODING,
        )
        for verb in legacy.repository.extra_verbs:
            tm.that(
                rendered,
                has=f"_builtin-{verb.name}: _builtin_require_environment\n"
                f"\t$(call _dispatch,{verb.name})",
            )
        tm.that(rendered, has="python -m scripts.dispatch ")
        expected_tree = TestsFlextInfraConformSupport.project_tree(root)

        repeated = tm.ok(infra.codegen_conform(request))

        tm.that(repeated.written_files, eq=())
        tm.that(
            TestsFlextInfraConformSupport.project_tree(root),
            eq=expected_tree,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "field", ["project", "integration", "read_only"]
    )
    def test_partial_repository_migration_rejects_explicit_conflicts(
        partial_repository_declarations: tuple[Path, p.Infra.WorkspaceManifestSpec],
        field: str,
    ) -> None:
        """Overlapping declarations still refuse before publication or retirement."""
        root, legacy = partial_repository_declarations
        if field == "project":
            legacy = legacy.model_copy(
                update={
                    "project": u.Tests.project_spec(config.Infra.name).model_copy(
                        update={"description": "Conflicting project description"},
                    ),
                },
            )
        elif field == "integration":
            legacy = legacy.model_copy(
                update={
                    "integration": m.Infra.WorkspaceIntegrationSpec(
                        provider="conflicting-provider",
                        branch=config.Infra.codegen.branch_policy.integration_branch,
                    ),
                },
            )
        else:
            legacy = legacy.model_copy(
                update={
                    "repository": legacy.repository.model_copy(
                        update={"read_only": True},
                    ),
                },
            )
        legacy_path = u.Infra.workspace_manifest_path(root)
        tm.ok(
            u.Cli.yaml_dump(
                legacy_path,
                legacy.model_dump(mode="json", exclude_none=True),
            ),
        )
        declaration = root / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        own_bytes = declaration.read_bytes()
        legacy_bytes = legacy_path.read_bytes()
        before = TestsFlextInfraConformSupport.project_tree(root)

        tm.fail(
            infra.codegen_conform(
                u.Tests.conform_request(
                    root,
                    scope=c.Infra.CodegenConformScope.SELF,
                    mode=c.Infra.CodegenConformMode.APPLY,
                ),
            ),
            has=f"repository declarations conflict with migration input: {field}",
        )

        tm.that(declaration.read_bytes(), eq=own_bytes)
        tm.that(legacy_path.read_bytes(), eq=legacy_bytes)
        tm.that(TestsFlextInfraConformSupport.project_tree(root), eq=before)

    @staticmethod
    def _lifecycle_fixture(
        tmp_path: Path,
        scenario: str,
        template: Path,
    ) -> tuple[Path, p.Infra.CodegenConformRequest, Path, bytes]:
        """Clone the conformed template, then introduce one recoverable publication.

        Returns:
            The resulting ``tuple[Path, m.Infra.CodegenConformRequest, Path, bytes]``.

        """
        root = tmp_path / scenario
        u.Tests.reflink_copy_tree(template, root)
        u.Tests.copy_tracked_mise_seeds(root, source_root=template)
        published = root / c.Infra.MAKEFILE_FILENAME
        original = published.read_bytes() + b"\n# recoverable drift\n"
        published.write_bytes(original)
        if scenario == "lazy-failure":
            package = root / "src" / config.Infra.name.replace("-", "_")
            outside = tmp_path / "foreign_source"
            outside.mkdir()
            (outside / "foreign.py").write_text(
                "class Foreign: pass\n", encoding="utf-8"
            )
            (package / "foreign_alias").symlink_to(outside, target_is_directory=True)
        elif scenario == "docs-failure":
            docs_config = root / c.Infra.DIR_DOCS / c.Infra.DOCS_CONFIG_FILENAME
            docs_config.write_text("{invalid", encoding="utf-8")
        request = u.Tests.conform_request(
            root,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        return root, request, published, original

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("operation", "mode"),
        [
            ("generate", c.Infra.CodegenConformMode.APPLY),
            ("conform", c.Infra.CodegenConformMode.APPLY),
            ("conform", c.Infra.CodegenConformMode.CHECK),
        ],
    )
    def test_public_generation_raises_the_first_planning_refusal(
        self,
        tmp_path: Path,
        conformed_template: Path,
        mode: c.Infra.CodegenConformMode,
        operation: str,
    ) -> None:
        """A rejected Make declaration stops planning at once with its cause."""
        root, _request, _published, _original = self._lifecycle_fixture(
            tmp_path,
            "declaration-diagnostic",
            conformed_template,
        )
        declaration = "UNDECLARED_PUBLIC_VARIABLE := invalid\n"
        custom = root / "custom.mk"
        custom.write_text(declaration, encoding=c.DEFAULT_ENCODING)
        request = u.Tests.conform_request(
            root,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=mode,
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.OperationError, match="declares a variable"
        ):
            u.Tests.conform_plan_result(root, request)
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.OperationError, match=r"custom\.mk"
        ):
            (
                infra.codegen_generate(request)
                if operation == "generate"
                else infra.codegen_conform(request)
            )
        tm.that(custom.read_text(encoding=c.DEFAULT_ENCODING), eq=declaration)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "scenario", ["concurrent-edit", "lazy-failure", "docs-failure"]
    )
    def test_public_apply_failure_publishes_nothing(
        self,
        tmp_path: Path,
        conformed_template: Path,
        scenario: str,
    ) -> None:
        """A failed apply publishes nothing and never overwrites an edit.

        The drifted Makefile belongs to the control cohort, which plans before
        Python analysis; the lazy and docs refusals arise in later planning
        and admission steps. Generation plans and admits everything before its
        single publication, so a later refusal leaves every file of the tree
        byte-identical, the drifted control file included.
        """
        root, request, published, original = self._lifecycle_fixture(
            tmp_path,
            scenario,
            conformed_template,
        )
        before = TestsFlextInfraConformSupport.project_tree(root)
        if scenario == "docs-failure":
            tm.fail(
                FlextInfraCodegenConform.execute_request(
                    request, execution_context=infra
                ),
                has="Invalid JSON",
            )
            tm.that(published.read_bytes(), eq=original)
            tm.that(TestsFlextInfraConformSupport.project_tree(root), eq=before)
            return
        if scenario == "lazy-failure":
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="is not in the subpath"
            ):
                FlextInfraCodegenConform.execute_request(
                    request, execution_context=infra
                )
            tm.that(published.read_bytes(), eq=original)
            tm.that(TestsFlextInfraConformSupport.project_tree(root), eq=before)
            return
        executor = tm.ok(
            FlextInfraCodegenConform.Generate.from_request(
                request, execution_context=infra
            )
        )
        planned = tm.ok(executor.plan(request))
        target = next(file for file in planned.files if file.path == published)
        foreign = original + b"# concurrent edit\n"
        published.write_bytes(foreign)
        tm.fail(u.Infra.publish_codegen_plans(root, (target,)), has=str(published))
        tm.that(published.read_bytes(), eq=foreign)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_pyproject_plan_preserves_authored_dependency_declarations(
        tmp_path: Path,
    ) -> None:
        """Preserve authored rows while Git provenance rejects a local source."""
        service, request = TestsFlextInfraConformSupport.self_check_conform_service(
            tmp_path,
        )
        request = request.model_copy(
            update={"what": c.Infra.CodegenConformSurface.PYPROJECT},
        )
        # The infrastructure checkout publishes its Git origin (208716f4f).
        u.Tests.initialize_git_repo(
            tmp_path,
            origin_url=u.Tests.repository_ref("flext-infra").url,
        )
        pyproject = tmp_path / c.PYPROJECT_FILENAME
        source = u.Tests.toml_doc(pyproject.read_text(encoding="utf-8"))
        dependencies = [
            "custom-runtime>=0.22",
            "flext-custom @ ../flext-custom",
        ]
        u.Cli.toml_ensure_table(source, "project")["dependencies"] = dependencies
        pyproject.write_text(
            u.Cli.toml_dumps(source),
            encoding="utf-8",
        )

        planned = tm.ok(service.plan(request))
        (manifest,) = (file for file in planned.files if file.path == pyproject)
        tm.that(
            u.Tests.toml_strings_at(
                u.Tests.codegen_file_text(manifest), "project", "dependencies"
            ),
            eq=tuple(dependencies),
        )
        tm.fail(
            u.Infra.declared_git_source(dependencies[1]),
            has="internal dependency direct source must be a git URL",
        )

    @staticmethod
    def _conform_with_rendered_makefile(
        root: Path,
        help_text: str,
        *,
        verb: str = "probe",
    ) -> p.Result[p.Infra.CodegenResult]:
        """Apply conform after declaring ``verb`` with ``help_text``.

        The managed Makefile renders ``verb.description`` for every declared
        ``extra_verbs`` entry into its help block, so a repository manifest
        carrying multi-line help puts those exact lines in the rendered
        artifact through the production renderer -- no substitution of it.

        Returns:
            The resulting ``p.Result[p.Infra.CodegenResult]``.

        """
        distribution = u.Tests.repository_ref(config.Infra.name).distribution
        (root / c.PYPROJECT_FILENAME).write_text(
            f'[project]\nname = "{distribution}"\nversion = "0.12.0.dev0"\n'
            f'description = "{distribution} governed fixture"\n'
            f"requires-python = "
            f'"{config.Infra.codegen.toolchain.python_required_version}"\n'
            'authors = [{name = "FLEXT Team", email = "team@flext.dev"}]\n'
            f'license = "{u.Tests.project_spec(distribution).license}"\n'
            'dependencies = ["flext-cli"]\n',
            encoding="utf-8",
        )
        package_init = root / "src" / distribution.replace("-", "_") / "__init__.py"
        package_init.parent.mkdir(parents=True, exist_ok=True)
        package_init.write_text("", encoding="utf-8")
        declaration = m.Infra.RepositoryDeltaSpec(
            extra_verbs=(m.Infra.MakeVerbSpec(name=verb, description=help_text),),
        )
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
        return infra.codegen_conform(
            u.Tests.conform_request(
                root,
                what=c.Infra.CodegenConformSurface.MAKEFILE,
                scope=c.Infra.CodegenConformScope.SELF,
                mode=c.Infra.CodegenConformMode.APPLY,
            ),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_setext_underline_is_accepted_as_ordinary_content(
        self,
        infra_git_repo: Path,
    ) -> None:
        """A Markdown Setext underline is content, so conform must not reject it."""
        applied = self._conform_with_rendered_makefile(
            infra_git_repo,
            "Probe verb help\n# Title\n=======\ntrailing help",
        )

        tm.ok(applied)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_declared_extra_verb_shadowing_a_canonical_builtin_fails_loud(
        self,
        infra_git_repo: Path,
    ) -> None:
        """A config-declared collision is rejected, never silently dropped."""
        canonical = config.Infra.codegen.make.verbs[0].name

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="must never shadow canonical make.verbs builtins"
        ):
            self._conform_with_rendered_makefile(
                infra_git_repo,
                canonical,
                verb=canonical,
            )
        tm.that((infra_git_repo / c.Infra.MAKEFILE_FILENAME).exists(), eq=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_apply_recovers_declared_managed_pyproject_conflict(
        infra_git_repo: Path,
    ) -> None:
        """Repair a committed managed block through the normal apply plan."""
        root = infra_git_repo
        distribution = u.Tests.repository_ref(config.Infra.name).distribution
        (root / c.PYPROJECT_FILENAME).write_text(
            f'[project]\nname = "{distribution}"\nversion = "0.12.0.dev0"\n'
            f'description = "{distribution} governed fixture"\n'
            f"requires-python = "
            f'"{config.Infra.codegen.toolchain.python_required_version}"\n'
            'authors = [{name = "FLEXT Team", email = "team@flext.dev"}]\n'
            f'license = "{u.Tests.project_spec(distribution).license}"\n'
            'dependencies = ["flext-cli"]\n'
            "\n"
            "[tool.pytest.ini_options]\n"
            'addopts = ["--timeout=10"]\n',
            encoding="utf-8",
        )
        package_init = root / "src" / distribution.replace("-", "_") / "__init__.py"
        package_init.parent.mkdir(parents=True, exist_ok=True)
        package_init.write_text("", encoding="utf-8")

        applied = infra.codegen_conform(
            u.Tests.conform_request(
                root,
                scope=c.Infra.CodegenConformScope.SELF,
                mode=c.Infra.CodegenConformMode.APPLY,
            ),
        )

        tm.ok(applied)
        rendered = (root / c.PYPROJECT_FILENAME).read_text(encoding="utf-8")
        tm.that(rendered, lacks="<<<<<<<")
        addopts = u.Tests.toml_table_at(rendered, "tool", "pytest", "ini_options")[
            "addopts"
        ]
        tm.that(
            addopts,
            eq=list(
                dict.fromkeys((
                    *u.Infra.native_tool_setting(
                        config.Infra.tooling,
                        "pytest.ini_options",
                        "addopts",
                        Sequence[str],
                    ),
                    *(
                        f"--ignore={root}"
                        for root in config.Infra.codegen.exclusions.scenario_data_roots
                    ),
                )),
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_make_uses_declared_native_uv(
        infra_git_repo: Path,
    ) -> None:
        """Inspect the generated selection and execute its declared native UV."""
        root = infra_git_repo
        u.Tests.copy_tracked_mise_seeds(root)
        workspace = TestsFlextInfraConformSupport.standalone_workspace(root)
        TestsFlextInfraConformSupport.apply_conform_surface(
            root,
            workspace,
            c.Infra.CodegenConformSurface.MAKEFILE,
        )
        selected = next(
            line
            for line in (root / c.Infra.MAKEFILE_FILENAME).read_text().splitlines()
            if line.startswith("override UV =")
        )
        tool = next(
            tool for tool in config.Infra.codegen.toolchain.tools if tool.name == "uv"
        )
        selector = tool.selector or tool.name
        tm.that(selected, has=f'which "{tool.version_probe.binary}"')
        tm.that(selected, lacks="UV_VERSION")
        binary = tm.ok(u.Infra.managed_mise_binary(tool.name, root))
        reader = tm.ok(u.Infra.managed_mise_self(root))
        pinned = tm.ok(u.Infra.locked_mise_version(root, selector, tool.version))
        install_root = Path(
            tm.ok(
                u.Cli.run(
                    (str(reader), "-C", str(root), "where", f"{selector}@{pinned}"),
                    m.Cli.RunRequest(cwd=root, timeout=c.Infra.TIMEOUT_SHORT),
                ).map(lambda output: output.stdout.strip()),
            ),
        )
        tm.ok(
            FlextInfraCodegenMiseToolchainProof.installation(
                tool, pinned, (install_root, binary)
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_existing_manifest_converges_to_identical_tree(
        tmp_path: Path,
        conformed_template: Path,
    ) -> None:
        """Test existing manifest converges to identical tree."""
        existing_root = tmp_path / "existing"
        u.Tests.reflink_copy_tree(conformed_template, existing_root)
        u.Tests.copy_tracked_mise_seeds(existing_root, source_root=conformed_template)
        tm.that(
            tm.ok(u.Infra.exact_worktree_root(existing_root)).head_oid is not None,
            eq=True,
        )
        expected_tree = TestsFlextInfraConformSupport.project_tree(existing_root)
        tm.ok(
            u.Cli.atomic_write_text_file(
                existing_root / ".github" / "workflows" / "ci.yml",
                "# committed managed drift\n",
            ),
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                existing_root / "Makefile",
                "# committed managed drift\n",
            ),
        )
        u.Tests.commit_git_changes(existing_root, "Seed committed drift")
        migrated = infra.codegen_conform(
            u.Tests.conform_request(
                existing_root,
                scope=c.Infra.CodegenConformScope.SELF,
                mode=c.Infra.CodegenConformMode.APPLY,
            ),
        )
        tm.ok(migrated)
        actual_tree = TestsFlextInfraConformSupport.project_tree(existing_root)
        tm.that(
            actual_tree,
            eq=expected_tree,
            msg=TestsFlextInfraConformSupport.project_tree_diff(
                expected_tree, actual_tree
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_python_root_outside_env_dirs_still_reaches_a_fixed_point(
        infra_git_repo: Path,
    ) -> None:
        """The gen verb converges for a Python root beyond declarative env_dirs.

        Two derivations used to select the type-checker analysis roots: the
        dependency command discovered roots ON DISK, while conform planned them
        from declarative ``env_dirs``. A project owning a Python directory
        outside that list therefore oscillated between two writers. Conform is
        the sole generation owner, so it must discover and preserve the extra
        root by itself and immediately reach a fixed point.
        """
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        # The defect needs a Python root the declarative env_dirs never lists.
        extra_root = "tools"
        module = root / extra_root / "maintenance.py"
        module.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(u.Cli.atomic_write_text_file(module, "VALUE = 1\n"))
        tm.that(
            extra_root
            in u.Infra.discover_python_dirs(
                root,
                workspace_excluded_top_dirs=(
                    FlextInfraWorkspaceDetector.analysis_excluded_top_dirs(
                        root,
                    ).unwrap()
                ),
            ),
            eq=True,
        )
        tm.that(
            extra_root in config.Infra.tooling.tools.pyrefly.path_rules.env_dirs,
            eq=False,
        )
        tm.ok(
            u.Cli.run(["git", "add", "-A"], m.Cli.RunRequest(cwd=root)).map(
                lambda _: True
            )
        )
        tm.ok(
            u.Cli.run(
                ["git", "commit", "-q", "-m", "Seed python root beyond env_dirs"],
                m.Cli.RunRequest(cwd=root),
            ).map(lambda _: True),
        )

        applied = infra.codegen_conform(
            u.Tests.conform_request(
                root,
                scope=c.Infra.CodegenConformScope.SELF,
                mode=c.Infra.CodegenConformMode.APPLY,
            ),
        )
        tm.ok(applied)

        _assert_conform_check_reaches_fixed_point(root)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_empty_rendered_directory_is_not_a_python_root(
        infra_git_repo: Path,
    ) -> None:
        """An empty rendered directory never enters the native Python roots."""
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        (root / "scripts").mkdir()

        result = infra.codegen_conform(
            u.Tests.conform_request(
                root,
                scope=c.Infra.CodegenConformScope.SELF,
                mode=c.Infra.CodegenConformMode.APPLY,
            ),
        )

        tm.ok(result)
        tm.that(
            u.Tests.toml_table_at(
                (root / c.PYPROJECT_FILENAME).read_text(encoding="utf-8"),
                "tool",
                "pyrefly",
            )["project-includes"],
            lacks="scripts/**/*.py*",
        )

    # Two conform apply cycles plus a check exercise the slow integration harness.
    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_manifestless_existing_root_plans_artifacts_without_project_spec(
        infra_git_repo: Path,
    ) -> None:
        """Test manifestless existing root plans artifacts without project spec."""
        root = infra_git_repo
        repository = u.Tests.repository_ref(
            config.Infra.name,
            role=c.Infra.MakeProfile.STANDALONE,
        )
        create_only = {
            "LICENSE": "existing license\n",
            "custom.mk": "_custom-status-diagnostics:\n\t@true\n",
        }
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        for relative, content in create_only.items():
            tm.ok(u.Cli.atomic_write_text_file(root / relative, content))
        u.Tests.commit_git_changes(root, "Seed manifest-less tree")

        derived = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))
        tm.that(derived.repository.name, eq=repository.name)
        tm.that(derived.repository.distribution, eq=repository.distribution)
        tm.that(derived.repository.url, eq=repository.url)
        tm.that(derived.repository.role, eq=repository.role)
        tm.that(derived.repository.path, eq=Path())
        tm.that(derived.project, eq=None)

        request = u.Tests.conform_request(
            root,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        initial_plan = tm.ok(
            u.Tests.conform_plan_result(root, request),
        )
        plans = {
            file.path.relative_to(root).as_posix(): file for file in initial_plan.files
        }
        for required in (
            "Makefile",
            ".mise.toml",
            ".python-version",
            c.Infra.GITIGNORE,
        ):
            tm.that(plans[required].path, eq=root / required)
            if not (root / required).exists():
                tm.ok(u.Infra.codegen_file_requires_effect(plans[required]))

        applied = infra.codegen_conform(request)
        tm.ok(applied)
        for relative, content in create_only.items():
            tm.that((root / relative).read_text(encoding="utf-8"), eq=content)
        tm.ok((root / "Makefile").is_file())
        tm.ok((root / ".mise.toml").is_file())
        tm.ok((root / ".python-version").is_file())
        tm.ok((root / c.Infra.GITIGNORE).is_file())
        tm.fail((root / ".env.example").exists())
        tm.fail(root / ".env.example" in applied.value.written_files)

        _assert_conform_check_reaches_fixed_point(root)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repository_root_catalog_profile_projects_no_coverage_floor(
        tmp_path: Path,
    ) -> None:
        """Route an arbitrary workspace root through its typed catalog profile."""
        provider = u.Tests.provider()
        repository = u.Tests.repository_ref("arbitrary-root").model_copy(
            update={
                "name": "arbitrary-root",
                "distribution": "arbitrary-root",
                "url": f"{provider.base_url}/arbitrary-root.git",
                "path": Path(),
                "role": c.Infra.MakeProfile.WORKSPACE,
                "package": False,
                "editable": False,
            },
        )
        workspace = u.Tests.workspace_spec(
            repository,
            project=u.Tests.project_spec("arbitrary-root"),
        )
        root = tmp_path / "arbitrary-root"
        root.mkdir()
        u.Tests.initialize_git_repo(root, origin_url=repository.url)
        u.Tests.copy_tracked_mise_seeds(root)
        service, request = TestsFlextInfraConformSupport.check_conform_service(
            root,
            workspace,
            what=c.Infra.CodegenConformSurface.PYPROJECT,
        )

        first = tm.ok(service.plan(request))
        second = tm.ok(service.plan(request))
        first_pyproject = next(
            item for item in first.files if item.path.name == c.PYPROJECT_FILENAME
        )
        second_pyproject = next(
            item for item in second.files if item.path.name == c.PYPROJECT_FILENAME
        )
        rendered_pyproject = u.Tests.codegen_file_text(first_pyproject)
        report = u.Tests.toml_table_at(rendered_pyproject, "tool", "coverage", "report")
        addopts = u.Tests.toml_strings_at(
            rendered_pyproject,
            "tool",
            "pytest",
            "ini_options",
            "addopts",
        )

        tm.that(
            u.Tests.codegen_file_text(second_pyproject),
            eq=u.Tests.codegen_file_text(first_pyproject),
        )
        tm.that(
            set(addopts),
            eq={
                *u.Infra.native_tool_setting(
                    config.Infra.tooling, "pytest.ini_options", "addopts", Sequence[str]
                ),
                *(
                    f"--ignore={root}"
                    for root in config.Infra.codegen.exclusions.scenario_data_roots
                ),
            },
        )
        tm.that(report, lacks="fail_under")

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def rendered_upstream_consumer(tmp_path: Path) -> Path:
        """Generate a standalone consumer against its declared upstream project.

        Returns:
            The independently bootstrapped consumer checkout.

        """
        project = u.Tests.project_spec("consumer").model_copy(
            update={"upstream": "flext_cli"},
        )
        root = tmp_path / "consumer"
        TestsFlextInfraConformSupport.declare_new_project(root, "consumer", project)
        tm.ok(
            FlextInfraCodegenMakeBootstrap(
                repository_root=root,
                apply_changes=True,
            ).execute(),
        )
        return root

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_project_root_inherits_declared_upstream_facets(
        rendered_upstream_consumer: Path,
    ) -> None:
        """The standalone generated package exports its declared upstream facets."""
        package_root = (
            rendered_upstream_consumer / "src/consumer/__init__.py"
        ).read_text(encoding="utf-8")
        entries, _refs = u.Infra.lazy_import_mapping_source(package_root)
        tm.that(dict(entries).get("flext_cli", ()), has="r")
        tm.that(package_root, has='"r"')


class TestsFlextInfraCodegenBootstrap:
    """Prove empty-project bootstrap and the generated public consumer."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("state", "kind"),
        (
            ("new", c.Infra.ProjectKind.INTERNAL),
            ("existing", c.Infra.ProjectKind.INTERNAL),
            ("fork", c.Infra.ProjectKind.THIRD_PARTY_FORK),
        ),
        ids=("new-declared-root", "existing-internal", "third-party-fork"),
    )
    def test_first_plan_admits_only_new_declared_internal_root(
        tmp_path: Path,
        state: str,
        kind: c.Infra.ProjectKind,
    ) -> None:
        """A new root plans control and sources without changing versionable files."""
        root = tmp_path / "flext-first"
        TestsFlextInfraConformSupport.declare_new_project(
            root,
            root.name,
            u.Tests.project_spec(root.name, cli_module=False).model_copy(
                update={"upstream": "flext_core"}
            ),
        )
        (root / "config/tooling.yaml").write_text(
            "Infra:\n  tooling:\n    tools:\n      pyrefly:\n        path-rules:\n"
            "          source-dir: src\n          project-root: .\n"
            "          env-dirs: [src, tests]\n"
            "          project-shared-search-paths: []\n",
            encoding=c.DEFAULT_ENCODING,
        )
        if state == "existing":
            u.Tests.write_native_resolution_project(root, root.name)
        elif state == "fork":
            u.Tests.git_bootstrap(
                root,
                (
                    "remote",
                    "add",
                    "upstream",
                    "https://github.example/upstream/flext-first.git",
                ),
            )
        tm.that(u.Infra.detected_project_kind(root), eq=kind)
        before = TestsFlextInfraConformSupport.project_tree(root)
        request = m.Infra.CodegenGenerateRequest(root=root)
        planner = tm.ok(
            FlextInfraCodegenConform.Generate.from_request(
                request, execution_context=infra
            )
        )
        plan = tm.ok(planner.plan(request))
        tm.that(TestsFlextInfraConformSupport.project_tree(root), eq=before)
        if state != "new":
            tm.that(plan.files, eq=())
            return
        files = {
            file.path.relative_to(root).as_posix(): file.desired_content
            for file in plan.files
        }
        tm.that(
            {
                "pyproject.toml",
                "Makefile",
                "src/flext_first/api.py",
                "tests/test_api.py",
            }.issubset(files),
            eq=True,
        )
        metadata = tm.not_none(files["pyproject.toml"]).decode(c.DEFAULT_ENCODING)
        for path, key, expected in (
            (("deptry",), "known_first_party", ["flext_first"]),
            (
                ("ruff", "lint", "isort"),
                "known-first-party",
                ["flext_first", "tests"],
            ),
            (("pyrefly",), "project-includes", ["src/**/*.py*", "tests/**/*.py*"]),
            (("pyrefly",), "search-path", ["src", "."]),
        ):
            tm.that(u.Tests.toml_table_at(metadata, "tool", *path)[key], eq=expected)
        tm.ok(
            u.Tests.materialize_codegen_plans(
                r[tuple[p.Infra.CodegenFilePlan, ...]].ok(tuple(plan.files))
            )
        )
        tm.that(
            (root / c.PYPROJECT_FILENAME).read_text(encoding=c.DEFAULT_ENCODING),
            eq=metadata,
        )
        tm.that((root / "src/flext_first/api.py").is_file(), eq=True)
        tm.that((root / "tests/test_api.py").is_file(), eq=True)
        tm.that(
            u.Infra.detected_project_kind(root),
            eq=c.Infra.ProjectKind.INTERNAL_FLEXT,
        )

    @staticmethod
    def _assert_editor_settings(
        settings_path: Path,
        root: Path,
        tmp_path: Path,
        editor_settings: t.JsonMapping,
    ) -> None:
        """Assert the projected VS Code editor settings are workspace-relative."""
        interpreter = u.type_adapter(str).validate_python(
            editor_settings["python.defaultInterpreterPath"],
        )
        projected_python = root / interpreter.removeprefix("${workspaceFolder}/")
        tm.that(
            projected_python.resolve(),
            eq=u.Infra.runtime_python(root, runtime_root=root),
        )
        tm.that(editor_settings["editor.wordWrap"], eq=c.ParserBooleanToken.ON)
        tm.that(
            str(tmp_path) in settings_path.read_text(encoding=c.DEFAULT_ENCODING),
            eq=False,
        )

    # These end-to-end scenarios scaffold a project and run its console entry
    # point in a fresh interpreter. The slow marker opts into the single
    # config-owned slow-item budget; tests must not restate that policy locally.
    @flext_infra.FlextInfraTestRunner.nodes.fixture(
        scope="module", params=["flext-demo", "flext-member"]
    )
    @staticmethod
    def bootstrapped_standalone_template(
        tmp_path_factory: t.Tests.TempPathFactory,
        request: t.Tests.FixtureRequest,
    ) -> Path:
        """Bootstrap one published tree per distribution for isolated proofs.

        Returns:
            The shared generated checkout for the requested distribution name.

        """
        name = u.type_adapter(str).validate_python(request.param)
        root = tmp_path_factory.mktemp("bootstrapped-standalone") / name
        settings_path = root / c.Infra.VSCODE_DIRNAME / c.Infra.VSCODE_SETTINGS_FILENAME
        settings_path.parent.mkdir(parents=True)
        settings_path.write_bytes(
            u.Cli.JSON_MAPPING_ADAPTER.dump_json(
                {"editor.wordWrap": c.ParserBooleanToken.ON},
            ),
        )
        TestsFlextInfraConformSupport.declare_new_project(
            root,
            name,
            u.Tests.project_spec(name).model_copy(update={"upstream": "flext_cli"}),
        )
        tm.ok(
            FlextInfraCodegenMakeBootstrap(
                repository_root=root,
                apply_changes=True,
            ).execute(),
            eq=True,
        )
        return root

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def bootstrapped_standalone_project(
        tmp_path: Path,
        bootstrapped_standalone_template: Path,
    ) -> Path:
        """Copy the published tree for one isolated behavior proof.

        Returns:
            The scenario's own bootstrapped standalone checkout.

        """
        root = tmp_path / bootstrapped_standalone_template.name
        u.Tests.reflink_copy_tree(bootstrapped_standalone_template, root)
        u.Tests.copy_tracked_mise_seeds(
            root,
            source_root=bootstrapped_standalone_template,
        )
        return root

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_new_project_is_complete_and_idempotent(
        bootstrapped_standalone_project: Path,
        bootstrapped_standalone_template: Path,
    ) -> None:
        """Reobserve published sources for both standalone distributions."""
        root = bootstrapped_standalone_project
        name = root.name
        tmp_path = root.parent
        settings_path = root / c.Infra.VSCODE_DIRNAME / c.Infra.VSCODE_SETTINGS_FILENAME
        request = u.Tests.conform_request(
            root,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.CHECK,
        )
        planner = tm.ok(
            FlextInfraCodegenConform.Generate.from_request(
                request, execution_context=infra
            ),
        )
        plan = tm.ok(planner.check_managed(request)).plan
        editor_settings = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(
                settings_path.read_text(encoding=c.DEFAULT_ENCODING)
            )
        )
        TestsFlextInfraCodegenBootstrap._assert_editor_settings(
            settings_path,
            root,
            tmp_path,
            editor_settings,
        )
        tm.that(
            str(bootstrapped_standalone_template.parent)
            in settings_path.read_text(encoding=c.DEFAULT_ENCODING),
            eq=False,
        )
        tm.that(
            (root / "README.md").read_text(encoding="utf-8"),
            has=c.Infra.GENERATED_HEADER,
        )
        tm.that(
            (root / "docs/api-reference/generated/public-api.md").read_text(
                encoding="utf-8",
            ),
            has=f"::: {u.Infra.project_package_name(root)}\n",
        )
        tm.that(
            (root / "docs/api-reference/generated/modules/index.md").is_file(),
            eq=True,
        )
        docs = tm.ok(
            FlextInfraDocGenerator(repository_root=root).generate(
                m.Infra.DocsGenerateRequest(repository_root=root),
            ),
        )
        tm.ok(all(report.changed_files == 0 for report in docs))
        makefile_plan = next(
            item for item in plan.files if item.path.name == c.Infra.MAKEFILE_FILENAME
        )
        tm.that(
            u.Tests.codegen_file_text(makefile_plan),
            has=f"MAKE_PROFILE := {c.Infra.MakeProfile.STANDALONE.value}",
        )
        tm.that(plan.request.root, eq=root.resolve())
        manifest = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))
        tm.that(manifest.name, eq=name)
        # Beads belongs to the environment that enables it (operator order
        # 2026-12-17): a new project carries no generated ledger identity nor route.
        tm.fail((root / "config" / "beads.yaml").exists())
        tm.fail((root / c.Infra.BEADS_DIRNAME).exists())
        tm.ok((root / c.PYPROJECT_FILENAME).is_file())
        tm.ok((root / ".env.example").is_file())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_new_project_runs_cli_and_generated_tests(
        bootstrapped_standalone_project: Path,
    ) -> None:
        """Run the generated CLI and both public API cases."""
        root = bootstrapped_standalone_project
        name = root.name
        package_name = name.replace("-", "_")
        pythonpath = os.pathsep.join(
            part
            for part in (str(root / "src"), os.environ.get("PYTHONPATH", ""))
            if part
        )
        process = u.Cli.run(
            [sys.executable, "-m", package_name, "ping"],
            m.Cli.RunRequest(
                cwd=root,
                env={**os.environ, "PYTHONPATH": pythonpath},
                timeout=c.Infra.TIMEOUT_DEFAULT,
            ),
        ).map(lambda output: output.stdout.strip())
        tm.ok(process, eq="✅ pong")
        runner = u.Tests.PytestRunner.runner_for(
            root, target_selection=("tests/test_api.py",)
        )
        tm.that(
            tm.ok(runner.execute_file()),
            eq=flext_infra.FlextInfraTestRunner.nodes.ExitCode.OK.value,
        )
        tm.that(
            u.Tests.PytestRunner.summary(root / runner.reports),
            has="executed=2\n",
        )
