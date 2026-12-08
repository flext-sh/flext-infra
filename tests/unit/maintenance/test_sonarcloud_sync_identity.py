"""SonarCloud convergence compares declared rule and resource multiplicities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import config
from flext_infra.maintenance import FlextInfraMaintenanceSonarcloud
from tests import c, m, tm


class TestsFlextInfraSonarcloudSyncIdentity:
    """Equivalent values converge while different multiplicities require a write."""

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("planned", "observed", "expected"),
        [
            ((0, 1), (1, 0), True),
            ((0, 0, 1), (0, 1, 1), False),
        ],
    )
    def test_sync_compares_rule_resource_multiplicities(
        planned: tuple[int, ...],
        observed: tuple[int, ...],
        *,
        expected: bool,
    ) -> None:
        """Server order is immaterial; repeating a different pair is divergence."""
        pairs = (("python:S1000", "a.py"), ("python:S1001", "b.py"))
        policy = config.Infra.codegen.sonarcloud
        plan = m.Infra.SonarcloudSettingsPlan(
            api_url=policy.api_url,
            timeout_seconds=policy.api_timeout_seconds,
            project_key="fixture_project",
            setting_key=c.Infra.SONARCLOUD_ISSUE_IGNORE_KEY,
            field_values=tuple(
                m.Infra.SonarcloudIssueFieldValue.model_validate({
                    "rule_key": pairs[index][0],
                    "resource_key": pairs[index][1],
                })
                for index in planned
            ),
        )
        readback = m.Infra.SonarcloudSettingsValues.model_validate({
            "settings": (
                {
                    "key": plan.setting_key,
                    "fieldValues": tuple(
                        {"ruleKey": pairs[index][0], "resourceKey": pairs[index][1]}
                        for index in observed
                    ),
                },
            ),
        })
        tm.that(
            FlextInfraMaintenanceSonarcloud.in_sync_with(plan, readback),
            eq=expected,
        )
