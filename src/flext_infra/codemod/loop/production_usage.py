"""Production usage policy for the Rope codemod loop.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from functools import cache
from pathlib import Path
from time import perf_counter
from typing import NamedTuple

from flext_infra import c, config, m, p, r, u
from flext_infra._utilities import FlextInfraUtilitiesRefactorCensus
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeHelpers,
    FlextInfraUtilitiesRopeImports,
    FlextInfraUtilitiesRopeModulePatch,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
)


class _ClassificationFacts(NamedTuple):
    """One definition's identity and the local hits collected for it."""

    key: tuple[Path, int]
    path: Path
    name: str
    offset: int
    owner: p.Infra.RopeScope | None
    local: list[p.Infra.RopeLocation]


class FlextInfraCodemodLoopPhaseProductionUsage:
    """Compose native renames and retirements against one Rope candidate."""

    name: str = c.Infra.ModCallback.PRODUCTION_USAGE

    # Instance state is rebuilt by every ``plan`` call; the annotations keep the
    # assignments in that non-constructor method explicit for the type checker.
    _definitions: dict[tuple[Path, int], tuple[str, int, int]]
    _edges: dict[tuple[Path, int], set[tuple[Path, int]]]
    _annotations: dict[tuple[Path, int], set[tuple[Path, int]]]
    _type_roots: set[tuple[Path, int]]
    _live: set[tuple[Path, int]]
    _unknown: set[tuple[Path, int]]
    _tests: dict[tuple[Path, int], set[tuple[Path, int, int]]]
    _test_hits: dict[tuple[Path, int], list[p.Infra.RopeLocation]]
    _mixed: set[tuple[Path, int]]
    _locals: dict[tuple[Path, int], list[p.Infra.RopeLocation]]
    _assignments: set[tuple[Path, int]]
    _classes: dict[tuple[Path, int], tuple[Path, int]]
    _public: set[tuple[Path, int]]
    _decorators: dict[tuple[Path, int], int]
    _imports: dict[tuple[Path, int], set[Path]]
    _retired_imports: dict[Path, set[str]]
    _exports: dict[Path, set[str]]
    _workspace: p.Infra.RopeWorkspaceDsl
    _sources: Mapping[Path, str]
    _registrations: set[str]
    _dispatch: dict[str, set[tuple[Path, int]]]
    _contracts: set[str]
    _entrypoints: set[Path]
    _changes: dict[Path, list[p.Infra.SourceRewrite]]
    _cases: dict[tuple[Path, int], tuple[int, int, str]]
    _suites: dict[Path, list[ast.ClassDef]]
    _fixtures: dict[Path, set[str]]
    _external: dict[str, list[Path]]
    _consumers: dict[Path, p.Infra.RopeSourceModule]
    _index: Mapping[str, list[Path]]
    _outside: dict[Path, str]
    _orders: list[Sequence[p.Infra.RopePyObject]] | None
    _orphans: set[Path]

    def __init__(self, consumer_roots: tuple[Path, ...] = ()) -> None:
        """Bind the consumer roots whose reads decide fixture orphans."""
        self._consumer_roots = consumer_roots

    def plan(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Classify the whole workspace even when publication is restricted.

        Returns:
            Authenticated file plans for the existing mod publisher.

        """
        return _ProductionUsageAnalysis(
            root, rope_workspace, sources, self._consumer_roots
        ).plans()


class _ProductionUsageAnalysis:
    """Own the reference graph for exactly one source snapshot."""

    name = FlextInfraCodemodLoopPhaseProductionUsage.name

    def __init__(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        consumer_roots: tuple[Path, ...],
    ) -> None:
        """Index the writable workspace and its read-only consumers."""
        self._consumer_roots = consumer_roots
        self._started = perf_counter()
        self._definitions: dict[tuple[Path, int], tuple[str, int, int]] = {}
        self._edges: dict[tuple[Path, int], set[tuple[Path, int]]] = defaultdict(set)
        self._annotations: dict[tuple[Path, int], set[tuple[Path, int]]] = defaultdict(
            set
        )
        self._type_roots: set[tuple[Path, int]] = set()
        self._live: set[tuple[Path, int]] = set()
        self._unknown: set[tuple[Path, int]] = set()
        self._tests: dict[tuple[Path, int], set[tuple[Path, int, int]]] = defaultdict(
            set
        )
        self._test_hits: dict[tuple[Path, int], list[p.Infra.RopeLocation]] = (
            defaultdict(list)
        )
        self._mixed: set[tuple[Path, int]] = set()
        self._locals: dict[tuple[Path, int], list[p.Infra.RopeLocation]] = {}
        self._assignments: set[tuple[Path, int]] = set()
        self._classes: dict[tuple[Path, int], tuple[Path, int]] = {}
        self._public: set[tuple[Path, int]] = set()
        self._decorators: dict[tuple[Path, int], int] = {}
        self._imports: dict[tuple[Path, int], set[Path]] = defaultdict(set)
        self._retired_imports: dict[Path, set[str]] = defaultdict(set)
        self._exports: dict[Path, set[str]] = defaultdict(set)
        self._workspace = rope_workspace
        self._sources = sources
        self._registrations: set[str] = set()
        self._dispatch: dict[str, set[tuple[Path, int]]] = defaultdict(set)
        self._contracts: set[str] = set()
        self._entrypoints: set[Path] = set()
        for member in rope_workspace.snapshot.members:
            config = u.Infra.pyproject_payload(
                member / c.PYPROJECT_FILENAME,
                source_project=rope_workspace.rope_project,
            )
            self._register(member, config.get("project", {}))
            for filename in ("Makefile", "custom.mk"):
                build = member / filename
                if rope_workspace.rope_project.source_query(build, "isfile"):
                    state = rope_workspace.rope_project.source_state(
                        build, required=True
                    )
                    if state.content:
                        self._registrations.update(
                            match.group()
                            for match in c.Infra.IDENTIFIER_PATTERN.finditer(
                                state.content.decode(c.DEFAULT_ENCODING)
                            )
                        )
            self._register(
                member,
                u.Cli.json_walk_path(config, ("tool", "hatch", "build", "hooks")),
            )
        self._changes: dict[Path, list[p.Infra.SourceRewrite]] = defaultdict(list)
        self._cases: dict[tuple[Path, int], tuple[int, int, str]] = {}
        self._suites: dict[Path, list[ast.ClassDef]] = defaultdict(list)
        paths = [
            path
            for path in sources
            if path.is_relative_to(root)
            and path.suffix == ".py"
            and not sources[path].startswith(c.Infra.AUTOGEN_MARKER)
        ]
        self._fixtures: dict[Path, set[str]] = {}
        for path in paths:
            if c.Infra.DIR_TESTS in path.parts:
                self._collect_tests(path)
        for path in paths:
            member = u.Infra.workspace_source(rope_workspace.snapshot, path).member
            if path.relative_to(member).parts[0] == c.Infra.DEFAULT_SRC_DIR:
                self._collect_production(path)
        self._outside: dict[Path, str] = {}
        self._orders: list[Sequence[p.Infra.RopePyObject]] | None = None
        self._external = self._consumer_reads(root)
        self._consumers: dict[Path, p.Infra.RopeSourceModule] = {}
        self._index = rope_workspace.reference_files(
            frozenset(name for name, _, _ in self._definitions.values()).union(
                *self._fixtures.values()
            )
        )
        self._orphans = {
            path
            for path, names in self._fixtures.items()
            if names.isdisjoint(self._external)
            and names.isdisjoint(self._registrations)
            and all(set(self._index.get(name, ())) <= {path} for name in names)
        }

    def plans(self) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Resolve production reachability.

        Returns:
            Plans for files affected by this snapshot.

        """
        for key in self._definitions:
            self._classify(key)
        self._resolve(self._started)
        return r[tuple[p.Infra.CodegenFilePlan, ...]].ok(
            tuple(
                self._publish(path)
                for path in sorted(
                    self._changes.keys() | self._retired_imports.keys() | self._orphans
                )
            )
        )

    @classmethod
    @cache
    def _external_names(cls, source: str) -> tuple[frozenset[str], frozenset[str]]:
        """Index immutable consumer text once across all selected producers.

        Returns:
            Referenced names and structural contracts.

        """
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(None, source)
        index = module.get_source_binding_index()
        contracts = cls._contract_names(module.get_ast()).union(
            value for _, value in index.string_argument_candidates()
        )
        return module.get_occurrence_names(), contracts

    def _consumer_reads(self, root: Path) -> dict[str, list[Path]]:
        """Collect possible production reads outside the rewritable sources.

        Returns:
            Consumer files grouped by referenced declaration.

        Raises:
            ValueError: A required consumer source has no content.

        """
        reads: dict[str, list[Path]] = defaultdict(list)
        names = {name for name, _, _ in self._definitions.values()}.union(
            *self._fixtures.values()
        )
        members = set(self._workspace.snapshot.members)
        roots = set(u.Infra.import_project_roots(root, include_consumers=True))
        for consumer in self._consumer_roots:
            roots.update(u.Infra.import_project_roots(consumer.resolve()))
        paths = [
            consumer / target
            for consumer in sorted(roots - members)
            for target in u.Infra.governed_scan_targets(consumer)
        ]
        # The scan inventory names what a rule may rewrite. Tracked code that it
        # leaves out, such as a legacy package, still calls this workspace.
        paths.extend(
            path
            for member in sorted(members)
            for target in u.Infra.git_tracked_scope_relative_paths(str(member)) or ()
            if (path := member / target) not in self._sources and path.is_file()
        )
        for path in paths:
            if path.suffix != ".py" or c.Infra.DIR_TESTS in path.parts:
                continue
            state = u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
            if state.content is None:
                message = f"Missing consumer source: {path}"
                raise ValueError(message)
            source = state.content.decode(c.DEFAULT_ENCODING)
            self._outside[path] = source
            occurrences, contracts = self._external_names(source)
            self._registrations.update(names.intersection(contracts))
            for name in names.intersection(occurrences):
                reads[name].append(path)
        return reads

    def _external_reference(self, path: Path, name: str, offset: int) -> bool:
        """Check consumer bindings with Rope.

        Returns:
            Whether a consumer binds or may bind this declaration.

        """
        if name not in self._external:
            return False
        runtime = FlextInfraUtilitiesRopeRuntimeRefactors
        project = self._workspace.rope_project
        binding = runtime.runtime_callable("rope.base.evaluate", "eval_location")(
            self._module(path), offset
        )
        if not isinstance(binding, p.Infra.RopePyName):
            return True
        finder = runtime.create_occurrence_finder(
            project,
            name,
            binding,
            imports=True,
            options=m.Infra.RopeOccurrenceOptions(in_hierarchy=True, unsure=True),
        )
        return any(
            any(finder.find_occurrences(pymodule=self._consumer(consumer)))
            for consumer in self._external[name]
        )

    def _consumer(self, path: Path) -> p.Infra.RopeSourceModule:
        """Bind one consumer file to the project once.

        The file keeps its location, inside the project or outside it, so its
        relative imports resolve to the classes they name.

        Returns:
            The module that resolves its imports in the active project.

        """
        if path not in self._consumers:
            project = self._workspace.rope_project
            self._consumers[path] = (
                FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
                    project,
                    self._outside[path],
                    resource=FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                        project, path
                    ),
                )
            )
        return self._consumers[path]

    def _register(self, member: Path, config: object) -> None:
        """Protect plugin targets loaded by metadata outside Python call sites."""
        if isinstance(config, Mapping):
            for value in config.values():
                self._register(member, value)
        elif isinstance(config, str):
            if config.endswith(".py"):
                self._entrypoints.add((member / config).resolve())
            elif ":" in config:
                self._registrations.update(config.split(":", 1)[1].split("."))

    def _module(self, path: Path) -> p.Infra.RopeSourceModule:
        """Read declarations from the same native module as occurrence lookup.

        Returns:
            The module matching the active source view.

        Raises:
            ValueError: A source was absent or changed during planning.

        """
        resource = self._workspace.resource(path)
        if resource is None:
            message = f"Missing Rope resource for {path}"
            raise ValueError(message)
        module = u.Infra.resolve_pymodule(self._workspace.rope_project, resource)
        if module.source_code != self._sources[path]:
            message = f"Stale Rope source for {path}"
            raise ValueError(message)
        return module

    @classmethod
    def _fixture_declaration(cls, node: ast.stmt) -> bool:
        """Check alias fixtures for runtime registration.

        Returns:
            Whether the statement consists entirely of eligible declarations.

        """
        if isinstance(node, ast.ClassDef):
            return not (node.bases or node.keywords or node.decorator_list) and all(
                cls._fixture_declaration(item) for item in node.body
            )
        if isinstance(node, ast.If):
            return (
                isinstance(node.test, ast.Name)
                and node.test.id == "TYPE_CHECKING"
                and not node.orelse
                and all(cls._fixture_declaration(item) for item in node.body)
            )
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return not node.name.startswith((
                "test",
                "pytest_",
                "__",
            )) and cls._eligible(node)
        return isinstance(node, (ast.TypeAlias, ast.Import, ast.ImportFrom)) or (
            isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        )

    def _collect_tests(self, path: Path) -> None:
        """Identify complete removable test units in the native module."""
        native = self._module(path)
        module = native.get_ast()
        fixture_module = (
            path.parent.name == "fixtures"
            and not path.stem.startswith(("test", "__"))
            and path.stem != "conftest"
            and path not in self._entrypoints
        )
        if (
            fixture_module
            and any(isinstance(node, ast.TypeAlias) for node in ast.walk(module))
            and all(self._fixture_declaration(node) for node in module.body)
        ):
            names = native.get_source_binding_index().direct_definition_names()
            self._fixtures[path] = {path.stem, *names}
        self._suites[path] = [n for n in module.body if isinstance(n, ast.ClassDef)]
        for owner in (module, *self._suites[path]):
            for node in owner.body:
                census = FlextInfraUtilitiesRefactorCensus
                name = census.retirable_test_target(node)
                if (
                    name
                    and node.end_lineno
                    and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                ):
                    helpers = FlextInfraUtilitiesRopeHelpers
                    first, _ = helpers.statement_line_span(node)
                    self._decorators[path, node.lineno] = first
                    for line in range(node.lineno, node.end_lineno + 1):
                        self._cases[path, line] = (first, node.end_lineno, name)

    def _derived_members(
        self, module: p.Infra.RopeSourceModule, owner: ast.ClassDef
    ) -> bool:
        """Protect inherited dispatch and require a complete native hierarchy.

        Returns:
            Whether the subclass can expose ordinary local methods.

        """
        cls = module.get_scope().get_inner_scope_for_line(owner.lineno).pyobject
        methods = {
            node.name
            for node in owner.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        source_class = isinstance(cls, p.Infra.RopeSourceClass)
        order = cls.get_consistent_mro() if source_class else None
        if not order or len(order) == 1:
            self._contracts.update(methods)
            return False
        for base in order[1:]:
            if not isinstance(base, p.Infra.RopeSourceClass):
                self._contracts.update(methods)
                return False
            declaration = base.get_ast()
            inherited = base.get_scope().get_defined_names()
            dispatch = (
                declaration.decorator_list
                or declaration.keywords
                or "__init_subclass__" in inherited
            )
            if dispatch:
                self._contracts.update(methods)
                return False
            self._contracts.update(methods.intersection(inherited))
        return not (owner.keywords or owner.decorator_list)

    @staticmethod
    def _contract_names(tree: ast.Module) -> frozenset[str]:
        """Collect structural interface and dynamic dispatch names in a Rope module.

        Returns:
            Every structural and dynamically dispatched contract name.

        """
        contracts: set[str] = set()
        for part in ast.walk(tree):
            if isinstance(part, ast.ClassDef) and part.bases and part not in tree.body:
                contracts.update(
                    child.name
                    for child in part.body
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                )
            elif (
                isinstance(part, ast.Constant)
                and isinstance(part.value, str)
                and "-" in part.value
                and part.value.replace("-", "_").isidentifier()
            ):
                contracts.add(part.value.replace("-", "_"))
        return frozenset(contracts)

    def _collect_production(self, path: Path) -> None:
        """Keep hooks, inheritance, registration and definition-time effects."""
        module = self._module(path)
        tree = module.get_ast()
        self._registrations.update(self._contract_names(tree))
        index = module.get_source_binding_index()
        for offset, value in index.string_argument_candidates():
            if value.isidentifier():
                self._dispatch[value].add((path, offset))
        if path in self._entrypoints:
            return
        self._suites[path] = [
            node
            for node in tree.body
            if isinstance(node, ast.ClassDef)
            and not (node.bases or node.keywords or node.decorator_list)
        ]
        self._collect_bindings(path, module)
        self._suites[path].extend(
            node
            for node in tree.body
            if isinstance(node, ast.ClassDef)
            and node.bases
            and self._derived_members(module, node)
        )
        finder = u.Infra.word_finder(module.source_code)
        for owner in (tree, *self._suites[path]):
            for node in owner.body:
                if not isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) or not self._retirable(module, node):
                    continue
                offset = finder.find_function_offset(
                    module.lines.get_line_start(node.lineno)
                )
                if finder.get_word_at(offset) != node.name:
                    self._unknown.add((path, node.lineno))
                    continue
                start = (
                    node.decorator_list[0].lineno
                    if node.decorator_list
                    else node.lineno
                )
                self._definitions[path, node.lineno] = (
                    node.name,
                    offset,
                    node.end_lineno or node.lineno,
                )
                if (
                    isinstance(owner, ast.ClassDef)
                    and (path, owner.lineno) in self._definitions
                ):
                    self._classes[path, node.lineno] = (path, owner.lineno)
                    self._edges[path, node.lineno].add((path, owner.lineno))
                if start != node.lineno:
                    self._decorators[path, node.lineno] = start

    def _collect_bindings(self, path: Path, module: p.Infra.RopeSourceModule) -> None:
        """Admit only plain classes and effect-free top-level bindings."""
        index = module.get_source_binding_index()
        statements = {node.lineno: node for node in module.get_ast().body}
        for layout in index.assignment_layouts():
            if len(layout.targets) != 1 or not layout.value:
                continue
            name, (offset, _) = layout.targets[0]
            line = module.lines.get_line_number(offset)
            statement = statements.get(line)
            if name.startswith("__") or not isinstance(
                statement, (ast.Assign, ast.AnnAssign)
            ):
                continue
            if (
                not isinstance(statement.value, (ast.Name, ast.Constant))
                or statement.col_offset
            ):
                continue
            if layout.region[1] != module.lines.get_line_end(
                statement.end_lineno or line
            ):
                continue
            self._definitions[path, line] = (name, offset, statement.end_lineno or line)
            self._assignments.add((path, line))
        for owner in self._suites[path]:
            if not all(self._plain_member(module, child) for child in owner.body):
                continue
            scope = module.get_scope().get_inner_scope_for_line(owner.lineno)
            if scope.get_kind() != "Class":
                continue
            layout = index.class_layout(scope)
            self._definitions[path, owner.lineno] = (
                owner.name,
                layout.name_region[0],
                owner.end_lineno or owner.lineno,
            )

    def _plain_member(self, module: p.Infra.RopeSourceModule, node: ast.stmt) -> bool:
        """Exclude class bodies with side effects.

        Returns:
            Whether class creation can be retired with all its members.

        """
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return self._retirable(module, node)
        return isinstance(node, ast.Pass) or (
            isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        )

    def _retirable(
        self,
        module: p.Infra.RopeSourceModule,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
    ) -> bool:
        """Admit a cache of the standard library beside the transparent headers.

        Returns:
            Whether the function may be retired or renamed.

        """
        return self._eligible(
            node,
            tuple(
                item
                for item in node.decorator_list
                if not self._standard_cache(module, item)
            ),
        )

    @staticmethod
    def _standard_cache(module: p.Infra.RopeSourceModule, item: ast.expr) -> bool:
        """Resolve a decorator to its declaration, never to its spelling.

        Returns:
            Whether the decorator is ``cache`` or ``lru_cache`` of ``functools``.

        """
        if isinstance(item, ast.Call):
            if not all(
                isinstance(value, ast.Constant)
                for value in (*item.args, *(word.value for word in item.keywords))
            ):
                return False
            item = item.func
        if not isinstance(item, (ast.Name, ast.Attribute)):
            return False
        # Rope keeps the last binding of a name, not the one the decorator read.
        name = ast.unparse(item).partition(".")[0]
        index = module.get_source_binding_index()
        if (
            len(index.import_bindings().get(name, ())) != 1
            or name in index.direct_definition_names()
        ):
            return False
        region = u.Infra.source_spans(module.source_code)(item)
        if region is None:
            return False
        binding = FlextInfraUtilitiesRopeRuntimeRefactors.runtime_callable(
            "rope.base.evaluate", "eval_location"
        )(module, region[1] - 1)
        return isinstance(
            binding, p.Infra.RopePyName
        ) and FlextInfraUtilitiesRopeRuntimeModules.native_object_identity(
            binding.get_object()
        ) in {"functools::cache", "functools::lru_cache"}

    @staticmethod
    def _eligible(
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        decorators: Sequence[ast.expr] | None = None,
    ) -> bool:
        """Exclude runtime hooks and registrations.

        Returns:
            Whether the function has a statically transparent header.

        """
        return (
            not node.name.startswith("__")
            and not node.type_params
            and all(
                isinstance(item, ast.Name)
                and item.id in {"property", "classmethod", "staticmethod"}
                for item in (node.decorator_list if decorators is None else decorators)
            )
            and all(
                isinstance(arg, ast.Constant)
                for arg in (*node.args.defaults, *node.args.kw_defaults)
                if arg is not None
            )
        )

    def _import_site(self, file: Path, name: str, offset: int) -> bool:
        """Recognize unambiguous direct imports in the module scope.

        Returns:
            Whether the occurrence merely forwards the original name.

        """
        module = self._module(file)
        index = module.get_source_binding_index()
        bindings = index.import_bindings().get(name, ())
        if len(bindings) != 1 or bindings[0].module_region is None:
            return False
        return any(
            imported == name and alias in {None, name} and start <= offset < end
            for imported, alias, (start, end) in bindings[0].aliases
        ) and bindings[0] in index.import_layouts(scope=module.get_scope())

    def _classify(self, key: tuple[Path, int]) -> None:
        """Build dependency edges from native scope identities."""
        path, _ = key
        name, offset, _ = self._definitions[key]
        hits = self._references(path, name, offset)
        if self._opaque(key, hits):
            self._unknown.add(key)
            return
        for caller, position in self._dispatch.get(name, ()):
            self._public.add(key)
            self._link(key, caller, position)
        self._classify_hits(key, hits)

    def _classify_hits(
        self, key: tuple[Path, int], hits: tuple[p.Infra.RopeLocation, ...]
    ) -> None:
        """Separate confirmed references by their owning scopes."""
        path, _ = key
        name, offset, _ = self._definitions[key]
        module = self._module(path)
        owner = module.get_scope().get_inner_scope_for_offset(offset).parent
        local: list[p.Infra.RopeLocation] = []
        facts = _ClassificationFacts(key, path, name, offset, owner, local)
        for hit in hits:
            if not self._classify_hit(facts, hit):
                return
        if key not in self._public and len(local) > 1 and owner is not None:
            self._record_local(key, owner, local)

    def _opaque(
        self, key: tuple[Path, int], hits: Sequence[p.Infra.RopeLocation]
    ) -> bool:
        """Whether every reference of the definition is externally owned.

        Returns:
            True when the definition is not a live production root.

        """
        path, _ = key
        name, offset, _ = self._definitions[key]
        if name in self._contracts or name in self._registrations:
            return True
        return (
            not hits
            or any(hit.unsure for hit in hits)
            or self._external_reference(path, name, offset)
        )

    def _classify_hit(
        self,
        facts: _ClassificationFacts,
        hit: p.Infra.RopeLocation,
    ) -> bool:
        """Classify one reference hit; False stops the pass on unknown origin.

        Returns:
            Whether the hit was classified without stopping the pass.

        """
        key, path, name, offset, owner, local = facts
        file = FlextInfraUtilitiesRopeImports.location_file_path(hit)
        if file == path and hit.offset == offset:
            local.append(hit)
        elif file is None:
            self._unknown.add(key)
            return False
        elif file in self._sources and self._import_site(file, name, hit.offset):
            self._imports[key].add(file)
        elif file in self._sources and c.Infra.DIR_TESTS in file.parts:
            self._test_hits[key].append(hit)
            if (case := self._cases.get((file, hit.lineno))) and case[2] == name:
                self._tests[key].add((file, case[0], case[1]))
            else:
                self._mixed.add(key)
        else:
            self._link(key, file, hit.offset)
            if (
                file != path
                or owner is None
                or not self._internal(path, owner, hit.offset)
            ):
                self._public.add(key)
            else:
                local.append(hit)
        return True

    def _record_local(
        self,
        key: tuple[Path, int],
        owner: p.Infra.RopeScope,
        hits: list[p.Infra.RopeLocation],
    ) -> None:
        """Block a private name that the hierarchy of the class already uses."""
        name = self._definitions[key][0]
        if not name.startswith("_") and self._taken(owner, "_" + name):
            self._unknown.add(key)
        else:
            self._locals[key] = hits

    def _taken(self, owner: p.Infra.RopeScope, private: str) -> bool:
        """Look for the private name in every class that shares an object.

        A base, a subclass or a sibling in one composition answers for the
        renamed method, or loses its own to it, when it holds the same name.

        Returns:
            Whether the new name would hide or be hidden.

        """
        cls = owner.pyobject
        if private in owner.get_names() or private in cls.get_attributes():
            return True
        if self._orders is None:
            modules = [
                *(self._module(path) for path in self._sources if path.suffix == ".py"),
                *map(self._consumer, self._outside),
            ]
            self._orders = [
                order
                for module in modules
                for order in self._class_orders(module.get_scope())
            ]
        # A base the engine cannot resolve may be this class: such an order
        # cannot prove that the two never share an object.
        return any(
            private in base.get_attributes()
            for order in self._orders
            if cls in order or any(map(u.Infra.unresolved_witness, order))
            for base in order
        )

    @classmethod
    def _class_orders(
        cls, scope: p.Infra.RopeScope
    ) -> Iterator[Sequence[p.Infra.RopePyObject]]:
        """Read the resolution order of each class that composes another.

        Yields:
            The native order of every class below the scope.

        """
        for inner in scope.get_scopes():
            if isinstance(inner.pyobject, p.Infra.RopeSourceClass):
                order = inner.pyobject.get_consistent_mro()
                if order is not None and len(order) > 1:
                    yield order
            yield from cls._class_orders(inner)

    def _link(self, key: tuple[Path, int], file: Path, offset: int) -> None:
        """Only a production root can make a dependency cycle live."""
        if file not in self._sources:
            self._unknown.add(key)
            return
        module = self._module(file)
        context = module.get_source_binding_index().context_at(offset)
        scope = context.structural_scope
        # Closures disappear with their enclosing declaration. A call in
        # a nested helper is an edge from that declaration, not a new root.
        while (
            file,
            scope.get_start(),
        ) not in self._definitions and scope.parent is not None:
            scope = scope.parent
        caller = (file, scope.get_start())
        site = (file, module.lines.get_line_number(offset))
        if site in self._assignments:
            caller = site
        elif scope.get_kind() != "Function" or caller not in self._definitions:
            if context.annotation_owner is None:
                self._live.add(key)
            else:
                self._type_roots.add(key)
            return
        graph = self._edges if context.annotation_owner is None else self._annotations
        graph[caller].add(key)

    def _propagate(self) -> None:
        """Distinguish reachable production calls from retained typing dependencies."""
        # A retained caller still executes its direct calls. Only the caller's
        # own visibility is uncertain, not an independently resolved callee.
        self._live.update(self._unknown)
        pending = list(self._live)
        while pending:
            caller = pending.pop()
            self._type_roots.update(self._annotations.get(caller, ()))
            new = self._edges.get(caller, set()) - self._live
            self._live.update(new)
            pending.extend(new)
        self._unknown.update(self._type_roots - self._live)
        pending = list(self._unknown)
        while pending:
            caller = pending.pop()
            for graph in (self._edges, self._annotations):
                new = graph.get(caller, set()) - self._live - self._unknown
                self._unknown.update(new)
                pending.extend(new)
        self._live.update(self._unknown)

    def _resolve(self, started: float) -> None:
        """Propagate real entry points before applying any edits."""
        self._propagate()
        # A mixed case cannot justify public visibility. Preserve it if deletion
        # would also discard independent checks, and rename live uses with Rope.
        if blocked := self._mixed - self._live:
            self._unknown.update(blocked)
            self._propagate()
        renamed = 0
        removed = len(self._orphans)
        for key, (name, _, end) in self._definitions.items():
            path, line = key
            if key not in self._live:
                if (
                    self._classes.get(key, key) == key
                    or self._classes[key] in self._live
                ):
                    self._retire(path, self._decorators.get(key, line), end)
                declaration = self._module(path).lines.get_line(line)
                if declaration == declaration.lstrip():
                    self._exports[path].add(name)
                for consumer in self._imports.get(key, ()):
                    self._retired_imports[consumer].add(name)
                    self._exports[consumer].add(name)
                for file, first, last in self._tests.get(key, ()):
                    self._retire(file, first, last)
                removed += 1
            else:
                renamed += self._privatize(key)
        for path, line in sorted(self._unknown):
            u.Cli.info(f"production-usage unresolved {path}:{line}")
        u.Cli.info(
            f"production-usage planned removed={removed} private={renamed} "
            f"preserved={len(self._live) - len(self._unknown) - renamed} "
            f"unresolved={len(self._unknown)} elapsed={perf_counter() - started:.2f}s"
        )

    def _privatize(self, key: tuple[Path, int]) -> bool:
        """Make a live method private when only its own class calls it.

        Returns:
            Whether the method was renamed.

        """
        if key not in self._locals or key in self._unknown:
            return False
        path, line = key
        name = self._definitions[key][0]
        if self._test_hits[key] and not name.startswith("_"):
            # A test must not read a private member, and only its author can
            # move it to the public behavior.
            u.Cli.info(f"production-usage public only for tests {path}:{line}")
            return False
        if not self._rename(path, name, self._locals[key]):
            return False
        self._redocument(key)
        return True

    def _redocument(self, key: tuple[Path, int]) -> None:
        """Keep the docstring of a renamed method on its new name."""
        path, line = key
        name = self._definitions[key][0]
        module = self._module(path)
        scope = module.get_scope().get_inner_scope_for_line(line)
        node = scope.pyobject.get_ast()
        if (
            not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            or ast.get_docstring(node, clean=False) is None
            or (region := u.Infra.source_spans(module.source_code)(node.body[0]))
            is None
        ):
            return
        start, end = region
        literal = f"``{name}``"
        while (found := self._sources[path].find(literal, start, end)) >= 0:
            start = found + len(literal)
            self._changes[path].append(
                m.Infra.SourceRewrite(start=found, end=start, text=f"``_{name}``")
            )

    def _internal(self, path: Path, owner: p.Infra.RopeScope, offset: int) -> bool:
        """Resolve the enclosing class using the native lexical scope.

        The private-member lint reads the receiver as written: it admits the
        class through `self`, `cls` or its own name, not through a local alias.

        Returns:
            Whether the receiver belongs to the declaring class.

        """
        if owner.get_kind() != "Class":
            return False
        module = self._module(path)
        scope = module.get_scope().get_inner_scope_for_offset(offset)
        while scope.get_kind() == "Function" and scope.parent is not None:
            scope = scope.parent
        if scope is not owner:
            return False
        primary = u.Infra.word_finder(module.source_code).get_primary_at(offset)
        receiver = primary.rpartition(".")[0].strip()
        return receiver in {"", "self", "cls", owner.pyobject.get_name()}

    def _references(
        self, path: Path, name: str, offset: int
    ) -> tuple[p.Infra.RopeLocation, ...]:
        """Ask Rope for both certain and possible references across all projects.

        Returns:
            Native occurrences including the declaration.

        """
        resource = self._workspace.resource(path)
        if resource is None:
            return ()
        resources: list[p.Infra.RopeFile] = []
        for file in self._index.get(name, ()):
            if file not in self._sources:
                return ()
            candidate = self._workspace.resource(file)
            if candidate is None:
                return ()
            resources.append(candidate)
        native = FlextInfraUtilitiesRopeImports
        hits = native.find_occurrences(
            self._workspace.rope_project,
            resource,
            offset,
            resources=resources,
            options=m.Infra.RopeOccurrenceOptions(in_hierarchy=True, unsure=True),
        )
        if not any(hit.resource == resource and hit.offset == offset for hit in hits):
            return ()
        resolved = {hit.resource for hit in hits}
        for candidate in resources:
            if candidate not in resolved:
                module = u.Infra.resolve_pymodule(
                    self._workspace.rope_project, candidate
                )
                if name in module.get_source_binding_index().accessed_names():
                    return ()
        return tuple(hits)

    def _rename(self, path: Path, name: str, hits: list[p.Infra.RopeLocation]) -> bool:
        """Verify composed native regions against the complete Rope rename.

        Returns:
            Whether every local occurrence was renamed.

        """
        resource = self._workspace.resource(path)
        if not hits or resource is None or name.startswith("_"):
            return False
        edits: dict[Path, list[p.Infra.SourceRewrite]] = defaultdict(list)
        resources: dict[Path, p.Infra.RopeResource] = {}
        for hit in hits:
            file = FlextInfraUtilitiesRopeImports.location_file_path(hit)
            if file is None or hit.resource is None:
                return False
            resources[file] = hit.resource
            edits[file].append(
                m.Infra.SourceRewrite(
                    start=hit.region[0], end=hit.region[1], text="_" + name
                )
            )
        changes = u.Infra.rename_changes(
            self._workspace.rope_project,
            resource,
            min(hit.offset for hit in hits if hit.resource == resource),
            "_" + name,
            options=m.Infra.RopeRenameOptions(
                resources=tuple(resources.values()), in_hierarchy=False, docs=False
            ),
        )
        pending = {res: file for file, res in resources.items()}
        for change in changes.changes:
            if not isinstance(change, p.Infra.RopeChangeContents):
                return False
            file = pending.pop(change.resource, None)
            if (
                file is None
                or u.Infra.content_change(
                    resources[file], self._sources[file], edits[file]
                ).new_contents
                != change.new_contents
            ):
                return False
        if pending:
            return False
        for file, replacements in edits.items():
            self._changes[file].extend(
                edit
                for edit in replacements
                if not any(
                    not other.text and other.start <= edit.start < other.end
                    for other in self._changes[file]
                )
            )
        return True

    def _retire(self, path: Path, first: int, last: int) -> None:
        """Plan a whole statement deletion in Rope coordinates."""
        lines = self._module(path).lines
        start = lines.get_line_start(first)
        end = min(lines.get_line_end(last) + 1, len(self._sources[path]))
        self._changes[path] = [
            edit for edit in self._changes[path] if not start <= edit.start < end
        ]
        self._changes[path].append(m.Infra.SourceRewrite(start=start, end=end, text=""))

    def _publish(self, path: Path) -> p.Infra.CodegenFilePlan:
        """Compose native changes and preserve empty class suites.

        Returns:
            A file plan with the authenticated before state.

        Raises:
            ValueError: The resource is unavailable.

        """
        resource = self._workspace.resource(path)
        if resource is None:
            message = f"Missing Rope resource for {path}"
            raise ValueError(message)
        if path in self._orphans:
            item = self._workspace.snapshot.sources[path]
            return m.Infra.CodegenFilePlan(
                project=item.member,
                path=path,
                before=item.state,
                desired_content=None,
                desired_mode=None,
                owner=self.name,
            )
        edits = self._changes[path]
        bindings = self._module(path).get_source_binding_index()
        for layout in bindings.assignment_layouts(name="__all__"):
            if (
                layout.string_sequence is not None
                and layout.value
                and self._exports[path].intersection(layout.string_sequence)
            ):
                kept = [
                    name
                    for name in layout.string_sequence
                    if name not in self._exports[path]
                ]
                edits.append(
                    m.Infra.SourceRewrite(
                        start=layout.value[0], end=layout.value[1], text=repr(kept)
                    )
                )
        lines = self._module(path).lines
        removed = {edit.start: i for i, edit in enumerate(edits) if not edit.text}
        for owner in self._suites[path]:
            if lines.get_line_start(owner.lineno) not in removed and all(
                lines.get_line_start(
                    self._decorators.get((path, child.lineno), child.lineno)
                )
                in removed
                for child in owner.body
            ):
                first = owner.body[0]
                index = removed[
                    lines.get_line_start(
                        self._decorators.get((path, first.lineno), first.lineno)
                    )
                ]
                edits[index] = edits[index].model_copy(
                    update={
                        "text": lines.get_line(first.lineno)[: first.col_offset]
                        + "pass\n"
                    }
                )
        desired = u.Infra.content_change(
            resource, self._sources[path], edits
        ).new_contents
        if removed or path in self._retired_imports:
            desired = FlextInfraUtilitiesRopeModulePatch.prune_released_imports(
                self._module(path), desired, retired=self._retired_imports[path]
            )
        compile(desired, str(path), "exec", dont_inherit=True)
        item = self._workspace.snapshot.sources[path]
        return m.Infra.CodegenFilePlan(
            project=item.member,
            path=path,
            before=item.state,
            desired_content=desired.encode(c.DEFAULT_ENCODING),
            desired_mode=(
                item.state.mode
                if item.state.content is not None
                else config.Infra.codegen.modes.file_default
            ),
            owner=self.name,
        )
