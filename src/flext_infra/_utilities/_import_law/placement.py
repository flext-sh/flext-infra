"""Module-level placement of imports under the FLEXT import law.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import sys
import textwrap
from collections.abc import Iterator, Mapping, MutableMapping, MutableSequence, Sequence
from pathlib import Path
from typing import ClassVar
from weakref import WeakKeyDictionary

from flext_infra import c, p, r
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesDiscovery,
    FlextInfraUtilitiesProjectDiscovery,
)
from flext_infra._utilities._import_law import (
    FlextInfraUtilitiesImportLawAst,
    FlextInfraUtilitiesImportLawGraph,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAst,
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntime,
)
from flext_infra._utilities._rope._analysis import (
    FlextInfraUtilitiesRopeAnalysisImportState,
)


class FlextInfraUtilitiesImportLawPlacement(
    FlextInfraUtilitiesImportLawAst,
):
    """Place every import at module level, reverse edges under TYPE_CHECKING.

    An import inside a function or class body moves to the module import
    block. An import against the layer order (a lower module binding a higher
    one) moves under ``if TYPE_CHECKING:`` when every read of its binding is
    typing-only; a reverse binding read at runtime keeps its place, so its
    finding stays visible for the manual repair the law requires. A
    ``try/except ImportError`` guard around imports becomes the plain imports:
    a missing dependency fails loud at import time.

    One import keeps its place in a function: a generated subfacade reading its own
    subfolder through the lazy ``__init__`` (``_utilities/xlsx.py`` importing
    from ``_utilities._xlsx``), so opening the facade never loads the subfolder.
    """

    _IMPORT_SECTION_FUTURE = 0
    _IMPORT_SECTION_STDLIB = 1
    _IMPORT_SECTION_THIRD_PARTY = 2
    _IMPORT_SECTION_OWN = 3
    _MIN_REORDERABLE_IMPORTS = 2
    # Who imports which name from which module, per project root: a binding
    # another module reads through this one keeps its runtime import.
    _READ_AS_VALUE = "="
    _READ_AS_BASE = "<"
    _read_through_index: ClassVar[
        Mapping[tuple[Path, frozenset[tuple[Path, int]]], Mapping[str, frozenset[str]]]
    ] = {}
    # The first-party set is a fact of the bound source view, so one epoch's
    # answer serves every module of a project; a view transition retires it.
    _first_party_sets: ClassVar[
        WeakKeyDictionary[
            p.Infra.RopeProject, tuple[int, MutableMapping[Path, frozenset[str]]]
        ]
    ] = WeakKeyDictionary()

    # -- import guards ---------------------------------------------------------------

    @classmethod
    def _import_law_guard_edits(
        cls,
        tree: ast.Module,
        lines: Sequence[str],
    ) -> Sequence[tuple[int, int, Sequence[str]]]:
        """Replace every module-level import guard with its plain imports.

        Returns:
            The resulting ``Sequence[tuple[int, int, Sequence[str]]]``.

        """
        return tuple(
            (
                node.lineno,
                cls._import_law_end_line(node),
                tuple(
                    textwrap.dedent(
                        "\n".join(
                            lines[
                                statement.lineno - 1 : cls._import_law_end_line(
                                    statement
                                )
                            ],
                        ),
                    )
                    for statement in node.body
                ),
            )
            for node in tree.body
            if isinstance(node, ast.Try) and cls._import_law_is_import_guard(node)
        )

    @staticmethod
    def _import_law_is_import_guard(node: ast.Try) -> bool:
        """Return whether one ``try`` only imports and only catches import errors.

        Returns:
            Whether the statement is an import guard.

        """
        return (
            bool(node.handlers)
            and all(
                isinstance(handler.type, ast.Name)
                and handler.type.id in c.Infra.IMPORT_LAW_GUARD_ERRORS
                for handler in node.handlers
            )
            and bool(node.body)
            and all(
                isinstance(statement, c.Infra.AST_IMPORT_TYPES)
                for statement in node.body
            )
        )

    # -- layer ordering ---------------------------------------------------------------

    @classmethod
    def _import_law_layer_order_edits(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
    ) -> Sequence[tuple[int, int, Sequence[str]]]:
        """Reorder module-level imports into the formatter's isort layout.

        The region between the first and the last module-level import
        statement is rewritten only when it holds nothing but import
        statements, each on lines of its own: a comment line between them has
        no statement to move with, and two statements of one line cannot move
        apart. The stable sort is the formatter's own import order,
        whose ``I001`` repair is the last stage of every mod and generation
        normalization: sections ``__future__``, standard library, third
        party, first party (the set ``first_party_namespaces`` projects into
        the formatter's ``known-first-party``, with the module's own root
        package), and inside each section every ``import x`` before every
        ``from x import y``, each by module path in natural order without case.
        From-imports of one module become one statement, as the formatter merges
        them; scenario data has no formatter, so the law merges them itself.
        A module the formatter already sorted is therefore never rewritten: an
        order the formatter would undo is churn that published untouched
        authored modules, never a law.

        Returns:
            The resulting ``Sequence[tuple[int, int, Sequence[str]]]``.

        """
        statements = cls._import_law_orderable_imports(state, lines)
        if not statements:
            return ()
        first_party = cls._import_law_first_party(state)
        ordered = sorted(
            statements,
            key=lambda node: cls._import_law_import_sort_key(node, first_party),
        )
        groups: list[list[ast.Import | ast.ImportFrom]] = []
        providers: dict[str, list[ast.Import | ast.ImportFrom]] = {}
        for node in ordered:
            provider = cls._import_law_mergeable_provider(node, lines)
            if provider in providers:
                providers[provider].append(node)
                continue
            groups.append([node])
            if provider:
                providers[provider] = groups[-1]
        if len(groups) == len(statements) and all(
            left is right for left, right in zip(ordered, statements, strict=True)
        ):
            return ()
        replacement: list[str] = []
        previous_section: int | None = None
        for group in groups:
            node = group[0]
            section = cls._import_law_import_section(node, first_party)
            if previous_section is not None and section != previous_section:
                replacement.append("")
            if len(group) == 1:
                replacement.extend(
                    lines[node.lineno - 1 : cls._import_law_end_line(node)]
                )
            else:
                names = {
                    alias.asname or alias.name: alias
                    for member in group
                    for alias in member.names
                }
                members = sorted(
                    names.values(),
                    key=lambda alias: (
                        FlextInfraUtilitiesCodegenNamespace.isort_member_key(
                            alias.name
                        ),
                        alias.asname or "",
                    ),
                )
                replacement.append(cls._import_law_render(node, members))
            previous_section = section
        return [
            (
                statements[0].lineno,
                cls._import_law_end_line(statements[-1]),
                tuple(replacement),
            )
        ]

    @classmethod
    def _import_law_orderable_imports(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
    ) -> Sequence[ast.Import | ast.ImportFrom]:
        """Return the module-level imports whose region a rewrite may replace.

        Returns:
            Every module-level import statement in source order, or nothing
            when fewer than two exist, or when their region holds another
            statement, a comment line or two statements on one line.

        """
        statements = [
            node
            for node in state.tree.body
            if isinstance(node, c.Infra.AST_IMPORT_TYPES)
        ]
        if len(statements) < cls._MIN_REORDERABLE_IMPORTS:
            return ()
        region = range(
            statements[0].lineno, cls._import_law_end_line(statements[-1]) + 1
        )
        held = [
            number
            for node in state.tree.body
            for number in range(node.lineno, cls._import_law_end_line(node) + 1)
            if number in region
        ]
        imported = {
            number
            for node in statements
            for number in range(node.lineno, cls._import_law_end_line(node) + 1)
        }
        written = {number for number in region if lines[number - 1].strip()}
        if len(held) != len(imported) or not written <= imported:
            return ()
        return statements

    @classmethod
    def _import_law_mergeable_provider(
        cls,
        node: ast.Import | ast.ImportFrom,
        lines: Sequence[str],
    ) -> str:
        """Return the module whose from-imports may absorb this statement.

        A commented statement never merges, because its comment belongs to the
        names that the statement binds. Neither does a star import, which
        binds no name that another statement could list.

        Returns:
            The module path with its relative dots, or an empty string when
            the statement stays apart.

        """
        if (
            isinstance(node, ast.Import)
            or any(alias.name == "*" for alias in node.names)
            or any(
                "#" in line
                for line in lines[node.lineno - 1 : cls._import_law_end_line(node)]
            )
        ):
            return ""
        return f"{'.' * node.level}{node.module or ''}"

    @classmethod
    def _import_law_first_party(cls, state: p.Infra.ImportLawPass) -> frozenset[str]:
        """Return the packages the formatter ranks as first party.

        The set comes from the owner that the formatter's ``known-first-party``
        is rendered from. The module's own root package joins it, because the
        formatter detects that package by itself.

        Returns:
            The first-party package names of the module's project.

        """
        root, project = state.scope.project_root, state.source_project
        own = state.scope.namespace.partition(".")[0]
        owner = FlextInfraUtilitiesDiscovery.first_party_namespaces
        if project is None:
            return frozenset({own, *owner(path=root)})
        epoch = FlextInfraUtilitiesRopeRuntime.project_core(
            project
        ).module_cache.data_epoch
        memo = cls._first_party_sets.get(project)
        if memo is None or memo[0] != epoch:
            memo = (epoch, {})
            cls._first_party_sets[project] = memo
        if root not in memo[1]:
            memo[1][root] = frozenset(owner(path=root, source_project=project))
        return memo[1][root] | {own}

    @staticmethod
    def _import_law_root_package(node: ast.Import | ast.ImportFrom) -> str:
        """Return the top-level package one import statement names.

        Returns:
            The package name, or an empty string for a relative import.

        """
        if isinstance(node, ast.Import):
            return node.names[0].name.partition(".")[0]
        return "" if node.level else (node.module or "").partition(".")[0]

    @classmethod
    def _import_law_import_sort_key(
        cls,
        node: ast.Import | ast.ImportFrom,
        first_party: frozenset[str],
    ) -> tuple[int, int, tuple[str, str], int]:
        """Return the formatter's sort key of one module-level import statement.

        Returns:
            The ``(section, statement form, module path, source line)`` tuple:
            ``import`` ranks before ``from`` and the path compares naturally.

        """
        module = (
            node.module or ""
            if isinstance(node, ast.ImportFrom)
            else node.names[0].name
        )
        return (
            cls._import_law_import_section(node, first_party),
            int(isinstance(node, ast.ImportFrom)),
            FlextInfraUtilitiesCodegenNamespace.isort_name_key(module),
            node.lineno,
        )

    @classmethod
    def _import_law_import_section(
        cls,
        node: ast.Import | ast.ImportFrom,
        first_party: frozenset[str],
    ) -> int:
        """Return the formatter section rank of one import statement.

        Returns:
            ``0`` for ``__future__``, ``1`` for the standard library, ``2``
            for third parties and ``3`` for first-party packages.

        """
        package = cls._import_law_root_package(node)
        if not package or package in first_party:
            return cls._IMPORT_SECTION_OWN
        if package == c.Infra.FUTURE_MODULE:
            return cls._IMPORT_SECTION_FUTURE
        return (
            cls._IMPORT_SECTION_STDLIB
            if package in sys.stdlib_module_names
            else cls._IMPORT_SECTION_THIRD_PARTY
        )

    # -- hoisting and direction ------------------------------------------------------

    @classmethod
    def _import_law_placement_edits(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
    ) -> p.Result[Sequence[tuple[int, int, Sequence[str]]]]:
        """Hoist inline imports and move typing-only reverse imports.

        Returns:
            The planned edits, the empty no-op sequence, or the first typed
            classification failure of the hoisting pass.

        """
        promoted = cls._import_law_typing_runtime_edits(state, lines)
        if promoted.failure:
            return promoted
        if promoted.value:
            return r[tuple[tuple[int, int, Sequence[str]], ...]].ok(
                value=promoted.value,
            )
        placed: MutableMapping[c.Infra.ImportPlacement, list[str]] = {
            placement: [] for placement in c.Infra.ImportPlacement
        }
        edits: MutableSequence[tuple[int, int, Sequence[str]]] = []
        pending: MutableMapping[str, ast.Import | ast.ImportFrom] = {}
        for node in cls._import_law_iter_imports(state.tree):
            inline = cls._import_law_enclosing_scope(node, state.parents) is not None
            if (
                inline
                and not cls._import_law_inside_type_checking(node, state.parents)
                and not cls._import_law_sole_body_statement(node, state.parents)
            ):
                for alias in node.names:
                    placement = cls._import_law_alias_placement(
                        state, node, alias, inline=True
                    )
                    if placement not in {
                        c.Infra.ImportPlacement.RUNTIME,
                        c.Infra.ImportPlacement.TYPING,
                    }:
                        continue
                    bound = alias.asname or alias.name.partition(".")[0]
                    existing = pending.setdefault(bound, node)
                    # Dotted imports load distinct modules but bind one root
                    # package without an alias. Keep every module import.
                    shared_package = (
                        isinstance(existing, ast.Import)
                        and isinstance(node, ast.Import)
                        and alias.asname is None
                        and any(
                            other.asname is None
                            and other.name.partition(".")[0] == bound
                            for other in existing.names
                        )
                    )
                    if (
                        existing is not node
                        and not shared_package
                        and not cls._import_law_binds_same(existing, node, alias)
                    ):
                        return r[tuple[tuple[int, int, Sequence[str]], ...]].fail(
                            f"{state.scope.file_path}: conflicting inline import "
                            f"providers for {bound}: {ast.unparse(existing)} "
                            f"(line {existing.lineno}) and {ast.unparse(node)} "
                            f"(line {node.lineno}); semantic receiver repair required",
                        )
            edit = cls._import_law_statement_edit(state, node, lines, placed)
            if edit is not None:
                edits.append(edit)
        if not edits:
            return r[tuple[tuple[int, int, Sequence[str]], ...]].ok(value=())
        edits.extend(
            cls._import_law_insertion_edits(
                state,
                tuple(dict.fromkeys(placed[c.Infra.ImportPlacement.RUNTIME])),
                tuple(dict.fromkeys(placed[c.Infra.ImportPlacement.TYPING])),
            ),
        )
        return r[tuple[tuple[int, int, Sequence[str]], ...]].ok(value=tuple(edits))

    @classmethod
    def _import_law_typing_runtime_edits(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
    ) -> p.Result[Sequence[tuple[int, int, Sequence[str]]]]:
        """Promote allowed runtime reads using the existing definition-time analysis.

        Returns:
            The planned edits, or the typed guard or reverse-import failure.

        """
        edits: list[tuple[int, int, Sequence[str]]] = []
        promoted: list[str] = []
        for guard in state.tree.body:
            if not (
                isinstance(guard, ast.If)
                and cls.import_law_is_type_checking_test(guard.test)
            ):
                continue
            guard_plan = cls._import_law_promote_guard_body(state, lines, guard)
            if guard_plan.failure:
                return r[tuple[tuple[int, int, Sequence[str]], ...]].from_failure(
                    guard_plan
                )
            guard_edits, removed, guard_promoted = guard_plan.value
            promoted.extend(guard_promoted)
            if guard_edits:
                edits.extend(
                    ((guard.lineno, cls._import_law_end_line(guard), ()),)
                    if all(id(statement) in removed for statement in guard.body)
                    else guard_edits
                )
        if promoted:
            edits.extend(cls._import_law_insertion_edits(state, tuple(promoted), ()))
        return r[tuple[tuple[int, int, Sequence[str]], ...]].ok(value=tuple(edits))

    @classmethod
    def _import_law_promote_guard_body(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
        guard: ast.If,
    ) -> p.Result[
        tuple[
            list[tuple[int, int, Sequence[str]]],
            set[int],
            list[str],
        ]
    ]:
        """Select runtime-read aliases of one TYPE_CHECKING guard for promotion.

        Returns:
            The per-statement edits, the removed statement ids, and the
            promoted renderings, or the typed guard or reverse-import failure.

        """
        guard_edits: list[tuple[int, int, Sequence[str]]] = []
        removed: set[int] = set()
        promoted: list[str] = []
        for node in guard.body:
            if not isinstance(node, c.Infra.AST_IMPORT_TYPES):
                continue
            selected = cls._import_law_runtime_selected_aliases(state, node)
            if selected.failure:
                return r[
                    tuple[list[tuple[int, int, Sequence[str]]], set[int], list[str]]
                ].from_failure(selected)
            if not selected.value:
                continue
            if guard.orelse:
                return r[
                    tuple[list[tuple[int, int, Sequence[str]]], set[int], list[str]]
                ].fail(
                    f"{state.scope.file_path}: runtime import promotion "
                    "requires an unambiguous TYPE_CHECKING guard",
                )
            kept = [alias for alias in node.names if alias not in selected.value]
            promoted.append(cls._import_law_render(node, selected.value))
            if not kept:
                removed.add(id(node))
            indent = cls._import_law_line_indent(lines[node.lineno - 1])
            guard_edits.append((
                node.lineno,
                cls._import_law_end_line(node),
                (f"{indent}{cls._import_law_render(node, kept)}",) if kept else (),
            ))
        return r[tuple[list[tuple[int, int, Sequence[str]]], set[int], list[str]]].ok(
            value=(guard_edits, removed, promoted)
        )

    @classmethod
    def _import_law_runtime_selected_aliases(
        cls,
        state: p.Infra.ImportLawPass,
        node: ast.Import | ast.ImportFrom,
    ) -> p.Result[list[ast.alias]]:
        """Select the aliases a runtime read requires, rejecting reverse edges.

        Returns:
            The aliases whose binding is read at runtime, or the typed failure
            of a forbidden reverse namespace import.

        """
        selected: list[ast.alias] = []
        for alias in node.names:
            bound = alias.asname or alias.name.partition(".")[0]
            if not cls._import_law_runtime_uses(state, bound):
                continue
            reads = state.runtime_reads.get(bound, ())
            if (
                bound not in state.scope.own_exports
                and isinstance(node, ast.ImportFrom)
                and cls._import_law_reads_own_subfolder(state, node)
                and all(
                    cls._import_law_read_binds_inline(state, read, node.module)
                    for read in reads
                )
            ):
                continue
            if cls._import_law_is_reverse(state, node, alias):
                positions = ", ".join(
                    f"{read.lineno}:{read.col_offset + 1}" for read in reads
                )
                return r[list[ast.alias]].fail(
                    f"{state.scope.file_path}: runtime binding {bound} "
                    f"requires a forbidden reverse namespace import at {positions}",
                )
            selected.append(alias)
        return r[list[ast.alias]].ok(value=selected)

    @classmethod
    def _import_law_statement_edit(
        cls,
        state: p.Infra.ImportLawPass,
        node: ast.Import | ast.ImportFrom,
        lines: Sequence[str],
        placed: MutableMapping[c.Infra.ImportPlacement, list[str]],
    ) -> tuple[int, int, Sequence[str]] | None:
        """Plan one import statement's move, recording where its aliases go.

        Returns:
            The rewrite of the statement's own lines, or ``None`` when every
            alias keeps its place.

        """
        if cls._import_law_inside_type_checking(node, state.parents):
            return None
        inline = cls._import_law_enclosing_scope(node, state.parents) is not None
        if inline and cls._import_law_sole_body_statement(node, state.parents):
            return None
        kept: list[ast.alias] = []
        for alias in node.names:
            placement = cls._import_law_alias_placement(
                state, node, alias, inline=inline
            )
            if placement is c.Infra.ImportPlacement.STAY:
                kept.append(alias)
            else:
                placed[placement].append(cls._import_law_render(node, (alias,)))
        if len(kept) == len(node.names):
            return None
        indent = cls._import_law_line_indent(lines[node.lineno - 1])
        replacement = (f"{indent}{cls._import_law_render(node, kept)}",) if kept else ()
        return (node.lineno, cls._import_law_end_line(node), replacement)

    @classmethod
    def _import_law_alias_placement(
        cls,
        state: p.Infra.ImportLawPass,
        node: ast.Import | ast.ImportFrom,
        alias: ast.alias,
        *,
        inline: bool,
    ) -> c.Infra.ImportPlacement:
        """Decide where one imported binding belongs.

        Returns:
            The binding's placement under the import law.

        """
        bound = alias.asname or alias.name.partition(".")[0]
        reverse = cls._import_law_is_reverse(state, node, alias)
        # A ``type`` alias resolves its value when ``__value__`` is read: hiding
        # its import under ``TYPE_CHECKING`` would break that read.
        if reverse and (
            cls._import_law_runtime_uses(state, bound)
            or bound in FlextInfraUtilitiesRopeAst.ast_type_alias_reads(state.tree)
        ):
            return c.Infra.ImportPlacement.STAY
        if not reverse and not inline:
            return (
                c.Infra.ImportPlacement.TYPING
                if cls._import_law_defers_heavy(state, node, alias, bound)
                else c.Infra.ImportPlacement.STAY
            )
        existing = state.bindings.get(bound)
        if existing is not None and existing is not node:
            return (
                c.Infra.ImportPlacement.BOUND
                if cls._import_law_binds_same(existing, node, alias)
                else c.Infra.ImportPlacement.STAY
            )
        if reverse:
            return c.Infra.ImportPlacement.TYPING
        return (
            c.Infra.ImportPlacement.STAY
            if cls._import_law_reads_own_subfolder(state, node)
            and isinstance(
                cls._import_law_enclosing_scope(node, state.parents),
                c.Infra.AST_FUNCTION_TYPES,
            )
            else c.Infra.ImportPlacement.RUNTIME
        )

    @classmethod
    def _import_law_defers_heavy(
        cls,
        state: p.Infra.ImportLawPass,
        node: ast.Import | ast.ImportFrom,
        alias: ast.alias,
        bound: str,
    ) -> bool:
        """Return whether a forward binding belongs under ``TYPE_CHECKING``.

        ADR-028 Decision 10: an annotation-only binding moves when its module
        postpones annotations, no construction or reader evaluates them, no
        other module reads the name through it, and its target reaches a
        library the importing surface's fresh-import contract forbids.

        Returns:
            Whether the binding is deferred.

        """
        project = state.source_project
        if (
            project is None
            or (isinstance(node, ast.ImportFrom) and node.level)
            or not state.scope.file_path.is_relative_to(
                state.scope.project_root / c.Infra.DEFAULT_SRC_DIR
            )
            or cls._import_law_binding_read(state, bound)
        ):
            return False
        target = (
            f"{node.module}.{alias.name}"
            if isinstance(node, ast.ImportFrom)
            else alias.name
        )
        return FlextInfraUtilitiesImportLawGraph.import_law_reaches(
            project, target, cls._import_law_surface_forbidden(state.scope)
        )

    @classmethod
    def _import_law_binding_read(cls, state: p.Infra.ImportLawPass, bound: str) -> bool:
        """Return whether anything reads ``bound`` when the module runs.

        Returns:
            Whether the binding must stay a runtime import.

        """
        tree = state.tree
        if (
            not cls._import_law_defers_annotations(tree)
            or cls._import_law_runtime_uses(state, bound)
            or bound in FlextInfraUtilitiesRopeAst.ast_type_alias_reads(tree)
        ):
            return True
        reads = cls._import_law_read_through(state).get(
            state.scope.module, frozenset[str]()
        )
        return not {bound, "*"}.isdisjoint(
            reads
        ) or cls._import_law_annotations_evaluated(tree, bound, reads)

    @classmethod
    def _import_law_annotations_evaluated(
        cls, tree: ast.Module, bound: str, read_elsewhere: frozenset[str]
    ) -> bool:
        """Return whether a reader can evaluate annotations that name ``bound``.

        A module that calls ``get_type_hints`` or ``get_annotations`` reads its
        annotations. A function whose annotations name ``bound`` is evaluated
        when it is decorated or handed on as a value (``validate_call(run)``,
        ``TypeAdapter(run)``, ``register(run)``, ``cls.run``), and so is a
        method of a class handed on as a value or decorated. Another module
        that imports such a function or class and uses it as a value counts
        the same (``read_elsewhere``); importing it only to call it does not.
        A class with a field that names ``bound`` is also evaluated through a
        subclass, because Pydantic resolves the fields of every base.
        A class's type-parameter bounds and defaults are read by the generic
        machinery that builds it. Not covered: an instance handed on as a
        value (``register(Box())``) does not keep the import, so a reader that
        evaluates that method's annotations fails at runtime. Nor is a read
        through a facade (``TypeAdapter(u.Infra.run)``): the reader imports
        ``u``, not ``run``, and the index does not link the two, with the same
        effect.

        Returns:
            Whether an annotation naming ``bound`` can be evaluated at runtime.

        """
        if cls._import_law_module_reads_annotations(tree, bound):
            return True
        evaluating = cls._import_law_evaluating_reads(tree, bound)
        return evaluating is None or not evaluating.isdisjoint(
            read_elsewhere | cls._import_law_marked_reads(tree)
        )

    @classmethod
    def _import_law_marked_reads(cls, tree: ast.Module) -> frozenset[str]:
        """Name what one module reads as a value or as a class base.

        A call target is neither: calling a function evaluates none of its
        annotations. A base is marked apart from a value, because subclassing
        evaluates none of the base's method annotations.

        Returns:
            The names and attribute names read, each after the mark of its use.

        """
        nodes = tuple(ast.walk(tree))
        called = {id(node.func) for node in nodes if isinstance(node, ast.Call)}
        bases = {
            id(base)
            for node in nodes
            if isinstance(node, ast.ClassDef)
            for base in node.bases
        }
        return frozenset(
            f"{cls._READ_AS_BASE if id(node) in bases else cls._READ_AS_VALUE}"
            f"{node.id if isinstance(node, ast.Name) else node.attr}"
            for node in nodes
            if isinstance(node, ast.Name | ast.Attribute)
            and isinstance(node.ctx, ast.Load)
            and id(node) not in called
        )

    @staticmethod
    def _import_law_names(annotation: ast.AST, bound: str) -> bool:
        """Return whether one annotation names ``bound``.

        Returns:
            Whether any name inside the annotation is ``bound``.

        """
        return any(
            isinstance(name, ast.Name) and name.id == bound
            for name in ast.walk(annotation)
        )

    @classmethod
    def _import_law_module_reads_annotations(cls, tree: ast.Module, bound: str) -> bool:
        """Return whether the module itself reads annotations naming ``bound``.

        Returns:
            Whether an annotation reader is called or a class type parameter
            names ``bound``.

        """
        return any(
            (
                isinstance(node, ast.ClassDef)
                and any(
                    cls._import_law_names(parameter, bound)
                    for parameter in node.type_params
                )
            )
            or (
                isinstance(node, ast.Name | ast.Attribute)
                and (node.id if isinstance(node, ast.Name) else node.attr)
                in c.Infra.IMPORT_LAW_ANNOTATION_READERS
            )
            for node in ast.walk(tree)
        )

    @classmethod
    def _import_law_evaluating_reads(
        cls, tree: ast.Module, bound: str
    ) -> set[str] | None:
        """List the reads that evaluate an annotation naming ``bound``.

        Returns:
            The marked names of the functions and classes that hold one, or
            ``None`` when one of them is decorated.

        """
        functions: set[str] = set()
        reads: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(
                node, ast.FunctionDef | ast.AsyncFunctionDef
            ) and cls._import_law_signature_names(node, bound):
                if node.decorator_list:
                    return None
                functions.add(node.name)
                reads.add(f"{cls._READ_AS_VALUE}{node.name}")
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            fields = cls._import_law_fields_name(node, bound)
            if not fields and not any(
                isinstance(member, ast.FunctionDef | ast.AsyncFunctionDef)
                and member.name in functions
                for member in node.body
            ):
                continue
            if node.decorator_list:
                return None
            reads.add(f"{cls._READ_AS_VALUE}{node.name}")
            if fields:
                reads.add(f"{cls._READ_AS_BASE}{node.name}")
        return reads

    @classmethod
    def _import_law_fields_name(cls, node: ast.ClassDef, bound: str) -> bool:
        """Return whether a field of the class or of a nested class names ``bound``.

        Returns:
            Whether one annotated name of a class body reads ``bound``.

        """
        return any(
            cls._import_law_fields_name(member, bound)
            if isinstance(member, ast.ClassDef)
            else isinstance(member, ast.AnnAssign)
            and cls._import_law_names(member.annotation, bound)
            for member in node.body
        )

    @classmethod
    def _import_law_signature_names(
        cls, node: ast.FunctionDef | ast.AsyncFunctionDef, bound: str
    ) -> bool:
        """Return whether one function's signature annotations name ``bound``.

        Returns:
            Whether a parameter or return annotation reads ``bound``.

        """
        arguments = node.args
        annotations = [
            argument.annotation
            for argument in (
                *arguments.posonlyargs,
                *arguments.args,
                *arguments.kwonlyargs,
                *((arguments.vararg,) if arguments.vararg else ()),
                *((arguments.kwarg,) if arguments.kwarg else ()),
            )
            if argument.annotation is not None
        ]
        if node.returns is not None:
            annotations.append(node.returns)
        return any(
            cls._import_law_names(annotation, bound) for annotation in annotations
        )

    @classmethod
    def _import_law_read_through(
        cls, state: p.Infra.ImportLawPass
    ) -> Mapping[str, frozenset[str]]:
        """Index what each project module has read from it by another module.

        ``*`` marks a module read whole: a star import, a module bound as a
        name (``from pkg import mod``, ``import pkg.mod as m``), or any import
        whose names cannot be listed. The index follows the source view the
        pass reads, planned sources included, so it never outlives a change.

        Returns:
            For each module, the names other modules read from it.

        """
        root = state.scope.project_root
        project = state.source_project
        sources: Mapping[Path, str] = (
            state.sources
            if state.sources is not None
            else {
                Path(resource.real_path): resource.read()
                for resource in (
                    ()
                    if project is None
                    else FlextInfraUtilitiesRopeCore.python_resources(project)
                )
            }
        )
        view = (root, frozenset((path, hash(text)) for path, text in sources.items()))
        if (known := cls._read_through_index.get(view)) is not None:
            return known
        modules = {
            path: FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
                path, project_root=root, source_project=project
            )
            for path in sources
        }
        routes = {
            module: cls.lazy_export_routes(module, path, sources[path])
            for path, module in modules.items()
            if path.name == c.Infra.INIT_PY
        }
        index: MutableMapping[str, set[str]] = {}
        for path, text in sources.items():
            module = modules[path]
            package = (
                module if path.name == c.Infra.INIT_PY else module.rpartition(".")[0]
            )
            for owner, name in cls._import_law_source_reads(text, package, routes):
                index.setdefault(owner, set()).add(name)
        frozen = {module: frozenset(names) for module, names in index.items()}
        cls._read_through_index = {view: frozen}
        return frozen

    @classmethod
    def _import_law_source_reads(
        cls,
        text: str,
        package: str,
        routes: Mapping[str, Mapping[str, str]],
    ) -> Iterator[tuple[str, str]]:
        """List what the imports of one source read, module by module.

        Yields:
            The module read and the name read from it, or ``*`` for all of it.

        """
        tree = ast.parse(text)
        reads = cls._import_law_marked_reads(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                yield from ((alias.name, "*") for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = FlextInfraUtilitiesRopeAnalysisImportState.resolve_import_module(
                    current_package=package,
                    module_name=node.module or "",
                    level=node.level,
                )
                for alias in node.names:
                    # A package publishing the name lazily reads it from the
                    # module that defines it.
                    owner = routes.get(base, {}).get(alias.name, base)
                    yield owner, alias.name
                    yield from (
                        (owner, f"{mark}{alias.name}")
                        for mark in (cls._READ_AS_VALUE, cls._READ_AS_BASE)
                        if f"{mark}{alias.asname or alias.name}" in reads
                    )
                    yield f"{base}.{alias.name}", "*"

    @staticmethod
    def _import_law_surface_forbidden(scope: p.Infra.ImportLawScope) -> frozenset[str]:
        """Return the libraries the module's surface must not load when opened.

        Returns:
            The surface's fresh-import contract, pending refusals included.

        """
        nothing: frozenset[str] = frozenset()
        runner = (
            nothing
            if scope.namespace == c.Infra.FRESH_IMPORT_PYTEST_PACKAGE
            else c.Infra.FRESH_IMPORT_PYTEST
        )
        letter = scope.family_letter
        if letter is None:
            return runner
        return (
            runner
            | c.Infra.FRESH_IMPORT_LETTER_FORBIDDEN.get(letter, nothing)
            | c.Infra.FRESH_IMPORT_PENDING_LIBRARIES.get(letter, nothing)
        )

    @classmethod
    def _import_law_reads_own_subfolder(
        cls,
        state: p.Infra.ImportLawPass,
        node: ast.Import | ast.ImportFrom,
    ) -> bool:
        """Return whether a generated subfacade imports the subfolder it owns.

        Returns:
            Whether the import names the lazy package of the module's subfolder.

        """
        subfolder = cls.subfacade_subfolder(state.scope.module)
        if (
            subfolder is None
            or not state.scope.generated
            or not isinstance(node, ast.ImportFrom)
            or node.level
            or node.module != subfolder
        ):
            return False
        directory = cls.import_package_dir(
            state.scope.project_root,
            subfolder,
            sources=state.sources,
            source_project=state.source_project,
        )
        return directory is not None and directory.is_relative_to(
            state.scope.project_root / c.Infra.DEFAULT_SRC_DIR
        )

    @classmethod
    def _import_law_read_binds_inline(
        cls,
        state: p.Infra.ImportLawPass,
        read: ast.Name,
        module: str | None,
    ) -> bool:
        """Return whether a function around one read imports that name itself.

        Returns:
            Whether the read never reaches the module-level binding.

        """
        scope = cls._import_law_enclosing_scope(read, state.parents)
        while scope is not None:
            if isinstance(scope, c.Infra.AST_FUNCTION_TYPES) and any(
                isinstance(node, ast.ImportFrom)
                and node.module == module
                and cls._import_law_enclosing_scope(node, state.parents) is scope
                and any((alias.asname or alias.name) == read.id for alias in node.names)
                for node in cls._import_law_iter_imports(state.tree)
            ):
                return True
            scope = cls._import_law_enclosing_scope(scope, state.parents)
        return False

    @classmethod
    def _import_law_is_reverse(
        cls,
        state: p.Infra.ImportLawPass,
        node: ast.Import | ast.ImportFrom,
        alias: ast.alias,
    ) -> bool:
        """Return whether one binding reaches a later layer of its namespace.

        Returns:
            Whether the import binds a module of a later layer.

        """
        scope = state.scope
        if isinstance(node, ast.Import):
            target = alias.name
        elif node.module == scope.namespace:
            if alias.name in scope.facade_dependencies:
                return True
            target = (
                f"{scope.namespace}.{alias.name}"
                if alias.name in FlextInfraUtilitiesCodegenNamespace.facade_families()
                else state.root_exports.get(alias.name, scope.namespace)
            )
        else:
            target = node.module or ""
            exports = cls.import_lazy_exports(
                scope.project_root,
                target,
                sources=state.sources,
                source_project=state.source_project,
            )
            if exports is not None:
                target = exports.get(alias.name, target)
        if target in scope.cycle:
            return True
        if target != scope.namespace and not target.startswith(f"{scope.namespace}."):
            return False
        return cls.module_import_layer(target, namespace=scope.namespace) > scope.layer

    @staticmethod
    def _import_law_binds_same(
        existing: ast.stmt,
        node: ast.Import | ast.ImportFrom,
        alias: ast.alias,
    ) -> bool:
        """Return whether a module-level import already binds the same object.

        Returns:
            Whether ``existing`` imports the same name from the same module.

        """
        match existing, node:
            case ast.Import(names=names), ast.Import():
                pass
            case ast.ImportFrom(
                names=names,
                module=module,
                level=level,
            ), ast.ImportFrom(
                module=node_module,
                level=node_level,
            ) if (module, level) == (node_module, node_level):
                pass
            case _:
                return False
        return any(
            (other.name, other.asname) == (alias.name, alias.asname) for other in names
        )

    @staticmethod
    def _import_law_sole_body_statement(
        node: ast.stmt,
        parents: Mapping[int, ast.AST],
    ) -> bool:
        """Return whether moving one import would leave its body empty.

        Returns:
            Whether the import is the only statement past a docstring.

        """
        parent = parents.get(id(node))
        if not isinstance(
            parent,
            ast.FunctionDef
            | ast.AsyncFunctionDef
            | ast.ClassDef
            | ast.If
            | ast.For
            | ast.While
            | ast.With
            | ast.Try,
        ):
            return False
        if node in parent.body:
            body: Sequence[ast.stmt] = parent.body
        elif isinstance(parent, ast.If | ast.For | ast.While | ast.Try):
            body = parent.orelse
        else:
            return False
        statements = [
            statement
            for statement in body
            if not (
                isinstance(statement, ast.Expr)
                and isinstance(statement.value, ast.Constant)
                and isinstance(statement.value.value, str)
            )
        ]
        return statements == [node]

    @classmethod
    def _import_law_render(
        cls,
        node: ast.Import | ast.ImportFrom,
        aliases: Sequence[ast.alias],
    ) -> str:
        """Render one import statement over the given aliases.

        Returns:
            The single-line import statement.

        """
        clauses = ", ".join(cls._import_law_clause(alias) for alias in aliases)
        if isinstance(node, ast.Import):
            return f"import {clauses}"
        return f"from {'.' * node.level}{node.module or ''} import {clauses}"

    @classmethod
    def _import_law_insertion_edits(
        cls,
        state: p.Infra.ImportLawPass,
        runtime_lines: Sequence[str],
        typing_lines: Sequence[str],
    ) -> Sequence[tuple[int, int, Sequence[str]]]:
        """Insert hoisted runtime and typing-only imports at module level.

        Returns:
            The resulting ``Sequence[tuple[int, int, Sequence[str]]]``.

        """
        anchor = cls._import_law_header_end(state.tree) + 1
        guard = next(
            (
                node
                for node in state.tree.body
                if isinstance(node, ast.If)
                and cls.import_law_is_type_checking_test(node.test)
            ),
            None,
        )
        inserts: MutableMapping[int, list[str]] = {}
        if runtime_lines:
            inserts.setdefault(anchor, []).extend(runtime_lines)
        if typing_lines and guard is not None:
            indent = " " * guard.body[0].col_offset
            inserts.setdefault(cls._import_law_end_line(guard) + 1, []).extend(
                f"{indent}{line}" for line in typing_lines
            )
        elif typing_lines:
            block = inserts.setdefault(anchor, [])
            if "TYPE_CHECKING" not in state.bindings:
                block.insert(0, "from typing import TYPE_CHECKING")
            block.extend(("", "if TYPE_CHECKING:"))
            block.extend(f"    {line}" for line in typing_lines)
            block.append("")
        return tuple((line, line - 1, tuple(added)) for line, added in inserts.items())

    @classmethod
    def _import_law_header_end(cls, tree: ast.Module) -> int:
        """Return the last line of the module's leading import block.

        The block runs past the docstring through every import and
        ``TYPE_CHECKING`` guard that precedes the first other statement.

        Returns:
            The last line of the leading import block (0 for an empty module).

        """
        end = 0
        for index, node in enumerate(tree.body):
            docstring = (
                index == 0
                and isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            )
            if docstring or isinstance(node, c.Infra.AST_IMPORT_TYPES):
                end = cls._import_law_end_line(node)
                continue
            if isinstance(node, ast.If) and cls.import_law_is_type_checking_test(
                node.test
            ):
                continue
            break
        return end


__all__: list[str] = ["FlextInfraUtilitiesImportLawPlacement"]
