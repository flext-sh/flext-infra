"""Fresh pyproject-backed state helpers for docs scope.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from flext_cli import u

import flext_infra
from flext_infra import _utilities, c, p, t
from flext_infra._utilities import _pyproject
from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePaths


class FlextInfraUtilitiesDocsScopeState(FlextInfraUtilitiesDocsScopePaths):
    """Load one pyproject state for every docs decision."""

    @staticmethod
    def _project_state(
        project_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Infra.ProjectPyprojectState:
        """Return project state bound to the current file bytes.

        When the pyproject is absent or empty, the returned state carries
        empty ``project_name``/``package_name`` (legitimate "not a project"
        signal). When the pyproject is present but missing ``[project]`` or
        ``[project].name``, :meth:`project_name_from_payload` raises — no
        silent fallback to directory-name.

        Returns:
            Project state bound to the current file bytes.

        Raises:
            ValueError: If ``snapshot.failure``.

        """
        root = FlextInfraUtilitiesDocsScopeState.absolute_lexical(project_root)
        pyproject_path = root / c.PYPROJECT_FILENAME
        if source_project is not None:
            source_project.source_state(pyproject_path, required=False)
            return FlextInfraUtilitiesDocsScopeState._state_from_content(
                root,
                pyproject_path,
                source_project.source_bytes(pyproject_path)
                if source_project.source_query(pyproject_path, "isfile")
                else None,
            )
        snapshot = u.Cli.atomic_read_binary_file_state(pyproject_path, required=False)
        if snapshot.failure:
            raise ValueError(
                snapshot.error or f"cannot inspect docs pyproject: {pyproject_path}",
            )
        return FlextInfraUtilitiesDocsScopeState._state_from_content(
            root,
            pyproject_path,
            snapshot.value.content,
        )

    @staticmethod
    @lru_cache(maxsize=c.Infra.CONTENT_CACHE_MAXSIZE)
    def _state_from_content(
        root: Path,
        pyproject_path: Path,
        content: bytes | None,
    ) -> p.Infra.ProjectPyprojectState:
        """Parse once per byte-identical canonical pyproject snapshot.

        Returns:
            The resulting ``m.Infra.ProjectPyprojectState``.

        Raises:
            ValueError: If ``recovered.failure``; or if docs pyproject TOML is invalid;
                or if docs pyproject is not valid UTF-8.

        """
        if content is None:
            payload: t.JsonMapping = {}
        else:
            try:
                source = content.decode(c.DEFAULT_ENCODING)
            except UnicodeDecodeError as exc:
                msg = f"docs pyproject is not valid UTF-8: {pyproject_path}"
                raise ValueError(msg) from exc
            # The live text is read with managed merge conflicts resolved (the
            # same owner the metadata and overlay readers use).
            recovered = (
                _pyproject.FlextInfraUtilitiesPyprojectConform
            ).recover_live_pyproject_text(source)
            parsed: p.Result[t.JsonMapping] = (
                flext_infra.r[t.JsonMapping].from_failure(recovered)
                if recovered.failure
                else u.Cli.toml_mapping_from_text_result(recovered.value)
            )
            if parsed.failure:
                if (
                    recovered.success
                    or parsed.error_code == c.ErrorCode.VALIDATION_ERROR
                ):
                    parsed = parsed.map_error(
                        lambda error: (
                            f"docs pyproject TOML is invalid: {pyproject_path}: {error}"
                        ),
                    )
                message = flext_infra.r.require_error(parsed)
                error = ValueError(message)
                if parsed.exception is not None:
                    error.__cause__ = parsed.exception
                parsed = flext_infra.r[t.JsonMapping].fail(
                    message,
                    error_code=parsed.error_code,
                    error_data=parsed.error_data,
                    exception=error,
                )
            payload = parsed.unwrap()
        docs_meta = (
            _pyproject.FlextInfraUtilitiesPyprojectConform
        ).docs_meta_from_payload(payload)
        dependency_names = tuple(
            (
                _utilities.FlextInfraUtilitiesDependencies
            ).declared_dependency_names_from_payload(
                payload,
            ),
        )
        if not payload:
            return flext_infra.m.Infra.ProjectPyprojectState(
                project_root=root,
                pyproject_path=pyproject_path,
                payload=payload,
                docs_meta=docs_meta,
                project_name="",
                package_name="",
                dependency_names=dependency_names,
            )
        return flext_infra.m.Infra.ProjectPyprojectState(
            project_root=root,
            pyproject_path=pyproject_path,
            payload=payload,
            docs_meta=docs_meta,
            project_name=(
                (
                    _pyproject.FlextInfraUtilitiesPyprojectConform
                ).project_name_from_payload(root, payload)
            ),
            package_name=(
                (
                    _pyproject.FlextInfraUtilitiesPyprojectConform
                ).package_name_from_payload(
                    root,
                    payload,
                    docs_meta,
                )
            ),
            dependency_names=dependency_names,
        )

    @staticmethod
    def project_state(
        project_root: Path,
        *,
        metadata_projection: p.Infra.CodegenFilePlan | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Infra.ProjectPyprojectState:
        """Return the shared state of the live or projected pyproject bytes.

        Returns:
            The immutable cached state for the selected pyproject bytes.

        Raises:
            ValueError: If the projected view targets another pyproject.

        """
        if metadata_projection is not None and source_project is not None:
            message = "project metadata requires one explicit source authority"
            raise ValueError(message)
        if metadata_projection is None:
            return FlextInfraUtilitiesDocsScopeState._project_state(
                project_root, source_project=source_project
            )
        path = project_root / c.PYPROJECT_FILENAME
        if metadata_projection.path != path:
            msg = f"projected metadata targets another pyproject: {path}"
            raise ValueError(msg)
        return FlextInfraUtilitiesDocsScopeState._state_from_content(
            project_root, path, metadata_projection.desired_content
        )

    @staticmethod
    def project_payload(
        project_root: Path,
    ) -> t.JsonMapping:
        """Return a project's ``pyproject.toml`` payload as a plain mapping.

        Returns:
            A project's ``pyproject.toml`` payload as a plain mapping.

        """
        return FlextInfraUtilitiesDocsScopeState.project_state(
            project_root,
        ).payload

    @staticmethod
    def is_curated_docs_scope(scope: p.Infra.DocScope) -> bool:
        """Identify an explicitly selected site without project metadata.

        Returns:
            Whether native site configuration owns this documentation scope.

        """
        return (
            scope.project_class == c.Infra.DOCS_CURATED_PROJECT_CLASS
            and not FlextInfraUtilitiesDocsScopeState.project_state(
                scope.path,
                metadata_projection=scope.metadata_projection,
            ).payload
        )

    @staticmethod
    def docs_documentation_language(
        docs_meta: t.JsonMapping,
    ) -> t.Infra.DocumentationLanguage:
        """Validate the project declaration's documentation-language projection.

        Returns:
            The supported presentation language, defaulting only on absence.

        Raises:
            ValueError: If the projected language is unsupported.

        """
        language = docs_meta.get("documentation_language", "en")
        if language == "en":
            return "en"
        if language == "pt-BR":
            return "pt-BR"
        msg = f"unsupported documentation_language: {language!r}"
        raise ValueError(msg)

    @staticmethod
    def scope_enabled(docs_meta: t.JsonMapping) -> bool:
        """Return the ``enabled`` docs-scope flag for pre-loaded metadata.

        The flag defaults to ``True`` only when the key is absent. A present
        but non-bool value is config drift and fails loud — it must never be
        coerced into silently opting the project in or out.

        Returns:
            The ``enabled`` docs-scope flag for pre-loaded metadata.

        Raises:
            TypeError: If [tool.flext.docs].enabled must be a bool, got.

        """
        enabled = docs_meta.get("enabled", True)
        if not isinstance(enabled, bool):
            msg = f"[tool.flext.docs].enabled must be a bool, got {enabled!r}"
            raise TypeError(msg)
        return enabled


__all__: list[str] = ["FlextInfraUtilitiesDocsScopeState"]
