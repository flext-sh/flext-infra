"""Data-driven skill validation service.

Validates workspace skills against rules.yml-based policy gates,
supporting custom rule scripts. Any violation refuses the skill.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableSequence, Sequence
from pathlib import Path
from typing import Annotated, override

from flext_infra import c, m, p, r, s, t, u
from flext_infra.validate import FlextInfraValidateSkill


class FlextInfraSkillValidator(
    s[bool],
    FlextInfraValidateSkill,
):
    """Validates workspace skills using rules.yml policy gates.

    Supports custom validator scripts. A skill passes only without violations.
    """

    skill: Annotated[str, m.Field(description="Skill folder name")]

    def build_report(
        self,
        repository_root: Path,
        skill_name: str,
        *,
        _project_filter: Sequence[str] | None = None,
    ) -> p.Result[p.Infra.ValidationReport]:
        """Validate a single skill across workspace projects.

        Args:
            repository_root: Root directory of the workspace.
            skill_name: Name of the skill folder to validate.

        Returns:
            r with ValidationReport.

        """
        del _project_filter
        try:
            return self._build_skill_report(repository_root, skill_name)
        except c.EXC_OS_RUNTIME_TYPE as exc:
            return r[p.Infra.ValidationReport].fail_op("skill validation", exc)

    @staticmethod
    def _missing_rules_report(skill_name: str) -> p.Infra.ValidationReport:
        """Build the report returned when a skill lacks rules.yml.

        Returns:
            The resulting ``m.Infra.ValidationReport``.

        """
        return m.Infra.ValidationReport(
            passed=False,
            violations=[f"rules.yml not found for skill '{skill_name}'"],
            summary=f"no rules.yml for {skill_name}",
        )

    @staticmethod
    def _scan_globs(
        scan_targets: Mapping[str, t.JsonValue],
    ) -> tuple[Sequence[str], Sequence[str]]:
        """Return include and exclude glob lists from rules.yml scan targets.

        Returns:
            Include and exclude glob lists from rules.yml scan targets.

        """
        include_globs = u.Infra.string_list(
            scan_targets.get("include", ["**/*.py"]),
        ) or ["**/*"]
        exclude_globs = u.Infra.string_list(scan_targets.get(c.Infra.EXCLUDE, []))
        return include_globs, exclude_globs

    @staticmethod
    def _rules_list(rules: Mapping[str, t.JsonValue]) -> p.Result[t.JsonList]:
        """Validate the rules.yml rules payload.

        Returns:
            The resulting ``p.Result[t.JsonList]``.

        """
        rules_list_obj = rules.get(c.Infra.RK_RULES, [])
        if not isinstance(rules_list_obj, list):
            return r[t.JsonList].fail("rules must be a list")
        return r[t.JsonList].ok(u.json_list_adapter().validate_python(rules_list_obj))

    def _evaluate_rules(
        self,
        context: p.Infra.SkillRuleEvaluationContext,
    ) -> tuple[t.IntMapping, Sequence[str]]:
        """Evaluate skill validation rules and return counts plus violations.

        Returns:
            The resulting ``tuple[t.IntMapping, Sequence[str]]``.

        """
        counts: t.MutableIntMapping = {}
        violations: MutableSequence[str] = []
        for rule_obj_raw in context.rules_list:
            rule_obj = u.Cli.json_as_mapping(rule_obj_raw)
            if not rule_obj:
                continue
            self._evaluate_single_rule(rule_obj, context, counts, violations)
        return counts, tuple(violations)

    def _build_skill_report(
        self,
        repository_root: Path,
        skill_name: str,
    ) -> p.Result[p.Infra.ValidationReport]:
        """Build a skill validation report after path resolution.

        Returns:
            The resulting ``p.Result[p.Infra.ValidationReport]``.

        """
        root = repository_root.resolve()
        skills_dir = root / c.Infra.SKILLS_DIR
        rules_path = skills_dir / skill_name / "rules.yml"
        if not rules_path.exists():
            return r[p.Infra.ValidationReport].ok(
                self._missing_rules_report(skill_name),
            )
        rules = u.Cli.yaml_load_mapping(rules_path)
        scan_targets_raw = rules.get("scan_targets", {})
        scan_targets = u.Cli.json_as_mapping(scan_targets_raw)
        if not scan_targets and scan_targets_raw not in ({}, None):
            return r[p.Infra.ValidationReport].fail(
                f"scan_targets must be a mapping: {rules_path}",
            )
        include_globs, exclude_globs = self._scan_globs(scan_targets)
        rules_list_result = self._rules_list(rules)
        if rules_list_result.failure:
            return r[p.Infra.ValidationReport].from_failure(rules_list_result)
        counts, violations = self._evaluate_rules(
            m.Infra.SkillRuleEvaluationContext(
                rules_list=rules_list_result.value,
                skill_dir=skills_dir / skill_name,
                root=root,
                include_globs=include_globs,
                exclude_globs=exclude_globs,
            ),
        )
        total = sum(counts.values())
        return r[p.Infra.ValidationReport].ok(
            m.Infra.ValidationReport(
                passed=total == 0,
                violations=violations,
                summary=(
                    f"{skill_name}: {total} violations, {'FAIL' if total else 'PASS'}"
                ),
            ),
        )

    @override
    def execute(self) -> p.Result[bool]:
        """Execute the skill-validation CLI flow.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        report_result = self.build_report(self.repository_root, self.skill)
        if report_result.failure:
            return r[bool].from_failure(report_result)
        report = report_result.unwrap()
        return r[bool].ok(value=True) if report.passed else r[bool].fail(report.summary)


__all__: list[str] = ["FlextInfraSkillValidator"]
