"""Native uv lock resolution over every governed project of a workspace.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from pathlib import Path

from flext_infra import c, p, r, s, u
from flext_infra.workspace import FlextInfraWorkspaceDetector


class FlextInfraUvLockResolver(s[bool]):
    """Resolve each governed project's ``uv.lock`` through native uv.

    A workspace root's lock is the composition of its members, so every
    governed member resolves before the root. ``upgrade`` moves each pin to the
    newest release the project's cooldown admits; the bounds pass keeps every
    pin while the upg-owned declarations settle into the written locks.
    """

    @classmethod
    def resolve(
        cls,
        request: p.Infra.UpgUvLocksRequest,
        runner: p.Cli.CommandRunner,
    ) -> p.Result[bool]:
        """Lock every governed project with the runtime's own uv and Python.

        Returns:
            Success once every governed lock is written, or the first failure.

        """
        located = cls._scope(request, runner)
        if located.failure:
            return r[bool].from_failure(located)
        root, uv, python = located.value
        governed = u.Infra.governed_project_roots(root)
        resolved_root = root.resolve()
        members = tuple(
            project
            for project in governed
            if project.resolve() != resolved_root
            and (project / c.PYPROJECT_FILENAME).is_file()
        )
        if request.upgrade:
            owned = cls._owned_checkouts(members, runner, uv)
            if owned.failure:
                return r[bool].from_failure(owned)
        for project in (*members, resolved_root):
            locked = cls._locked(project, uv, python, request, runner)
            if locked.failure:
                return r[bool].from_failure(locked)
        return r[bool].ok(value=True)

    @classmethod
    def _scope(
        cls,
        request: p.Infra.UpgUvLocksRequest,
        runner: p.Cli.CommandRunner,
    ) -> p.Result[tuple[Path, Path, Path]]:
        """Resolve the runtime root, its uv executable and its Python.

        Returns:
            The runtime root, uv and the Mise-resolved Python, or the failure.

        """
        return FlextInfraWorkspaceDetector.resolution_context(
            request.repository_root
        ).flat_map(
            lambda context: u.Infra.managed_mise_binary(
                c.Infra.UV, context.runtime_root
            ).flat_map(
                lambda uv: cls._python(context.runtime_root, runner).map(
                    lambda python: (context.runtime_root, uv, python)
                )
            )
        )

    @staticmethod
    def _python(root: Path, runner: p.Cli.CommandRunner) -> p.Result[Path]:
        """Resolve the runtime's Mise-managed Python interpreter.

        A lock never downloads an interpreter: it resolves against the Python
        the manifest and lock already installed, exactly as setup does.

        Returns:
            The executable path, or the resolution failure.

        """
        mise = shutil.which(c.Infra.MISE)
        if mise is None:
            return r[Path].fail("Mise executable is absent; run make setup")
        captured = runner.capture(
            (mise, "-C", str(root), "which", c.Infra.PYTHON),
            cwd=root,
            timeout=c.Infra.TIMEOUT_LONG,
        )
        if captured.failure:
            return r[Path].from_failure(captured)
        executable = captured.value.strip()
        if not executable:
            return r[Path].fail(
                f"Mise resolves no {c.Infra.PYTHON} for {root}; run make setup",
            )
        return r[Path].ok(Path(executable))

    @staticmethod
    def _owned_checkouts(
        members: Sequence[Path],
        runner: p.Cli.CommandRunner,
        uv: Path,
    ) -> p.Result[bool]:
        """Require every governed member to own its own uv workspace lock.

        A member whose lock uv would write in another project is a composition
        defect: upg refuses before writing any lock instead of overwriting a
        sibling's resolution.

        Returns:
            Success once every member owns its lock, or the first refusal.

        """
        for member in members:
            captured = runner.capture(
                (str(uv), "workspace", "dir", "--project", str(member)),
                cwd=member,
                timeout=c.Infra.TIMEOUT_LONG,
            )
            if captured.failure:
                return r[bool].from_failure(captured)
            owner = captured.value.strip()
            if not owner:
                return r[bool].fail(
                    f"ERROR[upg] {member}: uv resolves no workspace owner",
                )
            if Path(owner).resolve() != member.resolve():
                return r[bool].fail(
                    f"ERROR[upg] {member}: uv resolves the member lock in {owner}",
                )
        return r[bool].ok(value=True)

    @classmethod
    def _locked(
        cls,
        project: Path,
        uv: Path,
        python: Path,
        request: p.Infra.UpgUvLocksRequest,
        runner: p.Cli.CommandRunner,
    ) -> p.Result[bool]:
        """Resolve one governed project's lock through native uv.

        Returns:
            Success when uv exits zero, or its own failure.

        """
        return runner.run(
            cls._arguments(project, uv, python, request),
            cwd=project,
            timeout=c.Infra.TIMEOUT_CI,
        ).map(lambda _: True)

    @classmethod
    def _arguments(
        cls,
        project: Path,
        uv: Path,
        python: Path,
        request: p.Infra.UpgUvLocksRequest,
    ) -> tuple[str, ...]:
        """Build one native ``uv lock`` invocation.

        Returns:
            The executable, the elected upgrade scope and the project target.

        """
        arguments = [str(uv), "lock", *cls._upgrade_arguments(request)]
        arguments.extend((
            "--project",
            str(project),
            "--python",
            str(python),
            "--no-python-downloads",
        ))
        return tuple(arguments)

    @staticmethod
    def _upgrade_arguments(request: p.Infra.UpgUvLocksRequest) -> tuple[str, ...]:
        """Name the distributions a lock may move.

        Returns:
            ``--upgrade-package`` per named distribution, else ``--upgrade``.

        """
        if not request.upgrade:
            return ()
        if not request.packages:
            return ("--upgrade",)
        return tuple(
            argument
            for name in request.packages
            for argument in ("--upgrade-package", name)
        )


__all__: list[str] = ["FlextInfraUvLockResolver"]
