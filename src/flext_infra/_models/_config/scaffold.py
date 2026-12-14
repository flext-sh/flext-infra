"""Project scaffold specification models.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import Annotated

from flext_cli import m

from flext_infra import _typings, c, t
from flext_infra._models._config import FlextInfraModelsConfigContract


class FlextInfraModelsConfigScaffold:
    """Project scaffold specification models."""

    class ScaffoldBuildSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Configured Python build backend for newly scaffolded projects."""

        backend: Annotated[t.NonEmptyStr, m.Field(description="PEP 517 backend")]
        requirements: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(min_length=1, description="Build-system requirements"),
        ]

    class ScaffoldConfigBaseSpec(FlextInfraModelsConfigContract.ConfigContract):
        """One upstream config base a generated ``_config.py`` may compose."""

        distribution: Annotated[
            t.NonEmptyStr,
            m.Field(description="Distribution owning the base"),
        ]
        module: Annotated[
            t.NonEmptyStr,
            m.Field(description="Import module exposing the base"),
        ]
        class_name: Annotated[
            t.NonEmptyStr,
            m.Field(description="Config base class name"),
        ]
        settings_class_name: Annotated[
            t.NonEmptyStr,
            m.Field(description="Settings base class name in the same module"),
        ]

    class ScaffoldProjectSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Project metadata policy for newly scaffolded distributions."""

        readme: Annotated[t.NonEmptyStr, m.Field(description="PEP 621 readme path")]
        supported_licenses: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(min_length=1, description="Licenses with complete templates"),
        ]
        classifiers: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(min_length=1, description="Default PyPI classifiers"),
        ]
        keywords: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(description="Default project keywords"),
        ] = ()
        copyright_year: Annotated[
            int,
            m.Field(
                ge=2025,
                description=(
                    "LICENSE/NOTICE year for existing-tree ProjectSpec. "
                    "Override scaffold.project.copyright_year; gen must not "
                    "use the clock."
                ),
            ),
        ]
        dev: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(
                min_length=1,
                description="Canonical development and validation requirements",
            ),
        ]
        retired_dev: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(
                description="Development distributions retired from managed groups"
            ),
        ] = ()
        required_flext_dev: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(
                min_length=1,
                description=(
                    "Development suppliers required only by internal FLEXT projects"
                ),
            ),
        ]
        config_bases: Annotated[
            t.DocumentInput[
                tuple[
                    FlextInfraModelsConfigScaffold.ScaffoldConfigBaseSpec,
                    ...,
                ]
            ],
            m.Field(
                min_length=1,
                description=(
                    "Config base classes in precedence order; a project composes "
                    "the first one whose distribution it depends on"
                ),
            ),
        ]

        @m.field_validator("dev", "required_flext_dev")
        @classmethod
        def validate_requirements(
            cls, requirements: tuple[str, ...]
        ) -> tuple[str, ...]:
            """Validate declared development policy before any dependency writer runs.

            Returns:
                The original requirements, retaining markers, extras and sources.

            """
            for requirement in requirements:
                _typings.FlextInfraTypesAdapters.REQUIREMENT.validate_python(
                    requirement
                )
            return requirements

    class ScaffoldPingExampleSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Values for the functional ping example created only by codegen new."""

        command_name: Annotated[
            t.NonEmptyStr,
            m.Field(description="Public CLI command"),
        ]
        help_text: Annotated[
            t.NonEmptyStr,
            m.Field(description="Public CLI command help"),
        ]
        success_message: Annotated[
            t.NonEmptyStr,
            m.Field(description="CLI success message"),
        ]
        enabled_default: Annotated[
            bool,
            m.Field(description="Default runtime enablement"),
        ]
        reply: Annotated[t.NonEmptyStr, m.Field(description="Enabled ping response")]
        disabled_reply: Annotated[
            t.NonEmptyStr,
            m.Field(description="Disabled ping response"),
        ]

    class ScaffoldGitignoreSectionSpec(FlextInfraModelsConfigContract.ConfigContract):
        """One configured section of the generated Git ignore policy."""

        name: Annotated[t.NonEmptyStr, m.Field(description="Section heading")]
        patterns: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(min_length=1, description="Ignored path patterns"),
        ]
        profiles: Annotated[
            t.DocumentInput[tuple[t.DocumentInput[c.Infra.MakeProfile], ...]],
            m.Field(
                description=(
                    "Make profiles this section applies to; empty means every "
                    "profile (universal). Sections that only make sense at the "
                    "superproject root (subproject-directory allowlists, workspace "
                    "manifest, submodule/Beads coordination) declare "
                    "[workspace] so subprojects and standalone projects never "
                    "receive the phantom entries."
                ),
            ),
        ] = ()

    class ScaffoldDependencyProfileSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Dependencies selected by the declared upstream FLEXT facade."""

        upstream: Annotated[
            t.NonEmptyStr,
            m.Field(description="Supported upstream facade package"),
        ]
        project: Annotated[
            t.NonEmptyStr | None,
            m.Field(
                description=(
                    "Distribution receiving additional requirements; "
                    "unset selects the shared upstream profile"
                ),
            ),
        ] = None
        runtime: Annotated[
            tuple[t.NonEmptyStr, ...],
            m.Field(min_length=1, description="Runtime requirements"),
        ]
        codegen: Annotated[
            tuple[t.NonEmptyStr, ...],
            m.Field(description="Code-generation requirements"),
        ] = ()

        @m.field_validator("runtime", "codegen")
        @classmethod
        def validate_requirements(
            cls, requirements: tuple[str, ...]
        ) -> tuple[str, ...]:
            """Reject invalid PEP 508 policy before any dependency writer runs.

            Args:
                requirements: A tuple of requirement strings to validate.

            Returns:
                The validated tuple of requirement strings.

            """
            for requirement in requirements:
                _typings.FlextInfraTypesAdapters.REQUIREMENT.validate_python(
                    requirement
                )
            return requirements

    class ScaffoldSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Complete typed policy consumed only by new-project templates."""

        source_stems: t.DocumentInput[tuple[t.NonEmptyStr, ...]] = m.Field(
            description="Required component stems in every production facade family"
        )
        auxiliary_stems: t.DocumentInput[tuple[t.NonEmptyStr, ...]] = m.Field(
            description="Required component stems in every auxiliary facade family"
        )

        build: Annotated[
            FlextInfraModelsConfigScaffold.ScaffoldBuildSpec,
            m.Field(description="Build-system policy"),
        ]
        project: Annotated[
            FlextInfraModelsConfigScaffold.ScaffoldProjectSpec,
            m.Field(description="Project metadata and dependency policy"),
        ]
        ping_example: Annotated[
            FlextInfraModelsConfigScaffold.ScaffoldPingExampleSpec,
            m.Field(description="Functional scaffold example"),
        ]
        gitignore_sections: Annotated[
            t.DocumentInput[
                tuple[
                    (FlextInfraModelsConfigScaffold.ScaffoldGitignoreSectionSpec),
                    ...,
                ]
            ],
            m.Field(min_length=1, description="Generated Git ignore sections"),
        ]


__all__: list[str] = ["FlextInfraModelsConfigScaffold"]
