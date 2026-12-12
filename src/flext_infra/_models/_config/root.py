"""Root configuration namespaces.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import Annotated, Self

from flext_cli import m

from flext_infra import t
from flext_infra._models import FlextInfraModelsDepsToolConfig
from flext_infra._models._config import (
    FlextInfraModelsConfigArtifact,
    FlextInfraModelsConfigContract,
    FlextInfraModelsConfigRelease,
    FlextInfraModelsConfigStatic,
)


class FlextInfraModelsConfigRoot:
    """Own the root configuration namespaces."""

    class Infra(FlextInfraModelsConfigContract.ConfigContract):
        """Complete flext-infra configuration namespace."""

        name: Annotated[t.NonEmptyStr, m.Field(description="Project distribution name")]
        initial_project_version: Annotated[
            t.NonEmptyStr,
            m.Field(description="Version seeded into a newly scaffolded project"),
        ]
        codegen: Annotated[
            FlextInfraModelsConfigArtifact.CodegenConfigSpec,
            m.Field(description="Unified project and workspace codegen contract"),
        ]
        tooling: Annotated[
            FlextInfraModelsDepsToolConfig.ToolConfigDocument,
            m.Field(description="Validated lint, typecheck, and scaffold policy"),
        ]
        source_scan: Annotated[
            FlextInfraModelsConfigStatic.SourceScanSpec,
            m.Field(description="Production-only source discovery contract"),
        ]
        rope: FlextInfraModelsConfigStatic.RopePreferencesSpec = m.Field(
            description="Native source-engine preference policy"
        )
        execution_budget: Annotated[
            FlextInfraModelsConfigStatic.ExecutionBudgetSpec,
            m.Field(description="CPU, memory and parallelism every run fits"),
        ]
        gate_admission: Annotated[
            FlextInfraModelsConfigStatic.GateAdmissionSpec,
            m.Field(description="Host-wide FIFO admission for heavy gates"),
        ]
        mod_evidence: Annotated[
            FlextInfraModelsConfigStatic.ModEvidenceSpec,
            m.Field(description="Native scan artifact retention for mod evidence"),
        ]
        release: Annotated[
            FlextInfraModelsConfigRelease.ReleasePolicySpec,
            m.Field(description="Release protocol policy"),
        ]
        refactor_csv_campaigns: Annotated[
            FlextInfraModelsConfigArtifact.RefactorCsvCampaignsSpec,
            m.Field(
                description="Declared CSV-driven rename campaigns for the mod verb",
            ),
        ]

        @m.model_validator(mode="after")
        def require_workers_inside_budget(self) -> Self:
            """Refuse a worker ceiling above the execution budget.

            Returns:
                The resulting ``Self``.

            Raises:
                ValueError: If a pytest or make-admission default or override
                    declares more workers than ``max_parallel``.

            """
            ceiling = self.execution_budget.max_parallel
            pytest = self.tooling.tools.pytest
            admission = self.codegen.make.admission
            declared = {
                "make.admission max_processes": admission.max_processes,
                **{
                    f"make.admission overrides.{verb} max_processes": (
                        limits.max_processes
                    )
                    for verb, limits in admission.verb_limits.items()
                },
                "pytest parallel-workers": pytest.parallel_workers,
                **{
                    f"pytest parallel-worker-overrides.{name}": override.workers
                    for name, override in pytest.parallel_worker_overrides.items()
                    if override.workers is not None
                },
            }
            for key, workers in declared.items():
                if workers > ceiling:
                    msg = (
                        f"{key} {workers} exceeds execution_budget "
                        f"max_parallel {ceiling}"
                    )
                    raise ValueError(msg)
            return self

        @m.model_validator(mode="after")
        def require_admitted_runs_inside_budget(self) -> Self:
            """Keep every concurrently admitted run inside the parallelism budget.

            ADR-032 amendment 2026-12-11 item 3: the interactive class never
            raises the host total. Each admitted run is a Make verb whose
            Python pools and xdist workers are bounded by the CPUs the
            admission prelude exports (``make.admission.max_processes`` or a
            verb override), so the batch plus interactive capacity times the
            widest declared run must fit ``execution_budget.max_parallel``.

            Returns:
                The resulting ``Self``.

            Raises:
                ValueError: If the admitted runs could exceed ``max_parallel``.

            """
            admission = self.codegen.make.admission
            widest = max((
                admission.max_processes,
                *(limits.max_processes for limits in admission.verb_limits.values()),
            ))
            runs = (
                self.gate_admission.capacity + self.gate_admission.interactive.capacity
            )
            ceiling = self.execution_budget.max_parallel
            if runs * widest > ceiling:
                msg = (
                    f"gate_admission capacity {self.gate_admission.capacity} plus "
                    f"interactive capacity {self.gate_admission.interactive.capacity} "
                    f"times {widest} CPUs per run exceeds execution_budget "
                    f"max_parallel {ceiling}"
                )
                raise ValueError(msg)
            return self

    class Root(FlextInfraModelsConfigContract.ConfigContract, frozen=False):
        """Root payload deep-merged from flext-infra config files.

        Not frozen: the ``Infra`` namespace is a read-write attribute, exactly
        as its structural protocol declares it.
        """

        Infra: Annotated[
            FlextInfraModelsConfigRoot.Infra,
            m.Field(description="Validated flext-infra namespace"),
        ]


__all__: list[str] = ["FlextInfraModelsConfigRoot"]
