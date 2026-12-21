"""Concrete-syntax planning that extends a facade by its parent's class name.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import override

import libcst as cst

from flext_infra import FlextInfraSyntaxTree, c, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesQualifiedNames,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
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

    class _FacadeBaseTransformer(cst.CSTTransformer):
        """Swap the letter import and base for the parent's declared class."""

        def __init__(
            self,
            *,
            shape: tuple[str, str, str, str],
            owner: str,
            owner_bound: bool,
            local_rebound: bool,
        ) -> None:
            super().__init__()
            self.module, self.imported, self.local, self.facade = shape
            self.owner = owner
            self.owner_bound = owner_bound
            self.local_rebound = local_rebound
            self.depth = 0

        @override
        def visit_ClassDef(self, node: t.Infra.SyntaxTree.ClassDef) -> bool:
            del node
            self.depth += 1
            return True

        @override
        def leave_ClassDef(
            self,
            original_node: t.Infra.SyntaxTree.ClassDef,
            updated_node: t.Infra.SyntaxTree.ClassDef,
        ) -> t.Infra.SyntaxTree.ClassDef:
            self.depth -= 1
            if self.depth or original_node.name.value != self.facade:
                return updated_node
            return updated_node.with_changes(
                bases=[
                    base.with_changes(value=cst.Name(self.owner))
                    if isinstance(base.value, FlextInfraSyntaxTree.nodes.Name)
                    and base.value.value == self.local
                    else base
                    for base in updated_node.bases
                ],
            )

        @override
        def visit_FunctionDef(self, node: t.Infra.SyntaxTree.FunctionDef) -> bool:
            del node
            self.depth += 1
            return True

        @override
        def leave_FunctionDef(
            self,
            original_node: t.Infra.SyntaxTree.FunctionDef,
            updated_node: t.Infra.SyntaxTree.FunctionDef,
        ) -> t.Infra.SyntaxTree.FunctionDef:
            del original_node
            self.depth -= 1
            return updated_node

        @override
        def leave_Name(
            self,
            original_node: t.Infra.SyntaxTree.Name,
            updated_node: t.Infra.SyntaxTree.Name,
        ) -> t.Infra.SyntaxTree.Name:
            # A private import alias is never rebound, so every read of it is
            # the parent class; the letter itself keeps its deferred reads.
            if (
                not self.local_rebound
                and self.local != self.imported
                and original_node.value == self.local
            ):
                return updated_node.with_changes(value=self.owner)
            return updated_node

        @override
        def leave_ImportFrom(
            self,
            original_node: t.Infra.SyntaxTree.ImportFrom,
            updated_node: t.Infra.SyntaxTree.ImportFrom,
        ) -> t.Infra.SyntaxTree.ImportFrom | t.Infra.SyntaxTree.RemovalSentinel:

            if (
                self.depth
                or original_node.relative
                or isinstance(
                    original_node.names, FlextInfraSyntaxTree.nodes.ImportStar
                )
                or isinstance(updated_node.names, FlextInfraSyntaxTree.nodes.ImportStar)
                or FlextInfraUtilitiesQualifiedNames.dotted_name(
                    original_node.module,
                )
                != self.module
            ):
                return updated_node
            retained = self._retained_aliases(original_node, updated_node)
            if not retained:
                return cst.RemoveFromParent()
            return updated_node.with_changes(
                names=[
                    *retained[:-1],
                    retained[-1].with_changes(comma=cst.MaybeSentinel.DEFAULT),
                ],
            )

        def _retained_aliases(
            self,
            original_node: t.Infra.SyntaxTree.ImportFrom,
            updated_node: t.Infra.SyntaxTree.ImportFrom,
        ) -> list[t.Infra.SyntaxTree.ImportAlias]:
            """Keep unrelated aliases and the owner-bound replacement.

            Returns:
                The aliases retained in the rewritten ``from`` import.

            """
            retained: list[t.Infra.SyntaxTree.ImportAlias] = []
            if isinstance(
                original_node.names,
                FlextInfraSyntaxTree.nodes.ImportStar,
            ) or isinstance(updated_node.names, FlextInfraSyntaxTree.nodes.ImportStar):
                return []
            for original, updated in zip(
                original_node.names,
                updated_node.names,
                strict=True,
            ):
                name = FlextInfraUtilitiesQualifiedNames.dotted_name(original.name)
                bound = (
                    FlextInfraUtilitiesQualifiedNames.dotted_name(
                        original.asname.name,
                    )
                    if original.asname is not None
                    and isinstance(
                        original.asname.name, FlextInfraSyntaxTree.nodes.Name
                    )
                    else name
                )
                if name != self.imported or bound != self.local:
                    retained.append(updated)
                elif not self.owner_bound:
                    retained.append(
                        updated.with_changes(
                            name=cst.Name(self.owner),
                            asname=None,
                        ),
                    )
            return retained

        @override
        def leave_AnnAssign(
            self,
            original_node: t.Infra.SyntaxTree.AnnAssign,
            updated_node: t.Infra.SyntaxTree.AnnAssign,
        ) -> t.Infra.SyntaxTree.AnnAssign | t.Infra.SyntaxTree.Assign:
            # An annotated rebind declares a variable; the letter must stay the
            # implicit alias of its facade class for annotations to resolve.
            if (
                self.depth
                or not isinstance(original_node.target, FlextInfraSyntaxTree.nodes.Name)
                or original_node.target.value
                != (self.local if self.local_rebound else self.imported)
                or not isinstance(original_node.value, FlextInfraSyntaxTree.nodes.Name)
                or original_node.value.value != self.facade
            ):
                return updated_node
            return cst.Assign(
                targets=[cst.AssignTarget(target=original_node.target)],
                value=cst.Name(self.facade),
            )

    @classmethod
    def _rewrite_facade_base_source(
        cls,
        source: str,
        *,
        shape: tuple[str, str, str, str],
        owner: str,
        owner_bound: bool,
        local_rebound: bool,
    ) -> str:
        """Return the facade source extending ``owner`` with its layout kept.

        Returns:
            The facade source extending ``owner`` with its layout kept.

        """
        return (
            cst
            .parse_module(source)
            .visit(
                cls._FacadeBaseTransformer(
                    shape=shape,
                    owner=owner,
                    owner_bound=owner_bound,
                    local_rebound=local_rebound,
                ),
            )
            .code
        )

    @classmethod
    def _plan_facade_bases(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Close the facade import-base and MRO-composition laws in one candidate.

        The import base is planned for every family facade the native
        detector selects; MRO composition plans only incomplete facades.

        Returns:
            Original-to-final source edits covering declarations and consumers.

        """
        root = Path(workspace.repository_root).resolve()
        imported = cls.facade_import_base_edits(
            root, sources, cls._facade_letter_rebinds(sources)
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
    def _facade_letter_rebinds(cls, sources: Mapping[Path, str]) -> tuple[Path, ...]:
        """Select family facades that extend an imported letter and rebind it.

        A module matches when it rebinds a top-level letter ``L = C`` (an
        annotated rebind included) to a family facade class ``C`` (``Flext*``
        or ``TestsFlext*``) whose bases name the binding ``B`` that a
        from-import bound for ``L``. A consumer facade outside the family
        keeps its letter base.

        Returns:
            The editable sources whose facade extends its parent's letter.

        """
        family = re.compile(c.Infra.FACADE_FAMILY_CLASS_PATTERN)
        selected: list[Path] = []
        for path, source in cls._editable_sources(sources):
            tree = FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(
                source, filename=str(path)
            )
            imported = cls._from_import_bindings(tree)
            bases = cls._class_name_bases(tree)
            if any(
                family.match(facade)
                and imported.get(letter, set()).intersection(bases.get(facade, set()))
                for letter, facade in cls._letter_rebinds(tree)
            ):
                selected.append(path)
        return tuple(selected)

    @staticmethod
    def _from_import_bindings(tree: ast.Module) -> Mapping[str, set[str]]:
        """Map each from-imported name and alias to the local names it binds.

        Returns:
            Every imported name or alias with the bindings it introduced.

        """
        imported: dict[str, set[str]] = {}
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            for alias in node.names:
                imported.setdefault(alias.name, set()).add(alias.asname or alias.name)
                if alias.asname is not None:
                    imported.setdefault(alias.asname, set()).add(alias.asname)
        return imported

    @staticmethod
    def _class_name_bases(tree: ast.Module) -> Mapping[str, set[str]]:
        """Map each declared class to the plain names its bases spell.

        Returns:
            Every class name with its identifier bases.

        """
        return {
            node.name: {base.id for base in node.bases if isinstance(base, ast.Name)}
            for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef)
        }

    @staticmethod
    def _letter_rebinds(tree: ast.Module) -> tuple[tuple[str, str], ...]:
        """Return each top-level ``name = Name`` binding, annotated or not.

        Returns:
            The bound name and the identifier it rebinds, in source order.

        """
        return tuple(
            (target.id, value.id)
            for target, value in (
                (statement.targets[0], statement.value)
                if isinstance(statement, ast.Assign)
                else (statement.target, statement.value)
                for statement in tree.body
                if (isinstance(statement, ast.Assign) and len(statement.targets) == 1)
                or isinstance(statement, ast.AnnAssign)
            )
            if isinstance(target, ast.Name) and isinstance(value, ast.Name)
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
        shapes = {
            path: found
            for path in selected
            if (
                found := cls._facade_shapes(
                    path, ast.parse(sources[path], filename=str(path))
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
            for shape in shapes[path]:
                tree = ast.parse(rewritten, filename=str(path))
                local_rebound = any(
                    isinstance(node, c.Infra.AST_ASSIGNMENT_TYPES)
                    and cls._assigns_name(node, shape[2])
                    and isinstance(node.value, ast.Name)
                    and node.value.id == shape[3]
                    for node in tree.body
                )
                owner = cls._facade_declared_owner(shape[0], shape[1], project=project)
                bound = cls._facade_bound_imports(tree, shape[0])
                if owner in cls._facade_module_bindings(tree) - bound:
                    msg = f"{owner} is already bound locally in {path}"
                    raise ValueError(msg)
                explicit = (
                    cls._explicit_parent_reads(rewritten, tree, shape[2], owner)
                    if local_rebound
                    else rewritten
                )
                rewritten = cls._rewrite_facade_base_source(
                    explicit,
                    shape=shape,
                    owner=owner,
                    owner_bound=owner in bound,
                    local_rebound=local_rebound,
                )
                changes.append(f"extended {shape[0]}.{owner} in {shape[3]}")
            if cls._facade_shapes(path, ast.parse(rewritten)):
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
    ) -> tuple[tuple[str, str, str, str], ...]:
        """Return every ``(module, letter, local, facade)`` rebound letter base.

        One facade may extend several parents by their letters; the shapes
        are ordered by parent module so the rewrite is deterministic.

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
            if isinstance(node, ast.ClassDef)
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
    def _explicit_parent_reads(
        source: str,
        tree: ast.Module,
        letter: str,
        owner: str,
    ) -> str:
        """Spell the parent class wherever the letter is read before its rebind.

        Until the rebind executes, every eager read of the letter (class
        bases, class bodies, decorators, defaults) evaluates the imported
        parent, so writing the parent class there keeps runtime identical.
        Function and lambda bodies run after the rebind and keep the letter.

        Returns:
            The resulting ``str``.

        """
        rebind_line = max(
            node.lineno
            for node in tree.body
            if isinstance(node, c.Infra.AST_ASSIGNMENT_TYPES)
            and any(
                isinstance(target, ast.Name) and target.id == letter
                for target in (
                    node.targets if isinstance(node, ast.Assign) else (node.target,)
                )
            )
        )
        reads: list[tuple[int, int]] = []
        pending: list[ast.AST] = list(tree.body)
        while pending:
            node = pending.pop()
            if isinstance(node, c.Infra.AST_FUNCTION_TYPES):
                pending.extend(node.decorator_list)
                pending.extend(node.args.defaults)
                pending.extend(
                    default for default in node.args.kw_defaults if default is not None
                )
                continue
            if isinstance(node, ast.Lambda):
                continue
            if (
                isinstance(node, ast.Name)
                and node.id == letter
                and isinstance(node.ctx, ast.Load)
                and node.lineno < rebind_line
            ):
                reads.append((node.lineno, node.col_offset))
            pending.extend(ast.iter_child_nodes(node))
        lines = source.splitlines(keepends=True)
        for lineno, column in sorted(reads, reverse=True):
            encoded = lines[lineno - 1].encode()
            lines[lineno - 1] = (
                encoded[:column] + owner.encode() + encoded[column + len(letter) :]
            ).decode()
        return "".join(lines)

    @staticmethod
    def _facade_bound_imports(tree: ast.Module, module: str) -> frozenset[str]:
        """Return names a module already imports unaliased from ``module``.

        Returns:
            Names a module already imports unaliased from ``module``.

        """
        return frozenset(
            imported.name
            for node in tree.body
            if isinstance(node, ast.ImportFrom)
            and not node.level
            and node.module == module
            for imported in node.names
            if imported.asname is None
        )

    @staticmethod
    def _facade_module_bindings(tree: ast.Module) -> frozenset[str]:
        """Return every module-scope binding name.

        Returns:
            Every module-scope binding name.

        """
        names: set[str] = set()
        for node in tree.body:
            if isinstance(node, c.Infra.AST_DEFINITION_TYPES):
                names.add(node.name)
            elif isinstance(node, c.Infra.AST_IMPORT_TYPES):
                names.update(
                    imported.asname or imported.name.split(".")[0]
                    for imported in node.names
                )
        return frozenset(names)


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverFacadeBaseCst"]
