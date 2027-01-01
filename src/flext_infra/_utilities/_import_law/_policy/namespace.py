"""Import-law facts: namespaces, layers, lazy exports and facade routes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Mapping, MutableMapping
from functools import cache
from importlib.metadata import entry_points
from pathlib import Path
from types import MappingProxyType
from typing import Literal

from flext_cli import u

from flext_infra import c, config, p, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesNativeTooling,
    FlextInfraUtilitiesProjectDiscovery,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAnalysis,
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeSourceBasesAliases,
)


class FlextInfraUtilitiesImportLawPolicyNamespace:
    """Declare the namespace facts of the composed import policy."""

    @staticmethod
    def _module_bindings(tree: ast.Module) -> Mapping[str, ast.stmt]:
        """Return the module-level statement binding each top-level name.

        Returns:
            The last declaring statement for each module-level name.

        """
        bindings: MutableMapping[str, ast.stmt] = {}
        for statement in tree.body:
            names: list[str] = []
            match statement:
                case ast.Import(names=aliases) | ast.ImportFrom(names=aliases):
                    names = [
                        alias.asname or alias.name.partition(".")[0]
                        for alias in aliases
                    ]
                case (
                    ast.FunctionDef(name=name)
                    | ast.AsyncFunctionDef(name=name)
                    | ast.ClassDef(name=name)
                ):
                    names = [name]
                case ast.Assign(targets=targets):
                    names = [
                        target.id for target in targets if isinstance(target, ast.Name)
                    ]
                case ast.AnnAssign(value=None):
                    # A bare annotation declares a type and binds no name.
                    pass
                case (
                    ast.AnnAssign(target=ast.Name(id=name))
                    | ast.TypeAlias(name=ast.Name(id=name))
                ):
                    names = [name]
                case _:
                    pass
            for bound in names:
                bindings[bound] = statement
        return bindings

    @classmethod
    def _declared_binding(
        cls, bindings: Mapping[str, ast.stmt], name: str
    ) -> tuple[str, ast.stmt | None]:
        """Follow module-level name aliases without executing the provider.

        Returns:
            The original bound name and its declaring statement.

        Raises:
            ValueError: When aliases form a cycle.

        """
        seen: set[str] = set()
        while name not in seen:
            seen.add(name)
            binding = bindings.get(name)
            if not isinstance(binding, c.Infra.AST_ASSIGNMENT_TYPES) or not isinstance(
                binding.value, ast.Name
            ):
                return name, binding
            name = binding.value.id
        msg = f"Cyclic declared binding: {name}"
        raise ValueError(msg)

    @classmethod
    def import_namespace(
        cls,
        project_root: Path,
        file_path: Path,
        *,
        sources: Mapping[Path, str] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> tuple[Path, str] | None:
        """Return the namespace directory and dotted module of one file.

        Regular source packages and internal tiers own their root. A declared
        PEP 420 root instead delegates publication to its first regular package
        ancestor of the file, retaining the complete declared module identity.

        Returns:
            The namespace directory and the file's dotted module name, or
            ``None`` when the file belongs to no namespace of the project.

        """
        root = project_root.resolve()
        resolved = file_path.resolve()
        if not resolved.is_relative_to(root):
            return None
        relative = resolved.relative_to(root)
        source_dir = root / c.Infra.DEFAULT_SRC_DIR
        if relative.parts and relative.parts[0] == c.Infra.DEFAULT_SRC_DIR:
            relative = resolved.relative_to(source_dir)
            base = source_dir
        else:
            base = root
        namespace_name, *module_parts = relative.parts
        if not module_parts:
            return None
        namespace_dir = base / namespace_name
        init = namespace_dir / c.Infra.INIT_PY
        # A regular package needs no declaration lookup: the repository's
        # declared namespace packages are read only for an init-less tier.
        if not (
            source_project.source_query(init, "isfile")
            if source_project is not None
            else init in sources
            if sources is not None
            else init.is_file()
        ):
            if base != root or namespace_name not in (
                FlextInfraUtilitiesProjectDiscovery.repository_namespace_packages(
                    root, source_project=source_project
                )
            ):
                return None
            for part in module_parts[:-1]:
                namespace_dir /= part
                init = namespace_dir / c.Infra.INIT_PY
                if (
                    source_project.source_query(init, "isfile")
                    if source_project is not None
                    else init in sources
                    if sources is not None
                    else init.is_file()
                ):
                    break
            else:
                # Namespace admission does not fabricate a publishing package.
                namespace_dir = base / namespace_name
        return namespace_dir, FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
            resolved, project_root=root, source_project=source_project
        )

    @staticmethod
    def subfacade_subfolder(module: str) -> str | None:
        """Name the private subfolder a subfacade module may own.

        A subfacade is a direct module of a family folder: ``pkg._utilities.xlsx``
        may own ``pkg._utilities._xlsx``. A module inside a subfolder never is one.

        Returns:
            The dotted subfolder, or ``None`` when the module is no subfacade.

        """
        *packages, family, stem = ("", *module.split("."))
        return (
            f"{module.rpartition('.')[0]}._{stem}"
            if any(packages)
            and family.startswith("_")
            and not any(part.startswith("_") for part in (*packages, stem))
            else None
        )

    @classmethod
    def ruff_per_file_ignores(
        cls,
        project_root: Path,
        document: p.Infra.ToolConfigDocument,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonDict:
        """Compose the declared rows with one exact row per generated subfacade.

        Returns:
            The complete table for the published or the candidate sources.

        """
        rows = u.Cli.toml_mapping_ensure_path(
            FlextInfraUtilitiesNativeTooling.native_tool_configuration(
                document, c.Infra.RUFF
            ),
            (c.Infra.LINT_SECTION, c.Infra.PER_FILE_IGNORES),
        )
        rules = document.tools.ruff.lint.subfacade_rules
        return {
            **rows,
            **{
                module.as_posix(): list[t.JsonValue](rules)
                for module in cls.subfacade_modules(
                    project_root, source_project=source_project
                )
                if rules
            },
        }

    @classmethod
    def subfacade_modules(
        cls,
        project_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> tuple[Path, ...]:
        """List the generated subfacades that import only their subfolder inline.

        Ruff lifts a rule for a whole file, so one import outside the authorized
        form keeps the module out of the list and every finding visible. A
        candidate project answers with its planned sources, so a subfacade
        counts before its publication and a retired one no longer does.

        Returns:
            Each module path relative to the project root, in path order.

        """
        source_dir = project_root / c.Infra.DEFAULT_SRC_DIR
        modules = {
            directory / name
            for directory, _, names in (
                source_dir.walk()
                if source_project is None
                else source_project.source_walk(source_dir)
                if source_project.source_query(source_dir, "isdir")
                else ()
            )
            for name in names
            if name.endswith(c.Infra.EXT_PYTHON)
        }
        return tuple(
            sorted(
                module.relative_to(project_root)
                for module in modules
                if module.with_name(f"_{module.stem}") / c.Infra.INIT_PY in modules
                and (
                    subfolder := cls.subfacade_subfolder(
                        ".".join(module.relative_to(source_dir).with_suffix("").parts)
                    )
                )
                and (
                    source := module.read_text(encoding=c.DEFAULT_ENCODING)
                    if source_project is None
                    else source_project.source_text(module)
                ).startswith(c.Infra.AUTOGEN_MARKER)
                and cls._imports_only_inline_from(
                    FlextInfraUtilitiesRopeRuntime.build_string_module(
                        source_project, source
                    ).get_ast()
                    if source_project is None
                    else FlextInfraUtilitiesRopeCore.resolve_pymodule(
                        source_project,
                        FlextInfraUtilitiesRopeRuntime.file_resource_at(
                            source_project, module
                        ),
                    ).get_ast(),
                    subfolder,
                )
            )
        )

    @staticmethod
    def _imports_only_inline_from(tree: ast.Module, package: str) -> bool:
        """Return whether functions import, and only from one absolute package.

        Returns:
            Whether every import below module level belongs directly to a
            function and names the package.

        """
        authorized: list[bool] = []
        pending: list[tuple[ast.AST, ast.AST | None]] = [(tree, None)]
        while pending:
            parent, scope = pending.pop()
            for node in ast.iter_child_nodes(parent):
                if scope and isinstance(node, c.Infra.AST_IMPORT_TYPES):
                    authorized.append(
                        isinstance(scope, c.Infra.AST_FUNCTION_TYPES)
                        and isinstance(node, ast.ImportFrom)
                        and not node.level
                        and node.module == package
                    )
                pending.append((
                    node,
                    node if isinstance(node, c.Infra.AST_DEFINITION_TYPES) else scope,
                ))
        return bool(authorized) and all(authorized)

    @staticmethod
    @cache
    def _layer_alias_modules() -> Mapping[str, str]:
        """Derive the module stem of every declared layer alias.

        The core package binds each ``layer-aliases`` entry to a class; that
        class's module stem (and its private ``_<module>/`` package) ranks at
        the alias's declared layer. No module is listed here.

        Returns:
            The module stem of each alias mapped to the layer it ranks at.

        Raises:
            TypeError: If the core package binds an alias to no class.

        """
        _core_dir, published = (
            FlextInfraUtilitiesCodegenNamespace.core_package_exports()
        )
        modules: dict[str, str] = {}
        for alias, layer in config.Infra.tooling.lazy_init.layer_aliases.items():
            target = published.get(alias)
            if target is None or not target.startswith("."):
                msg = f"core package binds no module to layer alias: {alias}"
                raise TypeError(msg)
            modules[target.removeprefix(".")] = layer
        return MappingProxyType(modules)

    @classmethod
    def module_import_layer(cls, module: str, *, namespace: str | None = None) -> int:
        """Return the layer rank of one dotted module of a namespace.

        A module's layer is the first path segment, from its namespace
        downwards, that names a layer either directly (``settings``,
        ``config``, ``base``, ``services``, ``api``, ``cli``) or through the
        facade family it stands for (``_models`` and ``models.py`` stand for
        ``m``) or a declared layer alias binds it to (``_result`` ranks with
        ``u``); a module naming no layer sits in the ``other`` slot. Only
        private segments continue the search: the first public segment that
        names no layer ends it, so ``tests.unit._utilities`` is a test module,
        not the ``u`` layer. A process entry module runs last, so it ranks
        with the last layer.

        Returns:
            The index of the module's layer in the declared order.

        """
        order = tuple(config.Infra.tooling.lazy_init.import_layer_order)
        if module.endswith(".__main__"):
            return len(order) - 1
        families = {
            **cls._layer_alias_modules(),
            **{
                family.module: letter
                for letter, family in (
                    FlextInfraUtilitiesCodegenNamespace.facade_families().items()
                )
            },
        }
        for index, part in enumerate(
            module.split(".")[len(namespace.split(".")) if namespace else 1 :]
        ):
            if index and not part.startswith("_"):
                break
            stem = part.lstrip("_")
            layer = families.get(stem, stem)
            if layer not in order and index == 0:
                # A root-level declaration helper keeps the import layer of its
                # root singleton prefix: ``settings_models`` ranks with settings,
                # not as ``other``, so the reverse-import window keeps its order.
                layer = next(
                    (
                        role
                        for role in c.Infra.IMPORT_LAW_ROOT_SINGLETONS
                        if stem.startswith(f"{role}_")
                    ),
                    layer,
                )
            if layer in order:
                return order.index(layer)
            if not part.startswith("_"):
                break
        return order.index(c.Infra.IMPORT_LAW_OTHER_LAYER)

    @classmethod
    def import_package_open(cls, module: str, package: str) -> bool:
        """Judge whether a module may import from one package of its project.

        A public package is open to its whole project. A facade family is read
        by its own modules, by its facade and by layer zero, which loads before
        the facades exist (ADR-005). A private folder of the family holds what
        its subfacade loads on the first call, so besides layer zero only that
        subfacade and the modules of the folder read it: ``_utilities/_rope``
        opens to ``_utilities/rope.py`` and never to a sibling part. Any other
        private package is read by the package that contains it.

        Returns:
            Whether the package is open to the module.

        """
        private = tuple(part.startswith("_") for part in package.split("."))
        if not any(private):
            return True
        reader = module.replace("._", ".").split(".")
        owner = package.replace("._", ".").split(".")
        if private[0] or owner[1] not in {
            family.module
            for family in FlextInfraUtilitiesCodegenNamespace.facade_families().values()
        }:
            return reader[: private.index(True)] == owner[: private.index(True)]
        layers = tuple(config.Infra.tooling.lazy_init.import_layer_order)
        depth = 3 if private[2:3] == (True,) else 2
        return (
            reader[:depth] == owner[:depth]
            or layers[cls.module_import_layer(module)]
            in c.Infra.IMPORT_LAW_ROOT_SINGLETONS
        )

    @staticmethod
    @cache
    def pytest_plugin_modules() -> frozenset[str]:
        """Modules the installed distributions register as pytest11 plugins.

        Returns:
            The plugin module names read from installed entry-point metadata.

        """
        return frozenset(
            entry.module
            for entry in entry_points(group=c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP)
        )

    @classmethod
    def import_module_role(
        cls,
        module: str,
        *,
        namespace: str | None = None,
        bootstrap: bool = False,
    ) -> Literal["layer0", "family", "consumer"]:
        """Classify a module from its bootstrap fact and the family vocabulary.

        Layer zero is only what the package root executes before its lazy
        exports exist: the lazy import itself. The caller supplies that fact
        from the captured native graph; no name or path grants it. A facade
        family is a direct child of its namespace; a deeper directory that
        mirrors a family name (``tests/unit/_models``) is ordinary code.

        Returns:
            The resulting ``Literal['layer0', 'family', 'consumer']``.

        """
        if bootstrap:
            return "layer0"
        depth = len(namespace.split(".")) if namespace else 1
        families = FlextInfraUtilitiesCodegenNamespace.facade_families()
        return (
            "family"
            if any(
                part.lstrip("_") == family.module
                for part in module.split(".")[depth : depth + 1]
                for family in families.values()
            )
            else "consumer"
        )

    @classmethod
    def import_lazy_exports(
        cls,
        project_root: Path,
        package: str,
        *,
        sources: Mapping[Path, str] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Mapping[str, str] | None:
        """Map each name one owned package ``__init__`` publishes to its module.

        The package resolves under ``src/`` or the project root (internal
        tiers). Relative targets resolve against the package; a target naming
        another distribution (``flext_cli``) stays absolute. The parse is
        memoized by the existing source parser using the exact published
        content. Each lookup resolves the current file, so same-process
        publication and newly created packages cannot retain retired routes.

        Returns:
            The published name to absolute defining module mapping, or
            ``None`` when the dotted name is a module, a missing path or,
            without ``source_project``, a package of another project.

        """
        directory = cls.import_package_dir(
            project_root, package, sources=sources, source_project=source_project
        )
        if directory is None and source_project is not None:
            # A package another distribution owns publishes the same way.
            upstream = source_project.find_module(package)
            if isinstance(upstream, p.Infra.RopeRoot) and upstream.has_child(
                c.Infra.INIT_PY
            ):
                directory = Path(upstream.real_path)
        if directory is None:
            return None
        init = directory / c.Infra.INIT_PY
        return cls.lazy_export_routes(
            package,
            init,
            source_project.source_text(init)
            if source_project is not None
            else sources[init]
            if sources is not None
            else init.read_text(encoding=c.DEFAULT_ENCODING),
        )

    @staticmethod
    def lazy_export_routes(package: str, init: Path, source: str) -> Mapping[str, str]:
        """Map each name one package initializer publishes to its module.

        Returns:
            The published name to absolute defining module mapping.

        Raises:
            ValueError: If the initializer declares its lazy map indirectly.

        """
        targets, references = (
            FlextInfraUtilitiesRopeAnalysis.lazy_import_mapping_source(source)
        )
        if references:
            msg = f"{init}: lazy map is declared through {', '.join(references)}"
            raise ValueError(msg)
        return {
            name: f"{package}{module}" if module.startswith(".") else module
            for module, names in targets
            for name in names
        }

    @staticmethod
    def import_package_dir(
        project_root: Path,
        package: str,
        *,
        sources: Mapping[Path, str] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Path | None:
        """Return the directory of one dotted package the project owns.

        Returns:
            The package directory, or ``None`` for a module, a missing path or
            a package of another project.

        """
        top, *rest = package.split(".")
        for base in (project_root / c.Infra.DEFAULT_SRC_DIR, project_root):
            candidate = base.joinpath(top, *rest)
            init = candidate / c.Infra.INIT_PY
            if (
                source_project.source_query(init, "isfile")
                if source_project is not None
                else init in sources
                if sources is not None
                else init.is_file()
            ):
                return (
                    candidate
                    if FlextInfraUtilitiesProjectDiscovery.package_name_for_dir(
                        candidate,
                        project_root=project_root,
                        source_project=source_project,
                    )
                    == package
                    else None
                )
            top_init = base / top / c.Infra.INIT_PY
            if (
                source_project.source_query(top_init, "isfile")
                if source_project is not None
                else top_init in sources
                if sources is not None
                else top_init.is_file()
            ):
                return None
        return None

    @staticmethod
    def import_bootstrap_dependency(
        namespace: str,
        module: str,
        import_graph: Mapping[str, frozenset[str]],
    ) -> bool:
        """Identify modules the root executes before lazy exports are installed.

        Returns:
            Whether routing the module through its root would re-enter bootstrap.

        """
        pending = list(import_graph.get(namespace, ()))
        visited: set[str] = set()
        while pending:
            current = pending.pop()
            if current == module:
                return True
            if current not in visited:
                visited.add(current)
                pending.extend(import_graph.get(current, ()))
        return False

    @staticmethod
    def import_facade_dependencies(
        module: str,
        root_exports: Mapping[str, str],
        import_graph: Mapping[str, frozenset[str]],
    ) -> frozenset[str]:
        """Return facade aliases whose providers depend on the importing module."""
        dependencies: set[str] = set()
        for alias in c.Infra.ALIAS_NAMES | c.Infra.IMPORT_LAW_ROOT_SINGLETONS:
            provider = root_exports.get(alias)
            if provider is None:
                continue
            pending = [provider]
            visited: set[str] = set()
            while pending:
                current = pending.pop()
                if current == module:
                    dependencies.add(alias)
                    break
                if current not in visited:
                    visited.add(current)
                    pending.extend(import_graph.get(current, ()))
        return frozenset(dependencies)

    @staticmethod
    def _declared_binding_source(
        project: p.Infra.RopeProject,
        provider: p.Infra.RopeSemanticModule,
        root: Path,
        sources: Mapping[Path, str],
    ) -> tuple[str, Path, str] | None:
        """Capture the native provider's addressed module and authenticated source.

        Returns:
            The addressed module, path and source, or no source-bearing resource.

        Raises:
            TypeError: If a provider package lacks its native folder contract.

        """
        resource = provider.get_resource()
        if resource is None:
            return None
        if resource.is_folder():
            # The folder's owner addresses installed initializers outside the root.
            if not isinstance(resource, p.Infra.RopeRoot):
                msg = f"lazy route package has no folder contract: {resource.path}"
                raise TypeError(msg)
            resource = resource.get_child(c.Infra.INIT_PY)
        path = Path(resource.real_path).resolve()
        module_name = (
            FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
                path, project_root=root, source_project=project
            )
            if path.is_relative_to(root)
            else (
                FlextInfraUtilitiesProjectDiscovery.installed_module_name_for_file(path)
                or provider.get_name()
            )
        )
        source = (
            sources[path]
            if path.is_relative_to(root) and path in sources
            else FlextInfraUtilitiesRopeRuntime.require_file_resource(
                resource, path
            ).read()
        )
        return module_name, path, source

    @classmethod
    def resolve_declared_binding(
        cls,
        project: p.Infra.RopeProject,
        binding_identity: tuple[str, str],
        root: Path,
        sources: Mapping[Path, str],
        *,
        public_only: bool = False,
    ) -> p.Infra.RopePyName | None:
        """Follow the existing native lazy routes without losing tuple aliases.

        Public routing requires an initializer's explicit export declaration;
        ordinary source lookup can still address a direct module binding.
        Native provider capture propagates a TypeError for a missing folder contract.

        Returns:
            The declared native binding, or no eligible publication or binding.

        Raises:
            ValueError: If a lazy route cycles or does not name one binding.

        """
        module_name, alias_name = binding_identity
        provider = FlextInfraUtilitiesRopeRuntime.require_semantic_module(
            project.get_module(module_name)
        )
        visited: set[tuple[str, str]] = set()
        while captured := cls._declared_binding_source(
            project, provider, root, sources
        ):
            module_name, path, source = captured
            identity = module_name, alias_name
            if identity in visited:
                msg = f"cyclic lazy export {identity}"
                raise ValueError(msg)
            visited.add(identity)
            if not module_name:
                if public_only:
                    return None
                # Installed provider Rope cannot name (empty dotted name):
                # identity tracking is impossible, so resolve the alias
                # natively at this boundary instead of following further.
                alias_name, _boundary_declaration = cls._declared_binding(
                    cls._module_bindings(
                        FlextInfraUtilitiesRopeRuntime.require_parsed_module(
                            provider
                        ).get_ast()
                    ),
                    alias_name,
                )
                return provider.get_attributes().get(alias_name)
            routes = FlextInfraUtilitiesRopeSourceBasesAliases.lazy_export_bindings(
                module_name, path, source, project=project, pymodule=provider
            )
            if public_only and path.name == c.Infra.INIT_PY:
                initializer = FlextInfraUtilitiesRopeRuntime.require_source_module(
                    provider.get_module()
                )
                if alias_name not in (
                    FlextInfraUtilitiesRopeAnalysis.public_export_names_source(
                        initializer
                    )
                ):
                    return None
            route = routes.get(alias_name)
            if route is None:
                alias_name, _declaration = cls._declared_binding(
                    cls._module_bindings(
                        FlextInfraUtilitiesRopeRuntime.require_parsed_module(
                            project.get_module(module_name)
                        ).get_ast()
                    ),
                    alias_name,
                )
                binding = provider.get_attributes().get(alias_name)
                if not isinstance(binding, p.Infra.RopeImportedName):
                    return binding
                alias_name = binding.imported_name
                provider = FlextInfraUtilitiesRopeRuntime.require_semantic_module(
                    FlextInfraUtilitiesRopeCore.resolve_pymodule(
                        project,
                        FlextInfraUtilitiesRopeRuntime.imported_module_resource(
                            project, binding
                        ),
                    )
                )
                continue
            if len(route.attributes) != 1:
                msg = f"declaration export is not a named binding: {identity}"
                raise ValueError(msg)
            alias_name = route.attributes[0]
            provider = FlextInfraUtilitiesRopeRuntime.require_semantic_module(
                project.get_module(route.target)
            )
        return provider.get_attributes().get(alias_name)


__all__: list[str] = ["FlextInfraUtilitiesImportLawPolicyNamespace"]
