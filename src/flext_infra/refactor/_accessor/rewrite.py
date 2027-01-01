"""Origin-proven token rewriting for declared accessor migrations.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT.
"""

from __future__ import annotations

import io
from collections.abc import Mapping, MutableMapping, MutableSequence, Sequence
from operator import itemgetter
from tokenize import (
    COMMENT,
    DEDENT,
    INDENT,
    NAME,
    NEWLINE,
    NL,
    TokenInfo,
    generate_tokens,
)
from typing import TYPE_CHECKING, ClassVar

from flext_infra import m, p, u
from flext_infra.refactor._accessor import (
    FlextInfraRefactorAccessorExpression,
    FlextInfraRefactorAccessorOrigin,
    FlextInfraRefactorAccessorWarnings,
)

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraRefactorAccessorRewrite(
    FlextInfraRefactorAccessorExpression,
    FlextInfraRefactorAccessorWarnings,
):
    """Compose token renames, expression planning, and manual review detection."""

    _SKIPPED_ORIGIN_REASON: ClassVar[str] = (
        "Skipped homonym: resolves to {definition}; only {origin}-owned "
        "definitions are renamed automatically"
    )

    def _plan_accessor_rewrites(
        self,
        rope_project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        *,
        resolver: FlextInfraRefactorAccessorOrigin,
    ) -> Mapping[Path, tuple[str, Sequence[p.Infra.AccessorMigrationChange]]]:
        """Resolve all renames in the original view before binding any edits.

        Returns:
            Proposed sources and migration receipts by source path.

        """
        declared = self.migration_rules()
        renames = tuple(rule for rule in declared if rule.operation == "rename")
        planned = {
            path: self._rename_symbol_tokens(
                source, rules=renames, file_path=path, resolver=resolver
            )
            if u.Infra.resolve_resource_from_path(rope_project, path) is not None
            else (source, ())
            for path, source in sources.items()
        }
        expression_rules = tuple(
            rule for rule in declared if rule.operation == "normalize-field"
        )
        if not expression_rules:
            return planned
        for path, (source, changes) in planned.items():
            if u.Infra.resolve_resource_from_path(rope_project, path) is None:
                continue
            with u.Infra.workspace_planned_source_view(
                rope_project,
                {path: source},
            ) as candidate:
                updated_source, expression_changes = self._normalize_field_accessors(
                    candidate,
                    path,
                    source,
                    expression_rules,
                )
            planned[path] = (updated_source, (*changes, *expression_changes))
        return planned

    @classmethod
    def _rename_symbol_tokens(
        cls,
        source: str,
        *,
        rules: Sequence[p.Infra.AccessorMigrationRule],
        file_path: Path,
        resolver: FlextInfraRefactorAccessorOrigin,
    ) -> tuple[str, Sequence[p.Infra.AccessorMigrationChange]]:
        """Resolve every catalog occurrence against the unchanged Rope source.

        Returns:
            The proposed source and actual rename or review receipts.

        """
        token_changes: MutableSequence[p.Infra.AccessorMigrationChange] = []
        rewrite_ranges: MutableSequence[tuple[int, int, str]] = []
        rules_by_name = {rule.source_name: rule for rule in rules}
        skipped_by_definition: MutableMapping[tuple[str, str], int] = {}
        tokens = tuple(
            token
            for token in generate_tokens(io.StringIO(source).readline)
            if token.type not in {COMMENT, NL}
        )
        for index, token in enumerate(tokens):
            if token.type != NAME or token.string not in rules_by_name:
                continue
            rule = rules_by_name[token.string]
            line, column = token.start
            start = cls._offset_from_position(source, line, column)
            end = start + len(rule.source_name)
            definition = resolver.occurrence_origin(
                file_path, start, name=rule.source_name
            )
            if definition is None or not resolver.within_origin(
                definition,
                origin=rule.origin,
            ):
                skipped_by_definition.setdefault(
                    (rule.source_name, definition or "an unresolved module"), line
                )
                continue
            rewrite_ranges.append((start, end, rule.replacement_name))
            change = m.Infra.AccessorMigrationChange(
                file=str(file_path),
                line=line,
                original_name=rule.source_name,
                replacement_name=rule.replacement_name,
                automated=True,
                reason=rule.reason,
            )
            if cls._binds_or_reads_scope(tokens, index):
                resolver.reserve_name(
                    change, start, declares=tokens[index - 1].string == "def"
                )
            token_changes.append(change)
        for (source_name, definition), first_line in sorted(
            skipped_by_definition.items(),
            key=itemgetter(1),
        ):
            rule = rules_by_name[source_name]
            token_changes.append(
                m.Infra.AccessorMigrationChange(
                    file=str(file_path),
                    line=first_line,
                    original_name=rule.source_name,
                    replacement_name="",
                    automated=False,
                    reason=cls._SKIPPED_ORIGIN_REASON.format(
                        definition=definition,
                        origin=rule.origin,
                    ),
                ),
            )
        if not rewrite_ranges:
            return source, tuple(token_changes)
        updated_source = source
        for start, end, replacement in sorted(
            rewrite_ranges,
            key=itemgetter(0),
            reverse=True,
        ):
            updated_source = updated_source[:start] + replacement + updated_source[end:]
        return updated_source, tuple(token_changes)

    @staticmethod
    def _binds_or_reads_scope(tokens: Sequence[TokenInfo], index: int) -> bool:
        """Tell whether a name belongs to a scope.

        An attribute belongs to its receiver, and ``import old as new`` binds
        only the alias.

        Returns:
            Whether renaming the token changes a name of the scopes around it.

        """
        if tokens[index - 1].string == ".":
            return False
        if tokens[index + 1].string != "as":
            return True
        first = index
        while first and tokens[first - 1].type not in {NEWLINE, INDENT, DEDENT}:
            first -= 1
        return tokens[first].string not in {"from", "import"}

    @staticmethod
    def _offset_from_position(source: str, line: int, column: int) -> int:
        """Resolve a token's character offset.

        Returns:
            The source offset corresponding to the token position.

        """
        source_lines = source.splitlines(keepends=True)
        line_offset = sum(len(item) for item in source_lines[: line - 1])
        return line_offset + column


__all__: list[str] = ["FlextInfraRefactorAccessorRewrite"]
