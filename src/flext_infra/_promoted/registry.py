"""Promoted-command registry state and invariants.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import p

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


class FlextInfraPromotedRegistry:
    """In-memory view discovered from script headers; never a static catalog."""

    def __init__(self) -> None:
        """Initialize an empty command registry."""
        self._commands: MutableMapping[
            str,
            MutableMapping[str, p.Infra.PromotedCommand],
        ] = {}
        self._aliases: MutableMapping[str, p.Infra.PromotedAliasTarget] = {}

    def add(self, command: p.Infra.PromotedCommand) -> None:
        """Add one command and its ``alias`` or ``alias=WHAT`` specifications."""
        message = flext_infra.c.Infra.PromotedMessage
        by_what = self._commands.setdefault(command.verb, {})
        if command.what in by_what:
            flext_infra.u.Infra.promoted_fail(
                message.DUPLICATE_COMMAND,
                verb=command.verb,
                what=command.what,
            )
        by_what[command.what] = command
        for alias in command.aliases:
            name, separator, what = alias.partition(
                flext_infra.c.Infra.PromotedSelector.ALIAS
            )
            target = flext_infra.m.Infra.PromotedAliasTarget(
                verb=command.verb,
                what=what.strip() if separator else command.what,
            )
            if not name.strip() or not target.what:
                flext_infra.u.Infra.promoted_fail(
                    message.INVALID_ALIAS,
                    path=command.path,
                    alias=alias,
                )
            previous = self._aliases.setdefault(name.strip(), target)
            if previous != target:
                flext_infra.u.Infra.promoted_fail(
                    message.DUPLICATE_ALIAS,
                    alias=name.strip(),
                    previous_verb=previous.verb,
                    previous_what=previous.what,
                    verb=target.verb,
                    what=target.what,
                )

    def validate(self) -> None:
        """Validate registry invariants after command discovery.

        A verb needs no declared ``all`` command: ``WHAT=all`` renders its verb
        help unless the verb declares one.
        """
        message = flext_infra.c.Infra.PromotedMessage
        for verb, commands in sorted(self._commands.items()):
            domains = sorted({command.domain for command in commands.values()})
            if len(domains) != 1:
                flext_infra.u.Infra.promoted_fail(
                    message.VERB_DOMAINS,
                    verb=verb,
                    domains=flext_infra.c.Infra.PromotedJoin.LIST.join(domains),
                )
            for command in commands.values():
                if (
                    command.what != flext_infra.c.Infra.PromotedSelector.ALL
                    and command.aliases
                ):
                    flext_infra.u.Infra.promoted_fail(
                        message.ALIAS_OUTSIDE_ALL, path=command.path
                    )
                flext_infra.u.Infra.promoted_validate_command_contract(command)
            flext_infra.u.Infra.promoted_validate_all_choices(verb, commands)
        for alias, target in self._aliases.items():
            if alias in self._commands:
                failure = message.ALIAS_COLLIDES_VERB
            elif target.verb not in self._commands:
                failure = message.ALIAS_UNKNOWN_VERB
            elif target.what not in self._commands[target.verb]:
                failure = message.ALIAS_UNKNOWN_WHAT
            else:
                continue
            flext_infra.u.Infra.promoted_fail(
                failure,
                alias=alias,
                verb=target.verb,
                what=target.what,
            )

    def resolve_verb(self, verb: str) -> str:
        """Resolve a public verb or alias to the canonical verb.

        Returns:
            The resulting ``str``.

        """
        target = self._aliases.get(verb)
        resolved = verb if target is None else target.verb
        if resolved not in self._commands:
            flext_infra.u.Infra.promoted_fail(
                flext_infra.c.Infra.PromotedMessage.UNKNOWN_VERB, verb=verb
            )
        return resolved

    def alias_target(self, verb: str) -> p.Infra.PromotedAliasTarget | None:
        """Return the alias target for a requested verb, if any.

        Returns:
            The alias target for a requested verb, if any.

        """
        return self._aliases.get(verb)

    def commands(self, verb: str) -> Mapping[str, p.Infra.PromotedCommand]:
        """Return commands registered for a verb or alias.

        Returns:
            Commands registered for a verb or alias.

        """
        return self._commands[self.resolve_verb(verb)]

    def command(self, verb: str, what: str) -> p.Infra.PromotedCommand:
        """Return one command by verb and WHAT.

        Returns:
            One command by verb and WHAT.

        """
        commands = self.commands(verb)
        if what not in commands:
            flext_infra.u.Infra.promoted_fail(
                flext_infra.c.Infra.PromotedMessage.INVALID_WHAT,
                what=what,
                verb=verb,
                valid=flext_infra.c.Infra.PromotedJoin.WORDS.join(sorted(commands)),
            )
        return commands[what]

    def verbs(self) -> Sequence[str]:
        """Return registered verbs in display order.

        Returns:
            Registered verbs in display order.

        """
        return sorted(self._commands)

    def aliases_for(self, verb: str) -> Sequence[str]:
        """Return aliases that point to one canonical verb.

        Returns:
            Aliases that point to one canonical verb.

        """
        return sorted(
            name for name, target in self._aliases.items() if target.verb == verb
        )

    def has(self, verb: str, what: str) -> bool:
        """Return whether a ``(verb, WHAT)`` command is registered.

        Returns:
            Whether a ``(verb, WHAT)`` command is registered.

        """
        return what in self._commands.get(verb, {})


__all__: list[str] = ["FlextInfraPromotedRegistry"]
