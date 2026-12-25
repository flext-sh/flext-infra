"""Contract tests for the empty-render publication guard.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import (
    FlextInfraCodegenConform,
    FlextInfraConfig,
    FlextInfraPyprojectModernizer,
    FlextInfraTestRunner,
    FlextInfraWorkspaceDetector,
    c,
    config,
    e,
    m,
    p,
    r,
    t,
    tm,
    u,
)
from tests.unit.codegen import TestsFlextInfraConformSupport

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraArtifactRenderEmptyGuard:
    """A managed render that produced no content must fail loud, never publish.

    A workflow fragment gated on an undeclared capability layer (the
    ``private_dependency_auth`` incident) rendered 0 bytes
    and was emitted verbatim: consumers inspected the directory, saw the
    artifact present, and concluded the capability was delivered while every
    step it owns was silently absent. The render funnel owns the refusal:
    empty render in, typed planning refusal raised, naming the template, the
    destination, and the declaration cause.
    """

    # The private-dependency workflow fragment: a real packaged template whose
    # whole body is gated on the private-dependency capability layer.
    GATED_FRAGMENT: Path = Path(
        "base/.github/workflows/_fragments/private_dependency_auth.j2"
    )
    # A real packaged macro library: its body is macro definitions only, so a
    # direct render keeps only the trailing newline the renderer preserves.
    MACRO_LIBRARY: Path = Path(
        "base/.github/workflows/_fragments/shallow_submodules.j2"
    )
    # A real packaged template with no template syntax: its render is its source
    # below the policy header that the generator writes.
    STATIC_TEMPLATE: Path = Path("base/config/gitleaks-release.toml.j2")
    SELECTED_WORKFLOW: str = ".github/workflows/selected-capability.yml"
    SELECTED_FRAGMENT: str = "selected-capability.txt"

    @staticmethod
    def _selection(destination: str, source: Path) -> t.JsonMapping:
        """Repository codegen config that selects ``source`` at ``destination``.

        Returns:
            The repository-local configuration document.

        """
        return {
            "Infra": {
                "codegen": {
                    "templates": {
                        "entries": {
                            destination: {
                                "source": source.as_posix(),
                                "profiles": [
                                    profile.value for profile in c.Infra.MakeProfile
                                ],
                                "ownership": {"owner": "codegen", "policy": "full"},
                            },
                        },
                    },
                },
            },
        }

    @staticmethod
    def _select_workflow(root: Path, source: Path) -> Path:
        """Select one packaged template as a workflow through repository config.

        The repository declares the artifact but never declares the data
        layer its template is gated on.

        Returns:
            The selected destination path.

        """
        destination = TestsFlextInfraArtifactRenderEmptyGuard.SELECTED_WORKFLOW
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        manifest_path = u.Tests.write_standalone_workspace_manifest(
            root,
            config.Infra.name,
        )
        tm.ok(
            u.Cli.yaml_dump(
                manifest_path.with_name(c.Infra.CODEGEN_CONFIG_FILENAME),
                TestsFlextInfraArtifactRenderEmptyGuard._selection(destination, source),
            ),
        )
        return root / destination

    @staticmethod
    def _refusal(root: Path, source: Path) -> tuple[str, Path]:
        """Plan the selected workflow through the public conform boundary.

        Returns:
            The planning refusal diagnostic and the unpublished destination.

        """
        destination = TestsFlextInfraArtifactRenderEmptyGuard._select_workflow(
            root, source
        )
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.WORKFLOWS,
        )
        with FlextInfraTestRunner.nodes.raises(e.OperationError) as raised:
            u.Tests.conform_plan_result(root, request)
        return str(raised.value), destination

    @staticmethod
    def _scaffold_request(
        tmp_path: Path, source: Path
    ) -> tuple[Path, p.Infra.CodegenGenerateRequest, p.Infra.WorkspaceSpec]:
        """Declare a new repository whose config selects one packaged template.

        Returns:
            The repository root, its scaffold request and its workspace.

        """
        root = tmp_path / "project"
        root.mkdir()
        _, _, local_config = FlextInfraConfig.config_layer_paths_for_repository(
            root,
            filename=c.Infra.CODEGEN_CONFIG_FILENAME,
        )
        local_config.parent.mkdir()
        tm.ok(
            u.Cli.yaml_dump(
                local_config,
                TestsFlextInfraArtifactRenderEmptyGuard._selection(
                    TestsFlextInfraArtifactRenderEmptyGuard.SELECTED_FRAGMENT,
                    source,
                ),
            ),
        )
        u.Tests.copy_tracked_mise_seeds(root)
        u.Tests.initialize_git_repo(root)
        repository = u.Tests.repository_ref("fixture-project")
        workspace = u.Tests.workspace_spec(
            repository,
            project=u.Tests.project_spec(repository.name),
        )
        return root, u.Tests.conform_request(root), workspace

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_empty_render_fails_loud_naming_template_and_cause(
        infra_git_repo: Path,
    ) -> None:
        """A 0-byte render raises a planning refusal naming template and cause."""
        source = TestsFlextInfraArtifactRenderEmptyGuard.GATED_FRAGMENT
        diagnostic, destination = TestsFlextInfraArtifactRenderEmptyGuard._refusal(
            infra_git_repo, source
        )
        tm.that(diagnostic, has=str(source))
        tm.that(diagnostic, has=destination.name)
        tm.that(diagnostic, has="render produced no content")
        tm.that(diagnostic, has="consumer declaration error")
        tm.fail(destination.exists())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_whitespace_render_fails_loud_with_template_stage_prefix(
        tmp_path: Path,
    ) -> None:
        """A whitespace-only render is refused and carries the planner banner."""
        root, request, workspace = (
            TestsFlextInfraArtifactRenderEmptyGuard._scaffold_request(
                tmp_path,
                TestsFlextInfraArtifactRenderEmptyGuard.MACRO_LIBRARY,
            )
        )
        with FlextInfraTestRunner.nodes.raises(e.OperationError) as raised:
            u.Tests.conform_plan_result(root, request, workspace=workspace)
        diagnostic = str(raised.value)
        tm.that(diagnostic, has="stage=templates ")
        tm.that(diagnostic, has="repository=")
        tm.that(diagnostic, has="publishing a 0-byte artifact is forbidden")
        tm.fail(
            (root / TestsFlextInfraArtifactRenderEmptyGuard.SELECTED_FRAGMENT).exists()
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_rendered_content_passes_through_verbatim(
        tmp_path: Path,
    ) -> None:
        """A render with real content passes through byte-exact."""
        source = TestsFlextInfraArtifactRenderEmptyGuard.STATIC_TEMPLATE
        root, request, workspace = (
            TestsFlextInfraArtifactRenderEmptyGuard._scaffold_request(tmp_path, source)
        )
        content = (
            u.Infra.codegen_templates_root(config.Infra.codegen) / source
        ).read_text(
            encoding=c.DEFAULT_ENCODING,
        )
        plan = tm.ok(u.Tests.conform_plan_result(root, request, workspace=workspace))
        tm.that(
            u.Tests.planned_text(
                plan, TestsFlextInfraArtifactRenderEmptyGuard.SELECTED_FRAGMENT
            ),
            eq=f"# {c.Infra.GENERATED_KEY} full\n{content}",
        )
        tm.fail(
            (root / TestsFlextInfraArtifactRenderEmptyGuard.SELECTED_FRAGMENT).exists()
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("publishes_contract", [False, True])
    def test_source_plan_seals_installed_family_root_imports(
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
        *,
        publishes_contract: bool,
    ) -> None:
        """The actual family census contributes native supplier bytes before effects."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        family_name = f"{c.NAMESPACE_FAMILY_PREFIX}family_contract"
        project_name = family_name.replace("_", "-")
        family_root, family = u.Tests.create_lazy_init_workspace(
            root,
            project_name=project_name,
            package_name=family_name,
        )
        (root / ".gitmodules").write_text(
            f'[submodule "{project_name}"]\n'
            f"    path = {project_name}\n"
            f"    url = https://example.invalid/{project_name}.git\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (family / "__init__.py").write_text(
            "from typing import TYPE_CHECKING\n"
            "from .version import __version__\n"
            "from .marker import c\n__all__ = ['c']\n"
            "if TYPE_CHECKING:\n    from .typing_only import OnlyForTyping\n"
            + (
                f"_LAZY_IMPORTS = {{'c': ('{family_name}.marker', 'Constants')}}\n"
                if publishes_contract
                else ""
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        (family / "marker.py").write_text(
            "class Constants: pass\nc = Constants\n", encoding=c.DEFAULT_ENCODING
        )
        (family / "version.py").write_text(
            "__version__ = '1'\n", encoding=c.DEFAULT_ENCODING
        )
        (family / "typing_only.py").write_text(
            "class OnlyForTyping: pass\n", encoding=c.DEFAULT_ENCODING
        )
        metadata = family.parent / f"{family_name}-1.dist-info"
        metadata.mkdir()
        (metadata / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: {project_name}\nVersion: 1\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (metadata / "top_level.txt").write_text(
            family.name + "\n", encoding=c.DEFAULT_ENCODING
        )
        native_consumer(
            "from flext_core import u\n"
            "from flext_infra.codegen import FlextInfraStagedPackage as staging\n"
            "root, family_root, package, family = map(Path, sys.argv[1:])\n"
            "candidates = u.family_discovery_candidates()\n"
            "assert family.name in {name for _, name in candidates}\n"
            "published = family.name in u.project_alias_owners()\n"
            f"assert published is {publishes_contract!r}\n"
            "target = package / 'chosen.py'\n"
            "plan = staging.plan_sources(root, {target: 'value = 1\\n'}).unwrap()\n"
            "assert family.name in {layout.package_name for layout in plan.layouts}\n"
            "sealed = {state.path: state for state in plan.inputs}\n"
            # The census elects the family as a read-only closure root, so
            # every family source contributes its exact original bytes.
            "for name in ('__init__.py', 'version.py', 'marker.py',"
            " 'typing_only.py'):\n"
            "    path = family / name\n"
            "    assert sealed[path].content == path.read_bytes()\n"
            "assert family_root / 'pyproject.toml' not in sealed\n"
            "assert not target.exists()\n",
            str(root),
            str(family_root),
            str(package),
            str(family),
            cwd=family.parent,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_generated_initializer_republishes_identical_bytes(
        tmp_path: Path,
    ) -> None:
        """Generator-owned initializers share one repair; authored bytes do not."""
        root = tmp_path
        u.Tests.provision_checkout(root)
        destination = root / c.Infra.INIT_PY
        body = (
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            "    from .combined import Combined\n"
            '__all__ = ("Combined",)\n'
        )

        def planned() -> p.Infra.CodegenFilePlan:
            return m.Infra.CodegenFilePlan(
                project=root,
                path=destination,
                before=tm.ok(u.Cli.atomic_read_binary_file_state(destination)),
                desired_content=f"{c.Infra.AUTOGEN_HEADER}\n{body}".encode(
                    c.DEFAULT_ENCODING
                ),
                desired_mode=c.Infra.CONFIG_SPEC[1],
            )

        def normalized() -> bytes | None:
            changes = tm.ok(u.Infra.normalized_codegen_changes((planned(),)))
            return changes[0].desired_content

        created = tm.not_none(normalized())
        destination.write_bytes(b"")
        tm.that(normalized(), eq=created)
        tm.ok(u.Infra.publish_codegen_plans(root, (planned(),)))
        tm.that(destination.read_bytes(), eq=created)
        tm.that(normalized(), eq=created)
        # The author's own findings stay: only what the edit introduced is repaired.
        destination.write_text(body, encoding=c.DEFAULT_ENCODING)
        tm.that(normalized(), ne=created)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_normalized_python_output_is_repaired_and_idempotent(
        tmp_path: Path,
    ) -> None:
        """Generated Python passes the destination's lint and format repair once."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        destination = package / "prepared.py"
        plan = m.Infra.CodegenFilePlan(
            project=root,
            path=destination,
            before=tm.ok(u.Cli.atomic_read_binary_file_state(destination)),
            desired_content=b"values=dict(answer=42)\n",
            desired_mode=c.Infra.CONFIG_SPEC[1],
        )
        normalized = tm.ok(u.Infra.normalized_codegen_changes((plan,)))
        emitted = tm.not_none(normalized[0].desired_content)
        # The destination's own Ruff policy decides the repair; the candidate
        # changes and the formatter spaces its assignment.
        tm.that(emitted, ne=b"values=dict(answer=42)\n")
        tm.that(emitted, has=b"values = ")
        repeated = tm.ok(
            u.Infra.normalized_codegen_changes((
                m.Infra.CodegenFilePlan(
                    project=root,
                    path=destination,
                    before=plan.before,
                    desired_content=emitted,
                    desired_mode=c.Infra.CONFIG_SPEC[1],
                ),
            ))
        )
        tm.that(repeated[0].desired_content, eq=emitted)
        tm.fail(destination.exists())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_public_check_schema_cannot_redirect_candidate_runtime() -> None:
        """The public CLI payload never exposes a physical runtime override."""
        schema = m.Infra.RunCommand.model_json_schema(by_alias=True)
        properties = schema["properties"]
        tm.fail("runtime_root" in properties)
        tm.fail("runtime-root" in properties)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_project_normalization_uses_each_destination_policy(
        tmp_path: Path,
    ) -> None:
        """Each owning project normalizes under only its own lint policy."""
        workspace = u.Tests.create_lazy_init_workspace(tmp_path)[0]
        plans: list[p.Infra.CodegenFilePlan] = []
        for name, selected in (("first", "F"), ("second", "UP")):
            root, package = u.Tests.create_lazy_init_workspace(
                workspace,
                project_name=f"prepared-{name}",
                package_name=f"prepared_{name}",
            )
            metadata = root / c.PYPROJECT_FILENAME
            document = tm.not_none(
                u.Cli.toml_parse_text(metadata.read_text(encoding=c.DEFAULT_ENCODING))
            )
            document["tool"] = {"ruff": {"lint": {"select": [selected]}}}
            metadata.write_text(u.Cli.toml_dumps(document), encoding=c.DEFAULT_ENCODING)
            destination = package / "prepared.py"
            plans.append(
                m.Infra.CodegenFilePlan(
                    project=root,
                    path=destination,
                    before=tm.ok(u.Cli.atomic_read_binary_file_state(destination)),
                    desired_content=b"import os\n\nvalue = 1\n",
                    desired_mode=c.Infra.CONFIG_SPEC[1],
                )
            )
        first, second = tm.ok(u.Infra.normalized_codegen_changes(tuple(plans)))
        tm.fail(b"import os" in tm.not_none(first.desired_content))
        tm.ok(b"import os" in tm.not_none(second.desired_content))
        tm.fail(any(plan.path.exists() for plan in plans))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_normalization_reads_the_pyproject_staged_in_the_same_plan_set(
        tmp_path: Path,
    ) -> None:
        """A tooling change staged with a candidate governs that candidate's repair."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        metadata = root / c.PYPROJECT_FILENAME
        document = tm.not_none(
            u.Cli.toml_parse_text(metadata.read_text(encoding=c.DEFAULT_ENCODING))
        )
        # Only the rule selection changes; the fleet target version stays, so
        # UP040 applies to the declared Python line.
        ruff = u.Cli.toml_mapping_ensure_table(
            u.Cli.toml_mapping_ensure_table(document, "tool"), "ruff"
        )
        ruff["lint"] = {"select": ["UP040"]}
        metadata.write_text(u.Cli.toml_dumps(document), encoding=c.DEFAULT_ENCODING)
        staged = tm.not_none(
            u.Cli.toml_parse_text(metadata.read_text(encoding=c.DEFAULT_ENCODING))
        )
        staged_ruff = u.Cli.toml_mapping_ensure_table(
            u.Cli.toml_mapping_ensure_table(staged, "tool"), "ruff"
        )
        staged_ruff["lint"] = {"select": ["UP040"], "unfixable": ["UP040"]}
        destination = package / "facade.py"
        candidate = (
            b"from typing import TypeAlias\n\n\n"
            b"class Facade:\n    Owner: TypeAlias = int\n"
        )

        def plan(content: bytes, path: Path) -> p.Infra.CodegenFilePlan:
            return m.Infra.CodegenFilePlan(
                project=root,
                path=path,
                before=tm.ok(u.Cli.atomic_read_binary_file_state(path)),
                desired_content=content,
                desired_mode=c.Infra.CONFIG_SPEC[1],
            )

        stale = tm.ok(
            u.Infra.normalized_codegen_changes((plan(candidate, destination),))
        )
        tm.that(tm.not_none(stale[0].desired_content), has=b"type Owner = int")
        current = tm.ok(
            u.Infra.normalized_codegen_changes((
                plan(u.Cli.toml_dumps(staged).encode(c.DEFAULT_ENCODING), metadata),
                plan(candidate, destination),
            ))
        )
        emitted = tm.not_none(current[1].desired_content)
        tm.that(emitted, has=b"Owner: TypeAlias = int")
        tm.that(emitted, lacks=b"type Owner")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "namespace",
        (
            *(
                root
                for root in config.Infra.source_scan.roots
                if root != c.Infra.DEFAULT_SRC_DIR and root.isidentifier()
            ),
            "project_support",
        ),
    )
    def test_candidate_namespace_normalization_matches_published_sources(
        tmp_path: Path,
        namespace: str,
    ) -> None:
        """Planned auxiliary packages keep the same imports after publication."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        metadata = root / c.PYPROJECT_FILENAME
        original = metadata.read_bytes()
        destination = root / namespace / "consumer.py"
        sources = {
            root / namespace / c.Infra.INIT_PY: '"""Auxiliary package."""\n',
            root / namespace / "helpers.py": "ANSWER = 42\n",
            destination: (
                "from flext_tests import tm\n"
                f"from {namespace}.helpers import ANSWER\n\n"
                f"import {package.name}\n\n"
                f"__all__ = ['ANSWER', '{package.name}', 'tm']\n"
            ),
        }
        with u.Infra.workspace_candidate_project(
            root, planned_sources=sources
        ) as project:
            first_party = u.Infra.first_party_namespaces(
                path=root, source_project=project
            )
            tm.that(first_party, has=namespace, lacks="flext_tests")
            tm.that(
                u.Infra.deptry_first_party_namespaces(
                    path=root, source_project=project
                ),
                has=package.name,
                lacks=namespace,
            )
            document = tm.not_none(
                u.Cli.toml_parse_text(original.decode(c.DEFAULT_ENCODING))
            )
            isort = u.Cli.toml_mapping_ensure_path(
                document,
                (c.Infra.TOOL, c.Infra.RUFF, c.Infra.LINT_SECTION, c.Infra.ISORT),
            )
            isort[c.Infra.KNOWN_FIRST_PARTY_HYPHEN] = list(first_party)
            plans = u.Infra.workspace_declared_sources(
                root, (), {**sources, metadata: u.Cli.toml_dumps(document)}
            )
            normalized = tm.ok(u.Infra.normalized_codegen_changes(plans))
        emitted = tm.not_none(
            next(
                change.desired_content
                for change in normalized
                if change.path == destination
            )
        )
        tm.that(emitted, has=b"from flext_tests import tm\n\n")
        tm.that(metadata.read_bytes(), eq=original)
        tm.fail((root / namespace).exists())

        tm.ok(
            u.Tests.materialize_codegen_plans(
                r[tuple[p.Infra.CodegenFilePlan, ...]].ok(plans)
            )
        )
        tm.that(
            u.Infra.first_party_namespaces(path=root),
            eq=first_party,
        )
        published = tm.ok(
            u.Infra.normalize_source(root, destination, sources[destination])
        )
        tm.that(published.encode(c.DEFAULT_ENCODING), eq=emitted)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "planned_manifest", (False, True), ids=("without-manifest", "with-manifest")
    )
    def test_candidate_production_namespaces_reach_tooling_context(
        tmp_path: Path,
        *,
        planned_manifest: bool,
    ) -> None:
        """Both entries classify planned Python with or without a planned manifest."""
        root = tmp_path / "flext-candidate"
        project = u.Tests.project_spec(root.name).model_copy(
            update={"repository_namespace_packages": ("declared_namespace",)}
        )
        TestsFlextInfraConformSupport.declare_new_project(root, root.name, project)
        (root / "declared_namespace").mkdir()
        (root / "config/tooling.yaml").write_text(
            "Infra:\n  tooling:\n    tools:\n      pyrefly:\n        path-rules:\n"
            "          source-dir: src\n          project-root: .\n"
            "          env-dirs: [src, tests, scripts, examples]\n"
            "          project-shared-search-paths: []\n",
            encoding=c.DEFAULT_ENCODING,
        )
        workspace = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))
        request = m.Infra.ToolingContextRequest(
            environment_dir=root / c.Infra.ENVIRONMENT_DIRECTORY,
            planned_sources={},
            project_name=root.name,
            package_name=project.package_name,
            path=root / c.PYPROJECT_FILENAME,
            codegen=tm.ok(u.Infra.load_codegen_inputs(root)).spec,
            runtime_dependency_overlay=(),
            declared_project_dependencies=("flext-tests",),
            topology=m.Infra.PyprojectDeclaredTopology(
                declared_python_dirs=("src", "tests", "scripts", "examples"),
                declared_python_dirs_are_complete=True,
                repository_namespace_packages=project.repository_namespace_packages,
            ),
        )
        modernizer = FlextInfraPyprojectModernizer(
            repository_root=root,
            skip_check=True,
            managed_artifacts=u.Infra.empty_snapshot().resolution,
        )
        inputs = FlextInfraCodegenConform.Generate.resolve_render_inputs(
            target=TestsFlextInfraConformSupport.conform_target(
                root, workspace.repository, make_profile=workspace.repository.role
            ).model_copy(update={"project": project}),
            workspace=workspace,
            codegen=request.codegen,
            tooling_runtime=tm.ok(modernizer.resolve_tooling_context(request)),
            managed_artifacts=u.Infra.empty_snapshot(),
        )
        tm.that(
            tm.not_none(inputs.tooling_runtime).tool_options["deptry"][
                "known_first_party"
            ],
            eq=["declared_namespace"],
        )
        (root / "scripts").mkdir()
        (root / "scripts/retired.py").write_text("VALUE = 1\n", encoding="utf-8")
        manifest = {
            request.path: '[project]\nname="flext-candidate"\nversion="0.1.0"\n'
        }
        subfacade = Path("src/flext_candidate/_utilities/xlsx.py")
        planned = u.Infra.workspace_declared_sources(
            root,
            (),
            {
                **(manifest if planned_manifest else {}),
                root / "src/flext_candidate/__init__.py": (
                    '"""Production package."""\n'
                ),
                root / subfacade: (
                    f"{c.Infra.AUTOGEN_HEADER}\ndef render() -> object:\n"
                    "    from flext_candidate._utilities._xlsx import Sheet\n\n"
                    "    return Sheet()\n"
                ),
                root / subfacade.with_name("_xlsx") / c.Infra.INIT_PY: "",
                root / "tests/__init__.py": '"""Auxiliary package."""\n',
                root / "scripts/retired.py": None,
            },
        )
        with u.Infra.workspace_candidate_project(
            root, declared_files=planned
        ) as candidate:
            tm.that(candidate.source_query(request.path, "isfile"), eq=planned_manifest)
            tooling = FlextInfraCodegenConform.Generate.planned_source_tooling(
                inputs, planned, source_project=candidate
            )
            for resolved in (
                tm.ok(
                    modernizer.resolve_tooling_context(
                        request, source_project=candidate
                    )
                ),
                tooling,
            ):
                tm.that(
                    resolved.tool_options["deptry"]["known_first_party"],
                    eq=["declared_namespace", "flext_candidate"],
                )
                tm.that(
                    resolved.tool_options["pyrefly"]["project-includes"],
                    eq=["src/**/*.py*", "tests/**/*.py*"],
                )
                tm.that(
                    resolved.tool_options["pyrefly"]["search-path"], eq=["src", "."]
                )
        tm.fail((root / "src").exists())
        tm.fail((root / "tests").exists())
        tm.fail(request.path.exists())
        tm.that(
            (root / "scripts/retired.py").read_text(encoding="utf-8"), eq="VALUE = 1\n"
        )

        planned = u.Infra.workspace_declared_sources(root, planned, manifest)
        tm.ok(
            u.Tests.materialize_codegen_plans(
                r[tuple[p.Infra.CodegenFilePlan, ...]].ok(planned)
            )
        )
        request = request.model_copy(
            update={
                "topology": request.topology.model_copy(
                    update={"declared_python_dirs_are_complete": False}
                ),
            }
        )
        resolved = tm.ok(modernizer.resolve_tooling_context(request))
        tm.that(
            resolved.tool_options["deptry"]["known_first_party"],
            eq=["declared_namespace", "flext_candidate"],
        )
        tm.that(
            resolved.tool_options["pyrefly"],
            eq=tooling.tool_options["pyrefly"],
        )
        tm.fail((root / "scripts/retired.py").exists())
        tm.that(
            FlextInfraCodegenConform.Generate.planned_source_tooling(
                inputs.model_copy(update={"tooling_runtime": tooling}), planned
            )
            is tooling,
            eq=True,
        )

        def lifted(context: p.Infra.ToolingRuntimeContext) -> t.JsonMapping:
            document = u.Tests.toml_payload(context.configuration)
            return u.Cli.toml_mapping_ensure_path(
                t.Infra.MUTABLE_INFRA_MAPPING_ADAPTER.validate_python(document),
                (
                    c.Infra.TOOL,
                    c.Infra.RUFF,
                    c.Infra.LINT_SECTION,
                    c.Infra.PER_FILE_IGNORES,
                ),
            )

        declared = lifted(tm.not_none(inputs.tooling_runtime))
        tm.that(declared, empty=False)
        tm.that(
            lifted(tooling),
            eq={**declared, subfacade.as_posix(): ["import-outside-top-level"]},
        )
