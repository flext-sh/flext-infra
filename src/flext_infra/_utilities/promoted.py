# AUTO-GENERATED FILE — Regenerate with: make check
"""Promoted-command utilities facet for ``u.Infra``.

Private responsibility classes live under ``_utilities/_promoted/``; consumers
use ``from flext_infra import u`` only.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path
    from typing import NoReturn

    from flext_infra import c, p, t


class _FlextInfraUtilitiesPromotedCommands:
    """Calls to ``FlextInfraUtilitiesPromotedCommands``."""

    @staticmethod
    def promoted_command_headers(
        verb_dir: Path,
    ) -> Mapping[Path, t.JsonMapping | c.Infra.PromotedRegistryError]:
        """Parse the ``[tool.flext.command]`` table of every candidate file.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._promoted import FlextInfraUtilitiesPromotedCommands

        part = FlextInfraUtilitiesPromotedCommands
        return part.promoted_command_headers(verb_dir)

    @staticmethod
    def promoted_command_stem(what: str, suffix: str) -> str:
        """Return the one file stem that declares ``what`` for ``suffix``.

        The part documents the rest.

        """
        from flext_infra._utilities._promoted import FlextInfraUtilitiesPromotedCommands

        part = FlextInfraUtilitiesPromotedCommands
        return part.promoted_command_stem(what, suffix)

    @staticmethod
    def promoted_load_command(
        path: Path,
        expected_verb: str,
        data: t.JsonMapping,
    ) -> p.Infra.PromotedCommand:
        """Validate one header against its directory and file, once at ingress.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._promoted import FlextInfraUtilitiesPromotedCommands

        part = FlextInfraUtilitiesPromotedCommands
        return part.promoted_load_command(path, expected_verb, data)


class _FlextInfraUtilitiesPromotedExecution:
    """Calls to ``FlextInfraUtilitiesPromotedExecution``."""

    @staticmethod
    def promoted_run(command: p.Infra.PromotedCommand) -> int:
        """Run one promoted command from its owner root and stream it live.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedExecution,
        )

        part = FlextInfraUtilitiesPromotedExecution
        return part.promoted_run(command)


class _FlextInfraUtilitiesPromotedHeader:
    """Calls to ``FlextInfraUtilitiesPromotedHeader``."""

    @staticmethod
    def promoted_render_header(command: t.JsonMapping, *, width: int) -> str:
        """Render ``command`` as one ``script`` block whose lines fit ``width``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._promoted import FlextInfraUtilitiesPromotedHeader

        part = FlextInfraUtilitiesPromotedHeader
        return part.promoted_render_header(command, width=width)


class _FlextInfraUtilitiesPromotedInvocation:
    """Calls to ``FlextInfraUtilitiesPromotedInvocation``."""

    @staticmethod
    def promoted_param_value(
        param: p.Infra.PromotedParam,
        command: p.Infra.PromotedCommand,
    ) -> str:
        """Return one parameter value: the command WHAT, the environment, or default.

        The part documents the rest.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedInvocation,
        )

        part = FlextInfraUtilitiesPromotedInvocation
        return part.promoted_param_value(param, command)

    @staticmethod
    def promoted_validate_all_choices(
        verb: str,
        commands: Mapping[str, p.Infra.PromotedCommand],
    ) -> None:
        """Validate the WHAT choices declared on a verb's ``all`` command.

        The part documents the rest.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedInvocation,
        )

        part = FlextInfraUtilitiesPromotedInvocation
        part.promoted_validate_all_choices(verb, commands)

    @staticmethod
    def promoted_validate_command_contract(
        command: p.Infra.PromotedCommand,
    ) -> None:
        """Require the incident safety parameters on incident-domain mutations."""
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedInvocation,
        )

        part = FlextInfraUtilitiesPromotedInvocation
        part.promoted_validate_command_contract(command)

    @staticmethod
    def promoted_validate_invocation(command: p.Infra.PromotedCommand) -> None:
        """Validate environment parameters before command execution."""
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedInvocation,
        )

        part = FlextInfraUtilitiesPromotedInvocation
        part.promoted_validate_invocation(command)


class _FlextInfraUtilitiesPromotedRendering:
    """Calls to ``FlextInfraUtilitiesPromotedRendering``."""

    @staticmethod
    def promoted_render_help(
        registry: p.Infra.PromotedRegistry,
        selector: str,
    ) -> str:
        """Render global help, ``<verb>`` help, or ``<verb>/<WHAT>`` help.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedRendering,
        )

        part = FlextInfraUtilitiesPromotedRendering
        return part.promoted_render_help(registry, selector)

    @staticmethod
    def promoted_renders_verb_help(
        registry: p.Infra.PromotedRegistry,
        verb: str,
        what: str,
    ) -> bool:
        """Return whether a selected WHAT renders the verb help.

        The part documents the rest.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedRendering,
        )

        part = FlextInfraUtilitiesPromotedRendering
        return part.promoted_renders_verb_help(registry, verb, what)


class _FlextInfraUtilitiesPromotedWorkspace:
    """Calls to ``FlextInfraUtilitiesPromotedWorkspace``."""

    @staticmethod
    def promoted_discovered_workspace_spec() -> p.Infra.PromotedWorkspaceSpec:
        """Resolve the spec of the workspace owning the current working directory.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace,
        )

        part = FlextInfraUtilitiesPromotedWorkspace
        return part.promoted_discovered_workspace_spec()

    @staticmethod
    def promoted_ensure_local_python(spec: p.Infra.PromotedWorkspaceSpec) -> None:
        """Fail unless make runs on a virtualenv or the expected local interpreter."""
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace,
        )

        part = FlextInfraUtilitiesPromotedWorkspace
        part.promoted_ensure_local_python(spec)

    @staticmethod
    def promoted_fail(template: str, **fields: t.Scalar | Path) -> NoReturn:
        """Raise the promoted registry error rendered from one message template.

        The part documents the rest.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace,
        )

        part = FlextInfraUtilitiesPromotedWorkspace
        part.promoted_fail(template, **fields)

    @staticmethod
    def promoted_find_owner_root(start: Path) -> Path | None:
        """Return ``start`` or nearest ancestor with ``scripts/`` + ``pyproject.toml``.

        The part documents the rest.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace,
        )

        part = FlextInfraUtilitiesPromotedWorkspace
        return part.promoted_find_owner_root(start)

    @staticmethod
    def promoted_main(script_file: str | Path, handler: Callable[[], int]) -> NoReturn:
        """Run a promoted Python command only when the dispatcher launched it.

        The part documents the rest.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace,
        )

        part = FlextInfraUtilitiesPromotedWorkspace
        part.promoted_main(script_file, handler)

    @staticmethod
    def promoted_workspace_spec(root: Path) -> p.Infra.PromotedWorkspaceSpec:
        """Build the workspace spec owned by one explicit repository root.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace,
        )

        part = FlextInfraUtilitiesPromotedWorkspace
        return part.promoted_workspace_spec(root)


class FlextInfraUtilitiesPromoted(
    _FlextInfraUtilitiesPromotedCommands,
    _FlextInfraUtilitiesPromotedExecution,
    _FlextInfraUtilitiesPromotedHeader,
    _FlextInfraUtilitiesPromotedInvocation,
    _FlextInfraUtilitiesPromotedRendering,
    _FlextInfraUtilitiesPromotedWorkspace,
):
    """Stateless promoted-command primitives.

    Execution composes invocation validation and the workspace boundary;
    header ingress, header rendering and help rendering are independent
    leaves.
    """


__all__: list[str] = ["FlextInfraUtilitiesPromoted"]
