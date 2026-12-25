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
from functools import lru_cache
from operator import itemgetter
from pathlib import Path
from typing import TYPE_CHECKING

from flext_infra import c, config, e, m, p, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesImportLaw,
    FlextInfraUtilitiesPrivateImportFacades,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesPythonModel,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAnalysis,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeSource,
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
        body: Sequence[ast.stmt] = (
            FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(source).body
        )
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
            tree = FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(source)
            exports = FlextInfraUtilitiesPythonModel.python_model_exports_tree(tree)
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

    @classmethod
    def _typing_behavior_lineage(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        module: str,
        receiver: str,
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[tuple[str, str], ...]:
        """Elect only a declared typing facade or its retired private binding.

        Returns:
            The elected typing lineage, or empty for an unrelated receiver.

        """
        directory = FlextInfraUtilitiesCodegenNamespace.facade_family_declared_by(
            c.Infra.TYPINGS_PY
        ).directory
        package = module.split(".", 1)[0]
        declared = cls._facade_declared_class(
            modules, module, receiver, frozenset(), project=project
        )
        facade = cls._facade_declared_class(
            modules, package, c.Infra.FacadeFamily.T, frozenset(), project=project
        )
        retired = (
            directory in module.split(".")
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
        body = FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(source).body
        imports = frozenset(
            (node.module, alias.name)
            for node in body
            if isinstance(node, ast.ImportFrom) and node.module and not node.level
            for alias in node.names
            if alias.name == c.Infra.FacadeFamily.U
        )
        if any(
            isinstance(node, ast.Import)
            and any(alias.name == namespace[0].name for alias in node.names)
            for node in body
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
            if owner is not None:
                owners.setdefault(owner, {})[path] = source
        production = {
            path: source
            for path, source in sources.items()
            if c.Infra.DEFAULT_SRC_DIR in path.parts
        }
        contexts: MutableMapping[
            Path,
            tuple[
                Path,
                Mapping[str, tuple[str, bool]],
                tuple[
                    Mapping[tuple[str, str], Sequence[tuple[str, str]]],
                    frozenset[tuple[str, str, str, str]],
                ],
            ],
        ] = {}
        for project_root, owner_sources in owners.items():
            modules = cls.behavior_source_modules({**production, **owner_sources})
            ownership = cls.behavior_utility_owners(
                modules,
                FlextInfraUtilitiesCodegenNamespace.facade_family_declared_by(
                    c.Infra.UTILITIES_PY
                ).directory,
            )
            contexts.update({
                path.resolve(): (project_root, modules, ownership)
                for path in owner_sources
            })

        def rewrite(path: Path, source: str) -> t.Infra.TransformResult:
            context = contexts.get(path)
            if context is None:
                msg = f"behavior consumer project owner is unresolved: {path}"
                raise e.ValidationError(
                    msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
                )
            project_root, modules, ownership = context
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

        return cls._semantic_edits(cls._editable_sources(sources), rewrite)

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
    def _published_behavior_target(
        cls,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        target: tuple[str, str, str],
        line: int,
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[str, str, str]:
        """Name an internal owner through the package that publishes it.

        An owner the consumer or a package initializer declares keeps its module,
        and so does every target that is no utility owner's own module.

        Returns:
            The provider a consumer may import from, the receiver and the member.

        Raises:
            e.ValidationError: If the package does not publish that owner; its
                context names the consumer module.

        """
        module, receiver, member = target
        owner = module, receiver
        if (
            owner
            not in request.ownership[0].get((module.partition(".")[0], member), ())
            or module == cls._source_module_name(request.path)
            or request.modules[module][1]
        ):
            return target
        package = module.rpartition(".")[0]
        published = cls._facade_declared_class(
            request.modules, package, receiver, frozenset(), project=project
        )
        if published != owner:
            msg = (
                f"{request.path}:{line}: behavior owner {module}.{receiver} "
                f"is not published by {package}"
            )
            raise e.ValidationError(
                msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(request.path)}
            )
        return package, receiver, member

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
        tree = FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(source)
        identities = {
            (node.module, alias.name)
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module and not node.level
            for alias in node.names
        }
        identities.update(elected_imports)
        model_source = cls._is_model_behavior_source(path, source_project)
        lineages: MutableMapping[tuple[str, str], tuple[tuple[str, str], ...]] = {
            identity: lineage
            for identity in identities
            if (
                lineage := (
                    cls._behavior_lineage(modules, *identity, project=native_project)
                    if identity in elected_imports
                    else cls._typing_behavior_lineage(
                        modules, *identity, project=native_project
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
                return cls._model_behavior_target(native_project, qualified, path)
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
                lower = cls._lower_behavior_target(
                    request, effective, qualified, identities, project=native_project
                )
                if lower is not None or imported in declaration_imports:
                    return lower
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
            return target

        if not (
            lineages or (model_source and utility_imports)
        ) or not cls._behavior_reference_resolves(tree, resolve):
            return cls._behavior_consumer_outcome(
                request, source, (), project=native_project
            )
        return cls._rewrite_behavior_references(
            request, resolve, project=native_project
        )

    @classmethod
    def _rewrite_behavior_references(
        cls,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        resolve: Callable[[str], tuple[str, str, str] | None],
        *,
        project: p.Infra.RopeProject,
    ) -> t.Infra.TransformResult:
        """Rewrite resolved receivers and clean only the resulting obsolete imports.

        References are read in source order, so the first refusal is reported.

        Returns:
            The checked concrete source and its actual behavior migration changes.

        Raises:
            e.ValidationError: If two pending imports would bind one name; its
                context names the module.

        """
        module = cls.build_string_module(
            project,
            request.source,
            resource=cls.file_resource_at(project, request.path),
        )
        lines = module.get_source_binding_index().lines
        scopes = cls._behavior_import_scopes(module)
        rewrites: MutableMapping[int, p.Infra.SourceRewrite] = {}
        destinations: MutableMapping[str, str] = {}
        obsolete: set[str] = set()
        references = sorted(
            (
                (region, node)
                for node in ast.walk(module.get_ast())
                if isinstance(node, ast.Attribute)
                for region in (lines[node],)
                if region[0] is not None
            ),
            key=itemgetter(0),
        )
        for (start, end), node in references:
            bound = cls._behavior_receiver(
                request, (module, scopes), (start, node), resolve, project=project
            )
            if bound is None:
                continue
            identities, target, pending = bound
            name = target.partition(".")[0]
            if pending and destinations.setdefault(name, pending) != pending:
                msg = f"conflicting relocated behavior import destination: {name}"
                raise e.ValidationError(
                    msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(request.path)}
                )
            obsolete.update(identities)
            rewrites[start] = m.Infra.SourceRewrite(start=start, end=end, text=target)
        if not rewrites:
            return cls._behavior_consumer_outcome(
                request, request.source, (), project=project
            )
        updated = cls._apply_composition_edits(
            project, request.path, request.source, tuple(rewrites.values())
        )
        return cls._behavior_consumer_outcome(
            request,
            cls._rebound_behavior_imports(
                project, request.path, updated, destinations, obsolete
            ),
            ("rebound relocated behavior to declared utility owners",),
            project=project,
        )

    @staticmethod
    def _behavior_import_scopes(
        module: p.Infra.RopeSourceModule,
    ) -> t.SequenceOf[tuple[p.Infra.RopeScope, Mapping[str, tuple[str, ...]]]]:
        """Index the identities each scope imports by the name it binds.

        A ``global`` import binds its name in the module and in the function
        that runs it, so both scopes list it.

        Returns:
            Every importing scope and its names; a relative import is ``""``.

        """
        index = module.get_source_binding_index()
        root = module.get_scope()
        scopes: MutableMapping[
            int,
            tuple[
                p.Infra.RopeScope,
                MutableMapping[str, tuple[p.Infra.RopeSourceImportLayout, ...]],
            ],
        ] = {id(root): (root, index.import_bindings())}
        for layout in index.import_layouts():
            scope = index.context_at(layout.region[0]).structural_scope
            if id(scope) not in scopes:
                scopes[id(scope)] = (scope, index.import_bindings(scope))
            names = scopes[id(scope)][1]
            for name, alias, _region in layout.aliases:
                local = alias or name.partition(".")[0]
                if name != "*" and layout not in names.get(local, ()):
                    names[local] = (*names.get(local, ()), layout)

        def identity(
            layout: p.Infra.RopeSourceImportLayout, name: str, alias: str | None
        ) -> str:
            if layout.level:
                return ""
            if layout.module_name is not None:
                return f"{layout.module_name}.{name}"
            return name if alias else name.partition(".")[0]

        return tuple(
            (
                scope,
                {
                    local: tuple(
                        dict.fromkeys(
                            identity(layout, name, alias)
                            for layout in layouts
                            for name, alias, _region in layout.aliases
                            if local == (alias or name.partition(".")[0])
                        )
                    )
                    for local, layouts in names.items()
                },
            )
            for scope, names in scopes.values()
        )

    @staticmethod
    def _behavior_bound_imports(
        module: p.Infra.RopeSourceModule,
        scopes: t.SequenceOf[tuple[p.Infra.RopeScope, Mapping[str, tuple[str, ...]]]],
        environment: p.Infra.RopeScope,
        name: str,
    ) -> tuple[str, ...]:
        """Read every identity the lexical binding of a name may hold.

        Returns:
            The imported identities, ``""`` for any other binding, or nothing
            when the name is unbound.

        """
        binding = environment.lookup(name)
        for scope, names in scopes:
            if name in names and scope.lookup(name) is binding:
                rebound = any(
                    reference.context.access == "write"
                    for reference in module.get_source_binding_index().name_references(
                        name, scope
                    )
                ) or any(
                    child.pyobject.get_name() == name for child in scope.get_scopes()
                )
                return (*names[name], *(("",) if rebound else ()))
        return () if binding is None else ("",)

    @classmethod
    def _behavior_receiver(
        cls,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        view: tuple[
            p.Infra.RopeSourceModule,
            t.SequenceOf[tuple[p.Infra.RopeScope, Mapping[str, tuple[str, ...]]]],
        ],
        reference: tuple[int, ast.Attribute],
        resolve: Callable[[str], tuple[str, str, str] | None],
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[tuple[str, ...], str, str] | None:
        """Prove one reference's owner and the name that reaches it there.

        Returns:
            The imported identities, the new expression and the identity still
            to import, ``""`` when the receiver is bound; nothing to rebind
            when no identity moves.

        Raises:
            e.ValidationError: If the reference has competing identities; its
                context names the module.

        """
        start, node = reference
        local, members = cls._reference_chain(node)
        if not any(local in names for _scope, names in view[1]):
            return None
        environment = view[0].get_source_binding_index().context_at(start).environment
        identities = cls._behavior_bound_imports(*view, environment, local)
        targets = {
            resolve(".".join((identity, *members))) if identity else None
            for identity in identities
        }
        if targets <= {None}:
            return None
        if len(targets) != 1 or (target := targets.pop()) is None:
            msg = (
                f"{request.path}:{node.lineno}: "
                "behavior reference has ambiguous imported identity"
            )
            raise e.ValidationError(
                msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(request.path)}
            )
        target = cls._published_behavior_target(
            request, target, node.lineno, project=project
        )
        if (
            target[1] == c.Infra.FacadeFamily.U
            and isinstance(node.value, ast.Name)
            and environment.lookup(target[1]) is None
            and environment.lookup(local) is not view[0].get_scope().lookup(local)
        ):
            # The import lives in a local scope: a module-level ``u`` would
            # reach every other scope, so the package itself is the receiver.
            target = (target[0], f"{target[0]}.{target[1]}", target[2])
        pending = cls._behavior_pending_import(
            request, view, (start, environment), target, project=project
        )
        return identities, f"{target[1]}.{target[2]}", pending

    @classmethod
    def _behavior_pending_import(
        cls,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        view: tuple[
            p.Infra.RopeSourceModule,
            t.SequenceOf[tuple[p.Infra.RopeScope, Mapping[str, tuple[str, ...]]]],
        ],
        place: tuple[int, p.Infra.RopeScope],
        target: tuple[str, str, str],
        *,
        project: p.Infra.RopeProject,
    ) -> str:
        """Prove the receiver name is free or already names the target's owner.

        Returns:
            The identity still to import, ``""`` when an unguarded import binds
            the receiver before the reference.

        Raises:
            e.ValidationError: If the receiver name means something else where
                the reference reads it; its context names the module.

        """
        provider, receiver, _member = target
        start, environment = place
        name = receiver.partition(".")[0]
        identity = provider if name != receiver else f"{provider}.{receiver}"
        own = provider == cls._source_module_name(request.path)
        bound = cls._behavior_bound_imports(*view, environment, name)
        index = view[0].get_source_binding_index()
        root = view[0].get_scope()
        shared = environment.lookup(name) is root.lookup(name)
        declared = (
            own
            and shared
            and not any(
                item.context.access == "write" for item in index.name_references(name)
            )
        )
        ready = own or any(
            layout.region[1] <= start and name == (alias or item.partition(".")[0])
            for layout in index.import_layouts(scope=root if shared else None)
            for item, alias, _region in layout.aliases
        )
        if not (shared or ready) or not all(
            existing == identity
            or (
                cls._equivalent_behavior_receiver(
                    existing, target, modules=request.modules, project=project
                )
                if existing
                else declared
            )
            for existing in bound
        ):
            msg = f"relocated behavior receiver is shadowed: {receiver}"
            raise e.ValidationError(
                msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(request.path)}
            )
        return "" if ready else identity

    @classmethod
    def _rebound_behavior_imports(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        source: str,
        destinations: Mapping[str, str],
        obsolete: set[str],
    ) -> str:
        """Import the new receivers and drop obsolete imports nothing reads.

        The statement that bound the replaced letter gains the name, so both
        are bound under the same guard. Otherwise the last unguarded import of
        the provider before the first use does, or a statement of its own.

        Returns:
            The source whose imports match its rewritten references.

        """
        resource = cls.file_resource_at(project, path)
        module = cls.build_string_module(project, source, resource=resource)
        index = module.get_source_binding_index()
        added: MutableMapping[int, str] = {}
        for name, identity in destinations.items():
            provider = identity.rpartition(".")[0]
            use = min(read.start for read in index.name_references(name))
            hosts = cls._import_hosts(module, provider, obsolete, use)
            for layout in hosts:
                end = layout.aliases[-1][2][1]
                if all((alias or item) != name for item, alias, _ in layout.aliases):
                    added[end] = f"{added.get(end, '')}, {name}"
            if not hosts:
                offset, gap = cls._import_position(source)
                statement = (
                    f"from {provider} import {name}" if provider else f"import {name}"
                )
                added[offset] = f"{added.get(offset, gap)}{statement}\n"
        source = cls._apply_composition_edits(
            project,
            path,
            source,
            tuple(
                m.Infra.SourceRewrite(start=offset, end=offset, text=text)
                for offset, text in added.items()
            ),
        )
        module = cls.build_string_module(project, source, resource=resource)
        return cls._apply_composition_edits(
            project, path, source, cls._obsolete_import_rewrites(module, obsolete)
        )

    @staticmethod
    def _import_hosts(
        module: p.Infra.RopeSourceModule,
        provider: str,
        obsolete: set[str],
        use: int,
    ) -> t.SequenceOf[p.Infra.RopeSourceImportLayout]:
        """Select the provider's statements that gain a name first read at ``use``.

        Returns:
            The first unguarded statement that binds a replaced letter, every
            guarded one, or the last unguarded import of the provider.

        """
        index = module.get_source_binding_index()
        unguarded = index.import_layouts(scope=module.get_scope())
        providers = [
            layout
            for layout in index.import_layouts()
            if provider
            and not layout.level
            and layout.module_name == provider
            and layout.aliases[0][0] != "*"
            and index.context_at(layout.region[0]).structural_scope
            is module.get_scope()
        ]
        letters = [
            layout
            for layout in providers
            if any(f"{provider}.{name}" in obsolete for name, _, _ in layout.aliases)
        ]
        early = [
            layout
            for layout in providers
            if layout in unguarded and layout.region[1] <= use
        ]
        first = [layout for layout in early if layout in letters][:1]
        return first or letters or early[-1:]

    @staticmethod
    def _import_position(source: str) -> tuple[int, str]:
        """Locate a new import line after the module's leading imports.

        Returns:
            The line start and the blank line that sets the import apart from a
            docstring or ``__future__`` import above it.

        """
        lines = source.splitlines(keepends=True)
        locate = FlextInfraUtilitiesRopeSource.find_import_insert_position
        position = locate(lines)
        above = lines[position - 1].strip() if position else ""
        bare = position == locate(lines, past_existing=False)
        gap = "\n" if bare and above and not above.startswith("#") else ""
        return sum(map(len, lines[:position])), gap

    @classmethod
    def _obsolete_import_rewrites(
        cls, module: p.Infra.RopeSourceModule, obsolete: set[str]
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Drop the obsolete aliases that no read, annotation or export keeps.

        Returns:
            One edit per run of neighbouring aliases.

        """
        index = module.get_source_binding_index()
        exported = index.assignment_string_sequence(c.Infra.DUNDER_ALL) or ()
        shared = index.import_bindings()
        runs: list[tuple[p.Infra.RopeSourceImportLayout, set[int]]] = []
        for layout in index.import_layouts():
            scope = index.context_at(layout.region[0]).structural_scope
            dropped = {
                position
                for position, (name, alias, _region) in enumerate(layout.aliases)
                if not layout.level
                and f"{layout.module_name}.{name}" in obsolete
                and (alias or name) not in exported
                and not index.name_references(alias or name, scope)
                and not (
                    layout in shared.get(alias or name, ())
                    and index.name_references(alias or name)
                )
                and not len(index.quoted_annotation_references(alias or name))
            }
            runs.append((layout, dropped))
        emptied = [
            layout.region
            for layout, dropped in runs
            if len(dropped) == len(layout.aliases)
        ]
        rewrites: list[p.Infra.SourceRewrite] = []
        for layout, dropped in runs:
            for first in sorted(dropped):
                if first - 1 in dropped:
                    continue
                last = first
                while last + 1 in dropped:
                    last += 1
                rewrites.append(
                    cls._dropped_import_aliases(module, layout, (first, last), emptied)
                )
        return tuple(rewrites)

    @classmethod
    def _behavior_reference_resolves(
        cls,
        tree: ast.Module,
        resolve: Callable[[str], tuple[str, str, str] | None],
    ) -> bool:
        """Decide whether any imported reference can move, before the rewrite.

        A shadowed name only removes candidates, so the imports of the whole
        module answer without scopes. A refused reference is visited too: the
        rewrite refuses the first one in source order.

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
        try:
            return any(
                resolve(".".join((identity, *members))) is not None
                for node in ast.walk(tree)
                if isinstance(node, ast.Attribute)
                for local, members in (cls._reference_chain(node),)
                for identity in imports.get(local, ())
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
    def _lower_behavior_target(
        cls,
        request: p.Infra.SemanticBehaviorRewriteRequest,
        effective: tuple[str, str] | None,
        qualified: str,
        identities: set[tuple[str, str]],
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[str, str, str] | None:
        """Elect a lower model owner only for a context-free static declaration.

        Returns:
            The model receiver reaching the same effective declaration, if any.

        Raises:
            e.ValidationError: If more than one lower receiver declares the
                member; its context names the consumer module.

        """
        member = qualified.rpartition(".")[2]
        context_free = cls._context_free_static_member(
            request.modules, effective, member
        )
        lower = tuple(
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
        if len(lower) > 1:
            msg = f"ambiguous lower declaration receiver: {qualified}"
            raise e.ValidationError(
                msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(request.path)}
            )
        return lower[0] if lower else None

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
            for node in FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(
                source
            ).body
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

    @classmethod
    def _context_free_static_member(
        cls,
        modules: Mapping[str, tuple[str, bool]],
        effective: tuple[str, str] | None,
        member: str,
    ) -> bool:
        """Return whether a class member is a context-free static method.

        Returns:
            Whether the bound member is declared as a ``@staticmethod``.

        """
        declaration = (
            cls._declared_class_node(modules[effective[0]][0], effective[1])
            if effective is not None
            else None
        )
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
