# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit.codegen package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.codegen.ci_matrix_support import (
        TestsFlextInfraCodegenCiMatrixSupport,
    )
    from tests.unit.codegen.layout_support import TestsFlextInfraCodegenLayoutSupport
    from tests.unit.codegen.lazy_init_no_standins_tests import (
        TestsFlextInfraLazyInitNoStandins,
    )
    from tests.unit.codegen.lazy_init_test_namespace_tests import (
        TestsFlextInfraLazyInitTestNamespace,
    )
    from tests.unit.codegen.test_codegen_ci_matrix import TestsFlextInfraCodegenCiMatrix
    from tests.unit.codegen.test_codegen_ci_matrix_analysis import (
        TestsFlextInfraCodegenCiMatrixAnalysis,
    )
    from tests.unit.codegen.test_codegen_ci_matrix_artifacts import (
        TestsFlextInfraCodegenCiMatrixArtifacts,
    )
    from tests.unit.codegen.test_codegen_lock_ownership import (
        TestsFlextInfraCodegenLockOwnership,
    )
    from tests.unit.codegen.test_facade_foreign_publication import (
        TestsFlextInfraFacadeForeignPublication,
    )
    from tests.unit.codegen.test_facade_operations import (
        TestsFlextInfraFacadeOperationForms,
        TestsFlextInfraFacadeOperations,
    )
    from tests.unit.codegen.test_facade_published_object import (
        TestsFlextInfraFacadePublishedObject,
    )
    from tests.unit.codegen.test_protocol_projection_cache import (
        TestsProtocolProjectionCache,
    )
    from tests.unit.codegen.test_protocol_retired_model_projection import (
        TestsProtocolRetiredModelProjection,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "TestsFlextInfraCodegenCiMatrix": ".test_codegen_ci_matrix",
    "TestsFlextInfraCodegenCiMatrixAnalysis": ".test_codegen_ci_matrix_analysis",
    "TestsFlextInfraCodegenCiMatrixArtifacts": ".test_codegen_ci_matrix_artifacts",
    "TestsFlextInfraCodegenCiMatrixSupport": ".ci_matrix_support",
    "TestsFlextInfraCodegenLayoutSupport": ".layout_support",
    "TestsFlextInfraCodegenLockOwnership": ".test_codegen_lock_ownership",
    "TestsFlextInfraFacadeForeignPublication": ".test_facade_foreign_publication",
    "TestsFlextInfraFacadeOperationForms": ".test_facade_operations",
    "TestsFlextInfraFacadeOperations": ".test_facade_operations",
    "TestsFlextInfraFacadePublishedObject": ".test_facade_published_object",
    "TestsFlextInfraLazyInitNoStandins": ".lazy_init_no_standins_tests",
    "TestsFlextInfraLazyInitTestNamespace": ".lazy_init_test_namespace_tests",
    "TestsProtocolProjectionCache": ".test_protocol_projection_cache",
    "TestsProtocolRetiredModelProjection": ".test_protocol_retired_model_projection",
}
__all__ = (
    "TestsFlextInfraCodegenCiMatrix",
    "TestsFlextInfraCodegenCiMatrixAnalysis",
    "TestsFlextInfraCodegenCiMatrixArtifacts",
    "TestsFlextInfraCodegenCiMatrixSupport",
    "TestsFlextInfraCodegenLayoutSupport",
    "TestsFlextInfraCodegenLockOwnership",
    "TestsFlextInfraFacadeForeignPublication",
    "TestsFlextInfraFacadeOperationForms",
    "TestsFlextInfraFacadeOperations",
    "TestsFlextInfraFacadePublishedObject",
    "TestsFlextInfraLazyInitNoStandins",
    "TestsFlextInfraLazyInitTestNamespace",
    "TestsProtocolProjectionCache",
    "TestsProtocolRetiredModelProjection",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
