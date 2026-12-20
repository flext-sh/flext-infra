"""Owned code retains native process and isolated-execution applicability.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import json
from collections.abc import Sequence

import flext_infra
from tests import m, tm


class TestsSemanticExecutionRoles:
    """Native role evidence, not entrypoint spelling, controls applicability."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "flags", [("-I",), ("-S",), ("-I", "-S"), ("-I", "-S", "-P")]
    )
    def test_isolated_role_does_not_accept_caller_interpreter_policy(
        flags: Sequence[str],
    ) -> None:
        """Flags are derived from the shared role, never independently promised."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="python_flags"
        ):
            m.Cli.PythonScriptExecution.model_validate_json(
                json.dumps({
                    "module": "role_probe.entrypoint",
                    "role": "isolated-stdlib",
                    "python_flags": flags,
                })
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_isolated_role_derives_the_native_interpreter_contract() -> None:
        """The actual producer gets both Python isolation/no-site protocol flags."""
        execution = m.Cli.PythonScriptExecution(
            module="role_probe.entrypoint", role="isolated-stdlib"
        )
        tm.ok({"-I", "-S"} <= set(execution.python_flags))
