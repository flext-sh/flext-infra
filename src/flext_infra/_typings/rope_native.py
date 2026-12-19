"""Native Rope SDK aliases independent of structural protocol declarations.

Each alias value reads the engine's own class through the
``FlextInfraRefactorEngine`` lazy entry, and a PEP 695 alias evaluates its value
only on first read of ``__value__``: composing ``t`` imports no engine module
(FLEXT ADR-018, no pre-discovery).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import flext_infra


class FlextInfraTypesRopeNative:
    """SDK identities consumed by native adapters and structural declarations."""

    type RopeNativeCore = flext_infra.FlextInfraRefactorEngine.nodes.base.pycore.PyCore
    type RopeNativeObject = (
        flext_infra.FlextInfraRefactorEngine.nodes.base.pyobjects.PyObject
    )
    type RopeNativeProject = (
        flext_infra.FlextInfraRefactorEngine.nodes.base.project.Project
    )
    type RopeNativeImportStyle = (
        flext_infra.FlextInfraRefactorEngine.nodes.base.prefs.ImportStyle
    )
    type RopeNativeImportPrefs = (
        flext_infra.FlextInfraRefactorEngine.nodes.base.prefs.ImportPrefs
    )
    type RopeNativeSourceModule = (
        flext_infra.FlextInfraRefactorEngine.nodes.base.pyobjectsdef.PyModule
    )
    type RopeNativeParsedModule = (
        flext_infra.FlextInfraRefactorEngine.nodes.base.pyobjectsdef.PyModule
        | flext_infra.FlextInfraRefactorEngine.nodes.base.pyobjectsdef.PyPackage
    )
    type RopeNativeSemanticModule = (
        flext_infra.FlextInfraRefactorEngine.nodes.base.builtins.BuiltinModule
        | RopeNativeParsedModule
    )
    type RopeNativeResource = (
        flext_infra.FlextInfraRefactorEngine.nodes.base.resources.Resource
    )
    type RopeNativeMatch = (
        flext_infra.FlextInfraRefactorEngine.nodes.refactor.similarfinder.ExpressionMatch
        | flext_infra.FlextInfraRefactorEngine.nodes.refactor.similarfinder.StatementMatch
    )
    type RopeNativeBindingIndex = flext_infra.FlextInfraRefactorEngine.nodes.base.sourcebindings.SourceBindingIndex
    type RopeNativeStringMapping = flext_infra.FlextInfraRefactorEngine.nodes.base.sourcebindings.SourceStringMapping


__all__: list[str] = ["FlextInfraTypesRopeNative"]
