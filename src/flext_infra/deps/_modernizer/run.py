"""Select workspace pyprojects, modernize them, and verify the build backend.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, MutableSequence, Sequence
from pathlib import Path

import flext_infra
from flext_infra import _typings, c, m, p, r, u
from flext_infra.deps._modernizer import FlextInfraPyprojectModernizerTooling


class FlextInfraPyprojectModernizerRun(FlextInfraPyprojectModernizerTooling):
    """Drive file selection, modernization, reporting, and post-write checks."""

    def _selected_project_paths(self) -> p.Result[Sequence[Path]]:
        """Resolve selected names by path, directory basename, or declared name.

        Returns:
            The resulting ``p.Result[Sequence[Path]]``.

        """
        result_type = r[Sequence[Path]]
        declared = {
            name: self.root / name
            for name in u.Infra.workspace_project_paths(self.root)
        }
        resolved_root = self.root.resolve()
        outside = sorted(
            name
            for name, path in declared.items()
            if not path.resolve().is_relative_to(resolved_root)
        )
        if outside:
            return result_type.fail(
                f"workspace subprojects outside root: {', '.join(outside)}",
            )
        aliases: MutableMapping[str, MutableSequence[Path]] = {}
        for path in declared.values():
            aliases.setdefault(path.name, []).append(path)
            # A declared subproject whose pyproject cannot be read or named
            # would otherwise vanish from the alias map and resurface as a
            # false "missing" or "ambiguous" project further down.
            state = self._read_document_state(path / c.PYPROJECT_FILENAME)
            if state.failure:
                return self._declared_project_read_failure(path, state)
            name = u.Infra.project_name_from_payload(
                state.value.pyproject_path,
                state.value.payload,
            )
            if path not in aliases.setdefault(name, []):
                aliases[name].append(path)
        selected = [name for name in self.project_names or () if name != "."]
        paths: MutableSequence[Path] = []
        missing: MutableSequence[str] = []
        ambiguous: MutableSequence[str] = []
        for name in selected if self.project_names else declared:
            matches = [declared[name]] if name in declared else aliases.get(name, [])
            if len(matches) > 1:
                ambiguous.append(name)
            elif not matches or not matches[0].is_dir():
                missing.append(name)
            else:
                paths.append(matches[0])
        if ambiguous:
            return result_type.fail(
                f"ambiguous projects: {', '.join(sorted(ambiguous))}",
            )
        if missing:
            return result_type.fail(f"unknown projects: {', '.join(sorted(missing))}")
        return result_type.ok(paths)

    @staticmethod
    def _declared_project_read_failure(
        path: Path,
        state: p.Result[p.Infra.PyprojectDocumentState],
    ) -> p.Result[Sequence[Path]]:
        """Preserve the docs diagnostic and the same native syntax failure.

        Returns:
            The declared member's contextual, causal failure.

        Raises:
            ValueError: If project state raises without the captured syntax cause.

        """
        result_type = r[Sequence[Path]]
        try:
            _ = u.Infra.project_state(path)
        except ValueError as error:
            if (
                state.error_code != c.ErrorCode.VALIDATION_ERROR
                or state.exception is None
                or error.__cause__ is not state.exception
            ):
                raise
            return result_type.fail(
                str(error),
                error_code=state.error_code,
                error_data=state.error_data,
                exception=error,
            )
        return result_type.fail(
            f"workspace subproject {path} has an unreadable pyproject: {state.error}",
        )

    def run(self) -> int:
        """Run pyproject modernization for the workspace.

        Returns:
            The resulting ``int``.

        """
        return self._run_result().unwrap()

    def _run_result(self) -> p.Result[int]:
        """Run modernization and retain the selected member's syntax failure.

        Returns:
            The legacy exit value or the causal failure before project selection.

        """
        result_type = r[int]
        check_mode = self.audit or self.check_only
        dry_run = check_mode or self.effective_dry_run
        migration = self._resolved_source_migration()
        if migration.failure:
            u.Cli.error(migration.error or "git source migration failed")
            return result_type.ok(2)
        source_migration = migration.value[0] if migration.value else None
        # Modernization writes only the requested repository root and its
        # declared subprojects, never siblings.
        include_root = not self.project_names or "." in self.project_names
        project_paths = self._selected_project_paths()
        if project_paths.failure:
            if project_paths.exception is not None:
                return result_type.from_failure(project_paths)
            u.Cli.error(project_paths.error or "project selection failed")
            return result_type.ok(2)
        root_pyproject = self.root / c.PYPROJECT_FILENAME
        validated = self._validated_root(root_pyproject, include_root=include_root)
        if validated.failure:
            return result_type.ok(2)
        found = u.Infra.find_all_pyproject_files(
            self.root,
            skip_dirs=frozenset(
                (flext_infra.config).Infra.codegen.pyproject_scan_excluded_dirs
            ),
            project_paths=(
                tuple(path / c.PYPROJECT_FILENAME for path in project_paths.value)
                if source_migration is not None
                else project_paths.value
            ),
        )
        if found.failure:
            u.Cli.error(found.error or "pyproject discovery failed")
            return result_type.ok(2)
        files = {*found.value}
        if include_root and root_pyproject.is_file():
            files.add(root_pyproject)
        scanned = self._scan_documents(
            sorted(files),
            validated,
            root_pyproject,
            dry_run=dry_run,
            source_migration=source_migration,
        )
        return result_type.ok(
            self._reported_exit(
                scanned,
                check_mode=check_mode,
                dry_run=dry_run,
                migrated=source_migration is not None,
            ),
        )

    def _resolved_source_migration(
        self,
    ) -> p.Result[tuple[p.Infra.GitSourceReferenceMigration, ...]]:
        """Resolve the requested Git reference migration options.

        Returns:
            The resolved migration, ``None`` when none is requested, or the
            first option validation failure.

        """
        result_type = r[tuple[p.Infra.GitSourceReferenceMigration, ...]]
        source_options = (
            self.git_source_url_prefix,
            self.git_source_ref_from,
            self.git_source_ref_to,
        )
        if not any(value is not None for value in source_options):
            return result_type.ok(())
        prefix, old_ref, new_ref = source_options
        if prefix is None or old_ref is None or new_ref is None:
            return result_type.fail(
                "Git reference migration requires URL prefix, source ref and "
                "target ref together",
            )
        if not prefix.endswith("/"):
            return result_type.fail(
                "Git source URL prefix must end with '/' to preserve owner boundaries",
            )
        return result_type.ok(
            (
                m.Infra.GitSourceReferenceMigration(
                    url_prefix=prefix,
                    source_ref=old_ref,
                    target_ref=new_ref,
                ),
            ),
        )

    def _reported_exit(
        self,
        scanned: p.Result[
            tuple[
                Mapping[str, Sequence[str]],
                Sequence[p.Infra.PyprojectDocumentState],
                Sequence[Path],
            ]
        ],
        *,
        check_mode: bool,
        dry_run: bool,
        migrated: bool,
    ) -> int:
        """Report the scanned violations and derive the run exit code.

        Args:
            scanned: The completed document scan or its failure.
            check_mode: Whether the run audits or checks without writing.
            dry_run: Whether no file may be written.
            migrated: Whether a Git reference migration owned the run.

        Returns:
            The resulting process exit code.

        """
        if scanned.failure:
            u.Cli.error(scanned.error or "document scan failed")
            return 2
        violations, states, invalid_paths = scanned.value
        total = self._report_violations(violations, dry_run=dry_run)
        if check_mode and total > 0:
            return 1
        if migrated or dry_run or self.skip_check:
            return 0
        return self._run_build_check(states, invalid_paths=invalid_paths)

    @staticmethod
    def _report_violations(
        violations: Mapping[str, Sequence[str]],
        *,
        dry_run: bool,
    ) -> int:
        """Emit every change grouped by file with the closing total.

        Returns:
            The total change count across all files.

        """
        total = sum(len(changes) for changes in violations.values())
        for rel_path, changes in violations.items():
            u.Cli.info(f"{rel_path}:")
            for change in changes:
                u.Cli.info(f"  - {change}")
        if violations:
            u.Cli.info(f"Total: {total} change(s) across {len(violations)} file(s)")
            if dry_run:
                u.Cli.info("(dry-run — no files modified)")
        return total

    def _validated_root(
        self,
        root_pyproject: Path,
        *,
        include_root: bool,
    ) -> p.Result[p.Infra.PyprojectDocumentState]:
        """Read and validate the root document state for the requested scope.

        Returns:
            The resulting validated root document state.

        """
        root_state = self._read_document_state(root_pyproject)
        if root_state.failure:
            return root_state
        if include_root:
            try:
                _ = u.Infra.project_name_from_payload(
                    root_pyproject,
                    root_state.value.payload,
                )
            except c.EXC_TYPE_VALIDATION as exc:
                u.Cli.error(str(exc))
                return r[p.Infra.PyprojectDocumentState].fail(str(exc), exception=exc)
        return root_state

    def _scan_documents(
        self,
        ordered: Sequence[Path],
        root_state: p.Result[p.Infra.PyprojectDocumentState],
        root_pyproject: Path,
        *,
        dry_run: bool,
        source_migration: p.Infra.GitSourceReferenceMigration | None = None,
    ) -> p.Result[
        tuple[
            Mapping[str, Sequence[str]],
            Sequence[p.Infra.PyprojectDocumentState],
            Sequence[Path],
        ]
    ]:
        """Process every ordered pyproject and collect the modernization scan.

        Returns:
            The resulting ``(violations, states, invalid_paths)`` triple.

        """
        outcome = r[
            tuple[
                Mapping[str, Sequence[str]],
                Sequence[p.Infra.PyprojectDocumentState],
                Sequence[Path],
            ]
        ]
        violations: MutableMapping[str, Sequence[str]] = {}
        states: MutableSequence[p.Infra.PyprojectDocumentState] = []
        invalid_paths: MutableSequence[Path] = []
        drift_reported = False
        # A migration run never pins development floors: the declared set is
        # authoritative while the reference migration rewrites Git sources.
        canonical_dev: Sequence[str] = (
            ()
            if source_migration is not None or root_state.failure
            else _typings.FlextInfraTypesAdapters.STR_SEQ.validate_python(
                u.Infra.canonical_dev_dependencies_from_payload(
                    root_state.value.payload
                ),
            )
        )
        for index, file_path in enumerate(ordered, start=1):
            u.Cli.progress(index, len(ordered), str(file_path), c.Infra.CLI_GROUP_DEPS)
            state = (
                root_state
                if file_path.resolve() == root_pyproject.resolve()
                else self._read_document_state(file_path)
            )
            if state.failure:
                invalid_paths.append(file_path)
                changes: Sequence[str] = ("invalid TOML",)
            else:
                processed = self._process_document_state(
                    state.value,
                    canonical_dev=canonical_dev,
                    dry_run=dry_run,
                    skip_comments=self.skip_comments,
                    source_migration=source_migration,
                )
                if processed.failure:
                    return outcome.from_failure(processed)
                changes = processed.value
                if changes and not drift_reported:
                    drift_reported = True
                    diff_lines = u.Infra.unified_diff_lines(
                        state.value.original_rendered,
                        state.value.rendered,
                        fromfile=f"{file_path}:before",
                        tofile=f"{file_path}:after",
                        max_lines=c.Infra.EDIT_DIFF_PREVIEW_MAX_LINES,
                    )
                    u.Cli.info(
                        "deps: first rendered drift\n" + "".join(diff_lines).rstrip(),
                    )
                states.append(state.value)
            if changes:
                resolved = file_path.resolve()
                violations[
                    str(resolved.relative_to(self.root.resolve()))
                    if resolved.is_relative_to(self.root.resolve())
                    else str(resolved)
                ] = changes
        return outcome.ok((dict(violations), tuple(states), tuple(invalid_paths)))

    @staticmethod
    def _run_build_check(
        states: Sequence[p.Infra.PyprojectDocumentState],
        *,
        invalid_paths: Sequence[Path],
    ) -> int:
        """Validate every pyproject declares the hatchling build backend.

        Returns:
            The resulting ``int``.

        """
        warnings = [f"{path}: invalid TOML" for path in invalid_paths]
        for state in states:
            build_system = u.Cli.toml_mapping_child(state.payload, "build-system")
            backend = (
                None
                if build_system is None
                else u.norm_str(str(build_system.get("build-backend", "")))
            )
            if backend is None:
                warnings.append(f"{state.pyproject_path}: missing [build-system]")
            elif backend != "hatchling.build":
                warnings.append(
                    f"{state.pyproject_path}: expected hatchling.build, got {backend}",
                )
        for warning in warnings:
            u.Cli.info(warning)
        return 1 if warnings else 0


__all__: list[str] = ["FlextInfraPyprojectModernizerRun"]
