# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_cli import d, e, h, r, x

    from flext_infra._config import FlextInfraConfig, config
    from flext_infra._settings import FlextInfraSettings, settings
    from flext_infra.api import FlextInfra, infra
    from flext_infra.base import FlextInfraServiceBase, s
    from flext_infra.base_selection import FlextInfraProjectSelectionServiceBase
    from flext_infra.cli import FlextInfraCli
    from flext_infra.config import FlextInfraFlextInfraConfig
    from flext_infra.conform import FlextInfraFlextInfraConform
    from flext_infra.constants import FlextInfraConstants, c
    from flext_infra.cprofile import FlextInfraFlextInfraCprofile
    from flext_infra.git import FlextInfraGitService
    from flext_infra.make_contract import FlextInfraConfigMakeContract
    from flext_infra.models import FlextInfraModels, m
    from flext_infra.preview import FlextInfraFlextInfraPreview
    from flext_infra.promoted import FlextInfraPromoted
    from flext_infra.protocols import FlextInfraProtocols, p
    from flext_infra.protocols_bootstrap import (
        annotation_reference_only,
        consolidate_protocol_owners,
        declared_protocol_package,
        is_source_bootstrap_owned,
        merge_class_lineages,
        normalize_model_alias_tree,
        normalize_protocol_source,
        plan_protocol_facades,
        plan_protocol_family_inits,
    )
    from flext_infra.pytest import FlextInfraFlextInfraPytest
    from flext_infra.pytest_profile import FlextInfraPytestProfile
    from flext_infra.syntax_tree import FlextInfraSyntaxTree
    from flext_infra.test_runner import FlextInfraTestRunner
    from flext_infra.typings import FlextInfraTypes, t
    from flext_infra.utilities import FlextInfraUtilities, u
    from flext_infra.version import (
        FlextInfraVersion,
        __author__,
        __author_email__,
        __description__,
        __license__,
        __title__,
        __url__,
        __version__,
        __version_info__,
    )
    from flext_infra.worktree import FlextInfraWorktreeService


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfra": ".api",
    "FlextInfraCli": ".cli",
    "FlextInfraConfig": "._config",
    "FlextInfraConfigMakeContract": ".make_contract",
    "FlextInfraConstants": ".constants",
    "FlextInfraFlextInfraConfig": ".config",
    "FlextInfraFlextInfraConform": ".conform",
    "FlextInfraFlextInfraCprofile": ".cprofile",
    "FlextInfraFlextInfraPreview": ".preview",
    "FlextInfraFlextInfraPytest": ".pytest",
    "FlextInfraGitService": ".git",
    "FlextInfraModels": ".models",
    "FlextInfraProjectSelectionServiceBase": ".base_selection",
    "FlextInfraPromoted": ".promoted",
    "FlextInfraProtocols": ".protocols",
    "FlextInfraPytestProfile": ".pytest_profile",
    "FlextInfraServiceBase": ".base",
    "FlextInfraSettings": "._settings",
    "FlextInfraSyntaxTree": ".syntax_tree",
    "FlextInfraTestRunner": ".test_runner",
    "FlextInfraTypes": ".typings",
    "FlextInfraUtilities": ".utilities",
    "FlextInfraVersion": ".version",
    "FlextInfraWorktreeService": ".worktree",
    "__author__": ".version",
    "__author_email__": ".version",
    "__description__": ".version",
    "__license__": ".version",
    "__title__": ".version",
    "__url__": ".version",
    "__version__": ".version",
    "__version_info__": ".version",
    "annotation_reference_only": ".protocols_bootstrap",
    "c": ".constants",
    "config": "._config",
    "consolidate_protocol_owners": ".protocols_bootstrap",
    "d": "flext_cli",
    "declared_protocol_package": ".protocols_bootstrap",
    "e": "flext_cli",
    "h": "flext_cli",
    "infra": ".api",
    "is_source_bootstrap_owned": ".protocols_bootstrap",
    "m": ".models",
    "merge_class_lineages": ".protocols_bootstrap",
    "normalize_model_alias_tree": ".protocols_bootstrap",
    "normalize_protocol_source": ".protocols_bootstrap",
    "p": ".protocols",
    "plan_protocol_facades": ".protocols_bootstrap",
    "plan_protocol_family_inits": ".protocols_bootstrap",
    "r": "flext_cli",
    "s": ".base",
    "settings": "._settings",
    "t": ".typings",
    "u": ".utilities",
    "x": "flext_cli",
}
__all__ = (
    "FlextInfra",
    "FlextInfraCli",
    "FlextInfraConfig",
    "FlextInfraConfigMakeContract",
    "FlextInfraConstants",
    "FlextInfraFlextInfraConfig",
    "FlextInfraFlextInfraConform",
    "FlextInfraFlextInfraCprofile",
    "FlextInfraFlextInfraPreview",
    "FlextInfraFlextInfraPytest",
    "FlextInfraGitService",
    "FlextInfraModels",
    "FlextInfraProjectSelectionServiceBase",
    "FlextInfraPromoted",
    "FlextInfraProtocols",
    "FlextInfraPytestProfile",
    "FlextInfraServiceBase",
    "FlextInfraSettings",
    "FlextInfraSyntaxTree",
    "FlextInfraTestRunner",
    "FlextInfraTypes",
    "FlextInfraUtilities",
    "FlextInfraVersion",
    "FlextInfraWorktreeService",
    "__author__",
    "__author_email__",
    "__description__",
    "__license__",
    "__title__",
    "__url__",
    "__version__",
    "__version_info__",
    "annotation_reference_only",
    "c",
    "config",
    "consolidate_protocol_owners",
    "d",
    "declared_protocol_package",
    "e",
    "h",
    "infra",
    "is_source_bootstrap_owned",
    "m",
    "merge_class_lineages",
    "normalize_model_alias_tree",
    "normalize_protocol_source",
    "p",
    "plan_protocol_facades",
    "plan_protocol_family_inits",
    "r",
    "s",
    "settings",
    "t",
    "u",
    "x",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
