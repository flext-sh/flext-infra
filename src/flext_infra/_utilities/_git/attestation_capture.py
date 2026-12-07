"""Gate command capture owned by the signed gate attestation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import platform
import shlex
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from flext_cli import u

from flext_infra import c, m, p, r, settings
from flext_infra._utilities import (
    FlextInfraUtilitiesBase,
    FlextInfraUtilitiesProjectDiscovery,
)
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitAttestationEvidence,
    FlextInfraUtilitiesGitSemanticIdentity,
)


class FlextInfraUtilitiesGitAttestationCapture(
    FlextInfraUtilitiesGitAttestationEvidence
):
    """Capture gate commands and their index-bound evidence before attestation."""

    @classmethod
    def git_capture_gate(
        cls,
        request: p.Infra.GateCaptureRequest,
        *,
        inputs: p.Infra.CodegenInputs,
        load_inputs: Callable[[Path], p.Result[p.Infra.CodegenInputs]],
        read_runtime_identity: Callable[[Sequence[str]], p.Result[str]],
    ) -> p.Result[p.Infra.GateCaptureReport]:
        """Execute the original checker once and retain its native evidence.

        Optional measurement profiles that checker through the shared CLI owner,
        preserving the same arguments, outcome and invocation directory.

        Returns:
            The resulting ``p.Result[p.Infra.GateCaptureReport]``.

        """
        root = request.repository_root.resolve()
        phase = request.phase
        gates = request.gates or ",".join(
            FlextInfraUtilitiesBase.selected_check_gates(
                inputs.spec.make, c.Infra.CheckGateSet.CHECK, phase=phase
            )
        )
        if not gates:
            return r[p.Infra.GateCaptureReport].fail(
                "no active check gates remain in the selected context",
            )
        directory = inputs.spec.make.gate_receipts_directory
        if directory.is_absolute() or ".." in directory.parts:
            return r[p.Infra.GateCaptureReport].fail(
                "gate receipts directory must remain repository-relative",
            )
        started = datetime.now(tz=UTC)
        run_id = started.strftime("%Y%m%dT%H%M%S.%fZ") + f"-{os.getpid()}"
        report_root = root / directory / run_id
        u.Cli.ensure_dir(report_root).unwrap()
        command = (
            sys.executable,
            "-m",
            "flext_infra",
            "check",
            "run",
            "--repository-root",
            str(root),
            "--gates",
            gates,
            "--phase",
            phase.value,
            "--scope",
            c.Infra.CodegenConformScope.ALL.value,
            "--reports-dir",
            str(report_root / c.Infra.VERB_CHECK),
            *(
                ("--report-output", str(request.report_output))
                if request.report_output is not None
                else ()
            ),
        )
        native_request = m.Infra.RunCommand.model_validate(
            {
                "repository_root": root,
                "gates": gates,
                "phase": phase,
                "scope": c.Infra.CodegenConformScope.ALL,
            },
        )
        started_capture = cls.git_begin_gate_capture(
            m.Infra.GateCaptureBeginRequest(
                repository_root=root,
                gate=c.Infra.VERB_CHECK,
                command=command,
                intent=m.Infra.GateExecutionIntent(
                    phase=phase,
                    requested_gates=tuple(native_request.gates),
                ),
                runtime_identity=read_runtime_identity(native_request.gates).unwrap(),
            ),
            inputs=inputs,
        )
        u.Cli.atomic_write_text_file(
            report_root / c.Infra.GATE_CAPTURE_START_FILENAME,
            started_capture.model_dump_json(round_trip=True) + "\n",
        ).unwrap()
        native = u.Cli.run_to_file(
            command,
            report_root / "execution.log",
            cwd=root,
            # A profiled capture profiles the captured check command itself.
            options=m.Cli.ProcessOptions(
                live=True,
                env=(
                    {
                        "FLEXT_INFRA_PROFILE_OUTPUT": str(
                            report_root / c.Infra.CHECK_PROFILE_FILENAME
                        )
                    }
                    if settings.Infra.profile
                    else None
                ),
            ),
        )
        if native.failure:
            return r[p.Infra.GateCaptureReport].from_failure(native)
        process = m.Cli.ProcessOutcome.model_validate(
            native.value, from_attributes=True
        )
        report_paths = tuple(
            sorted(
                (report_root / c.Infra.VERB_CHECK).rglob(
                    c.Infra.CHECK_REPORT_SARIF_FILENAME
                )
            )
        )
        reports = cls.git_capture_report_bindings(
            root,
            tuple(
                (path, c.Infra.GateEvidenceReportKind.CHECK_SARIF)
                for path in report_paths
            ),
        ).unwrap()
        return cls.git_finish_gate_capture(
            m.Infra.GateCaptureFinishRequest.model_validate({
                "started": (started_capture),
                "process": (process),
                "reports": (reports),
                "report_root": (report_root),
                "runtime_identity": (
                    read_runtime_identity(native_request.gates).unwrap()
                ),
            }),
            inputs=load_inputs(root),
        )

    @classmethod
    def _index_tree(cls, root: Path) -> str | None:
        """Return the tree the next commit records: the index, not ``HEAD``.

        The commit hook tests the staged candidate, so the receipt binds the
        tree ``git commit`` is about to write; on a clean checkout it equals
        ``HEAD^{tree}``. An unmerged index has no committable tree, so the
        receipt records none and can never be attested.

        Returns:
            The index tree object id, or ``None`` while the index is unmerged.

        """
        repo = cls._repo(root)
        if repo.git.ls_files("--unmerged"):
            return None
        return str(repo.git.write_tree())

    @staticmethod
    def _outside_index(porcelain: str) -> bool:
        """Report whether any change lies outside the index.

        A staged change (worktree column blank) is part of the candidate; an
        unstaged or untracked change is not, so the tested bytes would differ
        from the committed tree.

        Returns:
            Whether any porcelain entry has a worktree-side change.

        """
        return any(line[1:2] != " " for line in porcelain.splitlines() if line.strip())

    @classmethod
    def git_begin_gate_capture(
        cls,
        request: p.Infra.GateCaptureBeginRequest,
        *,
        inputs: p.Infra.CodegenInputs,
    ) -> p.Infra.GateCaptureStart:
        """Inspect the candidate before its original producer executes.

        Returns:
            The retained pre-execution capture record.

        """
        root = request.repository_root
        identity = FlextInfraUtilitiesGitSemanticIdentity.git_identity(
            m.Infra.GitRepoRequest(repo_root=root)
        )
        policy = c.Infra.GateAcceptancePolicy(inputs.spec.make.gate_acceptance_policy)
        return m.Infra.GateCaptureStart.model_validate({
            "repository_root": (root),
            "gate": (request.gate),
            "command": (request.command),
            "intent": (request.intent),
            "repository": (identity.value.origin_remote if identity.success else None),
            "commit_sha": (identity.value.head_oid if identity.success else None),
            "tree_sha": (cls._index_tree(root) if identity.success else None),
            "dirty": (
                cls._outside_index(identity.value.porcelain)
                if identity.success
                else None
            ),
            "runtime_identity": (request.runtime_identity),
            "issue": (identity.error if identity.failure else None),
            "context_digest": (
                cls._gate_capture_context_digest(
                    root,
                    request.gate,
                    request.intent,
                    inputs,
                    request.runtime_identity,
                )
            ),
            "policy": (policy),
            "policy_digest": (f"sha256:{u.Cli.sha256_content(policy)}"),
            "started_at": (datetime.now(tz=UTC).isoformat()),
        })

    @staticmethod
    def _gate_capture_context_digest(
        repository_root: Path,
        gate: str,
        intent: p.Infra.GateExecutionIntent,
        inputs: p.Infra.CodegenInputs,
        runtime_identity: str,
    ) -> str:
        """Bind effective target configuration and native runtime without paths.

        Returns:
            The digest of the effective configuration and execution context.

        """
        sources = "\n".join(
            f"{source.path.name}:"
            + (
                u.Cli.sha256_bytes(source.content)
                if source.content is not None
                else "absent"
            )
            for source in inputs.sources
        )
        inside_git = FlextInfraUtilitiesGitSemanticIdentity.git_is_inside_work_tree(
            m.Infra.GitRepoRequest(repo_root=repository_root),
        ).unwrap()
        runtime_root = (
            FlextInfraUtilitiesProjectDiscovery.runtime_owner_root(
                repository_root,
            ).unwrap()
            if inside_git.value
            else repository_root
        )
        resolver_inputs: list[str] = []
        for name in (c.PYPROJECT_FILENAME, c.Infra.UV_LOCK_FILENAME):
            state = u.Cli.atomic_read_binary_file_state(
                runtime_root / name,
                required=False,
            ).unwrap()
            digest = (
                u.Cli.sha256_bytes(state.content)
                if state.content is not None
                else "absent"
            )
            resolver_inputs.append(f"resolver:{name}:{digest}")
        material = "\n".join((
            sys.version,
            platform.platform(),
            gate,
            runtime_identity,
            intent.model_dump_json(round_trip=True),
            inputs.spec.model_dump_json(round_trip=True),
            sources,
            *resolver_inputs,
        ))
        return f"sha256:{u.Cli.sha256_content(material)}"

    @classmethod
    def git_finish_gate_capture(
        cls,
        request: p.Infra.GateCaptureFinishRequest,
        *,
        inputs: p.Result[p.Infra.CodegenInputs],
    ) -> p.Result[p.Infra.GateCaptureReport]:
        """Publish original native facts without rerunning or accepting the stage.

        Returns:
            The retained capture report or its first failure.

        """
        started = request.started
        root = started.repository_root
        after = FlextInfraUtilitiesGitSemanticIdentity.git_identity(
            m.Infra.GitRepoRequest(repo_root=root)
        )
        issue: str | None = None
        if inputs.failure:
            issue = inputs.error
        elif (
            issue is None
            and started.context_digest
            != cls._gate_capture_context_digest(
                root,
                started.gate,
                started.intent,
                inputs.value,
                request.runtime_identity,
            )
        ):
            issue = (
                "original gate configuration or native runtime changed during execution"
            )
        receipt: Path | None = None
        if issue is None:
            captured = cls._captured_gate_evidence(
                started,
                request.process,
                request.reports,
                after.value if after.success else None,
            )
            if captured.failure:
                issue = captured.error
            else:
                receipt = request.report_root / c.Infra.GATE_ORIGINAL_RECEIPT_FILENAME
                u.Cli.atomic_write_text_file(
                    receipt,
                    captured.value.model_dump_json(round_trip=True) + "\n",
                ).unwrap()
        result = m.Infra.GateCaptureReport.model_validate({
            "process": (request.process),
            "receipt": (receipt),
            "issues": (
                (
                    m.Infra.Issue(
                        file=str(root),
                        line=0,
                        column=0,
                        code=c.Infra.ToolOutcome.ERROR.value,
                        severity="error",
                        message=issue,
                        locations=(),
                        related_locations=(),
                    ),
                )
                if issue is not None
                else ()
            ),
        })
        u.Cli.atomic_write_text_file(
            request.report_root / c.Infra.GATE_CAPTURE_RESULT_FILENAME,
            result.model_dump_json(round_trip=True) + "\n",
        ).unwrap()
        return r[p.Infra.GateCaptureReport].ok(result)

    @staticmethod
    def git_capture_report_bindings(
        root: Path,
        paths: tuple[tuple[Path, c.Infra.GateEvidenceReportKind], ...],
    ) -> p.Result[tuple[p.Infra.GateReportEvidence, ...]]:
        """Capture producer-owned report bytes through the atomic read owner.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.GateReportEvidence, ...]]``.

        """
        reports: list[p.Infra.GateReportEvidence] = []
        for path, kind in paths:
            content = (
                u.Cli
                .atomic_read_binary_file_state(path, required=True)
                .unwrap()
                .content
            )
            if content is None:
                return r[tuple[p.Infra.GateReportEvidence, ...]].fail(
                    f"required original checker report has no captured bytes: {path}",
                )
            reports.append(
                m.Infra.GateReportEvidence(
                    path=path.relative_to(root),
                    digest=f"sha256:{u.Cli.sha256_bytes(content)}",
                    kind=kind,
                )
            )
        return r[tuple[p.Infra.GateReportEvidence, ...]].ok(tuple(reports))

    @classmethod
    def _captured_gate_evidence(
        cls,
        started: p.Infra.GateCaptureStart,
        process: p.Cli.ProcessOutcome,
        reports: tuple[p.Infra.GateReportEvidence, ...],
        after: p.Infra.GitIdentityReport | None,
    ) -> p.Result[p.Infra.GateCommandEvidence]:
        """Bind the original producer reports to the observed candidate.

        Returns:
            The resulting ``p.Result[p.Infra.GateCommandEvidence]``.

        """
        if not reports:
            return r[p.Infra.GateCommandEvidence].fail(
                "original producer has no complete report inventory",
            )
        evidence = m.Infra.GateCommandEvidence.model_validate({
            "scope": ("workspace"),
            "runtime_identity": (started.runtime_identity),
            "gate": (started.gate),
            "process": (process),
            "native_outcome": (c.Infra.ToolOutcome.ERROR),
            "intent": (started.intent),
            "policy": (started.policy),
            "policy_digest": (started.policy_digest),
            "context_digest": (started.context_digest),
            "reports": (reports),
            "result_digest": (
                f"sha256:{
                    u.Cli.sha256_content(process.model_dump_json(round_trip=True))
                }"
            ),
            "started_at": (started.started_at),
            "completed_at": (datetime.now(tz=UTC).isoformat()),
            "command_digest": (
                f"sha256:{u.Cli.sha256_content(shlex.join(started.command))}"
            ),
            "repository": (started.repository),
            "commit_sha": (started.commit_sha),
            "tree_sha": (started.tree_sha),
            "dirty": (started.dirty),
            "after_repository": (after.origin_remote if after is not None else None),
            "after_commit_sha": (after.head_oid if after is not None else None),
            "after_tree_sha": (
                cls._index_tree(started.repository_root) if after is not None else None
            ),
            "after_dirty": (
                cls._outside_index(after.porcelain) if after is not None else None
            ),
        })
        classified = cls._original_report_outcome(started.repository_root, evidence)
        if classified.failure:
            return r[p.Infra.GateCommandEvidence].from_failure(classified)
        return r[p.Infra.GateCommandEvidence].ok(
            evidence.model_copy(update={"native_outcome": classified.value}),
        )


__all__: list[str] = ["FlextInfraUtilitiesGitAttestationCapture"]
