"""Native Pydantic facts served by Rope to the census.

Class declarations and literals come from Rope's source-scan and binding
owners; presets come from the live model facade. No source text is parsed here.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Iterator, Mapping
from functools import cache
from pathlib import Path

from flext_infra import c, m, p, t
from flext_infra._models import FlextInfraModelsBase
from flext_infra._utilities import FlextInfraUtilitiesCodegenNamespace, _rope
from flext_infra._utilities._rope import _analysis
from flext_infra._utilities._rope._analysis import (
    FlextInfraUtilitiesRopeAnalysisSourceScan,
)


class FlextInfraUtilitiesRopePydantic:
    """Serve the exact Pydantic facts the census classifies."""

    @classmethod
    def class_facts(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> t.Infra.PydanticClassFacts:
        """Read every class's declared base and line through the native scan.

        Returns:
            Class names mapped to their first base name and logical line.

        """
        module = cls._module(workspace, path)
        return {
            name: (bases[0] if bases else "", line)
            for name, bases, line in (
                FlextInfraUtilitiesRopeAnalysisSourceScan.module_class_base_names(
                    module.get_ast()
                )
            )
        }

    @classmethod
    def literals(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> Iterator[t.Infra.PydanticLiteralFact]:
        """Serve every ``Literal`` annotation of one module as native facts.

        Yields:
            Owner name, values, classification and line per annotation.

        """
        scopes: list[p.Infra.RopeScope] = [cls._module(workspace, path).get_scope()]
        while scopes:
            scope = scopes.pop()
            scopes.extend(scope.get_scopes())
            for name, binding in scope.get_defined_names().items():
                if not _rope.FlextInfraUtilitiesRopeRuntime.assigned_name(binding):
                    continue
                for assignment in binding.assignments:
                    hint = assignment.type_hint
                    if hint is None:
                        continue
                    helper = _analysis.FlextInfraUtilitiesRopeAnalysisAstHelpers
                    position = helper.line_col_range(hint)
                    if position is None:
                        continue
                    for node in helper.walk_ast_nodes(hint):
                        values = cls._values(node)
                        if values is not None:
                            yield name, values, cls._kind(hint, node), position[0]

    @classmethod
    def model_rebuild_calls(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> Iterator[t.Infra.PydanticRebuildFact]:
        """Serve every ``model_rebuild`` call of one module as native facts.

        Yields:
            The called rebuild target and its logical line per call.

        """
        module = cls._module(workspace, path)
        for node in _analysis.FlextInfraUtilitiesRopeAnalysisAstHelpers.walk_ast_nodes(
            module.get_ast(),
        ):
            if type(node).__name__ != c.Infra.PYDANTIC_CALL_KIND:
                continue
            function = getattr(node, "func", None)
            helper = _analysis.FlextInfraUtilitiesRopeAnalysisAstHelpers
            if helper.name_of(function) != c.Infra.PYDANTIC_MODEL_REBUILD_NAME:
                continue
            position = helper.line_col_range(node)
            if position is None:
                continue
            yield c.Infra.PYDANTIC_MODEL_REBUILD_NAME, position[0]

    @staticmethod
    def module_from_text(source: str, filename: str) -> t.Infra.RopeAstNode:
        """Parse one in-memory module text inside the Rope family owner.

        Returns:
            The parsed module node.

        """
        return ast.parse(source, filename=filename)

    @classmethod
    def field_facts(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> Iterator[t.Infra.PydanticFieldFact]:
        """Serve every annotated class field as a native fact.

        Yields:
            Owner class, field name, annotation text and whether the field
            metadata declares a description.

        """
        module = cls._module(workspace, path)
        for owner in _analysis.FlextInfraUtilitiesRopeAnalysisAstHelpers.walk_ast_nodes(
            module.get_ast(),
        ):
            if type(owner).__name__ != c.Infra.PARITY_CLASS_KIND:
                continue
            owner_name = getattr(owner, "name", "")
            for child in getattr(owner, "body", ()):
                if type(child).__name__ != c.Infra.PARITY_ANNOTATION_KIND:
                    continue
                target = getattr(child, "target", None)
                value = getattr(child, "value", None)
                yield (
                    owner_name,
                    getattr(target, "id", ""),
                    ast.unparse(child.annotation),
                    cls._declares_description(value),
                )

    @staticmethod
    def _declares_description(value: t.Infra.RopeAstNode | None) -> bool:
        """Whether field metadata is an ``m.Field`` carrying a description.

        Returns:
            Whether the annotation value declares a described Field.

        """
        if value is None or type(value).__name__ != c.Infra.PYDANTIC_CALL_KIND:
            return False
        if (
            _analysis.FlextInfraUtilitiesRopeAnalysisAstHelpers.name_of(
                getattr(value, "func", None),
            )
            != c.Infra.PARITY_FIELD_NAME
        ):
            return False
        return any(
            getattr(keyword, "arg", None) == c.Infra.PARITY_DESCRIPTION_NAME
            for keyword in getattr(value, "keywords", ())
        )

    @staticmethod
    def member_map(node: t.Infra.RopeAstNode) -> Mapping[str, str]:
        """Flatten one module's declared members to name -> annotation text.

        Returns:
            Every nested class member, prefixed by its owning class name.

        """
        rows: dict[str, str] = {}
        for child in getattr(node, "body", ()):
            kind = type(child).__name__
            if kind == c.Infra.PARITY_CLASS_KIND:
                owner = getattr(child, "name", "")
                rows.update({
                    f"{owner}.{name}": text
                    for name, text in FlextInfraUtilitiesRopePydantic.member_map(
                        child,
                    ).items()
                })
            elif kind == c.Infra.PARITY_FUNCTION_KIND:
                signature = ast.unparse(child.args)
                if child.returns is not None:
                    signature += " -> " + ast.unparse(child.returns)
                rows[child.name] = signature
            elif kind == c.Infra.PARITY_ANNOTATION_KIND:
                rows[child.target.id] = ast.unparse(child.annotation)
            elif kind == c.Infra.PARITY_ASSIGN_KIND:
                rows.update({
                    target.id: ""
                    for target in child.targets
                    if type(target).__name__ == "Name"
                })
        return rows

    @staticmethod
    @cache
    def preset_names() -> frozenset[str]:
        """Read preset identities from the live model facade.

        Returns:
            Every public ``m`` class that is a concrete Pydantic model.

        """
        base = m.BaseModel
        # Collect from facade class m (flext-infra's model facade)
        facade_presets = {
            name
            for name in dir(m)
            if isinstance(getattr(m, name, None), type)
            and issubclass(getattr(m, name), base)
        }
        # Collect from package's model base (FlextInfraModelsBase)
        base_presets = {
            name
            for name in dir(FlextInfraModelsBase)
            if isinstance(getattr(FlextInfraModelsBase, name, None), type)
            and issubclass(getattr(FlextInfraModelsBase, name), base)
        }
        return frozenset(facade_presets | base_presets)

    @classmethod
    def tier(cls, path: Path) -> str:
        """Resolve the facade tier letter of one source path.

        Returns:
            The tier letter, or an empty string outside a family directory.

        """
        tiers = cls._tiers()
        return next(
            (tiers[part] for part in path.parts if part in tiers),
            "",
        )

    @staticmethod
    @cache
    def _tiers() -> Mapping[str, str]:
        """Read facade tier letters from the canonical family owner.

        Returns:
            The family directory name to facade letter map.

        """
        return {
            directory: family.letter
            for family in FlextInfraUtilitiesCodegenNamespace.facade_families().values()
            for directory in family.directories
        }

    @staticmethod
    def _module(
        workspace: p.Infra.RopeWorkspaceDsl, path: Path
    ) -> p.Infra.RopeSourceModule:
        """Resolve one admitted path to its native source module.

        Returns:
            The native source module.

        """
        runtime = _rope.FlextInfraUtilitiesRopeRuntime
        return runtime.require_source_module(
            workspace.rope_project.get_pymodule(
                runtime.file_resource_at(workspace.rope_project, path)
            )
        )

    @staticmethod
    def _values(node: p.Infra.RopeAstNode) -> t.StrTuple | None:
        """Read one ``Literal[...]`` value set from a native node.

        Returns:
            The literal values, or ``None`` when the node is not a literal.

        """
        helper = _analysis.FlextInfraUtilitiesRopeAnalysisAstHelpers
        if (
            helper.node_kind(node) != c.Infra.PYDANTIC_SUBSCRIPT_KIND
            or helper.name_of(getattr(node, "value", node))
            != c.Infra.PYDANTIC_LITERAL_NAME
        ):
            return None
        return tuple(
            str(element.value)
            for element in getattr(getattr(node, "slice", None), "elts", ())
            if helper.node_kind(element) == c.Infra.PYDANTIC_CONSTANT_KIND
        )

    @staticmethod
    def _kind(
        hint: p.Infra.RopeAstNode, node: p.Infra.RopeAstNode
    ) -> c.Infra.PydanticLiteralKind:
        """Classify one literal from its native annotation shape.

        Returns:
            Full domain, subset or discriminator.

        """
        helper = _analysis.FlextInfraUtilitiesRopeAnalysisAstHelpers
        if hint is node:
            return c.Infra.PydanticLiteralKind.FULL_DOMAIN
        if helper.name_of(getattr(hint, "value", hint)) == (
            c.Infra.PYDANTIC_ANNOTATED_NAME
        ):
            members = getattr(getattr(hint, "slice", None), "elts", ())
            first = getattr(members[0], "value", members[0]) if members else None
            if helper.name_of(first) == c.Infra.PYDANTIC_UNION_NAME:
                return c.Infra.PydanticLiteralKind.DISCRIMINATOR
        return c.Infra.PydanticLiteralKind.SUBSET


__all__: list[str] = ["FlextInfraUtilitiesRopePydantic"]
