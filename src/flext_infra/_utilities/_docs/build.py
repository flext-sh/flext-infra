"""Build helpers for docs services.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from flext_cli import u
from packaging.version import Version

from flext_infra import c, config, m, p
from flext_infra._utilities._docs import (
    FlextInfraUtilitiesDocsBase,
    FlextInfraUtilitiesDocsScopePaths,
)


class FlextInfraUtilitiesDocsBuild:
    """Reusable build helpers exposed through ``u.Infra``."""

    @staticmethod
    def docs_mkdocs_config_files(scope: p.Infra.DocScope) -> tuple[Path, ...]:
        """Return primary mkdocs.yml then optional product mkdocs.yaml.

        Returns:
            Primary mkdocs.yml then optional product mkdocs.yaml.

        """
        return FlextInfraUtilitiesDocsScopePaths.docs_mkdocs_config_paths(scope.path)

    @staticmethod
    def docs_run_mkdocs(scope: p.Infra.DocScope) -> p.Infra.DocsPhaseReport:
        """Run MkDocs for primary yml and optional product yaml configs.

        Returns:
            The resulting ``m.Infra.DocsPhaseReport``.

        """
        configs = FlextInfraUtilitiesDocsBuild.docs_mkdocs_config_files(scope)
        if not configs:
            return m.Infra.DocsPhaseReport(
                phase="build",
                scope=scope.name,
                result=c.Infra.ResultStatus.FAIL,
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
            return m.Infra.DocsPhaseReport(
                phase="build",
                scope=scope.name,
                result=c.Infra.ResultStatus.FAIL,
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
            / c.Infra.DEFAULT_DOCS_OUTPUT_DIR
            / f"{c.Infra.DIR_SITE}{site_suffix}"
        )
        FlextInfraUtilitiesDocsBuild._run_mkapi(scope, settings, site_dir)
        return m.Infra.DocsPhaseReport(
            phase="build",
            scope=scope.name,
            result=c.Infra.ResultStatus.OK,
            reason=f"build succeeded ({settings.name})",
            site_dir=site_dir.as_posix(),
            passed=True,
            strict=True,
        )

    @staticmethod
    def docs_require_git_floor(cwd: Path) -> None:
        """Reject a Git older than the strict docs build's revision history needs.

        Raises:
            RuntimeError: The installed Git predates the declared minimum.

        """
        reported = (
            u.Cli
            .run((c.Infra.GIT, "--version"), m.Cli.RunRequest(cwd=cwd))
            .map(lambda output: output.stdout.strip())
            .unwrap()
        )
        installed = reported.removeprefix("git version ").split()[0]
        minimum = c.Infra.DOCS_GIT_MINIMUM_VERSION
        if Version(installed).release < Version(minimum).release:
            msg = (
                f"docs build requires Git >= {minimum} for strict revision "
                f"history; installed Git reports {reported!r}"
            )
            raise RuntimeError(msg)

    @staticmethod
    def _run_mkapi(
        scope: p.Infra.DocScope,
        settings: Path,
        site_dir: Path,
    ) -> None:
        """Run the docs engine's native strict build as a child process."""
        FlextInfraUtilitiesDocsBuild.docs_require_git_floor(settings.parent)
        with u.Cli.file_changes_lock(
            FlextInfraUtilitiesDocsBase.docs_output_lock_path(settings.parent),
        ):
            plan = u.Cli.atomic_plan_directory_chain(site_dir).unwrap()
            created: list[p.Cli.AtomicDirectoryState] = []
            _ = u.Cli.atomic_create_directory_chain_guarded(
                plan,
                permission_mode=config.Infra.codegen.modes.directory_generated,
                created=created,
            ).unwrap()
            u.Cli.verify_guarded_directory_chain(plan, created)
            result = u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    c.Infra.DOCS_ENGINE_MODULE,
                    "build",
                    "--strict",
                    "--clean",
                    "--config-file",
                    str(settings),
                    "--site-dir",
                    str(site_dir),
                ),
                m.Cli.RunRequest(cwd=settings.parent),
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
                except c.EXC_OS_RUNTIME_TYPE as publication_failure:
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
                c.Cli.PROCESS_EXIT_CODE_KEY: int(return_code),
                c.Cli.PROCESS_TIMED_OUT_KEY: bool(timed_out),
                c.Cli.PROCESS_FORWARDED_SIGNAL_KEY: (int() | None) as signal,
            } if not isinstance(return_code, bool) and not isinstance(signal, bool):
                process = m.Cli.ProcessOutcome(
                    raw_return_code=return_code,
                    timed_out=timed_out,
                    forwarded_signal=signal,
                )
        report = m.Infra.DocsPhaseReport(
            phase="build",
            scope=scope.name,
            result=c.Infra.ResultStatus.FAIL,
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
            return m.Infra.DocsPhaseReport(
                phase="serve",
                scope=scope.name,
                result=c.Infra.ResultStatus.FAIL,
                reason="mkdocs.yml not found",
                site_dir="",
                passed=False,
            )
        _ = u.Cli.run(
            (
                sys.executable,
                "-m",
                c.Infra.DOCS_ENGINE_MODULE,
                "serve",
                "--config-file",
                str(settings.resolve()),
                "--dev-addr",
                dev_addr,
                "--strict" if strict else "--no-strict",
                *(() if livereload else ("--no-livereload",)),
            ),
            m.Cli.RunRequest(
                output=c.Cli.ProcessOutputMode.INHERIT, cwd=settings.resolve().parent
            ),
        ).unwrap()
        return m.Infra.DocsPhaseReport(
            phase="serve",
            scope=scope.name,
            result=c.Infra.ResultStatus.OK,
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
        payload = {c.Infra.RK_SUMMARY: report.model_dump(mode="json")}
        if process is not None:
            payload["process"] = m.Cli.ProcessOutcome.model_validate(
                process, from_attributes=True
            ).model_dump(mode="json")
        _ = FlextInfraUtilitiesDocsBase.write_json_report(
            scope.report_dir / c.Infra.DOCS_BUILD_SUMMARY_FILENAME,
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
        _ = FlextInfraUtilitiesDocsBase.write_markdown(
            scope.report_dir / c.Infra.DOCS_BUILD_REPORT_FILENAME,
            lines,
        ).unwrap()


__all__: list[str] = ["FlextInfraUtilitiesDocsBuild"]
