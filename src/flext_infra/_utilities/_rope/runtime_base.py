"""Base loader for the typed Rope runtime boundary.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from importlib import import_module
from typing import TypeIs, get_protocol_members

from flext_infra import c, p


class FlextInfraUtilitiesRopeRuntimeBase:
    """Resolve Rope runtime attributes without importing Rope in leaf modules."""

    @staticmethod
    def source_declaration_region(
        module: p.Infra.RopeSourceModule,
        node: p.Infra.RopeAstNode,
    ) -> tuple[int, int]:
        """Read an opaque native node's exact region through its SDK index.

        Returns:
            The original inclusive/exclusive character offsets.

        Raises:
            ValueError: The native declaration has no valid source region.

        """
        start, end = module.get_source_binding_index().lines[node]
        if (
            start is None
            or end is None
            or not 0 <= start < end <= len(module.source_code)
        ):
            message = "Native declaration has no valid source region"
            raise ValueError(message)
        return start, end

    @classmethod
    def semantic_capture_region(
        cls,
        module: p.Infra.RopePyModule,
        match: p.Infra.RopeContractMatch,
        name: str,
    ) -> tuple[int, int]:
        """Resolve a native scalar capture through the SDK's public region API.

        Returns:
            The capture's exact half-open source region.

        Raises:
            ValueError: The capture is missing or outside the supplied source.

        """
        start, end = match.get_capture_region(name)
        if not 0 <= start < end <= len(module.source_code):
            message = f"Native capture is outside its source module: {name}"
            raise ValueError(message)
        return start, end

    @classmethod
    def require_class_object(
        cls,
        value: p.AttributeProbe,
        label: str = "native Rope class",
    ) -> p.Infra.RopeClassObject:
        """Admit the actual SDK class and its consumed superclass capability.

        Returns:
            The original native class by reference.

        Raises:
            TypeError: The producer does not supply a native class contract.

        """
        if not isinstance(
            value, cls.runtime_type(c.Infra.ROPE_PYOBJECTS_MODULE, "AbstractClass")
        ) or not isinstance(value, p.Infra.RopeClassObject):
            msg = (
                f"expected a native Rope class: {label} (found {type(value).__name__})"
            )
            raise TypeError(msg)
        return value

    @classmethod
    def require_source_object(
        cls,
        value: p.AttributeProbe,
        label: str = "native source definition",
    ) -> p.Infra.RopeSourceObject:
        """Admit source and scope capabilities only on native Python definitions.

        Returns:
            The original native definition by reference.

        Raises:
            TypeError: The producer does not supply a native source definition.

        """
        if not isinstance(
            value,
            tuple(
                cls.runtime_type("rope.base.pyobjectsdef", kind)
                for kind in ("PyClass", "PyFunction", "PyModule", "PyPackage")
            ),
        ) or not isinstance(value, p.Infra.RopeSourceObject):
            msg = f"expected a native Rope source definition: {label}"
            raise TypeError(msg)
        return value

    @classmethod
    def require_named_object(
        cls, value: p.AttributeProbe, label: str
    ) -> p.Infra.RopeNamedObject:
        """Admit name queries only on actual native class, function or module owners.

        Returns:
            The original named native object by reference.

        Raises:
            TypeError: The producer does not supply a native named object.

        """
        if not isinstance(
            value,
            tuple(
                cls.runtime_type(c.Infra.ROPE_PYOBJECTS_MODULE, kind)
                for kind in ("AbstractClass", "AbstractFunction", "AbstractModule")
            ),
        ) or not isinstance(value, p.Infra.RopeNamedObject):
            msg = f"expected a named native Rope object: {label}"
            raise TypeError(msg)
        return value

    @classmethod
    def rope_error_types(cls) -> tuple[type[BaseException], ...]:
        """Return the generic Rope exception boundary.

        Returns:
            The generic Rope exception boundary.

        """
        return (cls.exception_type("rope.base.exceptions", "RopeError"),)

    @classmethod
    def rope_syntax_errors(cls) -> tuple[type[BaseException], ...]:
        """Return exceptions that signal unparseable Python source.

        Returns:
            Exceptions that signal unparseable Python source.

        """
        return (
            SyntaxError,
            cls.exception_type("rope.base.exceptions", "ModuleSyntaxError"),
        )

    @classmethod
    def runtime_errors(cls) -> tuple[type[BaseException], ...]:
        """Return recoverable exceptions raised by Rope operations.

        Returns:
            Recoverable exceptions raised by Rope operations.

        """
        return (
            cls.exception_type("rope.base.exceptions", "RefactoringError"),
            cls.exception_type("rope.base.exceptions", "ResourceNotFoundError"),
            # Module probing (longest-prefix module/class split) treats a
            # missing module as "keep splitting", never as a hard failure.
            cls.exception_type("rope.base.exceptions", "ModuleNotFoundError"),
            AttributeError,
        )

    @classmethod
    def import_organizer(
        cls,
        rope_project: p.Infra.RopeProject,
    ) -> p.Infra.RopeImportOrganizer:
        """Open Rope's import organizer for one project.

        Returns:
            The native organizer.

        Raises:
            TypeError: If the native organizer lacks the declared contract.

        """
        organizer_factory = cls.runtime_callable(
            c.Infra.ROPE_IMPORTUTILS_MODULE,
            "ImportOrganizer",
        )
        organizer = organizer_factory(rope_project)
        if not isinstance(organizer, p.Infra.RopeImportOrganizer):
            msg = "rope ImportOrganizer does not satisfy p.Infra.RopeImportOrganizer"
            raise TypeError(msg)
        return organizer

    @classmethod
    def rope_unresolved_error_types(cls) -> tuple[type[BaseException], ...]:
        """Return Rope exceptions for statically unresolved modules or attributes.

        Returns:
            Rope exceptions raised when a native lookup resolves nothing.

        """
        return tuple(
            cls.exception_type("rope.base.exceptions", name)
            for name in (
                "ModuleNotFoundError",
                "BadIdentifierError",
                "AttributeNotFoundError",
            )
        )

    @classmethod
    def runtime_type(cls, module_name: str, attribute: str) -> type[p.AttributeProbe]:
        """Load one Rope class by module and name.

        Returns:
            The native class.

        Raises:
            TypeError: If the attribute is not a class.

        """
        candidate: type[p.AttributeProbe] | p.AttributeProbe = getattr(
            import_module(module_name),
            attribute,
        )
        if not isinstance(candidate, type):
            msg = f"rope attribute is not a type: {module_name}.{attribute}"
            raise TypeError(msg)
        return candidate

    @classmethod
    def runtime_callable(
        cls,
        module_name: str,
        attribute: str,
    ) -> Callable[..., p.AttributeProbe]:
        """Load one Rope callable by module and name.

        Returns:
            The native callable.

        Raises:
            TypeError: If the attribute is not callable.

        """
        candidate: Callable[..., p.AttributeProbe] | p.AttributeProbe = getattr(
            import_module(module_name),
            attribute,
        )
        if not callable(candidate):
            msg = f"rope attribute is not callable: {module_name}.{attribute}"
            raise TypeError(msg)
        return candidate

    @classmethod
    def changed_source(
        cls, source: str, rewrites: Sequence[p.Infra.SourceRewrite]
    ) -> str:
        """Apply checked, disjoint edits through Rope's change collector.

        Returns:
            The edited source, or the same source when no edit changes it.

        Raises:
            TypeError: If Rope ChangeCollector has an invalid contract; or if Rope
                ChangeCollector returned a non-source result.
            ValueError: If Rope source edits overlap or escape their snapshot.

        """
        collector = cls.runtime_callable("rope.base.codeanalyze", "ChangeCollector")(
            source,
        )
        add = getattr(collector, "add_change", None)
        changed = getattr(collector, "get_changed", None)
        if not callable(add) or not callable(changed):
            msg = "Rope ChangeCollector has an invalid contract"
            raise TypeError(msg)
        end = 0
        for rewrite in sorted(rewrites, key=lambda item: (item.start, item.end)):
            if rewrite.start < end or not 0 <= rewrite.start <= rewrite.end <= len(
                source,
            ):
                msg = "Rope source edits overlap or escape their snapshot"
                raise ValueError(msg)
            add(rewrite.start, rewrite.end, rewrite.text)
            end = rewrite.end
        updated = changed()
        if updated is None:
            updated = source
        if not isinstance(updated, str):
            msg = "Rope ChangeCollector returned a non-source result"
            raise TypeError(msg)
        return updated

    @classmethod
    def exception_type(cls, module_name: str, attribute: str) -> type[BaseException]:
        """Load one Rope exception class by module and name.

        Returns:
            The native exception class.

        Raises:
            TypeError: If the attribute is not an exception class.

        """
        candidate = cls.runtime_type(module_name, attribute)
        if not issubclass(candidate, BaseException):
            msg = f"rope attribute is not an exception type: {module_name}.{attribute}"
            raise TypeError(msg)
        return candidate

    @classmethod
    def semantic_module(
        cls, value: p.AttributeProbe
    ) -> TypeIs[p.Infra.RopeSemanticModule]:
        """Admit module attributes only on the SDK's native module lineage.

        Returns:
            Whether the native module exposes its complete semantic interface.

        """
        return isinstance(
            value, cls.runtime_type(c.Infra.ROPE_PYOBJECTS_MODULE, "AbstractModule")
        ) and isinstance(value, p.Infra.RopeSemanticModule)

    @classmethod
    def require_semantic_module(
        cls, value: p.AttributeProbe
    ) -> p.Infra.RopeSemanticModule:
        """Admit a fetched native builtin, package, or source semantic module.

        Returns:
            The original module exposing the native semantic capability.

        Raises:
            TypeError: The provider is not a native semantic module.

        """
        if not cls.semantic_module(value):
            missing = sorted(
                member
                for member in get_protocol_members(p.Infra.RopeSemanticModule)
                if not hasattr(value, member)
            )
            message = (
                "Rope provider has no native semantic module: "
                f"{type(value).__module__}.{type(value).__qualname__}; "
                f"missing members={missing}"
            )
            raise TypeError(message)
        return value


__all__: list[str] = ["FlextInfraUtilitiesRopeRuntimeBase"]
