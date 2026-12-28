"""Behavioral contracts for generated Git-hook conformance.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path

from tests import (
    FlextInfraCodegenConform,
    FlextInfraTestRunner,
    c,
    config,
    infra,
    m,
    p,
    tm,
    u,
)
from tests.unit.codegen import TestsFlextInfraConformSupport

pytestmark = FlextInfraTestRunner.nodes.mark.slow


_HOOK_TEMPLATE = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "flext_infra"
    / "templates"
    / "project"
    / "base"
    / ".pre-commit-config.yaml.j2"
)


def _conform(
    root: Path,
    mode: c.Infra.CodegenConformMode,
) -> p.Result[p.Infra.CodegenResult]:
    """Run one conform operation through its public owner.

    Returns:
        The resulting ``p.Result[p.Infra.CodegenResult]``.

    """
    return infra.codegen_conform(
        u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.MAKEFILE,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=mode,
        ),
    )


class TestsFlextInfraCodegenHookConformance:
    """Prove generation owns hook artifacts and preserves runtime installation."""

    @staticmethod
    def _render_hooks(root: Path) -> str:
        """Render the manifest-owned hook artifact through the public owner.

        Returns:
            The resulting ``str``.

        """
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=config.Infra.codegen.make,
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        tm.ok(u.Cli.atomic_write_text_file(root / ".pre-commit-config.yaml", rendered))
        return rendered

    @staticmethod
    def _check(root: Path) -> p.Result[p.Infra.CodegenResult]:
        return _conform(root, c.Infra.CodegenConformMode.CHECK)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_check_never_requires_runtime_hook_installation(
        self,
        infra_git_repo: Path,
    ) -> None:
        """Conform owns generated files; the host owns hook installation."""
        root = infra_git_repo
        self._render_hooks(root)

        result = self._check(root)

        if result.failure:
            tm.that(result.error or "", lacks="git hook is not installed")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_apply_does_not_install_hook_shims(infra_git_repo: Path) -> None:
        """Apply materializes files only and never provisions hook shims."""
        root = infra_git_repo
        hooks_dir = root / c.GIT_DIR_NAME / "hooks"

        _conform(root, c.Infra.CodegenConformMode.APPLY)

        for stage in ("pre-commit", "pre-push"):
            hook = hooks_dir / stage
            if hook.is_file():
                tm.that(hook.read_text(encoding="utf-8"), lacks=f"--hook-type={stage}")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_generated_hooks_use_one_strict_shell_per_workflow_step(
        infra_git_repo: Path,
    ) -> None:
        """Each enabled stage runs every declared verb in its own strict shell.

        The template gives each Make verb its own hook so the pre-commit runner
        reports per-step status natively.
        """
        root = infra_git_repo
        make = config.Infra.codegen.make.model_copy(
            update={"pre_commit": True, "pre_push": True},
        )
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=make,
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        hook_config = root / c.Infra.PRE_COMMIT_CONFIG_FILENAME
        tm.ok(u.Cli.atomic_write_text_file(hook_config, rendered))
        tm.that(u.Cli.yaml_load_mapping(hook_config)["fail_fast"], eq=True)
        expected = sum(
            1
            for step in make.workflow
            for context in ("pre_commit", "pre_push")
            if context in step.contexts
        )
        tm.that(rendered.count("bash -eu -o pipefail -c"), eq=expected)
        tm.that(rendered, lacks=".local")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("inherited", ["ci", "local"])
    def test_pre_push_refuses_when_the_make_runtime_is_unprovisioned(
        plain_checkout: Path,
        inherited: str,
    ) -> None:
        """Inherited CI cannot turn the native check's failure into a pass."""
        root = plain_checkout
        policy = config.Infra.codegen.make
        make = m.Infra.MakeSpec.model_validate({
            **policy.model_dump(exclude_computed_fields=True),
            "pre_push": True,
        })
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="fixture-project",
                    make=make,
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        hook_config = root / c.Infra.PRE_COMMIT_CONFIG_FILENAME
        tm.ok(u.Cli.atomic_write_text_file(hook_config, rendered))
        document = u.Cli.yaml_load_mapping(hook_config)
        repositories = u.Cli.json_as_sequence(document["repos"])
        repository = u.Cli.json_as_mapping(repositories[0])
        hooks = u.Cli.json_as_sequence(repository["hooks"])
        check = next(step for step in make.workflow if "pre_push" in step.contexts)
        hook = next(
            mapping
            for row in hooks
            if (mapping := u.Cli.json_as_mapping(row))["id"]
            == f"flext-pre-push-{check.identity}"
        )
        entry = u.Cli.json_pick_str(hook, "entry")
        tm.that(entry, empty=False)
        process = tm.ok(
            u.Cli.run(
                shlex.split(entry),
                m.Cli.RunRequest(
                    check=False,
                    cwd=root,
                    env={
                        **TestsFlextInfraConformSupport.rejected_setup_environment(
                            root
                        ),
                        policy.ci.variable: (
                            policy.ci.value
                            if inherited == "ci"
                            else policy.ci.local_value
                        ),
                    },
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            ),
        )

        tm.that(process.outcome.raw_return_code, ne=0)
        TestsFlextInfraConformSupport.assert_unprovisioned_failure(
            root, process.stderr, in_ci=inherited == "ci"
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_check_and_apply_never_overwrite_foreign_hook_shims(
        self,
        infra_git_repo: Path,
    ) -> None:
        """Conform never overwrites a foreign executable hook."""
        root = infra_git_repo
        self._render_hooks(root)
        hooks_dir = root / c.GIT_DIR_NAME / "hooks"
        foreign = "#!/bin/sh\nexit 0\n"
        for stage in ("pre-commit", "pre-push"):
            (hooks_dir / stage).write_text(foreign, encoding="utf-8")

        self._check(root)
        _conform(root, c.Infra.CodegenConformMode.APPLY)

        for stage in ("pre-commit", "pre-push"):
            tm.that((hooks_dir / stage).read_text(encoding="utf-8"), eq=foreign)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_commit_context_selects_only_the_commit_stage_gates() -> None:
        """The declared commit token selects only commit-stage validators."""
        make = config.Infra.codegen.make
        with u.Tests.env_vars_context(
            env_vars={make.ci.variable: make.ci.pre_commit_value},
        ):
            selected = u.Infra.selected_check_gates(
                make,
                c.Infra.CheckGateSet.CHECK,
            )
        tm.that(selected, eq=make.pre_commit_check_gates)
        tm.ok(
            all(
                make.check_gate_stages[gate] is c.Infra.GateStage.COMMIT
                for gate in selected
            ),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_commit_hook_checks_through_the_make_runtime_route(
        tmp_path: Path,
    ) -> None:
        """The commit check runs the bare Make verb with no CI token.

        Make detects the commit stage from prek's PREK_HOOK_STAGE, forces the
        runtime environment and selects the commit-stage gates, so the hook
        never picks an interpreter or engine path by itself.
        """
        make = config.Infra.codegen.make.model_copy(update={"pre_commit": True})
        hook_config = tmp_path / c.Infra.PRE_COMMIT_CONFIG_FILENAME
        tm.ok(
            u.Cli.atomic_write_text_file(
                hook_config,
                tm.ok(
                    u.Cli.template_render(
                        _HOOK_TEMPLATE,
                        m.Infra.MakeWorkflowRenderSpec(
                            dist="flext-demo",
                            make=make,
                            docs_only_globs=config.Infra.codegen.docs_only_globs,
                        ),
                    ),
                ),
            ),
        )
        repositories = u.Cli.json_as_sequence(
            u.Cli.yaml_load_mapping(hook_config)["repos"],
        )
        hooks = u.Cli.json_as_sequence(
            u.Cli.json_as_mapping(repositories[0])["hooks"],
        )
        check = next(
            step
            for step in make.workflow
            if step.verb == c.Infra.VERB_CHECK and "pre_commit" in step.contexts
        )
        entry = u.Cli.json_pick_str(
            next(
                mapping
                for row in hooks
                if (mapping := u.Cli.json_as_mapping(row))["id"]
                == f"flext-pre-commit-{check.identity}"
            ),
            "entry",
        )
        u.Tests.assert_hook_reaches_make(tmp_path, entry, check.make_verb)
        # The verb reads prek's PREK_HOOK_STAGE; the hook passes no CI token.
        tm.that(entry, lacks=f"{make.ci.variable}=")
        tm.that(entry, lacks=['"$FLEXT"', ".venv/bin", "rumdl"])

    @staticmethod
    def test_no_enabled_hook_stage_renders_a_valid_empty_hook_list(
        tmp_path: Path,
    ) -> None:
        """A contract without hook rows renders ``hooks: []``, never a null list.

        pre-commit rejects a null ``hooks`` value, which blocked every consumer
        commit when no workflow step targeted an enabled stage. The Make contract
        rejects an empty workflow, so both hook stages off is its empty case.
        """
        make = config.Infra.codegen.make.model_copy(
            update={"pre_commit": False, "pre_push": False},
        )
        hook_config = tmp_path / c.Infra.PRE_COMMIT_CONFIG_FILENAME
        tm.ok(
            u.Cli.atomic_write_text_file(
                hook_config,
                tm.ok(
                    u.Cli.template_render(
                        _HOOK_TEMPLATE,
                        m.Infra.MakeWorkflowRenderSpec(
                            dist="flext-demo",
                            make=make,
                            docs_only_globs=config.Infra.codegen.docs_only_globs,
                        ),
                    ),
                ),
            ),
        )
        repositories = u.Cli.json_as_sequence(
            u.Cli.yaml_load_mapping(hook_config)["repos"],
        )
        # json_as_sequence turns null into an empty sequence; read the raw value.
        tm.that(u.Cli.json_as_mapping(repositories[0])["hooks"], eq=[])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_commit_hook_runs_setup_only_for_dependency_inputs(
        tmp_path: Path,
    ) -> None:
        """Only rows declaring ``pre_commit_files`` carry the native file filter.

        ADR-038 decision 7 (amended 2026-12-05): setup runs in the commit hook
        only when a lock or dependency input changes; check and tests always run.
        """
        make = config.Infra.codegen.make.model_copy(update={"pre_commit": True})
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=make,
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        hook_config = tmp_path / c.Infra.PRE_COMMIT_CONFIG_FILENAME
        tm.ok(u.Cli.atomic_write_text_file(hook_config, rendered))
        repositories = u.Cli.json_as_sequence(
            u.Cli.yaml_load_mapping(hook_config)["repos"],
        )
        hooks = {
            u.Cli.json_pick_str(mapping, "id"): mapping
            for row in u.Cli.json_as_sequence(
                u.Cli.json_as_mapping(repositories[0])["hooks"],
            )
            if (mapping := u.Cli.json_as_mapping(row))
        }
        steps = [step for step in make.workflow if "pre_commit" in step.contexts]
        filtered = [step for step in steps if step.pre_commit_files]
        tm.that(
            [step.verb for step in filtered],
            eq=[c.Infra.VERB_SETUP],
        )
        for step in steps:
            hook = hooks[f"flext-pre-commit-{step.identity}"]
            # prek hides a removed path from a filtered row unless it opts in.
            selective = bool(step.pre_commit_files) or step.skip_docs_only
            tm.that("include_deleted" in hook, eq=selective)
            tm.that(hook.get("include_deleted", False), eq=selective)
            if step.pre_commit_files:
                tm.that(hook["files"], eq="|".join(step.pre_commit_files))
                tm.that("always_run" in hook, eq=False)
            else:
                tm.that("files" in hook, eq=False)
                tm.that("always_run" in hook, eq=not step.skip_docs_only)
                tm.that("exclude" in hook, eq=step.skip_docs_only)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("path", "expected"),
        [
            ("uv.lock", True),
            ("a/b/uv.lock", True),
            ("pyproject.toml", True),
            ("x/pyproject.toml", True),
            (".mise.toml", True),
            ("mise.lock", True),
            (".gitmodules", True),
            ("Makefile", True),
            ("custom.mk", True),
            ("flext-core/custom.mk", True),
            ("flext-x/Makefile", True),
            ("src/flext_infra/config/codegen.yaml", True),
            ("flext-infra/src/flext_infra/config/codegen.yaml", True),
            ("src/flext_infra/templates/project/base/Makefile.j2", True),
            ("src/flext_infra/templates/project/base/tool_bootstrap_recipe.j2", True),
            ("src/flext_infra/templates/project/base/submodule_setup_recipe.j2", True),
            ("src/flext_infra/config/tooling.yaml", False),
            ("src/flext_infra/templates/project/base/LICENSE.j2", False),
            ("src/a.py", False),
            ("flext-core", False),
            ("README.md", False),
        ],
    )
    def test_setup_hook_files_pattern_selects_dependency_inputs(
        tmp_path: Path, path: str, *, expected: bool
    ) -> None:
        """The rendered ``files`` regex matches dependency inputs only."""
        make = config.Infra.codegen.make.model_copy(update={"pre_commit": True})
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=make,
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        hook_config = tmp_path / c.Infra.PRE_COMMIT_CONFIG_FILENAME
        tm.ok(u.Cli.atomic_write_text_file(hook_config, rendered))
        repositories = u.Cli.json_as_sequence(
            u.Cli.yaml_load_mapping(hook_config)["repos"],
        )
        filtered = next(step for step in make.workflow if step.pre_commit_files)
        hook = next(
            mapping
            for row in u.Cli.json_as_sequence(
                u.Cli.json_as_mapping(repositories[0])["hooks"],
            )
            if (mapping := u.Cli.json_as_mapping(row))
            and u.Cli.json_pick_str(mapping, "id")
            == f"flext-pre-commit-{filtered.identity}"
        )
        tm.that(
            re.search(u.Cli.json_pick_str(hook, "files"), path) is not None,
            eq=expected,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_hook_stages_follow_configuration() -> None:
        """The projection follows the current typed configuration."""
        make = config.Infra.codegen.make
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=make,
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        tm.that("flext-pre-commit-" in rendered, eq=make.pre_commit)
        tm.that("flext-pre-push-" in rendered, eq=make.pre_push)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_disabled_gates_render_no_hook_stages() -> None:
        """With both gates off the generated config carries zero hook steps."""
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=config.Infra.codegen.make.model_copy(
                        update={"pre_commit": False, "pre_push": False},
                    ),
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )

        tm.that(rendered, lacks="stages:")
        tm.that(rendered, lacks="flext-pre-commit-")
        tm.that(rendered, lacks="flext-pre-push-")
        # The header describes only the stages that render rows.
        tm.that(rendered, lacks="commit rows")
        tm.that(rendered, lacks="Pre-push rows")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_pre_push_runs_the_incremental_tests_after_the_primary_check() -> None:
        """Pre-push runs the primary check, then the incremental tests.

        Operator decision 2026-11-19: a project that opts into pre-push gets
        its primary check followed by its incremental tests in that hook; CI
        runs the same fast tests since the 2026-11-22 decision.
        """
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=config.Infra.codegen.make.model_copy(
                        update={"pre_push": True},
                    ),
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        check = rendered.find("id: flext-pre-push-check-primary")
        tests = rendered.find("id: flext-pre-push-tests-primary")
        tm.that(check, ne=-1)
        tm.that(tests > check, truth=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_pre_commit_runs_the_incremental_tests_after_the_primary_check() -> None:
        """The commit hook proves the index tree with check, then tests.

        ADR-038 decision 7 (attestation amendment 2026-12-04): the hook records
        one receipt per gate for the tree it is about to commit.
        """
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=config.Infra.codegen.make.model_copy(
                        update={"pre_commit": True},
                    ),
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        check = rendered.find("id: flext-pre-commit-check-primary")
        tests = rendered.find("id: flext-pre-commit-tests-primary")
        tm.that(check, ne=-1)
        tm.that(tests > check, truth=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_enabled_gates_render_exactly_the_declared_stages() -> None:
        """Each gate renders exactly its configured workflow rows, no more."""
        make = config.Infra.codegen.make

        both = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=make.model_copy(update={"pre_commit": True, "pre_push": True}),
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        expected = sum(
            1
            for step in make.workflow
            for context in ("pre_commit", "pre_push")
            if context in step.contexts
        )
        tm.that(both.count("bash -eu -o pipefail -c"), eq=expected)

        commit_only = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=make.model_copy(
                        update={"pre_commit": True, "pre_push": False},
                    ),
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        tm.that(commit_only, has="stages: [ pre-commit ]")
        tm.that(commit_only, lacks="stages: [ pre-push ]")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("enabled", [True, False])
    def test_hook_config_layout_is_stable_under_the_editor_formatter(
        *, enabled: bool
    ) -> None:
        """The projection already has the layout the editor's YAML formatter writes.

        A different layout makes every editor format rewrite a generated file.
        """
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo",
                    make=config.Infra.codegen.make.model_copy(
                        update={"pre_commit": enabled, "pre_push": enabled},
                    ),
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        tm.that(rendered, has="\nrepos:\n- repo: local\n  hooks:")
        tm.that(rendered.endswith("\n"), eq=True)
        lines = rendered.splitlines()
        # The only blank lines are the leading one and one before each hook.
        blank = [number for number, line in enumerate(lines) if not line.strip()]
        hooks = [
            number for number, line in enumerate(lines) if line.startswith("  - id: ")
        ]
        tm.that(blank, eq=[0, *(number - 1 for number in hooks)])
        for glob in config.Infra.codegen.docs_only_globs:
            tm.that(f"\n      - '{glob}'\n" in rendered, eq=enabled)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_standalone_hook_config_is_not_retired(tmp_path: Path) -> None:
        """Keep a generated projection whose template declares standalone."""
        root = tmp_path / "flext-member"
        root.mkdir()
        u.Tests.initialize_git_repo(root)
        hook_config = root / ".pre-commit-config.yaml"
        hook_config.write_text(
            "# Generated by flext_infra codegen for flext-member — DO NOT EDIT\n"
            "repos: []\n",
            encoding="utf-8",
        )

        planned = FlextInfraCodegenConform.Generate.retired_projection_plans(
            root,
            c.Infra.MakeProfile.STANDALONE,
        )

        retired = {plan.path for plan in tm.ok(planned) if plan.desired_content is None}
        tm.fail(hook_config in retired)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_standalone_retires_workspace_only_generated_projection(
        tmp_path: Path,
    ) -> None:
        """Remove a generated projection excluded from the selected profile."""
        u.Tests.initialize_git_repo(tmp_path)
        target = tmp_path / ".github/ci-template/ci.yml"
        target.parent.mkdir(parents=True)
        target.write_text(
            f"# {c.Infra.TEMPLATE_GENERATED_MARKERS[0]}\n",
            encoding="utf-8",
        )

        planned = FlextInfraCodegenConform.Generate.retired_projection_plans(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
        )

        retired = {plan.path for plan in tm.ok(planned) if plan.desired_content is None}
        tm.ok(target in retired)
