"""SonarCloud convergence compares declared rule and resource multiplicities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import flext_infra
from tests import FlextInfraMaintenanceSonarcloud, c, config, m, tm


class TestsFlextInfraSonarcloudSyncIdentity:
    """Equivalent values converge while different multiplicities require a write."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("planned", "observed", "expected"),
        [
            ((0, 1), (1, 0), True),
            ((0, 0, 1), (0, 1, 1), False),
            ((0, 1), (0, 0), False),
            ((0, 1), (0,), False),
            ((0, 1), (), False),
            ((), (), True),
            ((), (0,), False),
            ((0, 0, 1), (1, 0, 0), True),
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "native_subtype", [False, True]
    )
    def test_sync_compares_rule_resource_multiplicities(
        planned: tuple[int, ...],
        observed: tuple[int, ...],
        *,
        expected: bool,
        native_subtype: bool,
    ) -> None:
        """Empty, missing and repeated values retain exact structural identity."""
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
                        m.Tests.ServerFieldValue(
                            ruleKey=pairs[index][0],
                            resourceKey=pairs[index][1],
                        )
                        if native_subtype
                        else {
                            "ruleKey": pairs[index][0],
                            "resourceKey": pairs[index][1],
                        }
                        for index in observed
                    ),
                },
            ),
        })
        if native_subtype:
            for value in readback.settings[0].field_values:
                tm.instance(value, m.Tests.ServerFieldValue)
        tm.that(
            FlextInfraMaintenanceSonarcloud.in_sync_with(plan, readback),
            eq=expected,
        )
