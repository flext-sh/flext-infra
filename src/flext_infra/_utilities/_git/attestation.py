"""SSH-signed Git gate attestation owner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import platform
import re
import shlex
import shutil
import sys
import tempfile
from base64 import b64decode
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar

from flext_cli import u
from git import GitCommandError, GitError

from flext_infra import c, m, p, r, settings
from flext_infra._utilities import (
    FlextInfraUtilitiesBase,
    FlextInfraUtilitiesProjectManagedArtifacts,
)
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitAttestationEvidence,
    FlextInfraUtilitiesGitSemanticIdentity,
    FlextInfraUtilitiesGitWorktreeIO,
)
from flext_infra._utilities.runtime_owner import FlextInfraUtilitiesRuntimeOwner


class FlextInfraUtilitiesGitAttestation(FlextInfraUtilitiesGitAttestationEvidence):
    """Create and verify immutable SSH-signed gate tags."""

    _TAG_PREFIX: ClassVar[str] = (
        "attest/gates/"
        + c.Infra.GateAttestationSchema.V3.value.rsplit("/", maxsplit=1)[-1]
    )
    _SSH_SIGNATURE_MARKER: ClassVar[str] = "\n-----BEGIN SSH SIGNATURE-----"

    @classmethod
    def git_signing_identity(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitSigningIdentityReport]:
        """Read only native signing references and their effective provenance.

        No signing/default-key command, key file or credential helper is invoked.

        Returns:
            Declared public metadata and each native configuration query outcome.

        """
        root = request.repo_root.expanduser().resolve()
        observations: list[p.Infra.GitSigningConfigObservation] = []
        for key in c.Infra.GIT_SIGNING_CONFIGURATION_KEYS:
            observed = cls._signing_config_observation(root, key)
            if observed.failure:
                return r[p.Infra.GitSigningIdentityReport].from_failure(observed)
            observations.append(observed.value)
        signing_format, signing_key, allowed_signers = observations
        if any(item.value is not None and not item.value for item in observations):
            return r[p.Infra.GitSigningIdentityReport].fail(
                "native Git signing configuration declares an empty reference",
            )
        if signing_format.value not in {None, "openpgp", "x509", "ssh"}:
            return r[p.Infra.GitSigningIdentityReport].fail(
                "native Git signing configuration declares an unsupported format",
            )
        key = signing_key.value
        trust = allowed_signers.value
        ssh = signing_format.value == "ssh"
        inline = ssh and key is not None and key.startswith(("key::", "ssh-"))
        if inline and key is not None:
            try:
                cls._validate_inline_ssh_key(key)
            except ValueError as error:
                return r[p.Infra.GitSigningIdentityReport].fail(
                    "native Git signing configuration declares a malformed public key",
                    exception=error,
                )
        return r[p.Infra.GitSigningIdentityReport].ok(
            m.Infra.GitSigningIdentityReport.model_validate({
                "repo_root": (root),
                "signing_format": (signing_format.value),
                "key_path": (
                    Path(key) if ssh and key is not None and not inline else None
                ),
                "inline_public_key": (inline),
                "public_fingerprint": (None),
                "allowed_signers_path": (Path(trust) if trust is not None else None),
                "observations": (tuple(observations)),
            }),
        )

    @staticmethod
    def _validate_inline_ssh_key(key: str) -> None:
        """Decode one inline SSH public key envelope and verify its key material.

        Raises:
            ValueError: If the envelope does not split into a key kind plus
                base64 payload, the payload is not valid base64, or the
                decoded blob does not start with its declared key kind.

        """
        kind, encoded, *_ = key.removeprefix("key::").split(maxsplit=2)
        blob = b64decode(encoded, validate=True)
        size = int.from_bytes(blob[:4], "big")
        if len(blob) <= 4 + size or blob[4 : 4 + size] != kind.encode("ascii"):
            msg = "malformed SSH public key envelope"
            raise ValueError(msg)

    @staticmethod
    def _signing_config_observation(
        root: Path,
        key: str,
    ) -> p.Result[p.Infra.GitSigningConfigObservation]:
        """Read one exact Git setting using its NUL-delimited native protocol.

        Returns:
            The effective scope/origin/value, or a native absent-key observation.

        """
        query = u.Cli.run_raw(
            ("git", "config", "get", "--null", "--show-origin", "--show-scope", key),
            cwd=root,
        )
        if query.failure:
            return r[p.Infra.GitSigningConfigObservation].from_failure(query)
        output = query.value
        process = m.Cli.ProcessOutcome.model_validate(
            output.outcome,
            from_attributes=True,
        )
        scope: str | None
        origin: str | None
        value: str | None
        if (
            not process.timed_out
            and process.forwarded_signal is None
            and process.raw_return_code == 1
            and not output.stdout
            and not output.stderr
        ):
            scope = origin = value = None
        elif not u.Cli.process_succeeded(process):
            if not output.stderr:
                return r[p.Infra.GitSigningConfigObservation].fail(
                    f"native Git signing query failed: {key}; "
                    f"raw_return_code={process.raw_return_code}; "
                    f"timed_out={process.timed_out}; "
                    f"forwarded_signal={process.forwarded_signal}",
                )
            return r[p.Infra.GitSigningConfigObservation].fail(
                output.stderr,
            )
        else:
            match output.stdout.split("\0"):
                case [scope, origin, value, ""] if scope and origin:
                    pass
                case _:
                    return r[p.Infra.GitSigningConfigObservation].fail(
                        "native Git signing configuration returned "
                        "malformed origin data",
                    )
        return r[p.Infra.GitSigningConfigObservation].ok(
            m.Infra.GitSigningConfigObservation(
                key=key,
                scope=scope,
                origin=origin,
                value=value,
                process=process,
            ),
        )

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
        begun = cls.git_begin_gate_capture(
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
        if begun.failure:
            return r[p.Infra.GateCaptureReport].from_failure(begun)
        started_capture = begun.value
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
    def _candidate_tree(cls, root: Path) -> str:
        """Return the tree of the worktree bytes the gates read.

        The gates read the worktree, which the converge step rewrites without
        staging. The tree is written from a scratch copy of the index after
        ``add -A`` (ignored paths stay out, untracked files go in), so the real
        index is untouched and the receipt binds exactly what was tested; on a
        clean checkout it equals ``HEAD^{tree}``.

        Returns:
            The object id of the worktree tree written from the scratch index.

        """
        repo = cls._repo(root)
        deadline = settings.Infra.git_command_timeout_seconds
        source = Path(str(repo.working_tree_dir)) / str(
            repo.git.rev_parse(
                c.Infra.GIT_PATH_OPTION,
                c.Infra.GIT_INDEX_NAME,
                kill_after_timeout=deadline,
            ),
        )
        with tempfile.TemporaryDirectory(dir=repo.common_dir) as staging:
            scratch = Path(staging) / c.Infra.GIT_INDEX_NAME
            if source.is_file():
                # copy2 keeps the index mtime, so Git's racy-entry rehash still fires.
                shutil.copy2(source, scratch)
            with repo.git.custom_environment(GIT_INDEX_FILE=str(scratch)):
                repo.git.add(c.Infra.GIT_ADD_ALL, kill_after_timeout=deadline)
                return str(repo.git.write_tree(kill_after_timeout=deadline))

    @classmethod
    def _submodules_dirty(cls, root: Path) -> bool:
        """Report whether any submodule worktree holds changes the tree cannot see.

        The tree records a submodule only as its gitlink commit, so edits inside
        it are invisible to ``_candidate_tree``. One ``status --porcelain=v2
        --ignore-submodules=none --untracked-files=all`` at the repository root
        reports them (nested submodules roll up into their parent). Every
        tracked submodule entry (``S`` field) that status lists is dirty: a moved
        commit, modified content, untracked files, or a gitlink added or
        removed. An untracked directory entry is a nested repository (status
        never descends into one), so an added submodule at any depth is dirty.
        An uninitialised submodule has no worktree, so nothing in it can be
        dirty and status lists nothing for it: it is clean. The capture start
        and its after-check use this one predicate.

        Returns:
            Whether any submodule worktree has local changes.

        """
        repo = cls._repo(root)
        with repo.git.custom_environment(GIT_OPTIONAL_LOCKS=c.ParserBooleanToken.ZERO):
            report = str(
                repo.git.status(
                    c.Infra.GIT_STATUS_PORCELAIN_V2,
                    c.Infra.GIT_STATUS_IGNORE_SUBMODULES_NONE,
                    c.Infra.GIT_STATUS_UNTRACKED_ALL,
                    c.Infra.GIT_STATUS_NUL_OPTION,
                    kill_after_timeout=settings.Infra.git_command_timeout_seconds,
                ),
            )
        base = Path(str(repo.working_tree_dir))
        entries = iter(report.split("\0"))
        for entry in entries:
            kind, _, rest = entry.partition(" ")
            if kind == c.Infra.GIT_STATUS_UNTRACKED:
                if rest.endswith("/") and (base / rest / c.Infra.GIT_DIR).exists():
                    return True
                continue
            if kind not in c.Infra.GIT_STATUS_TRACKED_KINDS:
                continue
            if kind == c.Infra.GIT_STATUS_RENAMED:
                next(entries, None)  # the rename's original path follows its own NUL
            submodule = rest.split(" ", maxsplit=2)[1]
            if submodule.startswith(c.Infra.GIT_STATUS_SUBMODULE_PREFIX):
                return True
        return False

    @classmethod
    def git_candidate_identity(cls, root: Path) -> p.Result[tuple[str, str]]:
        """Name the tree under test and the configured signer principal.

        Returns:
            The worktree tree the gates read and ``user.email``, or the Git failure.

        """
        try:
            repo = cls._repo(root)
            email = str(
                repo.git.config(
                    "--get",
                    "user.email",
                    kill_after_timeout=settings.Infra.git_command_timeout_seconds,
                )
            ).strip()
            return r[tuple[str, str]].ok((cls._candidate_tree(root), email))
        except (GitError, OSError, ValueError) as exc:
            return r[tuple[str, str]].fail(f"candidate identity failed: {exc}")

    @classmethod
    def _worktree_observation(cls, root: Path) -> p.Result[tuple[str, bool]]:
        """Observe the worktree tree and the submodule dirt, bounded by the timeout.

        Returns:
            The tree id and the dirty flag, or the Git failure.

        """
        try:
            return r[tuple[str, bool]].ok((
                cls._candidate_tree(root),
                cls._submodules_dirty(root),
            ))
        except (GitError, OSError, ValueError) as exc:
            return r[tuple[str, bool]].fail(f"worktree observation failed: {exc}")

    @staticmethod
    def _has_git_entry(root: Path) -> bool:
        """Report whether ``root`` is meant to be inside a repository.

        True when ``GIT_DIR`` is set, or when ``root`` or an ancestor holds a
        ``.git`` file, directory or symlink, or is itself a bare repository root.
        A broken ``.git`` is still an entry: the path is meant to be a repository.

        Returns:
            Whether a repository is declared for ``root``.

        """
        if os.environ.get(c.Infra.GIT_DIR_ENV):
            return True
        resolved = root.expanduser().resolve()
        return any(
            (candidate / c.Infra.GIT_DIR).exists()
            or (candidate / c.Infra.GIT_DIR).is_symlink()
            or all((candidate / name).exists() for name in c.Infra.GIT_BARE_MARKERS)
            for candidate in (resolved, *resolved.parents)
        )

    @classmethod
    def git_begin_gate_capture(
        cls,
        request: p.Infra.GateCaptureBeginRequest,
        *,
        inputs: p.Infra.CodegenInputs,
    ) -> p.Result[p.Infra.GateCaptureStart]:
        """Inspect the candidate before its original producer executes.

        Returns:
            The retained pre-execution capture record, or the Git failure.

        """
        root = request.repository_root
        identity = FlextInfraUtilitiesGitSemanticIdentity.git_identity(
            m.Infra.GitRepoRequest(repo_root=root),
            include_status=False,
        )
        # A path with no ``.git`` entry up its tree is not a repository: the capture
        # needs no Git identity there and records the issue. Any other identity
        # failure (corrupt gitfile, git missing, registry disagreement) fails it.
        if identity.failure and cls._has_git_entry(root):
            return r[p.Infra.GateCaptureStart].from_failure(identity)
        policy = c.Infra.GateAcceptancePolicy(inputs.spec.make.gate_acceptance_policy)
        born = identity.success and identity.value.head_oid is not None
        observed = (
            cls._worktree_observation(root)
            if born
            else r[tuple[str, bool]].ok(("", False))
        )
        if observed.failure:
            return r[p.Infra.GateCaptureStart].from_failure(observed)
        tree, dirty = observed.value
        capture = m.Infra.GateCaptureStart.model_validate({
            "repository_root": (root),
            "gate": (request.gate),
            "command": (request.command),
            "intent": (request.intent),
            "repository": (identity.value.origin_remote if identity.success else None),
            "commit_sha": (identity.value.head_oid if identity.success else None),
            "tree_sha": (tree if born else None),
            "dirty": (dirty if born else None),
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
        return r[p.Infra.GateCaptureStart].ok(capture)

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
            FlextInfraUtilitiesRuntimeOwner.runtime_owner_root(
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
            m.Infra.GitRepoRequest(repo_root=root),
            include_status=False,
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
        born = after is not None and after.head_oid is not None
        observed = (
            cls._worktree_observation(started.repository_root)
            if born
            else r[tuple[str, bool]].ok(("", False))
        )
        if observed.failure:
            return r[p.Infra.GateCommandEvidence].from_failure(observed)
        after_tree, after_dirty = observed.value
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
            "after_tree_sha": (after_tree if born else None),
            "after_dirty": (after_dirty if born else None),
        })
        classified = cls._original_report_outcome(started.repository_root, evidence)
        if classified.failure:
            return r[p.Infra.GateCommandEvidence].from_failure(classified)
        return r[p.Infra.GateCommandEvidence].ok(
            evidence.model_copy(update={"native_outcome": classified.value}),
        )

    @classmethod
    def _attestation_tag(
        cls,
        request: p.Infra.GateAttestationVerifyRequest,
        receipt_digest: str,
    ) -> str:
        context = u.Cli.sha256_content(
            f"{request.context_digest}\n{request.policy}\n{request.policy_digest}",
        )
        return (
            f"{cls._TAG_PREFIX}/{receipt_digest.removeprefix('sha256:')}/"
            f"{context}/{request.expected_gates[0]}"
        )

    @staticmethod
    def _attestation_paths(
        request: p.Infra.GateAttestationCreateRequest
        | p.Infra.GateAttestationVerifyRequest,
    ) -> p.Result[tuple[Path, Path]]:
        repo_root = Path(request.workspace).expanduser().resolve()
        allowed = Path(request.allowed_signers).expanduser().resolve()
        if not allowed.is_file():
            return r[tuple[Path, Path]].fail(
                f"allowed_signers file not found: {allowed}",
            )
        return r[tuple[Path, Path]].ok((repo_root, allowed))

    @classmethod
    def _attestation_predicate(
        cls,
        request: p.Infra.GateAttestationCreateRequest,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> p.Result[p.Infra.GateAttestationPredicate]:

        repo_root = Path(request.workspace).expanduser().resolve()
        repo = cls._repo(repo_root)
        evidence_result = cls._original_gate_evidence(repo_root, request)
        if evidence_result.failure:
            return r[p.Infra.GateAttestationPredicate].from_failure(evidence_result)
        evidence, receipt = evidence_result.value
        receipt_matches = evidence.context_digest == request.context_digest
        policy_matches = (
            evidence.policy == request.policy
            and evidence.policy_digest == request.policy_digest
            and tuple(request.gates) == (evidence.gate,)
        )
        if not (receipt_matches and policy_matches):
            return r[p.Infra.GateAttestationPredicate].fail(
                "original workspace receipt does not match context or stage",
            )
        for validation in (
            lambda: cls._accepted_gate_evidence(
                repo_root, evidence, phase=evidence.intent.phase
            ),
            lambda: cls._verified_report_evidence(repo_root, evidence.reports),
        ):
            checked = validation()
            if checked.failure:
                return r[p.Infra.GateAttestationPredicate].from_failure(checked)
        toolchain = cls._toolchain_digest(repo_root, context)
        source = cls._report_bytes(repo_root, receipt)
        if source.failure:
            return r[p.Infra.GateAttestationPredicate].from_failure(source)
        with FlextInfraUtilitiesGitWorktreeIO.git_stdin(source.value) as stream:
            anchor = repo.git.hash_object(
                c.Infra.GIT_STDIN_OPTION,
                istream=stream,
                kill_after_timeout=settings.Infra.git_command_timeout_seconds,
            )
        predicate = m.Infra.GateAttestationPredicate.model_validate({
            "anchor_oid": (anchor),
            "signer": (request.signer),
            "toolchain_digest": (toolchain),
            "context_digest": (evidence.context_digest),
            "receipt": (receipt),
            "covered_gates": (request.gates),
            "commands": ((evidence,)),
        })
        return cls._attestation_predicate_from_value(repo_root, predicate, context).map(
            lambda _: predicate
        )

    @classmethod
    def _toolchain_digest(
        cls,
        repo_root: Path,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> str:
        inputs = FlextInfraUtilitiesProjectManagedArtifacts.load_codegen_inputs(
            repo_root
        ).unwrap()
        consumed = [inputs.spec.model_dump_json(round_trip=True)]
        consumed.extend(
            f"{source.path.name}:"
            + (
                u.Cli.sha256_bytes(source.content)
                if source.content is not None
                else "absent"
            )
            for source in inputs.sources
        )
        for path in (context.pyproject_path, context.lock_path):
            state = u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
            if state.content is None:
                msg = f"selected resolver input has no bytes: {path}"
                raise ValueError(msg)
            consumed.append(
                f"runtime:{path.relative_to(context.runtime_root).as_posix()}:"
                f"{u.Cli.sha256_bytes(state.content)}"
            )
        return f"sha256:{u.Cli.sha256_content('\n'.join(consumed))}"

    @classmethod
    def git_create_gate_attestation(
        cls,
        request: p.Infra.GateAttestationCreateRequest,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> p.Result[p.Infra.GateAttestationReport]:
        """Sign original workspace execution on its selected Git storage anchor.

        Args:
            request: The validated request for the original workspace receipt.
            context: The elected runtime context the caller resolved at the
                workspace boundary; its toolchain inputs are hashed into the
                predicate's trust anchor.

        Returns:
            The resulting ``p.Result[p.Infra.GateAttestationReport]``.

        """
        paths = cls._attestation_paths(request)
        if paths.failure:
            return r[p.Infra.GateAttestationReport].from_failure(paths)
        repo_root, allowed = paths.value
        predicate_result = cls._attestation_predicate(request, context)
        if predicate_result.failure:
            return r[p.Infra.GateAttestationReport].from_failure(predicate_result)
        predicate = predicate_result.value
        serialized = u.Cli.json_dumps(
            predicate.model_dump(mode="json", round_trip=True),
            sort_keys=True,
        )
        if serialized.failure:
            return r[p.Infra.GateAttestationReport].from_failure(serialized)
        verification_request = m.Infra.GateAttestationVerifyRequest(
            workspace=str(repo_root),
            allowed_signers=str(allowed),
            receipt=request.receipt,
            context_digest=predicate.context_digest,
            expected_gates=predicate.covered_gates,
            policy=predicate.commands[0].policy,
            policy_digest=predicate.commands[0].policy_digest,
        )
        return cls._publish_gate_tag(
            verification_request, predicate, serialized.value, context
        )

    @classmethod
    def _create_gate_tag(
        cls,
        repo_root: Path,
        tag: str,
        predicate: p.Infra.GateAttestationPredicate,
        serialized: str,
    ) -> p.Result[str]:
        source = cls._report_bytes(repo_root, predicate.receipt)
        if source.failure:
            return r[str].from_failure(source)
        repo = cls._repo(repo_root)
        with FlextInfraUtilitiesGitWorktreeIO.git_stdin(source.value) as stream:
            stored = repo.git.hash_object(
                c.Infra.GIT_WRITE_OPTION,
                c.Infra.GIT_STDIN_OPTION,
                istream=stream,
                kill_after_timeout=settings.Infra.git_command_timeout_seconds,
            )
        if stored != predicate.anchor_oid:
            return r[str].fail(
                "stored receipt blob differs from the validated original"
            )
        repo.git.tag(
            "--sign",
            "--annotate",
            "--message",
            serialized,
            tag,
            predicate.anchor_oid,
            kill_after_timeout=settings.Infra.git_command_timeout_seconds,
        )
        return r[str].ok(tag)

    @classmethod
    def _publish_gate_tag(
        cls,
        request: p.Infra.GateAttestationVerifyRequest,
        predicate: p.Infra.GateAttestationPredicate,
        serialized: str,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> p.Result[p.Infra.GateAttestationReport]:
        repo_root = Path(request.workspace).expanduser().resolve()
        allowed = Path(request.allowed_signers).expanduser().resolve()
        repo = cls._repo(repo_root)
        tag = cls._attestation_tag(request, predicate.receipt.digest)
        try:
            reused = tag in {item.name for item in repo.tags}
            if not reused:
                created = cls._create_gate_tag(repo_root, tag, predicate, serialized)
                if created.failure:
                    return r[p.Infra.GateAttestationReport].from_failure(created)
        except (GitCommandError, OSError, ValueError) as exc:
            return r[p.Infra.GateAttestationReport].fail(str(exc), exception=exc)
        verified = cls._verified_gate_predicate(
            request,
            repo_root,
            allowed,
            tag,
            context,
        )
        if verified.failure:
            return r[p.Infra.GateAttestationReport].from_failure(verified)
        if reused:
            stored = verified.value.model_dump(mode="json", round_trip=True)
            current = predicate.model_dump(mode="json", round_trip=True)
            fields = sorted(
                name
                for name in stored.keys() | current.keys()
                if stored.get(name) != current.get(name)
            )
            if fields:
                return r[p.Infra.GateAttestationReport].fail(
                    f"existing immutable stage proof differs from original "
                    f"evidence: {tag}; fields={','.join(fields)}",
                )
        return r[p.Infra.GateAttestationReport].ok(
            cls._attestation_report(tag, verified.value, reused=reused)
        )

    @classmethod
    def git_verify_gate_attestation(
        cls,
        request: p.Infra.GateAttestationVerifyRequest,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> p.Result[p.Infra.GateAttestationReport]:
        """Verify signature, original workspace receipt, and exact gate coverage.

        Args:
            request: The verification request carrying the expected digest.
            context: The current runtime context the caller resolved at the
                workspace boundary; hashing it must reproduce the attested
                toolchain digest or verification fails.

        Returns:
            The resulting ``p.Result[p.Infra.GateAttestationReport]``.

        """
        paths = cls._attestation_paths(request)
        if paths.failure:
            return r[p.Infra.GateAttestationReport].from_failure(paths)
        repo_root, allowed = paths.value
        original = cls._original_gate_evidence(repo_root, request)
        if original.failure:
            return r[p.Infra.GateAttestationReport].from_failure(original)
        tag = cls._attestation_tag(request, original.value[1].digest)
        predicate_result = cls._verified_gate_predicate(
            request,
            repo_root,
            allowed,
            tag,
            context,
        )
        if predicate_result.failure:
            return r[p.Infra.GateAttestationReport].from_failure(predicate_result)
        predicate = predicate_result.value
        published = cls._published_attestation_report(request, predicate)
        if published.failure:
            return r[p.Infra.GateAttestationReport].from_failure(published)
        return r[p.Infra.GateAttestationReport].ok(
            cls._attestation_report(tag, predicate),
        )

    @classmethod
    def git_admit_gate_candidate(
        cls,
        request: p.Infra.GateCandidateAdmissionRequest,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> p.Result[p.Infra.GateCandidateAdmissionReport]:
        """Admit a candidate against an attested proof.

        Verifies the V3 attestation first, then checks candidate identity
        match, clean requirement, TTL, and runtime identity.

        Args:
            request: The admission request with candidate identity and proof.
            context: The current runtime context for toolchain verification.

        Returns:
            The resulting ``p.Result[p.Infra.GateCandidateAdmissionReport]``.

        """
        reasons: list[str] = []
        repo_root = Path(request.workspace).expanduser().resolve()
        candidate = request.candidate

        # Step 1: verify the V3 attestation.
        verify_request = m.Infra.GateAttestationVerifyRequest(
            workspace=request.workspace,
            allowed_signers=request.allowed_signers,
            expected_gates=request.expected_gates,
            context_digest=request.context_digest,
            policy=request.policy,
            policy_digest=request.policy_digest,
            receipt=request.receipt,
        )
        verified = cls.git_verify_gate_attestation(verify_request, context)
        if verified.failure:
            msg = f"attestation verification failed: {verified.error}"
            reasons.append(msg)
            return cls._admission_report(
                eligible=False,
                reasons=tuple(reasons),
                candidate_head=candidate.head_oid,
            )

        attestation = verified.value
        # Read the original receipt to get attested evidence.
        original = cls._original_gate_evidence(repo_root, verify_request)
        if original.failure:
            msg = f"original receipt read failed: {original.error}"
            reasons.append(msg)
            return cls._admission_report(
                eligible=False,
                reasons=tuple(reasons),
                candidate_head=candidate.head_oid,
            )
        evidence = original.value[0]

        attested_head = evidence.commit_sha

        # Step 2: match candidate identity against attested evidence.
        cls._check_identity_match(
            evidence,
            candidate,
            reasons,
            merge_check=request.merge_check,
        )
        # For merge checks, base/merge must match.
        if request.merge_check:
            cls._check_merge_constraints(evidence, candidate, reasons)

        # Step 3: clean requirement.
        if request.require_clean:
            cls._check_clean_requirement(evidence, candidate, request, reasons)

        # Step 4: TTL check.
        cls._check_ttl(evidence, request, reasons)

        # Step 5: the receipt binds a worktree tree, never a dirty candidate.
        if candidate.dirty and not request.merge_check:
            reasons.append("candidate has uncommitted WIP; admission requires clean")

        eligible = len(reasons) == 0

        return r[p.Infra.GateCandidateAdmissionReport].ok(
            m.Infra.GateCandidateAdmissionReport.model_validate({
                "eligible": (eligible),
                "reasons": (tuple(reasons)),
                "attestation": (attestation if eligible else None),
                "candidate_head": (candidate.head_oid),
                "attested_head": (attested_head),
            })
        )

    @classmethod
    def _admission_report(
        cls,
        *,
        eligible: bool,
        reasons: tuple[str, ...],
        candidate_head: str,
    ) -> p.Result[p.Infra.GateCandidateAdmissionReport]:
        return r[p.Infra.GateCandidateAdmissionReport].ok(
            m.Infra.GateCandidateAdmissionReport(
                eligible=eligible,
                reasons=reasons,
                candidate_head=candidate_head,
            )
        )

    @staticmethod
    def _check_identity_match(
        evidence: p.Infra.GateCommandEvidence,
        candidate: p.Infra.GateCandidateIdentity,
        reasons: list[str],
        *,
        merge_check: bool,
    ) -> None:
        if merge_check:
            for field, value in (
                ("repository", evidence.repository),
                ("head", evidence.commit_sha),
                ("tree", evidence.tree_sha),
            ):
                if value is None:
                    reasons.append(f"merge admission requires attested {field}")
        repo_mismatch = (
            evidence.repository is not None
            and evidence.repository != candidate.repository
        )
        if repo_mismatch:
            reasons.append(
                f"repository mismatch: attested={evidence.repository} "
                f"candidate={candidate.repository}"
            )
        attested_head = evidence.commit_sha
        if attested_head is not None and attested_head != candidate.head_oid:
            reasons.append(
                f"head mismatch: attested={attested_head} "
                f"candidate={candidate.head_oid}"
            )
        attested_tree = evidence.tree_sha
        if attested_tree is not None and attested_tree != candidate.tree_oid:
            reasons.append(
                f"tree mismatch: attested={attested_tree} "
                f"candidate={candidate.tree_oid}"
            )

    @staticmethod
    def _check_merge_constraints(
        evidence: p.Infra.GateCommandEvidence,
        candidate: p.Infra.GateCandidateIdentity,
        reasons: list[str],
    ) -> None:
        if candidate.dirty:
            reasons.append("merge admission requires clean candidate")
        if candidate.merge_oid is None:
            return
        if evidence.after_commit_sha is None:
            reasons.append("merge admission requires attested after commit")
            return
        if evidence.after_commit_sha != candidate.merge_oid:
            reasons.append(
                f"merge mismatch: attested_after={evidence.after_commit_sha} "
                f"candidate_merge={candidate.merge_oid}"
            )

    @staticmethod
    def _check_clean_requirement(
        evidence: p.Infra.GateCommandEvidence,
        candidate: p.Infra.GateCandidateIdentity,
        request: p.Infra.GateCandidateAdmissionRequest,
        reasons: list[str],
    ) -> None:
        if evidence.native_outcome != c.Infra.ToolOutcome.CLEAN:
            reasons.append(
                f"clean policy requires CLEAN outcome, got {evidence.native_outcome}"
            )
        if candidate.dirty and request.merge_check:
            reasons.append("merge admission requires clean candidate (no WIP)")

    @staticmethod
    def _check_ttl(
        evidence: p.Infra.GateCommandEvidence,
        request: p.Infra.GateCandidateAdmissionRequest,
        reasons: list[str],
    ) -> None:
        try:
            completed = datetime.fromisoformat(evidence.completed_at)
            age = (datetime.now(tz=UTC) - completed).total_seconds()
            if age > request.ttl_seconds:
                reasons.append(
                    f"attestation expired: age={age:.0f}s > ttl={request.ttl_seconds}s"
                )
        except (ValueError, TypeError) as exc:
            reasons.append(f"timestamp parse failed: {exc}")

    @classmethod
    def _verified_gate_predicate(
        cls,
        request: p.Infra.GateAttestationVerifyRequest,
        repo_root: Path,
        allowed: Path,
        tag: str,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> p.Result[p.Infra.GateAttestationPredicate]:
        """Verify the tag signature and gate coverage against the predicate.

        Returns:
            The resulting ``p.Result[p.Infra.GateAttestationPredicate]``.

        """
        verification = cls._verified_tag_signature(repo_root, allowed, tag)
        if verification.failure:
            return r[p.Infra.GateAttestationPredicate].from_failure(verification)
        predicate_result = cls._predicate_from_tag(repo_root, tag)
        if predicate_result.failure:
            return r[p.Infra.GateAttestationPredicate].from_failure(predicate_result)
        predicate = predicate_result.value
        return cls._verify_predicate_evidence(
            request,
            predicate,
            verification.value,
            context,
        )

    @staticmethod
    def _verified_tag_signature(
        repo_root: Path,
        allowed: Path,
        tag: str,
    ) -> p.Result[p.Cli.CommandOutput]:
        """Run native ``git verify-tag`` against exactly the trusted signers.

        Returns:
            The successful verification output, or the native refusal.

        """
        verification = u.Cli.run_raw(
            [
                "git",
                "-c",
                "gpg.format=ssh",
                "-c",
                f"gpg.ssh.allowedSignersFile={allowed}",
                "verify-tag",
                "--raw",
                tag,
            ],
            cwd=repo_root,
        )
        if verification.failure:
            return r[p.Cli.CommandOutput].from_failure(verification)
        if not u.Cli.process_succeeded(verification.value.outcome):
            return r[p.Cli.CommandOutput].fail(
                f"git verify-tag failed: {verification.value.stdout}"
                f"{verification.value.stderr}",
            )
        return r[p.Cli.CommandOutput].ok(verification.value)

    @classmethod
    def git_verify_tree_attestation(
        cls,
        request: p.Infra.GateTreeAttestationVerifyRequest,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> p.Result[p.Infra.GateTreeAttestationReport]:
        """Prove every required gate of one exact tree from signed tags alone.

        The proof travels only as Git objects: the signed tag carries the
        predicate and the receipt blob, so no local report directory is read.
        Host facts inside the receipt stay signed evidence; the verifier
        recomputes only the repository-portable toolchain digest.

        Args:
            request: The tree, trusted signers and required gates.
            context: The elected runtime context whose toolchain inputs must
                reproduce each attested toolchain digest.

        Returns:
            One verified proof per required gate, or every refusal reason.

        """
        result_type = r[p.Infra.GateTreeAttestationReport]
        verdict = cls.git_tree_proof_verdict(request, context)
        if verdict.failure:
            return result_type.from_failure(verdict)
        found = verdict.value
        if found.state == c.Infra.GateTreeProofState.PROVEN:
            return result_type.ok(
                m.Infra.GateTreeAttestationReport.model_validate({
                    "tree_sha": found.tree_sha,
                    "attestations": tuple(found.attestations),
                })
            )
        return result_type.fail(
            f"tree {found.tree_sha} has no valid signed proof for gates "
            f"{','.join(found.missing)}; run them locally on a clean commit and "
            "publish the attestation tags"
            + (f"; refused: {'; '.join(found.reasons)}" if found.reasons else ""),
        )

    @classmethod
    def git_tree_proof_verdict(
        cls,
        request: p.Infra.GateTreeAttestationVerifyRequest,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> p.Result[p.Infra.GateTreeProofVerdict]:
        """Classify the signed proofs of one tree as proven, absent or refused.

        A proof whose requested checker gates do not cover the request's
        ``required_inventory`` counts as absent: it never ran those gates.

        Returns:
            The typed verdict, or the repository or trust-file failure.

        """
        result_type = r[p.Infra.GateTreeProofVerdict]
        repo_root = Path(request.workspace).expanduser().resolve()
        allowed = Path(request.allowed_signers).expanduser().resolve()
        if not allowed.is_file():
            return result_type.fail(f"allowed_signers file not found: {allowed}")
        repo = cls._repo(repo_root)
        try:
            tree = repo.rev_parse(f"{request.revision}^{{tree}}").hexsha
            tags = tuple(
                item.name
                for item in repo.tags
                if item.name.startswith(f"{cls._TAG_PREFIX}/")
            )
        except (GitCommandError, OSError, ValueError) as exc:
            return result_type.fail(str(exc), exception=exc)
        toolchain = cls._toolchain_digest(repo_root, context)
        accepted: dict[str, p.Infra.GateAttestationReport] = {}
        reasons: list[str] = []
        required = set(request.required_inventory)
        for tag in tags:
            predicate = cls._predicate_from_tag(repo_root, tag)
            if predicate.failure:
                continue
            facts = predicate.value.commands[0]
            if (
                facts.tree_sha != tree
                or facts.gate not in request.expected_gates
                or facts.gate in accepted
                or not required <= set(facts.intent.requested_gates)
            ):
                continue
            refusal = cls._signature_refusal(
                repo_root, allowed, tag, predicate.value.signer
            ) or cls._tree_proof_refusal(repo_root, predicate.value, tree, toolchain)
            if refusal is not None:
                reasons.append(f"{tag}: {refusal}")
                continue
            accepted[facts.gate] = cls._attestation_report(tag, predicate.value)
        missing = tuple(gate for gate in request.expected_gates if gate not in accepted)
        state = (
            c.Infra.GateTreeProofState.PROVEN
            if not missing
            else c.Infra.GateTreeProofState.REFUSED
            if reasons
            else c.Infra.GateTreeProofState.ABSENT
        )
        return result_type.ok(
            m.Infra.GateTreeProofVerdict.model_validate({
                "state": state,
                "tree_sha": tree,
                "attestations": tuple(
                    accepted[gate]
                    for gate in request.expected_gates
                    if gate in accepted
                ),
                "missing": missing,
                "reasons": tuple(reasons),
            })
        )

    @classmethod
    def _signature_refusal(
        cls,
        repo_root: Path,
        allowed: Path,
        tag: str,
        signer: str,
    ) -> str | None:
        """Name why one tag is not signed by its declared trusted signer.

        Returns:
            The refusal reason, or ``None`` when the signature is trusted.

        """
        verification = cls._verified_tag_signature(repo_root, allowed, tag)
        if verification.failure:
            return verification.error
        output = verification.value
        match = re.search(
            r'^Good "git" signature for (\S+) with ',
            f"{output.stdout}\n{output.stderr}",
            flags=re.MULTILINE,
        )
        if match is None or match.group(1) != signer:
            return f"verified signature does not identify signer {signer}"
        return None

    @classmethod
    def _tree_proof_refusal(
        cls,
        repo_root: Path,
        predicate: p.Infra.GateAttestationPredicate,
        tree: str,
        toolchain: str,
    ) -> str | None:
        """Name why one trusted proof does not prove the tree, or ``None``.

        Returns:
            The first refusal reason, or ``None`` when the proof is accepted.

        """
        facts = predicate.commands[0]
        refusal: str | None = None
        if predicate.toolchain_digest != toolchain:
            refusal = "toolchain inputs differ from the attested ones"
        elif facts.dirty is not False or facts.after_dirty is not False:
            refusal = "original execution ran on a dirty workspace"
        elif facts.after_tree_sha != tree:
            refusal = "workspace tree changed during the original execution"
        elif facts.native_outcome != c.Infra.ToolOutcome.CLEAN:
            refusal = f"original outcome is {facts.native_outcome}, not CLEAN"
        if refusal is not None:
            return refusal
        try:
            anchor = cls._repo(repo_root).rev_parse(predicate.anchor_oid)
            if anchor.type != "blob":
                return "signed summary differs from its original receipt blob"
            original = m.Infra.GateCommandEvidence.model_validate_json(
                anchor.data_stream.read()
            )
        except (GitCommandError, OSError, ValueError) as exc:
            return str(exc)
        if anchor.type != "blob" or original != facts:
            return "signed summary differs from its original receipt blob"
        return None

    @classmethod
    def _verify_predicate_evidence(
        cls,
        request: p.Infra.GateAttestationVerifyRequest,
        predicate: p.Infra.GateAttestationPredicate,
        output: p.Cli.CommandOutput,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> p.Result[p.Infra.GateAttestationPredicate]:
        repo_root = Path(request.workspace).expanduser().resolve()
        checked = cls._attestation_predicate_from_value(
            repo_root,
            predicate,
            context,
        )
        if checked.failure:
            return r[p.Infra.GateAttestationPredicate].from_failure(checked)
        match = re.search(
            r'^Good "git" signature for (\S+) with ',
            f"{output.stdout}\n{output.stderr}",
            flags=re.MULTILINE,
        )
        if match is None or match.group(1) != predicate.signer:
            return r[p.Infra.GateAttestationPredicate].fail(
                f"verified signature does not identify signer: {predicate.signer}",
            )
        if tuple(request.expected_gates) != tuple(predicate.covered_gates):
            return r[p.Infra.GateAttestationPredicate].fail(
                "attestation gate coverage does not exactly match required gates",
            )
        facts = predicate.commands[0]
        if (
            predicate.context_digest != request.context_digest
            or facts.context_digest != request.context_digest
            or facts.policy != request.policy
            or facts.policy_digest != request.policy_digest
        ):
            return r[p.Infra.GateAttestationPredicate].fail(
                "attestation context or policy does not match the required stage",
            )
        for validation in (
            lambda: cls._verified_original_receipt(repo_root, predicate),
            lambda: cls._accepted_gate_evidence(
                repo_root, facts, phase=facts.intent.phase
            ),
        ):
            checked = validation()
            if checked.failure:
                return r[p.Infra.GateAttestationPredicate].from_failure(checked)
        return r[p.Infra.GateAttestationPredicate].ok(predicate)

    @classmethod
    def _verified_original_receipt(
        cls,
        repo_root: Path,
        predicate: p.Infra.GateAttestationPredicate,
    ) -> p.Result[bool]:
        if predicate.receipt.kind != c.Infra.GateEvidenceReportKind.RECEIPT:
            return r[bool].fail("signed proof has no original producer receipt")
        source = cls._report_bytes(repo_root, predicate.receipt)
        if source.failure:
            return r[bool].from_failure(source)
        anchor = cls._repo(repo_root).rev_parse(predicate.anchor_oid)
        if anchor.type != "blob" or anchor.data_stream.read() != source.value:
            return r[bool].fail("attestation anchor is not the original receipt bytes")
        try:
            original = m.Infra.GateCommandEvidence.model_validate_json(source.value)
        except ValueError as exc:
            return r[bool].fail(str(exc), exception=exc)
        if original != predicate.commands[0]:
            return r[bool].fail(
                "signed summary differs from its original producer receipt"
            )
        return r[bool].ok(value=True)

    @staticmethod
    def _published_attestation_report(
        request: p.Infra.GateAttestationVerifyRequest,
        predicate: p.Infra.GateAttestationPredicate,
    ) -> p.Result[bool]:
        """Write the attestation report when the request names an output path.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        if request.output is None:
            return r[bool].ok(value=True)
        serialized = u.Cli.json_dumps(
            predicate.model_dump(mode="json", round_trip=True),
            sort_keys=True,
        )
        if serialized.failure:
            return r[bool].from_failure(serialized)
        written = u.Cli.atomic_write_text_file(
            Path(request.output).expanduser().resolve(),
            serialized.value,
        )
        if written.failure:
            return r[bool].from_failure(written)
        return r[bool].ok(value=True)

    @classmethod
    def _predicate_from_tag(
        cls,
        repo_root: Path,
        tag: str,
    ) -> p.Result[p.Infra.GateAttestationPredicate]:

        try:
            tag_ref = next(
                item for item in cls._repo(repo_root).tags if item.name == tag
            )
        except (OSError, StopIteration) as exc:
            return r[p.Infra.GateAttestationPredicate].fail(str(exc), exception=exc)
        if tag_ref.tag is None:
            return r[p.Infra.GateAttestationPredicate].fail(
                f"attestation is not an annotated tag: {tag}",
            )
        message = tag_ref.tag.message.split(cls._SSH_SIGNATURE_MARKER, maxsplit=1)[0]
        try:
            predicate = m.Infra.GateAttestationPredicate.model_validate_json(message)
        except ValueError as exc:
            return r[p.Infra.GateAttestationPredicate].fail(str(exc), exception=exc)
        target = tag_ref.tag.object
        if target.type != "blob" or target.hexsha != predicate.anchor_oid:
            return r[p.Infra.GateAttestationPredicate].fail(
                "attestation tag target is not its original receipt blob"
            )
        return r[p.Infra.GateAttestationPredicate].ok(predicate)

    @classmethod
    def _attestation_predicate_from_value(
        cls,
        repo_root: Path,
        predicate: p.Infra.GateAttestationPredicate,
        context: p.Infra.GateAttestationRuntimeContext,
    ) -> p.Result[bool]:

        actual_toolchain = cls._toolchain_digest(repo_root, context)
        facts = predicate.commands[0]
        inputs = FlextInfraUtilitiesProjectManagedArtifacts.load_codegen_inputs(
            repo_root
        )
        if inputs.failure:
            return r[bool].from_failure(inputs)
        actual_context = cls._gate_capture_context_digest(
            repo_root, facts.gate, facts.intent, inputs.value, facts.runtime_identity
        )
        mismatches = tuple(
            field
            for field, matches in (
                ("toolchain", predicate.toolchain_digest == actual_toolchain),
                ("context", predicate.context_digest == actual_context),
            )
            if not matches
        )
        if mismatches:
            return r[bool].fail(
                "attestation does not match selected candidate: "
                + ", ".join(mismatches),
            )
        return r[bool].ok(value=True)

    @staticmethod
    def _attestation_report(
        tag: str,
        predicate: p.Infra.GateAttestationPredicate,
        *,
        reused: bool = False,
    ) -> p.Infra.GateAttestationReport:
        return m.Infra.GateAttestationReport(
            tag=tag,
            anchor_oid=predicate.anchor_oid,
            signer=predicate.signer,
            covered_gates=predicate.covered_gates,
            context_digest=predicate.context_digest,
            reused=reused,
        )


__all__: list[str] = ["FlextInfraUtilitiesGitAttestation"]
