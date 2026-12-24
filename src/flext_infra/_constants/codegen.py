"""Centralized constants for the codegen package.

All constants used across codegen modules are defined here to avoid
duplication and ensure single-source-of-truth for configuration values.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, ClassVar

from flext_infra._constants import (
    FlextInfraConstantsCodegenDetection,
    FlextInfraConstantsCodegenLazy,
    FlextInfraConstantsCodegenRenderNames,
    FlextInfraConstantsConfig,
    FlextInfraConstantsWorkspace,
)

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsCodegen(
    FlextInfraConstantsCodegenLazy,
    FlextInfraConstantsCodegenDetection,
    FlextInfraConstantsCodegenRenderNames,
):
    """Namespace for all codegen-related constants."""

    FILE_ONLY_SURFACES: ClassVar[
        frozenset[FlextInfraConstantsConfig.CodegenConformSurface]
    ] = frozenset((
        FlextInfraConstantsConfig.CodegenConformSurface.LAZY_INIT,
        FlextInfraConstantsConfig.CodegenConformSurface.FACADES,
    ))
    "Surfaces planned for one exact module destination, never repository fans."
    ATOMIC_SOURCE_DRIFT_PREFIX: ClassVar[str] = "atomic source changed: "
    "Producer-owned prefix of the file utility concurrent-write refusal."

    SELF_SCOPE_SURFACES: ClassVar[
        frozenset[FlextInfraConstantsConfig.CodegenConformSurface]
    ] = frozenset((
        FlextInfraConstantsConfig.CodegenConformSurface.ENVRC,
        FlextInfraConstantsConfig.CodegenConformSurface.GITIGNORE,
        FlextInfraConstantsConfig.CodegenConformSurface.MISE_CONFIG,
    ))
    "Surfaces restricted to the self repository scope."

    DECLARED_TARGET_SURFACES: ClassVar[
        frozenset[FlextInfraConstantsConfig.CodegenConformSurface]
    ] = SELF_SCOPE_SURFACES | frozenset((
        FlextInfraConstantsConfig.CodegenConformSurface.MAKEFILE,
        FlextInfraConstantsConfig.CodegenConformSurface.MARKDOWN,
        FlextInfraConstantsConfig.CodegenConformSurface.PYPROJECT,
        FlextInfraConstantsConfig.CodegenConformSurface.EDITOR,
    ))
    "Self-owned configuration is planned against the declared repository target."

    ALLOW_UNPROVISIONED_SURFACES: ClassVar[
        frozenset[FlextInfraConstantsConfig.CodegenConformSurface]
    ] = DECLARED_TARGET_SURFACES | frozenset((
        FlextInfraConstantsConfig.CodegenConformSurface.DOCS_CONFIG,
    ))
    "Declared configuration and docs can be rendered before member provisioning."

    GENERATION_RULE_IDS: ClassVar[tuple[str, ...]] = ("callback:import-normalization",)
    "Concrete codemod owners a complete generation applies first (ADR-037 item 1)."

    MISE_BOOTSTRAP_STORAGE_ROOT_VARIABLE: ClassVar[str] = "MISE_DATA_DIR"
    """Env key routing the packaged mise bootstrap to its storage root."""

    CONFIG_SPEC: ClassVar[tuple[str, int]] = (
        FlextInfraConstantsWorkspace.MISE_TOML_FILENAME,
        0o644,
    )

    JOURNAL_NAME: ClassVar[str] = "flext-infra-codegen-transaction-journal.json"

    SRC_MODULES: ClassVar[tuple[tuple[str, str, str, str], ...]] = (
        ("constants.py", "Constants", "FlextConstants", "Constants"),
        ("typings.py", "Types", "FlextTypes", "Type aliases"),
        ("protocols.py", "Protocols", "FlextProtocols", "Protocol definitions"),
        ("models.py", "Models", "FlextModels", "Domain models"),
        ("utilities.py", "Utilities", "FlextUtilities", "Utility functions"),
    )
    "Base module definitions for src/: (filename, class_suffix, base_class, docstring)."
    TESTS_MODULES: ClassVar[tuple[tuple[str, str, str, str], ...]] = tuple(
        (
            filename,
            suffix,
            base_class.replace("Flext", "FlextTests", 1),
            f"Test {description.lower()}",
        )
        for filename, suffix, base_class, description in SRC_MODULES
    )
    "Test modules inherit the source family shape through the test foundation."
    # Canonical root config/settings pair: a
    # private `_config.py`/`_settings.py` module exporting the singleton.
    # Consumed by the scaffold generator.
    RUNTIME_MODULES: ClassVar[tuple[tuple[str, str, str, str], ...]] = (
        ("_config.py", "Config", "FlextConfig", "Runtime config"),
        ("_settings.py", "Settings", "FlextSettings", "Runtime settings"),
    )
    "Runtime singleton modules for src/: (filename, class_suffix, base_class, doc)."
    VIOLATION_PATTERN: ClassVar[t.RegexPattern] = re.compile(
        r"\[(?P<rule>[A-Za-z0-9][A-Za-z0-9_.:,\-]*)\]\s+"
        r"(?P<module>[^:]+):(?P<line>\d+)\s+\u2014\s+(?P<message>.+)",
    )
    "Regex to parse violation strings: [rule-id] path:line — message."
    LOCK_FILE_SUFFIX: ClassVar[str] = ".lock"
    "Suffix of every lease file, which a disposable-target sweep never removes."

    # --- Quality gate constants (was: class QualityGate) ---
    QG_REPORT_DIR: ClassVar[str] = ".reports/codegen/constants-quality-gate"
    "Report directory for constants quality gate."
    QG_CHECK_NAMESPACE_COMPLIANCE: ClassVar[str] = "namespace_compliance"
    QG_CHECK_DUPLICATION_REDUCTION: ClassVar[str] = "duplication_reduction"
    QG_CHECK_TYPE_SAFETY: ClassVar[str] = "type_safety"
    QG_CHECK_LINT_CLEAN: ClassVar[str] = "lint_clean"


__all__: list[str] = ["FlextInfraConstantsCodegen"]
