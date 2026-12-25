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

        Only the PEP 723 ``script`` block within the first
        ``PROMOTED_HEADER_SCAN_LINES`` lines is read.

        Returns:
            The command table of each file, or its typed header error.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedCommands as Part,
        )

        return Part.promoted_command_headers(verb_dir)

    @staticmethod
    def promoted_command_stem(what: str, suffix: str) -> str:
        """Return the one file stem that declares ``what`` for ``suffix``.

        A shell command keeps WHAT exactly. A Python command is a module, so
        its stem is the identifier form of WHAT: ``capacity-check`` lives in
        ``capacity_check.py``, the name the module naming law accepts.

        Returns:
            The file stem of the command declaring ``what``.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedCommands as Part,
        )

        return Part.promoted_command_stem(what, suffix)

    @staticmethod
    def promoted_load_command(
        path: Path,
        expected_verb: str,
        data: t.JsonMapping,
    ) -> p.Infra.PromotedCommand:
        """Validate one header against its directory and file, once at ingress.

        Returns:
            The resulting ``p.Infra.PromotedCommand``.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedCommands as Part,
        )

        return Part.promoted_load_command(path, expected_verb, data)


class _FlextInfraUtilitiesPromotedExecution:
    """Calls to ``FlextInfraUtilitiesPromotedExecution``."""

    @staticmethod
    def promoted_run(command: p.Infra.PromotedCommand) -> int:
        """Run one promoted command from its owner root and stream it live.

        The single workspace venv is authoritative for every inherited command;
        the owner root is the working directory, and a Python command runs
        there as a module of its scripts package
        (``python -m scripts.<path>``). The child is not
        captured, so output, Ctrl-C/SIGINT, and the exact exit code propagate.

        Returns:
            The resulting ``int``.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedExecution as Part,
        )

        return Part.promoted_run(command)


class _FlextInfraUtilitiesPromotedHeader:
    """Calls to ``FlextInfraUtilitiesPromotedHeader``."""

    @staticmethod
    def promoted_render_header(command: t.JsonMapping, *, width: int) -> str:
        """Render ``command`` as one ``script`` block whose lines fit ``width``.

        Keys keep their declared order inside each table. Sub-tables and arrays
        of tables follow the plain keys, as TOML 1.0 requires, so ``params``
        become ``[[tool.flext.command.params]]`` tables: an inline table cannot
        span lines. A string that does not fit its line becomes a multi-line
        basic string continued by line-ending backslashes; an array that does
        not fit holds one element per line.

        Returns:
            The block text, without a trailing newline.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedHeader as Part,
        )

        return Part.promoted_render_header(command, width=width)


class _FlextInfraUtilitiesPromotedInvocation:
    """Calls to ``FlextInfraUtilitiesPromotedInvocation``."""

    @staticmethod
    def promoted_param_value(
        param: p.Infra.PromotedParam,
        command: p.Infra.PromotedCommand,
    ) -> str:
        """Return one parameter value: the command WHAT, the environment, or default.

        Returns:
            One parameter value: the command WHAT, the environment, or default.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedInvocation as Part,
        )

        return Part.promoted_param_value(param, command)

    @staticmethod
    def promoted_validate_all_choices(
        verb: str,
        commands: Mapping[str, p.Infra.PromotedCommand],
    ) -> None:
        """Validate the WHAT choices declared on a verb's ``all`` command.

        The catalog is a LOCAL contract mirroring the project owning ``all``: a
        lower-priority root never forces a subrepo to enumerate the parent's
        surface. A verb without a declared ``all`` has no catalog.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedInvocation as Part,
        )

        Part.promoted_validate_all_choices(verb, commands)

    @staticmethod
    def promoted_validate_command_contract(
        command: p.Infra.PromotedCommand,
    ) -> None:
        """Require the incident safety parameters on incident-domain mutations."""
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedInvocation as Part,
        )

        Part.promoted_validate_command_contract(command)

    @staticmethod
    def promoted_validate_invocation(command: p.Infra.PromotedCommand) -> None:
        """Validate environment parameters before command execution."""
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedInvocation as Part,
        )

        Part.promoted_validate_invocation(command)


class _FlextInfraUtilitiesPromotedRendering:
    """Calls to ``FlextInfraUtilitiesPromotedRendering``."""

    @staticmethod
    def promoted_render_help(
        registry: p.Infra.PromotedRegistry,
        selector: str,
    ) -> str:
        """Render global help, ``<verb>`` help, or ``<verb>/<WHAT>`` help.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedRendering as Part,
        )

        return Part.promoted_render_help(registry, selector)

    @staticmethod
    def promoted_renders_verb_help(
        registry: p.Infra.PromotedRegistry,
        verb: str,
        what: str,
    ) -> bool:
        """Return whether a selected WHAT renders the verb help.

        An empty or ``help`` WHAT always does; ``all`` does only when the verb
        declares no ``all`` command, so a declared ``all`` command still runs.

        Returns:
            Whether a selected WHAT renders the verb help.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedRendering as Part,
        )

        return Part.promoted_renders_verb_help(registry, verb, what)


class _FlextInfraUtilitiesPromotedWorkspace:
    """Calls to ``FlextInfraUtilitiesPromotedWorkspace``."""

    @staticmethod
    def promoted_discovered_workspace_spec() -> p.Infra.PromotedWorkspaceSpec:
        """Resolve the spec of the workspace owning the current working directory.

        Returns:
            The resulting ``p.Infra.PromotedWorkspaceSpec``.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace as Part,
        )

        return Part.promoted_discovered_workspace_spec()

    @staticmethod
    def promoted_ensure_local_python(spec: p.Infra.PromotedWorkspaceSpec) -> None:
        """Fail unless make runs on a virtualenv or the expected local interpreter."""
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace as Part,
        )

        Part.promoted_ensure_local_python(spec)

    @staticmethod
    def promoted_fail(template: str, **fields: t.Scalar | Path) -> NoReturn:
        """Raise the promoted registry error rendered from one message template."""
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace as Part,
        )

        Part.promoted_fail(template, **fields)

    @staticmethod
    def promoted_find_owner_root(start: Path) -> Path | None:
        """Return ``start`` or nearest ancestor with ``scripts/`` + ``pyproject.toml``.

        A project root is its own owner, so discovery from the repository root
        resolves; command ownership follows the same boundary.

        Returns:
            ``start`` or its nearest ancestor owning ``scripts/`` + ``pyproject.toml``.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace as Part,
        )

        return Part.promoted_find_owner_root(start)

    @staticmethod
    def promoted_main(script_file: str | Path, handler: Callable[[], int]) -> NoReturn:
        """Run a promoted Python command only when the dispatcher launched it.

        The guard writes the same canonical line as the shell guard, so consumer
        gates match one contract for ``.sh`` and ``.py`` commands.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace as Part,
        )

        Part.promoted_main(script_file, handler)

    @staticmethod
    def promoted_workspace_spec(root: Path) -> p.Infra.PromotedWorkspaceSpec:
        """Build the workspace spec owned by one explicit repository root.

        Returns:
            The resulting ``p.Infra.PromotedWorkspaceSpec``.

        """
        from flext_infra._utilities._promoted import (
            FlextInfraUtilitiesPromotedWorkspace as Part,
        )

        return Part.promoted_workspace_spec(root)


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
