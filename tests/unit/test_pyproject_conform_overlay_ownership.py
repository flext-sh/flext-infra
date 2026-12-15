"""Behavior tests for pyproject overlay ownership of development requirements.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from difflib import unified_diff
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, tm, u
from tests.unit.pyproject_conform_topology_support import (
    TestsFlextInfraPyprojectConformTopologySupport,
)


class TestsFlextInfraPyprojectConformOverlayOwnership(
    TestsFlextInfraPyprojectConformTopologySupport,
):
    """Prove overlay-owned development entries are preserved and re-derived."""

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("attached", [False, True])
    def test_retired_development_requirements_do_not_reappear(
        self,
        *,
        attached: bool,
    ) -> None:
        """The public generator removes retired items and preserves other inputs."""
        retired = config.Infra.codegen.scaffold.project.retired_dev
        retained = "fixture-retained-development"
        while retained in retired:
            retained += "-extra"
        entries = ", ".join(f'"{name}"' for name in (*retired, retained))
        source = (
            '[project]\nname = "workspace"\nversion = "0.1.0"\n'
            f"[dependency-groups]\ndev = [{entries}]\n"
        )
        workspace = self._workspace(role=self._ROLE.STANDALONE)
        if attached:
            workspace = self._workspace(
                self._member_ref("fixture-retirement-member", "member"),
            )
        expected = {retained}
        options = self._conform_options(workspace)
        rendered = tm.ok(
            u.Infra.pyproject_conform(
                source,
                workspace=workspace,
                required_dev_dependencies=(),
                uv_resolution=self._toolchain_resolution(),
                options=options,
            )
        )
        tm.that(
            set(u.Tests.toml_strings_at(rendered, "dependency-groups", "dev")),
            eq=expected,
        )
        repeated = tm.ok(
            u.Infra.pyproject_conform(
                rendered,
                workspace=workspace,
                required_dev_dependencies=(),
                uv_resolution=self._toolchain_resolution(),
                options=options,
            )
        )
        tm.that(repeated, eq=rendered, msg=f"first={rendered!r}\nsecond={repeated!r}")

    @staticmethod
    def test_overlay_keeps_an_authored_direct_reference() -> None:
        """The overlay knows no topology, so a direct reference survives it.

        Only the conform step, which knows the workspace, may replace a member
        reference by its name; a standalone consumer keeps its Git source.
        """
        requirement = (
            "flext-fixture @ git+https://example.invalid/flext-fixture.git@line"
        )
        source = (
            '[project]\nname = "consumer"\nversion = "1.0.0"\n'
            f'dependencies = ["{requirement}"]\n'
        )
        merged = tm.ok(u.Infra.overlay_preserved(source, source))
        tm.that(
            u.Tests.toml_strings_at(merged, "project", "dependencies"),
            eq=(requirement,),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "group", ["dev", "codegen"]
    )
    def test_overlay_keeps_authored_requirements_after_derived_slots(
        self,
        group: str,
    ) -> None:
        """Moving a CUSTOM value cannot transfer another item's generated tag."""
        requirement = "fixture-kept @ git+https://example.invalid/fixture-kept.git@line"
        header = (
            '[project]\nname = "workspace"\nversion = "1.0.0"\n[dependency-groups]\n'
        )
        template = f"{header}{group} = []\n"
        source = (
            f"{header}{group} = [\n"
            '    "hypothesis>=6",\n'
            '    "derived-old>=1", # flext: derived member environment\n'
            f'    "{requirement}",\n'
            "]\n"
        )
        expected = {"hypothesis>=6", requirement}
        merged = tm.ok(u.Infra.overlay_preserved(template, source))
        workspace = self._workspace()
        conformed = self._conform(merged, workspace=workspace)
        tm.that(
            set(u.Tests.toml_strings_at(conformed, "dependency-groups", group)),
            eq=expected,
        )
        repeated = tm.ok(u.Infra.overlay_preserved(template, conformed))
        tm.that(
            set(u.Tests.toml_strings_at(repeated, "dependency-groups", group)),
            eq=expected,
        )
        tm.that(self._conform(repeated, workspace=workspace), eq=conformed)

    def test_overlay_preserves_custom_values_and_rederives_owned_members(
        self,
        tmp_path: Path,
    ) -> None:
        """The real overlay consumes ownership comments before the next render."""
        member = self._member_ref("acme-engine", "libraries/engine")
        path = tmp_path / member.path / c.PYPROJECT_FILENAME
        path.parent.mkdir(parents=True)
        path.write_text(
            f'[project]\nname = "{member.distribution}"\nversion = "1.0.0"\n',
            encoding="utf-8",
        )
        source = (
            '[project]\nname = "workspace"\nversion = "1.0.0"\n'
            '[dependency-groups]\ncodegen = ["build>=1"]\n'
            'dev = ["hypothesis>=6"]\n'
        )
        workspace = self._workspace(member)
        options = self._conform_options(workspace)
        first = tm.ok(
            u.Infra.pyproject_conform(
                source,
                workspace=workspace,
                required_dev_dependencies=(),
                uv_resolution=self._toolchain_resolution(),
                options=options,
            ),
        )
        merged = tm.ok(u.Infra.overlay_preserved(source, first))
        tm.that(
            u.Tests.toml_strings_at(merged, "dependency-groups", "dev"),
            eq=("hypothesis>=6",),
        )
        second = tm.ok(
            u.Infra.pyproject_conform(
                merged,
                workspace=workspace,
                required_dev_dependencies=(),
                uv_resolution=self._toolchain_resolution(),
                options=options,
            ),
        )
        republished = tm.ok(u.Infra.overlay_preserved(source, second))
        tm.that(
            republished,
            eq=merged,
            msg="\n".join(
                unified_diff(merged.splitlines(), republished.splitlines()),
            ),
        )
        # A later explicit CUSTOM duplicate does not inherit the owned marker.
        custom_member = self._inline_requirement(member)
        live = first.replace(
            "dev = [\n",
            f'dev = [\n    "{custom_member}",\n',
            1,
        )
        merged = tm.ok(u.Infra.overlay_preserved(source, live))
        tm.that(
            set(u.Tests.toml_strings_at(merged, "dependency-groups", "dev")),
            eq={"hypothesis>=6", custom_member},
        )

    def test_overlay_preserves_custom_codegen_and_rederives_member_groups(
        self,
        tmp_path: Path,
    ) -> None:
        """Template composition retains CUSTOM codegen additions and provenance."""
        member = self._member_ref("acme-engine", "libraries/engine")
        path = tmp_path / member.path / c.PYPROJECT_FILENAME
        path.parent.mkdir(parents=True)
        path.write_text(
            f'[project]\nname = "{member.distribution}"\nversion = "1.0.0"\n'
            '[dependency-groups]\ndev = ["hypothesis>=6"]\n',
            encoding="utf-8",
        )
        source = (
            '[project]\nname = "workspace"\nversion = "1.0.0"\n'
            '[dependency-groups]\ncodegen = ["build>=1"]\ndev = []\n'
        )
        template = (
            '[project]\nname = "workspace"\nversion = "1.0.0"\n'
            '[dependency-groups]\ncodegen = ["ruff>=1"]\ndev = []\n'
        )
        workspace = self._workspace(member)
        options = self._conform_options(workspace)
        initial = tm.ok(u.Infra.overlay_preserved(template, source))
        tm.that(
            set(u.Tests.toml_strings_at(initial, "dependency-groups", "codegen")),
            eq={"build>=1", "ruff>=1"},
        )
        first = tm.ok(
            u.Infra.pyproject_conform(
                initial,
                workspace=workspace,
                required_dev_dependencies=(),
                uv_resolution=self._toolchain_resolution(),
                options=options,
            ),
        )
        merged = tm.ok(u.Infra.overlay_preserved(template, first))
        tm.that(
            set(u.Tests.toml_strings_at(merged, "dependency-groups", "codegen")),
            eq={"build>=1", "ruff>=1"},
        )
        second = tm.ok(
            u.Infra.pyproject_conform(
                merged,
                workspace=workspace,
                required_dev_dependencies=(),
                uv_resolution=self._toolchain_resolution(),
                options=options,
            ),
        )
        republished = tm.ok(u.Infra.overlay_preserved(source, second))
        tm.that(
            republished,
            eq=merged,
            msg="\n".join(
                unified_diff(merged.splitlines(), republished.splitlines()),
            ),
        )

    def test_marked_same_value_outside_dev_preserves_custom_dev(self) -> None:
        """An ownership-looking comment in QA cannot own a DEV occurrence."""
        source = (
            '[project]\nname = "workspace"\nversion = "1.0.0"\n'
            '[dependency-groups]\ndev = ["hypothesis>=6"]\n'
            'qa = [\n    "hypothesis>=6", # flext: derived member environment\n]\n'
        )
        first = tm.ok(
            u.Infra.pyproject_conform(
                source,
                workspace=self._workspace(),
                required_dev_dependencies=(),
                uv_resolution=self._toolchain_resolution(),
            ),
        )
        tm.that(
            u.Tests.toml_strings_at(first, "dependency-groups", "dev"),
            eq=("hypothesis>=6",),
        )
        merged = tm.ok(u.Infra.overlay_preserved(source, source))
        tm.that(
            u.Tests.toml_strings_at(merged, "dependency-groups", "dev"),
            eq=("hypothesis>=6",),
        )
        tm.that(
            tm.ok(
                u.Infra.pyproject_conform(
                    first,
                    workspace=self._workspace(),
                    required_dev_dependencies=(),
                    uv_resolution=self._toolchain_resolution(),
                ),
            ),
            eq=first,
        )

    def test_full_line_comments_do_not_become_owned_dev_items(self) -> None:
        """Commented-out values and multiple hashes do not enter the item stream."""
        source = (
            '[project]\nname = "workspace"\nversion = "1.0.0"\n'
            "[dependency-groups]\ndev = [\n"
            '    # "hypothesis>=6", # flext: derived member environment\n'
            '    # "retired-generated>=1", # flext: derived member environment\n'
            '    "hypothesis>=6", # note # flext: derived member environment\n'
            "]\n"
        )
        first = tm.ok(
            u.Infra.pyproject_conform(
                source,
                workspace=self._workspace(),
                required_dev_dependencies=(),
                uv_resolution=self._toolchain_resolution(),
            ),
        )
        tm.that(
            u.Tests.toml_strings_at(first, "dependency-groups", "dev"),
            eq=("hypothesis>=6",),
        )
        merged = tm.ok(u.Infra.overlay_preserved(source, source))
        tm.that(
            u.Tests.toml_strings_at(merged, "dependency-groups", "dev"),
            eq=("hypothesis>=6",),
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "group", ["dev", "codegen"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "include_floor", [False, True]
    )
    def test_overlay_keeps_authored_trivia_beside_removed_derived_entries(
        cls,
        group: str,
        *,
        include_floor: bool,
    ) -> None:
        """Removing a derived slot retains adjacent authored comments and literals."""
        requirement = "fixture-kept @ git+https://example.invalid/fixture-kept.git@line"
        marker = "# Keep the documented compatibility floor"
        header = (
            '[project]\nname = "workspace"\nversion = "1.0.0"\n[dependency-groups]\n'
        )
        floors = ("new-floor>=1",) if include_floor else ()
        template = f"{header}{group} = {tm.ok(u.Cli.json_dumps(list(floors)))}\n"
        source = (
            f"{header}{group} = [\n"
            f"    'hypothesis>=6', {marker}\n"
            '    "derived-old>=1", # flext: derived member environment\n'
            f'    "{requirement}",\n'
            "]\n"
        )
        merged = tm.ok(u.Infra.overlay_preserved(template, source))
        overlay_floors = floors if group == "codegen" else ()
        tm.that(
            u.Tests.toml_strings_at(merged, "dependency-groups", group),
            eq=(*overlay_floors, "hypothesis>=6", requirement),
        )
        tm.that(merged, has="'hypothesis>=6'")
        groups = tm.not_none(
            u.Cli.toml_table_child(
                tm.not_none(u.Cli.toml_parse_text(merged)),
                c.Infra.DEPENDENCY_GROUPS,
            )
        )
        tm.that(
            u.Cli.toml_array_item_comments(groups, group),
            eq=(*("" for _ in overlay_floors), marker, ""),
        )
        repeated = tm.ok(u.Infra.overlay_preserved(template, merged))
        tm.that(repeated, eq=merged)
        if group == "dev":
            workspace = cls._workspace(role=cls._ROLE.STANDALONE)
            conformed = tm.ok(
                u.Infra.pyproject_conform(
                    merged,
                    workspace=workspace,
                    required_dev_dependencies=floors,
                    uv_resolution=cls._toolchain_resolution(),
                    options=cls._conform_options(workspace),
                )
            )
            tm.that(
                set(u.Tests.toml_strings_at(conformed, "dependency-groups", group)),
                eq={*floors, "hypothesis>=6", requirement},
            )
