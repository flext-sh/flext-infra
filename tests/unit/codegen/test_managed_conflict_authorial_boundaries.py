"""Public recovery boundaries for authored TOML beside managed sections.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import flext_infra
from tests import c, tm, u


class TestsFlextInfraManagedConflictAuthorialBoundaries:
    """Prove recovery cannot discard authored headers or hide invalid source."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "side", ["current", "incoming", "ancestor"]
    )
    def test_explicit_parent_header_remains_outside_the_declared_owner(
        side: str,
    ) -> None:
        """Every conflict alternative retains its own explicit native context."""
        spec = tm.ok(u.Infra.pyproject_managed_file())
        owned = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE)
        parent = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE[:-1])
        tm.that(u.Infra.toml_section_is_owned(owned, spec.conflict_sections), eq=True)
        tm.that(u.Infra.toml_section_is_owned(parent, spec.conflict_sections), eq=False)
        prefix = f"[{owned}]\n"
        suffix = 'authored = "keep"\n'
        alternatives = dict.fromkeys(
            ("current", "incoming", "ancestor"), 'scan_dirs = ["src"]\n'
        )
        alternatives[side] = f"[{parent}]\n"
        for value in alternatives.values():
            tm.that(
                u.Cli.toml_mapping_from_text(prefix + value + suffix),
                none=False,
            )
        result = u.Infra.recover_managed_toml(
            prefix
            + f"<<<<<<< HEAD\n{alternatives['current']}"
            + f"||||||| base\n{alternatives['ancestor']}"
            + f"=======\n{alternatives['incoming']}"
            + ">>>>>>> incoming\n"
            + suffix,
            conflict_sections=spec.conflict_sections,
        )
        tm.fail(result, has="outside owner-declared TOML sections")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "empty_side", ["current", "incoming"]
    )
    def test_empty_branch_keeps_legitimate_managed_removal(empty_side: str) -> None:
        """A genuinely empty branch does not declare or change a parent table."""
        spec = tm.ok(u.Infra.pyproject_managed_file())
        owned = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE)
        parent = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE[:-1])
        current = "" if empty_side == "current" else 'scan_dirs = ["src"]\n'
        incoming = "" if empty_side == "incoming" else 'scan_dirs = ["examples"]\n'
        suffix = f'[{parent}]\nauthored = "keep"\n'
        recovered = tm.ok(
            u.Infra.recover_managed_toml(
                f"[{owned}]\n"
                f"<<<<<<< HEAD\n{current}=======\n{incoming}>>>>>>> incoming\n"
                + suffix,
                conflict_sections=spec.conflict_sections,
            )
        )
        tm.that(recovered, eq=f"[{owned}]\n" + current + suffix)
        tm.that(u.Cli.toml_mapping_from_text(recovered), none=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("delimiter", "closed_in_comment"),
        [('"""', False), ("'''", False), ('"', True), ("'", True)],
        ids=("basic-multiline", "literal-multiline", "basic-line", "literal-line"),
    )
    def test_invalid_managed_string_cannot_hide_an_authored_section(
        delimiter: str,
        *,
        closed_in_comment: bool,
    ) -> None:
        """An ambiguous boundary keeps the original native parser failure."""
        spec = tm.ok(u.Infra.pyproject_managed_file())
        owned = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE)
        parent = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE[:-1])
        tm.that(u.Infra.toml_section_is_owned(owned, spec.conflict_sections), eq=True)
        tm.that(u.Infra.toml_section_is_owned(parent, spec.conflict_sections), eq=False)
        other = "'" if delimiter.startswith('"') else '"'
        closing = f" # {delimiter}" if closed_in_comment else ""
        source = (
            f"[{owned}]\nvalue = {delimiter}unterminated\n"
            f"[{parent}]\n"
            f"authored = {other}keep{other}{closing}\n"
        )
        expected = u.Cli.toml_mapping_from_text_result(source)
        tm.fail(expected)
        result = u.Infra.pyproject_regeneration_source(source)
        tm.fail(result)
        tm.that(result.error, eq=expected.error)
        tm.that(result.exception, none=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_valid_managed_array_preserves_an_embedded_header_lookalike() -> None:
        """A native nested array cannot change the surrounding table ownership."""
        spec = tm.ok(u.Infra.pyproject_managed_file())
        owned = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE)
        parent = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE[:-1])
        tm.that(u.Infra.toml_section_is_owned(owned, spec.conflict_sections), eq=True)
        tm.that(u.Infra.toml_section_is_owned(parent, spec.conflict_sections), eq=False)
        authored = (
            f"[{parent}]\n"
            "  # Authored explanation.\n"
            'authored = "keep"  # Keep spacing.\n'
        )
        source = f'[{owned}]\nvalues = [\n["tool.uv.sources"]\n]\n' + authored
        tm.that(u.Cli.toml_mapping_from_text(source), none=False)
        recovered = tm.ok(u.Infra.pyproject_regeneration_source(source))
        tm.that(recovered, eq=authored)
        tm.that(u.Cli.toml_mapping_from_text(recovered), none=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_incomplete_managed_array_retains_the_original_native_failure() -> None:
        """An unfinished value cannot prove that an apparent header starts a table."""
        spec = tm.ok(u.Infra.pyproject_managed_file())
        owned = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE)
        parent = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE[:-1])
        tm.that(u.Infra.toml_section_is_owned(owned, spec.conflict_sections), eq=True)
        tm.that(u.Infra.toml_section_is_owned(parent, spec.conflict_sections), eq=False)
        source = f'[{owned}]\nvalues = [\n[{parent}]\nauthored = "keep"\n'
        expected = u.Cli.toml_mapping_from_text_result(source)
        tm.fail(expected)
        result = u.Infra.pyproject_regeneration_source(source)
        tm.fail(result)
        tm.that(result.error, eq=expected.error)
        tm.that(result.exception, none=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_regeneration_preserves_authored_temporal_values() -> None:
        """Native TOML dates and times stay outside the JSON projection contract."""
        spec = tm.ok(u.Infra.pyproject_managed_file())
        owned = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE)
        parent = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE[:-1])
        tm.that(u.Infra.toml_section_is_owned(owned, spec.conflict_sections), eq=True)
        tm.that(u.Infra.toml_section_is_owned(parent, spec.conflict_sections), eq=False)
        authored = (
            f"[{parent}]\n"
            "datetime = 2026-12-06T12:34:56-03:00  # Preserve the offset.\n"
            "date = 2026-12-06\n"
            "time = 12:34:56.123\n"
        )
        source = f'[{owned}]\nscan_dirs = ["src"]\n' + authored
        tm.that(u.Cli.toml_parse_text(source), none=False)
        tm.that(tm.ok(u.Infra.pyproject_regeneration_source(source)), eq=authored)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "temporal_side", ["current", "incoming", "ancestor"]
    )
    def test_conflict_recovery_accepts_native_temporal_values(
        temporal_side: str,
    ) -> None:
        """Every conflict side retains native TOML values without a JSON projection."""
        spec = tm.ok(u.Infra.pyproject_managed_file())
        owned = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE)
        prefix = f"[{owned}]\n"
        alternatives = dict.fromkeys(
            ("current", "incoming", "ancestor"), 'stamp = "keep"\n'
        )
        alternatives[temporal_side] = "stamp = 2026-12-06\n"
        for value in alternatives.values():
            tm.that(u.Cli.toml_parse_text(prefix + value), none=False)
        recovered = tm.ok(
            u.Infra.recover_managed_toml(
                prefix
                + f"<<<<<<< HEAD\n{alternatives['current']}"
                + f"||||||| base\n{alternatives['ancestor']}"
                + f"=======\n{alternatives['incoming']}"
                + ">>>>>>> incoming\n",
                conflict_sections=spec.conflict_sections,
            )
        )
        tm.that(recovered, eq=prefix + alternatives["current"])
        tm.that(u.Cli.toml_parse_text(recovered), none=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "layout", ["inline", "aot", "fragmented"]
    )
    def test_conflict_recovery_reads_native_temporal_container_paths(
        layout: str,
    ) -> None:
        """Read inline, array and fragmented tables without converting their values."""
        spec = tm.ok(u.Infra.pyproject_managed_file())
        owned = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE)
        prefix = f"[{owned}]\n"
        current = 'stamp = "current"\n'
        incoming = {
            "inline": (
                'settings = { stamp = 2026-12-06, nested = { label = "keep" } }\n'
            ),
            "aot": f"[[{owned}.rows]]\nstamp = 2026-12-06\n",
            "fragmented": (
                f"[{owned}.first]\nstamp = 2026-12-06\n"
                f"[{owned}.second]\nenabled = true\n"
                f'[{owned}.first.child]\nlabel = "keep"\n'
            ),
        }[layout]
        tm.that(u.Cli.toml_parse_text(prefix + incoming), none=False)
        recovered = tm.ok(
            u.Infra.recover_managed_toml(
                prefix
                + f"<<<<<<< HEAD\n{current}=======\n{incoming}>>>>>>> incoming\n",
                conflict_sections=spec.conflict_sections,
            )
        )
        tm.that(recovered, eq=prefix + current)
        tm.that(u.Cli.toml_parse_text(recovered), none=False)
