"""Public Make runtime uses the same locked tool identity as frozen setup.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


_STATUS_SHAPE = u.Tests.MakeEnvironmentShape(
    extra_verbs=(
        m.Infra.MakeVerbSpec(name="status", description="Probe the runtime."),
    ),
)


class TestsFlextInfraCodegenMakeRuntimeIdentity:
    """Host Mise configuration cannot replace a project's resolved executable."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_status_uses_locked_uv_without_loading_host_configuration(
        tmp_path: Path,
    ) -> None:
        """Test status uses locked uv without loading host configuration."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=_STATUS_SHAPE,
        )
        tm.ok(u.Tests.provision_python_project_environment(root))
        host_config = tmp_path / "host-mise.toml"
        host_config.write_text("invalid-host = [\n", encoding="utf-8")
        lock = root / c.Infra.MISE_LOCK_FILENAME
        lock_before = lock.read_bytes()
        locked_uv = u.Tests.toml_tables_at(
            lock.read_text(encoding="utf-8"),
            "tools",
            "uv",
        )
        tm.that(len(locked_uv), eq=1)
        version = locked_uv[0]["version"]
        tm.ok(isinstance(version, str))
        (root / config.Infra.codegen.make.custom_handler_policy.filename).write_text(
            ".PHONY: _custom-status post-status\n"
            "_custom-status:\n\t@$(UV) --version\n"
            'post-status:\n\t@test "$$APPLICATION_STATE" = "$(PROJECT_ROOT)"\n'
            "\t@printf 'application-environment-preserved\\n'\n",
            encoding="utf-8",
        )

        result = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "status"],
                cwd=root,
                env={
                    "MISE_GLOBAL_CONFIG_FILE": str(host_config),
                    "APPLICATION_STATE": str(root),
                },
            ),
        )

        tm.that(
            u.Cli.process_succeeded(result.outcome),
            eq=True,
            msg=result.stdout + result.stderr,
        )
        tm.that(result.outcome.raw_return_code, eq=c.Cli.EXIT_CODE_SUCCESS)
        tm.that(result.stdout, has=f"uv {version} ")
        tm.that(result.stdout, has="application-environment-preserved")
        tm.that(result.stderr, lacks="invalid-host")
        tm.that(lock.read_bytes(), eq=lock_before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile",
        [c.Infra.MakeProfile.STANDALONE, c.Infra.MakeProfile.WORKSPACE],
    )
    def test_rendered_makefile_never_invokes_a_bare_direnv(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Every generated direnv invocation runs the Mise-provisioned executable.

        A bare ``direnv`` resolves through the operator PATH, so a consumer
        without a host direnv could not run any activated verb.
        """
        root, _ = u.Tests.render_make_environment(tmp_path, profile)
        commands = tuple(
            line
            for line in (root / c.Infra.MAKEFILE_FILENAME)
            .read_text(encoding="utf-8")
            .splitlines()
            if not line.lstrip().startswith("#")
        )
        bare = tuple(
            line
            for line in commands
            if re.search(r"(?<![$\w])direnv (?:allow|exec)\b", line)
        )
        tm.that(bare, empty=True)
        tm.that(
            "\n".join(commands),
            has=[
                '$(DIRENV) exec "$(PROJECT_ROOT)" $(SELF_MAKE) _activated-$@',
                '$(DIRENV) allow "$(PROJECT_ROOT)"',
                'which "direnv"',
            ],
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_activated_verb_never_selects_the_host_direnv(tmp_path: Path) -> None:
        """A public verb activates through the locked direnv, never host PATH."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=_STATUS_SHAPE,
        )
        tm.ok(u.Tests.provision_python_project_environment(root))
        host_bin = tmp_path / "host-bin"
        u.Tests.write_executable(
            host_bin / "direnv",
            "#!/bin/sh\nprintf 'host-direnv-selected\\n' >&2\nexit 97\n",
        )
        (root / config.Infra.codegen.make.custom_handler_policy.filename).write_text(
            ".PHONY: _custom-status post-status\n"
            "_custom-status:\n\t@$(UV) --version\n"
            "post-status:\n\t@printf 'locked-direnv-activated\\n'\n",
            encoding="utf-8",
        )

        result = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "status"],
                cwd=root,
                env={"PATH": os.pathsep.join((str(host_bin), os.environ["PATH"]))},
            ),
        )

        tm.that(
            u.Cli.process_succeeded(result.outcome),
            eq=True,
            msg=result.stdout + result.stderr,
        )
        tm.that(result.stderr, lacks="host-direnv-selected")
        tm.that(result.stdout, has="locked-direnv-activated")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_status_ignores_a_project_local_mise_override(
        tmp_path: Path,
    ) -> None:
        """A machine-local project override never selects a tool outside the lock."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=_STATUS_SHAPE,
        )
        tm.ok(u.Tests.provision_python_project_environment(root))
        lock = root / c.Infra.MISE_LOCK_FILENAME
        lock_before = lock.read_bytes()
        locked_uv = u.Tests.toml_tables_at(
            lock.read_text(encoding="utf-8"),
            "tools",
            "uv",
        )
        tm.that(len(locked_uv), eq=1)
        version = locked_uv[0]["version"]
        tm.ok(isinstance(version, str))
        # Mise loads this name from the project directory on its own; the
        # pinned release is absent from the lock, as in the reported override.
        (root / ".mise.local.toml").write_text(
            '[tools]\nuv = "0.0.1"\n', encoding="utf-8"
        )
        (root / config.Infra.codegen.make.custom_handler_policy.filename).write_text(
            "_custom-status:\n\t@$(UV) --version\n",
            encoding=c.DEFAULT_ENCODING,
        )

        result = tm.ok(
            u.Tests.run_isolated_make(["--no-print-directory", "status"], cwd=root)
        )

        tm.that(
            u.Cli.process_succeeded(result.outcome),
            eq=True,
            msg=result.stdout + result.stderr,
        )
        tm.that(result.stdout, has=f"uv {version} ")
        tm.that(result.stderr, lacks="not in the lockfile")
        tm.that(result.stderr, lacks="0.0.1")
        tm.that(lock.read_bytes(), eq=lock_before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_status_reports_the_first_missing_declared_package(
        tmp_path: Path,
    ) -> None:
        """A bare interpreter cannot be reported as a provisioned project."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=_STATUS_SHAPE,
        )
        tm.ok(u.Tests.create_python_environment(root))
        namespace = u.Infra.project_package_name(root)
        (root / config.Infra.codegen.make.custom_handler_policy.filename).write_text(
            f'_custom-status:\n\t@"$(RUNTIME_PYTHON)" -c "import {namespace}"\n',
            encoding=c.DEFAULT_ENCODING,
        )

        result = tm.ok(u.Tests.run_isolated_make(["status"], cwd=root))

        tm.that(
            u.Cli.process_succeeded(result.outcome),
            eq=False,
            msg=result.stdout + result.stderr,
        )
        tm.that(result.stderr, has=["ModuleNotFoundError", namespace])

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "operational_status", [0, 37]
    )
    def test_nested_runtime_preserves_recipe_failure_and_owned_lock(
        tmp_path: Path, operational_status: int
    ) -> None:
        """The recursive make owns its exit while the leaf reports its status."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=_STATUS_SHAPE,
        )
        tm.ok(u.Tests.create_python_environment(root))
        lock = root / c.Infra.MISE_LOCK_FILENAME
        before = lock.read_bytes()
        (root / config.Infra.codegen.make.custom_handler_policy.filename).write_text(
            ".PHONY: _custom-status probe-leaf\n"
            "_custom-status:\n"
            "\t+@if $(SELF_MAKE) probe-leaf; then status=0; else status=$$?; fi; "
            'printf "%s\\n" "$$status" > "$(PROJECT_ROOT)/nested-status"; '
            'exit "$$status"\n'
            "probe-leaf:\n"
            f'\t@printf "%s\\n" {operational_status} > "$(PROJECT_ROOT)/leaf-status"; '
            f"exit {operational_status}\n",
            encoding=c.DEFAULT_ENCODING,
        )

        result = tm.ok(
            u.Tests.run_isolated_make(["--no-print-directory", "status"], cwd=root),
        )

        leaf_status = int((root / "leaf-status").read_text(encoding=c.DEFAULT_ENCODING))
        nested_status = int(
            (root / "nested-status").read_text(encoding=c.DEFAULT_ENCODING)
        )
        expected_make_status = 2 if operational_status else c.Cli.EXIT_CODE_SUCCESS
        tm.that(leaf_status, eq=operational_status)
        tm.that(nested_status, eq=expected_make_status)
        tm.that(result.outcome.raw_return_code, eq=expected_make_status)
        tm.fail(result.outcome.timed_out)
        tm.that(result.outcome.forwarded_signal, eq=None)
        tm.that(lock.read_bytes(), eq=before)
