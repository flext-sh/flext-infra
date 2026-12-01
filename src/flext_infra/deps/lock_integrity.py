"""Committed generated TOML lock integrity verification.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import ClassVar, override

from flext_infra import c, p, r, s, t, u
from flext_infra.workspace import FlextInfraWorkspaceDetector


class FlextInfraLockIntegrityVerifier(s[bool]):
    """Verify the committed generated TOML locks of one repository root.

    Generated locks (``mise.lock``, ``uv.lock``) are projections that must
    never be merge-resolved: a textual merge concatenates tables and re-creates
    duplicate keys that surface far from the merge as cryptic resolver errors.
    The verifier parses each committed lock with the flext-cli TOML reader and
    fails naming the file, the parser cause, and every duplicated section.
    """

    _TABLE_HEADER: ClassVar[t.RegexPattern] = re.compile(
        r"(?m)^[ \t]*(?:\[([^\][]+)\]|\[\[([^\][]+)\]\])[ \t]*(?:#.*)?$",
    )

    @classmethod
    def verify_pin_convergence(
        cls,
        request: p.Infra.WorkspaceRequest,
    ) -> p.Result[bool]:
        """Verify every governed ``uv.lock`` pins shared Git deps to one SHA.

        Returns:
            Success when every shared Git pin converges, or the first drift.

        """
        resolved = FlextInfraWorkspaceDetector.resolution_context(
            request.repository_root
        )
        if resolved.failure:
            return r.from_failure(resolved)
        runtime_root = resolved.value.runtime_root
        observed: MutableMapping[tuple[str, str], MutableMapping[str, list[Path]]] = {}
        for project_root in u.Infra.governed_project_roots(runtime_root):
            lock_path = project_root / c.Infra.UV_LOCK_FILENAME
            if not lock_path.is_file():
                continue
            parsed = u.Cli.toml_read_json(lock_path)
            if parsed.failure:
                return r[bool].from_failure(parsed)
            cls._collect_git_pins(lock_path, parsed.value, observed)
        return cls._validate_git_pin_convergence(runtime_root, observed)

    @staticmethod
    def _collect_git_pins(
        lock_path: Path,
        lock: t.JsonMapping,
        observed: MutableMapping[tuple[str, str], MutableMapping[str, list[Path]]],
    ) -> None:
        packages = lock.get("package")
        if not isinstance(packages, Sequence) or isinstance(packages, str):
            return
        for entry in packages:
            if not isinstance(entry, Mapping):
                continue
            name = entry.get("name")
            source = entry.get("source")
            if not isinstance(name, str) or not isinstance(source, Mapping):
                continue
            git_url = source.get("git")
            if not isinstance(git_url, str) or "#" not in git_url:
                continue
            url_and_rev, _, sha = git_url.partition("#")
            if not sha:
                continue
            observed.setdefault((name, url_and_rev), {}).setdefault(sha, []).append(
                lock_path
            )

    @staticmethod
    def _validate_git_pin_convergence(
        runtime_root: Path,
        observed: Mapping[tuple[str, str], Mapping[str, Sequence[Path]]],
    ) -> p.Result[bool]:
        mismatches: list[str] = []
        for (name, url_and_rev), by_sha in sorted(observed.items()):
            if len(by_sha) <= 1:
                continue
            details = ", ".join(
                f"{sha[:10]} "
                f"({', '.join(str(p.relative_to(runtime_root)) for p in paths)})"
                for sha, paths in sorted(by_sha.items())
            )
            mismatches.append(f"{name} [{url_and_rev}]: {details}")
        if mismatches:
            return r[bool].fail(
                "git pin divergence across governed uv.lock files: "
                + "; ".join(mismatches),
            )
        return r[bool].ok(value=True)

    @classmethod
    def _duplicated_sections(cls, text: str) -> Sequence[str]:
        """Enumerate table headers declared more than once in a corrupt lock.

        Returns:
            The resulting ``Sequence[str]``.

        """
        counts: MutableMapping[str, int] = {}
        for match in cls._TABLE_HEADER.finditer(text):
            key = (match.group(1) or match.group(2) or "").strip()
            counts[key] = counts.get(key, 0) + 1
        return tuple(sorted(key for key, count in counts.items() if count > 1))

    @classmethod
    def _verify_lock(cls, lock_path: Path) -> p.Result[bool]:
        """Verify one committed lock, naming the file and repeated sections.

        Returns:
            Success, or the parser cause with every duplicated section.

        """
        if not lock_path.is_file():
            return r[bool].fail(f"{lock_path.name}: missing committed generated lock")
        return (
            u.Cli
            .toml_read_document(lock_path)
            .map(lambda _document: True)
            .map_error(lambda error: cls._lock_failure(lock_path, error))
        )

    @classmethod
    def _lock_failure(cls, lock_path: Path, error: str) -> str:
        """Describe a corrupt lock by its name, parser cause and repeated sections.

        Returns:
            The failure message for the corrupt lock.

        """
        duplicated = cls._duplicated_sections(lock_path.read_text(encoding="utf-8"))
        sections = (
            f"; duplicated sections: {', '.join(duplicated)}" if duplicated else ""
        )
        return f"{lock_path.name}: {error}{sections}"

    @override
    def execute(self) -> p.Result[bool]:
        """Verify every committed generated TOML lock, stopping at the first defect.

        Returns:
            Success, or the first lock's failure.

        """
        return FlextInfraWorkspaceDetector.resolution_context(
            self.repository_root,
        ).flat_map(
            lambda selected: self._verify_lock(
                selected.runtime_root / c.Infra.MISE_LOCK_FILENAME,
            ).flat_map(lambda _mise: self._verify_lock(selected.lock_path)),
        )


__all__: list[str] = ["FlextInfraLockIntegrityVerifier"]
