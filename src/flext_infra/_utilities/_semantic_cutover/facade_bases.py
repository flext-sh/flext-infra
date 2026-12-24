"""Semantic facade-base cutover: extend the parent by its declared class name.

A facade module that imports its parent's short letter, subclasses it, and then
rebinds the same letter to the subclass binds that letter twice. Type checkers
then read the letter as a variable, so every ``m.X`` annotation reached through
the facade resolves to Unknown. An annotated rebind (``m: type[X] = X``) has the
same effect. This phase extends the class the parent declares for the letter in
its own ``__all__`` and keeps the letter a plain alias of the facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Mapping, MutableMapping, Sequence
from functools import lru_cache, partial
from pathlib import Path
from symtable import symtable
from typing import TYPE_CHECKING, override

import libcst as cst
from libcst.codemod import CodemodContext
from libcst.codemod.visitors import AddImportsVisitor, RemoveImportsVisitor
from libcst.metadata import (
    Assignment,
    GlobalScope,
    MetadataWrapper,
    QualifiedNameProvider,
    QualifiedNameSource,
    Scope,
    ScopeProvider,
)

from flext_infra import FlextInfraSyntaxTree, c, config, e, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesImportLaw,
    FlextInfraUtilitiesPrivateImportFacades,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeSourceBasesRuntime,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticCutoverFacadeBaseCst,
)

if TYPE_CHECKING:
    from collections.abc import Callable


class FlextInfraUtilitiesSemanticCutoverFacadeBases(
    FlextInfraUtilitiesSemanticCutoverFacadeBaseCst,
):
    """Rewire a facade that extends its parent's letter to the declared class."""

    class _BehaviorReferences(cst.CSTTransformer):
        """Rebind only proven imported member identities, preserving shadowing."""

        METADATA_DEPENDENCIES = (QualifiedNameProvider, ScopeProvider)

        def __init__(
            self,
            resolve_reference: Callable[[str], tuple[str, str, str] | None],
            equivalent_receiver: Callable[[str, tuple[str, str, str]], bool],
            context: CodemodContext,
            path: Path,
        ) -> None:
            self.resolve_reference = resolve_reference
            self.equivalent_receiver = equivalent_receiver
            self.context = context
            self.path = path
            self.destinations: MutableMapping[str, str] = {}

        @override
        def leave_Attribute(
            self,
            original_node: t.Infra.SyntaxTree.Attribute,
            updated_node: t.Infra.SyntaxTree.Attribute,
        ) -> t.Infra.SyntaxTree.BaseExpression:
            names = self.get_metadata(QualifiedNameProvider, original_node, None)
            if names is None:
                return updated_node
            targets = {
                self.resolve_reference(name.name)
                if name.source is QualifiedNameSource.IMPORT
                else None
                for name in names
            }
            if not targets or targets == {None}:
                return updated_node
            if len(targets) != 1 or (target := targets.pop()) is None:
                msg = "behavior reference has ambiguous imported identity"
                raise e.ValidationError(
                    msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(self.path)}
                )
            scope = self.get_metadata(ScopeProvider, original_node)
            if not isinstance(scope, Scope):
                msg = "behavior reference has no lexical scope"
                raise TypeError(msg)
            target = self._scoped_target(original_node, scope, target)
            module, receiver, member = target
            module_import = "." in receiver
            bound_name = receiver.split(".")[0]
            imported_identity = module if module_import else f"{module}.{receiver}"
            assignments = scope[bound_name]
            for assignment in assignments:
                qualified = assignment.get_qualified_names_for(bound_name)
                own_class = (
                    module == self.context.full_module_name
                    and isinstance(assignment, Assignment)
                    and isinstance(assignment.node, FlextInfraSyntaxTree.nodes.ClassDef)
                    and assignment.node.name.value == receiver
                )
                if not own_class and (
                    not qualified
                    or any(
                        name.source is not QualifiedNameSource.IMPORT
                        or (
                            name.name != imported_identity
                            and not self.equivalent_receiver(name.name, target)
                        )
                        for name in qualified
                    )
                ):
                    msg = f"relocated behavior receiver is shadowed: {receiver}"
                    raise e.ValidationError(
                        msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(self.path)}
                    )
            if module != self.context.full_module_name and not assignments:
                self._reserve_destination(bound_name, imported_identity)
                AddImportsVisitor.add_needed_import(
                    self.context, module, None if module_import else receiver
                )
            return cst.Attribute(cst.parse_expression(receiver), cst.Name(member))

        @staticmethod
        def _scoped_target(
            node: t.Infra.SyntaxTree.Attribute,
            scope: Scope,
            target: tuple[str, str, str],
        ) -> tuple[str, str, str]:
            """Qualify missing utility imports originating in local scopes.

            Returns:
                A distinct public module receiver, or the existing target.

            """
            module, receiver, member = target
            if (
                receiver != c.Infra.FacadeFamily.U
                or not isinstance(node.value, FlextInfraSyntaxTree.nodes.Name)
                or scope[receiver]
            ):
                return target
            assignments = scope[node.value.value]
            if assignments and all(
                not isinstance(assignment.scope, GlobalScope)
                for assignment in assignments
            ):
                return module, f"{module}.{receiver}", member
            return target

        def _reserve_destination(self, bound_name: str, identity: str) -> None:
            """Reserve module-global imports across all lexical consumer scopes.

            Raises:
                e.ValidationError: If pending imports would bind different owners
                    to one name; its context names this module.

            """
            if (
                bound_name in self.destinations
                and self.destinations[bound_name] != identity
            ):
                msg = f"conflicting relocated behavior import destination: {bound_name}"
                raise e.ValidationError(
                    msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(self.path)}
                )
            self.destinations[bound_name] = identity

    @classmethod
    def _behavior_lineage(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        module: str,
        receiver: str,
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[tuple[str, str], ...]:
        """Follow the imported facade's declared classes and base bindings.

        Returns:
            A tuple of pairs representing the lineage of the behavior, where each
            pair contains the module and class name.

        A ``ValueError`` fails on a cyclic or inconsistent facade inheritance
        identity, and a ``TypeError`` propagates from unsupported facade
        inheritance identities through ``_behavior_base_identity``.

        """
        resolved = cls._facade_declared_class(
            modules, module, receiver, frozenset(), project=project
        )
        if resolved is None:
            return ()
        return cls._class_identity_lineage(modules, resolved, project=project)

    @classmethod
    def _class_identity_lineage(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        identity: tuple[str, str],
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[tuple[str, str], ...]:
        """Linearize one declared class identity through its proven bases.

        Returns:
            The C3 lineage of module and class name pairs, starting at it.

        A ``ValueError`` fails on a cyclic, undeclared, or inconsistent facade
        inheritance identity, and a ``TypeError`` propagates from unsupported
        facade inheritance identities through ``_behavior_base_identity``.

        """
        cache: MutableMapping[tuple[str, str], tuple[tuple[str, str], ...]] = {}

        def linearize(
            current: tuple[str, str],
            visiting: frozenset[tuple[str, str]],
        ) -> tuple[tuple[str, str], ...]:
            if current in visiting:
                msg = f"cyclic facade inheritance identity: {current}"
                raise ValueError(msg)
            if current in cache:
                return cache[current]
            owner_module, owner_name = current
            declaration = cls._declared_class_node(modules[owner_module][0], owner_name)
            if declaration is None:
                msg = f"facade inheritance identity has no declaration: {current}"
                raise ValueError(msg)
            bases: list[tuple[str, str]] = []
            for base in declaration.bases:
                expression = base.value if isinstance(base, ast.Subscript) else base
                inherited = cls._behavior_base_identity(
                    modules,
                    owner_module,
                    expression,
                    project=project,
                    before=declaration.lineno,
                )
                if inherited is not None:
                    bases.append(inherited)
            cache[current] = (
                current,
                *FlextInfraUtilitiesRopeSourceBasesRuntime.merge_class_lineages(
                    (
                        *(linearize(base, visiting | {current}) for base in bases),
                        tuple(bases),
                    ),
                    message=f"inconsistent facade inheritance identity: {current}",
                ),
            )
            return cache[current]

        return linearize(identity, frozenset())

    @classmethod
    def _facade_base_name_identity(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        module: str,
        name: str,
        *,
        project: p.Infra.RopeProject,
        before: int | None,
    ) -> tuple[str, str] | None:
        """Resolve a base name through the binding in force at its class statement.

        Returns:
            The declared base identity, or no source-backed class.

        """
        if before is not None:
            source, is_package = modules[module]
            package = module if is_package else module.rpartition(".")[0]
            target, declared = cls._facade_binding_state(
                source, module, name, package, before=before
            )
            if declared:
                return module, name
            if target is not None:
                return (
                    None
                    if ".".join(target) in modules
                    else cls._facade_declared_class(
                        modules, *target, frozenset(), project=project
                    )
                )
        return cls._facade_declared_class(
            modules, module, name, frozenset(), project=project
        )

    @classmethod
    def _behavior_base_identity(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        module: str,
        expression: ast.expr,
        *,
        project: p.Infra.RopeProject,
        before: int | None = None,
    ) -> tuple[str, str] | None:
        """Resolve a base's declared class, including imported-module attributes.

        ``before`` is the class statement's line: names resolve to the binding
        in force where the base expression is evaluated.

        Returns:
            The declared base identity, or no source-backed class.

        Raises:
            TypeError: If a base is not a supported proven binding.

        """
        if isinstance(expression, ast.Name):
            return cls._facade_base_name_identity(
                modules, module, expression.id, project=project, before=before
            )
        if isinstance(expression, ast.Attribute) and isinstance(
            expression.value, ast.Name
        ):
            source, is_package = modules[module]
            package = module if is_package else module.rpartition(".")[0]
            target, _declared = cls._facade_binding_state(
                source, module, expression.value.id, package, before=before
            )
            if target is not None and ".".join(target) in modules:
                return cls._facade_declared_class(
                    modules,
                    ".".join(target),
                    expression.attr,
                    frozenset(),
                    project=project,
                )
        if isinstance(expression, ast.Attribute):
            owner = (
                cls._facade_declared_class(
                    modules, module, expression.value.id, frozenset(), project=project
                )
                if isinstance(expression.value, ast.Name)
                else cls._behavior_base_identity(
                    modules, module, expression.value, project=project
                )
            )
            if owner is not None:
                # A class attribute resolves through the owner's own C3 lineage:
                # the nested class may be declared on an inherited base.
                for lineage_module, lineage_name in cls._class_identity_lineage(
                    modules, owner, project=project
                ):
                    nested = f"{lineage_name}.{expression.attr}"
                    if (
                        cls._declared_class_node(modules[lineage_module][0], nested)
                        is not None
                    ):
                        return lineage_module, nested
        msg = (
            "unsupported facade inheritance identity: "
            f"{module}.{ast.unparse(expression)}"
        )
        raise TypeError(msg)

    @staticmethod
    def _declared_class_node(source: str, qualified: str) -> ast.ClassDef | None:
        """Find a module class, or a class nested in one, by its dotted name.

        Returns:
            The declaration reached through each enclosing class body, if any.

        """
        body: Sequence[ast.stmt] = ast.parse(source).body
        declaration: ast.ClassDef | None = None
        for name in qualified.split("."):
            declaration = next(
                (
                    node
                    for node in body
                    if isinstance(node, ast.ClassDef) and node.name == name
                ),
                None,
            )
            if declaration is None:
                return None
            body = declaration.body
        return declaration

    @classmethod
    def behavior_source_modules(
        cls,
        sources: Mapping[Path, str],
    ) -> Mapping[str, tuple[str, bool]]:
        """Index the repository sources plus the contextual declared modules.

        Per-repository resolution law: only the supplied repository tree and
        its contextual (non-``src``) modules are indexed. Installed
        environments are never consulted, so no expansion pass can grow the
        inventory beyond this repository's own declarations.

        Returns:
            Live source modules needed for behavior ownership resolution.

        Raises:
            ValueError: If contextual packages declare the same module identity.

        """
        contextual: MutableMapping[str, tuple[str, bool]] = {}
        declared_at: MutableMapping[str, Path] = {}
        for path, source in sources.items():
            if c.Infra.DEFAULT_SRC_DIR in path.parts:
                continue
            package = path.parent
            while package / c.Infra.INIT_PY in sources:
                package = package.parent
            if package == path.parent:
                continue
            parts = path.relative_to(package).parts
            module = ".".join(
                parts[:-1] if path.name == c.Infra.INIT_PY else (*parts[:-1], path.stem)
            )
            if module in contextual:
                msg = (
                    f"ambiguous contextual behavior module identity: {module} "
                    f"({declared_at[module]} and {path})"
                )
                raise ValueError(msg)
            contextual[module] = (source, path.name == c.Infra.INIT_PY)
            declared_at[module] = path
        modules = FlextInfraUtilitiesPrivateImportFacades.source_modules(sources)
        modules.update(contextual)
        return modules

    @classmethod
    def behavior_utility_owners(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        utility_directory: str,
    ) -> tuple[
        Mapping[tuple[str, str], Sequence[tuple[str, str]]],
        frozenset[tuple[str, str, str, str]],
    ]:
        """Index exported utility methods and their contextual dispatch needs.

        Returns:
            Discovered method owners and methods requiring facade dispatch.

        """
        owners: MutableMapping[tuple[str, str], list[tuple[str, str]]] = {}
        contextual: set[tuple[str, str, str, str]] = set()
        for module, (source, _package) in modules.items():
            parts = module.split(".")
            if utility_directory not in parts:
                continue
            tree = ast.parse(source)
            exports = cls._public_export_names_from_tree(tree)
            for declaration in tree.body:
                if (
                    not isinstance(declaration, ast.ClassDef)
                    or declaration.name not in exports
                ):
                    continue
                for member in declaration.body:
                    if not isinstance(
                        member, c.Infra.AST_FUNCTION_TYPES
                    ) or member.name.startswith("_"):
                        continue
                    if cls._behavior_member_binding(declaration, member.name) is member:
                        owners.setdefault((parts[0], member.name), []).append((
                            module,
                            declaration.name,
                        ))
                        decorators = {
                            decorator.id
                            for decorator in member.decorator_list
                            if isinstance(decorator, ast.Name)
                        }
                        parameters = (*member.args.posonlyargs, *member.args.args)
                        if "staticmethod" not in decorators and (
                            "classmethod" not in decorators
                            or not parameters
                            or any(
                                isinstance(reference, ast.Name)
                                and reference.id == parameters[0].arg
                                for statement in member.body
                                for reference in ast.walk(statement)
                            )
                        ):
                            contextual.add((
                                parts[0],
                                module,
                                declaration.name,
                                member.name,
                            ))
        return owners, frozenset(contextual)

    @staticmethod
    def _public_export_names_from_tree(tree: ast.Module) -> Sequence[str]:
        """Return the explicit public ABI declared in one source tree.

        Returns:
            The names declared by the module's ``__all__``.

        """
        for statement in tree.body:
            if isinstance(statement, ast.Assign):
                targets = statement.targets
                value = statement.value
            elif isinstance(statement, ast.AnnAssign):
                targets = (statement.target,)
                value = statement.value
            else:
                continue
            if not any(
                isinstance(target, ast.Name) and target.id == c.Infra.DUNDER_ALL
                for target in targets
            ):
                continue
            declared = ast.literal_eval(value) if value is not None else ()
            if isinstance(declared, c.SEQUENCE_PAIR_TYPES):
                return tuple(str(item) for item in declared)
            return ()
        return ()

    @classmethod
    def _typing_behavior_lineage(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        module: str,
        receiver: str,
        typing_directory: str,
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[tuple[str, str], ...]:
        """Elect only a declared typing facade or its retired private binding.

        Returns:
            The elected typing lineage, or empty for an unrelated receiver.

        """
        package = module.split(".", 1)[0]
        declared = cls._facade_declared_class(
            modules, module, receiver, frozenset(), project=project
        )
        facade = cls._facade_declared_class(
            modules, package, c.Infra.FacadeFamily.T, frozenset(), project=project
        )
        retired = (
            typing_directory in module.split(".")
            and module not in modules
            and facade is not None
        )
        if retired or (declared is not None and declared == facade):
            return cls._behavior_lineage(
                modules,
                package if retired else module,
                c.Infra.FacadeFamily.T if retired else receiver,
                project=project,
            )
        return ()

    @classmethod
    def _behavior_member_declared(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        lineage: Sequence[tuple[str, str]],
        member: str,
        owners: Mapping[tuple[str, str], Sequence[tuple[str, str]]],
    ) -> bool:
        """Keep typing-owned bindings, never utility behavior inherited through t.

        Returns:
            Whether the effective binding remains outside the utility owners.

        """
        effective = cls._behavior_effective_declaration(modules, lineage, member)
        return effective is not None and effective not in owners.get(
            (effective[0].partition(".")[0], member), ()
        )

    @classmethod
    def _behavior_effective_declaration(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        lineage: Sequence[tuple[str, str]],
        member: str,
    ) -> tuple[str, str] | None:
        """Locate the first C3 class that binds a member, including non-method masks.

        Returns:
            The effective declaring class identity, or no declaration.

        Raises:
            ValueError: If a lineage identity has no class declaration.

        """
        for owner_module, class_name in lineage:
            declaration = cls._declared_class_node(modules[owner_module][0], class_name)
            if declaration is None:
                msg = (
                    "facade inheritance identity has no declaration: "
                    f"{owner_module}.{class_name}"
                )
                raise ValueError(msg)
            if cls._behavior_member_binding(declaration, member) is not None:
                return owner_module, class_name
        return None

    @classmethod
    def _behavior_member_binding(
        cls,
        declaration: ast.ClassDef,
        member: str,
    ) -> ast.stmt | None:
        """Follow class execution order without treating bare annotations as masks.

        Returns:
            The last statement that binds the member, or no class binding.

        """
        for node in reversed(declaration.body):
            if isinstance(node, c.Infra.AST_DEFINITION_TYPES):
                if node.name == member:
                    return node
            elif (
                isinstance(node, c.Infra.AST_ASSIGNMENT_TYPES)
                and node.value is not None
                and cls._assigns_name(node, member)
            ):
                return node
        return None

    @staticmethod
    def _behavior_import_roles(
        project: Path,
        path: Path,
        source: str,
    ) -> tuple[frozenset[tuple[str, str]], frozenset[tuple[str, str]]]:
        """Elect self utility and external declaration imports by their real layer.

        Returns:
            Exact imported identities for each permitted behavior rewrite.

        """
        namespace = FlextInfraUtilitiesImportLaw.import_namespace(project, path)
        if namespace is None:
            return frozenset(), frozenset()
        imports = frozenset(
            (node.module, alias.name)
            for node in ast.parse(source, filename=str(path)).body
            if isinstance(node, ast.ImportFrom) and node.module and not node.level
            for alias in node.names
            if alias.name == c.Infra.FacadeFamily.U
        )
        if any(
            isinstance(node, ast.Import)
            and any(alias.name == namespace[0].name for alias in node.names)
            for node in ast.parse(source, filename=str(path)).body
        ):
            imports |= {(namespace[0].name, c.Infra.FacadeFamily.U)}
        order = tuple(config.Infra.tooling.lazy_init.import_layer_order)
        layer = FlextInfraUtilitiesImportLaw.module_import_layer(namespace[1])
        if layer in {
            order.index(c.Infra.FacadeFamily.U),
            order.index(c.Infra.FacadeFamily.M),
        }:
            return (
                frozenset(
                    identity for identity in imports if identity[0] == namespace[0].name
                ),
                frozenset(
                    identity
                    for identity in imports
                    if layer == order.index(c.Infra.FacadeFamily.M)
                    and identity[0] != namespace[0].name
                ),
            )
        if layer <= order.index(c.Infra.FacadeFamily.M):
            return (
                frozenset(),
                frozenset(
                    identity for identity in imports if identity[0] != namespace[0].name
                ),
            )
        return frozenset(), frozenset()

    @classmethod
    def _plan_behavior_consumers(
        cls,
        sources: Mapping[Path, str],
        *,
        native_project: p.Infra.RopeProject,
        source_project: p.Infra.RopeProject,
        project_roots: tuple[Path, ...],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Resolve removed typing behavior to its unique declared utility owner.

        Internal consumers depend on the lower owner, never the utility facade
        that composes them. External consumers keep the public facade contract.
        Their owners are the governed repositories the workspace declares
        (ADR-024), not restricted to the producer selected for publication.
        No retired class or method-name registry participates in discovery.

        Returns:
            Immutable consumer edits, or failures for unresolved identities.

        Raises:
            e.ValidationError: If a consumer has no declared project owner.

        """
        owners: MutableMapping[Path, MutableMapping[Path, str]] = {}
        # The workspace already elected repository membership (ADR-024).
        # Its shared native anchor can be only the parent of independent roots.
        # Each consumer belongs to the deepest elected repository containing it.
        governed = sorted(
            project_roots,
            key=lambda root: len(root.parts),
            reverse=True,
        )
        for path, source in sources.items():
            resolved = path.resolve()
            owner = next(
                (root for root in governed if resolved.is_relative_to(root)), None
            )
            if owner is None:
                msg = f"behavior consumer project owner is unresolved: {path}"
                raise e.ValidationError(
                    msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
                )
            owners.setdefault(owner, {})[path] = source
        production = {
            path: source
            for path, source in sources.items()
            if c.Infra.DEFAULT_SRC_DIR in path.parts
        }
        edits: list[p.Infra.SemanticMigrationEdit] = []
        for project_root, owner_sources in owners.items():
            modules = cls.behavior_source_modules({**production, **owner_sources})
            with FlextInfraUtilitiesWorkspaceSnapshot.facade_source_project(
                Path(source_project.root.real_path),
                planned_sources={**production, **owner_sources},
                project_roots=project_roots,
                source_project=source_project,
            ) as (_bound_project, _captured):
                ownership = cls.behavior_utility_owners(
                    modules,
                    FlextInfraUtilitiesCodegenNamespace.facade_family_declared_by(
                        c.Infra.UTILITIES_PY
                    ).directory,
                )

            def rewrite(
                path: Path,
                source: str,
                project_root: Path = project_root,
                modules: Mapping[str, tuple[str, bool]] = modules,
                ownership: tuple[
                    Mapping[tuple[str, str], Sequence[tuple[str, str]]],
                    frozenset[tuple[str, str, str, str]],
                ] = ownership,
            ) -> t.Infra.TransformResult:
                utility_imports, declaration_imports = cls._behavior_import_roles(
                    project_root, path, source
                )
                return cls.rewrite_behavior_consumer(
                    m.Infra.SemanticBehaviorRewriteRequest(
                        path=path,
                        source=source,
                        modules=modules,
                        ownership=ownership,
                        utility_imports=utility_imports,
                        declaration_imports=declaration_imports,
                    ),
                    native_project=native_project,
                    source_project=source_project,
                )

            planned = cls._semantic_edits(cls._editable_sources(owner_sources), rewrite)
            if planned.failure:
                return planned
            edits.extend(planned.value)
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(tuple(edits))

    @classmethod
    def _behavior_reference_target(
        cls,
        qualified: str,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        lineage: Sequence[tuple[str, str]],
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[str, str, str] | None:
        """Elect a unique relocated method owner in inherited precedence order.

        Returns:
            The module, receiver and member, or no target when none is declared.

        Raises:
            e.ValidationError: If ownership is unreachable through the public
                utilities or requires internal facade dispatch; its context names
                the consumer module.

        """
        member = qualified.rpartition(".")[2]
        path, modules = request.path, request.modules
        owners, contextual = request.ownership
        if not any(
            owners.get((owner_module.partition(".")[0], member))
            for owner_module, _class in lineage
        ):
            return None
        public_lineage = cls._behavior_lineage(
            modules,
            qualified.partition(".")[0],
            c.Infra.FacadeFamily.U,
            project=project,
        )
        effective = cls._behavior_effective_declaration(modules, public_lineage, member)
        if effective is None or effective not in owners.get(
            (effective[0].partition(".")[0], member), ()
        ):
            msg = (
                "relocated behavior is not reachable through public utilities: "
                f"{qualified}"
            )
            raise e.ValidationError(
                msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
            )
        owner_module, owner_class = effective
        owner_package = owner_module.split(".", 1)[0]
        internal = owner_package in path.parts and c.Infra.DEFAULT_SRC_DIR in path.parts
        if (
            internal
            and (owner_package, owner_module, owner_class, member) in contextual
        ):
            msg = f"lower behavior owner requires facade dispatch: {qualified}"
            raise e.ValidationError(
                msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
            )
        return (
            owner_module if internal else qualified.partition(".")[0],
            owner_class if internal else c.Infra.FacadeFamily.U,
            member,
        )

    @classmethod
    def _equivalent_behavior_receiver(
        cls,
        binding: str,
        target: tuple[str, str, str],
        *,
        modules: Mapping[str, tuple[str, bool]],
        project: p.Infra.RopeProject,
    ) -> bool:
        """Prove lexical import equivalence through the effective method owner.

        Returns:
            Whether both receivers reach the identical utility declaration.

        """
        module, receiver, member = target
        expected = cls._behavior_effective_declaration(
            modules,
            cls._behavior_lineage(modules, module, receiver, project=project),
            member,
        )
        existing, _, existing_receiver = binding.rpartition(".")
        effective = cls._behavior_effective_declaration(
            modules,
            cls._behavior_lineage(
                modules, existing, existing_receiver, project=project
            ),
            member,
        )
        return expected is not None and effective == expected

    @classmethod
    def rewrite_behavior_consumer(
        cls,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        *,
        native_project: p.Infra.RopeProject,
        source_project: p.Infra.RopeProject,
    ) -> t.Infra.TransformResult:
        """Rebind proven imported behavior and compose its semantic import edits.

        A reference whose owner is undeclared, ambiguous or not published is
        refused with an ``e.ValidationError`` whose context names the consumer.

        Returns:
            The rewritten source and its changes, without publishing effects.

        """
        path = request.path
        source = request.source
        modules = request.modules
        ownership = request.ownership
        utility_imports = request.utility_imports
        declaration_imports = request.declaration_imports
        elected_imports = utility_imports | declaration_imports
        tree = ast.parse(source)
        identities = {
            (node.module, alias.name)
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module and not node.level
            for alias in node.names
        }
        identities.update(elected_imports)
        model_source = cls._is_model_behavior_source(path, source_project)
        obsolete: set[tuple[str, str]] = set()
        lineages: MutableMapping[tuple[str, str], tuple[tuple[str, str], ...]] = {
            identity: lineage
            for identity in identities
            if (
                lineage := (
                    cls._behavior_lineage(modules, *identity, project=native_project)
                    if identity in elected_imports
                    else cls._typing_consumer_lineage(
                        modules, identity, project=native_project
                    )
                )
            )
        }

        # Owner facts are immutable for this request; lexical checks still run
        # for every reference. A new source/candidate creates a fresh resolver.
        @lru_cache(maxsize=c.Infra.CONTENT_CACHE_MAXSIZE)
        def resolve(qualified: str) -> tuple[str, str, str] | None:
            own_import = next(
                (
                    identity
                    for identity in utility_imports
                    if qualified.startswith(".".join(identity) + ".")
                ),
                None,
            )
            if model_source and own_import is not None:
                target = cls._model_behavior_target(native_project, qualified, path)
                cls._record_obsolete_target(obsolete, own_import, target)
                return target
            imported = next(
                (
                    identity
                    for identity in lineages
                    if qualified.startswith(".".join(identity) + ".")
                    and qualified.removeprefix(".".join(identity) + ".").count(".") == 0
                ),
                None,
            )
            if imported is None:
                return None
            lineage = lineages[imported]
            if imported not in elected_imports and cls._behavior_member_declared(
                modules, lineage, qualified.rpartition(".")[2], ownership[0]
            ):
                return None
            if imported in elected_imports:
                member = qualified.rpartition(".")[2]
                effective = cls._behavior_effective_declaration(
                    modules, lineage, member
                )
                lower = cls._lower_behavior_targets(
                    request, effective, member, identities, project=native_project
                )
                cls._require_unambiguous_lower(lower, qualified, path)
                if lower:
                    obsolete.add(imported)
                    return lower[0]
                if imported in declaration_imports:
                    return None
            target = cls._behavior_reference_target(
                qualified, request, lineage, project=native_project
            )
            if target is None and imported in utility_imports:
                msg = (
                    f"self-facade callable owner is unresolved: {qualified} "
                    f"in {request.path}"
                )
                raise e.ValidationError(
                    msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(request.path)}
                )
            cls._record_obsolete_target(obsolete, imported, target)
            return target

        if not lineages and not (model_source and utility_imports):
            return cls._behavior_consumer_outcome(
                request, source, (), project=native_project
            )
        return cls._rewrite_behavior_references(
            request, tree, resolve, obsolete, project=native_project
        )

    @classmethod
    def _rewrite_behavior_references(
        cls,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        tree: ast.Module,
        resolve: Callable[[str], tuple[str, str, str] | None],
        obsolete: set[tuple[str, str]],
        *,
        project: p.Infra.RopeProject,
    ) -> t.Infra.TransformResult:
        """Rewrite resolved receivers and clean only the resulting obsolete imports.

        Returns:
            The checked concrete source and its actual behavior migration changes.

        """
        if not cls._behavior_reference_resolves(request, tree, resolve):
            return cls._behavior_consumer_outcome(
                request, request.source, (), project=project
            )
        module_name = cls._source_module_name(request.path)
        context = CodemodContext(full_module_name=module_name)
        updated = MetadataWrapper(cst.parse_module(request.source)).visit(
            cls._BehaviorReferences(
                resolve,
                partial(
                    cls._equivalent_behavior_receiver,
                    modules=request.modules,
                    project=project,
                ),
                context,
                request.path,
            )
        )
        if not obsolete:
            return cls._behavior_consumer_outcome(
                request, request.source, (), project=project
            )
        cls._remove_obsolete_behavior_imports(context, tree, obsolete)
        updated = AddImportsVisitor(context).transform_module(updated)
        updated = RemoveImportsVisitor(context).transform_module(updated)
        return cls._behavior_consumer_outcome(
            request,
            updated.code,
            ("rebound relocated behavior to declared utility owners",),
            project=project,
        )

    @classmethod
    def _behavior_reference_resolves(
        cls,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        tree: ast.Module,
        resolve: Callable[[str], tuple[str, str, str] | None],
    ) -> bool:
        """Decide whether any imported reference moves, before the scope rewrite.

        A name bound only by module-level imports has one identity at every read,
        so the syntax tree answers for it. A name bound in any other way needs the
        lexical scopes of the rewrite; ``symtable`` hides inlined comprehension
        targets, so the stored names of the tree complete it. A refused reference
        is visited too: the rewrite refuses the first one in source order.

        Returns:
            Whether the module has a reference the rewrite must visit.

        """
        imports: MutableMapping[str, set[str]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    imports.setdefault(alias.asname or root, set()).add(
                        alias.name if alias.asname else root
                    )
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                for alias in node.names:
                    imports.setdefault(alias.asname or alias.name, set()).add(
                        f"{node.module}.{alias.name}"
                    )
        top = symtable(request.source, str(request.path), "exec")
        rebound = {
            symbol.get_name() for symbol in top.get_symbols() if symbol.is_assigned()
        }
        scopes = list(top.get_children())
        while scopes:
            scope = scopes.pop()
            scopes.extend(scope.get_children())
            rebound.update(
                symbol.get_name() for symbol in scope.get_symbols() if symbol.is_local()
            )
        rebound.update(
            node.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load)
        )
        try:
            return any(
                local in rebound
                or any(
                    resolve(".".join((identity, *members))) is not None
                    for identity in imports[local]
                )
                for node in ast.walk(tree)
                if isinstance(node, ast.Attribute)
                for local, members in (cls._reference_chain(node),)
                if local in imports
            )
        except (ValueError, e.ValidationError):
            return True

    @staticmethod
    def _reference_chain(node: ast.Attribute) -> tuple[str, tuple[str, ...]]:
        """Read the root name of an attribute chain and its members in order.

        Returns:
            The root name, empty when the chain starts at no name, and the members.

        """
        members: list[str] = []
        current: ast.expr = node
        while not isinstance(current, ast.Name):
            match current:
                case ast.Attribute(value=value, attr=attr):
                    members.append(attr)
                    current = value
                case ast.Call(func=value) | ast.Subscript(value=value):
                    current = value
                case _:
                    return "", ()
        return current.id, tuple(reversed(members))

    @staticmethod
    def _is_model_behavior_source(
        path: Path, source_project: p.Infra.RopeProject
    ) -> bool:
        """Determine the consumer layer from its authenticated native project owner.

        Returns:
            Whether the source is declared in the configured model import layer.

        """
        project_root = FlextInfraUtilitiesProjectDiscovery.nearest_project_root(
            Path(source_project.root.real_path), path, source_project=source_project
        )
        located = (
            FlextInfraUtilitiesImportLaw.import_namespace(project_root, path)
            if project_root is not None
            else None
        )
        return located is not None and (
            FlextInfraUtilitiesImportLaw.module_import_layer(located[1])
            == tuple(config.Infra.tooling.lazy_init.import_layer_order).index("m")
        )

    @classmethod
    def _typing_consumer_lineage(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        identity: tuple[str, str],
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[tuple[str, str], ...]:
        """Resolve a typing consumer against its declared family directory.

        Returns:
            The native behavior ancestry belonging to the typing identity.

        """
        directory = FlextInfraUtilitiesCodegenNamespace.facade_family_declared_by(
            c.Infra.TYPINGS_PY
        ).directory
        return cls._typing_behavior_lineage(
            modules, *identity, directory, project=project
        )

    @staticmethod
    def _model_behavior_target(
        native_project: p.Infra.RopeProject | None, qualified: str, path: Path
    ) -> tuple[str, str, str] | None:
        """Require native model ownership before resolving a utility declaration.

        Returns:
            The proven utility declaration target, or no eligible native method.

        Raises:
            ValueError: If the model cutover has no authenticated Rope project.
            e.ValidationError: If the reference has no published static owner;
                its context names the consumer module ``path``.

        """
        if native_project is None:
            msg = "model utility cutover requires its authenticated Rope project"
            raise ValueError(msg)
        try:
            return FlextInfraUtilitiesImportLaw.model_utility_target(
                native_project, qualified
            )
        except ValueError as error:
            raise e.ValidationError(
                str(error), context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
            ) from error

    @classmethod
    def _lower_behavior_targets(
        cls,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        effective: tuple[str, str] | None,
        member: str,
        identities: set[tuple[str, str]],
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[tuple[str, str, str], ...]:
        """Elect lower model owners only for context-free static declarations.

        Returns:
            Matching model receivers reaching the same effective declaration.

        """
        declaration = cls._effective_declaration_node(request.modules, effective)
        context_free = cls._context_free_static_member(declaration, member)
        return tuple(
            (module, receiver, member)
            for module, receiver in identities
            if receiver == c.Infra.FacadeFamily.M
            and context_free
            and cls._behavior_effective_declaration(
                request.modules,
                cls._behavior_lineage(
                    request.modules, module, receiver, project=project
                ),
                member,
            )
            == effective
        )

    @classmethod
    def _behavior_consumer_outcome(
        cls,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        source: str,
        changes: Sequence[str],
        *,
        project: p.Infra.RopeProject,
    ) -> t.Infra.TransformResult:
        """Require residual self imports to be proven composition-only references.

        Returns:
            The candidate and its actual behavior edits.

        Raises:
            e.ValidationError: If a self-facade import retains an unproved
                reference; its context names the consumer module.

        """
        remaining = tuple(
            (node.module, alias.name, alias.asname or alias.name)
            for node in ast.parse(source, filename=str(request.path)).body
            if isinstance(node, ast.ImportFrom) and node.module is not None
            for alias in node.names
            if (node.module, alias.name) in request.utility_imports
        )
        if not remaining:
            return source, changes
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = runtime.build_string_module(
            project,
            source,
            resource=project.get_resource(
                request.path.relative_to(Path(project.root.real_path)).as_posix()
            ),
        )
        if not all(
            cls._behavior_composition_references(module, identity, project=project)
            for identity in remaining
        ):
            msg = (
                "self-facade reference has no declared callable binding: "
                f"{request.path}"
            )
            raise e.ValidationError(
                msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(request.path)}
            )
        return source, changes

    @staticmethod
    def _behavior_composition_references(
        module: p.Infra.RopeSourceModule,
        identity: tuple[str, str, str],
        *,
        project: p.Infra.RopeProject,
    ) -> bool:
        """Prove every remaining receiver use is a direct native superclass.

        Returns:
            Whether the imported class is used exclusively for composition.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        imported_module, imported_name, local = identity
        qualified = f"{imported_module}.{imported_name}"
        binding = runtime.qualified_name(project, qualified)
        receiver = binding.get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(receiver) or not (
            runtime.same_name(
                binding,
                runtime.resolve_symbol(
                    module.get_scope(), ast.Name(id=local, ctx=ast.Load())
                ),
            )
        ):
            return False
        references = FlextInfraUtilitiesRopeRuntimeRefactors.semantic_regions(
            module, f"${{{local}}}", arguments={local: f"name={qualified},exact"}
        )
        bases: set[tuple[int, int]] = set()
        pending = list(module.get_scope().get_scopes())
        while pending:
            scope = pending.pop()
            pending.extend(scope.get_scopes())
            owner = scope.pyobject
            if (
                scope.get_kind() != c.Infra.RopeScopeKind.CLASS
                or not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner)
                or receiver not in owner.get_superclasses()
            ):
                continue
            declaration = owner.get_ast()
            if not isinstance(declaration, ast.ClassDef):
                continue
            for base in declaration.bases:
                if not isinstance(base, ast.Name):
                    continue
                start = runtime.source_offset(module.source_code, base)
                lexical = runtime.scope_at(
                    module, start, declaration_line=declaration.lineno
                )
                if runtime.same_name(binding, runtime.resolve_symbol(lexical, base)):
                    bases.add((start, start + len(base.id)))
        return bool(references) and set(references) <= bases

    @staticmethod
    def _remove_obsolete_behavior_imports(
        context: CodemodContext,
        tree: ast.Module,
        obsolete: set[tuple[str, str]],
    ) -> None:
        """Schedule removal only for imports whose proven behavior was rebound."""
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module is None:
                continue
            for alias in node.names:
                if (node.module, alias.name) in obsolete:
                    RemoveImportsVisitor.remove_unused_import(
                        context, node.module, alias.name, alias.asname
                    )

    @staticmethod
    def _require_unambiguous_lower(
        lower: Sequence[tuple[str, str, str]],
        qualified: str,
        path: Path,
    ) -> None:
        """Fail when more than one lower receiver declares the member.

        Args:
            lower: The lower receivers declaring the effective member.
            qualified: The qualified reference being resolved.
            path: The consumer module that holds the reference.

        Raises:
            e.ValidationError: If more than one lower receiver declares the
                member; its context names the consumer module.

        """
        if len(lower) > 1:
            msg = f"ambiguous lower declaration receiver: {qualified}"
            raise e.ValidationError(
                msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
            )

    @staticmethod
    def _record_obsolete_target(
        obsolete: set[tuple[str, str]],
        imported: tuple[str, str],
        target: tuple[str, str, str] | None,
    ) -> None:
        """Mark an elected import obsolete once its reference target resolves.

        Args:
            obsolete: The elected imports proven obsolete.
            imported: The imported module/name identity.
            target: The resolved reference target, when present.

        """
        if target is not None:
            obsolete.add(imported)

    @classmethod
    def _effective_declaration_node(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        effective: tuple[str, str] | None,
    ) -> ast.ClassDef | None:
        """Return the declared class node of an effective declaration.

        Returns:
            The declared class node, or ``None`` when there is no effective
            declaration.

        Raises:
            ValueError: If the effective identity has no class declaration.

        """
        if effective is None:
            return None
        declaration = cls._declared_class_node(modules[effective[0]][0], effective[1])
        if declaration is None:
            msg = (
                "facade inheritance identity has no declaration: "
                f"{effective[0]}.{effective[1]}"
            )
            raise ValueError(msg)
        return declaration

    @classmethod
    def _context_free_static_member(
        cls,
        declaration: ast.ClassDef | None,
        member: str,
    ) -> bool:
        """Return whether a class member is a context-free static method.

        Returns:
            Whether the bound member is declared as a ``@staticmethod``.

        """
        binding = (
            cls._behavior_member_binding(declaration, member)
            if declaration is not None
            else None
        )
        return isinstance(binding, c.Infra.AST_FUNCTION_TYPES) and any(
            isinstance(decorator, ast.Name) and decorator.id == "staticmethod"
            for decorator in binding.decorator_list
        )

    @staticmethod
    def _source_module_name(path: Path) -> str | None:
        """Return the importable module name for a source under ``src``.

        Returns:
            The dotted module name, or ``None`` when the path is outside ``src``.

        """
        indices = tuple(
            index
            for index, part in enumerate(path.parts)
            if part == c.Infra.DEFAULT_SRC_DIR
        )
        if not indices:
            return None
        return ".".join((*path.parts[indices[-1] + 1 : -1], path.stem))


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverFacadeBases"]
