"""Real make check activates before hooks, convergence and verification.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import config
from tests import c, tm, u

# Each scenario's candidate checkout is set up from its committed locks before
# any item starts. Make tests-harness owns the native installer and conform boundary.
pytestmark = [c.Tests.MARK.slow, c.Tests.MARK.remote]


class TestsFlextInfraCodegenCheckActivation:
    """Exercise the generated dispatcher with its real producer and activation."""

    @staticmethod
    def test_check_without_environment_fails_before_effects(tmp_path: Path) -> None:
        """A checkout that setup never provisioned stops before any hook."""
        root = u.Tests.infra_source_checkout(tmp_path)
        envrc = root / c.Infra.ENVRC_FILENAME
        broken_activation = envrc.read_text(encoding="utf-8") + "\nreturn 73\n"
        envrc.write_text(broken_activation, encoding="utf-8")

        process = tm.ok(
            u.Tests.run_isolated_make(["--no-print-directory", "check"], cwd=root),
        )

        tm.fail(u.Cli.process_succeeded(process.outcome))
        tm.that(process.stderr, has="missing environment interpreter")
        tm.fail((root / "check-lifecycle.log").exists())
        tm.fail((root / ".venv").exists())
        tm.that(envrc.read_text(encoding="utf-8"), eq=broken_activation)

    @staticmethod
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
    @c.Tests.MARK.parametrize(
        "verb",
        [
            c.Infra.VERB_CHECK_FULL,
            c.Infra.VERB_TEST_FULL,
            c.Infra.GATE_ADMISSION_MODIFICATION,
        ],
    )
    def test_ci_refuses_operator_commands_before_activation(
        tmp_path: Path, verb: str
    ) -> None:
        """A runner cannot admit operator-only work, even in a fresh checkout."""
        root, _ = u.Tests.render_make_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        ci = config.Infra.codegen.make.ci
        process = tm.ok(u.Tests.run_isolated_make(
            [verb], cwd=root, env={ci.remote_variable: ci.remote_value}
        ))
        tm.that(u.Cli.process_succeeded(process.outcome), eq=False)
        tm.that(process.stderr, has="Operator-only verbs cannot run in CI or Git hooks")
