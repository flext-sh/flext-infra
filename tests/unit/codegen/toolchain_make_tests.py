"""Runtime contract for recursive GNU Make in generated projects.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from flext_infra import config
from tests import c, m, tm, u


class TestsFlextInfraToolchainMake:
    """The generated Makefile recurses through the system-owned GNU Make."""

    @staticmethod
    @c.Tests.MARK.slow
    @c.Tests.MARK.parametrize("database_inspection", [False, True])
    def test_public_make_keeps_native_recursion_when_path_shadows_bare_invoker(
        tmp_path: Path,
        *,
        database_inspection: bool,
    ) -> None:
        """A bare MAKE_COMMAND must not recurse into a tool-manager shim."""
        project = tmp_path / "shadowed project"
        workspace = u.Tests.standalone_workspace(project)
        u.Tests.copy_tracked_mise_seeds(project)
        (project / c.Infra.MAKEFILE_FILENAME).write_text(
            u.Tests.conform_makefile_text(project, workspace),
            encoding=c.DEFAULT_ENCODING,
        )
        native_make = Path(
            tm.not_none(shutil.which(c.Infra.MAKE, path=os.defpath))
        ).resolve()
        shim_dir = tmp_path / "shims"
        shim_dir.mkdir()
        shim = shim_dir / c.Infra.MAKE
        shim.symlink_to(Path(sys.executable).resolve())
        environment = {"PATH": os.pathsep.join((str(shim_dir), os.defpath))}
        flags = ["-pn"] if database_inspection else []
        if database_inspection:
            environment.update({"CI": "true", "GITHUB_ACTIONS": "true"})
        process = tm.ok(
            u.Cli.run_raw(
                [str(native_make), *flags, "help", f"MAKE_COMMAND={c.Infra.MAKE}"],
                cwd=project,
                options=m.Cli.ProcessOptions(
                    env=environment,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        profile = c.Infra.MakeProfile.STANDALONE.value
        tm.that(process.stdout, has=f"[{profile}]")
        if database_inspection:
            tm.that(process.stdout, has=f"SELF_MAKE_EXECUTABLE := {native_make}")
            tm.that(process.stdout, lacks="ADMISSION_SYSTEMD_RUN :=")
        tm.that(shim.resolve(), eq=Path(sys.executable).resolve())

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("signal", "token"),
        [
            ({"GITHUB_ACTIONS": "true"}, "value"),
            ({"PREK_HOOK_STAGE": "pre-commit"}, "pre_commit_value"),
            ({"PREK_HOOK_STAGE": "pre-push"}, "local_value"),
        ],
    )
    def test_bare_verb_detects_its_context_natively(
        tmp_path: Path,
        signal: dict[str, str],
        token: str,
    ) -> None:
        """A bare verb derives its CI context from native signals (ADR-037)."""
        project = tmp_path / "project"
        workspace = u.Tests.standalone_workspace(project)
        u.Tests.copy_tracked_mise_seeds(project)
        (project / c.Infra.MAKEFILE_FILENAME).write_text(
            u.Tests.conform_makefile_text(project, workspace),
            encoding=c.DEFAULT_ENCODING,
        )
        ci = config.Infra.codegen.make.ci
        process = tm.ok(
            u.Cli.run_raw(
                [c.Infra.MAKE, "-pn", "help"],
                cwd=project,
                options=m.Cli.ProcessOptions(
                    env={ci.variable: "caller-value", **signal},
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(process.stdout, has=f"{ci.variable} := {getattr(ci, token)}\n")
