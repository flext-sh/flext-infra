"""Native constant declaration providers, independent of consumer orchestration.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import (
    Generator,
    Iterator,
    Mapping,
    MutableMapping,
    MutableSequence,
)
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import ClassVar

from flext_infra import c, e, p, t
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAnalysis,
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeStructure,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesDeclarationPayload,
)


class FlextInfraUtilitiesSemanticConstantSources:
    """Prove constant providers through native source and declaration identities."""

    _literal_patterns: ClassVar[
        ContextVar[
            MutableMapping[tuple[int, str, bool], tuple[tuple[str, str], ...]] | None
        ]
    ] = ContextVar("flext_infra_literal_constant_patterns", default=None)

    @classmethod
    @contextmanager
    def literal_pattern_context(cls) -> Generator[None]:
        """Elect literal constant patterns once per immutable census pass.

        Constant declaration modules are never rewritten inside one pass, so a
        publication's patterns hold for every consumer of that pass.

        Yields:
            A context whose elected patterns cannot escape to another epoch.

        """
        if cls._literal_patterns.get() is not None:
            yield
            return
        token = cls._literal_patterns.set({})
        try:
            yield
        finally:
            cls._literal_patterns.reset(token)

    @classmethod
    def _constant_derives_from(
        cls,
        project: p.Infra.RopeProject,
        candidate: p.Infra.RopePyName,
        qualified: str,
    ) -> bool:
        """Resolve a member's declaring ancestry through native class identity.

        Returns:
            Whether the native declaring class has the requested ancestor.

        Raises:
            TypeError: The declaration has no native source module.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        binding = cls._constant_terminal(project, candidate, "enum member")
        module, line = binding.get_definition_location()
        if module is None or line is None:
            return False
        module = module.get_module()
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module):
            message = "Constant declarations require a native source module"
            raise TypeError(message)
        owner = runtime.scope_at(module, module.lines.get_line_start(line)).pyobject
        return runtime.qualified_name(project, qualified).get_object() in (
            FlextInfraUtilitiesDeclarationPayload.class_ancestry(owner)
        )

    @classmethod
    def _constant_declaration_bindings(
        cls,
        project: p.Infra.RopeProject,
        public: Mapping[str, p.Infra.RopePyName],
    ) -> Mapping[
        Path,
        tuple[p.Infra.RopePyModule, list[tuple[p.Infra.RopePyName, int]]],
    ]:
        """Group unique assignments by their native module and definition line.

        Returns:
            Native modules with their unique assignment bindings and lines.

        Raises:
            TypeError: A declaration has no native source module.

        """
        declarations: MutableMapping[
            Path,
            tuple[
                p.Infra.RopePyModule,
                list[tuple[p.Infra.RopePyName, int]],
            ],
        ] = {}
        for reference, candidate in public.items():
            binding = cls._constant_terminal(project, candidate, reference)
            if (
                not FlextInfraUtilitiesRopeRuntimeTypes.assigned_name(binding)
                or len(binding.assignments) != 1
            ):
                continue
            module, line = binding.get_definition_location()
            if module is None or line is None:
                continue
            module = module.get_module()
            if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module):
                message = "Constant bindings require a native source module"
                raise TypeError(message)
            resource = module.get_resource()
            if resource is None:
                continue
            declarations.setdefault(Path(resource.real_path), (module, []))[1].append((
                binding,
                line,
            ))
        return declarations

    @classmethod
    def _binding_statement_matches(
        cls,
        module: p.Infra.RopeParsedModule,
        statement: p.Infra.LogicalStatement,
        binding: p.Infra.RopePyName,
        line: int,
    ) -> bool:
        """Match class assignment targets by native identity and definition line.

        Returns:
            Whether the statement declares the selected native binding.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        structure = FlextInfraUtilitiesRopeStructure
        if (
            statement.line != line
            or statement.enclosing_kind != c.Infra.RopeScopeKind.CLASS
            or statement.category
            not in {
                c.Infra.StatementCategory.ASSIGN,
                c.Infra.StatementCategory.ANN_ASSIGN,
            }
        ):
            return False
        target = structure.target_name(statement)
        return bool(target) and runtime.same_name(
            binding,
            runtime.expression_name(
                runtime.scope_at(module, statement.start_offset), target
            ),
        )

    @classmethod
    def _pass_literal_constant_patterns(
        cls,
        project: p.Infra.RopeProject,
        public: Mapping[str, p.Infra.RopePyName],
        *,
        literal_type: str,
        frozen: bool,
    ) -> tuple[tuple[str, str], ...]:
        """Reuse the pass's elected patterns for one publication mapping.

        Returns:
            Literal source expressions and their unique public references.

        """
        elected = cls._literal_patterns.get()
        if elected is None:
            return cls._literal_constant_patterns(
                project, public, literal_type=literal_type, frozen=frozen
            )
        key = (id(public), literal_type, frozen)
        patterns = elected.get(key)
        if patterns is None:
            patterns = cls._literal_constant_patterns(
                project, public, literal_type=literal_type, frozen=frozen
            )
            elected[key] = patterns
        return patterns

    @classmethod
    def _literal_constant_patterns(
        cls,
        project: p.Infra.RopeProject,
        public: Mapping[str, p.Infra.RopePyName],
        *,
        literal_type: str = "__builtin__.str",
        frozen: bool = False,
    ) -> tuple[tuple[str, str], ...]:
        """Prove exact literal boundaries, decimal tokens and native constructors.

        Returns:
            Literal source expressions and their unique public references.

        """
        found: list[tuple[str, str]] = []
        owners: MutableMapping[p.Infra.RopePyName, str | None] = {}
        located = cls._constant_definition_index(public)
        declarations = cls._constant_declaration_bindings(project, public)
        for path, (module, bindings) in declarations.items():
            assigned = tuple(
                cls._literal_assignments(module, literal_type, frozen=frozen)
            )
            statements = FlextInfraUtilitiesRopeStructure.logical_statements(
                module.source_code
            )
            for binding, line in bindings:
                for statement in statements:
                    if not cls._binding_statement_matches(
                        module, statement, binding, line
                    ):
                        continue
                    for (first, last), literal in assigned:
                        if (
                            first < statement.start_offset
                            or last > statement.end_offset
                        ):
                            continue
                        canonical = cls._elected_constant_reference(
                            owners, located, public, binding, path
                        )
                        if canonical is not None:
                            found.append((literal, canonical))
        return tuple(found)

    @staticmethod
    def _literal_assignments(
        module: p.Infra.RopePyModule, literal_type: str, *, frozen: bool
    ) -> Iterator[tuple[tuple[int, int], str]]:
        """Find assignments whose complete value Rope proves is a literal.

        Yields:
            Assignment spans and the corresponding membership or scalar pattern.

        """
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        source = module.source_code
        strings = [
            (start, end)
            for start, end, metadata in refactors.ignored_regions(source)
            if metadata.get("prefix") is not None
            and not set((metadata.get("prefix") or "").lower()).intersection("fb")
        ]
        string_set = frozen and literal_type == c.Infra.ROPE_BUILTIN_STR_TYPE
        arguments = {} if string_set else {"literal": f"type={literal_type}"}
        shape = "${literal}"
        if frozen:
            arguments["frozen"] = "name=__builtin__.frozenset"
            shape = "${frozen}(${literal})" if string_set else "${frozen}({${literal}})"
        finder = refactors.semantic_finder(module, arguments=arguments)
        for target in ("${target}", "${target}: ${annotation}"):
            for match in finder.get_matches(f"{target} = {shape}", arguments):
                start, end = match.get_capture_region("literal")
                literal = source[start:end]
                if string_set:
                    members = [
                        source[a:b] for a, b in strings if start <= a and b <= end
                    ]
                    literal = ", ".join(members)
                    if not members or (start, end) not in refactors.semantic_regions(
                        module, f"{{{literal}}}", arguments={}, start=start, end=end
                    ):
                        continue
                elif literal_type == c.Infra.ROPE_BUILTIN_STR_TYPE:
                    if (start, end) not in strings:
                        continue
                elif not literal.isdecimal():
                    continue
                yield (
                    match.get_region(),
                    f"{{{literal}}}" if frozen else literal,
                )

    @classmethod
    def _constant_terminal(
        cls,
        project: p.Infra.RopeProject,
        binding: p.Infra.RopePyName,
        qualified: str,
    ) -> p.Infra.RopePyName:
        """Prove import provenance, rejecting cycles, ambiguity and missing targets.

        Returns:
            The native declaration at the end of the import chain.

        Raises:
            ValueError: Import provenance is cyclic, ambiguous or unresolved.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        visited: set[tuple[Path, str]] = set()
        while isinstance(binding, p.Infra.RopeImportedName):
            resource = runtime.imported_module_resource(project, binding)
            path = Path(resource.real_path).resolve()
            key = path, binding.imported_name
            if key in visited:
                message = f"cyclic constant import chain: {qualified}"
                raise ValueError(message)
            visited.add(key)
            module = cls._constant_import_module(project, resource, qualified)
            imports = runtime.module_imports_for_pymodule(project, module)
            declarations = sum(
                alias == binding.imported_name
                or (alias is None and name == binding.imported_name)
                for statement in imports.imports
                for name, alias in statement.import_info.names_and_aliases
            )
            if declarations > 1:
                message = f"ambiguous constant import chain: {qualified}"
                raise ValueError(message)
            # A generated initializer is a projection: follow its own route.
            declared = module.get_resource()
            if (
                binding.imported_name == "c"
                and declared is not None
                and declared.name == c.Infra.INIT_PY
                and module.source_code.startswith(c.Infra.AUTOGEN_MARKER)
            ):
                module = cls._generated_route_module(
                    project, module, binding.imported_name, qualified
                )
            terminal = module.get_attributes().get(binding.imported_name)
            if terminal is None:
                message = f"unresolved constant import chain: {qualified}"
                raise ValueError(message)
            binding = terminal
        return binding

    @classmethod
    def _generated_route_module(
        cls,
        project: p.Infra.RopeProject,
        initializer: p.Infra.RopePyModule,
        name: str,
        qualified: str,
    ) -> p.Infra.RopePyModule:
        """Follow a generated initializer's own lazy route for one name.

        A generated initializer is a projection, never an owner: the module
        it routes ``name`` to (absolute, or relative to its package) is
        resolved exactly as an import of that module would be, with no sibling
        module assumed.

        Returns:
            The native source module the initializer routes ``name`` to.

        Raises:
            ValueError: The generated initializer has no source resource.
            e.ValidationError: The route does not reach one module; its
                context names the generated initializer.

        """
        owner = initializer.get_resource()
        if owner is None:
            message = f"generated initializer has no source: {qualified}"
            raise ValueError(message)
        targets, _references = (
            FlextInfraUtilitiesRopeAnalysis.lazy_import_mapping_source(
                initializer.source_code
            )
        )
        routes = tuple(target for target, names in targets if name in names)
        resource: p.Infra.RopeResource | None = None
        if len(routes) == 1:
            target = routes[0].lstrip(".")
            level = len(routes[0]) - len(target)
            resource = (
                project.find_module(target, owner.parent)
                if level == 0
                else project.find_relative_module(target, owner.parent, level)
            )
        if resource is None:
            message = (
                f"generated initializer routes {name} to no declaring module: "
                f"{qualified} via {routes}"
            )
            raise e.ValidationError(
                message, context={c.Infra.MOD_FAILURE_MODULE_KEY: owner.real_path}
            )
        return cls._constant_import_module(project, resource, qualified)

    @staticmethod
    def _constant_import_module(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        qualified: str,
    ) -> p.Infra.RopePyModule:
        """Inspect package declarations natively without evaluating their targets.

        Returns:
            The native source module declaring the import's bindings.

        Raises:
            TypeError: A package has no native folder resource.
            ValueError: A package has no source initializer.

        """
        if resource.is_folder():
            if not isinstance(resource, p.Infra.RopeRoot):
                message = f"constant import has no package resource: {qualified}"
                raise TypeError(message)
            if not resource.has_child(c.Infra.INIT_PY):
                message = f"constant import has no package declarations: {qualified}"
                raise ValueError(message)
            resource = resource.get_child(c.Infra.INIT_PY)
        return FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                resource, qualified
            ),
        )

    @classmethod
    def _elected_constant_reference(
        cls,
        owners: MutableMapping[p.Infra.RopePyName, str | None],
        located: Mapping[
            tuple[p.Infra.RopeParsedModule | None, int | None],
            Mapping[str, p.Infra.RopePyName],
        ],
        paths: Mapping[str, p.Infra.RopePyName],
        binding: p.Infra.RopePyName,
        path: Path,
    ) -> str | None:
        """Elect a binding's public owner once for every literal it declares.

        Returns:
            The unique published reference, or no constant publication.

        """
        if binding not in owners:
            owners[binding] = cls._constant_reference(
                paths, binding, path, located=located
            )
        return owners[binding]

    @staticmethod
    def _constant_definition_index(
        paths: Mapping[str, p.Infra.RopePyName],
    ) -> Mapping[
        tuple[p.Infra.RopeParsedModule | None, int | None],
        Mapping[str, p.Infra.RopePyName],
    ]:
        """Group published names by where Rope says each one is defined.

        Two names Rope identifies as one share a definition location, so a
        binding that is not a class is compared only with its own group.

        Returns:
            Published references by definition location, in publication order.

        """
        located: dict[
            tuple[p.Infra.RopeParsedModule | None, int | None],
            dict[str, p.Infra.RopePyName],
        ] = {}
        for reference, candidate in paths.items():
            located.setdefault(candidate.get_definition_location(), {})[reference] = (
                candidate
            )
        return located

    @classmethod
    def _constant_reference(
        cls,
        paths: Mapping[str, p.Infra.RopePyName],
        binding: p.Infra.RopePyName,
        path: Path,
        *,
        located: Mapping[
            tuple[p.Infra.RopeParsedModule | None, int | None],
            Mapping[str, p.Infra.RopePyName],
        ]
        | None = None,
    ) -> str | None:
        """Elect a unique published identity or proven class ancestry owner.

        Returns:
            The unique published reference, or no constant publication.

        Raises:
            ValueError: Several published owners have the same native identity.

        """
        # A class may also be owned through ancestry, which no location proves.
        candidates = (
            paths
            if located is None
            or FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(binding.get_object())
            else located.get(binding.get_definition_location(), {})
        )
        references = tuple(
            reference
            for reference, candidate in candidates.items()
            if cls._constant_owner_binding(candidate, binding)
        )
        if not references:
            return None
        references = cls._constant_declaring_references(paths, references)
        if len(references) != 1:
            message = f"constant has ambiguous public owners in {path}: {references}"
            raise ValueError(message)
        return references[0]

    @classmethod
    def _constant_declaring_references(
        cls,
        paths: Mapping[str, p.Infra.RopePyName],
        references: t.StrTuple,
    ) -> t.StrTuple:
        """Drop publications a namespace only inherits from another candidate.

        A namespace class that extends another candidate's namespace (for
        example ``c.Tests`` composing ``c.Cli``) re-exposes that owner's
        members; the extended namespace is the declaring owner. Unrelated
        namespaces stay candidates, so a genuine ambiguity still fails.

        Returns:
            The references that inherit nothing from another candidate.

        """
        return tuple(
            reference
            for reference in references
            if not any(
                cls._constant_reference_inherited(paths, reference, other)
                for other in references
            )
        )

    @staticmethod
    def _constant_reference_inherited(
        paths: Mapping[str, p.Infra.RopePyName], reference: str, other: str
    ) -> bool:
        """Compare the innermost distinct classes on the paths of two references.

        A member of a nested class reaches both through the same class, so the
        namespaces that differ are further out.

        Returns:
            Whether ``reference`` is reached by extending the owner of ``other``.

        """
        while reference in paths and other in paths:
            inheriting = paths[reference].get_object()
            declaring = paths[other].get_object()
            if (
                inheriting is not declaring
                and FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(inheriting)
            ):
                ancestry = FlextInfraUtilitiesDeclarationPayload.class_ancestry(
                    inheriting
                )
                return declaring in ancestry
            reference = reference.rpartition(".")[0]
            other = other.rpartition(".")[0]
        return False

    @classmethod
    def _constant_public_paths(
        cls,
        project: p.Infra.RopeProject,
        package: str,
        *,
        local_namespaces_only: bool = False,
    ) -> Mapping[str, p.Infra.RopePyName]:
        """Enumerate native public facade members without importing the target.

        Retirement can only elect namespaces defined in the facade's module.
        Consumer resolution also needs inherited namespaces.

        Returns:
            Public reference paths bound to their native declaration identities.

        """
        module_name = f"{package}.{Path(c.Infra.CONSTANTS_PY).stem}"
        if project.find_module(module_name) is None:
            return {}
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
            project.get_module(module_name)
        )
        facade = module.get_attributes().get("c")
        if facade is None:
            return {}
        root = facade.get_object()
        found: MutableMapping[str, p.Infra.RopePyName] = {"c": facade}
        pending: MutableSequence[
            tuple[str, p.Infra.RopePyObject, tuple[p.Infra.RopePyObject, ...]]
        ] = [("c", root, ())]
        while pending:
            prefix, owner, ancestors = pending.pop()
            if owner in ancestors:
                continue
            if not FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(owner):
                continue
            if not isinstance(owner, p.Infra.RopeClassObject):
                continue
            for reference, binding, value in cls._constant_public_members(
                prefix, owner
            ):
                if (
                    local_namespaces_only
                    and owner is root
                    and value.get_module() is not root.get_module()
                ):
                    continue
                found[reference] = binding
                if FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(value):
                    pending.append((reference, value, (*ancestors, owner)))
        return found

    @staticmethod
    def _constant_public_members(
        prefix: str,
        owner: p.Infra.RopeClassObject,
    ) -> Iterator[tuple[str, p.Infra.RopePyName, p.Infra.RopePyObject]]:
        """Yield a namespace's public members without its inherited parts.

        A base class is the internal part the composition extends, never a
        composed public member, so its name is not a second owner path.

        Yields:
            The public reference, its binding and its native object.

        """
        bases = tuple(owner.get_mro())
        for name, binding in owner.get_attributes().items():
            if name.startswith("_"):
                continue
            value = binding.get_object()
            if value in bases:
                continue
            yield f"{prefix}.{name}", binding, value

    @classmethod
    def _constant_member_chains(
        cls, source: str, tree: ast.AST, name: str
    ) -> Mapping[int, t.StrTuple]:
        """Collect the members each read of ``name`` consumes, however it is laid out.

        A quoted expression is read in its own tree, at its place in the source.

        Returns:
            The attribute chain of every read, by the read's source offset.

        """
        parents = FlextInfraUtilitiesRopeAnalysis.ast_parent_map(tree)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        chains: dict[int, t.StrTuple] = {}
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and name in node.value
            ):
                literal = ast.get_source_segment(source, node) or ""
                inside = literal.find(node.value)
                if inside < 0:
                    continue
                try:
                    quoted = ast.parse(node.value, mode="eval")
                except SyntaxError:
                    continue
                begin = runtime.source_offset(source, node) + inside
                nested = cls._constant_member_chains(node.value, quoted, name)
                chains.update({begin + at: read for at, read in nested.items()})
            if not isinstance(node, ast.Name) or node.id != name:
                continue
            members: list[str] = []
            parent = parents.get(id(node))
            while isinstance(parent, ast.Attribute):
                members.append(parent.attr)
                parent = parents.get(id(parent))
            chains[runtime.source_offset(source, node)] = tuple(members)
        return chains

    @staticmethod
    def _constant_member_preserved(
        owner: p.Infra.RopePyName, binding: p.Infra.RopePyName, members: t.StrTuple
    ) -> bool:
        """Compare the declaration one member chain reaches from two classes.

        An owner proven by ancestry may redefine what it inherits. What follows
        a constant is read from its value, so the comparison ends there.

        Returns:
            Whether the chain reaches one declaration from both.

        """
        for member in members:
            declared, elected = binding.get_object(), owner.get_object()
            if not isinstance(declared, p.Infra.RopeClassObject):
                break
            if not isinstance(elected, p.Infra.RopeClassObject):
                return False
            source = declared.get_attributes().get(member)
            target = elected.get_attributes().get(member)
            if source is None or target is None:
                return declared is elected
            binding, owner = source, target
        return FlextInfraUtilitiesRopeRuntimeModules.same_name(owner, binding)

    @staticmethod
    def _constant_owner_binding(
        candidate: p.Infra.RopePyName, binding: p.Infra.RopePyName
    ) -> bool:
        """Prove a published identity or a native class ancestry owner.

        Returns:
            Whether publication directly names or inherits the native owner.

        """
        return FlextInfraUtilitiesRopeRuntimeModules.same_name(candidate, binding) or (
            FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(binding.get_object())
            and binding.get_object()
            in FlextInfraUtilitiesDeclarationPayload.class_ancestry(
                candidate.get_object()
            )
        )


__all__: list[str] = ["FlextInfraUtilitiesSemanticConstantSources"]
