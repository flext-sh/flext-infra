"""Public functional contract for new and existing project conformance.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import config
from flext_infra.codegen import FlextInfraCodegenConform
from tests import c, e, m, p, t, tm, u
from tests.unit.codegen.conform_support import TestsFlextInfraConformSupport

pytestmark = [c.Tests.MARK.slow]


def _apply_custom_make_and_assert_clean(
    root: Path,
    workspace: p.Infra.WorkspaceSpec,
    custom_content: str,
    captured: t.Tests.CaptureFixture[str],
) -> None:
    """Write custom.mk, apply the MAKEFILE surface, and assert a clean outcome."""
    custom = root / "custom.mk"
    tm.ok(u.Cli.atomic_write_text_file(custom, custom_content))
    result = TestsFlextInfraConformSupport.conform_in_workspace(
        u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.MAKEFILE,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        ),
        workspace,
    )
    tm.ok(result)
    tm.fail("WARN:" in captured.readouterr().out)
    tm.fail(Path(f"{custom}.rej").exists())


class TestsFlextInfraCodegenMakeContracts:
    """Generated Make behavior and custom dispatch contracts."""

    @staticmethod
    def test_invalid_public_custom_make_fails_without_side_effects(
        infra_git_repo: Path,
    ) -> None:
        """Test invalid public custom make fails without side effects."""
        root = infra_git_repo
        custom = root / "custom.mk"
        content = ".PHONY: public-handler\npublic-handler:\n\t@true\n"
        tm.ok(u.Cli.atomic_write_text_file(custom, content))
        policy: p.Infra.CustomHandlerPolicy = (
            config.Infra.codegen.make.custom_handler_policies[
                c.Infra.MakeProfile.STANDALONE
            ]
        )
        result = FlextInfraCodegenConform.Generate.validate_custom_make(
            tm.ok(u.Cli.files_read_text(custom)),
            policy,
        )
        tm.fail(result)
        rejection = Path(f"{custom}.rej")
        tm.that(
            result.error or "",
            has="custom.mk line 1 is not a private custom handler",
        )
        tm.fail(rejection.exists())
        tm.that(custom.read_text(encoding="utf-8"), eq=content)

    @staticmethod
    @c.Tests.MARK.slow
    def test_valid_private_custom_make_has_no_rejection(
        infra_git_repo: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Test valid private custom make has no rejection."""
        root = infra_git_repo
        workspace = TestsFlextInfraConformSupport.standalone_workspace(root)
        _apply_custom_make_and_assert_clean(
            root,
            workspace,
            (
                ".PHONY: \\\n"
                "\t_custom_check_demo \\\n"
                "\t_custom_run_demo\n"
                "_custom_check_demo:\n\t@true\n"
                "_custom_run_demo:\n\t@true\n"
            ),
            capsys,
        )

    @staticmethod
    def test_custom_make_rejects_unterminated_phony_continuation() -> None:
        """Fail closed when a multiline private-handler declaration is truncated."""
        policy: p.Infra.CustomHandlerPolicy = (
            config.Infra.codegen.make.custom_handler_policies[
                c.Infra.MakeProfile.STANDALONE
            ]
        )

        result = FlextInfraCodegenConform.Generate.validate_custom_make(
            ".PHONY: \\\n\t_custom_check_demo \\",
            policy,
        )

        tm.fail(result, has="unterminated .PHONY continuation")

    @staticmethod
    @c.Tests.MARK.slow
    def test_scaffold_make_help_lists_only_declared_public_verbs(
        infra_git_repo: Path,
    ) -> None:
        """Scaffold help lists the selector-free interface; hooks are lifecycle-only."""
        root = infra_git_repo
        workspace = TestsFlextInfraConformSupport.standalone_workspace(root)
        TestsFlextInfraConformSupport.apply_conform_surface(
            root,
            workspace,
            c.Infra.CodegenConformSurface.MAKEFILE,
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / "custom.mk",
                ".PHONY: pre-check post-test-all _custom-check-myscan\n"
                "pre-check:\n\t@true\n"
                "post-test-all:\n\t@true\n"
                "_custom-check-myscan:\n\t@true\n",
            ),
        )
        outcome = u.Cli.run_raw(
            ["make", "-C", str(root), "help"],
            options=m.Cli.ProcessOptions(remove_env_keys=("MAKEFLAGS",)),
        )
        output = tm.ok(outcome)
        tm.that(output.stderr, eq="")
        tm.ok(u.Cli.process_succeeded(output.outcome))
        advertised = tuple(
            line.split(maxsplit=1)[0]
            for line in output.stdout.splitlines()
            if line.startswith("  ") and not line.startswith("   ")
        )
        tm.that(
            advertised,
            eq=tuple(
                verb.name
                for verb in config.Infra.codegen.make.verbs
                if c.Infra.MakeProfile.STANDALONE in verb.profiles
            ),
        )
        tm.that(output.stdout, lacks="Custom hooks (custom.mk):")
        tm.that(output.stdout, lacks="WHAT")

    @staticmethod
    @c.Tests.MARK.slow
    @c.Tests.MARK.parametrize(
        ("goals", "exit_code"),
        [
            ((c.Infra.VERB_CHECK,), 0),
            ((c.Infra.VERB_CHECK_FULL,), 0),
            ((c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL), 0),
            ((c.Infra.VERB_CHECK_FULL, c.Infra.VERB_CHECK), 0),
            ((c.Infra.VERB_CHECK_FULL,), 17),
        ],
    )
    @c.Tests.MARK.parametrize("from_environment", [None, False, True])
    def test_scaffold_make_runs_pre_and_post_verb_hooks_in_order(
        tmp_path: Path,
        goals: tuple[str, ...],
        exit_code: int,
        *,
        from_environment: bool | None,
    ) -> None:
        """Public checks preserve their phase, hooks and first handler failure."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
        )
        tm.ok(u.Tests.create_python_environment(root))
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / "custom.mk",
                ".PHONY: pre-check post-check _custom-check\n"
                "pre-check:\n"
                '\t@printf "HOOK_PRE:%s\\n" "$$CHECK_PHASE"\n'
                "_custom-check:\n"
                '\t@printf "HANDLER_BODY:%s\\n" "$$CHECK_PHASE"\n'
                f"\t@exit {exit_code}\n"
                "post-check:\n"
                '\t@printf "HOOK_POST:%s\\n" "$$CHECK_PHASE"\n',
            ),
        )
        approval_context = (
            u.Infra.env_value(config.Infra.codegen.make.ci.variable).strip()
            == config.Infra.codegen.make.ci.value
            or u.Infra.env_value(config.Infra.codegen.make.ci.remote_variable)
            == config.Infra.codegen.make.ci.remote_value
        )
        selector = (
            [f"CHECK_PHASE={c.Infra.CheckPhase.PRIMARY.value}"]
            if from_environment is False
            else []
        )
        environment = (
            {"CHECK_PHASE": c.Infra.CheckPhase.PRIMARY.value}
            if from_environment
            else {}
        )
        with u.Tests.env_vars_context(vars_to_clear=("CHECK_PHASE",)):
            output = tm.ok(
                u.Tests.run_isolated_make(
                    ["--no-print-directory", *goals, *selector],
                    cwd=root,
                    env=environment,
                ),
            )
        if from_environment is not None:
            tm.that(output.stderr, has="Standard development verbs take no parameters")
            tm.fail(u.Cli.process_succeeded(output.outcome))
            return
        if approval_context and c.Infra.VERB_CHECK_FULL in goals:
            tm.that(output.stderr, has="Operator-only verbs cannot run in CI or Git "
                                       "hooks")
            tm.fail(u.Cli.process_succeeded(output.outcome))
            return
        if approval_context:
            tm.fail(u.Cli.process_succeeded(output.outcome))
            tm.that(output.stderr, has="_custom-check must chain _builtin-check")
            tm.that(output.stdout, lacks=["HOOK_PRE", "HANDLER_BODY", "HOOK_POST"])
            return
        tm.that(
            u.Cli.process_succeeded(output.outcome),
            eq=exit_code == 0,
            msg=output.stdout + output.stderr,
        )
        events = ("HOOK_PRE", "HANDLER_BODY", "HOOK_POST")
        observed = [
            line
            for line in output.stdout.splitlines()
            if line.partition(":")[0] in events
        ]
        expected: list[str] = []
        for goal in goals:
            phase = (
                c.Infra.CheckPhase.COMPLETE
                if goal == c.Infra.VERB_CHECK_FULL
                else c.Infra.CheckPhase.PRIMARY
            )
            expected.extend(
                f"{event}:{phase.value}"
                for event in (events if exit_code == 0 else events[:2])
            )
            if exit_code:
                break
        if exit_code:
            tm.that(output.stderr, has=f"Error {exit_code}")
            tm.that(output.stdout, lacks="HOOK_POST:")
        tm.that(observed, eq=expected)

    @staticmethod
    def test_custom_make_accepts_pre_post_verb_hooks(
        infra_git_repo: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """custom.mk may append pre/post verb hooks (verb-wide and WHAT-scoped)."""
        root = infra_git_repo
        workspace = TestsFlextInfraConformSupport.standalone_workspace(root)
        _apply_custom_make_and_assert_clean(
            root,
            workspace,
            ".PHONY: pre-check post-check pre-test-all post-test-all\n"
            "pre-check:\n\t@true\n"
            "post-check:\n\t@true\n"
            "pre-test-all:\n\t@true\n"
            "post-test-all:\n\t@true\n",
            capsys,
        )

    @staticmethod
    @c.Tests.MARK.slow
    def test_non_regular_custom_make_remains_fatal(infra_git_repo: Path) -> None:
        """Test non regular custom make remains fatal."""
        root = infra_git_repo
        workspace = TestsFlextInfraConformSupport.standalone_workspace(root)
        TestsFlextInfraConformSupport.apply_conform_surface(
            root,
            workspace,
            c.Infra.CodegenConformSurface.MAKEFILE,
        )
        tm.ok(u.Cli.files_delete(root / "custom.mk"))
        (root / "custom.mk").mkdir()
        with u.Tests.raises(e.OperationError, match="not a regular file") as raised:
            TestsFlextInfraConformSupport.conform_in_workspace(
                u.Tests.conform_request(
                    root,
                    scope=c.Infra.CodegenConformScope.SELF,
                    mode=c.Infra.CodegenConformMode.CHECK,
                ),
                workspace,
            )
        tm.that(str(raised.value), has=str(root / "custom.mk"))
