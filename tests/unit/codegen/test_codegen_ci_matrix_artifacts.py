"""Public contract for generated CI dependency, distro and host workflow artifacts.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from pathlib import Path

import flext_infra
from tests import c, config, t, tm, u
from tests.unit.codegen import TestsFlextInfraCodegenCiMatrixSupport


@flext_infra.FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraCodegenCiMatrixArtifacts(TestsFlextInfraCodegenCiMatrixSupport):
    """Prove generated dependency, distro and host workflow artifacts."""

    _binding_prefix = (
        f"{c.Infra.CODEMOD_IMPORT_HEADER_SHAPE}{c.Infra.CODEMOD_GENERATED_ID_SEPARATOR}"
    )

    @staticmethod
    def _native_owner(attribute: str) -> type:
        """Return the public ``u.Infra`` base that declares ``attribute``."""
        return next(owner for owner in u.Infra.__mro__ if attribute in vars(owner))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_fresh_render_projects_no_generated_ast_grep_rules(
        rendered_project: Path,
    ) -> None:
        """Generated ast-grep utilities and rules live only in memory.

        ``make mod`` renders them for its cascade, so a fresh render publishes
        none of them, while the same project still renders them in memory.
        """
        root = rendered_project.absolute()
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            rendered = u.Infra.codemod_native_generated(
                snapshot, root, config.Infra.codegen.ast_grep, catalogs={}
            )
        tm.that(len(rendered.utilities), gt=0)
        for retired in config.Infra.codegen.retired_projections:
            if isinstance(retired, str) and retired.startswith("config/rules/ast-grep"):
                tm.that((root / retired).exists(), eq=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_rendering_key_is_independent_of_the_checkout_directory_name(
        rendered_project: Path,
        tmp_path: Path,
    ) -> None:
        """Identical content in a differently named checkout shares one rendering."""
        source = rendered_project.absolute()
        renamed = tmp_path / f"{source.name}-renamed-checkout"
        u.Tests.reflink_copy_tree(source, renamed)
        keys: list[str] = []
        for root in (source, renamed):
            with u.Infra.codemod_workspace_snapshot(root) as snapshot:
                u.Infra.codemod_native_generated(
                    snapshot, root, config.Infra.codegen.ast_grep, catalogs={}
                )
                keys.extend(digest for _, digest in snapshot.codemod_renderings)
        tm.that(len(keys), eq=2)
        tm.that(keys[0], eq=keys[1])

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_selected_static_rule_skips_generated_scope_producers(
        mod_workspace: Path,
        monkeypatch: t.Tests.MonkeyPatch,
    ) -> None:
        """An authored selection does not build generated scope facts."""
        root = mod_workspace.absolute()

        def fail_scope_producers(*_args: object, **_kwargs: object) -> object:
            msg = "static authored selection must not build generated scopes"
            raise AssertionError(msg)

        with monkeypatch.context() as selected:
            selected.setattr(
                TestsFlextInfraCodegenCiMatrixArtifacts._native_owner(
                    "codemod_native_scopes"
                ),
                "codemod_native_scopes",
                classmethod(fail_scope_producers),
            )
            with u.Infra.codemod_workspace_snapshot(root) as snapshot:
                plan = tm.ok(
                    u.Infra.codemod_rule_plan(
                        snapshot,
                        rule_ids=("pydantic-field-positional-default",),
                    )
                )

        selected_rule = "pydantic-field-positional-default"
        tm.that(plan.selected_rule_ids, eq=(selected_rule,))
        tm.that(
            tuple(
                rule.id
                for rule in plan.rules
                if not rule.id.startswith(
                    TestsFlextInfraCodegenCiMatrixArtifacts._binding_prefix
                )
            ),
            eq=(selected_rule,),
        )
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            unknown = u.Infra.codemod_rule_plan(
                snapshot, rule_ids=("missing-static-rule",)
            )
        tm.ok(unknown.failure)
        tm.that(unknown.error, has="unknown codemod rule IDs: missing-static-rule")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_selected_partition_retains_scopes_and_unselected_rendering_is_full(
        mod_workspace: Path,
    ) -> None:
        """A real generated partition retains the native scopes it consumes."""
        root = mod_workspace.absolute()
        spec = config.Infra.codegen.ast_grep
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            plan = tm.ok(u.Infra.codemod_rule_plan(snapshot))
            generated_rule_id = next(
                rule.id for rule in plan.rules if rule.partition_of is not None
            )
            selected = u.Infra.codemod_native_generated(
                snapshot, root, spec, rule_ids=(generated_rule_id,), catalogs={}
            )
            default = u.Infra.codemod_native_generated(
                snapshot, root, spec, catalogs={}
            )
            explicit_none = u.Infra.codemod_native_generated(
                snapshot, root, spec, rule_ids=None, catalogs={}
            )

        tm.that(
            tuple(
                identity
                for identity in selected.rules
                if not identity.startswith(
                    TestsFlextInfraCodegenCiMatrixArtifacts._binding_prefix
                )
            ),
            eq=(generated_rule_id,),
        )
        tm.that(selected.scopes, empty=False)
        tm.that(selected.scopes, eq=default.scopes)
        tm.that(len(default.rules), gt=len(selected.rules))
        tm.that(explicit_none, eq=default)

    class TestsRenovateCooldown:
        """Prove the supply-chain cooldown projected into Renovate."""

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_renovate_applies_the_fleet_cooldown_everywhere(
            rendered_project: Path,
        ) -> None:
            """The generated Renovate config carries the one configured cooldown."""
            root = rendered_project
            days = config.Infra.codegen.toolchain.dependency_cooldown_days

            tm.that((root / ".github" / "dependabot.yml").exists(), eq=False)
            document = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
                tm.ok(
                    u.Cli.json_loads(
                        (root / ".github" / "renovate.json").read_text(
                            encoding="utf-8",
                        ),
                    ),
                ),
            )
            tm.that(document["minimumReleaseAge"], eq=f"{days} days")
            rules = [
                u.Cli.JSON_MAPPING_ADAPTER.validate_python(item)
                for item in u.Cli.JSON_LIST_ADAPTER.validate_python(
                    document["packageRules"],
                )
            ]
            groups = {str(rule["groupName"]) for rule in rules if "groupName" in rule}
            tm.that(groups, eq={"github-actions", "python"})

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_cooldown_exclusion_is_the_direct_git_requirement_set(
            tmp_path: Path,
        ) -> None:
            """Only requirements taken by direct reference are excluded."""
            pyproject = tmp_path / c.PYPROJECT_FILENAME
            pyproject.write_text(
                "[project]\n"
                'name = "example"\n'
                'version = "0.1.0"\n'
                "dependencies = [\n"
                '  "registry-package>=1.0",\n'
                '  "example-local @ git+https://example.invalid/local.git@main",\n'
                "]\n"
                "[dependency-groups]\n"
                'dev = ["example-fork @ git+https://example.invalid/fork.git@main"]\n',
                encoding="utf-8",
            )
            document = tm.ok(u.Cli.toml_read_document(pyproject))

            names = tm.ok(u.Infra.direct_source_names(document))

            tm.that(names, eq=("example-fork", "example-local"))

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_renovate_cooldown_skips_forks_and_local_projects() -> None:
            """Git-referenced requirements opt out of the Renovate cooldown only.

            Forks and local projects never enter the supply-chain cooldown; one
            packageRule exempts exactly them, while the config keeps the one
            configured minimumReleaseAge.
            """
            excluded = ("example-fork", "example-local")
            spec = u.CodegenTestSupport.Ci.workflow_spec(
                dist="example-dist",
                make_profile=c.Infra.MakeProfile.STANDALONE,
                repository_branch="develop",
                ci_trigger_branches=u.CodegenTestSupport.Ci.ci_trigger_branches(
                    "develop",
                ),
                overrides=u.CodegenTestSupport.Ci.WorkflowRenderOverrides(
                    has_devcontainer=True,
                    cooldown_excluded_dependencies=excluded,
                ),
            )
            days = config.Infra.codegen.toolchain.dependency_cooldown_days
            template = (
                Path(__file__).resolve().parents[3]
                / "src/flext_infra/templates/project/base/.github/renovate.json.j2"
            )
            rendered = u.Cli.template_render(template, spec)
            tm.ok(rendered)
            rendered_text: str = rendered.value
            document = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
                tm.ok(u.Cli.json_loads(rendered_text)),
            )
            tm.that(document["minimumReleaseAge"], eq=f"{days} days")
            rules = [
                u.Cli.JSON_MAPPING_ADAPTER.validate_python(item)
                for item in u.Cli.JSON_LIST_ADAPTER.validate_python(
                    document["packageRules"],
                )
            ]
            exempt = [rule for rule in rules if "minimumReleaseAge" in rule]
            tm.that(len(exempt), eq=1)
            tm.that(exempt[0]["matchPackageNames"], eq=list(excluded))
            tm.that(exempt[0]["minimumReleaseAge"], eq=None)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_distro_dockerfiles_emitted(rendered_project: Path) -> None:
        """Generated project carries one Dockerfile per supported distro."""
        root = rendered_project
        for distro in ("ubuntu", "debian", "fedora", "alpine", "arch"):
            tm.that(
                (
                    root
                    / "tests"
                    / "fixtures"
                    / "ci"
                    / "docker"
                    / f"{distro}.Dockerfile"
                ).is_file(),
                eq=True,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_distro_bootstrap_is_fail_closed_and_self_contained(
        rendered_project: Path,
    ) -> None:
        """Every distro runs the canonical self-bootstrap fail-closed."""
        root = rendered_project
        # The matrix build declares the checkout's Git metadata as a named
        # build context; the Dockerfiles consume only that context by COPY.
        matrix = (root / ".github" / "workflows" / "ci-matrix.yml").read_text(
            encoding="utf-8",
        )
        tm.that(matrix, has="--build-context git=.git")
        for distro in ("ubuntu", "debian", "fedora", "alpine", "arch"):
            content = (
                root / "tests" / "fixtures" / "ci" / "docker" / f"{distro}.Dockerfile"
            ).read_text(encoding="utf-8")
            tm.that(content, has="make setup")
            tm.that(content, has="ARG GITHUB_ACTIONS")
            tm.that(content, lacks="UV_UNMANAGED_INSTALL")
            tm.that(content, lacks="uv python install")
            if distro == "alpine":
                tm.that(content, has="bash")
                tm.that(content, has="build-base")
            tm.that(content, has="USER ${RUNNER_USER}")
            tm.that(content, lacks="./bin/mise install --locked --yes")
            tm.that(content, has="RUN --mount=type=bind,source=.,target=/source,ro")
            tm.that(content, has="cp -R /source/. /workspace/")
            # The source tree arrives only through the read-only bind mount;
            # the one COPY brings .git from the named build context.
            copies = [line for line in content.splitlines() if line.startswith("COPY")]
            tm.that(len(copies), eq=1)
            tm.that(copies[0], has="--from=git")
            tm.that(copies[0], has="/workspace/.git/")
            tm.that(content, lacks="chmod -R a+rwX")
            # BuildKit exposes the credential only for the setup instruction.
            tm.that(content, lacks="ARG GITHUB_TOKEN")
            tm.that(content, lacks="ENV MISE_GITHUB_TOKEN=")
            tm.that(
                content,
                has="--mount=type=secret,id=github_token,env=GITHUB_TOKEN,required=true",
            )
            tm.that(content, lacks='GITHUB_TOKEN="')

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dockerfiles_install_the_node_atomic_library_on_seed_bases(
        rendered_project: Path,
    ) -> None:
        """The apt and dnf seeds carry the atomic library the Node runtime needs."""
        root = rendered_project
        docker_dir = root / "tests" / "fixtures" / "ci" / "docker"
        for distro in ("ubuntu", "debian", "fedora"):
            content = (docker_dir / f"{distro}.Dockerfile").read_text(encoding="utf-8")
            tm.that(content, has="libatomic", msg=distro)
        for distro in ("alpine", "arch"):
            content = (docker_dir / f"{distro}.Dockerfile").read_text(encoding="utf-8")
            tm.that("libatomic" not in content, eq=True, msg=distro)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dockerfiles_render_byte_idempotently(rendered_project: Path) -> None:
        """Repeated project generation preserves the generated Dockerfiles."""
        root = rendered_project
        before = {
            distro: (
                root / "tests" / "fixtures" / "ci" / "docker" / f"{distro}.Dockerfile"
            ).read_bytes()
            for distro in ("ubuntu", "debian", "fedora", "alpine", "arch")
        }
        TestsFlextInfraCodegenCiMatrixSupport.render_project(root)
        after = {
            distro: (
                root / "tests" / "fixtures" / "ci" / "docker" / f"{distro}.Dockerfile"
            ).read_bytes()
            for distro in before
        }
        tm.that(after, eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_matrix_has_only_supported_generic_legs(
        rendered_project: Path,
    ) -> None:
        """Generic Python CI emits only its complete cross-platform legs."""
        root = rendered_project
        workflow = root / ".github" / "workflows" / "ci-matrix.yml"
        tm.ok(workflow.is_file())
        content = u.Cli.yaml_load_mapping(workflow)
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(content["jobs"])
        for leg in ("distro-matrix", "macos", "windows"):
            tm.that(jobs, has=leg)
        tm.that(jobs, lacks="wsl")
        tm.that(jobs, lacks="kind")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_host_legs_bootstrap_only_through_make_setup(
        rendered_project: Path,
    ) -> None:
        """MacOS and Windows bootstrap and run one lifecycle through Make."""
        root = rendered_project
        content = (root / ".github" / "workflows" / "ci-matrix.yml").read_text(
            encoding="utf-8",
        )
        macos = content.split("\n  macos:", maxsplit=1)[1].split(
            "\n  windows:",
            maxsplit=1,
        )[0]
        windows = content.split("\n  windows:", maxsplit=1)[1]
        make = config.Infra.codegen.make
        prefix = "make "
        expected = tuple(
            step.make_command for step in make.lifecycle_steps if "ci" in step.contexts
        )
        for host in (macos, windows):
            commands = tuple(
                command
                for line in host.splitlines()
                if (command := line.strip()).startswith(prefix)
            )
            tm.that(commands, eq=expected)
        tm.that(windows.count("shell: bash"), eq=windows.count("run:"))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_jobs_supply_the_native_github_credential(
        rendered_project: Path,
    ) -> None:
        """Each Make job inherits a token; pure Git jobs require no extra input."""
        root = rendered_project
        for filename in ("ci.yml", "ci-matrix.yml"):
            workflow = u.Cli.yaml_load_mapping(
                root / ".github" / "workflows" / filename,
            )
            jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(workflow["jobs"])
            for value in jobs.values():
                job = u.Cli.JSON_MAPPING_ADAPTER.validate_python(value)
                steps = u.Cli.JSON_LIST_ADAPTER.validate_python(job["steps"])
                commands = tuple(
                    step["run"]
                    for raw in steps
                    if (step := u.Cli.JSON_MAPPING_ADAPTER.validate_python(raw)).get(
                        "run",
                    )
                )
                invokes_make = any(
                    isinstance(command, str) and re.search(r"\bmake\s", command)
                    for command in commands
                )
                if invokes_make:
                    environment = u.Cli.JSON_MAPPING_ADAPTER.validate_python(job["env"])
                    tm.that(environment["GITHUB_TOKEN"], eq="${{ github.token }}")
                elif "env" in job:
                    environment = u.Cli.JSON_MAPPING_ADAPTER.validate_python(job["env"])
                    tm.that(environment, lacks="GITHUB_TOKEN")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workflow_ci_policy_matrix_default_dispatch_only(
        rendered_project: Path,
    ) -> None:
        """Blocking CI runs only on pull_request; matrix defaults to dispatch-only."""
        workflows = rendered_project / ".github" / "workflows"
        blocking = u.Cli.yaml_load_mapping(workflows / "ci.yml")
        triggers = u.Cli.JSON_MAPPING_ADAPTER.validate_python(blocking["on"])
        expected = tuple(
            dict.fromkeys((
                *config.Infra.codegen.branch_policy.ci_trigger_branches,
                u.Tests.provider_branch(),
            ))
        )
        tm.that(triggers, lacks="push")
        trigger = u.Cli.JSON_MAPPING_ADAPTER.validate_python(triggers["pull_request"])
        branches = u.Cli.JSON_LIST_ADAPTER.validate_python(trigger["branches"])
        tm.that(tuple(branches), eq=expected)
        pull_request = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            triggers["pull_request"]
        )
        types = u.Cli.JSON_LIST_ADAPTER.validate_python(pull_request["types"])
        tm.that(types, has="ready_for_review")
        matrix = u.Cli.yaml_load_mapping(workflows / "ci-matrix.yml")
        tm.that(matrix["on"], eq={"workflow_dispatch": {}})

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_draft_selection_preserves_gate_jobs_without_subject_merge_lock(
        rendered_project: Path,
    ) -> None:
        """Workflow gates retain native results without a separate WIP veto."""
        workflow = tm.ok(
            u.Cli.yaml_safe_load(rendered_project / ".github/workflows/ci.yml"),
        )
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(workflow["jobs"])
        ci = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["ci"])
        tm.that(ci["if"], has="github.event.pull_request.draft == false")
        tm.fail("merge-guard" in jobs)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_docs_workflow_covers_every_blocking_ci_branch(
        rendered_project: Path,
    ) -> None:
        """Docs renders the primary check once; no complete phase runs in CI."""
        workflow = u.Cli.yaml_load_mapping(
            rendered_project / ".github" / "workflows" / "docs.yml",
        )
        triggers = u.Cli.JSON_MAPPING_ADAPTER.validate_python(workflow["on"])
        tm.that(set(triggers), eq={"push", "workflow_dispatch"})
        for branch in config.Infra.codegen.branch_policy.ci_trigger_branches:
            tm.that(
                branch
                in u.Cli.JSON_LIST_ADAPTER.validate_python(
                    u.Cli.JSON_MAPPING_ADAPTER.validate_python(triggers["push"])[
                        "branches"
                    ]
                ),
                eq=True,
            )
        dispatch = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            triggers["workflow_dispatch"]
        )
        tm.that(dispatch, eq={})
        docs_job = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(workflow["jobs"])["docs-quality"]
        )
        inputs = tm.ok(u.Infra.load_codegen_inputs(rendered_project))
        tm.that(
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(docs_job["env"])[
                inputs.spec.make.ci.variable
            ],
            eq=inputs.spec.make.ci.value,
        )
        steps = [
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(step)
            for step in u.Cli.JSON_LIST_ADAPTER.validate_python(docs_job["steps"])
        ]
        check_steps = [
            step
            for step in steps
            if str(step.get("run", "")).split()[:2]
            in (["make", c.Infra.VERB_CHECK], ["make", c.Infra.VERB_CHECK_FULL])
        ]
        tm.that(len(check_steps), eq=1)
        build = next(step for step in steps if step.get("run") == "make build")
        tm.that(
            steps.index(
                next(step for step in steps if step.get("run") == "make setup")
            ),
            lt=steps.index(build),
        )
        declared = next(
            step
            for step in inputs.spec.make.workflow
            if step.verb == c.Infra.VERB_CHECK
            and step.phase == c.Infra.CheckPhase.PRIMARY
        )
        tm.that(check_steps[0]["run"], eq=declared.make_command)
        tm.that(check_steps[0].get("if"), eq=None)
        tm.that(steps.index(build), lt=steps.index(check_steps[0]))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_failure_upload_includes_its_hidden_report_paths(
        tmp_path: Path,
    ) -> None:
        """Both native CI uploads retain receipts and exclude raw artifacts."""
        branch = config.Infra.codegen.branch_policy.integration_branch
        spec = u.Tests.Ci.workflow_spec(
            dist="flext-demo",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch=branch,
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches(branch),
        )
        workflow = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            tm.ok(u.Cli.yaml_parse(u.Tests.render_ci_workflow(spec))),
        )
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(workflow["jobs"])
        action = config.Infra.codegen.github_actions["upload-artifact"]
        uploads = [
            step
            for payload in jobs.values()
            for step in (
                u.Cli.JSON_MAPPING_ADAPTER.validate_python(value)
                for value in u.Cli.JSON_LIST_ADAPTER.validate_python(
                    u.Cli.JSON_MAPPING_ADAPTER.validate_python(payload)["steps"],
                )
            )
            if step.get("uses") == f"{action.repository}@{action.version}"
        ]
        tm.that(uploads, empty=False)
        for upload in uploads:
            inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(upload["with"])
            paths = str(inputs["path"]).splitlines()
            tm.that(paths, empty=False)
            tm.that(
                any(
                    part.startswith(".") and part != "."
                    for path in paths
                    for part in Path(path).parts
                ),
                eq=True,
            )
            tm.that(inputs["include-hidden-files"], eq=True)
            tm.that(inputs["if-no-files-found"], eq="error")
        reports = tmp_path / spec.make.testmon_cache.reports_directory / "captured-run"
        reports.mkdir(parents=True)
        expected = {
            reports / name
            for name in (
                "junit.xml",
                "run-context.json",
                "run-accounting.json",
                "selection-plan.json",
                "testmon-selection.json",
                "testmon-inventory.json",
                "selection-outcome.json",
                "suite-outcome.json",
                "cache-before.json",
                "cache-after.json",
            )
        }
        for report in expected | {
            reports / name
            for name in ("pytest.log", "suite.pstats", ".coverage", "private.json")
        }:
            report.touch()
        by_name = {str(upload["name"]): upload for upload in uploads}
        for name, condition in (
            ("Upload execution reports", "!cancelled()"),
            ("Upload gate receipts on failure", "failure()"),
        ):
            upload = by_name[name]
            tm.that(upload["if"], has=condition)
            paths = str(
                u.Cli.JSON_MAPPING_ADAPTER.validate_python(upload["with"])["path"]
            ).splitlines()
            tm.that(
                {
                    report
                    for pattern in paths
                    for report in tmp_path.glob(pattern)
                    if report.is_file()
                },
                eq=expected,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "with_docs_reports", [False, True]
    )
    def test_docs_failure_upload_keeps_check_failure_and_scopes_hidden_reports(
        rendered_project: Path,
        tmp_path: Path,
        *,
        with_docs_reports: bool,
    ) -> None:
        """A failed docs check retains its safe receipts without requiring an audit."""
        workflow = u.Cli.yaml_load_mapping(
            rendered_project / ".github" / "workflows" / "docs.yml",
        )
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(workflow["jobs"])
        docs_job = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["docs-quality"])
        steps = [
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(step)
            for step in u.Cli.JSON_LIST_ADAPTER.validate_python(docs_job["steps"])
        ]
        inputs = tm.ok(u.Infra.load_codegen_inputs(rendered_project))
        check_steps = [
            step
            for step in steps
            if str(step.get("run", "")).split()[:2]
            in (["make", c.Infra.VERB_CHECK], ["make", c.Infra.VERB_CHECK_FULL])
        ]
        tm.that(len(check_steps), eq=1)
        upload = next(
            step
            for step in steps
            if step.get("name") == "Upload docs reports on failure"
        )
        for check_step in check_steps:
            tm.that(check_step.get("continue-on-error"), eq=None)
            tm.that(steps.index(check_step), lt=steps.index(upload))
        tm.that(upload["if"], eq="failure()")
        upload_with = u.Cli.JSON_MAPPING_ADAPTER.validate_python(upload["with"])
        tm.that(upload_with["include-hidden-files"], eq=True)
        tm.that(upload_with["if-no-files-found"], eq="error")
        report_paths = str(upload_with["path"]).splitlines()
        tm.that(report_paths, empty=False)
        check_reports = (
            tmp_path
            / inputs.spec.make.gate_receipts_directory
            / "captured-run"
            / "check"
            / "captured-check"
        )
        expected_reports = {
            check_reports / c.Infra.CHECK_REPORT_MARKDOWN_FILENAME,
            check_reports / c.Infra.CHECK_REPORT_SARIF_FILENAME,
        }
        if with_docs_reports:
            expected_reports.update(
                tmp_path / inputs.spec.make.docs.reports_dir / name
                for name in c.Infra.DOCS_STRUCTURED_REPORT_FILENAMES
            )
        for report in expected_reports:
            report.parent.mkdir(parents=True, exist_ok=True)
            report.touch()
        (check_reports / "tool.raw.log").touch()
        tm.that(
            {
                report
                for path in report_paths
                for report in tmp_path.glob(path)
                if report.is_file()
            },
            eq=expected_reports,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_docs_workflow_jobs_authenticate_toolchain_resolution(
        rendered_project: Path,
    ) -> None:
        """Every Docs job running make setup resolves the toolchain authenticated.

        Shared-egress runners exhaust the anonymous REST budget before mise
        resolves the moving @latest backends, so each job that provisions the
        toolchain carries the job token exactly like blocking CI.
        """
        root = rendered_project
        content = (root / ".github" / "workflows" / "docs.yml").read_text(
            encoding="utf-8",
        )
        _, jobs = content.split("\njobs:\n", maxsplit=1)
        setup_jobs = [
            job for job in re.split(r"\n  (?=\S)", jobs) if "run: make setup" in job
        ]
        tm.that(setup_jobs, empty=False)
        for job in setup_jobs:
            tm.that(job, has="GITHUB_TOKEN: ${{ github.token }}")
            tm.that(job, lacks="MISE_GITHUB_TOKEN")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_matrix_runs_the_declared_lifecycle_on_every_distro(
        rendered_project: Path,
    ) -> None:
        """Every distro runs the ordered ci lifecycle steps, never a hand list."""
        root = rendered_project
        matrix = (root / ".github" / "workflows" / "ci-matrix.yml").read_text(
            encoding="utf-8",
        )
        make = config.Infra.codegen.make
        ci = make.ci
        smoke = matrix.split("Lifecycle acceptance (", maxsplit=1)[1].split(
            "# End SECTION: distro-matrix",
            maxsplit=1,
        )[0]
        tm.that(smoke, has="-e GITHUB_ACTIONS\n")
        tm.that(smoke, lacks=f"-e {ci.variable}=")
        tm.that(smoke, has="-e GITHUB_TOKEN")
        tm.that(smoke, lacks="-e GITHUB_TOKEN=")
        tm.that(
            smoke,
            has=" && ".join(
                step.make_command
                for step in make.lifecycle_steps
                if "ci" in step.contexts
            ),
        )
        tm.that(smoke, lacks="make upg")
        dockerfiles = list(
            (root / "tests" / "fixtures" / "ci" / "docker").glob("*.Dockerfile"),
        )
        tm.ok(len(dockerfiles) > 0)
        for dockerfile in dockerfiles:
            body = dockerfile.read_text(encoding="utf-8")
            tm.that(body, has="ARG GITHUB_ACTIONS")
            tm.that(body, has="make setup")
            tm.that(body, has="RUN --mount=type=secret")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_makefile_normalizes_windows_runtime_paths(
        rendered_project: Path,
    ) -> None:
        """Generated POSIX Make resolves Windows uv and virtualenv executables."""
        root = rendered_project
        content = (root / "Makefile").read_text(encoding="utf-8")
        tm.that(content, has="ifeq ($(OS),Windows_NT)")
        tm.that(content, has='cygpath --path "$(CALLER_PATH)"')
        tm.that(content, has="RUNTIME_BIN := $(RUNTIME_VENV)/Scripts")
        tm.that(content, has="RUNTIME_PYTHON := $(RUNTIME_BIN)/python.exe")
        tm.that(content, has="override MISE_BIN := $(MISE_DATA_ROOT)/installs/")
        tm.that(
            content,
            has="override PATH := $(RUNTIME_BIN):$(MISE_BIN):$(SANITIZED_CALLER_PATH)",
        )
        tm.that(
            content,
            has="_builtin-help:\n\t@printf '%s\\n' 'flext-demo [standalone]' ''",
        )


__all__: list[str] = ["TestsFlextInfraCodegenCiMatrixArtifacts"]
