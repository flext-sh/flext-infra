"""Domain models for the deps subpackage.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, MutableSequence, Sequence
from pathlib import Path
from typing import Annotated, ClassVar, Self

from flext_cli import m

from flext_infra import p, t
from flext_infra._models import (
    FlextInfraModelsDepsToml,
    FlextInfraModelsDepsToolConfig,
    FlextInfraModelsMixins,
    FlextInfraModelsWorkspace,
)
from flext_infra._models._config import (
    FlextInfraModelsConfigArtifact,
    FlextInfraModelsConfigRepository,
)

GitSourceUrlPrefixField = Annotated[
    t.NonEmptyStr | None,
    m.Field(
        alias="git-source-url-prefix",
        description="Explicit Git source URL scope",
    ),
]
GitSourceRefFromField = Annotated[
    t.NonEmptyStr | None,
    m.Field(alias="git-source-ref-from", description="Explicit reference to migrate"),
]
GitSourceRefToField = Annotated[
    t.NonEmptyStr | None,
    m.Field(alias="git-source-ref-to", description="Replacement Git reference"),
]


class FlextInfraModelsDeps(
    FlextInfraModelsDepsToolConfig,
    FlextInfraModelsDepsToml,
):
    """Models for dependency detection and modernization reporting."""

    class RequirementsProvenance(m.ImmutableValueModel):
        """Workspace provenance consulted while canonicalizing requirement lines."""

        declared_sources: Mapping[str, str] = m.Field(
            description="Declared member Git origins"
        )
        candidate_sources: Mapping[str, str] = m.Field(
            description="Selected candidate Git origins"
        )
        native_sources: Sequence[str] = m.Field(
            default=(), description="Names with explicit native UV source declarations"
        )
        override_references: Mapping[str, str] = m.Field(
            default_factory=dict,
            description=(
                "Direct reference each declared UV override elects, by canonical "
                "name; every requirement line of that name carries exactly it"
            ),
        )

    class ProjectPackagingDeclaration(m.ExternalContractModel):
        """Native packaging facts retained independently of Python export health."""

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(
            populate_by_name=True,
        )
        uv_package: bool | None = m.Field(
            default=None,
            validation_alias=m.AliasPath("tool", "uv", "package"),
            description="Explicit native UV package participation declaration",
        )
        build_backend: t.NonEmptyStr | None = m.Field(
            default=None,
            validation_alias=m.AliasPath("build-system", "build-backend"),
            description="Declared native Python build backend",
        )

    class ProjectMetadataState(m.ArbitraryTypesModel):
        """One TOML ingress retaining metadata and its native packaging declaration."""

        source: m.Cli.AtomicFileState = m.Field(
            exclude=True, description="Original TOML observation parsed here"
        )
        metadata: Annotated[
            t.Port[p.ProjectMetadata],
            m.Field(description="Original canonical PEP 621 and FLEXT metadata"),
        ]
        packaging: Annotated[
            FlextInfraModelsDeps.ProjectPackagingDeclaration,
            m.Field(description="Packaging facts from the same parsed document"),
        ]

    class RuntimeDependencyProvider(m.Value):
        """One imported package associated with an authenticated locked supplier."""

        modules: Annotated[
            t.StrTuple,
            m.Field(
                min_length=1,
                description="Native import identities supplied by metadata",
            ),
        ]
        package: Annotated[
            FlextInfraModelsWorkspace.LockedPackage,
            m.Field(description="Exact package selected by the target's native lock"),
        ]
        requirement: Annotated[
            t.NonEmptyStr,
            m.Field(
                description="Target-qualified PEP 508 requirement retaining its source"
            ),
        ]
        inputs: Annotated[
            tuple[t.Port[p.Cli.AtomicFileState], ...],
            m.Field(
                min_length=1, description="Authenticated distribution metadata states"
            ),
        ]

    class RuntimeDependencyInputs(m.Value):
        """Interpreter, lock and import-provider proof injected by the owner."""

        target_root: Annotated[Path, m.Field(description="Selected repository root")]
        python: Annotated[Path, m.Field(description="Elected consumer interpreter")]
        lock: Annotated[
            m.Cli.AtomicFileState,
            m.Field(description="Captured native UV lock of the selected runtime"),
        ]
        providers: Annotated[
            tuple[
                FlextInfraModelsDeps.RuntimeDependencyProvider,
                ...,
            ],
            m.Field(description="All matching suppliers; ambiguity is preserved"),
        ]
        development_only: Annotated[
            t.StrTuple,
            m.Field(description="Contract-owned requirements forbidden in runtime"),
        ]
        invoked_executables: Annotated[
            t.StrTuple,
            m.Field(
                description=(
                    "Canonical unimported requirements whose installed console "
                    "scripts the project's own files invoke"
                ),
            ),
        ]
        loaded_plugins: Annotated[
            t.StrTuple,
            m.Field(
                description=(
                    "Canonical unimported requirements whose installed "
                    "distribution registers a pytest plugin entry point, "
                    "which pytest autoloads"
                ),
            ),
        ]
        declared_runtime_requirements: Annotated[
            t.StrTuple,
            m.Field(
                description=(
                    "Canonical active runtime requirement identities elected by "
                    "the target repository's project runtime_dependency_overlay"
                ),
            ),
        ]
        inputs: Annotated[
            tuple[t.Port[p.Cli.AtomicFileState], ...],
            m.Field(
                min_length=1,
                description="Native lock and production-source input states",
            ),
        ]

    class RuntimeDependencyPlan(m.Value):
        """Calculated target requirements and unchanged diagnostic identities."""

        source: Annotated[
            tuple[t.Port[p.Cli.AtomicPhysicalTreeManifest], ...],
            m.Field(
                min_length=1,
                description="Production trees establishing applicability",
            ),
        ]
        before: Annotated[
            m.Cli.AtomicFileState,
            m.Field(
                description="Authenticated pyproject state consumed by native deptry"
            ),
        ]
        dependencies: Annotated[
            t.StrTuple,
            m.Field(
                description="Calculated runtime requirements, including marker variants"
            ),
        ]
        unresolved_modules: Annotated[
            t.StrTuple,
            m.Field(description="Missing or ambiguous import suppliers remaining red"),
        ]
        inputs: Annotated[
            tuple[t.Port[p.Cli.AtomicFileState], ...],
            m.Field(
                description="Every metadata, lock and source state backing this plan"
            ),
        ]

    class DependencyMarkerEnvironment(m.Value):
        """Complete PEP 508 facts reported by the consumer interpreter."""

        prefix: Path = m.Field(
            exclude=True, description="Consumer interpreter environment prefix"
        )
        implementation_name: Annotated[
            str,
            m.Field(description="PEP 508 implementation name"),
        ]
        implementation_version: Annotated[
            str,
            m.Field(description="PEP 508 implementation version"),
        ]
        os_name: Annotated[str, m.Field(description="PEP 508 operating system name")]
        platform_machine: Annotated[
            str,
            m.Field(description="PEP 508 machine architecture"),
        ]
        platform_release: Annotated[
            str,
            m.Field(description="PEP 508 platform release"),
        ]
        platform_system: Annotated[str, m.Field(description="PEP 508 platform system")]
        platform_version: Annotated[
            str,
            m.Field(description="PEP 508 platform version"),
        ]
        platform_python_implementation: Annotated[
            str,
            m.Field(description="PEP 508 Python implementation"),
        ]
        python_full_version: Annotated[
            str,
            m.Field(description="PEP 508 complete Python version"),
        ]
        python_version: Annotated[
            str,
            m.Field(description="PEP 508 Python major and minor version"),
        ]
        sys_platform: Annotated[
            str,
            m.Field(description="PEP 508 interpreter platform"),
        ]

    class DetectCommand(FlextInfraModelsMixins.WriteMixin, m.ContractModel):
        """Canonical CLI payload for ``flext-infra deps detect``.

        Inherits ``apply``/``dry_run``, ``repository_root``, ``projects``,
        ``verbose`` from ``WriteMixin``.
        """

        output_format: str = m.Field(
            default="text",
            alias="format",
            description="Output format for dependency report",
        )
        output: Annotated[
            str | None,
            m.Field(
                default=None,
                description="Optional output report path",
            ),
        ] = None
        quiet: bool = m.Field(default=False, description="Reduce command output")
        no_fail: bool = m.Field(
            default=False,
            alias="no-fail",
            description="Exit successfully even when issues are found",
        )
        no_pip_check: bool = m.Field(
            default=False, alias="no-pip-check", description="Skip workspace pip check"
        )

        @property
        def output_path(self) -> Path | None:
            """Resolved explicit output path when provided."""
            if self.output is None:
                return None
            return Path(self.output).expanduser().resolve()

    class GitSourceReferenceMigration(m.ContractModel):
        """Reference transition scoped by a directory or an exact integration source."""

        url_prefix: Annotated[
            t.NonEmptyStr,
            m.Field(
                pattern=r"^https://[^/?#]+/[^?#]+/$",
                description=(
                    "Canonical Git URL directory prefix selecting dependency sources"
                ),
            ),
        ]
        source_ref: Annotated[
            t.NonEmptyStr | None,
            m.Field(
                pattern=r"^[^\s@#;]+$",
                description="Git reference, or None for an implicit integration source",
            ),
        ]
        target_ref: Annotated[
            t.NonEmptyStr,
            m.Field(
                pattern=r"^[^\s@#;]+$",
                description="Operator-declared replacement Git reference",
            ),
        ]
        integration_source: Annotated[
            tuple[t.NonEmptyStr, t.NonEmptyStr] | None,
            m.Field(description="Normalized distribution and canonical Git URL"),
        ] = None

        @m.model_validator(mode="after")
        def _require_explicit_generic_reference(self) -> Self:
            """Require a source reference for a generic migration.

            Returns:
                The validated migration.

            Raises:
                ValueError: If a generic migration omits the source reference.

            """
            if self.source_ref is None and self.integration_source is None:
                msg = "a generic Git source migration requires an explicit source ref"
                raise ValueError(msg)
            return self

    class PyprojectDocumentState(m.ArbitraryTypesModel):
        """Centralized normalized TOML state reused across deps workflows.

        m.Cli.AtomicFileState
        Enforcement exemption: internal tooling model with intentional
        mutable state.
        """

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(validate_default=False)

        pyproject_path: Annotated[Path, m.Field(description="Resolved pyproject path")]
        before: m.Cli.AtomicFileState | None = m.Field(
            default=None,
            exclude=True,
            description="Original physical read; absent for pure source rendering",
        )
        original_rendered: Annotated[
            str,
            m.Field(description="Original TOML source text"),
        ] = ""
        rendered: Annotated[
            str,
            m.Field(description="Canonical rendered TOML source text"),
        ] = ""
        payload: Annotated[
            t.MutableJsonMapping,
            m.Field(description="Validated plain TOML payload"),
        ] = m.Field(default_factory=dict)
        document: t.Port[t.Cli.TomlDocument] | None = m.Field(
            default=None,
            exclude=True,
            description=(
                "Original parsed TOML tree retaining authored layout and comments"
            ),
        )

    class PackagedDataSelection(m.ContractModel):
        """Validated data inputs separated by Hatch selection semantics."""

        files: Annotated[
            t.StrTuple,
            m.Field(description="Explicit data files included individually"),
        ] = ()
        directories: Annotated[
            t.StrTuple,
            m.Field(description="Data directories selected with VCS filters"),
        ] = ()

    class RuffProjectFacts(m.ContractModel):
        """Measured per-project facts the canonical Ruff phase derives from."""

        first_party: Annotated[
            Sequence[str],
            m.Field(description="Detected first-party namespaces"),
        ]
        analysis_exclusions: Annotated[
            Sequence[str] | None,
            m.Field(
                description=(
                    "Declared analysis exclusions; None derives workspace globs"
                ),
            ),
        ] = None
        generated_python_roots: Annotated[
            Sequence[str],
            m.Field(description="Generated python roots to exclude"),
        ]
        repository_namespace_packages: Annotated[
            t.StrTuple,
            m.Field(description="Declared repository-root namespace packages"),
        ] = ()

    class PyprojectDeclaredTopology(m.ContractModel):
        """Project topology a caller declares instead of discovering it on disk.

        An atomic scaffold knows its shipped roots and analyzer roots before
        they exist; an empty declaration keeps filesystem discovery.
        """

        root_modules: Annotated[
            t.StrTuple,
            m.Field(description="Top-level single-file modules the package ships"),
        ] = ()
        root_packages: Annotated[
            t.StrTuple,
            m.Field(description="Top-level packages shipped beyond the primary one"),
        ] = ()
        repository_namespace_packages: Annotated[
            t.StrTuple,
            m.Field(
                description=(
                    "Implicit namespace directories shipped from the repository root"
                ),
            ),
        ] = ()
        packaged_data_paths: Annotated[
            t.StrTuple,
            m.Field(description="Repository-declared relative data paths to ship"),
        ] = ()
        packaged_data_excludes: Annotated[
            t.StrTuple,
            m.Field(
                description=(
                    "Repository-relative files omitted from declared data directories"
                ),
            ),
        ] = ()
        hatch_build_hook_path: Annotated[
            Path | None,
            m.Field(description="Declared project-relative Hatch build hook module"),
        ] = None
        planned_data_files: Annotated[
            t.StrTuple,
            m.Field(
                description=(
                    "Exact scaffold file destinations planned before publication"
                ),
            ),
        ] = ()
        declared_python_dirs: Annotated[
            t.StrTuple,
            m.Field(description="Python roots declared for the project"),
        ] = ()
        declared_python_dirs_are_complete: Annotated[
            bool,
            m.Field(
                description=(
                    "Declared roots are the full set; discovery must not widen it"
                ),
            ),
        ] = False
        project_kind: Annotated[
            str | None,
            m.Field(description="Declared project kind; absent classifies on demand"),
        ] = None
        analysis_exclusions: Annotated[
            t.StrTuple | None,
            m.Field(
                description=(
                    "Workspace-relative paths excluded from analysis; absent "
                    "derives them from the workspace"
                ),
            ),
        ] = None

        @m.field_validator("hatch_build_hook_path")
        @classmethod
        def _validate_hatch_build_hook_path(cls, value: Path | None) -> Path | None:
            """Validate the hook with the project declaration's canonical owner.

            Returns:
                The validated project-relative hook path.

            """
            return FlextInfraModelsConfigRepository.validated_hatch_build_hook_path(
                value
            )

    class PyprojectAnalyzerContext(m.ContractModel):
        """Placement and Python roots of one pyproject the analyzer phases conform.

        Paths are absent while an atomic scaffold renders a project that is not
        on disk yet; the declared roots then stand in for discovery.
        """

        is_root: Annotated[
            bool,
            m.Field(description="Whether the pyproject is the repository root"),
        ]
        repository_root: Annotated[
            Path | None,
            m.Field(description="Repository root on disk"),
        ] = None
        project_dir: Annotated[
            Path | None,
            m.Field(description="Project directory on disk"),
        ] = None
        declared_python_dirs: Annotated[
            t.StrTuple,
            m.Field(description="Python roots declared for the project"),
        ] = ()
        declared_python_dirs_are_complete: Annotated[
            bool,
            m.Field(
                description=(
                    "Declared roots are the full set; discovery must not widen it"
                ),
            ),
        ] = False

    class PipCheckReport(m.ArbitraryTypesModel):
        """Pip check execution report with status and output lines."""

        ok: bool = m.Field(default=True, description="Whether pip check passed")
        lines: Annotated[
            Sequence[str],
            m.Field(description="Pip check output lines"),
        ] = ()

    class DeptryIssueGroups(m.ArbitraryTypesModel):
        """Deptry issue grouping model by error code (DEP001-DEP004)."""

        dep001: Annotated[
            MutableSequence[Mapping[str, t.Primitives | None]],
            m.Field(description="DEP001 issues"),
        ] = m.Field(default_factory=list)
        dep002: Annotated[
            MutableSequence[Mapping[str, t.Primitives | None]],
            m.Field(description="DEP002 issues"),
        ] = m.Field(default_factory=list)
        dep003: Annotated[
            MutableSequence[Mapping[str, t.Primitives | None]],
            m.Field(description="DEP003 issues"),
        ] = m.Field(default_factory=list)
        dep004: Annotated[
            MutableSequence[Mapping[str, t.Primitives | None]],
            m.Field(description="DEP004 issues"),
        ] = m.Field(default_factory=list)

    class DeptryReport(m.ArbitraryTypesModel):
        """Deptry analysis report with categorized issue modules."""

        missing: Annotated[
            Sequence[str],
            m.Field(description="Missing dependencies"),
        ] = m.Field(default_factory=tuple)
        unused: Annotated[Sequence[str], m.Field(description="Unused dependencies")] = (
            m.Field(default_factory=tuple)
        )
        transitive: Annotated[
            Sequence[str],
            m.Field(description="Transitive dependencies"),
        ] = m.Field(default_factory=tuple)
        dev_in_runtime: Annotated[
            Sequence[str],
            m.Field(description="Dev dependencies in runtime"),
        ] = m.Field(default_factory=tuple)
        raw_count: Annotated[
            t.NonNegativeInt,
            m.Field(
                default=0,
                description="Raw issue count",
            ),
        ] = 0

    class ProjectDependencyReport(
        FlextInfraModelsMixins.ProjectNameMixin,
        m.ArbitraryTypesModel,
    ):
        """Project-level dependency report combining deptry results."""

        deptry: FlextInfraModelsDeps.DeptryReport = m.Field(description="Deptry report")

    class WorkspaceDependencyReport(m.ArbitraryTypesModel):
        """Workspace-level dependency analysis report aggregating all projects.

        Enforcement exemption: internal tooling model with intentional
        mutable state.
        """

        workspace: Annotated[str, m.Field(description="Workspace name")]
        projects: MutableMapping[
            str,
            FlextInfraModelsDeps.ProjectDependencyReport,
        ] = m.Field(description="Per-project reports")
        pip_check: FlextInfraModelsDeps.PipCheckReport | None = m.Field(
            default=None,
            description="Pip check report",
            validate_default=True,
        )

    class UpgBounds(m.ExternalContractModel):
        """The ``[tool.flext.upg]`` record of the bounds ``make upg`` owns.

        ``make upg`` writes each named requirement's floor (``>=``) or pin
        (``==``) from its cooldown-respecting resolution; every other
        requirement line is authored and only reported.
        """

        floors: Annotated[
            Sequence[t.NonEmptyStr],
            m.Field(description="Distributions whose >= floor upg writes"),
        ] = ()
        pins: Annotated[
            Sequence[t.NonEmptyStr],
            m.Field(description="Distributions whose == pin upg writes"),
        ] = ()

    class ToolingContextRequest(m.ArbitraryTypesModel):
        """Declared inputs the modernizer resolves into a runtime context."""

        environment_dir: Annotated[
            Path,
            m.Field(
                description="Declared environment directory owned by project runtime"
            ),
        ]

        planned_sources: Mapping[Path, str] = m.Field(
            exclude=True, description="Captured Python candidate bytes overriding disk"
        )

        project_name: Annotated[
            t.NonEmptyStr,
            m.Field(description="Distribution name of the project"),
        ]
        package_name: Annotated[
            t.NonEmptyStr | None,
            m.Field(
                description=(
                    "Importable package name of the project; absent without a package"
                ),
            ),
        ]
        path: Annotated[
            Path,
            m.Field(description="Absolute path of the project's pyproject file"),
        ]
        topology: Annotated[
            FlextInfraModelsDeps.PyprojectDeclaredTopology,
            m.Field(description="Declared repository topology"),
        ]
        codegen: Annotated[
            FlextInfraModelsConfigArtifact.CodegenConfigSpec,
            m.Field(description="Elected effective target codegen policy"),
        ]
        runtime_dependency_overlay: Annotated[
            Sequence[str],
            m.Field(description="Runtime dependency overlay requirement lines"),
        ]
        declared_project_dependencies: Annotated[
            Sequence[str],
            m.Field(description="Declared project dependency requirement lines"),
        ]

        @m.field_validator("environment_dir")
        @classmethod
        def _validate_environment_dir(cls, value: Path) -> Path:
            """Require an absolute, project-owned environment directory.

            Returns:
                The validated absolute environment directory.

            Raises:
                ValueError: If the path is not absolute.

            """
            if not value.is_absolute():
                msg = "environment_dir must be an absolute path"
                raise ValueError(msg)
            return value.resolve()


__all__: list[str] = ["FlextInfraModelsDeps"]
