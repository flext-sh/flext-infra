"""A local binding makes an inserted issubclass call observe different behavior.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""


class Base:
    """A nominal ancestor."""


class Derived(Base):
    """A declared subclass."""


def issubclass(_derived: type[Base], _base: type[Base]) -> bool:
    """The consumer's binding deliberately has a different public contract."""
    return False


evidence = (Base in Derived.__mro__, ())
