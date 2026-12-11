"""Generated Make authentication through explicit environment credentials.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from flext_infra import config
from tests import c, m, tm, u

pytestmark = c.Tests.MARK.slow


_STATUS = m.Infra.MakeVerbSpec(name="status", description="Probe the active runtime.")


class TestsFlextInfraCodegenMakeAuthentication:
    """Prove the one credential reaches tools and local operations need none."""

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
    def _probe_credential(
        tmp_path: Path,
        expected: str,
        env: Mapping[str, str],
    ) -> None:
        """Run a public verb whose tool child asserts every credential name."""
        project_root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=u.Tests.MakeEnvironmentShape(package=False, extra_verbs=(_STATUS,)),
        )
        tm.ok(u.Tests.create_python_environment(project_root))
        (project_root / "auth_probe.py").write_text(
            "import os\n"
            "assert all(os.environ[name] == os.environ['EXPECTED_CREDENTIAL'] "
            "for name in ('GITHUB_TOKEN', 'GH_TOKEN', 'MISE_GITHUB_TOKEN'))\n"
            "assert 'GITHUB_API_TOKEN' not in os.environ\n"
            "print('environment-authenticated')\n",
            encoding="utf-8",
        )
        (project_root / "custom.mk").write_text(
            "_custom-status:\n"
            '\t@mise -C "$(PROJECT_ROOT)" exec -- '
            '"$(RUNTIME_PYTHON)" "$(PROJECT_ROOT)/auth_probe.py"\n',
            encoding="utf-8",
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "status"],
                cwd=project_root,
                env={
                    c.Infra.ENV_VAR_GITHUB_ACTIONS: "",
                    config.Infra.codegen.make.ci.variable: "",
                    "EXPECTED_CREDENTIAL": expected,
                    **env,
                },
            ),
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(process.stdout, has="environment-authenticated")
        source = next(
            (
                name
                for name in ("GITHUB_TOKEN", "GH_TOKEN", "MISE_GITHUB_TOKEN")
                if env.get(name)
            ),
            config.Infra.codegen.make.github_credential_command[0],
        )
        extraction = "not-selected" if source in env else "0"
        diagnostic = (
            f"github-auth source={source} extraction-exit={extraction} "
            "present=yes ci=unset"
        )
        tm.that(process.stdout.splitlines().count(diagnostic), eq=1)
        tm.that(process.stdout + process.stderr, lacks=expected)

    @staticmethod
    def test_make_exports_the_caller_credential_under_every_name(
        tmp_path: Path,
    ) -> None:
        """GITHUB_TOKEN wins and replaces every inherited alias."""
        selected = "fixture-github-token"
        stale = "stale-alias"
        TestsFlextInfraCodegenMakeAuthentication._probe_credential(
            tmp_path,
            selected,
            {
                "GITHUB_TOKEN": selected,
                "GH_TOKEN": stale,
                "MISE_GITHUB_TOKEN": stale,
                "GITHUB_API_TOKEN": stale,
            },
        )

    @staticmethod
    @c.Tests.MARK.parametrize("alias", ["GH_TOKEN", "MISE_GITHUB_TOKEN"])
    def test_make_promotes_an_alias_when_github_token_is_absent(
        tmp_path: Path,
        alias: str,
    ) -> None:
        """A caller that supplies only an alias authenticates every tool."""
        selected = "fixture-alias-token"
        TestsFlextInfraCodegenMakeAuthentication._probe_credential(
            tmp_path,
            selected,
            {alias: selected},
        )

    @staticmethod
    def test_credential_command_answers_before_mise_is_acquired(
        tmp_path: Path,
    ) -> None:
        """A fresh machine reads gh's token directly; the pinned Mise is absent.

        Premise (flext-s2ugf.3.13): the pinned Mise lives in Mise's data dir and
        exists only after acquisition; routing the credential command through it
        made `make upg` refuse before it could install Mise.
        """
        selected = "fixture-fresh-gh-token"
        empty_data = tmp_path / "empty-mise-data"
        empty_data.mkdir()
        fresh_bin = tmp_path / "fresh-bin"
        fresh_bin.mkdir()
        credential_executable = config.Infra.codegen.make.github_credential_command[0]
        fresh_gh = fresh_bin / credential_executable
        fresh_gh.write_text(f"#!/bin/sh\nprintf '%s\\n' {selected}\n", encoding="utf-8")
        fresh_gh.chmod(0o755)
        project_root, _ = u.Tests.render_make_environment(
            tmp_path / "project",
            c.Infra.MakeProfile.STANDALONE,
            shape=u.Tests.MakeEnvironmentShape(package=False, extra_verbs=(_STATUS,)),
        )
        tm.ok(u.Tests.create_python_environment(project_root))
        (project_root / "custom.mk").write_text(
            "_custom-status:\n"
            '\t@test "$${GITHUB_TOKEN}" = "$${EXPECTED_CREDENTIAL}"\n'
            "\t@printf '%s\\n' fresh-credential-selected\n",
            encoding="utf-8",
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "status"],
                cwd=project_root,
                env={
                    c.Infra.ENV_VAR_GITHUB_ACTIONS: "",
                    config.Infra.codegen.make.ci.variable: "",
                    "EXPECTED_CREDENTIAL": selected,
                    "MISE_DATA_DIR": str(empty_data),
                    "PATH": f"{fresh_bin}{os.pathsep}{os.environ['PATH']}",
                },
            ),
        )

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        lines = process.stdout.splitlines()
        tm.that(lines.count("fresh-credential-selected"), eq=1)
        tm.that(
            lines.count(
                f"github-auth source={credential_executable} extraction-exit=0 "
                "present=yes ci=unset"
            ),
            eq=1,
        )
        tm.that(process.stdout + process.stderr, lacks=selected)

    @staticmethod
    def test_make_reads_the_declared_credential_command(tmp_path: Path) -> None:
        """Without a caller credential, gh's stored token authenticates every tool."""
        selected = "fixture-gh-stored-token"
        gh_config = TestsFlextInfraCodegenMakeAuthentication._write_gh_config(
            tmp_path, selected
        )
        TestsFlextInfraCodegenMakeAuthentication._probe_credential(
            tmp_path / "project",
            selected,
            {"GH_CONFIG_DIR": str(gh_config)},
        )

    @staticmethod
    @c.Tests.MARK.parametrize("verb", ["status", "help", "clean"])
    def test_local_verbs_need_no_credential(tmp_path: Path, verb: str) -> None:
        """Local public verbs complete without a GitHub credential."""
        project_root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=u.Tests.MakeEnvironmentShape(package=False, extra_verbs=(_STATUS,)),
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
            diagnostic = next(line for line in lines if line.startswith("github-auth "))
            tm.that(diagnostic, has="present=no ci=unset")
        tm.that(
            u.Infra.runtime_environment_dir(project_root).exists(),
            eq=verb != "help",
        )

    @staticmethod
    @c.Tests.MARK.parametrize("verb", ["setup", "upg"])
    @c.Tests.MARK.parametrize("local_ci", [False, True])
    @c.Tests.MARK.parametrize(
        "selection_origin",
        ["absent", "environment", "command-line"],
    )
    def test_network_bootstrap_retains_credential_failure_before_first_lock(
        tmp_path: Path,
        verb: str,
        selection_origin: str,
        *,
        local_ci: bool,
    ) -> None:
        """Real gh failure stops public provisioning before Mise can write locks."""
        profile = c.Infra.MakeProfile.STANDALONE
        project_root, _ = u.Tests.render_make_environment(
            tmp_path,
            profile,
        )
        locks = {
            path: path.read_bytes()
            for path in (
                project_root / c.Infra.MISE_LOCK_FILENAME,
                project_root / "uv.lock",
            )
            if path.exists()
        }
        ci = config.Infra.codegen.make.ci
        selection = {
            "GITHUB_CREDENTIAL_SOURCE": "anonymous",
            "GITHUB_CREDENTIAL_STATUS": "0",
            "PUBLIC_VERBS": "",
        }
        arguments = ["--no-print-directory", verb]
        if selection_origin == "command-line":
            arguments.extend(f"{name}={value}" for name, value in selection.items())
        process = tm.ok(
            u.Tests.run_isolated_make(
                arguments,
                cwd=project_root,
                env={
                    c.Infra.ENV_VAR_GITHUB_ACTIONS: "",
                    ci.variable: ci.local_value if local_ci else "",
                    **(selection if selection_origin == "environment" else {}),
                },
            ),
        )
        tm.fail(u.Cli.process_succeeded(process.outcome))
        diagnostic = next(
            line
            for line in process.stderr.splitlines()
            if line.startswith("ERROR: the declared GitHub credential command ")
        )
        tm.that(
            diagnostic,
            has=" ".join(config.Infra.codegen.make.github_credential_command),
        )
        extraction_exit = diagnostic.split(" exited ", 1)[1].split()[0]
        tm.that(int(extraction_exit), ne=0)
        auth = (
            "github-auth source="
            f"{config.Infra.codegen.make.github_credential_command[0]} "
            f"extraction-exit={extraction_exit} present=no "
            f"ci={'local' if local_ci else 'unset'}"
        )
        tm.that(process.stderr.splitlines().count(auth), eq=1)
        tm.that(
            process.stderr,
            has=[
                "the declared GitHub credential command",
                f"exited {extraction_exit}",
                "without a token; refusing anonymous network access",
            ],
        )
        tm.that(process.stderr, has=f"Error {extraction_exit}")
        tm.that(process.stdout + process.stderr, lacks="oauth_token")
        report = m.Infra.WorkspaceOperationReport.model_validate_json(
            (
                project_root / c.Infra.WORKSPACE_BOOTSTRAP_REPORT_RELATIVE_PATH
            ).read_bytes(),
        )
        candidate = tm.ok(
            u.Cli.run(
                ["git", "rev-parse", "--verify", "HEAD"],
                m.Cli.RunRequest(cwd=project_root, check=False),
            ),
        )
        tm.that(
            report.candidate_read_exit_code,
            eq=candidate.outcome.raw_return_code,
        )
        tm.that(
            report.candidate_sha,
            eq=(
                candidate.stdout.strip()
                if candidate.outcome.raw_return_code == 0
                else None
            ),
        )
        tm.that(report.scope, eq=(Path(),))
        tm.that(len(report.receipts), eq=1)
        receipt = report.receipts[0]
        tm.that(receipt.stage, eq="network-auth")
        tm.that(receipt.native_exit_code, eq=int(extraction_exit))
        tm.that(receipt.completed, eq=False)
        tm.that(receipt.files, eq=())
        tm.that(receipt.root, eq=Path())
        tm.fail(u.Infra.runtime_environment_dir(project_root).exists())
        for path, content in locks.items():
            tm.that(path.read_bytes(), eq=content)
