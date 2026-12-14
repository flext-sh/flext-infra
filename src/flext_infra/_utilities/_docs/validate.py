"""Validation helpers for docs services.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableSequence, Sequence
from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import _typings
from flext_infra._utilities import _docs

if TYPE_CHECKING:
    from pathlib import Path

    from flext_infra import p


class FlextInfraUtilitiesDocsValidate:
    """Reusable validation helpers exposed through ``u.Infra``."""

    @staticmethod
    def docs_has_adr_reference(skill_path: Path) -> bool:
        """Return whether a skill file contains an ADR reference.

        Returns:
            Whether a skill file contains an ADR reference.

        """
        text = skill_path.read_text(
            encoding=flext_infra.c.DEFAULT_ENCODING,
            errors=flext_infra.c.Infra.IGNORE,
        )
        return "adr" in text.lower()

    @staticmethod
    def docs_extract_required_skills(
        payload: flext_infra.t.JsonPayload | Mapping[str, flext_infra.t.JsonValue],
    ) -> p.Result[flext_infra.t.JsonList]:
        """Extract the configured required skills list from architecture settings.

        ``r.ok(list)`` when the configuration block is present and well
        shaped, ``r.fail(reason)`` otherwise. Callers that want to treat
        absence as "no override" can collapse with ``unwrap_or(())``.

        Returns:
            The resulting ``p.Result[t.JsonList]``.

        """
        match payload:
            case Mapping() as outer:
                pass
            case _:
                return flext_infra.r[flext_infra.t.JsonList].fail(
                    "payload is not a mapping"
                )
        match outer.get("docs_validation"):
            case Mapping() as inner:
                pass
            case _:
                return flext_infra.r[flext_infra.t.JsonList].fail(
                    "docs_validation block missing or not a mapping",
                )
        match inner.get("required_skills"):
            case list() as configured:
                return flext_infra.r[flext_infra.t.JsonList].ok(configured)
            case _:
                return flext_infra.r[flext_infra.t.JsonList].fail(
                    "required_skills missing or not a list"
                )

    @staticmethod
    def docs_load_required_skills(repository_root: Path) -> p.Result[Sequence[str]]:
        """Load the required skills list from the architecture settings.

        Returns ``r.ok([])`` only when the config file is genuinely absent.
        Any other failure (read error, malformed JSON, broken
        ``docs_validation`` block, invalid ``required_skills`` payload)
        propagates as ``r.fail(...)`` so callers see the config defect
        instead of a silent empty list — fail-fast over fail-quiet.

        Returns:
            The resulting ``p.Result[Sequence[str]]``.

        """
        settings = repository_root / "docs/architecture/architecture_config.json"
        if not settings.exists():
            return flext_infra.r[Sequence[str]].ok([])
        return (
            u.Cli
            .json_read(settings)
            .map_error(lambda e: f"failed to read architecture config: {e}")
            .flat_map(FlextInfraUtilitiesDocsValidate.docs_extract_required_skills)
            .flat_map(FlextInfraUtilitiesDocsValidate._validate_required_skills)
            .map(lambda values: [item for item in values if item])
        )

    @staticmethod
    def _validate_required_skills(
        raw: flext_infra.t.JsonList,
    ) -> p.Result[Sequence[str]]:
        """Validate ``required_skills`` payload against the canonical adapter.

        Returns:
            The resulting ``p.Result[Sequence[str]]``.

        """
        try:
            validated: Sequence[str] = (
                _typings.FlextInfraTypesAdapters.STR_SEQ.validate_python(
                    raw,
                    strict=True,
                )
            )
        except flext_infra.c.ValidationError as exc:
            return flext_infra.r[Sequence[str]].fail(
                f"invalid required_skills configuration: {exc}",
                error_code="required_skills_validation",
                exception=exc,
            )
        return flext_infra.r[Sequence[str]].ok(validated)

    @staticmethod
    def docs_missing_required_paths(scope: p.Infra.DocScope) -> Sequence[str]:
        """Return required docs paths that are still missing from one scope.

        The scope label is the only topology input: the scope builder assigns
        ``root`` from the manifest's typed role (``is_fleet_umbrella``).

        Returns:
            Required docs paths that are still missing from one scope.

        """
        if scope.name == flext_infra.c.Infra.RK_ROOT:
            required = [
                "README.md",
                "docs/index.md",
                "docs/api-reference/README.md",
                "docs/api-reference/generated/overview.md",
                "docs/projects/generated/catalog.md",
                "mkdocs.yml",
            ]
        else:
            required = list(_docs.FlextInfraUtilitiesDocsScope.required_project_files())
        if not scope.package_name:
            # The api-reference generated surface is the mkdocstrings product
            # over an importable package; a package-less scope (a workspace
            # orchestrator root) has no generator that can produce it, so
            # requiring it is an unsatisfiable contract, not a docs defect.
            required = [
                rel_path for rel_path in required if "/generated/" not in rel_path
            ]
        missing: MutableSequence[str] = []
        for rel_path in sorted(set(required)):
            if not (scope.path / rel_path).exists():
                missing.append(rel_path)
        return missing

    @staticmethod
    def contract_messages(scope: p.Infra.DocScope) -> Sequence[str]:
        """Return public API contract problems for one governed project scope.

        Returns:
            Public API contract problems for one governed project scope.

        """
        if scope.name == flext_infra.c.Infra.RK_ROOT or not scope.package_name:
            return []
        messages: MutableSequence[str] = []
        init_path = (
            scope.path
            / flext_infra.c.Infra.DEFAULT_SRC_DIR
            / scope.package_name
            / flext_infra.c.Infra.INIT_PY
        )
        if not init_path.exists():
            messages.append(
                "missing public package init: "
                f"{init_path.relative_to(scope.path).as_posix()}",
            )
            return messages
        contract = _docs.FlextInfraUtilitiesDocsApi.public_contract(
            scope.path,
            scope.package_name,
        )
        if not contract.get("modules") and not contract.get("exports"):
            messages.append("empty public API contract from package exports")
        return messages

    @staticmethod
    def docs_write_todo(scope: p.Infra.DocScope, *, apply_mode: bool) -> p.Result[bool]:
        """Write the standard ``TODOS.md`` helper file when requested.

        ``r.ok(True)`` when a TODO file was written, ``r.ok(False)`` when
        the call is a no-op (root scope or non-apply mode), ``r.fail(...)``
        when the underlying ``write_text`` raises.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        if scope.name == flext_infra.c.Infra.RK_ROOT or not apply_mode:
            return flext_infra.r[bool].ok(value=False)
        path = scope.path / "TODOS.md"
        content = (
            "# TODOS\n\n"
            "- [ ] Resolve documentation validation findings from "
            f"`{flext_infra.c.Infra.DEFAULT_DOCS_OUTPUT_DIR}/{flext_infra.c.Infra.DOCS_VALIDATE_REPORT_FILENAME}`.\n"
        )
        try:
            _ = path.write_text(content, encoding=flext_infra.c.DEFAULT_ENCODING)
        except OSError as exc:
            return flext_infra.r[bool].fail(f"failed to write {path}: {exc}")
        return flext_infra.r[bool].ok(value=True)

    @staticmethod
    def docs_write_validate_reports(
        scope: p.Infra.DocScope,
        report: p.Infra.DocsPhaseReport,
    ) -> None:
        """Persist the standard validate summary and markdown report."""
        _ = _docs.FlextInfraUtilitiesDocsBase.write_json_report(
            scope.report_dir / flext_infra.c.Infra.DOCS_VALIDATE_SUMMARY_FILENAME,
            {flext_infra.c.Infra.RK_SUMMARY: report.model_dump(mode="json")},
        ).unwrap()
        _ = _docs.FlextInfraUtilitiesDocsBase.write_markdown(
            scope.report_dir / flext_infra.c.Infra.DOCS_VALIDATE_REPORT_FILENAME,
            [
                "# Docs Validate Report",
                "",
                f"Scope: {report.scope}",
                f"Result: {report.result}",
                f"Message: {report.message}",
                f"TODO written: {int(report.todo_written)}",
            ],
        ).unwrap()


__all__: list[str] = ["FlextInfraUtilitiesDocsValidate"]
