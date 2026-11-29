"""Workspace-scoped Python file iteration utility facet.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shlex
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from flext_cli import u

from flext_infra import c, m, p, r
from flext_infra._utilities import (
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesProjectManagedArtifacts,
)


class FlextInfraUtilitiesIterationWorkspace:
    """Static helpers for discovering Python files across workspace projects."""

    @staticmethod
    def repository_operation_applicability(
        target: p.Infra.WorkspaceOperationTarget,
        *,
        mutating: bool,
    ) -> p.Result[p.Infra.WorkspaceOperationApplicability]:
        """Read the target's own policy without reintroducing a workspace roster.

        Returns:
            The target's own applicability policy.

        """
        result_type = r[p.Infra.WorkspaceOperationApplicability]
        if target.managed is False:
            return result_type.ok(
                m.Infra.WorkspaceOperationApplicability(
                    applicable=False,
                    reason="Git declaration disables workspace management",
                ),
            )
        if not target.root.is_dir():
            return result_type.fail(
                f"required operation root is missing: {target.root}",
            )
        if not (target.root / c.PYPROJECT_FILENAME).is_file():
            return result_type.ok(
                m.Infra.WorkspaceOperationApplicability(
                    applicable=False,
                    reason="Repository declares no pyproject manifest",
                ),
            )
        loaded = FlextInfraUtilitiesProjectManagedArtifacts.load_codegen_inputs(
            target.root,
        )
        if loaded.failure:
            return result_type.from_failure(loaded)
        repository = loaded.value.spec.repository
        declared = FlextInfraUtilitiesIterationWorkspace._declared_applicability(
            repository,
            mutating=mutating,
        )
        if declared is not None:
            return result_type.ok(declared)
        return result_type.ok(m.Infra.WorkspaceOperationApplicability(applicable=True))

    @staticmethod
    def _declared_applicability(
        repository: p.Infra.RepositoryDeltaSpec,
        *,
        mutating: bool,
    ) -> p.Infra.WorkspaceOperationApplicability | None:
        """Read the repository's own declaration for an inapplicable target.

        Args:
            repository: The loaded repository declaration of the target.
            mutating: Whether the requested operation mutates sources.

        Returns:
            The declared inapplicability, or None when the target applies.

        """
        if repository.codegen == c.Infra.CodegenKind.NONE:
            return m.Infra.WorkspaceOperationApplicability(
                applicable=False,
                reason="Repository declaration disables code generation",
            )
        if mutating and repository.read_only:
            return m.Infra.WorkspaceOperationApplicability(
                applicable=False,
                reason="Repository declaration is read-only",
            )
        return None

    @staticmethod
    def bootstrap_operation_report_shell_literal() -> str:
        """Project the elected report schema for the interpreter-free Make boundary.

        Roots are relative to the repository containing the published report.
        Only closed stage/outcome labels, a validated Git OID and native scalar
        completion facts replace tokens in the original shell's EXIT handler.

        Returns:
            The resulting ``str``.

        Raises:
            ValueError: If bootstrap report requires one elected scalar field.

        """
        relative_root = c.Infra.WORKSPACE_BOOTSTRAP_RELATIVE_ROOT
        report = m.Infra.WorkspaceOperationReport(
            root=relative_root,
            operation="tool-bootstrap",
            scope=(relative_root,),
            receipts=(
                m.Infra.WorkspaceOperationReceipt(
                    root=relative_root,
                    executed=True,
                    outcome=None,
                ),
            ),
        )
        serialized = report.model_dump_json(round_trip=True)
        replacements = (
            ('"candidate_sha":null', '"candidate_sha":@@SHA@@'),
            (
                '"candidate_read_exit_code":null',
                '"candidate_read_exit_code":@@GIT_EXIT@@',
            ),
            ('"native_exit_code":null', '"native_exit_code":@@EXIT@@'),
            ('"stage":null', '"stage":"@@STAGE@@"'),
            ('"completed":null', '"completed":@@COMPLETE@@'),
        )
        for original, replacement in replacements:
            if serialized.count(original) != 1:
                msg = f"bootstrap report requires one elected scalar field: {original}"
                raise ValueError(msg)
            serialized = serialized.replace(original, replacement, 1)
        return shlex.quote(serialized)

    @staticmethod
    def repository_operation_batch(
        root: Path,
        scope: c.Infra.CodegenConformScope,
        operation: str,
        task: Callable[[Path], p.Result[Sequence[Path]]],
        *,
        mutating: bool = False,
    ) -> p.Result[Sequence[Path]]:
        """Attempt a discovered repository scope serially through its original owner.

        Like the native bootstrap, receipts live under the invoking root even
        before Git initialization.

        Returns:
            Original returned paths, or the first causal failure after reporting.

        """
        resolved = root.expanduser().resolve()
        discovered = FlextInfraUtilitiesProjectDiscovery.repository_operation_targets(
            resolved,
            scope,
        )
        if discovered.failure:
            return r[Sequence[Path]].from_failure(discovered)
        roots = tuple(target.root for target in discovered.value)
        receipts: list[p.Infra.WorkspaceOperationReceipt] = []
        files: list[Path] = []
        first_failure: p.Result[Sequence[Path]] | None = None
        for target in discovered.value:
            receipt, observed, failure = (
                FlextInfraUtilitiesIterationWorkspace._operation_target_outcome(
                    target,
                    operation,
                    task,
                    mutating=mutating,
                )
            )
            receipts.append(receipt)
            files.extend(observed)
            if failure is not None and first_failure is None:
                first_failure = failure
        report = m.Infra.WorkspaceOperationReport.model_validate({
            "root": (resolved),
            "operation": (operation),
            "scope": (roots),
            "receipts": (tuple(receipts)),
        })
        report_path = (
            resolved
            / c.Infra.WORKSPACE_OPERATION_REPORT_DIRECTORY
            / f"{operation}.json"
        )
        content = (report.model_dump_json(indent=2, round_trip=True) + "\n").encode(
            c.DEFAULT_ENCODING,
        )
        published = (
            u.Cli
            .ensure_dir(report_path.parent)
            .flat_map(
                lambda _directory: u.Cli.atomic_read_binary_file_state(
                    report_path, required=False
                )
            )
            .flat_map(
                lambda before: u.Cli.atomic_write_binary_file_guarded(
                    before,
                    content,
                    permission_mode=c.Infra.MOD_SCAN_REPORT_MODE,
                )
            )
            .flat_map(
                lambda _written: u.Cli.atomic_read_binary_file_state(
                    report_path, required=True
                )
            )
            .flat_map(
                lambda observed: (
                    r[Path].ok(report_path)
                    if (
                        observed.content == content
                        and observed.mode == c.Infra.MOD_SCAN_REPORT_MODE
                    )
                    else r[Path].fail(
                        "published setup receipt differs from planned bytes: "
                        f"{report_path}",
                    )
                )
            )
        )
        if published.failure:
            if first_failure is not None:
                u.Cli.error(
                    f"{operation} receipt publication failed: {published.error}",
                )
                return r[Sequence[Path]].from_failure(first_failure)
            return r[Sequence[Path]].from_failure(published)
        if first_failure is not None:
            return r[Sequence[Path]].from_failure(first_failure)
        if not any(receipt.executed for receipt in receipts):
            return r[Sequence[Path]].fail(
                f"{operation} executed no applicable repository operation",
            )
        return r[Sequence[Path]].ok(tuple(files))

    @staticmethod
    def _operation_target_outcome(
        target: p.Infra.WorkspaceOperationTarget,
        operation: str,
        task: Callable[[Path], p.Result[Sequence[Path]]],
        *,
        mutating: bool,
    ) -> tuple[
        p.Infra.WorkspaceOperationReceipt,
        tuple[Path, ...],
        p.Result[Sequence[Path]] | None,
    ]:
        """Run one discovered target through its original owner and report it.

        Returns:
            The receipt, the observed files, and the original failure if any.

        Raises:
            ValueError: If the original operation failed without its native error.

        """
        repository_root = target.root
        start = time.monotonic()
        applicability = (
            FlextInfraUtilitiesIterationWorkspace.repository_operation_applicability(
                target,
                mutating=mutating,
            )
        )
        if applicability.success and not applicability.value.applicable:
            u.Cli.info(
                f"{operation} {repository_root}: NOT APPLICABLE: "
                f"{applicability.value.reason}",
            )
            return (
                m.Infra.WorkspaceOperationReceipt(
                    root=repository_root,
                    executed=False,
                    outcome=None,
                    applicability=applicability.value.reason,
                ),
                (),
                None,
            )
        executed = applicability.success
        result = (
            task(repository_root)
            if executed
            else r[Sequence[Path]].from_failure(applicability)
        )
        if result.failure:
            error = result.error
            if error is None:
                msg = f"{operation} failed without its native error: {repository_root}"
                raise ValueError(msg)
            issues = (
                m.Infra.Issue(
                    file=str(repository_root),
                    line=0,
                    column=0,
                    code=c.Infra.ToolOutcome.ERROR.value,
                    message=error,
                    severity="error",
                ),
            )
        else:
            issues = ()
        observed = () if result.failure else tuple(result.value)
        u.Cli.status(
            operation,
            repository_root.name,
            result=result.success,
            elapsed=time.monotonic() - start,
        )
        receipt = m.Infra.WorkspaceOperationReceipt(
            root=repository_root,
            executed=executed,
            outcome=(
                c.Infra.ToolOutcome.ERROR
                if result.failure
                else c.Infra.ToolOutcome.CLEAN
            ),
            files=observed,
            issues=issues,
        )
        return receipt, observed, (result if result.failure else None)

    @staticmethod
    def machine_worker_capacity(worker_memory_gb: int) -> int:
        """Derive how many workers this process's CPUs and physical memory hold.

        CPU capacity is the process-scoped count (the cgroup affinity the
        process actually gets); memory capacity divides physical memory by the
        declared per-worker budget.

        Args:
            worker_memory_gb: Physical memory one worker needs, in GiB.

        Returns:
            The smaller of the CPU and memory capacities.

        Raises:
            ValueError: If CPU or physical memory capacity is unavailable, or if
                physical memory cannot hold one worker.

        """
        cpu_count = os.process_cpu_count()
        page_size = os.sysconf("SC_PAGE_SIZE")
        pages = os.sysconf("SC_PHYS_PAGES")
        if cpu_count <= 0 or page_size <= 0 or pages <= 0:
            msg = "CPU or physical memory capacity is unavailable"
            raise ValueError(msg)
        memory_workers = (
            (page_size * pages) // c.Infra.BYTES_PER_GIB // worker_memory_gb
        )
        if memory_workers <= 0:
            msg = f"physical memory cannot hold one {worker_memory_gb} GiB worker"
            raise ValueError(msg)
        return min(cpu_count, memory_workers)

    @classmethod
    def iter_python_files(
        cls,
        request: p.Infra.SourceScanRequest,
    ) -> p.Result[Sequence[Path]]:
        """Return Python files from the exact production roots in ``request``.

        Args:
            request: Field-only request containing already-resolved project roots.

        Returns:
            Result[Sequence[Path]] - Success contains sorted unique file paths.
            Failure if: workspace inaccessible, discovery fails, or OSError.

        """
        invalid_root = next(
            (root for root in request.project_roots if not root.is_dir()),
            None,
        )
        if invalid_root is not None:
            return r[Sequence[Path]].fail(
                f"python file iteration failed: project root "
                f"is not a directory: {invalid_root}",
            )
        try:
            files = {
                file_path
                for project_root in request.project_roots
                for file_path in cls._project_python_files(project_root)
            }
            return r[Sequence[Path]].ok(tuple(sorted(files)))
        except OSError as exc:
            return r[Sequence[Path]].fail_op("python file iteration", exc)

    @classmethod
    def _project_python_files(cls, project_root: Path) -> Sequence[Path]:
        """Return every active Python source owned by this project.

        Returns:
            Python sources from the canonical discovery inventory.

        """
        return tuple(
            file_path
            for file_path in FlextInfraUtilitiesProjectDiscovery.discover_python_files(
                project_root, workspace_excluded_top_dirs=frozenset()
            )
            if file_path.suffixes == [c.Infra.EXT_PYTHON]
        )


__all__: list[str] = ["FlextInfraUtilitiesIterationWorkspace"]
