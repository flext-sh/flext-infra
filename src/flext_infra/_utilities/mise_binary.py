"""Mise executable resolution against the committed manifest and lock.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import _utilities

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesMiseBinary:
    """Resolve declared tool executables and the Mise reader through Mise."""

    @staticmethod
    def managed_mise_binary(name: str, owner_root: Path) -> p.Result[Path]:
        """Resolve one tool's executable from the manifest governing ``owner_root``.

        The runtime manifest must declare the tool, then the existing lock owner
        selects its pinned release. Missing declarations or pins fail at this
        owner; they never select a host executable or resolve a moving request.
        ``make check`` consumes the same toolchain proof over the committed pins.

        Returns:
            The absolute executable inside the tool's install root, never a
            PATH shim.

        """
        tool = next(
            (
                item
                for item in flext_infra.config.Infra.codegen.toolchain.tools
                if item.name == name
            ),
            None,
        )
        if tool is None:
            return flext_infra.r[Path].fail(
                f"tool is not declared by the toolchain owner: {name}"
            )
        reader = shutil.which(flext_infra.c.Infra.MISE)
        if reader is None:
            return flext_infra.r[Path].fail(
                "Mise executable is absent from PATH; activate the provisioned "
                "environment or use 'mise exec --' via the installed executable; "
                "run make setup only if Mise has not been provisioned"
            )
        selector = tool.selector or tool.name
        # Mise resolves from the runtime manifest that declares the tool: an
        # attached member shares its containing workspace's runtime.
        manifest_root = FlextInfraUtilitiesMiseBinary._mise_manifest_root(owner_root)
        if manifest_root is None:
            return flext_infra.r[Path].fail(
                f"runtime manifest does not declare {selector}"
            )
        requested = FlextInfraUtilitiesMiseBinary._committed_mise_tool_request(
            manifest_root,
            selector,
        )
        if requested.failure:
            return flext_infra.r[Path].from_failure(requested)
        if not requested.value:
            return flext_infra.r[Path].fail(
                f"runtime manifest does not declare {selector}"
            )
        return FlextInfraUtilitiesMiseBinary.locked_mise_version(
            manifest_root,
            tool=selector,
            selector=requested.value[0],
        ).flat_map(
            lambda _pinned: FlextInfraUtilitiesMiseBinary._managed_mise_path(
                tool.version_probe.binary,
                manifest_root,
                Path(reader),
            )
        )

    @staticmethod
    def mise_dormant_credentials(
        tools: Sequence[p.Infra.MiseToolEntry],
        environment: Mapping[str, str],
    ) -> Mapping[str, str]:
        """Name the secret-bound tools whose credential variable is empty.

        A secret-bound tool (ADR-025 amendment 2026-12-12) is executed only
        while its one ``credential_environment`` variable is non-empty in
        ``environment``; otherwise it is dormant and reported NOT EXECUTED.

        Returns:
            Each dormant tool name mapped to its missing variable.

        """
        return {
            tool.name: tool.credential_environment
            for tool in tools
            if tool.credential_environment is not None
            and not environment.get(tool.credential_environment, "")
        }

    @staticmethod
    def resolve_declared_tools(owner_root: Path) -> p.Result[tuple[Path, ...]]:
        """Resolve the declared tools the committed runtime actually projects.

        A tool declared by the SSOT but absent from the committed runtime
        manifest is a stale projection. The route that regenerates the manifest
        owns that repair; a route that actually needs the tool still fails at
        its own use. The preflight therefore validates the intersection, never a
        projection the tree has not published.

        Returns:
            The absolute executable of every projected declared tool.

        """
        resolved: list[Path] = []
        tools = flext_infra.config.Infra.codegen.toolchain.tools
        dormant = FlextInfraUtilitiesMiseBinary.mise_dormant_credentials(
            tools, os.environ
        )
        for tool in tools:
            if tool.name in dormant:
                continue
            outcome = FlextInfraUtilitiesMiseBinary.managed_mise_binary(
                tool.name, owner_root
            )
            if outcome.failure:
                declared = FlextInfraUtilitiesMiseBinary._manifest_declares(
                    owner_root, tool.selector or tool.name
                )
                if declared.success and not declared.value:
                    continue
                return flext_infra.r[tuple[Path, ...]].from_failure(outcome)
            resolved.append(outcome.value)
        return flext_infra.r[tuple[Path, ...]].ok(tuple(resolved))

    @staticmethod
    def _manifest_declares(owner_root: Path, selector: str) -> p.Result[bool]:
        """Report whether the committed runtime manifest declares ``selector``.

        Returns:
            ``True`` when the published manifest carries the request.

        """
        requested = FlextInfraUtilitiesMiseBinary._committed_mise_tool_request(
            owner_root,
            selector,
        )
        return requested.map(bool)

    @staticmethod
    def managed_mise_process_options(
        runtime_root: Path,
    ) -> flext_infra.m.Cli.ProcessOptions:
        """Bind native discovery to the admitted runtime, as generated Make does.

        Project manifests keep project scope. The optional global and system
        configuration stays below the runtime's own ``.mise`` directory.
        Explicit removals prevent inherited discovery selectors from surviving
        the runner's environment overlay; cache, data and provider inputs remain.

        Returns:
            One scope shared by reader admission and native lock operations.

        """
        config_root = runtime_root / ".mise"
        return flext_infra.m.Cli.ProcessOptions(
            env={
                flext_infra.c.Infra.MISE_CEILING_PATHS: str(runtime_root.parent),
                "MISE_OVERRIDE_CONFIG_FILENAMES": (
                    flext_infra.c.Infra
                ).MISE_TOML_FILENAME,
                "MISE_CONFIG_DIR": str(config_root),
                "MISE_GLOBAL_CONFIG_FILE": str(config_root / "config.toml"),
                "MISE_SYSTEM_CONFIG_DIR": str(config_root),
                "MISE_AUTO_INSTALL": flext_infra.c.ParserBooleanToken.ZERO,
            },
            remove_env_keys=(
                "MISE_SYSTEM_CONFIG_FILE",
                "MISE_ENV",
                "MISE_ENV_FILE",
                "MISE_NO_CONFIG",
                "MISE_IGNORED_CONFIG_PATHS",
                "MISE_DEFAULT_CONFIG_FILENAME",
                "MISE_DEFAULT_TOOL_VERSIONS_FILENAME",
                "MISE_OVERRIDE_TOOL_VERSIONS_FILENAMES",
                "MISE_AUTO_ENV",
                "MISE_ENV_CONF_D",
            ),
        )

    @staticmethod
    def managed_mise_self(
        owner_root: Path, *, options: p.Cli.ProcessOptions | None = None
    ) -> p.Result[Path]:
        """Qualify the physical Mise reader before it loads project locks.

        The reader is the release the committed tree pins: the self-managed
        entry its ``.mise.toml`` declares, authenticated by the ``mise.lock``
        beside it. The generator's own target release never qualifies the
        reader: ``make upg`` runs this generator while the tree still declares
        the previous release, or none before self-management, and only the
        upgrade renders and locks the new one (C19). A committed manifest that
        declares no self-managed entry reads its locks with the host Mise.

        Returns:
            The installed self-managed executable, never a tool shim.

        """
        selected = shutil.which(flext_infra.c.Infra.MISE)
        if selected is None:
            return flext_infra.r[Path].fail(
                "Mise executable is absent from PATH; activate the provisioned "
                "environment or use 'mise exec --' via the installed executable; "
                "run make setup only if Mise has not been provisioned"
            )
        reader = Path(selected)
        return FlextInfraUtilitiesMiseBinary.committed_mise_self_release(
            owner_root,
        ).flat_map(
            lambda declared: FlextInfraUtilitiesMiseBinary._qualified_mise_reader(
                reader,
                owner_root,
                declared,
                options=options,
            ),
        )

    @staticmethod
    def _qualified_mise_reader(
        reader: Path,
        owner_root: Path,
        declared: tuple[str] | tuple[()],
        *,
        options: p.Cli.ProcessOptions | None = None,
    ) -> p.Result[Path]:
        """Authenticate the installed self-managed release against the lock pin.

        Why (flext-3iq28): the host reader on PATH is the shared acquisition
        executable, whose committed release is a floor, not an identity; it is
        only asked where the tree's pinned release is installed. That installed
        executable is the reader, and it alone must match the lock pin. Requiring
        the host reader itself to equal the pin failed on every host whose
        global Mise is newer, and ``make setup`` could never satisfy it.

        Returns:
            The installed self-managed executable, or the physical reader when
            the committed manifest declares no self-managed release.

        """
        if not declared:
            return flext_infra.r[Path].ok(reader.resolve(strict=True))
        return FlextInfraUtilitiesMiseBinary.locked_mise_version(
            owner_root,
            flext_infra.config.Infra.codegen.toolchain.mise_selector,
            declared[0],
        ).flat_map(
            lambda pinned: FlextInfraUtilitiesMiseBinary._managed_mise_path(
                flext_infra.c.Infra.MISE,
                owner_root,
                reader.resolve(strict=True),
                options=options,
            ).flat_map(
                lambda installed: FlextInfraUtilitiesMiseBinary.mise_self_identity(
                    installed,
                    pinned,
                    owner_root,
                ),
            ),
        )

    @staticmethod
    def committed_mise_self_release(
        owner_root: Path,
    ) -> p.Result[tuple[str] | tuple[()]]:
        """Return the self-managed Mise release the committed manifest declares.

        The manifest is the ``.mise.toml`` beside the nearest ``mise.lock``.
        A tree without that lock and manifest pair, or whose manifest declares
        no self-managed entry, pins no reader release (typed absence).

        Returns:
            One declared release, or an empty tuple when the tree declares none.

        """
        lock_path = FlextInfraUtilitiesMiseBinary._mise_lock_path(owner_root)
        manifest = (
            None
            if lock_path is None
            else lock_path.parent / flext_infra.c.Infra.MISE_TOML_FILENAME
        )
        if manifest is None or not manifest.is_file():
            return flext_infra.r[tuple[str] | tuple[()]].ok(())
        return FlextInfraUtilitiesMiseBinary._committed_mise_tool_request(
            manifest.parent,
            flext_infra.config.Infra.codegen.toolchain.mise_selector,
        )

    @staticmethod
    def _committed_mise_tool_request(
        owner_root: Path, selector: str
    ) -> p.Result[tuple[str] | tuple[()]]:
        """Read the runtime owner's current request, independently of codegen targets.

        Returns:
            One scalar or table version request, or an empty declaration tuple.

        """
        manifest_root = FlextInfraUtilitiesMiseBinary._mise_manifest_root(owner_root)
        if manifest_root is None:
            return flext_infra.r[tuple[str] | tuple[()]].ok(())
        manifest = manifest_root / flext_infra.c.Infra.MISE_TOML_FILENAME
        payload = u.Cli.toml_mapping_from_text(
            manifest.read_text(encoding=flext_infra.c.DEFAULT_ENCODING),
        )
        if payload is None:
            return flext_infra.r[tuple[str] | tuple[()]].fail(
                f"{manifest} is not valid TOML"
            )
        tools = payload.get("tools", {})
        if not isinstance(tools, Mapping):
            return flext_infra.r[tuple[str] | tuple[()]].fail(
                f"{manifest} has a malformed [tools] table",
            )
        release = tools.get(selector)
        if release is None:
            return flext_infra.r[tuple[str] | tuple[()]].ok(())
        if isinstance(release, Mapping):
            release = release.get("version")
        if not isinstance(release, str) or not release:
            return flext_infra.r[tuple[str] | tuple[()]].fail(
                f"{manifest} declares a malformed Mise entry for "
                f"{selector}: {release!r}",
            )
        return flext_infra.r[tuple[str] | tuple[()]].ok((release,))

    @staticmethod
    def mise_self_identity(
        binary: Path, pinned: str, owner_root: Path
    ) -> p.Result[Path]:
        """Check the physical reader without invoking a lock-consuming command.

        Returns:
            The physical executable matching the committed self pin.

        """
        binary = binary.resolve(strict=True)
        identity = _utilities.FlextInfraUtilitiesProcess.native_probe(
            (str(binary), "--version"),
            flext_infra.m.Cli.RunRequest(
                check=False,
                cwd=owner_root,
                timeout=flext_infra.c.Infra.TIMEOUT_SHORT,
                env=flext_infra.c.Infra.MISE_IDENTITY_PROBE_ENVIRONMENT,
            ),
        )
        if identity.failure:
            return flext_infra.r[Path].from_failure(identity)
        output = identity.value
        if output.stdout.split()[:1] != [pinned]:
            return flext_infra.r[Path].fail(
                f"Mise reader {binary} differs from lock: expected={pinned} "
                f"observed={output.stdout.strip()}; run make setup"
            )
        return flext_infra.r[Path].ok(binary)

    @staticmethod
    def _managed_mise_path(
        name: str,
        owner_root: Path,
        reader: Path,
        *,
        options: p.Cli.ProcessOptions | None = None,
    ) -> p.Result[Path]:
        launch = (
            flext_infra.m.Cli.ProcessOptions.model_validate(
                options, from_attributes=True
            )
            if options is not None
            else flext_infra.m.Cli.ProcessOptions(
                env={flext_infra.c.Infra.MISE_CEILING_PATHS: str(owner_root.parent)},
            )
        )
        located = _utilities.FlextInfraUtilitiesProcess.native_probe(
            (str(reader), "-C", str(owner_root), "which", name),
            flext_infra.m.Cli.RunRequest.model_validate({
                **dict(launch),
                "cwd": owner_root,
                "timeout": flext_infra.c.Infra.TIMEOUT_SHORT,
                "check": False,
            }),
        )
        if located.failure:
            return flext_infra.r[Path].from_failure(located)
        binary = Path(located.value.stdout.strip())
        if not binary.is_absolute() or not binary.is_file():
            return flext_infra.r[Path].fail(
                f"managed executable is not an absolute file: {binary}"
            )
        return flext_infra.r[Path].ok(binary.resolve(strict=True))

    @classmethod
    def locked_mise_version(
        cls,
        execution_root: Path,
        tool: str,
        selector: str,
    ) -> p.Result[str]:
        """Resolve the selector's pinned version from the committed mise.lock.

        Only ``make upg`` resolves a moving selector and writes mise.lock;
        every other execution must authenticate exactly what the lock pins,
        because a version taken from the selector itself sends the shim's
        resolution over the network on a cold cache.

        Returns:
            The resulting ``p.Result[str]``.

        """
        lock_path = cls._mise_lock_path(execution_root)
        if lock_path is None:
            return flext_infra.r[str].fail(
                f"no {flext_infra.c.Infra.MISE_LOCK_FILENAME} above {execution_root} "
                f"pins "
                f"{tool}; run make upg so generation stays offline",
            )
        return cls._pinned_mise_lock_version(lock_path, tool=tool, selector=selector)

    @staticmethod
    def _mise_manifest_root(owner_root: Path) -> Path | None:
        """Return the nearest directory above ``owner_root`` with a runtime manifest.

        Returns:
            The resulting ``Path | None``.

        """
        return next(
            (
                candidate
                for candidate in (owner_root, *owner_root.parents)
                if (candidate / flext_infra.c.Infra.MISE_TOML_FILENAME).is_file()
            ),
            None,
        )

    @staticmethod
    def _mise_lock_path(execution_root: Path) -> Path | None:
        """Return the nearest committed mise.lock above the execution root.

        Returns:
            The resulting ``Path | None``.

        """
        return next(
            (
                candidate / flext_infra.c.Infra.MISE_LOCK_FILENAME
                for candidate in (execution_root, *execution_root.parents)
                if (candidate / flext_infra.c.Infra.MISE_LOCK_FILENAME).is_file()
            ),
            None,
        )

    @classmethod
    def _pinned_mise_lock_version(
        cls,
        lock_path: Path,
        *,
        tool: str,
        selector: str,
    ) -> p.Result[str]:
        """Authenticate the committed mise.lock version one selector pins.

        Returns:
            The resulting ``p.Result[str]``.

        """
        entries_result = cls._mise_lock_tool_entries(lock_path, tool=tool)
        if entries_result.failure:
            return flext_infra.r[str].from_failure(entries_result)
        for entry in entries_result.value:
            locked = cls._locked_entry_version(entry)
            if locked is None:
                return flext_infra.r[str].fail(
                    f"{lock_path} has a malformed [[tools.{tool}]] entry: {entry!r}",
                )
            pinned, specifiers = locked
            if selector in specifiers or selector == pinned:
                return flext_infra.r[str].ok(pinned)
        return flext_infra.r[str].fail(
            f"{lock_path} pins no {tool} for selector {selector!r}; run make upg",
        )

    @staticmethod
    def _mise_lock_tool_entries(
        lock_path: Path,
        *,
        tool: str,
    ) -> p.Result[Sequence[flext_infra.t.JsonValue]]:
        """Read one tool's lock entries from the committed mise.lock.

        Returns:
            The resulting ``p.Result[Sequence[t.JsonValue]]``.

        """
        payload = u.Cli.toml_mapping_from_text(
            lock_path.read_text(encoding=flext_infra.c.DEFAULT_ENCODING),
        )
        if payload is None:
            return flext_infra.r[Sequence[flext_infra.t.JsonValue]].fail(
                f"{lock_path} is not valid TOML"
            )
        tools = payload.get("tools", {})
        if not isinstance(tools, Mapping):
            return flext_infra.r[Sequence[flext_infra.t.JsonValue]].fail(
                f"{lock_path} has a malformed [tools] table",
            )
        entries = tools.get(tool)
        if not isinstance(entries, list):
            return flext_infra.r[Sequence[flext_infra.t.JsonValue]].fail(
                f"{lock_path} pins no [[tools.{tool}]] entry",
            )
        return flext_infra.r[Sequence[flext_infra.t.JsonValue]].ok(entries)

    @staticmethod
    def _locked_entry_version(
        entry: flext_infra.t.JsonValue,
    ) -> tuple[str, Sequence[flext_infra.t.JsonValue]] | None:
        """Return one lock entry's pinned version and specifiers when wellformed.

        Returns:
            The resulting ``tuple | None``.

        """
        if not isinstance(entry, Mapping):
            return None
        pinned = entry.get("version")
        specifiers = entry.get("specifiers", ())
        if not isinstance(pinned, str) or not isinstance(
            specifiers, flext_infra.c.SEQUENCE_PAIR_TYPES
        ):
            return None
        return pinned, specifiers


__all__: list[str] = ["FlextInfraUtilitiesMiseBinary"]
