"""Local checkout integration after native environment provisioning.

Copyright (c) 2026 Datacosmos. All rights reserved.
Author: Marlon Costa <marlon.costa@datacosmos.com.br>
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shlex
from collections.abc import Sequence
from pathlib import Path

from flext_infra import c, config, m, p, r, u


class FlextInfraWorkspaceSetupIntegration:
    """Authorize direnv and maintain only setup's Git hook sections."""

    @staticmethod
    def _ci_context(make: p.Infra.MakeSpec) -> bool:
        return (
            u.Infra.env_value(make.ci.variable) == make.ci.value
            or u.Infra.env_value(make.ci.remote_variable) == make.ci.remote_value
        )

    @classmethod
    def authorize_environments(cls, request: p.Infra.WorkspaceRequest) -> p.Result[int]:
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
        context = u.Infra.resolution_context(root)
        if context.failure:
            return r[int].from_failure(context)
        return cls.authorize_envrc(
            context.value.runtime_root,
            tuple(
                checkout / c.Infra.ENVRC_FILENAME
                for checkout in checkouts.value
                if (checkout / c.Infra.ENVRC_FILENAME).is_file()
            ),
        )

    @classmethod
    def authorize_envrc(
        cls, repository_root: Path, written_files: Sequence[Path]
    ) -> p.Result[int]:
        """Authorize only the selected projections through the managed direnv.

        Generation selects the files it published; setup selects its governed
        checkouts. Both operations share native resolution and error propagation.

        Returns:
            The number authorized, or the first original direnv failure.

        """
        if cls._ci_context(config.Infra.codegen.make):
            return r[int].ok(0)
        roots = tuple(
            dict.fromkeys(
                path.expanduser().resolve().parent
                for path in written_files
                if path.name == c.Infra.ENVRC_FILENAME
            )
        )
        if not roots:
            return r[int].ok(0)
        selected = u.Infra.managed_mise_binary(c.Infra.CLI_DIRENV, repository_root)
        if selected.failure:
            return r[int].from_failure(selected)
        for root in roots:
            authorized = u.Cli.run(
                (str(selected.value), "allow", str(root)),
                m.Cli.RunRequest(
                    output=c.Cli.ProcessOutputMode.INHERIT,
                    cwd=root,
                    timeout=c.Infra.TIMEOUT_SHORT,
                ),
            )
            if authorized.failure:
                return r[int].from_failure(authorized)
        return r[int].ok(len(roots))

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
        enabled = (
            (c.Infra.SETUP_PRE_COMMIT_STAGE, make.pre_commit),
            (c.Infra.SETUP_PRE_PUSH_STAGE, make.pre_push),
        )
        validator_roots = frozenset(
            checkout
            for checkout in checkouts.value
            if (checkout / c.Infra.GIT_HOOK_VALIDATOR_RELPATH).is_file()
            and os.access(checkout / c.Infra.GIT_HOOK_VALIDATOR_RELPATH, os.X_OK)
        )
        reader: Path | None = None
        if validator_roots:
            qualified = cls._hook_reader(root)
            if qualified.failure:
                return r[int].from_failure(qualified)
            reader = qualified.value
        changed = 0
        for checkout in checkouts.value:
            installed = cls._install_checkout(
                checkout, reader, enabled, available=checkout in validator_roots
            )
            if installed.failure:
                return r[int].from_failure(installed)
            changed += installed.value
        return r[int].ok(changed)

    @classmethod
    def publish_shell_activation(
        cls, request: p.Infra.WorkspaceRequest
    ) -> p.Result[int]:
        """Publish the shell fragment and its managed startup-file blocks.

        Every new bash gets the locked Mise and direnv on PATH and loads the
        checkout ``.envrc`` through direnv. Bytes outside each managed block
        are preserved and a repeated run changes nothing.

        Returns:
            The number of changed files, or the first original failure.

        """
        root = request.repository_root.expanduser().resolve()
        loaded = u.Infra.load_codegen_inputs(root)
        if loaded.failure:
            return r[int].from_failure(loaded)
        if cls._ci_context(loaded.value.spec.make):
            return r[int].ok(0)
        context = u.Infra.resolution_context(root)
        if context.failure:
            return r[int].from_failure(context)
        runtime = context.value.runtime_root
        direnv = u.Infra.managed_mise_binary(c.Infra.CLI_DIRENV, runtime)
        if direnv.failure:
            return r[int].from_failure(direnv)
        mise = u.Infra.managed_mise_self(runtime)
        if mise.failure:
            return r[int].from_failure(mise)
        config_home = u.Infra.env_value("XDG_CONFIG_HOME")
        fragment = (
            Path(config_home) if config_home else Path.home() / ".config"
        ) / c.Infra.SETUP_SHELL_FRAGMENT_RELPATH
        return cls._publish_shell(
            fragment, cls._shell_fragment(mise.value, direnv.value)
        )

    @classmethod
    def _publish_shell(cls, fragment: Path, content: bytes) -> p.Result[int]:
        lock = fragment.parent / c.Infra.SETUP_HOOK_LOCK_FILENAME
        block = cls._shell_block(fragment)
        try:
            fragment.parent.mkdir(parents=True, exist_ok=True)
            with u.Cli.file_changes_lock(lock):
                planned = cls._shell_changes(fragment, content, block)
                if planned.failure:
                    return r[int].from_failure(planned)
                published = u.Cli.publish_file_changes(planned.value, lock_path=lock)
        except (OSError, ValueError) as exc:
            return r[int].fail(f"setup: shell activation: {exc}", exception=exc)
        if published.failure:
            return r[int].from_failure(published)
        for path in published.value:
            u.info(f"setup: refreshed shell activation at {path}")
        return r[int].ok(len(published.value))

    @classmethod
    def _shell_changes(
        cls, fragment: Path, content: bytes, block: bytes
    ) -> p.Result[tuple[p.Cli.FileChange, ...]]:
        desired = {fragment: content} | {
            Path.home() / name: None for name in c.Infra.SETUP_SHELL_STARTUP_FILES
        }
        changes: list[p.Cli.FileChange] = []
        for path, whole in desired.items():
            before = u.Cli.atomic_read_binary_file_state(path, required=False)
            if before.failure:
                return r[tuple[p.Cli.FileChange, ...]].from_failure(before)
            wanted = (
                whole
                if whole is not None
                else cls._shell_with_block(before.value.content or b"", block)
            )
            if wanted != before.value.content:
                changes.append(
                    m.Cli.FileChange(
                        path=path,
                        before=before.value,
                        desired_content=wanted,
                        desired_mode=before.value.mode or c.Infra.SETUP_SHELL_MODE,
                    )
                )
        return r[tuple[p.Cli.FileChange, ...]].ok(tuple(changes))

    @staticmethod
    def _shell_fragment(mise: Path, direnv: Path) -> bytes:
        marker = c.Infra.SETUP_SHELL_MARKER
        directories = " ".join(shlex.quote(str(path.parent)) for path in (mise, direnv))
        # PATH is set before direnv so the checkout .envrc sees the locked tools
        # and again after it, because direnv restores the PATH it inherited
        # when it unloads a previous environment.
        path = (
            f"  for flext_dir in {directories}; do\n"
            '    case ":$PATH:" in\n'
            '      *":$flext_dir:"*) ;;\n'
            '      *) PATH="$flext_dir:$PATH" ;;\n'
            "    esac\n"
            "  done\n"
            "  export PATH\n"
            "  unset flext_dir\n"
        )
        quoted = shlex.quote(str(direnv))
        return (
            "# Generated by make setup (flext-infra); rerun make setup to refresh.\n"
            f'if [ -z "${{{marker}:-}}" ]; then\n'
            f"{path}"
            "  case $- in\n"
            f'    *i*) unset BASH_ENV; eval "$({quoted} hook bash)" ;;\n'
            f'    *) eval "$({marker}=1 {quoted} export bash)" ;;\n'
            "  esac\n"
            f"{path}"
            "fi\n"
        ).encode(c.DEFAULT_ENCODING)

    @staticmethod
    def _shell_block(fragment: Path) -> bytes:
        quoted = shlex.quote(str(fragment))
        return b"".join((
            c.Infra.SETUP_SHELL_BEGIN,
            b"\n",
            f"export BASH_ENV={quoted}\n".encode(c.DEFAULT_ENCODING),
            f"[ -r {quoted} ] && . {quoted}\n".encode(c.DEFAULT_ENCODING),
            c.Infra.SETUP_SHELL_END,
            b"\n",
        ))

    @staticmethod
    def _shell_with_block(existing: bytes, block: bytes) -> bytes:
        begin = existing.find(c.Infra.SETUP_SHELL_BEGIN)
        if begin < 0:
            separator = b"" if not existing or existing.endswith(b"\n") else b"\n"
            return existing + separator + block
        end = existing.find(c.Infra.SETUP_SHELL_END, begin)
        if end < 0:
            msg = "setup: unterminated managed shell activation block"
            raise ValueError(msg)
        end += len(c.Infra.SETUP_SHELL_END)
        if existing[end : end + 1] == b"\n":
            end += 1
        return existing[:begin] + block + existing[end:]

    @staticmethod
    def _hook_reader(root: Path) -> p.Result[Path]:
        """Qualify the pinned Mise reader the hooks record, after proving prek.

        Returns:
            The pinned Mise reader, or the first provisioning failure.

        """
        context = u.Infra.resolution_context(root)
        if context.failure:
            return r[Path].from_failure(context)
        runtime = context.value.runtime_root
        selected = u.Infra.managed_mise_binary(c.Infra.SETUP_PREK_TOOL, runtime)
        if selected.failure:
            return r[Path].from_failure(selected)
        if not os.access(selected.value, os.X_OK):
            return r[Path].fail(
                f"setup: Mise-resolved prek is not executable: {selected.value}"
            )
        return u.Infra.managed_mise_self(runtime)

    @staticmethod
    def _hooks_directory(checkout: Path) -> p.Result[Path]:
        """Ask Git for the directory it runs this checkout's hooks from.

        Returns:
            The absolute hooks directory, or the original Git failure.

        """
        located = u.Cli.run(
            (
                c.Infra.GIT,
                "-C",
                str(checkout),
                "rev-parse",
                "--path-format=absolute",
                "--git-path",
                "hooks",
            ),
            m.Cli.RunRequest(cwd=checkout, timeout=c.Infra.TIMEOUT_SHORT),
        ).map(lambda output: output.stdout.strip())
        if located.failure:
            return r[Path].from_failure(located)
        hooks = Path(located.value)
        if not hooks.is_absolute():
            return r[Path].fail(
                f"setup: Git returned a nonabsolute hooks directory: {hooks}"
            )
        return r[Path].ok(hooks)

    @classmethod
    def _install_checkout(
        cls,
        checkout: Path,
        reader: Path | None,
        stages: tuple[tuple[str, bool], ...],
        *,
        available: bool,
    ) -> p.Result[int]:
        located = cls._hooks_directory(checkout)
        if located.failure:
            return r[int].from_failure(located)
        hooks = located.value
        if c.Infra.BEADS_DIRNAME in hooks.parts:
            # Beads state belongs to the runtime that owns it: what already
            # sits there stays, and setup adds neither a hook nor its lock.
            u.info(f"setup: hooks skipped (beads-owned) checkout={checkout}")
            return r[int].ok(0)
        lock = hooks / c.Infra.SETUP_HOOK_LOCK_FILENAME
        changes: list[p.Cli.FileChange] = []
        try:
            with u.Cli.file_changes_lock(lock):
                for stage, enabled in stages:
                    planned = cls._hook_changes(
                        hooks / stage, reader, enabled=enabled and available
                    )
                    if planned.failure:
                        return r[int].from_failure(planned)
                    changes.extend(planned.value)
                published = u.Cli.publish_file_changes(changes, lock_path=lock)
        except (OSError, ValueError) as exc:
            return r[int].fail(f"setup: {checkout}: {exc}", exception=exc)
        if published.failure:
            return r[int].from_failure(published)
        outcome = r[int].ok(len(published.value))
        try:
            for path in published.value:
                u.info(
                    f"setup: refreshed hook integration at {path}",
                )
            if not available:
                u.info(
                    f"setup: hooks skipped (no validator) checkout={checkout}",
                )
        except (OSError, ValueError) as exc:
            outcome = r[int].fail(f"setup: {checkout}: {exc}", exception=exc)
        return outcome

    @classmethod
    def _hook_changes(
        cls, hook: Path, reader: Path | None, *, enabled: bool
    ) -> p.Result[tuple[p.Cli.FileChange, ...]]:
        before = u.Cli.atomic_read_binary_file_state(hook, required=False)
        if before.failure:
            return r[tuple[p.Cli.FileChange, ...]].from_failure(before)
        content = before.value.content
        managed = content is not None and c.Infra.SETUP_HOOK_MARKER in content
        desired = content
        mode = before.value.mode
        if enabled:
            if reader is None:
                return r[tuple[p.Cli.FileChange, ...]].fail(
                    f"setup: enabled hook has no provisioned Mise reader: {hook}"
                )
            desired = cls._hook_content(
                hook.name, reader, cls._foreign_content(content or b"")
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
                    msg = "setup: nested managed Git hook section"
                    raise ValueError(msg)
                inside = True
            elif line.startswith(c.Infra.SETUP_HOOK_END):
                if not inside:
                    msg = "setup: unmatched managed Git hook section end"
                    raise ValueError(msg)
                inside = False
            elif not inside:
                foreign.append(line)
        if inside:
            msg = "setup: unterminated managed Git hook section"
            raise ValueError(msg)
        remaining = b"".join(foreign)
        return b"" if c.Infra.SETUP_HOOK_MARKER in remaining else remaining

    @staticmethod
    def _hook_content(stage: str, reader: Path, foreign: bytes) -> bytes:
        # One hooks directory serves every worktree of a repository, so the
        # section names no runner: at hook time the pinned Mise reader selects
        # the prek that the invoking checkout's own mise.lock pins.
        validator = '"$flext_hook_root/' + c.Infra.GIT_HOOK_VALIDATOR_RELPATH + '"'
        quoted_stage = shlex.quote(stage)
        # Render the existing policy relative to the invoking checkout; /
        # supplies path suffixes here and never becomes a trusted runtime.
        scope = u.Infra.managed_mise_process_options(Path("/"))
        if scope.env is None:
            msg = "setup: managed Mise scope has no environment"
            raise ValueError(msg)
        assignments: list[str] = []
        for name, value in scope.env.items():
            if name == c.Infra.MISE_CEILING_PATHS:
                expression = '"$(dirname "$flext_hook_root")"'
            elif value.startswith(os.sep):
                expression = f'"$flext_hook_root"{shlex.quote(Path(value).as_posix())}'
            else:
                expression = shlex.quote(value)
            assignments.append(f"{name}={expression}")
        resolve = (
            'flext_hook_root="$(git rev-parse --show-toplevel)" || exit\n'
            'PREK="$(\n'
            f"unset {shlex.join(scope.remove_env_keys)} || exit\n"
            f"{' '.join(assignments)} {shlex.quote(reader.as_posix())} "
            f'-C "$flext_hook_root" which {c.Infra.SETUP_PREK_TOOL}\n'
            ')" || exit\n'
            "export PREK\n"
        )
        invocation = f'{validator} {quoted_stage} "$@"'
        pre_push = stage == c.Infra.SETUP_PRE_PUSH_STAGE
        if not foreign.strip():
            # Nothing follows the managed section: this shell becomes the
            # validator, which becomes the runner, so the prek process holding
            # the shared cache lock is the hook itself and cannot be orphaned.
            managed = f"{resolve}exec {invocation}\n"
        else:
            # Foreign sections run after the validator, so it cannot replace
            # this shell; forward termination to the runner and reap it.
            launch = (
                'flext_hook_stdin="$(cat)"\n'
                f"printf '%s\\n' \"$flext_hook_stdin\" | {invocation} &\n"
                if pre_push
                else f"{invocation} &\n"
            )
            replay = (
                'if [ -n "$flext_hook_stdin" ]; then\n'
                "exec <<FLEXT_PRE_PUSH_STDIN\n"
                "$flext_hook_stdin\n"
                "FLEXT_PRE_PUSH_STDIN\n"
                "else exec </dev/null; fi\n"
                if pre_push
                else ""
            )
            managed = (
                f"{resolve}"
                "flext_hook_child=\n"
                "flext_hook_stop=\n"
                "flext_hook_forward() {\n"
                '  if [ -n "$flext_hook_child" ]; then\n'
                '    kill -TERM "$flext_hook_child" 2>/dev/null || :\n'
                "  else\n"
                "    flext_hook_stop=1\n"
                "  fi\n"
                "}\n"
                "trap flext_hook_forward TERM INT HUP\n"
                f"{launch}"
                "flext_hook_child=$!\n"
                'if [ -n "$flext_hook_stop" ]; then '
                'kill -TERM "$flext_hook_child" 2>/dev/null || :; fi\n'
                'wait "$flext_hook_child"\n'
                "flext_hook_status=$?\n"
                "flext_hook_child=\n"
                "trap - TERM INT HUP\n"
                'if [ "$flext_hook_status" -ne 0 ]; then '
                'exit "$flext_hook_status"; fi\n'
                f"{replay}"
            )
        return b"".join((
            c.Infra.SETUP_HOOK_SHEBANG,
            c.Infra.SETUP_HOOK_BEGIN,
            b": ",
            c.Infra.SETUP_HOOK_MARKER,
            b"; rerun make setup to refresh.\n",
            managed.encode(c.DEFAULT_ENCODING),
            c.Infra.SETUP_HOOK_END,
            b"\n",
            foreign,
        ))


__all__: list[str] = ["FlextInfraWorkspaceSetupIntegration"]
