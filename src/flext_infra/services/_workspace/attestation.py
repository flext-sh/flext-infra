"""Verify workspace gate attestation receipts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import c, m, p, r, u


class FlextInfraWorkspaceAttestation:
    """Verify workspace gate attestation receipts."""

    @staticmethod
    def _attestation_documents(
        paths: tuple[Path, ...],
    ) -> p.Result[tuple[m.Infra.GateReceiptDocument, ...]]:
        """Read every signed receipt document, refusing the first unreadable one.

        Returns:
            The parsed documents, or the first read or parse failure.

        """
        documents: list[m.Infra.GateReceiptDocument] = []
        for path in paths:
            try:
                documents.append(
                    m.Infra.GateReceiptDocument.model_validate_json(path.read_bytes())
                )
            except (OSError, ValueError) as failure:
                return r[tuple[m.Infra.GateReceiptDocument, ...]].fail(
                    f"gate receipt document unreadable: {path}", exception=failure
                )
        return r[tuple[m.Infra.GateReceiptDocument, ...]].ok(tuple(documents))

    @staticmethod
    def _attestation_signers(
        params: p.Infra.GateAttestationVerifyRequest,
    ) -> p.Result[Path]:
        """Elect the allowed signers file the verification trusts.

        Returns:
            The requested file, or the native Git setting when absent.

        """
        if params.allowed_signers is not None:
            return r[Path].ok(params.allowed_signers)
        identity = u.Infra.git_signing_identity(
            m.Infra.GitRepoRequest(repo_root=params.repository_root)
        )
        if identity.failure:
            return r[Path].from_failure(identity)
        signers = identity.value.allowed_signers_path
        if signers is None:
            return r[Path].fail(
                "gate receipt verification requires "
                f"{c.Infra.GIT_CONFIG_ALLOWED_SIGNERS}; it is unset"
            )
        return r[Path].ok(signers)

    @classmethod
    def verify_attestation(
        cls,
        params: p.Infra.GateAttestationVerifyRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Prove one tree from signed receipt documents before any gate runs.

        Returns:
            The number of proving gates, or the first unreadable or rejected
            document, the missing signer setting or the unproven tree.

        """
        signers = cls._attestation_signers(params)
        if signers.failure:
            return r[int].from_failure(signers)
        documents = cls._attestation_documents(params.documents)
        if documents.failure:
            return r[int].from_failure(documents)
        return u.Infra.gate_receipts_verify(
            documents.value,
            params.tree,
            allowed_signers=signers.value,
            target=m.Infra.GitCommitishRequest(
                repo_root=params.repository_root, commitish=params.commit
            ),
        ).map(len)


__all__: list[str] = ["FlextInfraWorkspaceAttestation"]
