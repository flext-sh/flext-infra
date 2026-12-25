"""Runtime import graphs from the canonical captured source engine.

Bootstrap membership is a source-epoch fact. Its snapshot memo retains native
module identities and resolver roots; changed source views replace that fact.
No host import finder or package execution participates in classification.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import ClassVar
from weakref import WeakKeyDictionary

from flext_cli import u

from flext_infra import c, e, m, p, t
from flext_infra._utilities import FlextInfraUtilitiesProjectDiscovery
from flext_infra._utilities._import_law import FlextInfraUtilitiesImportLawPolicy
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeImports,
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeSourceBasesAliases,
)


class FlextInfraUtilitiesImportLawGraph(FlextInfraUtilitiesImportLawPolicy):
    """Read and validate the runtime graph, including requested lazy providers."""

    # A module's name, place and text give its facts, so the candidate graph of a
    # plan parses only the sources that the plan rewrote. A lazy map declared in
    # another module is the one other input; the alias reader keeps it per run.
    _module_facts: ClassVar[
        MutableMapping[tuple[str, Path, str], p.Infra.ImportGraphModuleFacts]
    ] = {}
    # Whether opening a module loads a forbidden library, per project and per
    # source epoch: a view transition retires every answer.
    _reach: ClassVar[
        WeakKeyDictionary[
            p.Infra.RopeProject,
            tuple[int, MutableMapping[tuple[str, frozenset[str]], bool]],
        ]
    ] = WeakKeyDictionary()

    @classmethod
    def snapshot_import_graph(
        cls,
        project: p.Infra.RopeProject,
        *,
        resources: Sequence[p.Infra.RopeFile] | None = None,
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
        raw: MutableMapping[str, set[str]] = {}
        modules: MutableMapping[Path, str] = {}
        aliases: MutableMapping[str, str] = {}
        cls.codemod_progress("import graph start")
        due = 0.0
        for resource in (
            FlextInfraUtilitiesRopeCore.python_resources(project)
            if resources is None
            else resources
        ):
            due = cls.codemod_progress(
                f"import graph modules={len(modules)} file={resource.path}",
                due,
            )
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
            facts = cls._module_import_facts(project, resource, name)
            raw[name] = set(facts.imports)
            aliases.update({
                f"{name}.{export}": provider
                for export, provider in facts.aliases.items()
            })
        known = frozenset(raw)
        cls.codemod_progress(f"import graph finish modules={len(modules)}")
        graph = {
            name: frozenset(
                target
                for imported in targets
                if (
                    target := cls._import_law_known_prefix(
                        aliases.get(imported, imported), known
                    )
                )
                is not None
                and target != name
            )
            for name, targets in raw.items()
        }
        return graph, modules

    @classmethod
    def _module_import_facts(
        cls,
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeFile,
        name: str,
    ) -> p.Infra.ImportGraphModuleFacts:
        """Parse one module's runtime imports and lazy export providers.

        Returns:
            The module's import facts.

        """
        path = Path(resource.real_path).resolve()
        source = resource.read()
        key = (name, path, u.Cli.sha256_content(source))
        if known := cls._module_facts.get(key):
            return known
        package = name if path.name == c.Infra.INIT_PY else name.rpartition(".")[0]
        pymodule = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
        facts = m.Infra.ImportGraphModuleFacts(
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
        cls._module_facts[key] = facts
        return facts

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
    def new_import_cycles(
        cls,
        before: Mapping[str, frozenset[str]],
        after: Mapping[str, frozenset[str]],
        *,
        renamed: Mapping[str, str] | None = None,
    ) -> Mapping[str, t.StrTuple]:
        """Map each module of a cycle only ``after`` has to the members it imports.

        A cycle is not new when ``before`` already joined all its members, also
        under the names that ``renamed`` replaced.

        Returns:
            The modules of every new cycle and what each imports inside it.

        """
        names = {} if renamed is None else renamed
        known = {
            names.get(name, name): {names.get(member, member) for member in members}
            for name, members in cls.project_import_cycles(before).items()
        }
        return {
            name: tuple(sorted(after[name] & members))
            for name, members in sorted(cls.project_import_cycles(after).items())
            if not members <= known.get(name, set())
        }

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

    @classmethod
    def import_law_reaches(
        cls,
        project: p.Infra.RopeProject,
        module: str,
        forbidden: frozenset[str],
    ) -> bool:
        """Return whether opening ``module`` loads a forbidden top-level library.

        The walk follows each module's runtime imports and, for a name a lazy
        package publishes, only that name's provider, never the whole package.

        Returns:
            Whether a forbidden library is reachable at first access.

        """
        epoch = FlextInfraUtilitiesRopeRuntime.project_core(
            project
        ).module_cache.data_epoch
        memo = cls._reach.get(project)
        if memo is None or memo[0] != epoch:
            memo = (epoch, {})
            cls._reach[project] = memo
        key = (module, forbidden)
        if (known := memo[1].get(key)) is not None:
            return known
        memo[1][key] = reached = cls._import_law_walk(project, module, forbidden)
        return reached

    @classmethod
    def _import_law_walk(
        cls,
        project: p.Infra.RopeProject,
        module: str,
        forbidden: frozenset[str],
    ) -> bool:
        """Walk runtime imports from ``module`` until a forbidden library.

        Returns:
            Whether the walk reached a forbidden library.

        """
        seen: set[str] = set()
        pending = [module]
        while pending:
            current = pending.pop()
            if current.partition(".")[0] in forbidden:
                return True
            if current in seen:
                continue
            seen.add(current)
            resource = cls._import_law_module_file(project, current)
            if resource is None:
                package, _, name = current.rpartition(".")
                if package:
                    provider = cls._import_law_lazy_provider(project, package, name)
                    pending.append(provider or package)
                continue
            facts = cls._module_import_facts(project, resource, current)
            pending.extend(facts.imports)
        return False

    @classmethod
    def _import_law_lazy_provider(
        cls,
        project: p.Infra.RopeProject,
        package: str,
        name: str,
    ) -> str | None:
        """Return the module a lazy package names as the provider of ``name``.

        Returns:
            The provider module, or ``None`` when the package names none.

        """
        resource = cls._import_law_module_file(project, package)
        if resource is None:
            return None
        return cls._module_import_facts(project, resource, package).aliases.get(name)

    @staticmethod
    def _import_law_module_file(
        project: p.Infra.RopeProject, module: str
    ) -> p.Infra.RopeFile | None:
        """Return the Python source that defines ``module``, if it has one.

        A compiled extension or a folder without ``__init__.py`` has no source
        to read, so the walk stops there.

        Returns:
            The module's source file, or ``None``.

        """
        found = project.find_module(module)
        if FlextInfraUtilitiesRopeRuntimeTypes.folder_resource(found):
            found = (
                found.get_child(c.Infra.INIT_PY)
                if found.has_child(c.Infra.INIT_PY)
                else None
            )
        if FlextInfraUtilitiesRopeRuntimeTypes.file_resource(
            found
        ) and found.name.endswith(c.Infra.EXT_PYTHON):
            return found
        return None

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
