"""Generated Make upgrade lifecycle and lock ownership contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import fcntl
import os
import shutil
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, p, r, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

_LOCK_PROBE_SECONDS = 5.0


class TestsFlextInfraMakePreview:
    """Prove that help and preview modes leave provisioning untouched."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_help_parses_before_runtime_provisioning(
        generated_make_template: tuple[c.Infra.MakeProfile, Path],
    ) -> None:
        """Public help parses bootstrap recipes without creating an environment."""
        _profile, root = generated_make_template
        environment = root / c.Infra.ENVIRONMENT_DIRECTORY
        tm.fail(environment.exists())
        output = tm.ok(u.Tests.run_isolated_make(["help"], cwd=root))
        tm.that(
            u.Cli.process_succeeded(output.outcome),
            eq=True,
            msg=output.stdout + output.stderr,
        )
        tm.fail(environment.exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", list(c.Infra.MakeProfile)
    )
    def test_nonexecuting_modes_leave_provisioning_untouched(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Simulated public provisioning leaves no acquisition or child effects."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            profile,
            makefile_only=True,
            shape=u.Tests.MakeEnvironmentShape(project_name=c.Infra.PKG_ROOT)
            if profile is c.Infra.MakeProfile.WORKSPACE
            else None,
        )
        environment = {
            **u.Tests.cold_mise_environment(tmp_path),
            "HOME": str(tmp_path),
            "https_proxy": "http://127.0.0.1:9",
            "HTTPS_PROXY": "http://127.0.0.1:9",
            "NO_PROXY": "",
            "no_proxy": "",
        }
        (root / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            "stop-before-provision:\n\t@exit 23\n", encoding=c.DEFAULT_ENCODING
        )
        before = {path: path.lstat().st_mtime_ns for path in tmp_path.rglob("*")}
        ci = config.Infra.codegen.make.ci
        denied = tm.ok(
            u.Tests.run_isolated_make(
                ["-n", "upg"],
                cwd=root,
                env={**environment, ci.remote_variable: ci.remote_value},
            )
        )
        tm.that(denied.outcome.raw_return_code, eq=2)
        tm.that(denied.stderr, has="Resolution and member propagation are forbidden")
        for verb in ("setup", "upg"):
            stopped = tm.ok(
                u.Tests.run_isolated_make(
                    ["-j2", "stop-before-provision", verb], cwd=root, env=environment
                )
            )
            tm.that(stopped.outcome.raw_return_code, eq=2)
            tm.that(stopped.stderr, has="stop-before-provision")
            tm.that(
                {path: path.lstat().st_mtime_ns for path in tmp_path.rglob("*")},
                eq=before,
            )
            for mode, expected in (
                ("-n", 0),
                ("--touch", 0),
                ("-kq", 1),
                ("MAKEFLAGS=--dry", 0),
            ):
                result = tm.ok(
                    u.Tests.run_isolated_make([mode, verb], cwd=root, env=environment)
                )
                tm.that(
                    result.outcome.raw_return_code,
                    eq=expected,
                    msg=result.stdout + result.stderr,
                )
                if mode in {"-n", "MAKEFLAGS=--dry"}:
                    tm.that(result.stdout, has=verb)
                tm.that(
                    {path: path.lstat().st_mtime_ns for path in tmp_path.rglob("*")},
                    eq=before,
                )


class TestsFlextInfraCodegenMakeUpgrade:
    """Prove only ``upg`` resolves locks and setup preserves native lock inputs."""

    @staticmethod
    def _provision_environment(
        tmp_path: Path, profile: c.Infra.MakeProfile
    ) -> tuple[Path, Path, dict[str, str]]:
        """Render an offline project and derive its workspace provision lock.

        Returns:
            The project root, the provision lock and the Make environment.

        """
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            profile,
            makefile_only=True,
            shape=u.Tests.MakeEnvironmentShape(project_name=c.Infra.PKG_ROOT)
            if profile is c.Infra.MakeProfile.WORKSPACE
            else None,
        )
        state = tmp_path / 'state\'s "$dollar"'
        lock = state.joinpath(
            *c.Infra.GATE_ADMISSION_STATE_PARTS,
            "workspaces",
            *root.resolve().parts[1:],
            c.Infra.GATE_ADMISSION_PROVISION_LOCK,
        )
        lock.parent.mkdir(parents=True)
        lock.touch()
        environment = {
            **u.Tests.cold_mise_environment(tmp_path),
            "HOME": str(tmp_path),
            "XDG_STATE_HOME": str(state),
            "https_proxy": "http://127.0.0.1:9",
            "HTTPS_PROXY": "http://127.0.0.1:9",
            "NO_PROXY": "",
            "no_proxy": "",
        }
        return root, lock, environment

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("verb", ["setup", "upg"])
    def test_provisioning_waits_for_the_workspace_provision_lock(
        cls, tmp_path: Path, verb: str
    ) -> None:
        """A second provisioning writer waits, without effects, for the lock."""
        root, lock, environment = cls._provision_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        with lock.open("rb") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            before = {path: path.lstat().st_mtime_ns for path in tmp_path.rglob("*")}
            waiter = tm.ok(
                u.Cli.process_start(
                    [c.Infra.MAKE, verb],
                    cwd=root,
                    start_new_session=True,
                    options=m.Cli.ProcessOptions(
                        env=environment,
                        remove_env_keys=list(c.Tests.MAKE_ISOLATION_ENV_KEYS),
                    ),
                )
            )
            time.sleep(_LOCK_PROBE_SECONDS)
            tm.that(waiter.poll(), none=True, msg=waiter.stderr)
            tm.that(
                {path: path.lstat().st_mtime_ns for path in tmp_path.rglob("*")},
                eq=before,
            )
            tm.ok(waiter.kill())
            tm.ok(waiter.wait(timeout=_LOCK_PROBE_SECONDS))

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_only_install_scopes_mise_state(cls, tmp_path: Path) -> None:
        """Installation owns a local inventory while trust uses the caller's."""
        root, lock, environment = cls._provision_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        (root / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            "pre-upg:\n"
            "\t@$(MISE_INSTALL_WRITE) printenv MISE_STATE_DIR > install-state\n"
            "\t@$(MISE_WRITE) printenv MISE_STATE_DIR > trust-state\n",
            encoding=c.DEFAULT_ENCODING,
        )
        result = tm.ok(
            u.Tests.run_isolated_make(["pre-upg"], cwd=root, env=environment)
        )
        tm.that(result.outcome.raw_return_code, eq=0, msg=result.stderr)
        tm.that(
            (root / "install-state").read_text().strip(),
            eq=str(lock.parent / "mise"),
        )
        tm.that(
            (root / "trust-state").read_text().strip(),
            eq=environment["MISE_STATE_DIR"],
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_independent_workspace_reaches_acquisition(cls, tmp_path: Path) -> None:
        """A different workspace can start even while its peer holds its lock."""
        root, lock, environment = cls._provision_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        peer, _, _ = cls._provision_environment(
            tmp_path / "peer", c.Infra.MakeProfile.STANDALONE
        )
        tm.fail(peer == root)
        with lock.open("rb") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            result = tm.ok(
                u.Tests.run_isolated_make(["setup"], cwd=peer, env=environment)
            )
        tm.that(result.outcome.raw_return_code, eq=2, msg=result.stderr)
        tm.that(result.stderr, has="_setup_trust")

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_nested_provisioning_runs_inside_the_held_lock(cls, tmp_path: Path) -> None:
        """A provisioning call inside the held lock never waits on itself."""
        root, lock, environment = cls._provision_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        with lock.open("rb") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            nested = tm.ok(
                u.Tests.run_isolated_make(
                    ["setup"],
                    cwd=root,
                    env={**environment, "FLEXT_PROVISION_LOCK_HELD": str(lock)},
                )
            )
        # Offline, the locked operation stops at its first acquisition: it
        # reached the work inside the lock instead of waiting for itself.
        tm.that(nested.outcome.raw_return_code, eq=2, msg=nested.stderr)
        tm.that(nested.stderr, has="_setup_trust")

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_provisioning_without_flock_fails_before_effects(
        cls, tmp_path: Path
    ) -> None:
        """A host without flock rejects provisioning before any effect."""
        root, _lock, environment = cls._provision_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        tools = tmp_path / "path-without-flock"
        tools.mkdir()
        unavailable = tmp_path / "unavailable-bin"
        unavailable.mkdir()
        (unavailable / "missing-tool").symlink_to(tmp_path / "missing-tool")
        directories = [str(unavailable)] * 2 + os.environ["PATH"].split(os.pathsep)
        for directory in directories:
            source = Path(directory)
            if not source.is_dir():
                continue
            for entry in source.iterdir():
                target = tools / entry.name
                if entry.name != "flock" and not target.exists(follow_symlinks=False):
                    target.symlink_to(entry)
        before = {path: path.lstat().st_mtime_ns for path in root.rglob("*")}
        result = tm.ok(
            u.Tests.run_isolated_make(
                ["setup"], cwd=root, env={**environment, "PATH": str(tools)}
            )
        )
        tm.that(result.outcome.raw_return_code, eq=2, msg=result.stderr)
        tm.that(result.stderr, has="serialize on flock")
        tm.that({path: path.lstat().st_mtime_ns for path in root.rglob("*")}, eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_setup_installs_dependencies_before_invoking_installed_infra(
        generated_make_template: tuple[c.Infra.MakeProfile, Path],
    ) -> None:
        """Setup and upg both run flext_infra from the runtime environment."""
        _profile, project_root = generated_make_template
        makefile = (project_root / c.Infra.MAKEFILE_FILENAME).read_text(
            encoding=c.DEFAULT_ENCODING,
        )
        setup_steps = (
            "$(call TARGET_ENVIRONMENT,$(RUNTIME_VENV))",
            "$(UV) sync --frozen",
            "$(INSTALL_FLEXT_INFRA) workspace flext-editable",
            "$(VERIFY_ENVIRONMENT)",
        )
        upgrade_steps = (
            '$(UV) lock --project "$(RUNTIME_ROOT)"',
            "$(UV) export --frozen",
            "$(UV) lock $$upgrade_args",
            "$(INSTALL_RUNTIME_RECIPE)",
            "$(PROJECT_FLEXT_INFRA) deps cooldown-admission",
            "$(UV) lock $(UV_UPGRADE_ARGS)",
            "$(PROJECT_FLEXT_INFRA) deps upg-bounds",
            "$(INSTALL_RUNTIME_RECIPE)",
            "--gate-set upg --scope self --apply",
            "$(PROJECT_FLEXT_INFRA) deps verify-pin-convergence",
        )
        for start, steps in (
            ("INSTALL_RUNTIME_RECIPE = ", setup_steps),
            ("\n_upg_lifecycle:", upgrade_steps),
        ):
            recipe = makefile.split(start, 1)[1].split("\n\n", 1)[0]
            for step in steps:
                tm.that(recipe, has=step)
                recipe = recipe.split(step, 1)[1]

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_requirement_repair_relocks_in_the_upgrade_pass(
        generated_make_template: tuple[c.Infra.MakeProfile, Path],
    ) -> None:
        """Requirement repairs run only in upg, followed by a non-upgrading relock.

        The repaired declarations must reach the lock and the installation
        before upg ends, so no other verb ever leaves a stale lock behind.
        """
        _profile, project_root = generated_make_template
        makefile = (project_root / c.Infra.MAKEFILE_FILENAME).read_text(
            encoding=c.DEFAULT_ENCODING,
        )
        upgrade = makefile.split("\n_upg_lifecycle:", 1)[1].split("\n\n", 1)[0]
        repaired = upgrade.split("--gate-set upg --scope self --apply", 1)[1]
        tm.that(repaired, has='$(UV) lock --project "$(PROJECT_ROOT)"')
        tm.that(repaired, lacks="$(UV_UPGRADE_ARGS)")
        tm.ok(
            repaired.index('$(UV) lock --project "$(PROJECT_ROOT)"')
            < repaired.index("$(INSTALL_RUNTIME_RECIPE)")
            < repaired.index("deps verify-pin-convergence")
        )
        for verb in ("_builtin_fix_all", "_builtin_converge_all"):
            body = makefile.split(f"\n{verb}:", 1)[1].split("\n\n", 1)[0]
            tm.that(body, lacks="--gate-set upg")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_no_generated_verb_prunes_host_wide_mise_tools(
        generated_make_template: tuple[c.Infra.MakeProfile, Path],
    ) -> None:
        """A project verb never retires Mise tool installs of the whole host.

        ``mise prune`` decides from every configuration tracked on the host, so
        a project ``make upg`` deleted the ccs and otelcol-contrib installs that
        running host units executed (flext-tprlj; ai-hub aihub-kdrjg.2.2). Host
        tool retirement belongs to the host-runtime owner that knows its units.
        """
        _profile, project_root = generated_make_template
        makefile = (project_root / c.Infra.MAKEFILE_FILENAME).read_text(
            encoding="utf-8",
        )
        mise_lines = [
            line
            for line in makefile.splitlines()
            if "mise_bin" in line or "MISE)" in line
        ]
        tm.that(mise_lines, empty=False)
        tm.that([line for line in mise_lines if " prune" in line], empty=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_environment_prerequisites_resolve_without_running_recipes(
        generated_make_template: tuple[c.Infra.MakeProfile, Path],
    ) -> None:
        """GNU Make resolves the complete environment guard dependency graph."""
        _profile, project_root = generated_make_template
        checked = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "--question", "_builtin_require_environment"],
                cwd=project_root,
            ),
        )
        # Question mode reports pending phony recipes as 1, unresolved rules as 2.
        tm.that(
            checked.outcome.raw_return_code,
            eq=1,
            msg=checked.stdout + checked.stderr,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.remote
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("verb", ["setup", "upg"])
    def test_setup_preserves_the_resolved_native_locks(
        tmp_path: Path,
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
        verb: str,
    ) -> None:
        """Both lifecycles use Mise's interpreter; setup preserves native locks."""
        profile = c.Infra.MakeProfile.STANDALONE
        project_root = u.Tests.resolved_make_checkout(
            resolved_make_templates[profile],
            tmp_path / "locked-setup",
            profile,
        )
        locks = (
            project_root / c.Infra.MISE_LOCK_FILENAME,
            project_root / c.Infra.UV_LOCK_FILENAME,
        )
        previous = tuple(lock.read_bytes() for lock in locks)

        provisioned = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", verb],
                cwd=project_root,
            ),
        )

        tm.that(
            u.Cli.process_succeeded(provisioned.outcome),
            eq=True,
            msg=provisioned.stdout + provisioned.stderr,
        )
        if verb == "setup":
            tm.that(tuple(lock.read_bytes() for lock in locks), eq=previous)
        tm.that(
            (u.Infra.runtime_environment_dir(project_root) / "pyvenv.cfg").is_file(),
            eq=True,
        )
        managed_python = tm.ok(
            u.Cli.run(
                ["mise", "-C", str(project_root), "which", "python"],
                m.Cli.RunRequest(cwd=project_root),
            ).map(lambda output: output.stdout.strip()),
        ).strip()
        base_prefix_command = ["-c", "import sys; print(sys.base_prefix)"]
        managed_prefix = tm.ok(
            u.Cli.run(
                [managed_python, *base_prefix_command],
                m.Cli.RunRequest(cwd=project_root),
            ).map(lambda output: output.stdout.strip()),
        ).strip()
        environment_python = u.Infra.runtime_environment_dir(project_root) / (
            "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
        )
        environment_prefix = tm.ok(
            u.Cli.run(
                [str(environment_python), *base_prefix_command],
                m.Cli.RunRequest(cwd=project_root),
            ).map(lambda output: output.stdout.strip()),
        ).strip()
        tm.that(environment_prefix, eq=managed_prefix)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.remote
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_upg_repairs_the_generated_self_source_before_resolution(
        tmp_path: Path,
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
    ) -> None:
        """A stale generated self override cannot block its own upgrade producer."""
        profile = c.Infra.MakeProfile.STANDALONE
        project_root = u.Tests.resolved_make_checkout(
            resolved_make_templates[profile],
            tmp_path / "stale-self-source",
            profile,
        )
        pyproject = project_root / c.PYPROJECT_FILENAME
        document = u.Tests.toml_doc(pyproject.read_text(encoding="utf-8"))
        project = tm.not_none(u.Cli.toml_table_child(document, c.Infra.PROJECT))
        distribution = str(project[c.Infra.NAME])
        tool = tm.not_none(u.Cli.toml_table_child(document, c.Infra.TOOL))
        uv = tm.not_none(u.Cli.toml_table_child(tool, "uv"))
        u.Cli.toml_remove_key_if_present(uv, "sources")
        u.Cli.toml_sync_string_list(uv, "override-dependencies", (distribution,))
        tm.ok(u.Cli.atomic_write_text_file(pyproject, u.Cli.toml_dumps(document)))
        upgraded = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "upg"],
                cwd=project_root,
            ),
        )
        tm.that(
            u.Cli.process_succeeded(upgraded.outcome),
            eq=True,
            msg=upgraded.stdout + upgraded.stderr,
        )
        source = u.Tests.toml_table_at(
            pyproject.read_text(encoding="utf-8"),
            "tool",
            "uv",
            "sources",
            distribution,
        )
        tm.that(source, eq={"workspace": True})

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.remote
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_setup_rejects_invalid_lock_without_syncing_dependencies(
        tmp_path: Path,
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
    ) -> None:
        """The real setup refuses invalid lock input without changing packages."""
        profile = c.Infra.MakeProfile.STANDALONE
        project_root = u.Tests.resolved_make_checkout(
            resolved_make_templates[profile],
            tmp_path / "invalid-setup-lock",
            profile,
        )
        lock = project_root / c.Infra.UV_LOCK_FILENAME
        lock.write_text('version = "invalid"\n', encoding="utf-8")
        previous_lock = lock.read_bytes()
        environment = u.Infra.runtime_environment_dir(project_root)
        previous_packages = tuple(
            sorted(environment.glob("lib/python*/site-packages/*.dist-info")),
        )

        provisioned = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=project_root,
            ),
        )

        tm.fail(u.Cli.process_succeeded(provisioned.outcome))
        tm.that(provisioned.stderr, has=c.Infra.UV_LOCK_FILENAME)
        tm.that(lock.read_bytes(), eq=previous_lock)
        tm.that(
            tuple(sorted(environment.glob("lib/python*/site-packages/*.dist-info"))),
            eq=previous_packages,
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_package_upgrade_requires_the_committed_toolchain(
        cls, tmp_path: Path
    ) -> None:
        """A package selector cannot silently resolve an unrelated toolchain."""
        root, _, environment = cls._provision_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        lock = root / c.Infra.MISE_LOCK_FILENAME
        lock.unlink(missing_ok=True)
        upgraded = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "upg", "UPG_PACKAGES=flext-infra"],
                cwd=root,
                env=environment,
            )
        )
        tm.fail(u.Cli.process_succeeded(upgraded.outcome))
        tm.that(upgraded.stderr, has="targeted upgrade requires")
        tm.fail(lock.exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.remote
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_failed_native_upg_resolution_preserves_the_previous_lock(
        tmp_path: Path,
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
    ) -> None:
        """Invalid native manifest input fails without replacing the prior lock."""
        profile = c.Infra.MakeProfile.STANDALONE
        project_root = u.Tests.resolved_make_checkout(
            resolved_make_templates[profile],
            tmp_path / "lock-failure",
            profile,
        )
        lock = project_root / c.Infra.MISE_LOCK_FILENAME
        previous_lock = lock.read_bytes()
        (project_root / c.Infra.MISE_TOML_FILENAME).write_text(
            "[tools\n",
            encoding="utf-8",
        )

        upgraded = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "upg"],
                cwd=project_root,
            ),
        )

        tm.fail(u.Cli.process_succeeded(upgraded.outcome))
        tm.ok(bool(upgraded.stderr.strip()))
        tm.that(lock.read_bytes(), eq=previous_lock)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", list(c.Infra.MakeProfile)
    )
    def test_only_upg_resolves_and_cold_setup_preserves_immutable_sources(
        self,
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Native upgrade resolves the candidate; cold hosted setup preserves locks."""
        root = resolved_make_templates[profile]
        parent = root.parent.parent
        checkout = (
            parent / c.Tests.MAKE_TEMPLATE_CI_CHECKOUT / profile.value / root.name
        )
        upgrade_source, setup_source = self._assert_cold_setup_receipts(root)
        infra_url = u.Tests.repository_ref(
            config.Infra.codegen.infra_repository.distribution,
        ).url
        source = next(
            item
            for item in u.Tests.locked_git_sources(Path(__file__).resolve().parents[3])
            if item[0] == infra_url
        )
        self._assert_candidate_receipt_prefixes(
            parent,
            ((upgrade_source, root), (setup_source, checkout)),
            source,
        )
        self._assert_lock_floor_preserved(root, checkout, source)
        tm.that(
            (checkout / c.Infra.MISE_LOCK_FILENAME).read_bytes(),
            eq=(root / c.Infra.MISE_LOCK_FILENAME).read_bytes(),
        )
        foreign = parent / c.Tests.MAKE_TEMPLATE_HOSTILE_VENV
        tm.that((foreign / "sentinel").read_text(), eq="untouched\n")
        tm.that(tuple((foreign / "bin").iterdir()), eq=())

    @staticmethod
    def _assert_cold_setup_receipts(root: Path) -> tuple[Path, Path]:
        """Require every cold-setup receipt to succeed and the hook to run.

        Returns:
            The upgrade and setup candidate-source receipt names.

        """
        parent = root.parent.parent
        upgrade_receipt = Path(c.Tests.MAKE_TEMPLATE_UPG_RECEIPT)
        setup_receipt = Path(c.Tests.MAKE_TEMPLATE_CI_RECEIPT)
        upgrade_source = upgrade_receipt.with_stem(f"{upgrade_receipt.stem}-source")
        setup_source = setup_receipt.with_stem(f"{setup_receipt.stem}-source")
        for receipt_name in (
            upgrade_receipt,
            upgrade_source,
            setup_receipt,
            setup_source,
        ):
            receipt = u.Tests.command_receipt(parent / receipt_name)
            tm.that(
                u.Cli.process_succeeded(receipt.outcome),
                eq=True,
                msg=receipt.stdout + receipt.stderr,
            )
        upgrade = u.Tests.command_receipt(parent / c.Tests.MAKE_TEMPLATE_UPG_RECEIPT)
        environment = root / c.Infra.ENVIRONMENT_DIRECTORY
        tm.that(upgrade.stdout, has=f"setup: {environment} synchronized with uv.lock")
        tm.that(upgrade.stdout, has="upg-hook-ran")
        return (upgrade_source, setup_source)

    @staticmethod
    def _assert_candidate_receipt_prefixes(
        parent: Path,
        observed: Sequence[tuple[Path, Path]],
        source: tuple[str, str, str],
    ) -> None:
        """Require each receipt to record the locked source and its environment."""
        for name, project in observed:
            observation = u.Tests.command_receipt(parent / name)
            tm.that(observation.stdout, has=f"candidate-source={source[0]}#{source[2]}")
            environment = u.Infra.runtime_environment_dir(project)
            tm.fail(environment.is_symlink())
            tm.ok((environment / "pyvenv.cfg").is_file())
            tm.that(observation.stdout, has=f"candidate-prefix={environment.resolve()}")

    @staticmethod
    def _assert_lock_floor_preserved(
        root: Path, checkout: Path, source: tuple[str, str, str]
    ) -> None:
        """Require the checkout's locks to match the resolved root exactly."""
        manifest = Path(c.PYPROJECT_FILENAME)
        lock = manifest.with_name(c.Infra.UV_LOCK_FILENAME)
        tm.ok((root / lock).is_file())
        tm.that((checkout / lock).read_bytes(), eq=(root / lock).read_bytes())
        packages = tuple(
            package
            for package in u.Tests.toml_tables_at(
                (root / lock).read_text(encoding="utf-8"),
                "package",
            )
            if package.get("name") == config.Infra.codegen.infra_repository.distribution
        )
        tm.that(len(packages), eq=1)
        locked_source = u.Tests.toml_mapping(packages[0].get("source"))
        tm.that(
            str(locked_source.get("git")).endswith(f"#{source[2]}"),
            eq=True,
        )
        tm.that(
            (checkout / manifest).read_bytes(),
            eq=(root / manifest).read_bytes(),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", list(c.Infra.MakeProfile)
    )
    def test_setup_holds_no_lock_verdict_and_audit_owns_it(
        tmp_path: Path,
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
        profile: c.Infra.MakeProfile,
        hermetic_git_environment: Mapping[str, str],
    ) -> None:
        """Frozen setup provisions a stale native graph; audit reports the drift."""
        root = u.Tests.resolved_make_checkout(
            resolved_make_templates[profile],
            tmp_path / "drifted-consumer",
            profile,
        )
        inputs = tm.ok(u.Infra.load_codegen_inputs(root))
        view = root / c.PYPROJECT_FILENAME
        document = u.Tests.toml_doc(view.read_text(encoding="utf-8"))
        groups = u.Cli.toml_ensure_table(document, "dependency-groups")
        project = u.Tests.toml_table_at(view.read_text(encoding="utf-8"), "project")
        groups["fixture-native-lock-drift"] = [str(project["name"])]
        tm.ok(u.Cli.atomic_write_text_file(view, u.Cli.toml_dumps(document)))
        locks = (
            root / c.Infra.MISE_LOCK_FILENAME,
            root / c.Infra.UV_LOCK_FILENAME,
        )
        before = {path: path.read_bytes() for path in locks}
        drifted_manifest = view.read_bytes()
        environment = u.Infra.runtime_environment_dir(root)
        tm.fail(environment.exists())
        native_environment = {
            **hermetic_git_environment,
            "UV_OFFLINE": c.ParserBooleanToken.ZERO,
            inputs.spec.make.ci.variable: inputs.spec.make.ci.value,
        }
        setup = tm.ok(
            u.Tests.run_isolated_make(["setup"], cwd=root, env=native_environment),
        )
        u.Tests.record_dependency_command_output(setup)
        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        tm.ok((environment / "pyvenv.cfg").is_file())
        audit = tm.ok(
            u.Tests.run_isolated_make(["audit"], cwd=root, env=native_environment),
        )
        u.Tests.record_dependency_command_output(audit)
        tm.fail(u.Cli.process_succeeded(audit.outcome))
        tm.that(audit.stdout + audit.stderr, has=["lock", "make upg"])
        tm.that({path: path.read_bytes() for path in locks}, eq=before)
        tm.that(view.read_bytes(), eq=drifted_manifest)

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def shared_lock_checkouts(
        tmp_path: Path,
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
    ) -> tuple[Path, Path]:
        """Attach two resolved projects and declare a shared native lock.

        Returns:
            The root and its registered member, each with a committed lock.

        """
        workspace = tmp_path / "workspace"
        standalone = resolved_make_templates[c.Infra.MakeProfile.STANDALONE]
        member = workspace / standalone.name
        for profile, checkout in (
            (c.Infra.MakeProfile.WORKSPACE, workspace),
            (c.Infra.MakeProfile.STANDALONE, member),
        ):
            template = resolved_make_templates[profile]
            cold = template.parent.parent / c.Tests.MAKE_TEMPLATE_CI_CHECKOUT
            source = cold / profile.value / template.name
            u.Tests.git_bootstrap(
                tmp_path,
                ("clone", "--quiet", str(source), str(checkout)),
            )
        u.Tests.configure_git_identity(workspace)
        u.Tests.WorktreeFixture.attach_submodule(
            workspace, member, distribution=member.name, relative_path=member.name
        )
        manifest = workspace / c.PYPROJECT_FILENAME
        document = u.Tests.toml_doc(manifest.read_text(encoding=c.DEFAULT_ENCODING))
        tool = u.Cli.toml_ensure_table(document, "tool")
        uv = u.Cli.toml_ensure_table(tool, "uv")
        uv["workspace"] = {"members": [member.name]}
        tm.ok(u.Cli.atomic_write_text_file(manifest, u.Cli.toml_dumps(document)))
        u.Tests.commit_git_changes(workspace, "select shared native lock")
        tm.ok(
            u.Cli.run(
                [c.Infra.MISE, "trust", str(member / c.Infra.MISE_TOML_FILENAME)],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )
        return workspace, member

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.remote
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_shared_workspace_guard_stops_before_uv_lock(
        shared_lock_checkouts: tuple[Path, Path],
        hermetic_git_environment: Mapping[str, str],
    ) -> None:
        """The upgrade rejects a shared lock before writing either project."""
        workspace, member = shared_lock_checkouts
        locks = tuple(root / c.Infra.UV_LOCK_FILENAME for root in (workspace, member))
        previous = {path: path.read_bytes() for path in locks}
        upgraded = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "upg"],
                cwd=member,
                env=hermetic_git_environment,
            ),
        )
        tm.fail(u.Cli.process_succeeded(upgraded.outcome))
        tm.that(
            upgraded.stderr,
            has=f"ERROR[upg] {member}: uv resolves the member lock in {workspace}",
        )
        tm.that({path: path.read_bytes() for path in locks}, eq=previous)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.remote
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_failed_member_hook_prevents_containing_root_upgrade(
        tmp_path: Path,
        generated_make_templates: Mapping[c.Infra.MakeProfile, Path],
    ) -> None:
        """Actual public Make hooks propagate member failure without root effects."""
        workspace = tmp_path / "workspace"
        member = workspace / "member"
        for destination, profile in (
            (workspace, c.Infra.MakeProfile.WORKSPACE),
            (member, c.Infra.MakeProfile.STANDALONE),
        ):
            shutil.copytree(
                generated_make_templates[profile],
                destination,
                symlinks=True,
                ignore=shutil.ignore_patterns(".venv", c.GIT_DIR_NAME),
                dirs_exist_ok=True,
            )
            u.Tests.initialize_git_repo(destination)
        head = u.Tests.git_capture(member, "rev-parse", c.Infra.GIT_HEAD)
        u.Tests.git_run(
            workspace,
            "update-index",
            "--add",
            "--cacheinfo",
            f"160000,{head.strip()},member",
        )
        u.Tests.commit_git_changes(workspace, "attach member")
        marker = workspace / "root-upgrade-started"
        (workspace / c.Infra.MAKEFILE_CUSTOM_INCLUDE).write_text(
            'pre-upg:\n\t@touch "$(PROJECT_ROOT)/root-upgrade-started"\n',
            encoding="utf-8",
        )
        (member / c.Infra.MAKEFILE_CUSTOM_INCLUDE).write_text(
            "pre-upg:\n\t@printf 'member pre-upg failed\\n' >&2; exit 29\n",
            encoding="utf-8",
        )
        root_lock = workspace / c.Infra.UV_LOCK_FILENAME
        previous = root_lock.read_bytes() if root_lock.is_file() else None
        upgraded = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "upg"],
                cwd=member,
            ),
        )
        tm.fail(u.Cli.process_succeeded(upgraded.outcome))
        tm.that(upgraded.stderr, has="member pre-upg failed")
        tm.fail(marker.is_file())
        tm.that(
            root_lock.read_bytes() if root_lock.is_file() else None,
            eq=previous,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.remote
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_member_upgrade_reconciles_runtime_before_failing_hook(
        tmp_path: Path,
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
    ) -> None:
        """Native root satisfaction holds before the member observes shared runtime."""
        root = u.Tests.resolved_make_checkout(
            resolved_make_templates[c.Infra.MakeProfile.WORKSPACE],
            tmp_path / "runtime-owner",
            c.Infra.MakeProfile.WORKSPACE,
        )
        member = u.Tests.repository_ref("member", path=Path("member"))
        repository = u.Tests.repository_ref(member.distribution)
        source = tmp_path / "member-source"
        beads = u.Tests.beads_project(repository.name)
        u.Tests.WorktreeFixture.initialize_governed_project(
            source,
            repository.distribution,
            beads=u.Tests.BeadsIdentity(
                workspace=beads.workspace,
                database=beads.database,
                issue_prefix=beads.issue_prefix,
            ),
        )
        plan = u.Tests.conform_plan(
            source,
            u.Tests.workspace_spec(
                repository,
                project=u.Tests.project_spec(repository.name),
            ),
        )
        tm.ok(
            u.Tests.materialize_codegen_plans(
                r[tuple[p.Infra.CodegenFilePlan, ...]].ok(plan.files),
            ),
        )
        u.Tests.commit_git_changes(source, "render independent upgrade consumer")
        branch = u.Tests.checkout_integration(source)
        u.Tests.git_bootstrap(
            root,
            (
                "-c",
                "protocol.file.allow=always",
                "submodule",
                "add",
                "-b",
                branch,
                str(source),
                member.path.as_posix(),
            ),
        )
        u.Tests.git_bootstrap(
            root,
            (
                "config",
                "-f",
                c.Infra.GITMODULES,
                f"submodule.{member.path.as_posix()}.flext-managed",
                c.ParserBooleanToken.TRUE,
            ),
        )
        u.Tests.commit_git_changes(root, "attach upgrade consumer")
        pyproject = root / c.PYPROJECT_FILENAME
        document = u.Tests.toml_doc(pyproject.read_text(encoding="utf-8"))
        project = tm.not_none(u.Cli.toml_table_child(document, "project"))
        version = str(project["version"]).partition("+")[0]
        project["version"] = f"{version}+upgradeprobe"
        tm.ok(u.Cli.atomic_write_text_file(pyproject, u.Cli.toml_dumps(document)))
        (root / c.Infra.MAKEFILE_CUSTOM_INCLUDE).write_text(
            "pre-upg:\n"
            '\t@touch "$(PROJECT_ROOT)/root-upgrade-started"\n'
            "post-setup:\n"
            '\t@$(UV) lock --check --project "$(RUNTIME_ROOT)"\n'
            "\t@$(UV_RUN) python -c 'import importlib.metadata; "
            "from pathlib import Path; import tomllib; "
            "project = tomllib.loads(Path( "
            'c.PYPROJECT_FILENAME).read_text())["project"]; '
            'assert importlib.metadata.version(project["name"]) == project["version"]'
            "'\n"
            "\t@printf '%s\\n' 'root-runtime-reconciled'\n",
            encoding="utf-8",
        )
        checkout = root / member.path
        (checkout / c.Infra.MAKEFILE_CUSTOM_INCLUDE).write_text(
            "post-upg:\n"
            '\t@$(UV) lock --check --project "$(RUNTIME_ROOT)"\n'
            '\t@$(UV) lock --check --project "$(PROJECT_ROOT)"\n'
            "\t@printf '%s\\n' 'member-runtime-reconciled'\n"
            "\t@printf '%s\\n' 'member-hook-stop' >&2; exit 29\n",
            encoding="utf-8",
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "upg"],
                cwd=checkout,
                env={"GIT_ALLOW_PROTOCOL": "file:https:ssh"},
            ),
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=False,
            msg=process.stdout + process.stderr,
        )
        tm.that(
            process.stdout,
            has=["root-runtime-reconciled", "member-runtime-reconciled"],
        )
        tm.that(process.stderr, has="member-hook-stop")
        tm.ok((root / "root-upgrade-started").exists())
        tm.fail((checkout / ".venv").exists())


class TestsFlextInfraCodegenMakeUpgradeDispatch:
    """Prove the retired lock target never dispatches."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_legacy_lock_target_cannot_dispatch(
        generated_make_template: tuple[c.Infra.MakeProfile, Path],
    ) -> None:
        """Only the project's declared upgrade verb can resolve locks."""
        _profile, project_root = generated_make_template
        lock = project_root / c.Infra.MISE_LOCK_FILENAME
        before = lock.read_bytes()
        result = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "lock"], cwd=project_root
            ),
        )
        tm.fail(u.Cli.process_succeeded(result.outcome))
        tm.that(result.stderr, has="No rule to make target 'lock'")
        tm.that(lock.read_bytes(), eq=before)
        tm.fail((project_root / c.Infra.ENVIRONMENT_DIRECTORY).exists())
