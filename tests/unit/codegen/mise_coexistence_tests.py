"""A repo's pinned Mise coexists with an older or newer host Mise (flext-l4owf).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from flext_infra import config
from tests import c, m, p, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraMiseCoexistence:
    """Each repo runs only its own resolved Mise, never failing on a lagging pin."""

    @staticmethod
    def _render_project(project: Path) -> None:
        """Render the canonical standalone Makefile into ``project``."""
        workspace = u.Tests.standalone_workspace(project)
        u.Tests.copy_tracked_mise_seeds(project)
        (project / c.Infra.MAKEFILE_FILENAME).write_text(
            u.Tests.conform_makefile_text(project, workspace),
            encoding=c.DEFAULT_ENCODING,
        )

    @staticmethod
    def test_rendered_mise_toml_has_no_min_version(tmp_path: Path) -> None:
        """No min_version, hard or soft: either form makes a foreign Mise speak."""
        rendered = u.Tests.scaffold_text(
            tmp_path / "project",
            c.Infra.MISE_TOML_FILENAME,
            what=c.Infra.CodegenConformSurface.MISE_CONFIG,
        )

        tm.that(rendered, lacks="min_version")

    @staticmethod
    def test_make_falls_back_to_host_mise_when_pin_missing(tmp_path: Path) -> None:
        """An uninstalled pin resolves to the host Mise, with no Mise error."""
        host_mise = Path(tm.not_none(shutil.which("mise")))
        project = tmp_path / "project"
        directory = project / c.CONFIG_DIR_NAME
        directory.mkdir(parents=True)
        tm.ok(
            u.Cli.yaml_dump(
                directory / c.Infra.CODEGEN_CONFIG_FILENAME,
                {"Infra": {"codegen": {"toolchain": {"mise_version": "2099.1.1"}}}},
            ),
        )
        TestsFlextInfraMiseCoexistence._render_project(project)
        process = tm.ok(
            u.Cli.run(
                [
                    c.Infra.MAKE,
                    "--no-print-directory",
                    "-s",
                    "--eval",
                    "print-mise: ; @printf '%s\\n' $(MISE)",
                    "print-mise",
                ],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        output = process.stdout + process.stderr
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=output)
        tm.that(process.stdout.strip(), eq=str(host_mise))
        tm.that(output, lacks=["mise ERROR", "mise WARN"])

    @staticmethod
    def _pin_config(project: Path, mise_version: str) -> None:
        """Declare ``mise_version`` as the project's Mise pin."""
        directory = project / c.CONFIG_DIR_NAME
        directory.mkdir(parents=True, exist_ok=True)
        tm.ok(
            u.Cli.yaml_dump(
                directory / c.Infra.CODEGEN_CONFIG_FILENAME,
                {"Infra": {"codegen": {"toolchain": {"mise_version": mise_version}}}},
            ),
        )

    @staticmethod
    def _activate(
        project: Path,
        env: dict[str, str] | None = None,
        lagging_tool: str | None = None,
    ) -> p.Cli.CommandOutput:
        """Render the real .envrc into ``project`` and activate it with direnv.

        ``lagging_tool`` is dropped from the seeded mise.lock first.

        Returns:
            The ``direnv exec`` output; stdout is the activated ``PATH``.

        """
        _ = u.Tests.standalone_workspace(project)
        u.Tests.copy_tracked_mise_seeds(project)
        (project / c.Infra.ENVRC_FILENAME).write_text(
            u.Tests.scaffold_text(
                project,
                c.Infra.ENVRC_FILENAME,
                what=c.Infra.CodegenConformSurface.ENVRC,
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        if lagging_tool is not None:
            lock = project / "mise.lock"
            entries = lock.read_text(encoding=c.DEFAULT_ENCODING).split("\n[[tools.")
            header = f"{lagging_tool}]]"
            kept = [entry for entry in entries if not entry.startswith(header)]
            tm.that(len(kept), eq=len(entries) - 1)
            lock.write_text("\n[[tools.".join(kept), encoding=c.DEFAULT_ENCODING)
        u.Tests.initialize_git_repo(project)
        environment_bin = project / ".venv" / "bin"
        environment_bin.mkdir(parents=True)
        (environment_bin / "python").symlink_to(sys.executable)
        direnv = tm.not_none(shutil.which(c.Infra.CLI_DIRENV))
        # direnv exec first reverts any loaded diff, which would restore the
        # caller's own PATH over the scenario's.
        request = m.Cli.RunRequest(
            check=False,
            cwd=project,
            env=env,
            remove_env_keys=c.Tests.DIRENV_STATE_ENV_KEYS,
        )
        tm.ok(u.Cli.run((direnv, "allow", str(project)), request))
        process = tm.ok(
            u.Cli.run(
                (direnv, "exec", str(project), "printenv", "PATH"),
                request,
            )
        )
        tm.ok(u.Cli.run((direnv, "deny", str(project)), request))
        return process

    @staticmethod
    def test_envrc_falls_back_to_host_mise_when_pin_missing(tmp_path: Path) -> None:
        """An uninstalled pin activates through the host Mise, silently."""
        project = tmp_path / "project"
        TestsFlextInfraMiseCoexistence._pin_config(project, "2099.1.1")
        process = TestsFlextInfraMiseCoexistence._activate(project)

        output = process.stdout + process.stderr
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=output)
        tm.that(output, lacks=["mise ERROR", "mise WARN"])

    @staticmethod
    def test_envrc_removes_installed_pin_from_path(tmp_path: Path) -> None:
        """An installed pin activates, then leaves PATH for other repos."""
        project = tmp_path / "project"
        process = TestsFlextInfraMiseCoexistence._activate(project)
        toolchain = config.Infra.codegen.toolchain
        data_root = Path(
            os.environ.get("MISE_DATA_DIR")
            or Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
            / toolchain.mise_bootstrap.data_dir_name
        )
        pinned = data_root / toolchain.mise_bootstrap_binary
        tm.that(pinned.is_file(), eq=True, msg=f"pin not installed: {pinned}")

        output = process.stdout + process.stderr
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=output)
        tm.that(process.stdout.strip().split(os.pathsep), lacks=str(pinned.parent))

    @staticmethod
    def test_envrc_reports_a_lagging_lock_in_one_line(tmp_path: Path) -> None:
        """Offline, a tool the lock lags is one line; locked tools still resolve."""
        project = tmp_path / "project"
        process = TestsFlextInfraMiseCoexistence._activate(
            project,
            {"MISE_OFFLINE": "1", "MISE_CACHE_DIR": str(tmp_path / "mise-cache")},
            lagging_tool="gitleaks",
        )

        output = process.stdout + process.stderr
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=output)
        lags = [line for line in output.splitlines() if "mise.lock lags" in line]
        tm.that(lags, length=1, msg=output)
        tm.that(lags[0], has=["gitleaks", "run make upg"])
        tm.that(output, lacks="mise WARN")
        path = process.stdout.strip().split(os.pathsep)
        uv_entries = [entry for entry in path if "/installs/uv/" in entry]
        tm.that(uv_entries, empty=False, msg=output)
        tm.that([entry for entry in path if "/installs/gitleaks/" in entry], length=0)

    @staticmethod
    def test_envrc_without_any_mise_fails_with_one_line(tmp_path: Path) -> None:
        """Neither pin nor host Mise: activation names the cause and the remedy."""
        project = tmp_path / "project"
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        direnv = tm.not_none(shutil.which(c.Infra.CLI_DIRENV))
        (bin_dir / c.Infra.CLI_DIRENV).symlink_to(direnv)
        process = TestsFlextInfraMiseCoexistence._activate(
            project,
            {
                "PATH": os.pathsep.join((str(bin_dir), "/usr/bin", "/bin")),
                "MISE_DATA_DIR": str(tmp_path / "mise-data"),
            },
        )

        output = process.stdout + process.stderr
        tm.fail(u.Cli.process_succeeded(process.outcome), msg=output)
        tm.that(output, has="no Mise found")
        tm.that(output, has="run make setup")

    @staticmethod
    def _stub_mise(tmp_path: Path) -> tuple[Path, Path]:
        """Put a newer recording ``mise`` first on PATH that refuses to lock.

        Returns:
            The stub's directory and the file recording each argv.

        """
        host_mise = tm.not_none(shutil.which("mise"))
        stub_dir = tmp_path / "stub-bin"
        stub_dir.mkdir()
        record = tmp_path / "mise-argv.log"
        stub = stub_dir / "mise"
        stub.write_text(
            "#!/bin/sh\n"
            f"printf '%s\\n' \"$*\" >> '{record}'\n"
            'case "$*" in\n'
            "  *--version*) printf '2099.1.1 linux-x64\\n'; exit 0 ;;\n"
            "  *' lock'*) exit 97 ;;\n"
            "esac\n"
            f'exec "{host_mise}" "$@"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        stub.chmod(0o755)
        return stub_dir, record

    @staticmethod
    @c.Tests.MARK.remote
    def test_upg_relocks_with_the_pinned_reader_never_a_newer_path_mise(
        tmp_path: Path,
    ) -> None:
        """A newer Mise on PATH never locks; the pinned reader runs ``lock --bump``.

        A newer Mise writes a lockfile_version the pinned reader cannot read
        (flext-l4owf), so the generated ``_upg_toolchain`` relocks only through
        the resolved reader; the stub fails any lock it is handed.
        """
        project = tmp_path / "project"
        TestsFlextInfraMiseCoexistence._render_project(project)
        stub_dir, record = TestsFlextInfraMiseCoexistence._stub_mise(tmp_path)
        process = tm.ok(
            u.Cli.run(
                # The toolchain stage owns the relock; the lifecycle needs setup.
                [c.Infra.MAKE, "--no-print-directory", "_upg_toolchain"],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env={"PATH": os.pathsep.join((str(stub_dir), os.environ["PATH"]))},
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        output = process.stdout + process.stderr
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=output)
        calls = record.read_text(encoding=c.DEFAULT_ENCODING) if record.exists() else ""
        tm.that(calls, lacks=["lock --upgrade", "lock --bump"], msg=output)
        tm.that((project / c.Infra.MISE_LOCK_FILENAME).is_file(), eq=True, msg=output)

    @staticmethod
    @c.Tests.MARK.remote
    def test_upg_keeps_lock_newer_than_cooldown_silently(tmp_path: Path) -> None:
        """A lock newer than every cooldown-visible release is kept, unwarned."""
        project = tmp_path / "project"
        TestsFlextInfraMiseCoexistence._render_project(project)
        lock = project / "mise.lock"
        locked = lock.read_text(encoding=c.DEFAULT_ENCODING)
        process = tm.ok(
            u.Cli.run(
                [c.Infra.MAKE, "--no-print-directory", "_upg_toolchain"],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    # A fixed past cutoff hides every locked release.
                    env={"MISE_MINIMUM_RELEASE_AGE": "2026-11-01"},
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        output = process.stdout + process.stderr
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=output)
        tm.that(output, lacks=["mise WARN", "mise ERROR"])
        tm.that(lock.read_text(encoding=c.DEFAULT_ENCODING), eq=locked)

    @staticmethod
    def test_unprovisioned_runtime_fails_with_one_line(tmp_path: Path) -> None:
        """No environment Python: a flext-infra call names the remedy, never 127."""
        project = tmp_path / "project"
        TestsFlextInfraMiseCoexistence._render_project(project)
        process = tm.ok(
            u.Cli.run(
                [
                    c.Infra.MAKE,
                    "--no-print-directory",
                    "-s",
                    "--eval",
                    "probe-infra: ; @$(PROJECT_FLEXT_INFRA) --help",
                    "probe-infra",
                ],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        output = process.stdout + process.stderr
        tm.fail(u.Cli.process_succeeded(process.outcome), msg=output)
        python = project / ".venv" / "bin" / "python"
        expected = (
            f"ERROR: flext-infra runtime not provisioned: {python} is not "
            "executable; run make setup"
        )
        # Make's own "make: *** ... Error N" trailer is not the recipe's line.
        tm.that(
            [
                line
                for line in output.splitlines()
                if not (line.startswith("make") and ": *** " in line)
            ],
            eq=[expected],
            msg=output,
        )
        tm.that(output, lacks=["Error 127", "No such file"])

    @staticmethod
    def test_make_without_any_mise_fails_with_one_line(tmp_path: Path) -> None:
        """Neither pin nor host Mise: Make stops with exactly one actionable line."""
        project = tmp_path / "project"
        TestsFlextInfraMiseCoexistence._render_project(project)
        make = tm.not_none(shutil.which(c.Infra.MAKE))
        process = tm.ok(
            u.Cli.run(
                [make, "--no-print-directory", "-s", "lints"],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env={
                        "PATH": os.pathsep.join(("/usr/bin", "/bin")),
                        "MISE_DATA_DIR": str(tmp_path / "mise-data"),
                    },
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        output = (process.stdout + process.stderr).strip()
        tm.fail(u.Cli.process_succeeded(process.outcome), msg=output)
        tm.that(output.splitlines(), length=1, msg=output)
        tm.that(output, has=["no Mise found", "run make setup"])

    @staticmethod
    def test_lagging_lock_does_not_fail_setup_paths(tmp_path: Path) -> None:
        """A lock missing an entry still resolves Make's tools without error."""
        project = tmp_path / "project"
        TestsFlextInfraMiseCoexistence._render_project(project)
        lock = project / "mise.lock"
        text = lock.read_text(encoding=c.DEFAULT_ENCODING)
        # The removed entry is uv: the tool `$(UV)` itself resolves, so a
        # locked reader would fail exactly on the path this test exercises.
        entries = text.split("\n[[tools.")
        kept = [entry for entry in entries if not entry.startswith("uv]]")]
        tm.that(len(kept), eq=len(entries) - 1, msg=text)
        lock.write_text("\n[[tools.".join(kept), encoding=c.DEFAULT_ENCODING)
        process = tm.ok(
            u.Cli.run(
                [
                    c.Infra.MAKE,
                    "--no-print-directory",
                    "-s",
                    "--eval",
                    "print-uv: ; @printf '%s\\n' $(UV)",
                    "print-uv",
                ],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env={"MISE_OFFLINE": "1"},
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        output = process.stdout + process.stderr
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=output)
        tm.that(output, lacks=["ERROR", "mise WARN"])
