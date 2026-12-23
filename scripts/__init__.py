# AUTO-GENERATED FILE — Regenerate with: make check
"""Scripts package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra import (
        annotation_reference_only,
        c,
        config,
        consolidate_protocol_owners,
        d,
        declared_protocol_package,
        e,
        h,
        infra,
        is_source_bootstrap_owned,
        m,
        merge_class_lineages,
        normalize_model_alias_tree,
        normalize_protocol_source,
        p,
        plan_protocol_facades,
        plan_protocol_family_inits,
        r,
        s,
        settings,
        t,
        u,
        x,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "annotation_reference_only": "flext_infra",
    "c": "flext_infra",
    "config": "flext_infra",
    "consolidate_protocol_owners": "flext_infra",
    "d": "flext_infra",
    "declared_protocol_package": "flext_infra",
    "e": "flext_infra",
    "h": "flext_infra",
    "infra": "flext_infra",
    "is_source_bootstrap_owned": "flext_infra",
    "m": "flext_infra",
    "merge_class_lineages": "flext_infra",
    "normalize_model_alias_tree": "flext_infra",
    "normalize_protocol_source": "flext_infra",
    "p": "flext_infra",
    "plan_protocol_facades": "flext_infra",
    "plan_protocol_family_inits": "flext_infra",
    "r": "flext_infra",
    "s": "flext_infra",
    "settings": "flext_infra",
    "t": "flext_infra",
    "u": "flext_infra",
    "x": "flext_infra",
}
__all__ = (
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
