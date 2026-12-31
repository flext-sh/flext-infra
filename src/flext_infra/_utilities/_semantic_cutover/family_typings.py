"""Rope-native relocation of loose typing declarations into family ``t``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import tokenize
import typing
from collections.abc import Mapping, MutableMapping, Sequence
from io import StringIO
from pathlib import Path
from textwrap import indent
from typing import NamedTuple

import typing_extensions
from flext_cli import u

from flext_infra import c, config, m, p, r
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesFacadeComponents,
    FlextInfraUtilitiesProjectRoot,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeClassMove,
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeImports,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeStructure,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticDeclarationRelocation,
    FlextInfraUtilitiesSemanticFamilyTypeReferences,
)


class FlextInfraUtilitiesSemanticFamilyTypings(
    FlextInfraUtilitiesSemanticDeclarationRelocation
):
    """Move module-level typing declarations to their family ``t`` owner."""

    class _TypingDeclaration(NamedTuple):
        """One loose module-level typing declaration."""

        path: Path
        line: int
        name: str
        public_name: str
        kind: str
        text: str
        doc: str
        start: int
        end: int
        binding: p.Infra.RopePyName

    class _Destination(NamedTuple):
        """Resolved ``t`` owner of one declaration."""

        path: Path
        class_name: str
        expression: str
        package: str

    class _TypingOwner(NamedTuple):
        """One existing typing declaration in a ``t`` family owner."""

        path: Path
        project_root: Path
        class_name: str
        name: str
        public_name: str
        signature: str
        expression: str
        package: str
        line: int
        start: int
        end: int

    class _Collision(NamedTuple):
        """Collision resolution for one loose declaration."""

        destination: FlextInfraUtilitiesSemanticFamilyTypings._Destination
        remove: tuple[FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner, ...]
        reuse: bool = False

    @classmethod
    def plan_typing_declarations(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan every loose typing declaration move in one source candidate.

        Returns:
            Complete semantic edits, including newly created family modules.

        """
        result_type = r[tuple[p.Infra.SemanticMigrationEdit, ...]]
        working: MutableMapping[Path, str] = dict(sources)
        original: MutableMapping[Path, str | None] = dict(sources.items())
        project = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
            workspace.rope_project,
            working,
        )
        try:
            pending: set[Path] = {
                path
                for path, source in working.items()
                if cls._candidate_path(project, path)
                and cls._declarations_in_source(project, path, source)
            }
            while pending:
                path = min(pending)
                declarations = cls._declarations_in_source(
                    project,
                    path,
                    working[path],
                )
                if not declarations:
                    pending.remove(path)
                    continue
                planned = cls._relocate_declaration(
                    workspace,
                    project,
                    working,
                    declarations[0],
                )
                if planned.failure:
                    return result_type.from_failure(planned)
                working = planned.value
                project.close()
                project = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
                    workspace.rope_project,
                    working,
                )
            return result_type.ok(
                tuple(
                    m.Infra.SemanticMigrationEdit(
                        file_path=path,
                        original_source=original.get(path),
                        updated_source=source,
                        changes=("relocated loose typing declaration into family t",),
                    )
                    for path, source in sorted(working.items())
                    if original.get(path) != source
                )
            )
        finally:
            project.close()

    @classmethod
    def _candidate_path(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
    ) -> bool:
        """Whether a source can hold a loose typing declaration.

        Returns:
            True for a governed non-typings Python source.

        """
        root = Path(project.root.real_path)
        return (
            path.suffix == c.Infra.EXT_PYTHON
            and path.is_relative_to(root)
            and not cls._is_typings_owner(path)
            and not cls._is_scenario_path(project, root, path)
        )

    @classmethod
    def _declarations_in_source(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        source: str,
    ) -> tuple[_TypingDeclaration, ...]:
        """Return loose typing declarations in one source.

        Returns:
            The module-level typing declarations of the source.

        """
        root = Path(project.root.real_path)
        all_statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        typing_statements = tuple(
            statement
            for statement in all_statements
            if statement.enclosing_kind == c.Infra.RopeScopeKind.MODULE
            and statement.category
            in {
                c.Infra.StatementCategory.TYPE_ALIAS,
                c.Infra.StatementCategory.ANN_ASSIGN,
                c.Infra.StatementCategory.ASSIGN,
            }
        )
        if not typing_statements:
            return ()
        if not any(
            statement.category is c.Infra.StatementCategory.TYPE_ALIAS
            for statement in typing_statements
        ) and not cls._has_typing_marker(source):
            return ()
        resource = project.get_resource(path.relative_to(root).as_posix())
        if resource is None:
            return ()
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                resource,
                path,
            ),
        )
        scope = module.get_scope()
        found: list[FlextInfraUtilitiesSemanticFamilyTypings._TypingDeclaration] = []
        for position, statement in enumerate(all_statements):
            declaration = cls._declaration_at(
                project,
                scope,
                path,
                statement,
                source,
            )
            if declaration is None:
                continue
            following = (
                all_statements[position + 1]
                if position + 1 < len(all_statements)
                else None
            )
            if following is not None and cls._is_alias_docstring(statement, following):
                end = following.end_offset
                if end < len(source) and source[end] == "\n":
                    end += 1
                declaration = declaration._replace(
                    doc=following.text.strip(),
                    end=end,
                )
            found.append(declaration)
        return tuple(found)

    @staticmethod
    def _is_alias_docstring(
        statement: p.Infra.LogicalStatement,
        following: p.Infra.LogicalStatement,
    ) -> bool:
        """Whether a string statement is the moved alias's own docstring.

        Returns:
            True for an adjacent standalone string literal at the same indent.

        """
        stripped = following.text.strip()
        return (
            following.enclosing_kind == statement.enclosing_kind
            and following.indent == statement.indent
            and following.line == statement.end_line + 1
            and following.category is c.Infra.StatementCategory.OTHER
            and stripped.startswith(('"""', "'''", '"', "'"))
        )

    @staticmethod
    def _has_typing_marker(source: str) -> bool:
        """Whether source spells any typing factory or TypeAlias marker.

        Returns:
            True when a deep Rope resolution may find a typing declaration.

        """
        return any(
            marker in source
            for marker in (
                "TypeAlias",
                "TypeVar",
                "ParamSpec",
                "TypeVarTuple",
                "NewType",
            )
        )

    @staticmethod
    def _is_typings_owner(path: Path) -> bool:
        """Whether a path belongs to a typings family owner.

        Returns:
            True for ``typings.py``, ``_typings.py`` and typings directories.

        """
        if path.name in {"typings.py", "_typings.py"}:
            return True
        return any(part in {"typings", "_typings"} for part in path.parts[:-1])

    @staticmethod
    def _is_scenario_path(
        project: p.Infra.RopeProject,
        workspace_root: Path,
        path: Path,
    ) -> bool:
        """Whether a path lies in a scenario data tree.

        Returns:
            True when a declared scenario root owns the file.

        """
        owner = FlextInfraUtilitiesProjectRoot.nearest_project_root(
            workspace_root,
            path,
            source_project=project,
        )
        return owner is not None and any(
            path.resolve().is_relative_to((owner / item).resolve())
            for item in config.Infra.codegen.exclusions.scenario_data_roots
        )

    @classmethod
    def _declaration_at(
        cls,
        project: p.Infra.RopeProject,
        scope: p.Infra.RopeScope,
        path: Path,
        statement: p.Infra.LogicalStatement,
        source: str,
    ) -> _TypingDeclaration | None:
        """Classify one logical statement as a typing declaration.

        Returns:
            The declaration facts, or ``None`` when it is not a typing form.

        """
        shape = cls._typing_shape(project, scope, statement)
        if shape is None:
            return None
        name, kind = shape
        binding = cls._resolve_name(scope, name)
        if binding is None:
            return None
        public_name = name.lstrip("_")
        if not public_name or not public_name.isidentifier():
            return None
        end = statement.end_offset
        if end < len(source) and source[end] == "\n":
            end += 1
        return FlextInfraUtilitiesSemanticFamilyTypings._TypingDeclaration(
            path=path,
            line=statement.line,
            name=name,
            public_name=public_name,
            kind=kind,
            text=statement.text.strip(),
            doc="",
            start=statement.start_offset,
            end=end,
            binding=binding,
        )

    @classmethod
    def _typing_shape(
        cls,
        project: p.Infra.RopeProject,
        scope: p.Infra.RopeScope,
        statement: p.Infra.LogicalStatement,
    ) -> tuple[str, str] | None:
        """Return the declared name and form of a typing statement.

        Returns:
            ``(name, kind)`` or ``None`` when the statement is not a typing form.

        """
        if statement.category is c.Infra.StatementCategory.TYPE_ALIAS:
            body = statement.text.strip().removeprefix("type ").strip()
            name = body.split("[", 1)[0].split("=", 1)[0].strip()
            return (name, "type") if name.isidentifier() else None
        if statement.category is c.Infra.StatementCategory.ANN_ASSIGN:
            return cls._annotation_shape(project, scope, statement)
        if statement.category is c.Infra.StatementCategory.ASSIGN:
            return cls._factory_shape(project, scope, statement)
        return None

    @classmethod
    def _annotation_shape(
        cls,
        project: p.Infra.RopeProject,
        scope: p.Infra.RopeScope,
        statement: p.Infra.LogicalStatement,
    ) -> tuple[str, str] | None:
        """Recognize ``Name: TypeAlias = ...`` through native bindings.

        Returns:
            ``(name, "type_alias")`` or ``None``.

        """
        stripped = statement.text.strip()
        name = FlextInfraUtilitiesRopeStructure.target_name(statement)
        if (
            not name.isidentifier()
            or not stripped.startswith(f"{name}:")
            or "=" not in stripped
        ):
            return None
        annotation = stripped[len(name) + 1 :].split("=", 1)[0].strip()
        if not stripped.split("=", 1)[1].strip():
            return None
        if not annotation or not all(
            part.isidentifier() for part in annotation.split(".")
        ):
            return None
        alias_binding = cls._resolve_name(scope, annotation)
        if alias_binding is None or not cls._is_type_alias_object(
            project, alias_binding
        ):
            return None
        rhs = stripped.split("=", 1)[1].strip() if "=" in stripped else ""
        value_binding = (
            cls._resolve_name(scope, rhs)
            if rhs and all(part.isidentifier() for part in rhs.split("."))
            else None
        )
        if (
            value_binding is not None
            and FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(
                value_binding.get_object()
            )
        ):
            return (name, "type_alias_class")
        return (name, "type_alias")

    @classmethod
    def _factory_shape(
        cls,
        project: p.Infra.RopeProject,
        scope: p.Infra.RopeScope,
        statement: p.Infra.LogicalStatement,
    ) -> tuple[str, str] | None:
        """Recognize a typing factory binding through native callable identity.

        Returns:
            ``(name, "factory")`` or ``None``.

        """
        stripped = statement.text.strip()
        name = FlextInfraUtilitiesRopeStructure.target_name(statement)
        if not name.isidentifier() or "=" not in stripped:
            return None
        value = stripped.split("=", 1)[1].strip()
        if "(" not in value:
            return None
        factory = value.split("(", 1)[0].strip()
        if not factory or not all(part.isidentifier() for part in factory.split(".")):
            return None
        factory_binding = cls._resolve_name(scope, factory)
        if factory_binding is None or not cls._is_typing_factory(
            project, factory_binding
        ):
            return None
        return (name, "factory")

    @staticmethod
    def _resolve_name(
        scope: p.Infra.RopeScope,
        expression: str,
    ) -> p.Infra.RopePyName | None:
        """Resolve one identifier expression through Rope without evaluating code.

        Returns:
            The native binding, or ``None``.

        """
        return FlextInfraUtilitiesRopeRuntimeModules.resolve_symbol(scope, expression)

    @classmethod
    def _is_type_alias_object(
        cls,
        project: p.Infra.RopeProject,
        value: p.Infra.RopePyName,
    ) -> bool:
        """Whether a resolved binding is ``typing.TypeAlias``.

        Returns:
            True for the native TypeAlias marker.

        """
        return any(
            value.get_object() is candidate
            for candidate in (typing.TypeAlias, typing_extensions.TypeAlias)
        ) or cls._matches_qualified(project, value, ("typing.TypeAlias",))

    @classmethod
    def _is_typing_factory(
        cls,
        project: p.Infra.RopeProject,
        value: p.Infra.RopePyName,
    ) -> bool:
        """Whether a resolved binding is one of the typing factory callables.

        Returns:
            True for TypeVar, ParamSpec, TypeVarTuple or NewType.

        """
        factories = (
            typing.TypeVar,
            typing.ParamSpec,
            typing.TypeVarTuple,
            typing.NewType,
            typing_extensions.TypeVar,
            typing_extensions.ParamSpec,
            typing_extensions.TypeVarTuple,
            typing_extensions.NewType,
        )
        return any(value.get_object() is candidate for candidate in factories) or (
            cls._matches_qualified(
                project,
                value,
                (
                    "typing.TypeVar",
                    "typing.ParamSpec",
                    "typing.TypeVarTuple",
                    "typing.NewType",
                ),
            )
        )

    @staticmethod
    def _matches_qualified(
        project: p.Infra.RopeProject,
        value: p.Infra.RopePyName,
        identities: Sequence[str],
    ) -> bool:
        """Whether one native binding matches any qualified identity.

        Returns:
            True when the binding and identity denote the same declaration.

        """
        return any(
            FlextInfraUtilitiesRopeRuntimeModules.same_name(
                value,
                FlextInfraUtilitiesRopeRuntimeModules.qualified_name(
                    project,
                    identity,
                ),
            )
            for identity in identities
        )

    @classmethod
    def _relocate_declaration(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        declaration: _TypingDeclaration,
    ) -> p.Result[MutableMapping[Path, str]]:
        """Move one declaration into family ``t`` and rewire every consumer.

        Returns:
            The updated source map, or the first ownership failure.

        """
        result_type = r[MutableMapping[Path, str]]
        generated = cls._generated_owner_failure(
            sources,
            declaration.path,
            declaration.line,
            declaration.name,
        )
        if generated is not None:
            return result_type.fail(generated)
        return cls._relocate_checked(
            workspace,
            project,
            sources,
            declaration,
        )

    @classmethod
    def _relocate_checked(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        declaration: _TypingDeclaration,
    ) -> p.Result[MutableMapping[Path, str]]:
        """Run destination, collision and rewire for one declaration.

        Returns:
            The updated source map.

        """
        result_type = r[MutableMapping[Path, str]]
        planned = cls._destination(workspace, project, declaration, sources)
        if planned.failure:
            return result_type.from_failure(planned)
        owners = cls._typing_owners(project, sources)
        collision = cls._collision(
            project,
            declaration,
            planned.value,
            owners,
            sources,
        )
        if collision.failure:
            return result_type.from_failure(collision)
        destination = collision.value.destination
        applied = cls._apply_relocation(
            project,
            sources,
            declaration,
            collision.value,
        )
        if applied.failure:
            return result_type.from_failure(applied)
        working, created = applied.value
        rewired = cls._rewire_consumers(
            project,
            working,
            declaration,
            destination,
        )
        if rewired.failure:
            return result_type.from_failure(rewired)
        return cls._finalize_relocation(
            workspace,
            rewired.value,
            destination,
            created=created,
        )

    @classmethod
    def _apply_relocation(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        declaration: _TypingDeclaration,
        collision: _Collision,
    ) -> p.Result[tuple[MutableMapping[Path, str], bool]]:
        """Insert the declaration and remove duplicate descendant owners.

        Returns:
            The updated source map and whether a new module was created.

        """
        result_type = r[tuple[MutableMapping[Path, str], bool]]
        working: MutableMapping[Path, str] = dict(sources)
        removed = cls._remove_duplicate_owners(project, working, collision.remove)
        if removed.failure:
            return result_type.from_failure(removed)
        working = removed.value
        if collision.reuse:
            return result_type.ok((working, False))
        created = cls._insert_into_destination(
            project,
            working,
            collision.destination,
            declaration,
        )
        if created.failure:
            return result_type.from_failure(created)
        return result_type.ok((working, created.value))

    @classmethod
    def _finalize_relocation(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        working: MutableMapping[Path, str],
        destination: _Destination,
        *,
        created: bool,
    ) -> p.Result[MutableMapping[Path, str]]:
        """Project the facade when the relocation created a new family module.

        Returns:
            The final source map.

        """
        if not created:
            return r[MutableMapping[Path, str]].ok(working)
        projected = cls._project_facade(workspace, working, destination)
        if projected.failure:
            return projected
        return r[MutableMapping[Path, str]].ok(projected.value)

    @staticmethod
    def _generated_owner_failure(
        sources: Mapping[Path, str],
        path: Path,
        line: int,
        name: str,
    ) -> str | None:
        """Report a loose typing declaration inside a generated file.

        Returns:
            The generator-defect finding, or ``None`` for authored source.

        """
        if path in sources and sources[path].startswith(c.Infra.AUTOGEN_MARKER):
            return (
                f"{path}:{line}: loose typing declaration {name} lives in a "
                "generated file; fix its generator"
            )
        return None

    @classmethod
    def _remove_duplicate_owners(
        cls,
        project: p.Infra.RopeProject,
        working: MutableMapping[Path, str],
        owners: Sequence[FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner],
    ) -> p.Result[MutableMapping[Path, str]]:
        """Remove duplicate owners from descendant layers with import cleanup.

        Returns:
            The updated source map.

        """
        result_type = r[MutableMapping[Path, str]]
        updated = dict(working)
        for owner in owners:
            source = updated[owner.path]
            generated = cls._generated_owner_failure(
                updated,
                owner.path,
                owner.line,
                owner.name,
            )
            if generated is not None:
                return result_type.fail(generated)
            text = source[: owner.start] + source[owner.end :]
            resource = project.get_resource(
                owner.path.relative_to(Path(project.root.real_path)).as_posix()
            )
            if resource is not None:
                text = cls.remove_orphaned_imports(
                    project,
                    resource,
                    source,
                    text,
                )
                text = cls._remove_empty_type_checking_guards(text)
                text = cls.remove_orphaned_imports(
                    project,
                    resource,
                    source,
                    text,
                )
            updated[owner.path] = text
        return result_type.ok(updated)

    @classmethod
    def _insert_into_destination(
        cls,
        project: p.Infra.RopeProject,
        working: MutableMapping[Path, str],
        destination: _Destination,
        declaration: _TypingDeclaration,
    ) -> p.Result[bool]:
        """Insert the public declaration into its destination family class.

        Returns:
            Whether a new destination module was created.

        """
        result_type = r[bool]
        target_source = working.get(destination.path)
        if target_source is None and destination.path.is_file():
            target_source = destination.path.read_text(encoding=c.DEFAULT_ENCODING)
        created = target_source is None
        if target_source is None:
            target_source = cls._new_typings_source(
                destination.path,
                destination.class_name,
            )
        updated_target, inserted = cls._insert_member(
            target_source,
            class_name=destination.class_name,
            member=cls._public_text(declaration),
        )
        if not inserted:
            return result_type.fail(
                f"{declaration.path}:{declaration.line}: cannot place "
                f"{declaration.name} in {destination.path}"
            )
        updated_target = cls._rename_in_class(
            updated_target,
            destination.class_name,
            declaration.name,
            declaration.public_name,
        )
        updated_target = cls._add_required_imports(
            project,
            destination.path,
            updated_target,
            declaration,
        )
        working[destination.path] = updated_target
        return result_type.ok(value=created)

    @classmethod
    def _destination(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        project: p.Infra.RopeProject,
        declaration: _TypingDeclaration,
        sources: Mapping[Path, str],
    ) -> p.Result[_Destination]:
        """Elect the ``t`` owner and the public expression for one declaration.

        Returns:
            The resolved destination.

        """
        result_type = r[FlextInfraUtilitiesSemanticFamilyTypings._Destination]
        project_root = FlextInfraUtilitiesProjectRoot.nearest_project_root(
            Path(project.root.real_path),
            declaration.path,
            source_project=project,
        )
        if project_root is None:
            return result_type.fail(
                f"{declaration.path}:{declaration.line}: no governed project owner"
            )
        target = cls._destination_path(
            project,
            project_root,
            declaration.path,
            sources,
        )
        target_class = cls._target_class(project, workspace, target, project_root)
        if target_class.failure:
            return result_type.from_failure(target_class)
        prefix = cls._public_prefix(workspace, target, project_root)
        if prefix.failure:
            return result_type.from_failure(prefix)
        return result_type.ok(
            cls._Destination(
                target,
                target_class.value,
                f"{prefix.value}.{declaration.public_name}",
                cls._t_package(project_root, target),
            )
        )

    @classmethod
    def _destination_path(
        cls,
        project: p.Infra.RopeProject,
        project_root: Path,
        source_path: Path,
        sources: Mapping[Path, str],
    ) -> Path:
        """Elect the module that owns the moved declaration.

        Returns:
            The existing family module, the created domain module, or base.

        """
        tier = cls._tier(project_root, source_path)
        if tier in {"tests", "examples", "scripts"}:
            return project_root / tier / c.Infra.TYPINGS_PY
        target = FlextInfraUtilitiesRopeClassMove.family_declaration_target_file(
            project_root=project_root,
            source_file=source_path,
            family="t",
        )
        if target in sources or target.is_file():
            return target
        family = FlextInfraUtilitiesCodegenNamespace.facade_families()["t"]
        layout = FlextInfraUtilitiesCodegenNamespace.layout(
            project_root,
            rope_project=project,
        )
        if layout is not None:
            base = layout.package_dir / family.directory / "base.py"
            if base in sources or base.is_file():
                return base
        return target

    @staticmethod
    def _tier(project_root: Path, path: Path) -> str:
        """Return the first path tier below the project root.

        Returns:
            ``src``, ``tests``, ``examples``, ``scripts`` or another tier.

        """
        parts = path.relative_to(project_root).parts
        return parts[0] if parts else ""

    @staticmethod
    def _t_package(project_root: Path, target: Path) -> str:
        """Return the package root from which ``t`` is imported.

        Returns:
            The top-level import package of the tier that owns the target.

        """
        parts = target.relative_to(project_root).parts
        if parts and parts[0] == c.Infra.DEFAULT_SRC_DIR and len(parts) > 1:
            return parts[1]
        return parts[0] if parts else ""

    @classmethod
    def _target_class(
        cls,
        project: p.Infra.RopeProject,
        workspace: p.Infra.RopeWorkspaceDsl,
        target: Path,
        project_root: Path,
    ) -> p.Result[str]:
        """Elect the family class that receives the moved declaration.

        Returns:
            The existing or derived destination class name.

        """
        result_type = r[str]
        target_source = (
            workspace.rope_project.source_text(target) if target.is_file() else None
        )
        if target_source is None:
            layout = FlextInfraUtilitiesCodegenNamespace.layout(
                project_root,
                rope_project=project,
            )
            if layout is None:
                return result_type.fail(
                    f"cannot derive typings owner class for {target}"
                )
            family = FlextInfraUtilitiesCodegenNamespace.facade_families()["t"]
            return result_type.ok(
                f"{layout.class_stem}{family.suffix}"
                f"{u.derive_class_stem(target.stem.strip('_'))}"
            )
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(target_source)
        top = [
            statement
            for statement in statements
            if statement.category is c.Infra.StatementCategory.CLASS_DEF
            and statement.indent == 0
        ]
        if not top:
            return result_type.fail(f"typings owner has no class: {target}")
        nested = [
            statement
            for statement in statements
            if statement.category is c.Infra.StatementCategory.CLASS_DEF
            and statement.indent > 0
            and statement.line > top[0].line
        ]
        return result_type.ok(
            FlextInfraUtilitiesRopeStructure.header_name(nested[0].text)
            if nested
            else FlextInfraUtilitiesRopeStructure.header_name(top[0].text)
        )

    @classmethod
    def _public_prefix(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        target: Path,
        project_root: Path,
    ) -> p.Result[str]:
        """Derive the public ``t`` path segment for the target owner.

        Returns:
            ``t`` or ``t.<nested namespace>``.

        """
        result_type = r[str]
        tier = cls._tier(project_root, target)
        typings = (
            project_root / tier / "typings.py"
            if tier in {"tests", "examples", "scripts"}
            else target.parent.parent / "typings.py"
        )
        if not typings.is_file():
            return result_type.ok("t")
        source = workspace.rope_project.source_text(typings)
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        top = [
            statement
            for statement in statements
            if statement.category is c.Infra.StatementCategory.CLASS_DEF
            and statement.indent == 0
        ]
        if not top:
            return result_type.ok("t")
        nested = [
            statement
            for statement in statements
            if statement.category is c.Infra.StatementCategory.CLASS_DEF
            and statement.indent > 0
            and statement.line > top[0].line
        ]
        if not nested:
            return result_type.ok("t")
        name = FlextInfraUtilitiesRopeStructure.header_name(nested[0].text)
        return result_type.ok(f"t.{name}")

    @staticmethod
    def _new_typings_source(target: Path, class_name: str) -> str:
        """Render a minimal family typings module.

        Returns:
            The new module source.

        """
        stem = target.stem.replace("_", " ")
        return (
            f'"""Type declarations for {stem}.\n\n'
            "Copyright (c) 2026 FLEXT Team. All rights reserved.\n"
            "SPDX-License-Identifier: MIT\n"
            '"""\n\n'
            "from __future__ import annotations\n\n\n"
            f"class {class_name}:\n"
            f'    """Canonical type declarations for {stem}."""\n\n\n'
            f'__all__: list[str] = ["{class_name}"]\n'
        )

    @classmethod
    def _insert_member(
        cls,
        source: str,
        *,
        class_name: str,
        member: str,
    ) -> tuple[str, bool]:
        """Insert a declaration into one class body.

        Returns:
            ``(updated source, inserted)``.

        """
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        header = next(
            (
                statement
                for statement in statements
                if statement.category is c.Infra.StatementCategory.CLASS_DEF
                and FlextInfraUtilitiesRopeStructure.header_name(statement.text)
                == class_name
            ),
            None,
        )
        if header is None:
            return source, False
        body_lines = cls._class_body_lines(statements, header)
        insert_line = max(
            (statement.end_line for statement in body_lines),
            default=header.line,
        )
        lines = source.splitlines(keepends=True)
        insert_index = min(insert_line, len(lines))
        member_indent = " " * (header.indent + 4)
        lines.insert(insert_index, indent(member.strip(), member_indent) + "\n")
        updated = "".join(lines)
        return updated, updated != source

    @classmethod
    def _public_alias_text(cls, declaration: _TypingDeclaration) -> str:
        """Rename the declaration alias to its public family name.

        Returns:
            The alias declaration text with every private-name occurrence renamed.

        """
        renamed = cls._rename_names(
            declaration.text,
            declaration.name,
            declaration.public_name,
        )
        if declaration.kind == "type_alias":
            rhs = renamed.split("=", 1)[1].strip() if "=" in renamed else renamed
            return f"type {declaration.public_name} = {rhs}"
        if declaration.kind == "factory":
            renamed = renamed.replace(
                f'"{declaration.name}"',
                f'"{declaration.public_name}"',
            ).replace(
                f"'{declaration.name}'",
                f"'{declaration.public_name}'",
            )
        return renamed

    @classmethod
    def _public_text(cls, declaration: _TypingDeclaration) -> str:
        """Rename the declaration and keep its own docstring.

        Returns:
            The complete public declaration text.

        """
        alias = cls._public_alias_text(declaration)
        return f"{alias}\n{declaration.doc}" if declaration.doc else alias

    @classmethod
    def _rename_in_class(
        cls,
        source: str,
        class_name: str,
        old: str,
        new: str,
    ) -> str:
        """Rename identifier tokens inside one class only.

        Returns:
            The updated source.

        """
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        header = next(
            (
                statement
                for statement in statements
                if statement.category is c.Infra.StatementCategory.CLASS_DEF
                and FlextInfraUtilitiesRopeStructure.header_name(statement.text)
                == class_name
            ),
            None,
        )
        if header is None:
            return source
        body_lines = cls._class_body_lines(statements, header)
        last_line = max(
            (statement.end_line for statement in body_lines),
            default=header.line,
        )
        lines = source.splitlines(keepends=True)
        before = "".join(lines[: header.line - 1])
        segment = "".join(lines[header.line - 1 : last_line])
        after = "".join(lines[last_line:])
        return before + cls._rename_names(segment, old, new) + after

    @staticmethod
    def _class_body_lines(
        statements: Sequence[p.Infra.LogicalStatement],
        header: p.Infra.LogicalStatement,
    ) -> tuple[p.Infra.LogicalStatement, ...]:
        """Return the statements that belong to one class body.

        Returns:
            The class body statements, stopping at the next same-level statement.

        """
        body: list[p.Infra.LogicalStatement] = []
        for statement in statements:
            if statement.line <= header.line:
                continue
            if statement.indent <= header.indent:
                break
            body.append(statement)
        return tuple(body)

    @staticmethod
    def _rename_names(text: str, old: str, new: str) -> str:
        """Rename identifier tokens while preserving strings and comments.

        Returns:
            The updated text.

        """
        if old == new:
            return text
        lines = text.splitlines(keepends=True)
        positions = [
            (token.start[0], token.start[1])
            for token in tokenize.generate_tokens(StringIO(text).readline)
            if token.type == tokenize.NAME and token.string == old
        ]
        for row, column in reversed(positions):
            line = lines[row - 1]
            lines[row - 1] = line[:column] + new + line[column + len(old) :]
        return "".join(lines)

    @classmethod
    def _remove_empty_type_checking_guards(cls, source: str) -> str:
        """Remove ``if TYPE_CHECKING:`` blocks left with no statements.

        Returns:
            The source without empty typing guards.

        """
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        headers: list[tuple[int, int]] = []
        for position, statement in enumerate(statements):
            if statement.category is not c.Infra.StatementCategory.IF_GUARD or (
                not FlextInfraUtilitiesRopeStructure.opens_type_checking(statement.text)
            ):
                continue
            body: list[p.Infra.LogicalStatement] = []
            for following in statements[position + 1 :]:
                if following.line <= statement.line:
                    continue
                if following.indent <= statement.indent:
                    break
                body.append(following)
            if not body or all(item.text.strip() == "pass" for item in body):
                headers.append((
                    statement.line - 1,
                    max((item.end_line for item in body), default=statement.end_line),
                ))
        if not headers:
            return source
        lines = source.splitlines(keepends=True)
        for start, end in reversed(headers):
            del lines[start:end]
        return "".join(lines)

    @classmethod
    def _add_required_imports(
        cls,
        project: p.Infra.RopeProject,
        target_path: Path,
        source: str,
        declaration: _TypingDeclaration,
    ) -> str:
        """Copy the imports the moved declaration reads into its new module.

        Returns:
            The destination source with its required imports.

        """
        project_root = FlextInfraUtilitiesProjectRoot.nearest_project_root(
            Path(project.root.real_path),
            declaration.path,
            source_project=project,
        )
        own_package = (
            cls._t_package(project_root, target_path).split(".", 1)[0]
            if project_root is not None
            else ""
        )
        runtime, guarded = cls._required_imports(
            project,
            declaration,
            own_package,
        )
        if not runtime and not guarded:
            return source
        if guarded:
            runtime.append(
                FlextInfraUtilitiesRopeRuntimeModules.from_import(
                    "typing",
                    0,
                    (("TYPE_CHECKING", None),),
                )
            )
        updated = cls._insert_runtime_imports(
            project,
            target_path,
            source,
            tuple(runtime),
        )
        if guarded:
            updated = cls._merge_guarded_imports(
                project,
                updated,
                tuple(guarded),
            )
        return updated

    @classmethod
    def _required_imports(
        cls,
        project: p.Infra.RopeProject,
        declaration: _TypingDeclaration,
        own_package: str,
    ) -> tuple[list[p.Infra.RopeImportInfo], list[p.Infra.RopeImportInfo]]:
        """Split imports the moved declaration needs into runtime and guarded.

        Returns:
            ``(runtime imports, TYPE_CHECKING imports)``.

        """
        used = cls._identifier_names(cls._public_alias_text(declaration))
        if not used:
            return [], []
        origin = project.get_resource(
            declaration.path.relative_to(Path(project.root.real_path)).as_posix()
        )
        if origin is None:
            return [], []
        origin_module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                origin,
                declaration.path,
            ),
        )
        runtime: list[p.Infra.RopeImportInfo] = []
        guarded: list[p.Infra.RopeImportInfo] = []
        for info in cls.native_import_infos(project, origin_module):
            retained = tuple(
                (name, alias)
                for name, alias in info.names_and_aliases
                if (alias or name.split(".")[0]) in used
            )
            if not retained:
                continue
            created = (
                FlextInfraUtilitiesRopeRuntimeModules.from_import(
                    info.module_name,
                    info.level,
                    retained,
                )
                if isinstance(info, p.Infra.RopeFromImport)
                else FlextInfraUtilitiesRopeRuntimeModules.normal_import(retained)
            )
            if (
                isinstance(info, p.Infra.RopeFromImport)
                and info.level == 0
                and own_package
                and info.module_name.split(".", 1)[0] == own_package
            ):
                guarded.append(created)
            else:
                runtime.append(created)
        return runtime, guarded

    @classmethod
    def _insert_runtime_imports(
        cls,
        project: p.Infra.RopeProject,
        target_path: Path,
        source: str,
        runtime: tuple[p.Infra.RopeImportInfo, ...],
    ) -> str:
        """Add unconditional imports to the destination module.

        Returns:
            The updated destination source.

        """
        if not runtime:
            return source
        if not target_path.is_file():
            return cls._insert_planned_module_imports(project, source, runtime)
        resource = project.get_resource(
            target_path.relative_to(Path(project.root.real_path)).as_posix()
        )
        if resource is None:
            return source
        built = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project,
            source,
            resource=resource,
        )
        imports = FlextInfraUtilitiesRopeRuntimeModules.module_imports_for_pymodule(
            project,
            built,
        )
        for info in runtime:
            imports.add_import(info)
        return imports.get_changed_source()

    @classmethod
    def _insert_planned_module_imports(
        cls,
        project: p.Infra.RopeProject,
        source: str,
        runtime: tuple[p.Infra.RopeImportInfo, ...],
    ) -> str:
        """Merge runtime imports into a module that exists only in the plan.

        Returns:
            The updated planned module source.

        """
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        import_lines = {
            statement.line
            for statement in statements
            if statement.indent == 0
            and statement.category
            in {
                c.Infra.StatementCategory.IMPORT,
                c.Infra.StatementCategory.FROM_IMPORT,
            }
            and not statement.text.strip().startswith("from __future__ import")
        }
        existing = tuple(
            statement.import_info
            for statement in FlextInfraUtilitiesRopeImports.source_import_statements(
                project,
                source,
            )
            if statement.start_line in import_lines
        )
        rendered = cls._rendered_imports((*existing, *runtime))
        lines = source.splitlines(keepends=True)
        kept = [
            line
            for index, line in enumerate(lines, start=1)
            if index not in import_lines
        ]
        future = next(
            (
                index
                for index, line in enumerate(kept)
                if line.strip() == "from __future__ import annotations"
            ),
            0,
        )
        block = "".join(f"{line}\n" for line in rendered)
        kept.insert(future + 1, block)
        return "".join(kept)

    @classmethod
    def _merge_guarded_imports(
        cls,
        project: p.Infra.RopeProject,
        source: str,
        guarded: tuple[p.Infra.RopeImportInfo, ...],
        *,
        exclude: frozenset[str] = frozenset(),
    ) -> str:
        """Merge guarded imports into one ``TYPE_CHECKING`` block.

        Returns:
            The updated destination source with one deduplicated typing guard.

        """
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        blocks = cls._type_checking_blocks(statements)
        mergeable = tuple(
            (header, body)
            for header, body in blocks
            if all(
                item.category
                in {
                    c.Infra.StatementCategory.IMPORT,
                    c.Infra.StatementCategory.FROM_IMPORT,
                }
                or item.text.strip() == "pass"
                for item in body
            )
        )
        existing_lines = {
            line
            for header, body in mergeable
            for line in range(
                header.line + 1,
                max((item.end_line for item in body), default=header.line) + 1,
            )
        }
        existing = tuple(
            statement.import_info
            for statement in FlextInfraUtilitiesRopeImports.source_import_statements(
                project,
                source,
            )
            if statement.start_line in existing_lines
        )
        cleaned = cls._drop_line_ranges(
            source,
            tuple(
                (
                    header.line - 1,
                    max((item.end_line for item in body), default=header.end_line),
                )
                for header, body in mergeable
            ),
        )
        rendered = cls._rendered_imports(
            (*existing, *guarded),
            exclude=exclude,
        )
        if not rendered:
            return cleaned
        block = "\nif TYPE_CHECKING:\n" + "".join(f"    {line}\n" for line in rendered)
        updated_statements = FlextInfraUtilitiesRopeStructure.logical_statements(
            cleaned
        )
        last_import = max(
            (
                statement.end_line
                for statement in updated_statements
                if statement.indent == 0
                and statement.category
                in {
                    c.Infra.StatementCategory.IMPORT,
                    c.Infra.StatementCategory.FROM_IMPORT,
                }
            ),
            default=0,
        )
        source_lines = cleaned.splitlines(keepends=True)
        source_lines.insert(min(last_import, len(source_lines)), block)
        return "".join(source_lines)

    @staticmethod
    def _type_checking_blocks(
        statements: Sequence[p.Infra.LogicalStatement],
    ) -> tuple[
        tuple[
            p.Infra.LogicalStatement,
            tuple[p.Infra.LogicalStatement, ...],
        ],
        ...,
    ]:
        """Find top-level TYPE_CHECKING guards and their body statements.

        Returns:
            Each guard header with its body statements.

        """
        blocks: list[
            tuple[
                p.Infra.LogicalStatement,
                tuple[p.Infra.LogicalStatement, ...],
            ]
        ] = []
        for position, statement in enumerate(statements):
            if not (
                statement.category is c.Infra.StatementCategory.IF_GUARD
                and statement.indent == 0
                and FlextInfraUtilitiesRopeStructure.opens_type_checking(statement.text)
            ):
                continue
            body: list[p.Infra.LogicalStatement] = []
            for following in statements[position + 1 :]:
                if following.line <= statement.line:
                    continue
                if following.indent <= statement.indent:
                    break
                body.append(following)
            blocks.append((statement, tuple(body)))
        return tuple(blocks)

    @staticmethod
    def _rendered_imports(
        infos: Sequence[p.Infra.RopeImportInfo],
        *,
        exclude: frozenset[str] = frozenset(),
    ) -> tuple[str, ...]:
        """Render one deduplicated import line per module.

        Returns:
            Sorted import lines.

        """
        normal: list[tuple[str, str | None]] = []
        from_imports: dict[tuple[str, int], list[tuple[str, str | None]]] = {}
        for info in infos:
            selected = tuple(
                item
                for item in info.names_and_aliases
                if (item[1] or item[0].split(".", 1)[0]) not in exclude
            )
            if not selected:
                continue
            if isinstance(info, p.Infra.RopeFromImport):
                names = from_imports.setdefault(
                    (info.module_name, info.level),
                    [],
                )
                for item in selected:
                    if item not in names:
                        names.append(item)
            else:
                for item in selected:
                    if item not in normal:
                        normal.append(item)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        lines: list[str] = []
        if normal:
            lines.append(
                runtime.normal_import(tuple(sorted(normal))).get_import_statement()
            )
        for (module_name, level), names in sorted(from_imports.items()):
            ordered = tuple(
                sorted(names, key=lambda item: (item[1] or item[0], item[0]))
            )
            lines.append(
                runtime.from_import(
                    module_name,
                    level,
                    ordered,
                ).get_import_statement()
            )
        return tuple(lines)

    @staticmethod
    def _drop_line_ranges(
        source: str,
        ranges: Sequence[tuple[int, int]],
    ) -> str:
        """Drop zero-based half-open line ranges from a source.

        Returns:
            The source without those lines.

        """
        if not ranges:
            return source
        lines = source.splitlines(keepends=True)
        for start, end in sorted(ranges, reverse=True):
            del lines[start:end]
        return "".join(lines)

    @staticmethod
    def _identifier_names(text: str) -> frozenset[str]:
        """Extract identifier names from source text with Python's tokenizer.

        Returns:
            The identifier tokens.

        """
        return frozenset(
            token.string
            for token in tokenize.generate_tokens(StringIO(text).readline)
            if token.type == tokenize.NAME
        )

    @classmethod
    def _typing_owners(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
    ) -> tuple[_TypingOwner, ...]:
        """Collect existing typing declarations inside typings owners.

        Returns:
            Every existing owner declaration with its public expression.

        """
        root = Path(project.root.real_path)
        candidates = {
            path.resolve() for path in sources if cls._is_typings_owner(path)
        } | {
            Path(resource.real_path).resolve()
            for resource in project.get_python_files()
            if cls._is_typings_owner(Path(resource.real_path))
        }
        owners: list[FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner] = []
        for path in sorted(candidates):
            source = sources.get(path)
            if source is None:
                source = (
                    path.read_text(encoding=c.DEFAULT_ENCODING)
                    if path.is_file()
                    else project.source_text(path)
                )
            if path.suffix != c.Infra.EXT_PYTHON or cls._is_scenario_path(
                project, root, path
            ):
                continue
            project_root = FlextInfraUtilitiesProjectRoot.nearest_project_root(
                root,
                path,
                source_project=project,
            )
            if project_root is not None:
                owners.extend(
                    cls._owners_in_file(project, path, source, project_root, sources)
                )
        return tuple(owners)

    @classmethod
    def _owners_in_file(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        source: str,
        project_root: Path,
        sources: Mapping[Path, str],
    ) -> tuple[_TypingOwner, ...]:
        """Collect existing typing declarations inside one typings owner.

        Returns:
            The declarations found in the file.

        """
        root = Path(project.root.real_path)
        resource = project.get_resource(path.relative_to(root).as_posix())
        if resource is None:
            return ()
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                resource,
                path,
            ),
        )
        scope = module.get_scope()
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        top = [
            statement
            for statement in statements
            if statement.category is c.Infra.StatementCategory.CLASS_DEF
            and statement.indent == 0
        ]
        top_name = (
            FlextInfraUtilitiesRopeStructure.header_name(top[0].text) if top else ""
        )
        file_prefix = (
            "t"
            if path.name == c.Infra.TYPINGS_PY
            else cls._project_prefix(project, project_root, path, sources)
        )
        found: list[FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner] = []
        for statement in statements:
            if statement.enclosing_kind != c.Infra.RopeScopeKind.CLASS:
                continue
            shape = cls._typing_shape(project, scope, statement)
            if shape is None:
                continue
            name, _kind = shape
            public_name = name.lstrip("_") or name
            expression_prefix = (
                "t"
                if path.name == c.Infra.TYPINGS_PY
                and statement.enclosing_name == top_name
                else f"t.{statement.enclosing_name}"
                if path.name == c.Infra.TYPINGS_PY
                else file_prefix
            )
            end = statement.end_offset
            if end < len(source) and source[end] == "\n":
                end += 1
            found.append(
                FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner(
                    path=path,
                    project_root=project_root,
                    class_name=statement.enclosing_name,
                    name=name,
                    public_name=public_name,
                    signature=cls._signature(statement.text),
                    expression=f"{expression_prefix}.{public_name}",
                    package=cls._t_package(project_root, path),
                    line=statement.line,
                    start=statement.start_offset,
                    end=end,
                )
            )
        return tuple(found)

    @classmethod
    def _collision(
        cls,
        project: p.Infra.RopeProject,
        declaration: _TypingDeclaration,
        destination: _Destination,
        owners: Sequence[FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner],
        sources: Mapping[Path, str],
    ) -> p.Result[_Collision]:
        """Resolve same-name owners across the MRO layers.

        Returns:
            The canonical destination and the duplicate owners to remove.

        """
        result_type = r[FlextInfraUtilitiesSemanticFamilyTypings._Collision]
        same = tuple(
            owner
            for owner in owners
            if owner.public_name == declaration.public_name
            and owner.path != declaration.path
        )
        signature = cls._signature(cls._public_alias_text(declaration))
        installed = cls._installed_owner(project, declaration, sources)
        if installed is not None:
            return cls._installed_collision(
                declaration,
                installed,
                same,
                signature,
            )
        if not same:
            return result_type.ok(
                FlextInfraUtilitiesSemanticFamilyTypings._Collision(destination, ())
            )
        ancestors: list[
            tuple[int, FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner]
        ] = []
        descendants: list[FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner] = []
        for owner in same:
            relation = cls._owner_relation(
                project,
                owner,
                declaration,
                sources,
            )
            if relation == "conflict":
                return result_type.fail(
                    f"{declaration.path}:{declaration.line}: {declaration.name} "
                    f"has an unrelated public owner {owner.path}:{owner.line}"
                )
            if owner.signature != signature:
                return result_type.fail(
                    f"{declaration.path}:{declaration.line}: {declaration.name} "
                    f"conflicts with {owner.path}: {owner.signature}"
                )
            if relation == "ancestor":
                ancestors.append((
                    len(cls._typings_ancestors(project, owner.path, sources)),
                    owner,
                ))
            else:
                descendants.append(owner)
        if not ancestors:
            return result_type.ok(
                FlextInfraUtilitiesSemanticFamilyTypings._Collision(
                    destination,
                    tuple(descendants),
                )
            )
        ancestors.sort(key=lambda item: (item[0], item[1].path.as_posix()))
        canonical = ancestors[0][1]
        canonical_destination = FlextInfraUtilitiesSemanticFamilyTypings._Destination(
            canonical.path,
            canonical.class_name,
            canonical.expression,
            canonical.package,
        )
        return result_type.ok(
            FlextInfraUtilitiesSemanticFamilyTypings._Collision(
                canonical_destination,
                tuple(
                    owner
                    for owner in same
                    if (
                        owner.path,
                        owner.class_name,
                        owner.expression,
                    )
                    != (
                        canonical.path,
                        canonical.class_name,
                        canonical.expression,
                    )
                ),
                reuse=True,
            )
        )

    @classmethod
    def _owner_relation(
        cls,
        project: p.Infra.RopeProject,
        owner: FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner,
        declaration: FlextInfraUtilitiesSemanticFamilyTypings._TypingDeclaration,
        sources: Mapping[Path, str],
    ) -> str:
        """Return whether an owner is an MRO ancestor, descendant or conflict.

        Returns:
            ``ancestor``, ``descendant`` or ``conflict``.

        """
        decl_root = FlextInfraUtilitiesProjectRoot.nearest_project_root(
            Path(project.root.real_path),
            declaration.path,
            source_project=project,
        )
        if owner.project_root == decl_root:
            return "ancestor"
        if owner.project_root in cls._typings_ancestors(
            project, declaration.path, sources
        ):
            return "ancestor"
        if decl_root in cls._typings_ancestors(project, owner.path, sources):
            return "descendant"
        return "conflict"

    @classmethod
    def _installed_collision(
        cls,
        declaration: _TypingDeclaration,
        installed: FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner,
        same: Sequence[FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner],
        signature: str,
    ) -> p.Result[_Collision]:
        """Return the installed-MRO canonical owner or its conflict.

        Returns:
            The canonical installed owner collision or a conflict failure.

        """
        result_type = r[FlextInfraUtilitiesSemanticFamilyTypings._Collision]
        if installed.signature != signature:
            return result_type.fail(
                f"{declaration.path}:{declaration.line}: {declaration.name} "
                f"conflicts with installed {installed.path}: {installed.signature}"
            )
        for owner in same:
            if owner.signature != signature:
                return result_type.fail(
                    f"{declaration.path}:{declaration.line}: {declaration.name} "
                    f"conflicts with {owner.path}: {owner.signature}"
                )
        return result_type.ok(
            FlextInfraUtilitiesSemanticFamilyTypings._Collision(
                FlextInfraUtilitiesSemanticFamilyTypings._Destination(
                    installed.path,
                    installed.class_name,
                    installed.expression,
                    installed.package,
                ),
                tuple(same),
                reuse=True,
            )
        )

    @classmethod
    def _installed_owner(
        cls,
        project: p.Infra.RopeProject,
        declaration: _TypingDeclaration,
        sources: Mapping[Path, str],
    ) -> FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner | None:
        """Find an upstream ``t`` alias from an installed FLEXT dependency.

        Returns:
            The topmost installed owner, or ``None``.

        """
        root = Path(project.root.real_path)
        project_root = FlextInfraUtilitiesProjectRoot.nearest_project_root(
            root,
            declaration.path,
            source_project=project,
        )
        if project_root is None:
            return None
        typings = cls._typings_file(project, project_root, declaration.path, sources)
        if typings is None or not typings.is_relative_to(root):
            return None
        resource = project.get_resource(typings.relative_to(root).as_posix())
        if resource is None:
            return None
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                resource,
                typings,
            ),
        )
        binding = module.get_attribute("t")
        if binding is None:
            return None
        t_class = binding.get_object()
        workspace_paths = {path.resolve() for path in sources}
        matches: list[FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner] = []
        for ancestor in cls.class_ancestry(t_class):
            if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor):
                continue
            if ancestor.get_attributes().get(declaration.public_name) is None:
                continue
            found = cls._installed_owner_in_class(
                project,
                project_root,
                t_class,
                ancestor,
                declaration.public_name,
            )
            if found is not None and found.path not in workspace_paths:
                matches.append(found)
        return matches[-1] if matches else None

    @classmethod
    def _installed_owner_in_class(
        cls,
        project: p.Infra.RopeProject,
        project_root: Path,
        t_class: p.Infra.RopePyObject,
        ancestor: p.Infra.RopePyObject,
        public_name: str,
    ) -> FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner | None:
        """Build the owner tuple when the declaration is an installed typing alias.

        Returns:
            The installed owner, or ``None`` for a local or non-typing binding.

        """
        located = cls._installed_class_source(ancestor, project_root)
        if located is None:
            return None
        path, module = located
        owner_name = FlextInfraUtilitiesRopeRuntimeTypes.require_class_object(
            ancestor,
            "installed typing owner",
        ).get_name()
        scope = module.get_scope()
        statement = next(
            (
                item
                for item in FlextInfraUtilitiesRopeStructure.logical_statements(
                    module.source_code
                )
                if item.enclosing_kind == c.Infra.RopeScopeKind.CLASS
                and item.enclosing_name == owner_name
                for shape in (cls._typing_shape(project, scope, item),)
                if shape is not None and shape[0].lstrip("_") == public_name
            ),
            None,
        )
        if statement is None:
            return None
        prefix = cls._installed_expression_prefix(t_class, ancestor)
        if prefix is None:
            return None
        return FlextInfraUtilitiesSemanticFamilyTypings._TypingOwner(
            path=path,
            project_root=project_root,
            class_name=owner_name,
            name=public_name,
            public_name=public_name,
            signature=cls._signature(statement.text),
            expression=f"{prefix}.{public_name}",
            package=module.get_name().split(".", 1)[0],
            line=statement.line,
            start=0,
            end=0,
        )

    @staticmethod
    def _installed_class_source(
        ancestor: p.Infra.RopePyObject,
        project_root: Path,
    ) -> tuple[Path, p.Infra.RopeSourceModule] | None:
        """Locate an installed ancestor's source beyond the local project.

        Returns:
            The installed source path and native module, or ``None``.

        """
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor):
            return None
        module = ancestor.get_module()
        if module is None or not FlextInfraUtilitiesRopeRuntimeTypes.source_module(
            module
        ):
            return None
        resource = module.get_resource()
        if resource is None:
            return None
        path = Path(resource.real_path).resolve()
        if path.is_relative_to(project_root):
            return None
        return (path, module)

    @classmethod
    def _installed_expression_prefix(
        cls,
        t_class: p.Infra.RopePyObject,
        ancestor: p.Infra.RopePyObject,
    ) -> str | None:
        """Find the ``t.<namespace>`` prefix that reaches an installed class.

        Returns:
            The public prefix, or ``None``.

        """
        target = FlextInfraUtilitiesRopeRuntimeModules.native_object_identity(ancestor)
        if target and target in {
            FlextInfraUtilitiesRopeRuntimeModules.native_object_identity(item)
            for item in cls.class_ancestry(t_class)
        }:
            return "t"
        for name, attribute in t_class.get_attributes().items():
            candidate = attribute.get_object()
            if not FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(candidate):
                continue
            identities = {
                FlextInfraUtilitiesRopeRuntimeModules.native_object_identity(item)
                for item in cls.class_ancestry(candidate)
            }
            if target in identities:
                return f"t.{name}"
        return None

    @staticmethod
    def _signature(text: str) -> str:
        """Normalize one typing declaration right-hand side.

        Returns:
            The whitespace-normalized right-hand side, or the whole text.

        """
        stripped = text.strip()
        if "=" not in stripped:
            return " ".join(stripped.split())
        return " ".join(stripped.split("=", 1)[1].split())

    @classmethod
    def _project_prefix(
        cls,
        project: p.Infra.RopeProject,
        project_root: Path,
        sample_path: Path,
        sources: Mapping[Path, str],
    ) -> str:
        """Return the public ``t`` prefix for a project's typings owners.

        Returns:
            ``t`` or ``t.<nested>``.

        """
        typings = cls._typings_file(project, project_root, sample_path, sources)
        if typings is None:
            return "t"
        source = sources.get(typings)
        if source is None and typings.is_file():
            source = typings.read_text(encoding=c.DEFAULT_ENCODING)
        if source is None:
            return "t"
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        top = [
            statement
            for statement in statements
            if statement.category is c.Infra.StatementCategory.CLASS_DEF
            and statement.indent == 0
        ]
        if not top:
            return "t"
        nested = [
            statement
            for statement in statements
            if statement.category is c.Infra.StatementCategory.CLASS_DEF
            and statement.indent > 0
            and statement.line > top[0].line
        ]
        return (
            f"t.{FlextInfraUtilitiesRopeStructure.header_name(nested[0].text)}"
            if nested
            else "t"
        )

    @classmethod
    def _typings_file(
        cls,
        project: p.Infra.RopeProject,
        project_root: Path,
        sample_path: Path,
        sources: Mapping[Path, str],
    ) -> Path | None:
        """Elect the public ``typings.py`` that hosts a path's tier.

        Returns:
            The existing typings facade path, or ``None``.

        """
        tier = cls._tier(project_root, sample_path)
        candidates: list[Path] = []
        if tier in {"tests", "examples", "scripts"}:
            candidates.append(project_root / tier / c.Infra.TYPINGS_PY)
        layout = FlextInfraUtilitiesCodegenNamespace.layout(
            project_root,
            rope_project=project,
        )
        if layout is not None:
            candidates.append(layout.package_dir / c.Infra.TYPINGS_PY)
        candidates.extend(
            project_root / tier / c.Infra.TYPINGS_PY
            for tier in ("tests", "examples", "scripts")
        )
        return next(
            (path for path in candidates if path in sources or path.is_file()),
            None,
        )

    @classmethod
    def _typings_ancestors(
        cls,
        project: p.Infra.RopeProject,
        sample_path: Path,
        sources: Mapping[Path, str],
    ) -> frozenset[Path]:
        """Return workspace projects whose typings facade this project inherits.

        Returns:
            The transitive upstream project roots, excluding the project itself.

        """
        root = Path(project.root.real_path)
        start = FlextInfraUtilitiesProjectRoot.nearest_project_root(
            root,
            sample_path,
            source_project=project,
        )
        if start is None:
            return frozenset()
        package_roots = cls._package_roots(project, sources)
        seen: set[Path] = set()
        pending = [start]
        while pending:
            current = pending.pop()
            for imported in cls._typings_imports(
                project, current, package_roots, sources
            ):
                if imported not in seen:
                    seen.add(imported)
                    pending.append(imported)
        return frozenset(seen - {start})

    @staticmethod
    def _package_roots(
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
    ) -> Mapping[str, Path]:
        """Map each workspace top-level package name to its project root.

        Returns:
            Package name to project root.

        """
        root = Path(project.root.real_path)
        mapping: MutableMapping[str, Path] = {}
        for path in sources:
            if path.suffix != c.Infra.EXT_PYTHON:
                continue
            owner = FlextInfraUtilitiesProjectRoot.nearest_project_root(
                root,
                path,
                source_project=project,
            )
            if owner is None:
                continue
            layout = FlextInfraUtilitiesCodegenNamespace.layout(
                owner,
                rope_project=project,
            )
            if layout is not None:
                mapping[layout.package_name.split(".", 1)[0]] = owner
        return dict(mapping)

    @classmethod
    def _typings_imports(
        cls,
        project: p.Infra.RopeProject,
        project_root: Path,
        package_roots: Mapping[str, Path],
        sources: Mapping[Path, str],
    ) -> frozenset[Path]:
        """Return project roots imported by one project's typings facade.

        Returns:
            The directly imported workspace project roots.

        """
        root = Path(project.root.real_path)
        typings = cls._typings_file(
            project,
            project_root,
            project_root,
            sources,
        )
        if typings is None or not typings.is_relative_to(root):
            return frozenset()
        resource = project.get_resource(typings.relative_to(root).as_posix())
        if resource is None:
            return frozenset()
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                resource,
                typings,
            ),
        )
        imports = FlextInfraUtilitiesRopeRuntimeModules.module_imports_for_pymodule(
            project,
            module,
        )
        imported: set[Path] = set()
        for statement in imports.imports:
            info = statement.import_info
            if isinstance(info, p.Infra.RopeFromImport):
                if info.level:
                    continue
                names = (info.module_name,)
            else:
                names = tuple(name for name, _alias in info.names_and_aliases)
            for name in names:
                owner = package_roots.get(name.split(".", 1)[0])
                if owner is not None:
                    imported.add(owner)
        return frozenset(imported)

    @classmethod
    def _consumer_t_package(cls, project: p.Infra.RopeProject, path: Path) -> str:
        """Return the package root of the consumer's own ``t`` facade.

        Returns:
            The import package that exposes ``t`` for the consumer.

        """
        root = Path(project.root.real_path)
        project_root = FlextInfraUtilitiesProjectRoot.nearest_project_root(
            root,
            path,
            source_project=project,
        )
        if project_root is None:
            return ""
        tier = cls._tier(project_root, path)
        if tier in {"tests", "examples", "scripts"}:
            return tier
        layout = FlextInfraUtilitiesCodegenNamespace.layout(
            project_root,
            rope_project=project,
        )
        return layout.package_name if layout is not None else ""

    @classmethod
    def _project_facade(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        working: MutableMapping[Path, str],
        destination: _Destination,
    ) -> p.Result[MutableMapping[Path, str]]:
        """Project the tier facade after creating a new family module.

        Returns:
            The updated source map with the projected ``typings.py``.

        """
        result_type = r[MutableMapping[Path, str]]
        context = cls._facade_context(workspace, destination)
        if context is None:
            return result_type.ok(working)
        layout, typings = context
        planning = cls._seed_facade_import(
            workspace.rope_project,
            working,
            typings,
            layout.package_name,
            destination.class_name,
        )
        planning = cls._seed_barrel_binding(
            planning,
            layout,
            destination,
        )
        snapshot = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
            workspace.rope_project,
            planning,
        )
        try:
            rendered = FlextInfraUtilitiesFacadeComponents.render_utility_facade(
                layout.package_dir,
                family="t",
                project=snapshot,
            )
        finally:
            snapshot.close()
        if rendered is None:
            return result_type.ok(working)
        if rendered.failure:
            return result_type.from_failure(rendered)
        updated = dict(working)
        updated[typings] = rendered.value
        return result_type.ok(updated)

    @classmethod
    def _facade_context(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        destination: _Destination,
    ) -> tuple[p.Infra.RopeProjectLayout, Path] | None:
        """Return the layout and ``typings.py`` path to project, when applicable.

        Returns:
            The layout and facade path, or ``None`` for tiers without projection.

        """
        root = Path(workspace.rope_project.root.real_path)
        project_root = FlextInfraUtilitiesProjectRoot.nearest_project_root(
            root,
            destination.path,
            source_project=workspace.rope_project,
        )
        if project_root is None or cls._tier(project_root, destination.path) in {
            "tests",
            "examples",
            "scripts",
        }:
            return None
        layout = FlextInfraUtilitiesCodegenNamespace.layout(
            project_root,
            rope_project=workspace.rope_project,
        )
        if layout is None:
            return None
        typings = layout.package_dir / c.Infra.TYPINGS_PY
        if not typings.is_file():
            return None
        return (layout, typings)

    @staticmethod
    def _seed_barrel_binding(
        working: Mapping[Path, str],
        layout: p.Infra.RopeProjectLayout,
        destination: _Destination,
    ) -> Mapping[Path, str]:
        """Bind the new family class in the planning barrel view.

        Returns:
            A planning view whose barrel exposes the new class.

        """
        family = FlextInfraUtilitiesCodegenNamespace.facade_families()["t"]
        barrel = layout.package_dir / family.directory / c.Infra.INIT_PY
        source = working.get(barrel)
        if source is None and barrel.is_file():
            source = barrel.read_text(encoding=c.DEFAULT_ENCODING)
        if source is None or destination.class_name in source:
            return working
        relative = destination.path.relative_to(layout.package_dir)
        module = ".".join((layout.package_name, *relative.with_suffix("").parts))
        seeded = dict(working)
        seeded[barrel] = source + f"from {module} import {destination.class_name}\n"
        return seeded

    @staticmethod
    def _seed_facade_import(
        project: p.Infra.RopeProject,
        working: Mapping[Path, str],
        typings: Path,
        package: str,
        class_name: str,
    ) -> Mapping[Path, str]:
        """Ensure the typings facade awaits the new family class.

        Returns:
            A planning view with the ``_typings`` import seeded.

        """
        source = working.get(typings)
        if source is None and typings.is_file():
            source = typings.read_text(encoding=c.DEFAULT_ENCODING)
        if source is None:
            return working
        family = FlextInfraUtilitiesCodegenNamespace.facade_families()["t"]
        if class_name in source:
            return working
        root = Path(project.root.real_path)
        if not typings.is_relative_to(root):
            return working
        resource = project.get_resource(typings.relative_to(root).as_posix())
        if resource is None:
            return working
        built = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project,
            source,
            resource=resource,
        )
        imports = FlextInfraUtilitiesRopeRuntimeModules.module_imports_for_pymodule(
            project,
            built,
        )
        imports.add_import(
            FlextInfraUtilitiesRopeRuntimeModules.from_import(
                f"{package}.{family.directory}",
                0,
                ((class_name, None),),
            )
        )
        seeded = dict(working)
        seeded[typings] = imports.get_changed_source()
        return seeded

    @classmethod
    def _rewire_consumers(
        cls,
        project: p.Infra.RopeProject,
        working: MutableMapping[Path, str],
        declaration: _TypingDeclaration,
        destination: _Destination,
    ) -> p.Result[MutableMapping[Path, str]]:
        """Rewrite every reference to the moved declaration.

        Returns:
            The updated source map.

        """
        result_type = r[MutableMapping[Path, str]]
        for path, source in tuple(sorted(working.items())):
            if (
                path == destination.path
                or declaration.name not in source
                or not path.is_relative_to(Path(project.root.real_path))
            ):
                continue
            updated = cls._rewrite_file(
                project,
                declaration,
                destination,
                path,
                source,
            )
            working[path] = updated
        return result_type.ok(working)

    @classmethod
    def _rewrite_file(
        cls,
        project: p.Infra.RopeProject,
        declaration: _TypingDeclaration,
        destination: _Destination,
        path: Path,
        source: str,
    ) -> str:
        """Rewrite one file's references to the moved declaration.

        Returns:
            The rewritten source.

        """
        root = Path(project.root.real_path)
        resource = project.get_resource(path.relative_to(root).as_posix())
        if resource is None:
            return source
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            FlextInfraUtilitiesRopeCore.resolve_pymodule(
                project,
                FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                    resource,
                    path,
                ),
            )
        )
        changes: list[p.Infra.SourceRewrite] = []
        if path == declaration.path:
            changes.append(
                m.Infra.SourceRewrite(
                    start=declaration.start,
                    end=declaration.end,
                    text="",
                )
            )
        changes.extend(
            cls._occurrence_rewrites(
                project,
                declaration,
                destination,
                source,
                resource,
            )
        )
        changes.extend(
            cls._type_rewrites(
                project,
                declaration,
                destination,
                source,
                module,
            )
        )
        merged = cls._non_overlapping(changes)
        updated = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource,
            source,
            merged,
        ).new_contents
        if destination.expression in updated:
            updated = cls._add_facade_import(
                project,
                path,
                updated,
                cls._consumer_t_package(project, path),
            )
            updated = cls._merge_guarded_imports(
                project,
                updated,
                (),
                exclude=frozenset({"t"}),
            )
        cleaned = cls.remove_orphaned_imports(
            project,
            resource,
            source,
            updated,
        )
        cleaned = cls._remove_empty_type_checking_guards(cleaned)
        return cls.remove_orphaned_imports(
            project,
            resource,
            source,
            cleaned,
        )

    @classmethod
    def _occurrence_rewrites(
        cls,
        project: p.Infra.RopeProject,
        declaration: _TypingDeclaration,
        destination: _Destination,
        source: str,
        resource: p.Infra.RopeResource,
    ) -> list[p.Infra.SourceRewrite]:
        """Rewrite executable Rope occurrences to the public family path.

        Returns:
            The occurrence rewrites.

        """
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.create_occurrence_finder(
            project,
            declaration.name,
            declaration.binding,
            imports=True,
        )
        statement_spans = tuple(
            (statement.start_offset, statement.end_offset)
            for statement in FlextInfraUtilitiesRopeStructure.logical_statements(source)
            if statement.category
            in {
                c.Infra.StatementCategory.IMPORT,
                c.Infra.StatementCategory.FROM_IMPORT,
            }
        )
        protected = (
            (
                declaration.start,
                declaration.end,
            )
            if resource.real_path == str(declaration.path)
            else None
        )
        changes: list[p.Infra.SourceRewrite] = []
        for occurrence in finder.find_occurrences(resource=resource):
            if occurrence.is_defined() or any(
                begin <= occurrence.offset < end for begin, end in statement_spans
            ):
                continue
            if (
                protected is not None
                and protected[0] <= occurrence.offset < protected[1]
            ):
                continue
            start, end = FlextInfraUtilitiesRopeRuntimeRefactors.word_primary_range(
                source,
                occurrence.offset,
            )
            changes.append(
                m.Infra.SourceRewrite(
                    start=start,
                    end=end,
                    text=destination.expression,
                )
            )
        return changes

    @classmethod
    def _type_rewrites(
        cls,
        project: p.Infra.RopeProject,
        declaration: _TypingDeclaration,
        destination: _Destination,
        source: str,
        module: p.Infra.RopeSourceModule,
    ) -> list[p.Infra.SourceRewrite]:
        """Rewrite native annotation and quoted type references.

        Returns:
            The type-position rewrites.

        """
        types = FlextInfraUtilitiesSemanticFamilyTypeReferences
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        resource = module.get_resource()
        origin = Path(resource.real_path) if resource is not None else declaration.path
        protected = (
            (
                declaration.start,
                declaration.end,
            )
            if origin == declaration.path
            else None
        )

        def matches(scope: p.Infra.RopeScope, value: str) -> bool:
            resolved = runtime.expression_name(scope, value)
            return resolved is not None and runtime.same_name(
                resolved,
                declaration.binding,
            )

        changes: list[p.Infra.SourceRewrite] = []
        for begin, region_end, line in types.annotation_regions(source, module):
            if protected is not None and protected[0] <= begin < protected[1]:
                continue
            scope = runtime.scope_at(module, begin, declaration_line=line)
            for first, last in types.reference_regions(source[begin:region_end]):
                start, end = begin + first, begin + last
                if matches(scope, source[start:end]):
                    changes.append(
                        m.Infra.SourceRewrite(
                            start=start,
                            end=end,
                            text=destination.expression,
                        )
                    )
        for begin, region_end, literal, scope in types.quoted_type_regions(
            source,
            project,
            module,
        ):
            if protected is not None and protected[0] <= begin < protected[1]:
                continue
            updated = types.rewrite_type_source(
                literal,
                project,
                scope,
                lambda lexical, value: (
                    destination.expression if matches(lexical, value) else None
                ),
            )
            if updated != literal:
                changes.append(
                    m.Infra.SourceRewrite(
                        start=begin,
                        end=region_end,
                        text=repr(updated),
                    )
                )
        return changes

    @staticmethod
    def _non_overlapping(
        changes: Sequence[p.Infra.SourceRewrite],
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Keep the outermost non-overlapping rewrite for each span.

        Returns:
            The disjoint rewrites in source order.

        """
        selected: list[p.Infra.SourceRewrite] = []
        for change in sorted(changes, key=lambda item: (item.start, -item.end)):
            if selected and change.start < selected[-1].end:
                continue
            selected.append(change)
        return tuple(selected)

    @classmethod
    def _add_facade_import(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        source: str,
        package: str,
    ) -> str:
        """Add ``from <package> import t`` through Rope's import organizer.

        Returns:
            The source with the import, or the original source.

        """
        if not package:
            return source
        resource = project.get_resource(
            path.relative_to(Path(project.root.real_path)).as_posix()
        )
        if resource is None:
            return source
        built = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project,
            source,
            resource=resource,
        )
        imports = FlextInfraUtilitiesRopeRuntimeModules.module_imports_for_pymodule(
            project,
            built,
        )
        imports.add_import(
            FlextInfraUtilitiesRopeRuntimeModules.from_import(
                package,
                0,
                (("t", None),),
            )
        )
        return imports.get_changed_source()


__all__: list[str] = ["FlextInfraUtilitiesSemanticFamilyTypings"]
