"""Detection of first-party imports that bypass the lazy package surface.

A consumer imports a name from the package that publishes it, so the owner
loads on use. Every other spelling is reported here. Packages, names and
modules are read from the source tree: this module lists none.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from pathlib import Path

from flext_infra import c, p
from flext_infra._utilities import FlextInfraUtilitiesProjectDiscovery
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules


class FlextInfraUtilitiesSemanticCutoverForbiddenImports:
    """Report namespace, direct-module and foreign-private imports."""

    @classmethod
    def forbidden_import_findings(
        cls,
        project: p.Infra.RopeProject,
        project_root: Path,
        file_path: Path,
        source: str,
    ) -> tuple[tuple[int, str], ...]:
        """Report each forbidden first-party import of one module.

        Package initializers and the lazy mechanism itself are out of scope:
        they are what publishes the names every other module consumes.

        Returns:
            The line and the reason of each finding, in source order.

        """
        module = FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
            file_path, project_root=project_root
        )
        if file_path.name == c.Infra.INIT_PY or (
            module.startswith(f"{c.Infra.LAZY_BOOTSTRAP_ROOT_PACKAGE}.")
            and module in cls._lazy_mechanism(project)
        ):
            return ()
        tree = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project, source
        ).get_ast()
        findings: list[tuple[int, str]] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                findings.extend(
                    (node.lineno, f"namespace import of {alias.name}")
                    for alias in node.names
                    if cls._generated_package(project, alias.name.split(".", 1)[0])
                )
            elif isinstance(
                node, ast.FunctionDef | ast.Name | ast.Attribute
            ) and cls._improvised_lazy(tree, node):
                findings.append((node.lineno, "lazy loading outside the lazy runtime"))
            elif isinstance(node, ast.ImportFrom):
                parents = module.split(".")
                target = ".".join((
                    *(parents[: len(parents) - node.level] if node.level else ()),
                    *((node.module,) if node.module else ()),
                ))
                findings.extend(
                    (node.lineno, reason)
                    for reason in cls._from_import_reasons(
                        project, parents[0], target, node.names
                    )
                )
        return tuple(sorted(findings))

    @staticmethod
    def stand_in_findings(
        project: p.Infra.RopeProject, source: str
    ) -> tuple[tuple[int, str], ...]:
        """Report each use of the removed stand-in machinery (ADR-018).

        It covers package initializers, where that machinery was generated.
        Resolution on first use with a cache is allowed and never reported.

        Returns:
            The line and the reason of each finding, in source order.

        """
        findings: list[tuple[int, str]] = []
        for node in ast.walk(
            FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
                project, source
            ).get_ast()
        ):
            match node:
                case ast.ImportFrom(names=aliases):
                    used = tuple(alias.name for alias in aliases)
                case (
                    ast.Name(id=name)
                    | ast.Attribute(attr=name)
                    | ast.ClassDef(name=name)
                    | ast.FunctionDef(name=name)
                    | ast.arg(arg=name)
                ):
                    used = (name,)
                case ast.keyword(arg=str(name)):
                    used = (name,)
                case _:
                    continue
            findings.extend(
                (node.lineno, f"removed lazy stand-in {name}")
                for name in used
                if name in c.Infra.LAZY_REMOVED_NAMES
            )
        return tuple(sorted(findings))

    @classmethod
    def _from_import_reasons(
        cls,
        project: p.Infra.RopeProject,
        consumer_root: str,
        module: str,
        names: list[ast.alias],
    ) -> tuple[str, ...]:
        """Explain why one ``from`` import bypasses the lazy surface.

        Returns:
            One reason per forbidden statement or imported name.

        """
        root = module.split(".", 1)[0]
        if root == "importlib" and any(name.name == "import_module" for name in names):
            return ("lazy loading outside the lazy runtime",)
        if not cls._generated_package(project, root):
            return ()
        if root != consumer_root and any(
            part.startswith("_") and not part.startswith("__")
            for part in module.split(".")
        ):
            return (f"private package {module} belongs to {root}",)
        initializer = cls._package_initializer(project, module)
        if initializer is None:
            return (f"direct import of module {module}",)
        published = FlextInfraUtilitiesRopeRuntimeModules.resolve_lazy_export_bindings(
            module,
            initializer,
            FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                project, initializer
            ).read(),
            project=project,
        )
        return tuple(
            f"module object {module}.{alias.name} used as a namespace"
            for alias in names
            if (alias.name not in published or not published[alias.name].attributes)
            and project.find_module(f"{module}.{alias.name}") is not None
        )

    @staticmethod
    def _improvised_lazy(
        tree: ast.Module, node: ast.FunctionDef | ast.Name | ast.Attribute
    ) -> bool:
        """Tell whether one node loads modules without the lazy runtime.

        Returns:
            Whether it is a module ``__getattr__`` or reads a dynamic importer.

        """
        match node:
            case ast.FunctionDef(name="__getattr__"):
                return node in tree.body
            case ast.Name(id="__import__") | ast.Attribute(attr="import_module"):
                return True
            case _:
                return False

    @classmethod
    def _lazy_mechanism(cls, project: p.Infra.RopeProject) -> frozenset[str]:
        """Collect the modules the lazy runtime itself is made of.

        Returns:
            The bootstrap module and the sibling modules it imports.

        """
        found: set[str] = set()
        pending = [c.Infra.LAZY_BOOTSTRAP_MODULE]
        while pending:
            module = pending.pop()
            resource = None if module in found else project.find_module(module)
            if resource is None or resource.is_folder():
                continue
            found.add(module)
            tree = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
                project,
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                    project, Path(resource.real_path)
                ).read(),
            ).get_ast()
            pending.extend(
                node.module
                for node in tree.body
                if isinstance(node, ast.ImportFrom)
                and node.module
                and node.module.startswith(f"{c.Infra.LAZY_BOOTSTRAP_ROOT_PACKAGE}.")
            )
        return frozenset(found)

    @staticmethod
    def _package_initializer(project: p.Infra.RopeProject, module: str) -> Path | None:
        """Locate the initializer of a package.

        Returns:
            The initializer, or ``None`` when ``module`` is not a package.

        """
        resource = project.find_module(module)
        if resource is None:
            return None
        initializer = Path(resource.real_path) / c.Infra.INIT_PY
        return initializer if initializer.is_file() else None

    @classmethod
    def _generated_package(cls, project: p.Infra.RopeProject, package: str) -> bool:
        """Tell whether a root package is a generator projection.

        Returns:
            Whether its initializer carries the generated header.

        """
        initializer = cls._package_initializer(project, package)
        return initializer is not None and (
            FlextInfraUtilitiesRopeRuntimeModules
            .file_resource_at(project, initializer)
            .read()
            .startswith(c.Infra.AUTOGEN_MARKER)
        )


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverForbiddenImports"]
