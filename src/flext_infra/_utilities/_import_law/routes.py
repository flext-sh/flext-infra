"""Absolute, root-alias and lazy-export import routes of the import law.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Mapping, MutableMapping, MutableSequence, Sequence
from typing import TYPE_CHECKING, ClassVar

from flext_infra import c, m, p, t
from flext_infra._utilities import FlextInfraUtilitiesCodegenNamespace
from flext_infra._utilities._import_law import FlextInfraUtilitiesImportLawAst
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeSourceBasesRuntime,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticCutoverBindings,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


class FlextInfraUtilitiesImportLawRoutes(
    FlextInfraUtilitiesImportLawAst,
):
    """Route every import to its canonical source module.

    Relative imports become absolute; a root alias (facade letter,
    operational letter, ``config``/``settings`` or a name the namespace root
    re-exports unchanged) binds through the importing module's own namespace
    root; a concrete object binds through the nearest package ``__init__``
    that publishes it lazily.
    """

    # Names no package publishes; the rule row's severity covers them.
    _import_violations: ClassVar[t.Infra.MutableSetOf[tuple[Path, str]]] = set()
    # Taken names, tied upstreams and generated-source drift; they fail whatever
    # that severity.
    _fatal_violations: ClassVar[t.Infra.MutableSetOf[tuple[Path, str]]] = set()
    # What a letter rule that only warns reports; it never fails a run.
    _letter_warnings: ClassVar[t.Infra.MutableSetOf[tuple[Path, str]]] = set()

    # -- relative -> absolute --------------------------------------------------------

    @classmethod
    def _import_law_relative_import_edits(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
    ) -> Sequence[tuple[int, int, Sequence[str]]]:
        """Rewrite relative imports into their absolute form.

        Returns:
            The resulting ``Sequence[tuple[int, int, Sequence[str]]]``.

        """
        parts = state.scope.module.split(".")
        package_parts = (
            parts if state.scope.file_path.name == c.Infra.INIT_PY else parts[:-1]
        )
        edits: MutableSequence[tuple[int, int, Sequence[str]]] = []
        for node in state.imports:
            if not isinstance(node, ast.ImportFrom) or not node.level:
                continue
            base = package_parts[: len(package_parts) - (node.level - 1)]
            target = ".".join([*base, node.module or ""]).strip(".")
            indent = cls._import_law_line_indent(lines[node.lineno - 1])
            clauses = ", ".join(cls._import_law_clause(alias) for alias in node.names)
            edits.append(
                (
                    node.lineno,
                    cls._import_law_end_line(node),
                    (f"{indent}from {target} import {clauses}",),
                ),
            )
        return edits

    # -- root aliases and lazy routes -------------------------------------------------

    @classmethod
    def _import_law_route_edits(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
        *,
        sources: Mapping[Path, str] | None = None,
        rope_project: p.Infra.RopeProject | None = None,
        member_resolver: p.Infra.RopeSourceMemberResolver | None = None,
    ) -> Sequence[tuple[int, int, Sequence[str]]]:
        """Rewrite each ``from`` import onto its canonical lazy source.

        Returns:
            The resulting ``Sequence[tuple[int, int, Sequence[str]]]``.

        """
        return cls._import_law_native_route_edits(
            state,
            lines,
            sources=sources,
            native=(rope_project, member_resolver),
        )

    @staticmethod
    def _import_law_native_project(
        native: tuple[
            p.Infra.RopeProject | None,
            p.Infra.RopeSourceMemberResolver | None,
        ],
    ) -> p.Infra.RopeProject:
        """Require the captured source project of a native import route.

        Returns:
            The captured source project.

        Raises:
            ValueError: If the caller did not supply its source project.

        """
        rope_project, _ = native
        if rope_project is None:
            message = "import routes require the captured source project"
            raise ValueError(message)
        return rope_project

    @classmethod
    def _import_law_native_route_edits(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
        *,
        sources: Mapping[Path, str] | None,
        native: tuple[
            p.Infra.RopeProject | None, p.Infra.RopeSourceMemberResolver | None
        ],
    ) -> Sequence[tuple[int, int, Sequence[str]]]:
        """Route aliases only when the declared native bindings are identical.

        Returns:
            Import edits with one provider per lexical facade binding.

        """
        edits: MutableSequence[tuple[int, int, Sequence[str]]] = []
        bindings: dict[tuple[int, str], tuple[str, str, ast.ImportFrom]] = {}
        rope_project = cls._import_law_native_project(native)
        members = native[1]
        project = rope_project

        def resolve(module: str, name: str) -> p.Infra.RopePyName | None:
            return cls.resolve_declared_binding(
                project,
                (module, name),
                state.scope.project_root,
                sources or {},
                public_only=True,
            )

        def inherited(
            imported: tuple[str, ast.alias],
            root: str,
            original: p.Infra.RopePyName,
            local: p.Infra.RopePyName,
        ) -> bool:
            return cls._import_law_inherited_facade(
                state,
                imported,
                (root, original, local),
                (rope_project, members),
                sources,
            )

        own_family = cls._import_law_own_family_provider(state)
        # A runtime provider wins over an identical typing-only declaration.
        imports = sorted(
            state.imports,
            key=lambda node: cls._import_law_inside_type_checking(node, state.parents),
        )
        for node in imports:
            if not isinstance(node, ast.ImportFrom) or node.level or not node.module:
                continue
            routed: MutableMapping[str, list[str]] = {}
            for alias in node.names:
                if node.module in own_family or (
                    state.scope.bootstrap_dependency
                    and (
                        node.module == state.scope.namespace
                        or node.module.startswith(f"{state.scope.namespace}.")
                    )
                ):
                    # Inside a family package the family facade is already the
                    # canonical provider; hoisting it to the namespace root
                    # would be reverted by the own-family repair (fixed point).
                    # The declaration relocation owner likewise must move the
                    # dependency; lazy routing cannot make an own-namespace
                    # edge legal.
                    routed.setdefault(node.module, []).append(
                        cls._import_law_clause(alias)
                    )
                    continue
                upstream = cls._import_law_elected_upstream(state, node.module, alias)
                root = (
                    cls._import_law_native_root_alias_source(
                        state, (node.module, alias), resolve, inherited
                    )
                    if upstream is None
                    else None
                )
                if cls._import_law_duplicate_alias(
                    state, (node, alias), bindings, resolve
                ):
                    continue
                if upstream is not None and upstream != node.module:
                    routed.setdefault(upstream, []).append(
                        cls._import_law_clause(alias)
                    )
                    continue
                routed.setdefault(
                    root
                    or cls._import_law_unpublished_owner(
                        state, (node.module, alias.name), resolve, sources
                    )
                    or cls.lazy_source(
                        state.scope,
                        node.module,
                        alias.name,
                        source_project=rope_project,
                        sources=sources,
                    )
                    or node.module,
                    [],
                ).append(
                    alias.asname or alias.name
                    if root is not None
                    else cls._import_law_clause(alias)
                )
            if list(routed) == [node.module] and routed[node.module] == [
                cls._import_law_clause(alias) for alias in node.names
            ]:
                continue
            indent = cls._import_law_line_indent(lines[node.lineno - 1])
            edits.append(
                (
                    node.lineno,
                    cls._import_law_end_line(node),
                    tuple(
                        f"{indent}from {module} import {', '.join(clauses)}"
                        for module, clauses in routed.items()
                    )
                    or (
                        (f"{indent}pass",)
                        if isinstance(parent := state.parents.get(id(node)), ast.If)
                        and parent.body == [node]
                        else ()
                    ),
                ),
            )
        return edits

    @classmethod
    def _import_law_elected_upstream(
        cls, state: p.Infra.ImportLawPass, module: str, alias: ast.alias
    ) -> str | None:
        """Return the elected upstream of an own or later letter bound elsewhere.

        A refused election is recorded for the file's verdict and keeps the
        import. A tie always fails; the other refusals keep the severity of an
        import that no plan can repair. A project the rule only warns keeps
        every import and reports each finding.

        Returns:
            The elected package, the importing module's own source when it
            already serves the letter, or ``None`` when no election applies.

        """
        scope = state.scope
        letter, family = alias.name, scope.family_letter
        # The facade module declares the parents the election reads: it is exempt.
        facade = (
            None
            if letter in scope.own_exports
            else FlextInfraUtilitiesCodegenNamespace.facade_families().get(letter)
        )
        if (
            family is None
            or facade is None
            or f"{module}.".startswith(f"{scope.namespace}.")
            or cls.module_import_layer(
                f"{scope.namespace}.{facade.module}", namespace=scope.namespace
            )
            < scope.layer
            or cls.letter_upstream_rule(family) is None
        ):
            return None
        warns = not cls.letter_upstreams_enforced(
            state.view.project, scope.file_path, family
        )
        # The facade module declares the parents, even before the initializer
        # publishes the letter.
        declaration = scope.namespace_dir / f"{facade.module}.py"
        owner = (
            f"{scope.namespace}.{facade.module}"
            if declaration in state.view.sources or declaration.is_file()
            else scope.namespace
        )
        own, bound = (
            cls.resolve_declared_binding(
                state.view.project,
                (package, letter),
                scope.project_root,
                state.view.sources,
            )
            for package in (owner, module)
        )
        if own is None or bound is None:
            return None
        # A package that republishes a parent's facade serves the same object.
        candidates = {
            module if candidate is bound.get_object() else package: candidate
            for package, candidate in cls.letter_upstream_candidates(
                state.view.project, scope.namespace, letter, own.get_object()
            ).items()
        }
        paths = cls._import_law_consumed_facade_paths(state, alias.asname or letter)
        if set(candidates) <= {module} or (paths is None and module in candidates):
            return module if candidates else None
        if paths is None:
            reason = (
                f"{scope.file_path}: letter {letter} of {module} is read as a "
                f"value and is no direct upstream; expected {sorted(candidates)}"
            )
            recorded = cls._letter_warnings if warns else cls._import_violations
            recorded.add((scope.file_path, reason))
            return None
        elected = cls.elect_letter_upstream(
            state.view.project,
            (scope.file_path, family, letter),
            candidates,
            (bound.get_object(), paths),
        )
        if elected.success and (elected.value == module or not warns):
            return elected.value
        if warns:
            recorded = cls._letter_warnings
        elif elected.error_code == c.ErrorCode.CONFIGURATION_ERROR:
            recorded = cls._fatal_violations
        else:
            recorded = cls._import_violations
        reason = (
            str(elected.error)
            if elected.failure
            else f"{scope.file_path}: letter {letter} comes from "
            f"{elected.value}, not {module}"
        )
        recorded.add((scope.file_path, reason))
        return None

    @staticmethod
    def _import_law_own_family_provider(
        state: p.Infra.ImportLawPass,
    ) -> frozenset[str]:
        """Return the family-facade modules the importer itself owns.

        Returns:
            The family facade and letter modules, or the empty set outside a
            family package.

        """
        scope = state.scope
        if scope.family_letter is None:
            return frozenset()
        family = FlextInfraUtilitiesCodegenNamespace.facade_families()[
            scope.family_letter
        ]
        own = {
            f"{scope.namespace}.{family.module}",
            f"{scope.namespace}.{scope.family_letter}",
        }
        parts = scope.module.split(".")
        namespace_parts = scope.namespace.split(".")
        if len(parts) > len(namespace_parts):
            local = parts[len(namespace_parts)]
            if local.startswith("_"):
                own.add(".".join((*namespace_parts, local)))
        return frozenset(own)

    @classmethod
    def _import_law_unpublished_owner(
        cls,
        state: p.Infra.ImportLawPass,
        imported: tuple[str, str],
        resolve: Callable[[str, str], p.Infra.RopePyName | None],
        sources: Mapping[Path, str] | None,
    ) -> str | None:
        """Return the owner of a name the candidate initializer stopped publishing.

        A generated initializer publishes only its own declarations and facade
        letters (lazy-init law), so a consumer importing a foreign singleton or
        a private-package part through it loses its route when the planned
        initializer drops the name. The authored initializer still records
        where the name came from; the consumer moves to the deepest own package
        whose planned initializer publishes it, or to the declaring
        distribution root for a foreign provider, once native resolution proves
        that owner binds the name. Without that record, the one package of the
        importer's own namespace whose candidate initializer publishes the
        name owns it; none or several leave the import to the type checker.

        Returns:
            The owning package, or ``None`` when the candidate still publishes
            the name or no single owner binds it.

        """
        module, name = imported
        root = state.scope.project_root
        planned = cls.import_lazy_exports(root, module, sources=sources)
        # A package that declares the name itself publishes it through its
        # generated initializer: the declared destination precedes the stale
        # initializer projection.
        if (
            planned is None
            or name in planned
            or cls.lazy_source(
                state.scope,
                module,
                name,
                source_project=state.view.project,
                sources=sources,
            )
            == module
        ):
            return None
        provider = (cls.import_lazy_exports(root, module) or {}).get(name)
        if provider is None:
            namespace = state.scope.namespace
            base = (
                cls.import_package_dir(root, namespace, sources=sources)
                if module == namespace or module.startswith(f"{namespace}.")
                else None
            )
            owners = {
                package
                for init in sources or ()
                if base is not None
                and init.name == c.Infra.INIT_PY
                and init.parent.is_relative_to(base)
                and not any(
                    part.startswith("_") for part in init.parent.relative_to(base).parts
                )
                and (
                    package := ".".join((
                        namespace,
                        *init.parent.relative_to(base).parts,
                    ))
                )
                != module
                and name
                in (cls.import_lazy_exports(root, package, sources=sources) or {})
            }
            owner = owners.pop() if len(owners) == 1 else None
            return owner if owner and resolve(owner, name) is not None else None
        original = resolve(provider, name)
        if original is None:
            return None
        parts = provider.split(".")
        if parts[0] != state.scope.namespace.split(".")[0]:
            return (
                parts[0]
                if FlextInfraUtilitiesRopeRuntime.same_name(
                    original, resolve(parts[0], name)
                )
                else None
            )
        for depth in range(len(parts), 0, -1):
            owner = ".".join(parts[:depth])
            exports = cls.import_lazy_exports(root, owner, sources=sources)
            if owner != module and exports is not None and name in exports:
                return (
                    owner
                    if FlextInfraUtilitiesRopeRuntime.same_name(
                        original, resolve(owner, name)
                    )
                    else None
                )
        return None

    @classmethod
    def _import_law_inherited_facade(
        cls,
        state: p.Infra.ImportLawPass,
        imported: tuple[str, ast.alias],
        route: tuple[str, p.Infra.RopePyName, p.Infra.RopePyName],
        native: tuple[
            p.Infra.RopeProject | None, p.Infra.RopeSourceMemberResolver | None
        ],
        sources: Mapping[Path, str] | None,
    ) -> bool:
        """Prove the local facade inherits the consumed upstream declarations.

        Returns:
            Whether native ancestry and member bindings permit the local route.

        Raises:
            ValueError: If ancestry has no source context or changes a member.

        """
        root, original, local = route
        rope_project, members = native
        if rope_project is None:
            msg = "import ancestry requires the resolved source project"
            raise ValueError(msg)
        if not (
            FlextInfraUtilitiesRopeRuntime.py_class(original.get_object())
            and FlextInfraUtilitiesRopeRuntime.py_class(local.get_object())
        ):
            return False
        module, alias = imported
        if members is None:
            captured: dict[str, tuple[Path, str]] = {}
            for path, text in (sources or {}).items():
                resource = FlextInfraUtilitiesRopeCore.resolve_resource_from_path(
                    rope_project, path
                )
                if resource is None:
                    continue
                provider = FlextInfraUtilitiesRopeCore.resolve_pymodule(
                    rope_project, resource
                )
                captured[provider.get_name()] = path, text
            members = FlextInfraUtilitiesRopeSourceBasesRuntime.source_member_resolver(
                rope_project, sources=captured
            )
        source = m.Infra.SourceClassReference(
            target=module,
            attributes=(alias.name,),
            qualified_base=f"{module}.{alias.name}",
        )
        target = m.Infra.SourceClassReference(
            target=root,
            attributes=(alias.asname or alias.name,),
            qualified_base=f"{root}.{alias.asname or alias.name}",
        )
        if source.qualified_base not in members.class_reaches((target,), (source,))[0]:
            return False
        paths = cls._import_law_consumed_facade_paths(state, alias.asname or alias.name)
        if paths is None:
            return False
        return cls._import_law_matching_members(state, paths, (source, target), members)

    @classmethod
    def _import_law_matching_members(
        cls,
        state: p.Infra.ImportLawPass,
        paths: Sequence[t.StrTuple],
        references: tuple[p.Infra.SourceClassReference, p.Infra.SourceClassReference],
        members: p.Infra.RopeSourceMemberResolver,
    ) -> bool:
        """Prove that every consumed member retains its native declaration.

        Returns:
            Whether every consumed member retains its binding.

        Raises:
            ValueError: If a local facade changes a consumed member.

        """
        source, target = references
        for path in paths:
            for index in range(1, len(path) + 1):
                prefix = path[:index]
                suffix = ".".join(prefix)
                before = members(f"{source.qualified_base}.{suffix}")
                after = members(f"{target.qualified_base}.{suffix}")
                if FlextInfraUtilitiesRopeRuntime.same_name(before, after):
                    # The same declared receiver proves every remaining
                    # attribute too, including attributes of enum instances.
                    break
                if (
                    index < len(path)
                    and FlextInfraUtilitiesRopeRuntime.py_class(before.get_object())
                    and FlextInfraUtilitiesRopeRuntime.py_class(after.get_object())
                ):
                    base = m.Infra.SourceClassReference(
                        target=source.target,
                        attributes=(*source.attributes, *prefix),
                        qualified_base=f"{source.qualified_base}.{suffix}",
                    )
                    child = m.Infra.SourceClassReference(
                        target=target.target,
                        attributes=(*target.attributes, *prefix),
                        qualified_base=f"{target.qualified_base}.{suffix}",
                    )
                    if (
                        base.qualified_base
                        in members.class_reaches((child,), (base,))[0]
                    ):
                        continue
                msg = (
                    f"{state.scope.file_path}: local facade changes consumed "
                    f"member {target.qualified_base}.{suffix}"
                )
                raise ValueError(msg)
        return True

    @classmethod
    def _import_law_native_root_alias_source(
        cls,
        state: p.Infra.ImportLawPass,
        imported: tuple[str, ast.alias],
        resolve: Callable[[str, str], p.Infra.RopePyName | None],
        inherited: Callable[
            [tuple[str, ast.alias], str, p.Infra.RopePyName, p.Infra.RopePyName],
            bool,
        ],
    ) -> str | None:
        """Prove that the role-eligible public route preserves native identity.

        Returns:
            The own public namespace, or no identity-preserving route.

        """
        module, alias = imported
        root = cls._import_law_root_alias_source(state, module, alias)
        if root is None:
            return None
        original = resolve(module, alias.name)
        local = resolve(root, alias.asname or alias.name)
        if original is None or local is None:
            return None
        runtime = FlextInfraUtilitiesRopeRuntime
        if runtime.semantic_module(original.get_object()) != runtime.semantic_module(
            local.get_object()
        ):
            return None
        return (
            root
            if FlextInfraUtilitiesRopeRuntime.same_name(original, local)
            or inherited(imported, root, original, local)
            else None
        )

    @classmethod
    def _import_law_consumed_facade_paths(
        cls, state: p.Infra.ImportLawPass, bound: str
    ) -> tuple[t.StrTuple, ...] | None:
        """Read complete attribute paths reached through the module import.

        Direct class-value reads retain their original identity. Lexically
        shadowed arguments and locals never participate in the import rewrite.

        Returns:
            Consumed member paths, or no identity-preserving class-value route.

        """
        bindings, globals_ = cls._import_law_root_alias_lexical_bindings(
            state, frozenset((bound,))
        )
        paths: set[t.StrTuple] = set()
        for node in ast.walk(state.tree):
            if not (
                isinstance(node, ast.Name)
                and isinstance(node.ctx, ast.Load)
                and node.id == bound
            ):
                continue
            owner = cls._import_law_enclosing_scope(node, state.parents)
            visible = True
            while owner is not None:
                if bound in globals_.get(id(owner), ()):
                    break
                if bound in bindings.get(id(owner), ()):
                    visible = False
                    break
                owner = cls._import_law_enclosing_scope(owner, state.parents)
                while isinstance(owner, ast.ClassDef):
                    owner = cls._import_law_enclosing_scope(owner, state.parents)
            if not visible:
                continue
            current: ast.expr = node
            path: list[str] = []
            parent = state.parents.get(id(current))
            while isinstance(parent, ast.Attribute) and parent.value is current:
                path.append(parent.attr)
                current = parent
                parent = state.parents.get(id(current))
            if not path:
                return None
            paths.add(tuple(path))
        return tuple(sorted(paths))

    @classmethod
    def _import_law_duplicate_alias(
        cls,
        state: p.Infra.ImportLawPass,
        imported: tuple[ast.ImportFrom, ast.alias],
        bindings: MutableMapping[tuple[int, str], tuple[str, str, ast.ImportFrom]],
        resolve: Callable[[str, str], p.Infra.RopePyName | None],
    ) -> bool:
        """Reject competing native identities before eliminating a duplicate.

        A repeated import goes only when the earlier one always runs before it:
        an import inside one branch never replaces an import outside it, nor one
        in the other branch.

        Returns:
            Whether the same native provider is already bound wherever the alias is.

        Raises:
            ValueError: If one facade binding names different or unknown objects.

        """
        node, alias = imported
        bound = alias.asname or alias.name
        if bound not in c.Infra.ALIAS_NAMES | c.Infra.IMPORT_LAW_ROOT_SINGLETONS:
            return False
        key = id(cls._import_law_enclosing_scope(node, state.parents)), bound
        current = node.module or "", alias.name
        known = bindings.get(key)
        if known is None:
            bindings[key] = *current, node
            return False
        previous = known[0], known[1]
        binding = None if current == previous else resolve(*current)
        if current != previous and (
            binding is None
            or not FlextInfraUtilitiesRopeRuntime.same_name(binding, resolve(*previous))
        ):
            msg = (
                f"{state.scope.file_path}: ambiguous facade binding {bound}: "
                f"{previous} and {current}"
            )
            raise ValueError(msg)
        branch = cls._import_law_branch(node, state.parents)
        bound_in = cls._import_law_branch(known[2], state.parents)
        if branch[: len(bound_in)] == bound_in:
            return True
        if bound_in[: len(branch)] == branch:
            bindings[key] = *current, node
        return False

    @staticmethod
    def _import_law_branch(
        node: ast.AST, parents: Mapping[int, ast.AST]
    ) -> tuple[tuple[int, str], ...]:
        """Locate the block of one statement inside its module, class or function.

        Returns:
            The enclosing compound statements, outermost first, each with the
            field that holds the statement.

        """
        path: list[tuple[int, str]] = []
        child, current = node, parents.get(id(node))
        while current is not None and not isinstance(
            current, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            path.extend(
                (id(current), field)
                for field, value in ast.iter_fields(current)
                if isinstance(value, list) and any(item is child for item in value)
            )
            child, current = current, parents.get(id(current))
        return tuple(reversed(path))

    @classmethod
    def _import_law_local_definitions(cls, tree: ast.Module) -> Mapping[str, ast.stmt]:
        """Find bindings defined by this module's top-level declarations.

        Returns:
            The resulting ``Mapping[str, ast.stmt]``.

        """
        return cls._module_bindings(
            ast.Module(
                body=[
                    statement
                    for statement in tree.body
                    if not isinstance(statement, c.Infra.AST_IMPORT_TYPES)
                ],
                type_ignores=[],
            ),
        )

    @classmethod
    def _import_law_root_alias_binding_edits(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
    ) -> Sequence[tuple[int, int, Sequence[str]]]:
        """Bind root aliases a module reads but never binds; drop self-imports.

        A facade letter or root singleton the module reads, binds nowhere and
        its namespace root publishes is imported from that root; an alias the
        module imports from its own root while also defining it at module level
        is dropped, because the module owns it.

        Returns:
            The resulting ``Sequence[tuple[int, int, Sequence[str]]]``.

        """
        scope = state.scope
        defined = cls._import_law_local_definitions(state.tree)
        edits: MutableSequence[tuple[int, int, Sequence[str]]] = []
        for node in state.imports:
            if (
                not isinstance(node, ast.ImportFrom)
                or node.level
                or node.module != scope.namespace
                or cls._import_law_enclosing_scope(node, state.parents) is not None
            ):
                continue
            kept = [
                alias
                for alias in node.names
                if (alias.asname or alias.name) not in defined
            ]
            if len(kept) == len(node.names):
                continue
            indent = cls._import_law_line_indent(lines[node.lineno - 1])
            clauses = ", ".join(cls._import_law_clause(alias) for alias in kept)
            edits.append(
                (
                    node.lineno,
                    cls._import_law_end_line(node),
                    (f"{indent}from {scope.namespace} import {clauses}",)
                    if kept
                    else (
                        (f"{indent}pass",)
                        if isinstance(parent := state.parents.get(id(node)), ast.If)
                        and parent.body == [node]
                        else ()
                    ),
                ),
            )
        root_names = (
            ()
            if scope.bootstrap_dependency
            else tuple(sorted(cls._import_law_unbound_root_aliases(state)))
        )
        if root_names:
            anchor = cls._import_law_import_anchor(state.tree)
            edits.append(
                (
                    anchor + 1,
                    anchor,
                    (f"from {scope.namespace} import {', '.join(root_names)}",),
                ),
            )
        return edits

    @classmethod
    def _import_law_unbound_root_aliases(
        cls, state: p.Infra.ImportLawPass
    ) -> frozenset[str]:
        """Return root aliases whose reads resolve beyond their lexical scope.

        Returns:
            The resulting ``frozenset[str]``.

        Raises:
            ValueError: If a loaded alias requires a forbidden reverse import.

        """
        scope = state.scope
        aliases = frozenset(
            name
            for name in c.Infra.ALIAS_NAMES | c.Infra.IMPORT_LAW_ROOT_SINGLETONS
            if name in state.root_exports
            and name not in scope.own_exports
            and name != scope.family_letter
            and name not in scope.facade_dependencies
        )
        reads = tuple(
            node
            for node in ast.walk(state.tree)
            if isinstance(node, ast.Name)
            and isinstance(node.ctx, ast.Load)
            and node.id in aliases
        )
        if not reads:
            return frozenset()
        bindings = cls._import_law_root_alias_lexical_bindings(
            state, frozenset(node.id for node in reads)
        )
        missing = frozenset(
            node.id
            for node in reads
            if cls._import_law_root_alias_read_is_unbound(node, state, bindings)
        )
        for name in missing:
            provider = state.root_exports[name]
            if (
                (
                    provider == scope.namespace
                    or provider.startswith(f"{scope.namespace}.")
                )
                and cls.module_import_layer(provider, namespace=scope.namespace)
                > scope.layer
                and cls._import_law_runtime_uses(state, name)
            ):
                msg = (
                    f"{scope.file_path}: unbound runtime alias {name} requires "
                    "a forbidden reverse namespace import"
                )
                raise ValueError(msg)
        return missing

    @classmethod
    def _import_law_root_alias_lexical_bindings(
        cls,
        state: p.Infra.ImportLawPass,
        names: frozenset[str],
    ) -> tuple[Mapping[int, set[str]], Mapping[int, set[str]]]:
        """Record where each scope binds or declares global one of ``names``.

        Finding the scope of a node climbs its parents, so only a node that
        binds a requested name pays for it.

        Returns:
            The per-scope bound and global name sets used by read resolution.

        """
        bound: dict[int, set[str]] = {}
        globals_: dict[int, set[str]] = {}
        for node in ast.walk(state.tree):
            if isinstance(node, ast.Nonlocal):
                continue
            found = names.intersection(
                FlextInfraUtilitiesSemanticCutoverBindings.bound_identifiers(node)
            )
            if not found:
                continue
            owner = cls._import_law_enclosing_scope(node, state.parents) or state.tree
            scopes = globals_ if isinstance(node, ast.Global) else bound
            scopes.setdefault(id(owner), set()).update(found)
        return bound, globals_

    @classmethod
    def _import_law_root_alias_read_is_unbound(
        cls,
        node: ast.Name,
        state: p.Infra.ImportLawPass,
        bindings: tuple[Mapping[int, set[str]], Mapping[int, set[str]]],
    ) -> bool:
        """Resolve a loaded name through lexical owners and explicit global edges.

        Returns:
            Whether this exact read reaches an unbound module-level name.

        """
        bound, globals_ = bindings
        owner = cls._import_law_enclosing_scope(node, state.parents)
        while owner is not None:
            if node.id in globals_.get(id(owner), ()):
                break
            if node.id in bound.get(id(owner), ()):
                break
            owner = cls._import_law_enclosing_scope(owner, state.parents)
            # Class dictionaries do not enclose methods.
            while isinstance(owner, ast.ClassDef):
                owner = cls._import_law_enclosing_scope(owner, state.parents)
        else:
            return node.id not in bound.get(id(state.tree), ())
        return node.id in globals_.get(id(owner), ()) and node.id not in bound.get(
            id(state.tree), ()
        )

    @staticmethod
    def _import_law_import_anchor(tree: ast.Module) -> int:
        """Return the line after which a new module-level import belongs.

        Returns:
            The last line of the leading docstring and import block.

        """
        anchor = 0
        for index, statement in enumerate(tree.body):
            is_docstring = (
                index == 0
                and isinstance(statement, ast.Expr)
                and isinstance(statement.value, ast.Constant)
                and isinstance(statement.value.value, str)
            )
            if not is_docstring and not isinstance(statement, c.Infra.AST_IMPORT_TYPES):
                break
            anchor = statement.end_lineno or statement.lineno
        return anchor

    @classmethod
    def _import_law_root_alias_source(
        cls,
        state: p.Infra.ImportLawPass,
        module: str,
        alias: ast.alias,
    ) -> str | None:
        """Return the namespace root when one binding is a root alias.

        Facade declarations and their runtime dependencies retain external
        providers instead of importing the facade they are constructing.
        Renamed facade letters retain their original provider and binding until
        a semantic reference cutover can remove the local alias atomically.

        Returns:
            The namespace root, or ``None`` when the binding is no root alias.

        """
        scope = state.scope
        if scope.bootstrap_dependency:
            return None
        bound = alias.asname or alias.name
        aliases = c.Infra.ALIAS_NAMES | c.Infra.IMPORT_LAW_ROOT_SINGLETONS
        if bound != alias.name and (alias.name in aliases or bound not in aliases):
            # The imported letter owns the role, not its local spelling: m as tm
            # is still models even when the root publishes tm as matchers.
            # A shared provider module also does not prove two exports identical.
            return None
        published = state.root_exports.get(bound)
        if module == scope.namespace or published is None:
            return None
        renamed_external = alias.name != bound and not published.startswith(
            f"{scope.namespace}.",
        )
        # A root re-exporting an external package's name also routes the
        # imports from that package's submodules; native identity decides.
        external_member = not published.startswith(
            f"{scope.namespace}."
        ) and module.startswith(f"{published}.")
        different_provider = (bound not in aliases or alias.name != bound) and (
            published != module and not external_member
        )
        # An own letter published by a later layer is a reverse import: the
        # upstream provider stays.
        reverse = (
            published == scope.namespace or published.startswith(f"{scope.namespace}.")
        ) and cls.module_import_layer(
            published, namespace=scope.namespace
        ) > scope.layer
        if renamed_external or different_provider or reverse:
            return None
        if (
            bound in scope.own_exports
            or bound == scope.family_letter
            or bound in scope.facade_dependencies
            or any(
                isinstance(reference, ast.Name) and reference.id == bound
                for declaration in state.tree.body
                if isinstance(declaration, c.Infra.AST_DEFINITION_TYPES)
                for parameter in declaration.type_params
                if isinstance(parameter, ast.TypeVar) and parameter.bound is not None
                for reference in ast.walk(parameter.bound)
            )
        ):
            # Retain a declaration's own role, provider and type-parameter inputs.
            return None
        return scope.namespace


__all__: list[str] = ["FlextInfraUtilitiesImportLawRoutes"]
