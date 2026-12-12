"""Workspace snapshot models: the one Rope model of a run plus its memos.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Hashable, Mapping, Sequence
from pathlib import Path
from typing import Annotated

from flext_cli import m

from flext_infra import p, t


class FlextInfraModelsWorkspaceSnapshot:
    """Declarations of the one per-run snapshot of a uv workspace."""

    class WorkspaceSnapshotSource(m.ContractModel):
        """One workspace file read exactly once through the authenticated owner."""

        path: Annotated[Path, m.Field(description="Resolved file path")]
        state: Annotated[
            m.Cli.AtomicFileState,
            m.Field(description="Authenticated state the run reads and publishes"),
        ]
        digest: Annotated[
            t.NonEmptyStr,
            m.Field(description="SHA-256 of the exact file bytes"),
        ]
        module: Annotated[
            str,
            m.Field(description="Dotted module name; empty outside a package"),
        ]
        member: Annotated[Path, m.Field(description="Resolved owning member root")]
        # The family contract strips whitespace; every syntax tree and line
        # position derives from these exact bytes, so they must survive as read.
        text: Annotated[
            str,
            t.StringConstraints(strip_whitespace=False),
            m.Field(description="Exact decoded file text"),
        ]

    class WorkspaceBootstrapDependencies(m.ContractModel):
        """Bootstrap closure bound to native modules and their resolver roots."""

        namespace: Annotated[str, m.Field(description="Publishing namespace")]
        modules: t.Port[tuple[t.Infra.RopeSourceModule, ...]] = m.Field(
            exclude=True, description="Native modules of the source epoch"
        )
        source_folders: Annotated[
            tuple[str, ...], m.Field(description="Native source folder election")
        ]
        python_path_folders: Annotated[
            tuple[str, ...], m.Field(description="Native Python path election")
        ]
        source_digests: Annotated[
            tuple[str, ...], m.Field(description="Digests of the elected source bytes")
        ]
        dependencies: Annotated[
            frozenset[str], m.Field(description="Runtime bootstrap dependencies")
        ]

    class ImportGraphModuleFacts(m.ContractModel):
        """Runtime import facts of one module."""

        name: Annotated[str, m.Field(description="Dotted module name")]
        imports: Annotated[
            tuple[str, ...], m.Field(description="Module-level imported module paths")
        ]
        aliases: Annotated[
            Mapping[str, str],
            m.Field(description="Lazy export name to provider module"),
        ]

    class WorkspaceSnapshot(m.ContractModel):
        """The one Rope model of a workspace run and the facts derived from it.

        The Rope project is the in-memory model: it lists, reads, parses and
        caches every module lazily and invalidates through its observers. The
        remaining maps start empty and are filled only through their
        ``u.Infra`` owners, once per key, for facts Rope does not model. Each
        read source keeps the authenticated state it was read from, so a file
        that changes during the run fails its verification and its publication
        guard instead of being read stale.
        """

        workspace_root: Annotated[
            Path, m.Field(description="Resolved root of the workspace")
        ]
        members: Annotated[
            tuple[Path, ...],
            m.Field(description="Resolved member roots"),
        ]
        engine: t.Port[t.Infra.RopeProject] = m.Field(
            exclude=True,
            description=(
                "The one source engine project; planned effects enter its overlay"
            ),
        )
        python_files: t.Port[dict[Path, tuple[Path, ...]]] = m.Field(
            exclude=True, description="Python sources of each member"
        )
        directory_facts: t.Port[dict[Path, tuple[Path | None, str]]] = m.Field(
            exclude=True, description="Physical directory owner and package name"
        )
        python_module_facts: t.Port[
            dict[
                # The engine's parsed module is only this cache's identity key.
                Hashable,
                p.Infra.PythonModuleFacts,
            ]
        ] = m.Field(
            exclude=True,
            description="Shared static facts keyed by the original engine parse",
        )
        sources: t.Port[dict[Path, p.Infra.WorkspaceSnapshotSource]] = m.Field(
            exclude=True, description="Authenticated reads of this run"
        )
        packages: t.Port[dict[Path, str]] = m.Field(
            exclude=True, description="Dotted package of each directory"
        )
        import_edges: t.Port[dict[Path, tuple[frozenset[str], frozenset[str]]]] = (
            m.Field(
                exclude=True,
                description="Runtime and typing-only imported modules per source",
            )
        )
        bootstrap_dependencies: t.Port[
            dict[Path, p.Infra.WorkspaceBootstrapDependencies]
        ] = m.Field(exclude=True, description="Bootstrap facts per native source epoch")
        absolute_import_roots: t.Port[dict[Path, t.StrTuple]] = m.Field(
            exclude=True,
            description="Absolute imported package roots per captured member",
        )
        import_namespaces: t.Port[dict[tuple[Path, Path], tuple[Path, str] | None]] = (
            m.Field(
                exclude=True,
                description="Import-law namespace election per consumer and source",
            )
        )
        class_ancestors: t.Port[dict[str, t.StrTuple]] = m.Field(
            exclude=True, description="C3 method order per qualified class identity"
        )
        exports: t.Port[dict[Path, Sequence[str]]] = m.Field(
            exclude=True, description="Declared public names per module"
        )
        bindings: t.Port[dict[Path, dict[str, str]]] = m.Field(
            exclude=True,
            description="Module-level name to bound qualified source per module",
        )
        initializer_aliases: t.Port[dict[Path, dict[str, str]]] = m.Field(
            exclude=True, description="Aliases each initializer publishes"
        )
        provider_aliases: t.Port[dict[str, frozenset[str]]] = m.Field(
            exclude=True,
            description="One-letter runtime aliases each provided package publishes",
        )
        receiver_bindings: t.Port[dict[tuple[Path, str], Path | None]] = m.Field(
            exclude=True, description="Module each source binds a facade letter from"
        )
        facade_paths: t.Port[dict[tuple[Path, str], Path]] = m.Field(
            exclude=True, description="Facade module per package and letter"
        )
        pyproject_texts: t.Port[dict[tuple[Path, str], str]] = m.Field(
            exclude=True, description="Recovered pyproject text per path and digest"
        )
        codemod_catalogs: t.Port[dict[tuple[str, Path], t.Infra.CodemodCatalogRead]] = (
            m.Field(exclude=True, description="Authenticated catalogs in this snapshot")
        )
        codemod_utility_catalogs: t.Port[dict[Path, Mapping[str, t.JsonMapping]]] = (
            m.Field(exclude=True, description="Authenticated utility catalogs")
        )
        codemod_renderings: t.Port[
            dict[
                tuple[Path, str],
                p.Infra.CodemodNativeGenerated,
            ]
        ] = m.Field(
            exclude=True,
            description=(
                "Native codemod rendering per member root and render-input digest"
            ),
        )


__all__: list[str] = ["FlextInfraModelsWorkspaceSnapshot"]
