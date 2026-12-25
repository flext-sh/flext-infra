"""Native source planning that extends a facade by its parent's class name.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path

from flext_infra import c, m, p, r, t
from flext_infra._utilities import FlextInfraUtilitiesWorkspaceSnapshot
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticComposition,
    FlextInfraUtilitiesSemanticCutoverFacadeOwners,
)


class FlextInfraUtilitiesSemanticCutoverFacadeBaseCst(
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
        parse = FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source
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
        parse = FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source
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
        imports: MutableMapping[str, tuple[str, str, int]] = {}
        rebinds: MutableMapping[str, str] = {}
        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                for imported in node.names:
                    imports[imported.asname or imported.name] = (
                        node.module or "",
                        imported.name,
                        node.level,
                    )
            elif (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Name)
            ):
                rebinds[node.targets[0].id] = node.value.id
            elif (
                isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and isinstance(node.value, ast.Name)
            ):
                rebinds[node.target.id] = node.value.id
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

        Raises:
            ValueError: If the module binds the owner name to something else.

        """
        provider, imported, local, facade = shape
        source = module.source_code
        scope = module.get_scope()
        index = module.get_source_binding_index()
        bound = any(
            not layout.level
            and layout.module_name == provider
            and any((name, alias) == (owner, None) for name, alias, _ in layout.aliases)
            for layout in index.import_layouts(scope=scope)
        )
        if not bound and owner in scope.get_defined_names():
            msg = f"{owner} is already bound locally in {path}"
            raise ValueError(msg)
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
        rewrites.extend(
            m.Infra.SourceRewrite(start=read.start, end=read.end, text=owner)
            for read in index.name_references(local)
            if read.context.access == "read"
            and not (
                rebinds
                and (read.start > min(rebinds) or cls._runs_later(read.context))
            )
            and not any(start <= read.start < end for start, end in declared)
        )
        rewrites.extend(
            cls._dropped_import_aliases(module, layout, (position, position))
            if bound
            else m.Infra.SourceRewrite(start=region[0], end=region[1], text=owner)
            for layout in index.import_bindings().get(local, ())
            if not layout.level and layout.module_name == provider
            for position, (name, alias, region) in enumerate(layout.aliases)
            if name == imported and (alias or name) == local
        )
        return tuple(rewrites)

    @staticmethod
    def _runs_later(context: p.Infra.RopeSourceBindingContext) -> bool:
        """Report whether a function or lambda defers the read past its module.

        Returns:
            Whether the read runs only when an enclosing callable is called.

        """
        for origin in (context.structural_scope, context.environment):
            scope: p.Infra.RopeScope | None = origin
            while scope is not None:
                if scope.get_kind() in {"Function", "Lambda"}:
                    return True
                scope = scope.parent
        return False

    @staticmethod
    def _dropped_import_aliases(
        module: p.Infra.RopeSourceModule,
        layout: p.Infra.RopeSourceImportLayout,
        run: tuple[int, int],
    ) -> p.Infra.SourceRewrite:
        """Drop one run of neighbouring aliases from an import statement.

        A statement left without aliases goes with its line; ``pass`` replaces
        it where the line holds more code or the suite holds only imports.

        Returns:
            The edit that leaves every other alias and comment in place.

        """
        source = module.source_code
        first, last = run
        start, end = layout.aliases[first][2][0], layout.aliases[last][2][1]
        if last + 1 < len(layout.aliases):
            end = layout.aliases[last + 1][2][0]
            text = source[layout.separators[last][1] : end].lstrip()
            return m.Infra.SourceRewrite(start=start, end=end, text=text)
        if first:
            comma, gap = layout.separators[first - 1]
            kept = source[gap:start].rstrip()
            return m.Infra.SourceRewrite(
                start=comma, end=end, text=f"{kept}\n" if kept else ""
            )
        start, end = layout.region
        line = source.rfind("\n", 0, start) + 1
        lines = module.get_source_binding_index().lines
        needed = any(
            all(isinstance(statement, c.Infra.AST_IMPORT_TYPES) for statement in suite)
            and any(lines[statement] == layout.region for statement in suite)
            for node in ast.walk(module.get_ast())
            if not isinstance(node, ast.Module)
            for field in ("body", "orelse", "finalbody")
            if isinstance(suite := getattr(node, field, None), list)
        )
        if needed or source[line:start].strip() or source[end : end + 1].strip("\n"):
            return m.Infra.SourceRewrite(start=start, end=end, text="pass")
        return m.Infra.SourceRewrite(
            start=line, end=min(end + 1, len(source)), text=""
        )


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverFacadeBaseCst"]
