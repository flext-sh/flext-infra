"""Membership evaluates its two operands from left to right.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

events: list[str] = []


class Base:
    """A nominal ancestor."""


class Derived(Base):
    """A declared subclass."""


def read_base() -> type[Base]:
    """Record the first observable operand read."""
    events.append("base")
    return Base


def read_derived() -> type[Derived]:
    """Record the second observable operand read."""
    events.append("derived")
    return Derived


evidence = (read_base() in read_derived().__mro__, tuple(events))
