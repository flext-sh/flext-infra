"""Nominal inheritance gives the baseline membership result.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""


class Base:
    """A nominal ancestor."""


class Derived(Base):
    """A declared subclass."""


evidence = (Base in Derived.__mro__, ())
