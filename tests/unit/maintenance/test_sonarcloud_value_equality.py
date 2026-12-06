"""Structural value equality for the public SonarCloud convergence contract.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import config
from flext_infra.maintenance import FlextInfraMaintenanceSonarcloud
from tests import c, m, tm


class TestsFlextInfraSonarcloudValueEquality:
    """Compare wire values independently of model class and entry ordering."""

    class ServerFieldValue(m.Infra.SonarcloudIssueFieldValue):
        """A validated native subtype satisfying the public field-value contract."""

    @c.Tests.MARK.parametrize("distinct_type", [False, True])
    @c.Tests.MARK.parametrize(
        ("plan_indices", "current_indices", "expected"),
        [
            ((0, 1), (1, 0), True),
            ((0, 1), (0, 0), False),
            ((0, 1), (0,), False),
            ((0, 1), (), False),
            ((), (), True),
            ((), (0,), False),
            ((0, 0, 1), (1, 0, 0), True),
            ((0, 0, 1), (0, 1, 1), False),
        ],
    )
    def test_convergence_preserves_values_and_multiplicity(
        self,
        plan_indices: tuple[int, ...],
        current_indices: tuple[int, ...],
        *,
        distinct_type: bool,
        expected: bool,
    ) -> None:
        """Equal fields converge; missing, extra and redistributed entries do not."""
        pool = tuple(
            m.Infra.SonarcloudIssueFieldValue.model_validate({
                "rule_key": f"text:S{1000 + index}",
                "resource_key": f"inputs/{index}.toml",
            })
            for index in range(2)
        )
        spec = config.Infra.codegen.sonarcloud
        plan = m.Infra.SonarcloudSettingsPlan(
            api_url=spec.api_url,
            timeout_seconds=spec.api_timeout_seconds,
            project_key="example-org_example-repo",
            setting_key=c.Infra.SONARCLOUD_ISSUE_IGNORE_KEY,
            field_values=tuple(pool[index] for index in plan_indices),
        )
        field_type = (
            self.ServerFieldValue
            if distinct_type
            else m.Infra.SonarcloudIssueFieldValue
        )
        current = m.Infra.SonarcloudSettingsValues.model_validate({
            "settings": (
                {
                    "key": plan.setting_key,
                    "fieldValues": tuple(
                        field_type.model_validate(pool[index].model_dump())
                        for index in current_indices
                    ),
                },
            ),
        })
        tm.that(
            tuple(type(entry) for entry in current.settings[0].field_values),
            eq=(field_type,) * len(current_indices),
        )
        tm.that(
            FlextInfraMaintenanceSonarcloud.in_sync_with(plan, current),
            eq=expected,
        )
