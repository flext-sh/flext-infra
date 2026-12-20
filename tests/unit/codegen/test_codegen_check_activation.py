"""Real make check activates before hooks, convergence and verification.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, tm, u

# Each scenario's candidate checkout is set up from its committed locks before
# any item starts. Make tests-harness owns the native installer and conform boundary.
pytestmark = [
    flext_infra.FlextInfraTestRunner.nodes.mark.slow,
    flext_infra.FlextInfraTestRunner.nodes.mark.remote,
    flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures(
        "isolated_gate_admission"
    ),
]


class TestsFlextInfraCodegenCheckActivation:
    """Exercise the generated dispatcher with its real producer and activation."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_check_without_environment_fails_before_effects(tmp_path: Path) -> None:
        """A checkout that setup never provisioned stops before any hook."""
        root = u.Tests.infra_source_checkout(tmp_path)
        envrc = root / c.Infra.ENVRC_FILENAME
        broken_activation = envrc.read_text(encoding="utf-8") + "\nreturn 73\n"
        envrc.write_text(broken_activation, encoding="utf-8")

        make = tm.ok(u.Infra.load_codegen_policy(root)).make
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "check"],
                cwd=root,
                env={make.ci.variable: make.ci.value},
            ),
        )

        tm.fail(u.Cli.process_succeeded(process.outcome))
        tm.that(process.stderr, has="missing environment interpreter")
        tm.fail((root / "check-lifecycle.log").exists())
        tm.fail((root / ".venv").exists())
        tm.that(envrc.read_text(encoding="utf-8"), eq=broken_activation)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_check_activates_once_and_orders_hooks(
        provisioned_infra_checkout: tuple[str, Path],
    ) -> None:
        """Native failures stop post hooks; a valid producer activates only once."""
        scenario, root = provisioned_infra_checkout
        receipt = root / "check-lifecycle.log"
        envrc = root / c.Infra.ENVRC_FILENAME
        activation_before = envrc.read_text(encoding="utf-8")
        (root / c.Infra.ENVRC_LOCAL_RELPATH).write_text(
            "printf 'activated\\n' >> check-lifecycle.log\n"
            'export MAKE_GEN_ACTIVATION_PROOF="$PROJECT_ROOT"\n'
            + ("return 43\n" if scenario == "activation-failure" else ""),
            encoding="utf-8",
        )
        (root / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            ".PHONY: pre-check post-check\n"
            "pre-check:\n"
            '\t@test -x "$(RUNTIME_PYTHON)"\n'
            '\t@test "$$MAKE_GEN_ACTIVATION_PROOF" = "$(PROJECT_ROOT)"\n'
            "\t@printf 'pre\\n' >> check-lifecycle.log\n"
            "post-check:\n"
            '\t@test "$$MAKE_GEN_ACTIVATION_PROOF" = "$(PROJECT_ROOT)"\n'
            "\t@printf 'post\\n' >> check-lifecycle.log\n"
            + (
                ".PHONY: _custom-check\n"
                "_custom-check:\n"
                "\t@printf 'custom\\n' >> check-lifecycle.log\n"
                "\t+@$(SELF_MAKE) _builtin-check\n"
                if scenario == "custom"
                else ""
            ),
            encoding="utf-8",
        )
        if scenario == "producer-failure":
            # Corrupt the real producer's package input. Python must preserve
            # its native SyntaxError before convergence or post hooks complete.
            initializer = (
                root
                / c.Infra.DEFAULT_SRC_DIR
                / config.Infra.name.replace("-", "_")
                / "__init__.py"
            )
            with initializer.open("a", encoding="utf-8") as stream:
                _ = stream.write("\ndef (\n")

        locks = (
            root / c.Infra.UV_LOCK_FILENAME,
            root / c.Infra.MISE_LOCK_FILENAME,
        )
        before = {path: path.read_bytes() for path in locks}
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "check"],
                cwd=root,
                env={"MAKE_GEN_ACTIVATION_PROOF": ""},
            ),
        )

        tm.that({path: path.read_bytes() for path in locks}, eq=before)
        succeeded = scenario in {"builtin", "custom"}
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=succeeded,
            msg=process.stdout + process.stderr,
        )
        if scenario == "activation-failure":
            tm.that(receipt.read_text().splitlines(), eq=["activated"])
            tm.that(process.stderr, has="exit status 43")
            tm.that(envrc.read_text(encoding="utf-8"), eq=activation_before)
            return
        if scenario == "producer-failure":
            tm.that(receipt.read_text().splitlines(), eq=["activated", "pre"])
            tm.that(process.stderr, has="SyntaxError")
            tm.that(envrc.read_text(encoding="utf-8"), eq=activation_before)
            return
        expected = ["activated", "pre"]
        if scenario == "custom":
            expected.append("custom")
        expected.append("post")
        tm.that(process.stderr, lacks="mise WARN")
        tm.that(receipt.read_text().splitlines(), eq=expected)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "provisioned_infra_checkout", ["check-full-native"], indirect=True
    )
    def test_full_check_keeps_complete_phase_and_native_failure(
        provisioned_infra_checkout: tuple[str, Path],
    ) -> None:
        """A CI wrapper retains complete phase, native findings and causal failure."""
        _, root = provisioned_infra_checkout
        make = tm.ok(u.Infra.load_codegen_policy(root)).make
        invalid = (
            root
            / c.Infra.DEFAULT_SRC_DIR
            / config.Infra.name.replace("-", "_")
            / "_check_full_contract.py"
        )
        invalid.write_text("import os\n", encoding=c.DEFAULT_ENCODING)
        (root / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            (root / c.Infra.CUSTOM_MAKE_FILENAME).read_text(encoding=c.DEFAULT_ENCODING)
            + "\n.PHONY: pre-check _custom-check post-check\n"
            "pre-check:\n"
            "\t@printf 'pre:%s\\n' \"$$CHECK_PHASE\" >> check-full.log\n"
            "_custom-check:\n"
            "\t@printf 'custom:%s\\n' \"$$CHECK_PHASE\" >> check-full.log\n"
            "\t+@$(SELF_MAKE) _builtin-check\n"
            "post-check:\n"
            "\t@printf 'post:%s\\n' \"$$CHECK_PHASE\" >> check-full.log\n",
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.commit_git_changes(root, "fixture: native full-check lint finding")
        before = {
            path: path.read_bytes()
            for path in (
                invalid,
                root / c.Infra.CUSTOM_MAKE_FILENAME,
                root / c.Infra.UV_LOCK_FILENAME,
                root / c.Infra.MISE_LOCK_FILENAME,
            )
        }
        reports = root / make.gate_receipts_directory
        report_pattern = (
            f"*/{c.Infra.VERB_CHECK}/*/{c.Infra.CHECK_REPORT_SARIF_FILENAME}"
        )
        previous_reports = set(reports.glob(report_pattern))

        process = tm.ok(
            u.Tests.run_isolated_make(
                [
                    "--no-print-directory",
                    c.Infra.VERB_CHECK_FULL,
                    f"CHECK_PHASE={c.Infra.CheckPhase.PRIMARY}",
                ],
                cwd=root,
                env={make.ci.variable: make.ci.value},
            )
        )

        tm.that(process.outcome.timed_out, eq=False)
        tm.that(process.outcome.forwarded_signal, eq=None)
        tm.that({path: path.read_bytes() for path in before}, eq=before)
        fresh_reports = set(reports.glob(report_pattern)) - previous_reports
        tm.fail(u.Cli.process_succeeded(process.outcome))
        tm.that(process.outcome.raw_return_code, eq=2)
        tm.that(
            (root / "check-full.log").read_text().splitlines(),
            eq=["pre:complete", "custom:complete"],
        )
        tm.that(fresh_reports, length=1, msg=process.stdout + process.stderr)
        (report_path,) = fresh_reports
        summary = tm.not_none(
            m.Infra.SarifReport.model_validate_json(report_path.read_bytes()).properties
        )
        tm.that(summary.phase, eq=c.Infra.CheckPhase.COMPLETE)
        tm.that(tuple(summary.requested_gates), eq=make.check_gates_ci)
        executions = [
            result.gates[c.Infra.LINT]
            for result in summary.results
            if c.Infra.LINT in result.gates
        ]
        tm.that(executions, length=1)
        tm.fail(executions[0].result.passed)
        tm.that(executions[0].outcome, eq=c.Infra.ToolOutcome.FINDINGS)
        tm.ok(
            any(
                issue.code == "unused-import" and Path(issue.file).name == invalid.name
                for issue in executions[0].issues
            )
        )
        tm.ok(tm.not_none(executions[0].raw_receipt).is_file())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "provisioned_infra_checkout", ["ci-stale-projection"], indirect=True
    )
    def test_ci_check_fails_on_stale_projection_without_writing(
        provisioned_infra_checkout: tuple[str, Path],
    ) -> None:
        """CI converges nothing, so its primary check fails on a stale projection."""
        _, root = provisioned_infra_checkout
        make = tm.ok(u.Infra.load_codegen_policy(root)).make
        projection = root / c.Infra.MARKDOWN_CONFIG_FILENAME
        stale = projection.read_bytes() + b"\n# stale projection probe\n"
        projection.write_bytes(stale)
        u.Tests.commit_git_changes(root, "fixture: stale generated projection")

        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", c.Infra.VERB_CHECK],
                cwd=root,
                env={make.ci.variable: make.ci.value},
            )
        )

        tm.that(process.outcome.timed_out, eq=False)
        tm.fail(
            u.Cli.process_succeeded(process.outcome),
            msg=process.stdout + process.stderr,
        )
        output = process.stdout + process.stderr
        tm.that(output, has="generated projections are stale")
        tm.that(output, has=c.Infra.MARKDOWN_CONFIG_FILENAME)
        tm.that(projection.read_bytes(), eq=stale)
