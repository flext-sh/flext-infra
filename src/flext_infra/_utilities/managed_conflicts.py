"""Owner-declared managed document conflict recovery utilities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import _utilities, c

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraUtilitiesManagedConflicts:
    """Recover only merge blocks authorized by the document owner."""

    @staticmethod
    @lru_cache(maxsize=c.Infra.CONTENT_CACHE_MAXSIZE)
    def _valid_toml(content: str) -> bool:
        """Memoize validity by document bytes without retaining mutable parse results.

        Returns:
            Whether the exact content is valid TOML.

        """
        return u.Cli.toml_parse_text(content) is not None

    @staticmethod
    def _toml_string_end(line: str, index: int, quote: str) -> int:
        """Locate the end of a closing TOML string delimiter, with its extra quotes.

        Returns:
            The index just past the delimiter.

        """
        length = len(quote)
        if length == c.Infra.TOML_MULTILINE_QUOTE_LENGTH:
            while line.startswith(quote[0], index + length):
                length += 1
        return index + length

    @staticmethod
    def _toml_open(quote: str | None, depth: int) -> bool:
        """Tell whether a string, array or inline table is still open.

        Returns:
            True when the unit read so far cannot be a complete assignment.

        """
        return quote is not None or depth > 0

    @classmethod
    def _toml_scan_line(
        cls,
        line: str,
        quote: str | None,
        depth: int,
    ) -> tuple[str | None, int]:
        """Track TOML strings and bracket depth so headers inside strings stay data.

        Returns:
            The delimiter of an open string (or None) and the open array or
            inline-table depth, which tell a unit is complete without reparsing.

        """
        index = 0
        while index < len(line):
            character = line[index]
            if quote is None:
                if character == "#":
                    break
                if character in {"'", '"'}:
                    quote = (
                        character * c.Infra.TOML_MULTILINE_QUOTE_LENGTH
                        if line.startswith(
                            character * c.Infra.TOML_MULTILINE_QUOTE_LENGTH,
                            index,
                        )
                        else character
                    )
                    index += len(quote)
                    continue
                if character in "[{":
                    depth += 1
                elif character in "]}":
                    depth -= 1
            elif quote.startswith('"') and character == "\\":
                index += 2
                continue
            elif line.startswith(quote, index):
                index = cls._toml_string_end(line, index, quote)
                quote = None
                continue
            index += 1
        return quote, depth

    @classmethod
    def _toml_quote_after_line(cls, line: str, quote: str | None) -> str | None:
        """Track TOML strings so apparent headers inside strings remain data.

        Returns:
            The delimiter of an open string, or None outside a string.

        """
        return cls._toml_scan_line(line, quote, 0)[0]

    @classmethod
    def _toml_paths(
        cls,
        payload: Mapping[str, t.Cli.TomlRuntimeSource],
        prefix: tuple[str, ...] = (),
    ) -> tuple[tuple[str, ...], ...]:
        """Read semantic key paths already decoded by the native TOML parser.

        Returns:
            The semantic key paths retained by the native document.

        """
        paths: list[tuple[str, ...]] = []
        for key, value in payload.items():
            path = (*prefix, key)
            if isinstance(value, Mapping) and value:
                paths.extend(cls._toml_paths(value, path))
            elif isinstance(value, list) and value:
                for item in value:
                    if isinstance(item, Mapping) and item:
                        paths.extend(cls._toml_paths(item, path))
                    else:
                        paths.append(path)
            else:
                paths.append(path)
        return tuple(paths)

    @classmethod
    def _header_path(cls, line: str) -> flext_infra.p.Result[tuple[str, ...]]:
        """Decode a complete native table/AoT header without a parallel grammar.

        Returns:
            The native table path, no path for other lines, or the parse failure.

        """
        if not line.lstrip().startswith("["):
            return flext_infra.r[tuple[str, ...]].ok(())
        parsed = u.Cli.toml_read_document(Path(c.PYPROJECT_FILENAME), source=line)
        if parsed.failure:
            return flext_infra.r[tuple[str, ...]].from_failure(parsed)
        paths = cls._toml_paths(parsed.value)
        if len(paths) != 1:
            return flext_infra.r[tuple[str, ...]].fail(
                "TOML header has no unique table path"
            )
        return flext_infra.r[tuple[str, ...]].ok(paths[0])

    @classmethod
    def _section_path(cls, section: str) -> tuple[str, ...] | None:
        """Decode a declared source section without splitting quoted native keys.

        Returns:
            The native section path, or None when the section cannot be parsed.

        """
        if not section:
            return ()
        parsed = cls._header_path(f"[{section}]\n")
        return None if parsed.failure else parsed.value

    @staticmethod
    def _paths_are_owned(
        paths: Sequence[tuple[str, ...]],
        owned: Sequence[str],
    ) -> bool:
        """Compare native key segments with the catalog's declared dotted paths.

        Returns:
            Whether every native path belongs to a declared owner.

        """
        declared = tuple(tuple(item.split(".")) for item in owned)
        return all(
            any(path[: len(owner)] == owner for owner in declared) for path in paths
        )

    @classmethod
    def _assignment_paths(
        cls,
        source: str,
        section: tuple[str, tuple[str, ...]],
    ) -> flext_infra.p.Result[tuple[tuple[str, ...], ...]]:
        """Keep value paths and explicit headers of a complete native unit.

        Returns:
            The assignment and explicit header paths, or the native parse failure.

        """
        prefix = f"{section[0]}\n" if section[0] else ""
        parsed = u.Cli.toml_read_document(
            Path(c.PYPROJECT_FILENAME), source=prefix + source
        )
        if parsed.failure:
            return flext_infra.r[tuple[tuple[str, ...], ...]].from_failure(parsed)
        paths = [path for path in cls._toml_paths(parsed.value) if path != section[1]]
        quote: str | None = None
        depth = 0
        open_unit = False
        for line in source.splitlines(keepends=True):
            if not open_unit and quote is None:
                header = cls._header_path(line)
                if header.failure:
                    return flext_infra.r[tuple[tuple[str, ...], ...]].from_failure(
                        header
                    )
                if header.value:
                    paths.append(header.value)
                    continue
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
            quote, depth = cls._toml_scan_line(line, quote, depth)
            open_unit = cls._toml_open(quote, depth)
        return flext_infra.r[tuple[tuple[str, ...], ...]].ok(tuple(paths))

    @classmethod
    def _complete_paths(
        cls,
        source: str,
        section: tuple[str, tuple[str, ...]],
        state: tuple[str | None, int],
    ) -> flext_infra.p.Result[tuple[tuple[str, ...], ...]]:
        """Parse a pending unit only once its strings and brackets are closed.

        Returns:
            The unit paths, or a failure while the unit is still open or invalid.

        """
        if cls._toml_open(*state):
            return flext_infra.r[tuple[tuple[str, ...], ...]].fail(
                "TOML unit is still open"
            )
        return cls._assignment_paths(source, section)

    @classmethod
    def pyproject_regeneration_source(cls, source: str) -> flext_infra.p.Result[str]:
        """Keep custom TOML while declared tool paths regenerate from their owner.

        The result contains recovered source bytes. Consumers validate the
        retained document before use.

        Returns:
            Custom source bytes, or the native parsing/ownership failure.

        """
        spec = cls.pyproject_managed_file()
        if spec.failure:
            return flext_infra.r[str].from_failure(spec)
        owned = tuple(f"tool.{name}" for name in spec.value.managed_tool_tables)
        preserved: list[str] = []
        pending: list[str] = []
        section: tuple[str, tuple[str, ...]] = ("", ())
        managed = False
        quote: str | None = None
        depth = 0
        for line in source.splitlines(keepends=True):
            header = (
                cls._header_path(line)
                if not pending
                else flext_infra.r[tuple[str, ...]].ok(())
            )
            if header.failure:
                return flext_infra.r[str].from_failure(header)
            if header.value:
                section = (line.rstrip("\r\n"), header.value)
                managed = cls._paths_are_owned((header.value,), owned)
            if header.value or (
                not pending and (not line.strip() or line.lstrip().startswith("#"))
            ):
                if not managed:
                    preserved.append(line)
                continue
            pending.append(line)
            quote, depth = cls._toml_scan_line(line, quote, depth)
            parsed = cls._complete_paths("".join(pending), section, (quote, depth))
            if parsed.failure:
                continue
            if not managed and not cls._paths_are_owned(parsed.value, owned):
                preserved.extend(pending)
            pending.clear()
        if pending:
            preserved.extend(pending if not managed else ())
            return u.Cli.toml_mapping_from_text_result(source).map(
                lambda _payload: "".join(preserved),
            )
        return flext_infra.r[str].ok("".join(preserved))

    @classmethod
    def recover_managed_assignments(
        cls,
        content: str,
        *,
        conflict_sections: Sequence[str],
    ) -> flext_infra.p.Result[str]:
        """Recover identical generated assignments without choosing between values.

        Returns:
            Original custom bytes and deduplicated generated assignments.

        """
        if cls._valid_toml(content):
            return flext_infra.r[str].ok(content)
        recovered: list[str] = []
        pending: list[str] = []
        assignments: MutableMapping[tuple[tuple[str, ...], ...], str] = {}
        section: tuple[str, tuple[str, ...]] = ("", ())
        quote: str | None = None
        depth = 0
        for line in content.splitlines(keepends=True):
            header = (
                cls._header_path(line)
                if not pending and quote is None
                else flext_infra.r[tuple[str, ...]].ok(())
            )
            if header.failure:
                return flext_infra.r[str].from_failure(header)
            if header.value:
                section = (line.rstrip("\r\n"), header.value)
                assignments.clear()
                recovered.append(line)
                continue
            if not pending and (not line.strip() or line.lstrip().startswith("#")):
                recovered.append(line)
                continue
            pending.append(line)
            quote, depth = cls._toml_scan_line(line, quote, depth)
            assignment = "".join(pending)
            parsed = cls._complete_paths(assignment, section, (quote, depth))
            if parsed.failure:
                continue
            if not cls._paths_are_owned(parsed.value, conflict_sections):
                recovered.extend(pending)
                pending.clear()
                continue
            previous = next(
                (
                    value
                    for seen, value in assignments.items()
                    if any(
                        path[: len(other)] == other or other[: len(path)] == path
                        for path in parsed.value
                        for other in seen
                    )
                ),
                None,
            )
            if previous is not None and previous != assignment:
                return flext_infra.r[str].fail(
                    "divergent managed TOML assignment in "
                    + u.Cli.toml_dot_path(*section[1]),
                )
            if previous is None:
                assignments[parsed.value] = assignment
                recovered.extend(pending)
            pending.clear()
        return cls._assignment_paths("".join(pending), section).map(
            lambda _paths: "".join((*recovered, *pending)),
        )

    @classmethod
    def toml_section_is_owned(cls, section: str, owned: Sequence[str]) -> bool:
        """True when the native source section is owned or a child of one.

        Returns:
            Whether every decoded key segment belongs to the declared owner.

        """
        path = cls._section_path(section)
        return path is not None and cls._paths_are_owned((path,), owned)

    @staticmethod
    def pyproject_managed_file() -> flext_infra.p.Result[
        flext_infra.p.Infra.ManagedFileSpec
    ]:
        """Return the pyproject ManagedFileSpec. Missing declaration is a bug.

        Returns:
            The pyproject ManagedFileSpec. Missing declaration is a bug.

        """
        for item in flext_infra.config.Infra.codegen.managed_file_specs:
            if item.path.as_posix() == c.PYPROJECT_FILENAME:
                return flext_infra.r[flext_infra.p.Infra.ManagedFileSpec].ok(item)
        return flext_infra.r[flext_infra.p.Infra.ManagedFileSpec].fail(
            f"codegen.yaml templates.entries must own {c.PYPROJECT_FILENAME}",
        )

    @classmethod
    def pyproject_section_markers(
        cls, section_header: str
    ) -> flext_infra.p.Result[Sequence[str]]:
        """Render CUSTOM/MANAGED comments from the pyproject ManagedFileSpec.

        Returns:
            The resulting ``p.Result[Sequence[str]]``.

        """
        spec_result = cls.pyproject_managed_file()
        if spec_result.failure:
            return flext_infra.r[Sequence[str]].from_failure(spec_result)
        spec = spec_result.value
        if not (section_header.startswith("[") and section_header.endswith("]")):
            return flext_infra.r[Sequence[str]].ok(())
        inner = section_header[1:-1]
        if inner == c.Infra.PROJECT:
            custom = ", ".join(spec.preserve_project_keys)
            managed = ", ".join(spec.overwrite_project_keys)
            markers = (
                *((f"# [CUSTOM] {custom}",) if custom else ()),
                *((f"# [MANAGED] {managed}",) if managed else ()),
            )
            return flext_infra.r[Sequence[str]].ok(markers)
        owned = next(
            (
                item
                for item in spec.conflict_sections
                if cls.toml_section_is_owned(inner, (item,))
            ),
            None,
        )
        if owned is not None:
            return flext_infra.r[Sequence[str]].ok((f"# [MANAGED] {owned}",))
        if inner.startswith("tool.") and not cls.toml_section_is_owned(
            inner,
            spec.conflict_sections,
        ):
            tool_table = ".".join(inner.split(".")[:2])
            return flext_infra.r[Sequence[str]].ok((f"# [CUSTOM] {tool_table}",))
        return flext_infra.r[Sequence[str]].ok(())

    @classmethod
    def recover_managed_toml(
        cls,
        content: str,
        *,
        conflict_sections: Sequence[str],
    ) -> flext_infra.p.Result[str]:
        """Choose current bytes only for complete, explicitly owned native units.

        Returns:
            Recovered bytes or the original native parsing/ownership failure.

        """
        if cls._valid_toml(content):
            return flext_infra.r[str].ok(content)
        while True:
            resolved = cls._recover_first_conflict(content, conflict_sections)
            if resolved.failure:
                return flext_infra.r[str].from_failure(resolved)
            content, changed = resolved.value
            if not changed:
                return cls.recover_managed_assignments(
                    content,
                    conflict_sections=conflict_sections,
                )

    @classmethod
    def _recover_first_conflict(
        cls,
        content: str,
        owned: Sequence[str],
    ) -> flext_infra.p.Result[tuple[str, bool]]:
        """Return source and progress for one actual block outside native strings."""
        lines = content.splitlines(keepends=True)
        recovered: list[str] = []
        pending: list[str] = []
        section: tuple[str, tuple[str, ...]] = ("", ())
        quote: str | None = None
        for index, line in enumerate(lines):
            control = (
                _utilities.FlextInfraUtilitiesBase.merge_conflict_control(line)
                if quote is None
                else None
            )
            if control is not None:
                if control != c.Infra.MergeConflictControl.CURRENT:
                    return flext_infra.r[tuple[str, bool]].fail(
                        "orphan TOML merge-control marker"
                    )
                resolved = cls._resolved_conflict_unit(
                    lines,
                    index,
                    pending,
                    section,
                    owned,
                )
                if resolved.failure:
                    return flext_infra.r[tuple[str, bool]].from_failure(resolved)
                current, following = resolved.value
                return flext_infra.r[tuple[str, bool]].ok((
                    "".join((*recovered, *current, *lines[following:])),
                    True,
                ))
            header = (
                cls._header_path(line)
                if not pending and quote is None
                else flext_infra.r[tuple[str, ...]].ok(())
            )
            if header.failure:
                return flext_infra.r[tuple[str, bool]].from_failure(header)
            if header.value:
                section = (line.rstrip("\r\n"), header.value)
                recovered.append(line)
                continue
            if not pending and (not line.strip() or line.lstrip().startswith("#")):
                recovered.append(line)
                continue
            pending.append(line)
            quote = cls._toml_quote_after_line(line, quote)
            if quote is None and u.Cli.toml_parse_text("".join(pending)) is not None:
                recovered.extend(pending)
                pending.clear()
        return flext_infra.r[tuple[str, bool]].ok((content, False))

    @classmethod
    def _resolved_conflict_unit(
        cls,
        lines: Sequence[str],
        index: int,
        prefix: Sequence[str],
        section: tuple[str, tuple[str, ...]],
        owned: Sequence[str],
    ) -> flext_infra.p.Result[tuple[list[str], int]]:
        """Validate every side with the shared prefix and suffix of its TOML unit.

        Returns:
            The current alternative and following index, or the causal failure.

        """
        alternatives = ["".join(prefix)]
        current = list(prefix)
        quote: str | None = None
        while True:
            control = (
                _utilities.FlextInfraUtilitiesBase.merge_conflict_control(lines[index])
                if quote is None
                else None
            )
            if control == c.Infra.MergeConflictControl.CURRENT:
                block = cls._resolved_conflict_block(lines, index + 1)
                if block.failure:
                    return flext_infra.r[tuple[list[str], int]].from_failure(block)
                sides, index = block.value
                if len(alternatives) == 1:
                    alternatives *= len(sides)
                if len(alternatives) != len(sides):
                    return flext_infra.r[tuple[list[str], int]].fail(
                        "TOML assignment mixes conflict blocks with and without "
                        "an ancestor",
                    )
                alternatives = [
                    start + "".join(side)
                    for start, side in zip(alternatives, sides, strict=True)
                ]
                current.extend(sides[0])
            elif control is not None:
                return flext_infra.r[tuple[list[str], int]].fail(
                    "orphan TOML merge-control marker",
                )
            else:
                alternatives = [start + lines[index] for start in alternatives]
                current.append(lines[index])
                quote = cls._toml_quote_after_line(lines[index], quote)
                index += 1
            parsed = tuple(
                cls._assignment_paths(alternative, section)
                for alternative in alternatives
            )
            if all(not item.failure for item in parsed):
                paths = tuple(path for item in parsed for path in item.value)
                if not cls._paths_are_owned(paths, owned) or (
                    not paths and not cls._paths_are_owned((section[1],), owned)
                ):
                    return flext_infra.r[tuple[list[str], int]].fail(
                        "merge conflict is outside owner-declared TOML sections: "
                        f"{u.Cli.toml_dot_path(*section[1]) or '<document-root>'}",
                    )
                return flext_infra.r[tuple[list[str], int]].ok((current, index))
            if index >= len(lines):
                return flext_infra.r[tuple[list[str], int]].from_failure(
                    next(item for item in parsed if item.failure),
                )

    @classmethod
    def _resolved_conflict_block(
        cls,
        lines: Sequence[str],
        index: int,
    ) -> flext_infra.p.Result[tuple[list[list[str]], int]]:
        """Keep all conflict alternatives, including the optional diff3 ancestor.

        Returns:
            All conflict sides and the following index, or a malformed-block failure.

        """
        sides: list[list[str]] = [[]]
        incoming = False
        quote: str | None = None
        while index < len(lines):
            line = lines[index]
            control = (
                _utilities.FlextInfraUtilitiesBase.merge_conflict_control(line)
                if quote is None
                else None
            )
            if control == c.Infra.MergeConflictControl.ANCESTOR:
                if incoming or len(sides) != 1:
                    return flext_infra.r[tuple[list[list[str]], int]].fail(
                        "nested or malformed TOML merge conflict",
                    )
                sides.append([])
            elif control == c.Infra.MergeConflictControl.SEPARATOR:
                if incoming:
                    return flext_infra.r[tuple[list[list[str]], int]].fail(
                        "nested or malformed TOML merge conflict",
                    )
                incoming = True
                sides.append([])
            elif control == c.Infra.MergeConflictControl.INCOMING:
                if not incoming:
                    return flext_infra.r[tuple[list[list[str]], int]].fail(
                        "TOML merge conflict has no separator",
                    )
                return flext_infra.r[tuple[list[list[str]], int]].ok((sides, index + 1))
            elif control is not None:
                return flext_infra.r[tuple[list[list[str]], int]].fail(
                    "nested or malformed TOML merge conflict",
                )
            else:
                sides[-1].append(line)
                quote = cls._toml_quote_after_line(line, quote)
            index += 1
        return flext_infra.r[tuple[list[list[str]], int]].fail(
            "TOML merge conflict has no closing marker",
        )


__all__: tuple[str, ...] = ("FlextInfraUtilitiesManagedConflicts",)
