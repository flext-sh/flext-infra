"""Concrete-syntax planning that extends a facade by its parent's class name.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import override

import libcst as cst

from flext_infra import c, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesQualifiedNames,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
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
        """Swap the parent's declared class import and base for its letter."""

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
            self.letter = next(
                (
                    letter
                    for suffix, letter in (
                        FlextInfraUtilitiesCodegenNamespace.facade_letters_by_suffix().items()
                    )
                    if self.imported.endswith(suffix) or self.facade.endswith(suffix)
                ),
                None,
            )
            self.root = self.module.split(".", maxsplit=1)[0]
            self.depth = 0

        @override
        def visit_ClassDef(self, node: t.Infra.Cst.ClassDef) -> bool:
            del node
            self.depth += 1
            return True

        @override
        def leave_ClassDef(
            self,
            original_node: t.Infra.Cst.ClassDef,
            updated_node: t.Infra.Cst.ClassDef,
        ) -> t.Infra.Cst.ClassDef:
            self.depth -= 1
            if self.depth or original_node.name.value != self.facade:
                return updated_node
            target = self.letter or self.owner
            return updated_node.with_changes(
                bases=[
                    base.with_changes(value=cst.Name(target))
                    if isinstance(base.value, c.Infra.Cst.Name)
                    and base.value.value in {self.local, self.owner, self.imported}
                    else base
                    for base in updated_node.bases
                ],
            )

        @override
        def visit_FunctionDef(self, node: t.Infra.Cst.FunctionDef) -> bool:
            del node
            self.depth += 1
            return True

        @override
        def leave_FunctionDef(
            self,
            original_node: t.Infra.Cst.FunctionDef,
            updated_node: t.Infra.Cst.FunctionDef,
        ) -> t.Infra.Cst.FunctionDef:
            del original_node
            self.depth -= 1
            return updated_node

        @override
        def leave_Name(
            self,
            original_node: t.Infra.Cst.Name,
            updated_node: t.Infra.Cst.Name,
        ) -> t.Infra.Cst.Name:
            # A private import alias is never rebound, so every read of it is
            # the parent class; the letter itself keeps its deferred reads.
            if not self.local_rebound and original_node.value in {
                self.local,
                self.imported,
            }:
                return updated_node.with_changes(value=self.letter or self.owner)
            return updated_node

        @override
        def leave_ImportFrom(
            self,
            original_node: t.Infra.Cst.ImportFrom,
            updated_node: t.Infra.Cst.ImportFrom,
        ) -> t.Infra.Cst.ImportFrom | t.Infra.Cst.RemovalSentinel:

            if (
                self.depth
                or original_node.relative
                or isinstance(original_node.names, c.Infra.Cst.ImportStar)
                or isinstance(updated_node.names, c.Infra.Cst.ImportStar)
                or FlextInfraUtilitiesQualifiedNames.dotted_name(
                    original_node.module,
                )
                != self.module
            ):
                return updated_node
            retained = self._retained_aliases(original_node, updated_node)
            if not retained:
                return cst.RemoveFromParent()
            module = (
                cst.Name(self.root) if self.letter is not None else updated_node.module
            )
            return updated_node.with_changes(
                module=module,
                names=[
                    *retained[:-1],
                    retained[-1].with_changes(comma=cst.MaybeSentinel.DEFAULT),
                ],
            )

        def _retained_aliases(
            self,
            original_node: t.Infra.Cst.ImportFrom,
            updated_node: t.Infra.Cst.ImportFrom,
        ) -> list[t.Infra.Cst.ImportAlias]:
            """Keep unrelated aliases and the owner-bound replacement.

            Returns:
                The aliases retained in the rewritten ``from`` import.

            """
            retained: list[t.Infra.Cst.ImportAlias] = []
            if isinstance(
                original_node.names,
                c.Infra.Cst.ImportStar,
            ) or isinstance(updated_node.names, c.Infra.Cst.ImportStar):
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
                    and isinstance(original.asname.name, c.Infra.Cst.Name)
                    else name
                )
                if name != self.imported or bound != self.local:
                    retained.append(updated)
                else:
                    retained.append(
                        updated.with_changes(
                            name=cst.Name(self.letter or self.owner),
                            asname=None,
                        ),
                    )
            return retained

        @override
        def leave_AnnAssign(
            self,
            original_node: t.Infra.Cst.AnnAssign,
            updated_node: t.Infra.Cst.AnnAssign,
        ) -> t.Infra.Cst.AnnAssign | t.Infra.Cst.Assign:
            # An annotated rebind declares a variable; the letter must stay the
            # implicit alias of its facade class for annotations to resolve.
            if (
                self.depth
                or not isinstance(original_node.target, c.Infra.Cst.Name)
                or original_node.target.value
                != (self.local if self.local_rebound else self.imported)
                or not isinstance(original_node.value, c.Infra.Cst.Name)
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
        findings: Sequence[p.Infra.ModOccurrence],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Close distinct import-base and MRO-composition laws in one candidate.

        Returns:
            Original-to-final source edits covering declarations and consumers.

        """
        if not findings:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(())
        import_findings = tuple(
            finding
            for finding in findings
            if finding.rule_id.partition(c.Infra.CODEMOD_GENERATED_ID_SEPARATOR)[0]
            == "facade-base-by-class-name"
        )
        imported = cls._plan_facade_import_bases(
            workspace.repository_root, sources, import_findings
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
        # One edit per file keeps each law's own evidence; the summary label
        # only stands in when neither phase reported a change for the file.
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
    def _plan_facade_import_bases(
        cls,
        root: Path,
        sources: Mapping[Path, str],
        findings: Sequence[p.Infra.ModOccurrence],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan the class-name base for every facade the detector selected.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]``.

        """
        selected = frozenset((root / finding.file).resolve() for finding in findings)
        return cls.facade_import_base_edits(
            root,
            sources,
            tuple(
                path for path, _ in cls._editable_sources(sources) if path in selected
            ),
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
