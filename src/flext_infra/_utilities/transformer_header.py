"""Canonical Python module header analysis and import injection.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import operator
from collections.abc import MutableSequence
from typing import TYPE_CHECKING

import flext_infra
from flext_infra._utilities import FlextInfraUtilitiesTransformerHeaderParser, _rope
from flext_infra.protocols_bootstrap import annotation_reference_only

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesTransformerHeader(FlextInfraUtilitiesTransformerHeaderParser):
    """Inject canonical aliases only when the source actually uses them."""

    @classmethod
    def ensure_future_annotations(cls, source: str) -> str:
        """Return source with exactly one correctly positioned future import.

        Returns:
            Source with exactly one correctly positioned future import.

        """
        module = ast.parse(source)
        imports = [
            node
            for node in ast.walk(module)
            if isinstance(node, ast.ImportFrom)
            and node.module == "__future__"
            and any(alias.name == "annotations" for alias in node.names)
        ]
        if len(imports) == 1:
            header = (
                module.body[1:]
                if ast.get_docstring(module) is not None
                else module.body
            )
            for node in header:
                if not isinstance(node, ast.ImportFrom) or node.module != "__future__":
                    break
                if node is imports[0]:
                    return source
        normalized = cls._remove_future_annotations_lines(source)
        body = normalized.splitlines(keepends=True)
        info = cls._parse_header(normalized)
        offset = max(
            info.span.shebang_end,
            info.span.encoding_end,
            info.span.comments_end,
            info.span.docstring_end,
        )
        line_index = normalized[:offset].count("\n")
        future_line = f"{flext_infra.c.Infra.FUTURE_ANNOTATIONS}\n"
        if info.span.docstring_end:
            while line_index < len(body) and not body[line_index].strip():
                del body[line_index]
            insert_lines = ["\n", future_line]
            if line_index < len(body):
                insert_lines.append("\n")
            body[line_index:line_index] = insert_lines
        else:
            body.insert(line_index, future_line)
        return "".join(body)

    @classmethod
    def ensure_alias_import(
        cls,
        source: str,
        module: str | None,
        alias: str,
        *,
        runtime_required: bool = False,
    ) -> str:
        """Bind one used import with its required runtime availability.

        ``module=None`` retains the native ``import`` form; other values name
        the ``from`` provider. ``alias`` is one native import item, including
        its optional declared ``as`` binding.

        Returns:
            Source with the required runtime or deferred import.

        Raises:
            ValueError: The declaration is not one explicit import binding.

        """
        if not alias:
            msg = "canonical import alias must be non-empty"
            raise ValueError(msg)
        statement = (
            f"from {module} import {alias}" if module is not None else f"import {alias}"
        )
        declaration = ast.parse(statement).body
        if (
            len(declaration) != 1
            or not isinstance(declaration[0], flext_infra.c.Infra.AST_IMPORT_TYPES)
            or len(declaration[0].names) != 1
            or declaration[0].names[0].name == "*"
        ):
            msg = "canonical import requires one explicit binding"
            raise ValueError(msg)
        imported = declaration[0].names[0]
        alias = imported.asname or imported.name.partition(".")[0]
        statement = ast.unparse(declaration[0])
        tree = ast.parse(source)
        if not cls._alias_used(tree, source, alias):
            return source
        if alias in FlextInfraUtilitiesTransformerHeader._header_import_aliases(tree):
            deferred = (
                not runtime_required
                and "from __future__ import annotations" in source
                and cls._alias_is_annotation_only(tree, alias)
            )
            if cls._has_runtime_alias_import(tree, alias) or deferred:
                return source
            # A use outside annotations is a runtime requirement the source
            # itself proves; the deferred binding is promoted to runtime.
            source = cls._promote_deferred_alias_import(tree, source, alias)
            tree = ast.parse(source)
        if cls.alias_locally_bound(source, alias):
            return source
        if not runtime_required:
            typed = cls._alias_import_under_type_checking(
                tree, source, statement, alias
            )
            if typed is not None:
                return typed
        info = cls._parse_header(source)
        offset = info.span.last_import_end or max(
            info.span.shebang_end,
            info.span.encoding_end,
            info.span.comments_end,
            info.span.docstring_end,
        )
        line = f"{statement}\n"
        if offset < len(source) and not source[offset:].startswith("\n"):
            line = f"{line}\n"
        return f"{source[:offset]}{line}{source[offset:]}"

    @staticmethod
    def _promote_deferred_alias_import(
        module: ast.Module, source: str, alias: str
    ) -> str:
        """Drop the ``if TYPE_CHECKING:`` binding of an alias that now needs runtime.

        A generated holder that composes a sibling class by MRO needs the base at
        runtime, while an earlier annotation-only read placed the same import in
        the type-checking block. The runtime binding supersedes the deferred one,
        so the deferred binding is removed (and an emptied block with it) before
        the runtime import is injected; keeping both would bind the alias twice.

        Returns:
            The source without any deferred binding of ``alias``.

        """
        lines = source.splitlines(keepends=True)
        edits: MutableSequence[tuple[int, int, str]] = []
        for node in module.body:
            if not (
                isinstance(node, ast.If)
                and (
                    (
                        isinstance(node.test, ast.Name)
                        and node.test.id == "TYPE_CHECKING"
                    )
                    or (
                        isinstance(node.test, ast.Attribute)
                        and node.test.attr == "TYPE_CHECKING"
                    )
                )
            ):
                continue
            kept = 0
            block: MutableSequence[tuple[int, int, str]] = []
            for child in node.body:
                if not isinstance(
                    child, flext_infra.c.Infra.AST_IMPORT_TYPES
                ) or not any(
                    (name.asname or name.name.partition(".")[0]) == alias
                    for name in child.names
                ):
                    kept += 1
                    continue
                rest = [
                    name
                    for name in child.names
                    if (name.asname or name.name.partition(".")[0]) != alias
                ]
                end = child.end_lineno or child.lineno
                if rest:
                    kept += 1
                    child.names = rest
                    indent = lines[child.lineno - 1][
                        : len(lines[child.lineno - 1])
                        - len(lines[child.lineno - 1].lstrip())
                    ]
                    block.append((child.lineno, end, f"{indent}{ast.unparse(child)}\n"))
                else:
                    block.append((child.lineno, end, ""))
            if kept:
                edits.extend(block)
            elif block:
                edits.append((node.lineno, node.end_lineno or node.lineno, ""))
        for start, end, text in sorted(edits, reverse=True):
            lines[start - 1 : end] = [text] if text else []
        return "".join(lines)

    @classmethod
    def has_runtime_alias_import(cls, source: str, alias: str | None = None) -> bool:
        """Prove one or any canonical facade alias in the runtime import header.

        Returns:
            The resulting ``bool``.

        """
        return cls._has_runtime_alias_import(ast.parse(source), alias)

    @staticmethod
    def _has_runtime_alias_import(tree: ast.Module, alias: str | None = None) -> bool:
        """Prove a runtime header binding from one parsed module.

        Returns:
            The resulting ``bool``.

        """
        header = tree.body[1:] if ast.get_docstring(tree) is not None else tree.body
        expected = (
            frozenset({alias})
            if alias is not None
            else flext_infra.c.FAMILY_CANONICAL_ALIASES
        )
        for node in header:
            if isinstance(node, ast.If) and (
                (isinstance(node.test, ast.Name) and node.test.id == "TYPE_CHECKING")
                or (
                    isinstance(node.test, ast.Attribute)
                    and node.test.attr == "TYPE_CHECKING"
                )
            ):
                continue
            if not isinstance(node, flext_infra.c.Infra.AST_IMPORT_TYPES):
                return False
            if any(
                (name.asname or name.name.partition(".")[0]) in expected
                for name in node.names
            ):
                return True
        return False

    @classmethod
    def _alias_import_under_type_checking(
        cls,
        tree: ast.Module,
        source: str,
        statement: str,
        alias: str,
    ) -> str | None:
        """Place an annotation-only facade import inside ``if TYPE_CHECKING:``.

        A module that the package imports while initialising itself cannot
        import that same package at runtime: injecting the facade at module
        level made ``__version__.py`` raise ImportError on a partially
        initialised ``flext_infra``. With deferred annotations the alias is only
        ever read by a type checker, so the import belongs in the type-checking
        block, which is also what the facade law prescribes. Returns None when
        the module has no such block to extend.

        Returns:
            The resulting ``str | None``.

        """
        if "from __future__ import annotations" not in source:
            return None
        if not cls._alias_is_annotation_only(tree, alias):
            return None
        lines = source.splitlines(keepends=True)
        for index, line in enumerate(lines):
            if line.rstrip() != "if TYPE_CHECKING:":
                continue
            following = lines[index + 1 :]
            indent = next(
                (
                    item[: len(item) - len(item.lstrip())]
                    for item in following
                    if item.strip()
                ),
                "    ",
            )
            lines.insert(index + 1, f"{indent}{statement}\n")
            return "".join(lines)
        return cls._create_type_checking_block(tree, source, statement)

    @classmethod
    def _create_type_checking_block(
        cls, tree: ast.Module, source: str, statement: str
    ) -> str:
        """Create the type-checking block an annotation-only import needs.

        Without a block to extend, the injector fell through to a module-level
        import, which is exactly what breaks a module the package imports while
        initialising itself: ``__version__.py`` then raised
        ImportError on a partially initialised package. Deferred annotations
        make the alias a type-checker-only read, so the block is the correct
        destination and the facade law prescribes it.

        Returns:
            The resulting ``str``.

        """
        info = cls._parse_header(source)
        offset = info.span.last_import_end or max(
            info.span.shebang_end,
            info.span.encoding_end,
            info.span.comments_end,
            info.span.docstring_end,
        )
        prefix = source[:offset]
        if prefix and not prefix.endswith("\n"):
            prefix = f"{prefix}\n"
        if not prefix.endswith("\n\n"):
            prefix = f"{prefix}\n"
        guard = ""
        if not cls._imports_type_checking(tree):
            guard = "from typing import TYPE_CHECKING\n\n"
        block = f"if TYPE_CHECKING:\n    {statement}\n"
        return f"{prefix}{guard}{block}{source[offset:]}"

    @staticmethod
    def _imports_type_checking(tree: ast.Module) -> bool:
        """Return whether the module already imports ``TYPE_CHECKING``.

        Returns:
            Whether the module already imports ``TYPE_CHECKING``.

        """
        return any(
            isinstance(node, ast.ImportFrom)
            and node.module == "typing"
            and any(entry.name == "TYPE_CHECKING" for entry in node.names)
            for node in ast.walk(tree)
        )

    @classmethod
    def bind_sibling_letters(cls, source: str, package: str | None = None) -> str:
        """Bind each used but unbound facade letter from its siblings' provider.

        A rewrite that introduces a family letter (``p.X`` beside an existing
        ``m.X``) reads it from the module-level provider that binds most of the
        module's other letters. A module that binds no letter at all reads the
        missing one from ``package``, its own root, which is the only provider
        the source proves; without either, the lint delta gate judges it.

        Returns:
            Source with every resolvable missing letter imported at runtime.

        """
        letters = {family.value for family in flext_infra.c.Infra.FacadeFamily}
        tree = ast.parse(source)
        counts: dict[str, int] = {}
        for node in tree.body:
            if (
                isinstance(node, ast.ImportFrom)
                and node.module is not None
                and node.level == 0
            ):
                bound = sum(
                    alias.name in letters and alias.asname is None
                    for alias in node.names
                )
                if bound:
                    counts[node.module] = counts.get(node.module, 0) + bound
        ranked = sorted(counts.items(), key=operator.itemgetter(1), reverse=True)
        provider = cls._mirror_provider(tree.body, ranked) or package
        if provider is None:
            return source
        loaded = cls._loaded_names(tree)
        imported = FlextInfraUtilitiesTransformerHeader._header_import_aliases(tree)
        for letter in sorted(letters):
            if (
                (letter in loaded or cls._header_dotted_reference(source, letter))
                and letter not in imported
                and not cls.alias_locally_bound(source, letter)
            ):
                source = cls.ensure_alias_import(
                    source, provider, letter, runtime_required=True
                )
                imported |= {letter}
        return source

    @classmethod
    def bind_module_members(
        cls,
        source: str,
        *,
        checkout_root: Path,
        root_package: str | None = None,
    ) -> str:
        """Bind each used but unbound member of an imported FLEXT subpackage.

        A module-member rewrite turns ``docs.X`` into ``X``; the source still
        imports the subpackage (``from flext_infra import docs``), and the
        subpackage's initializer is the declaration of every name it
        publishes. Each loaded, unbound, published name is imported from that
        subpackage. Only subpackages of the checkout are followed, and the
        root package's own initializer binds every single-letter name it
        publishes (``from tests import r``).

        Returns:
            Source with every resolvable unqualified member imported.

        """
        tree = ast.parse(source)
        imported = cls._header_import_aliases(tree)
        loaded = cls._loaded_names(tree)
        additions: list[str] = []
        for node in tree.body:
            if (
                not isinstance(node, ast.ImportFrom)
                or node.module is None
                or node.level != 0
            ):
                continue
            directory = cls._package_directory(checkout_root, node.module)
            if directory is None:
                continue
            for alias in node.names:
                initializer = directory.joinpath(
                    alias.name, flext_infra.c.Infra.INIT_PY
                )
                if not initializer.is_file():
                    continue
                published = cls._initializer_names(initializer.read_text())
                additions.extend(
                    f"from {node.module}.{alias.name} import {name}\n"
                    for name in sorted(published - imported)
                    if name in loaded and not cls.alias_locally_bound(source, name)
                )
        if root_package is not None:
            root_initializer = cls._root_initializer(checkout_root, root_package)
            if root_initializer is not None:
                published_root = cls._initializer_names(root_initializer.read_text())
                additions.extend(
                    f"from {root_package} import {name}\n"
                    for name in sorted(published_root - imported)
                    if len(name) == 1
                    and name in loaded
                    and not cls.alias_locally_bound(source, name)
                )
        if not additions:
            return source
        header_end = max(
            (
                statement.end_lineno
                for statement in tree.body
                if isinstance(statement, flext_infra.c.Infra.AST_IMPORT_TYPES)
                and statement.end_lineno is not None
            ),
            default=0,
        )
        if header_end == 0:
            return source
        lines = source.splitlines(keepends=True)
        unique = dict.fromkeys(additions)
        return "".join((*lines[:header_end], *unique, *lines[header_end:]))

    @staticmethod
    def _root_initializer(checkout_root: Path, root_package: str) -> Path | None:
        """Return the root package's initializer in the checkout.

        Returns:
            The initializer path, or None when the checkout lacks it.

        """
        for candidate_root in (checkout_root / "src", checkout_root):
            initializer = candidate_root / root_package / flext_infra.c.Infra.INIT_PY
            if initializer.is_file():
                return initializer
        return None

    @staticmethod
    def _package_directory(checkout_root: Path, module: str) -> Path | None:
        """Return the checkout directory of one importable package.

        Returns:
            The package directory, or None when the checkout lacks it.

        """
        top, *rest = module.split(".")
        for candidate_root in (checkout_root / "src", checkout_root):
            candidate = candidate_root.joinpath(top, *rest)
            if (candidate / flext_infra.c.Infra.INIT_PY).is_file():
                return candidate
        return None

    @staticmethod
    def _initializer_names(source: str) -> frozenset[str]:
        """Return the names a generated initializer publishes in its lazy map.

        Returns:
            The literal ``_LAZY_IMPORTS`` keys, empty when absent.

        """
        tree = ast.parse(source)
        for node in tree.body:
            mapping: ast.Dict | None = None
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
                if any(
                    isinstance(target, ast.Name) and target.id == "_LAZY_IMPORTS"
                    for target in node.targets
                ):
                    mapping = node.value
            elif (
                isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.target.id == "_LAZY_IMPORTS"
                and isinstance(node.value, ast.Dict)
            ):
                mapping = node.value
            if mapping is None:
                continue
            return frozenset(
                key.value
                for key in mapping.keys
                if isinstance(key, ast.Constant) and isinstance(key.value, str)
            )
        return frozenset()

    @staticmethod
    def _mirror_provider(
        body: list[ast.stmt],
        ranked: list[tuple[str, int]],
    ) -> str | None:
        """Select the provider an introduced mirror letter binds from.

        An introduced mirror follows the model provider when available.
        An ambiguous ranked-count tie does not select a provider.

        Returns:
            The resulting ``str | None``.

        """

        def provider_of(letter: str) -> str | None:
            """Return the module-level provider binding ``letter``, if any.

            Returns:
                The resulting ``str | None``.

            """
            return next(
                (
                    node.module
                    for node in body
                    if isinstance(node, ast.ImportFrom)
                    and node.module is not None
                    and node.level == 0
                    and any(
                        alias.name == letter and alias.asname is None
                        for alias in node.names
                    )
                ),
                None,
            )

        model_provider = provider_of(flext_infra.c.Infra.FacadeFamily.M.value)
        if model_provider is not None:
            return model_provider
        if not ranked:
            return None
        if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
            return None
        return ranked[0][0]

    @classmethod
    def alias_used(cls, source: str, alias: str) -> bool:
        """Return whether a loaded name or quoted dotted reference uses ``alias``.

        Returns:
            Whether a loaded name or quoted dotted reference uses ``alias``.

        """
        return cls._alias_used(ast.parse(source), source, alias)

    @classmethod
    def _alias_used(cls, tree: ast.Module, source: str, alias: str) -> bool:
        """Elect one alias use from an already parsed module.

        Returns:
            Whether the module loads ``alias`` or quotes it dotted.

        """
        return alias in cls._loaded_names(tree) or cls._header_dotted_reference(
            source, alias
        )

    @staticmethod
    def _loaded_names(tree: ast.Module) -> frozenset[str]:
        """Return every name the module loads.

        Returns:
            The loaded name identifiers.

        """
        return frozenset(
            node.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
        )

    @staticmethod
    def _header_dotted_reference(source: str, alias: str) -> bool:
        """Return whether source quotes a dotted reference through ``alias``.

        Returns:
            Whether a quoted ``alias.`` reference exists.

        """
        return (
            flext_infra.c.Infra.compile(
                rf"\b{flext_infra.c.Infra.escape(alias)}\.(?![0-9])"
            ).search(source)
            is not None
        )

    @classmethod
    def has_alias_import(cls, source: str, alias: str) -> bool:
        """Return whether ``alias`` is already bound by a ``from`` import.

        Module-level bindings count, including ``if TYPE_CHECKING:``. The
        header scan stops at the first non-header statement, so an alias
        imported in that block read as absent and a duplicate was injected
        next to it. This proves a lexical declaration only; callers requiring
        runtime availability use ``has_runtime_alias_import``. Source that does
        not parse raises its ``SyntaxError``.

        Returns:
            Whether ``alias`` is already bound by a ``from`` import.

        """
        return alias in cls.import_alias_names(source)

    @classmethod
    def import_alias_names(cls, source: str) -> frozenset[str]:
        """Return names bound by module-level imports in one native parse.

        Conditional module-level bindings count; nested definitions do not.
        Invalid source retains its native ``SyntaxError``.

        Returns:
            The lexical import bindings of the module.

        """
        return FlextInfraUtilitiesTransformerHeader._header_import_aliases(
            ast.parse(source)
        )

    @staticmethod
    def _header_import_aliases(tree: ast.Module) -> frozenset[str]:
        """Return names bound by module-level imports of a parsed module.

        Returns:
            The lexical import bindings of the module.

        """
        pending: list[ast.AST] = [tree]
        aliases: set[str] = set()
        while pending:
            node = pending.pop()
            if isinstance(node, flext_infra.c.Infra.AST_DEFINITION_TYPES):
                continue
            if isinstance(node, flext_infra.c.Infra.AST_IMPORT_TYPES):
                aliases.update(
                    name.asname or name.name.partition(".")[0] for name in node.names
                )
            pending.extend(ast.iter_child_nodes(node))
        return frozenset(aliases)

    @staticmethod
    def _runtime_model_annotation_ids(module: ast.Module) -> frozenset[int]:
        """Return ids of class-body annotations a model resolves at runtime.

        A pydantic model evaluates its field annotations while the class is
        built, so an alias used there is a runtime dependency even though the
        syntax is an annotation. Deferring such an alias under
        ``if TYPE_CHECKING:`` made ``_SmellData.model_validate_json`` raise
        ``PydanticUserError`` during package import.

        Returns:
            Ids of class-body annotations a model resolves at runtime.

        """
        parents = _rope.FlextInfraUtilitiesRopeAnalysis.ast_parent_map(module)
        runtime_ids: set[int] = set()
        for node in ast.walk(module):
            if not isinstance(node, ast.AnnAssign):
                continue
            owner = parents.get(id(node))
            if not isinstance(owner, ast.ClassDef):
                continue
            if any(
                (isinstance(base, ast.Name) and base.id == "Protocol")
                or (isinstance(base, ast.Attribute) and base.attr == "Protocol")
                for base in owner.bases
            ):
                continue
            if not any(
                (
                    isinstance(base, ast.Name)
                    and base.id in flext_infra.c.Infra.RUNTIME_MODEL_BASES
                )
                or (
                    isinstance(base, ast.Attribute)
                    and base.attr in flext_infra.c.Infra.RUNTIME_MODEL_BASES
                )
                for base in owner.bases
            ):
                continue
            runtime_ids.add(id(node.annotation))
        return frozenset(runtime_ids)

    @classmethod
    def _alias_is_annotation_only(cls, tree: ast.Module, alias: str) -> bool:
        """Report whether every use of ``alias`` is a deferred type reference.

        Class-body annotations on a runtime model are excluded from that set:
        the model resolves them at import time, so the alias must stay
        importable at runtime. Class bases and decorators are evaluated during
        class creation and remain runtime reads, including ``Protocol`` bases.

        Returns:
            The resulting ``bool``.

        """
        return annotation_reference_only(
            tree, alias, cls._runtime_model_annotation_ids(tree)
        )

    @staticmethod
    def alias_locally_bound(source: str, alias: str) -> bool:
        """Return whether a module-level definition or assignment owns an alias.

        Returns:
            Whether a module-level definition or assignment owns an alias.

        """
        escaped = flext_infra.c.Infra.escape(alias)
        pattern = flext_infra.c.Infra.compile(
            rf"^(?:{escaped}\s*(?::[^=\n]+)?=(?!=)|(?:class|def)\s+{escaped}\b)",
            multiline=True,
        )
        return pattern.search(source) is not None

    @staticmethod
    def _remove_future_annotations_lines(source: str) -> str:
        """Strip every ``from __future__ import annotations`` line.

        Returns:
            The resulting ``str``.

        """
        return "".join(
            line
            for line in source.splitlines(keepends=True)
            if line.strip() != flext_infra.c.Infra.FUTURE_ANNOTATIONS
        )


__all__: MutableSequence[str] = ["FlextInfraUtilitiesTransformerHeader"]
