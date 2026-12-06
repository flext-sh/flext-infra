"""Behavioral contracts for collecting moved runtime alias imports.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from tests import c, tm, u


class TestsFlextInfraRuntimeAliasImports:
    """Preserve bound aliases while separating whitespace and comments."""

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("target_source", "expected"),
        [
            ("from flext_infra import m\n", ()),
            ("from flext_infra import m  # runtime alias\n", ()),
            ("from flext_infra import FlextInfraModels as m\n", ()),
            ("from flext_infra import m\t # runtime alias\r\n", ()),
            ("if True:\n    from flext_infra import m\n", ()),
            ("from flext_infra import (\n    m,\n)\n", ()),
            (
                "from flext_infra import t  # m is still missing\n",
                (f"from {c.Infra.PKG_CORE_UNDERSCORE} import m",),
            ),
        ],
    )
    def test_bound_aliases_and_comments(
        target_source: str,
        expected: tuple[str, ...],
    ) -> None:
        """Existing bindings prevent duplicate imports; comments bind nothing."""
        imports = u.Infra.collect_missing_runtime_alias_imports(
            target_source=target_source,
            blocks=("type Alias = m.Infra.CodegenFilePlan",),
        )

        tm.that(tuple(imports), eq=expected)

    @staticmethod
    def test_long_whitespace_preserves_each_imported_alias() -> None:
        """Whitespace before another alias or a comment preserves both names."""
        padding = " " * 1_048_576
        target_source = (
            f"from flext_infra import t,{padding}m{padding}# runtime aliases\n"
        )

        imports = u.Infra.collect_missing_runtime_alias_imports(
            target_source=target_source,
            blocks=("type Alias = tuple[m.Infra.CodegenFilePlan, t.Infra.StrSet]",),
        )

        tm.that(tuple(imports), eq=())

    @staticmethod
    def test_blank_lines_before_unrelated_source_preserve_missing_alias() -> None:
        """Empty lines cannot absorb the later unrelated statement."""
        target_source = "\n" * 1_048_576 + "value = 1\nfrom flext_infra import t\n"

        imports = u.Infra.collect_missing_runtime_alias_imports(
            target_source=target_source,
            blocks=("type Alias = m.Infra.CodegenFilePlan",),
        )

        tm.that(
            tuple(imports),
            eq=(f"from {c.Infra.PKG_CORE_UNDERSCORE} import m",),
        )
