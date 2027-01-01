"""Semantic compatibility-alias cutover planning.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections import deque
from collections.abc import Mapping, MutableMapping
from pathlib import Path
from typing import NamedTuple

from flext_infra import c, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCompatibilityAliasValidation,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesQualifiedNames,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._codemod import FlextInfraUtilitiesCodemodProject
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAnalysis,
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesDeclarationPayload,
    FlextInfraUtilitiesSemanticCutoverEdits,
)


class _ApiAliasPlanInput(NamedTuple):
    """Inputs one API-alias cutover plan shares across every file."""

    workspace: p.Infra.RopeWorkspaceDsl
    sources: Mapping[Path, str]
    service_aliases: Mapping[Path, Mapping[str, str]]
    service_graph: Mapping[str, frozenset[str]]
    specs_by_file: Mapping[Path, Mapping[str, str]]
    specs_by_module: Mapping[str, Mapping[str, str]]
    service_projects: Mapping[str, Path]
    import_normalizer: p.Infra.SourceImportNormalizer | None


class _AliasFileContext(NamedTuple):
    """Typed identity of one file admitted to the alias cutover."""

    path: Path
    source: str
    local_aliases: Mapping[str, str]
    active_modules: Mapping[str, Mapping[str, str]]
    root_published_modules: frozenset[str]


class _PlannedAliasSource(NamedTuple):
    """One file's elected alias rewrite and its resulting source."""

    plan: p.Infra.CompatibilityAliasRewritePlan | None
    rewritten: str


class _NativeAliasCutover(NamedTuple):
    """Native inputs shared by one compatibility-alias inlining."""

    project: p.Infra.RopeProject
    resource: p.Infra.RopeResource
    module: p.Infra.RopeSourceModule
    working: Mapping[Path, str]
    binding: FlextInfraUtilitiesCompatibilityAliasValidation.Binding
    resources: tuple[p.Infra.RopeResource, ...]
    removal: tuple[int, int, str]


class _NativeScan(NamedTuple):
    """One native detection result bound to the current working view."""

    bindings: tuple[FlextInfraUtilitiesCompatibilityAliasValidation.Binding, ...]
    modules: Mapping[Path, p.Infra.RopeSourceModule]


class FlextInfraUtilitiesSemanticCutoverAliases(
    FlextInfraUtilitiesSemanticCutoverEdits,
):
    """Plan atomic removal of API and locally owned service aliases."""

    class _AliasEdit(NamedTuple):
        """One source replacement elected by the alias cutover."""

        start: int
        end: int
        text: str

    class _AliasSourceEditor:
        """Rewrite compatibility-alias bindings on the native scope owner."""

        def __init__(
            self,
            source: str,
            plan: p.Infra.CompatibilityAliasRewritePlan,
            tree: ast.Module,
        ) -> None:
            self.source = source
            self.plan = plan
            self.resolver = FlextInfraUtilitiesQualifiedNames.NativeQualifiedNames(tree)
            self.line_starts = [0]
            for line in source.splitlines(keepends=True):
                self.line_starts.append(self.line_starts[-1] + len(line))
            self.edits: list[FlextInfraUtilitiesSemanticCutoverAliases._AliasEdit] = []

        def rewrite(self) -> str:
            """Collect every elected edit and apply them to the source.

            Returns:
                The rewritten source.

            """
            for node in ast.walk(self.resolver.tree):
                if isinstance(node, ast.ImportFrom):
                    self._rewrite_import(node)
                elif isinstance(node, ast.Assign):
                    self._rewrite_assign(node)
                elif isinstance(node, ast.AnnAssign):
                    self._filter_exports(node)
                elif isinstance(node, ast.Name):
                    self._rewrite_name(node)
                elif isinstance(node, ast.Attribute):
                    self._rewrite_attribute(node)
            return self._apply()

        def _apply(self) -> str:
            kept: list[FlextInfraUtilitiesSemanticCutoverAliases._AliasEdit] = []
            for edit in sorted(self.edits, key=lambda item: (item.start, -item.end)):
                if any(
                    other.start <= edit.start and edit.end <= other.end
                    for other in kept
                ):
                    continue
                kept.append(edit)
            out = self.source
            for edit in sorted(kept, key=lambda item: item.start, reverse=True):
                out = out[: edit.start] + edit.text + out[edit.end :]
            return out

        def _offset(self, lineno: int, column: int) -> int:
            return self.line_starts[lineno - 1] + column

        def _span(self, node: ast.expr | ast.stmt) -> tuple[int, int]:
            end_lineno = node.end_lineno or node.lineno
            end_column = node.end_col_offset or 0
            return (
                self._offset(node.lineno, node.col_offset),
                self._offset(end_lineno, end_column),
            )

        def _text_of(self, node: ast.expr | ast.stmt) -> str:
            start, end = self._span(node)
            return self.source[start:end]

        def _record(self, start: int, end: int, text: str) -> None:
            self.edits.append(
                FlextInfraUtilitiesSemanticCutoverAliases._AliasEdit(
                    start,
                    end,
                    text,
                )
            )

        @staticmethod
        def _alias_text(name: str, asname: str | None) -> str:
            return f"{name} as {asname}" if asname else name

        def _rewrite_import(self, node: ast.ImportFrom) -> None:
            plan = self.plan
            if node.level or node.module is None:
                return
            rewrites = plan.import_aliases.get(node.module)
            if not rewrites or any(imported.name == "*" for imported in node.names):
                return
            retained: list[str] = []
            for imported in node.names:
                target = rewrites.get(imported.name)
                if target is None:
                    retained.append(self._alias_text(imported.name, imported.asname))
                elif imported.asname is None and target in plan.target_bindings:
                    continue
                else:
                    retained.append(self._alias_text(target, imported.asname))
            start, end = self._span(node)
            if not retained:
                self._record(start, end, "")
                return
            self._record(
                start,
                end,
                f"from {node.module} import {', '.join(retained)}",
            )

        def _rewrite_assign(self, node: ast.Assign) -> None:
            plan = self.plan
            if (
                len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Name)
                and plan.local_aliases.get(node.targets[0].id) == node.value.id
            ):
                start, end = self._span(node)
                self._record(start, end, "")
                return
            self._filter_exports(node)

        def _filter_exports(self, node: ast.Assign | ast.AnnAssign) -> None:
            targets = node.targets if isinstance(node, ast.Assign) else (node.target,)
            if (
                len(targets) != 1
                or not isinstance(targets[0], ast.Name)
                or targets[0].id != "__all__"
                or node.value is None
                or not isinstance(node.value, ast.List | ast.Tuple)
            ):
                return
            names = self.plan.local_aliases
            for element in node.value.elts:
                if not (
                    isinstance(element, ast.Constant)
                    and isinstance(element.value, str)
                    and element.value in names
                ):
                    continue
                start, end = self._span(element)
                if end < len(self.source) and self.source[end] == ",":
                    end += 1
                else:
                    before = start
                    while before > 0 and self.source[before - 1] in " \t":
                        before -= 1
                    if before > 0 and self.source[before - 1] == ",":
                        start = before - 1
                self._record(start, end, "")

        def _rewrite_name(self, node: ast.Name) -> None:
            self._require_module_access(node)
            matched = self._alias_target(node)
            if matched is None:
                return
            start, end = self._span(node)
            self._record(start, end, matched[0])

        def _rewrite_attribute(self, node: ast.Attribute) -> None:
            self._require_module_access(node)
            matched = self._alias_target(node)
            if matched is None:
                return
            target = matched[0]
            start, end = self._span(node)
            attr_start = end - len(node.attr)
            lexical = self._dotted(node)
            plan = self.plan
            if lexical is not None and "." in lexical:
                module, _, alias = lexical.rpartition(".")
                root = module.partition(".")[0]
                if (
                    module != root
                    and module in plan.root_published_modules
                    and plan.qualified_aliases.get(f"{root}.{alias}") == target
                ):
                    receiver = self.resolver.root(node)
                    if isinstance(receiver, ast.Name | ast.Attribute):
                        self._record(
                            start,
                            end,
                            f"{self._text_of(receiver)}.{target}",
                        )
                        return
            self._record(attr_start, end, target)

        @staticmethod
        def _dotted(node: ast.AST) -> str | None:
            parts: list[str] = []
            current: ast.AST = node
            while isinstance(current, ast.Attribute):
                parts.append(current.attr)
                current = current.value
            if not isinstance(current, ast.Name):
                return None
            parts.append(current.id)
            return ".".join(reversed(parts))

        def _require_module_access(self, node: ast.Name | ast.Attribute) -> None:
            plan = self.plan
            retired = {
                alias.rpartition(".")[2]
                for name, origin in self._qualified_names(node)
                if origin == self.resolver.IMPORT
                for alias in plan.qualified_aliases
                if alias.rpartition(".")[0] == name
            }
            if not retired:
                return
            parent = self.resolver.parent_of(node)
            if isinstance(parent, ast.ImportFrom | ast.alias):
                return
            if isinstance(parent, ast.Attribute) and parent.value is node:
                return
            message = "retiring module escape blocks alias cutover"
            call = (
                parent
                if isinstance(parent, ast.Call)
                else self.resolver.parent_of(parent)
                if isinstance(parent, ast.keyword)
                else None
            )
            argument = parent.value if isinstance(parent, ast.keyword) else node
            if isinstance(call, ast.Call) and call.args and call.args[0] is argument:
                reflectors = self.resolver.names(call.func)
                if reflectors and all(
                    origin in {"BUILTIN", "IMPORT"}
                    and name
                    in {
                        "builtins.getattr",
                        "builtins.hasattr",
                        "builtins.setattr",
                        "builtins.delattr",
                    }
                    for name, origin in reflectors
                ):
                    attribute = call.args[1] if len(call.args) > 1 else None
                    attribute_name = (
                        attribute.value
                        if isinstance(attribute, ast.Constant)
                        and isinstance(attribute.value, str)
                        else None
                    )
                    if attribute_name is None:
                        message = (
                            "unresolved reflective attribute on retiring alias module"
                        )
                        raise ValueError(message)
                    if attribute_name in retired:
                        message = (
                            f"reflective alias access blocks cutover: {attribute_name}"
                        )
                        raise ValueError(message)
                    return
            raise ValueError(message)

        def _alias_target(
            self, node: ast.Name | ast.Attribute
        ) -> tuple[str, str] | None:
            plan = self.plan
            names = self._qualified_names(node)
            if isinstance(node, ast.Name) and node.id in plan.upstream_aliases:
                if (node.lineno, node.col_offset) in plan.preserved_reads:
                    return None
                upstream = plan.upstream_aliases[node.id]
                upstream_read = any(
                    origin == self.resolver.IMPORT and name == upstream
                    for name, origin in names
                )
                names = frozenset(
                    (name, origin)
                    for name, origin in names
                    if not (origin == self.resolver.IMPORT and name == upstream)
                )
                if not names and upstream_read:
                    return (
                        self._checked_target(node, plan.local_aliases[node.id]),
                        node.id,
                    )
            matched = [
                (name, origin)
                for name, origin in names
                if name in plan.qualified_aliases
                and (
                    origin == self.resolver.IMPORT
                    or (
                        isinstance(node, ast.Name)
                        and origin == self.resolver.LOCAL
                        and name in plan.local_aliases
                    )
                )
            ]
            if not matched:
                return None
            targets = {plan.qualified_aliases[name] for name, _origin in matched}
            if len(matched) != len(names) or len(targets) != 1:
                message = (
                    "ambiguous qualified alias bindings: "
                    f"{sorted(name for name, _origin in names)}"
                )
                raise ValueError(message)
            return self._checked_target(node, targets.pop()), matched[0][0]

        def _qualified_names(
            self, node: ast.Name | ast.Attribute
        ) -> frozenset[tuple[str, str]]:
            names = self.resolver.names(node)
            plan = self.plan
            if isinstance(node, ast.Attribute) and any(
                name in plan.qualified_aliases
                or any(
                    name == alias.rpartition(".")[0] for alias in plan.qualified_aliases
                )
                or name
                in {
                    "builtins.getattr",
                    "builtins.hasattr",
                    "builtins.setattr",
                    "builtins.delattr",
                }
                for name, _origin in names
            ):
                return frozenset(
                    FlextInfraUtilitiesQualifiedNames.NativeQualifiedNames.prove_import_root(
                        names,
                        self.resolver.names(self.resolver.root(node)),
                    )
                )
            return frozenset(names)

        def _checked_target(self, node: ast.Name | ast.Attribute, target: str) -> str:
            plan = self.plan
            if isinstance(node, ast.Attribute):
                receiver = self.resolver.root(node)
                head = target.partition(".")[0]
                for _qualified, origin in self.resolver.scope_bindings(receiver, head):
                    if origin != self.resolver.IMPORT:
                        message = f"alias destination is shadowed: {head}"
                        raise ValueError(message)
                return target
            expected = {
                f"{alias.rpartition('.')[0]}.{target}"
                for alias, destination in plan.qualified_aliases.items()
                if destination == target and "." in alias
            }
            for qualified, origin in self.resolver.scope_bindings(node, target):
                if (origin == self.resolver.IMPORT and qualified in expected) or (
                    origin == self.resolver.LOCAL
                    and qualified == target
                    and target in plan.local_aliases.values()
                ):
                    continue
                message = f"alias destination is shadowed: {target}"
                raise ValueError(message)
            return target

    @classmethod
    def _rewrite_compatibility_alias_source(
        cls,
        source: str,
        plan: p.Infra.CompatibilityAliasRewritePlan,
        tree: ast.Module,
    ) -> str:
        """Rewrite compatibility aliases on the native scope owner.

        Returns:
            The rewritten source.

        """
        return cls._AliasSourceEditor(source, plan, tree).rewrite()

    @classmethod
    def _service_aliases(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> tuple[Mapping[Path, Mapping[str, str]], Mapping[str, frozenset[str]]]:
        """Elect local declarations by native identity and upstream service lineage.

        Returns:
            The selected local aliases and their snapshot import graph.

        Raises:
            ValueError: If the upstream kernel has no native service declaration.

        """
        candidates: MutableMapping[Path, ast.ClassDef] = {}
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_candidate_project(
            Path(workspace.rope_project.root.real_path),
            planned_sources=sources,
            source_project=workspace.rope_project,
        ) as source_project:
            for path, _source in cls._editable_sources(sources):
                if (
                    not path.is_relative_to(workspace.repository_root)
                    or path.parent.parent.name != c.Infra.DEFAULT_SRC_DIR
                    or path.parent / c.Infra.INIT_PY not in sources
                ):
                    continue
                module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
                    source_project.get_pymodule(
                        FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                            source_project, path
                        ),
                        force_errors=True,
                    )
                )
                declaration = cls._local_service_declaration(path, module=module)
                if declaration is not None:
                    candidates[path] = declaration
        if not candidates:
            return {}, {}
        # Native ancestry sees the pre-rebind declaration, never a self-reference.
        ancestry_sources = {
            path: cls._neutralize_service_alias(path, sources[path], declaration)
            for path, declaration in candidates.items()
        } | {path: source for path, source in sources.items() if path not in candidates}
        selected: MutableMapping[Path, Mapping[str, str]] = {}
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            workspace.rope_project, ancestry_sources
        ) as project:
            resource = project.find_module("flext_core")
            if resource is None:
                message = "service alias retirement requires the upstream kernel source"
                raise ValueError(message)
            kernel = (
                FlextInfraUtilitiesRopeCore
                .resolve_pymodule(
                    project,
                    resource,
                )
                .get_attribute("s")
                .get_object()
            )
            if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(kernel):
                message = "upstream service alias has no native class declaration"
                raise ValueError(message)
            for path, declaration in candidates.items():
                value = cls._published_service_declaration(project, path, declaration)
                if value is not None and cls._inherits_service_kernel(
                    value, kernel, declaration
                ):
                    selected[path] = {"s": declaration.name}
            graph, _modules = FlextInfraUtilitiesCodemodProject.snapshot_import_graph(
                project
            )
        return selected, graph

    @classmethod
    def _neutralize_service_alias(
        cls,
        path: Path,
        source: str,
        declaration: ast.ClassDef,
    ) -> str:
        """Drop the local ``s = Class`` binding for ancestry resolution.

        Returns:
            The source without the service alias assignment.

        Raises:
            ValueError: If the service alias assignment is absent.

        """
        binding = FlextInfraUtilitiesCompatibilityAliasValidation.Binding(
            path=path.resolve(),
            owner=None,
            name="s",
            target=declaration.name,
            offset=0,
            annotated=False,
        )
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(None, source)
        removal = FlextInfraUtilitiesCompatibilityAliasValidation.binding_removal(
            module,
            binding,
        )
        if removal is None:
            message = f"service alias assignment not found: {path}"
            raise ValueError(message)
        return cls._remove_alias_lines(source, removal)

    @staticmethod
    def _local_service_declaration(
        path: Path, *, module: p.Infra.RopeSourceModule
    ) -> ast.ClassDef | None:
        """Find an unambiguous exported local declaration replacing the kernel alias.

        Returns:
            The local service class, or None when this is not a service alias module.

        Raises:
            ValueError: If multiple assignments compete for the service alias.
            TypeError: If the elected assignment no longer names a class.

        """
        tree = module.get_ast()
        exports = FlextInfraUtilitiesRopeAnalysis.public_export_names_source(module)
        declarations = {
            node.name: node for node in tree.body if isinstance(node, ast.ClassDef)
        }
        assignments = tuple(
            node
            for node in tree.body
            if isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "s"
            and isinstance(node.value, ast.Name)
            and node.value.id in declarations
            and node.value.id in exports
            and "s" in exports
        )
        upstream = tuple(
            imported
            for node in tree.body
            if isinstance(node, ast.ImportFrom)
            and not node.level
            and node.module == "flext_core"
            for imported in node.names
            if imported.name == "s" and imported.asname is None
        )
        if len(assignments) != 1 or len(upstream) != 1:
            return None
        rebinds = tuple(
            node
            for node in tree.body
            if isinstance(node, c.Infra.AST_ASSIGNMENT_TYPES)
            and any(
                isinstance(target, ast.Name) and target.id == "s"
                for target in (
                    node.targets if isinstance(node, ast.Assign) else (node.target,)
                )
            )
        )
        if len(rebinds) != 1:
            message = f"ambiguous service alias assignments: {path}"
            raise ValueError(message)
        value = assignments[0].value
        if not isinstance(value, ast.Name):
            msg = f"ambiguous service alias assignments: {path}"
            raise TypeError(msg)
        return declarations[value.id]

    @staticmethod
    def _published_service_declaration(
        project: p.Infra.RopeProject,
        path: Path,
        declaration: ast.ClassDef,
    ) -> p.Infra.RopePyObject | None:
        """Authenticate a service class against its source and public namespace.

        Returns:
            The authenticated native class, or None for a non-class binding.

        Raises:
            ValueError: If the local declaration or its public export differs.

        """
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(
                path.relative_to(Path(project.root.real_path)).as_posix(),
            ),
        )
        value = module.get_attribute(declaration.name).get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(value):
            return None
        provider, scope = value.get_module(), value.get_scope()
        origin = provider.get_resource()
        if (
            origin is None
            or Path(origin.real_path).resolve() != path
            or scope.get_start() != declaration.lineno
        ):
            message = f"service alias target is not its local declaration: {path}"
            raise ValueError(message)
        namespace = project.find_module(path.parent.name)
        if namespace is None or (
            FlextInfraUtilitiesRopeCore
            .resolve_pymodule(project, namespace)
            .get_attribute(declaration.name)
            .get_object()
            != value
        ):
            message = f"named service foundation is not published by its root: {path}"
            raise ValueError(message)
        return value

    @staticmethod
    def _inherits_service_kernel(
        value: p.Infra.RopePyObject,
        kernel: p.Infra.RopePyObject,
        declaration: ast.ClassDef,
    ) -> bool:
        """Traverse native bases breadth-first without revisiting ancestry cycles.

        Declared bases are resolved one at a time, in order, before any of their
        ancestry, so a class naming the kernel directly never evaluates its other
        bases, whose MROs can span a whole facade.

        Returns:
            Whether the service class derives from the upstream kernel.

        """
        scope = (
            value.get_scope().parent
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(value)
            else None
        )
        for base in declaration.bases:
            symbol = (
                FlextInfraUtilitiesRopeRuntimeModules.resolve_symbol(
                    scope, base.value if isinstance(base, ast.Subscript) else base
                )
                if scope is not None
                else None
            )
            if symbol is not None and symbol.get_object() == kernel:
                return True
        pending = deque(FlextInfraUtilitiesDeclarationPayload.direct_bases(value))
        visited: list[p.Infra.RopePyObject] = []
        while pending:
            ancestor = pending.popleft()
            if ancestor == kernel:
                return True
            if ancestor in visited:
                continue
            visited.append(ancestor)
            pending.extend(FlextInfraUtilitiesDeclarationPayload.direct_bases(ancestor))
        return False

    @staticmethod
    def _upstream_alias_reads(
        tree: ast.Module,
        aliases: Mapping[str, str],
        source: str,
    ) -> tuple[Mapping[str, str], frozenset[tuple[int, int]]]:
        """Keep eager kernel reads, not delayed reads of the later local binding.

        Returns:
            Upstream aliases and source coordinates of their eager reads.

        """
        upstream = {
            imported.asname or imported.name: f"{node.module}.{imported.name}"
            for node in tree.body
            if isinstance(node, ast.ImportFrom) and node.module == "flext_core"
            for imported in node.names
            if imported.name == "s" and (imported.asname or imported.name) in aliases
        }
        rebinds = {
            node.targets[0].id: node.lineno
            for node in tree.body
            if isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and isinstance(node.value, ast.Name)
            and aliases.get(node.targets[0].id) == node.value.id
        }
        reads: set[tuple[int, int]] = set()
        pending: list[ast.AST] = list(tree.body)
        while pending:
            node = pending.pop()
            if isinstance(node, c.Infra.AST_CALLABLE_TYPES):
                pending.extend(node.args.defaults)
                pending.extend(
                    default for default in node.args.kw_defaults if default is not None
                )
                if not isinstance(node, ast.Lambda):
                    pending.extend(node.decorator_list)
                continue
            if (
                isinstance(node, ast.Name)
                and isinstance(node.ctx, ast.Load)
                and node.id in upstream
                and node.id in rebinds
                and node.lineno < rebinds[node.id]
            ):
                line = source.splitlines()[node.lineno - 1]
                column = len(line.encode("utf-8")[: node.col_offset].decode("utf-8"))
                reads.add((node.lineno, column))
            pending.extend(ast.iter_child_nodes(node))
        return upstream, frozenset(reads)

    @classmethod
    def _api_alias_specs(
        cls,
        root: Path,
        service_aliases: Mapping[Path, Mapping[str, str]],
        compat_aliases: Mapping[Path, Mapping[str, str]],
    ) -> p.Result[
        tuple[Mapping[Path, Mapping[str, str]], Mapping[str, Mapping[str, str]]]
    ]:
        """Index local aliases by declaration owner and importable namespace.

        Returns:
            The resulting ``p.Result[tuple[Mapping[Path, Mapping[str, str]],
                Mapping[str, Mapping[str, str]]]]``.

        """
        planned = r[
            tuple[Mapping[Path, Mapping[str, str]], Mapping[str, Mapping[str, str]]]
        ]
        specs_by_file: MutableMapping[Path, MutableMapping[str, str]] = {
            path: dict(aliases) for path, aliases in service_aliases.items()
        }
        for path, aliases in compat_aliases.items():
            specs_by_file.setdefault(path, {}).update(aliases)
        specs_by_module: MutableMapping[str, MutableMapping[str, str]] = {}
        for path, aliases in specs_by_file.items():
            relative = path.relative_to(root)
            source_index = relative.parts.index(c.Infra.DEFAULT_SRC_DIR)
            module_parts = (*relative.parts[source_index + 1 : -1], relative.stem)
            for import_module in (".".join(module_parts), module_parts[0]):
                current = specs_by_module.setdefault(import_module, {})
                for alias, target in aliases.items():
                    if current.setdefault(alias, target) != target:
                        return planned.fail(
                            f"ambiguous API alias {import_module}.{alias}"
                        )
        return planned.ok((specs_by_file, specs_by_module))

    @classmethod
    def _plan_api_aliases(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        import_normalizer: p.Infra.SourceImportNormalizer | None,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan service aliases and every compatibility alias through Rope.

        The existing service-alias route keeps its proof and refusal contract.
        Compatibility aliases that route cannot express (class attributes,
        dotted targets, annotated bindings, and files outside ``src``) are
        retired by native Rope inlining in the same coherent candidate.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]``.

        """
        service_aliases, service_graph = cls._service_aliases(workspace, sources)
        root = Path(workspace.repository_root).resolve()
        try:
            bindings = cls._compat_alias_bindings(
                sources,
                workspace.rope_project,
            )
        except ValueError as exc:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].fail(str(exc))
        legacy_aliases: dict[Path, dict[str, str]] = {}
        for binding in bindings:
            if cls._is_legacy_binding(binding, root):
                legacy_aliases.setdefault(binding.path, {})[binding.name] = (
                    binding.target
                )
        specs = cls._api_alias_specs(root, service_aliases, legacy_aliases)
        if specs.failure:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].from_failure(specs)
        specs_by_file, specs_by_module = specs.value
        legacy = cls._plan_api_alias_edits(
            _ApiAliasPlanInput(
                workspace=workspace,
                sources=sources,
                service_aliases=service_aliases,
                service_graph=service_graph,
                specs_by_file=specs_by_file,
                specs_by_module=specs_by_module,
                service_projects=cls._service_alias_projects(service_aliases),
                import_normalizer=import_normalizer,
            )
        )
        if legacy.failure:
            return legacy
        working = dict(sources)
        working.update((edit.file_path, edit.updated_source) for edit in legacy.value)
        native_candidates = any(
            not binding.import_alias and not cls._is_legacy_binding(binding, root)
            for binding in bindings
        )
        if native_candidates:
            native = cls._plan_native_compat_aliases(workspace, working)
            if native.failure:
                return native
            working.update(
                (edit.file_path, edit.updated_source) for edit in native.value
            )
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(
            tuple(
                m.Infra.SemanticMigrationEdit(
                    file_path=path,
                    original_source=sources[path],
                    updated_source=updated,
                    changes=("compat alias cutover",),
                )
                for path, updated in sorted(working.items())
                if updated != sources[path]
            )
        )

    @staticmethod
    def _is_legacy_binding(
        binding: FlextInfraUtilitiesCompatibilityAliasValidation.Binding,
        root: Path,
    ) -> bool:
        """Whether the existing module-level source editor owns the binding.

        Returns:
            True for a simple module-level alias inside ``src``.

        """
        return (
            binding.owner is None
            and not binding.annotated
            and not binding.import_alias
            and not binding.published
            and binding.target.isidentifier()
            and binding.path.is_relative_to(root)
            and c.Infra.DEFAULT_SRC_DIR in binding.path.relative_to(root).parts
        )

    @classmethod
    def _compat_alias_bindings(
        cls,
        sources: Mapping[Path, str],
        rope_project: p.Infra.RopeProject,
    ) -> tuple[FlextInfraUtilitiesCompatibilityAliasValidation.Binding, ...]:
        """Detect every compatibility-alias binding through native Rope.

        Returns:
            Every compatibility-alias binding in the governed source inventory.

        """
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            rope_project,
            sources,
        ) as project:
            return (
                FlextInfraUtilitiesCompatibilityAliasValidation.compat_alias_bindings(
                    sources,
                    project,
                )
            )

    @classmethod
    def _plan_native_compat_aliases(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Retire the remaining compatibility aliases with native Rope inlining.

        Returns:
            One edit per changed file, or the first native refusal.

        """
        working = dict(sources)
        while True:
            scanned = cls._scan_native_bindings(workspace, working)
            if scanned.failure:
                return r[tuple[p.Infra.SemanticMigrationEdit, ...]].from_failure(
                    scanned
                )
            bindings = scanned.value.bindings
            if not bindings:
                break
            applied = cls._retire_native_binding(
                workspace,
                working,
                scanned.value.modules,
                bindings[0],
            )
            if applied.failure:
                return r[tuple[p.Infra.SemanticMigrationEdit, ...]].from_failure(
                    applied
                )
            working.update(applied.value)
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(
            tuple(
                m.Infra.SemanticMigrationEdit(
                    file_path=path,
                    original_source=sources[path],
                    updated_source=updated,
                    changes=("native compat alias inline",),
                )
                for path, updated in sorted(working.items())
                if updated != sources[path]
            )
        )

    @classmethod
    def _scan_native_bindings(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        working: Mapping[Path, str],
    ) -> p.Result[_NativeScan]:
        """Detect the next native compatibility bindings in the working view.

        Returns:
            The resolved bindings and current modules, or the first refusal.

        """
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            workspace.rope_project, working
        ) as project:
            detect = (
                FlextInfraUtilitiesCompatibilityAliasValidation.compat_alias_bindings
            )
            try:
                detected = detect(working, project)
            except ValueError as exc:
                return r[_NativeScan].fail(str(exc))
            bindings = tuple(
                binding
                for binding in detected
                if not binding.import_alias and not binding.published
            )
            if not bindings:
                return r[_NativeScan].ok(_NativeScan(bindings=(), modules={}))
            modules = {
                path.resolve(): FlextInfraUtilitiesRopeCore.resolve_pymodule(
                    project,
                    FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                        project,
                        path,
                    ),
                )
                for path in working
            }
            root = Path(project.root.real_path).resolve()
            references = (
                FlextInfraUtilitiesCompatibilityAliasValidation.reference_names(modules)
            )
            bindings = tuple(
                binding
                for binding in bindings
                if cls._native_binding_observed(
                    binding,
                    root,
                    modules,
                    references,
                )
            )
            return r[_NativeScan].ok(_NativeScan(bindings=bindings, modules=modules))

    @classmethod
    def _native_binding_observed(
        cls,
        binding: FlextInfraUtilitiesCompatibilityAliasValidation.Binding,
        root: Path,
        modules: Mapping[Path, p.Infra.RopeSourceModule],
        references: frozenset[str],
    ) -> bool:
        """Whether a binding outside ``src`` is observable or reflective.

        Returns:
            True for governed ``src`` bindings and for outside bindings that are
            read, imported, or reachable by native reflection.

        """
        if (
            binding.path.is_relative_to(root)
            and c.Infra.DEFAULT_SRC_DIR in binding.path.relative_to(root).parts
        ):
            return True
        if binding.name in references:
            return True
        return FlextInfraUtilitiesCompatibilityAliasValidation.reflective_alias_access(
            modules,
            binding,
        )

    @classmethod
    def _retire_native_binding(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        working: Mapping[Path, str],
        modules: Mapping[Path, p.Infra.RopeSourceModule],
        binding: FlextInfraUtilitiesCompatibilityAliasValidation.Binding,
    ) -> p.Result[Mapping[Path, str]]:
        """Retire one native binding or return the first explicit refusal.

        Returns:
            The changed sources, or the first native refusal.

        """
        if FlextInfraUtilitiesCompatibilityAliasValidation.reflective_alias_access(
            modules,
            binding,
        ):
            return r[Mapping[Path, str]].fail(
                "reflective alias access blocks cutover: "
                f"{binding.name} in {binding.path}"
            )
        try:
            applied = cls._inline_compat_alias(workspace, working, binding)
        except ValueError as exc:
            return r[Mapping[Path, str]].fail(str(exc))
        if applied.failure:
            return applied
        if not applied.value:
            return r[Mapping[Path, str]].fail(
                "compatibility alias could not be retired: "
                f"{binding.path}:{binding.name}"
            )
        return applied

    @classmethod
    def _inline_compat_alias(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        working: Mapping[Path, str],
        binding: FlextInfraUtilitiesCompatibilityAliasValidation.Binding,
    ) -> p.Result[Mapping[Path, str]]:
        """Inline one compatibility alias into every consumer through Rope.

        Returns:
            The changed sources, or the first native refusal.

        """
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            workspace.rope_project, working
        ) as project:
            resource = FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                project,
                binding.path,
            )
            module = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
            removal = FlextInfraUtilitiesCompatibilityAliasValidation.binding_removal(
                module,
                binding,
            )
            if removal is None:
                return r[Mapping[Path, str]].ok({})
            resources = tuple(
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, path)
                for path in sorted(working)
            )
            if not FlextInfraUtilitiesCompatibilityAliasValidation.binding_has_uses(
                project,
                module,
                binding,
                resources,
            ):
                updated = dict(working)
                removed = cls._remove_alias_lines(
                    working[binding.path],
                    removal,
                )
                if binding.owner is None:
                    removed = cls._remove_alias_export(
                        project,
                        resource,
                        removed,
                        binding.name,
                    )
                updated[binding.path] = removed
                cls._organize_alias_imports(
                    project,
                    working,
                    updated,
                    (binding.path,),
                )
                return r[Mapping[Path, str]].ok(updated)
            return cls._inline_used_compat_alias(
                _NativeAliasCutover(
                    project=project,
                    resource=resource,
                    module=module,
                    working=working,
                    binding=binding,
                    resources=resources,
                    removal=removal,
                )
            )

    @classmethod
    def _inline_used_compat_alias(
        cls,
        request: _NativeAliasCutover,
    ) -> p.Result[Mapping[Path, str]]:
        """Inline a referenced alias and remove its declaration when Rope keeps it.

        Returns:
            The changed sources, or the first native refusal.

        """
        cls._ensure_source_folders(request.project, request.working)
        offset = FlextInfraUtilitiesCompatibilityAliasValidation.binding_offset(
            request.module,
            request.binding,
        )
        if offset is None:
            return r[Mapping[Path, str]].ok({})
        changes = FlextInfraUtilitiesRopeRuntimeRefactors.inline_variable_changes(
            request.project,
            request.resource,
            offset,
            resources=request.resources,
            remove=False,
        )
        members = FlextInfraUtilitiesRopeRuntimeRefactors.change_set_members(
            changes.changes,
            "compat alias inlining returned a non-content change: "
            f"{request.binding.path}:{request.binding.name}",
        )
        if members.failure:
            return r[Mapping[Path, str]].from_failure(members)
        updated: dict[Path, str] = {}
        for change in members.value:
            changed = Path(change.resource.real_path).resolve()
            if changed not in request.working:
                return r[Mapping[Path, str]].fail(
                    "compatibility alias consumer is outside captured "
                    f"inventory: {changed}"
                )
            updated[changed] = change.new_contents
        current_source = updated.get(
            request.binding.path,
            request.working[request.binding.path],
        )
        updated[request.binding.path] = cls._remove_alias_lines(
            current_source,
            request.removal,
        )
        if request.binding.owner is None:
            current_source = updated.get(
                request.binding.path,
                request.working[request.binding.path],
            )
            updated[request.binding.path] = cls._remove_alias_export(
                request.project,
                request.resource,
                current_source,
                request.binding.name,
            )
        cls._organize_alias_imports(
            request.project,
            request.working,
            updated,
            tuple(updated),
        )
        return r[Mapping[Path, str]].ok(updated)

    @staticmethod
    def _organize_alias_imports(
        project: p.Infra.RopeProject,
        working: Mapping[Path, str],
        updated: MutableMapping[Path, str],
        paths: tuple[Path, ...],
    ) -> None:
        """Organize imports of every file changed by one alias cutover."""
        combined = {**working, **updated}
        snapshot = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
            project,
            combined,
        )
        try:
            organizer = FlextInfraUtilitiesRopeRuntimeModules.import_organizer(snapshot)
            for path in sorted({item.resolve() for item in paths}):
                if path not in updated:
                    continue
                if updated[path].startswith(c.Infra.AUTOGEN_MARKER):
                    continue
                native = organizer.organize_imports(
                    FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                        snapshot,
                        path,
                    )
                )
                if native is None:
                    continue
                members = FlextInfraUtilitiesRopeRuntimeRefactors.change_set_members(
                    native.changes,
                    "compat alias import organization returned a non-content "
                    f"change: {path}",
                )
                for change in members.unwrap():
                    changed = Path(change.resource.real_path).resolve()
                    updated[changed] = change.new_contents
        finally:
            snapshot.close()

    @classmethod
    def _remove_alias_export(
        cls,
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        source: str,
        name: str,
    ) -> str:
        """Remove one alias name from the module ``__all__`` literal.

        Returns:
            The source without the alias export entry.

        """
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project,
            source,
            resource=resource,
        )
        span = FlextInfraUtilitiesCompatibilityAliasValidation.export_removal(
            module,
            name,
        )
        if span is None:
            return source
        return FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource,
            source,
            (m.Infra.SourceRewrite(start=span[0], end=span[1], text=""),),
        ).new_contents

    @staticmethod
    def _ensure_source_folders(
        project: p.Infra.RopeProject,
        paths: Mapping[Path, str],
    ) -> None:
        """Elect the ``src`` roots of planned sources not yet on disk."""
        root = Path(project.root.real_path).resolve()
        existing = {folder.path for folder in project.get_source_folders()}
        added: set[str] = set()
        for path in paths:
            resolved = Path(path).resolve()
            if not resolved.is_relative_to(root):
                continue
            source_root = next(
                (
                    parent
                    for parent in resolved.parents
                    if parent.name == c.Infra.DEFAULT_SRC_DIR
                ),
                None,
            )
            if source_root is None:
                continue
            relative = source_root.relative_to(root).as_posix()
            if relative and relative not in existing:
                added.add(relative)
        if added:
            project.get_prefs().set(
                "source_folders",
                value=sorted(existing | added),
            )

    @staticmethod
    def _remove_alias_lines(
        source: str,
        removal: tuple[int, int, str],
    ) -> str:
        """Remove one alias statement's exact line span.

        Returns:
            The source without the alias statement.

        """
        first_line, last_line, replacement = removal
        lines = source.splitlines(keepends=True)
        if last_line > len(lines) or first_line < 1:
            return source
        start = sum(len(line) for line in lines[: first_line - 1])
        end = sum(len(line) for line in lines[:last_line])
        return source[:start] + replacement + source[end:]

    @classmethod
    def _plan_api_alias_edits(
        cls,
        request: _ApiAliasPlanInput,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan the complete alias cutover over one authenticated source view.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]``.

        """
        root = request.workspace.repository_root
        source_project = request.workspace.rope_project
        root_published_modules = frozenset(
            module
            for module in request.service_projects
            if "." in module
            and any(
                request.specs_by_module.get(module.split(".", 1)[0], {}).get(alias)
                == target
                for alias, target in request.specs_by_module.get(module, {}).items()
            )
        )
        editable = tuple(cls._editable_sources(request.sources))
        planned: dict[
            Path, tuple[p.Infra.CompatibilityAliasRewritePlan | None, str]
        ] = {}
        consumer_projects: dict[Path, Path | None] = {}
        for path, source in editable:
            consumer_project = FlextInfraUtilitiesProjectDiscovery.nearest_project_root(
                root,
                path,
                source_project=source_project,
            )
            active_modules = cls._consumer_alias_modules(
                request.specs_by_module, request.service_projects, consumer_project
            )
            consumer_projects[path] = consumer_project
            try:
                item = cls._planned_alias_source(
                    _AliasFileContext(
                        path=path,
                        source=source,
                        local_aliases=request.specs_by_file.get(path, {}),
                        active_modules=active_modules,
                        root_published_modules=root_published_modules,
                    )
                )
            except Exception as exc:
                if any(module in request.service_projects for module in active_modules):
                    raise
                return r[tuple[p.Infra.SemanticMigrationEdit, ...]].fail(
                    str(exc), exception=exc
                )
            planned[path] = (item.plan, item.rewritten)
        # Import normalization authenticates the whole projected project, so the
        # owner retirement that removes a self-referential service alias is
        # visible before any consumer import is resolved.
        rewritten_sources = {
            **request.sources,
            **{
                path: rewritten
                for path, (_plan, rewritten) in planned.items()
                if rewritten != request.sources[path]
            },
        }

        def rewrite(path: Path, source: str) -> p.Result[t.Infra.TransformResult]:
            plan, rewritten = planned[path]
            if plan is None:
                return r[t.Infra.TransformResult].ok((source, ()))
            local_aliases = request.specs_by_file.get(path, {})
            consumer_project = consumer_projects[path]
            if rewritten != source and (
                path in request.service_aliases
                or any(
                    module in request.service_projects for module in plan.import_aliases
                )
            ):
                if consumer_project is None or request.import_normalizer is None:
                    message = (
                        "service alias consumer requires its project owner "
                        f"and import normalizer: {path}"
                    )
                    return r[t.Infra.TransformResult].fail(message)
                normalized = request.import_normalizer(
                    file_path=path,
                    source=rewritten,
                    project_root=consumer_project,
                    import_graph=request.service_graph,
                    sources=rewritten_sources,
                )
                if normalized.failure:
                    return r[t.Infra.TransformResult].from_failure(normalized)
                rewritten = normalized.value
            FlextInfraUtilitiesCompatibilityAliasValidation.require_zero_compatibility_alias_residue(
                rewritten,
                path,
                qualified_aliases=plan.qualified_aliases,
                exported_aliases=frozenset(local_aliases),
            )
            return r[t.Infra.TransformResult].ok((
                rewritten,
                tuple(
                    f"rewired {alias} to {target}"
                    for alias, target in sorted(plan.qualified_aliases.items())
                ),
            ))

        return cls._semantic_checked_edits(editable, rewrite)

    @classmethod
    def _planned_alias_source(
        cls,
        context: _AliasFileContext,
    ) -> _PlannedAliasSource:
        """Bind one file source to its planned alias cutover.

        Returns:
            The file's planned rewrite, or its unchanged source.

        """
        tree = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            None,
            context.source,
        ).get_ast()
        plan = cls._compatibility_alias_plan(context, tree)
        return _PlannedAliasSource(
            plan=plan,
            rewritten=(
                context.source
                if plan is None
                else cls._rewrite_compatibility_alias_source(
                    context.source,
                    plan,
                    tree,
                )
            ),
        )

    @classmethod
    def _compatibility_alias_plan(
        cls,
        context: _AliasFileContext,
        tree: ast.Module,
    ) -> p.Infra.CompatibilityAliasRewritePlan | None:
        """Bind one typed alias rewrite intent before any source changes.

        Returns:
            The elected rewrite, or no intent when the module has no aliases.

        """
        import_aliases: MutableMapping[str, MutableMapping[str, str]] = {}
        attribute_aliases: MutableMapping[tuple[str, str], str] = {}
        qualified_aliases = dict(context.local_aliases)
        qualified_aliases.update(
            (f"{module}.{alias}", target)
            for module, aliases in context.active_modules.items()
            for alias, target in aliases.items()
        )
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                selected = cls._import_from_aliases(node, context.active_modules)
                if selected and node.module is not None:
                    import_aliases.setdefault(node.module, {}).update(selected)
                    qualified_aliases.update(
                        (f"{node.module}.{name}", target)
                        for name, target in selected.items()
                    )
            elif isinstance(node, ast.Import):
                attribute_aliases.update(
                    ((imported.asname or imported.name, alias), target)
                    for imported in node.names
                    for alias, target in context.active_modules.get(
                        imported.name, {}
                    ).items()
                )
        if not qualified_aliases:
            return None
        FlextInfraUtilitiesCompatibilityAliasValidation.require_static_compatibility_alias_exports(
            context.source, context.path, frozenset(context.local_aliases)
        )
        upstream_aliases, preserved_reads = cls._upstream_alias_reads(
            tree, context.local_aliases, context.source
        )
        return m.Infra.CompatibilityAliasRewritePlan(
            local_aliases=context.local_aliases,
            import_aliases=import_aliases,
            attribute_aliases=attribute_aliases,
            qualified_aliases=qualified_aliases,
            target_bindings=cls._bound_names(tree),
            upstream_aliases=upstream_aliases,
            preserved_reads=preserved_reads,
            root_published_modules=context.root_published_modules,
        )

    @staticmethod
    def _service_alias_projects(
        service_aliases: Mapping[Path, Mapping[str, str]],
    ) -> Mapping[str, Path]:
        """Index both the declaring service module and its root namespace.

        Returns:
            The project that owns each importable service alias namespace.

        """
        return {
            module: path.parent.parent.parent
            for path in service_aliases
            for module in (f"{path.parent.name}.{path.stem}", path.parent.name)
        }

    @staticmethod
    def _consumer_alias_modules(
        modules: Mapping[str, Mapping[str, str]],
        service_projects: Mapping[str, Path],
        consumer_project: Path | None,
    ) -> Mapping[str, Mapping[str, str]]:
        """Keep local service aliases scoped to consumers in the owning project.

        Returns:
            The alias mapping visible to this consumer.

        """
        return {
            module: {
                alias: target
                for alias, target in aliases.items()
                if module not in service_projects
                or alias != "s"
                or consumer_project == service_projects[module]
            }
            for module, aliases in modules.items()
        }

    @staticmethod
    def _import_from_aliases(
        node: ast.ImportFrom, modules: Mapping[str, Mapping[str, str]]
    ) -> Mapping[str, str]:
        """Resolve explicit alias imports without accepting renamed bindings.

        Returns:
            The imported alias names and their elected targets.

        Raises:
            ValueError: If a compatibility alias import is renamed locally.

        """
        if node.module is None or node.module not in modules:
            return {}
        selected: dict[str, str] = {}
        for imported in node.names:
            target = modules[node.module].get(imported.name)
            if target is None:
                continue
            if imported.asname is not None:
                msg = (
                    "ambiguous compatibility import alias "
                    f"{imported.name} as {imported.asname}"
                )
                raise ValueError(msg)
            selected[imported.name] = target
        return selected

    @staticmethod
    def _bound_names(tree: ast.Module) -> frozenset[str]:
        """Return statically bound module names for redundant-import removal.

        Returns:
            Statically bound module names for redundant-import removal.

        """
        names: set[str] = set()
        for node in tree.body:
            if isinstance(node, c.Infra.AST_DEFINITION_TYPES):
                names.add(node.name)
            elif isinstance(node, ast.ImportFrom):
                names.update(item.asname or item.name for item in node.names)
            elif isinstance(node, ast.Import):
                names.update(
                    item.asname or item.name.split(".")[0] for item in node.names
                )
        return frozenset(names)


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverAliases"]
