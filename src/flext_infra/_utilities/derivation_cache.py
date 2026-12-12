"""Content-addressed derivation caches below the Infra work directory.

ADR-028 Decision 16 R1 (amendment 2026-12-12) admits a persisted derivation
only when its key authenticates the deriving release, its resolved
configuration and its tools, and every lookup authenticates the derivation's
inputs again. This module is the only owner of ``settings.work_dir``; the
admitted caches are the members of ``c.Infra.DerivationCache``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Sequence
from importlib import metadata
from pathlib import Path

from flext_cli import u
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from flext_infra import c, p, settings


class FlextInfraUtilitiesDerivationCache:
    """Locate, read, publish and report the admitted derivation caches."""

    @classmethod
    def derivation_cache_directory(cls, cache: c.Infra.DerivationCache) -> Path:
        """Return one admitted cache's directory, created on first use.

        Returns:
            The cache directory below the Infra work directory.

        """
        path = settings.work_dir / cache.value
        u.Cli.ensure_dir(path).unwrap()
        return path

    @classmethod
    def derivation_cache_lookup(
        cls, cache: c.Infra.DerivationCache, key: str, suffix: str
    ) -> str | None:
        """Read one stored entry; an absent or unreadable entry is a miss.

        The caller validates the text: an entry it cannot validate is a miss
        too, recomputed and replaced, never served.

        Returns:
            The stored text, or None when no readable entry exists.

        """
        target = cls.derivation_cache_directory(cache) / f"{key}{suffix}"
        if not target.is_file():
            return None
        try:
            return target.read_text(encoding=c.DEFAULT_ENCODING)
        except (OSError, UnicodeDecodeError) as error:
            # Recovery: an unreadable entry is recomputed and atomically
            # replaced by the caller's store, so nothing stale is served.
            u.Cli.warning(f"{cache.value}: unreadable cache entry {target}: {error}")
            return None

    @classmethod
    def derivation_cache_store(
        cls, cache: c.Infra.DerivationCache, key: str, suffix: str, text: str
    ) -> p.Result[Path]:
        """Publish one entry atomically, replacing any previous entry.

        Returns:
            The stored entry path, or the atomic write's failure.

        """
        target = cls.derivation_cache_directory(cache) / f"{key}{suffix}"
        return u.Cli.atomic_write_text_file(target, text).map(lambda _: target)

    @staticmethod
    def derivation_cache_report(
        cache: c.Infra.DerivationCache, *, hits: int, misses: int
    ) -> None:
        """Report one lookup batch as ``<cache>: cache hit=<n> miss=<n>``."""
        sys.stderr.write(f"{cache.value}: cache hit={hits} miss={misses}\n")
        sys.stderr.flush()

    @classmethod
    def derivation_cache_key(cls, tools: Sequence[Path], documents: Path) -> str:
        """Key a derivation by the release, its tools' bytes and its documents.

        ``documents`` is the directory holding the derivation's resolved
        configuration (for example a staged ruleset); every file below it is
        digested with its relative path.

        Returns:
            The hex digest of the release, the tools and the documents.

        """
        hasher = hashlib.sha256(cls.derivation_release_identity().encode())
        for tool in tools:
            hasher.update(hashlib.sha256(tool.resolve().read_bytes()).digest())
        for document in sorted(path for path in documents.rglob("*") if path.is_file()):
            hasher.update(b"\x00")
            hasher.update(document.relative_to(documents).as_posix().encode())
            hasher.update(b"=")
            hasher.update(hashlib.sha256(document.read_bytes()).digest())
        return hasher.hexdigest()

    @classmethod
    def derivation_release_identity(
        cls,
        distribution: str = c.Infra.PACKAGE_IMPORT_NAME,
        *,
        path: Sequence[str] | None = None,
    ) -> str:
        """Digest the installed code a derivation runs on.

        The interpreter version and, for the distribution and every
        requirement it declares for the running environment (transitively),
        its name, version, ``direct_url.json`` and ``RECORD``. ``RECORD``
        hashes every installed file; an editable distribution installs only
        a path file, so the files below each source directory it names are
        digested instead.

        Returns:
            The hex digest of the installed release.

        """
        search = list(sys.path if path is None else path)
        hasher = hashlib.sha256(sys.version.encode())
        pending = [canonicalize_name(distribution)]
        seen: set[str] = set()
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            installed = next(iter(metadata.distributions(name=name, path=search)))
            record = installed.read_text("RECORD") or ""
            direct = installed.read_text(c.Infra.DISTRIBUTION_DIRECT_URL_FILE) or ""
            for part in (name, installed.version, direct, record):
                hasher.update(part.encode())
                hasher.update(b"\x00")
            if direct and json.loads(direct).get("dir_info", {}).get("editable"):
                hasher.update(cls._editable_sources_digest(installed, record))
            for requirement in installed.requires or ():
                declared = Requirement(requirement)
                if declared.marker is None or declared.marker.evaluate({"extra": ""}):
                    pending.append(canonicalize_name(declared.name))
        return hasher.hexdigest()

    @staticmethod
    def _editable_sources_digest(
        installed: metadata.Distribution, record: str
    ) -> bytes:
        """Digest every file below the source directories an editable install names.

        Returns:
            The digest of every source file's relative path and content.

        Raises:
            ValueError: The install's path files name no existing directory.

        """
        roots = sorted(
            Path(line.strip())
            for entry in record.splitlines()
            if entry.split(",", 1)[0].endswith(".pth")
            for line in (
                installed.locate_file(entry.split(",", 1)[0]).read_text(
                    encoding=c.DEFAULT_ENCODING
                )
            ).splitlines()
            if line.strip() and Path(line.strip()).is_dir()
        )
        if not roots:
            msg = f"editable distribution names no source directory: {installed.name}"
            raise ValueError(msg)
        hasher = hashlib.sha256()
        for root in roots:
            for source in sorted(root.rglob("*")):
                if not source.is_file() or "__pycache__" in source.parts:
                    continue
                hasher.update(source.relative_to(root).as_posix().encode())
                hasher.update(hashlib.sha256(source.read_bytes()).digest())
        return hasher.digest()


__all__: list[str] = ["FlextInfraUtilitiesDerivationCache"]
