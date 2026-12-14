"""Classify imported bindings using one native source index per revision.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path
from textwrap import fill

from flext_infra import _models, _utilities, c, codegen, m, p, u
from flext_infra._utilities import _rope


class _Bindings:
    """Prove the use of each imported name before changing its binding."""

    def __init__(self, module: p.Infra.RopePyModule) -> None:
        self.module = module
        self.source = module.source_code
        self.guarded: list[str] = []
        self.reserved: set[str] = set()
        self.scope = module.get_scope()
        self.index = module.get_source_binding_index()
        self.public = self.index.assignment_string_sequence("__all__") or ()
        self.declarations = self.index.import_bindings()
        self.imports = self.index.import_layouts(scope=self.scope)
        self.members = self.index.accessed_names()
        self.guard = self._typing_guard()
        self.regions = self._static_regions() if self.guard else set()

    def _reads(
        self, provider: str, name: str, local: str
    ) -> tuple[p.Infra.RopeSourceFragment, ...]:
        if local in self.public or local not in self.members:
            return ()
        binding = self.scope.lookup(local)
        if (
            not isinstance(binding, p.Infra.RopeImportedName)
            or binding.imported_name != name
            or binding.imported_module.module_name != provider
            or binding.imported_module.level
            or self.index.quoted_annotation_references(local)
        ):
            return ()
        uses = self.index.name_references(local)
        return uses if all(ref.context.access == "read" for ref in uses) else ()

    def _static_regions(self) -> set[tuple[int, int]]:
        # Fields with custom construction can participate in schema building.
        regions: set[tuple[int, int]] = set()
        pending = list(self.scope.get_scopes())
        while pending:
            scope = pending.pop()
            if scope.get_kind() != "Class":
                continue
            pending.extend(scope.get_scopes())
            layout = self.index.class_layout(scope)
            if not (layout.bases or layout.keywords or layout.decorators):
                regions.update(
                    item.annotation
                    for item in self.index.assignment_layouts(scope)
                    if item.annotation is not None
                )
        return regions

    def _static(self, ref: p.Infra.RopeSourceFragment) -> bool:
        if any(left <= ref.start and ref.end <= right for left, right in self.regions):
            return True
        if ref.context.role not in {"return-annotation", "parameter-annotation"}:
            return False
        transparent = {
            self.scope.lookup(name)
            for name in ("staticmethod", "classmethod", "property")
            if name not in self.scope.get_defined_names()
        }
        return all(
            binding is not None and binding in transparent
            for binding in self.index.decorator_bindings(ref.context.structural_scope)
        )

    def _typing_guard(self) -> tuple[int, str, str] | None:
        if not any(
            item.module_name == "__future__"
            and any(name == "annotations" for name, _, _ in item.aliases)
            for item in self.imports
        ) or self.members & {
            "get_type_hints",
            "get_annotations",
            "__annotations__",
        }:
            return None
        if any(
            name in {"get_type_hints", "get_annotations"}
            and (alias or name) in self.members
            for entry in self.index.import_layouts()
            for name, alias, _ in entry.aliases
        ):
            return None
        lines = self.module.lines
        position = lines.get_line_end(
            lines.get_line_number(self.imports[-1].region[1] - 1)
        )
        for entry in self.imports:
            if entry.module_name != "typing" or entry.level:
                continue
            for name, alias, _ in entry.aliases:
                if name != "TYPE_CHECKING":
                    continue
                local = alias or name
                binding = self.scope.lookup(local)
                if (
                    isinstance(binding, p.Infra.RopeImportedName)
                    and binding.imported_module.module_name == "typing"
                    and binding.imported_name == name
                ):
                    return position, "", local
        if self.scope.lookup("TYPE_CHECKING") is None:
            return position, "\nfrom typing import TYPE_CHECKING", "TYPE_CHECKING"
        return None

    @staticmethod
    def _deferred(ref: p.Infra.RopeSourceFragment) -> bool:
        context = ref.context
        return context.role in {"function-body", "lambda-body"} or (
            context.role in {"comprehension-first-iter", "comprehension-inner"}
            and context.structural_scope.get_kind() == "Function"
        )

    def _available(self, provider: str, start: int) -> bool:
        parent, _, receiver = provider.rpartition(".")
        if receiver in self.reserved:
            return False
        existing = self.scope.lookup(receiver)
        declarations = self.declarations.get(receiver, ())
        if existing is None:
            return not declarations and receiver not in self.members
        if len(declarations) != 1 or declarations[0] not in self.imports:
            return False
        return (
            not parent
            and isinstance(existing, p.Infra.RopeImportedModule)
            and existing.module_name == provider
            and not existing.level
            and declarations[0].region[0] < start
        )

    def _split(
        self,
        entry: p.Infra.RopeSourceImportLayout,
        provider: str,
        routes: Mapping[str, tuple[str, ...]],
    ) -> list[p.Infra.SourceRewrite]:
        start, end = entry.region
        if (
            "#" in self.source[start:end]
            or self.source[end:].partition("\n")[0].strip()
        ):
            return []
        kept: list[str] = []
        static: list[str] = []
        edits: list[p.Infra.SourceRewrite] = []
        receiver = provider.rpartition(".")[2]
        available = self._available(provider, start)
        for name, alias, region in entry.aliases:
            token = self.source[slice(*region)]
            uses: tuple[p.Infra.RopeSourceFragment, ...] = ()
            if name not in {alias, "*"}:
                uses = self._reads(provider, name, alias or name)
            if uses and self.guard and all(self._static(ref) for ref in uses):
                static.append(token)
            elif (
                available
                and name in routes
                and (alias or name) != receiver
                and uses
                and all(
                    (
                        self._deferred(ref)
                        or ref.context.role == "type-alias-value"
                        or (self.guard is not None and self._static(ref))
                    )
                    and ref.context.environment.lookup(receiver)
                    is self.scope.lookup(receiver)
                    for ref in uses
                )
            ):
                edits.extend(
                    _models.FlextInfraModelsTransformers.SourceRewrite(
                        start=ref.start, end=ref.end, text=f"{receiver}.{name}"
                    )
                    for ref in uses
                )
            else:
                kept.append(token)
        if not static and not edits:
            return []
        prefix = f"from {provider} import "
        lines: list[str] = []
        if edits and self.scope.lookup(receiver) is None:
            parent = provider.rpartition(".")[0]
            lines.append(
                f"from {parent} import {receiver}" if parent else f"import {receiver}"
            )
            self.reserved.add(receiver)
        if kept:
            lines.append(prefix + ", ".join(kept))
        if static:
            self.guarded.append(f"    {prefix}{', '.join(static)}\n")
        edits.append(
            _models.FlextInfraModelsTransformers.SourceRewrite(
                start=start, end=end, text="\n".join(lines)
            )
        )
        return edits

    def imports_for(
        self, policy: FlextInfraUtilitiesImportLawLazy
    ) -> list[p.Infra.SourceRewrite]:
        rewrite = _models.FlextInfraModelsTransformers.SourceRewrite
        edits: list[p.Infra.SourceRewrite] = []
        grouped: dict[str, list[p.Infra.SourceRewrite]] = defaultdict(list)
        blocked: set[str] = set()
        for entry in self.imports:
            provider = entry.module_name
            if not provider or entry.level or not entry.module_region:
                continue
            if any(
                self.declarations.get(alias or name) != (entry,)
                for name, alias, _ in entry.aliases
            ):
                continue
            parent, _, leaf = provider.rpartition(".")
            routes = policy.exports(provider)
            if not routes and parent and (outer := policy.exports(parent)):
                left, right = entry.module_region
                if all(
                    outer.get(name) in {("." + leaf,), ("." + leaf, name)}
                    for name, _, _ in entry.aliases
                ) and policy.declares(provider, entry):
                    grouped[parent].append(rewrite(start=left, end=right, text=parent))
                else:
                    blocked.add(parent)
            edits.extend(self._split(entry, provider, routes))
        redirects = [
            edit for key in sorted(grouped.keys() - blocked) for edit in grouped[key]
        ]
        if redirects:
            return redirects
        if self.guarded and self.guard:
            position, header, guard = self.guard
            edits.append(
                rewrite(
                    start=position,
                    end=position,
                    text=f"{header}\n\nif {guard}:\n" + "".join(self.guarded),
                )
            )
        return edits

    def _factories(self, pattern: str) -> dict[tuple[int, int], str]:
        finder = _rope.FlextInfraUtilitiesRopeRuntime.semantic_finder(self.module)
        return {
            match.get_region(): self.source[slice(*match.get_capture_region("owner"))]
            for match in finder.get_matches(pattern)
        }

    def emissions(self, project: p.Infra.RopeProject) -> list[p.Infra.SourceRewrite]:
        factories = self._factories("${owner}.fetch_logger(__name__)")
        for scope in self.scope.get_scopes():
            if scope.get_kind() != "Class" or "__name__" in scope.get_defined_names():
                continue
            for item in self.index.assignment_layouts(scope):
                if (
                    item.value is None
                    or item.value not in factories
                    or len(item.targets) != 1
                ):
                    continue
                receiver = factories[item.value]
                if not isinstance(
                    self.scope.lookup(receiver), p.Infra.RopeImportedName
                ):
                    continue
                if scope.lookup(receiver) is not self.scope.lookup(receiver):
                    continue
                changes = self._emissions(project, scope, item, receiver)
                if changes:
                    return changes
        return []

    def _emissions(
        self,
        project: p.Infra.RopeProject,
        scope: p.Infra.RopeScope,
        item: p.Infra.RopeSourceAssignmentLayout,
        receiver: str,
    ) -> list[p.Infra.SourceRewrite]:
        name, target = item.targets[0]
        binding = scope.lookup(name)
        if (
            not name.startswith("_")
            or name.startswith("__")
            or binding is None
            or item.value is None
        ):
            return []
        runtime = _rope.FlextInfraUtilitiesRopeRuntime
        finder = runtime.create_occurrence_finder(
            project, name, binding, imports=False, in_hierarchy=True
        )
        primary = {
            ref.get_primary_range()
            for ref in finder.find_occurrences(pymodule=self.module)
            if ref.get_word_range() != target
        }
        lexical = runtime.lexical_occurrence_finder(project, name)
        if not primary or primary != {
            ref.get_primary_range()
            for ref in lexical.find_occurrences(pymodule=self.module)
            if ref.get_word_range() != target
        }:
            return []
        factory = self.source[slice(*item.value)]
        rewrite = _models.FlextInfraModelsTransformers.SourceRewrite
        edits: list[p.Infra.SourceRewrite] = []
        for ref in self.index.fragments:
            if (ref.start, ref.end) not in primary:
                continue
            if not self._emission(ref, scope, receiver):
                return []
            edits.append(rewrite(start=ref.start, end=ref.end, text=factory))
        start, end = item.region
        line = self.module.lines.get_line_start(
            self.module.lines.get_line_number(start)
        )
        if (
            len(edits) != len(primary)
            or self.source[line:start].strip()
            or self.source[end:].partition("\n")[0].strip()
        ):
            return []
        edits.append(rewrite(start=line, end=end, text=""))
        return edits

    def _emission(
        self, ref: p.Infra.RopeSourceFragment, scope: p.Infra.RopeScope, receiver: str
    ) -> bool:
        context = ref.context
        if (
            context.structural_scope.parent is not scope
            or context.access != "read"
            or not self._deferred(ref)
        ):
            return False
        if any(
            context.environment.lookup(key) is not self.scope.lookup(key)
            for key in (receiver, "__name__")
        ):
            return False
        return any(
            call.start == ref.start
            and call.end > ref.end
            and call.depth + 1 == ref.depth
            and _rope.FlextInfraUtilitiesRopeRuntime.word_is_function_call(
                self.source, call.end - 1
            )
            for call in self.index.fragments
            if call.context.access == "read"
        )

    def _singleton_type(
        self,
        assignment: p.Infra.RopeSourceAssignmentLayout,
        factories: Mapping[tuple[int, int], str],
    ) -> str | None:
        """Keep the declared protocol when a concrete class owns the factory.

        Returns:
            The public type name, or None for an unresolved factory.

        """
        if assignment.value is None or len(assignment.targets) != 1:
            return None
        factory = factories.get(assignment.value)
        if not factory or not factory.isidentifier():
            return None
        binding = self.scope.lookup(factory)
        if binding is None or not isinstance(
            binding.get_object(), p.Infra.RopeSourceClass
        ):
            return None
        owner = (
            self.source[slice(*assignment.annotation)]
            if assignment.annotation is not None
            else factory
        )
        return owner if all(part.isidentifier() for part in owner.split(".")) else None

    def singleton(
        self, leaf: str, routes: Mapping[str, tuple[str, ...]]
    ) -> list[p.Infra.SourceRewrite]:
        if not self.guard or self.scope.lookup("__getattr__") is not None:
            return []
        factories = self._factories("${owner}.fetch_global()")
        for name in self.public:
            if routes.get(name) not in {("." + leaf,), ("." + leaf, name)}:
                continue
            assignments = self.index.assignment_layouts(name=name)
            if len(assignments) != 1:
                continue
            assignment = assignments[0]
            owner = self._singleton_type(assignment, factories)
            if owner is None or assignment.value is None:
                continue
            value = self.source[slice(*assignment.value)]
            start, end = assignment.region
            if any(
                not start <= ref.start < end for ref in self.index.name_references(name)
            ):
                continue
            position, header, guard = self.guard
            if start <= position:
                continue
            rewrite = _models.FlextInfraModelsTransformers.SourceRewrite
            edits: list[p.Infra.SourceRewrite] = (
                [rewrite(start=position, end=position, text=header)] if header else []
            )
            edits.append(
                rewrite(start=start, end=end, text=f"if {guard}:\n    {name}: {owner}")
            )
            if assignment.attribute_docstring is not None:
                left, end = assignment.attribute_docstring
                doc = self.source[left:end]
                if (
                    doc.startswith(('"""', "'''"))
                    and doc.endswith(doc[:3])
                    and "\n" not in doc
                    and "\\" not in doc
                ):
                    doc = fill(
                        doc,
                        break_long_words=False,
                        break_on_hyphens=False,
                        subsequent_indent="    ",
                    )
                edits.append(rewrite(start=left, end=end, text="    " + doc))
            edits.append(
                rewrite(
                    start=end,
                    end=end,
                    text=(
                        f"\n\ndef __getattr__(name: str) -> {owner}:\n"
                        '    """Resolve the public singleton on first access.\n\n'
                        "    Returns:\n"
                        "        The shared instance.\n\n"
                        "    Raises:\n"
                        "        AttributeError: For any other name.\n\n"
                        '    """\n'
                        f'    if name == "{name}":\n        return {value}\n'
                        "    raise AttributeError(name)"
                    ),
                )
            )
            return edits
        return []


class FlextInfraUtilitiesImportLawLazy:
    """Resolve generated exports through the current workspace only."""

    def __init__(self, workspace: p.Infra.RopeWorkspaceDsl, paths: set[Path]) -> None:
        """Keep package identities and source states local to this planning pass."""
        self.workspace = workspace
        self.paths = paths
        self.adapters: dict[Path, dict[str, str]] = {}
        self.protected = self._bootstrap(workspace, paths)
        self.inputs: dict[Path, p.Cli.AtomicFileState] = {}
        self.dependencies = {
            plan.path: plan.inputs for plan in workspace.rope_project.source_plans
        }
        self.routes: dict[str, dict[str, tuple[str, ...]]] = {}
        self.publishers: dict[str, p.Infra.WorkspaceSnapshotSource] = {}

    @staticmethod
    def _bootstrap(
        workspace: p.Infra.RopeWorkspaceDsl, paths: set[Path]
    ) -> dict[Path, p.Cli.AtomicFileState]:
        runtime = _rope.FlextInfraUtilitiesRopeRuntime
        project = workspace.rope_project
        pending = [c.Infra.LAZY_BOOTSTRAP_MODULE]
        protected: dict[Path, p.Cli.AtomicFileState] = {}
        while pending:
            name = pending.pop()
            resource = project.find_module(name)
            if resource is None:
                continue
            path = Path(resource.real_path)
            package = name.rpartition(".")[0]
            if resource.is_folder():
                path /= c.Infra.INIT_PY
                package = name
            if path not in paths or path in protected:
                continue
            entry = u.Infra.workspace_source(workspace.snapshot, path)
            protected[path] = entry.state
            module = runtime.build_string_module(project, entry.text)
            imports = runtime.module_imports_for_pymodule(project, module)
            pending.extend(
                _rope.FlextInfraUtilitiesRopeImports.imported_module_paths(
                    imports, current_package=package
                )
            )
        return protected

    def inputs_for(self, path: Path) -> tuple[p.Cli.AtomicFileState, ...]:
        """Include the original witnesses of every consumed candidate.

        Returns:
            Direct and inherited states for atomic publication.

        """
        inputs = self.inputs | self.protected
        states = list(inputs.values())
        pending = [path, *inputs]
        seen: set[Path] = set()
        while pending:
            current = pending.pop()
            if current in seen:
                continue
            seen.add(current)
            for state in self.dependencies.get(current, ()):
                states.append(state)
                pending.append(state.path)
        return tuple(states)

    def _source(
        self, name: str, *, package: bool
    ) -> p.Infra.WorkspaceSnapshotSource | None:
        resource = self.workspace.rope_project.find_module(name)
        if resource is None or resource.is_folder() != package:
            return None
        path = Path(resource.real_path)
        if package:
            path /= c.Infra.INIT_PY
        if path not in self.paths:
            return None
        item = u.Infra.workspace_source(self.workspace.snapshot, path)
        return item if item.module == name else None

    def declares(self, provider: str, entry: p.Infra.RopeSourceImportLayout) -> bool:
        """Require a binding behind every redirected package export.

        Returns:
            Whether Rope found all imported names in the original provider.

        """
        item = self._source(provider, package=False)
        if item is None:
            return False
        self.inputs[item.path] = item.state
        module = _rope.FlextInfraUtilitiesRopeRuntime.build_string_module(
            self.workspace.rope_project, item.text
        )
        names = module.get_scope().get_defined_names()
        return all(name in names for name, _, _ in entry.aliases)

    def exports(self, package: str) -> Mapping[str, tuple[str, ...]]:
        """Read providers with a native installer and matching public declaration.

        Returns:
            Authenticated lazy targets of the resolved package.

        """
        if package not in self.routes:
            self.routes[package] = self._resolve(package)
        if package in self.publishers:
            item = self.publishers[package]
            self.inputs[item.path] = item.state
        return self.routes[package]

    def _resolve(self, package: str) -> dict[str, tuple[str, ...]]:
        item = self._source(package, package=True)
        if item is None:
            return {}
        self.publishers[package] = item
        module = _rope.FlextInfraUtilitiesRopeRuntime.build_string_module(
            self.workspace.rope_project, item.text
        )
        index = module.get_source_binding_index()
        maps = index.string_mapping_arguments(
            "install_lazy_exports", c.Infra.LAZY_EXPORT_MAPPING_ARGUMENT_INDEX
        )
        public = frozenset(index.assignment_string_sequence("__all__") or ())
        if len(maps) != 1:
            return {}
        installer = maps[0].callee_binding
        if (
            not isinstance(installer, p.Infra.RopeImportedName)
            or installer.imported_module.level
            or installer.imported_name != "install_lazy_exports"
            or installer.imported_module.module_name != c.Infra.LAZY_BOOTSTRAP_MODULE
        ):
            return {}
        entries = maps[0].entries
        scope = module.get_scope()
        eager = {
            alias or name
            for entry in index.import_layouts(scope=scope)
            for name, alias, _ in entry.aliases
        }
        return {
            name: route
            for name, route, _ in entries or ()
            if name in public
            and name not in eager
            and not index.assignment_layouts(name=name)
            and (
                scope.lookup(name) is None
                or isinstance(scope.lookup(name), p.Infra.RopeImportedName)
            )
        }

    def adapter_plans(self) -> tuple[p.Infra.CodegenFilePlan, ...]:
        """Project external alias dependencies through their lazy package.

        Returns:
            Adapter declarations and generated initializer plans.

        Raises:
            ValueError: An adapter destination already has an owner.
        """

        plans: list[p.Infra.CodegenFilePlan] = []
        snapshot = self.workspace.snapshot
        for path, exports in sorted(self.adapters.items()):
            owner = u.Infra.workspace_source(snapshot, path.parent / c.Infra.INIT_PY)
            before = snapshot.engine.source_state(path, required=False)
            statements = "\n".join(sorted(exports.values()))
            notice = _utilities.FlextInfraUtilitiesLintRecipes.copyright_notice(
                path.parent, module=path, source_project=self.workspace.rope_project
            )
            content = (
                f'"""Lazy imports for {path.stem}.\n\n{notice}\n"""\n\n'
                f"from __future__ import annotations\n\n{statements}\n\n"
                f"__all__ = {sorted(exports)!r}\n"
            ).encode(c.DEFAULT_ENCODING)
            if before.content is not None:
                raise ValueError(f"Adapter already owned: {path}")
            plans.append(
                m.Infra.CodegenFilePlan(
                    project=owner.member,
                    path=path,
                    before=before,
                    owner="lazy-imports",
                    desired_content=content,
                    desired_mode=owner.state.mode,
                )
            )
        declared = tuple(plans)
        for project, package in sorted({
            (plan.project, plan.path.parent) for plan in declared
        }):
            plans.extend(
                codegen.FlextInfraCodegenLazyInit.plan_candidate(
                    project,
                    declared_files=tuple(
                        plan for plan in declared if plan.path.parent == package
                    ),
                    snapshot=snapshot,
                    selection=(package / c.Infra.INIT_PY, None),
                ).unwrap()
            )
        return tuple(plans)

    def edits(
        self, module: p.Infra.RopePyModule, identity: str
    ) -> list[p.Infra.SourceRewrite]:
        """Recompute bindings after each change to the module.

        Returns:
            Disjoint edits for one source revision.

        """

        def route(provider: str, local: str, statement: str) -> str | None:
            package = identity.rpartition(".")[0]
            root = provider.partition(".")[0]
            if (
                not root
                or root in sys.stdlib_module_names
                or root == identity.partition(".")[0]
            ):
                return None
            publisher = self._source(package, package=True)
            if publisher is None or not publisher.text.startswith(
                c.Infra.AUTOGEN_MARKER
            ):
                raise ValueError(f"No generated export owner for {identity}.{local}")
            self.inputs[publisher.path] = publisher.state
            path = publisher.path.with_name(f"_{root}.py")
            if path in self.paths or local in self.exports(package):
                raise ValueError(f"Conflicting alias export for {package}.{local}")
            if (
                self.adapters.setdefault(path, {}).setdefault(local, statement)
                != statement
            ):
                raise ValueError(f"Conflicting alias providers for {package}.{local}")
            return package

        index = module.get_source_binding_index()
        if (
            promotions := index.runtime_generic_alias_edits()
            or index.runtime_alias_import_edits(route)
        ):
            return [
                _models.FlextInfraModelsTransformers.SourceRewrite(
                    start=start, end=end, text=text
                )
                for start, end, text in promotions
            ]
        bindings = _Bindings(module)
        parent, _, leaf = identity.rpartition(".")
        if parent and "fetch_global" in bindings.members:
            changes = bindings.singleton(leaf, self.exports(parent))
            if changes:
                return changes
        if "fetch_logger" in bindings.members and (
            changes := bindings.emissions(self.workspace.rope_project)
        ):
            return changes
        return bindings.imports_for(self)


__all__ = ["FlextInfraUtilitiesImportLawLazy"]
