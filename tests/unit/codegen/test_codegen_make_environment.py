"""Generated Make environment isolation contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import re
import shutil
import sys
from collections.abc import Mapping
from pathlib import Path

from flext_infra import config
from tests import c, m, p, t, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraCodegenMakeEnvironment:
    """Prove generated operations ignore the caller shell environment."""

    @u.Tests.fixture(scope="session")
    @staticmethod
    def _status_template(tmp_path_factory: t.Tests.TempPathFactory) -> Path:
        """Render the declared status verb and its activation artifacts once.

        Returns:
            The generated standalone template.

        """
        root, _ = u.Tests.render_make_environment(
            tmp_path_factory.mktemp("status-template"),
            c.Infra.MakeProfile.STANDALONE,
            shape=u.Tests.MakeEnvironmentShape(
                extra_verbs=(
                    m.Infra.MakeVerbSpec(
                        name="status", description="Probe activation."
                    ),
                ),
            ),
        )
        return root

    @u.Tests.fixture(scope="session")
    @staticmethod
    def _plain_template(tmp_path_factory: t.Tests.TempPathFactory) -> Path:
        """Render the standard standalone activation artifacts once.

        Returns:
            The generated template with the standard verbs.

        """
        root, _ = u.Tests.render_make_environment(
            tmp_path_factory.mktemp("plain-template"), c.Infra.MakeProfile.STANDALONE
        )
        return root

    @staticmethod
    def _activation_checkout(tmp_path: Path, template: Path) -> Path:
        """Copy and activate the template at its new physical root.

        Returns:
            The isolated checkout with its own Mise and direnv approval.

        """
        root = u.Tests.resolved_make_checkout(
            template, tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        u.Tests.copy_tracked_mise_seeds(root, source_root=template)
        tm.ok(
            u.Cli.run(["direnv", "allow", str(root)], m.Cli.RunRequest(cwd=root)).map(
                lambda _out: True
            )
        )
        return root

    @u.Tests.fixture
    @classmethod
    def status_checkout(cls, tmp_path: Path, _status_template: Path) -> Path:
        """Return an independent checkout declaring the status verb."""
        return cls._activation_checkout(tmp_path, _status_template)

    @u.Tests.fixture
    @classmethod
    def plain_checkout(cls, tmp_path: Path, _plain_template: Path) -> Path:
        """Return an independent checkout declaring only the standard verbs."""
        return cls._activation_checkout(tmp_path, _plain_template)

    @staticmethod
    def test_credential_rewrite_rejection_never_prints_the_git_key(
        tmp_path: Path,
        plain_checkout: Path,
    ) -> None:
        """Native Make refuses a credential-bearing rewrite without exposing it."""
        credential = "fixture-credential-sentinel"
        source = (
            f'[url "https://fixture-user:{credential}@github.com/"]\n'
            "\tinsteadOf = git@github.com:\n"
        )
        global_config = tmp_path / "isolated.gitconfig"
        global_config.write_text(source, encoding="utf-8")
        checked = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "check"],
                cwd=plain_checkout,
                env={
                    "GIT_CONFIG_GLOBAL": str(global_config),
                    "GIT_CONFIG_NOSYSTEM": c.ParserBooleanToken.ONE,
                },
            ),
        )
        tm.that(checked.outcome.raw_return_code, eq=2)
        tm.that(checked.stdout + checked.stderr, lacks=credential)
        tm.ok(bool(checked.stderr.strip()))
        tm.that(global_config.read_text(encoding="utf-8"), eq=source)

    @staticmethod
    def test_ci_dispatch_resolves_mise_tools_outside_the_project(
        tmp_path: Path,
        status_checkout: Path,
    ) -> None:
        """CI activates a verb inside the project Mise environment, as direnv does.

        CI publishes only cwd-scoped Mise shims, so without that environment a
        tool invoked from outside the project tree (a scratch repository a
        test builds) finds no configured version and the verb diverges from
        the same verb run locally.
        """
        tm.ok(u.Tests.create_python_environment(status_checkout))
        checkout_mise = Path(__file__).resolve().parents[3] / ".bin" / "mise"
        (status_checkout / ".bin").mkdir(exist_ok=True)
        (status_checkout / ".bin" / "mise").symlink_to(checkout_mise)
        outside = tmp_path / "outside-the-project"
        outside.mkdir()
        (status_checkout / "custom.mk").write_text(
            "_custom-status:\n"
            f'\t@cd "{outside}" && command -v uv > "$(PROJECT_ROOT)/tool.log"\n',
            encoding="utf-8",
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "status"],
                cwd=status_checkout,
                env={
                    config.Infra.codegen.make.ci.variable: (
                        config.Infra.codegen.make.ci.value
                    ),
                    "PATH": os.pathsep.join(("/usr/bin", "/bin")),
                },
            ),
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        resolved = (status_checkout / "tool.log").read_text(encoding="utf-8").strip()
        tm.that(resolved, has=f"{os.sep}installs{os.sep}uv{os.sep}")

    @staticmethod
    def _lane_scope_over_host_gh(
        tmp_path: Path,
        project_root: Path,
        credential: str,
    ) -> dict[str, str]:
        """Return a parent Make's runtime Mise scope over a host declaring gh.

        The consumer's toolchain declares no gh (a generation before gh joined
        it), so in that scope the host's gh shim has no version; only the host's
        own Mise configuration selects the real gh, which reads the credential.
        The shared shim on PATH is stale, bound to a release that cannot run gh
        (as another checkout's reshim leaves it), so only the acquisition Mise
        resolving the declared command reaches the real gh.
        """
        mise_toml = project_root / c.Infra.MISE_TOML_FILENAME
        document = u.Tests.toml_doc(mise_toml.read_text(encoding="utf-8"))
        del tm.not_none(u.Cli.toml_table_child(document, "tools"))["gh"]
        tm.ok(u.Cli.atomic_write_text_file(mise_toml, u.Cli.toml_dumps(document)))
        checkout = tm.not_none(u.Infra.project_root(Path(__file__)))
        mise = tm.ok(u.Infra.managed_mise_self(checkout))
        version = tm.ok(
            u.Cli.run(
                [str(mise), "-C", str(checkout), "current", "gh"],
                m.Cli.RunRequest(cwd=checkout),
            ).map(lambda _out: _out.stdout.strip()),
        ).strip()
        host_config = tmp_path / "host-config"
        gh_config = tmp_path / "host-gh"
        shims = tmp_path / "host-shims"
        for directory in (host_config / "mise", gh_config, shims):
            directory.mkdir(parents=True)
        (host_config / "mise" / "config.toml").write_text(
            f'[tools]\ngh = "{version}"\n',
            encoding="utf-8",
        )
        (gh_config / "hosts.yml").write_text(
            f"github.com:\n    oauth_token: {credential}\n    user: fixture\n",
            encoding="utf-8",
        )
        (shims / "gh").symlink_to(tm.not_none(shutil.which("false")))
        runtime = project_root / ".mise"
        return {
            config.Infra.codegen.make.ci.variable: "",
            "XDG_CONFIG_HOME": str(host_config),
            "GH_CONFIG_DIR": str(gh_config),
            "PATH": os.pathsep.join((str(shims), os.environ["PATH"])),
            "MISE_CONFIG_DIR": str(runtime),
            "MISE_GLOBAL_CONFIG_FILE": str(runtime / "config.toml"),
            "MISE_SYSTEM_CONFIG_DIR": str(runtime),
            "MISE_OVERRIDE_CONFIG_FILENAMES": c.Infra.MISE_TOML_FILENAME,
            "MISE_CEILING_PATHS": str(project_root.parent),
            "MISE_AUTO_INSTALL": "0",
        }

    @staticmethod
    @c.Tests.MARK.parametrize("host_command", [False, True])
    def test_make_hands_the_selected_credential_to_the_real_mise_child(
        tmp_path: Path,
        status_checkout: Path,
        *,
        host_command: bool,
    ) -> None:
        """A public verb hands one selected GitHub credential to a real Mise child.

        The generated Makefile selects the first non-empty caller credential
        (``GITHUB_TOKEN``, ``GH_TOKEN``, ``MISE_GITHUB_TOKEN``) and exports that
        one value under every name gh, uv and mise read, so no inherited alias
        can shadow it inside the Mise child. Without a caller credential the
        declared command runs in the host Mise scope, so a parent Make's
        runtime-scoped Mise variables never hide the host's gh from it.
        """
        tm.ok(
            u.Cli.run(
                [
                    "uv",
                    "venv",
                    "--python",
                    sys.executable,
                    str(status_checkout / ".venv"),
                ],
                m.Cli.RunRequest(cwd=status_checkout),
            ).map(lambda _out: True),
        )
        (status_checkout / "auth_probe.py").write_text(
            "import os\n"
            "values = {os.environ.get(name) for name in "
            "('GITHUB_TOKEN', 'GH_TOKEN', 'MISE_GITHUB_TOKEN')}\n"
            "assert values == {os.environ['EXPECTED_CREDENTIAL']}\n"
            "print('mise-authenticated')\n",
            encoding="utf-8",
        )
        (status_checkout / "custom.mk").write_text(
            "_custom-status:\n"
            '\t@mise -C "$(PROJECT_ROOT)" exec -- '
            '"$(RUNTIME_PYTHON)" "$(PROJECT_ROOT)/auth_probe.py"\n',
            encoding="utf-8",
        )
        credential = "caller-selected-test-credential"
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "status"],
                cwd=status_checkout,
                env={
                    "EXPECTED_CREDENTIAL": credential,
                    **(
                        TestsFlextInfraCodegenMakeEnvironment._lane_scope_over_host_gh(
                            tmp_path,
                            status_checkout,
                            credential,
                        )
                        if host_command
                        else {"MISE_GITHUB_TOKEN": credential}
                    ),
                },
            ),
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(process.stdout, has="mise-authenticated")
        tm.that(process.stdout + process.stderr, lacks=credential)

    @staticmethod
    @c.Tests.MARK.parametrize("verb", ["help", "status"])
    @c.Tests.MARK.parametrize("credential", ["", "invalid-test-credential"])
    def test_make_without_gh_auth_stops_at_the_environment_boundary(
        tmp_path: Path,
        status_checkout: Path,
        verb: str,
        credential: str,
    ) -> None:
        """No verb outside the tool bootstrap requires GitHub auth.

        Without any credential, ``help`` succeeds and ``status`` stops at the
        declared environment boundary with the ``make setup`` cure; neither
        asks for authentication nor creates an environment.
        """
        empty_config = tmp_path / "empty-gh-config"
        empty_config.mkdir()
        unset = ""
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", verb],
                cwd=status_checkout,
                env={
                    "GH_CONFIG_DIR": str(empty_config),
                    "GH_TOKEN": credential,
                    "GITHUB_TOKEN": credential,
                    "GH_ENTERPRISE_TOKEN": unset,
                    "GITHUB_ENTERPRISE_TOKEN": unset,
                    "GH_HOST": "github.com",
                    "MISE_GITHUB_TOKEN": unset,
                    "SETUP_BOOTSTRAP_ONLY": "Y",
                },
            ),
        )
        output = process.stdout + process.stderr
        if verb == "help":
            tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=output)
        else:
            tm.that(process.outcome.raw_return_code, ne=0)
            tm.that(
                process.stderr,
                has=["workspace interpreter is not provisioned", "make setup"],
            )
        tm.that(output, lacks="authentication is required")
        tm.fail((status_checkout / ".venv").exists())

    @staticmethod
    @c.Tests.MARK.parametrize("failure_return", [None, 37])
    def test_public_dispatch_activates_once_before_hooks(
        status_checkout: Path,
        *,
        failure_return: int | None,
    ) -> None:
        """Real direnv evaluates before dispatch and stops an invalid environment."""
        runtime_environment = u.Infra.runtime_environment_dir(status_checkout)
        tm.ok(u.Tests.create_python_environment(status_checkout))
        tm.fail(runtime_environment.is_symlink())
        tm.ok((runtime_environment / "bin" / "python").is_symlink())
        (status_checkout / ".envrc.local").write_text(
            "printf 'activated\\n' >> activation.log\n"
            'export MAKE_ACTIVATION_PROOF="$PROJECT_ROOT"\n'
            + (f"return {failure_return}\n" if failure_return is not None else ""),
            encoding="utf-8",
        )
        (status_checkout / "custom.mk").write_text(
            ".PHONY: pre-status _custom-status post-status\n"
            + "".join(
                f"{target}:\n"
                '\t@test "$$MAKE_ACTIVATION_PROOF" = "$(PROJECT_ROOT)"\n'
                f"\t@printf '%s\\n' '{target}' >> dispatch.log\n"
                + (
                    '\t@"$(RUNTIME_PYTHON)" -c "import sys; print(sys.prefix)"'
                    " > runtime.log\n"
                    if target == "_custom-status"
                    else ""
                )
                for target in ("pre-status", "_custom-status", "post-status")
            ),
            encoding="utf-8",
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "status"],
                cwd=status_checkout,
            ),
        )
        activation = status_checkout / "activation.log"
        tm.that(activation.is_file(), eq=True, msg=process.stdout + process.stderr)
        tm.that(activation.read_text(), eq="activated\n")
        if failure_return is not None:
            tm.fail(u.Cli.process_succeeded(process.outcome))
            tm.fail((status_checkout / "dispatch.log").exists())
        else:
            tm.that(
                u.Cli.process_succeeded(process.outcome),
                eq=True,
                msg=process.stdout + process.stderr,
            )
            tm.that(
                (status_checkout / "dispatch.log").read_text().splitlines(),
                eq=["pre-status", "_custom-status", "post-status"],
            )
            tm.that(
                (status_checkout / "runtime.log").read_text().strip(),
                eq=str(runtime_environment),
            )

    @staticmethod
    @c.Tests.MARK.parametrize("verb", ["setup", "check", "status"])
    @c.Tests.MARK.parametrize("broken", [False, True])
    @c.Tests.MARK.parametrize(
        "environment_part",
        ["runtime", "runtime-bin", ".venv", ".venv/bin"],
    )
    def test_foreign_environment_is_rejected_before_effects(
        tmp_path: Path,
        status_checkout: Path,
        verb: str,
        environment_part: str,
        *,
        broken: bool,
    ) -> None:
        """A borrowed environment is preserved and rejected before activation."""
        foreign = tmp_path / "foreign" / ".venv"
        marker = foreign / "owner.txt"
        if not broken:
            foreign.mkdir(parents=True)
            marker.write_text("foreign workspace", encoding="utf-8")
        runtime_environment = u.Infra.runtime_environment_dir(status_checkout)
        borrowed = {
            "runtime": runtime_environment,
            "runtime-bin": runtime_environment / "bin",
        }.get(environment_part, status_checkout / environment_part)
        borrowed.parent.mkdir(parents=True, exist_ok=True)
        borrowed.symlink_to(foreign, target_is_directory=True)
        effect = status_checkout / "activation-effect"
        (status_checkout / ".envrc").write_text(f'touch "{effect}"\n', encoding="utf-8")
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", verb], cwd=status_checkout
            ),
        )
        tm.that(process.outcome.raw_return_code, ne=0)
        tm.that(
            "workspace environment must be physical" in process.stderr
            or ".envrc is blocked" in process.stderr,
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.fail(effect.exists())
        tm.ok(borrowed.is_symlink())
        if not broken:
            tm.that(marker.read_text(encoding="utf-8"), eq="foreign workspace")
            tm.that(tuple(foreign.iterdir()), eq=(marker,))
        else:
            tm.fail(foreign.exists())

    @staticmethod
    @c.Tests.MARK.parametrize("command_line", [False, True])
    def test_derived_workspace_paths_ignore_foreign_redirection(
        tmp_path: Path,
        plain_checkout: Path,
        *,
        command_line: bool,
    ) -> None:
        """Even explicit variable overrides cannot select a different checkout.

        Premise: Make derives every checkout path itself; ``UV_PROJECT`` is no
        longer a Make-owned path. Every generated uv call names its project
        explicitly (``--project "$(RUNTIME_ROOT)"``), so Make defines no
        ``UV_PROJECT`` and unexports any inherited one. A caller-supplied value,
        from the environment or the command line, therefore never reaches a
        recipe's child process.
        """
        foreign = tmp_path / "foreign"
        names = (
            "MAKEFILE_ROOT",
            "PROJECT_ROOT",
            "REPOSITORY_ROOT",
            "RUNTIME_ROOT",
            "RUNTIME_VENV",
            "RUNTIME_BIN",
            "RUNTIME_PYTHON",
            "FLEXT_INFRA_PYTHON",
            "UV_PROJECT_ENVIRONMENT",
            "VIRTUAL_ENV",
        )
        redirected = (*names, "UV_PROJECT")
        (plain_checkout / "custom.mk").write_text(
            "post-help:\n\t@printf '%s\\n' "
            + " ".join(f"'{name}=$({name})'" for name in names)
            + ' "UV_PROJECT_CHILD=$${UV_PROJECT-}"\n',
            encoding="utf-8",
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                [
                    "--no-print-directory",
                    "help",
                    *(f"{name}={foreign}" for name in redirected if command_line),
                ],
                cwd=plain_checkout,
                env=None if command_line else dict.fromkeys(redirected, str(foreign)),
            ),
        )
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        tm.that(process.stdout, lacks=str(foreign))
        tm.that(process.stdout, has="UV_PROJECT_CHILD=\n")
        for name in (
            "MAKEFILE_ROOT",
            "PROJECT_ROOT",
            "REPOSITORY_ROOT",
            "RUNTIME_ROOT",
        ):
            tm.that(process.stdout, has=f"{name}={plain_checkout}\n")
        for name in ("RUNTIME_VENV", "UV_PROJECT_ENVIRONMENT", "VIRTUAL_ENV"):
            tm.that(
                process.stdout,
                has=f"{name}={u.Infra.runtime_environment_dir(plain_checkout)}\n",
            )

    @staticmethod
    def _hostile_interpreter_probe(
        tmp_path: Path,
    ) -> tuple[Path, Path, Mapping[str, str]]:
        """Build a foreign venv whose interpreter selectors must lose.

        Returns:
            The hostile python, its bin directory, and the environment that
            selects them.

        """
        hostile_venv = tmp_path / "hostile" / ".venv"
        hostile_bin = hostile_venv / "bin"
        hostile_bin.mkdir(parents=True)
        hostile_python = hostile_bin / "python"
        active_env = {
            "FLEXT_INFRA_PYTHON": str(hostile_python),
            "UV_PROJECT_ENVIRONMENT": str(hostile_venv),
            "VIRTUAL_ENV": str(hostile_venv),
            "PATH": f"{hostile_bin}:{os.environ['PATH']}",
        }
        return hostile_python, hostile_bin, active_env

    @staticmethod
    @c.Tests.MARK.parametrize(
        "profile",
        [c.Infra.MakeProfile.WORKSPACE, c.Infra.MakeProfile.STANDALONE],
    )
    @c.Tests.MARK.parametrize("provisioned", [False, True])
    # Why: `make setup` provisions a real environment from the remote
    # index and GitHub sources (an external gate); `make test-full` selects
    # it after the incremental test phase.
    @c.Tests.MARK.remote
    def test_generated_make_uses_profile_runtime_venv_under_hostile_env(
        tmp_path: Path,
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
        profile: c.Infra.MakeProfile,
        *,
        provisioned: bool,
    ) -> None:
        """Every generated shell receives the profile-resolved runtime venv."""
        project_root = u.Tests.resolved_make_checkout(
            resolved_make_templates[profile],
            tmp_path,
            profile,
        )
        runtime_environment = u.Infra.runtime_environment_dir(
            project_root,
            runtime_root=project_root,
        )
        source_marker = project_root / "source-marker"
        source_marker.write_text("preserve project source", encoding="utf-8")
        previous_environment_marker = runtime_environment / "old-environment"
        if provisioned:
            # A copied real interpreter exercises replacement when its physical
            # location differs from the managed interpreter selected by Mise.
            runtime_environment.parent.mkdir(parents=True, exist_ok=True)
            tm.ok(
                u.Cli.run(
                    [
                        sys.executable,
                        "-m",
                        "venv",
                        "--without-pip",
                        "--copies",
                        str(runtime_environment),
                    ],
                    m.Cli.RunRequest(cwd=project_root),
                ).map(lambda _out: True),
            )
            previous_environment_marker.write_text(
                "replace owned environment",
                encoding="utf-8",
            )
        if profile == c.Infra.MakeProfile.STANDALONE:
            # Without Make's explicit binding, uv selects this parent's default
            # .venv even when --project names the member checkout.
            tm.ok(
                u.Cli.atomic_write_text_file(
                    project_root.parent / c.PYPROJECT_FILENAME,
                    f'[tool.uv.workspace]\nmembers = ["{project_root.name}"]\n',
                ),
            )
        # Why (S1, operator law 2026-09-14): every verb, including setup,
        # always applies unconditionally — there is no APPLY/check-mode
        # selector left in the generated Makefile.
        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=project_root,
                private_env={
                    "GITHUB_TOKEN": t.SecretStr(u.Tests.FIXTURE_GITHUB_CREDENTIAL),
                },
            ),
        )
        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        tm.that(setup.stdout, has="installed-runtime-verified")
        tm.that(source_marker.read_text(encoding="utf-8"), eq="preserve project source")
        if provisioned:
            tm.that(setup.stdout, has="setup: replacing environment for Python")
            tm.fail(previous_environment_marker.exists())
        runtime_bin = runtime_environment / "bin"
        runtime_python = runtime_bin / "python"
        tm.ok(runtime_python.is_file())
        hostile_python, hostile_bin, active_env = (
            TestsFlextInfraCodegenMakeEnvironment._hostile_interpreter_probe(tmp_path)
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "status"],
                cwd=project_root,
                env=active_env,
            ),
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stderr or process.stdout or "make probe failed without output",
        )
        output = process.stdout.strip().splitlines()
        tm.that(output[0], eq=f"FLEXT_INFRA_PYTHON={runtime_python}")
        tm.that(output[1], eq=f"UV_PROJECT_ENVIRONMENT={runtime_environment}")
        tm.that(output[2], eq=f"VIRTUAL_ENV={runtime_environment}")
        # The generated shell PREPENDS the profile runtime bin and REMOVES the
        # caller's active venv bin, preserving every other caller entry in
        # order. Byte equality with the caller PATH is not the contract and
        # never was: whatever launched make — a tool shim, a wrapper — may
        # legitimately have inserted its own managed bin dir before make read
        # the environment at all, and that entry is not the hostile venv.
        path_entries = output[3].removeprefix("PATH=").split(os.pathsep)
        tm.that(path_entries[0], eq=str(runtime_bin))
        tm.fail(str(hostile_bin) in path_entries)
        surviving = iter(path_entries[1:])
        orig_path = os.environ["PATH"].split(os.pathsep)
        [e for e in orig_path if e not in list(path_entries[1:])]
        tm.that(
            all(
                any(entry == candidate for candidate in surviving)
                for entry in orig_path
            ),
            eq=True,
        )
        tm.that(output[4], eq=str(runtime_python))
        tm.that(output[5:], eq=[str(runtime_environment)] * 2)
        tm.fail(hostile_python.exists())
        tm.fail((project_root.parent / ".venv").exists())

    @staticmethod
    def _assert_lockless_setup_provisions(
        project_root: Path,
        active_env: Mapping[str, str],
    ) -> None:
        """Without a committed lock, setup provisions from the manifest.

        Premise (operator-ruling-2026-10-09-setup-resilient): a missing lock
        never aborts installation. Setup installs the manifest's requirements
        into the runtime environment and never resolves or writes a lock;
        only ``make upg`` creates uv.lock.
        """
        lockless = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=project_root,
                env=active_env,
            ),
        )
        output = lockless.stdout + lockless.stderr
        tm.that(u.Cli.process_succeeded(lockless.outcome), eq=True, msg=output)
        tm.that(output, lacks=["WARN:", "mise WARN", "[warn]"])
        tm.fail((project_root / c.Infra.UV_LOCK_FILENAME).exists())
        tm.that(
            (u.Infra.runtime_environment_dir(project_root) / "pyvenv.cfg").is_file(),
            eq=True,
        )

    @staticmethod
    def _assert_upg_receipts(template: Path, receipts: Path) -> None:
        """The run's template was upgraded under the same foreign environment.

        Its declared post-upg hook wrote both locks, provisioned the
        environment frozen from them, and ran the hook inside the activated
        environment, exactly as setup runs post-setup.
        """
        upgraded = u.Tests.command_receipt(receipts / c.Tests.MAKE_TEMPLATE_UPG_RECEIPT)
        tm.that(upgraded.stdout, has="upg-hook-ran")
        # One upg resolves the toolchain once: gen re-renders the manifest the
        # resolve half locked, so the relock half installs from that lock.
        tm.that(upgraded.stderr.count("setup probe: begin stage=lock.log"), eq=1)
        tm.that(upgraded.stdout, has="upg relock: .mise.toml is byte-identical")
        tool_receipts = re.findall(
            r"uv setup selector=\S+ receipt=(\S+) selected=(\S+)",
            upgraded.stdout,
        )
        tm.that(len(tool_receipts), gte=2)
        for reported, selected in tool_receipts:
            tm.that(reported, eq=selected)
        for lock in (c.Infra.UV_LOCK_FILENAME, c.Infra.MISE_LOCK_FILENAME):
            tm.ok((template / lock).is_file())
        tm.that(
            (u.Infra.runtime_environment_dir(template) / "pyvenv.cfg").is_file(),
            eq=True,
        )
        template_hostile = receipts / c.Tests.MAKE_TEMPLATE_HOSTILE_VENV
        tm.that(
            (template_hostile / "sentinel").read_text(encoding="utf-8"),
            eq="untouched\n",
        )
        tm.that(tuple((template_hostile / "bin").iterdir()), eq=())
        tm.fail((template_hostile / "pyvenv.cfg").exists())
        tm.fail((template_hostile.parent / c.Infra.UV_LOCK_FILENAME).exists())

    @staticmethod
    def _assert_cold_storage_ci(
        template: Path,
        profile: c.Infra.MakeProfile,
    ) -> Mapping[str, bytes]:
        """A cold CI storage installed every tool without auto-locking.

        A warm storage would skip installation and conceal an absent
        locked-mode guard; the CI receipt proves the real cold path.

        Returns:
            Every lock artifact ``make upg`` owns, keyed by relative path.

        """
        receipts = template.parent.parent
        locked = u.Tests.command_receipt(receipts / c.Tests.MAKE_TEMPLATE_CI_RECEIPT)
        tm.that(
            u.Cli.process_succeeded(locked.outcome),
            eq=True,
            msg=locked.stdout + locked.stderr,
        )
        tm.that(locked.stdout, has="ci-runtime-provisioned")
        resolved_locks = TestsFlextInfraCodegenMakeEnvironment._locks(template)
        ci_checkout = (
            receipts / c.Tests.MAKE_TEMPLATE_CI_CHECKOUT / profile.value / template.name
        )
        tm.that(
            TestsFlextInfraCodegenMakeEnvironment._locks(ci_checkout),
            eq=resolved_locks,
        )
        return resolved_locks

    def _assert_stale_dependency_setup(
        self,
        template: Path,
        parent: Path,
        profile: c.Infra.MakeProfile,
        active_env: Mapping[str, str],
        resolved_locks: Mapping[str, bytes],
    ) -> None:
        """A drifted dependency declaration never rewrites a committed lock.

        Only upg writes locks, and setup always runs: it installs the
        committed lock frozen, prints no warning, and leaves every lock
        untouched; ``make audit`` owns the drift verdict.
        """
        checkout = u.Tests.resolved_make_checkout(template, parent / "stale", profile)
        dependency_root = parent / "external-runtime"
        u.Tests.WorktreeFixture.write_python_project(
            dependency_root,
            "external-runtime",
        )
        pyproject_path = checkout / c.PYPROJECT_FILENAME
        document = u.Tests.toml_doc(pyproject_path.read_text(encoding="utf-8"))
        project = tm.not_none(u.Cli.toml_table_child(document, "project"))
        project["dependencies"] = [
            *u.Cli.toml_as_string_list(u.Cli.toml_value(project, "dependencies")),
            f"external-runtime @ {dependency_root.as_uri()}",
        ]
        tm.ok(u.Cli.atomic_write_text_file(pyproject_path, u.Cli.toml_dumps(document)))
        stale = self._setup_with_cold_storage(
            checkout,
            active_env=active_env,
            receipts=template.parent.parent,
        )
        tm.that(
            u.Cli.process_succeeded(stale.outcome),
            eq=True,
            msg=stale.stdout + stale.stderr,
        )
        tm.that(
            stale.stdout + stale.stderr,
            lacks=["uv.lock drifts", "WARN:", "mise WARN", "[warn]"],
        )
        tm.that(self._locks(checkout), eq=resolved_locks)

    def _assert_drifted_lock_install(
        self,
        template: Path,
        parent: Path,
        profile: c.Infra.MakeProfile,
        active_env: Mapping[str, str],
        resolved_locks: Mapping[str, bytes],
    ) -> None:
        """A lock that does not pin a declared tool never stops setup.

        Premise (operator-ruling-2026-10-09-setup-resilient): setup installs
        what the lock pins ``--locked`` and the remaining declared tools
        without the lock, enters the lifecycle, provisions the environment,
        warns about nothing, and leaves the incomplete lock for ``make upg``.
        """
        drifted = u.Tests.resolved_make_checkout(
            template,
            parent / "drifted",
            profile,
        )
        mise_lock = drifted / c.Infra.MISE_LOCK_FILENAME
        lock_document = u.Tests.toml_doc(mise_lock.read_text(encoding="utf-8"))
        locked_tools = tm.not_none(u.Cli.toml_table_child(lock_document, "tools"))
        del locked_tools[next(iter(locked_tools))]
        tm.ok(u.Cli.atomic_write_text_file(mise_lock, u.Cli.toml_dumps(lock_document)))
        drifted_locks = {
            **resolved_locks,
            c.Infra.MISE_LOCK_FILENAME: mise_lock.read_bytes(),
        }
        provisioned = self._setup_with_cold_storage(
            drifted,
            active_env=active_env,
            receipts=template.parent.parent,
        )
        output = provisioned.stdout + provisioned.stderr
        tm.that(u.Cli.process_succeeded(provisioned.outcome), eq=True, msg=output)
        tm.that(
            output,
            lacks=["is not in the lockfile", "WARN:", "mise WARN", "[warn]"],
        )
        tm.that(provisioned.stdout, has="setup: entering lifecycle")
        tm.that(
            (u.Infra.runtime_environment_dir(drifted) / "pyvenv.cfg").is_file(),
            eq=True,
        )
        tm.that(self._locks(drifted), eq=drifted_locks)

    @staticmethod
    def test_cold_mise_keeps_native_state_inside_the_fixture(tmp_path: Path) -> None:
        """Mise records trust inside the same fixture that owns installs and cache."""
        environment = u.Tests.cold_mise_environment(tmp_path)
        directories = {key: Path(value) for key, value in environment.items()}
        tm.that(
            set(directories),
            eq={"MISE_DATA_DIR", "MISE_STATE_DIR", "MISE_CACHE_DIR"},
        )
        tm.that(len(set(directories.values())), eq=len(directories))
        tm.that(
            {path.parent for path in directories.values()},
            eq={tmp_path / c.Tests.COLD_MISE_STORAGE},
        )
        external = tmp_path / "external-state"
        manifest = tmp_path / c.Infra.MISE_TOML_FILENAME
        manifest.write_text("[env]\n", encoding=c.DEFAULT_ENCODING)
        tm.ok(
            u.Cli.run(
                [c.Infra.MISE, "trust", str(manifest)],
                m.Cli.RunRequest.model_validate({
                    **dict(
                        m.Cli.ProcessOptions(
                            env={"XDG_STATE_HOME": str(external), **environment},
                        )
                    ),
                    "cwd": tmp_path,
                }),
            ).map(lambda _out: True),
        )
        tm.that(any(directories["MISE_STATE_DIR"].iterdir()), eq=True)
        tm.fail((external / "mise").exists())

    @staticmethod
    def _setup_with_cold_storage(
        checkout: Path,
        *,
        active_env: Mapping[str, str],
        receipts: Path,
    ) -> p.Cli.CommandOutput:
        """Run ``make setup`` once against the run's cold Mise storage.

        Returns:
            The recorded provisioning command outcome.

        """
        make = config.Infra.codegen.make
        return tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=checkout,
                env={
                    **active_env,
                    make.ci.variable: make.ci.value,
                    **u.Tests.cold_mise_environment(receipts),
                },
            ),
        )

    @c.Tests.MARK.parametrize(
        "profile",
        [c.Infra.MakeProfile.STANDALONE, c.Infra.MakeProfile.WORKSPACE],
    )
    # Why: `make setup` provisions a real environment from the remote
    # index and GitHub sources (an external gate); it never runs inside
    # the offline unit gate; make test-full includes this remote boundary.
    @c.Tests.MARK.remote
    def test_setup_provisions_environment_before_project_runtime(
        self,
        tmp_path: Path,
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Setup creates the venv and syncs dependencies before any runtime use."""
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            profile,
            bootstrap=True,
        )
        hostile_venv = tmp_path / c.Tests.MAKE_TEMPLATE_HOSTILE_VENV
        (hostile_venv / "bin").mkdir(parents=True)
        active_env = u.Tests.hostile_uv_environment(hostile_venv)
        tm.fail(u.Infra.runtime_environment_dir(project_root).exists())
        self._assert_lockless_setup_provisions(project_root, active_env)

        template = resolved_make_templates[profile]
        receipts = template.parent.parent
        self._assert_upg_receipts(template, receipts)
        resolved_locks = self._assert_cold_storage_ci(template, profile)
        self._assert_stale_dependency_setup(
            template,
            tmp_path,
            profile,
            active_env,
            resolved_locks,
        )
        self._assert_drifted_lock_install(
            template,
            tmp_path,
            profile,
            active_env,
            resolved_locks,
        )

    @staticmethod
    def _locks(root: Path) -> Mapping[str, bytes]:
        """Return every lock artifact ``make upg`` owns, keyed by relative path.

        Returns:
            Every lock artifact ``make upg`` owns, keyed by relative path.

        """
        paths = (
            root / c.Infra.UV_LOCK_FILENAME,
            root / c.Infra.MISE_LOCK_FILENAME,
        )
        return {path.relative_to(root).as_posix(): path.read_bytes() for path in paths}

    @staticmethod
    def test_public_dispatch_keeps_tools_outside_the_foreign_environment(
        tmp_path: Path,
        status_checkout: Path,
    ) -> None:
        """Observe the selected tool and sanitized PATH inside the public verb."""
        tm.ok(u.Tests.create_python_environment(status_checkout))
        _, hostile_bin, env = (
            TestsFlextInfraCodegenMakeEnvironment._hostile_interpreter_probe(tmp_path)
        )
        tool_dir = tmp_path / "provisioned-tools"
        tool_dir.mkdir()
        (status_checkout / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            "_custom-status:\n"
            "\t@command -v uv\n"
            '\t@printf "dispatch-path=%s\\n" "$$PATH"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "status"],
                cwd=status_checkout,
                env={**env, "PATH": os.pathsep.join((str(tool_dir), env["PATH"]))},
            ),
        )
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        paths = next(
            line.removeprefix("dispatch-path=").split(os.pathsep)
            for line in process.stdout.splitlines()
            if line.startswith("dispatch-path=")
        )
        tm.that(paths, has=[str(tool_dir)])
        tm.that(paths, lacks=[str(hostile_bin)])

    @staticmethod
    def test_generated_operations_bind_uv_to_runtime_root(plain_checkout: Path) -> None:
        """All generated uv operations use the profile-owned environment."""
        makefile = (plain_checkout / "Makefile").read_text()

        tm.that(
            "override UV_PROJECT_ENVIRONMENT := $(RUNTIME_VENV)" in makefile,
            eq=True,
        )
        # Template uses `override UV := "$(SETUP_MISE)" -C "$(PROJECT_ROOT)"
        # exec -- uv`;
        # there is no bare `UV ?= uv` assignment.
        tm.fail("UV ?= uv" in makefile)
        # UV_RUN's environment binding is exercised by the real runtime test
        # above, including a parent uv workspace with a different default venv.
        # Make never accepts a caller-selected database path: it derives the
        # external persistent testmon cache from the typed SSOT and hands it
        # to the runner, which reads it exclusively from that Make input.
        (plain_checkout / "custom.mk").write_text(
            "post-help:\n\t@printf '%s\\n' 'RUNTIME_VENV=$(RUNTIME_VENV)'\n",
            encoding="utf-8",
        )
        environment = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "help"],
                cwd=plain_checkout,
            ),
        )
        tm.ok(u.Cli.process_succeeded(environment.outcome))
        # Primary standalone checkouts retain their local environment;
        # linked Git worktrees are exercised separately above.
        checkout_venv = plain_checkout.resolve() / c.Infra.ENVIRONMENT_DIRECTORY
        tm.that(u.Infra.runtime_environment_dir(plain_checkout), eq=checkout_venv)
        tm.that(environment.stdout, has=f"RUNTIME_VENV={checkout_venv}\n")
        envrc = (plain_checkout / ".envrc").read_text(encoding="utf-8")
        tm.that(
            envrc,
            has=f'VENV_DIR="${{RUNTIME_ROOT}}/{c.Infra.ENVIRONMENT_DIRECTORY}"',
        )
        # Testmon keeps its native in-checkout default: Make exports no path.
        tm.that(makefile, lacks=c.Infra.PYTEST_ENV_TESTMON_DATAFILE)
        tm.that(makefile, lacks="$(subst /,_,$(PROJECT_ROOT))")
        for forced in ("PROJECT_STATE_ROOT", "PROJECT_SCRATCH", 'TMPDIR="$$test_tmp"'):
            tm.that(makefile, lacks=forced)
        # The Make layer names no gate: each repair verb asks the checker for
        # its gate set, which the runtime resolves from the typed Make spec.
        tm.that(makefile, lacks="--gates")
        for gate_set in (c.Infra.CheckGateSet.FIX, c.Infra.CheckGateSet.FMT):
            tm.that(
                makefile,
                has=(
                    "$(PROJECT_FLEXT_INFRA) check run --repository-root "
                    f'"$(PROJECT_ROOT)" --gate-set {gate_set.value} --apply'
                ),
            )
        tm.fail("$(UV_RUN) actionlint" in makefile)
        # Setup installs the committed lock frozen and names the runtime root
        # as its uv project; no generated uv call reads a UV_PROJECT variable,
        # and the activation layer no longer exports one.
        tm.that(
            makefile,
            has='$(UV) sync --frozen --project "$(RUNTIME_ROOT)"',
            lacks="$(UV_PROJECT)",
        )
        tm.ok('$(UV) build --project "$(PROJECT_ROOT)"' in makefile)
        envrc = (plain_checkout / ".envrc").read_text(encoding="utf-8")
        tm.that(envrc, lacks="export UV_PROJECT")
        for forced in ("PYTHONPYCACHEPREFIX", "export TMPDIR", "PROJECT_STATE_ROOT"):
            tm.that(envrc, lacks=forced)

    @staticmethod
    def test_generated_make_routes_a_focal_what_to_the_scoped_surface(
        plain_checkout: Path,
    ) -> None:
        """A requested surface never plans the whole workspace first."""
        makefile = (plain_checkout / c.Infra.MAKEFILE_FILENAME).read_text(
            encoding="utf-8"
        )
        tm.that(makefile, has='what="$(strip $(WHAT))"')
        tm.that(makefile, has='--what "$$what" --scope "$$scope"')
        tm.that(makefile, has='codegen generate --root "$$root" --scope "$$scope"')

    @staticmethod
    def test_generated_make_appends_the_uv_file_transport_to_caller_git_config(
        plain_checkout: Path,
    ) -> None:
        """An inherited Git policy cannot hide the uv cache file transport."""
        (plain_checkout / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            "post-help:\n"
            "\t@printf 'key0=%s\\n' '$(GIT_CONFIG_KEY_0)'\n"
            "\t@printf 'value0=%s\\n' '$(GIT_CONFIG_VALUE_0)'\n"
            "\t@printf 'key1=%s\\n' '$(GIT_CONFIG_KEY_1)'\n"
            "\t@printf 'value1=%s\\n' '$(GIT_CONFIG_VALUE_1)'\n",
            encoding="utf-8",
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "help"],
                cwd=plain_checkout,
                env={
                    "GIT_CONFIG_COUNT": "1",
                    "GIT_CONFIG_KEY_0": "caller.setting",
                    "GIT_CONFIG_VALUE_0": "preserved",
                },
            ),
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(
            process.stdout,
            has=[
                "key0=caller.setting",
                "value0=preserved",
                "key1=protocol.file.allow",
                "value1=always",
            ],
        )

    @staticmethod
    @c.Tests.MARK.parametrize("profile", tuple(c.Infra.MakeProfile))
    def test_bootstrap_selects_the_github_credential_from_declared_sources(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Every profile selects the credential once, in the global preamble."""
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            profile,
            bootstrap=True,
        )
        makefile = (project_root / c.Infra.MAKEFILE_FILENAME).read_text(
            encoding="utf-8",
        )
        tm.that(makefile, has="export GITHUB_TOKEN GH_TOKEN MISE_GITHUB_TOKEN")

    @staticmethod
    def test_public_gate_fails_closed_before_managed_environment_exists(
        plain_checkout: Path,
    ) -> None:
        """A public gate preserves the canonical setup-required diagnostic."""
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "tests"],
                cwd=plain_checkout,
            ),
        )

        tm.that(process.outcome.raw_return_code, ne=0)
        tm.that(
            process.stdout + process.stderr,
            has=["workspace interpreter is not provisioned", "make setup"],
        )

    @staticmethod
    def test_workspace_without_local_members_retains_external_flext_sources(
        tmp_path: Path,
    ) -> None:
        """Workspace role alone cannot turn external dependencies into members."""
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.WORKSPACE,
            bootstrap=True,
        )
        rendered = (project_root / c.PYPROJECT_FILENAME).read_text(encoding="utf-8")
        requirements = u.Tests.toml_strings_at(rendered, "dependency-groups", "dev")
        external = tuple(
            requirement
            for requirement in requirements
            if (name := u.Infra.dep_name(requirement)) and name.startswith("flext-")
        )
        tm.that(external, truth=True)
        for requirement in external:
            url, ref = tm.ok(u.Infra.declared_git_source(requirement))
            tm.that(url.endswith(f"/{u.Infra.dep_name(requirement)}.git"), truth=True)
            tm.that(ref == u.Tests.provider_branch(), truth=True)

    @staticmethod
    def test_activated_environment_resolves_managed_host_tools_first(
        plain_checkout: Path,
    ) -> None:
        """The activated checkout resolves host tools to the managed shim farm."""
        managed = ("gc", "bd", "rtk", "openmoat")
        (plain_checkout / "custom.mk").write_text(
            ".PHONY: probe-host-tools\n"
            "probe-host-tools:\n"
            "\t@printf '%s\\n' \"$$PATH\" > resolved-path.txt\n"
            + "".join(
                f"\t@command -v {tool} > resolved-{tool}.txt\n" for tool in managed
            ),
            encoding="utf-8",
        )
        tm.ok(
            u.Cli.run(
                (c.Infra.CLI_DIRENV, "allow", str(plain_checkout)),
                m.Cli.RunRequest(cwd=plain_checkout),
            ).map(lambda _out: True),
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "probe-host-tools"],
                cwd=plain_checkout,
            ),
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        entries = (
            (plain_checkout / "resolved-path.txt")
            .read_text(
                encoding="utf-8",
            )
            .split(os.pathsep)
        )
        resolved_gc = (
            (plain_checkout / "resolved-gc.txt")
            .read_text(
                encoding="utf-8",
            )
            .strip()
        )
        farm = entries.index(str(Path(resolved_gc).parent))
        for system_root in ("/usr/sbin", "/usr/bin", "/bin"):
            if system_root in entries:
                tm.that(farm, lt=entries.index(system_root))
        for tool in managed:
            resolved = (
                (plain_checkout / f"resolved-{tool}.txt")
                .read_text(
                    encoding="utf-8",
                )
                .strip()
            )
            tm.that(Path(resolved).name, eq=tool)
            tm.that(str(Path(resolved).parent.parent), has=["/mise/"], msg=resolved)
