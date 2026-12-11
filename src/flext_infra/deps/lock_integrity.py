"""Committed generated TOML lock integrity verification.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import override

from flext_infra import c, m, p, r, s, t, u
from flext_infra.workspace import FlextInfraWorkspaceDetector


class FlextInfraLockIntegrityVerifier(s[bool]):
    """Verify the committed generated TOML locks of one repository root.

    Generated locks (``mise.lock``, ``uv.lock``) are projections that must
    never be merge-resolved: a textual merge concatenates tables and re-creates
    duplicate keys that surface far from the merge as cryptic resolver errors.
    The verifier parses each committed lock with the flext-cli strict TOML
    reader and fails naming the file and the native parser cause (a duplicate
    table names its full key path and position); no second TOML scanner
    re-derives that diagnosis.
    """

    @staticmethod
    def repair_mise_platforms(
        request: p.Infra.WorkspaceRequest,
        runner: p.Cli.CommandRunner,
    ) -> p.Result[bool]:
        """Delegate format migration and platform closure to the native lock owner.

        Admit the declared inputs and installed reader of every governed root
        before effects. Mise owns platform selection, metadata and publication;
        repair never requests a version bump or rewrites a lock in Python.

        Returns:
            Success after every native check, or the first original failure.

        """
        resolved = FlextInfraWorkspaceDetector.resolution_context(
            request.repository_root
        )
        if resolved.failure:
            return r[bool].from_failure(resolved)
        options = u.Infra.managed_mise_process_options(resolved.value.runtime_root)
        plans: list[tuple[Path, Path]] = []
        for root in u.Infra.governed_project_roots(resolved.value.runtime_root):
            for name in (c.Infra.MISE_TOML_FILENAME, c.Infra.MISE_LOCK_FILENAME):
                path = root / name
                if not path.is_file():
                    return r[bool].fail(f"{path}: missing declared Mise input")
            selected = u.Infra.managed_mise_self(root, options=options)
            if selected.failure:
                return r[bool].from_failure(selected)
            plans.append((root, selected.value))
        for root, mise in plans:
            for operation in ("--upgrade", "--check"):
                completed = runner.run(
                    (str(mise), "-C", str(root), "lock", operation),
                    m.Cli.RunRequest.model_validate({
                        **(
                            m.Cli.ProcessOptions.model_validate(
                                options, from_attributes=True
                            ).model_dump()
                            if options is not None
                            else {}
                        ),
                        "cwd": root,
                        "timeout": c.Infra.TIMEOUT_LONG,
                        "output": c.Cli.ProcessOutputMode.INHERIT,
                    }),
                )
                if completed.failure:
                    return r[bool].from_failure(completed)
        return r[bool].ok(value=True)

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
    def _verify_lock(cls, lock_path: Path) -> p.Result[bool]:
        """Verify one committed lock, naming the file and the parser cause.

        Returns:
            Success, or the native parser cause named by the file.

        """
        if not lock_path.is_file():
            return r[bool].fail(f"{lock_path.name}: missing committed generated lock")
        return (
            u.Cli
            .files_read_text(lock_path)
            .flat_map(u.Cli.toml_mapping_from_text_result)
            .map(lambda _mapping: True)
            .map_error(lambda error: f"{lock_path.name}: {error}")
        )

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
