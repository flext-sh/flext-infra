"""Generated Make authentication through explicit environment credentials.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


_STATUS = m.Infra.MakeVerbSpec(name="status", description="Probe the active runtime.")


class TestsFlextInfraCodegenMakeAuthentication:
    """Prove local verbs run without extracting a stored GitHub credential."""

    @staticmethod
    def _write_gh_config(tmp_path: Path, token: str) -> Path:
        """Write a gh config directory whose stored token is ``token``.

        Returns:
            The ``GH_CONFIG_DIR`` path.

        """
        gh_config = tmp_path / "gh-config"
        gh_config.mkdir()
        (gh_config / "hosts.yml").write_text(
            "github.com:\n"
            f"    oauth_token: {token}\n"
            "    user: fixture\n"
            "    git_protocol: https\n",
            encoding="utf-8",
        )
        return gh_config

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "verb", ["status", "help", "clean"]
    )
    def test_local_verbs_need_no_credential(tmp_path: Path, verb: str) -> None:
        """Local public verbs complete without a GitHub credential."""
        project_root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=u.Tests.MakeEnvironmentShape(package=False, extra_verbs=(_STATUS,)),
        )
        stored = "fixture-stored-token"
        gh_config = TestsFlextInfraCodegenMakeAuthentication._write_gh_config(
            tmp_path, stored
        )
        if verb != "help":
            tm.ok(u.Tests.create_python_environment(project_root))
        if verb == "status":
            (project_root / "custom.mk").write_text(
                "_custom-status:\n"
                '\t@test -z "$${GITHUB_TOKEN:-}$${GH_TOKEN:-}$${MISE_GITHUB_TOKEN:-}"\n'
                "\t@printf '%s\\n' offline-status-handler-complete\n",
                encoding="utf-8",
            )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", verb],
                cwd=project_root,
                env={
                    "GH_CONFIG_DIR": str(gh_config),
                    c.Infra.ENV_VAR_GITHUB_ACTIONS: "",
                    config.Infra.codegen.make.ci.variable: "",
                },
            ),
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        if verb == "status":
            lines = process.stdout.splitlines()
            tm.that(lines.count("offline-status-handler-complete"), eq=1)
        tm.that(process.stdout + process.stderr, lacks=stored)
        tm.that(
            u.Infra.runtime_environment_dir(project_root).exists(),
            eq=verb != "help",
        )
