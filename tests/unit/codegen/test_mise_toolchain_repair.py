"""Explicit native installation repair refuses invalid requests before effects.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from flext_infra import config, settings
from tests import c, m, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraMiseToolchainRepair:
    """Exercise process-start settings through the actual public CLI."""

    @u.Tests.fixture
    @staticmethod
    def legacy_mise_workspace(
        tmp_path: Path,
    ) -> tuple[Path, Path, int, m.Cli.ProcessOptions]:
        """Publish a real legacy lock before measuring the repair operation.

        Returns:
            The committed root, qualified reader, legacy format and native scope.

        """
        source = tm.ok(
            u.Infra.git_repository_root(
                m.Infra.GitRepoRequest(repo_root=Path(__file__).parent),
            ),
        ).repository_root
        reader = tm.ok(u.Infra.managed_mise_self(source))
        u.Tests.standalone_workspace(tmp_path, "flext-mise-repair")
        u.Tests.copy_tracked_mise_seeds(tmp_path, source_root=source)
        lock_path = tmp_path / c.Infra.MISE_LOCK_FILENAME
        legacy_version = 3
        lock_path.write_text(f"version = {legacy_version}\n", encoding="utf-8")
        scope = u.Infra.managed_mise_process_options(tmp_path)
        options = m.Cli.ProcessOptions(
            env={
                **tm.not_none(scope.env),
                "MISE_TRUSTED_CONFIG_PATHS": str(tmp_path),
            },
            remove_env_keys=scope.remove_env_keys,
        )
        generated = tm.ok(
            u.Cli.run(
                (str(reader), "-C", str(tmp_path), "lock"),
                m.Cli.RunRequest.model_validate({
                    **(
                        m.Cli.ProcessOptions.model_validate(
                            options, from_attributes=True
                        ).model_dump()
                        if options is not None
                        else {}
                    ),
                    "cwd": tmp_path,
                    "timeout": c.Infra.TIMEOUT_LONG,
                    "check": False,
                }),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(generated.outcome),
            eq=True,
            msg=generated.stdout + generated.stderr,
        )
        before = tm.ok(u.Cli.toml_read_json(lock_path))
        tm.that(before["version"], eq=legacy_version)
        u.Tests.commit_git_changes(tmp_path, "fixture: publish native legacy Mise lock")
        tm.that(tm.ok(u.Infra.managed_mise_self(tmp_path, options=options)), eq=reader)
        return tmp_path, reader, legacy_version, options

    @staticmethod
    def test_platform_repair_migrates_a_native_legacy_lock(
        legacy_mise_workspace: tuple[Path, Path, int, m.Cli.ProcessOptions],
    ) -> None:
        """The public repair must migrate all platforms without moving tool pins."""
        tmp_path, reader, legacy_version, options = legacy_mise_workspace
        manifest = tmp_path / c.Infra.MISE_TOML_FILENAME
        lock_path = tmp_path / c.Infra.MISE_LOCK_FILENAME
        selectors = tuple(
            entry.selector or entry.name
            for entry in config.Infra.codegen.toolchain.tools
        )
        previous = lock_path.read_text(encoding=c.DEFAULT_ENCODING)
        pins = {
            selector: u.Tests.pinned_mise_version(previous, selector)
            for selector in selectors
        }
        foreign = tmp_path.parent / f"{tmp_path.name}-foreign.toml"
        foreign.write_text("[invalid TOML\n", encoding=c.DEFAULT_ENCODING)
        before = {path: path.read_bytes() for path in (manifest, foreign)}
        repaired = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    c.Infra.CLI_GROUP_DEPS,
                    "repair-mise-platforms",
                    "--repository-root",
                    str(tmp_path),
                ),
                m.Cli.RunRequest.model_validate({
                    **dict(
                        m.Cli.ProcessOptions(
                            env={
                                **tm.not_none(options.env),
                                "MISE_OVERRIDE_CONFIG_FILENAMES": str(foreign),
                                "MISE_SYSTEM_CONFIG_FILE": str(foreign),
                            },
                        )
                    ),
                    "cwd": tmp_path,
                    "timeout": c.Infra.TIMEOUT_LONG,
                    "check": False,
                }),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(repaired.outcome),
            eq=True,
            msg=repaired.stdout + repaired.stderr,
        )
        version = u.type_adapter(int).validate_python(
            tm.ok(u.Cli.toml_read_json(lock_path))["version"],
        )
        tm.that(version > legacy_version, eq=True)
        tm.that({path: path.read_bytes() for path in before}, eq=before)
        current = lock_path.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(
            {
                selector: u.Tests.pinned_mise_version(current, selector)
                for selector in selectors
            },
            eq=pins,
        )
        tm.that(tm.ok(u.Infra.managed_mise_self(tmp_path, options=options)), eq=reader)
        verified = tm.ok(
            u.Cli.run(
                (str(reader), "-C", str(tmp_path), "lock", "--check"),
                m.Cli.RunRequest.model_validate({
                    **(
                        m.Cli.ProcessOptions.model_validate(
                            options, from_attributes=True
                        ).model_dump()
                        if options is not None
                        else {}
                    ),
                    "cwd": tmp_path,
                    "timeout": c.Infra.TIMEOUT_LONG,
                    "check": False,
                }),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(verified.outcome),
            eq=True,
            msg=verified.stdout + verified.stderr,
        )

    @staticmethod
    def test_dry_run_verifies_without_replacing_the_native_installation() -> None:
        """The shared execution mode retains the selected binary's identity."""
        root = tm.ok(
            u.Infra.git_repository_root(
                m.Infra.GitRepoRequest(repo_root=Path(__file__).parent),
            ),
        ).repository_root
        reader = tm.ok(u.Infra.managed_mise_self(root))
        for entry in config.Infra.codegen.toolchain.tools:
            executable = tm.ok(u.Infra.managed_mise_binary(entry.name, root))
            installation = tm.ok(
                u.Cli.run(
                    (
                        str(reader),
                        "-C",
                        str(root),
                        "where",
                        entry.selector or entry.name,
                    ),
                    m.Cli.RunRequest(
                        cwd=root, timeout=c.Infra.TIMEOUT_SHORT, check=False
                    ),
                ),
            )
            tm.ok(u.Cli.process_succeeded(installation.outcome))
            tm.that(installation.stderr, eq="")
            tm.ok(
                executable.is_relative_to(
                    Path(installation.stdout.strip()).resolve(),
                ),
            )
        binary = tm.ok(u.Infra.managed_mise_binary(c.Infra.UV, root))
        before = tm.ok(u.Cli.atomic_inventory_physical_directory(binary.parent))
        name = u.type_adapter(str).validate_python(
            type(settings.Infra).model_fields["toolchain_repair_tool"].validation_alias,
        )
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    "codegen",
                    "mise-repair",
                    "--repository-root",
                    str(root),
                    "--dry-run",
                ),
                m.Cli.RunRequest.model_validate({
                    **dict(m.Cli.ProcessOptions(env={name: c.Infra.UV})),
                    "cwd": root,
                    "timeout": c.Infra.TIMEOUT_SHORT,
                    "check": False,
                }),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(result.outcome),
            eq=True,
            msg=result.stdout + result.stderr,
        )
        after = tm.ok(u.Cli.atomic_inventory_physical_directory(binary.parent))
        tm.that(after, eq=before)

    @staticmethod
    @c.Tests.MARK.parametrize("selected", [False, True])
    def test_invalid_selection_fails_before_installation(
        tmp_path: Path,
        *,
        selected: bool,
    ) -> None:
        """Neither an absent selection nor an undeclared name installs a tool."""
        root = u.Tests.git_repository(tmp_path)
        inputs = tm.ok(u.Infra.load_codegen_inputs(root))
        unknown = "x" * (
            max((len(tool.name) for tool in inputs.spec.toolchain.tools), default=0) + 1
        )
        name = u.type_adapter(str).validate_python(
            type(settings.Infra).model_fields["toolchain_repair_tool"].validation_alias,
        )
        before = frozenset(root.iterdir())
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    "codegen",
                    "mise-repair",
                    "--repository-root",
                    str(root),
                ),
                m.Cli.RunRequest.model_validate({
                    **dict(
                        m.Cli.ProcessOptions(
                            env={name: unknown} if selected else {},
                            remove_env_keys=() if selected else (name,),
                        )
                    ),
                    "cwd": root,
                    "timeout": c.Infra.TIMEOUT_SHORT,
                    "check": False,
                }),
            ),
        )
        tm.fail(u.Cli.process_succeeded(result.outcome))
        tm.that(
            result.stdout + result.stderr,
            has="undeclared tool" if selected else name,
        )
        tm.that(frozenset(root.iterdir()), eq=before)
