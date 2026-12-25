"""Native source planning that extends a facade by its parent's class name.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator, Mapping, MutableMapping, Sequence
from pathlib import Path

from flext_infra import c, m, p, r, t
from flext_infra._utilities import FlextInfraUtilitiesWorkspaceSnapshot
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure
from flext_infra._utilities._rope._analysis.tree import (
    FlextInfraUtilitiesRopeAnalysisTree,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticComposition,
    FlextInfraUtilitiesSemanticCutoverFacadeOwners,
)


class FlextInfraUtilitiesSemanticCutoverFacadeBaseExtension(
    FlextInfraUtilitiesSemanticComposition,
    FlextInfraUtilitiesSemanticCutoverFacadeOwners,
):
    """Plan facade-base edits and preserve their concrete source layout."""

    @classmethod
    def _plan_facade_bases(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Close the facade import-base and MRO-composition laws in one candidate.

        The import base is planned for every family facade (``Flext*`` or
        ``TestsFlext*``) that extends an imported letter and rebinds it; a
        consumer facade outside the family keeps its letter base. MRO
        composition plans only incomplete facades.

        Returns:
            Original-to-final source edits covering declarations and consumers.

        """
        root = Path(workspace.repository_root).resolve()
        parse = FlextInfraUtilitiesRopeAnalysisTree.parse_module_source
        imported = cls.facade_import_base_edits(
            root,
            sources,
            tuple(
                path
                for path, source in cls._editable_sources(sources)
                if cls._facade_shapes(
                    path,
                    parse(source, filename=str(path)),
                    family=c.Infra.FACADE_FAMILY_CLASS_PATTERN,
                )
            ),
        )
        if imported.failure:
            return imported
        working = dict(sources)
        changes: dict[Path, list[str]] = {}
        for edit in imported.value:
            working[edit.file_path] = edit.updated_source
            changes.setdefault(edit.file_path, []).extend(edit.changes)
        composed = cls.plan_facade_composition(workspace, working)
        if composed.failure:
            return composed
        for edit in composed.value:
            working[edit.file_path] = edit.updated_source
            changes.setdefault(edit.file_path, []).extend(edit.changes)
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(
            tuple(
                m.Infra.SemanticMigrationEdit(
                    file_path=path,
                    original_source=source,
                    updated_source=working[path],
                    changes=tuple(changes.get(path, ()))
                    or ("closed facade import and composition laws",),
                )
                for path, source in sources.items()
                if working[path] != source
            )
        )

    @classmethod
    def facade_import_base_edits(
        cls,
        root: Path,
        sources: Mapping[Path, str],
        selected: Sequence[Path],
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Project selected facade headers from their declared parent classes.

        Returns:
            Source edits preserving the declared bases and exported letters.

        """
        parse = FlextInfraUtilitiesRopeAnalysisTree.parse_module_source
        shapes = {
            path: found
            for path in selected
            if (
                found := cls._facade_shapes(
                    path, parse(sources[path], filename=str(path))
                )
            )
        }
        if not shapes:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(())

        def rewrite(path: Path, source: str) -> t.Infra.TransformResult:
            # A facade may compose several parents by their letters (``class
            # X(c, api_c)``); each base is rewired in turn against the source
            # the previous one produced, so every import, base and eager read
            # lands in one edit.
            rewritten = source
            changes: list[str] = []
            module = cls.build_string_module(project, rewritten)
            for shape in shapes[path]:
                owner = cls._facade_declared_owner(shape[0], shape[1], project=project)
                rewritten = cls._apply_composition_edits(
                    project,
                    path,
                    rewritten,
                    cls._facade_base_rewrites(module, shape, owner, path),
                )
                module = cls.build_string_module(project, rewritten)
                changes.append(f"extended {shape[0]}.{owner} in {shape[3]}")
            if cls._facade_shapes(path, module.get_ast()):
                msg = f"facade base cutover left residue in {path}"
                raise ValueError(msg)
            return rewritten, tuple(changes)

        with FlextInfraUtilitiesWorkspaceSnapshot.facade_source_project(
            root, planned_sources=sources, source_project=source_project
        ) as (project, _sources):
            return cls._semantic_edits(
                tuple((path, sources[path]) for path in shapes),
                rewrite,
            )

    @staticmethod
    def _facade_shapes(
        path: Path,
        tree: ast.Module,
        *,
        family: str = "",
    ) -> tuple[tuple[str, str, str, str], ...]:
        """Return every ``(module, letter, local, facade)`` rebound letter base.

        One facade may extend several parents by their letters; the shapes
        are ordered by parent module so the rewrite is deterministic. Only a
        facade class whose name matches ``family`` is read.

        Returns:
            Every ``(module, letter, local, facade)`` rebound letter base.

        Raises:
            ValueError: If relative facade base import is not a declared owner in.

        """
        imports: MutableMapping[str, tuple[str, str, int]] = {
            imported.asname or imported.name: (
                node.module or "",
                imported.name,
                node.level,
            )
            for node in tree.body
            if isinstance(node, ast.ImportFrom)
            for imported in node.names
        }
        rebinds = dict(
            rebind
            for node in tree.body
            if (
                rebind
                := FlextInfraUtilitiesSemanticCutoverFacadeBaseExtension._name_rebind(
                    node
                )
            )
            is not None
        )
        shapes = {
            (module, imported, base.id, node.name, level)
            for node in tree.body
            if isinstance(node, ast.ClassDef) and re.match(family, node.name)
            for base in node.bases
            if isinstance(base, ast.Name) and base.id in imports
            for module, imported, level in (imports[base.id],)
            if rebinds.get(imported) == node.name or rebinds.get(base.id) == node.name
        }
        if any(level for *_rest, level in shapes):
            msg = f"relative facade base import is not a declared owner in {path}"
            raise ValueError(msg)
        return tuple(
            (module, imported, local, facade)
            for module, imported, local, facade, _level in sorted(shapes)
        )

    @staticmethod
    def _name_rebind(node: ast.stmt) -> tuple[str, str] | None:
        """Return the ``(target, value)`` of a plain name-to-name binding.

        Returns:
            The rebound name and the name it reads, or none for any other
            statement.

        """
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and isinstance(node.value, ast.Name)
        ):
            return node.targets[0].id, node.value.id
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and isinstance(node.value, ast.Name)
        ):
            return node.target.id, node.value.id
        return None

    @classmethod
    def _facade_base_rewrites(
        cls,
        module: p.Infra.RopeSourceModule,
        shape: tuple[str, str, str, str],
        owner: str,
        path: Path,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Plan the import, reads and rebind that name the parent's class.

        A private import alias is never rebound, so each of its reads is the
        parent class. The letter itself names the parent only until its rebind
        executes: eager reads before it spell the parent class, and reads that
        run later keep the letter.

        Returns:
            Disjoint edits of the captured module source.

        """
        provider, imported, local, facade = shape
        source = module.source_code
        index = module.get_source_binding_index()
        rebinds = tuple(
            layout.region[0]
            for layout in index.assignment_layouts(name=local)
            if layout.value is not None and source[slice(*layout.value)] == facade
        )
        # An annotated rebind declares a variable; the letter must stay the
        # implicit alias of its facade class for annotations to resolve.
        letter = local if rebinds else imported
        plain = f"{letter} = {facade}"
        rewrites: list[p.Infra.SourceRewrite] = [
            m.Infra.SourceRewrite(
                start=layout.region[0], end=layout.region[1], text=plain
            )
            for layout in index.assignment_layouts(name=letter)
            if layout.annotation is not None
            and layout.value is not None
            and source[slice(*layout.value)] == facade
        ]
        declared = tuple((rewrite.start, rewrite.end) for rewrite in rewrites)
        reads = [
            m.Infra.SourceRewrite(start=read.start, end=read.end, text=owner)
            for read in index.name_references(local)
            if read.context.access == "read"
            and not (
                rebinds
                and (read.start > min(rebinds) or cls._runs_later(module, read.context))
            )
            and not any(start <= read.start < end for start, end in declared)
        ]
        bound = cls._owner_bound_before(
            module,
            (provider, owner),
            min((read.start for read in reads), default=len(source)),
            path,
        )
        imports = [
            (
                layout,
                {
                    position
                    for position, (name, alias, _region) in enumerate(layout.aliases)
                    if name == imported and (alias or name) == local
                },
            )
            for layout in index.import_bindings().get(local, ())
            if not layout.level and layout.module_name == provider
        ]
        if bound:
            return (*rewrites, *reads, *cls._dropped_imports(module, imports))
        renamed = (
            m.Infra.SourceRewrite(start=start, end=end, text=owner)
            for layout, positions in imports
            for start, end in (layout.aliases[position][2] for position in positions)
        )
        return (*rewrites, *reads, *renamed)

    @staticmethod
    def _owner_bound_before(
        module: p.Infra.RopeSourceModule,
        identity: tuple[str, str],
        offset: int,
        path: Path,
    ) -> bool:
        """Report whether an unguarded import binds the owner before an offset.

        Returns:
            Whether the letter's own import has nothing left to provide.

        Raises:
            ValueError: If the module binds the owner name to something else.

        """
        provider, owner = identity
        source = module.source_code
        scope = module.get_scope()
        index = module.get_source_binding_index()
        layouts = index.import_bindings().get(owner, ())
        same = [
            layout
            for layout in layouts
            if not layout.level
            and layout.module_name == provider
            and any((name, alias) == (owner, None) for name, alias, _ in layout.aliases)
        ]
        foreign = [
            source.count("\n", 0, start) + 1
            for start in (
                *(layout.region[0] for layout in layouts if layout not in same),
                *(
                    reference.start
                    for reference in index.name_references(owner)
                    if reference.context.access == "write"
                ),
            )
        ] + [
            child.get_start()
            for child in scope.get_scopes()
            if child.pyobject.get_name() == owner
        ]
        if foreign:
            msg = f"{path}:{min(foreign)}: {owner} is already bound locally"
            raise ValueError(msg)
        return any(
            layout in same and layout.region[1] <= offset
            for layout in index.import_layouts(scope=scope)
        )

    @staticmethod
    def _runs_later(
        module: p.Infra.RopeSourceModule, context: p.Infra.RopeSourceBindingContext
    ) -> bool:
        """Report whether a function or lambda defers the read past its module.

        A signature annotation runs with its ``def`` statement, unless the
        module postpones annotations.

        Returns:
            Whether the read runs only when an enclosing callable is called.

        """
        origins = (context.structural_scope, context.environment)
        if context.role in {"parameter-annotation", "return-annotation"} and not any(
            layout.module_name == "__future__"
            and any(name == "annotations" for name, _alias, _region in layout.aliases)
            for layout in module.get_source_binding_index().import_layouts(
                scope=module.get_scope()
            )
        ):
            origins = (context.structural_scope.parent,)
        for origin in origins:
            scope: p.Infra.RopeScope | None = origin
            while scope is not None:
                if scope.get_kind() in {"Function", "Lambda"}:
                    return True
                scope = scope.parent
        return False

    @classmethod
    def _dropped_imports(
        cls,
        module: p.Infra.RopeSourceModule,
        dropped: Sequence[tuple[p.Infra.RopeSourceImportLayout, set[int]]],
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Drop the given alias positions, and each statement left without any.

        Returns:
            Disjoint edits of the captured module source.

        """
        whole = {
            layout.region
            for layout, positions in dropped
            if len(positions) == len(layout.aliases)
        }
        rewrites = list(cls.dropped_statements(module, whole) if whole else ())
        for layout, positions in dropped:
            for first in positions:
                if layout.region in whole or first - 1 in positions:
                    continue
                last = first
                while last + 1 in positions:
                    last += 1
                rewrites.append(
                    cls._dropped_import_aliases(
                        module.source_code, layout, (first, last)
                    )
                )
        return tuple(rewrites)

    @staticmethod
    def _dropped_import_aliases(
        source: str, layout: p.Infra.RopeSourceImportLayout, run: tuple[int, int]
    ) -> p.Infra.SourceRewrite:
        """Drop one run of neighbouring aliases from an import statement.

        Returns:
            The edit that leaves every other alias and comment in place.

        """
        first, last = run
        start, end = layout.aliases[first][2][0], layout.aliases[last][2][1]
        if last + 1 < len(layout.aliases):
            end = layout.aliases[last + 1][2][0]
            text = source[layout.separators[last][1] : end].lstrip()
            return m.Infra.SourceRewrite(start=start, end=end, text=text)
        close = layout.region[1] - 1
        line = source.rfind("\n", 0, start) + 1
        if first and source[close] == ")" and not source[line:start].strip():
            # The alias owns its line: its neighbours keep comma and comment.
            newline = source.find("\n", end, close) + 1
            return m.Infra.SourceRewrite(start=line, end=newline or close, text="")
        comma = layout.separators[first - 1][0]
        return m.Infra.SourceRewrite(start=comma, end=end, text="")

    @staticmethod
    def dropped_statements(
        module: p.Infra.RopeSourceModule,
        dropped: set[tuple[int, int]],
        *,
        drop_module_guards: bool = False,
    ) -> Iterator[p.Infra.SourceRewrite]:
        """Drop whole statements, each run that ``;`` joins as one.

        A run goes with the separator that joins it to a kept statement, or
        with its lines; ``pass`` fills a nested suite that would be empty.
        With ``drop_module_guards``, a module-level ``if`` without another
        branch whose whole suite goes leaves with it: class nesting owns
        modules that keep no module-level statement but declarations.

        Yields:
            Disjoint edits of the captured module source.

        """
        source = module.source_code
        lines = module.get_source_binding_index().lines
        for node in module.get_ast().body if drop_module_guards else ():
            start, end = lines[node]
            if (
                isinstance(node, ast.If)
                and not node.orelse
                and start is not None
                and end is not None
                and dropped.issuperset(lines[item] for item in node.body)
            ):
                dropped = (dropped - {lines[item] for item in node.body}) | {
                    (start, end)
                }
        hollow = {
            lines[suite[0]][0]
            for node in ast.walk(module.get_ast())
            if not isinstance(node, ast.Module)
            for suite in (
                getattr(node, field, None) for field in ("body", "orelse", "finalbody")
            )
            if isinstance(suite, list)
            and suite
            and dropped.issuperset(lines[item] for item in suite)
        }
        blank = " \t\\\r\n"
        runs: list[tuple[int, int]] = []
        for start, end in sorted(dropped):
            if runs and source[runs[-1][1] : start].strip(blank) == ";":
                runs[-1] = (runs[-1][0], end)
            else:
                runs.append((start, end))
        rows = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        for first, last in runs:
            opening = max(row.start_offset for row in rows if row.start_offset <= first)
            closing = min(row.end_offset for row in rows if row.end_offset >= last)
            before = source[opening:first].rstrip(blank)
            after = source[last:closing].lstrip(blank)
            start, end, text = first, last, ""
            if first in hollow:
                text = "pass"
            elif before.endswith(";"):
                start = opening + len(before) - 1
            elif after.startswith(";") and after.strip(blank) != ";":
                end = closing - len(after[1:].lstrip(blank))
            else:
                start, end = opening, min(closing + 1, len(source))
            yield m.Infra.SourceRewrite(start=start, end=end, text=text)


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverFacadeBaseExtension"]
