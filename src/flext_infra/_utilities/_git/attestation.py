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
from base64 import b64decode
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

from flext_cli import u

import flext_infra
from flext_infra import _utilities, c, p
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitAttestationEvidence

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


class FlextInfraUtilitiesGitAttestation(FlextInfraUtilitiesGitAttestationEvidence):
    """Publish and verify SSH-signed v4 gate attestation tags."""

    _SIGNING_FORMAT_OPTION: ClassVar[str] = (
        f"{c.Infra.GIT_CONFIG_SIGNING_FORMAT}={c.Infra.GATE_ATTESTATION_SIGNING_FORMAT}"
    )

    @classmethod
    def git_gate_signing_identity(
        cls,
        repo_root: Path,
    ) -> p.Result[p.Infra.GateSigningIdentity]:
        """Read gpg.format, user.signingkey, the allowed signers and user.email.

        Only native ``git config`` reads run; no key or signing program is
        invoked. Gate attestation accepts SSH signing only.

        Returns:
            The validated identity, or a failure naming the missing or invalid
            native Git setting.

        """
        root = repo_root.expanduser().resolve()
        required = (
            c.Infra.GIT_CONFIG_SIGNING_KEY,
            c.Infra.GIT_CONFIG_ALLOWED_SIGNERS,
            c.Infra.GIT_CONFIG_USER_EMAIL,
        )
        read = _git.FlextInfraUtilitiesGitSemanticPaths.git_config_values(
            root, (c.Infra.GIT_CONFIG_SIGNING_FORMAT, *required)
        )
        if read.failure:
            return flext_infra.r[p.Infra.GateSigningIdentity].from_failure(read)
        values = read.value
        signing_format = values.get(c.Infra.GIT_CONFIG_SIGNING_FORMAT)
        if signing_format != c.Infra.GATE_ATTESTATION_SIGNING_FORMAT:
            return flext_infra.r[p.Infra.GateSigningIdentity].fail(
                "gate attestation requires native Git setting "
                f"{c.Infra.GIT_CONFIG_SIGNING_FORMAT}="
                f"{c.Infra.GATE_ATTESTATION_SIGNING_FORMAT}; "
                f"found {signing_format or 'unset'}",
            )
        for key in required:
            if not values.get(key):
                return flext_infra.r[p.Infra.GateSigningIdentity].fail(
                    f"gate attestation requires native Git setting {key}; it is unset",
                )
        signing_key, allowed, email = (values[key] for key in required)
        inline = cls._signing_key_inline(root, signing_key)
        if inline.failure:
            return flext_infra.r[p.Infra.GateSigningIdentity].from_failure(inline)
        allowed_path = cls._config_path(root, allowed)
        if not allowed_path.is_file():
            return flext_infra.r[p.Infra.GateSigningIdentity].fail(
                f"native Git setting {c.Infra.GIT_CONFIG_ALLOWED_SIGNERS} names a "
                f"missing file: {allowed_path}",
            )
        return flext_infra.r[p.Infra.GateSigningIdentity].ok(
            flext_infra.m.Infra.GateSigningIdentity(
                repo_root=root,
                signing_key=signing_key,
                inline_public_key=inline.value,
                allowed_signers_path=allowed_path,
                email=email,
            ),
        )

    @classmethod
    def _signing_key_inline(cls, root: Path, signing_key: str) -> p.Result[bool]:
        """Validate the user.signingkey reference: inline key or key file.

        Returns:
            Whether the reference is an inline public key, or a failure naming
            the malformed key or missing key file.

        """
        if not signing_key.startswith(c.Infra.SSH_INLINE_KEY_PREFIXES):
            path = cls._config_path(root, signing_key)
            if path.is_file():
                return flext_infra.r[bool].ok(value=False)
            return flext_infra.r[bool].fail(
                f"native Git setting {c.Infra.GIT_CONFIG_SIGNING_KEY} names a "
                f"missing key file: {path}",
            )
        try:
            cls._validate_inline_ssh_key(signing_key)
        except ValueError as error:
            return flext_infra.r[bool].fail(
                f"native Git setting {c.Infra.GIT_CONFIG_SIGNING_KEY} "
                "declares a malformed SSH public key",
                exception=error,
            )
        return flext_infra.r[bool].ok(value=True)

    @staticmethod
    def _config_path(root: Path, value: str) -> Path:
        """Resolve one native path setting against the repository root.

        Returns:
            The absolute path the setting names.

        """
        path = Path(value).expanduser()
        return path if path.is_absolute() else root / path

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
                return flext_infra.r[p.Infra.GitSigningIdentityReport].from_failure(
                    observed
                )
            observations.append(observed.value)
        signing_format, signing_key, allowed_signers = observations
        if any(item.value is not None and not item.value for item in observations):
            return flext_infra.r[p.Infra.GitSigningIdentityReport].fail(
                "native Git signing configuration declares an empty reference",
            )
        if signing_format.value not in {None, "openpgp", "x509", "ssh"}:
            return flext_infra.r[p.Infra.GitSigningIdentityReport].fail(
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
                return flext_infra.r[p.Infra.GitSigningIdentityReport].fail(
                    "native Git signing configuration declares a malformed public key",
                    exception=error,
                )
        return flext_infra.r[p.Infra.GitSigningIdentityReport].ok(
            flext_infra.m.Infra.GitSigningIdentityReport.model_validate({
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
            flext_infra.m.Cli.RunRequest(check=False, cwd=root),
        )
        if query.failure:
            return flext_infra.r[p.Infra.GitSigningConfigObservation].from_failure(
                query
            )
        output = query.value
        process = flext_infra.m.Cli.ProcessOutcome.model_validate(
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
                return flext_infra.r[p.Infra.GitSigningConfigObservation].fail(
                    f"native Git signing query failed: {key}; "
                    f"raw_return_code={process.raw_return_code}; "
                    f"timed_out={process.timed_out}; "
                    f"forwarded_signal={process.forwarded_signal}",
                )
            return flext_infra.r[p.Infra.GitSigningConfigObservation].fail(
                output.stderr,
            )
        else:
            match output.stdout.split("\0"):
                case [scope, origin, value, ""] if scope and origin:
                    pass
                case _:
                    return flext_infra.r[p.Infra.GitSigningConfigObservation].fail(
                        "native Git signing configuration returned "
                        "malformed origin data",
                    )
        return flext_infra.r[p.Infra.GitSigningConfigObservation].ok(
            flext_infra.m.Infra.GitSigningConfigObservation(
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
            _utilities.FlextInfraUtilitiesBase.selected_check_gates(
                inputs.spec.make, c.Infra.CheckGateSet.CHECK, phase=phase
            )
        )
        if not gates:
            return flext_infra.r[p.Infra.GateCaptureReport].fail(
                "no active check gates remain in the selected context",
            )
        directory = inputs.spec.make.gate_receipts_directory
        if directory.is_absolute() or ".." in directory.parts:
            return flext_infra.r[p.Infra.GateCaptureReport].fail(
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
        native_request = flext_infra.m.Infra.RunCommand.model_validate(
            {
                "repository_root": root,
                "gates": gates,
                "phase": phase,
                "scope": request.scope,
            },
        )
        begun = cls.git_begin_gate_capture(
            flext_infra.m.Infra.GateCaptureBeginRequest(
                repository_root=root,
                gate=c.Infra.VERB_CHECK,
                command=command,
                intent=flext_infra.m.Infra.GateExecutionIntent(
                    phase=phase,
                    requested_gates=tuple(native_request.gates),
                ),
                runtime_identity=read_runtime_identity(native_request.gates).unwrap(),
            ),
            inputs=inputs,
        )
        if begun.failure:
            return flext_infra.r[p.Infra.GateCaptureReport].from_failure(begun)
        started_capture = begun.value
        u.Cli.atomic_write_text_file(
            report_root / c.Infra.GATE_CAPTURE_START_FILENAME,
            started_capture.model_dump_json(round_trip=True) + "\n",
        ).unwrap()
        native = u.Cli.run(
            command,
            flext_infra.m.Cli.RunRequest(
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
                    if flext_infra.settings.Infra.profile
                    else None
                ),
            ),
        ).map(lambda output: output.outcome)
        if native.failure:
            return flext_infra.r[p.Infra.GateCaptureReport].from_failure(native)
        process = flext_infra.m.Cli.ProcessOutcome.model_validate(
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
            flext_infra.m.Infra.GateCaptureFinishRequest.model_validate({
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
        deadline = flext_infra.settings.Infra.git_command_timeout_seconds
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
                    kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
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
    def _worktree_observation(cls, root: Path) -> p.Result[tuple[str, bool]]:
        """Observe the worktree tree and the submodule dirt, bounded by the timeout.

        Returns:
            The tree id and the dirty flag, or the Git failure.

        """
        try:
            return flext_infra.r[tuple[str, bool]].ok((
                cls._candidate_tree(root),
                cls._submodules_dirty(root),
            ))
        except (_git.FlextInfraGitNative.git.GitError, OSError, ValueError) as exc:
            return flext_infra.r[tuple[str, bool]].fail(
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
        identity = _git.FlextInfraUtilitiesGitSemanticIdentity.git_identity(
            flext_infra.m.Infra.GitRepoRequest(repo_root=root),
            include_status=False,
        )
        # A path with no ``.git`` entry up its tree is not a repository: the capture
        # needs no Git identity there and records the issue. Any other identity
        # failure (corrupt gitfile, git missing, registry disagreement) fails it.
        if identity.failure and cls._has_git_entry(root):
            return flext_infra.r[p.Infra.GateCaptureStart].from_failure(identity)
        policy = c.Infra.GateAcceptancePolicy(inputs.spec.make.gate_acceptance_policy)
        born = identity.success and identity.value.head_oid is not None
        observed = (
            cls._worktree_observation(root)
            if born
            else flext_infra.r[tuple[str, bool]].ok(("", False))
        )
        if observed.failure:
            return flext_infra.r[p.Infra.GateCaptureStart].from_failure(observed)
        tree, dirty = observed.value
        capture = flext_infra.m.Infra.GateCaptureStart.model_validate({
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
        return flext_infra.r[p.Infra.GateCaptureStart].ok(capture)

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
        inside_git = (
            (_git.FlextInfraUtilitiesGitSemanticIdentity)
            .git_is_inside_work_tree(
                flext_infra.m.Infra.GitRepoRequest(repo_root=repository_root),
            )
            .unwrap()
        )
        runtime_root = (
            _utilities.FlextInfraUtilitiesRuntimeOwner.runtime_owner_root(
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
        after = _git.FlextInfraUtilitiesGitSemanticIdentity.git_identity(
            flext_infra.m.Infra.GitRepoRequest(repo_root=root),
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
        result = flext_infra.m.Infra.GateCaptureReport.model_validate({
            "process": (request.process),
            "receipt": (receipt),
            "issues": (
                (
                    flext_infra.m.Infra.Issue(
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
        return flext_infra.r[p.Infra.GateCaptureReport].ok(result)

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
                return flext_infra.r[tuple[p.Infra.GateReportEvidence, ...]].fail(
                    f"required original checker report has no captured bytes: {path}",
                )
            reports.append(
                flext_infra.m.Infra.GateReportEvidence(
                    path=path.relative_to(root),
                    digest=f"sha256:{u.Cli.sha256_bytes(content)}",
                    kind=kind,
                )
            )
        return flext_infra.r[tuple[p.Infra.GateReportEvidence, ...]].ok(tuple(reports))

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
            return flext_infra.r[p.Infra.GateCommandEvidence].fail(
                "original producer has no complete report inventory",
            )
        born = after is not None and after.head_oid is not None
        observed = (
            cls._worktree_observation(started.repository_root)
            if born
            else flext_infra.r[tuple[str, bool]].ok(("", False))
        )
        if observed.failure:
            return flext_infra.r[p.Infra.GateCommandEvidence].from_failure(observed)
        after_tree, after_dirty = observed.value
        evidence = flext_infra.m.Infra.GateCommandEvidence.model_validate({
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
            return flext_infra.r[p.Infra.GateCommandEvidence].from_failure(classified)
        return flext_infra.r[p.Infra.GateCommandEvidence].ok(
            evidence.model_copy(update={"native_outcome": classified.value}),
        )

    @staticmethod
    def gate_attestation_tree_prefix(tree: str) -> str:
        """Return the tag prefix holding every gate attestation of one tree.

        Returns:
            ``attest/gates/v4/<tree>/``.

        """
        return f"{c.Infra.GATE_ATTESTATION_TAG_ROOT}/{tree}/"

    @classmethod
    def gate_attestation_tag(cls, tree: str, gate: str, receipt_digest_hex: str) -> str:
        """Return the tag name of one gate receipt on one tree.

        Returns:
            ``attest/gates/v4/<tree>/<gate>/<receipt_digest_hex>``.

        """
        return f"{cls.gate_attestation_tree_prefix(tree)}{gate}/{receipt_digest_hex}"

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
    def git_publish_gate_attestation(
        cls,
        lane: Path,
        receipt: Path,
        remote: str,
        tree: str | None = None,
    ) -> p.Result[str]:
        """Store a clean receipt as a blob, sign a tag on it and push only that tag.

        The receipt is refused, and nothing is created, unless it is a clean
        gate receipt that started and ended clean on ``tree``. An existing tag of
        the same name is reused only when it holds the same receipt blob.

        Returns:
            The ``attest/gates/v4/<tree>/<gate>/<digest>`` tag name, or the
            failure that refused the receipt, the signature or the push.

        """
        signed = cls.git_create_gate_attestation(lane, receipt, tree)
        if signed.failure:
            return signed
        ref = f"refs/tags/{signed.value}"
        pushed = cls._git_output(
            lane.expanduser().resolve(), "push", "--quiet", remote, f"{ref}:{ref}"
        )
        return pushed.map(lambda _: signed.value)

    @classmethod
    def git_create_gate_attestation(
        cls, lane: Path, receipt: Path, tree: str | None = None
    ) -> p.Result[str]:
        """Sign an accepted receipt locally, optionally pinning the expected tree.

        Returns:
            The trusted local tag, or the reason the receipt was refused.

        """
        root = lane.expanduser().resolve()
        try:
            content = receipt.read_bytes()
        except OSError as exc:
            return flext_infra.r[str].fail(
                f"gate receipt unreadable: {receipt}", exception=exc
            )
        accepted = cls._tree_receipt(content, tree)
        if accepted.failure:
            return flext_infra.r[str].from_failure(accepted)
        actual = accepted.value.tree_sha
        if not actual:
            return flext_infra.r[str].fail("gate receipt has no tree")
        digest = u.Cli.sha256_bytes(content)
        tag = cls.gate_attestation_tag(actual, accepted.value.gate, digest)
        return cls._signed_receipt_tag(root, receipt, actual, tag, digest)

    @classmethod
    def _receipt_blob(
        cls,
        root: Path,
        receipt: Path,
        digest: str,
        tag: str,
    ) -> p.Result[str]:
        """Write the receipt unfiltered and confirm the stored bytes match ``digest``.

        Returns:
            The blob id, or the failure naming the digest mismatch.

        """
        stored = cls._git_output(
            root, "hash-object", "-w", "--no-filters", str(receipt)
        )
        if stored.failure:
            return stored
        blob = stored.value.strip()
        kept = cls._git_output(root, "cat-file", "blob", blob)
        if kept.failure:
            return kept
        if u.Cli.sha256_bytes(kept.value.encode()) != digest:
            return flext_infra.r[str].fail(
                f"stored receipt blob differs from its digest: {tag}"
            )
        return flext_infra.r[str].ok(blob)

    @classmethod
    def _signed_receipt_tag(
        cls,
        root: Path,
        receipt: Path,
        tree: str,
        tag: str,
        digest: str,
    ) -> p.Result[str]:
        """Store the receipt blob byte-for-byte and ensure a trusted signed tag on it.

        An existing tag is reused only when it holds this blob and verifies.

        Returns:
            The tag name, or the failure that refuses the blob or the tag.

        """
        stored = cls._receipt_blob(root, receipt, digest, tag)
        if stored.failure:
            return stored
        blob = stored.value
        existing = cls._git_output(
            root, "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{}}"
        )
        if existing.success:
            if existing.value.strip() != blob:
                return flext_infra.r[str].fail(
                    f"existing gate attestation tag holds another object: {tag}"
                )
            reusable = cls._verified_tag_receipt(root, tree, tag)
            if reusable.failure:
                return flext_infra.r[str].fail(
                    "existing gate attestation tag is not a trusted signed "
                    f"attestation: {tag}: {reusable.error}"
                )
            return flext_infra.r[str].ok(tag)
        identity = cls.git_gate_signing_identity(root)
        if identity.failure:
            return flext_infra.r[str].from_failure(identity)
        return cls._git_output(
            identity.value.repo_root,
            "-c",
            cls._SIGNING_FORMAT_OPTION,
            "tag",
            "--sign",
            "--message",
            f"gate attestation {tag}",
            tag,
            blob,
        ).map(lambda _: tag)

    @classmethod
    def git_verify_tree_attestation(
        cls,
        tree: str,
        lane: Path | None = None,
        gates: tuple[str, ...] = c.Infra.GATE_ATTESTATION_REQUIRED_GATES,
        *,
        allowed_signers: Path | None = None,
    ) -> p.Result[tuple[str, ...]]:
        """Prove one tree from the signed local ``attest/gates/v4/<tree>/`` tags.

        Each tag must pass native ``git verify-tag`` against the trusted signers
        of ``gpg.ssh.allowedSignersFile`` and point at a clean receipt blob on
        ``tree`` whose gate and digest match the tag name.

        Returns:
            One proving tag per gate in ``gates`` order, or a failure naming the
            tree, every gate without proof and every rejected tag.

        """
        root = (lane or Path.cwd()).expanduser().resolve()
        if allowed_signers is None:
            configured = cls._git_output(
                root, "config", "--get", c.Infra.GIT_CONFIG_ALLOWED_SIGNERS
            )
            if configured.failure or not configured.value.strip():
                return flext_infra.r[tuple[str, ...]].fail(
                    "gate attestation verification requires native Git setting "
                    f"{c.Infra.GIT_CONFIG_ALLOWED_SIGNERS}; it is unset"
                )
        listed = cls._git_output(
            root,
            "for-each-ref",
            "--format=%(refname:strip=2)",
            f"refs/tags/{cls.gate_attestation_tree_prefix(tree).rstrip('/')}",
        )
        if listed.failure:
            return flext_infra.r[tuple[str, ...]].from_failure(listed)
        proven: dict[str, str] = {}
        rejected: list[str] = []
        for tag in listed.value.splitlines():
            checked = cls._verified_tag_receipt(root, tree, tag, allowed_signers)
            if checked.failure:
                rejected.append(f"{tag}: {checked.error}")
                continue
            proven.setdefault(checked.value.gate, tag)
        missing = [gate for gate in gates if gate not in proven]
        if missing:
            detail = f"; rejected {'; '.join(rejected)}" if rejected else ""
            return flext_infra.r[tuple[str, ...]].fail(
                f"tree {tree} has no attested proof for gates "
                f"{', '.join(missing)}{detail}",
            )
        return flext_infra.r[tuple[str, ...]].ok(tuple(proven[gate] for gate in gates))

    @classmethod
    def _verified_tag_receipt(
        cls,
        root: Path,
        tree: str,
        tag: str,
        allowed_signers: Path | None = None,
    ) -> p.Result[p.Infra.GateCommandEvidence]:
        ref = f"refs/tags/{tag}"
        trust = (
            ("-c", f"{c.Infra.GIT_CONFIG_ALLOWED_SIGNERS}={allowed_signers}")
            if allowed_signers is not None
            else ()
        )
        signature = cls._git_output(
            root,
            "-c",
            cls._SIGNING_FORMAT_OPTION,
            *trust,
            "verify-tag",
            ref,
        )
        if signature.failure:
            return flext_infra.r[p.Infra.GateCommandEvidence].from_failure(signature)
        content = cls._git_output(root, "cat-file", "blob", ref)
        if content.failure:
            return flext_infra.r[p.Infra.GateCommandEvidence].from_failure(content)
        raw = content.value.encode()
        accepted = cls._tree_receipt(raw, tree)
        if accepted.failure:
            return accepted
        expected = cls.gate_attestation_tag(
            tree, accepted.value.gate, u.Cli.sha256_bytes(raw)
        )
        if expected != tag:
            return flext_infra.r[p.Infra.GateCommandEvidence].fail(
                f"receipt blob does not match its tag name; expected {expected}",
            )
        return accepted

    @staticmethod
    def _tree_receipt(
        content: bytes,
        tree: str | None,
    ) -> p.Result[p.Infra.GateCommandEvidence]:
        """Accept only a CLEAN receipt that started and ended clean on ``tree``.

        Returns:
            The receipt, or a failure naming every unmet condition.

        """
        try:
            evidence = flext_infra.m.Infra.GateCommandEvidence.model_validate_json(
                content
            )
        except ValueError as exc:
            return flext_infra.r[p.Infra.GateCommandEvidence].fail(
                "gate receipt is not valid GateCommandEvidence", exception=exc
            )
        if tree is None:
            tree = evidence.tree_sha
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
                    not tree
                    or evidence.tree_sha != tree
                    or evidence.after_tree_sha != tree,
                ),
            )
            if unmet
        ]
        if refusals:
            return flext_infra.r[p.Infra.GateCommandEvidence].fail(
                f"gate {evidence.gate} receipt is not attestable: {'; '.join(refusals)}"
            )
        return flext_infra.r[p.Infra.GateCommandEvidence].ok(evidence)

    @staticmethod
    def _git_output(root: Path, *arguments: str) -> p.Result[str]:
        run = u.Cli.run(
            ("git", *arguments),
            flext_infra.m.Cli.RunRequest(
                cwd=root,
                timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            ),
        )
        return (
            flext_infra.r[str].from_failure(run)
            if run.failure
            else flext_infra.r[str].ok(run.value.stdout)
        )


__all__: list[str] = ["FlextInfraUtilitiesGitAttestation"]
