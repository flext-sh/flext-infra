"""Source-level Rope rewrite helpers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import MutableSequence, Sequence
from difflib import SequenceMatcher
from operator import itemgetter
from pathlib import Path

from flext_infra import c, m, p, t
from flext_infra._utilities import FlextInfraUtilitiesProjectManagedArtifacts
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeRuntimeBase,
)


class FlextInfraUtilitiesRopeSource(FlextInfraUtilitiesRopeRuntimeBase):
    """Text-oriented helpers shared by Rope-backed refactors."""

    @staticmethod
    def source_content_rewrites(
        original: str,
        updated: str,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Bound character comparisons to lines that changed.

        Returns:
            Ordered edits that turn the original source into the updated source.

        """
        before = original.splitlines(keepends=True)
        after = updated.splitlines(keepends=True)
        offsets = [0]
        for line in before:
            offsets.append(offsets[-1] + len(line))
        updated_offsets = [0]
        for line in after:
            updated_offsets.append(updated_offsets[-1] + len(line))
        rewrites: list[p.Infra.SourceRewrite] = []
        for kind, first, last, updated_first, updated_last in SequenceMatcher(
            a=before, b=after, autojunk=False
        ).get_opcodes():
            if kind == "equal":
                continue
            base, new_base = offsets[first], updated_offsets[updated_first]
            old_block = original[base : offsets[last]]
            new_block = updated[new_base : updated_offsets[updated_last]]
            rewrites.extend(
                m.Infra.SourceRewrite(
                    start=base + start,
                    end=base + end,
                    text=new_block[updated_start:updated_end],
                )
                for inner, start, end, updated_start, updated_end in SequenceMatcher(
                    a=old_block, b=new_block, autojunk=False
                ).get_opcodes()
                if inner != "equal"
            )
        return tuple(rewrites)

    @staticmethod
    def find_import_insert_position(
        lines: Sequence[str],
        path: Path,
        *,
        past_existing: bool = True,
    ) -> int:
        """Return the module-level line index where an import may be inserted.

        The position is derived from parsed statements rather than scanned
        lines. A line scan cannot see that a match belongs to a continuation or
        to an indented suite, so it returned positions inside a parenthesized
        import list and inside ``if TYPE_CHECKING:``; inserting a column-zero
        statement at either point produced a file that no longer parses.

        Only top-level imports move the position. ``past_existing`` places it
        after the last of them; otherwise it lands after the module docstring
        and the ``__future__`` imports, before the first regular import.

        A module whose first statement is neither a docstring nor an import
        pins the position just above that statement: returning 0 would insert
        above comment-only header lines (shebang, encoding) and corrupt them.

        The line always begins a statement, decorators included. An import that
        shares its line with the next statement therefore stays below the
        position.

        ``lines`` may or may not carry trailing newlines (callers feed both
        ``splitlines()`` and ``splitlines(keepends=True)``), so separators are
        normalized here: a ``"".join`` collapse would hand ``ast.parse`` one
        broken line.

        Returns:
            The module-level line index where an import may be inserted.

        Raises:
            ValueError: If the docstring or a ``__future__`` import shares its
                line with the next statement; the message names ``path`` and line.

        """
        source = "\n".join(line.removesuffix("\n") for line in lines)
        body = ast.parse(source, filename=str(path)).body
        leading = pinned = int(ast.get_docstring(ast.Module(body, [])) is not None)
        for statement in body[pinned:]:
            if (
                isinstance(statement, ast.ImportFrom)
                and statement.module == "__future__"
            ):
                pinned = leading = leading + 1
            elif past_existing and isinstance(statement, c.Infra.AST_IMPORT_TYPES):
                leading += 1
            else:
                break
        ends = [0, *(statement.end_lineno or 0 for statement in body[:leading])]
        for position in range(leading, pinned - 1, -1):
            end = ends[position]
            if position == len(body):
                return end
            start = body[position].lineno
            decorators = getattr(body[position], "decorator_list", ())
            if decorators:
                start = decorators[0].lineno
                while not lines[start - 1].lstrip(" \t\f").startswith("@"):
                    start -= 1
            if not position:
                return start - 1
            # A backslash that ends a comment continues nothing.
            tail = lines[end - 1].encode()[body[position - 1].end_col_offset :]
            if end < start and not tail.partition(b"#")[0].rstrip().endswith(b"\\"):
                return end
        msg = f"{path}:{ends[pinned]}: no line can hold a new import"
        raise ValueError(msg)

    @staticmethod
    def parse_import_names(names_str: str) -> t.StrPairSequence:
        """Parse ``A, B as C`` into ``[(name, bound), ...]``.

        Returns:
            The resulting ``t.StrPairSequence``.

        """
        result: MutableSequence[tuple[str, str]] = []
        for part in names_str.split(","):
            candidate = part.strip().rstrip("\\").strip()
            if not candidate or candidate.startswith(("(", ")")):
                continue
            if " as " in candidate:
                name, alias = candidate.split(" as ", 1)
                result.append((name.strip(), alias.strip()))
                continue
            result.append((candidate, candidate))
        return result

    @staticmethod
    def rewrite_source_at_offsets(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeFile,
        changes: Sequence[tuple[int, int, str]],
        *,
        apply: bool = True,
    ) -> str:
        """Apply offset-based edits (start, end, replacement) to source.

        Returns:
            The resulting ``str``.

        Raises:
            TypeError: If the resource is not a Rope file resource.

        """
        if not FlextInfraUtilitiesRopeRuntime.file_resource(resource):
            msg = f"expected a Rope file resource: {resource.path}"
            raise TypeError(msg)
        source: str = resource.read()
        for start, end, replacement in sorted(changes, key=itemgetter(0), reverse=True):
            source = source[:start] + replacement + source[end:]
        if apply and source != resource.read():
            FlextInfraUtilitiesProjectManagedArtifacts.contained_write_targets(
                Path(rope_project.root.real_path), (Path(resource.real_path),)
            )
            resource.write(source)
        return source


__all__: list[str] = ["FlextInfraUtilitiesRopeSource"]
