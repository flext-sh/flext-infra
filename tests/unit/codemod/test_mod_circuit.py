"""Public CLI evidence contract for the batch ast-grep ``mod`` verb.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli
from tests import c, m, p, t, tm, u


@flext_infra.FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraModCliRoute:
    """Exercise reporter behavior only through exported CLI and utility facades.

    Every test drives the real ``refactor mod`` CLI over a workspace, so this
    integration harness shares the declared slow policy.
    """

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_jsonl_keeps_unicode_separators_inside_native_captures(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """JSONL separates records at LF, preserving Unicode inside JSON strings."""
        source = 'value = "\u2028🚦"\n'
        path = mod_workspace / "unicode_source.py"
        tm.ok(u.Cli.atomic_write_text_file(path, source))
        rule_id = "require-future-annotations"
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "ast",
            "--repository-root",
            str(mod_workspace),
        ])
        console = capsys.readouterr()
        evidence = m.Infra.ModScanEvidence.model_validate_json(
            (mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH).read_bytes(),
        )
        tm.that(exit_code, ne=0, msg=console.out + console.err)
        tm.that(evidence.totals_by_rule[rule_id], eq=1)
        entry = next(item for item in evidence.entries if item.rule_id == rule_id)
        tm.that(entry.text, eq=source)
        with u.Infra.mod_native_readers(evidence.native_artifacts) as readers:
            tm.that(
                u.Infra.mod_native_payload(entry, readers)["text"],
                eq=source,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_assert_rewrite_proves_matcher_binding_at_each_occurrence(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """A local shadow blocks emission while an unrelated scope stays eligible."""
        source = mod_workspace / "tests" / "assertions.py"
        tm.ok(u.Cli.ensure_dir(source.parent))
        tm.ok(
            u.Cli.atomic_write_text_file(
                source,
                "from __future__ import annotations\n"
                "from flext_tests import tm\n"
                "def ordinary(left: int, right: int) -> None:\n"
                "    assert left == right\n"
                "def shadowed(tm: int, left: int, right: int) -> None:\n"
                "    assert left == right\n",
            )
        )
        rule_id = "rewire-test-assert-equal"
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "ast",
            "--repository-root",
            str(mod_workspace),
        ])
        console = capsys.readouterr()
        state = tm.ok(
            u.Cli.atomic_read_binary_file_state(
                mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH,
                required=True,
            )
        )
        evidence = m.Infra.ModScanEvidence.model_validate_json(
            tm.not_none(state.content)
        )
        tm.that(exit_code, ne=0, msg=console.out + console.err)
        tm.that(evidence.totals_by_rule[rule_id], eq=1)
        tm.that(evidence.totals_by_rule["ban-test-assert"], eq=2)
        tm.that(evidence.actionable, eq=1)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_rule_ownership_matches_member_scan(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Shared scans exempt the declared library owner, never its consumers."""
        rule_id = "ban-direct-pydantic-import"
        with u.Infra.codemod_workspace_snapshot(mod_workspace) as snapshot:
            plan = tm.ok(u.Infra.codemod_rule_plan(snapshot, rule_ids=(rule_id,)))
        owner_name = tm.not_none(plan.rules[0].owner)
        owner = u.Tests.mk_project(
            mod_workspace,
            owner_name,
            pyproject=f'[project]\nname = "{owner_name}"\ndependencies = []\n',
            with_src=True,
        )
        consumer = u.Tests.mk_project(
            mod_workspace,
            "library-consumer",
            pyproject='[project]\nname = "library-consumer"\ndependencies = []\n',
            with_src=True,
        )
        for project in (owner, consumer):
            u.Tests.initialize_git_repo(project)
            tm.ok(
                u.Cli.atomic_write_text_file(
                    project / "library_use.py",
                    "from __future__ import annotations\nimport pydantic\n",
                )
            )
        u.Tests.declare_workspace_projects(
            mod_workspace,
            (owner.name, consumer.name),
        )
        with u.Infra.codemod_workspace_snapshot(mod_workspace) as snapshot:
            planned = tm.ok(u.Infra.codemod_rule_plan(snapshot, rule_ids=(rule_id,)))
        tm.fail(rule_id in planned.project_rule_ids[owner.resolve()])
        tm.ok(rule_id in planned.project_rule_ids[consumer.resolve()])
        for root in (mod_workspace, consumer):
            exit_code = FlextInfraCli.infra_main([
                "refactor",
                "ast",
                "--repository-root",
                str(root),
            ])
            console = capsys.readouterr()
            state = tm.ok(
                u.Cli.atomic_read_binary_file_state(
                    root / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH,
                    required=True,
                )
            )
            evidence = m.Infra.ModScanEvidence.model_validate_json(
                tm.not_none(state.content),
            )
            tm.that(exit_code, ne=0, msg=console.out + console.err)
            tm.that(evidence.totals_by_repository[consumer.name], eq=1)
            tm.that(evidence.totals_by_repository.get(owner.name, 0), eq=0)
            tm.that(
                any(
                    entry.file == (consumer / "library_use.py").relative_to(root)
                    for entry in evidence.entries
                ),
                eq=True,
            )

    @staticmethod
    def _run_mod_scan(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> tuple[int, p.Infra.ModScanEvidence, str, str]:
        """Run one ``refactor mod`` scan and capture its receipt artifacts.

        Returns:
            The exit code, the parsed evidence, the receipt digest, and the
            captured console text.

        """
        report_path = mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
            "--check",
        ])
        capture = capsys.readouterr()
        state = tm.ok(u.Cli.atomic_read_binary_file_state(report_path, required=True))
        evidence_bytes = tm.not_none(state.content)
        evidence = m.Infra.ModScanEvidence.model_validate_json(evidence_bytes)
        digest = u.Cli.sha256_bytes(evidence_bytes)
        console = capture.out + capture.err
        return exit_code, evidence, digest, console

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_receipt_is_complete_and_replaced_by_zero_scan(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Test receipt is complete and replaced by zero scan."""
        report_path = mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH
        sample_path = mod_workspace / "sample.py"
        generated_hook = mod_workspace / ".agents/hooks/session.py"
        tm.ok(u.Cli.ensure_dir(generated_hook.parent))
        tm.ok(u.Cli.atomic_write_text_file(generated_hook, "value = 1\n"))

        first_exit, first_evidence, first_digest, first_console = (
            TestsFlextInfraModCliRoute._run_mod_scan(mod_workspace, capsys)
        )

        tm.that(first_exit, ne=0)
        tm.that(
            first_evidence.schema_version,
            eq=c.Infra.MOD_SCAN_REPORT_SCHEMA_VERSION,
        )
        tm.that(first_evidence.command, eq=c.Infra.ModScanCommand.SCAN)
        tm.that(first_evidence.root, eq=mod_workspace.resolve())
        tm.that(first_evidence.findings, gte=1)
        tm.that(
            first_evidence.actionable
            + first_evidence.detection_only
            + first_evidence.non_actionable_with_fix,
            eq=first_evidence.findings,
        )
        tm.that(
            first_evidence.totals_by_class[c.Infra.ModScanFindingClass.DETECTION_ONLY],
            eq=first_evidence.detection_only,
        )
        tm.that(
            any(entry.file == Path("sample.py") for entry in first_evidence.entries),
            eq=True,
        )
        tm.that(
            any(
                entry.file == generated_hook.relative_to(mod_workspace)
                for entry in first_evidence.entries
            ),
            eq=False,
        )
        tm.that(first_console, has=str(report_path))
        tm.that(first_console, has=first_digest)
        tm.that(first_console, lacks='"ruleId"')

        # The repaired module obeys every catalog law: one class carrying the
        # project's class stem, derived from the fixture's declared name.
        stem = u.derive_class_stem(mod_workspace.name.replace("_", "-"))
        tm.ok(
            u.Cli.atomic_write_text_file(
                sample_path,
                '"""Public refactor-mod fixture module."""\n\n'
                "from __future__ import annotations\n\n\n"
                f"class {stem}Sample:\n"
                '    """Fixture namespace."""\n',
            ),
        )
        second_exit, second_evidence, second_digest, second_console = (
            TestsFlextInfraModCliRoute._run_mod_scan(mod_workspace, capsys)
        )

        tm.that(
            second_exit,
            eq=0,
            msg=second_console + second_evidence.model_dump_json(indent=2),
        )
        tm.that(second_evidence.findings, eq=0)
        tm.that(second_evidence.actionable, eq=0)
        tm.that(second_evidence.detection_only, eq=0)
        tm.that(second_evidence.non_actionable_with_fix, eq=0)
        tm.that(second_evidence.entries, empty=True)
        tm.that(
            second_evidence.totals_by_repository,
            eq={mod_workspace.name: 0},
        )
        with u.Infra.codemod_workspace_snapshot(mod_workspace) as snapshot:
            elected = tm.ok(u.Infra.codemod_rule_plan(snapshot))
        tm.that(
            second_evidence.totals_by_rule,
            eq={rule.id: 0 for rule in elected.rules},
        )
        tm.that(second_digest, ne=first_digest)
        tm.that(second_console, has=str(report_path))
        tm.that(second_console, has=second_digest)
        tm.that(second_console, lacks=first_digest)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_apply_preserves_generated_artifacts_and_rejects_missing_runtime(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """A real rewrite never turns an unprovisioned runtime into acceptance."""
        actionable_path = mod_workspace / "actionable.py"
        generated_path = mod_workspace / "generated.py"
        generated_source = (
            f"{c.Infra.AUTOGEN_HEADER}\n"
            "from __future__ import annotations\n\n"
            "from flext_core import r\npublication = r[int].ok(1)\n"
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                actionable_path,
                "from flext_core import r\npublication=p.Result[int].ok(1)\n",
            ),
        )
        tm.ok(u.Cli.atomic_write_text_file(generated_path, generated_source))

        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
        ])
        console_capture = capsys.readouterr()
        console = console_capture.out + console_capture.err
        tm.that(exit_code, ne=0)
        tm.that(console, has="quality checks failed")
        updated = tm.not_none(
            tm.ok(
                u.Cli.atomic_read_binary_file_state(actionable_path, required=True),
            ).content,
        ).decode(c.DEFAULT_ENCODING)

        tm.that(updated, has="r[int].ok(1)")
        tm.that(updated, lacks="p.Result[int].ok(1)")
        tm.that(generated_path.read_text(encoding="utf-8"), eq=generated_source)
        tm.that(console, has="fresh-import target interpreter is missing")
        tm.that(console, lacks="Could not find name `lock`")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_apply_repeats_new_actionable_rule_cascades_until_fixed_point(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Carry findings exposed by one rewrite into the next apply iteration."""
        tm.ok(u.Tests.create_python_environment(mod_workspace))
        u.Tests.declare_rules(
            mod_workspace,
            {
                "first": (
                    "id: first\n"
                    "language: Python\n"
                    "rule:\n"
                    "  pattern: value = dict()\n"
                    "fix: value = {}\n"
                    "severity: warning\n"
                ),
                "second": (
                    "id: second\n"
                    "language: Python\n"
                    "rule:\n"
                    "  pattern: value = {}\n"
                    "fix: value = dict[str, int]()\n"
                    "severity: warning\n"
                ),
            },
        )
        sample_path = mod_workspace / "sample.py"
        tm.ok(u.Cli.atomic_write_text_file(sample_path, "value = dict()\n"))

        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
        ])
        captured = capsys.readouterr()
        console = captured.out + captured.err
        updated = tm.not_none(
            tm.ok(
                u.Cli.atomic_read_binary_file_state(sample_path, required=True),
            ).content,
        ).decode(c.DEFAULT_ENCODING)

        report_path = mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH
        evidence = m.Infra.ModScanEvidence.model_validate_json(report_path.read_bytes())
        tm.that(evidence.actionable, eq=0)
        tm.that(evidence.findings, gt=0)
        tm.that(exit_code, ne=0)
        tm.that(console, has="detection-only")
        tm.that(console, has="owner repair")
        tm.that(console, lacks="with zero findings")
        # Publication runs the canonical formatter, so the cascade's result is
        # already normalized: the rewrite landed and the module is formatted,
        # rather than leaving whitespace for a human to repair afterwards.
        tm.that(updated, has="value = dict[str, int]()")
        tm.that(updated, lacks="value = dict()")
        tm.that(updated, lacks="value = {}")
        tm.ok(updated.startswith("from __future__ import annotations"))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_mod_rule_keeps_prefix_rule_ids_exact(mod_workspace: Path) -> None:
        """The public mod selector elects only its exact requested rule ID."""
        config_path = mod_workspace / c.Infra.CODEMOD_CONFIG_RELPATH
        rules_root = config_path.parent / c.Cli.RULES_DIR_NAME
        first_rule = rules_root / "rewire-first.yml"
        second_rule = rules_root / "rewire-first-message.yml"

        tm.ok(u.Cli.ensure_dir(rules_root))
        tm.ok(
            u.Cli.atomic_write_text_file(
                config_path,
                f"{c.Infra.CODEMOD_SCOPE_KEY}: {c.Infra.CODEMOD_SCOPE_UNIVERSAL}\n"
                f"ruleDirs:\n  - {c.Cli.RULES_DIR_NAME}\n"
                "testConfigs: []\n",
            ),
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                mod_workspace / "config" / "codegen.yaml",
                "Infra:\n  codegen:\n    repository: {}\n",
            ),
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                first_rule,
                (
                    "id: rewire-first\n"
                    "language: Python\n"
                    "rule:\n"
                    "  pattern: value = dict()\n"
                    "fix: value = {}\n"
                    "severity: warning\n"
                ),
            ),
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                second_rule,
                (
                    "id: rewire-first-message\n"
                    "language: Python\n"
                    "rule:\n"
                    "  pattern: value = dict()\n"
                    "severity: warning\n"
                ),
            ),
        )
        # The sample obeys every universal catalog law (one class carrying
        # the project's class stem), so only the two local rules match.
        stem = u.derive_class_stem(mod_workspace.name.replace("_", "-"))
        tm.ok(
            u.Cli.atomic_write_text_file(
                mod_workspace / "sample.py",
                '"""Public refactor-mod fixture module."""\n\n'
                "from __future__ import annotations\n\n\n"
                f"class {stem}Sample:\n"
                '    """Fixture namespace."""\n\n'
                "    value = dict()\n",
            ),
        )

        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
            "--check",
            "--rule",
            "rewire-first",
        ])
        report_state = tm.ok(
            u.Cli.atomic_read_binary_file_state(
                mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH,
                required=True,
            ),
        )
        report = m.Infra.ModScanEvidence.model_validate_json(
            tm.not_none(report_state.content),
        )

        tm.that(exit_code, ne=0)
        tm.that(report.findings, eq=1)
        tm.that(report.actionable, eq=1)
        tm.that(report.detection_only, eq=0)
        tm.that(
            {entry.rule_id: entry.rule_file for entry in report.entries},
            eq={
                "rewire-first": str(first_rule.resolve()),
            },
        )
        fixed = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
            "--rule",
            "rewire-first",
        ])
        tm.that(fixed, eq=0)
        tm.that(
            (mod_workspace / "sample.py").read_text(encoding="utf-8"),
            has="value = {",
        )
        verified = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
            "--check",
            "--rule",
            "rewire-first",
        ])
        tm.that(verified, eq=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_scan_aggregates_every_local_rule_and_accepts_hint(
        mod_workspace: Path,
    ) -> None:
        """Execute every rule of the local catalog and retain its exact rule file."""
        expected_rule_files: MutableMapping[str, str] = {}
        source_lines: list[str] = []
        config_path = mod_workspace / c.Infra.CODEMOD_CONFIG_RELPATH
        rules_root = config_path.parent / c.Cli.RULES_DIR_NAME
        tm.ok(u.Cli.ensure_dir(rules_root))
        tm.ok(
            u.Cli.atomic_write_text_file(
                config_path,
                f"{c.Infra.CODEMOD_RULE_DIRS_KEY}:\n  - {c.Cli.RULES_DIR_NAME}\n",
            ),
        )
        for package, rule_id, severity in (
            ("first_provider", "first-provider-finding", "warning"),
            ("second_provider", "second-provider-finding", "hint"),
        ):
            rule_path = rules_root / f"{rule_id}.yml"
            statement = f"{package}_value = 1"
            tm.ok(
                u.Cli.atomic_write_text_file(
                    rule_path,
                    (
                        f"id: {rule_id}\n"
                        "language: Python\n"
                        f"severity: {severity}\n"
                        "rule:\n"
                        f"  pattern: {statement}\n"
                    ),
                ),
            )
            expected_rule_files[rule_id] = str(rule_path.resolve())
            source_lines.append(statement)
        tm.ok(
            u.Cli.atomic_write_text_file(
                mod_workspace / "sample.py",
                "\n".join(source_lines) + "\n",
            ),
        )

        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
            "--check",
        ])
        report_state = tm.ok(
            u.Cli.atomic_read_binary_file_state(
                mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH,
                required=True,
            ),
        )
        report = m.Infra.ModScanEvidence.model_validate_json(
            tm.not_none(report_state.content),
        )
        provider_entries = {
            entry.rule_id: entry
            for entry in report.entries
            if entry.rule_id in expected_rule_files
        }

        tm.that(exit_code, ne=0)
        tm.that(
            {rule_id: entry.rule_file for rule_id, entry in provider_entries.items()},
            eq=expected_rule_files,
        )
        tm.that(
            {entry.severity for entry in provider_entries.values()},
            eq={"warning", "hint"},
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_scan_rejects_byte_identical_declared_fix(
        mod_workspace: Path,
    ) -> None:
        """Keep a declared fix that changes no bytes in the fixed-point residue."""
        config_path = mod_workspace / c.Infra.CODEMOD_CONFIG_RELPATH
        rules_root = config_path.parent / c.Cli.RULES_DIR_NAME
        rule_path = rules_root / "identity-fix.yml"
        statement = "identity_fix_value = 1"
        tm.ok(u.Cli.ensure_dir(rules_root))
        tm.ok(
            u.Cli.atomic_write_text_file(
                config_path,
                f"{c.Infra.CODEMOD_RULE_DIRS_KEY}:\n  - {c.Cli.RULES_DIR_NAME}\n",
            ),
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                rule_path,
                (
                    "id: identity-fix\n"
                    "language: Python\n"
                    "severity: hint\n"
                    "rule:\n"
                    f"  pattern: {statement}\n"
                    f"fix: {statement}\n"
                ),
            ),
        )
        tm.ok(
            u.Cli.atomic_write_text_file(mod_workspace / "sample.py", f"{statement}\n"),
        )

        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
            "--check",
        ])
        report_state = tm.ok(
            u.Cli.atomic_read_binary_file_state(
                mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH,
                required=True,
            ),
        )
        report = m.Infra.ModScanEvidence.model_validate_json(
            tm.not_none(report_state.content),
        )
        matches = [entry for entry in report.entries if entry.rule_id == "identity-fix"]
        tm.that(matches, len=1)
        identity_finding = matches[0]

        tm.that(exit_code, ne=0)
        tm.fail(identity_finding.actionable)
        tm.that(
            identity_finding.classification,
            eq=c.Infra.ModScanFindingClass.NON_ACTIONABLE_WITH_FIX,
        )
        tm.that(report.non_actionable_with_fix, gte=1)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_class_stem_admits_the_surface_prefix_nesting_derives(
        mod_workspace: Path,
    ) -> None:
        """The stem law accepts the owner name class nesting derives per surface."""
        stem = u.derive_class_stem(mod_workspace.name.replace("_", "-"))
        modules = {
            "sample.py": f"{stem}Sample",
            "examples/constants.py": f"Examples{stem}Constants",
            "examples/scenario.py": f"{stem}Scenario",
            "tests/bare.py": f"{stem}Bare",
            "examples/helper.py": "Helper",
        }
        for relative, name in modules.items():
            path = mod_workspace / relative
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(
                u.Cli.atomic_write_text_file(
                    path,
                    '"""Public refactor-mod fixture module."""\n\n'
                    "from __future__ import annotations\n\n\n"
                    f"class {name}:\n"
                    '    """Fixture namespace."""\n',
                ),
            )

        _ = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
            "--check",
        ])
        report_state = tm.ok(
            u.Cli.atomic_read_binary_file_state(
                mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH,
                required=True,
            ),
        )
        report = m.Infra.ModScanEvidence.model_validate_json(
            tm.not_none(report_state.content),
        )
        flagged = {
            entry.file.as_posix()
            for entry in report.entries
            if entry.rule_id == "require-project-class-stem"
        }

        tm.that(flagged, eq={"tests/bare.py", "examples/helper.py"})

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_member_class_stems_match_root_and_local_scans(
        mod_workspace: Path,
    ) -> None:
        """Nested test and source ownership keeps both positive and negative cases."""
        name = "sample-member"
        member = u.Tests.mk_project(
            mod_workspace,
            name,
            pyproject=(
                f'[project]\nname = "{name}"\nversion = "1.0.0"\ndependencies = []\n'
            ),
            with_src=True,
        )
        u.Tests.initialize_git_repo(member)
        u.Tests.write_workspace_manifest(
            mod_workspace,
            mod_workspace.name.replace("_", "-"),
            role=c.Infra.MakeProfile.WORKSPACE,
        )
        u.Tests.write_workspace_manifest(member, name)
        u.Tests.declare_workspace_projects(mod_workspace, (name,))
        stem = u.derive_class_stem(name)
        package = name.replace("-", "_")
        modules = {
            "tests/valid.py": f"Tests{stem}Valid",
            "tests/bare.py": f"{stem}Bare",
            f"src/{package}/valid.py": f"{stem}Valid",
            f"src/{package}/wrong.py": "Foreign",
        }
        for relative, class_name in modules.items():
            path = member / relative
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(
                u.Cli.atomic_write_text_file(
                    path,
                    '"""Public class-stem scan input."""\n\n'
                    f"class {class_name}:\n"
                    '    """Namespace analyzed by the real scanner."""\n',
                )
            )
        expected = {"tests/bare.py", f"src/{package}/wrong.py"}
        for root in (mod_workspace, member):
            _ = FlextInfraCli.infra_main([
                "refactor",
                "mod",
                "--repository-root",
                str(root),
                "--check",
            ])
            state = tm.ok(
                u.Cli.atomic_read_binary_file_state(
                    root / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH,
                    required=True,
                )
            )
            evidence = m.Infra.ModScanEvidence.model_validate_json(
                tm.not_none(state.content),
            )
            flagged = {
                (root / entry.file).relative_to(member).as_posix()
                for entry in evidence.entries
                if entry.rule_id == "require-project-class-stem"
                and (root / entry.file).is_relative_to(member)
            }
            tm.that(flagged, eq=expected)
