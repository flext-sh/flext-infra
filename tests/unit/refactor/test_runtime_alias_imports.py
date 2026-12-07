"""Behavioral contracts for collecting moved runtime alias imports.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import c, m, p, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraRuntimeAliasImports:
    """Preserve bound aliases while separating whitespace and comments."""

    SCENARIO = "runtime-alias-imports"

    @classmethod
    def _scenario_sources(
        cls,
        fixture_tree: p.Tests.FixtureTree,
        tmp_path: Path,
        case: str,
        block: str,
    ) -> tuple[Path, str, str]:
        """Read target code and moved declarations from governed fixtures.

        Returns:
            The fixture root, target source and moved declaration source.

        """
        fixtures = fixture_tree(cls.SCENARIO, destination=tmp_path / "scenarios")
        return (
            fixtures,
            (fixtures / case / "target.py").read_text(encoding=c.DEFAULT_ENCODING),
            (fixtures / "blocks" / block).read_text(encoding=c.DEFAULT_ENCODING),
        )

    @staticmethod
    def _expected_model_import(fixtures: Path) -> tuple[str, ...]:
        """Render the expected import using the production package-name owner.

        Returns:
            Expected import lines from the physical template.

        """
        expected = tm.ok(
            u.Cli.template_render(
                fixtures / "expected_model_import.py.j2",
                m.Metadata(metadata_value=c.Infra.PKG_CORE_UNDERSCORE),
            ),
        )
        return tuple(expected.splitlines())

    @classmethod
    @c.Tests.MARK.parametrize(
        ("case", "missing_model"),
        [
            ("plain", False),
            ("comment", False),
            ("alias", False),
            ("crlf-comment", False),
            ("indented", False),
            ("parenthesized", False),
            ("missing-model", True),
        ],
    def _scenario_inputs(
        cls,
        fixture_tree: p.Tests.FixtureTree,
        case: str,
    ) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
        """Read physical inputs and render expected imports from their owner.

        Returns:
            The source, moved blocks and expected imports with original whitespace.

        """
        scenario = fixture_tree(f"{cls.SCENARIO}/{case}")
        return (
            (scenario / "source.py").read_bytes().decode(c.DEFAULT_ENCODING),
            ((scenario / "block.py").read_bytes().decode(c.DEFAULT_ENCODING),),
            tuple(
                tm.ok(
                    u.Cli.template_render(
                        scenario / "expected_imports.py.j2",
                        m.Metadata(metadata_value=c.Infra.PKG_CORE_UNDERSCORE),
                    ),
                ).splitlines()
            ),
        )

    @classmethod
    @c.Tests.MARK.parametrize(
        "case",
        (
            "bound-alias",
            "bound-alias-comment",
            "renamed-alias",
            "tab-comment-crlf",
            "nested-import",
            "parenthesized-import",
            "parenthesized-comment-bound-alias",
            "parenthesized-comment-missing-alias",
            "comment-only-missing-alias",
        ),
    )
    def test_bound_aliases_and_comments(
        cls,
        fixture_tree: p.Tests.FixtureTree,
        tmp_path: Path,
        case: str,
        *,
        missing_model: bool,
    ) -> None:
        """Existing bindings prevent duplicate imports; comments bind nothing."""
        fixtures, target_source, block = cls._scenario_sources(
            fixture_tree, tmp_path, case, "model_alias.py"
        )
        if case == "crlf-comment":
            target_source = target_source.replace("\n", "\r\n")
        imports = u.Infra.collect_missing_runtime_alias_imports(
            target_source=target_source,
            blocks=(block,),
        )
        expected = cls._expected_model_import(fixtures) if missing_model else ()

        tm.that(tuple(imports), eq=expected)

    @classmethod
    def test_long_whitespace_preserves_each_imported_alias(
        cls, fixture_tree: p.Tests.FixtureTree, tmp_path: Path
    ) -> None:
        """Whitespace before another alias or a comment preserves both names."""
        _, target_source, block = cls._scenario_sources(
            fixture_tree, tmp_path, "long-whitespace", "model_and_typing_alias.py"
        )
        imports = u.Infra.collect_missing_runtime_alias_imports(
            target_source=target_source,
            blocks=(block,),
        )

        tm.that(tuple(imports), eq=())

    @classmethod
    def test_blank_lines_before_unrelated_source_preserve_missing_alias(
        cls, fixture_tree: p.Tests.FixtureTree, tmp_path: Path
    ) -> None:
        """Empty lines cannot absorb the later unrelated statement."""
        fixtures, target_source, block = cls._scenario_sources(
            fixture_tree, tmp_path, "blank-lines", "model_alias.py"
        )
        imports = u.Infra.collect_missing_runtime_alias_imports(
            target_source=target_source,
            blocks=(block,),
        )

        tm.that(tuple(imports), eq=cls._expected_model_import(fixtures))
