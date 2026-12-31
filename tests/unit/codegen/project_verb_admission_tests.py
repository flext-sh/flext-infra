"""A project admission override may name the project's own public verbs.

Every scenario writes a real ``config/codegen.yaml`` project layer, loads it
through the public codegen boundary and, when admitted, renders the generated
Makefile through the conform owner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, p, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenProjectVerbAdmission:
    """Admission overrides validate against canonical plus project verbs."""

    PROJECT = "fixture-project"

    @staticmethod
    def _declare(
        tmp_path: Path,
        extra_verbs: tuple[p.Infra.MakeVerbSpec, ...],
        overrides: t.JsonMapping,
    ) -> Path:
        """Write one project layer declaring verbs and admission overrides.

        Returns:
            The generated fixture repository root.

        """
        name = TestsFlextInfraCodegenProjectVerbAdmission.PROJECT
        root = tmp_path / name
        u.Tests.WorktreeFixture.write_python_project(root, name)
        u.Tests.initialize_git_repo(root, origin_url=u.Tests.repository_ref(name).url)
        declaration = m.Infra.RepositoryDeltaSpec.model_validate({
            "project": u.Tests.project_spec(name),
            "integration": u.Tests.integration(),
            "extra_verbs": extra_verbs,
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
                            "make": {"admission": {"overrides": dict(overrides)}},
                        },
                    },
                },
            )
        )
        return root

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_canonical_verb_override_merges_over_library_overrides(
        tmp_path: Path,
    ) -> None:
        """A project override of a canonical verb keeps the library overrides."""
        root = TestsFlextInfraCodegenProjectVerbAdmission._declare(
            tmp_path, (), {c.Infra.VERB_CHECK: {"max_processes": 3}}
        )
        limits = tm.ok(u.Infra.load_codegen_inputs(root)).spec.make.admission
        tm.that(limits.verb_limits[c.Infra.VERB_CHECK].max_processes, eq=3)
        library = config.Infra.codegen.make.admission
        tm.that(set(library.overrides) <= set(limits.overrides), eq=True)
        tm.that(limits.max_processes, eq=library.max_processes)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_project_verb_override_renders_its_admission_block(
        tmp_path: Path,
    ) -> None:
        """An override naming a project extra verb renders its admission limit."""
        root = TestsFlextInfraCodegenProjectVerbAdmission._declare(
            tmp_path,
            (m.Infra.MakeVerbSpec(name="deploy", description="Deploy the project."),),
            {"deploy": {"max_processes": 3}},
        )
        inputs = tm.ok(u.Infra.load_codegen_inputs(root))
        tm.that(inputs.spec.make.admission.verb_limits["deploy"].max_processes, eq=3)
        repository = u.Tests.repository_ref(
            TestsFlextInfraCodegenProjectVerbAdmission.PROJECT,
            role=c.Infra.MakeProfile.STANDALONE,
        ).model_copy(update={"extra_verbs": inputs.spec.repository.extra_verbs})
        rendered = u.Tests.conform_makefile_text(
            root, u.Tests.workspace_spec(repository)
        )
        tm.that(
            rendered,
            has=(
                "ifeq ($(ADMISSION_VERB),deploy)\n"
                "override ADMISSION_MAX_PROCESSES := 3\n"
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_library_suite_verbs_render_their_cpus(tmp_path: Path) -> None:
        """The library Makefile gives the tests verb the declared suite CPUs."""
        root = TestsFlextInfraCodegenProjectVerbAdmission._declare(tmp_path, (), {})
        repository = u.Tests.repository_ref(
            TestsFlextInfraCodegenProjectVerbAdmission.PROJECT,
            role=c.Infra.MakeProfile.STANDALONE,
        )
        rendered = u.Tests.conform_makefile_text(
            root, u.Tests.workspace_spec(repository)
        )
        limits = config.Infra.codegen.make.admission.verb_limits
        tm.that(limits["tests"].max_processes, eq=2)
        tm.that(
            rendered,
            has=(
                "ifeq ($(ADMISSION_VERB),tests)\n"
                "override ADMISSION_MAX_PROCESSES := 2\n"
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_unknown_verb_override_fails_loud(tmp_path: Path) -> None:
        """An override naming no canonical or project verb is refused."""
        root = TestsFlextInfraCodegenProjectVerbAdmission._declare(
            tmp_path, (), {"undeclared-verb": {"max_processes": 3}}
        )
        tm.fail(
            u.Infra.load_codegen_inputs(root),
            has="make.admission names undeclared verbs: ['undeclared-verb']",
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workers_beyond_the_law_fail_loud(tmp_path: Path) -> None:
        """No verb override may size more workers than the execution budget."""
        root = TestsFlextInfraCodegenProjectVerbAdmission._declare(
            tmp_path,
            (),
            {
                c.Infra.VERB_CHECK: {
                    "max_processes": config.Infra.execution_budget.max_parallel + 1
                }
            },
        )
        tm.fail(u.Infra.load_codegen_inputs(root), has="max_processes")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tracked_project_layer_cannot_declare_the_load_gate(
        tmp_path: Path,
    ) -> None:
        """Only the packaged SSOT or the untracked local layer owns the gate."""
        root = TestsFlextInfraCodegenProjectVerbAdmission._declare(tmp_path, (), {})
        layer = root / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        declared = u.Cli.yaml_load_mapping(layer)
        tm.ok(
            u.Cli.yaml_dump(
                layer,
                u.config_merge(
                    declared,
                    {
                        "Infra": {
                            "codegen": {
                                "make": {"admission": {"host_load_gate": False}},
                            },
                        },
                    },
                ),
            )
        )
        tm.fail(
            u.Infra.load_codegen_inputs(root),
            has="make.admission.host_load_gate is declared only by",
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("gate", "published", "exported"),
        [
            (True, True, True),
            (True, False, False),
            (False, True, False),
        ],
    )
    def test_verb_points_the_gate_queue_at_the_published_snapshot(
        tmp_path: Path,
        *,
        gate: bool,
        published: bool,
        exported: bool,
    ) -> None:
        """A verb exports the ADR-0044 snapshot to the ADR-032 queue, never refusing."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=u.Tests.MakeEnvironmentShape(
                local_admission={"host_load_gate": gate},
            ),
        )
        state = tmp_path / "state"
        snapshot = state / config.Infra.codegen.make.admission.pressure_file
        if published:
            snapshot.parent.mkdir(parents=True)
            snapshot.write_text('{"level": "critical"}', encoding="utf-8")
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "--print-data-base", "--dry-run", "help"],
                cwd=root,
                env={"XDG_STATE_HOME": str(state)},
            )
        )
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True)
        declared = f"{c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV} := {snapshot}"
        tm.that(declared in process.stdout, eq=exported)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "verb", [c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL]
    )
    def test_ci_check_custom_handler_requires_native_wrapper(
        tmp_path: Path,
        verb: str,
    ) -> None:
        """A full-check transport preserves CI's refusal of replacement handlers."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
        )
        make = config.Infra.codegen.make
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / make.custom_handler_policy.filename,
                f"_custom-{verb}:\n\t@echo CUSTOM_REPLACEMENT_RAN\n",
            ),
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", verb],
                cwd=root,
                env={make.ci.variable: make.ci.value},
            )
        )
        tm.that(u.Cli.process_succeeded(process.outcome), eq=False)
        tm.that(
            process.stderr,
            has=f"Approval stage _custom-{verb} must chain _builtin-{verb}",
        )
        tm.that(process.stdout, lacks="CUSTOM_REPLACEMENT_RAN")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_setup_custom_handler_is_refused_as_never_dispatched(
        tmp_path: Path,
    ) -> None:
        """Setup renders no builtin handler, so a custom one is refused in CI.

        Setup provisions through its own recipe and dispatches only its
        pre-/post- hooks: a ``_custom-setup`` can neither chain a builtin nor
        run, even when it names ``_builtin-setup``.
        """
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
        )
        make = config.Infra.codegen.make
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / make.custom_handler_policy.filename,
                "_custom-setup:\n\t@$(MAKE) _builtin-setup\n",
            ),
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "help"],
                cwd=root,
                env={make.ci.variable: make.ci.value},
            )
        )
        tm.that(u.Cli.process_succeeded(process.outcome), eq=False)
        tm.that(
            process.stderr,
            has="Approval stage _custom-setup is never dispatched",
        )
