"""Skill validation per-rule execution + violation counting — extracted concern.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, MutableSequence
from pathlib import Path
from typing import TYPE_CHECKING

from flext_infra import c, m, u

if TYPE_CHECKING:
    from flext_infra import p, t


class FlextInfraValidateSkillRuleRunner:
    """Run one custom-script rule and count its violations.

    The skill validator injects the command runner used by this part.
    """

    if TYPE_CHECKING:
        runner: p.Cli.CommandRunner

    def _evaluate_single_rule(
        self,
        rule_obj: Mapping[str, t.JsonValue],
        context: p.Infra.SkillRuleEvaluationContext,
        counts: t.MutableIntMapping,
        violations: MutableSequence[str],
    ) -> None:
        """Evaluate one skill rule and accumulate its outcome.

        Raises:
            ValueError: If the rule type is unsupported.

        """
        rule_id = u.Cli.json_get_str_key(rule_obj, c.Infra.RK_ID)
        rule_type = u.Cli.json_get_str_key(rule_obj, "type")
        group = (
            u.Cli.json_get_str_key(rule_obj, c.Infra.GROUP, default=rule_id) or rule_id
        )
        if rule_type != "custom":
            msg = f"unsupported skill rule type {rule_type!r} for {rule_id!r}"
            raise ValueError(msg)
        count = self._run_custom_count(rule_obj, context.skill_dir, context.root)
        counts[group] = counts.get(group, 0) + count
        if count > 0:
            violations.append(f"[{rule_id}] {count} custom violations")

    @staticmethod
    def _parse_violation_count(stdout: str) -> int:
        """Parse violation count from JSON-line stdout of a custom script.

        Returns:
            The resulting ``int``.

        """
        count = 0
        for raw_line in stdout.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            payload_result = u.Cli.json_loads(line)
            if payload_result.success and isinstance(payload_result.value, Mapping):
                payload = payload_result.value
                maybe = payload.get(
                    "violation_count", payload.get(c.Aggregation.COUNT, 0)
                )
                if isinstance(maybe, int):
                    count += maybe
        return count

    def _run_custom_count(
        self,
        rule: Mapping[str, t.JsonValue],
        skill_dir: Path,
        project_path: Path,
    ) -> int:
        """Run a custom rule script and return violation count.

        Returns:
            The resulting ``int``.

        Raises:
            RuntimeError: If custom rule must declare a non-empty script; or if custom
                rule script does not exist; or if ``result_wrapper.failure``; or if
                custom rule exited with code.

        """
        script_raw = u.Cli.json_get_str_key(rule, "script")
        if not script_raw:
            msg = "custom rule must declare a non-empty script"
            raise RuntimeError(msg)
        script = Path(script_raw)
        if not script.is_absolute():
            script = (skill_dir / script_raw).resolve()
        if not script.exists():
            msg = f"custom rule script does not exist: {script}"
            raise RuntimeError(msg)
        cmd: MutableSequence[str] = (
            [sys.executable, str(script)]
            if script.suffix == c.Infra.EXT_PYTHON
            else [str(script)]
        )
        cmd.extend(["--repository", str(project_path)])
        result_wrapper = self.runner.run(
            cmd,
            m.Cli.RunRequest(
                check=False, cwd=project_path, timeout=c.Infra.TIMEOUT_DEFAULT
            ),
        )
        if result_wrapper.failure:
            msg = result_wrapper.error or "custom rule execution failed"
            raise RuntimeError(msg)
        result: p.Cli.CommandOutput = result_wrapper.value
        if result.outcome.raw_return_code not in {0, 1}:
            detail = (result.stderr or result.stdout).strip() or "no diagnostics"
            msg = (
                f"custom rule exited with code "
                f"{result.outcome.raw_return_code}: {detail}"
            )
            raise RuntimeError(msg)
        count = self._parse_violation_count(result.stdout or "")
        if result.outcome.raw_return_code == 1:
            count = max(count, 1)
        return count


__all__: list[str] = ["FlextInfraValidateSkillRuleRunner"]
