"""Tests for FlextInfraSkillValidator — core validation and helpers.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraSkillValidator, FlextInfraTestRunner, c, p, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraSkillValidator:
    """Skill validator, YAML/list helpers, and custom rules."""

    @staticmethod
    def test_valid_yaml(tmp_path: Path) -> None:
        """Valid YAML file loads correctly."""
        f = tmp_path / "test.yml"
        f.write_text("key: value\nlist:\n  - item1\n  - item2")
        result = u.Cli.yaml_load_mapping(f)
        tm.that(result.get("key"), eq="value")
        list_value = result.get(c.Action.LIST)
        tm.that(list_value, is_=list)
        tm.that(list_value, eq=["item1", "item2"])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("content", ["", "null"])
    def test_empty_and_null(tmp_path: Path, content: str) -> None:
        """An empty or null YAML document fails loudly (flext-cli strict loader)."""
        path = tmp_path / "empty.yml"
        path.write_text(content)
        with FlextInfraTestRunner.nodes.raises(
            RuntimeError, match="YAML document is empty"
        ):
            u.Cli.yaml_load_mapping(path)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "content", ["- item1\n- item2", "just a string"]
    )
    def test_non_mapping_fails_loudly(tmp_path: Path, content: str) -> None:
        """A non-mapping YAML document fails (flext-cli strict loader)."""
        path = tmp_path / "document.yml"
        path.write_text(content)
        with FlextInfraTestRunner.nodes.raises(
            RuntimeError, match="YAML document must be a mapping"
        ):
            u.Cli.yaml_load_mapping(path)

    @staticmethod
    def test_none_returns_empty() -> None:
        """None returns empty list."""
        tm.that(u.Infra.string_list(None), empty=True)

    @staticmethod
    def test_valid_list() -> None:
        """Valid string list passes through."""
        tm.that(u.Infra.string_list(["a", "b", "c"]), eq=["a", "b", "c"])

    @staticmethod
    def test_string_wraps_to_list() -> None:
        """Bare string is wrapped into a single-element list."""
        tm.that(u.Infra.string_list("not a list"), eq=["not a list"])

    @staticmethod
    def test_invalid_input_raises() -> None:
        """Non-string items and non-list values raise."""
        with FlextInfraTestRunner.nodes.raises(TypeError):
            u.Infra.string_list(["a", 123, "c"])
        with FlextInfraTestRunner.nodes.raises(TypeError, match="expected list"):
            u.Infra.string_list({"key": "value"})

    @staticmethod
    def test_validate_missing_rules_yml(tmp_path: Path) -> None:
        """Missing rules.yml returns not-passed report."""
        validator = FlextInfraSkillValidator(skill="test-skill")
        skills = tmp_path / c.Infra.SKILLS_DIR / "test-skill"
        skills.mkdir(parents=True)
        report: p.Infra.ValidationReport = tm.ok(
            validator.build_report(tmp_path, "test-skill"),
        )
        tm.ok(not report.passed)
        tm.that(report.summary, contains="no rules.yml")

    @staticmethod
    def test_validate_unused_scan_targets(tmp_path: Path) -> None:
        """A selector with no consumer must fail visibly."""
        validator = FlextInfraSkillValidator(skill="test-skill")
        skill = tmp_path / c.Infra.SKILLS_DIR / "test-skill"
        skill.mkdir(parents=True)
        (skill / "rules.yml").write_text("scan_targets: {include: ['never.py']}")
        tm.fail(validator.build_report(tmp_path, "test-skill"), has="scan_targets")

    @staticmethod
    def test_validate_invalid_rules_not_list(tmp_path: Path) -> None:
        """Non-list rules returns failure."""
        validator = FlextInfraSkillValidator(skill="test-skill")
        skill = tmp_path / c.Infra.SKILLS_DIR / "test-skill"
        skill.mkdir(parents=True)
        (skill / "rules.yml").write_text("rules: {not: a_list}")
        tm.fail(
            validator.build_report(tmp_path, "test-skill"),
            has="rules must be a list",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("rule", "error"),
        [
            ("not_a_dict", "skill rule 1 must be a non-empty mapping"),
            ("{id: check-imports, type: typo}", "unsupported skill rule type"),
        ],
    )
    def test_validate_malformed_rule_fails(
        tmp_path: Path, rule: str, error: str
    ) -> None:
        """A malformed rule cannot produce a passing report."""
        validator = FlextInfraSkillValidator(skill="test-skill")
        skill = tmp_path / c.Infra.SKILLS_DIR / "test-skill"
        skill.mkdir(parents=True)
        (skill / "rules.yml").write_text(f"rules:\n  - {rule}\n")
        tm.fail(validator.build_report(tmp_path, "test-skill"), has=error)

    @staticmethod
    def test_validate_scalar_rules_yml_fails(
        tmp_path: Path,
    ) -> None:
        """A scalar rules.yml is malformed and its validation fails."""
        validator = FlextInfraSkillValidator(skill="test-skill")
        skill = tmp_path / c.Infra.SKILLS_DIR / "test-skill"
        skill.mkdir(parents=True)
        (skill / "rules.yml").write_text("just a plain string")
        tm.fail(
            validator.build_report(tmp_path, "test-skill"),
            has="YAML document must be a mapping",
        )

    @staticmethod
    def _write_skill(root: Path, rules_yml: str) -> None:
        skill = root / c.Infra.SKILLS_DIR / "test-skill"
        skill.mkdir(parents=True)
        (skill / "rule.yaml").write_text(
            "id: t\nlanguage: python\nrule: {pattern: 'forbidden_token'}\n",
            encoding="utf-8",
        )
        (skill / "rules.yml").write_text(rules_yml, encoding="utf-8")

    def test_missing_custom_script_fails_closed(self, tmp_path: Path) -> None:
        """A custom rule pointing at a missing script is invalid configuration."""
        self._write_skill(
            tmp_path,
            'rules:\n  - id: t\n    type: custom\n    script: "nonexistent.py"\n',
        )
        tm.fail(
            FlextInfraSkillValidator(skill="test-skill").build_report(
                tmp_path,
                "test-skill",
            ),
            has="does not exist",
        )

    @FlextInfraTestRunner.nodes.mark.parametrize("found", [0, 1])
    def test_no_stored_count_excuses_a_violation(
        self, tmp_path: Path, *, found: int
    ) -> None:
        """A stored count of old violations changes nothing: any one refuses."""
        self._write_skill(
            tmp_path,
            "baseline: {strategy: total, file: old.json}\n"
            "rules:\n  - {id: t, type: custom, script: rule.py}\n",
        )
        skill = tmp_path / c.Infra.SKILLS_DIR / "test-skill"
        (tmp_path / "old.json").write_text('{"counts": {"t": 9}}', encoding="utf-8")
        (skill / "rule.py").write_text(
            f"print('{{\"violation_count\": {found}}}')\n", encoding="utf-8"
        )

        runner = u.Cli()
        validator = FlextInfraSkillValidator(skill="test-skill", runner=runner)
        tm.ok(validator.runner is runner)
        report = tm.ok(validator.build_report(tmp_path, "test-skill"))
        tm.that(report.passed, eq=not found, msg=report.summary)
