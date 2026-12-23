"""Gate vocabulary contract: one SSOT, every gate reachable.

``c.Infra.GATE_TOOLS_BY_KIND`` owns the gate ids; the registry classes
declare their ids from the same constants and the `make check` vocabulary
is derived from it, so the surfaces cannot diverge.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from flext_infra.check import FlextInfraGateRegistry
from flext_infra.gates import FlextInfraGatesDuplication
from tests import c, tm


class TestsFlextInfraGateRegistry:
    """Tests for ``FlextInfraGateRegistry``."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_every_allowed_gate_resolves_in_registry() -> None:
        """Test every allowed gate resolves in registry."""
        registry = FlextInfraGateRegistry.default()
        for gate_id in c.Infra.ALLOWED_GATES:
            gate_cls = registry.get(gate_id)
            tm.ok(gate_cls is not None)
            tm.ok(gate_cls is not None and gate_cls.gate_id == gate_id)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_check_vocabulary_is_the_whole_registry() -> None:
        """Every registered gate checks read-only, the formatters included."""
        tm.that(frozenset(c.Infra.CANONICAL_GATE_IDS), eq=c.Infra.ALLOWED_GATES)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_default_and_fixable_are_subsets_of_check_vocabulary() -> None:
        """Default, CI, commit and fixable gates stay in the check vocabulary."""
        make = config.Infra.codegen.make
        allowed = frozenset(make.check_gates_allowed)
        tm.ok(frozenset(make.check_gates_default) <= allowed)
        tm.ok(frozenset(make.pre_commit_check_gates) <= allowed)
        tm.ok(frozenset(make.check_gates_ci) <= allowed)
        tm.that(
            frozenset(c.Infra.CANONICAL_FIXABLE_GATE_IDS)
            <= frozenset(c.Infra.CANONICAL_GATE_IDS),
            eq=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_fixable_gate_vocabulary_matches_the_registry() -> None:
        """The Make fixable-gate vocabulary equals the gates that declare can_fix.

        `make check` routes fixes through `check run --fix`. Without a
        gate selector that run executes EVERY gate, including the type
        checker, which cannot fix anything -- the verb timed out (exit 124).

        Runtime contract: the phases of `make check` own tools by intent. The
        formatting phase owns ruff format plus the fmt_gates writers such as
        markdown-format, the fix phase runs configured repairs, and the check
        phase is read-only: it runs every gate's read-only side, including
        ``format --check``, and `format` stays out of FIXABLE (fix never
        formats).
        """
        registry = FlextInfraGateRegistry.default()
        mutating = {
            gate_id
            for gate_id in c.Infra.ALLOWED_GATES
            if (gate_cls := registry.get(gate_id)) is not None and gate_cls.can_fix
        }
        # The fix phase of `make check` owns every mutating check-gate EXCEPT
        # the fmt-owned formatters (single pass: one operation per tool per phase)
        # and the upg-owned resolution-metadata repairs (ADR-030: only `make upg`
        # changes requirements, in the pass that locks).
        fmt_owned = set(config.Infra.codegen.make.fmt_gates)
        upg_owned = set(c.Infra.UPG_REPAIR_GATE_IDS)
        tm.that(
            set(config.Infra.codegen.make.check_gates_fixable),
            eq=mutating - fmt_owned - upg_owned,
        )
        tm.ok(upg_owned <= mutating)
        tm.ok(c.Infra.DEPS in upg_owned)
        tm.ok(fmt_owned & set(c.Infra.CANONICAL_GATE_IDS) <= mutating)
        tm.ok(fmt_owned <= mutating)
        # `format` applies only in the formatting phase of `make check`; the
        # checks run its read-only side, and fix never formats.
        tm.ok(c.Infra.FORMAT not in c.Infra.CANONICAL_FIXABLE_GATE_IDS)
        tm.ok(c.Infra.FORMAT in c.Infra.CANONICAL_GATE_IDS)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_a_sequential_budget_sums_every_gate() -> None:
        """A complete check sums its gates while a concurrent route keeps the max."""
        gates = config.Infra.codegen.make.check_gates_default
        registry = FlextInfraGateRegistry.default()
        root = Path.cwd()
        per_gate = [
            tm.not_none(registry.create(gate, root)).check_budget_seconds(root)
            for gate in gates
        ]
        tm.that(registry.check_budget_seconds(gates, (root,)), eq=max(per_gate))
        tm.that(
            registry.check_budget_seconds(gates, (root,), sequential=True),
            eq=sum(per_gate),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_registry_exposes_the_canonical_gate() -> None:
        """Test registry exposes the canonical gate."""
        gate = FlextInfraGateRegistry.default().create("duplication", Path.cwd())
        tm.ok(isinstance(gate, FlextInfraGatesDuplication))
