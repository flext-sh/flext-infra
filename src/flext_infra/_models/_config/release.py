"""Release automation and override specification models.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, ClassVar, Self

from flext_cli import m

from flext_infra import c, t
from flext_infra._models._config import FlextInfraModelsConfigContract


class FlextInfraModelsConfigRelease:
    """Release automation and override specification models."""

    class ReleasePolicySpec(FlextInfraModelsConfigContract.ConfigContract):
        """The release protocol's declared data: who publishes, what bumps, where.

        Why: `ReleaseOrchestrator._build_targets` hardcoded
        `project.name.startswith("flext-")`, so any consumer of this release
        engine whose distribution is not named `flext-*` resolved zero targets
        and died with "release build selected no publishable projects".
        Publishable membership is project policy, not a naming convention.

        Unless explicit maintenance finalization is selected, `bump_types` maps
        a Conventional Commits type found in a merged
        pull-request title to the bump it earns; a type absent from the map
        releases nothing, and `!` in the title earns a minor bump. No title
        starts a major line: that takes a declared version. The Conventional
        Commits defaults are the typed default, so a consumer repository
        declares only what differs.
        """

        # The bump map is consumed as enum members by the strict release plan,
        # so the contract base's value coercion is switched off here.
        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(
            strict=True,
            frozen=True,
            extra="forbid",
            use_enum_values=False,
        )

        publishable_prefixes: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(
                description=(
                    "Distribution-name prefixes eligible for build/publish. "
                    "Empty means every resolved project is eligible."
                ),
            ),
        ] = ()
        bump_types: Annotated[
            Mapping[t.NonEmptyStr, t.DocumentInput[c.Infra.VersionBump]],
            m.Field(
                description="Conventional Commits type -> semantic version bump",
            ),
        ] = m.Field(
            default_factory=lambda: {
                "feat": c.Infra.VersionBump.MINOR,
                "fix": c.Infra.VersionBump.PATCH,
                "perf": c.Infra.VersionBump.PATCH,
            }
        )
        maintenance_line: Annotated[
            t.DocumentInput[tuple[t.NonNegativeInt, t.NonNegativeInt]] | None,
            m.Field(
                description="Permitted major/minor release line; unset is unrestricted",
            ),
        ] = None
        finalize_maintenance: Annotated[
            bool,
            m.Field(
                description=(
                    "Finalize the declared maintenance line with a patch bump "
                    "instead of deriving a new major/minor line from commit titles"
                ),
            ),
        ] = False
        publish_index: Annotated[
            bool,
            m.Field(
                description="Permit explicitly requested package index publication",
            ),
        ] = False
        publish_url: Annotated[
            t.NonEmptyStr,
            m.Field(
                description="Package index upload endpoint for verified artifacts",
            ),
        ] = c.Infra.PYPI_UPLOAD_URL
        build_constraints: Annotated[
            t.DocumentInput[
                tuple[
                    FlextInfraModelsConfigRelease.BuildConstraintSpec,
                    ...,
                ]
            ],
            m.Field(
                min_length=1,
                description=(
                    "Hash-pinned build-backend requirements every release artifact "
                    "is built with; rendered into the release policy directory at "
                    "build time"
                ),
            ),
        ]

        @m.model_validator(mode="after")
        def _validate_release_policy(self) -> Self:
            """Refuse a policy the release protocol cannot honour.

            Returns:
                The validated policy.

            Raises:
                ValueError: If finalization has no declared maintenance line, or
                    a commit type would start a major line.

            """
            if self.finalize_maintenance and self.maintenance_line is None:
                msg = "maintenance finalization requires a declared maintenance line"
                raise ValueError(msg)
            if c.Infra.VersionBump.MAJOR in self.bump_types.values():
                msg = "bump_types cannot start a major line: declare the version"
                raise ValueError(msg)
            return self

    class BuildConstraintSpec(FlextInfraModelsConfigContract.ConfigContract):
        """One hash-pinned build requirement (``uv build --require-hashes``)."""

        name: Annotated[t.NonEmptyStr, m.Field(description="Distribution name")]
        version: Annotated[t.NonEmptyStr, m.Field(description="Exact version")]
        hashes: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(min_length=1, description="Accepted sha256 digests"),
        ]

    class UvEnvironmentPlan(FlextInfraModelsConfigContract.ConfigContract):
        """One deterministic uv environment operation plan."""

        project_root: Annotated[Path, m.Field(description="Selected project root")]
        environment_root: Annotated[
            Path,
            m.Field(description="Project supplying the active .venv"),
        ]
        python_version: Annotated[
            t.NonEmptyStr,
            m.Field(description="Mise/Python version selector"),
        ]
        groups: Annotated[
            tuple[str, ...],
            m.Field(description="Ordered dependency groups synchronized by setup"),
        ]


__all__: list[str] = ["FlextInfraModelsConfigRelease"]
