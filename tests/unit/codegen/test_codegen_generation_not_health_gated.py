"""Standalone generation is never refused by a failed check (operator 2026-11-22).

Generation repairs the files that make ``make check`` fail, so a failed
``health-check`` record must not refuse it before admission.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import infra
from tests import FlextInfraConfig, c, m, t, u


class TestsFlextInfraCodegenGenerationNotHealthGated:
    """A failed check ledger never refuses standalone generation."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_failed_check_health_never_refuses_generation(
        monkeypatch: t.Tests.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Generation reaches admission although the last check failed."""
        root = tmp_path / "flext-health"
        u.Tests.standalone_workspace(root, "flext-health")
        ci = FlextInfraConfig.fetch_global().Infra.codegen.make.ci
        for exempt in (
            ci.variable,
            ci.remote_variable,
            c.Infra.GATE_REPEAT_HOOK_STAGE_ENV,
            ci.converge_variable,
        ):
            monkeypatch.delenv(exempt, raising=False)
        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
        (root / c.Infra.MAKEFILE_FILENAME).write_text(
            f"check:\n\t{ci.converge_variable}=1 $(SELF_MAKE) gen\n",
            encoding="utf-8",
        )
        u.Infra.gate_health_record(root.resolve(), "check", success=False)

        def stop(*_args: object, **_kwargs: object) -> None:
            raise StopIteration

        monkeypatch.setattr(u.Infra, "gate_admitted", stop)
        with flext_infra.FlextInfraTestRunner.nodes.raises(StopIteration):
            infra.codegen_generate(
                m.Infra.CodegenGenerateRequest(
                    root=root,
                    what=c.Infra.CodegenConformSurface.MAKEFILE,
                    scope=c.Infra.CodegenConformScope.SELF,
                )
            )
