"""Consolidation phase tests for deps modernizer.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence

import flext_infra
from flext_infra import _typings
from flext_infra.deps.phases import FlextInfraConsolidateGroupsPhase
from tests import c, t, tm, u


class TestsFlextInfraDepsModernizerConsolidate:
    """Legacy optional and Poetry groups converge into one canonical dev group."""

    @staticmethod
    def _consolidated(
        source: str,
        canonical_dev: Sequence[str] = (),
    ) -> tuple[t.JsonMapping, Sequence[str]]:
        """Consolidate one payload twice; return the payload and first changes.

        Returns:
            The resulting ``tuple[t.JsonMapping, Sequence[str]]``.

        """
        payload = _typings.FlextInfraTypesAdapters.MUTABLE_MAPPING.validate_python(
            u.Tests.toml_payload(source),
        )
        phase = FlextInfraConsolidateGroupsPhase()
        changes = phase.apply_payload(payload, canonical_dev)
        tm.that(phase.apply_payload(payload, canonical_dev), empty=True)
        return payload, changes

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_missing_tables_create_dev_group_and_deptry_policy(self) -> None:
        """An empty payload gains the dev group and the deptry dev-group policy."""
        payload, changes = self._consolidated("")
        tm.that(
            changes,
            has=(
                f"tool.deptry.optional_dependencies_dev_groups set to {[c.Infra.DEV]!r}"
            ),
        )
        deptry = u.Tests.toml_mapping(u.Tests.toml_mapping(payload["tool"])["deptry"])
        tm.that(
            list(u.Tests.strings(deptry["optional_dependencies_dev_groups"])),
            eq=[str(c.Infra.DEV)],
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_deprecated_deptry_policy_is_removed_in_the_same_projection(self) -> None:
        """The modernizer emits only the native scanner's current option."""
        payload, _changes = self._consolidated(
            f'[tool.deptry]\npep621_dev_dependency_groups = ["{c.Infra.DEV}"]\n',
        )
        deptry = u.Tests.toml_mapping(u.Tests.toml_mapping(payload["tool"])["deptry"])
        tm.that(deptry, lacks="pep621_dev_dependency_groups")
        tm.that(
            list(u.Tests.strings(deptry["optional_dependencies_dev_groups"])),
            eq=[str(c.Infra.DEV)],
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_legacy_optional_groups_merge_into_dev(self) -> None:
        """Every legacy optional group merges into dev and is removed."""
        legacy = c.Infra.LEGACY_DEV_DEPENDENCY_GROUPS
        payload, changes = self._consolidated(
            "[project.optional-dependencies]\n"
            + "".join(f'{group} = ["requirement-{group}"]\n' for group in legacy),
            canonical_dev=("pytest",),
        )
        optional = u.Tests.toml_mapping(
            u.Tests.toml_mapping(payload["project"])["optional-dependencies"],
        )
        tm.that(set(optional), eq={str(c.Infra.DEV)})
        tm.that(
            set(u.Tests.strings(optional[str(c.Infra.DEV)])),
            eq={"pytest", *(f"requirement-{group}" for group in legacy)},
        )
        for group in legacy:
            tm.that(changes, has=f"project.optional-dependencies.{group} removed")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_legacy_poetry_groups_merge_into_dev_dependencies(self) -> None:
        """Legacy Poetry group dependencies move under the dev group."""
        legacy_group = c.Infra.LEGACY_DEV_DEPENDENCY_GROUPS[0]
        payload, changes = self._consolidated(
            f"[tool.poetry.group.{legacy_group}.dependencies]\n"
            'legacy-requirement = "^1.0"\n',
        )
        groups = u.Tests.toml_mapping(
            u.Tests.toml_mapping(u.Tests.toml_mapping(payload["tool"])["poetry"])[
                "group"
            ],
        )
        tm.that(groups, lacks=str(legacy_group))
        tm.that(
            u.Tests.toml_mapping(
                u.Tests.toml_mapping(groups[str(c.Infra.DEV)])["dependencies"],
            ),
            eq={"legacy-requirement": "^1.0"},
        )
        tm.that(changes, has=f"tool.poetry.group.{legacy_group} removed")
