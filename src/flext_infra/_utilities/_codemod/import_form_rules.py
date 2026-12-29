"""Import-form law: every import outside the one canonical form is reported.

``from <package> import <name>``, from the lazy package that publishes the name,
is the only form (ADR-028 Decisions 1, 2 and 10). Each verdict is computed from
the sources: which package publishes the name, which layer owns it and which
distribution declares it. A report is a warning until the codemod has converted
every project (operator, 2026-12-25); no module is listed as an exception. The
only modules not judged are package initializers and the lazy import itself: the
modules a package root executes before its lazy exports exist. No other
module loads a module by itself, declares a stand-in or answers for its names,
except the one singleton entry (ADR-016 item 6): ``fetch_global()``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterable, Iterator, Mapping
from functools import cache, partial
from importlib.metadata import EntryPoint
from importlib.util import find_spec
from pathlib import Path

from flext_cli import u
from rope.base import ast

from flext_infra import c, config, m, p
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesImportLaw,
    FlextInfraUtilitiesProjectDiscovery,
)
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSourceBindingCollector


class FlextInfraUtilitiesCodemodImportFormRules(FlextInfraUtilitiesImportLaw):
    """Warn about every import that is not the canonical lazy form."""

    @classmethod
    def codemod_import_form_issues(
        cls, root: Path, files: Iterable[Path] | None = None
    ) -> tuple[p.Infra.Issue, ...]:
        """Report every forbidden import of the governed Python sources.

        Args:
            root: The repository whose projects are judged.
            files: The sources to judge; every governed source when omitted.

        Returns:
            One warning per import statement and forbidden form.

        """
        resolved = root.resolve()
        selected = None if files is None else {path.resolve() for path in files}
        issues: list[p.Infra.Issue] = []
        for project in FlextInfraUtilitiesProjectDiscovery.governed_project_roots(
            resolved
        ):
            modules = {
                path: FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
                    path, project_root=project
                )
                for target in FlextInfraUtilitiesProjectDiscovery.governed_scan_targets(
                    project
                )
                if (path := project / target).suffix == c.Infra.EXT_PYTHON
            }
            judged = sorted(
                path
                for path in modules
                if path.name != c.Infra.INIT_PY
                and (selected is None or path in selected)
            )
            if not judged:
                continue
            # One verdict reads each source once; the next one reads it again.
            parsed = cache(cls._parsed)
            lazy = cls._lazy_modules(modules, parsed)
            published = cache(partial(cls._published, project))
            subfacades = {project / path for path in cls.subfacade_modules(project)}
            runners = cls._test_runner_modules(project, modules)
            for path in judged:
                if modules[path] in lazy:
                    continue
                issues.extend(
                    m.Infra.Issue(
                        file=path.relative_to(resolved).as_posix(),
                        line=line,
                        column=1,
                        code=c.Infra.CODEMOD_IMPORT_FORM_CODE,
                        message=reason,
                        severity=c.Infra.GateSeverity.WARNING.value,
                    )
                    for line, reason in cls._forbidden_forms(
                        published,
                        modules[path],
                        parsed(path),
                        subfacade=path in subfacades,
                        test_runner=path in runners,
                    )
                )
        return tuple(issues)

    @staticmethod
    def _test_runner_modules(
        project: Path, modules: Mapping[Path, str]
    ) -> frozenset[Path]:
        """Elect the modules that may open pytest (import-law PRD, R-24).

        Returns:
            The tests, the ``conftest.py`` outside ``src``, flext-tests and each
            plugin that the project's own manifest declares.

        """
        manifest = (project / c.PYPROJECT_FILENAME).read_text(c.DEFAULT_ENCODING)
        declared = m.Infra.FreshImportMetadata.model_validate(
            u.Cli.toml_mapping_from_text(manifest)
        ).project.entry_points
        group = (declared or {}).get(c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP, {})
        plugins = {
            EntryPoint(name=name, value=value, group="").module
            for name, value in group.items()
        }
        source = project / c.Infra.DEFAULT_SRC_DIR
        return frozenset(
            path
            for path, module in modules.items()
            if module in plugins
            or module.partition(".")[0] == c.Infra.FRESH_IMPORT_PYTEST_PACKAGE
            or path.is_relative_to(project / c.Infra.DIR_TESTS)
            or (
                path.name == c.Infra.NAMESPACE_PYTEST_CONFTEST_MODULE
                and not path.is_relative_to(source)
            )
        )

    @staticmethod
    def _parsed(path: Path) -> ast.Module:
        """Read one source.

        Returns:
            Its syntax tree.

        """
        return ast.parse(path.read_text(encoding=c.DEFAULT_ENCODING))

    @staticmethod
    def _lazy_modules(
        modules: Mapping[Path, str], parsed: Callable[[Path], ast.Module]
    ) -> frozenset[str]:
        """Follow what each package root executes before its exports exist.

        Returns:
            The project's own lazy import modules.

        """
        paths = {name: path for path, name in modules.items()}
        packages = {
            name for name, path in paths.items() if path.name == c.Infra.INIT_PY
        }
        reached: set[str] = set()
        pending = [name for name in packages if "." not in name]
        while pending:
            for node in parsed(paths[pending.pop()]).body:
                if (
                    isinstance(node, ast.ImportFrom)
                    and node.module in paths
                    and node.module not in reached | packages
                ):
                    reached.add(node.module)
                    pending.append(node.module)
        return frozenset(reached)

    @classmethod
    def _forbidden_forms(
        cls,
        published: Callable[[str], Mapping[str, str] | None],
        module: str,
        tree: ast.Module,
        *,
        subfacade: bool,
        test_runner: bool,
    ) -> Iterator[tuple[int, str]]:
        """Judge every import of one module.

        The functions of a generated subfacade import by name from the lazy
        package of its own subfolder (ADR-018, ``u`` rule). A module of the test
        runner opens it in the native form alone, ``import pytest``.

        Yields:
            The line and the violated law of each forbidden import.

        """
        typing_only = {
            id(child)
            for node in tree.body
            if isinstance(node, ast.If)
            and FlextInfraUtilitiesRopeSourceBindingCollector.type_checking_test(
                node.test
            )
            for child in node.body
        }
        nodes = tuple(ast.walk(tree))
        header = {id(node) for node in tree.body} | typing_only
        if subfacade:
            header |= {
                id(child)
                for node in nodes
                if isinstance(node, c.Infra.AST_FUNCTION_TYPES)
                for child in ast.walk(node)
            }
        yield from cls._improvised_forms(tree, nodes)
        for node in nodes:
            if isinstance(node, ast.Import | ast.ImportFrom):
                if id(node) not in header:
                    yield node.lineno, "import outside the module header"
                if test_runner and ast.unparse(node) == f"import {c.Infra.PYTEST}":
                    continue
                reasons = cls._statement_forms(
                    published, module, node, runtime=id(node) not in typing_only
                )
                for reason in reasons:
                    yield node.lineno, reason

    @classmethod
    def _improvised_forms(
        cls, tree: ast.Module, nodes: tuple[ast.AST, ...]
    ) -> Iterator[tuple[int, str]]:
        """Find what one module uses to replace the lazy import runtime.

        Yields:
            The line and the reason of each loader, stand-in and entry.

        """
        bound = cls._bound_modules(nodes)
        for node in nodes:
            if not isinstance(node, ast.expr | ast.stmt | ast.keyword):
                continue
            if loader := cls._module_loader(node, bound):
                yield node.lineno, f"`{loader}` loads a module by itself"
            for name in c.Infra.LAZY_REMOVED_NAMES.intersection(cls._node_names(node)):
                yield node.lineno, f"`{name}` is a stand-in"
        for entry in tree.body:
            if (
                isinstance(entry, ast.FunctionDef)
                and entry.name == "__getattr__"
                and not cls._singleton_entry(entry)
            ):
                yield entry.lineno, "module `__getattr__` replaces the lazy exports"

    @staticmethod
    def _node_names(node: ast.AST) -> tuple[str, ...]:
        """Name what one node declares, imports or reads as a member.

        A local variable of the same name replaces nothing.

        Returns:
            The names, or nothing for any other node.

        """
        match node:
            case ast.ImportFrom(names=aliases):
                return tuple(alias.name for alias in aliases)
            case (
                ast.ClassDef(name=str(name))
                | ast.FunctionDef(name=str(name))
                | ast.Attribute(attr=str(name))
                | ast.keyword(arg=str(name))
            ):
                return (name,)
            case _:
                return ()

    @staticmethod
    def _bound_modules(nodes: tuple[ast.AST, ...]) -> Mapping[str, str]:
        """Resolve each name an import binds to what it stands for.

        Returns:
            The dotted origin of each bound name; a second name changes nothing.

        """
        bound: dict[str, str] = {}
        for node in nodes:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.partition(".")[0]
                    bound[alias.asname or root] = alias.name if alias.asname else root
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    bound[alias.asname or alias.name] = f"{node.module}.{alias.name}"
        return bound

    @staticmethod
    def _module_loader(node: ast.AST, bound: Mapping[str, str]) -> str:
        """Name the module loader one node imports or reads.

        The import of a loader is the violation, whatever name it binds, so its
        later calls are not counted again.

        Returns:
            The dotted loader, or an empty text.

        """
        match node:
            case ast.ImportFrom(module=module, names=aliases):
                read = {f"{module}.{alias.name}" for alias in aliases}
            case ast.Attribute(attr=member) if any(
                loader.endswith(f".{member}") for loader in c.Infra.MODULE_LOADERS
            ):
                head, _, rest = ast.unparse(node).partition(".")
                read = {f"{bound.get(head, head)}.{rest}"}
            case ast.Name(id=name) if name not in bound:
                read = {name}
            case _:
                return ""
        return ", ".join(sorted(c.Infra.MODULE_LOADERS & read))

    @staticmethod
    def _singleton_entry(entry: ast.FunctionDef) -> bool:
        """Tell whether a module entry only publishes its own singleton.

        Returns:
            Whether every value it returns is one ``fetch_global()`` call.

        """
        returned = [node for node in ast.walk(entry) if isinstance(node, ast.Return)]
        return bool(returned) and all(
            isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Attribute)
            and node.value.func.attr == "fetch_global"
            for node in returned
        )

    @classmethod
    def _statement_forms(
        cls,
        published: Callable[[str], Mapping[str, str] | None],
        module: str,
        node: ast.Import | ast.ImportFrom,
        *,
        runtime: bool,
    ) -> tuple[str, ...]:
        """Judge every name one import statement binds.

        Returns:
            The violated laws, or nothing for the canonical form.

        """
        if isinstance(node, ast.Import):
            judged = [
                cls._module_import(published, module, alias.name)
                for alias in node.names
            ]
        elif node.level or node.module is None:
            judged = ["relative import"]
        else:
            judged = [
                cls._name_import(
                    published, module, (node.module, alias.name), runtime=runtime
                )
                or cls._renamed_import(published, node.module, alias)
                for alias in node.names
            ]
        return tuple(reason for reason in judged if reason)

    @classmethod
    def _module_import(
        cls,
        published: Callable[[str], Mapping[str, str] | None],
        module: str,
        target: str,
    ) -> str:
        """Judge ``import target``.

        Returns:
            The violated law, or nothing for an admitted import.

        """
        if published(target.partition(".")[0]) is not None:
            return f"`import {target}` binds a package object"
        return cls._external_import(published, module, target)

    @classmethod
    def _external_import(
        cls,
        published: Callable[[str], Mapping[str, str] | None],
        module: str,
        target: str,
    ) -> str:
        """Judge the import of a module no FLEXT package owns.

        Returns:
            The violated law, or nothing for an admitted import.

        """
        if target.partition(".")[0] in {
            *sys.stdlib_module_names,
            *config.Infra.tooling.lazy_init.stdlib_backports,
        }:
            return ""
        if target.partition(".")[0] in c.Infra.FRESH_IMPORT_PYTEST:
            return f"external library `{target}` outside `import pytest` of a test"
        if cls._declares(published, module):
            return ""
        return f"external library `{target}` outside the c/t/p/m/u facades"

    @classmethod
    def _name_import(
        cls,
        published: Callable[[str], Mapping[str, str] | None],
        module: str,
        imported: tuple[str, str],
        *,
        runtime: bool,
    ) -> str:
        """Judge ``from package import name``.

        Returns:
            The violated law, or nothing for the canonical form.

        """
        package, name = imported
        if published(package.partition(".")[0]) is None:
            return cls._external_import(published, module, package)
        exports = published(package)
        if exports is None:
            return f"`{package}` is a module path, not the package that publishes it"
        if name not in exports:
            return f"`{package}` publishes no `{name}`: module object or star import"
        if not cls.import_package_open(module, package):
            return f"`{package}` belongs to another family or package"
        return cls._layer_order(published, module, imported, runtime=runtime)

    @staticmethod
    def _renamed_import(
        published: Callable[[str], Mapping[str, str] | None],
        package: str,
        alias: ast.alias,
    ) -> str:
        """Judge ``from package import Name as other``.

        Only a facade letter or a root singleton may take a second name, where
        a module composes its own beside it (ADR-028 Decision 10).

        Returns:
            The violated law, or nothing for a name that keeps its spelling.

        """
        if (
            alias.asname in {None, alias.name}
            or published(package.partition(".")[0]) is None
            or alias.name in c.Infra.ALIAS_NAMES | c.Infra.IMPORT_LAW_ROOT_SINGLETONS
        ):
            return ""
        return f"`{alias.name}` renamed to `{alias.asname}`: a stand-in for its name"

    @classmethod
    def _layer_order(
        cls,
        published: Callable[[str], Mapping[str, str] | None],
        module: str,
        imported: tuple[str, str],
        *,
        runtime: bool,
    ) -> str:
        """Judge an own name against the layer that declares it.

        The letters of another distribution are the composition route of every
        family (ADR-028 Decision 10), so they have no rank here.

        Returns:
            The violated law, or nothing for a name of an earlier layer.

        """
        package, name = imported
        origin = cls._declaring_module(published, package, name)
        if origin.partition(".")[0] != module.partition(".")[0]:
            return ""
        family = cls._family(origin)
        if "." not in package and family and cls._family(module) == family:
            return f"`{name}` of its own family through the package root"
        # Operational aliases (`r`, `e`, `x`, `h`, `d`) name no layer: the law
        # binds them at runtime in every module.
        order = config.Infra.tooling.lazy_init.import_layer_order
        rank = cls.module_import_layer(origin)
        layered = order[rank] != c.Infra.IMPORT_LAW_OTHER_LAYER and (
            name not in c.Infra.ALIAS_NAMES or name in order
        )
        reader = cls.module_import_layer(module)
        # Layer zero loads before the facades exist, so it reads a family from
        # the family's own package (ADR-005).
        if (
            "." in package
            and family
            and order[reader] in (c.Infra.IMPORT_LAW_ROOT_SINGLETONS)
        ):
            return ""
        if runtime and layered and rank > reader:
            return f"`{name}` belongs to a later layer and is read at runtime"
        return ""

    @classmethod
    def _declaring_module(
        cls,
        published: Callable[[str], Mapping[str, str] | None],
        package: str,
        name: str,
    ) -> str:
        """Follow the lazy exports to the module that declares a name.

        Returns:
            The declaring module.

        """
        visited: set[str] = set()
        module = package
        while module not in visited:
            visited.add(module)
            exports = published(module)
            if exports is None or name not in exports:
                break
            module = exports[name]
        return module

    @classmethod
    def _declares(
        cls, published: Callable[[str], Mapping[str, str] | None], module: str
    ) -> bool:
        """Judge whether a module may read a library of its own accord.

        The facade families and layer zero declare the libraries they compose.
        A heavy library has one module of its own, published by the package root
        as a lazy entry no facade composes (ADR-018).

        Returns:
            Whether the module owns a library boundary.

        """
        layer = config.Infra.tooling.lazy_init.import_layer_order[
            cls.module_import_layer(module)
        ]
        return (
            bool(cls._family(module))
            or layer in c.Infra.IMPORT_LAW_ROOT_SINGLETONS
            or (
                layer == c.Infra.IMPORT_LAW_OTHER_LAYER
                and module in (published(module.partition(".")[0]) or {}).values()
            )
        )

    @staticmethod
    def _family(module: str) -> str:
        """Name the facade family a module belongs to.

        Returns:
            The family letter, or nothing outside the families.

        """
        part = module.split(".")[1:2]
        return next(
            (
                letter
                for letter, family in (
                    FlextInfraUtilitiesCodegenNamespace.facade_families().items()
                )
                if part and part[0].lstrip("_") == family.module
            ),
            "",
        )

    @classmethod
    def _published(cls, project: Path, package: str) -> Mapping[str, str] | None:
        """Read what one lazy package publishes, owned or installed.

        Another distribution publishes through its root alone.

        Returns:
            Each published name and its module, or ``None`` when the dotted
            name is no package with a lazy initializer.

        """
        owned = cls.import_lazy_exports(project, package)
        root, *inner = package.split(".")
        if owned is not None or cls.import_package_dir(project, root) is not None:
            return owned
        installed = None if inner else cls._installed_package(root)
        if installed is None:
            return None
        init = installed / c.Infra.INIT_PY
        source = init.read_text(encoding=c.DEFAULT_ENCODING) if init.is_file() else ""
        if "_LAZY_IMPORTS" not in source:
            return None
        return cls.lazy_export_routes(package, init, source)

    @staticmethod
    @cache
    def _installed_package(root: str) -> Path | None:
        """Locate one installed distribution package.

        Only the location is remembered: what a package publishes is read again
        on every verdict, so a source written by this process is never missed.

        Returns:
            The package directory, or ``None`` for the standard library, a
            plain module and a name nothing installs.

        """
        spec = None if root in sys.stdlib_module_names else find_spec(root)
        locations = None if spec is None else spec.submodule_search_locations
        return Path(locations[0]) if locations else None


__all__: list[str] = ["FlextInfraUtilitiesCodemodImportFormRules"]
