"""Native Rope SDK aliases independent of structural protocol declarations.

The aliases serve the type checker only, so opening ``t`` imports no Rope; a
runtime check names the SDK class in the utility that owns it.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rope.base.builtins import BuiltinModule
    from rope.base.prefs import ImportPrefs
    from rope.base.project import Project
    from rope.base.pycore import PyCore
    from rope.base.pyobjects import PyObject
    from rope.base.pyobjectsdef import PyModule, PyPackage
    from rope.base.resources import Resource
    from rope.base.sourcebindings import SourceBindingIndex, SourceStringMapping


class FlextInfraTypesRopeNative:
    """SDK identities consumed by native adapters and structural declarations."""

    type RopeNativeCore = PyCore
    type RopeNativeObject = PyObject
    type RopeNativeProject = Project
    type RopeNativeImportPrefs = ImportPrefs
    type RopeNativeSourceModule = PyModule
    type RopeNativeParsedModule = PyModule | PyPackage
    type RopeNativeSemanticModule = BuiltinModule | RopeNativeParsedModule
    type RopeNativeResource = Resource
    type RopeNativeBindingIndex = SourceBindingIndex
    type RopeNativeStringMapping = SourceStringMapping


__all__: list[str] = ["FlextInfraTypesRopeNative"]
