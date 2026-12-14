"""Behavioral contracts for collecting moved runtime alias imports.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import flext_infra
from tests import c, m, p, tm, u


class TestsFlextInfraRuntimeAliasImports:
    """Preserve bound aliases while separating whitespace and comments."""

    SCENARIO = "runtime-alias-imports"

    @classmethod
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
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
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
        case: str,
    ) -> None:
        """Existing bindings prevent duplicate imports; comments bind nothing."""
        target_source, blocks, expected = cls._scenario_inputs(fixture_tree, case)
        imports = u.Infra.collect_missing_runtime_alias_imports(
            target_source=target_source,
            blocks=blocks,
        )

        tm.that(tuple(imports), eq=expected)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_long_whitespace_preserves_each_imported_alias(
        cls,
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """Whitespace before another alias or a comment preserves both names."""
        target_source, blocks, expected = cls._scenario_inputs(
            fixture_tree,
            "long-whitespace",
        )
        tm.that(target_source.count(" " * 1_048_576), eq=2)

        imports = u.Infra.collect_missing_runtime_alias_imports(
            target_source=target_source,
            blocks=blocks,
        )

        tm.that(tuple(imports), eq=expected)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_blank_lines_before_unrelated_source_preserve_missing_alias(
        cls,
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """Empty lines cannot absorb the later unrelated statement."""
        target_source, blocks, expected = cls._scenario_inputs(
            fixture_tree,
            "leading-blank-lines",
        )
        tm.that(
            len(target_source) - len(target_source.lstrip("\n")),
            eq=1_048_576,
        )

        imports = u.Infra.collect_missing_runtime_alias_imports(
            target_source=target_source,
            blocks=blocks,
        )

        tm.that(tuple(imports), eq=expected)
