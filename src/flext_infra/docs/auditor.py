"""Documentation auditor service.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Annotated, override

from flext_infra import m, p, u
from flext_infra.docs import FlextInfraDocServiceBase
from flext_infra.docs._auditor import (
    FlextInfraDocsAuditorChecks,
    FlextInfraDocsAuditorReport,
)
from flext_infra.docs.auditor_mixin import FlextInfraDocAuditorMixin

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraDocAuditor(
    FlextInfraDocServiceBase,
    FlextInfraDocAuditorMixin,
    FlextInfraDocsAuditorChecks,
    FlextInfraDocsAuditorReport,
):
    """Audit governed docs scopes; every finding is reported.

    There is no issue budget and no findings are dropped: the report always
    carries the complete issue list and every finding fails the phase.
    """

    checks: Annotated[
        str,
        m.Field(description="Comma-separated audit checks (default: all)"),
    ] = "all"

    docstring_min: Annotated[
        float | None,
        m.Field(
            description="Minimum docstring coverage percent; breach fails the audit",
        ),
    ] = None

    def audit(
        self,
        repository_root: Path,
        *,
        projects: Sequence[str] | None = None,
        output_dir: Path | str | None = None,
        params: p.Infra.AuditScopeParams | None = None,
    ) -> p.Result[Sequence[p.Infra.DocsPhaseReport]]:
        """Audit root and governed project docs scopes.

        Returns:
            The resulting ``p.Result[Sequence[p.Infra.DocsPhaseReport]]``.

        """
        resolved_params = (
            params
            if params is not None
            else m.Infra.AuditScopeParams(
                check=self.checks,
                docstring_min=self.docstring_min,
            )
        )
        return self.run_scoped_docs(
            repository_root,
            projects=projects,
            output_dir=output_dir,
            handler=lambda scope: self.audit_scope(scope, params=resolved_params),
        )

    def audit_scope(
        self,
        scope: p.Infra.DocScope,
        *,
        params: p.Infra.AuditScopeParams,
    ) -> p.Infra.DocsPhaseReport:
        """Audit one scope and persist the standard reports.

        Capture the governed Markdown paths once for the detectors and report.

        Returns:
            The resulting ``m.Infra.DocsPhaseReport``.

        """
        markdown_paths = tuple(u.Infra.iter_scope_markdown_files(scope))
        scope = scope.model_copy(update={"audit_markdown_paths": markdown_paths})
        checks, issues = self._collect_issues(scope, params.check)
        docstring_coverage = (
            u.Infra.docs_public_docstring_coverage(scope)
            if "docstrings" in checks or params.docstring_min is not None
            else None
        )
        report = self._audit_report(
            scope,
            issues=issues,
            checks=checks,
            params=params,
            docstring_coverage=docstring_coverage,
        )
        self.write_audit_reports(
            scope,
            issues,
            set(checks),
            docstring_coverage=docstring_coverage,
            to_markdown_fn=u.Infra.docs_audit_markdown,
        )
        self.logger.info(
            "docs_audit_scope_completed",
            project=scope.name,
            phase="audit",
            result=report.result,
            reason=report.reason,
        )
        return report

    @override
    def execute(self) -> p.Result[bool]:
        """Execute the configured docs audit flow.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        return self._propagate_phase_outcome(
            "audit",
            self.audit(
                repository_root=self.repository_root,
                projects=self.selected_projects,
                output_dir=self.output_dir,
                params=m.Infra.AuditScopeParams(
                    check=self.checks,
                    docstring_min=self.docstring_min,
                ),
            ),
            failure_predicate=lambda report: not report.passed,
        )


if __name__ == "__main__":
    raise SystemExit(0)


__all__: list[str] = ["FlextInfraDocAuditor"]
