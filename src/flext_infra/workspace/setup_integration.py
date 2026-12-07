"""Local checkout integration after native environment provisioning.

Copyright (c) 2026 Datacosmos. All rights reserved.
Author: Marlon Costa <marlon.costa@datacosmos.com.br>
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shlex
from pathlib import Path

from flext_infra import c, m, p, r, u
from flext_infra.workspace import FlextInfraWorkspaceDetector


class FlextInfraWorkspaceSetupIntegration:
    """Authorize direnv and maintain only setup's Git hook sections."""

    @staticmethod
    def _ci_context(make: p.Infra.MakeSpec) -> bool:
        return (
            u.Infra.env_value(make.ci.variable) == make.ci.value
            or u.Infra.env_value(make.ci.remote_variable) == make.ci.remote_value
        )

    @classmethod
    def authorize_environments(
        cls, request: p.Infra.WorkspaceRequest
    ) -> p.Result[int]:
        """Authorize each declared checkout's existing environment projection.

        Returns:
            The number authorized, or the original discovery or direnv failure.

        """
        root = request.repository_root.expanduser().resolve()
        loaded = u.Infra.load_codegen_inputs(root)
        if loaded.failure:
            return r[int].from_failure(loaded)
        if cls._ci_context(loaded.value.spec.make):
            return r[int].ok(0)
        checkouts = u.Infra.governed_checkout_roots(root)
        if checkouts.failure:
            return r[int].from_failure(checkouts)
        context = FlextInfraWorkspaceDetector.resolution_context(root)
        if context.failure:
            return r[int].from_failure(context)
        selected = u.Infra.managed_mise_binary(
            c.Infra.SETUP_DIRENV_TOOL, context.value.runtime_root
        )
        if selected.failure:
            return r[int].from_failure(selected)
        count = 0
        for checkout in checkouts.value:
            if not (checkout / c.Infra.SETUP_ENVRC_FILENAME).is_file():
                continue
            authorized = u.Cli.run_live(
                (str(selected.value), "allow", str(checkout)),
                cwd=checkout,
                timeout=c.Infra.TIMEOUT_SHORT,
            )
            if authorized.failure:
                return r[int].from_failure(authorized)
            count += 1
        return r[int].ok(count)

    @classmethod
    def install_hooks(cls, request: p.Infra.WorkspaceRequest) -> p.Result[int]:
        """Install or retire setup's stages in every effective Git hooks directory.

        Foreign sections retain their bytes. Each generated section discovers
        its invoking worktree at hook runtime, and pre-push restores Git's stdin
        for the sections that follow it.

        Returns:
            The number of changed hook files, or the first original failure.

        """
        root = request.repository_root.expanduser().resolve()
        loaded = u.Infra.load_codegen_inputs(root)
        if loaded.failure:
            return r[int].from_failure(loaded)
        make = loaded.value.spec.make
        if cls._ci_context(make):
            return r[int].ok(0)
        checkouts = u.Infra.governed_checkout_roots(root)
        if checkouts.failure:
            return r[int].from_failure(checkouts)
        context = FlextInfraWorkspaceDetector.resolution_context(root)
        if context.failure:
            return r[int].from_failure(context)
        selected = cls._prek(context.value.runtime_root)
        if selected.failure:
            return r[int].from_failure(selected)
        enabled = (
            (c.Infra.SETUP_PRE_COMMIT_STAGE, make.pre_commit),
            (c.Infra.SETUP_PRE_PUSH_STAGE, make.pre_push),
        )
        changed = 0
        for checkout in checkouts.value:
            installed = cls._install_checkout(checkout, selected.value, enabled)
            if installed.failure:
                return r[int].from_failure(installed)
            changed += installed.value
        return r[int].ok(changed)

    @staticmethod
    def _prek(runtime_root: Path) -> p.Result[Path]:
        """Resolve prek inside the declared Mise environment.

        Returns:
            The provisioned native executable or its original resolution failure.

        """
        selected = u.Infra.managed_mise_self(runtime_root)
        if selected.failure:
            return r[Path].from_failure(selected)
        located = u.Cli.run(
            (
                str(selected.value),
                "-C",
                str(runtime_root),
                "exec",
                "--",
                "which",
                c.Infra.SETUP_PREK_TOOL,
            ),
            cwd=runtime_root,
            timeout=c.Infra.TIMEOUT_SHORT,
            options=u.Infra.managed_mise_process_options(runtime_root),
        )
        if located.failure:
            return r[Path].from_failure(located)
        process = located.value
        if process.stderr.strip():
            return r[Path].fail(process.stderr or process.stdout)
        binary = Path(process.stdout.strip())
        if (
            not binary.is_absolute()
            or not binary.is_file()
            or not os.access(binary, os.X_OK)
        ):
            return r[Path].fail(
                f"setup: Mise-resolved prek is not executable: {binary}"
            )
        return r[Path].ok(binary.resolve(strict=True))

    @classmethod
    def _install_checkout(
        cls,
        checkout: Path,
        prek: Path,
        stages: tuple[tuple[str, bool], ...],
    ) -> p.Result[int]:
        located = u.Cli.capture(
            (
                c.Infra.GIT,
                "-C",
                str(checkout),
                "rev-parse",
                "--path-format=absolute",
                "--git-path",
                "hooks",
            ),
            cwd=checkout,
            timeout=c.Infra.TIMEOUT_SHORT,
        )
        if located.failure:
            return r[int].from_failure(located)
        hooks = Path(located.value)
        if not hooks.is_absolute():
            return r[int].fail(
                f"setup: Git returned a nonabsolute hooks directory: {hooks}"
            )
        lock = hooks / c.Infra.SETUP_HOOK_LOCK_FILENAME
        validator = checkout / c.Infra.SETUP_HOOK_VALIDATOR
        available = validator.is_file() and os.access(validator, os.X_OK)
        try:
            with u.Cli.file_changes_lock(lock):
                changes: list[p.Cli.FileChange] = []
                for stage, enabled in stages:
                    planned = cls._hook_changes(
                        hooks / stage, prek, enabled=enabled and available
                    )
                    if planned.failure:
                        return r[int].from_failure(planned)
                    changes.extend(planned.value)
                published = u.Cli.publish_file_changes(changes, lock_path=lock)
        except (OSError, ValueError) as exc:
            return r[int].fail(f"setup: {checkout}: {exc}", exception=exc)
        if published.failure:
            return r[int].from_failure(published)
        for path in published.value:
            u.Cli.emit_raw(f"setup: refreshed hook integration at {path}\n")
        if not available:
            u.Cli.emit_raw(f"setup: hooks skipped (no validator) checkout={checkout}\n")
        return r[int].ok(len(published.value))

    @classmethod
    def _hook_changes(
        cls, hook: Path, prek: Path, *, enabled: bool
    ) -> p.Result[tuple[p.Cli.FileChange, ...]]:
        before = u.Cli.atomic_read_binary_file_state(hook, required=False)
        if before.failure:
            return r[tuple[p.Cli.FileChange, ...]].from_failure(before)
        content = before.value.content
        managed = content is not None and c.Infra.SETUP_HOOK_MARKER in content
        desired = content
        mode = before.value.mode
        if enabled:
            desired = cls._hook_content(
                hook.name, prek, cls._foreign_content(content or b"")
            )
            mode = c.Infra.SETUP_HOOK_MODE
        elif managed:
            foreign = cls._foreign_content(content or b"")
            desired = c.Infra.SETUP_HOOK_SHEBANG + foreign if foreign.strip() else None
            mode = c.Infra.SETUP_HOOK_MODE if desired is not None else None
        changes: list[p.Cli.FileChange] = [
            m.Cli.FileChange(
                path=hook,
                before=before.value,
                desired_content=desired,
                desired_mode=mode,
            )
        ]
        backup = u.Cli.atomic_read_binary_file_state(
            hook.with_name(f"{hook.name}.backup"), required=False
        )
        if backup.failure:
            return r[tuple[p.Cli.FileChange, ...]].from_failure(backup)
        if (
            backup.value.content is not None
            and c.Infra.SETUP_HOOK_MARKER in backup.value.content
        ):
            changes.append(
                m.Cli.FileChange(
                    path=backup.value.path,
                    before=backup.value,
                    desired_content=None,
                    desired_mode=None,
                )
            )
        return r[tuple[p.Cli.FileChange, ...]].ok(tuple(changes))

    @staticmethod
    def _foreign_content(content: bytes) -> bytes:
        lines = content.splitlines(keepends=True)
        if lines and lines[0].startswith(b"#!"):
            lines = lines[1:]
        foreign: list[bytes] = []
        inside = False
        for line in lines:
            if line.startswith(c.Infra.SETUP_HOOK_BEGIN):
                if inside:
                    raise ValueError("setup: nested managed Git hook section")
                inside = True
            elif line.startswith(c.Infra.SETUP_HOOK_END):
                if not inside:
                    raise ValueError("setup: unmatched managed Git hook section end")
                inside = False
            elif not inside:
                foreign.append(line)
        if inside:
            raise ValueError("setup: unterminated managed Git hook section")
        remaining = b"".join(foreign)
        return b"" if c.Infra.SETUP_HOOK_MARKER in remaining else remaining

    @staticmethod
    def _hook_content(stage: str, prek: Path, foreign: bytes) -> bytes:
        runner = shlex.quote(prek.as_posix())
        validator = f'"$(git rev-parse --show-toplevel)/{c.Infra.SETUP_HOOK_VALIDATOR}"'
        invocation = f'PREK={runner} {validator} {shlex.quote(stage)} "$@" || exit $?'
        if stage == c.Infra.SETUP_PRE_PUSH_STAGE:
            invocation = (
                'flext_hook_stdin="$(cat)"\n'
                f'printf \'%s\\n\' "$flext_hook_stdin" | {invocation}\n'
                'if [ -n "$flext_hook_stdin" ]; then\n'
                'exec <<FLEXT_PRE_PUSH_STDIN\n'
                '$flext_hook_stdin\n'
                'FLEXT_PRE_PUSH_STDIN\n'
                'else exec </dev/null; fi'
            )
        return b"".join((
            c.Infra.SETUP_HOOK_SHEBANG,
            c.Infra.SETUP_HOOK_BEGIN,
            b": ",
            c.Infra.SETUP_HOOK_MARKER,
            b"; rerun make setup to refresh.\n",
            invocation.encode(c.DEFAULT_ENCODING),
            b"\n",
            c.Infra.SETUP_HOOK_END,
            b"\n",
            foreign,
        ))


__all__: list[str] = ["FlextInfraWorkspaceSetupIntegration"]
