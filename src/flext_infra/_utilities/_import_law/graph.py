"""Runtime import graphs from the canonical captured source engine.

Bootstrap membership is a source-epoch fact. Its snapshot memo retains native
module identities and resolver roots; changed source views replace that fact.
No host import finder or package execution participates in classification.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, MutableMapping, Sequence
from functools import partial
from pathlib import Path

from flext_cli import u

from flext_infra import c, e, m, p, t
from flext_infra._utilities import (
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._import_law import FlextInfraUtilitiesImportLawPolicy
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeImports,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeSourceBasesAliases,
)


class FlextInfraUtilitiesImportLawGraph(FlextInfraUtilitiesImportLawPolicy):
    """Read and validate the runtime graph, including requested lazy providers."""

    @classmethod
    def snapshot_bootstrap_dependencies(
        cls,
        snapshot: p.Infra.WorkspaceSnapshot,
        root: Path,
        namespace: str,
    ) -> frozenset[str]:
        """Derive bootstrap membership once per member's native source epoch.

        Native resource notifications replace changed parsed modules. Resolver
        roots and a fresh member inventory also participate, so restoring or
        changing a candidate view cannot reuse a different epoch's closure.

        Returns:
            The runtime dependencies reached from the publishing namespace.

        """
        root = root.resolve()
        project = snapshot.engine
        # The snapshot's engine is this view: list through the cached member
        # inventory instead of re-walking the checkout on every call.
        paths = FlextInfraUtilitiesWorkspaceSnapshot.workspace_python_files(
            snapshot, root
        )
        resources = tuple(
            FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, path)
            for path in paths
            if path.suffix == c.Infra.EXT_PYTHON
        )
        modules = tuple(
            FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
            for resource in resources
        )
        # The digest of the exact bytes each source was authenticated with:
        # one workspace read per file serves every later epoch check.
        source_digests = tuple(
            FlextInfraUtilitiesWorkspaceSnapshot.workspace_source(
                snapshot, Path(resource.real_path)
            ).digest
            for resource in resources
        )
        source_folders = tuple(
            folder.real_path for folder in project.get_source_folders()
        )
        python_paths = tuple(
            folder.real_path for folder in project.get_python_path_folders()
        )
        previous = snapshot.bootstrap_dependencies.get(root)
        current = (namespace, source_folders, python_paths, source_digests)
        if previous is not None and cls._bootstrap_inputs_unchanged(
            previous, current, modules
        ):
            return previous.dependencies
        graph, _names = cls.snapshot_import_graph(project, resources=resources)
        if not namespace or namespace not in graph:
            return frozenset()
        dependencies = u.Cli.dag_closure(graph, frozenset({namespace})).unwrap() - {
            namespace
        }
        snapshot.bootstrap_dependencies[root] = m.Infra.WorkspaceBootstrapDependencies(
            namespace=namespace,
            modules=modules,
            source_folders=source_folders,
            python_path_folders=python_paths,
            source_digests=source_digests,
            dependencies=dependencies,
        )
        return dependencies

    @staticmethod
    def _bootstrap_inputs_unchanged(
        previous: p.Infra.WorkspaceBootstrapDependencies,
        current: tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...]],
        modules: Sequence[t.Infra.RopeSourceModule],
    ) -> bool:
        """Whether a recorded bootstrap closure was computed from these inputs.

        Returns:
            True when namespace, folders, digests and the identity of every
            resolved module equal the recorded ones.

        """
        namespace, source_folders, python_paths, source_digests = current
        return (
            previous.namespace == namespace
            and previous.source_folders == source_folders
            and previous.python_path_folders == python_paths
            and previous.source_digests == source_digests
            and all(
                old is new for old, new in zip(previous.modules, modules, strict=True)
            )
        )

    @classmethod
    def snapshot_import_graph(
        cls,
        project: p.Infra.RopeProject,
        *,
        resources: Sequence[t.Infra.RopeFile] | None = None,
    ) -> tuple[Mapping[str, frozenset[str]], Mapping[Path, str]]:
        """Read runtime imports from an immutable proposed-source Rope graph.

        A live caller supplies governed resources. An authenticated candidate
        elects its complete native Python source scope before constructing
        resources; provider receipts do not enlarge that scope. An immutable
        snapshot keeps its captured inventory, including proposed virtual modules.
        A root conftest.py that pytest loads as a plugin, not as an importable
        module, is outside the graph.

        Returns:
            The resulting ``tuple[Mapping[str, frozenset[str]], Mapping[Path,
                str]]``.

        Raises:
            e.OperationError: If rope could not name one importable module; its
                context names that module.

        """
        cls.codemod_progress("import graph start")
        edges, modules = cls.requested_import_graph(project, resources=resources)
        graph: MutableMapping[str, frozenset[str]] = {}
        due = 0.0
        for path, name in modules.items():
            due = cls.codemod_progress(
                f"import graph modules={len(graph)} file={path}",
                due,
            )
            graph[name] = edges[name]
        cls.codemod_progress(f"import graph finish modules={len(modules)}")
        return graph, modules

    @classmethod
    def requested_import_graph(
        cls,
        project: p.Infra.RopeProject,
        *,
        resources: Sequence[t.Infra.RopeFile] | None = None,
    ) -> tuple[Mapping[str, frozenset[str]], Mapping[Path, str]]:
        """Name every module and read the imports of the requested ones only.

        The mapping holds the edges ``snapshot_import_graph`` reads; following
        them from one module reads that module's dependencies and no others.

        Returns:
            The runtime import graph, read per requested module, and the module
            name of each file.

        Raises:
            e.OperationError: If rope could not name one importable module; its
                context names that module.

        """
        inventory: MutableMapping[str, list[t.Infra.RopeFile]] = {}
        modules: MutableMapping[Path, str] = {}
        for resource in (
            FlextInfraUtilitiesRopeCore.python_resources(project)
            if resources is None
            else resources
        ):
            path = Path(resource.real_path).resolve()
            root = Path(project.root.real_path)
            pymodule = (
                None
                if path.is_relative_to(root)
                else FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
            )
            name = (
                FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
                    path, project_root=root, source_project=project
                )
                if pymodule is None
                else pymodule.get_name()
            )
            if not name:
                if (
                    path.name == "conftest.py"
                    and not (path.parent / "__init__.py").is_file()
                ):
                    # pytest loads a root conftest.py as a plugin, not as an
                    # importable module; it has no place in the import graph.
                    continue
                msg = f"rope could not name module {resource.path}"
                raise e.OperationError(
                    msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
                )
            modules[path] = name
            inventory.setdefault(name, []).append(resource)
        return (
            cls._RequestedImports(
                inventory,
                partial(cls._module_import_facts, project),
                cls._import_law_known_prefix,
            ),
            modules,
        )

    class _RequestedImports(Mapping[str, frozenset[str]]):
        """Resolve each module's runtime edges once, when they are requested."""

        def __init__(
            self,
            inventory: Mapping[str, Sequence[t.Infra.RopeFile]],
            read: Callable[[t.Infra.RopeFile, str], p.Infra.ImportGraphModuleFacts],
            known_prefix: Callable[[str, frozenset[str]], str | None],
        ) -> None:
            """Bind the named files and the owners that read and resolve them."""
            self._inventory = inventory
            self._read = read
            self._known_prefix = known_prefix
            self._known = frozenset(inventory)
            self._facts: MutableMapping[
                str, tuple[p.Infra.ImportGraphModuleFacts, ...]
            ] = {}
            self._edges: MutableMapping[str, frozenset[str]] = {}

        def __getitem__(self, name: str) -> frozenset[str]:
            """Return the project modules one module imports at runtime."""
            if name not in self._edges:
                self._edges[name] = frozenset(
                    target
                    for imported in self._module_facts(name)[-1].imports
                    if (
                        target := self._known_prefix(
                            self._provider(imported), self._known
                        )
                    )
                    is not None
                    and target != name
                )
            return self._edges[name]

        def __iter__(self) -> Iterator[str]:
            """Iterate the module names without reading a source.

            Returns:
                The names in inventory order.

            """
            return iter(self._inventory)

        def __len__(self) -> int:
            """Count the named modules.

            Returns:
                The number of modules.

            """
            return len(self._inventory)

        def _module_facts(
            self, name: str
        ) -> tuple[p.Infra.ImportGraphModuleFacts, ...]:
            """Read every file that declares one module name, in inventory order.

            Returns:
                The facts of each file; the last one owns the module's imports.

            """
            if name not in self._facts:
                self._facts[name] = tuple(
                    self._read(resource, name) for resource in self._inventory[name]
                )
            return self._facts[name]

        def _provider(self, imported: str) -> str:
            """Follow one imported path through its owner's lazy exports.

            Returns:
                The provider module of a lazy export, or the path itself.

            """
            owner, _, export = imported.rpartition(".")
            if owner in self._known:
                for facts in reversed(self._module_facts(owner)):
                    if export in facts.aliases:
                        return facts.aliases[export]
            return imported

    @staticmethod
    def _module_import_facts(
        project: p.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        name: str,
    ) -> p.Infra.ImportGraphModuleFacts:
        """Parse one module's runtime imports and lazy export providers.

        Returns:
            The module's import facts.

        """
        path = Path(resource.real_path).resolve()
        source = resource.read()
        package = name if path.name == c.Infra.INIT_PY else name.rpartition(".")[0]
        pymodule = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
        return m.Infra.ImportGraphModuleFacts(
            name=name,
            imports=tuple(
                sorted(
                    FlextInfraUtilitiesRopeImports.imported_module_paths(
                        FlextInfraUtilitiesRopeCore.resolve_module_imports(
                            project, resource
                        ),
                        current_package=package,
                    )
                )
            ),
            aliases=dict(
                FlextInfraUtilitiesRopeSourceBasesAliases.lazy_module_aliases(
                    name, path, source, project=project, pymodule=pymodule
                )
            ),
        )

    @classmethod
    def import_cycle_statements(
        cls,
        project: p.Infra.RopeProject,
        cycles: Mapping[str, frozenset[str]],
        modules: Mapping[Path, str],
    ) -> t.StrTuple:
        """Describe native top-level imports of the rejected cyclic candidate.

        Returns:
            Native statements and their one-based inclusive line ranges.

        Raises:
            ValueError: If a cyclic module is absent from its candidate view.

        """
        evidence: list[str] = []
        for path, module in sorted(modules.items()):
            if module not in cycles:
                continue
            resource = FlextInfraUtilitiesRopeCore.resolve_resource_from_path(
                project, path
            )
            if resource is None:
                message = f"cyclic candidate resource is absent: {path}"
                raise ValueError(message)
            imports = FlextInfraUtilitiesRopeCore.resolve_module_imports(
                project, resource
            )
            evidence.extend(
                f"{module}:{statement.start_line}-{statement.end_line - 1}: "
                f"{statement.import_info.get_import_statement()}"
                for statement in FlextInfraUtilitiesRopeImports.import_statements(
                    imports
                )
            )
        return tuple(evidence)

    @staticmethod
    def project_import_cycles(
        graph: Mapping[str, frozenset[str]],
    ) -> Mapping[str, frozenset[str]]:
        """Map each module in a runtime import cycle to its cycle's members.

        Returns:
            The resulting ``Mapping[str, frozenset[str]]``.

        """
        cycles: MutableMapping[str, frozenset[str]] = {}
        for members in u.Cli.dag_strongly_connected(graph):
            if len(members) > 1:
                cycles.update(dict.fromkeys(members, members))
        return cycles

    @classmethod
    def import_cycle_members(
        cls, module: str, graph: Mapping[str, frozenset[str]]
    ) -> frozenset[str]:
        """Return the members of the runtime import cycle ``module`` closes.

        Returns:
            The cycle's modules, or nothing when no import path leads back.

        """
        reached: set[str] = set()
        pending = [*graph.get(module, ())]
        while pending:
            current = pending.pop()
            if current not in reached:
                reached.add(current)
                pending.extend(graph.get(current, ()))
        if module not in reached:
            return frozenset()
        cycles = cls.project_import_cycles({
            name: graph.get(name, frozenset()) for name in reached
        })
        return cycles.get(module, frozenset())

    @staticmethod
    def _import_law_known_prefix(module: str, known: frozenset[str]) -> str | None:
        """Return the longest dotted prefix of ``module`` the project defines.

        Returns:
            The longest dotted prefix of ``module`` the project defines.

        """
        parts = module.split(".")
        for size in range(len(parts), 0, -1):
            candidate = ".".join(parts[:size])
            if candidate in known:
                return candidate
        return None


__all__: list[str] = ["FlextInfraUtilitiesImportLawGraph"]
