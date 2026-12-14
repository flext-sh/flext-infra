"""Public API extraction helpers for code-driven documentation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping, MutableSequence
from contextlib import ExitStack
from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import _typings
from flext_infra._utilities import _pyproject, _rope

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from typing import ClassVar

    from flext_infra import p, t


class FlextInfraUtilitiesDocsApi:
    """Extract public package metadata, exports, modules, and docstring issues."""

    _ALIAS_EXPORTS: ClassVar[Sequence[str]] = (
        "c",
        "d",
        "e",
        "h",
        "m",
        "p",
        "r",
        "s",
        "t",
        "u",
        "x",
    )

    @staticmethod
    def _string_values(value: t.JsonValue | None) -> Sequence[str]:
        """Normalize one infra sequence payload into strings.

        Returns:
            The resulting ``Sequence[str]``.

        """
        if value is None:
            return []
        items = _typings.FlextInfraTypesAdapters.SEQ.validate_python(value)
        return [str(item) for item in items]

    @staticmethod
    def _string_mapping(value: t.JsonValue | None) -> Mapping[str, str]:
        """Normalize one infra mapping payload into string keys and values.

        Returns:
            The resulting ``Mapping[str, str]``.

        """
        if value is None:
            return {}
        items = _typings.FlextInfraTypesAdapters.MAPPING.validate_python(value)
        return {key: str(entry) for key, entry in items.items()}

    @staticmethod
    def _module_file(
        project_root: Path,
        module_name: str,
        *,
        rope_project: p.Infra.RopeProject,
    ) -> Path:
        """Resolve a Python module path to its file path.

        Returns:
            The resulting ``Path``.

        """
        parts = module_name.split(".")
        src_dir: str = flext_infra.c.Infra.DEFAULT_SRC_DIR
        init_py: str = flext_infra.c.Infra.INIT_PY
        ext_python: str = flext_infra.c.Infra.EXT_PYTHON
        base = project_root / src_dir / parts[0]
        if len(parts) == 1:
            return base / init_py
        module_file = base.joinpath(*parts[1:]).with_suffix(ext_python)
        if rope_project.source_query(module_file, "exists"):
            return module_file
        package_init = base.joinpath(*parts[1:]) / init_py
        return (
            package_init
            if rope_project.source_query(package_init, "exists")
            else module_file
        )

    @staticmethod
    def _source_text(path: Path, *, rope_project: p.Infra.RopeProject) -> str | None:
        """Read a module source when it exists.

        Returns:
            The module source text, or no content when unavailable.

        """
        return (
            rope_project.source_text(path)
            if rope_project.source_query(path, "exists")
            else None
        )

    @classmethod
    def _resolve_assignment_strings(
        cls,
        project_root: Path,
        *,
        module_name: str,
        symbol_name: str,
        visited: frozenset[str] = frozenset(),
        rope_project: p.Infra.RopeProject,
    ) -> Sequence[str]:
        """Resolve a literal string assignment through imported symbols.

        Returns:
            The resulting ``Sequence[str]``.

        """
        key = f"{module_name}:{symbol_name}"
        if key in visited:
            return []
        module_file = cls._module_file(
            project_root, module_name, rope_project=rope_project
        )
        source = cls._source_text(module_file, rope_project=rope_project)
        if source is None:
            return []
        source_module = _rope.FlextInfraUtilitiesRopeRuntime.require_source_module(
            rope_project.get_pymodule(
                rope_project.get_resource(
                    module_file.relative_to(
                        Path(rope_project.root.real_path)
                    ).as_posix()
                )
            )
        )
        values = _rope.FlextInfraUtilitiesRopeAnalysis.module_assignment_strings_source(
            source_module,
            symbol_name,
        )
        if values:
            return values
        # Resolve through import aliases to the
        # ORIGINAL symbol — lazy __unit__ contracts bind PUBLIC_EXPORTS as
        # _PUBLIC_EXPORTS; resolving the alias in the target module yielded
        # an empty contract (root cause of the flext-infra validate FAIL).
        imported_module, original_name = (
            _rope.FlextInfraUtilitiesRopeAnalysis.imported_symbol_binding_source(
                source,
                current_module=module_name,
                symbol_name=symbol_name,
                package_module=module_file.name == flext_infra.c.Infra.INIT_PY,
            )
        )
        if not imported_module:
            return []
        return cls._resolve_assignment_strings(
            project_root,
            module_name=imported_module,
            symbol_name=original_name,
            visited=visited | frozenset({key}),
            rope_project=rope_project,
        )

    @staticmethod
    def _resolve_lazy_module_name(package_name: str, module_name: str) -> str:
        """Resolve a lazy import module string against the root package.

        Returns:
            The resulting ``str``.

        """
        if module_name.startswith("."):
            return f"{package_name}{module_name}"
        return module_name

    @classmethod
    def _resolve_lazy_import_targets(
        cls,
        project_root: Path,
        *,
        root_package: str,
        module_name: str,
        symbol_name: str,
        rope_project: p.Infra.RopeProject,
    ) -> Mapping[str, str]:
        """Resolve one lazy-import map symbol into export target modules.

        Args:
            project_root: The project root resolving module files.
            root_package: The absolute package prefix of local modules.
            module_name: The module declaring the lazy-import map.
            symbol_name: The map symbol being resolved.
            rope_project: Shared native project reading the candidate sources.

        Returns:
            The resulting ``Mapping[str, str]``.

        """
        return cls._resolve_symbol_targets(
            module_name,
            symbol_name,
            frozenset(),
            (project_root, root_package),
            rope_project=rope_project,
        )

    @classmethod
    def _resolve_symbol_targets(
        cls,
        module_name: str,
        symbol_name: str,
        visited: frozenset[str],
        context: tuple[Path, str],
        *,
        rope_project: p.Infra.RopeProject,
    ) -> Mapping[str, str]:
        """Resolve one symbol recursively against the shared project context.

        Args:
            module_name: The module currently being resolved.
            symbol_name: The symbol being resolved in the module.
            visited: Already resolving module and symbol identities.
            context: Project root and root package.
            rope_project: Shared native project reading the candidate sources.

        Returns:
            The export target mapping contributed by the module.

        """
        project_root, root_package = context
        key = f"{module_name}:{symbol_name}"
        if key in visited:
            return {}
        module_file = cls._module_file(
            project_root, module_name, rope_project=rope_project
        )
        source = cls._source_text(module_file, rope_project=rope_project)
        if source is None:
            return {}
        entries, refs = (
            _rope.FlextInfraUtilitiesRopeAnalysis.module_mapping_assignment_source(
                source,
                symbol_name,
            )
            if symbol_name
            else (_rope.FlextInfraUtilitiesRopeAnalysis).lazy_import_mapping_source(
                source
            )
        )
        next_visited = visited | frozenset({key})
        if not entries and not refs:
            imported_module, imported_symbol = (
                _rope.FlextInfraUtilitiesRopeAnalysis.imported_symbol_binding_source(
                    source,
                    current_module=module_name,
                    symbol_name=symbol_name,
                    package_module=module_file.name == flext_infra.c.Infra.INIT_PY,
                )
            )
            if not imported_module:
                return {}
            return cls._resolve_symbol_targets(
                imported_module,
                imported_symbol or symbol_name,
                next_visited,
                context,
                rope_project=rope_project,
            )
        targets: MutableMapping[str, str] = {}
        for target_module, export_names in entries:
            resolved_module = cls._resolve_lazy_module_name(root_package, target_module)
            for export_name in export_names:
                targets[export_name] = resolved_module
        for ref_name in refs:
            local_targets = cls._resolve_symbol_targets(
                module_name,
                ref_name,
                next_visited,
                context,
                rope_project=rope_project,
            )
            if local_targets:
                targets.update(local_targets)
                continue
            imported_module, imported_symbol = (
                _rope.FlextInfraUtilitiesRopeAnalysis.imported_symbol_binding_source(
                    source,
                    current_module=module_name,
                    symbol_name=ref_name,
                    package_module=module_file.name == flext_infra.c.Infra.INIT_PY,
                )
            )
            if imported_module:
                targets.update(
                    cls._resolve_symbol_targets(
                        imported_module,
                        imported_symbol or ref_name,
                        next_visited,
                        context,
                        rope_project=rope_project,
                    ),
                )
        return targets

    @classmethod
    def _lazy_export_target_map(
        cls,
        project_root: Path,
        *,
        package_name: str,
        exports: Sequence[str],
        rope_project: p.Infra.RopeProject,
    ) -> Mapping[str, str]:
        """Return target modules declared by the package lazy import map.

        Returns:
            Target modules declared by the package lazy import map.

        """
        target_map = cls._resolve_lazy_import_targets(
            project_root,
            root_package=package_name,
            module_name=package_name,
            symbol_name="",
            rope_project=rope_project,
        )
        export_names = frozenset(exports)
        return {
            export_name: module_name
            for export_name, module_name in target_map.items()
            if export_name in export_names
        }

    @classmethod
    def _public_export_strings(
        cls,
        project_root: Path,
        package_name: str,
        source: str,
        *,
        rope_project: p.Infra.RopeProject,
    ) -> Sequence[str]:
        """Return runtime public exports from lazy-loader or ``__all__`` contracts.

        Returns:
            Runtime public exports from lazy-loader or ``__all__`` contracts.

        """
        source_module = _rope.FlextInfraUtilitiesRopeRuntime.require_source_module(
            rope_project.get_pymodule(
                rope_project.get_resource(
                    cls
                    ._module_file(project_root, package_name, rope_project=rope_project)
                    .relative_to(Path(rope_project.root.real_path))
                    .as_posix()
                )
            )
        )
        lazy_names = (_rope.FlextInfraUtilitiesRopeAnalysis).lazy_export_names_source(
            source
        )
        if lazy_names:
            return lazy_names
        literal_values, export_name = (
            _rope.FlextInfraUtilitiesRopeAnalysis.lazy_public_exports_source(source)
        )
        if literal_values:
            return literal_values
        if export_name:
            local_values = (
                _rope.FlextInfraUtilitiesRopeAnalysis.module_assignment_strings_source(
                    source_module,
                    export_name,
                )
            )
            if local_values:
                return local_values
            # Alias-aware binding — see
            # _resolve_assignment_strings for the root-cause note.
            imported_module, original_name = (
                _rope.FlextInfraUtilitiesRopeAnalysis.imported_symbol_binding_source(
                    source,
                    current_module=package_name,
                    symbol_name=export_name,
                    package_module=True,
                )
            )
            if imported_module:
                return cls._resolve_assignment_strings(
                    project_root,
                    module_name=imported_module,
                    symbol_name=original_name,
                    rope_project=rope_project,
                )
        return _rope.FlextInfraUtilitiesRopeAnalysis.module_assignment_strings_source(
            source_module,
            "__all__",
        )

    @staticmethod
    def _assignment_docstrings(source_module: p.Infra.RopeSourceModule) -> set[str]:
        """Return assignment names followed by a literal docstring expression.

        Returns:
            Assignment names followed by a literal docstring expression.

        """
        return set(
            (_rope.FlextInfraUtilitiesRopeAnalysis).assignment_docstrings_source(
                source_module
            )
        )

    @staticmethod
    def _has_symbol_docstring(
        source_module: p.Infra.RopeSourceModule, symbol_name: str
    ) -> bool:
        """Return whether one exported class/function starts with a docstring.

        Returns:
            Whether one exported class/function starts with a docstring.

        """
        binding = source_module.get_attributes().get(symbol_name)
        if binding is not None and (_rope.FlextInfraUtilitiesRopeRuntime).defined_name(
            binding
        ):
            owner = binding.get_object()
            if (
                _rope.FlextInfraUtilitiesRopeRuntime.py_class(owner)
                or _rope.FlextInfraUtilitiesRopeRuntime.py_function(owner)
            ) and owner.get_doc():
                return True
        return symbol_name in FlextInfraUtilitiesDocsApi._assignment_docstrings(
            source_module
        )

    @classmethod
    def _has_flext_docstring(
        cls,
        binding: tuple[Path, p.Infra.RopeProject],
        *,
        source_module: p.Infra.RopeSourceModule,
        symbol_name: str,
        visited: frozenset[str],
    ) -> bool:
        """Return whether one class inherits documentation through its FLEXT chain.

        Returns:
            Whether one class inherits documentation through its FLEXT chain.

        """
        project_root, rope_project = binding
        runtime = _rope.FlextInfraUtilitiesRopeRuntime
        declared = source_module.get_attributes().get(symbol_name)
        if declared is None or not runtime.defined_name(declared):
            return False
        owner = declared.get_object()
        if not runtime.py_class(owner):
            return False
        declaring_scope = owner.get_scope().parent
        if declaring_scope is None or declaring_scope.pyobject is not source_module:
            return False
        for base in owner.get_superclasses():
            if not runtime.py_class(base):
                continue
            base_module = base.get_module()
            if not runtime.source_module(base_module):
                continue
            if cls._has_exported_symbol_docstring(
                project_root,
                module_name=base_module.get_name(),
                symbol_name=base.get_name(),
                visited=visited,
                rope_project=rope_project,
            ):
                return True
        return False

    @classmethod
    def _directly_documented(
        cls,
        binding: tuple[Path, p.Infra.RopeProject],
        source_module: p.Infra.RopeSourceModule,
        *,
        module_name: str,
        symbol_name: str,
        visited: frozenset[str],
    ) -> bool | None:
        """Report direct documentation, or ``None`` when only a binding may prove it.

        Returns:
            The resulting ``bool | None``.

        """
        project_root, rope_project = binding
        source = source_module.source_code
        if cls._has_symbol_docstring(source_module, symbol_name):
            return True
        # A module-export (the export binds the module itself, e.g. a facade
        # module re-exported under its own name) is documented when the
        # module carries its own docstring: the export surface and the
        # documented surface are the same object.
        if module_name.endswith(f".{symbol_name}") and source.lstrip().startswith(
            '"""',
        ):
            return True
        key = f"{module_name}:{symbol_name}"
        if cls._has_flext_docstring(
            binding,
            source_module=source_module,
            symbol_name=symbol_name,
            visited=visited | frozenset({key}),
        ):
            return True
        # Lazy-facade idiom: a package re-exports a sibling submodule under
        # the submodule's own name ("{symbol}": ".{symbol}" in the lazy
        # map). Static import resolution cannot follow that indirection, so
        # probe the sibling module file directly: a documented module
        # satisfies the export contract.
        sibling = (
            cls._module_file(
                project_root, module_name, rope_project=rope_project
            ).parent
            / f"{symbol_name}.py"
        )
        if rope_project.source_query(sibling, "exists") and rope_project.source_text(
            sibling
        ).lstrip().startswith('"""'):
            return True
        return None

    @classmethod
    def _has_exported_symbol_docstring(
        cls,
        project_root: Path,
        *,
        module_name: str,
        symbol_name: str,
        visited: frozenset[str] = frozenset(),
        rope_project: p.Infra.RopeProject,
    ) -> bool:
        """Return whether an exported symbol or its import target is documented.

        Returns:
            Whether an exported symbol or its import target is documented.

        """
        key = f"{module_name}:{symbol_name}"
        if key in visited:
            return False
        module_file = cls._module_file(
            project_root, module_name, rope_project=rope_project
        )
        if not rope_project.source_query(module_file, "exists"):
            return False
        source = rope_project.source_text(module_file)
        source_module = _rope.FlextInfraUtilitiesRopeRuntime.require_source_module(
            rope_project.get_pymodule(
                rope_project.get_resource(
                    module_file.relative_to(
                        Path(rope_project.root.real_path)
                    ).as_posix()
                )
            )
        )
        directly = cls._directly_documented(
            (project_root, rope_project),
            source_module,
            module_name=module_name,
            symbol_name=symbol_name,
            visited=visited,
        )
        if directly is not None:
            return directly
        imported_module, imported_symbol = (
            _rope.FlextInfraUtilitiesRopeAnalysis.imported_symbol_binding_source(
                source,
                current_module=module_name,
                symbol_name=symbol_name,
                package_module=module_file.name == flext_infra.c.Infra.INIT_PY,
            )
        )
        if not imported_module:
            return False
        return cls._has_exported_symbol_docstring(
            project_root,
            module_name=imported_module,
            symbol_name=imported_symbol or symbol_name,
            visited=visited | frozenset({key}),
            rope_project=rope_project,
        )

    @staticmethod
    def _rope_public_symbols(
        project_root: Path,
        target_map: Mapping[str, str],
        *,
        rope_project: p.Infra.RopeProject,
    ) -> Sequence[str]:
        """Use Rope to verify which exported symbols resolve in real modules.

        Returns:
            The resulting ``Sequence[str]``.

        """
        symbols: MutableSequence[str] = []
        for export_name, module_name in target_map.items():
            module_file = FlextInfraUtilitiesDocsApi._module_file(
                project_root,
                module_name,
                rope_project=rope_project,
            )
            source = FlextInfraUtilitiesDocsApi._source_text(
                module_file, rope_project=rope_project
            )
            if source is None:
                continue
            pymodule = _rope.FlextInfraUtilitiesRopeRuntime.require_source_module(
                rope_project.get_pymodule(
                    rope_project.get_resource(
                        module_file.relative_to(
                            Path(rope_project.root.real_path)
                        ).as_posix()
                    )
                )
            )
            if export_name in pymodule.get_attributes():
                symbols.append(export_name)
        return tuple(dict.fromkeys(symbols))

    @staticmethod
    def _bare_contract(metadata: p.ProjectMetadata) -> t.JsonMapping:
        """Build the contract of a package without a live facade package.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        project = metadata.project
        docs = metadata.flext.docs
        return _typings.FlextInfraTypesAdapters.MAPPING.validate_python({
            "package_name": "",
            "description": project.description,
            "doc_summary": "",
            "classifiers": list(project.classifiers),
            "version": project.version,
            "site_title": docs.site_title or project.name,
            "site_url": project.urls.documentation or project.urls.homepage,
            "repo_url": project.urls.repository or project.urls.homepage,
            "exports": [],
            "aliases": [],
            "facades": [],
            "public_symbols": [],
            "target_map": {},
            "modules": [],
        })

    @staticmethod
    def _exports_and_targets(
        project_root: Path,
        package_name: str,
        source: str,
        *,
        rope_project: p.Infra.RopeProject,
    ) -> tuple[list[str], dict[str, str]]:
        """Collect the public exports and their target modules from one facade.

        Returns:
            The resulting ``(all exports, target modules)`` pair.

        """
        all_exports = list(
            FlextInfraUtilitiesDocsApi._public_export_strings(
                project_root,
                package_name,
                source,
                rope_project=rope_project,
            ),
        )
        target_map = dict(
            _rope.FlextInfraUtilitiesRopeAnalysis.export_target_modules_source(
                source,
                package_name,
                all_exports,
            ),
        )
        target_map.update(
            FlextInfraUtilitiesDocsApi._lazy_export_target_map(
                project_root,
                package_name=package_name,
                exports=all_exports,
                rope_project=rope_project,
            ),
        )
        return all_exports, target_map

    @staticmethod
    def _rope_validated_public_symbols(
        project_root: Path,
        target_map: Mapping[str, str],
        symbol_exports: Sequence[str],
        *,
        rope_project: p.Infra.RopeProject,
    ) -> list[str]:
        """Filter declared symbols down to the names Rope resolves.

        Returns:
            The resulting ``list[str]``.

        """
        rope_symbols = frozenset(
            FlextInfraUtilitiesDocsApi._rope_public_symbols(
                project_root,
                target_map,
                rope_project=rope_project,
            ),
        )
        return [name for name in symbol_exports if name in rope_symbols] or list(
            symbol_exports,
        )

    @staticmethod
    def _resolved_contract(
        project_root: Path,
        package_name: str,
        source: str,
        metadata: p.ProjectMetadata,
        *,
        rope_project: p.Infra.RopeProject,
    ) -> t.JsonMapping:
        """Build the contract of one live facade package through Rope validation.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        source_module = _rope.FlextInfraUtilitiesRopeRuntime.require_source_module(
            rope_project.get_pymodule(
                rope_project.get_resource(
                    FlextInfraUtilitiesDocsApi
                    ._module_file(project_root, package_name, rope_project=rope_project)
                    .relative_to(Path(rope_project.root.real_path))
                    .as_posix()
                )
            )
        )
        summary = next(
            (
                line
                for line in (source_module.get_doc() or "").splitlines()
                if line.strip()
            ),
            "",
        )
        project = metadata.project
        docs = metadata.flext.docs
        all_exports, target_map = FlextInfraUtilitiesDocsApi._exports_and_targets(
            project_root,
            package_name,
            source,
            rope_project=rope_project,
        )
        aliases, module_exports, symbol_exports = (
            FlextInfraUtilitiesDocsApi._classify_exports(all_exports, target_map)
        )
        modules = FlextInfraUtilitiesDocsApi._resolve_modules(
            package_name=package_name,
            target_map=target_map,
        )
        public_symbols = FlextInfraUtilitiesDocsApi._rope_validated_public_symbols(
            project_root,
            target_map,
            symbol_exports,
            rope_project=rope_project,
        )
        facades = [
            name for name in public_symbols if name.startswith(metadata.class_stem)
        ]
        return _typings.FlextInfraTypesAdapters.MAPPING.validate_python({
            "package_name": package_name,
            "description": project.description,
            "doc_summary": " ".join(summary.split()),
            "classifiers": list(project.classifiers),
            "keywords": list(project.keywords),
            "version": project.version,
            "site_title": docs.site_title or project.name,
            "site_url": project.urls.documentation or project.urls.homepage,
            "repo_url": project.urls.repository or project.urls.homepage,
            "exports": all_exports,
            "aliases": aliases,
            "facades": facades,
            "module_exports": module_exports,
            "public_symbols": public_symbols,
            "target_map": dict(target_map),
            "modules": modules,
        })

    @staticmethod
    def public_contract(
        project_root: Path,
        package_name: str,
        *,
        rope_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Build the public API contract from pyproject, exports, and Rope validation.

        Returns:
            The resulting ``t.JsonMapping``.

        Raises:
            ValueError: If ``metadata_result.failure``.

        """
        # Retain flext-core's validated metadata object; no shadow DTO.

        metadata_result = (
            _pyproject.FlextInfraUtilitiesPyprojectConform.read_project_metadata_result(
                project_root,
                source_project=rope_project,
            )
        )
        if metadata_result.failure:
            raise ValueError(
                metadata_result.error
                or f"project metadata unavailable: {project_root}",
            )
        metadata = metadata_result.value
        if not package_name:
            return FlextInfraUtilitiesDocsApi._bare_contract(metadata)
        init_path = (
            project_root
            / flext_infra.c.Infra.DEFAULT_SRC_DIR
            / package_name
            / flext_infra.c.Infra.INIT_PY
        )
        with ExitStack() as stack:
            if rope_project is None:
                rope_project = stack.enter_context(
                    _rope.FlextInfraUtilitiesRopeCore.open_project(project_root)
                )
            source = FlextInfraUtilitiesDocsApi._source_text(
                init_path, rope_project=rope_project
            )
            if source is None:
                return FlextInfraUtilitiesDocsApi._bare_contract(metadata)
            return FlextInfraUtilitiesDocsApi._resolved_contract(
                project_root,
                package_name,
                source,
                metadata,
                rope_project=rope_project,
            )

    @staticmethod
    def _classify_exports(
        all_exports: Sequence[str],
        target_map: Mapping[str, str],
    ) -> tuple[list[str], list[str], list[str]]:
        """Split ``__all__`` entries into ``(aliases, module_exports, symbol_exports)``.

        Returns:
            The resulting ``tuple[list[str], list[str], list[str]]``.

        """
        aliases = [
            name
            for name in all_exports
            if name in FlextInfraUtilitiesDocsApi._ALIAS_EXPORTS
        ]
        module_exports = [
            name
            for name in all_exports
            if not name.startswith("_")
            and name not in FlextInfraUtilitiesDocsApi._ALIAS_EXPORTS
            and target_map.get(name, "").split(".")[-1] == name
            and name[:1].islower()
        ]
        symbol_exports = [
            name
            for name in all_exports
            if name not in FlextInfraUtilitiesDocsApi._ALIAS_EXPORTS
            and not name.startswith("_")
            and name not in module_exports
        ]
        return aliases, module_exports, symbol_exports

    @staticmethod
    def _resolve_modules(
        *, package_name: str, target_map: Mapping[str, str]
    ) -> list[str]:
        """Compute doc-eligible modules from the resolved public export graph.

        Returns:
            The resulting ``list[str]``.

        """
        return sorted({
            module
            for module in target_map.values()
            if module.startswith(package_name)
            and "._" not in module
            and not module.endswith(f".{flext_infra.c.Infra.VERSION_MODULE}")
        })

    @staticmethod
    def _iter_docstring_checks(
        project_root: Path,
        contract: t.JsonMapping,
        *,
        rope_project: p.Infra.RopeProject,
    ) -> Sequence[tuple[str, str, bool]]:
        """Evaluate every public docstring target once (SSOT).

        Yields ``(rel_file, missing_message, documented)`` for the package
        module, each public module, and each exported symbol — shared by
        ``docstring_issues`` (undocumented targets) and
        ``docstring_coverage`` (aggregate metric) so the target set and the
        docstring predicates can never drift apart.

        Returns:
            The resulting ``Sequence[tuple[str, str, bool]]``.

        """
        package_name = str(contract.get("package_name", ""))
        module_list = FlextInfraUtilitiesDocsApi._string_values(
            contract.get("modules", []),
        )
        target_map = FlextInfraUtilitiesDocsApi._string_mapping(
            contract.get("target_map", {}),
        )
        _, _, symbol_exports = FlextInfraUtilitiesDocsApi._classify_exports(
            tuple(target_map),
            target_map,
        )
        results: MutableSequence[tuple[str, str, bool]] = []
        module_docstring_checks = [
            (module_name, f"public module `{module_name}` is missing a docstring")
            for module_name in module_list
        ]
        if package_name:
            module_docstring_checks.insert(
                0,
                (package_name, "package module is missing a docstring"),
            )
        for module_name, message in module_docstring_checks:
            module_file = FlextInfraUtilitiesDocsApi._module_file(
                project_root,
                module_name,
                rope_project=rope_project,
            )
            if not rope_project.source_query(module_file, "exists"):
                continue
            module = _rope.FlextInfraUtilitiesRopeRuntime.require_source_module(
                rope_project.get_pymodule(
                    rope_project.get_resource(
                        module_file.relative_to(
                            Path(rope_project.root.real_path)
                        ).as_posix()
                    )
                )
            )
            results.append((
                module_file.relative_to(project_root).as_posix(),
                message,
                bool(module.get_doc()),
            ))
        export_docstring_checks = [
            (export_name, target_map[export_name]) for export_name in symbol_exports
        ]
        for export_name, module_name in export_docstring_checks:
            module_file = FlextInfraUtilitiesDocsApi._module_file(
                project_root,
                module_name,
                rope_project=rope_project,
            )
            if not rope_project.source_query(module_file, "exists"):
                continue
            results.append((
                module_file.relative_to(project_root).as_posix(),
                f"exported symbol `{export_name}` is missing a docstring",
                FlextInfraUtilitiesDocsApi._has_exported_symbol_docstring(
                    project_root,
                    module_name=module_name,
                    symbol_name=export_name,
                    rope_project=rope_project,
                ),
            ))
        return tuple(results)

    @staticmethod
    def docstring_issues(
        project_root: Path,
        contract: t.JsonMapping,
        *,
        rope_project: p.Infra.RopeProject,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Return audit issues for public modules and exports missing docstrings.

        Returns:
            Audit issues for public modules and exports missing docstrings.

        """
        return [
            flext_infra.m.Infra.AuditIssue(
                file=rel_file,
                issue_type="missing_docstring",
                severity="medium",
                message=message,
            )
            for rel_file, message, documented in (
                FlextInfraUtilitiesDocsApi._iter_docstring_checks(
                    project_root,
                    contract,
                    rope_project=rope_project,
                )
            )
            if not documented
        ]

    @staticmethod
    def docstring_coverage(
        project_root: Path,
        contract: t.JsonMapping,
        *,
        rope_project: p.Infra.RopeProject,
    ) -> p.Infra.DocstringCoverage:
        """Aggregate docstring coverage over every public target.

        ``percent`` is computed here (behavior lives in ``u``); the model is a
        declaration-only payload.

        Returns:
            The resulting ``m.Infra.DocstringCoverage``.

        """
        checks = FlextInfraUtilitiesDocsApi._iter_docstring_checks(
            project_root,
            contract,
            rope_project=rope_project,
        )
        checked = len(checks)
        documented = sum(1 for *_head, documented in checks if documented)
        percent = 100.0 if checked == 0 else round(100.0 * documented / checked, 1)
        return flext_infra.m.Infra.DocstringCoverage(
            checked=checked,
            documented=documented,
            percent=percent,
        )


__all__: list[str] = ["FlextInfraUtilitiesDocsApi"]
