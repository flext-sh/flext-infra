"""Behavior tests for the public ``t`` typing facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, config, t, tm, u


class TestsFlextInfraTypingsInfra:
    """Validate public adapters exposed by ``t``."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_typing_adapters_do_not_open_cli_utilities(
        tmp_path: Path, suite_runtime_root: Path
    ) -> None:
        """The installed typing facade validates in a fresh interpreter."""
        tm.that(
            u.Tests.run_lazy_init_probe(
                "import sys\n"
                "from flext_infra import t\n"
                "assert t.Infra.INFRA_MAPPING_ADAPTER.validate_python({'ok': True})\n"
                "print('flext_cli.utilities' in sys.modules)\n",
                cwd=tmp_path,
                runtime_root=suite_runtime_root,
            ),
            eq=["False"],
        )

    @staticmethod
    def test_infra_json_adapters_keep_native_schema_and_identity() -> None:
        """Each published adapter keeps the native schema and its one instance."""
        mapping = t.Infra.INFRA_MAPPING_ADAPTER
        sequence = t.Infra.INFRA_SEQ_ADAPTER
        tm.ok(mapping is t.Infra.INFRA_MAPPING_ADAPTER)
        tm.ok(sequence is t.Infra.INFRA_SEQ_ADAPTER)
        tm.that(mapping.json_schema(), eq=u.json_mapping_adapter().json_schema())
        tm.that(sequence.json_schema(), eq=u.json_list_adapter().json_schema())
        tm.that(sequence.validate_python([{"ok": True}, 1]), eq=[{"ok": True}, 1])
        with FlextInfraTestRunner.nodes.raises(c.ValidationError):
            mapping.validate_python(["not a mapping"])
        with FlextInfraTestRunner.nodes.raises(c.ValidationError):
            sequence.validate_python({"not": "a sequence"})

    @staticmethod
    def test_infra_name_adapters_keep_canonical_validators() -> None:
        """Distribution and requirement adapters retain PEP 503 identities."""
        tm.that(
            t.Infra.DISTRIBUTION_NAME_ADAPTER.validate_python("Flext_Core"),
            eq="flext-core",
        )
        tm.that(
            t.Infra.REQUIREMENT_NAME_ADAPTER.validate_python("Flext_Core[test]>=1"),
            eq="flext-core",
        )
        with FlextInfraTestRunner.nodes.raises(c.ValidationError):
            t.Infra.REQUIREMENT_NAME_ADAPTER.validate_python("Flext_Core[")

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
        with FlextInfraTestRunner.nodes.raises(c.ValidationError):
            u.json_mapping_adapter().validate_python(["not", "a", "mapping"])
        with FlextInfraTestRunner.nodes.raises(c.ValidationError):
            u.json_value_adapter().validate_python(Path("not-json"))
        with FlextInfraTestRunner.nodes.raises(c.ValidationError):
            u.str_sequence_adapter().validate_python([{"not": "a string"}])

    @staticmethod
    def test_infra_mapping_adapter_validates_real_workspace_payload() -> None:
        """Test infra mapping adapter validates real workspace payload."""
        python_version = config.Infra.codegen.toolchain.python_version
        payload = t.Infra.INFRA_MAPPING_ADAPTER.validate_python({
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
        values = t.Infra.STR_SEQ_ADAPTER.validate_python(("flext-core", "flext-infra"))

        tm.that(list(values), eq=["flext-core", "flext-infra"])

    @staticmethod
    def test_container_mapping_adapter_accepts_paths_and_scalars() -> None:
        """Test container mapping adapter accepts paths and scalars."""
        payload = t.Infra.CONTAINER_MAPPING_ADAPTER.validate_python({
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
        with FlextInfraTestRunner.nodes.raises(c.ValidationError):
            t.Infra.CONTAINER_MAPPING_ADAPTER.validate_python({
                "root": Path("/var/lib/flext"),
                "settings": {"enabled": True},
            })
