"""Base utilities for flext-infra project.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

from flext_cli import u

import flext_infra
from flext_infra import c
from flext_infra._utilities import FlextInfraUtilitiesExecutionBudget

if TYPE_CHECKING:
    from collections.abc import Sequence


if TYPE_CHECKING:
    from flext_infra import p, t

if os.name != "nt":
    import pwd


class FlextInfraUtilitiesBase(FlextInfraUtilitiesExecutionBudget):
    """Base utilities for flext-infra project.

    Provides primitive helpers used across all infra utility subclasses.
    Generic ``validate`` and ``deep`` methods use PEP 695 type parameters
    so callers can validate ANY shape with a single SSOT helper.
    """

    @staticmethod
    def configuration_pairs(
        entries: Sequence[tuple[str, t.JsonValue]],
    ) -> t.JsonDict:
        """Elect ordered pairs and isolate their mutable values from consumers.

        Returns:
            The last declared value per key, preserving nested array order.

        """
        return deepcopy(dict(entries))

    @staticmethod
    def env_lookup(name: str) -> str | None:
        """Return one raw environment value through the governed boundary.

        The only sanctioned escape hatch for keys that are dynamic by
        contract (caller-named CLI parameters, CI passthrough variables,
        subprocess environment merges). Static values must be typed
        ``settings.Infra.*`` fields instead; ambient ``os.environ`` reads
        elsewhere are banned by the ``ban-ambient-environ-read`` rule.

        Returns:
            One raw environment value through the governed boundary.

        """
        return flext_infra.FlextInfraSettings.env_lookup(name)

    @staticmethod
    def env_value(name: str, default: str = "") -> str:
        """Return one stripped dynamic environment value, or the stripped default.

        Only an unset variable falls back to ``default``; a set but blank value
        stays blank so callers can reject it explicitly.

        Returns:
            One stripped dynamic environment value, or the stripped default.

        """
        value = flext_infra.FlextInfraSettings.env_lookup(name)
        return default.strip() if value is None else value.strip()

    @staticmethod
    def selected_check_gates(
        make: p.Infra.MakeSpec,
        gate_set: c.Infra.CheckGateSet,
        *,
        phase: c.Infra.CheckPhase = c.Infra.CheckPhase.COMPLETE,
    ) -> tuple[str, ...]:
        """Resolve one gate inventory from the typed Make spec at runtime.

        The primary phase selects only prerequisite gates. For complete checks,
        the CI token selects the partition: its declared CI value runs
        the CI partition, its declared pre-commit value the commit-stage
        gates, its declared local value the local partition, and any other
        value the complete default set.

        Returns:
            The registered gate ids of the requested inventory.

        """
        if phase == c.Infra.CheckPhase.PRIMARY:
            return make.check_prerequisite_gates
        match gate_set:
            case c.Infra.CheckGateSet.FIX:
                return make.check_gates_fixable
            case c.Infra.CheckGateSet.FMT:
                return make.fmt_gates
            case c.Infra.CheckGateSet.UPG:
                return c.Infra.UPG_REPAIR_GATE_IDS
            case c.Infra.CheckGateSet.CHECK:
                partitions = {
                    make.ci.value: make.check_gates_ci,
                    make.ci.pre_commit_value: make.pre_commit_check_gates,
                    make.ci.local_value: make.check_gates_local,
                }
                return partitions.get(
                    FlextInfraUtilitiesBase.env_value(make.ci.variable),
                    make.check_gates_default,
                )

    @staticmethod
    def resolve_repository_root_or_cwd(
        repository_root: t.Infra.Path | None = None,
    ) -> t.Infra.Path:
        """Resolve the root a verb operates on from its invocation point.

        Scope follows where the verb is invoked: run it at the workspace and it
        works on the whole active workspace; run it inside a project and it
        works on that project alone. The checkout is therefore the root, and a
        member is never escalated to its enclosing superproject.

        Escalating inverted that rule. A verb invoked inside one member
        resolved every relative path against the superproject shared by all
        sibling worktrees, so project-local inputs were resolved in the wrong
        checkout and `.reports/tests/latest.txt` was written to the shared root,
        where each project's run overwrote the previous one's evidence.

        Returns:
            The resulting ``Path``.

        """
        return flext_infra.m.Infra.CommandContext.model_validate(
            {"repository_root": repository_root} if repository_root is not None else {},
        ).repository_root

    @staticmethod
    def real_account_home() -> Path:
        """Return the real account home directory, never the ambient ``HOME``.

        A workspace contract target written as ``${HOME}/...`` describes machine
        state, so it probes the account's own home directory: check pipelines run
        under redirected homes where the referenced files legitimately live only
        in the real account. On Windows the process home is authoritative.

        Returns:
            The real account home directory, never the ambient ``HOME``.

        """
        return (
            Path.home() if os.name == "nt" else Path(pwd.getpwuid(os.getuid()).pw_dir)
        )

    @staticmethod
    def normalize_optional_path(value: t.Cli.TextPath | None) -> t.Infra.Path | None:
        """Resolve one optional path-like value when present.

        Returns:
            The resulting ``Path | None``.

        """
        return flext_infra.m.Infra.CommandContext.model_validate({
            "report_path": value
        }).report_path

    @staticmethod
    def normalize_cli_values(*values: str | None) -> Sequence[str]:
        """Normalize comma-separated or whitespace-separated CLI selectors.

        Returns:
            The resulting ``Sequence[str]``.

        """
        normalized = flext_infra.m.Infra.CommandContext.model_validate(
            {"project_filter": tuple(value for value in values if value is not None)},
        ).project_filter
        return tuple(normalized.split(",")) if normalized else ()

    @staticmethod
    def normalize_sequence_values(values: Sequence[str] | None) -> Sequence[str] | None:
        """Normalize repeated CLI sequence fields into a compact selector list.

        Returns:
            The resulting ``Sequence[str] | None``.

        """
        names = FlextInfraUtilitiesBase.normalize_cli_values(*(values or ()))
        return names or None

    @staticmethod
    def path_depth(path: Path) -> int:
        """Return the number of components in a path.

        Returns:
            The number of components in a path.

        """
        return len(path.parts)

    @staticmethod
    def path_depth_then_text(path: Path) -> tuple[int, str]:
        """Order paths by depth and then their stable POSIX representation.

        Returns:
            The resulting ``tuple[int, str]``.

        """
        return FlextInfraUtilitiesBase.path_depth(path), path.as_posix()

    @staticmethod
    def first_merge_conflict_marker(content: str) -> str | None:
        """Return the first Git merge-control line in rendered content.

        Returns:
            The first Git merge-control line in rendered content.

        """
        return next(
            (
                line
                for line in content.splitlines()
                if FlextInfraUtilitiesBase.merge_conflict_control(line) is not None
            ),
            None,
        )

    # Pre-computed merge-conflict token sets for O(1) dispatch (avoids
    # repeated isinstance/encode calls in the 1M+ hot path).
    _MERGE_CONFLICT_SEPARATOR_BYTES = frozenset(
        token.encode(c.Infra.MERGE_CONFLICT_ENCODING)
        for kind, token in c.Infra.MERGE_CONFLICT_CONTROLS
        if kind == c.Infra.MergeConflictControl.SEPARATOR
    )
    _MERGE_CONFLICT_SEPARATOR_STR = frozenset(
        token
        for kind, token in c.Infra.MERGE_CONFLICT_CONTROLS
        if kind == c.Infra.MergeConflictControl.SEPARATOR
    )
    _MERGE_CONFLICT_PREFIX_BYTES: ClassVar[
        tuple[tuple[bytes, c.Infra.MergeConflictControl], ...]
    ] = tuple(
        (
            token.encode(c.Infra.MERGE_CONFLICT_ENCODING),
            kind,
        )
        for kind, token in c.Infra.MERGE_CONFLICT_CONTROLS
        if kind != c.Infra.MergeConflictControl.SEPARATOR
    )
    _MERGE_CONFLICT_PREFIX_STR: ClassVar[
        tuple[tuple[str, c.Infra.MergeConflictControl], ...]
    ] = tuple(
        (token, kind)
        for kind, token in c.Infra.MERGE_CONFLICT_CONTROLS
        if kind != c.Infra.MergeConflictControl.SEPARATOR
    )

    @classmethod
    def merge_conflict_control(
        cls,
        line: str | bytes,
    ) -> c.Infra.MergeConflictControl | None:
        """Classify one Git merge-control line from the protocol SSOT.

        Returns:
            The matching typed Git control, or ``None``.

        """
        if isinstance(line, bytes):
            stripped = line.rstrip(
                c.Infra.MERGE_CONFLICT_LINE_TERMINATORS.encode(
                    c.Infra.MERGE_CONFLICT_ENCODING,
                )
            )
            if stripped in FlextInfraUtilitiesBase._MERGE_CONFLICT_SEPARATOR_BYTES:
                return c.Infra.MergeConflictControl.SEPARATOR
            for token, kind in FlextInfraUtilitiesBase._MERGE_CONFLICT_PREFIX_BYTES:
                if line.startswith(token):
                    return kind
            return None
        stripped = line.rstrip(c.Infra.MERGE_CONFLICT_LINE_TERMINATORS)
        if stripped in FlextInfraUtilitiesBase._MERGE_CONFLICT_SEPARATOR_STR:
            return c.Infra.MergeConflictControl.SEPARATOR
        for token, kind in FlextInfraUtilitiesBase._MERGE_CONFLICT_PREFIX_STR:
            if line.startswith(token):
                return kind
        return None

    @staticmethod
    def ast_grep_rule_contract(
        rule_path: Path,
    ) -> tuple[frozenset[str], frozenset[str]]:
        """Return every document ID and the subset carrying an automatic fix.

        Returns:
            Every document ID and the subset carrying an automatic fix.

        Raises:
            ValueError: If ast-grep rule file contains no rule documents; or if ast-grep
                rule document missing required id; or if duplicate ast-grep rule id.

        """
        rule_ids: set[str] = set()
        fixable_ids: set[str] = set()
        for raw_document in rule_path.read_text(encoding=c.DEFAULT_ENCODING).split(
            "\n---",
        ):
            if not any(
                line.strip() and not line.lstrip().startswith("#")
                for line in raw_document.splitlines()
            ):
                continue
            parsed = u.Cli.yaml_parse(raw_document).unwrap()
            rule_id = parsed.get("id")
            if not isinstance(rule_id, str) or not rule_id:
                msg = f"ast-grep rule document missing required id: {rule_path}"
                raise ValueError(msg)
            if rule_id in rule_ids:
                msg = f"duplicate ast-grep rule id {rule_id!r}: {rule_path}"
                raise ValueError(msg)
            rule_ids.add(rule_id)
            if "fix" in parsed:
                fixable_ids.add(rule_id)
        if not rule_ids:
            msg = f"ast-grep rule file contains no rule documents: {rule_path}"
            raise ValueError(msg)
        return frozenset(rule_ids), frozenset(fixable_ids)

    @staticmethod
    def process_exit_result(outcome: p.Cli.ProcessOutcome) -> p.Result[int]:
        """Map a finished child process to success or its structured exit failure.

        A timeout or a forwarded signal fails even when the raw status is zero;
        the failure carries the exact status and its classification.

        Returns:
            Success for a clean exit, otherwise the ``ProcessExit`` failure.

        """
        status, classification = outcome.raw_return_code, "failure"
        if outcome.timed_out:
            status, classification = c.Infra.PROCESS_TIMEOUT_EXIT_CODE, "timeout"
        elif status < 0:
            status, classification = (
                c.Infra.PROCESS_SIGNAL_EXIT_OFFSET - status,
                "signal",
            )
        elif outcome.forwarded_signal is not None:
            status, classification = (
                c.Infra.PROCESS_SIGNAL_EXIT_OFFSET + outcome.forwarded_signal,
                "signal",
            )
        if status:
            return flext_infra.r[int].fail(
                f"Process exited with code {status}",
                error_code=c.Infra.PROCESS_EXIT_ERROR_CODE,
                error_data=flext_infra.m.Infra.ProcessExit(
                    exit_code=status, classification=classification
                ).model_dump(),
            )
        return flext_infra.r[int].ok(0)

    @staticmethod
    def classify_process_exit(exit_code: int) -> str:
        """Classify a nonzero process status as timeout, signal, or failure.

        Returns:
            The resulting ``str``.

        """
        if exit_code == c.Infra.PROCESS_TIMEOUT_EXIT_CODE:
            return "timeout"
        if exit_code < 0:
            return f"signal={-exit_code}"
        if exit_code >= c.Infra.PROCESS_SIGNAL_EXIT_OFFSET:
            return f"signal={exit_code - c.Infra.PROCESS_SIGNAL_EXIT_OFFSET}"
        return "failure"

    @staticmethod
    def result_routes(
        rows: Sequence[
            tuple[
                str,
                str,
                t.ModelClass[t.Cli.ModelLike],
                p.Cli.ResultRouteHandler,
                str | None,
            ]
        ],
    ) -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Build a declarative CLI route table from its data rows.

        Each row is ``(name, help_text, model_cls, handler, success_message)``;
        a ``None`` success message leaves the handler's result as the output.

        Returns:
            The routes in row order.

        """
        return tuple(
            flext_infra.m.Cli.ResultCommandRoute(
                name=name,
                help_text=help_text,
                model_cls=model_cls,
                handler=handler,
                success_message=success_message,
            )
            for name, help_text, model_cls, handler, success_message in rows
        )


__all__: list[str] = ["FlextInfraUtilitiesBase"]
