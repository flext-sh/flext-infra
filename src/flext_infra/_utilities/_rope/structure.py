"""Rope-native structural and static-analysis fact boundary (no stdlib AST).

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Mapping, MutableSequence, Sequence
from contextlib import suppress
from pathlib import Path

from flext_infra import c, m, p, t
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeSourceBasesAliases,
    FlextInfraUtilitiesRopeSourceBindingCollector,
)


class FlextInfraUtilitiesRopeStructure:
    """Expose one Rope-owned fact pass to every structural detector."""

    @staticmethod
    def logical_statements(source: str) -> Sequence[p.Infra.LogicalStatement]:
        """Return Rope logical regions with scope and TYPE_CHECKING context.

        Returns:
            Rope logical regions with scope and TYPE_CHECKING context.

        Raises:
            TypeError: If Rope's source analyzer does not satisfy its contracts.

        """
        if not source:
            return ()
        lines = FlextInfraUtilitiesRopeRuntime.runtime_callable(
            "rope.base.codeanalyze",
            "SourceLinesAdapter",
        )(source)
        if not isinstance(lines, p.Infra.RopeSourceLines):
            msg = "Rope source lines do not satisfy their source contract"
            raise TypeError(msg)
        finder = FlextInfraUtilitiesRopeRuntime.runtime_callable(
            "rope.base.codeanalyze",
            "LogicalLineFinder",
        )(lines)
        if not isinstance(finder, p.Infra.RopeLogicalLineFinder):
            msg = "Rope logical line finder does not satisfy its region contract"
            raise TypeError(msg)
        statements: MutableSequence[p.Infra.LogicalStatement] = []
        enclosers: MutableSequence[tuple[int, c.Infra.RopeScopeKind, str]] = []
        type_checking_guards: MutableSequence[int] = []
        for start, end in finder.generate_regions():
            # Rope hands lines back without their newline; a multi-line logical
            # statement must keep its line breaks so a trailing comment on one
            # line cannot swallow the rest and offsets stay real source offsets.
            text = "\n".join(lines.get_line(n) for n in range(start, end + 1))
            indent = len(text) - len(text.lstrip())
            FlextInfraUtilitiesRopeStructure._pop_exited_enclosers(enclosers, indent)
            while type_checking_guards and indent <= type_checking_guards[-1]:
                type_checking_guards.pop()
            kind, name = (
                (enclosers[-1][1], enclosers[-1][2])
                if enclosers
                else (c.Infra.RopeScopeKind.MODULE, "")
            )
            category = FlextInfraUtilitiesRopeStructure._categorize(text)
            statements.append(
                m.Infra.LogicalStatement(
                    line=start,
                    end_line=end,
                    start_offset=lines.get_line_start(start),
                    end_offset=lines.get_line_end(end),
                    indent=indent,
                    category=category,
                    enclosing_kind=kind,
                    enclosing_name=name,
                    type_checking_guarded=bool(type_checking_guards),
                    text=text,
                ),
            )
            FlextInfraUtilitiesRopeStructure._push_encloser(
                enclosers=enclosers,
                category=category,
                indent=indent,
                text=text,
            )
            # All detectors consume this single guard fact.
            if (
                category == c.Infra.StatementCategory.IF_GUARD
                and FlextInfraUtilitiesRopeStructure.opens_type_checking(text)
            ):
                type_checking_guards.append(indent)
        return tuple(statements)

    @staticmethod
    def opens_type_checking(text: str) -> bool:
        """Return whether one logical-line region opens a TYPE_CHECKING branch.

        Returns:
            Whether one logical-line region opens a TYPE_CHECKING branch.

        """
        if "TYPE_CHECKING" not in text:
            return False
        collector = FlextInfraUtilitiesRopeSourceBindingCollector
        # Only a branch without its body needs one before Python can parse it.
        for body in ("", "\n pass"):
            with suppress(SyntaxError):
                return any(
                    isinstance(node, ast.If) and collector.type_checking_test(node.test)
                    for node in ast.parse(f"{text.strip()}{body}").body
                )
        return False

    @staticmethod
    def _pop_exited_enclosers(
        enclosers: MutableSequence[tuple[int, c.Infra.RopeScopeKind, str]],
        indent: int,
    ) -> None:
        """Drop enclosers whose body the current indentation has left."""
        while enclosers and indent <= enclosers[-1][0]:
            enclosers.pop()

    @staticmethod
    def _push_encloser(
        *,
        enclosers: MutableSequence[tuple[int, c.Infra.RopeScopeKind, str]],
        category: c.Infra.StatementCategory,
        indent: int,
        text: str,
    ) -> None:
        """Record a ``class``/``def`` header as an enclosing scope for its body."""
        if category == c.Infra.StatementCategory.CLASS_DEF:
            enclosers.append((
                indent,
                c.Infra.RopeScopeKind.CLASS,
                FlextInfraUtilitiesRopeStructure.header_name(text),
            ))
        elif category == c.Infra.StatementCategory.FUNC_DEF:
            enclosers.append((
                indent,
                c.Infra.RopeScopeKind.FUNCTION,
                FlextInfraUtilitiesRopeStructure.header_name(text),
            ))

    @staticmethod
    def header_name(text: str) -> str:
        """Return the declared name from a ``class``/``def`` header line.

        Returns:
            The declared name from a ``class``/``def`` header line.

        """
        stripped = text.strip().removeprefix("async ").strip()
        body = stripped.split(maxsplit=1)[1] if " " in stripped else ""
        for separator in ("(", ":", "["):
            body = body.split(separator, maxsplit=1)[0]
        return body.strip()

    @staticmethod
    def _categorize(text: str) -> c.Infra.StatementCategory:
        """Classify one statement by its leading token (lexical, no AST).

        Returns:
            The resulting ``c.Infra.StatementCategory``.

        """
        stripped = text.strip()
        first = stripped.split(maxsplit=1)[0] if stripped else ""
        keyword_map = {
            "import": c.Infra.StatementCategory.IMPORT,
            "from": c.Infra.StatementCategory.FROM_IMPORT,
            "type": c.Infra.StatementCategory.TYPE_ALIAS,
            "class": c.Infra.StatementCategory.CLASS_DEF,
            "def": c.Infra.StatementCategory.FUNC_DEF,
            "async": c.Infra.StatementCategory.FUNC_DEF,
            "if": c.Infra.StatementCategory.IF_GUARD,
        }
        if first in keyword_map:
            return keyword_map[first]
        return FlextInfraUtilitiesRopeStructure._categorize_expression(stripped)

    @staticmethod
    def _categorize_expression(stripped: str) -> c.Infra.StatementCategory:
        """Classify a non-keyword statement.

        Returns:
            The resulting ``c.Infra.StatementCategory``.

        Raises:
            TypeError: If Rope Worder does not expose native annotation boundaries.

        """
        head = FlextInfraUtilitiesRopeStructure._assignment_head(stripped)
        if head is not None:
            return (
                c.Infra.StatementCategory.ANN_ASSIGN
                if ":" in head
                else c.Infra.StatementCategory.ASSIGN
            )
        if FlextInfraUtilitiesRopeStructure._string_literal_headed(stripped):
            # Docstrings carry parentheses in their prose; they are inert
            # string-literal expressions, never executable calls.
            return c.Infra.StatementCategory.OTHER
        if ":" in stripped:
            words = FlextInfraUtilitiesRopeRuntime.runtime_callable(
                "rope.base.worder", "Worder"
            )(stripped, handle_ignores=True)
            if not isinstance(words, p.Infra.RopeWorder):
                message = "Rope Worder does not expose native annotation boundaries"
                raise TypeError(message)
            begin, end = words.get_word_range(0)
            if (
                begin == 0
                and stripped[begin:end].isidentifier()
                and stripped[end:].lstrip().startswith(":")
            ):
                return c.Infra.StatementCategory.ANN_ASSIGN
        return (
            c.Infra.StatementCategory.CALL
            if "(" in stripped
            else c.Infra.StatementCategory.OTHER
        )

    @staticmethod
    def _string_literal_headed(stripped: str) -> bool:
        """Return whether a statement starts with a string literal.

        Returns:
            Whether a statement starts with a string literal.

        """
        index = 0
        while index < len(stripped) and stripped[index].lower() in "rbfu":
            index += 1
        return index < len(stripped) and stripped[index] in "'\""

    @staticmethod
    def _assignment_head(stripped: str) -> str | None:
        """Return the target side of a top-level assignment.

        Returns:
            The target side of a top-level assignment.

        """
        depth = 0
        quote = ""
        for index, char in enumerate(stripped):
            if quote:
                if char == quote:
                    quote = ""
            elif char in {"'", '"'}:
                quote = char
            elif char in "([{":
                depth += 1
            elif char in ")]}":
                depth -= 1
            elif char == "=" and depth == 0:
                following = stripped[index + 1] if index + 1 < len(stripped) else ""
                previous = stripped[index - 1] if index else ""
                if following != "=" and previous not in {"=", "!", "<", ">"}:
                    return stripped[:index]
        return None

    @staticmethod
    def target_name(statement: p.Infra.LogicalStatement) -> str:
        """Return a simple assignment/annotation target name, or empty.

        Returns:
            A simple assignment/annotation target name, or empty.

        """
        head = FlextInfraUtilitiesRopeStructure._assignment_head(statement.text.strip())
        source = head if head is not None else statement.text.strip()
        name = source.split(":", maxsplit=1)[0].strip()
        return name if name.isidentifier() else ""

    @staticmethod
    def class_base_names(statement: p.Infra.LogicalStatement) -> t.Infra.StrSet:
        """Return terminal base-class names from a class header.

        Returns:
            Terminal base-class names from a class header.

        """
        stripped = statement.text.strip()
        open_paren = stripped.find("(")
        close_paren = stripped.rfind(")")
        if open_paren < 0 or close_paren <= open_paren:
            return set()
        return {
            terminal
            for part in stripped[open_paren + 1 : close_paren].split(",")
            if (item := part.strip())
            if (terminal := item.split("[", maxsplit=1)[0].strip().rsplit(".", 1)[-1])
        }

    @classmethod
    def _binding_expression(cls, text: str) -> str | None:
        """Admit the dotted-name grammar before native lexical evaluation.

        Returns:
            The normalized native binding expression, or ``None``.

        """
        parts = tuple(part.strip() for part in text.split("."))
        return ".".join(parts) if all(part.isidentifier() for part in parts) else None

    @classmethod
    def stable_binding_chain(
        cls,
        frame: tuple[p.Infra.RopeProject, p.Infra.RopePyModule, p.Infra.RopeScope],
        expression: str,
        offset: int,
        sources: Mapping[Path, str],
        *,
        visited: frozenset[tuple[str, str]] = frozenset(),
    ) -> bool:
        """Reject rebound receivers, intermediate owners, and imported alias chains.

        ``frame`` carries the Rope project, the module owning the expression,
        and the lexical scope the expression resolves in.

        Returns:
            The resulting ``bool``.

        """
        project, module, scope = frame
        binding = cls._chain_base_binding(
            frame, expression, offset, sources, visited=visited
        )
        if binding is None:
            return False
        chain = cls._chain_module_text(module, sources)
        if chain is None:
            return False
        path, text = chain
        routes = FlextInfraUtilitiesRopeSourceBasesAliases.lazy_module_aliases(
            module.get_name(), path, text, project=project, pymodule=module
        )
        if not cls.single_reaching_binding(module, scope, expression, offset, routes):
            return False
        if not cls._chain_alias_and_assignment_proven(
            project, binding, expression, routes, sources
        ):
            return False
        if isinstance(binding, p.Infra.RopeImportedName):
            return cls.chain_imported_binding(
                project, binding, sources, visited=visited
            )
        return cls._chain_declaration_stable(
            project, binding, expression, sources, visited=visited
        )

    @classmethod
    def _chain_base_binding(
        cls,
        frame: tuple[p.Infra.RopeProject, p.Infra.RopePyModule, p.Infra.RopeScope],
        expression: str,
        offset: int,
        sources: Mapping[Path, str],
        *,
        visited: frozenset[tuple[str, str]],
    ) -> p.Infra.RopePyName | None:
        """Resolve the chain's base binding for one attribute or name expression.

        Returns:
            The resolved base binding, or ``None`` when the receiver chain is
            rebound, opaque, or the expression is neither attribute nor name.

        """
        scope = frame[2]
        normalized = cls._binding_expression(expression)
        if normalized is None:
            return None
        receiver, separator, _attribute = normalized.rpartition(".")
        if separator and not cls.stable_binding_chain(
            frame, receiver, offset, sources, visited=visited
        ):
            return None
        return FlextInfraUtilitiesRopeRuntimeModules.expression_name(scope, normalized)

    @staticmethod
    def _chain_module_text(
        module: p.Infra.RopeParsedModule,
        sources: Mapping[Path, str],
    ) -> tuple[Path, str] | None:
        """Locate the module source text inside the authenticated closure.

        Untouched consumers resolve through the project's authenticated
        snapshot instead of the planned working map. A folder resource
        without its initializer text in the closure is unavailable, never
        read directly.

        Returns:
            The module path and snapshot text, or ``None`` when unavailable.

        """
        resource = module.get_resource()
        if resource is None:
            return None
        path = Path(resource.real_path).resolve()
        if path.is_dir():
            path /= c.Infra.INIT_PY
        text = sources.get(path)
        if text is not None:
            return path, text
        if not FlextInfraUtilitiesRopeRuntimeTypes.file_resource(resource):
            return None
        return path, resource.read()

    @classmethod
    def _chain_alias_and_assignment_proven(
        cls,
        project: p.Infra.RopeProject,
        binding: p.Infra.RopePyName,
        expression: str,
        routes: Mapping[str, str],
        sources: Mapping[Path, str],
    ) -> bool:
        """Hold the lazy alias route and the single-assignment contract.

        Returns:
            Whether the alias route agrees with the binding and the binding is
            assigned exactly once or declares a lazy type alias.

        """
        if expression.isidentifier() and expression in routes:
            route = FlextInfraUtilitiesRopeRuntime.require_semantic_module(
                project.get_module(routes[expression])
            )
            target = route.get_attribute(expression)
            if not FlextInfraUtilitiesRopeRuntimeModules.same_name(
                target, binding
            ) and (
                not FlextInfraUtilitiesRopeRuntime.abstract_class(target.get_object())
                or target.get_object() is not binding.get_object()
            ):
                return False
        if (
            isinstance(binding, p.Infra.RopeAssignedName)
            and len(binding.assignments) != 1
        ):
            context = cls._chain_holder_context(binding, sources)
            if binding.assignments or context is None:
                return False
            _holder, line, text = context
            # Rope records no assigned value for lazy PEP 695 aliases.
            return any(
                isinstance(node, ast.TypeAlias) and node.lineno == line
                for node in ast.walk(ast.parse(text))
            )
        return True

    @classmethod
    def chain_imported_binding(
        cls,
        project: p.Infra.RopeProject,
        binding: p.Infra.RopeImportedName,
        sources: Mapping[Path, str],
        *,
        visited: frozenset[tuple[str, str]],
    ) -> bool:
        """Follow an imported name to its defining module and continue there.

        Returns:
            Whether the imported binding chain stays stable at its origin.

        """
        imported = binding.imported_module.get_object()
        imported = imported.get_module()
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(imported):
            return False
        key = (
            binding.imported_module.importing_module.get_name(),
            binding.imported_name,
        )
        if key in visited:
            return False
        imported_scope = imported.get_scope()
        chain = cls._chain_module_text(imported, sources)
        if chain is None:
            return False
        imported_text = chain[1]
        value = binding.get_object()
        if FlextInfraUtilitiesRopeRuntimeTypes.pymodule(value) and (
            value.get_name() == f"{imported.get_name()}.{binding.imported_name}"
        ):
            # A from-import may publish a submodule without a declaration in
            # its package initializer. Rope lists submodules among package
            # structural attributes, so an implicit route is only unproven
            # when the initializer source itself declares the same name.
            rebound = cls._initializer_declares(
                imported_text,
                binding.imported_name,
            )
            return not rebound and cls._chain_module_text(value, sources) is not None
        return cls.stable_binding_chain(
            (project, imported, imported_scope),
            binding.imported_name,
            len(imported_text),
            sources,
            visited=visited | {key},
        )

    @classmethod
    def _chain_declaration_stable(
        cls,
        project: p.Infra.RopeProject,
        binding: p.Infra.RopePyName,
        expression: str,
        sources: Mapping[Path, str],
        *,
        visited: frozenset[tuple[str, str]],
    ) -> bool:
        """Hold the definition site of the resolved binding against rebinds.

        Returns:
            Whether the binding's single declaration stays stable at its owner.

        """
        holder_context = cls._chain_holder_context(binding, sources)
        if (
            holder_context is None
            or isinstance(binding, p.Infra.RopeImportedModule)
            or FlextInfraUtilitiesRopeRuntimeTypes.parameter_name(binding)
        ):
            return holder_context is not None
        holder, line, holder_text = holder_context
        chased = cls._chain_holder_declaration(
            holder, holder_text, line, expression.rpartition(".")[-1]
        )
        if chased is None:
            return False
        declaration, holder_offset, holder_scope = chased
        if not (
            isinstance(binding, p.Infra.RopeAssignedName)
            and declaration.category
            in {
                c.Infra.StatementCategory.ASSIGN,
                c.Infra.StatementCategory.ANN_ASSIGN,
            }
        ):
            return True
        pattern = (
            "${binding_target}: ${binding_annotation} = ${binding_value}"
            if declaration.category == c.Infra.StatementCategory.ANN_ASSIGN
            else "${binding_target} = ${binding_value}"
        )
        regions = tuple(
            FlextInfraUtilitiesRopeRuntimeRefactors.semantic_capture_region(
                holder, match, "binding_value"
            )
            for match in tuple(
                FlextInfraUtilitiesRopeRuntimeRefactors.semantic_finder(
                    holder, arguments={}
                ).get_matches(pattern, {})
            )
            if declaration.start_offset <= match.get_region()[0]
            and match.get_region()[1] <= declaration.end_offset
        )
        if len(regions) != 1:
            return False
        first, last = regions[0]
        value = cls._binding_expression(holder_text[first:last])
        if value is None or cls._names_builtin(holder_scope, value):
            # A sole unconditional declaration whose value is not a dotted
            # name, or is a builtin, has no alias hop to chase: the binding is
            # already proven stable by the single-reaching-declaration proof.
            return True
        # The guard keys the link chased next (the assigned value), never the
        # link already proven: an import hop records (module, name) before this
        # declaration hop holds that same name, which is one chain, not a cycle.
        key = (holder.get_name(), value)
        return key not in visited and cls.stable_binding_chain(
            (project, holder, holder_scope),
            value,
            holder_offset,
            sources,
            visited=visited | {key},
        )

    @staticmethod
    def _names_builtin(scope: p.Infra.RopeScope, name: str) -> bool:
        """Report whether the name reaches a builtin that nothing shadows.

        Returns:
            Whether no declaration or import binds the name in the scope.

        """
        target = FlextInfraUtilitiesRopeRuntimeModules.expression_name(scope, name)
        return (
            name in c.Infra.DUPLICATE_BUILTIN_NAMES
            and target is not None
            and not isinstance(target, p.Infra.RopeImportedName)
            and target.get_definition_location() == (None, None)
        )

    @classmethod
    def _chain_holder_context(
        cls,
        binding: p.Infra.RopePyName,
        sources: Mapping[Path, str],
    ) -> tuple[p.Infra.RopePyModule, int | None, str] | None:
        """Locate one binding's definition inside the authenticated closure.

        Untouched definition sites resolve through the project's
        authenticated snapshot instead of the planned working map.

        Returns:
            The defining module, its line, and the snapshot text, or ``None``
            when the definition site is unavailable or uncaptured.

        """
        holder, line = binding.get_definition_location()
        if holder is None:
            return None
        holder = holder.get_module()
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(holder):
            return None
        chain = cls._chain_module_text(holder, sources)
        if chain is None:
            return None
        if line is None:
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            aliases = tuple(
                node.lineno
                for node in ast.walk(ast.parse(chain[1]))
                if isinstance(node, ast.TypeAlias)
                and runtime.same_name(
                    binding,
                    runtime.expression_name(
                        runtime.scope_at(
                            holder, holder.lines.get_line_start(node.lineno)
                        ),
                        node.name.id,
                    ),
                )
            )
            if len(aliases) == 1:
                (line,) = aliases
        return holder, line, chain[1]

    @classmethod
    def _initializer_declares(cls, text: str, name: str) -> bool:
        """Report whether an initializer source binds ``name`` at module level.

        Rope lists package submodules among structural attributes, so the
        implicit from-import route of a submodule is only unproven when the
        initializer's own declared statements bind the same name.

        Returns:
            Whether a module-level initializer statement binds ``name``.

        """
        return any(
            name in cls._statement_bound_names(row.text)
            for row in FlextInfraUtilitiesRopeStructure.logical_statements(text)
            if row.enclosing_kind == c.Infra.RopeScopeKind.MODULE
            and row.category
            in {
                c.Infra.StatementCategory.ASSIGN,
                c.Infra.StatementCategory.ANN_ASSIGN,
                c.Infra.StatementCategory.IMPORT,
                c.Infra.StatementCategory.FROM_IMPORT,
            }
        )

    @staticmethod
    def _statement_bound_names(text: str) -> frozenset[str]:
        """Return the names one module-level statement binds.

        Returns:
            The declared binding names of the statement, parsed once
            through Rope's native module boundary.

        """
        isolated = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            None,
            text.strip(),
        )
        return frozenset(isolated.get_scope().get_defined_names())

    @classmethod
    def _chain_holder_declaration(
        cls,
        holder: p.Infra.RopePyModule,
        holder_text: str,
        line: int | None,
        name: str,
    ) -> tuple[p.Infra.LogicalStatement, int, p.Infra.RopeScope] | None:
        """Prove the holder's declaration is the single reaching definition.

        Returns:
            The declaration, its offset, and the holder lexical scope, or
            ``None`` when the declaration is absent or ambiguous.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        declaration = next(
            (
                row
                for row in FlextInfraUtilitiesRopeStructure.logical_statements(
                    holder_text
                )
                if row.line <= (line or 0) <= row.end_line
            ),
            None,
        )
        if declaration is None:
            return None
        holder_offset = declaration.start_offset
        holder_scope = runtime.scope_at(holder, holder_offset, declaration_line=line)
        if not cls.single_reaching_binding(
            holder,
            holder_scope,
            name,
            len(holder_text),
        ):
            return None
        return declaration, holder_offset, holder_scope

    @classmethod
    def single_reaching_binding(
        cls,
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        expression: str,
        offset: int,
        declared_routes: Mapping[str, str] | None = None,
    ) -> bool:
        """Prove one unconditional declaration instead of Rope's last assignment.

        Returns:
            The resulting ``bool``.

        """
        declarations = cls.single_reaching_declarations(module, scope, expression)
        if "." in expression:
            return not declarations
        if len(declarations) != 1:
            return False
        declaration, start = declarations[0]
        if start >= offset and not (
            scope.get_kind() != c.Infra.RopeScopeKind.MODULE
            and declaration.enclosing_kind == c.Infra.RopeScopeKind.MODULE
        ):
            return False
        return cls._declaration_reaches_unconditionally(
            module, scope, declaration, expression, declared_routes
        )

    @classmethod
    def _occurrence_is_imported(
        cls,
        module: p.Infra.RopePyModule,
        row: p.Infra.LogicalStatement,
        expression: str,
    ) -> bool:
        """Report whether the statement imports the expression into scope.

        Returns:
            Whether the import statement's module scope defines the
            expression.

        Raises:
            TypeError: If the parsed module lacks its native source graph.

        """
        if row.category not in {
            c.Infra.StatementCategory.IMPORT,
            c.Infra.StatementCategory.FROM_IMPORT,
        }:
            return False
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module):
            msg = "native import occurrence has no source-module graph"
            raise TypeError(msg)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        imported_module = runtime.build_string_module(
            module.pycore.project, row.text.strip()
        )
        imported_scope = imported_module.get_scope()
        return expression in imported_scope.get_defined_names()

    @classmethod
    def single_reaching_declarations(
        cls,
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        expression: str,
    ) -> Sequence[tuple[p.Infra.LogicalStatement, int]]:
        """Collect the frame-local declarations competing with the expression.

        Returns:
            The declarations of the expression's spelling at the scope frame.

        """
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module):
            return ()
        source = module.source_code
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        rows = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        name = expression.rpartition(".")[-1]
        binding = runtime.expression_name(scope, expression)
        assignment_lines: frozenset[int | None] = (
            # An annotation without a value assigns nothing and has no value line.
            frozenset(
                assignment.get_lineno()
                for assignment in binding.assignments
                if assignment.ast_node is not None
            )
            if isinstance(binding, p.Infra.RopeAssignedName)
            else frozenset()
        )
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.lexical_occurrence_finder(
            module.pycore.project, name
        )
        declarations: list[tuple[p.Infra.LogicalStatement, int]] = []
        seen: set[tuple[int, int]] = set()
        for occurrence in finder.find_occurrences(pymodule=module):
            start, end = occurrence.get_primary_range()
            if cls._binding_expression(source[start:end]) != expression:
                continue
            row = next(
                (
                    statement
                    for statement in rows
                    if statement.start_offset
                    <= occurrence.offset
                    < statement.end_offset
                ),
                None,
            )
            if row is None:
                continue
            if not cls._occurrence_redefines(
                (module, scope),
                occurrence,
                row,
                expression,
                assignment_lines,
            ):
                continue
            # One import statement binds a name once, however often it spells it:
            # ``from m import x, x as y`` repeats ``x`` only as a source name.
            imported = row.category in {
                c.Infra.StatementCategory.IMPORT,
                c.Infra.StatementCategory.FROM_IMPORT,
            }
            key = row.start_offset, row.start_offset if imported else occurrence.offset
            if key not in seen:
                seen.add(key)
                declarations.append((row, occurrence.offset))
        if (
            expression.isidentifier()
            and scope.get_kind() == c.Infra.RopeScopeKind.FUNCTION
            and (local := scope.get_names().get(expression)) is not None
            and local is not module.get_scope().get_names().get(expression)
        ):
            # A name the function binds itself never reads the module binding;
            # ``global`` shares the module's own name and keeps both.
            return [
                declaration
                for declaration in declarations
                if declaration[0].enclosing_kind != c.Infra.RopeScopeKind.MODULE
            ]
        return declarations

    @classmethod
    def _occurrence_redefines(
        cls,
        frame: tuple[p.Infra.RopePyModule, p.Infra.RopeScope],
        occurrence: p.Infra.RopeOccurrence,
        row: p.Infra.LogicalStatement,
        expression: str,
        assignment_lines: frozenset[int | None],
    ) -> bool:
        """Classify one occurrence as a competing frame-local declaration.

        Args:
            frame: The queried Rope module and lexical scope frame.
            occurrence: The lexical occurrence of the expression.
            row: The logical statement containing the occurrence.
            expression: The full dotted binding expression.
            assignment_lines: Line numbers of the binding's assignments.

        Returns:
            Whether the occurrence writes, defines, imports, or deletes the
            expression inside the queried frame.

        """
        module, scope = frame
        binding = FlextInfraUtilitiesRopeRuntimeModules.expression_name(
            scope, expression
        )
        parameter = (
            binding is not None
            and FlextInfraUtilitiesRopeRuntimeTypes.parameter_name(binding)
        )
        found_scope = FlextInfraUtilitiesRopeRuntimeModules.scope_at(
            module,
            occurrence.offset,
            declaration_line=(
                row.line
                if row.category
                in {
                    c.Infra.StatementCategory.CLASS_DEF,
                    c.Infra.StatementCategory.FUNC_DEF,
                }
                and not parameter
                else None
            ),
        )
        if found_scope is not scope and (
            found_scope.get_kind() != c.Infra.RopeScopeKind.MODULE
            or cls._function_local(module, scope, expression)
        ):
            return False
        imported = cls._occurrence_is_imported(module, row, expression)
        _start, end = occurrence.get_word_range()
        if imported and module.source_code[end:].split(maxsplit=1)[:1] == ["as"]:
            # ``import X as Y`` binds only ``Y``; ``X`` names the source.
            return False
        assigned = (
            occurrence.is_defined()
            or (expression.isidentifier() and occurrence.lineno in assignment_lines)
            or cls._occurrence_writes_header_name(row, occurrence)
        )
        if row.category == c.Infra.StatementCategory.ANN_ASSIGN:
            assigned |= (
                cls._binding_expression(row.text.partition(":")[0]) == expression
            )
        if row.text.lstrip().startswith("del "):
            assigned = True
        return assigned or imported

    @staticmethod
    def _function_local(
        module: p.Infra.RopePyModule, scope: p.Infra.RopeScope, expression: str
    ) -> bool:
        """Report whether the function binds the expression's root for itself.

        Python makes such a name local to the whole function, so a module
        binding of the same spelling never reaches it. A ``global`` name keeps
        the module's own binding and is not local.

        Returns:
            Whether module declarations cannot reach the queried function.

        """
        if scope.get_kind() != c.Infra.RopeScopeKind.FUNCTION:
            return False
        root = expression.partition(".")[0]
        local = scope.get_names().get(root)
        return local is not None and local is not module.get_attributes().get(root)

    @staticmethod
    def _occurrence_writes_header_name(
        row: p.Infra.LogicalStatement,
        occurrence: p.Infra.RopeOccurrence,
    ) -> bool:
        """Report whether one header occurrence writes its expression.

        Rope's textual ``is_written`` misreads parameter annotations such as
        ``def write(marker: _Marker = _SENTINEL)``, where the annotated name
        textually precedes ``=`` without being an assignment target. The
        native statement tree owns the store-or-load verdict.

        Returns:
            Whether the occurrence carries a native ``Store`` context.

        """
        if row.category not in {
            c.Infra.StatementCategory.FUNC_DEF,
            c.Infra.StatementCategory.CLASS_DEF,
            c.Infra.StatementCategory.TYPE_ALIAS,
        }:
            return occurrence.is_written()
        prefix = len(row.text) - len(row.text.lstrip())
        source = row.text[prefix:]
        if source.rstrip().endswith(":"):
            source = f"{source.rstrip()}\n{' ' * (prefix + 4)}pass"
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return occurrence.is_written()
        relative = occurrence.get_word_range()[0] - row.start_offset - prefix
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Name)
                and node.col_offset == relative
                and isinstance(node.ctx, ast.Store)
            ):
                return True
        return False

    @staticmethod
    def _declaration_reaches_unconditionally(
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        declaration: p.Infra.LogicalStatement,
        expression: str,
        declared_routes: Mapping[str, str] | None,
    ) -> bool:
        """Report whether the declaration dominates the queried offset.

        Returns:
            Whether no conditional frame guards the declaration, allowing the
            declared lazy-module routes.

        """
        rows = tuple(
            row
            for row in FlextInfraUtilitiesRopeStructure.logical_statements(
                module.source_code
            )
            if (
                scope.get_kind() == c.Infra.RopeScopeKind.MODULE
                and row.enclosing_kind == c.Infra.RopeScopeKind.MODULE
            )
            or (
                scope.get_start() < row.line <= scope.get_end()
                and row.enclosing_kind == scope.get_kind()
                and row.enclosing_name == scope.pyobject.get_name()
            )
        )
        direct_indent = (
            0
            if scope.get_kind() == c.Infra.RopeScopeKind.MODULE
            else min((row.indent for row in rows), default=declaration.indent)
        )
        if declaration.indent <= direct_indent:
            return True
        if declared_routes is None or expression not in declared_routes:
            return False
        guards: list[p.Infra.LogicalStatement] = []
        for row in rows:
            if row.start_offset >= declaration.start_offset:
                break
            while guards and row.indent <= guards[-1].indent:
                guards.pop()
            if row.text.rstrip().endswith(":"):
                guards.append(row)
        return bool(guards) and all(
            row.category == c.Infra.StatementCategory.IF_GUARD
            or row.text.lstrip().startswith(("else:", "elif "))
            for row in guards
        )

    @classmethod
    def implementation_owner_modules(
        cls,
        project: p.Infra.RopeProject,
        condition: p.Infra.PrimitiveOwnerCondition,
    ) -> t.Infra.RopeImplementationPaths:
        """Derive a primitive's implementation from native definitions and MRO.

        Imported consumers do not enter this closure. Source-defined helper
        calls in the primitive's own namespace and actual declaring-class bases
        do; a same-spelled local symbol cannot substitute for a native owner.

        Returns:
            The declaring module paths of the implementation owner closure.

        Raises:
            ValueError: When the condition argument shape is wrong.

        """
        if len(condition.arg) != c.Infra.PRIMITIVE_OWNER_OPERAND_COUNT:
            msg = "implementation-owner requires a module and public primitive"
            raise ValueError(msg)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        types = FlextInfraUtilitiesRopeRuntimeTypes
        module_name, expression = condition.arg
        primitive = runtime.qualified_name(
            project, expression, module_name=module_name
        ).get_object()
        if not types.py_function(primitive):
            msg = (
                "implementation owner is not a source callable: "
                f"{module_name}.{expression}"
            )
            raise ValueError(msg)
        declaration = primitive.get_module()
        namespace = declaration.get_name().partition(".")[0]
        owners: set[Path] = set()
        visited: set[int] = set()
        pending: list[p.Infra.RopePyObject] = [primitive]
        while pending:
            target = pending.pop()
            if id(target) in visited:
                continue
            visited.add(id(target))
            discovered = cls._implementation_target(target, namespace)
            if discovered is None:
                continue
            path, related = discovered
            owners.add(path)
            pending.extend(related)
        return frozenset(owners)

    @staticmethod
    def _implementation_target(
        target: p.Infra.RopePyObject,
        namespace: str,
    ) -> tuple[Path, list[p.Infra.RopePyObject]] | None:
        """Collect native implementation edges of one callable or class.

        Returns:
            The source path and related native declarations, when source-defined.

        Raises:
            ValueError: If the declaration has no source resource.

        """
        types = FlextInfraUtilitiesRopeRuntimeTypes
        pending: list[p.Infra.RopePyObject] = []
        if not (types.py_class(target) or types.py_function(target)):
            return None
        module = target.get_module()
        scope = target.get_scope()
        if not types.source_module(module):
            return None
        resource = module.get_resource()
        if resource is None:
            msg = "native implementation declaration has no source resource"
            raise ValueError(msg)
        path = Path(resource.real_path)
        if types.py_class(target):
            pending.extend(
                base for base in target.get_superclasses() if types.py_class(base)
            )
            pending.extend(
                child.pyobject
                for child in scope.get_scopes()
                if child.get_kind()
                in {c.Infra.RopeScopeKind.FUNCTION, c.Infra.RopeScopeKind.CLASS}
            )
            return path, pending
        parent = scope.parent
        if parent is not None and parent.get_kind() == c.Infra.RopeScopeKind.CLASS:
            pending.append(parent.pyobject)
        pending.extend(
            FlextInfraUtilitiesRopeStructure.implementation_calls(
                module,
                scope,
                namespace,
            )
        )
        return path, pending

    @classmethod
    def implementation_calls(
        cls,
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        namespace: str,
    ) -> list[p.Infra.RopePyObject]:
        """Resolve calls only within the native callable's source region.

        Rope's word finder identifies calls without walking the module again;
        its source-position lookup preserves lexical aliases and shadowing.
        The binding index excludes nested declarations from this callable.

        Returns:
            Native helper declarations reachable from calls in the scope.

        Raises:
            TypeError: If Rope lacks native call or source-position lookup.

        """
        runtime = FlextInfraUtilitiesRopeRuntime
        types = FlextInfraUtilitiesRopeRuntimeTypes
        source = module.source_code
        finder = runtime.runtime_callable("rope.base.worder", "Worder")(source)
        if not isinstance(finder, p.Infra.RopeWorder):
            msg = "Implementation calls require the native word finder contract"
            raise TypeError(msg)
        names = runtime.runtime_callable("rope.base.evaluate", "ScopeNameFinder")(
            module
        )
        if not isinstance(names, p.Infra.RopeScopeNameFinder):
            msg = "Implementation calls require native source-position lookup"
            raise TypeError(msg)
        index = module.get_source_binding_index()
        region = (
            module.lines.get_line_start(scope.get_body_start()),
            module.lines.get_line_end(scope.get_end()),
        )
        pending: list[p.Infra.RopePyObject] = []
        for first, _last in runtime.word_call_regions(source, region):
            context = index.context_at(first)
            if context.structural_scope is not scope:
                continue
            if cls._binding_expression(finder.get_primary_at(first)) is None:
                continue
            try:
                binding = names.get_pyname_at(first)
            except FlextInfraUtilitiesRopeRuntime.rope_unresolved_error_types():
                # Rope raises for offsets on keywords / non-identifiers; such
                # positions elect no binding.
                continue
            if binding is None:
                continue
            helper = binding.get_object()
            provider = helper.get_module()
            if (
                (types.py_function(helper) or types.py_class(helper))
                and provider is not None
                and provider.get_name().partition(".")[0] == namespace
            ):
                pending.append(helper)
        return pending


__all__: list[str] = ["FlextInfraUtilitiesRopeStructure"]
