"""Public setup route publishes the managed shell activation.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraShellActivation:
    """The route writes a fragment and idempotent startup blocks under HOME."""

    @staticmethod
    def _checkout(tmp_path: Path) -> Path:
        root, _ = u.Tests.render_make_environment(
            tmp_path / "checkout", c.Infra.MakeProfile.STANDALONE, makefile_only=True
        )
        return root

    @staticmethod
    def _publish(root: Path, home: Path) -> p.Cli.CommandOutput:
        policy = config.Infra.codegen.make.ci
        # Isolate startup files without relocating the provisioned Mise tools.
        bootstrap = config.Infra.codegen.toolchain.mise_bootstrap
        data_home = u.Infra.env_value("XDG_DATA_HOME") or str(
            Path.home() / bootstrap.posix_data_home
        )
        return tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    "workspace",
                    "publish-shell-activation",
                    "--repository-root",
                    str(root),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=Path(__file__).resolve().parents[3],
                    timeout=c.Infra.TIMEOUT_SHORT,
                    env={
                        policy.variable: "",
                        policy.remote_variable: "",
                        "HOME": str(home),
                        "XDG_DATA_HOME": data_home,
                        "XDG_CONFIG_HOME": "",
                    },
                ),
            )
        )

    def test_publishes_idempotent_activation_that_resolves_locked_tools(
        self, tmp_path: Path
    ) -> None:
        """Fragment and blocks appear once, foreign bytes stay, bash finds direnv."""
        root = self._checkout(tmp_path)
        home = tmp_path / "home"
        home.mkdir()
        foreign = b"alias ll='ls -l'\n"
        (home / ".bashrc").write_bytes(foreign)
        first = self._publish(root, home)
        tm.that(u.Cli.process_succeeded(first.outcome), eq=True, msg=first.stderr)
        fragment = home / ".config" / c.Infra.SETUP_SHELL_FRAGMENT_RELPATH
        tm.ok(fragment.is_file())
        bashrc = (home / ".bashrc").read_bytes()
        tm.that(bashrc.startswith(foreign), eq=True)
        tm.that(bashrc.count(c.Infra.SETUP_SHELL_BEGIN), eq=1)
        profile = (home / ".profile").read_bytes()
        tm.that(profile.count(c.Infra.SETUP_SHELL_BEGIN), eq=1)
        snapshot = (fragment.read_bytes(), bashrc, profile)
        second = self._publish(root, home)
        tm.that(u.Cli.process_succeeded(second.outcome), eq=True, msg=second.stderr)
        tm.that(
            (
                fragment.read_bytes(),
                (home / ".bashrc").read_bytes(),
                (home / ".profile").read_bytes(),
            ),
            eq=snapshot,
        )
        direnv = tm.ok(u.Infra.managed_mise_binary("direnv", root))
        found = tm.ok(
            u.Cli.run(
                ("bash", "-c", "command -v direnv"),
                m.Cli.RunRequest(
                    cwd=root,
                    env={"HOME": str(home), "BASH_ENV": str(fragment)},
                ),
            ).map(lambda output: output.stdout.strip())
        )
        tm.that(found, eq=str(direnv))
