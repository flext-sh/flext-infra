"""Canonical Git responsibility mixin for ``u.Infra``.

Filesystem-only worktree facts: registered worktrees come straight from
``.git/worktrees/<entry>/gitdir`` with no Git subprocess, staleness is the
bounded newest mtime, and the layout/dependency vocabulary arrives as typed
policy. Retirement is never executed here: a stale worktree only yields
``contents-remove`` plans for its rebuildable dependency directories.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import p, t
from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeMeasure

if TYPE_CHECKING:
    from typing import Literal


class FlextInfraUtilitiesGitWorktreeFacts(
    FlextInfraUtilitiesGitWorktreeMeasure,
):
    """Own FS-only worktree facts discovery and stale-deps planning."""

    @classmethod
    def git_registered_worktrees_fs(
        cls,
        repository_root: Path,
    ) -> tuple[tuple[Path, str], ...]:
        """Resolve registered worktrees from ``.git/worktrees`` without Git.

        The ``gitdir`` pointer names the worktree's own ``.git`` file, so the
        worktree root is its parent. Branch text comes from the registry HEAD;
        detached entries yield an empty branch. Broken or unreadable entries
        are report cells, not failures, skipped silently in stable sorted
        order.

        Returns:
            The resulting ``tuple[tuple[Path, str], ...]``.

        """
        registry = (
            repository_root.expanduser()
            / flext_infra.c.Infra.GIT_DIR
            / flext_infra.c.Infra.GIT_WORKTREES_DIRNAME
        )
        if not registry.is_dir():
            return ()
        resolved: list[tuple[Path, str]] = []
        for entry in sorted(registry.iterdir()):
            pointer = cls._worktree_gitdir_pointer(entry)
            if pointer is None:
                continue
            worktree_root = pointer.parent
            if not worktree_root.is_dir():
                continue
            resolved.append((worktree_root, cls._worktree_registry_branch(entry)))
        return tuple(resolved)

    @classmethod
    def collect_worktree_facts(
        cls,
        query: p.Infra.WorktreeFactsQuery,
    ) -> tuple[tuple[p.Infra.WorktreeFact, ...], tuple[p.Infra.PruneAction, ...]]:
        """Measure every registered worktree and plan stale-deps pruning.

        Correlation is optional and degrades to empty. A stale worktree is
        flagged ``retire_candidate`` and each non-symlinked deps directory
        becomes one ``contents-remove`` action owned by ``worktrees``.
        Nothing is executed here.

        Returns:
            The resulting ``tuple[tuple[p.Infra.WorktreeFact, ...],
                tuple[p.Infra.PruneAction, ...]]``.

        """
        facts: list[p.Infra.WorktreeFact] = []
        actions: list[p.Infra.PruneAction] = []
        seen: set[Path] = set()
        for repo_root in sorted(query.repo_roots, key=lambda path: path.as_posix()):
            for worktree_root, branch in cls.git_registered_worktrees_fs(repo_root):
                if worktree_root in seen:
                    continue
                seen.add(worktree_root)
                facts.append(
                    cls._worktree_fact(
                        flext_infra.m.Infra.WorktreeCandidate(
                            path=worktree_root,
                            repo=repo_root,
                            branch=branch,
                        ),
                        query,
                        actions,
                    ),
                )
        return tuple(facts), tuple(actions)

    @classmethod
    def worktrees_report(
        cls,
        query: p.Infra.WorktreeFactsQuery,
        *,
        mode: str = "manual",
        apply: bool = False,
    ) -> p.Infra.WorktreesReport:
        """Assemble the facts report and its plan-only stale-deps actions.

        Returns:
            The resulting ``m.Infra.WorktreesReport``.

        """
        facts, actions = cls.collect_worktree_facts(query)
        return flext_infra.m.Infra.WorktreesReport.model_validate({
            "facts": (facts),
            "plan": (
                flext_infra.m.Infra.PrunePlan.model_validate({
                    "generated_at": (datetime.fromtimestamp(query.now, tz=UTC)),
                    "mode": (mode),
                    "apply": (apply),
                    "actions": (actions),
                    "total_reclaim_bytes": (
                        sum(action.reclaim_bytes for action in actions)
                    ),
                })
            ),
        })

    @classmethod
    def _worktree_fact(
        cls,
        candidate: p.Infra.WorktreeCandidate,
        query: p.Infra.WorktreeFactsQuery,
        actions: list[p.Infra.PruneAction],
    ) -> p.Infra.WorktreeFact:
        """Build one fact and append its planned stale-deps actions.

        Returns:
            The resulting ``m.Infra.WorktreeFact``.

        """
        worktree_root = candidate.path
        total_bytes, newest_mtime, exact = cls._worktree_measure(worktree_root)
        deps: list[tuple[Path, int]] = []
        for deps_dir in query.policy.deps_dirs:
            deps_path = worktree_root / deps_dir
            if deps_path.is_dir() and not deps_path.is_symlink():
                deps.append((deps_path, cls._worktree_measure(deps_path)[0]))
        stale_days = max(
            0.0, (query.now - newest_mtime) / flext_infra.c.Infra.SECONDS_PER_DAY
        )
        stale = stale_days > query.activity_window_days
        fact = flext_infra.m.Infra.WorktreeFact(
            name=worktree_root.name,
            path=worktree_root,
            repo=candidate.repo,
            kind=cls._worktree_kind(worktree_root, query.policy),
            bytes=total_bytes,
            deps_bytes=sum(size for _path, size in deps),
            stale_days=stale_days,
            exact=exact,
            retire_candidate=stale,
        )
        correlated = cls._worktree_correlate(fact, candidate, query)
        if stale:
            for deps_path, size in deps:
                actions.append(
                    flext_infra.m.Infra.PruneAction(
                        kind="contents-remove",
                        path=deps_path,
                        reason=(
                            f"STO-WT-STALE-DEPS: {worktree_root.name} idle "
                            f"{stale_days:.1f}d > {query.activity_window_days}d"
                        ),
                        owner="worktrees",
                        reclaim_bytes=size,
                    ),
                )
        return correlated

    @staticmethod
    def _worktree_gitdir_pointer(entry: Path) -> Path | None:
        """Read one registry ``gitdir`` pointer.

        ``None`` means the registry entry carries no pointer file, which Git
        itself treats as a prunable entry; any read error escapes.

        Returns:
            The resulting ``Path | None``.

        """
        pointer = entry / "gitdir"
        if not pointer.is_file():
            return None
        text = pointer.read_text(encoding=flext_infra.c.DEFAULT_ENCODING).strip()
        return Path(text) if text else None

    @staticmethod
    def _worktree_registry_branch(entry: Path) -> str:
        """Read the checked-out branch from a registry HEAD (empty when detached).

        Returns:
            The resulting ``str``.

        """
        head = (
            (entry / "HEAD").read_text(encoding=flext_infra.c.DEFAULT_ENCODING).strip()
        )
        prefix = f"ref: {flext_infra.c.Infra.GIT_REFS_HEADS}"
        return head.removeprefix(prefix) if head.startswith(prefix) else ""

    @staticmethod
    def _worktree_kind(
        worktree_root: Path,
        policy: p.Infra.WorktreeFactsPolicy,
    ) -> Literal["sibling", "tool_internal"]:
        """Classify a worktree as tool-internal or sibling from policy patterns.

        Returns:
            The resulting ``Literal['sibling', 'tool_internal']``.

        """
        text = f"{worktree_root}/"
        internal = any(
            str(worktree_root).endswith(pattern) or f"/{pattern}/" in text
            for pattern in policy.tool_internal
        )
        return "tool_internal" if internal else "sibling"

    @classmethod
    def _worktree_bead_index(
        cls,
        rows: tuple[t.JsonMapping, ...],
    ) -> Mapping[str, Mapping[str, t.JsonMapping]]:
        """Index optional bead rows by work dir and branch for correlation.

        Returns:
            The resulting ``Mapping[str, Mapping[str, t.JsonMapping]]``.

        """
        by_dir: MutableMapping[str, t.JsonMapping] = {}
        by_branch: MutableMapping[str, t.JsonMapping] = {}
        for row in rows:
            metadata = row.get("metadata")
            if not isinstance(metadata, Mapping):
                continue
            work_dir = str(
                metadata.get("gc.work_dir") or metadata.get("work_dir") or "",
            )
            if work_dir:
                by_dir.setdefault(work_dir, row)
            branch = str(metadata.get("branch") or metadata.get("gc.work_branch") or "")
            if branch:
                by_branch.setdefault(branch, row)
        return {"by_dir": by_dir, "by_branch": by_branch}

    @classmethod
    def _worktree_correlate(
        cls,
        fact: p.Infra.WorktreeFact,
        candidate: p.Infra.WorktreeCandidate,
        query: p.Infra.WorktreeFactsQuery,
    ) -> p.Infra.WorktreeFact:
        """Attach optional bead/PR/actor evidence to one fact.

        Returns:
            The resulting ``m.Infra.WorktreeFact``.

        """
        index = cls._worktree_bead_index(query.bead_rows)
        row = (
            index.get("by_branch", {}).get(candidate.branch)
            if candidate.branch
            else None
        )
        if row is None:
            row = index.get("by_dir", {}).get(str(fact.path))
        if row is None and candidate.branch.startswith("polecat/"):
            row = {"id": candidate.branch.removeprefix("polecat/")}
        evidence = (query.actor_evidence or {}).get(str(fact.path), ("", ""))
        pr = row.get("pr_number") if row else None
        return fact.model_copy(
            update={
                "branch": candidate.branch,
                "bead": str(row.get("id", "")) if row else "",
                "pr_number": pr if isinstance(pr, int) else None,
                "actor": evidence[0],
                "session_id": evidence[1],
            },
        )


__all__: list[str] = ["FlextInfraUtilitiesGitWorktreeFacts"]
