"""Pure Pydantic settings declarations for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar, Literal

from flext_cli import m
from flext_core import FlextSettingsConfig
from pydantic_settings import BaseSettings

from flext_infra import c, t


class FlextInfraModelsSettings:
    """Private namespace for validated settings payloads."""

    class InfraSettings(BaseSettings):
        """Validated process-start settings owned by flext-infra."""

        # Validate every external alias before singleton export.
        model_config: ClassVar[FlextSettingsConfig.SettingsConfigDict] = (
            FlextSettingsConfig.SettingsConfigDict(
                env_prefix="",
                env_ignore_empty=True,
                enable_decoding=False,
                case_sensitive=True,
                populate_by_name=True,
                frozen=True,
                extra="forbid",
            )
        )

        standalone: bool = m.Field(
            default=False,
            validation_alias="FLEXT_STANDALONE",
            description="Force standalone mode and skip workspace auto-detection.",
        )
        git_command_timeout_seconds: int = m.Field(
            default=120,
            ge=1,
            le=3600,
            validation_alias="FLEXT_INFRA_GIT_COMMAND_TIMEOUT_SECONDS",
            description="Deadline in seconds for bounded native Git commands.",
        )
        repository_root: Path | None = m.Field(
            default=None,
            validation_alias="FLEXT_REPOSITORY_ROOT",
            description="Explicit repository root for dependency orchestration.",
        )
        github_actions: (
            Literal[c.ParserBooleanToken.TRUE, c.ParserBooleanToken.FALSE] | None
        ) = m.Field(
            default=None,
            validation_alias="GITHUB_ACTIONS",
            description="Actual hosted-runner signal used before host-path election.",
        )
        profile: bool = m.Field(
            default=False,
            validation_alias="FLEXT_INFRA_PROFILE",
            description=(
                "Measure generation, modification, captured checks and tests through "
                "the shared profilers without changing operation, status or deadline."
            ),
        )
        profile_output: Path | None = m.Field(
            default=None,
            validation_alias="FLEXT_INFRA_PROFILE_OUTPUT",
            description=(
                "Destination of the CLI command profile; the invoking verb declares "
                "it (required when profiling is enabled)."
            ),
        )
        profile_children: bool = m.Field(
            default=False,
            validation_alias="FLEXT_INFRA_PROFILE_CHILDREN",
            description=(
                "Profile child consumers independently of parent profiling, "
                "using the invoking verb's declared profile destination."
            ),
        )

        use_https: bool = m.Field(
            default=False,
            validation_alias="FLEXT_USE_HTTPS",
            description="Prefer HTTPS repository URLs during dependency sync.",
        )
        github_head_ref: str | None = m.Field(
            default=None,
            validation_alias="GITHUB_HEAD_REF",
            description="GitHub Actions head ref for dependency sync.",
        )
        github_ref_name: str | None = m.Field(
            default=None,
            validation_alias="GITHUB_REF_NAME",
            description="GitHub Actions ref name for dependency sync.",
        )
        uv_executable: str | None = m.Field(
            default=None,
            validation_alias="UV",
            description="uv launcher path resolved for dependency orchestration.",
        )
        toolchain_repair_tool: t.NonEmptyStr | None = m.Field(
            default=None,
            validation_alias="FLEXT_INFRA_TOOLCHAIN_REPAIR_TOOL",
            description=(
                "Explicit declared tool selected by codegen mise-repair; unset refuses "
                "installation repair before effects."
            ),
        )
        runtime_root: Path | None = m.Field(
            default=None,
            validation_alias="RUNTIME_ROOT",
            description=(
                "Declared runtime root whose environment executes the target "
                "checkout's code; the generated Makefile exports its "
                "RUNTIME_ROOT. Undeclared, the owner derives the checkout's "
                "Git root."
            ),
        )
        virtual_env: str | None = m.Field(
            default=None,
            validation_alias="VIRTUAL_ENV",
            description="Active virtualenv root for promoted Python commands.",
        )
        dispatch_what: str | None = m.Field(
            default=None,
            validation_alias="WHAT",
            description="Make-dispatch WHAT verb for promoted commands.",
        )
        flext_command_dispatched: str | None = m.Field(
            default=None,
            validation_alias="FLEXT_COMMAND_DISPATCHED",
            description="Dispatcher marker exported to a promoted command.",
        )
        flext_command_path: str | None = m.Field(
            default=None,
            validation_alias="FLEXT_COMMAND_PATH",
            description="Resolved path of the promoted command being dispatched.",
        )
        system_path: str | None = m.Field(
            default=None,
            validation_alias="PATH",
            description="Process PATH captured for isolated subprocess builds.",
        )
        sonar_token: t.SecretStr | None = m.Field(
            default=None,
            validation_alias="SONAR_TOKEN",
            description=(
                "SonarCloud web API token; required only by the explicit "
                "sonarcloud-sync verb, never read from any other source."
            ),
        )


__all__: list[str] = ["FlextInfraModelsSettings"]
