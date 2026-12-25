"""Remove model-only syntax from protocol sources through Rope.

Rope parses every source state, locates each node and applies the planned edits;
``ast`` spells only the text of a replaced annotation or import.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import copy
from collections.abc import Iterator, Sequence
from typing import override

from rope.base.exceptions import ModuleSyntaxError

from flext_infra import c, m, p
from flext_infra._utilities import FlextInfraUtilitiesTransformerHeader
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAnalysis,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
)


class FlextInfraUtilitiesModelsProtocolNormalization:
    """Own the canonical form of a projected or authored protocol module."""

    class _ContractAnnotation(ast.NodeTransformer):
        """Spell one member annotation without model metadata or model routes."""

        def __init__(self, owner: str) -> None:
            self.owner = owner
            self.family = owner.partition("Protocols")[0].removeprefix("Flext")
            self.changed = False

        @staticmethod
        def _model_metadata(node: ast.expr) -> bool:
            """Report whether ``node`` is a call on the model letter.

            Returns:
                True for ``m.Field(...)`` and every other ``m.<name>(...)``.

            """
            return (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "m"
            )

        @override
        def visit_Subscript(self, node: ast.Subscript) -> ast.expr:
            self.generic_visit(node)
            if not (
                FlextInfraUtilitiesModelsProtocolNormalization._names(
                    node.value, "Annotated"
                )
                and isinstance(node.slice, ast.Tuple)
                and node.slice.elts
            ):
                return node
            value, *metadata = node.slice.elts
            retained = [item for item in metadata if not self._model_metadata(item)]
            if len(retained) == len(metadata):
                return node
            self.changed = True
            if not retained:
                return value
            node.slice.elts = [value, *retained]
            return node

        @override
        def visit_Attribute(self, node: ast.Attribute) -> ast.expr:
            self.generic_visit(node)
            holder = node.value
            if (
                isinstance(holder, ast.Attribute)
                and isinstance(holder.value, ast.Name)
                and holder.value.id == "m"
                and holder.attr in {"Infra", self.family}
            ):
                self.changed = True
                holder.value.id = "p"
                return node
            if not (
                isinstance(holder, ast.Name)
                and holder.id.startswith("FlextInfraModels")
            ):
                return node
            self.changed = True
            if holder.id == self.owner.replace("Protocols", "Models"):
                holder.id = self.owner
                return node
            node.value = ast.Attribute(
                value=ast.Name(id="p", ctx=ast.Load()), attr="Infra", ctx=ast.Load()
            )
            return node

    @classmethod
    def normalize(cls, source: str, *, package_name: str, filename: str) -> str:
        """Return the canonical form of one protocol module.

        Every ``Protocol`` is runtime-checkable, declares types and never model
        metadata or values, and binds the ``p`` letter once where it is read.

        Returns:
            The source unchanged when it declares no ``Protocol``.

        """
        tree = cls._tree(source, filename)
        protocols = tuple(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef)
            and any(cls._names(base, "Protocol") for base in node.bases)
        )
        if not protocols:
            return source
        source = cls._rewritten(
            source,
            (
                *cls._annotation_edits(source, tree, protocols),
                *cls._runtime_checkable_edits(source, tree, protocols),
            ),
        )
        tree = cls._tree(source, filename)
        source = cls._rewritten(
            source, cls._facade_letter_edits(source, tree, package_name)
        )
        tree = cls._tree(source, filename)
        source = cls._rewritten(source, cls._released_import_edits(source, tree))
        cls._tree(source, filename)
        return source

    @staticmethod
    def _tree(source: str, filename: str) -> ast.Module:
        """Parse one source state through Rope.

        Returns:
            Rope's syntax tree of the module.

        Raises:
            ModuleSyntaxError: Rope refused the module without a syntax diagnostic.

        """
        try:
            return FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
                None, source
            ).get_ast()
        except ModuleSyntaxError as error:
            cause = error.__context__
            if isinstance(cause, SyntaxError):
                cause.filename = filename
                raise cause from None
            error.add_note(f"protocol source: {filename}")
            raise

    @staticmethod
    def _rewritten(source: str, edits: Sequence[p.Infra.SourceRewrite]) -> str:
        """Apply disjoint edits through Rope's change collector.

        Returns:
            The edited source.

        """
        return FlextInfraUtilitiesRopeRuntimeRefactors.changed_source(source, edits)

    @staticmethod
    def _names(node: ast.expr, name: str) -> bool:
        """Report whether an expression spells ``name``, bare or as an attribute.

        Returns:
            Whether the last identifier of the expression is ``name``.

        """
        return (isinstance(node, ast.Name) and node.id == name) or (
            isinstance(node, ast.Attribute) and node.attr == name
        )

    @staticmethod
    def _span(source: str, node: ast.stmt | ast.expr) -> tuple[int, int]:
        """Locate one parsed node in its source.

        Returns:
            The start and end offsets of the node.

        Raises:
            ValueError: The node was built, not parsed.

        """
        span = FlextInfraUtilitiesRopeAnalysis.node_span_offsets(source, node)
        if span is None:
            msg = "protocol edit requires a parsed node with a source extent"
            raise ValueError(msg)
        return span

    @staticmethod
    def _line_prefix(source: str, offset: int) -> str:
        """Read what precedes one offset in its line.

        Returns:
            The indentation as written, tabs included, or the code before it.

        """
        return source[source.rfind("\n", 0, offset) + 1 : offset]

    @classmethod
    def _replacement(
        cls, source: str, node: ast.stmt | ast.expr, text: str
    ) -> p.Infra.SourceRewrite:
        """Plan the replacement of one node's text.

        Returns:
            The planned edit.

        """
        start, end = cls._span(source, node)
        return m.Infra.SourceRewrite(start=start, end=end, text=text)

    @classmethod
    def _annotation_edits(
        cls, source: str, tree: ast.Module, protocols: Sequence[ast.ClassDef]
    ) -> Iterator[p.Infra.SourceRewrite]:
        """Keep every member a pure type declaration.

        Yields:
            The annotation rewrites and the removal of each assigned value. A
            ``TypeAlias`` keeps its value.

        """
        owner = next(
            (
                node.name
                for node in tree.body
                if isinstance(node, ast.ClassDef) and "Protocols" in node.name
            ),
            "",
        )
        for protocol in protocols:
            for member in protocol.body:
                for annotation in cls._member_annotations(member):
                    contract = cls._ContractAnnotation(owner)
                    replacement = contract.visit(copy.deepcopy(annotation))
                    if contract.changed:
                        yield cls._replacement(
                            source, annotation, ast.unparse(replacement)
                        )
                if (
                    isinstance(member, ast.AnnAssign)
                    and member.value is not None
                    and not cls._names(member.annotation, "TypeAlias")
                ):
                    yield m.Infra.SourceRewrite(
                        start=cls._span(source, member.annotation)[1],
                        end=cls._span(source, member.value)[1],
                        text="",
                    )

    @staticmethod
    def _member_annotations(member: ast.stmt) -> tuple[ast.expr, ...]:
        """Read the annotations one protocol member declares.

        Returns:
            The field annotation, or the return and argument annotations.

        """
        if isinstance(member, ast.AnnAssign):
            return (member.annotation,)
        if not isinstance(member, c.Infra.AST_FUNCTION_TYPES):
            return ()
        arguments = (
            *member.args.posonlyargs,
            *member.args.args,
            *member.args.kwonlyargs,
        )
        return tuple(
            annotation
            for annotation in (
                member.returns,
                *(argument.annotation for argument in arguments),
            )
            if annotation is not None
        )

    @classmethod
    def _runtime_checkable_edits(
        cls, source: str, tree: ast.Module, protocols: Sequence[ast.ClassDef]
    ) -> Iterator[p.Infra.SourceRewrite]:
        """Decorate every protocol that is not runtime-checkable yet.

        Yields:
            One decorator per protocol and the import the decorator reads.

        """
        missing = tuple(
            protocol
            for protocol in protocols
            if not any(
                isinstance(decorator, ast.Name) and decorator.id == "runtime_checkable"
                for decorator in protocol.decorator_list
            )
        )
        for protocol in missing:
            start = cls._span(source, protocol)[0]
            yield m.Infra.SourceRewrite(
                start=start,
                end=start,
                text=f"@runtime_checkable\n{cls._line_prefix(source, start)}",
            )
        if missing and not cls._typing_binds(tree, "runtime_checkable"):
            offset = cls._import_offset(source, tree)
            yield m.Infra.SourceRewrite(
                start=offset,
                end=offset,
                text=(
                    "from typing import runtime_checkable\n"
                    if offset == FlextInfraUtilitiesRopeAnalysis.text_start(source)
                    else "\nfrom typing import runtime_checkable\n"
                ),
            )

    @staticmethod
    def _typing_binds(tree: ast.Module, name: str) -> bool:
        """Report whether a top-level ``typing`` import binds ``name``.

        Returns:
            Whether the name is bound.

        """
        return any(
            isinstance(node, ast.ImportFrom)
            and node.module == "typing"
            and any(alias.name == name for alias in node.names)
            for node in tree.body
        )

    @classmethod
    def _import_offset(cls, source: str, tree: ast.Module) -> int:
        """Locate where the first runtime import may be written.

        Returns:
            The end of the last future import, else of the docstring, else the
            start of the text.

        """
        header = [
            node
            for node in tree.body
            if isinstance(node, ast.ImportFrom) and node.module == "__future__"
        ] or [node for node in tree.body[:1] if ast.get_docstring(tree) is not None]
        return (
            cls._span(source, header[-1])[1]
            if header
            else FlextInfraUtilitiesRopeAnalysis.text_start(source)
        )

    @staticmethod
    def _bound(alias: ast.alias) -> str:
        """Read the name one import alias binds.

        Returns:
            The local name.

        """
        return alias.asname or alias.name

    @classmethod
    def _import_text(
        cls, node: ast.Import | ast.ImportFrom, released: Sequence[ast.alias]
    ) -> str:
        """Render an import without the released bindings.

        Returns:
            The remaining declaration, or nothing when none remains.

        """
        names = [alias for alias in node.names if alias not in released]
        if not names:
            return ""
        return ast.unparse(
            ast.Import(names=names)
            if isinstance(node, ast.Import)
            else ast.ImportFrom(module=node.module, names=names, level=node.level)
        )

    @classmethod
    def _released_import_edits(
        cls, source: str, tree: ast.Module
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Drop the imports that only the removed model syntax read.

        Returns:
            One edit per import that loses the ``m`` letter, a Pydantic name or
            a repeated ``TYPE_CHECKING``.

        """
        read = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        guard_bound = False
        edits: list[p.Infra.SourceRewrite] = []
        for node in tree.body:
            if not isinstance(node, c.Infra.AST_IMPORT_TYPES):
                continue
            origin = node.module or "" if isinstance(node, ast.ImportFrom) else ""
            released = [
                alias
                for alias in node.names
                if cls._bound(alias) not in read
                and (
                    cls._bound(alias) == "m"
                    or (origin or alias.name).startswith("pydantic")
                )
            ]
            if origin == "typing":
                guards = [
                    alias for alias in node.names if alias.name == "TYPE_CHECKING"
                ]
                if guard_bound:
                    released.extend(guards)
                guard_bound = guard_bound or bool(guards)
            if released:
                edits.append(
                    cls._replacement(source, node, cls._import_text(node, released))
                )
        return tuple(edits)

    @classmethod
    def _facade_letter_imports(
        cls, tree: ast.Module, package_name: str
    ) -> tuple[tuple[ast.ImportFrom, ...], str]:
        """Elect the one import that provides the ``p`` letter.

        Inside the protocol family the own letter is the facade under assembly
        (ENFORCE-051), so a declared upstream provider wins over the local one.

        Returns:
            Every import binding the letter and the elected declaration.

        Raises:
            ValueError: Distinct upstream providers compete.

        """
        imports = tuple(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            and any(cls._bound(alias) == "p" for alias in node.names)
        )
        own = {package_name, f"{package_name}.protocols"}
        upstream = {
            cls._import_text(
                node, [alias for alias in node.names if cls._bound(alias) != "p"]
            )
            for node in imports
            if node.level or node.module not in own
        }
        if len(upstream) > 1:
            origins = "; ".join(ast.unparse(node) for node in imports)
            msg = f"protocol facade has competing import origins: {origins}"
            raise ValueError(msg)
        return imports, next(iter(upstream), f"from {package_name} import p")

    @classmethod
    def _facade_letter_edits(
        cls, source: str, tree: ast.Module, package_name: str
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Bind the ``p`` letter once, at runtime only when it is read there.

        Returns:
            The edits that leave one provider in its evaluation context.

        Raises:
            ValueError: A runtime read has only a deferred binding.

        """
        if any(
            isinstance(node, ast.Import)
            and any(
                (alias.asname or alias.name.partition(".")[0]) == "p"
                for alias in node.names
            )
            for node in ast.walk(tree)
        ):
            return ()
        imports, provider = cls._facade_letter_imports(tree, package_name)
        read = any(
            isinstance(node, ast.Name) and node.id == "p" for node in ast.walk(tree)
        )
        if not read or FlextInfraUtilitiesTransformerHeader.annotation_reference_only(
            tree, "p"
        ):
            return cls._deferred_letter_edits(
                source, tree, imports, provider, read=read
            )
        if any(node in tree.body for node in imports):
            return ()
        if imports:
            msg = "runtime protocol use has only a deferred facade binding"
            raise ValueError(msg)
        offset = cls._import_offset(source, tree)
        return (
            m.Infra.SourceRewrite(start=offset, end=offset, text=f"\n{provider}\n"),
        )

    @classmethod
    def _deferred_letter_edits(
        cls,
        source: str,
        tree: ast.Module,
        imports: Sequence[ast.ImportFrom],
        provider: str,
        *,
        read: bool,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Keep one typing-only provider and release every other binding.

        Returns:
            The disjoint edits; a letter nothing reads gains no provider.

        """
        guards = tuple(
            node
            for node in tree.body
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.Name)
            and node.test.id == "TYPE_CHECKING"
        )
        guard = guards[0] if guards else None
        letter_guards = tuple(
            block
            for block in guards
            if not block.orelse
            and all(
                isinstance(node, ast.ImportFrom)
                and all(cls._bound(alias) == "p" for alias in node.names)
                for node in block.body
            )
        )
        kept = next(
            (
                node
                for node in (guard.body if guard is not None else ())
                if isinstance(node, ast.ImportFrom)
                and node in imports
                and cls._import_text(
                    node, [alias for alias in node.names if cls._bound(alias) != "p"]
                )
                == provider
            ),
            None,
        )
        edits = [
            cls._replacement(
                source,
                block,
                f"if TYPE_CHECKING:\n    {provider}" if block is guard and read else "",
            )
            for block in letter_guards
            if block is not guard or kept is None
        ]
        edits.extend(
            cls._replacement(
                source,
                node,
                cls._import_text(
                    node, [alias for alias in node.names if cls._bound(alias) == "p"]
                ),
            )
            for node in imports
            if node is not kept
            and not any(node in block.body for block in letter_guards)
        )
        if read and kept is None and guard not in letter_guards:
            edits.append(cls._deferred_letter_addition(source, tree, guard, provider))
        return tuple(edits)

    @classmethod
    def _deferred_letter_addition(
        cls, source: str, tree: ast.Module, guard: ast.If | None, provider: str
    ) -> p.Infra.SourceRewrite:
        """Write the typing-only provider where the guard name is bound.

        Returns:
            The insertion into the declared guard, or a new guard after every
            top-level import.

        """
        if guard is not None:
            first = guard.body[0]
            offset = cls._span(source, first)[0]
            prefix = cls._line_prefix(source, offset)
            return m.Infra.SourceRewrite(
                start=offset,
                end=offset,
                text=f"{provider}; " if prefix.strip() else f"{provider}\n{prefix}",
            )
        imports = [
            node for node in tree.body if isinstance(node, c.Infra.AST_IMPORT_TYPES)
        ]
        offset = (
            cls._span(source, imports[-1])[1]
            if imports
            else cls._import_offset(source, tree)
        )
        binding = (
            ""
            if cls._typing_binds(tree, "TYPE_CHECKING")
            else "from typing import TYPE_CHECKING\n\n"
        )
        return m.Infra.SourceRewrite(
            start=offset,
            end=offset,
            text=f"\n{binding}if TYPE_CHECKING:\n    {provider}\n",
        )


__all__: list[str] = ["FlextInfraUtilitiesModelsProtocolNormalization"]
