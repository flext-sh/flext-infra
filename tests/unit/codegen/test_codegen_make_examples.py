"""Repository examples metadata uses a typed module name.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import flext_infra
from tests import m, u


class TestsFlextInfraCodegenMakeExamples:
    """Reject malformed examples module declarations at the repository boundary."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "module",
        [
            "",
            ".runtime",
            "examples..runtime",
            "../runtime",
            "examples/runtime",
            "examples.runtime;touch effect",
            "$(shell touch effect)",
            "examples.runtime\n",
        ],
    )
    def test_malformed_declaration_is_rejected(module: str) -> None:
        """Module input cannot inject Make or shell source or traverse directories."""
        payload = u.Tests.repository_ref("fixture-project").model_dump()
        payload["examples_module"] = module
        with flext_infra.FlextInfraTestRunner.nodes.raises(m.ValidationError):
            _ = m.Infra.RepositoryRef.model_validate(payload)
