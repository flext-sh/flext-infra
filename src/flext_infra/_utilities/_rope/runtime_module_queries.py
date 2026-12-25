"""Rope project, module and import factory boundary methods.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Mapping, MutableSequence, Sequence
from io import StringIO
from pathlib import Path

from flext_cli import u
from rope.base.pycore import PyCore
from typing_extensions import TypeForm

from flext_infra import c, config, m, p, t
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntimeBase,
    FlextInfraUtilitiesRopeRuntimeTypes,
)


class FlextInfraUtilitiesRopeRuntimeModuleQueries(FlextInfraUtilitiesRopeRuntimeBase):
    """Authenticate native suppliers and construct Rope source snapshots."""

    @staticmethod
    def definition_location(
        binding: p.Infra.RopePyName,
    ) -> tuple[p.Infra.RopeParsedModule | None, int | None]:
        """Read native definition metadata, including annotation-only bindings.

        Returns:
            The original supplier and first assignment's logical declaration line.

        Raises:
            TypeError: The native annotation is not an expression node.

        """
        module, line = binding.get_definition_location()
        if (
            line is not None
            or not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module)
            or not FlextInfraUtilitiesRopeRuntimeTypes.assigned_name(binding)
            or not binding.assignments
        ):
            return module, line
        assignment = binding.assignments[0]
        annotation = assignment.type_hint
        if assignment.ast_node is not None or annotation is None:
            return module, line
        if not isinstance(annotation, ast.expr):
            message = "native Rope assignment annotation is not an expression"
            raise TypeError(message)
        return module, module.logical_lines.logical_line_in(annotation.lineno)[0]

    @staticmethod
    def concrete_data_class(candidate: p.Infra.RopePyObject | None) -> bool:
        """Distinguish a native concrete data constraint from a class constraint.

        Returns:
            Whether native class metadata excludes universal and metaclass types.

        """
        if not (
            FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(candidate)
            and isinstance(candidate, p.Infra.RopeBuiltinClass)
        ):
            return False
        native = candidate.builtin
        # A metaclass or its universal ancestor can describe class objects.
        return (
            isinstance(native, type)
            and type(native) is type
            and not issubclass(native, type)
            and not issubclass(type, native)
        )

    @staticmethod
    def source_import_binding(
        binding: p.Infra.RopePyName,
    ) -> p.Infra.RopePyName | None:
        """Follow native imported names to their declaring source binding.

        Returns:
            The declared binding, or None for an unresolved or cyclic import.

        """
        imported: set[int] = set()
        while isinstance(binding, p.Infra.RopeImportedName):
            if id(binding) in imported:
                return None
            imported.add(id(binding))
            supplier = (
                binding.imported_module
                .get_object()
                .get_attributes()
                .get(binding.imported_name)
            )
            if supplier is None:
                return None
            binding = supplier
        return binding

    @staticmethod
    def imported_module_resource(
        project: p.Infra.RopeProject,
        binding: p.Infra.RopeImportedName,
    ) -> p.Infra.RopeResource:
        """Resolve a declared import through its native Rope resource identity.

        Returns:
            The exact file or package resource declared by the import.

        Raises:
            ValueError: If the declared import has no resolvable source resource.

        """
        imported = binding.imported_module
        resource = imported.resource
        if resource is None:
            name = imported.module_name
            module = imported.importing_module.get_module()
            source = module.get_resource()
            if source is None or (name is None and imported.level == 0):
                message = (
                    f"import has no declared module location: {binding.imported_name}"
                )
                raise ValueError(message)
            if imported.level == 0 and name is not None:
                resource = project.find_module(name, source.parent)
            else:
                resource = project.find_relative_module(
                    name if name is not None else "", source.parent, imported.level
                )
        if resource is None:
            message = f"unresolved imported module: {imported.module_name}"
            raise ValueError(message)
        return resource

    @staticmethod
    def source_offset(
        source: str, node: p.Infra.RopeAstNode, *, end: bool = False
    ) -> int:
        """Resolve Rope AST byte coordinates to a Python source offset.

        Returns:
            The source offset where the node starts, or where it ends.

        Raises:
            TypeError: If the native AST node has no source position.
            ValueError: If the node line is outside its source.

        """
        line = getattr(node, "end_lineno" if end else "lineno", None)
        column = getattr(node, "end_col_offset" if end else "col_offset", None)
        # Python ends a line only at a newline, never at a form feed.
        lines = [*StringIO(source, newline="")]
        if not isinstance(line, int) or not isinstance(column, int):
            msg = "Rope AST node has no source position"
            raise TypeError(msg)
        if line < 1 or line > len(lines):
            msg = f"Rope AST node line is outside its source: {line}"
            raise ValueError(msg)
        encoded_prefix = lines[line - 1].encode("utf-8")[:column]
        prefix = encoded_prefix.decode("utf-8")
        return sum(map(len, lines[: line - 1])) + len(prefix)

    @staticmethod
    def scope_at(
        pymodule: p.Infra.RopeParsedModule,
        offset: int,
        *,
        declaration_line: int | None = None,
    ) -> p.Infra.RopeScope:
        """Return Rope's lexical scope for a source position.

        Returns:
            Rope's lexical scope for a source position.

        Raises:
            TypeError: If Rope module scope has no lexical offset lookup; or if Rope
                lexical lookup returned an invalid scope; or if Rope declaration has no
                defining scope.

        """
        scope = pymodule.get_scope()
        lookup = getattr(scope, "get_inner_scope_for_offset", None)
        if not callable(lookup):
            msg = "Rope module scope has no lexical offset lookup"
            raise TypeError(msg)
        result = lookup(offset)
        if not isinstance(result, p.Infra.RopeScope):
            msg = "Rope lexical lookup returned an invalid scope"
            raise TypeError(msg)
        if (
            result.get_start() == declaration_line
            and result.get_kind() != c.Infra.RopeScopeKind.MODULE
        ):
            parent = getattr(result, "parent", None)
            if not isinstance(parent, p.Infra.RopeScope):
                msg = "Rope declaration has no defining scope"
                raise TypeError(msg)
            return parent
        return result

    @classmethod
    def reading_scope(
        cls, module: p.Infra.RopePyModule, offset: int, name: str
    ) -> p.Infra.RopeScope | None:
        """Name the scope a source position reads one name from.

        Rope's binding index owns the lexical lookup: a method default reads
        the class, a comprehension element or a lambda body skips it. The index
        does not order a class body, which reads a name it binds from the
        module until the binding statement ends.

        Returns:
            The structural scope of the read, or None when the name is a lambda
            parameter or a comprehension target and reaches no scope.

        """
        context = module.get_source_binding_index().context_at(offset)
        scope = context.structural_scope
        bound = context.environment.lookup(name)
        # An annotation Rope cannot settle names every binding it may read.
        bindings = getattr(bound, "candidate_binders", (bound,))
        owner: p.Infra.RopeScope | None = scope
        while owner is not None and cls._own_names(owner).get(name) not in bindings:
            owner = owner.parent
        if owner is None:
            # Only a name an expression binds for itself has a scope of its own.
            return None if getattr(bound, "binding_scope", None) else scope
        if owner.get_kind() == c.Infra.RopeScopeKind.CLASS and bound is not None:
            unbound = cls._class_reads_unbound(module, owner, offset, name)
            return module.get_scope() if unbound else owner
        # A read that skipped the scope's own binding reaches its outer owner.
        return owner if name in cls._own_names(scope) else scope

    @staticmethod
    def _own_names(scope: p.Infra.RopeScope) -> Mapping[str, p.Infra.RopePyName]:
        """Read the names a scope binds, without a class's inherited members.

        Returns:
            The bindings that a read in this scope can reach.

        """
        if scope.get_kind() == c.Infra.RopeScopeKind.CLASS:
            return scope.get_defined_names()
        return scope.get_names()

    @classmethod
    def _class_reads_unbound(
        cls,
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        offset: int,
        name: str,
    ) -> bool:
        """Prove that a class body reads a name before it binds it.

        Returns:
            Whether no statement completed before the read may bind the name.
            An order that cannot be proven answers False.

        """
        holder = scope.pyobject
        if not isinstance(holder, p.Infra.RopeSourceClass):
            return False
        line = module.lines.get_line_number(offset)
        body = holder.get_ast().body
        settled = [row for row in body if (row.end_lineno or row.lineno) < line]
        reading, *later = body[len(settled) :]
        if later and later[0].lineno <= line:
            return False
        if not isinstance(reading, c.Infra.AST_DEFINITION_TYPES):
            if not isinstance(reading, ast.Assign | ast.AnnAssign | ast.Expr):
                return False
            value = reading.value
            # Targets and annotations are evaluated after the value.
            if value is None or cls.source_offset(module.source_code, value) > offset:
                return False
            settled.append(ast.Expr(value))
        return not any(name in cls._statement_names(row) for row in settled)

    @classmethod
    def _statement_names(cls, statement: ast.stmt) -> frozenset[str]:
        """Name every binding one statement may leave in its own scope.

        Returns:
            The name of a definition and of each walrus in its header,
            otherwise every name bound anywhere inside the statement.

        """
        if not isinstance(statement, c.Infra.AST_DEFINITION_TYPES):
            nodes = [*ast.walk(statement)]
        else:
            body = set(statement.body)
            nodes = [statement] + [
                node.target
                for header in ast.iter_child_nodes(statement)
                if header not in body
                for node in ast.walk(header)
                if isinstance(node, ast.NamedExpr)
            ]
        return frozenset().union(*map(cls.node_bound_names, nodes))

    @staticmethod
    def node_bound_names(node: ast.AST) -> frozenset[str]:
        """Name every binding one syntax node declares.

        Returns:
            The bound names, with ``*`` for a star import.

        """
        match node:
            case ast.Import(names=aliases) | ast.ImportFrom(names=aliases):
                names = frozenset(
                    alias.asname or alias.name.partition(".")[0] for alias in aliases
                )
            case ast.Name(id=identifier, ctx=ast.Store()) | ast.arg(arg=identifier):
                names = frozenset({identifier})
            case (
                ast.FunctionDef(name=identifier)
                | ast.AsyncFunctionDef(name=identifier)
                | ast.ClassDef(name=identifier)
            ):
                names = frozenset({identifier})
            case (
                ast.ExceptHandler(name=str() as identifier)
                | ast.MatchAs(name=str() as identifier)
                | ast.MatchStar(name=str() as identifier)
                | ast.MatchMapping(rest=str() as identifier)
            ):
                names = frozenset({identifier})
            case _:
                names = frozenset()
        return names

    @classmethod
    def new_project(
        cls,
        root: str,
        *,
        save_objectdb: bool,
        filter_lists: tuple[Sequence[str], Sequence[str]],
        fscommands: p.Infra.RopeProjectFiles | None = None,
        extension_modules: Sequence[str] | None = None,
    ) -> p.Infra.RopeProject:
        """Create one Rope project.

        ``extension_modules`` declares the compiled modules directly; when
        omitted the project derives them from the installed distributions.

        ``filter_lists`` carries the Rope filter sequences in order:
        ignored resources, source folders. The project itself declares the
        interpreter's sourceless stdlib modules. An injected filesystem owns
        the first constructor reads; otherwise native file commands remain the
        default, with FLEXT retaining publication ownership.

        Returns:
            The resulting ``p.Infra.RopeProject``.

        Raises:
            TypeError: If Rope project does not satisfy its project contract.

        """
        ignored_resources, source_folders = filter_lists
        project_factory = cls.runtime_callable(
            "flext_infra._utilities._rope.project",
            "FlextInfraRopeProject",
        )
        # FLEXT owns writes; disable Rope's leaking Git subprocess.
        fscommands_factory = cls.runtime_callable(
            "rope.base.fscommands",
            "FileSystemCommands",
        )
        project = project_factory(
            root,
            fscommands=(fscommands if fscommands is not None else fscommands_factory()),
            save_objectdb=save_objectdb,
            save_history=False,
            ignored_resources=list(ignored_resources),
            source_folders=list(source_folders),
            **(
                {"extension_modules": tuple(extension_modules)}
                if extension_modules is not None
                else {}
            ),
        )
        if not isinstance(project, p.Infra.RopeProject):
            msg = "rope Project does not satisfy p.Infra.RopeProject"
            raise TypeError(msg)
        project.get_prefs().imports.preferred_import_style = (
            config.Infra.rope.preferred_import_style.value
        )
        return project

    @staticmethod
    def project_core(project: p.Infra.RopeProject) -> t.Infra.RopeNativeCore:
        """Admit the original untyped SDK result at the native boundary.

        Returns:
            The native core retained by the project.

        """
        return u.type_adapter(TypeForm(t.Port[PyCore])).validate_python(
            project.get_pycore(), strict=True
        )

    @classmethod
    def extension_module_names(cls, project: p.Infra.RopeProject) -> t.StrTuple:
        """Read native extension names through their validated structural boundary.

        Returns:
            The exact elected extension names in deterministic order.

        """
        core = cls.project_core(project)
        return tuple(
            sorted(
                u.type_adapter(set[str]).validate_python(
                    core.extension_modules, strict=True
                )
            )
        )

    @staticmethod
    def native_election(project: p.Infra.RopeProject) -> p.Infra.RopeProjectElection:
        """Capture the installed native resolver's elected source identities.

        Returns:
            The original source, extension and interpreter search election.

        """
        return m.Infra.RopeProjectElection(
            preferred_import_style=project.get_prefs().imports.preferred_import_style,
            source_folders=tuple(
                folder.path for folder in project.get_source_folders()
            ),
            ignored_resources=tuple(sorted(config.Infra.codegen.source_scan_ignored)),
            extension_modules=FlextInfraUtilitiesRopeRuntimeModuleQueries.extension_module_names(
                project
            ),
            python_path_folders=tuple(
                folder.real_path
                for folder in project.get_python_path_folders()
                if folder.is_folder()
            ),
        )

    @classmethod
    def from_import(
        cls,
        module_name: str,
        level: int,
        names_and_aliases: Sequence[tuple[str, str | None]],
    ) -> p.Infra.RopeFromImport:
        """Build the native relative or absolute from-import record.

        Returns:
            The native import record for the supplied module and bindings.

        Raises:
            TypeError: If the native factory does not satisfy its import protocol.

        """
        from_import_factory = cls.runtime_callable(
            "rope.refactor.importutils.importinfo",
            "FromImport",
        )
        from_import = from_import_factory(module_name, level, list(names_and_aliases))
        if not isinstance(from_import, p.Infra.RopeFromImport):
            msg = "rope FromImport does not satisfy p.Infra.RopeFromImport"
            raise TypeError(msg)
        return from_import

    @classmethod
    def normal_import(
        cls,
        names_and_aliases: Sequence[tuple[str, str | None]],
    ) -> p.Infra.RopeNormalImport:
        """Build Rope's native plain ``import`` record.

        Returns:
            The native ``NormalImport`` for the given names.

        Raises:
            TypeError: If Rope's record does not satisfy its protocol.

        """
        normal_import = cls.runtime_callable(
            "rope.refactor.importutils.importinfo",
            "NormalImport",
        )(list(names_and_aliases))
        if not isinstance(normal_import, p.Infra.RopeNormalImport):
            msg = "rope NormalImport does not satisfy p.Infra.RopeNormalImport"
            raise TypeError(msg)
        return normal_import

    @classmethod
    def import_statement(
        cls,
        import_info: p.Infra.RopeImportInfo,
        start_line: int,
        end_line: int,
        source: str,
    ) -> p.Infra.RopeImportStatement:
        """Construct a native statement from an authenticated Rope AST span.

        Returns:
            The native import statement with its original source coordinates.

        Raises:
            TypeError: If Rope returns a record outside its statement contract.

        """
        statement = cls.runtime_callable(
            "rope.refactor.importutils.importinfo", "ImportStatement"
        )(import_info, start_line, end_line, source)
        if not isinstance(statement, p.Infra.RopeImportStatement):
            msg = "rope ImportStatement does not satisfy p.Infra.RopeImportStatement"
            raise TypeError(msg)
        return statement

    @classmethod
    def native_class(
        cls,
        native: p.Infra.NativeClassMetadata,
    ) -> p.Infra.RopePyObject:
        """Wrap an observed native class without requiring a module export.

        Returns:
            Rope's class object retaining the exact native identity.

        Raises:
            TypeError: If the input is not a class or Rope changes its identity.

        """
        if not isinstance(native, type):
            msg = "Rope native class input is not a class"
            raise TypeError(msg)
        wrapped = cls.runtime_callable("rope.base.builtins", "BuiltinClass")(
            native,
            {},
        )
        if not FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(wrapped):
            msg = "Rope native class factory did not return a class"
            raise TypeError(msg)
        if (
            not isinstance(wrapped, p.Infra.RopeBuiltinClass)
            or wrapped.builtin is not native
        ):
            msg = "Rope native class factory did not preserve native identity"
            raise TypeError(msg)
        return wrapped

    @classmethod
    def native_class_primary_base(
        cls,
        native: p.Infra.NativeClassMetadata,
    ) -> p.Infra.RopePyObject:
        """Resolve the native type descriptor, not an inherited class member.

        Returns:
            Rope's wrapper retaining the observed primary base identity.

        Raises:
            TypeError: If the primary base is None rather than a class.

        """
        base = native.__base__
        if base is None:
            msg = "Rope native primary base is not a class"
            raise TypeError(msg)
        return cls.native_class(base)

    @classmethod
    def snapshot_project(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
    ) -> p.Infra.RopeProject:
        """Open a Rope view of the live tree with proposed sources overlaid.

        ``sources`` are authoritative; ``declared_files`` contribute only the
        paths ``sources`` does not name.

        Returns:
            The overlaid project; the caller owns closing it.

        Raises:
            ValueError: If a proposed source escapes the project.

        """
        root = Path(project.root.real_path).resolve()
        declared = {plan.path.resolve(): plan for plan in declared_files}
        for path, source in sources.items():
            resolved = path.resolve()
            content = source.encode("utf-8")
            declared.pop(resolved, None)
            before = project.source_state(resolved, required=False)
            if before.content == content:
                continue
            if not resolved.is_relative_to(root):
                msg = f"Rope proposed source is outside its project: {path}"
                raise ValueError(msg)
            declared[resolved] = m.Infra.CodegenFilePlan(
                project=root,
                path=resolved,
                before=before,
                desired_content=content,
                desired_mode=(
                    before.mode
                    if before.mode is not None
                    else config.Infra.codegen.modes.file_default
                ),
            )
        return cls.planned_project(
            project,
            election=cls.native_election(project),
            declared_files=tuple(declared.values()),
        )

    @classmethod
    def planned_project(
        cls,
        live: p.Infra.RopeProject,
        *,
        election: p.Infra.RopeProjectElection,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
        observations: tuple[p.Cli.AtomicFileState, ...] | None = None,
        additional_source_folders: tuple[str, ...] = (),
    ) -> p.Infra.RopeProject:
        """Open the overlay owner with captured reads and declared file effects.

        Returns:
            The overlaid project admitted at its project contract; the caller
            owns closing it.

        Raises:
            TypeError: If the Rope project owner violates its contract.

        """
        owner = cls.runtime_type(
            "flext_infra._utilities._rope.project",
            "FlextInfraRopeProject",
        )
        factory = getattr(owner, "from_atomic_reads", None)
        if not callable(factory):
            msg = "Rope project owner does not expose overlay construction"
            raise TypeError(msg)
        snapshot = factory(
            live,
            election=election,
            declared_files=declared_files,
            observations=observations,
            additional_source_folders=additional_source_folders,
        )
        if not isinstance(snapshot, p.Infra.RopeProject):
            msg = "Rope snapshot does not satisfy its project contract"
            raise TypeError(msg)
        return snapshot

    @classmethod
    def runtime_find_occurrences(
        cls,
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        offset: int,
        *,
        resources: Sequence[p.Infra.RopeResource] | None,
        options: p.Infra.RopeOccurrenceOptions | None = None,
    ) -> Sequence[p.Infra.RopeLocation]:
        """Find every use of the name at a source offset.

        Returns:
            The native locations.

        Raises:
            TypeError: If the native result lacks the declared contract.

        """
        policy = options or m.Infra.RopeOccurrenceOptions()
        finder = cls.runtime_callable("rope.contrib.findit", "find_occurrences")
        raw_locations = finder(
            rope_project,
            resource,
            offset,
            resources=resources,
            in_hierarchy=policy.in_hierarchy,
            unsure=policy.unsure,
        )
        if not isinstance(raw_locations, p.Infra.RopeRuntimeSequence):
            msg = "rope find_occurrences returned non-sequence locations"
            raise TypeError(msg)
        locations: MutableSequence[p.Infra.RopeLocation] = []
        for location in raw_locations:
            if not isinstance(location, p.Infra.RopeLocation):
                msg = "rope find_occurrences returned an invalid location"
                raise TypeError(msg)
            locations.append(location)
        return tuple(locations)


__all__: list[str] = ["FlextInfraUtilitiesRopeRuntimeModuleQueries"]
