"""Preserve native acquisition failures through public make setup.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from pathlib import Path

import flext_infra
from tests import c, m, tm, u


class TestsFlextInfraMiseAcquisitionFailure:
    """A broken existing executable never selects installation as recovery."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", list(c.Infra.MakeProfile)
    )
    def test_existing_mise_failure_stops_before_provisioning(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Preserve the native execution error without replacing it with curl.

        The fixture selects the real installed release so the pinned-version
        acquisition contract remains exercised when policy selects latest.
        """
        release = tm.ok(
            u.Cli.run([c.Infra.MISE, "--version"], m.Cli.RunRequest()).map(
                lambda output: output.stdout.strip()
            )
        ).split()[0]
        shape = (
            u.Tests.MakeEnvironmentShape(project_name=c.Infra.PKG_ROOT)
            if profile is c.Infra.MakeProfile.WORKSPACE
            else u.Tests.MakeEnvironmentShape()
        )
        project = tmp_path / profile.value / shape.project_name
        declaration = project / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        declaration.parent.mkdir(parents=True)
        tm.ok(
            u.Cli.yaml_dump(
                declaration,
                {"Infra": {"codegen": {"toolchain": {"mise_version": release}}}},
            ),
        )
        beads = u.Tests.beads_project(shape.project_name)
        u.Tests.WorktreeFixture.initialize_governed_project(
            project,
            shape.project_name,
            beads=u.Tests.BeadsIdentity(
                workspace=beads.workspace,
                database=beads.database,
                issue_prefix=beads.issue_prefix,
            ),
        )
        u.Tests.write_standalone_workspace_manifest(
            project,
            shape.project_name,
            role=profile,
        )
        tm.ok(
            u.Tests.materialize_codegen_plans(
                u.Tests.conform_plan_result(
                    project,
                    u.Tests.conform_request(
                        project,
                        what=c.Infra.CodegenConformSurface.MAKEFILE,
                    ),
                ).map(lambda plan: tuple(plan.files)),
            ),
        )
        inputs = tm.ok(u.Infra.load_codegen_inputs(project))
        environment = dict(u.Tests.cold_mise_environment(tmp_path))
        suffix = ".exe" if os.name == "nt" else ""
        executable = Path(environment[c.Infra.MISE_BOOTSTRAP_STORAGE_ROOT_VARIABLE]) / (
            inputs.spec.toolchain.mise_bootstrap_binary + suffix
        )
        executable.mkdir(parents=True)
        executable.chmod(0o755)
        native = tm.ok(
            u.Cli.run(
                ["sh", "-c", 'exec "$1" --version', "sh", executable.as_posix()],
                m.Cli.RunRequest(check=False, cwd=project),
            ),
        )
        tm.that(
            native.outcome.raw_return_code,
            eq=126,
            msg=native.stdout + native.stderr,
        )
        home = tmp_path / "home"
        home.mkdir()
        environment.update({
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "PATH": str(u.Tests.system_path_without_mise(tmp_path)),
            "LC_ALL": "C",
            inputs.spec.make.ci.variable: inputs.spec.make.ci.value,
            "https_proxy": "http://127.0.0.1:9",
            "HTTPS_PROXY": "http://127.0.0.1:9",
            "no_proxy": "",
            "NO_PROXY": "",
        })
        locks = (
            project / c.Infra.MISE_LOCK_FILENAME,
            project / c.Infra.UV_LOCK_FILENAME,
        )
        before = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path)) for path in locks
        )
        result = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=project,
                env=environment,
            ),
        )
        output = result.stdout + result.stderr
        tm.that(result.outcome.raw_return_code, eq=2, msg=output)
        tm.that(
            result.stderr,
            has=f"Error {native.outcome.raw_return_code}",
            msg=output,
        )
        tm.that(output, lacks="curl:")
        tm.that(executable.is_dir(), eq=True)
        tm.that(
            tuple(tm.ok(u.Cli.atomic_read_binary_file_state(path)) for path in locks),
            eq=before,
        )
        tm.fail((project / c.Infra.ENVIRONMENT_DIRECTORY).exists())
