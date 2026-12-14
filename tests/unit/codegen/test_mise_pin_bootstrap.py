"""Exercise missing-pin recovery through native Mise and generated Make.

Release assets belong to the declared toolchain, not an application service
configured in a test ``.env``. Provisioning failures must reach these tests.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from packaging.version import Version

from flext_infra import config
from tests import FlextInfraCodegenMiseToolchainProof, c, m, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraMisePinBootstrap:
    """Setup stays frozen while upgrade can establish the first self pin."""

    class BootstrapRenderContext(m.Value):
        """Declared bootstrap inputs passed through the real template consumer."""

        toolchain: Annotated[
            m.Infra.ToolchainSpec,
            m.Field(description="Original declared toolchain"),
        ]
        make: Annotated[
            m.Infra.MakeSpec,
            m.Field(description="Original Make contract"),
        ]
        bootstrap_report_shell_literal: Annotated[
            str, m.Field(description="Elected operation report scalar transport")
        ]
        bootstrap_report_relative_path: Annotated[
            Path, m.Field(description="Canonical report destination")
        ]

    class WriterRenderContext(m.Value):
        """Declared inputs of the upgrade lock stage."""

        toolchain: Annotated[
            m.Infra.ToolchainSpec,
            m.Field(description="Original declared toolchain"),
        ]
        install_tools: Annotated[
            tuple[str, ...],
            m.Field(description="Declared tool keys the lock stage owns"),
        ]

    @staticmethod
    def environment(root: Path) -> Mapping[str, str]:
        """Confine native Mise configuration, installs, state and caches.

        Returns:
            The resulting ``Mapping[str, str]``.

        """
        return {
            "HOME": str(root / "home"),
            "XDG_CONFIG_HOME": str(root / "xdg-config"),
            "XDG_DATA_HOME": str(root / "data"),
            "XDG_STATE_HOME": str(root / "state"),
            "XDG_CACHE_HOME": str(root / "cache"),
            "MISE_CONFIG_DIR": str(root / "xdg-config/mise"),
            "MISE_DATA_DIR": str(root / "data/mise"),
            "MISE_STATE_DIR": str(root / "state/mise"),
            "MISE_CACHE_DIR": str(root / "cache/mise"),
            "MISE_TMP_DIR": str(root / "tmp/mise"),
            "MISE_INSTALLS_DIR": str(root / "data/mise/installs"),
            "MISE_DOWNLOADS_DIR": str(root / "data/mise/downloads"),
            "MISE_PLUGINS_DIR": str(root / "data/mise/plugins"),
            "MISE_SHIMS_DIR": str(root / "data/mise/shims"),
        }

    @staticmethod
    def _project(
        tmp_path: Path,
        *,
        git_metadata: bool = True,
        mise_version: str | None = None,
        platform_tool: m.Infra.MiseToolEntry | None = None,
    ) -> None:
        """Render the real bootstrap macro with the declared self-managed tool."""
        if git_metadata:
            u.Tests.initialize_git_repo(tmp_path)
        (tmp_path / "home").mkdir()
        toolchain = config.Infra.codegen.toolchain
        if platform_tool is not None:
            toolchain = toolchain.model_copy(
                update={"tools": (platform_tool, *toolchain.tools)},
            )
        template_root = u.Infra.codegen_templates_root(config.Infra.codegen)
        shutil.copyfile(
            template_root / "base" / "tool_bootstrap_recipe.j2",
            tmp_path / "tool_bootstrap_recipe.j2",
        )
        template = tmp_path / "bootstrap.j2"
        template.write_text(
            '{% from "tool_bootstrap_recipe.j2" import tool_bootstrap_recipe %}'
            '{{ tool_bootstrap_recipe("bootstrap", "$(PROJECT_ROOT)", '
            "toolchain, [toolchain.mise_selector] + "
            "(toolchain.mise_platform_tools | list), "
            "\"sh -ec 'command -v mise > runtime-mise-path.txt; "
            "mise --version > runtime-mise-version.txt; "
            "printf recovered > recovered.txt'\", make, "
            "bootstrap_report_shell_literal, bootstrap_report_relative_path) }}",
            encoding="utf-8",
        )
        recipe = tm.ok(
            u.Cli.template_render(
                template,
                TestsFlextInfraMisePinBootstrap.BootstrapRenderContext(
                    toolchain=toolchain,
                    make=config.Infra.codegen.make,
                    bootstrap_report_shell_literal=(
                        u.Infra.bootstrap_operation_report_shell_literal()
                    ),
                    bootstrap_report_relative_path=(
                        c.Infra.WORKSPACE_BOOTSTRAP_REPORT_RELATIVE_PATH
                    ),
                ),
            ),
        )
        # Setup acquires Mise before the locked bootstrap, as the generated
        # Makefile's _setup_trust does, expanding the recipe's own definitions.
        (tmp_path / "Makefile").write_text(
            "PROJECT_ROOT := $(CURDIR)\n"
            "BOOTSTRAP_MISE := $(HOME)/.local/bin/mise\n"
            "export MISE_TRUSTED_CONFIG_PATHS := $(PROJECT_ROOT)/.mise.toml\n"
            "setup: bootstrap\n"
            "bootstrap: _setup_trust\n"
            "_setup_trust:\n"
            "\t+@set -eu; \\\n"
            "\tmise_stage=; bootstrap_status=0; \\\n"
            "\ttrap 'bootstrap_status=$$?; trap - EXIT; \\\n"
            "\t\t$(MISE_STAGING_CLEANUP) \\\n"
            '\t\texit "$${bootstrap_status}"\' EXIT; \\\n'
            "\ttrap 'exit 129' HUP; trap 'exit 130' INT; trap 'exit 143' TERM; \\\n"
            "\t$(MISE_ACQUISITION)\n" + recipe,
            encoding="utf-8",
        )
        mise_config = (
            f"[settings]\nlockfile = {str(toolchain.mise_lockfile).lower()}\n"
            "[tools]\n"
            f'"{toolchain.mise_selector}" = '
            f'"{mise_version or toolchain.mise_version}"\n'
        )
        if platform_tool is not None:
            mise_config += (
                f'{platform_tool.name} = {{ version = "{platform_tool.version}", '
                f'os = ["{platform_tool.os[0]}"] }}\n'
                '[vars]\nflext_host_os = "{{ os() }}"\n'
            )
        (tmp_path / ".mise.toml").write_text(mise_config, encoding="utf-8")
        tm.ok(
            u.Cli.run(
                ["mise", "trust", str(tmp_path / ".mise.toml")],
                m.Cli.RunRequest(
                    env=TestsFlextInfraMisePinBootstrap.environment(tmp_path)
                ),
            ).map(lambda _: True),
        )

    @staticmethod
    def _warm_mise(tmp_path: Path) -> Path:
        """Warm the acquired Mise and the self pin's own install from the host.

        The host release is the declared pin, so setup and upgrade download
        neither the installer nor the pinned release.

        Returns:
            The acquired Mise executable.

        """
        host_mise = tm.not_none(shutil.which("mise"))
        bootstrap = tmp_path / "home" / ".local" / "bin"
        bootstrap.mkdir(parents=True)
        shutil.copy2(host_mise, bootstrap / "mise")
        pinned = (
            Path(TestsFlextInfraMisePinBootstrap.environment(tmp_path)["MISE_DATA_DIR"])
            / config.Infra.codegen.toolchain.mise_bootstrap_binary
        )
        pinned.parent.mkdir(parents=True)
        pinned.symlink_to(host_mise)
        return bootstrap / "mise"

    @u.Tests.fixture()
    def missing_mise_lock_project(self, tmp_path: Path, *, git_metadata: bool) -> Path:
        """Prepare the checkout and a warm acquisition binary without a lock.

        Returns:
            The isolated checkout.

        """
        self._project(tmp_path, git_metadata=git_metadata)
        bootstrap = tmp_path / "home" / ".local" / "bin"
        bootstrap.mkdir(parents=True)
        shutil.copy2(tm.not_none(shutil.which("mise")), bootstrap / "mise")
        return tmp_path

    @c.Tests.MARK.parametrize("git_metadata", [False, True])
    def test_setup_preserves_a_missing_self_pin(
        self, missing_mise_lock_project: Path, *, git_metadata: bool
    ) -> None:
        """Frozen setup cannot resolve a missing lock or start its lifecycle."""
        tmp_path = missing_mise_lock_project
        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["setup"], cwd=tmp_path, env=self.environment(tmp_path)
            )
        )
        tm.fail(u.Cli.process_succeeded(setup.outcome))
        tm.that(
            setup.stderr,
            has="pins no",
            msg=setup.stderr + "\n" + (tmp_path / "Makefile").read_text(),
        )
        tm.fail((tmp_path / "mise.lock").exists())
        tm.fail((tmp_path / "recovered.txt").exists())
        report = m.Infra.WorkspaceOperationReport.model_validate_json(
            (tmp_path / c.Infra.WORKSPACE_BOOTSTRAP_REPORT_RELATIVE_PATH).read_bytes()
        )
        tm.that(report.scope, eq=(Path(),))
        tm.that(len(report.receipts), eq=1)
        receipt = report.receipts[0]
        tm.that(receipt.root, eq=Path())
        tm.ok(receipt.executed)
        tm.that(receipt.completed, eq=False)
        tm.that(receipt.native_exit_code, eq=2)
        tm.that(receipt.stage, eq="lock-pin")
        tm.that(receipt.files, eq=())
        if git_metadata:
            tm.that(
                report.candidate_sha,
                eq=tm.ok(
                    u.Cli.run(
                        ["git", "rev-parse", "HEAD"], m.Cli.RunRequest(cwd=tmp_path)
                    ).map(lambda output: output.stdout.strip())
                ).strip(),
            )
            tm.that(report.candidate_read_exit_code, eq=0)
        else:
            tm.that(report.candidate_sha, eq=None)
            tm.not_none(report.candidate_read_exit_code)
            tm.ok(report.candidate_read_exit_code != 0)

    @staticmethod
    @c.Tests.MARK.parametrize("enabled", [False, True])
    def test_mise_settings_follow_typed_policy_without_global_locking(
        *, enabled: bool
    ) -> None:
        """Project valid policy changes without locking unrelated host tools."""
        toolchain = config.Infra.codegen.toolchain.model_copy(
            update={
                "mise_lockfile": enabled,
                "mise_disable_update_warning": enabled,
                "mise_provenance_api_failures_fatal": enabled,
                "mise_locked_verify_provenance": enabled,
            },
        )
        rendered = tm.ok(
            u.Cli.template_render(
                u.Infra.codegen_templates_root(config.Infra.codegen)
                / "base"
                / ".mise.toml.j2",
                toolchain,
            ),
        )
        document = u.Tests.toml_payload(rendered)
        settings = u.Tests.toml_mapping(document["settings"])
        tm.that(settings["lockfile"], eq=toolchain.mise_lockfile)
        tm.that(
            settings["provenance_api_failures_fatal"],
            eq=toolchain.mise_provenance_api_failures_fatal,
        )
        tm.that(
            settings["locked_verify_provenance"],
            eq=toolchain.mise_locked_verify_provenance,
        )
        tm.fail("locked" in settings)
        tm.that(
            settings["disable_update_warning"],
            eq=toolchain.mise_disable_update_warning,
        )
        tm.fail("tool_config" in document)

    @staticmethod
    def test_native_http_source_options_survive_the_public_toml_consumer() -> None:
        """Typed backend inputs round-trip without table scope swallowing tools."""
        toolchain = config.Infra.codegen.toolchain
        dependency = toolchain.tools[0]
        source = m.Infra.MiseToolEntry(
            name="source-contract-fixture",
            selector="http:source-contract-fixture",
            version="latest",
            http=m.Infra.MiseHttpToolOptions(
                url="https://example.invalid/source-{{version}}.tar.xz",
                version_list_url="https://example.invalid/releases",
                version_json_path=".[].tag_name",
                version_order="semver",
                checksum_url="https://example.invalid/checksums/{{version}}",
                checksum_expr="body",
                strip_components=1,
                bin_path="bin",
            ),
            depends=(dependency.selector or dependency.name,),
            os=("linux",),
            install_env={"BUILD_INPUT_IDENTITY": "fixture-owned-input"},
            postinstall=m.Infra.MisePostinstallOptions(
                run='printf "%s\\n" "$MISE_TOOL_INSTALL_PATH"',
                when="always",
            ),
            version_probe=dependency.version_probe,
        )
        selected = m.Infra.ToolchainSpec.model_validate(
            toolchain.model_copy(
                update={"tools": (source, *toolchain.tools)},
            ).model_dump(round_trip=True),
        )
        rendered = tm.ok(
            u.Cli.template_render(
                u.Infra.codegen_templates_root(config.Infra.codegen)
                / "base"
                / ".mise.toml.j2",
                selected,
            ),
        )
        document = u.Tests.toml_payload(rendered)
        tools = u.Tests.toml_mapping(document["tools"])
        observed = u.Tests.toml_mapping(tools[source.selector or source.name])
        tm.that(observed["version"], eq=selected.tool_versions[source.name])
        for key, value in (
            tm.not_none(source.http).model_dump(exclude_none=True).items()
        ):
            tm.that(observed[key], eq=value)
        tm.that(observed["depends"], eq=list(source.depends))
        tm.that(observed["os"], eq=list(source.os))
        tm.that(
            u.Tests.toml_mapping(document["vars"])["flext_host_os"],
            eq="{{ os() }}",
        )
        tm.that(observed["install_env"], eq=dict(source.install_env))
        tm.that(
            observed["postinstall"],
            eq=tm.not_none(source.postinstall).model_dump(exclude_none=True),
        )
        tm.that(
            set(tools),
            eq={"python", selected.mise_selector, *selected.tool_keys.values()},
        )

    @u.Tests.fixture()
    def installed_mise_with_excluded_tool(
        self,
        tmp_path: Path,
    ) -> Path:
        """Provision the original release without running the setup lifecycle.

        Returns:
            The isolated checkout with its warmed tool installation.

        """
        return self._installed_pin(
            tmp_path,
            m.Infra.MiseToolEntry(
                name="node",
                version="1.0.0",
                os=("macos",) if sys.platform == "linux" else ("linux",),
                version_probe=config.Infra.codegen.toolchain.tools[0].version_probe,
            ),
        )

    @staticmethod
    def _installed_pin(tmp_path: Path, platform_tool: m.Infra.MiseToolEntry) -> Path:
        """Provision the locked release beside ``platform_tool``, lifecycle unrun.

        Returns:
            The isolated checkout holding the committed repository lock.

        """
        TestsFlextInfraMisePinBootstrap._project(tmp_path, platform_tool=platform_tool)
        (tmp_path / "mise.lock").write_text(
            u.Tests.repo_mise_lock(), encoding=c.DEFAULT_ENCODING
        )
        mise = TestsFlextInfraMisePinBootstrap._warm_mise(tmp_path)
        tm.ok(
            u.Cli.run(
                [
                    str(mise),
                    "install",
                    config.Infra.codegen.toolchain.mise_selector,
                ],
                m.Cli.RunRequest(
                    cwd=tmp_path,
                    env={
                        **TestsFlextInfraMisePinBootstrap.environment(tmp_path),
                        "MISE_LOCKED": "1",
                    },
                ),
            ).map(lambda _: True),
        )
        return tmp_path

    @c.Tests.MARK.slow
    @c.Tests.MARK.parametrize("masked_failure", [False, True])
    def test_lagging_lock_installs_locked_tools_and_reports_the_rest(
        self,
        tmp_path: Path,
        *,
        masked_failure: bool,
    ) -> None:
        """Setup never resolves or locks an unlocked tool, and never fails on it.

        Premise (flext-l4owf): the committed lock lacks a declared host tool.
        Setup must keep the lock bytes, install nothing for that tool, run the
        lifecycle, and name it in one actionable line with no Mise WARN/ERROR.
        With ``masked_failure`` (flext-l4owf review) the reader's install also
        prints a ``mise ERROR`` that names no lockfile gap and has no
        ``failed:`` line: the lagging tool must not mask it, so setup stops
        with Mise's output and never enters the lifecycle.
        """
        self._installed_pin(
            tmp_path,
            m.Infra.MiseToolEntry(
                name="jq",
                version="1.7.1",
                os=(
                    "linux"
                    if sys.platform == "linux"
                    else "macos"
                    if sys.platform == "darwin"
                    else "windows",
                ),
                version_probe=config.Infra.codegen.toolchain.tools[0].version_probe,
            ),
        )
        lagging = (tmp_path / "mise.lock").read_bytes()
        environment = {**self.environment(tmp_path), "MISE_OFFLINE": "1"}
        if masked_failure:
            reader = (
                Path(environment["MISE_DATA_DIR"])
                / config.Infra.codegen.toolchain.mise_bootstrap_binary
            )
            host_mise = reader.resolve()
            reader.unlink()
            reader.write_text(
                '#!/bin/sh\ncase " $* " in *" install --yes "*" jq "*)\n'
                f'  "{host_mise}" "$@"\n'
                "  printf 'mise ERROR postinstall hook exited with status 3\\n' >&2\n"
                "  exit 1 ;;\nesac\n"
                f'exec "{host_mise}" "$@"\n',
                encoding=c.DEFAULT_ENCODING,
            )
            reader.chmod(0o755)

        setup = tm.ok(
            u.Tests.run_isolated_make(["setup"], cwd=tmp_path, env=environment)
        )

        output = setup.stdout + setup.stderr
        if masked_failure:
            tm.fail(u.Cli.process_succeeded(setup.outcome), msg=output)
            tm.that(output, has="postinstall hook exited with status 3")
            tm.that(output, lacks="mise.lock lags")
            tm.fail((tmp_path / "recovered.txt").exists(), msg=output)
            return
        tm.ok(u.Cli.process_succeeded(setup.outcome), msg=output)
        tm.that((tmp_path / "mise.lock").read_bytes(), eq=lagging, msg=output)
        tm.fail((Path(environment["MISE_INSTALLS_DIR"]) / "jq").exists(), msg=output)
        tm.that((tmp_path / "recovered.txt").read_text(), eq="recovered")
        actionable = [line for line in output.splitlines() if "jq@1.7.1" in line]
        tm.that(actionable, length=1, msg=output)
        tm.that(actionable[0], has=["mise.lock", "run make upg"])
        tm.that(output, lacks=["mise WARN", "mise ERROR", "not in the lockfile"])

    OLDER_MISE = "2026.10.3"
    OLDER_MISE_LOCKFILE_VERSION = 3

    @staticmethod
    def _older_reader(tmp_path: Path) -> m.Infra.ToolchainSpec:
        """Place the host's installed older Mise as this tree's pinned reader.

        Returns:
            The declared toolchain pinned to the older release.

        """
        older = TestsFlextInfraMisePinBootstrap.OLDER_MISE
        toolchain = config.Infra.codegen.toolchain.model_copy(
            update={"mise_version": older},
        )
        host_data = Path(
            os.environ.get("MISE_DATA_DIR") or Path.home() / ".local/share/mise"
        )
        source = host_data / "installs" / "mise" / older / "bin" / "mise"
        tm.ok(source.is_file(), msg=f"installed Mise {older} absent: {source}")
        pinned = (
            Path(TestsFlextInfraMisePinBootstrap.environment(tmp_path)["MISE_DATA_DIR"])
            / toolchain.mise_bootstrap_binary
        )
        pinned.parent.mkdir(parents=True)
        shutil.copy2(source, pinned)
        return toolchain

    @staticmethod
    def _seed_lock_provenance(tmp_path: Path) -> None:
        """Warm the confined cache with the host's sigstore TUF trust data.

        Lock-time provenance stays verified; only the trust-root refresh that
        Mise already cached on the host is not fetched again. This is an
        optimisation only: without a host cache it seeds nothing and Mise
        fetches the trust data itself.
        """
        host_cache = Path(
            os.environ.get("MISE_CACHE_DIR") or Path.home() / ".cache/mise"
        )
        source = host_cache / "lock-provenance"
        cache = TestsFlextInfraMisePinBootstrap.environment(tmp_path)["MISE_CACHE_DIR"]
        if source.is_dir():
            shutil.copytree(source, Path(cache) / "lock-provenance")

    @c.Tests.MARK.slow
    @c.Tests.MARK.remote
    def test_setup_stops_on_a_lock_the_pinned_reader_cannot_read(
        self, tmp_path: Path
    ) -> None:
        """A lockfile_version newer than the pinned reader is never a lag.

        Premise (flext-l4owf): a newer Mise wrote a version-5 lock; the pinned
        older reader reports every tool "not in the lockfile". Setup must stop
        with one actionable line, install nothing and keep the lock bytes.
        """
        older = self.OLDER_MISE
        self._project(tmp_path, mise_version=older)
        self._older_reader(tmp_path)
        bootstrap = tmp_path / "home" / ".local" / "bin"
        bootstrap.mkdir(parents=True)
        shutil.copy2(tm.not_none(shutil.which("mise")), bootstrap / "mise")
        selector = config.Infra.codegen.toolchain.mise_selector
        # The acquisition Mise reads version 5 and finds the reader installed.
        (tmp_path / "mise.lock").write_text(
            f'lockfile_version = 5\n\n[[tools."{selector}"]]\n'
            f'version = "{older}"\nbackend = "{selector}"\n'
            f'specifiers = ["{older}"]\n\n'
            f'[tools."{selector}"."platforms.linux-x64"]\n'
            f'checksum = "sha256:{"0" * 64}"\n'
            f'url = "https://github.com/jdx/mise/releases/download/v{older}/'
            f'mise-v{older}-linux-x64.tar.zst"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        unreadable = (tmp_path / "mise.lock").read_bytes()
        environment = {**self.environment(tmp_path), "MISE_OFFLINE": "1"}
        installs = Path(environment["MISE_INSTALLS_DIR"])
        # Mise refreshes its alias symlinks; a real install adds a directory.
        before = sorted(p for p in installs.rglob("*") if not p.is_symlink())

        setup = tm.ok(
            u.Tests.run_isolated_make(["setup"], cwd=tmp_path, env=environment)
        )

        output = setup.stdout + setup.stderr
        tm.fail(u.Cli.process_succeeded(setup.outcome), msg=output)
        actionable = [
            line for line in output.splitlines() if "cannot read mise.lock" in line
        ]
        tm.that(actionable, length=1, msg=output)
        tm.that(actionable[0], has=["unsupported lockfile version 5", "run make upg"])
        tm.that(output, lacks=["mise.lock lags", "not in the lockfile"])
        tm.that((tmp_path / "mise.lock").read_bytes(), eq=unreadable)
        tm.that(sorted(p for p in installs.rglob("*") if not p.is_symlink()), eq=before)
        tm.fail((tmp_path / "recovered.txt").exists(), msg=output)

    @c.Tests.MARK.remote
    @c.Tests.MARK.parametrize("unreadable_lock", [False, True])
    def test_upgrade_relocks_with_the_pinned_reader(
        self, tmp_path: Path, *, unreadable_lock: bool
    ) -> None:
        """Upgrade writes a lock the pinned reader reads, never the host's format.

        Premise (flext-l4owf): the host Mise on PATH is newer than the pin and
        writes ``lockfile_version = 5``; the pinned older reader supports 3.
        A version-5 lock already committed is regenerated from scratch by the
        pinned reader, so ``make upg`` is never the dead end setup points to.
        Both Mise releases and the provenance trust data are seeded from the
        host; only the running host's lock platform is queried from the registry.
        """
        u.Tests.initialize_git_repo(tmp_path)
        (tmp_path / "home").mkdir()
        toolchain = self._older_reader(tmp_path)
        self._seed_lock_provenance(tmp_path)
        bootstrap = tmp_path / "home" / ".local" / "bin"
        bootstrap.mkdir(parents=True)
        shutil.copy2(tm.not_none(shutil.which("mise")), bootstrap / "mise")
        lock_platform = tm.ok(FlextInfraCodegenMiseToolchainProof.current_platform())
        (tmp_path / c.Infra.MISE_TOML_FILENAME).write_text(
            f'[settings]\nlockfile_platforms = ["{lock_platform}"]\n'
            f'[tools]\n"{toolchain.mise_selector}" = "{self.OLDER_MISE}"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        if unreadable_lock:
            (tmp_path / c.Infra.MISE_LOCK_FILENAME).write_text(
                f'lockfile_version = 5\n\n[[tools."{toolchain.mise_selector}"]]\n'
                f'version = "{self.OLDER_MISE}"\n'
                f'backend = "{toolchain.mise_selector}"\n',
                encoding=c.DEFAULT_ENCODING,
            )
        template_root = u.Infra.codegen_templates_root(config.Infra.codegen)
        shutil.copyfile(
            template_root / "base" / "tool_bootstrap_recipe.j2",
            tmp_path / "tool_bootstrap_recipe.j2",
        )
        template = tmp_path / "writer.j2"
        template.write_text(
            '{% from "tool_bootstrap_recipe.j2" import mise_acquisition, '
            "mise_declared_reader, mise_lock_changed, mise_staging_cleanup %}"
            "PROJECT_ROOT := $(CURDIR)\n"
            "BOOTSTRAP_MISE := $(HOME)/.local/bin/mise\n"
            f"export MISE_TRUSTED_CONFIG_PATHS := $(PROJECT_ROOT)/"
            f"{c.Infra.MISE_TOML_FILENAME}\n"
            "upg:\n"
            "\t+@set -eu; \\\n"
            "\tbootstrap_status=0; mise_stage=; \\\n"
            "\ttrap 'bootstrap_status=$$?; trap - EXIT; \\\n"
            "\t\t{{ mise_staging_cleanup() }} \\\n"
            '\t\texit "$${bootstrap_status}"\' EXIT; \\\n'
            '\t{{ mise_acquisition("$(PROJECT_ROOT)", toolchain) }} \\\n'
            '\t{{ mise_declared_reader("$(PROJECT_ROOT)", toolchain) }}\n'
            "\t{{ mise_lock_changed('$$mise_reader', "
            "'\"$(PROJECT_ROOT)\"', install_tools, "
            f"'{c.Infra.MISE_TOML_FILENAME}') }}}}\n",
            encoding="utf-8",
        )
        (tmp_path / "Makefile").write_text(
            tm.ok(
                u.Cli.template_render(
                    template,
                    TestsFlextInfraMisePinBootstrap.WriterRenderContext(
                        toolchain=toolchain,
                        install_tools=(toolchain.mise_selector,),
                    ),
                ),
            ),
            encoding="utf-8",
        )

        upg = tm.ok(
            u.Tests.run_isolated_make(
                ["upg"], cwd=tmp_path, env=self.environment(tmp_path)
            )
        )

        output = upg.stdout + upg.stderr
        tm.ok(u.Cli.process_succeeded(upg.outcome), msg=output)
        lock = (tmp_path / c.Infra.MISE_LOCK_FILENAME).read_text(
            encoding=c.DEFAULT_ENCODING
        )
        versions = [
            int(line.split("=", 1)[1])
            for line in lock.splitlines()
            if line.startswith("lockfile_version")
        ]
        tm.that(versions, length=1, msg=lock)
        tm.that(versions[0] <= self.OLDER_MISE_LOCKFILE_VERSION, eq=True, msg=lock)

    @c.Tests.MARK.slow
    def test_setup_provisions_the_pinned_release_and_runs_it(
        self,
        installed_mise_with_excluded_tool: Path,
    ) -> None:
        """The committed lock governs the release executing the lifecycle."""
        tmp_path = installed_mise_with_excluded_tool
        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["setup"], cwd=tmp_path, env=self.environment(tmp_path)
            )
        )
        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        tm.that((tmp_path / "recovered.txt").read_text(), eq="recovered")
        pin = u.Tests.pinned_mise_version(
            (tmp_path / "mise.lock").read_text(encoding=c.DEFAULT_ENCODING),
            config.Infra.codegen.toolchain.mise_selector,
        )
        tm.that(
            (tmp_path / "runtime-mise-version.txt").read_text().split()[0],
            eq=pin,
        )

    @c.Tests.MARK.slow
    def test_setup_trusts_the_checkout_for_the_pinned_reader(
        self,
        installed_mise_with_excluded_tool: Path,
    ) -> None:
        """Only the pinned reader writes trust; the acquisition Mise never does.

        Premise (flext-s2ugf.2.5, 2026-12-03): acquisition Mise 2026.12 replaces
        the pinned 2026.11.11 reader's trust entry whenever it trusts, so every
        setup un-trusted the checkout for .envrc and Make. The acquisition
        stand-in refuses ``trust`` and receives no trusted path from the test:
        setup must hand it MISE_TRUSTED_CONFIG_PATHS itself.
        """
        tmp_path = installed_mise_with_excluded_tool
        environment = self.environment(tmp_path)
        bootstrap = tmp_path / "home" / ".local" / "bin" / "mise"
        acquired = bootstrap.with_name("mise-acquired")
        bootstrap.rename(acquired)
        tm.ok(
            u.Cli.run(
                [str(acquired), "trust", "--untrust", str(tmp_path / ".mise.toml")],
                m.Cli.RunRequest(env=environment),
            ).map(lambda _: True),
        )
        bootstrap.write_text(
            '#!/bin/sh\nfor argument in "$@"; do\n'
            '  [ "$argument" = trust ] && exit 97\ndone\n'
            f'exec "{acquired}" "$@"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        bootstrap.chmod(0o755)

        setup = tm.ok(
            u.Tests.run_isolated_make(["setup"], cwd=tmp_path, env=environment)
        )

        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        reader = (tmp_path / "runtime-mise-path.txt").read_text().strip()
        shown = tm.ok(
            u.Cli.run(
                [reader, "trust", "--show"],
                m.Cli.RunRequest(check=False, cwd=tmp_path, env=environment),
            ),
        )
        tm.that(shown.stdout, has=": trusted")

    @c.Tests.MARK.slow
    def test_fresh_setup_provisions_before_the_native_workspace_reader(
        self,
        tmp_path: Path,
    ) -> None:
        """A fresh runner's setup rerun reaches provisioning, not the reader.

        Premise (aihub-0p2ee, ai-hub CI run 44970827653): the acquired Mise is
        present but the declared tools are not installed yet, and the
        _setup_provision rerun ran the native workspace reader first ("mise
        is not a mise bin", "Cannot resolve the physical workspace"). The
        acquired executable is the self pin's own install
        (toolchain.mise_bootstrap_binary), so Mise reports that pin installed;
        offline Mise stops the locked tool install at its first download.
        """
        root, _ = u.Tests.render_make_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        bootstrap_mise = (
            Path(self.environment(tmp_path)["MISE_DATA_DIR"])
            / config.Infra.codegen.toolchain.mise_bootstrap_binary
        )
        bootstrap_mise.parent.mkdir(parents=True)
        bootstrap_mise.symlink_to(tm.not_none(shutil.which("mise")))
        environment = {
            **self.environment(tmp_path),
            "PATH": str(u.Tests.system_path_without_mise(tmp_path)),
            config.Infra.codegen.make.ci.variable: config.Infra.codegen.make.ci.value,
            "MISE_OFFLINE": "1",
        }

        setup = tm.ok(u.Tests.run_isolated_make(["setup"], cwd=root, env=environment))

        output = setup.stdout + setup.stderr
        tm.that(output, lacks="Cannot resolve the physical workspace")
        failure = [
            line for line in output.splitlines() if "Failed to install tools: " in line
        ]
        tm.that(failure, length=1, msg=output)
        # The self pin is already installed; only the declared tools fail.
        tm.that(
            failure[0], lacks=config.Infra.codegen.toolchain.mise_selector, msg=output
        )
        tm.that(output, has="offline mode is enabled")

    @c.Tests.MARK.parametrize(
        ("pin", "acquires"),
        [("installed", False), ("2000.1.1", False), ("9999.1.1", True)],
    )
    def test_acquisition_raises_an_older_installed_mise_to_the_pin(
        self,
        tmp_path: Path,
        pin: str,
        *,
        acquires: bool,
    ) -> None:
        """An installed acquisition Mise older than the pin is re-acquired.

        Only absence or an older release runs the installer; a
        release at or above the pin is kept. The installer download is routed
        to a closed local port, so re-acquisition fails loudly at curl instead
        of reaching the network.
        """
        host_mise = Path(tm.not_none(shutil.which("mise"))).resolve()
        bin_dir = tmp_path / "home" / ".local" / "bin"
        bin_dir.mkdir(parents=True)
        (bin_dir / "mise").symlink_to(host_mise)
        installed = tm.ok(
            u.Cli.run(
                [str(host_mise), "--version"],
                m.Cli.RunRequest(check=False, env=self.environment(tmp_path)),
            ),
        ).stdout.split()[0]
        toolchain = config.Infra.codegen.toolchain.model_copy(
            update={"mise_version": installed if pin == "installed" else pin},
        )
        shutil.copyfile(
            u.Infra.codegen_templates_root(config.Infra.codegen)
            / "base"
            / "tool_bootstrap_recipe.j2",
            tmp_path / "tool_bootstrap_recipe.j2",
        )
        template = tmp_path / "acquisition.j2"
        template.write_text(
            '{% from "tool_bootstrap_recipe.j2" import mise_acquisition, '
            "mise_staging_cleanup %}"
            "BOOTSTRAP_MISE := $(HOME)/.local/bin/mise\n"
            "PROJECT_ROOT := $(CURDIR)\n"
            "setup:\n"
            "\t+@set -eu; \\\n"
            "\tbootstrap_status=0; mise_stage=; \\\n"
            "\ttrap 'bootstrap_status=$$?; trap - EXIT; \\\n"
            "\t\t{{ mise_staging_cleanup() }} \\\n"
            '\t\texit "$${bootstrap_status}"\' EXIT; \\\n'
            '\t{{ mise_acquisition("$(PROJECT_ROOT)", toolchain) }}\n',
            encoding="utf-8",
        )
        (tmp_path / "Makefile").write_text(
            tm.ok(
                u.Cli.template_render(
                    template,
                    TestsFlextInfraMisePinBootstrap.WriterRenderContext(
                        toolchain=toolchain,
                        install_tools=(),
                    ),
                ),
            ),
            encoding="utf-8",
        )
        (tmp_path / c.Infra.MISE_TOML_FILENAME).write_text(
            "[tools]\n", encoding="utf-8"
        )

        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=tmp_path,
                env={
                    **self.environment(tmp_path),
                    "https_proxy": "http://127.0.0.1:9",
                    "HTTPS_PROXY": "http://127.0.0.1:9",
                },
            ),
        )

        output = setup.stdout + setup.stderr
        tm.that(u.Cli.process_succeeded(setup.outcome), eq=not acquires, msg=output)
        tm.that("curl:" in output, eq=acquires, msg=output)
        tm.that((bin_dir / "mise").resolve(), eq=host_mise)

    @c.Tests.MARK.slow
    def test_lock_stage_rewrites_a_foreign_entry_to_the_declared_spec(
        self,
        tmp_path: Path,
    ) -> None:
        """The declared release writes the tool under the declared lock key.

        The rewrite locks the tool through ``mise lock --bump``, the newly
        declared tool path, which records no checksum by itself; the locked
        install requires it, so upg must leave the entry checksummed.
        """
        self._writer_project(tmp_path)
        lock_path = tmp_path / c.Infra.MISE_LOCK_FILENAME
        foreign = u.Tests.toml_mapping(
            u.Tests.toml_list(
                u.Tests.toml_mapping(
                    u.Tests.toml_payload(
                        lock_path.read_text(encoding=c.DEFAULT_ENCODING)
                    )["tools"]
                )["direnv"]
            )[0]
        )
        host_key = c.Infra.MISE_LOCK_PLATFORM_KEY.format(
            platform=tm.ok(FlextInfraCodegenMiseToolchainProof.current_platform())
        )
        checksummed = {
            key
            for key, value in foreign.items()
            if key == host_key and "checksum" in u.Tests.toml_mapping(value)
        }
        tm.that(checksummed, empty=False)
        upgrade = tm.ok(
            u.Tests.run_isolated_make(
                ["upg"], cwd=tmp_path, env=self.environment(tmp_path)
            )
        )
        tm.that(
            u.Cli.process_succeeded(upgrade.outcome),
            eq=True,
            msg=upgrade.stdout + upgrade.stderr,
        )
        tools = u.Tests.toml_mapping(
            u.Tests.toml_payload(lock_path.read_text(encoding=c.DEFAULT_ENCODING))[
                "tools"
            ]
        )
        selector = config.Infra.codegen.toolchain.tool_keys["direnv"]
        tm.ok(selector in tools)
        entries = u.Tests.toml_list(tools[selector])
        entry = u.Tests.toml_mapping(entries[0])
        tm.that(entry["version"], is_=str)
        tm.that(entry["specifiers"], eq=["latest"])
        for platform in checksummed:
            tm.that(u.Tests.toml_mapping(entry[platform]), has="checksum")

    @c.Tests.MARK.slow
    def test_lock_stage_fills_the_checksum_of_a_current_version(
        self,
        tmp_path: Path,
    ) -> None:
        """A current version locked without its checksum gets one.

        The aqua ``tamasfe/taplo`` entry keeps its version but lacks its
        checksums: the JSON preview prints ``[]`` for it, and the locked install
        refuses it, so upg's plain ``mise lock`` must fill the checksum.
        """
        self._writer_project(tmp_path, "taplo")
        upgrade = tm.ok(
            u.Tests.run_isolated_make(
                ["upg"], cwd=tmp_path, env=self.environment(tmp_path)
            )
        )
        tm.that(
            u.Cli.process_succeeded(upgrade.outcome),
            eq=True,
            msg=upgrade.stdout + upgrade.stderr,
        )
        selector = config.Infra.codegen.toolchain.tool_keys["taplo"]
        entry = u.Tests.toml_mapping(
            u.Tests.toml_list(
                u.Tests.toml_mapping(
                    u.Tests.toml_payload(
                        (tmp_path / c.Infra.MISE_LOCK_FILENAME).read_text(
                            encoding=c.DEFAULT_ENCODING
                        )
                    )["tools"]
                )[selector]
            )[0]
        )
        host_key = c.Infra.MISE_LOCK_PLATFORM_KEY.format(
            platform=tm.ok(FlextInfraCodegenMiseToolchainProof.current_platform())
        )
        tm.that(u.Tests.toml_mapping(entry[host_key]), has="checksum")

    def test_lock_stage_skips_tools_the_checkout_does_not_declare(
        self,
        tmp_path: Path,
    ) -> None:
        """A tool only another checkout declares is never previewed or locked."""
        undeclared = "kubectl"
        self._writer_project(tmp_path, extra_tools=(undeclared,))
        upgrade = tm.ok(
            u.Tests.run_isolated_make(
                ["upg"], cwd=tmp_path, env=self.environment(tmp_path)
            )
        )
        tm.that(
            u.Cli.process_succeeded(upgrade.outcome),
            eq=True,
            msg=upgrade.stdout + upgrade.stderr,
        )
        tools = u.Tests.toml_mapping(
            u.Tests.toml_payload(
                (tmp_path / "mise.lock").read_text(encoding=c.DEFAULT_ENCODING)
            )["tools"]
        )
        tm.that(undeclared in tools, eq=False)

    @staticmethod
    def _writer_project(
        tmp_path: Path,
        tool: str = "direnv",
        extra_tools: tuple[str, ...] = (),
    ) -> None:
        """Render only the upgrade lock stage over a committed tree.

        ``direnv`` keeps its lock entry under a foreign key; any other tool
        keeps its current version without checksums. ``extra_tools`` reach
        the stage without being declared by the checkout.
        """
        u.Tests.initialize_git_repo(tmp_path)
        toolchain = config.Infra.codegen.toolchain
        TestsFlextInfraMisePinBootstrap._warm_mise(tmp_path)
        selector = toolchain.tool_keys[tool]
        # Only the self entry and the tool under test are declared, so the
        # stage locks one tool instead of the whole toolchain over the network.
        declared = (toolchain.mise_selector, selector)
        host = tm.ok(FlextInfraCodegenMiseToolchainProof.current_platform())
        in_tools = False
        kept: list[str] = []
        for source in (
            (Path(__file__).resolve().parents[3] / c.Infra.MISE_TOML_FILENAME)
            .read_text(encoding=c.DEFAULT_ENCODING)
            .splitlines(keepends=True)
        ):
            line = (
                f'lockfile_platforms = ["{host}"]\n'
                if source.startswith("lockfile_platforms")
                else source
            )
            if line.startswith("["):
                in_tools = line.strip() == "[tools]"
            key = line.split("=", 1)[0].strip().strip('"')
            if (
                in_tools
                and "=" in line
                and not line.startswith("#")
                and key not in declared
            ):
                continue
            kept.append(line)
        (tmp_path / c.Infra.MISE_TOML_FILENAME).write_text(
            "".join(kept), encoding=c.DEFAULT_ENCODING
        )
        # The lock holds exactly the declared tools, so no prune hides the case
        # under test and no undeclared entry costs work.
        heads = (
            f'[[tools."{selector}"]]',
            f'[tools."{selector}".',
            f"[[tools.{selector}]]",
            f"[tools.{selector}.",
        )
        owned = tuple(
            head
            for key in declared
            for head in (
                f'[[tools."{key}"]]',
                f'[tools."{key}".',
                f"[[tools.{key}]]",
                f"[tools.{key}.",
            )
        )
        section = "header"
        remaining: list[str] = []
        for line in u.Tests.repo_mise_lock().splitlines(keepends=True):
            if line.startswith(("[tools", "[[tools")):
                section = (
                    "tool"
                    if line.startswith(heads)
                    else "kept"
                    if line.startswith(owned)
                    else "dropped"
                )
            # Any tool but direnv keeps its version without its checksums.
            if section == "dropped" or (
                tool != "direnv"
                and section == "tool"
                and line.startswith("checksum = ")
            ):
                continue
            remaining.append(line)
        lock = "".join(remaining)
        if tool == "direnv":
            lock = lock.replace(f'[[tools."{selector}"]]', "[[tools.direnv]]").replace(
                f'[tools."{selector}".', "[tools.direnv."
            )
        (tmp_path / c.Infra.MISE_LOCK_FILENAME).write_text(
            lock, encoding=c.DEFAULT_ENCODING
        )
        template_root = u.Infra.codegen_templates_root(config.Infra.codegen)
        shutil.copyfile(
            template_root / "base" / "tool_bootstrap_recipe.j2",
            tmp_path / "tool_bootstrap_recipe.j2",
        )
        template = tmp_path / "writer.j2"
        template.write_text(
            '{% from "tool_bootstrap_recipe.j2" import mise_acquisition, '
            "mise_declared_reader, mise_lock_changed, mise_staging_cleanup %}"
            "PROJECT_ROOT := $(CURDIR)\n"
            "BOOTSTRAP_MISE := $(HOME)/.local/bin/mise\n"
            "upg:\n"
            "\t+@set -eu; \\\n"
            "\tbootstrap_status=0; mise_stage=; \\\n"
            "\ttrap 'bootstrap_status=$$?; trap - EXIT; \\\n"
            "\t\t{{ mise_staging_cleanup() }} \\\n"
            '\t\texit "$${bootstrap_status}"\' EXIT; \\\n'
            '\t{{ mise_acquisition("$(PROJECT_ROOT)", toolchain) }} \\\n'
            '\t{{ mise_declared_reader("$(PROJECT_ROOT)", toolchain) }}\n'
            "\t{{ mise_lock_changed('$$mise_reader', "
            "'\"$(PROJECT_ROOT)\"', install_tools, "
            f"'{c.Infra.MISE_TOML_FILENAME}') }}}}\n",
            encoding="utf-8",
        )
        recipe = tm.ok(
            u.Cli.template_render(
                template,
                TestsFlextInfraMisePinBootstrap.WriterRenderContext(
                    toolchain=toolchain,
                    install_tools=(*declared, *extra_tools),
                ),
            ),
        )
        (tmp_path / "Makefile").write_text(recipe, encoding="utf-8")
        tm.ok(
            u.Cli.run(
                ["mise", "trust", str(tmp_path / c.Infra.MISE_TOML_FILENAME)],
                m.Cli.RunRequest(
                    env=TestsFlextInfraMisePinBootstrap.environment(tmp_path)
                ),
            ).map(lambda _: True),
        )

    @c.Tests.MARK.slow
    def test_locked_setup_runs_without_host_mise_from_cold_and_warm_cache(
        self,
        tmp_path: Path,
    ) -> None:
        """A real pinned release bootstraps both cache states without host Mise.

        Cold means an empty Mise data directory and no Mise on PATH. The host's
        genuine pinned release is offered read-only through native
        ``MISE_SHARED_INSTALL_DIRS`` and the acquisition binary is the host's,
        so neither the installer nor the release is downloaded.
        """
        self._project(tmp_path)
        selector = config.Infra.codegen.toolchain.mise_selector
        lock = u.Tests.repo_mise_lock()
        lock_path = tmp_path / "mise.lock"
        lock_path.write_text(lock, encoding=c.DEFAULT_ENCODING)
        pin = u.Tests.pinned_mise_version(lock, selector)
        host_mise = Path(tm.not_none(shutil.which("mise"))).resolve()
        acquisition = tmp_path / "home" / ".local" / "bin"
        acquisition.mkdir(parents=True)
        shutil.copy2(host_mise, acquisition / "mise")
        host_release = Path(
            tm.ok(
                u.Cli.run(
                    ["mise", "where", f"{selector}@{pin}"], m.Cli.RunRequest()
                ).map(
                    lambda output: output.stdout.strip(),
                ),
            ),
        )
        shared = tmp_path / "shared-installs"
        backend = shared / selector.replace(":", "-").replace("/", "-")
        shutil.copytree(host_release, backend / pin, symlinks=True)
        environment = {
            **self.environment(tmp_path),
            "PATH": str(u.Tests.system_path_without_mise(tmp_path)),
            "MISE_SHARED_INSTALL_DIRS": str(shared),
        }
        tm.fail((tmp_path / "data/mise/installs").exists())
        cold = tm.ok(
            u.Tests.run_isolated_make(["setup"], cwd=tmp_path, env=environment)
        )
        tm.that(
            u.Cli.process_succeeded(cold.outcome),
            eq=True,
            msg=cold.stdout + cold.stderr,
        )
        executable = Path((tmp_path / "runtime-mise-path.txt").read_text().strip())
        tm.ok(executable.is_relative_to(tmp_path))
        before = tm.ok(u.Cli.atomic_read_binary_file_state(executable, required=True))

        warm = tm.ok(
            u.Tests.run_isolated_make(["setup"], cwd=tmp_path, env=environment)
        )

        tm.that(
            u.Cli.process_succeeded(warm.outcome),
            eq=True,
            msg=warm.stdout + warm.stderr,
        )
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(executable, required=True)),
            eq=before,
        )
        tm.that(
            (tmp_path / "runtime-mise-version.txt").read_text().split()[0],
            eq=pin,
        )
        tm.that(lock_path.read_text(encoding=c.DEFAULT_ENCODING), eq=lock)
        tm.that((tmp_path / "recovered.txt").read_text(), eq="recovered")
        for run in (cold, warm):
            tm.that(
                run.stdout + run.stderr,
                lacks=["mise WARN", "mise ERROR"],
                msg=run.stdout + run.stderr,
            )

    @c.Tests.MARK.slow
    def test_hosted_setup_publishes_the_installed_tool_directories(
        self,
        tmp_path: Path,
    ) -> None:
        """Later hosted steps run the declared tools from any working directory.

        Premise (flext-cli CI run 42473521346): setup published its shim farm,
        and a shim resolves its version from the caller's working directory,
        so a formatter run in a test's temporary directory failed with
        "No version is set for shim: taplo".
        """
        self._project(tmp_path)
        self._warm_mise(tmp_path)
        lock = u.Tests.repo_mise_lock()
        (tmp_path / "mise.lock").write_text(lock, encoding=c.DEFAULT_ENCODING)
        github_path = tmp_path / "github-path.txt"
        github_path.touch()
        environment = {
            **self.environment(tmp_path),
            "PATH": str(u.Tests.system_path_without_mise(tmp_path)),
            "GITHUB_PATH": str(github_path),
            "MISE_OFFLINE": "1",
        }

        setup = tm.ok(
            u.Tests.run_isolated_make(["setup"], cwd=tmp_path, env=environment)
        )

        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        published = github_path.read_text(encoding=c.DEFAULT_ENCODING).splitlines()
        installs = tmp_path / "data/mise/installs"
        tm.that(published, empty=False)
        tm.ok(all(Path(entry).is_relative_to(installs) for entry in published))
        mise = shutil.which("mise", path=os.pathsep.join(published))
        tm.that(mise, none=False)
        outside = tmp_path / "outside"
        outside.mkdir()
        version = tm.ok(
            u.Cli.run(
                [str(mise), "--version"], m.Cli.RunRequest(cwd=outside, env=environment)
            ).map(lambda output: output.stdout.strip()),
        )
        tm.that(
            version.split()[0],
            eq=u.Tests.pinned_mise_version(
                lock, config.Infra.codegen.toolchain.mise_selector
            ),
        )

    @u.Tests.fixture()
    def replaced_mise_release(
        self,
        tmp_path: Path,
    ) -> tuple[Path, Path, bytes, str]:
        """Exchange two genuine Mise releases before measuring repair.

        Returns:
            The checkout, executable path, original bytes and locked version.

        """
        current = tmp_path / "current"
        current.mkdir()
        self._project(current)
        selector = config.Infra.codegen.toolchain.mise_selector
        lock = u.Tests.repo_mise_lock()
        (current / "mise.lock").write_text(lock, encoding=c.DEFAULT_ENCODING)
        pin = u.Tests.pinned_mise_version(lock, selector)
        environment = self.environment(current)
        installed = tm.ok(
            u.Tests.run_isolated_make(["setup"], cwd=current, env=environment),
        )
        tm.that(
            u.Cli.process_succeeded(installed.outcome),
            eq=True,
            msg=installed.stdout + installed.stderr,
        )
        current_executable = Path(
            (current / "runtime-mise-path.txt").read_text().strip(),
        )
        current_bytes = current_executable.read_bytes()
        # Another genuine release, provisioned natively beside the pin, replaces
        # the pinned executable: only the lock may decide what runs next.
        other = tmp_path / "other-release"
        other.mkdir()
        available = tm.ok(
            u.Cli.run(
                ["mise", "ls-remote", selector, pin.partition(".")[0]],
                m.Cli.RunRequest(cwd=current, env=environment),
            ).map(lambda output: output.stdout.strip()),
        )
        older = str(
            max(
                version
                for item in available.splitlines()
                if (version := Version(item.removeprefix("v"))) < Version(pin)
                and not version.is_prerelease
                and not version.is_devrelease
            ),
        )
        tm.ok(
            u.Cli.run(
                ["mise", "install", f"{selector}@{older}"],
                m.Cli.RunRequest(cwd=other, env=environment),
            ).map(lambda _: True),
        )
        replacement = tm.ok(
            u.Cli.run(
                ["mise", "where", f"{selector}@{older}"],
                m.Cli.RunRequest(cwd=other, env=environment),
            ).map(lambda output: output.stdout.strip()),
        ).strip()
        shutil.copyfile(Path(replacement, "bin", "mise"), current_executable)
        observed = tm.ok(
            u.Cli.run(
                [str(current_executable), "--version"],
                m.Cli.RunRequest(cwd=current, env=environment),
            ).map(lambda output: output.stdout.strip()),
        )
        tm.that(observed.split()[0], eq=older)
        return current, current_executable, current_bytes, pin

    @c.Tests.MARK.slow
    @c.Tests.MARK.remote
    def test_wrong_real_cached_release_is_replaced_before_lifecycle(
        self,
        replaced_mise_release: tuple[Path, Path, bytes, str],
    ) -> None:
        """A genuine release replacing the pinned install is repaired from the lock."""
        current, current_executable, current_bytes, pin = replaced_mise_release
        lock = u.Tests.repo_mise_lock()
        recovered = tm.ok(
            u.Tests.run_isolated_make(
                ["setup"],
                cwd=current,
                env={
                    **self.environment(current),
                    "PATH": str(u.Tests.system_path_without_mise(current)),
                },
            ),
        )

        tm.that(
            u.Cli.process_succeeded(recovered.outcome),
            eq=True,
            msg=recovered.stdout + recovered.stderr,
        )
        tm.that(current_executable.read_bytes(), eq=current_bytes)
        tm.that(
            (current / "runtime-mise-version.txt").read_text().split()[0],
            eq=pin,
        )
        tm.that((current / "mise.lock").read_text(encoding=c.DEFAULT_ENCODING), eq=lock)


class TestsFlextInfraLockedGitMirrors:
    """Locked Git sources resolve from the locally provisioned mirrors."""

    @u.Tests.fixture()
    @staticmethod
    def provisioned_git_mirrors(
        tmp_path: Path,
    ) -> tuple[tuple[str, str, str], ...]:
        """Prepare native repositories containing the actual locked commits.

        Returns:
            The locked sources installed in the mirrors.

        """
        project = Path(__file__).resolve().parents[3]
        sources = u.Tests.locked_git_sources(project)
        mirrored = u.Tests.build_git_mirrors(project, tmp_path, sources)
        tm.that(len(mirrored), eq=len(sources))
        return sources

    @staticmethod
    def test_git_mirrors_use_native_uv_cache(
        tmp_path: Path,
        provisioned_git_mirrors: tuple[tuple[str, str, str], ...],
    ) -> None:
        """Read each locked Git commit back from the locally provisioned mirror."""
        for url, revision, commit in provisioned_git_mirrors:
            parsed = urlsplit(url)
            mirror = tmp_path / parsed.netloc / parsed.path.lstrip("/")
            resolved = tm.ok(
                u.Cli.run(
                    ["git", "rev-parse", f"refs/heads/{revision}"],
                    m.Cli.RunRequest(cwd=mirror),
                ).map(lambda output: output.stdout.strip()),
            ).strip()
            tm.that(resolved, eq=commit)


class TestsFlextInfraMiseAcquisitionPublication:
    """Acquisition publishes the installed Mise with one rename."""

    FAKE_CURL = r"""#!/bin/sh
while [ "$#" -gt 0 ]; do
  if [ "$1" = -o ]; then output="$2"; shift; fi
  shift
done
cat > "$output" <<'INSTALLER'
#!/bin/sh
printf '#!/bin/sh\necho 9999.1.1\n' > "$MISE_INSTALL_PATH"
chmod +x "$MISE_INSTALL_PATH"
INSTALLER
"""

    @c.Tests.MARK.parametrize("home_name", ["home", "home with spaces"])
    def test_acquisition_publishes_the_staged_binary(
        self, tmp_path: Path, home_name: str
    ) -> None:
        """The installer writes into a stage and the binary is renamed into place.

        Premise (flext-s2ugf.2.5): the upstream installer deletes its target
        before writing it, so concurrent verbs found ~/.local/bin/mise missing.
        A controlled installer (no network) writes only to MISE_INSTALL_PATH.
        A home containing spaces stays one path (cubic, flext#787).
        """
        home = tmp_path / home_name
        bin_dir = home / ".local" / "bin"
        tools = tmp_path / "tools"
        tools.mkdir()
        curl = tools / "curl"
        curl.write_text(self.FAKE_CURL, encoding=c.DEFAULT_ENCODING)
        curl.chmod(0o755)
        toolchain = config.Infra.codegen.toolchain.model_copy(
            update={"mise_version": "9999.1.1"},
        )
        shutil.copyfile(
            u.Infra.codegen_templates_root(config.Infra.codegen)
            / "base"
            / "tool_bootstrap_recipe.j2",
            tmp_path / "tool_bootstrap_recipe.j2",
        )
        template = tmp_path / "acquisition.j2"
        template.write_text(
            '{% from "tool_bootstrap_recipe.j2" import mise_acquisition, '
            "mise_staging_cleanup %}"
            "BOOTSTRAP_MISE := $(HOME)/.local/bin/mise\n"
            "PROJECT_ROOT := $(CURDIR)\n"
            "setup:\n"
            "\t+@set -eu; \\\n"
            "\tbootstrap_status=0; mise_stage=; \\\n"
            "\ttrap 'bootstrap_status=$$?; trap - EXIT; \\\n"
            "\t\t{{ mise_staging_cleanup() }} \\\n"
            '\t\texit "$${bootstrap_status}"\' EXIT; \\\n'
            '\t{{ mise_acquisition("$(PROJECT_ROOT)", toolchain) }}\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (tmp_path / "Makefile").write_text(
            tm.ok(
                u.Cli.template_render(
                    template,
                    TestsFlextInfraMisePinBootstrap.WriterRenderContext(
                        toolchain=toolchain,
                        install_tools=(),
                    ),
                ),
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        environment = {
            **TestsFlextInfraMisePinBootstrap.environment(tmp_path),
            "HOME": str(home),
            "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}",
        }

        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"], cwd=tmp_path, env=environment
            ),
        )

        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        published = bin_dir / "mise"
        tm.that(published.is_file(), eq=True)
        tm.that(published.is_symlink(), eq=False)
        tm.that(published.read_text(encoding=c.DEFAULT_ENCODING), has="9999.1.1")
        tm.that(sorted(entry.name for entry in bin_dir.iterdir()), eq=["mise"])

    @staticmethod
    @c.Tests.MARK.parametrize("data_name", ["data", "data with spaces"])
    def test_install_tags_the_shims_parent_as_one_path(
        tmp_path: Path, data_name: str
    ) -> None:
        """The shims parent receives CACHEDIR.TAG even when its path has spaces.

        Make's ``$(dir ...)`` splits on whitespace (cubic, flext#787); the
        parent comes from a quoted shell dirname instead.
        """
        shutil.copyfile(
            u.Infra.codegen_templates_root(config.Infra.codegen)
            / "base"
            / "tool_bootstrap_recipe.j2",
            tmp_path / "tool_bootstrap_recipe.j2",
        )
        template = tmp_path / "install.j2"
        template.write_text(
            '{% from "tool_bootstrap_recipe.j2" import mise_install %}'
            f"MISE_SHIMS_DIR := $(CURDIR)/{data_name}/shims\n"
            "setup:\n"
            "\t@set -eu; \\\n"
            '\t{{ mise_install("$(CURDIR)", (), "true") }}\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (tmp_path / "Makefile").write_text(
            tm.ok(
                u.Cli.template_render(
                    template,
                    TestsFlextInfraMisePinBootstrap.WriterRenderContext(
                        toolchain=config.Infra.codegen.toolchain,
                        install_tools=(),
                    ),
                ),
            ),
            encoding=c.DEFAULT_ENCODING,
        )

        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=tmp_path,
                env=TestsFlextInfraMisePinBootstrap.environment(tmp_path),
            ),
        )

        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        tm.that((tmp_path / data_name / "CACHEDIR.TAG").is_file(), eq=True)
