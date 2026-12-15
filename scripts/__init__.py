# AUTO-GENERATED FILE — Regenerate with: make check
"""Scripts package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra import c, config, d, e, h, infra, m, p, r, s, settings, t, u, x


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "c": "flext_infra",
    "config": "flext_infra",
    "d": "flext_infra",
    "e": "flext_infra",
    "h": "flext_infra",
    "infra": "flext_infra",
    "m": "flext_infra",
    "p": "flext_infra",
    "r": "flext_infra",
    "s": "flext_infra",
    "settings": "flext_infra",
    "t": "flext_infra",
    "u": "flext_infra",
    "x": "flext_infra",
}
__all__ = (
    "c",
    "config",
    "d",
    "e",
    "h",
    "infra",
    "m",
    "p",
    "r",
    "s",
    "settings",
    "t",
    "u",
    "x",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
