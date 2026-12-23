"""Verify ci.yml and docs.yml grant packages: read only to declared consumers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import flext_infra
from tests import c, t, tm, u


class TestsFlextInfraCiPackageRegistryRead:
    """A GitHub Packages consumer reads its registry; nobody else can."""

    workflows = (
        Path(__file__).resolve().parents[3]
        / "src/flext_infra/templates/project/base/.github/workflows"
    )

    @classmethod
    def _job_permissions(
        cls,
        *,
        packages_read: bool,
        template: str = "ci.yml.j2",
        dist: t.NonEmptyStr = "fixture-registry-consumer",
    ) -> Mapping[str, t.JsonValue]:
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist=dist,
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=("develop", "main"),
            overrides=u.CodegenTestSupport.Ci.WorkflowRenderOverrides(
                packages_read=packages_read,
            ),
        )
        rendered = tm.ok(u.Cli.template_render(cls.workflows / template, spec))
        adapter = u.Cli.JSON_MAPPING_ADAPTER
        document = adapter.validate_python(tm.ok(u.Cli.yaml_parse(rendered)))
        permissions: t.MutableJsonMapping = {}
        for name, job in adapter.validate_python(document["jobs"]).items():
            permissions[name] = adapter.validate_python(job)["permissions"]
        return permissions

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_declared_consumer_ci_job_reads_packages(self) -> None:
        """Test declared consumer ci job reads packages."""
        permissions = self._job_permissions(packages_read=True)

        tm.that(
            permissions["ci"],
            eq={"actions": "write", "contents": "read", "packages": "read"},
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_undeclared_consumer_stays_contents_only(self) -> None:
        """An undeclared consumer reads no packages.

        Beyond contents, the candidate job lists CI runs and the ci job manages
        its own Actions caches (operator order 2026-12-13).
        """
        permissions = self._job_permissions(packages_read=False)

        tm.that(permissions["candidate"], eq={"actions": "read", "contents": "read"})
        tm.that(permissions["proof"], eq={})
        tm.that(permissions["ci"], eq={"actions": "write", "contents": "read"})

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_declared_consumer_docs_jobs_read_packages(self) -> None:
        """Docs generation resolves the same packages as the ci gates."""
        declared = self._job_permissions(packages_read=True, template="docs.yml.j2")
        undeclared = self._job_permissions(packages_read=False, template="docs.yml.j2")

        job = "docs-quality"
        tm.that(
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(declared[job]).get("packages"),
            eq="read",
        )
        tm.that(
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(undeclared[job]),
            eq={"contents": "read"},
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "dist", ["flext-infra", "fixture-registry-consumer"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "packages_read", [False, True]
    )
    def test_release_ci_grants_exact_call_and_dispatch_permissions(
        self,
        dist: t.NonEmptyStr,
        *,
        packages_read: bool,
    ) -> None:
        """Only the reusable caller needs the combined scopes of the CI jobs.

        Raises:
            ValueError: If a rendered job declares an unknown permission level.

        """
        called = self._job_permissions(packages_read=packages_read, dist=dist)
        release = self._job_permissions(
            packages_read=packages_read,
            dist=dist,
            template="release.yml.j2",
        )
        required: t.MutableJsonMapping = {}
        for raw_permissions in called.values():
            permissions = u.Cli.JSON_MAPPING_ADAPTER.validate_python(raw_permissions)
            for scope, level in permissions.items():
                if level == "write" or (
                    level == "read" and required.get(scope) != "write"
                ):
                    required[scope] = level
                elif level not in {"none", "read"}:
                    msg = f"Unsupported GitHub permission level: {level}"
                    raise ValueError(msg)
        tm.that(release["candidate-ci"], eq=required)
        tm.that(release["version-ci"], eq={"actions": "write", "contents": "read"})
        expected_ci_permissions: t.MutableJsonMapping = {
            "actions": "write",
            "contents": "read",
        }
        if packages_read:
            expected_ci_permissions["packages"] = "read"
        tm.that(called["ci"], eq=expected_ci_permissions)
