"""SSH-signed Git gate attestation owner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import platform
import shlex
import shutil
import sys
import tempfile
from base64 import b64decode, b64encode
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from flext_cli import u
from git import GitError

from flext_infra import c, m, p, r, settings
from flext_infra._utilities import (
    FlextInfraUtilitiesBase,
    FlextInfraUtilitiesRuntimeOwner,
)
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitAttestationEvidence,
    FlextInfraUtilitiesGitSemanticIdentity,
    FlextInfraUtilitiesGitSemanticPublish,
    FlextInfraUtilitiesGitSemanticRefs,
    FlextInfraUtilitiesGitWorktreeDiscovery,
)


class FlextInfraUtilitiesGitAttestation(FlextInfraUtilitiesGitAttestationEvidence):
    """Sign and verify SSH-signed gate receipts (``ssh-keygen -Y``)."""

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
        query = u.Cli.run(
            ("git", "config", "get", "--null", "--show-origin", "--show-scope", key),
            m.Cli.RunRequest(check=False, cwd=root),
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
            request.scope.value,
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
                "scope": request.scope,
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
        native = u.Cli.run(
            command,
            m.Cli.RunRequest(
                check=False,
                output=c.Cli.ProcessOutputMode.FILE,
                output_file=report_root / "execution.log",
                cwd=root,
                # A profiled capture profiles the captured check command itself.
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
        ).map(lambda output: output.outcome)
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
    def _staged_gitlink_matches(cls, base: Path, kind: str, rest: str) -> bool:
        """Check a clean, index-only pointer update against the actual checkout.

        Returns:
            Whether the initialized member matches the staged commit.

        """
        if kind != c.Infra.GIT_STATUS_ORDINARY or not rest.startswith(
            c.Infra.GIT_STATUS_STAGED_GITLINK
        ):
            return False
        _, _, original, indexed, current, _, staged, path = rest.split(
            " ", maxsplit=c.Infra.GIT_STATUS_ORDINARY_FIELDS - 1
        )
        if not (original == indexed == current == c.Infra.GIT_GITLINK_MODE_TEXT):
            return False
        member = base / path
        if not (member / c.Infra.GIT_DIR).exists():
            return False
        return staged == cls._repo(member).git.rev_parse(
            c.Infra.GIT_HEAD,
            kill_after_timeout=settings.Infra.git_command_timeout_seconds,
        )

    @classmethod
    def _submodules_dirty(cls, root: Path) -> bool:
        """Report whether any submodule worktree holds changes the tree cannot see.

        The tree records a submodule only as its gitlink commit, so edits inside
        it are invisible to ``_candidate_tree``. One ``status --porcelain=v2
        --ignore-submodules=none --untracked-files=all`` at the repository root
        reports them (nested submodules roll up into their parent). Only a
        staged pointer update with a matching clean checkout is fully bound
        by the candidate tree. An untracked nested repository at any depth
        is dirty. An unchanged, uninitialised submodule has no worktree
        and status lists nothing for it. The capture start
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
            if submodule.startswith(
                c.Infra.GIT_STATUS_SUBMODULE_PREFIX
            ) and not cls._staged_gitlink_matches(base, kind, rest):
                return True
        return False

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
            return r[tuple[str, bool]].fail(
                f"worktree observation failed: {exc}", exception=exc
            )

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
    def git_revision_tree(cls, lane: Path, revision: str) -> p.Result[str]:
        """Resolve one revision to the tree object it names.

        Returns:
            The tree sha, or the native Git failure.

        """
        return cls._git_output(
            lane.expanduser().resolve(), "rev-parse", "--verify", f"{revision}^{{tree}}"
        ).map(str.strip)

    @classmethod
    def gate_receipt_sign(
        cls,
        lane: Path,
        receipt: Path,
        tree: str,
    ) -> p.Result[p.Infra.GateReceiptDocument]:
        """Sign the exact bytes of one clean receipt with the native SSH signing key.

        The receipt is refused, and nothing is signed, unless it is a clean gate
        receipt that started and ended clean on ``tree``. The signature is an
        ``ssh-keygen -Y sign`` envelope in the dedicated gate-receipt namespace,
        made with the key ``user.signingkey`` declares, exactly as Git signs.

        Returns:
            The signed receipt document, or the failure that refused the
            receipt, the signing identity or the signature.

        """
        root = lane.expanduser().resolve()
        try:
            content = receipt.read_bytes()
        except OSError as exc:
            return r[p.Infra.GateReceiptDocument].fail(
                f"gate receipt unreadable: {receipt}", exception=exc
            )
        accepted = cls._tree_receipt(content, tree)
        if accepted.failure:
            return r[p.Infra.GateReceiptDocument].from_failure(accepted)
        identity = cls.git_signing_identity(m.Infra.GitRepoRequest(repo_root=root))
        if identity.failure:
            return r[p.Infra.GateReceiptDocument].from_failure(identity)
        report = identity.value
        if report.signing_format != c.Infra.GATE_ATTESTATION_SIGNING_FORMAT:
            return r[p.Infra.GateReceiptDocument].fail(
                "gate receipt signing requires native Git setting "
                f"{c.Infra.GIT_CONFIG_SIGNING_FORMAT}="
                f"{c.Infra.GATE_ATTESTATION_SIGNING_FORMAT}",
            )
        signature = cls._ssh_sign(root, report, content)
        if signature.failure:
            return r[p.Infra.GateReceiptDocument].from_failure(signature)
        return r[p.Infra.GateReceiptDocument].ok(
            m.Infra.GateReceiptDocument(
                gate=accepted.value.gate,
                receipt_digest=u.Cli.sha256_bytes(content),
                receipt_base64=b64encode(content).decode("ascii"),
                signature=signature.value,
            ),
        )

    @classmethod
    def _ssh_sign(
        cls,
        root: Path,
        report: p.Infra.GitSigningIdentityReport,
        content: bytes,
    ) -> p.Result[str]:
        """Sign ``content`` from standard input with the declared SSH key.

        Returns:
            The armored ``SSH SIGNATURE`` envelope.

        """
        with tempfile.TemporaryDirectory() as scratch:
            if report.inline_public_key:
                declared = cls._git_output(
                    root, "config", "--get", c.Infra.GIT_CONFIG_SIGNING_KEY
                )
                if declared.failure:
                    return declared
                key_file = Path(scratch) / "signing_key.pub"
                key_file.write_text(
                    declared.value.strip().removeprefix("key::") + "\n",
                    encoding=c.DEFAULT_ENCODING,
                )
                key_arguments: tuple[str, ...] = ("-U", "-f", str(key_file))
            elif report.key_path is not None:
                key_arguments = ("-f", str(report.key_path.expanduser()))
            else:
                return r[str].fail(
                    "gate receipt signing requires native Git setting "
                    f"{c.Infra.GIT_CONFIG_SIGNING_KEY}; it is unset",
                )
            run = u.Cli.run(
                (
                    c.Infra.SSH_KEYGEN,
                    "-Y",
                    "sign",
                    "-n",
                    c.Infra.GATE_RECEIPT_SIGNATURE_NAMESPACE,
                    *key_arguments,
                ),
                m.Cli.RunRequest(
                    cwd=root,
                    input_data=content,
                    timeout=settings.Infra.git_command_timeout_seconds,
                ),
            )
        if run.failure:
            return r[str].from_failure(run)
        return r[str].ok(run.value.stdout)

    @classmethod
    def gate_receipts_verify(
        cls,
        documents: Sequence[p.Infra.GateReceiptDocument],
        tree: str | None,
        *,
        allowed_signers: Path,
        target: p.Infra.GitCommitishRequest,
        gates: tuple[str, ...] = c.Infra.GATE_ATTESTATION_REQUIRED_GATES,
    ) -> p.Result[tuple[p.Infra.GateReceiptDocument, ...]]:
        """Prove every gate of one tree, repository and commit from signed receipts.

        Each document must carry a receipt whose bytes match its digest, whose
        ``ssh-keygen -Y verify`` signature in the gate-receipt namespace comes
        from a principal of ``allowed_signers``, and which is a clean receipt of
        the target tree naming its repository and one stable commit. Git
        proves the tree and ancestry. A caller-supplied tree must match it.

        Returns:
            One proving document per gate in ``gates`` order, or a failure
            naming the tree, every gate without proof and every rejected
            document.

        """
        result = r[tuple[p.Infra.GateReceiptDocument, ...]]
        if not allowed_signers.is_file():
            return result.fail(
                f"gate receipt verification requires an allowed signers file: "
                f"{allowed_signers}",
            )
        bound = cls._attestation_target(target, tree)
        if bound.failure:
            return result.from_failure(bound)
        target, tree = bound.value
        origin = FlextInfraUtilitiesGitSemanticPublish.git_remote_url(
            m.Infra.GitRemoteUrlRequest(repo_root=target.repo_root),
        )
        if origin.failure:
            return result.from_failure(origin)
        repository = FlextInfraUtilitiesGitWorktreeDiscovery.git_remote_identity(
            origin.value.text,
        )
        proven: dict[str, p.Infra.GateReceiptDocument] = {}
        rejected: list[str] = []
        for document in documents:
            if document.gate not in gates or document.gate in proven:
                continue
            checked = cls._verified_receipt(
                document, tree, allowed_signers, target, repository=repository
            )
            if checked.failure:
                rejected.append(f"{document.gate}: {checked.error}")
                continue
            proven[document.gate] = document
        missing = [gate for gate in gates if gate not in proven]
        if missing:
            detail = f"; rejected {'; '.join(rejected)}" if rejected else ""
            return result.fail(
                f"tree {tree} has no signed receipt proving gates "
                f"{', '.join(missing)}{detail}",
            )
        return result.ok(tuple(proven[gate] for gate in gates))

    @classmethod
    def _attestation_target(
        cls, target: p.Infra.GitCommitishRequest, expected_tree: str | None
    ) -> p.Result[tuple[p.Infra.GitCommitishRequest, str]]:
        """Pin the target commit and verify its tree before reading receipts.

        Returns:
            The immutable commit request and its tree, or the Git refusal.

        """
        result = r[tuple[p.Infra.GitCommitishRequest, str]]
        resolved = FlextInfraUtilitiesGitSemanticRefs.git_resolve_commit(target)
        if resolved.failure:
            return result.from_failure(resolved).map_error(
                lambda error: (
                    f"cannot resolve attestation target {target.commitish}: {error}"
                )
            )
        pinned = m.Infra.GitCommitishRequest(
            repo_root=target.repo_root, commitish=resolved.value.oid
        )
        tree = cls.git_revision_tree(pinned.repo_root, pinned.commitish)
        if tree.failure:
            return result.from_failure(tree).map_error(
                lambda error: (
                    f"cannot resolve attestation target {target.commitish}: {error}"
                )
            )
        if expected_tree is not None and tree.value != expected_tree:
            return result.fail(f"target commit does not name tree {expected_tree}")
        return result.ok((pinned, tree.value))

    @classmethod
    def _verified_receipt(
        cls,
        document: p.Infra.GateReceiptDocument,
        tree: str,
        allowed_signers: Path,
        target: p.Infra.GitCommitishRequest,
        *,
        repository: str,
    ) -> p.Result[p.Infra.GateCommandEvidence]:
        """Verify one document's digest, signature, tree and target binding.

        Returns:
            The proven receipt, or the first refusal.

        """
        decoded = cls._digested_receipt(document)
        if decoded.failure:
            return r[p.Infra.GateCommandEvidence].from_failure(decoded)
        content = decoded.value
        signed = cls._ssh_verify(content, document.signature, allowed_signers)
        if signed.failure:
            return r[p.Infra.GateCommandEvidence].from_failure(signed)
        accepted = cls._tree_receipt(content, tree)
        if accepted.failure:
            return accepted
        if accepted.value.gate != document.gate:
            return r[p.Infra.GateCommandEvidence].fail(
                f"receipt names gate {accepted.value.gate}, document {document.gate}"
            )
        return cls._verify_target(accepted.value, target, repository).map(
            lambda _: accepted.value
        )

    @staticmethod
    def _digested_receipt(document: p.Infra.GateReceiptDocument) -> p.Result[bytes]:
        """Decode the exact signed bytes and prove they match the declared digest.

        Returns:
            The receipt bytes, or the decoding or digest refusal.

        """
        try:
            content = b64decode(document.receipt_base64, validate=True)
        except ValueError as exc:
            return r[bytes].fail("receipt is not valid base64", exception=exc)
        if u.Cli.sha256_bytes(content) != document.receipt_digest:
            return r[bytes].fail("receipt bytes differ from the signed digest")
        return r[bytes].ok(content)

    @staticmethod
    def _ssh_verify(
        content: bytes,
        signature: str,
        allowed_signers: Path,
    ) -> p.Result[str]:
        """Verify ``signature`` over ``content`` against the trusted principals.

        Returns:
            The verified principal, or the native refusal.

        """
        with tempfile.TemporaryDirectory() as scratch:
            signature_file = Path(scratch) / "receipt.sig"
            signature_file.write_text(signature, encoding=c.DEFAULT_ENCODING)
            timeout = settings.Infra.git_command_timeout_seconds
            principals = u.Cli.run(
                (
                    c.Infra.SSH_KEYGEN,
                    "-Y",
                    "find-principals",
                    "-f",
                    str(allowed_signers),
                    "-s",
                    str(signature_file),
                ),
                m.Cli.RunRequest(timeout=timeout),
            )
            if principals.failure:
                return r[str].from_failure(principals)
            principal = principals.value.stdout.splitlines()[0].strip()
            verified = u.Cli.run(
                (
                    c.Infra.SSH_KEYGEN,
                    "-Y",
                    "verify",
                    "-f",
                    str(allowed_signers),
                    "-I",
                    principal,
                    "-n",
                    c.Infra.GATE_RECEIPT_SIGNATURE_NAMESPACE,
                    "-s",
                    str(signature_file),
                ),
                m.Cli.RunRequest(input_data=content, timeout=timeout),
            )
        if verified.failure:
            return r[str].from_failure(verified)
        return r[str].ok(principal)

    @staticmethod
    def _verify_target(
        proof: p.Infra.GateCommandEvidence,
        target: p.Infra.GitCommitishRequest,
        repository: str,
    ) -> p.Result[bool]:
        commit = proof.commit_sha
        result = r[bool]
        if not commit or proof.after_commit_sha != commit:
            return result.fail("gate receipt does not name one stable commit")
        normalize = FlextInfraUtilitiesGitWorktreeDiscovery.git_remote_identity
        if not repository or any(
            remote is None or normalize(remote).casefold() != repository.casefold()
            for remote in (proof.repository, proof.after_repository)
        ):
            return result.fail(
                f"gate receipt repository differs from origin {repository}"
            )
        if commit == target.commitish:
            return result.ok(value=True)
        ancestry = FlextInfraUtilitiesGitSemanticRefs.git_is_ancestor(
            m.Infra.GitAncestryRequest(
                repo_root=target.repo_root, ancestor=commit, descendant=target.commitish
            ),
        )
        if ancestry.failure:
            return result.from_failure(ancestry)
        if not ancestry.value.value:
            return result.fail(
                f"receipt commit {commit} is not an ancestor of {target.commitish}"
            )
        return result.ok(value=True)

    @staticmethod
    def _tree_receipt(
        content: bytes,
        tree: str,
    ) -> p.Result[p.Infra.GateCommandEvidence]:
        """Accept only a CLEAN receipt that started and ended clean on ``tree``.

        Returns:
            The receipt, or a failure naming every unmet condition.

        """
        try:
            evidence = m.Infra.GateCommandEvidence.model_validate_json(content)
        except ValueError as exc:
            return r[p.Infra.GateCommandEvidence].fail(
                "gate receipt is not valid GateCommandEvidence", exception=exc
            )
        refusals = [
            reason
            for reason, unmet in (
                (
                    f"native_outcome is {evidence.native_outcome}",
                    evidence.native_outcome != c.Infra.ToolOutcome.CLEAN,
                ),
                (f"dirty is {evidence.dirty}", evidence.dirty is not False),
                (
                    f"after_dirty is {evidence.after_dirty}",
                    evidence.after_dirty is not False,
                ),
                (
                    (
                        f"tree_sha {evidence.tree_sha} and after_tree_sha "
                        f"{evidence.after_tree_sha} differ from tree {tree}"
                    ),
                    evidence.tree_sha != tree or evidence.after_tree_sha != tree,
                ),
            )
            if unmet
        ]
        if refusals:
            return r[p.Infra.GateCommandEvidence].fail(
                f"gate {evidence.gate} receipt is not attestable: {'; '.join(refusals)}"
            )
        return r[p.Infra.GateCommandEvidence].ok(evidence)

    @staticmethod
    def _git_output(root: Path, *arguments: str) -> p.Result[str]:
        run = u.Cli.run(
            ("git", *arguments),
            m.Cli.RunRequest(
                cwd=root,
                timeout=settings.Infra.git_command_timeout_seconds,
            ),
        )
        return r[str].from_failure(run) if run.failure else r[str].ok(run.value.stdout)


__all__: list[str] = ["FlextInfraUtilitiesGitAttestation"]
