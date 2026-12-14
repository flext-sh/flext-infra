"""Configuration-backed docs scope policy and classification helpers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import _typings, _utilities
from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeState

if TYPE_CHECKING:
    from collections.abc import Sequence

    from flext_infra import p, t


class FlextInfraUtilitiesDocsScopePolicy(FlextInfraUtilitiesDocsScopeState):
    """Interpret the authenticated docs policy for one project or workspace."""

    @staticmethod
    def config_path(repository_root: Path) -> Path:
        """Return the minimal docs policy settings path.

        Returns:
            The minimal docs policy settings path.

        """
        dir_docs: str = flext_infra.c.Infra.DIR_DOCS
        docs_config: str = flext_infra.c.Infra.DOCS_CONFIG_FILENAME
        return repository_root / dir_docs / docs_config

    @staticmethod
    def load_config(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Load the minimal docs policy settings if present.

        Returns:
            The resulting ``t.JsonMapping``.

        Raises:
            TypeError: If docs config root must be a mapping.
            ValueError: If ``state.failure``; or if ``parsed.failure``.

        """
        path = FlextInfraUtilitiesDocsScopePolicy.config_path(repository_root)
        # An absent optional config has no parent identity to authenticate. A
        # present parent is delegated to the atomic owner, which still rejects
        # symlinks, unsafe identities, and every real read failure.
        if source_project is not None:
            if not source_project.source_query(path.parent, "isdir"):
                return {}
            source_project.source_state(path, required=False)
            content = (
                source_project.source_bytes(path)
                if source_project.source_query(path, "isfile")
                else None
            )
        else:
            if not path.parent.exists():
                return {}
            state = u.Cli.atomic_read_binary_file_state(path, required=False)
            if state.failure:
                raise ValueError(state.error or f"docs config is unsafe: {path}")
            content = state.value.content
        if content is None:
            return {}
        parsed = u.Cli.json_loads(content)
        if parsed.failure:
            raise ValueError(parsed.error or f"docs config JSON is invalid: {path}")
        value = parsed.value
        if not isinstance(value, dict):
            msg = f"docs config root must be a mapping: {path}"
            raise TypeError(msg)
        validated = _typings.FlextInfraTypesAdapters.MAPPING.validate_python(value)
        return dict(validated)

    @staticmethod
    def excluded_roots(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.Infra.StrSet:
        """Return every explicitly excluded root directory.

        The existing documentation scope owns exclusions; workspace composition
        is discovered independently from its Git declarations.

        Returns:
            Every explicitly excluded root directory.

        """
        owner = FlextInfraUtilitiesDocsScopePolicy
        payload = owner.load_config(repository_root, source_project=source_project)
        scope = payload.get("scope")
        if not isinstance(scope, dict):
            return set()
        excluded = scope.get("exclude_roots")
        if not isinstance(excluded, list):
            return set()
        return {str(item).strip() for item in excluded if str(item).strip()}

    @staticmethod
    def project_docs_meta(project_root: Path) -> t.JsonMapping:
        """Return optional ``tool.flext.docs`` metadata from a project pyproject.

        Returns:
            Optional ``tool.flext.docs`` metadata from a project pyproject.

        """
        return FlextInfraUtilitiesDocsScopePolicy.project_state(
            project_root,
        ).docs_meta

    @staticmethod
    def excluded_doc_path(project_root: Path, relative_path: Path) -> bool:
        """Return whether codegen excludes a docs-relative path from physical copy.

        Returns:
            Whether the docs-relative path is excluded by the typed copy policy.

        """
        return relative_path in (
            FlextInfraUtilitiesDocsScopePolicy.excluded_doc_paths(
                project_root,
                (relative_path,),
            )
        )

    @staticmethod
    def excluded_doc_paths(
        project_root: Path,
        relative_paths: Sequence[Path],
        *,
        policy: p.Infra.CodegenConfigSpec | None = None,
    ) -> frozenset[Path]:
        """Return the docs-relative paths codegen excludes from physical copy.

        The typed codegen policy is loaded once for the complete candidate set;
        reloading it per path revalidates the whole configuration for every
        Markdown file in the scope. Path exclusions consume the strict policy
        without classifying unrelated project sources.

        Returns:
            The excluded subset of ``relative_paths``.

        """
        if policy is None:
            policy = (
                (_utilities.FlextInfraUtilitiesProjectManagedArtifacts)
                .load_codegen_policy(project_root)
                .unwrap()
            )
        return frozenset(
            relative_path
            for relative_path in relative_paths
            if FlextInfraUtilitiesDocsScopePolicy._docs_copy_excluded(
                policy,
                relative_path,
            )
        )

    @staticmethod
    def _docs_copy_excluded(
        codegen: p.Infra.CodegenConfigSpec,
        relative_path: Path,
    ) -> bool:
        """Apply the typed docs-copy policy to one docs-relative path.

        Returns:
            Whether the path is excluded by the typed copy policy.

        """
        candidate = Path(flext_infra.c.Infra.DIR_DOCS) / relative_path
        return any(
            path.full_match(pattern)
            for path in (candidate, *candidate.parents)
            for pattern in codegen.docs_copy_patterns
        )

    @staticmethod
    def governed_project(project_name: str, repository_root: Path) -> bool:
        """Return whether a project belongs to the governed FLEXT docs scope.

        Returns:
            Whether a project belongs to the governed FLEXT docs scope.

        """
        project_root = repository_root / project_name
        docs_meta = FlextInfraUtilitiesDocsScopePolicy.project_docs_meta(
            project_root,
        )
        is_enabled = FlextInfraUtilitiesDocsScopePolicy.scope_enabled(
            docs_meta,
        )
        return (
            project_name.startswith(flext_infra.c.Infra.PKG_PREFIX_HYPHEN)
            and project_name
            not in FlextInfraUtilitiesDocsScopePolicy.excluded_roots(
                repository_root,
            )
            and is_enabled
        )

    @staticmethod
    def classify_project_from_meta(project_name: str, docs_meta: t.JsonMapping) -> str:
        """Classify a project using pre-loaded docs metadata (avoids re-parsing).

        Project-prefix heuristics derive from ``c.Infra.INTEGRATION_CLASS_PREFIXES``
        (SSOT for integration project family) so adding a new family member
        requires editing only the canonical class-prefix tuple.

        Returns:
            The resulting ``str``.

        """
        configured = docs_meta.get("project_class")
        if isinstance(configured, str) and configured.strip():
            return configured.strip()
        integration_prefixes = tuple(
            f"{flext_infra.c.Infra.PKG_PREFIX_HYPHEN}{prefix.removeprefix('Flext').lower()}-"
            for prefix in flext_infra.c.Infra.INTEGRATION_CLASS_PREFIXES
        )
        if project_name.startswith(integration_prefixes):
            return "integration"
        if project_name == f"{flext_infra.c.Infra.PKG_PREFIX_HYPHEN}infra":
            return "infra"
        if project_name == f"{flext_infra.c.Infra.PKG_PREFIX_HYPHEN}tests":
            return "test"
        return "domain"

    @staticmethod
    def required_project_files() -> Sequence[str]:
        """Return the required standard docs contract for FLEXT projects.

        Returns:
            The required standard docs contract for FLEXT projects.

        """
        return [
            "README.md",
            "docs/index.md",
            "docs/guides/README.md",
            "docs/api-reference/README.md",
            "docs/api-reference/generated/overview.md",
            "docs/api-reference/generated/public-api.md",
            "docs/api-reference/generated/modules/index.md",
            "mkdocs.yml",
        ]


__all__: list[str] = ["FlextInfraUtilitiesDocsScopePolicy"]
