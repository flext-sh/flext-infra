"""Native checker progress retains ordered physical project identities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from tests import (
    FlextInfraTestRunner,
    FlextInfraWorkspaceChecker,
    c,
    config,
    m,
    t,
    tm,
    u,
)

# Real check-pipeline work dominates this module; measured up to 7.54 s at
# load5 38 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path

    from tests import t


class TestsFlextInfraCheckReportProgress:
    """Observe real native receipts and interrupted aggregate reports."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("include_security", [False, True])
    def test_failed_prerequisite_keeps_only_applicable_gates_pending(
        tmp_path: Path,
        *,
        include_security: bool,
    ) -> None:
        """An unelected gate does not hide completed findings or pending execution."""
        project = u.Tests.mk_project(
            tmp_path,
            "accounting",
            pyproject='[project]\nname = "accounting"\nversion = "0.1.0"\n',
            with_src=True,
        )
        (project / c.Infra.DEFAULT_SRC_DIR / "consumer.py").write_text(
            "import os\n", encoding=c.DEFAULT_ENCODING
        )
        u.Tests.commit_git_changes(project, "fixture")
        reports = tmp_path / "reports"
        later = (c.Infra.SECURITY,) if include_security else ()
        requested = (c.Infra.LINT, c.Infra.CUBIC, *later)

        with u.Tests.env_vars_context({c.Infra.CUBIC_API_KEY_ENV: ""}):
            summary = tm.ok(
                FlextInfraWorkspaceChecker(
                    repository_root=project,
                ).run_projects_report(
                    projects=(
                        m.Infra.CheckProjectTarget(name=project.name, path=project),
                    ),
                    gates=requested,
                    ctx=u.Tests.gate_context(project, reports),
                ),
            )

        tm.that(tuple(summary.requested_gates), eq=requested)
        tm.that(tuple(summary.pending_gates), eq=later)
        tm.that(summary.complete, eq=not include_security)
        tm.that(summary.targets, length=1)
        tm.that(tuple(summary.targets[0].applicable_gates), eq=(c.Infra.LINT, *later))
        tm.that(summary.results, length=1)
        tm.that(tuple(summary.results[0].gates), eq=(c.Infra.LINT,))
        execution = summary.results[0].gates[c.Infra.LINT]
        tm.fail(execution.result.passed)
        tm.that(execution.outcome, eq=c.Infra.ToolOutcome.FINDINGS)
        tm.ok(any(issue.code == "unused-import" for issue in execution.issues))
        tm.ok(tm.not_none(execution.raw_receipt).is_file())
        (report_path,) = reports.glob(f"*/{c.Infra.CHECK_REPORT_SARIF_FILENAME}")
        persisted = m.Infra.SarifReport.model_validate_json(report_path.read_bytes())
        tm.that(
            tm.not_none(persisted.properties).model_dump(mode="json"),
            eq=summary.model_dump(mode="json"),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("apply", "check_only"), [(False, False), (True, True), (True, False)]
    )
    def test_only_a_repair_completes_without_an_applicable_gate(
        tmp_path: Path, capsys: t.Tests.CaptureFixture[str], *, apply: bool
    ) -> None:
        """A repository without a package has no dependency to repair or to prove."""
        project = u.Tests.mk_project(
            tmp_path,
            "umbrella",
            pyproject='[project]\nname = "umbrella"\nversion = "0.1.0"\n',
            with_src=False,
        )
        u.Tests.commit_git_changes(project, "fixture")
        command = m.Infra.RunCommand(
            repository_root=project,
            scope=c.Infra.CodegenConformScope.SELF,
            gates=c.Infra.UPG_REPAIR_GATE_IDS,
            apply=apply,
            check_only=check_only,
        )
        result = FlextInfraWorkspaceChecker(repository_root=project).execute_payload(
            command
        )
        if apply and not check_only:
            tm.ok(result)
            printed = capsys.readouterr()
            tm.that(printed.out + printed.err, has="Success: 1")
        else:
            tm.fail(result, has="accounting is incomplete")
        printed = "".join(capsys.readouterr())
        tm.that(printed, has=f"Total: 1  Success: {int(apply)}  Failed: 0")

    @staticmethod
    def test_a_repair_report_proves_no_gate(tmp_path: Path) -> None:
        """A complete repair cannot supply the receipt of a verification."""
        project = u.Tests.mk_project(
            tmp_path,
            "repaired",
            pyproject='[project]\nname = "repaired"\nversion = "0.1.0"\n',
            with_src=True,
        )
        (project / c.Infra.DEFAULT_SRC_DIR / "consumer.py").write_text(
            '"""Consumer."""\n', encoding=c.DEFAULT_ENCODING
        )
        u.Tests.commit_git_changes(project, "fixture")
        inputs = u.Infra.load_codegen_inputs(project)
        command = (sys.executable, "-c", "pass")
        started = tm.ok(
            u.Infra.git_begin_gate_capture(
                m.Infra.GateCaptureBeginRequest(
                    repository_root=project,
                    gate=c.Infra.VERB_CHECK,
                    command=command,
                    runtime_identity=sys.executable,
                    intent=m.Infra.GateExecutionIntent(requested_gates=(c.Infra.LINT,)),
                ),
                inputs=tm.ok(inputs),
            )
        )
        reports = project / c.Infra.REPORTS_DIR_NAME / "repair"
        summary = tm.ok(
            FlextInfraWorkspaceChecker(repository_root=project).run_projects_report(
                projects=(m.Infra.CheckProjectTarget(name=project.name, path=project),),
                gates=(c.Infra.LINT,),
                ctx=u.Tests.gate_context(project, reports).model_copy(
                    update={"apply_fixes": True}
                ),
            )
        )
        tm.ok(summary.complete)
        (report,) = reports.rglob(c.Infra.CHECK_REPORT_SARIF_FILENAME)

        captured = tm.ok(
            u.Infra.git_finish_gate_capture(
                m.Infra.GateCaptureFinishRequest.model_validate({
                    "started": started,
                    "process": tm.ok(
                        u.Cli.run(command, m.Cli.RunRequest(check=False, cwd=project))
                    ).outcome,
                    "reports": tm.ok(
                        u.Infra.git_capture_report_bindings(
                            project,
                            ((report, c.Infra.GateEvidenceReportKind.CHECK_SARIF),),
                        )
                    ),
                    "report_root": reports,
                    "runtime_identity": sys.executable,
                }),
                inputs=inputs,
            )
        )

        tm.that(captured.receipt, none=True)
        tm.that(
            tuple(issue.message for issue in captured.issues),
            eq=("check report records a repair, not a verification",),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("modified", [False, True])
    def test_report_records_the_tree_state_it_checked(
        tmp_path: Path,
        *,
        modified: bool,
    ) -> None:
        """A reader learns whether the gates judged the commit or pending work."""
        project = u.Tests.mk_project(
            tmp_path,
            "accounting",
            pyproject='[project]\nname = "accounting"\nversion = "0.1.0"\n',
            with_src=True,
        )
        source = project / c.Infra.DEFAULT_SRC_DIR / "consumer.py"
        source.write_text("VALUE = 1\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.commit_git_changes(project, "fixture")
        if modified:
            source.write_text("VALUE = 2\n", encoding=c.DEFAULT_ENCODING)

        summary = tm.ok(
            FlextInfraWorkspaceChecker(repository_root=project).run_projects_report(
                projects=(m.Infra.CheckProjectTarget(name=project.name, path=project),),
                gates=(c.Infra.LINT,),
                ctx=u.Tests.gate_context(project, tmp_path / "reports"),
            ),
        )

        identity = tm.not_none(summary.targets[0].source_identity)
        tm.that(identity.dirty, eq=modified)

    @staticmethod
    def _register_members(workspace: Path, *members: Path) -> None:
        """Commit each member and register it as a submodule of ``workspace``.

        A workspace checks its members as registered submodules.
        """
        for member in members:
            u.Tests.commit_git_changes(member, "fixture")
            relative = member.relative_to(workspace).as_posix()
            u.Tests.WorktreeFixture.attach_submodule(
                workspace,
                member,
                distribution=relative.replace("/", "-"),
                relative_path=relative,
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "first_has_python",
        [True, False],
        ids=["completed-first", "zero-applicable-first"],
    )
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "typed_targets",
        [False, True],
        ids=["string-projects", "typed-targets"],
    )
    def test_audit_refusal_preserves_ordered_project_progress(
        tmp_path: Path,
        *,
        first_has_python: bool,
        typed_targets: bool,
    ) -> None:
        """Equal basenames never transfer a reached result to an unreached root."""
        workspace = u.Tests.mk_project(tmp_path, "workspace")
        first = u.Tests.mk_project(
            workspace / "left",
            "shared-name",
            with_src=first_has_python,
        )
        second = u.Tests.mk_project(
            workspace / "right",
            first.name,
            with_src=True,
        )
        python_projects = (first, second) if first_has_python else (second,)
        for project in python_projects:
            (project / c.Infra.DEFAULT_SRC_DIR / "values.py").write_text(
                "def increment(value: int) -> int:\n    return value + 1\n",
                encoding=c.DEFAULT_ENCODING,
            )
        TestsFlextInfraCheckReportProgress._register_members(workspace, first, second)
        reports = workspace / "reports"
        refusal = "The consumer audit policy refuses the second Bandit launch"
        consumer = TestsFlextInfraCheckReportProgress._consumer_script(
            workspace, typed_targets=typed_targets
        )

        process = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    str(consumer),
                    str(workspace),
                    str(first),
                    str(second),
                    str(reports),
                    refusal,
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=workspace,
                    timeout=config.Infra.tooling.tools.pytest.run_timeout_seconds,
                ),
            ),
        )

        tm.that(process.outcome.raw_return_code, ne=0)
        tm.fail(process.outcome.timed_out)
        tm.that(process.outcome.forwarded_signal, none=True)
        tm.that(process.stderr, has="Traceback (most recent call last):")
        tm.ok(process.stderr.rstrip().endswith(f"CheckAuditRefusal: {refusal}"))
        (report_path,) = reports.glob(f"*/{c.Infra.CHECK_REPORT_SARIF_FILENAME}")
        sarif = m.Infra.SarifReport.model_validate_json(report_path.read_bytes())
        summary = tm.not_none(sarif.properties)
        tm.fail(summary.complete)
        tm.that(
            tuple(target.path for target in summary.targets),
            eq=(first.resolve(), second.resolve()),
        )
        tm.that(
            tuple(target.name for target in summary.targets),
            eq=(first.name, second.name),
        )
        tm.that(summary.results, length=1)
        attempted = summary.results[0]
        tm.that(attempted.project, eq=first.name)
        tm.that(tuple(summary.targets[1].applicable_gates), eq=(c.Infra.SECURITY,))
        if first_has_python:
            tm.that(tuple(summary.targets[0].applicable_gates), eq=(c.Infra.SECURITY,))
            tm.that(tuple(attempted.gates), eq=(c.Infra.SECURITY,))
            execution = attempted.gates[c.Infra.SECURITY]
            tm.ok(execution.result.passed)
            tm.that(execution.outcome, eq=c.Infra.ToolOutcome.CLEAN)
            native = tm.not_none(execution.raw_receipt)
            bandit = m.Infra.BanditReport.model_validate_json(native.read_bytes())
            tm.that(bandit.results, empty=True)
            tm.that(bandit.errors, empty=True)
            tm.that(native.parent.name, eq=first.name)
            tm.that(native.parent.parent.name, eq=first.parent.name)
        else:
            tm.that(summary.targets[0].applicable_gates, empty=True)
            tm.that(attempted.gates, empty=True)
            tm.fail(attempted.passed)
        TestsFlextInfraCheckReportProgress._assert_markdown(
            report_path, first, second, first_has_python=first_has_python
        )
        tm.that(
            tm.ok(
                u.Infra.check_report_findings(
                    workspace,
                    reports_dir=report_path.parent,
                ),
            ),
            empty=True,
        )

    @staticmethod
    def _consumer_script(workspace: Path, *, typed_targets: bool) -> Path:
        """Write the real consumer that denies the second native Bandit launch.

        Returns:
            The path of the executable consumer script.

        """
        consumer = workspace / "check_report_consumer.py"
        consumer.write_text(
            "import sys\n"
            "from pathlib import Path\n\n"
            "from flext_infra import c, check, infra, m\n\n"
            "class CheckAuditRefusal(RuntimeError):\n"
            '    """The real consumer denies one native child launch."""\n\n'
            "root = Path(sys.argv[1])\n"
            "first = Path(sys.argv[2])\n"
            "second = Path(sys.argv[3])\n"
            "reports = Path(sys.argv[4])\n"
            "refusal = sys.argv[5]\n"
            f"typed_targets = {typed_targets!r}\n\n"
            "def enforce_audit_policy(event, arguments):\n"
            "    if event != 'subprocess.Popen':\n"
            "        return\n"
            "    _executable, command, cwd, _environment = arguments\n"
            "    if (cwd is not None and Path(cwd).resolve() == second.resolve()\n"
            "            and tuple(command[:3]) == "
            "(sys.executable, '-m', c.Infra.BANDIT)):\n"
            "        raise CheckAuditRefusal(refusal)\n\n"
            "sys.addaudithook(enforce_audit_policy)\n"
            "if typed_targets:\n"
            "    check.FlextInfraWorkspaceChecker(repository_root=root)"
            ".run_projects_report(\n"
            "        projects=tuple(m.Infra.CheckProjectTarget("
            "name=path.name, path=path) for path in (first, second)),\n"
            "        gates=(c.Infra.SECURITY,),\n"
            "        ctx=m.Infra.GateContext(\n"
            "            repository_root=root, reports_dir=reports\n"
            "        ),\n"
            "    ).unwrap()\n"
            "else:\n"
            "    infra.check_report(m.Infra.RunCommand(\n"
            "        repository_root=root,\n"
            "        projects=(first.relative_to(root).as_posix(),\n"
            "                  second.relative_to(root).as_posix()),\n"
            "        gates=(c.Infra.SECURITY,),\n"
            "        reports_dir=str(reports),\n"
            "    )).unwrap()\n",
            encoding=c.DEFAULT_ENCODING,
        )
        return consumer

    @staticmethod
    def _assert_markdown(
        report_path: Path,
        first: Path,
        second: Path,
        *,
        first_has_python: bool,
    ) -> None:
        """Require each root and its completion state in the Markdown report."""
        markdown = (
            report_path.parent / c.Infra.CHECK_REPORT_MARKDOWN_FILENAME
        ).read_text(encoding=c.DEFAULT_ENCODING)
        for target in (first, second):
            tm.that(markdown, has=f"Root: `{target.resolve()}`")
        _, _, second_details = markdown.partition(f"Root: `{second.resolve()}`")
        second_details = second_details.partition("\n### ")[0]
        tm.that(second_details, has="NOT COMPLETED", lacks="PASS")
        _, _, first_details = markdown.partition(f"Root: `{first.resolve()}`")
        first_details = first_details.partition("\n### ")[0]
        tm.that(
            first_details,
            has=f"{c.Infra.SECURITY}: PASS" if first_has_python else "INCOMPLETE",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_root_and_same_named_member_keep_distinct_native_receipts(
        tmp_path: Path,
    ) -> None:
        """A completed root and its same-named member retain separate Bandit facts."""
        root = u.Tests.mk_project(tmp_path, "shared-name", with_src=True)
        member = u.Tests.mk_project(root, root.name, with_src=True)
        projects = (root, member)
        for project in projects:
            (project / c.Infra.DEFAULT_SRC_DIR / "values.py").write_text(
                "def increment(value: int) -> int:\n    return value + 1\n",
                encoding=c.DEFAULT_ENCODING,
            )
        TestsFlextInfraCheckReportProgress._register_members(root, member)
        reports = root / "reports"

        summary = tm.ok(
            FlextInfraWorkspaceChecker(
                repository_root=root,
            ).run_projects_report(
                projects=tuple(
                    m.Infra.CheckProjectTarget(name=project.name, path=project)
                    for project in projects
                ),
                gates=(c.Infra.SECURITY,),
                ctx=u.Tests.gate_context(root, reports),
            ),
        )

        tm.ok(summary.complete)
        tm.that(summary.results, length=len(projects))
        tm.that(
            tuple(target.path for target in summary.targets),
            eq=tuple(project.resolve() for project in projects),
        )
        receipts = tuple(
            tm.not_none(result.gates[c.Infra.SECURITY].raw_receipt)
            for result in summary.results
        )
        tm.that(set(receipts), length=len(projects))
        root_receipt, member_receipt = receipts
        tm.that(root_receipt.parent.name, eq=root.name)
        tm.that(member_receipt.parent.name, eq=member.name)
        tm.that(member_receipt.parent.parent, eq=root_receipt.parent)
        for result, receipt in zip(summary.results, receipts, strict=True):
            execution = result.gates[c.Infra.SECURITY]
            tm.ok(execution.result.passed)
            tm.that(execution.outcome, eq=c.Infra.ToolOutcome.CLEAN)
            bandit = m.Infra.BanditReport.model_validate_json(receipt.read_bytes())
            tm.that(bandit.results, empty=True)
            tm.that(bandit.errors, empty=True)
        (report_path,) = reports.glob(f"*/{c.Infra.CHECK_REPORT_SARIF_FILENAME}")
        persisted = m.Infra.SarifReport.model_validate_json(report_path.read_bytes())
        # The persisted report is JSON: compare the JSON-native facts.
        tm.that(
            tm.not_none(persisted.properties).model_dump(mode="json"),
            eq=summary.model_dump(mode="json"),
        )
