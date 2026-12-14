"""Behavior tests for the public ``t`` typing facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import flext_infra
from flext_infra import _typings, config
from tests import c, t, tm, u


class TestsFlextInfraTypingsInfra:
    """Validate public adapters exposed by ``t``."""

    @staticmethod
    def test_json_mapping_adapter_validates_nested_cli_payload() -> None:
        """Test json mapping adapter validates nested cli payload."""
        payload = u.json_mapping_adapter().validate_python({
            "tool": {"name": "infra"},
            "enabled": True,
        })

        tm.that(payload["enabled"], eq=True)
        tm.that(payload["tool"], eq={"name": "infra"})

    @staticmethod
    def test_json_list_adapter_validates_mixed_cli_values() -> None:
        """Test json list adapter validates mixed cli values."""
        items = u.json_list_adapter().validate_python(["infra", 1, True])

        expected: t.JsonList = ["infra", 1, True]
        tm.that(list(items), eq=expected)

    @staticmethod
    def test_public_adapters_reuse_instances_and_reject_bad_shapes() -> None:
        """Cached owner adapters retain validation rather than normalizing failures."""
        tm.ok(u.json_mapping_adapter() is u.json_mapping_adapter())
        tm.ok(u.json_list_adapter() is u.json_list_adapter())
        tm.ok(u.json_value_adapter() is u.json_value_adapter())
        tm.ok(u.str_sequence_adapter() is u.str_sequence_adapter())
        with flext_infra.FlextInfraTestRunner.nodes.raises(c.ValidationError):
            u.json_mapping_adapter().validate_python(["not", "a", "mapping"])
        with flext_infra.FlextInfraTestRunner.nodes.raises(c.ValidationError):
            u.json_value_adapter().validate_python(Path("not-json"))
        with flext_infra.FlextInfraTestRunner.nodes.raises(c.ValidationError):
            u.str_sequence_adapter().validate_python([{"not": "a string"}])

    @staticmethod
    def test_infra_mapping_adapter_validates_real_workspace_payload() -> None:
        """Test infra mapping adapter validates real workspace payload."""
        python_version = config.Infra.codegen.toolchain.python_version
        payload = _typings.FlextInfraTypesAdapters.MAPPING.validate_python({
            "python": {"version": python_version},
            "paths": ["src", "tests"],
            "enabled": True,
        })

        tm.that(payload["python"], eq={"version": python_version})
        tm.that(payload["paths"], eq=["src", "tests"])
        tm.that(payload["enabled"], eq=True)

    @staticmethod
    def test_str_seq_adapter_validates_project_name_sequences() -> None:
        """Test str seq adapter validates project name sequences."""
        values = _typings.FlextInfraTypesAdapters.STR_SEQ.validate_python((
            "flext-core",
            "flext-infra",
        ))

        tm.that(list(values), eq=["flext-core", "flext-infra"])

    @staticmethod
    def test_container_mapping_adapter_accepts_paths_and_scalars() -> None:
        """Test container mapping adapter accepts paths and scalars."""
        payload = u.type_adapter(Mapping[str, t.Scalar | Path]).validate_python({
            "root": Path("/var/lib/flext"),
            "enabled": True,
            "retries": 3,
        })

        tm.that(payload["root"], eq=Path("/var/lib/flext"))
        tm.that(payload["enabled"], eq=True)
        tm.that(payload["retries"], eq=3)

    @staticmethod
    def test_container_mapping_adapter_rejects_nested_mapping() -> None:
        """Test container mapping adapter rejects nested mapping."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(c.ValidationError):
            u.type_adapter(Mapping[str, t.Scalar | Path]).validate_python({
                "root": Path("/var/lib/flext"),
                "settings": {"enabled": True},
            })
