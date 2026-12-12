"""Behavior tests for local SSH-signed gate attestations.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from shlex import quote
from typing import ClassVar

from flext_infra import FlextInfraSettings, config
from flext_infra.check import FlextInfraGateRegistry
from flext_infra.services import FlextInfraWorkspaceRoutes
from flext_infra.workspace import (
    FlextInfraWorkspaceDetector,
    FlextInfraWorkspaceEnvironmentProvenance,
)
from tests import c, m, p, t, tm, u

pytestmark = c.Tests.MARK.slow


class FlextInfraGitAttestationFixtures:
    """Shared fixtures and readers for signed-gate behavior tests."""

    @staticmethod
    def _context(root: Path) -> p.Infra.WorkspaceRuntimeContext:
        """Elect the runtime context at the workspace boundary for the root.

        Returns:
            The resulting ``m.Infra.WorkspaceRuntimeContext``.

        """
        return tm.ok(
            FlextInfraWorkspaceDetector.resolution_context(
                root.expanduser().resolve(),
            ),
        )

    @staticmethod
    def _runtime_identity(gate_ids: Sequence[str]) -> p.Result[str]:
        """Read real installed provenance and selected native scanner identities.

        Returns:
            The resulting ``p.Result[str]``.

        """
        return FlextInfraGateRegistry.default().runtime_identity(
            gate_ids,
            installed_identity=(
                FlextInfraWorkspaceEnvironmentProvenance.installed_toolchain_identity()
            ),
        )

    @staticmethod
    def _signed_repository(root: Path) -> Path:
        u.Tests.git_bootstrap(root, ("init", "-b", c.Infra.GIT_MAIN))
        for key, value in (
            ("user.name", "Attestation Test"),
            ("user.email", "attestation@example.test"),
            ("gpg.format", "ssh"),
            ("commit.gpgsign", c.ParserBooleanToken.FALSE),
        ):
            u.Tests.git_bootstrap(root, ("config", key, value))
        u.Tests.git_bootstrap(
            root,
            (
                "remote",
                "add",
                c.Infra.GIT_ORIGIN,
                "https://github.example/flext/fixture.git",
            ),
        )
        key_path = root / "signing_key"
        tm.ok(
            u.Cli.run_raw(
                ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key_path)],
                cwd=root,
            ),
        )
        u.Tests.git_bootstrap(root, ("config", "user.signingkey", str(key_path)))
        # The receipt binds the worktree tree: run output and key material stay out.
        (root / ".gitignore").write_text(
            f"{c.Infra.REPORTS_DIR_NAME}/\nsigning_key*\nallowed_signers\n"
            "invocations.txt\n",
            encoding="utf-8",
        )
        (root / "tracked.txt").write_text("attested\n", encoding="utf-8")
        (root / "Makefile").write_text(
            f".PHONY: {c.Infra.VERB_CHECK}\n"
            f"{c.Infra.VERB_CHECK}:\n"
            "\t@printf 'executed\\n' >> invocations.txt\n"
            "\t@sleep $(ATTEST_PROBE_DELAY)\n"
            f"\t@{quote(sys.executable)} -m flext_infra "
            f"{c.Infra.CLI_GROUP_WORKSPACE} capture-gate "
            f"--repository-root . --gates {c.Infra.LINT}\n"
            "ATTEST_PROBE_DELAY ?= 0\n",
            encoding="utf-8",
        )
        u.Tests.WorktreeFixture.write_python_project(root, "fixture")
        source = root / c.Infra.DEFAULT_SRC_DIR
        (source / "consumer.py").write_text("import os\n", encoding="utf-8")
        # Resolver inputs are committed: the receipt binds the worktree tree.
        context = FlextInfraGitAttestationFixtures._context(root)
        context.resolution_root.mkdir(parents=True, exist_ok=True)
        context.pyproject_path.write_bytes((root / c.PYPROJECT_FILENAME).read_bytes())
        context.lock_path.write_text("version = 1\n", encoding="utf-8")
        tm.ok(
            u.Infra.git_add_paths(
                m.Infra.GitPathsRequest(
                    repo_root=root,
                    paths=(
                        ".gitignore",
                        "Makefile",
                        c.PYPROJECT_FILENAME,
                        c.Infra.UV_LOCK_FILENAME,
                        "tracked.txt",
                        c.Infra.DEFAULT_SRC_DIR,
                    ),
                ),
            ),
        )
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(
                    repo_root=root,
                    message="test: create base revision",
                ),
            ),
        )
        allowed_signers = root / "allowed_signers"
        public_key = key_path.with_suffix(".pub").read_text(encoding="utf-8").strip()
        allowed_signers.write_text(
            f"attester@example.test {public_key}\n",
            encoding="utf-8",
        )
        return allowed_signers

    @staticmethod
    def _head(root: Path) -> str:
        oid: str = tm.ok(
            u.Infra.git_repository_head(m.Infra.GitRepoRequest(repo_root=root)),
        ).oid
        return oid

    @staticmethod
    def _rev_parse(root: Path, commitish: str) -> str:
        oid: str = tm.ok(
            u.Infra.git_rev_parse(
                m.Infra.GitCommitishRequest(repo_root=root, commitish=commitish),
            ),
        ).oid
        return oid

    @u.Tests.fixture
    def signed_repository_factory(self) -> Callable[[Path], Path]:
        """Create one SSH-signing fixture repository per test invocation.

        Returns:
            The resulting ``Callable[[Path], Path]``.

        """
        return self._signed_repository

    @staticmethod
    def _make_check_receipt(root: Path) -> Path:
        """Consume the receipt automatically emitted by the original Make run.

        Returns:
            The published original receipt of one real ``make check`` run.

        """
        receipts = (
            root
            / tm.ok(u.Infra.load_codegen_inputs(root)).spec.make.gate_receipts_directory
        )
        previous = set(receipts.rglob(c.Infra.GATE_ORIGINAL_RECEIPT_FILENAME))
        tm.ok(u.Cli.run_raw(["make", c.Infra.VERB_CHECK], cwd=root))
        published = (
            set(receipts.rglob(c.Infra.GATE_ORIGINAL_RECEIPT_FILENAME)) - previous
        )
        tm.that(len(published) == 1, truth=True)
        return published.pop()


class TestsFlextInfraGithubScannerAttestation(FlextInfraGitAttestationFixtures):
    """Scanner availability remains part of signed-gate evidence."""

    def test_runtime_identity_records_missing_scanner(self, tmp_path: Path) -> None:
        """A missing scanner changes the identity without stopping native capture."""
        with u.Tests.env_vars_context({"PATH": str(tmp_path)}):
            unavailable = tm.ok(self._runtime_identity((c.Infra.CUBIC,)))
            without_scanner = tm.ok(self._runtime_identity(()))
        tm.that(unavailable, ne=without_scanner)

    @c.Tests.MARK.parametrize("gate_id", (c.Infra.CUBIC, c.Infra.SMELLS))
    def test_missing_scanner_cannot_supply_complete_execution_receipt(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
        gate_id: str,
    ) -> None:
        """Native scanner absence retains its report but cannot supply signed proof."""
        signed_repository_factory(tmp_path)
        config_dir = tmp_path / c.Infra.CODEGEN_CONFIG_DIR
        config_dir.mkdir()
        policy = c.Infra.GateAcceptancePolicy.COMPLETE_EXECUTION
        (config_dir / c.Infra.CODEGEN_CONFIG_FILENAME).write_text(
            "Infra:\n  codegen:\n    make:\n"
            f"      gate_acceptance_policy: {policy.value}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        git_only_path = tmp_path / "git-only-path"
        git_only_path.mkdir()
        (git_only_path / "git").symlink_to(tm.not_none(shutil.which("git")))
        inputs = tm.ok(u.Infra.load_codegen_inputs(tmp_path))
        tm.that(inputs.spec.make.gate_acceptance_policy, eq=policy)
        with u.Tests.env_vars_context({
            "PATH": str(git_only_path),
            c.Infra.CUBIC_API_KEY_ENV: "missing-scanner-fixture",
        }):
            captured = tm.ok(
                u.Infra.git_capture_gate(
                    m.Infra.GateCaptureRequest(repository_root=tmp_path, gates=gate_id),
                    inputs=inputs,
                    load_inputs=u.Infra.load_codegen_inputs,
                    read_runtime_identity=self._runtime_identity,
                )
            )

        tm.ok(captured.process.raw_return_code != 0)
        tm.that(captured.receipt, none=True)
        tm.that(
            tuple(issue.message for issue in captured.issues),
            eq=("check report contains an operational failure",),
        )
        reports = tuple(
            (tmp_path / inputs.spec.make.gate_receipts_directory).rglob(
                c.Infra.CHECK_REPORT_SARIF_FILENAME
            )
        )
        tm.that(len(reports), eq=1)
        summary = tm.not_none(
            m.Infra.SarifReport.model_validate_json(reports[0].read_bytes()).properties
        )
        tm.ok(summary.complete)
        tm.that(tuple(summary.requested_gates), eq=(gate_id,))
        tm.that(len(summary.results), eq=1)
        execution = summary.results[0].gates[gate_id]
        gate = tm.not_none(FlextInfraGateRegistry.default().get(gate_id))
        tm.fail(execution.result.passed)
        tm.that(execution.outcome, eq=c.Infra.ToolOutcome.ERROR)
        tm.that(
            tuple(issue.message for issue in execution.issues),
            eq=(f"{gate.scanner_binary} binary not found on PATH",),
        )


class TestsFlextInfraGithubGateAttestation(FlextInfraGitAttestationFixtures):
    """Behavior tests for local SSH-signed gate attestations."""

    @c.Tests.MARK.parametrize("phase", tuple(c.Infra.CheckPhase))
    def test_original_capture_publishes_distinct_receipts_with_stable_context(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
        suite_runtime_root: Path,
        monkeypatch: t.Tests.MonkeyPatch,
        phase: c.Infra.CheckPhase,
    ) -> None:
        """The original public capture binds each run without changing its status."""
        monkeypatch.setenv("RUNTIME_ROOT", str(suite_runtime_root))
        signed_repository_factory(tmp_path)
        request = m.Infra.GateCaptureRequest(
            repository_root=tmp_path,
            gates=c.Infra.LINT if phase == c.Infra.CheckPhase.COMPLETE else None,
            phase=phase,
        )
        first = tm.ok(
            u.Infra.git_capture_gate(
                request,
                inputs=tm.ok(u.Infra.load_codegen_inputs(tmp_path)),
                load_inputs=u.Infra.load_codegen_inputs,
                read_runtime_identity=self._runtime_identity,
            )
        )
        second = tm.ok(
            u.Infra.git_capture_gate(
                request,
                inputs=tm.ok(u.Infra.load_codegen_inputs(tmp_path)),
                load_inputs=u.Infra.load_codegen_inputs,
                read_runtime_identity=self._runtime_identity,
            )
        )
        first_receipt = tm.not_none(first.receipt)
        second_receipt = tm.not_none(second.receipt)
        tm.that(first_receipt != second_receipt, truth=True)
        first_evidence = m.Infra.GateCommandEvidence.model_validate_json(
            first_receipt.read_bytes(),
        )
        second_evidence = m.Infra.GateCommandEvidence.model_validate_json(
            second_receipt.read_bytes(),
        )
        tm.that(first_evidence.process == first.process, truth=True)
        tm.that(second_evidence.process == second.process, truth=True)
        tm.that(first_evidence.intent.phase, eq=phase)
        tm.that(second_evidence.intent.phase, eq=phase)
        tm.that(
            first_evidence.context_digest == second_evidence.context_digest, truth=True
        )
        tm.that(
            first_evidence.native_outcome == c.Infra.ToolOutcome.FINDINGS, truth=True
        )
        tm.that(first.process.raw_return_code != 0, truth=True)
        tm.that(first.issues, truth=False)
        for report in first_evidence.reports:
            tm.that(
                report.path.is_relative_to(first_receipt.parent.relative_to(tmp_path)),
                truth=True,
            )
            digest = u.Cli.sha256_bytes((tmp_path / report.path).read_bytes())
            tm.that(report.digest == f"sha256:{digest}", truth=True)
            summary = tm.not_none(
                m.Infra.SarifReport.model_validate_json(
                    (tmp_path / report.path).read_bytes()
                ).properties
            )
            tm.that(summary.phase, eq=phase)
            tm.that(
                tuple(summary.requested_gates), eq=first_evidence.intent.requested_gates
            )

    def _capture_receipt(self, root: Path) -> p.Infra.GateCommandEvidence:
        captured = tm.ok(
            u.Infra.git_capture_gate(
                m.Infra.GateCaptureRequest(repository_root=root, gates=c.Infra.LINT),
                inputs=tm.ok(u.Infra.load_codegen_inputs(root)),
                load_inputs=u.Infra.load_codegen_inputs,
                read_runtime_identity=self._runtime_identity,
            )
        )
        return m.Infra.GateCommandEvidence.model_validate_json(
            tm.not_none(captured.receipt).read_bytes(),
        )

    def test_receipt_binds_staged_change_as_converged_worktree_tree(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A staged change is tested and recorded as the tree it will commit."""
        signed_repository_factory(tmp_path)
        (tmp_path / "tracked.txt").write_text("staged\n", encoding="utf-8")
        tm.ok(
            u.Infra.git_add_paths(
                m.Infra.GitPathsRequest(repo_root=tmp_path, paths=("tracked.txt",)),
            ),
        )
        evidence = self._capture_receipt(tmp_path)
        u.Tests.git_bootstrap(tmp_path, ("add", "-A"))
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(repo_root=tmp_path, message="test: commit"),
            ),
        )
        committed = self._rev_parse(tmp_path, "HEAD^{tree}")
        tm.that(evidence.tree_sha, eq=committed)
        tm.that(evidence.after_tree_sha, eq=committed)

    def test_receipt_binds_converged_worktree_tree(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A worktree rewrite after staging is the tree tested and committed."""
        signed_repository_factory(tmp_path)
        (tmp_path / "tracked.txt").write_text("staged\n", encoding="utf-8")
        tm.ok(
            u.Infra.git_add_paths(
                m.Infra.GitPathsRequest(repo_root=tmp_path, paths=("tracked.txt",)),
            ),
        )
        (tmp_path / "tracked.txt").write_text("converged\n", encoding="utf-8")
        evidence = self._capture_receipt(tmp_path)
        u.Tests.git_bootstrap(tmp_path, ("add", "-A"))
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(repo_root=tmp_path, message="test: converge"),
            ),
        )
        committed = self._rev_parse(tmp_path, "HEAD^{tree}")
        tm.that(evidence.tree_sha, eq=committed)
        tm.that(evidence.after_tree_sha, eq=committed)
        tm.that(evidence.dirty, eq=False)
        tm.that(evidence.after_dirty, eq=False)

    def test_unstaged_source_change_binds_worktree_tree(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """An unstaged change is the tested tree, and is not dirty."""
        signed_repository_factory(tmp_path)
        (tmp_path / "tracked.txt").write_text("unstaged\n", encoding="utf-8")
        evidence = self._capture_receipt(tmp_path)
        tm.that(evidence.dirty, eq=False)
        tm.that(evidence.after_dirty, eq=False)
        tm.that(evidence.tree_sha, eq=evidence.after_tree_sha)
        tm.that(
            evidence.tree_sha != self._rev_parse(tmp_path, "HEAD^{tree}"), truth=True
        )

    @staticmethod
    @c.Tests.MARK.parametrize("literal_prefix", [None, "", "key::"])
    def test_signing_identity_reads_only_native_public_references(
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
        literal_prefix: str | None,
    ) -> None:
        """Public identity queries preserve provenance without exporting key bytes."""
        allowed = signed_repository_factory(tmp_path)
        key_path = tmp_path / "signing_key"
        if literal_prefix is not None:
            public = key_path.with_suffix(".pub").read_text(encoding="utf-8").strip()
            u.Tests.git_bootstrap(
                tmp_path,
                ("config", "user.signingkey", literal_prefix + public),
            )
        metadata = tm.ok(u.Infra.read_project_metadata_result(tmp_path))
        tm.that(metadata.project.version, eq=config.Infra.initial_project_version)
        tm.that(
            metadata.project.requires_python,
            eq=config.Infra.codegen.toolchain.python_required_version,
        )
        key_path = tmp_path / "signing_key"
        public = key_path.with_suffix(".pub").read_text(encoding="utf-8").strip()
        if literal_prefix is not None:
            u.Tests.git_bootstrap(
                tmp_path,
                ("config", "user.signingkey", literal_prefix + public),
            )
        u.Tests.git_bootstrap(
            tmp_path,
            ("config", "gpg.ssh.allowedSignersFile", str(allowed)),
        )
        report = tm.ok(
            u.Infra.git_signing_identity(
                m.Infra.GitRepoRequest(repo_root=tmp_path),
            )
        )
        tm.that(report.signing_format, eq="ssh")
        tm.that(report.key_path, eq=key_path if literal_prefix is None else None)
        tm.that(report.inline_public_key, eq=literal_prefix is not None)
        tm.that(report.allowed_signers_path, eq=allowed)
        tm.that(report.public_fingerprint, eq=None)
        tm.that(
            tuple(item.key for item in report.observations),
            eq=c.Infra.GIT_SIGNING_CONFIGURATION_KEYS,
        )
        for item in report.observations:
            tm.that(item.scope, eq="local")
            tm.that(tm.not_none(item.origin).startswith("file:"), truth=True)
            tm.that(item.process.raw_return_code, eq=0)
        encoded = report.model_dump_json(round_trip=True)
        tm.that(encoded, lacks=["BEGIN OPENSSH PRIVATE KEY", '"value"'])
        tm.that(public not in encoded, truth=True)
        restored = m.Infra.GitSigningIdentityReport.model_validate_json(encoded)
        tm.that(restored.key_path, eq=report.key_path)
        tm.that(restored.allowed_signers_path, eq=report.allowed_signers_path)

    @staticmethod
    @c.Tests.MARK.parametrize("literal_prefix", ["", "key::"])
    @c.Tests.MARK.parametrize(
        "corruption",
        ["empty", "missing-payload", "encoding", "type", "truncated"],
    )
    def test_signing_identity_rejects_malformed_inline_public_declarations(
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
        literal_prefix: str,
        corruption: str,
    ) -> None:
        """Native literal prefixes never send malformed public text into a Path."""
        signed_repository_factory(tmp_path)
        public = (tmp_path / "signing_key.pub").read_text(encoding="utf-8").strip()
        kind, encoded, *_ = public.split(maxsplit=2)
        match corruption:
            case "empty":
                payload = ""
            case "missing-payload":
                payload = kind
            case "encoding":
                payload = f"{kind} !{encoded}"
            case "type":
                payload = f"{kind}-invalid {encoded}"
            case "truncated":
                payload = f"{kind} {encoded[:4]}"
            case _:
                tm.reject(corruption)
        u.Tests.git_bootstrap(
            tmp_path,
            ("config", "user.signingkey", literal_prefix + payload),
        )
        failed = u.Infra.git_signing_identity(
            m.Infra.GitRepoRequest(repo_root=tmp_path)
        )
        tm.fail(failed)
        error = tm.not_none(failed.error)
        if payload:
            tm.that(payload not in error, truth=True)

    @staticmethod
    @c.Tests.MARK.parametrize(
        "declarations",
        [
            (),
            (("gpg.format", "ssh"),),
            (("gpg.format", "openpgp"),),
            (("gpg.format", "x509"),),
        ],
    )
    def test_public_signing_observation_preserves_undeclared_native_facts(
        tmp_path: Path,
        declarations: tuple[tuple[str, str], ...],
    ) -> None:
        """Native absence is observable, not selection of a signing capability."""
        u.Tests.git_bootstrap(tmp_path, ("init", "-b", c.Infra.GIT_MAIN))
        u.Tests.git_bootstrap(
            tmp_path, ("config", "commit.gpgsign", c.ParserBooleanToken.FALSE)
        )
        u.Tests.initialize_git_repo(tmp_path)
        isolated = tmp_path / "isolated.gitconfig"
        isolated.write_text("", encoding="utf-8")
        for key, value in declarations:
            u.Tests.git_bootstrap(tmp_path, ("config", key, value))
        native = tm.ok(
            u.Cli.run_raw(
                [
                    sys.executable,
                    "-m",
                    "flext_infra",
                    c.Infra.CLI_GROUP_WORKSPACE,
                    "signing-identity",
                    "--repo-root",
                    str(tmp_path),
                ],
                cwd=tmp_path,
                options=m.Cli.ProcessOptions(
                    env={
                        "GIT_CONFIG_GLOBAL": str(isolated),
                        "GIT_CONFIG_SYSTEM": str(isolated),
                    },
                    remove_env_keys=u.Tests.isolated_git_keys(),
                ),
            ),
        )
        process = m.Cli.ProcessOutcome.model_validate(
            native.outcome,
            from_attributes=True,
        )
        tm.that(u.Cli.process_succeeded(process), truth=True, msg=native.stderr)
        report = m.Infra.GitSigningIdentityReport.model_validate_json(native.stdout)
        tm.that(
            tuple(item.key for item in report.observations)
            == (c.Infra.GIT_SIGNING_CONFIGURATION_KEYS),
            truth=True,
        )
        for observation in report.observations:
            declared = next(
                (value for key, value in declarations if key == observation.key),
                None,
            )
            tm.that(
                observation.process.raw_return_code == (1 if declared is None else 0),
                truth=True,
            )
            tm.that(
                observation.scope == (None if declared is None else "local"), truth=True
            )
            tm.that(observation.origin is None, eq=declared is None)
        tm.that(
            report.signing_format
            == next(
                (value for key, value in declarations if key == "gpg.format"),
                None,
            ),
            truth=True,
        )
        tm.that(report.key_path, none=True)
        tm.that(report.allowed_signers_path, none=True)
        tm.that(report.public_fingerprint, none=True)
        tm.that(report.inline_public_key, truth=False)
        tm.that('"value"' not in native.stdout, truth=True)
        tm.that(isolated.read_bytes(), truth=False)

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("key", "value"),
        [
            *((key, "") for key in c.Infra.GIT_SIGNING_CONFIGURATION_KEYS),
            ("gpg.format", "unsupported"),
        ],
    )
    def test_signing_identity_rejects_invalid_native_declarations(
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
        key: str,
        value: str,
    ) -> None:
        """Empty references and unsupported formats never become absent facts."""
        signed_repository_factory(tmp_path)
        u.Tests.git_bootstrap(tmp_path, ("config", key, value))
        tm.fail(
            u.Infra.git_signing_identity(m.Infra.GitRepoRequest(repo_root=tmp_path))
        )

    @staticmethod
    def test_signing_identity_preserves_native_invalid_configuration_failure(
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """Malformed physical fixture config remains a native Git failure."""
        signed_repository_factory(tmp_path)
        configuration = tmp_path / c.GIT_DIR_NAME / "config"
        configuration.write_text(
            configuration.read_text(encoding="utf-8") + "\n[broken\n",
            encoding="utf-8",
        )
        native = tm.ok(
            u.Cli.run_raw(
                (
                    "git",
                    "config",
                    "get",
                    "--null",
                    "--show-origin",
                    "--show-scope",
                    c.Infra.GIT_SIGNING_CONFIGURATION_KEYS[0],
                ),
                cwd=tmp_path,
            )
        )
        process = m.Cli.ProcessOutcome.model_validate(
            native.outcome,
            from_attributes=True,
        )
        tm.that(u.Cli.process_succeeded(process), truth=False)
        tm.that(native.stderr, empty=False)
        failed = u.Infra.git_signing_identity(
            m.Infra.GitRepoRequest(repo_root=tmp_path)
        )
        tm.fail(failed)
        tm.that(failed.error, eq=native.stderr)

    def test_capture_uses_target_policy_and_configuration_context(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """Uncommitted target config is a bound input, not ambient policy."""
        signed_repository_factory(tmp_path)
        config_dir = tmp_path / c.Infra.CODEGEN_CONFIG_DIR
        config_dir.mkdir()
        declaration = config_dir / c.Infra.CODEGEN_CONFIG_FILENAME
        request = m.Infra.GateCaptureRequest(
            repository_root=tmp_path,
            gates=c.Infra.LINT,
        )
        observed: list[p.Infra.GateCommandEvidence] = []
        for policy in c.Infra.GateAcceptancePolicy:
            declaration.write_text(
                "Infra:\n  codegen:\n    make:\n"
                f"      gate_acceptance_policy: {policy.value}\n"
                f"      gate_receipts_directory: .reports/{policy.value}\n",
                encoding="utf-8",
            )
            inputs = tm.ok(u.Infra.load_codegen_inputs(tmp_path))
            captured = tm.ok(
                u.Infra.git_capture_gate(
                    request,
                    inputs=inputs,
                    load_inputs=u.Infra.load_codegen_inputs,
                    read_runtime_identity=self._runtime_identity,
                )
            )
            receipt = tm.not_none(captured.receipt)
            tm.that(
                receipt.is_relative_to(
                    tmp_path / inputs.spec.make.gate_receipts_directory
                ),
                truth=True,
            )
            evidence = m.Infra.GateCommandEvidence.model_validate_json(
                receipt.read_bytes(),
            )
            tm.that(
                evidence.policy,
                eq=inputs.spec.make.gate_acceptance_policy,
            )
            tm.that(evidence.process, eq=captured.process)
            tm.that(
                receipt.read_text(encoding="utf-8"),
                lacks=[str(tmp_path), "gate_acceptance_policy:"],
            )
            observed.append(evidence)
        tm.that(len({item.context_digest for item in observed}), eq=len(observed))
        tm.that(len({item.commit_sha for item in observed}) == 1, truth=True)

    @staticmethod
    def test_signing_identity_does_not_open_missing_key_or_trust_files(
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A declared unavailable file remains a reference, never verified trust."""
        signed_repository_factory(tmp_path)
        missing_key = tmp_path / "unavailable-key"
        missing_trust = tmp_path / "unavailable-trust"
        for setting, path in (
            ("user.signingkey", missing_key),
            ("gpg.ssh.allowedSignersFile", missing_trust),
        ):
            u.Tests.git_bootstrap(tmp_path, ("config", setting, str(path)))
        report = tm.ok(
            u.Infra.git_signing_identity(
                m.Infra.GitRepoRequest(repo_root=tmp_path),
            )
        )
        tm.that(report.key_path, eq=missing_key)
        tm.that(report.allowed_signers_path, eq=missing_trust)
        tm.that(report.public_fingerprint, eq=None)
        tm.fail(missing_key.exists())
        tm.fail(missing_trust.exists())

    @c.Tests.MARK.parametrize("has_origin", [False, True])
    def test_dirty_workspace_publishes_original_execution_evidence(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
        *,
        has_origin: bool,
    ) -> None:
        """Tracked and untracked WIP remain truthful, non-gating observations."""
        signed_repository_factory(tmp_path)
        if not has_origin:
            u.Tests.git_bootstrap(tmp_path, ("remote", "remove", c.Infra.GIT_ORIGIN))
        (tmp_path / "tracked.txt").write_text("uncommitted\n", encoding="utf-8")
        (tmp_path / "untracked.txt").write_text("shared\n", encoding="utf-8")
        captured = tm.ok(
            u.Infra.git_capture_gate(
                m.Infra.GateCaptureRequest(
                    repository_root=tmp_path,
                    gates=c.Infra.LINT,
                ),
                inputs=tm.ok(u.Infra.load_codegen_inputs(tmp_path)),
                load_inputs=u.Infra.load_codegen_inputs,
                read_runtime_identity=self._runtime_identity,
            )
        )
        tm.that(captured.process.raw_return_code != 0, truth=True)
        receipt = tm.not_none(captured.receipt)
        tm.that(captured.issues, empty=True)
        evidence = m.Infra.GateCommandEvidence.model_validate_json(receipt.read_bytes())
        tm.that(evidence.scope, eq="workspace")
        tm.that(evidence.dirty, eq=False)
        tm.that(evidence.after_dirty, eq=False)
        tm.that(
            evidence.tree_sha != self._rev_parse(tmp_path, "HEAD^{tree}"), truth=True
        )
        tm.that(evidence.repository is not None, eq=has_origin)
        tm.that(evidence.after_repository is not None, eq=has_origin)
        tm.that(evidence.process, eq=captured.process)
        tm.that(tuple(tmp_path.rglob(c.Infra.CHECK_REPORT_SARIF_FILENAME)), truth=True)

    def test_capture_does_not_require_a_committed_git_identity(
        self,
        tmp_path: Path,
    ) -> None:
        """An unborn workspace captures receipt bytes without a commit."""
        u.Tests.git_bootstrap(tmp_path, ("init", "-b", c.Infra.GIT_MAIN))
        u.Tests.WorktreeFixture.write_python_project(tmp_path, "fixture")
        (tmp_path / c.Infra.DEFAULT_SRC_DIR / "consumer.py").write_text(
            "import os\n", encoding=c.DEFAULT_ENCODING
        )
        context = self._context(tmp_path)
        context.resolution_root.mkdir(parents=True, exist_ok=True)
        context.pyproject_path.write_bytes(
            (tmp_path / c.PYPROJECT_FILENAME).read_bytes()
        )
        context.lock_path.write_text("version = 1\n", encoding=c.DEFAULT_ENCODING)
        captured = tm.ok(
            u.Infra.git_capture_gate(
                m.Infra.GateCaptureRequest(
                    repository_root=tmp_path, gates=c.Infra.LINT
                ),
                inputs=tm.ok(u.Infra.load_codegen_inputs(tmp_path)),
                load_inputs=u.Infra.load_codegen_inputs,
                read_runtime_identity=self._runtime_identity,
            )
        )
        receipt = tm.not_none(captured.receipt)
        evidence = m.Infra.GateCommandEvidence.model_validate_json(receipt.read_bytes())
        tm.that(evidence.commit_sha, none=True)
        tm.that(evidence.tree_sha, none=True)
        tm.that(evidence.dirty, none=True)
        tm.that(evidence.after_commit_sha, none=True)
        tm.that(evidence.after_dirty, none=True)
        tm.that(evidence.process, eq=captured.process)
        tm.that(captured.issues, empty=True)


class FlextInfraGitAttestationLane(FlextInfraGitAttestationFixtures):
    """Shared helpers publishing and verifying v4 tags on a fixture lane."""

    _SIGNER: ClassVar[str] = "attester@example.test"

    def _capture_evidence(
        self,
        root: Path,
        load_inputs: Callable[[Path], p.Result[p.Infra.CodegenInputs]],
    ) -> tuple[Path, m.Infra.GateCommandEvidence]:
        captured = tm.ok(
            u.Infra.git_capture_gate(
                m.Infra.GateCaptureRequest(repository_root=root, gates=c.Infra.LINT),
                inputs=tm.ok(u.Infra.load_codegen_inputs(root)),
                load_inputs=load_inputs,
                read_runtime_identity=self._runtime_identity,
            )
        )
        receipt = tm.not_none(captured.receipt)
        return receipt, m.Infra.GateCommandEvidence.model_validate_json(
            receipt.read_bytes()
        )

    @classmethod
    def _attestable_lane(cls, root: Path, allowed: Path) -> tuple[Path, str]:
        """Commit a lint-clean tree, trust the fixture signer and add a bare remote.

        Returns:
            The receipt of a real ``make check`` run and the bare remote's path;
            the remote is registered as ``attest``.

        """
        (root / c.Infra.DEFAULT_SRC_DIR / "consumer.py").write_text(
            "VALUE = 1\n", encoding=c.DEFAULT_ENCODING
        )
        u.Tests.git_bootstrap(root, ("add", "-A"))
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(repo_root=root, message="test: clean"),
            ),
        )
        u.Tests.git_bootstrap(
            root, ("config", c.Infra.GIT_CONFIG_ALLOWED_SIGNERS, str(allowed))
        )
        bare = root.with_name(root.name + "-remote.git")
        bare.mkdir()
        u.Tests.git_bootstrap(bare, ("init", "--bare", "-b", c.Infra.GIT_MAIN))
        u.Tests.git_bootstrap(root, ("remote", "add", "attest", str(bare)))
        return cls._make_check_receipt(root), str(bare)

    @classmethod
    def _tree(cls, root: Path) -> str:
        return tm.ok(u.Infra.git_revision_tree(root, "HEAD"))

    @classmethod
    def _index_tree(cls, root: Path) -> str:
        """Write the tree of the Git index, as the commit hook's verb does.

        Returns:
            The tree object id of the index about to be committed.

        """
        return tm.ok(u.Cli.run_raw(("git", "write-tree"), cwd=root)).stdout.strip()

    @classmethod
    def _publish(cls, root: Path, receipt: Path, tree: str) -> p.Result[str]:
        return u.Infra.git_publish_gate_attestation(root, receipt, "attest", tree)

    @classmethod
    def _tags(cls, root: Path, where: str | None = None) -> list[str]:
        """List the local tags, or those a remote holds when ``where`` is given.

        Returns:
            The tag refs found.

        """
        listing = (
            ["git", "ls-remote", "--tags", where] if where else ["git", "tag", "--list"]
        )
        return tm.ok(u.Cli.run_raw(listing, cwd=root)).stdout.split()


class TestsFlextInfraGithubTagAttestation(FlextInfraGitAttestationLane):
    """A tree is proven from signed v4 tags and their blobs alone."""

    @staticmethod
    def test_constants_name_the_v4_root_and_default_gate() -> None:
        """The v4 root and default gate set are the single naming owner."""
        tm.that(c.Infra.GATE_ATTESTATION_TAG_ROOT, eq="attest/gates/v4")
        tm.that(c.Infra.GATE_ATTESTATION_REQUIRED_GATES, eq=(c.Infra.VERB_CHECK,))
        tm.that(
            u.Infra.gate_attestation_tag("T", "check", "d"),
            eq="attest/gates/v4/T/check/d",
        )

    def test_publish_then_verify_proves_the_tree_without_local_reports(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """Publishing pushes only the signed tag; verification reads tag and blob."""
        allowed = signed_repository_factory(tmp_path)
        receipt, bare = self._attestable_lane(tmp_path, allowed)
        tree = self._tree(tmp_path)
        digest = u.Cli.sha256_bytes(receipt.read_bytes())

        tag = tm.ok(self._publish(tmp_path, receipt, tree))

        tm.that(tag, eq=u.Infra.gate_attestation_tag(tree, c.Infra.VERB_CHECK, digest))
        tm.that(tm.ok(self._publish(tmp_path, receipt, tree)), eq=tag)
        tm.that(
            [
                ref
                for ref in self._tags(tmp_path, bare)
                if ref.startswith("refs/") and not ref.endswith("^{}")
            ],
            eq=[f"refs/tags/{tag}"],
        )
        shutil.rmtree(receipt.parent)

        tm.that(tm.ok(u.Infra.git_verify_tree_attestation(tree, tmp_path)), eq=(tag,))

    def test_a_different_tree_has_no_proof(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A committed change invalidates the earlier tree's proof."""
        allowed = signed_repository_factory(tmp_path)
        receipt, _ = self._attestable_lane(tmp_path, allowed)
        tm.ok(self._publish(tmp_path, receipt, self._tree(tmp_path)))
        changed = tmp_path / "tracked.txt"
        changed.write_text("changed after the proof\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_bootstrap(tmp_path, ("add", "-A"))
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(repo_root=tmp_path, message="test: change")
            )
        )

        tm.fail(
            u.Infra.git_verify_tree_attestation(self._tree(tmp_path), tmp_path),
            has="no attested proof",
        )

    def test_receipt_matches_the_index_tree_and_refuses_a_changed_one(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """The proof of the written index tree never covers a different staged tree."""
        allowed = signed_repository_factory(tmp_path)
        receipt, _ = self._attestable_lane(tmp_path, allowed)
        attested = self._index_tree(tmp_path)
        tm.that(attested, eq=self._tree(tmp_path))
        tag = tm.ok(self._publish(tmp_path, receipt, attested))

        tm.that(
            tm.ok(u.Infra.git_verify_tree_attestation(attested, tmp_path)), eq=(tag,)
        )
        (tmp_path / "staged.txt").write_text("changed\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_bootstrap(tmp_path, ("add", "staged.txt"))
        changed = self._index_tree(tmp_path)
        tm.that(changed, ne=attested)
        tm.fail(
            u.Infra.git_verify_tree_attestation(changed, tmp_path),
            has="no attested proof",
        )

    def test_publish_refuses_a_receipt_of_another_tree(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A receipt only attests the tree it started and ended clean on."""
        allowed = signed_repository_factory(tmp_path)
        receipt, bare = self._attestable_lane(tmp_path, allowed)

        tm.fail(self._publish(tmp_path, receipt, "0" * 40), has="not attestable")
        tm.that(self._tags(tmp_path), empty=True)
        tm.that(self._tags(tmp_path, bare), empty=True)

    def test_publish_refuses_a_receipt_with_findings(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """Only a CLEAN native outcome is attestable."""
        signed_repository_factory(tmp_path)
        receipt = self._make_check_receipt(tmp_path)
        evidence = m.Infra.GateCommandEvidence.model_validate_json(receipt.read_bytes())
        tm.that(evidence.native_outcome, eq=c.Infra.ToolOutcome.FINDINGS)

        tm.fail(
            self._publish(tmp_path, receipt, tm.not_none(evidence.tree_sha)),
            has="native_outcome",
        )

    def test_untrusted_signer_cannot_prove_a_tree(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """Only keys in the configured allowed signers prove a tree."""
        allowed = signed_repository_factory(tmp_path)
        receipt, _ = self._attestable_lane(tmp_path, allowed)
        tree = self._tree(tmp_path)
        tm.ok(self._publish(tmp_path, receipt, tree))
        foreign = tmp_path / "foreign-signing-key"
        tm.ok(
            u.Cli.run_raw(
                ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(foreign)],
                cwd=tmp_path,
            ),
        )
        allowed.write_text(
            f"{self._SIGNER} "
            + foreign.with_suffix(".pub").read_text(encoding="utf-8"),
            encoding="utf-8",
        )

        tm.fail(u.Infra.git_verify_tree_attestation(tree, tmp_path), has="rejected")

    @c.Tests.MARK.parametrize("kind", ["unsigned", "lightweight", "v3"])
    def test_unsigned_and_retired_tags_are_not_accepted(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
        kind: str,
    ) -> None:
        """Unsigned or lightweight v4 names, and signed v3 names, prove nothing."""
        allowed = signed_repository_factory(tmp_path)
        receipt, _ = self._attestable_lane(tmp_path, allowed)
        tree = self._tree(tmp_path)
        blob = tm.ok(
            u.Cli.run_raw(["git", "hash-object", "-w", str(receipt)], cwd=tmp_path)
        ).stdout.strip()
        name = u.Infra.gate_attestation_tag(
            tree, c.Infra.VERB_CHECK, u.Cli.sha256_bytes(receipt.read_bytes())
        )
        if kind == "v3":
            name = name.replace("/v4/", "/v3/")
        command = {
            "unsigned": ("tag", "-a", "-m", "x", name, blob),
            "lightweight": ("tag", name, blob),
            "v3": ("tag", "--sign", "-m", "x", name, blob),
        }[kind]
        u.Tests.git_bootstrap(tmp_path, command)

        tm.fail(u.Infra.git_verify_tree_attestation(tree, tmp_path))

    def test_verification_requires_configured_allowed_signers(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """Without ``gpg.ssh.allowedSignersFile`` nothing can be trusted."""
        allowed = signed_repository_factory(tmp_path)
        self._attestable_lane(tmp_path, allowed)
        u.Tests.git_bootstrap(
            tmp_path, ("config", c.Infra.GIT_CONFIG_ALLOWED_SIGNERS, "")
        )

        tm.fail(
            u.Infra.git_verify_tree_attestation(self._tree(tmp_path), tmp_path),
            has=c.Infra.GIT_CONFIG_ALLOWED_SIGNERS,
        )

    def test_route_resolves_a_bare_tree_sha_and_needs_the_signers_file(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """``verify-tree-attestation --revision <tree>`` is the commit hook's call."""
        allowed = signed_repository_factory(tmp_path)
        receipt, _ = self._attestable_lane(tmp_path, allowed)
        tree = self._index_tree(tmp_path)
        tag = tm.ok(self._publish(tmp_path, receipt, tree))
        route = next(
            item
            for item in FlextInfraWorkspaceRoutes.workspace_routes()
            if item.name == "verify-tree-attestation"
        )
        request = m.Infra.GateTreeAttestationVerifyRequest(
            workspace=str(tmp_path), revision=tree
        )

        report = m.Infra.GateTreeAttestationReport.model_validate(
            tm.ok(route.handler(request)), from_attributes=True
        )

        tm.that(report.tree_sha, eq=tree)
        tm.that(tuple(report.tags), eq=(tag,))
        u.Tests.git_bootstrap(
            tmp_path, ("config", c.Infra.GIT_CONFIG_ALLOWED_SIGNERS, "")
        )
        tm.fail(route.handler(request), has=c.Infra.GIT_CONFIG_ALLOWED_SIGNERS)

    @c.Tests.MARK.parametrize("mismatch", ["other-tree", "digest"])
    def test_validly_signed_tag_must_match_its_tree_and_digest(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
        mismatch: str,
    ) -> None:
        """A good signature on a blob of another tree or digest proves nothing."""
        allowed = signed_repository_factory(tmp_path)
        receipt, _ = self._attestable_lane(tmp_path, allowed)
        tree = self._tree(tmp_path)
        blob = tm.ok(
            u.Cli.run_raw(["git", "hash-object", "-w", str(receipt)], cwd=tmp_path)
        ).stdout.strip()
        digest = u.Cli.sha256_bytes(receipt.read_bytes())
        other = "0" * 40
        claimed_tree, claimed_digest = (
            (other, digest) if mismatch == "other-tree" else (tree, "0" * 64)
        )
        name = u.Infra.gate_attestation_tag(
            claimed_tree, c.Infra.VERB_CHECK, claimed_digest
        )
        u.Tests.git_bootstrap(tmp_path, ("tag", "--sign", "-m", "x", name, blob))

        tm.fail(
            u.Infra.git_verify_tree_attestation(claimed_tree, tmp_path),
            has="rejected",
        )

    def test_publish_refuses_an_existing_tag_holding_another_blob(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A signed tag of the right name over a different blob is never reused."""
        allowed = signed_repository_factory(tmp_path)
        receipt, bare = self._attestable_lane(tmp_path, allowed)
        tree = self._tree(tmp_path)
        other = tmp_path / "other-blob.txt"
        other.write_text("not the receipt\n", encoding=c.DEFAULT_ENCODING)
        blob = tm.ok(
            u.Cli.run_raw(["git", "hash-object", "-w", str(other)], cwd=tmp_path)
        ).stdout.strip()
        name = u.Infra.gate_attestation_tag(
            tree, c.Infra.VERB_CHECK, u.Cli.sha256_bytes(receipt.read_bytes())
        )
        u.Tests.git_bootstrap(tmp_path, ("tag", "--sign", "-m", "x", name, blob))

        tm.fail(self._publish(tmp_path, receipt, tree), has="holds another object")
        tm.that(self._tags(tmp_path, bare), empty=True)

    def test_publish_refuses_to_reuse_an_unsigned_existing_tag(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """An existing tag of the right name is pushed only when it verifies."""
        allowed = signed_repository_factory(tmp_path)
        receipt, bare = self._attestable_lane(tmp_path, allowed)
        tree = self._tree(tmp_path)
        blob = tm.ok(
            u.Cli.run_raw(["git", "hash-object", "-w", str(receipt)], cwd=tmp_path)
        ).stdout.strip()
        name = u.Infra.gate_attestation_tag(
            tree, c.Infra.VERB_CHECK, u.Cli.sha256_bytes(receipt.read_bytes())
        )
        u.Tests.git_bootstrap(tmp_path, ("tag", "-a", "-m", "x", name, blob))

        tm.fail(self._publish(tmp_path, receipt, tree), has="not a trusted signed")
        tm.that(self._tags(tmp_path, bare), empty=True)

    def test_gate_mutation_during_capture_refuses_the_proof(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A file rewritten while the gate runs makes the receipt unattestable."""
        signed_repository_factory(tmp_path)

        def mutate(root: Path) -> p.Result[p.Infra.CodegenInputs]:
            (root / "tracked.txt").write_text("mutated\n", encoding="utf-8")
            return u.Infra.load_codegen_inputs(root)

        receipt, evidence = self._capture_evidence(tmp_path, mutate)
        tm.that(evidence.dirty, eq=False)
        tm.that(evidence.after_dirty, eq=False)
        tm.that(evidence.tree_sha != evidence.after_tree_sha, truth=True)

        tm.fail(
            self._publish(tmp_path, receipt, tm.not_none(evidence.tree_sha)),
            has="not attestable",
        )


class TestsFlextInfraGithubTreeAttestation(FlextInfraGitAttestationLane):
    """A tree is proven from signed Git objects alone, never from local reports."""

    @staticmethod
    def _inner_repository(root: Path) -> Path:
        inner = root.with_name(root.name + "-inner")
        inner.mkdir()
        u.Tests.git_bootstrap(inner, ("init", "-b", c.Infra.GIT_MAIN))
        for key, value in (
            ("user.name", "Attestation Test"),
            ("user.email", "attestation@example.test"),
            ("commit.gpgsign", c.ParserBooleanToken.FALSE),
        ):
            u.Tests.git_bootstrap(inner, ("config", key, value))
        (inner / "lib.txt").write_text("inner\n", encoding="utf-8")
        (inner / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "vendor"\nversion = "0"\n', encoding="utf-8"
        )
        u.Tests.git_bootstrap(inner, ("add", "-A"))
        u.Tests.git_bootstrap(inner, ("commit", "-m", "inner"))
        return inner

    @staticmethod
    def _begin_result(root: Path) -> p.Result[p.Infra.GateCaptureStart]:
        return u.Infra.git_begin_gate_capture(
            m.Infra.GateCaptureBeginRequest(
                repository_root=root,
                gate=c.Infra.VERB_CHECK,
                command=("true",),
                runtime_identity="test",
                intent=m.Infra.GateExecutionIntent(requested_gates=("lint",)),
            ),
            inputs=tm.ok(u.Infra.load_codegen_inputs(root)),
        )

    @classmethod
    def _begin_capture(cls, root: Path) -> p.Infra.GateCaptureStart:
        return tm.ok(cls._begin_result(root))

    def test_submodule_dirtied_during_the_run_marks_after_dirty(
        self,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A submodule edited while the gate runs is dirty after, not before."""
        signed_repository_factory(tmp_path)
        self._commit_submodule(tmp_path)

        def mutate(root: Path) -> p.Result[p.Infra.CodegenInputs]:
            (root / "vendor" / "lib.txt").write_text("edited\n", encoding="utf-8")
            return u.Infra.load_codegen_inputs(root)

        _, evidence = self._capture_evidence(tmp_path, mutate)
        tm.that(evidence.dirty, eq=False)
        tm.that(evidence.after_dirty, eq=True)

    @classmethod
    def test_untracked_file_binds_worktree_tree_and_is_not_dirty(
        cls,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """An untracked-only file is in the converged tree, which is not dirty."""
        signed_repository_factory(tmp_path)
        head_tree = cls._rev_parse(tmp_path, "HEAD^{tree}")
        (tmp_path / "untracked.txt").write_text("new\n", encoding="utf-8")
        started = cls._begin_capture(tmp_path)
        tm.that(started.dirty, eq=False)
        tm.that(started.tree_sha != head_tree, truth=True)
        u.Tests.git_bootstrap(tmp_path, ("add", "-A"))
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(repo_root=tmp_path, message="test: new"),
            ),
        )
        tm.that(started.tree_sha, eq=cls._rev_parse(tmp_path, "HEAD^{tree}"))

    @classmethod
    def test_nested_untracked_repository_with_spaces_marks_the_capture_dirty(
        cls,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A repository under a spaced untracked directory is dirty, a file is not."""
        signed_repository_factory(tmp_path)
        (tmp_path / "a plain file.txt").write_text("x\n", encoding="utf-8")
        tm.that(cls._begin_capture(tmp_path).dirty, eq=False)
        (tmp_path / "deep dir").mkdir()
        inner = cls._inner_repository(tmp_path)
        u.Tests.git_bootstrap(tmp_path, ("clone", str(inner), "deep dir/vendor"))
        tm.that(cls._begin_capture(tmp_path).dirty, eq=True)

    @classmethod
    def test_renamed_submodule_marks_the_capture_dirty(
        cls,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A submodule renamed in the index is a rename entry on a gitlink: dirty."""
        signed_repository_factory(tmp_path)
        cls._commit_submodule(tmp_path)
        u.Tests.git_bootstrap(tmp_path, ("mv", "vendor", "moved"))
        tm.that(cls._begin_capture(tmp_path).dirty, eq=True)

    @classmethod
    def test_unmerged_file_is_not_a_submodule_change(
        cls,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """An unmerged entry on a plain file is parsed and is not dirty."""
        signed_repository_factory(tmp_path)
        tracked = tmp_path / "tracked.txt"
        u.Tests.git_bootstrap(tmp_path, ("checkout", "-b", "side"))
        tracked.write_text("side\n", encoding="utf-8")
        u.Tests.git_bootstrap(tmp_path, ("commit", "-am", "side"))
        u.Tests.git_bootstrap(tmp_path, ("checkout", c.Infra.GIT_MAIN))
        tracked.write_text("main\n", encoding="utf-8")
        u.Tests.git_bootstrap(tmp_path, ("commit", "-am", "main"))
        merged = u.Cli.run_raw(("git", "merge", "side"), cwd=tmp_path).unwrap()
        tm.that(merged.outcome.raw_return_code != 0, truth=True)
        tm.that(cls._begin_capture(tmp_path).dirty, eq=False)

    @classmethod
    def test_git_failure_returns_a_typed_failure(
        cls,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """An unreadable index fails the capture instead of raising or falling back."""
        signed_repository_factory(tmp_path)
        (tmp_path / ".git" / "index").write_bytes(b"not an index")
        tm.fail(cls._begin_result(tmp_path))

    @classmethod
    def test_corrupt_gitfile_fails_the_capture(
        cls,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A checkout with a broken ``.git`` file fails; it is not a non-repository."""
        signed_repository_factory(tmp_path)
        shutil.rmtree(tmp_path / ".git")
        (tmp_path / ".git").write_text("gitdir: /nonexistent\n", encoding="utf-8")
        tm.fail(cls._begin_result(tmp_path))

    @classmethod
    def test_git_dir_environment_declares_a_repository(cls, tmp_path: Path) -> None:
        """A non-repository records the issue, unless ``GIT_DIR`` declares one."""
        u.Tests.WorktreeFixture.write_python_project(tmp_path, "fixture")
        tm.that(cls._begin_capture(tmp_path).issue is not None, truth=True)
        with u.Tests.env_vars_context(
            env_vars={c.Infra.GIT_DIR_ENV: str(tmp_path / "nonexistent")},
        ):
            tm.fail(cls._begin_result(tmp_path))

    @classmethod
    def test_git_timeout_fails_the_capture(
        cls,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A Git command slower than the configured deadline fails the capture."""
        signed_repository_factory(tmp_path)
        u.Tests.git_bootstrap(tmp_path, ("config", "filter.slow.clean", "sleep 5; cat"))
        (tmp_path / ".gitattributes").write_text(
            "slow.txt filter=slow\n", encoding="utf-8"
        )
        (tmp_path / "slow.txt").write_text("slow\n", encoding="utf-8")
        previous = FlextInfraSettings.fetch_global().Infra.git_command_timeout_seconds
        FlextInfraSettings.update_global(Infra={"git_command_timeout_seconds": 1})
        try:
            tm.fail(cls._begin_result(tmp_path))
        finally:
            FlextInfraSettings.update_global(
                Infra={"git_command_timeout_seconds": previous}
            )

    @classmethod
    def _commit_submodule(cls, root: Path) -> None:
        inner = cls._inner_repository(root)
        u.Tests.git_bootstrap(
            root,
            (
                "-c",
                "protocol.file.allow=always",
                "submodule",
                "add",
                str(inner),
                "vendor",
            ),
        )
        u.Tests.git_bootstrap(root, ("add", "-A"))
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(repo_root=root, message="test: submodule"),
            ),
        )

    @classmethod
    def test_submodule_edit_marks_the_capture_dirty(
        cls,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """An edit inside a submodule, or its removal, is invisible to the tree."""
        signed_repository_factory(tmp_path)
        cls._commit_submodule(tmp_path)
        tm.that(cls._begin_capture(tmp_path).dirty, eq=False)
        (tmp_path / "vendor" / "lib.txt").write_text("edited\n", encoding="utf-8")
        tm.that(cls._begin_capture(tmp_path).dirty, eq=True)
        shutil.rmtree(tmp_path / "vendor")
        tm.that(cls._begin_capture(tmp_path).dirty, eq=True)

    @classmethod
    def test_unstaged_submodule_marks_the_capture_dirty(
        cls,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A repository added to the worktree at any depth, unstaged, is dirty."""
        signed_repository_factory(tmp_path)
        inner = cls._inner_repository(tmp_path)
        tm.that(cls._begin_capture(tmp_path).dirty, eq=False)
        u.Tests.git_bootstrap(tmp_path, ("clone", str(inner), "vendor"))
        tm.that(cls._begin_capture(tmp_path).dirty, eq=True)

    @classmethod
    def test_uninitialised_submodule_is_clean(
        cls,
        tmp_path: Path,
        signed_repository_factory: Callable[[Path], Path],
    ) -> None:
        """A submodule with no checked-out worktree has no bytes the gates read."""
        signed_repository_factory(tmp_path)
        cls._commit_submodule(tmp_path)
        u.Tests.git_bootstrap(tmp_path, ("submodule", "deinit", "-f", "vendor"))
        started = cls._begin_capture(tmp_path)
        tm.that(started.dirty, eq=False)
        tm.that(started.tree_sha, eq=cls._rev_parse(tmp_path, "HEAD^{tree}"))
