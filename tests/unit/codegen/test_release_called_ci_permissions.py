"""Verify the release caller grants every permission its called CI requests.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, t, tm, u


class TestsFlextInfraReleaseCalledCiPermissions:
    """GitHub rejects a called workflow asking more than its caller grants."""

    workflows = (
        Path(__file__).resolve().parents[3]
        / "src/flext_infra/templates/project/base/.github/workflows"
    )
    levels: Mapping[str, int] = {"none": 0, "read": 1, "write": 2}

    @classmethod
    def _jobs(cls, template: str, dist: t.NonEmptyStr) -> Mapping[str, t.JsonValue]:
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist=dist,
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=("develop", "main"),
        )
        rendered = tm.ok(u.Cli.template_render(cls.workflows / template, spec))
        adapter = u.Cli.JSON_MAPPING_ADAPTER
        document = adapter.validate_python(tm.ok(u.Cli.yaml_parse(rendered)))
        return adapter.validate_python(document["jobs"])

    @classmethod
    def _requested(cls, dist: t.NonEmptyStr) -> Mapping[str, int]:
        adapter = u.Cli.JSON_MAPPING_ADAPTER
        requested: dict[str, int] = {}
        for job in cls._jobs("ci.yml.j2", dist).values():
            scopes = adapter.validate_python(
                adapter.validate_python(job)["permissions"]
            )
            for scope, level in scopes.items():
                requested[scope] = max(requested.get(scope, 0), cls.levels[str(level)])
        return requested

    @classmethod
    def _granted(cls, dist: t.NonEmptyStr) -> Mapping[str, int]:
        adapter = u.Cli.JSON_MAPPING_ADAPTER
        caller = adapter.validate_python(
            cls._jobs("release.yml.j2", dist)["candidate-ci"]
        )
        scopes = adapter.validate_python(caller["permissions"])
        return {scope: cls.levels[str(level)] for scope, level in scopes.items()}

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_caller_covers_called_ci_for_every_declared_distribution(self) -> None:
        """Maintenance distributions and ordinary ones both start the release."""
        dists = (*config.Infra.codegen.ci_infra_maintenance, "fixture-ordinary-dist")
        for dist in dists:
            granted = self._granted(dist)
            missing = {
                scope: level
                for scope, level in self._requested(dist).items()
                if granted.get(scope, 0) < level
            }
            tm.that(missing, eq={})
