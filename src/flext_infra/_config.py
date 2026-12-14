"""Lazy public entry for the flext-infra config root (ADR-005/ADR-016/ADR-018).

Importing this module builds nothing. ``FlextInfraConfig`` and ``config`` are
lazy entries: the settings class resolves from :mod:`flext_infra._config_document`
on first read through the shared lazy owner, and the config root calls
``fetch_global()`` on first attribute access, the one declared singleton axiom
(ADR-016 item 6, ADR-018).

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import lazy

if TYPE_CHECKING:
    from flext_infra._config_document import FlextInfraConfig

    config: FlextInfraConfig

_CONFIG_DOCUMENT_MODULE: str = "flext_infra._config_document"


def _settings_class() -> type[FlextInfraConfig]:
    """Resolve the declaring settings class through the lazy owner.

    Returns:
        The ``FlextInfraConfig`` class declared by the config document module.

    """
    document = lazy.load(_CONFIG_DOCUMENT_MODULE)
    declared: type[FlextInfraConfig] = document.FlextInfraConfig
    return declared


class FlextInfraConfigEntry:
    """Entry that forwards reads to the validated configuration root."""

    def __getattr__(self, name: str) -> object:
        """Resolve one attribute on the published config root.

        Args:
            name: Attribute requested on the config entry.

        Returns:
            The corresponding attribute of the validated configuration.

        """
        return getattr(_settings_class().fetch_global(), name)

    def __dir__(self) -> list[str]:
        """List the published configuration's attribute names.

        Returns:
            The validated configuration's attributes.

        """
        return dir(_settings_class().fetch_global())


def __getattr__(name: str) -> type[FlextInfraConfig] | FlextInfraConfigEntry:
    """Publish one lazy module entry on first access.

    Args:
        name: Requested module attribute.

    Returns:
        The declared settings class or the lazy config entry.

    Raises:
        AttributeError: If the module publishes no such name.

    """
    if name == "FlextInfraConfig":
        settings_class = _settings_class()
        globals()[name] = settings_class
        return settings_class
    if name == "config":
        entry = FlextInfraConfigEntry()
        globals()[name] = entry
        return entry
    msg = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(msg)


__all__: list[str] = ["FlextInfraConfig", "config"]
