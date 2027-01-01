"""Explicit registry of the workspace check gates.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from flext_infra import c, p, r, t, u
from flext_infra.gates import (
    FlextInfraGatesBandit,
    FlextInfraGatesCodemod,
    FlextInfraGatesConflictMarkers,
    FlextInfraGatesCubic,
    FlextInfraGatesDeps,
    FlextInfraGatesDirenv,
    FlextInfraGatesDuplication,
    FlextInfraGatesEnforcementCatalog,
    FlextInfraGatesFreshImport,
    FlextInfraGatesIndexDeclarations,
    FlextInfraGatesLayout,
    FlextInfraGatesLocCap,
    FlextInfraGatesMarkdown,
    FlextInfraGatesMarkdownCode,
    FlextInfraGatesMarkdownFormat,
    FlextInfraGatesProjectModule,
    FlextInfraGatesPydanticCensus,
    FlextInfraGatesPyrefly,
    FlextInfraGatesReleaseNotes,
    FlextInfraGatesRuffFormat,
    FlextInfraGatesRuffLint,
    FlextInfraGatesRuntimeIntegrity,
    FlextInfraGatesSmells,
)

if TYPE_CHECKING:
    from flext_infra.gates import FlextInfraGates


class FlextInfraGateRegistry:
    """Explicit gate registry mapping gate IDs to gate classes."""

    def __init__(
        self,
        *,
        runners: Mapping[str, p.Cli.CommandRunner] | None = None,
        project_gates: Sequence[p.Infra.MakeProjectCheckGateSpec] = (),
    ) -> None:
        """Build the gate-id to gate-class mapping used by check execution.

        ``c.Infra.GATE_TOOLS_BY_KIND`` owns built-in vocabulary; the repository's
        typed ``project_check_gates`` owns its native module extensions. The
        registry is their exact union and rejects collisions. Two classes
        claiming one id remain a registration defect that fails the registry
        before a single gate can run, never a gate that silently cannot be
        reached through ``make check``.

        Raises:
            ValueError: If gate registry declares duplicate gate ids.

        """
        classes = self._gate_classes()
        self._gates: MutableMapping[str, type[FlextInfraGates]] = {
            gate_cls.gate_id: gate_cls for gate_cls in classes
        }
        if len(self._gates) != len(classes):
            msg = "gate registry declares duplicate gate ids"
            raise ValueError(msg)
        for declaration in project_gates:
            if declaration.name in self._gates:
                msg = f"gate registry declares duplicate gate id: {declaration.name}"
                raise ValueError(msg)
            self._gates[declaration.name] = type(
                declaration.name,
                (FlextInfraGatesProjectModule,),
                {
                    "gate_id": declaration.name,
                    "gate_name": declaration.name,
                    "check_module_command_prefix": (
                        declaration.module,
                        *declaration.arguments,
                    ),
                    "check_timeout": declaration.timeout_seconds,
                },
            )
        self._runners = dict(runners or {})

    @property
    def gate_ids(self) -> t.StrTuple:
        """Exact built-in and repository-declared gate vocabulary."""
        return tuple(self._gates)

    def applicable_gate_ids(
        self,
        gate_ids: Sequence[str],
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> t.StrTuple:
        """Elect applicability through each registered gate's existing owner.

        Returns:
            The gate identifiers selected for the project directory.

        """
        return tuple(
            gate_id
            for gate_id in gate_ids
            if self._gates[gate_id](project_dir).selected_for(project_dir, ctx)
        )

    @staticmethod
    def _gate_classes() -> tuple[type[FlextInfraGates], ...]:
        """Return the runtime gate classes registered for workspace checks.

        Returns:
            The runtime gate classes registered for workspace checks.

        """
        return (
            FlextInfraGatesRuntimeIntegrity,
            FlextInfraGatesRuffLint,
            FlextInfraGatesConflictMarkers,
            FlextInfraGatesDeps,
            FlextInfraGatesRuffFormat,
            FlextInfraGatesPyrefly,
            FlextInfraGatesPydanticCensus,
            FlextInfraGatesBandit,
            FlextInfraGatesMarkdown,
            FlextInfraGatesMarkdownFormat,
            FlextInfraGatesMarkdownCode,
            FlextInfraGatesLocCap,
            FlextInfraGatesEnforcementCatalog,
            FlextInfraGatesFreshImport,
            FlextInfraGatesLayout,
            FlextInfraGatesIndexDeclarations,
            FlextInfraGatesSmells,
            FlextInfraGatesCodemod,
            FlextInfraGatesDirenv,
            FlextInfraGatesDuplication,
            FlextInfraGatesCubic,
            FlextInfraGatesReleaseNotes,
        )

    def get(self, gate_id: str) -> type[FlextInfraGates] | None:
        """Return the registered gate class for one gate id, when present.

        Returns:
            The registered gate class for one gate id, when present.

        """
        return self._gates.get(gate_id)

    def check_budget_seconds(
        self,
        gate_ids: Sequence[str],
        project_dirs: Sequence[Path],
        *,
        sequential: bool = False,
    ) -> int:
        """Declared check budget of the selected gates over the projects.

        Each registered gate owns its budget reader, so a project-dependent
        budget is read from the same owner the run uses. A concurrent route is
        bounded by the largest single gate; a route executing every gate in
        sequence (a complete check) is bounded by their sum.

        Returns:
            The maximum (or, when ``sequential``, the sum) of gate runner
            budgets, in seconds.

        Raises:
            ValueError: If a selected gate is unregistered or no budget is selected.

        """
        budgets: list[int] = []
        for gate_id in gate_ids:
            for project_dir in project_dirs:
                gate = self.create(gate_id, project_dir)
                if gate is None:
                    msg = f"unregistered gate has no check budget: {gate_id}"
                    raise ValueError(msg)
                budgets.append(gate.check_budget_seconds(project_dir))
        if not budgets:
            msg = "check budget requires at least one gate and one project"
            raise ValueError(msg)
        return sum(budgets) if sequential else max(budgets)

    def delegated_lint_rules(
        self,
        owners: Mapping[str, str],
        *,
        check_gates: Sequence[str],
        repair_gates: Sequence[str],
    ) -> t.StrTuple:
        """Derive native delegation only for elected checking and repair owners.

        Returns:
            Declared rules whose registered owner remains in both contracts.

        Raises:
            ValueError: If an owner is unknown, self-owned, or not elected with
                a native checking and repair implementation.

        """
        for rule, owner in owners.items():
            elected = owner in check_gates and owner in repair_gates
            if not (self._native_repair_owner(owner) and elected):
                msg = (
                    f"Ruff rule {rule} requires an elected native check/repair "
                    f"owner: {owner}"
                )
                raise ValueError(msg)
        return tuple(sorted(owners))

    def _native_repair_owner(self, owner: str) -> bool:
        """Whether one gate natively checks and repairs individual files.

        Returns:
            Whether ``owner`` is a declared file gate with a repair contract
            other than the Ruff lint gate itself.

        """
        gate = self.get(owner)
        declared_file_gate = (
            owner in c.Infra.ALLOWED_GATES and owner in c.Infra.CANONICAL_FILE_GATE_IDS
        )
        repairable = gate is not None and gate.can_fix
        return owner != c.Infra.LINT and declared_file_gate and repairable

    def runtime_identity(
        self,
        gate_ids: Sequence[str],
        *,
        installed_identity: str,
    ) -> p.Result[str]:
        """Fingerprint the availability and content of declared native scanners.

        Python module tools are bound by the shared installed-distribution owner.
        A missing binary contributes to the identity. The native checker elects
        applicable gates and reports any tool missing for a gate it executes.

        Returns:
            An opaque digest of the observed external executable identities.

        """
        observed: list[str] = []
        for gate_id in gate_ids:
            gate = self.get(gate_id)
            if gate is None:
                return r[str].fail(
                    f"unregistered gate has no runtime identity: {gate_id}"
                )
            if not gate.scanner_binary:
                continue
            executable = gate.resolve_binary()
            if executable is None:
                observed.append(f"{gate_id}:{gate.scanner_binary}:absent")
                continue
            content = u.Cli.files_read_binary(executable)
            if content.failure:
                return r[str].from_failure(content)
            observed.append(
                f"{gate_id}:{gate.scanner_binary}:{u.Cli.sha256_bytes(content.value)}",
            )
        return r[str].ok(
            u.Cli.sha256_content(
                "\n".join((installed_identity, *observed)),
            )
        )

    def create(self, gate_id: str, repository_root: Path) -> FlextInfraGates | None:
        """Instantiate one registered gate for ``repository_root`` when available.

        Returns:
            The resulting ``FlextInfraGates | None``.

        """
        gate_cls = self._gates.get(gate_id)
        if gate_cls is None:
            return None
        runner = self._runners.get(gate_id)
        if runner is None:
            return gate_cls(repository_root)
        return gate_cls(repository_root, runner=runner)

    @classmethod
    def default(cls) -> FlextInfraGateRegistry:
        """Return the default registry instance for workspace checks.

        Returns:
            The default registry instance for workspace checks.

        """
        return cls()


__all__: list[str] = ["FlextInfraGateRegistry"]
