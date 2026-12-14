"""Persistent per-source scan cache for ast-grep.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

import flext_infra

if TYPE_CHECKING:
    from pathlib import Path

    from flext_infra import p


class FlextInfraCodemodScanCache:
    """Content-addressed native findings of one source under one staged ruleset.

    A fragment holds the exact JSONL records ast-grep emitted for one source,
    empty when the source has no finding; a hit replays those records. Its
    key authenticates the deriving release, the scanner executable's bytes,
    every byte of the staged ruleset (the resolved configuration, rule
    bundle and utilities), the source's root-relative path and its content,
    all read again at every lookup, so a change to any of them rescans only
    the sources it affects (ADR-028 Decision 16 R1, amendment 2026-12-12).
    """

    @classmethod
    def ruleset_digest(cls, ruleset_config: Path, scanner: Path) -> str:
        """Digest the release, the scanner and every staged ruleset document.

        Args:
            ruleset_config: The staged native configuration; its directory
                holds the complete projected ruleset.
            scanner: The resolved managed scanner executable.

        Returns:
            The hex digest of this release, exact scanner and ruleset.

        """
        return flext_infra.u.Infra.derivation_cache_key(
            (scanner,), ruleset_config.parent
        )

    @classmethod
    def source_key(
        cls, ruleset_digest: str, relative: Path, source: p.Cli.AtomicFileState
    ) -> str:
        """Key one source's findings under one ruleset digest.

        Returns:
            The hex digest of this ruleset, path and content.

        Raises:
            ValueError: If the atomic file state carries no content.

        """
        if source.content is None:
            msg = f"atomic file state has no content: {source.path}"
            raise ValueError(msg)
        hasher = hashlib.sha256(ruleset_digest.encode())
        hasher.update(b"\x00")
        hasher.update(relative.as_posix().encode())
        hasher.update(b"\x00")
        hasher.update(hashlib.sha256(source.content).digest())
        return hasher.hexdigest()

    @classmethod
    def lookup(cls, cache_key: str) -> str | None:
        """Return the stored records, empty when the source has no finding.

        Returns:
            The fragment's JSONL records, or None when this key has no
            readable fragment.

        """
        return flext_infra.u.Infra.derivation_cache_lookup(
            flext_infra.c.Infra.DerivationCache.AST_GREP_SCAN,
            cache_key,
            flext_infra.c.Infra.DERIVATION_CACHE_RECORDS_SUFFIX,
        )

    @classmethod
    def store(cls, cache_key: str, records: str) -> Path:
        """Store one source's native records atomically.

        Returns:
            The stored fragment path.

        """
        return flext_infra.u.Infra.derivation_cache_store(
            flext_infra.c.Infra.DerivationCache.AST_GREP_SCAN,
            cache_key,
            flext_infra.c.Infra.DERIVATION_CACHE_RECORDS_SUFFIX,
            records,
        ).unwrap()


__all__: list[str] = ["FlextInfraCodemodScanCache"]
