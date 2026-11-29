"""One campaign for declared candidate recovery projections.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from flext_infra import m, p, r, u


class FlextInfraCandidateBootstrapService:
    """Plan every declared target before one shared publication."""

    def __init__(
        self, planner_factory: Callable[[Path], p.Infra.CandidateBootstrapPlanner]
    ) -> None:
        """Wire a fresh planner for each target and verification pass."""
        self._planner_factory = planner_factory

    def execute(
        self,
        source_root: Path,
        workspace: p.Infra.WorkspaceSpec,
        command: p.Infra.CandidateBootstrapCommand,
    ) -> p.Result[bool]:
        """Publish a fixed point for the entire typed target declaration.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        targets = workspace.candidate_bootstrap_targets
        if not targets:
            return r[bool].fail("candidate bootstrap targets are not declared")
        roots = self._resolved_roots(source_root, targets)
        if roots.failure:
            return r[bool].from_failure(roots)
        if command.apply_changes and not (command.dry_run or command.check_only):
            planned = self.plan_candidates(roots.value, targets)
            if planned.failure:
                return r[bool].from_failure(planned)
            published = u.Infra.publish_codegen_plans(source_root, planned.value)
            if published.failure:
                return r[bool].from_failure(published)
        return self._verify(roots.value, targets)

    @staticmethod
    def _resolved_roots(
        source_root: Path,
        targets: tuple[p.Infra.CandidateBootstrapTargetSpec, ...],
    ) -> p.Result[tuple[Path, ...]]:
        """Resolve each declared target to its exact elected worktree root.

        Args:
            source_root: The repository root anchoring declared target paths.
            targets: The declared candidate bootstrap targets.

        Returns:
            The elected worktree roots in target order, or the first
            resolution failure.

        """
        result_type = r[tuple[Path, ...]]
        elected: list[Path] = []
        for target in targets:
            identity = u.Infra.exact_worktree_root(
                (source_root / target.path).resolve(strict=True),
            )
            if identity.failure:
                return result_type.from_failure(identity)
            elected.append(identity.value.repo_root)
        if len(set(elected)) != len(elected):
            return result_type.fail(
                "candidate bootstrap targets resolve to duplicate worktrees",
            )
        return result_type.ok(tuple(elected))

    def plan_candidates(
        self,
        roots: Sequence[Path],
        targets: tuple[p.Infra.CandidateBootstrapTargetSpec, ...],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Compose the file plans of every declared target.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.CodegenFilePlan, ...]]``.

        """
        result_type = r[tuple[p.Infra.CodegenFilePlan, ...]]
        files: list[p.Infra.CodegenFilePlan] = []
        for root, target in zip(roots, targets, strict=True):
            planned = self._planned_target(root, target)
            if planned.failure:
                return result_type.from_failure(planned)
            files.extend(planned.value)
        return result_type.ok(tuple(files))

    def _planned_target(
        self,
        root: Path,
        target: p.Infra.CandidateBootstrapTargetSpec,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan one target under its surface contract and prove destinations.

        Args:
            root: The elected worktree root of the target.
            target: The declared candidate bootstrap target being planned.

        Returns:
            The planned files of the target, or the first contract violation.

        """
        result_type = r[tuple[p.Infra.CodegenFilePlan, ...]]
        captured = u.Infra.load_codegen_inputs(root)
        if captured.failure:
            return result_type.from_failure(captured)
        planner = self._planner_factory(root)
        contract = planner.surface_contract(target.what, codegen=captured.value.spec)
        if contract.complete_governed:
            return result_type.fail(
                f"candidate bootstrap requires one declared surface: {root}",
            )
        planned = planner.plan_repositories(
            m.Infra.CodegenGenerateRequest(root=root, what=target.what),
            captured.value,
        )
        if planned.failure:
            return result_type.from_failure(planned)
        files = planned.value.files
        diagnostic = (
            f"candidate bootstrap has no declared destinations: {root}"
            if contract.destinations is not None
            and not contract.destinations
            and not files
            else next(
                (
                    failure
                    for file in files
                    if (failure := self._destination_failure(root, file, contract))
                ),
                None,
            )
        )
        if diagnostic is not None:
            return result_type.fail(diagnostic)
        return result_type.ok(tuple(files))

    @staticmethod
    def _destination_failure(
        root: Path,
        file: p.Infra.CodegenFilePlan,
        contract: p.Infra.CodegenConformSurfaceContract,
    ) -> str | None:
        """Name the first destination violation of one planned file.

        Returns:
            The failure message, or ``None`` when the destination is admitted.

        """
        if file.project != root or not file.path.is_relative_to(root):
            return f"candidate bootstrap destination has a foreign owner: {file.path}"
        if (
            contract.destinations is not None
            and file.path.relative_to(root).as_posix() not in contract.destinations
        ):
            return (
                f"candidate bootstrap destination is outside its surface: {file.path}"
            )
        return None

    def _verify(
        self,
        roots: Sequence[Path],
        targets: tuple[p.Infra.CandidateBootstrapTargetSpec, ...],
    ) -> p.Result[bool]:
        """Require a complete fixed point for every declared target.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        planned = self.plan_candidates(roots, targets)
        if planned.failure:
            return r[bool].from_failure(planned)
        normalized = u.Infra.normalized_codegen_changes(planned.value)
        if normalized.failure:
            return r[bool].from_failure(normalized)
        return u.Infra.codegen_fixed_point(
            tuple(
                m.Infra.CodegenFilePlan.model_validate(plan).model_copy(
                    update={
                        "desired_content": change.desired_content,
                        "desired_mode": change.desired_mode,
                    }
                )
                for plan, change in zip(planned.value, normalized.value, strict=True)
            ),
            subject="candidate bootstrap",
        )


__all__: list[str] = ["FlextInfraCandidateBootstrapService"]
