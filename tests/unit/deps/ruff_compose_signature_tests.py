"""Canonical Ruff modernization retires suppression tables without narrowing rules.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from typing_extensions import TypeForm

from tests import (
    FlextInfraEnsureRuffConfigPhase,
    FlextInfraGateRegistry,
    FlextInfraGatesRuffFormat,
    FlextInfraGatesRuffLint,
    FlextInfraTestRunner,
    c,
    config,
    m,
    t,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraRuffProjectPolicy:
    """One native policy replaces both fresh and formerly suppressed inputs."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "missing_contract", ["check", "repair"]
    )
    def test_delegation_rejects_a_missing_owner_election(missing_contract: str) -> None:
        """A declared owner cannot disappear from either canonical contract."""
        make = config.Infra.codegen.make
        owners = config.Infra.tooling.tools.ruff.lint.rule_owners
        for owner in set(owners.values()):
            checks = tuple(gate for gate in make.check_gates_default if gate != owner)
            repairs = tuple(
                gate
                for gate in (*make.check_gates_fixable, *make.fmt_gates)
                if gate != owner
            )
            with FlextInfraTestRunner.nodes.raises(
                ValueError, match="elected native check/repair owner"
            ):
                FlextInfraGateRegistry.default().delegated_lint_rules(
                    owners,
                    check_gates=(
                        checks
                        if missing_contract == "check"
                        else make.check_gates_default
                    ),
                    repair_gates=(
                        repairs
                        if missing_contract == "repair"
                        else (*make.check_gates_fixable, *make.fmt_gates)
                    ),
                )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_delegation_is_derived_from_arbitrary_declared_order() -> None:
        """Projection depends on the typed mapping, not an independent rule roster."""
        owners = config.Infra.tooling.tools.ruff.lint.rule_owners
        make = config.Infra.codegen.make
        reversed_owners = dict(reversed(tuple(owners.items())))
        tm.that(
            FlextInfraGateRegistry.default().delegated_lint_rules(
                reversed_owners,
                check_gates=make.check_gates_default,
                repair_gates=(*make.check_gates_fixable, *make.fmt_gates),
            ),
            eq=tuple(sorted(owners)),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_delegation_rejects_an_owner_without_native_file_repair() -> None:
        """Registration alone cannot turn a non-repairing checker into an owner."""
        registry = FlextInfraGateRegistry.default()
        for owner in c.Infra.ALLOWED_GATES:
            gate = registry.get(owner)
            if (
                owner == c.Infra.LINT
                or owner not in c.Infra.CANONICAL_FILE_GATE_IDS
                or gate is None
                or not gate.can_fix
            ):
                with FlextInfraTestRunner.nodes.raises(
                    ValueError, match="elected native check/repair owner"
                ):
                    registry.delegated_lint_rules(
                        {"unused-import": owner},
                        check_gates=c.Infra.CANONICAL_GATE_IDS,
                        repair_gates=c.Infra.CANONICAL_GATE_IDS,
                    )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("delegate", [False, True])
    def test_modernization_uses_the_supplied_validated_owner_policy(
        tmp_path: Path,
        *,
        delegate: bool,
    ) -> None:
        """Changing explicit policy changes only delegation, never rule selection."""
        u.Tests.initialize_git_repo(tmp_path)
        tooling = config.Infra.tooling
        declared = tooling.tools.ruff.lint
        lint_payload = declared.model_dump(
            mode="json",
            by_alias=True,
            exclude_computed_fields=True,
        )
        owners = dict(declared.rule_owners) if delegate else {}
        lint_payload["rule-owners"] = owners
        lint = m.Infra.RuffLintConfig.model_validate_json(
            tm.ok(u.Cli.json_dumps(lint_payload)),
        )
        policy = tooling.model_copy(
            update={
                "tools": tooling.tools.model_copy(
                    update={
                        "ruff": tooling.tools.ruff.model_copy(update={"lint": lint}),
                    }
                ),
            }
        )
        payload = t.Infra.MUTABLE_INFRA_MAPPING_ADAPTER.validate_python(
            u.Tests.toml_payload('[project]\nname = "changed-owner-policy"\n'),
        )
        phase = FlextInfraEnsureRuffConfigPhase(
            policy,
            codegen=config.Infra.codegen,
        )
        phase.apply_payload(
            payload,
            path=tmp_path / c.PYPROJECT_FILENAME,
            analysis_exclusions=(),
        )
        actual = tm.not_none(u.Cli.toml_mapping_path(payload, ("tool", "ruff", "lint")))
        tm.that(
            actual["ignore"],
            eq=sorted({
                *owners,
                *lint.ruling_disabled_rules,
                *u.Infra.native_tool_setting(
                    policy, "ruff.lint", "ignore", TypeForm(Sequence[str])
                ),
            }),
        )
        for key in ("select", "unfixable"):
            tm.that(
                actual[key],
                eq=u.Infra.native_tool_setting(
                    policy, "ruff.lint", key, TypeForm(Sequence[str])
                ),
            )
        tm.that(
            phase.apply_payload(
                payload,
                path=tmp_path / c.PYPROJECT_FILENAME,
                analysis_exclusions=(),
            ),
            empty=True,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_modernization_replaces_local_suppression_with_native_policy(
        tmp_path: Path,
    ) -> None:
        """Replace local masks with the complete declared native policy."""
        u.Tests.initialize_git_repo(tmp_path)
        payload = t.Infra.MUTABLE_INFRA_MAPPING_ADAPTER.validate_python(
            u.Tests.toml_payload(
                '[project]\nname = "retired-exemptions"\n'
                '[tool.ruff.lint]\nignore = ["F401"]\nextend-ignore = ["F821"]\n'
                '[tool.ruff.lint.per-file-ignores]\n"tests/**" = ["ALL"]\n'
                '[tool.ruff.lint.extend-per-file-ignores]\n"scripts/**" = ["ALL"]\n',
            ),
        )
        phase = FlextInfraEnsureRuffConfigPhase(
            config.Infra.tooling,
            codegen=config.Infra.codegen,
        )
        phase.apply_payload(
            payload,
            path=tmp_path / c.PYPROJECT_FILENAME,
            analysis_exclusions=(),
        )
        lint = tm.not_none(u.Cli.toml_mapping_path(payload, ("tool", "ruff", "lint")))
        for retired in (
            "extend-ignore",
            "extend-per-file-ignores",
        ):
            tm.that(lint, lacks=retired)
        authorized = tm.not_none(
            u.Cli.toml_mapping_child(
                u.Infra.native_tool_configuration(config.Infra.tooling, "ruff"),
                "lint",
            )
        )
        tm.that(lint.get("per-file-ignores"), eq=authorized.get("per-file-ignores"))
        tm.that(
            lint["ignore"],
            eq=sorted({
                *config.Infra.tooling.tools.ruff.lint.rule_owners,
                *config.Infra.tooling.tools.ruff.lint.ruling_disabled_rules,
                *u.Infra.native_tool_setting(
                    config.Infra.tooling,
                    "ruff.lint",
                    "ignore",
                    TypeForm(Sequence[str]),
                ),
            }),
        )
        tm.that(
            lint["select"],
            eq=u.Infra.native_tool_setting(
                config.Infra.tooling, "ruff.lint", "select", TypeForm(Sequence[str])
            ),
        )
        tm.that(
            phase.apply_payload(
                payload,
                path=tmp_path / c.PYPROJECT_FILENAME,
                analysis_exclusions=(),
            ),
            empty=True,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "surface",
        u.Infra.native_tool_setting(config.Infra.tooling, "ruff", "src", list[str]),
    )
    def test_native_selected_scope_has_no_hidden_findings(
        tmp_path: Path,
        surface: str,
    ) -> None:
        """The native owner sees formerly masked findings on every code root."""
        project = u.Tests.mk_project(
            tmp_path,
            "native-policy",
            pyproject='[project]\nname = "native-policy"\nversion = "0.0.0"\n',
        )
        selected = project / surface / "selected.py"
        selected.parent.mkdir(parents=True, exist_ok=True)
        selected.write_text("import os\n", encoding="utf-8")
        payload = t.Infra.MUTABLE_INFRA_MAPPING_ADAPTER.validate_python(
            u.Tests.toml_payload(
                (project / c.PYPROJECT_FILENAME).read_text(encoding="utf-8"),
            ),
        )
        FlextInfraEnsureRuffConfigPhase(
            config.Infra.tooling,
            codegen=tm.ok(u.Infra.load_codegen_inputs(project)).spec,
        ).apply_payload(
            payload,
            path=project / c.PYPROJECT_FILENAME,
            analysis_exclusions=(),
        )
        (project / c.PYPROJECT_FILENAME).write_text(
            u.Cli.toml_dumps(u.Cli.toml_document_from_mapping(payload)),
            encoding="utf-8",
        )
        tm.that(
            u.Tests.toml_table_at(
                (project / c.PYPROJECT_FILENAME).read_text(encoding="utf-8"), "project"
            )["name"],
            eq=project.name,
        )
        gate = FlextInfraGatesRuffLint(tmp_path)
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path / "reports",
        )
        execution = gate.check_files((selected,), project, context)
        tm.fail(execution.result.passed)
        tm.that(execution.outcome, eq=c.Infra.ToolOutcome.FINDINGS)
        tm.that([issue.code for issue in execution.issues], has="unused-import")
        tm.that(
            all(
                issue.severity == c.Infra.GateSeverity.ERROR.value
                for issue in execution.issues
            ),
            eq=True,
        )
        tm.that(selected.read_text(encoding="utf-8"), eq="import os\n")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_inline_import_is_lifted_only_in_the_exact_subfacade(
        tmp_path: Path,
    ) -> None:
        """Every other place, author or imported subfolder keeps the finding."""
        project = u.Tests.mk_project(
            tmp_path,
            "subfacade-policy",
            pyproject='[project]\nname = "subfacade-policy"\nversion = "0.0.0"\n',
        )
        family = project / c.Infra.DEFAULT_SRC_DIR / "demo_pkg" / "_utilities"
        subfacade, *refused = modules = (
            family / "xlsx.py",
            family / "_xlsx" / "render.py",
            family / "helper.py",
            family / "docx.py",
            family / "sibling.py",
        )
        nested = family / "_xlsx" / "_render"
        nested.mkdir(parents=True)
        (family / "_docx").mkdir()
        (family / "_sibling").mkdir()
        for package in (
            nested.parent,
            nested,
            family / "_docx",
            family / "_sibling",
        ):
            (package / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        for module in modules:
            header = "" if module.stem == "docx" else f"{c.Infra.AUTOGEN_HEADER}\n"
            module.write_text(
                f"{header}def render() -> object:\n"
                "    from demo_pkg._utilities._xlsx import DemoSheet\n\n"
                "    return DemoSheet()\n",
                encoding=c.DEFAULT_ENCODING,
            )
        pyproject = project / c.PYPROJECT_FILENAME
        payload = t.Infra.MUTABLE_INFRA_MAPPING_ADAPTER.validate_python(
            u.Tests.toml_payload(pyproject.read_text(encoding=c.DEFAULT_ENCODING)),
        )
        FlextInfraEnsureRuffConfigPhase(
            config.Infra.tooling,
            codegen=tm.ok(u.Infra.load_codegen_inputs(project)).spec,
        ).apply_payload(payload, path=pyproject, analysis_exclusions=())
        pyproject.write_text(
            u.Cli.toml_dumps(u.Cli.toml_document_from_mapping(payload)),
            encoding=c.DEFAULT_ENCODING,
        )
        gate = FlextInfraGatesRuffLint(tmp_path)
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path / "reports",
        )

        def codes(module: Path) -> list[str]:
            issues = gate.check_files((module,), project, context).issues
            return [issue.code for issue in issues]

        tm.that(codes(subfacade), lacks="import-outside-top-level")
        for module in refused:
            tm.that(codes(module), has="import-outside-top-level")

    @staticmethod
    def test_candidate_sources_decide_the_subfacade_rows(tmp_path: Path) -> None:
        """A planned subfacade gets its row; an authored or mixed one does not."""
        project = u.Tests.mk_project(
            tmp_path,
            "subfacade-candidate",
            pyproject='[project]\nname = "subfacade-candidate"\nversion = "0.0.0"\n',
        )
        family = project / c.Infra.DEFAULT_SRC_DIR / "demo_pkg" / "_utilities"
        (family / "_docx").mkdir(parents=True)
        (family / "_docx" / c.Infra.INIT_PY).touch()
        header = f"{c.Infra.AUTOGEN_HEADER}\n"
        docx, xlsx, mixed, body = (
            f"{header}def render() -> object:\n"
            f"    from demo_pkg._utilities._{stem} import Sheet\n{extra}\n"
            "    return Sheet()\n"
            for stem, extra in (
                ("docx", ""),
                ("xlsx", ""),
                ("mixed", "    from decimal import Decimal\n"),
                (
                    "body",
                    (
                        "\n    class Local:\n"
                        "        from demo_pkg._utilities._body import Sheet\n"
                    ),
                ),
            )
        )
        (family / "docx.py").write_text(docx, encoding=c.DEFAULT_ENCODING)
        retired, planned, *refused = (
            (family / name).relative_to(project).as_posix()
            for name in ("docx.py", "xlsx.py", "mixed.py", "body.py")
        )
        phase = FlextInfraEnsureRuffConfigPhase(
            config.Infra.tooling,
            codegen=tm.ok(u.Infra.load_codegen_inputs(project)).spec,
        )
        document = config.Infra.tooling
        published = u.Infra.ruff_per_file_ignores(project, document)
        tm.that(published, has=retired, lacks=planned)
        tm.that(phase.per_file_ignores(project), eq=published)
        changes = u.Infra.workspace_declared_sources(
            project,
            (),
            {
                family / "docx.py": docx.removeprefix(header),
                family / "xlsx.py": xlsx,
                family / "_xlsx" / c.Infra.INIT_PY: "",
                family / "mixed.py": mixed,
                family / "_mixed" / c.Infra.INIT_PY: "",
                family / "body.py": body,
                family / "_body" / c.Infra.INIT_PY: "",
            },
        )
        with u.Infra.workspace_candidate_project(
            project, declared_files=changes
        ) as candidate:
            projected = u.Infra.ruff_per_file_ignores(
                project, document, source_project=candidate
            )
            tm.that(projected, has=planned, lacks=[retired, *refused])
            tm.that(
                projected[planned], eq=list(document.tools.ruff.lint.subfacade_rules)
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_lint_and_format_owners_reach_a_checked_fixed_point(
        tmp_path: Path,
    ) -> None:
        """Layout is still checked by its owner and unrelated findings still fail."""
        project = u.Tests.mk_project(
            tmp_path,
            "paired-native-policy",
            pyproject=(
                "[project]\n"
                'name = "paired-native-policy"\n'
                'version = "0.0.0"\n'
                "authors = [{ name = 'Test Holder' }]\n"
                "license = 'MIT'\n"
            ),
        )
        package = project / "pkg"
        package.mkdir()
        (package / "__init__.py").write_text("", encoding="utf-8")
        source = package / "values.py"
        source.write_text(
            '"""Values."""\n\nVALUES = [\n    0,\n    1\n]\n', encoding="utf-8"
        )
        payload = t.Infra.MUTABLE_INFRA_MAPPING_ADAPTER.validate_python(
            u.Tests.toml_payload(
                (project / c.PYPROJECT_FILENAME).read_text(encoding="utf-8"),
            ),
        )
        FlextInfraEnsureRuffConfigPhase(
            config.Infra.tooling,
            codegen=tm.ok(u.Infra.load_codegen_inputs(project)).spec,
        ).apply_payload(
            payload,
            path=project / c.PYPROJECT_FILENAME,
            analysis_exclusions=(),
        )
        (project / c.PYPROJECT_FILENAME).write_text(
            u.Cli.toml_dumps(u.Cli.toml_document_from_mapping(payload)),
            encoding="utf-8",
        )
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path / "reports",
            apply_fixes=True,
            selected_files=(source,),
        )
        lint = FlextInfraGatesRuffLint(tmp_path)
        formatter = FlextInfraGatesRuffFormat(tmp_path)
        before = formatter.check_files((source,), project, context)
        tm.fail(before.result.passed)
        tm.that(before.outcome, eq=c.Infra.ToolOutcome.FINDINGS)
        tm.ok(lint.fix(project, context).result.passed)
        tm.ok(formatter.fix(project, context).result.passed)
        stable = source.read_text(encoding="utf-8")
        for gate in (lint, formatter):
            tm.that(
                gate.check_files((source,), project, context).result.passed, eq=True
            )
            tm.ok(gate.fix(project, context).result.passed)
        tm.that(source.read_text(encoding="utf-8"), eq=stable)
        source.write_text(stable + "\nUNRESOLVED = missing_name\n", encoding="utf-8")
        unresolved = lint.check_files((source,), project, context)
        tm.fail(unresolved.result.passed)
        tm.that([issue.code for issue in unresolved.issues], has="undefined-name")
