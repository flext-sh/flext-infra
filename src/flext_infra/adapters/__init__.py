"""Adapters for native tools used by flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.adapters.model_envelope import FlextInfraModelEnvelopeAdapter

_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraModelEnvelopeAdapter": ".model_envelope",
}
__all__ = ("FlextInfraModelEnvelopeAdapter",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
