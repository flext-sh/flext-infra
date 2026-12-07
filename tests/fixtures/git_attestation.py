"""Shared signed-gate attestation fixtures for behavior tests.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from shlex import quote

from flext_infra import config
from flext_infra.check import FlextInfraGateRegistry
from flext_infra.workspace import (
    FlextInfraWorkspaceDetector,
    FlextInfraWorkspaceEnvironmentProvenance,
)
from tests import c, m, p, tm, u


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
        # Resolver inputs remain untracked: execution proof binds their live bytes.
        context = FlextInfraGitAttestationFixtures._context(root)
        context.resolution_root.mkdir(parents=True, exist_ok=True)
        context.pyproject_path.write_bytes((root / c.PYPROJECT_FILENAME).read_bytes())
        context.lock_path.write_text("version = 1\n", encoding="utf-8")
        tm.ok(
            u.Infra.git_add_paths(
                m.Infra.GitPathsRequest(
                    repo_root=root,
                    paths=(
                        "Makefile",
                        c.PYPROJECT_FILENAME,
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
    def _trust_only_a_foreign_key(root: Path, allowed: Path) -> None:
        """Replace the trusted key with an unrelated one under the same principal."""
        foreign = root / "foreign-signing-key"
        tm.ok(
            u.Cli.run_raw(
                ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(foreign)],
                cwd=root,
            ),
        )
        allowed.write_text(
            "attester@example.test "
            + foreign.with_suffix(".pub").read_text(encoding="utf-8"),
            encoding="utf-8",
        )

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

    @classmethod
    def _request(cls, root: Path) -> p.Infra.GateAttestationCreateRequest:
        """Consume the receipt automatically emitted by the original Make run.

        Returns:
            The resulting ``m.Infra.GateAttestationCreateRequest``.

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
        receipt = published.pop()
        evidence = m.Infra.GateCommandEvidence.model_validate_json(receipt.read_bytes())
        return m.Infra.GateAttestationCreateRequest(
            workspace=str(root),
            signer="attester@example.test",
            gates=(c.Infra.VERB_CHECK,),
            receipt=receipt,
            allowed_signers=str(root / "allowed_signers"),
            context_digest=evidence.context_digest,
            policy=evidence.policy,
            policy_digest=evidence.policy_digest,
        )

    @staticmethod
    def _verify(
        root: Path,
        allowed_signers: Path,
        receipt: Path,
        *gates: str,
    ) -> p.Result[p.Infra.GateAttestationReport]:
        evidence = m.Infra.GateCommandEvidence.model_validate_json(receipt.read_bytes())
        return u.Infra.git_verify_gate_attestation(
            m.Infra.GateAttestationVerifyRequest(
                workspace=str(root),
                allowed_signers=str(allowed_signers),
                expected_gates=gates,
                receipt=receipt,
                context_digest=evidence.context_digest,
                policy=evidence.policy,
                policy_digest=evidence.policy_digest,
            ),
            FlextInfraGitAttestationFixtures._context(root),
        )



__all__: list[str] = ["FlextInfraGitAttestationFixtures"]
