"""Build helpers for docs services.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import p
from flext_infra._utilities import _docs

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesDocsBuild:
    """Reusable build helpers exposed through ``u.Infra``."""

    @staticmethod
    def docs_mkdocs_config_files(scope: p.Infra.DocScope) -> tuple[Path, ...]:
        """Return primary mkdocs.yml then optional product mkdocs.yaml.

        Returns:
            Primary mkdocs.yml then optional product mkdocs.yaml.

        """
        return (_docs.FlextInfraUtilitiesDocsScopePaths).docs_mkdocs_config_paths(
            scope.path
        )

    @staticmethod
    def docs_run_mkdocs(scope: p.Infra.DocScope) -> p.Infra.DocsPhaseReport:
        """Run MkDocs for primary yml and optional product yaml configs.

        Returns:
            The resulting ``m.Infra.DocsPhaseReport``.

        """
        configs = FlextInfraUtilitiesDocsBuild.docs_mkdocs_config_files(scope)
        if not configs:
            return flext_infra.m.Infra.DocsPhaseReport(
                phase="build",
                scope=scope.name,
                result=flext_infra.c.Infra.ResultStatus.FAIL,
                reason="mkdocs.yml not found",
                site_dir="",
                passed=False,
            )
        primary_report: p.Infra.DocsPhaseReport | None = None
        for settings in configs:
            suffix = "" if settings.suffix == ".yml" else "-product"
            report = FlextInfraUtilitiesDocsBuild._docs_run_one_mkdocs(
                scope,
                settings=settings,
                site_suffix=suffix,
            )
            if primary_report is None:
                primary_report = report
            if not report.passed:
                return report
        if primary_report is None:
            return flext_infra.m.Infra.DocsPhaseReport(
                phase="build",
                scope=scope.name,
                result=flext_infra.c.Infra.ResultStatus.FAIL,
                reason="mkdocs build produced no report",
                site_dir="",
                passed=False,
            )
        if len(configs) > 1:
            return primary_report.model_copy(
                update={
                    "reason": (
                        f"{primary_report.reason}; product mkdocs.yaml also built"
                    ),
                },
            )
        return primary_report

    @staticmethod
    def _docs_run_one_mkdocs(
        scope: p.Infra.DocScope,
        *,
        settings: Path,
        site_suffix: str,
    ) -> p.Infra.DocsPhaseReport:
        """Build one MkDocs config file into a site directory.

        ProperDocs owns strict warning accounting; its first failure escapes.

        Returns:
            The resulting ``m.Infra.DocsPhaseReport``.

        """
        site_dir = (
            scope.path
            / flext_infra.c.Infra.DEFAULT_DOCS_OUTPUT_DIR
            / f"{flext_infra.c.Infra.DIR_SITE}{site_suffix}"
        )
        FlextInfraUtilitiesDocsBuild._run_mkapi(scope, settings, site_dir)
        return flext_infra.m.Infra.DocsPhaseReport(
            phase="build",
            scope=scope.name,
            result=flext_infra.c.Infra.ResultStatus.OK,
            reason=f"build succeeded ({settings.name})",
            site_dir=site_dir.as_posix(),
            passed=True,
            strict=True,
        )

    @staticmethod
    def _run_mkapi(
        scope: p.Infra.DocScope,
        settings: Path,
        site_dir: Path,
    ) -> None:
        """Run the docs engine's native strict build as a child process."""
        with u.Cli.file_changes_lock(
            _docs.FlextInfraUtilitiesDocsBase.docs_output_lock_path(settings.parent),
        ):
            plan = u.Cli.atomic_plan_directory_chain(site_dir).unwrap()
            created: list[p.Cli.AtomicDirectoryState] = []
            _ = u.Cli.atomic_create_directory_chain_guarded(
                plan,
                permission_mode=flext_infra.config.Infra.codegen.modes.directory_generated,
                created=created,
            ).unwrap()
            u.Cli.verify_guarded_directory_chain(plan, created)
            result = u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    flext_infra.c.Infra.DOCS_ENGINE_MODULE,
                    "build",
                    "--strict",
                    "--clean",
                    "--config-file",
                    str(settings),
                    "--site-dir",
                    str(site_dir),
                ),
                flext_infra.m.Cli.RunRequest(cwd=settings.parent),
            ).map(lambda _: True)
            try:
                result.unwrap()
            except BaseException as primary:
                try:
                    FlextInfraUtilitiesDocsBuild._write_failed_build_reports(
                        scope,
                        result,
                        settings=settings,
                        site_dir=site_dir,
                    )
                except flext_infra.c.EXC_OS_RUNTIME_TYPE as publication_failure:
                    primary.add_note(
                        f"docs build receipt publication failed: {publication_failure}",
                    )
                raise
            u.Cli.verify_guarded_directory_chain(plan, created)

    @staticmethod
    def _write_failed_build_reports(
        scope: p.Infra.DocScope,
        result: p.Result[bool],
        *,
        settings: Path,
        site_dir: Path,
    ) -> None:
        """Persist structured failure evidence without copying child diagnostics."""
        process: p.Cli.ProcessOutcome | None = None
        match result.error_data:
            case {
                flext_infra.c.Cli.PROCESS_EXIT_CODE_KEY: int(return_code),
                flext_infra.c.Cli.PROCESS_TIMED_OUT_KEY: bool(timed_out),
                flext_infra.c.Cli.PROCESS_FORWARDED_SIGNAL_KEY: (
                    int() | None
                ) as signal,
            } if not isinstance(return_code, bool) and not isinstance(signal, bool):
                process = flext_infra.m.Cli.ProcessOutcome(
                    raw_return_code=return_code,
                    timed_out=timed_out,
                    forwarded_signal=signal,
                )
        report = flext_infra.m.Infra.DocsPhaseReport(
            phase="build",
            scope=scope.name,
            result=flext_infra.c.Infra.ResultStatus.FAIL,
            reason=f"strict build failed ({settings.name})",
            site_dir=site_dir.as_posix(),
            strict=True,
            passed=False,
        )
        FlextInfraUtilitiesDocsBuild.docs_write_build_reports(
            scope,
            report,
            process=process,
        )

    @staticmethod
    def docs_serve_mkdocs(
        scope: p.Infra.DocScope,
        *,
        dev_addr: str,
        livereload: bool,
        strict: bool,
    ) -> p.Infra.DocsPhaseReport:
        """Serve one scope through the docs engine's dev server (blocking).

        Returns:
            The resulting ``m.Infra.DocsPhaseReport``.

        """
        settings = scope.path / "mkdocs.yml"
        if not settings.exists():
            return flext_infra.m.Infra.DocsPhaseReport(
                phase="serve",
                scope=scope.name,
                result=flext_infra.c.Infra.ResultStatus.FAIL,
                reason="mkdocs.yml not found",
                site_dir="",
                passed=False,
            )
        _ = u.Cli.run(
            (
                sys.executable,
                "-m",
                flext_infra.c.Infra.DOCS_ENGINE_MODULE,
                "serve",
                "--config-file",
                str(settings.resolve()),
                "--dev-addr",
                dev_addr,
                "--strict" if strict else "--no-strict",
                *(() if livereload else ("--no-livereload",)),
            ),
            flext_infra.m.Cli.RunRequest(
                output=flext_infra.c.Cli.ProcessOutputMode.INHERIT,
                cwd=settings.resolve().parent,
            ),
        ).unwrap()
        return flext_infra.m.Infra.DocsPhaseReport(
            phase="serve",
            scope=scope.name,
            result=flext_infra.c.Infra.ResultStatus.OK,
            reason="dev server stopped",
            site_dir="",
            passed=True,
        )

    @staticmethod
    def docs_write_build_reports(
        scope: p.Infra.DocScope,
        report: p.Infra.DocsPhaseReport,
        *,
        process: p.Cli.ProcessOutcome | None = None,
    ) -> None:
        """Persist the build report and its optional native process outcome."""
        payload = {flext_infra.c.Infra.RK_SUMMARY: report.model_dump(mode="json")}
        if process is not None:
            payload["process"] = flext_infra.m.Cli.ProcessOutcome.model_validate(
                process, from_attributes=True
            ).model_dump(mode="json")
        _ = _docs.FlextInfraUtilitiesDocsBase.write_json_report(
            scope.report_dir / flext_infra.c.Infra.DOCS_BUILD_SUMMARY_FILENAME,
            payload,
        ).unwrap()
        lines = [
            "# Docs Build Report",
            "",
            f"Scope: {report.scope}",
            f"Result: {report.result}",
            f"Reason: {report.reason}",
            f"Site dir: {report.site_dir}",
        ]
        if process is not None:
            lines.extend((
                f"Return code: {process.raw_return_code}",
                f"Timed out: {process.timed_out}",
                f"Forwarded signal: {process.forwarded_signal}",
            ))
        _ = _docs.FlextInfraUtilitiesDocsBase.write_markdown(
            scope.report_dir / flext_infra.c.Infra.DOCS_BUILD_REPORT_FILENAME,
            lines,
        ).unwrap()


__all__: list[str] = ["FlextInfraUtilitiesDocsBuild"]
