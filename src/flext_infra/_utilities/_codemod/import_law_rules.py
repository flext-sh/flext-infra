"""The one import-law verdict: cycles, forbidden forms and service isolation.

Mod, check and the edit gate block on the same facts: every module of a runtime
import cycle, every import outside the canonical lazy form, and every service or
test that imports outside the isolation its project declares.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path

from flext_infra import c, config, m, p
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesNamespaceConfig,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesProjectManagedArtifacts,
)
from flext_infra._utilities._codemod import (
    FlextInfraUtilitiesCodemodImportFormRules,
    FlextInfraUtilitiesCodemodProject,
)


class FlextInfraUtilitiesCodemodImportLawRules(
    FlextInfraUtilitiesCodemodImportFormRules
):
    """Report import cycles, forbidden imports and coupled services."""

    @classmethod
    def codemod_import_law_issues(
        cls, root: Path, files: Sequence[Path] = ()
    ) -> tuple[p.Infra.Issue, ...]:
        """Report the import-law verdict of a repository or of some sources.

        A cycle spans modules, so only the whole repository is judged for it;
        the form of an import is decided by the module that writes it.

        Returns:
            The import cycles, the forbidden imports and the coupled services.

        """
        if files:
            return cls.codemod_import_form_issues(root, files)
        return (
            *cls.codemod_import_cycle_issues(root),
            *cls.codemod_import_form_issues(root),
            *cls.codemod_service_isolation_issues(root),
        )

    @classmethod
    def codemod_import_cycle_issues(cls, root: Path) -> tuple[p.Infra.Issue, ...]:
        """Report every module the runtime import graph places in a cycle.

        The cycle is a whole-graph verdict over each governed project's
        module-level imports (ENFORCE-006): one issue per member module names
        the complete cycle, so mod and check block on the same graph.

        Returns:
            One blocking issue per module of every runtime import cycle.

        """
        resolved = root.resolve()
        issues: list[p.Infra.Issue] = []
        for project_root in FlextInfraUtilitiesProjectDiscovery.governed_project_roots(
            resolved
        ):
            if not FlextInfraUtilitiesNamespaceConfig.namespace_enabled(project_root):
                continue
            graph, modules = FlextInfraUtilitiesCodemodProject.project_import_graph(
                project_root
            )
            cycles = FlextInfraUtilitiesCodemodProject.project_import_cycles(graph)
            issues.extend(
                m.Infra.Issue(
                    file=path.relative_to(resolved).as_posix(),
                    line=1,
                    column=1,
                    code=c.Infra.CODEMOD_IMPORT_CYCLE_CODE,
                    message=(
                        f"Runtime import of `{module}` closes an import cycle "
                        f"({' -> '.join(sorted(cycles[module]))}): break it at "
                        "the module that does not own the dependency."
                    ),
                )
                for path, module in sorted(modules.items())
                if module in cycles
            )
        return tuple(issues)

    @classmethod
    def codemod_service_isolation_issues(cls, root: Path) -> tuple[p.Infra.Issue, ...]:
        """Report services and tests that import outside the isolation law.

        A service imports settings, config, base, the facade families and
        letters, public FLEXT roots and the standard library; a test adds the
        project's api and cli. ``x.py`` and ``_x/`` are one service.

        Returns:
            One issue per forbidden import and per stale pending entry.

        """
        resolved = root.resolve()
        issues: list[p.Infra.Issue] = []
        for project_root in FlextInfraUtilitiesProjectDiscovery.governed_project_roots(
            resolved
        ):
            if not (project_root / c.Infra.PROJECT_TOOLING_PATH).is_file():
                continue
            law = (
                FlextInfraUtilitiesProjectManagedArtifacts
                .load_tooling_inputs(project_root)
                .unwrap()
                .document.import_law
            )
            if law is None:
                continue
            for pending, units in (
                (law.pending_services, cls._service_units(project_root)),
                (law.pending_tests, cls._test_units(project_root)),
            ):
                if pending is not None:
                    issues.extend(
                        cls._isolation_issues(
                            (resolved, project_root), pending, tuple(units)
                        )
                    )
        return tuple(issues)

    @classmethod
    def _isolation_issues(
        cls,
        roots: tuple[Path, Path],
        pending: tuple[str, ...],
        units: tuple[tuple[str, Path], ...],
    ) -> Iterator[p.Infra.Issue]:
        """Judge one governed surface against its pending list.

        Yields:
            Each forbidden import of an unlisted unit and each stale entry.

        """
        resolved, project_root = roots
        coupled: set[str] = set()
        for unit, path in units:
            for line, origin in cls._forbidden_imports(project_root, path):
                coupled.add(unit)
                if unit in pending:
                    continue
                yield m.Infra.Issue(
                    file=path.relative_to(resolved).as_posix(),
                    line=line,
                    column=1,
                    code=c.Infra.CODEMOD_SERVICE_ISOLATION_CODE,
                    message=(
                        f"`{unit}` imports `{origin}`: move the shared code to its "
                        "facade family or receive it through a port wired in api."
                    ),
                )
        for entry in pending:
            if entry not in coupled:
                yield m.Infra.Issue(
                    file=(project_root / c.Infra.PROJECT_TOOLING_PATH)
                    .relative_to(resolved)
                    .as_posix(),
                    line=1,
                    column=1,
                    code=c.Infra.CODEMOD_SERVICE_PENDING_CODE,
                    message=f"`{entry}` obeys the isolation law: remove it.",
                )

    @staticmethod
    def _service_units(project_root: Path) -> Iterator[tuple[str, Path]]:
        """Name the service every module under ``services/`` belongs to.

        Yields:
            The service name and one of its modules.

        """
        for services in sorted(
            (project_root / c.Infra.DEFAULT_SRC_DIR).glob("*/services")
        ):
            for path in sorted(services.rglob("*.py")):
                part = path.relative_to(services).parts[0]
                if part != c.Infra.INIT_PY:
                    yield part.removesuffix(c.Infra.EXT_PYTHON).lstrip("_"), path

    @staticmethod
    def _test_units(project_root: Path) -> Iterator[tuple[str, Path]]:
        """Name every test module by its project-relative path.

        Yields:
            The relative path and the module.

        """
        for path in sorted((project_root / c.Infra.DIR_TESTS).rglob("*.py")):
            yield path.relative_to(project_root).as_posix(), path

    @classmethod
    def _forbidden_imports(
        cls, project_root: Path, path: Path
    ) -> Iterator[tuple[int, str]]:
        """Read every import of one module, deferred and type-only included.

        An initializer publishes its modules, and each of them is judged itself.

        Yields:
            The line and the origin of each import the law forbids.

        """
        if path.name == c.Infra.INIT_PY:
            return
        source = path.read_text(encoding=c.DEFAULT_ENCODING)
        if source.startswith(c.Infra.AUTOGEN_HEADER):
            return
        module = FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
            path, project_root=project_root
        )
        package = module.split(".")[:-1]
        owners = cls._layer_owners(project_root)
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                imported = [(alias.name, None) for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = package[: len(package) - node.level + 1] if node.level else []
                target = ".".join((*base, *filter(None, (node.module,))))
                imported = [(target, alias.name) for alias in node.names]
            else:
                continue
            for target, name in imported:
                origin = cls._import_origin(project_root, target, name)
                if origin not in owners and not cls._isolated_import(
                    module, (target, name), origin
                ):
                    yield node.lineno, origin

    @classmethod
    def _layer_owners(cls, project_root: Path) -> frozenset[str]:
        """Resolve the modules that declare the project's settings and config.

        The package root names them, so a project keeps its own file names.

        Returns:
            The modules publishing the ``settings`` and ``config`` singletons.

        """
        return frozenset(
            cls._import_origin(project_root, package.name, name)
            for package in (project_root / c.Infra.DEFAULT_SRC_DIR).iterdir()
            if (package / c.Infra.INIT_PY).is_file()
            for name in c.Infra.IMPORT_LAW_ROOT_SINGLETONS
        )

    @staticmethod
    def _import_origin(project_root: Path, module: str, name: str | None) -> str:
        """Follow the lazy exports of owned packages to the defining module.

        Returns:
            The module that declares the name, or the imported module.

        """
        visited: set[str] = set()
        while name is not None and module not in visited:
            visited.add(module)
            exports = FlextInfraUtilitiesCodemodProject.import_lazy_exports(
                project_root, module
            )
            if exports is None:
                break
            if name not in exports:
                return f"{module}.{name}"
            module = exports[name]
        return module

    @classmethod
    def _isolated_import(
        cls, consumer: str, imported: tuple[str, str | None], origin: str
    ) -> bool:
        """Judge one import by the name it binds and the module that owns it.

        Returns:
            Whether the isolation law admits the import.

        """
        target, name = imported
        root = origin.partition(".")[0]
        declared = target.partition(".")[0]
        public = "." not in target
        if name in c.Infra.ALIAS_NAMES and (
            origin != target or declared.startswith("flext_")
        ):
            return public and name in c.Infra.SERVICE_ISOLATION_ALIASES
        if root in {
            *sys.stdlib_module_names,
            *config.Infra.tooling.lazy_init.stdlib_backports,
        }:
            return True
        if root.startswith("flext_") and root != consumer.partition(".")[0]:
            # An owned root republishes FLEXT names; elsewhere only the public
            # root of the FLEXT package is an API.
            return declared != root or (public and not (name or "").startswith("_"))
        return cls._admitted_layer(consumer.split("."), origin.split("."))

    @staticmethod
    def _admitted_layer(consumer: list[str], origin: list[str]) -> bool:
        """Judge an import that no FLEXT root and no standard module owns.

        Returns:
            Whether the origin is the consumer's own unit or an admitted layer.

        """
        testing = consumer[0] == c.Infra.DIR_TESTS
        if len(origin) == 1 or not (testing or origin[0] == consumer[0]):
            return False
        if testing and origin[0] == consumer[0]:
            return True
        if not testing and origin[1] == consumer[1]:
            return origin[2:3] != [] and (
                origin[2].lstrip("_") == consumer[2].lstrip("_")
            )
        return origin[1].lstrip("_") in {
            *c.Infra.SERVICE_ISOLATION_MODULES,
            *(c.Infra.SERVICE_ISOLATION_TEST_MODULES if testing else ()),
            *(
                family.module
                for family in (
                    FlextInfraUtilitiesCodegenNamespace.facade_families().values()
                )
            ),
        }


__all__: list[str] = ["FlextInfraUtilitiesCodemodImportLawRules"]
