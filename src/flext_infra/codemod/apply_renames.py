"""CSV rename campaigns over the shared Rope and publication owners.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Mapping, Sequence
from difflib import unified_diff
from os.path import commonpath
from pathlib import Path

from flext_infra import c, m, p, r, u
from flext_infra.codemod._rename import (
    FlextInfraCodemodRenameSources,
    FlextInfraCodemodRenameSymbols,
)
from flext_infra.transformers import FlextInfraTransformersSemantic
from flext_infra.validate import FlextInfraValidateFreshImport
from flext_infra.workspace import FlextInfraRopeWorkspace


class FlextInfraApplyRenames:
    """Plan a campaign once and accept it only after a clean post-scan."""

    @staticmethod
    def _identifier_campaign(
        params: p.Infra.ApplyRenamesInput,
        pairs: Sequence[tuple[str, str]],
    ) -> bool:
        """Whether this campaign changes only semantic identifier declarations.

        Returns:
            True when definitions are renamed, no documentation or text-glob edits
            are requested, and every old name is a valid Python identifier.

        """
        return (
            params.rename_definitions
            and not params.python_documentation
            and not params.text_globs
            and all(old.isidentifier() for old, _new in pairs)
        )

    @staticmethod
    def _consumer_roots(params: p.Infra.ApplyRenamesInput) -> tuple[Path, ...]:
        """Elect the complete declared composition without widening prose edits.

        Returns:
            Requested roots and their canonical native consumers.

        """
        requested = {Path(value).resolve() for value in params.roots}
        return tuple(
            sorted(
                requested
                | {
                    project
                    for path in requested
                    if params.bindings
                    for project in u.Infra.import_project_roots(
                        path, include_consumers=True
                    )
                }
            )
        )

    @staticmethod
    def _decoded_sources(
        inventory: Mapping[Path, p.Cli.AtomicFileState],
    ) -> Mapping[Path, str]:
        """Decode the authenticated campaign inventory.

        Returns:
            The decoded sources of every inventoried file with content.

        """
        return {
            path: state.content.decode(c.DEFAULT_ENCODING)
            for path, state in inventory.items()
            if state.content is not None
        }

    @classmethod
    def _definition_resource_paths(
        cls,
        params: p.Infra.ApplyRenamesInput,
        pairs: Sequence[tuple[str, str]],
        project: p.Infra.RopeProject,
    ) -> set[Path]:
        """Resolve each bound rename destination's declaring resource.

        Returns:
            The resources declaring the destinations the campaign rewires.

        """
        selected: set[Path] = set()
        if not params.rename_definitions:
            return selected
        for prefix, owners in params.bindings.items():
            qualifier = prefix + "." if prefix else ""
            for old, _new in pairs:
                if not old.startswith(qualifier):
                    continue
                for owner in owners:
                    binding = FlextInfraCodemodRenameSymbols.resolve_member(
                        project,
                        owner,
                        old.removeprefix(qualifier),
                    )
                    module, _line = (
                        binding.get_definition_location() if binding else (None, None)
                    )
                    resource = module.get_resource() if module else None
                    if resource is not None:
                        selected.add(Path(resource.real_path))
        return selected

    @classmethod
    def _symbol_edits(
        cls,
        params: p.Infra.ApplyRenamesInput,
        pairs: Sequence[tuple[str, str]],
        project: p.Infra.RopeProject,
        sources: tuple[Mapping[Path, str], frozenset[Path]],
    ) -> Mapping[Path, Sequence[p.Infra.SourceRewrite]]:
        """Plan the symbol edits of the elected closure on the one Rope project.

        Returns:
            The Rope edits keyed by source path.

        """
        python, candidates = sources
        if not params.bindings or not candidates:
            return {}
        selected = set(candidates) | cls._definition_resource_paths(
            params, pairs, project
        )
        return FlextInfraCodemodRenameSymbols.plan(
            project,
            python,
            (pairs, params.bindings),
            rename_definitions=params.rename_definitions,
            resource_paths=tuple(sorted(selected)),
        )

    @staticmethod
    def _excluded(
        path: Path,
        source: p.Infra.WorkspaceSnapshotSource,
        params: p.Infra.ApplyRenamesInput,
        exclusions: tuple[
            tuple[frozenset[str], set[Path]], frozenset[Path], frozenset[Path]
        ],
    ) -> bool:
        """Whether a snapshot source is a declared exclusion of the campaign.

        Returns:
            True for a managed projection, an ignored directory or an excluded glob.

        """
        (ignored, generated), _drivers, _templates = exclusions
        relative = path.relative_to(source.member)
        return (
            relative in generated
            or any(part in ignored for part in relative.parts)
            or any(relative.full_match(pattern) for pattern in params.exclude_globs)
        )

    @staticmethod
    def _generated_text(
        path: Path,
        text: str,
        exclusions: tuple[
            tuple[frozenset[str], set[Path]], frozenset[Path], frozenset[Path]
        ],
    ) -> bool:
        """Whether the text is a generated projection outside the template inputs.

        A generated facade is a source too: it inherits the parts of its private
        domain, and its generator writes it again from the renamed references.

        Returns:
            True when the generated header marks a file no template declares.

        """
        return (
            text.startswith(c.Infra.AUTOGEN_MARKER)
            and path.resolve() not in exclusions[2]
            and not path.with_name(f"_{path.stem}").is_dir()
        )

    @classmethod
    def _inventory(
        cls,
        params: p.Infra.ApplyRenamesInput,
        pairs: Sequence[tuple[str, str]],
        snapshot: p.Infra.WorkspaceSnapshot,
        overrides: Mapping[Path, bytes],
    ) -> tuple[Mapping[Path, p.Cli.AtomicFileState], int]:
        """Elect the rename sources from the snapshot and the declared text surfaces.

        Python sources come from the snapshot's one authenticated read; only the
        declared non-Python surfaces are read here. ``overrides`` replaces the
        content of files a candidate publication changes.

        Returns:
            The authenticated states keyed by path and the scanned-file count.

        """
        exclusions = FlextInfraCodemodRenameSources.exclusions(params)
        needles = (
            tuple(old for old, _new in pairs)
            if cls._identifier_campaign(params, pairs)
            else None
        )
        states: dict[Path, p.Cli.AtomicFileState] = {}
        scanned = 0
        for path, source in u.Infra.workspace_sources(snapshot).items():
            if path.suffix != c.Infra.EXT_PYTHON or cls._excluded(
                path, source, params, exclusions
            ):
                continue
            scanned += 1
            content = overrides.get(path)
            text = (
                source.text if content is None else content.decode(c.DEFAULT_ENCODING)
            )
            if cls._generated_text(path, text, exclusions) or (
                needles is not None and not any(needle in text for needle in needles)
            ):
                continue
            states[path] = (
                source.state
                if content is None
                else source.state.model_copy(update={"content": content})
            )
        if params.text_globs:
            text_states, text_scanned = FlextInfraCodemodRenameSources.inventory(
                snapshot.members,
                params,
                python_sources=False,
                exclusions=exclusions,
            )
            states.update(
                (path, state.model_copy(update={"content": overrides[path]}))
                if path in overrides
                else (path, state)
                for path, state in text_states.items()
            )
            scanned += text_scanned
        return states, scanned

    @classmethod
    def _plan(
        cls,
        params: p.Infra.ApplyRenamesInput,
        pairs: Sequence[tuple[str, str]],
        view: tuple[p.Infra.WorkspaceSnapshot, p.Infra.RopeProject],
        overrides: Mapping[Path, bytes],
    ) -> tuple[tuple[p.Infra.SemanticFilePlan, ...], int, int]:
        """Plan one campaign pass against the snapshot and its Rope project.

        Returns:
            The file plans, the pending-edit count and the scanned-file count.

        """
        snapshot, project = view
        roots = snapshot.members
        inventory, scanned = cls._inventory(params, pairs, snapshot, overrides)
        sources = cls._decoded_sources(inventory)
        python = {
            path: source
            for path, source in sources.items()
            if path.suffix == c.Infra.EXT_PYTHON
        }
        candidates = (
            FlextInfraCodemodRenameSources.symbol_paths(
                python, frozenset(old for old, _new in pairs)
            )
            if cls._identifier_campaign(params, pairs)
            else frozenset(python)
        )
        symbols = cls._symbol_edits(params, pairs, project, (python, candidates))
        plans, occurrences = cls._file_plans(
            (params, pairs, Path(commonpath(roots)), roots),
            (frozenset(python), inventory),
            project,
            (symbols, sources),
        )
        return plans, occurrences, scanned

    @classmethod
    def _file_plans(
        cls,
        scope: tuple[
            p.Infra.ApplyRenamesInput,
            Sequence[tuple[str, str]],
            Path,
            Sequence[Path],
        ],
        context: tuple[frozenset[Path], Mapping[Path, p.Cli.AtomicFileState]],
        project: p.Infra.RopeProject,
        edits: tuple[
            Mapping[Path, Sequence[p.Infra.SourceRewrite]],
            Mapping[Path, str],
        ],
    ) -> tuple[tuple[p.Infra.SemanticFilePlan, ...], int]:
        """Plan every inventoried file against its authenticated bytes.

        Returns:
            The file plans and the pending-edit count.

        """
        symbols, sources = edits
        planned = [
            cls._file_plan(scope, context, project, symbols, (path, source))
            for path, source in sources.items()
        ]
        return (
            tuple(plan for plan, _count in planned),
            sum(count for _plan, count in planned),
        )

    @classmethod
    def _file_plan(
        cls,
        scope: tuple[
            p.Infra.ApplyRenamesInput,
            Sequence[tuple[str, str]],
            Path,
            Sequence[Path],
        ],
        context: tuple[frozenset[Path], Mapping[Path, p.Cli.AtomicFileState]],
        project: p.Infra.RopeProject,
        symbols: Mapping[Path, Sequence[p.Infra.SourceRewrite]],
        entry: tuple[Path, str],
    ) -> tuple[p.Infra.SemanticFilePlan, int]:
        """Plan one inventoried file's edits against its authenticated bytes.

        Returns:
            The file plan and its pending-edit count.

        """
        params, pairs, root, roots = scope
        python_paths, inventory = context
        path, source = entry
        edits = list(symbols.get(path, ()))
        declared_text = any(
            path.is_relative_to(Path(value).resolve()) for value in params.roots
        )
        if path in python_paths:
            if params.python_documentation and declared_text:
                edits.extend(
                    FlextInfraCodemodRenameSources.documentation_edits(source, pairs),
                )
        elif declared_text:
            edits.extend(FlextInfraCodemodRenameSources.text_edits(source, pairs))
        desired = inventory[path].content
        if edits:
            resource = project.get_resource(path.relative_to(root).as_posix())
            changed = u.Infra.content_change(resource, source, edits)
            if path in python_paths:
                ast.parse(changed.new_contents, filename=str(path))
            desired = changed.new_contents.encode(c.DEFAULT_ENCODING)
        plan = m.Infra.SemanticFilePlan.model_validate({
            "project": (
                max(
                    (owner for owner in roots if path.is_relative_to(owner)),
                    key=lambda owner: len(owner.parts),
                )
            ),
            "path": (path),
            "before": (inventory[path]),
            "desired_content": (desired if edits else None),
            "desired_mode": (inventory[path].mode),
            "changes": (("CSV campaign",) if edits else ()),
        })
        return plan, len(edits)

    @staticmethod
    def _campaign_error(
        params: p.Infra.ApplyRenamesInput,
        roots: Sequence[Path],
    ) -> str | None:
        """Return the campaign validation failure message, or ``None`` when valid."""
        for root in roots:
            if not root.is_dir():
                return f"rename root is not a directory: {root}"
        if (
            not params.bindings
            and not params.text_globs
            and not params.python_documentation
        ):
            return "rename campaign has no declared symbol or text surfaces"
        return None

    @staticmethod
    def _generated_facade(plan: p.Infra.SemanticFilePlan) -> bool:
        """Whether the campaign renames a reference inside a generated facade.

        Returns:
            True when only the generator may publish the file's new content.

        """
        return (
            plan.desired_content is not None
            and plan.desired_content.startswith(
                c.Infra.AUTOGEN_MARKER.encode(c.DEFAULT_ENCODING)
            )
            and plan.path.with_name(f"_{plan.path.stem}").is_dir()
        )

    @classmethod
    def _with_facades(
        cls,
        authored: tuple[p.Infra.CodegenFilePlan, ...],
        plans: Sequence[p.Infra.SemanticFilePlan],
        roots: Sequence[Path],
    ) -> tuple[p.Infra.CodegenFilePlan, ...]:
        """Let the generator write the facades that inherit a renamed class.

        Returns:
            The authored plans and each renamed facade in its generated form.

        """
        composed = {
            plan.path: plan
            for plan in (
                *authored,
                *(
                    m.Infra.CodegenFilePlan(
                        project=plan.project,
                        path=plan.path,
                        before=plan.before,
                        desired_content=plan.desired_content,
                        desired_mode=plan.desired_mode,
                    )
                    for plan in plans
                    if cls._generated_facade(plan)
                ),
            )
        }
        if len(composed) == len(authored):
            return authored
        for root in roots:
            with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
                rendered = workspace.facade_projection(
                    declared_files=tuple(
                        plan
                        for path, plan in composed.items()
                        if path.is_relative_to(root)
                    ),
                    selection=None,
                )
            composed.update((plan.path, plan) for plan in rendered.files)
        return tuple(composed.values())

    @staticmethod
    def _receivers(
        project: p.Infra.RopeProject, changed: frozenset[Path]
    ) -> tuple[str, ...]:
        """Name the changed modules and every module that imports them.

        Returns:
            The importable modules a rename can break, in name order.

        """
        graph, modules = u.Infra.snapshot_import_graph(project)
        pending = [name for path, name in modules.items() if path in changed]
        reached: set[str] = set()
        while pending:
            name = pending.pop()
            if name in reached:
                continue
            reached.add(name)
            pending.extend(
                importer for importer, imported in graph.items() if name in imported
            )
        return tuple(
            sorted(name for name in reached if name.rpartition(".")[2] != "__main__")
        )

    @staticmethod
    def _accept_receivers(
        candidate: Path,
        publication_root: Path,
        projects: Sequence[Path],
        receivers: Sequence[str],
    ) -> p.Result[bool]:
        """Import the receivers from the candidate tree with the live runtime.

        Returns:
            Acceptance, or the failure of the first receiver that does not import.

        """
        # The common parent of sibling checkouts is no checkout and owns no runtime.
        return u.Infra.runtime_owner_root(projects[0]).flat_map(
            lambda runtime_root: FlextInfraValidateFreshImport(
                repository_root=candidate, runtime_root=runtime_root
            ).accept_receivers(
                tuple(
                    candidate / path.relative_to(publication_root) for path in projects
                ),
                receivers,
            )
        )

    @staticmethod
    def _prove_sources_unchanged(
        snapshot: p.Infra.WorkspaceSnapshot,
        campaign: tuple[Path, p.Cli.AtomicFileState],
        catalogue_inputs: tuple[p.Cli.AtomicFileState, ...],
        changed: Sequence[Path],
    ) -> p.Result[bool]:
        """Prove that every input of the plan still holds its captured bytes.

        Returns:
            Success, or the first input that changed since the scan.

        """
        verified = u.Cli.atomic_verify_binary_file_states(catalogue_inputs)
        if verified.failure:
            return verified
        csv_path, driver = campaign
        current = u.Cli.atomic_read_binary_file_state(csv_path, required=True)
        if current.failure:
            return r[bool].from_failure(current)
        if current.value != driver:
            return r[bool].fail(
                f"rename campaign driver changed during publish: {csv_path}",
            )
        return u.Infra.workspace_snapshot_verify(
            snapshot, [path for path in changed if path in snapshot.sources]
        )

    @staticmethod
    def _declared_plans(
        changes: Sequence[p.Cli.FileChange], publication_root: Path
    ) -> tuple[p.Infra.CodegenFilePlan, ...]:
        """Declare the files that the candidate changes write.

        Returns:
            One plan for each change that is no deletion.

        """
        return tuple(
            m.Infra.CodegenFilePlan(
                project=u.Infra.project_root(change.path) or publication_root,
                path=change.path,
                before=change.before,
                desired_content=change.desired_content,
                desired_mode=change.desired_mode,
                owner="semantic",
            )
            for change in changes
            if change.desired_content is not None
        )

    @staticmethod
    def _facade_roots(
        roots: Sequence[Path], plans: Sequence[p.Infra.SemanticFilePlan]
    ) -> tuple[Path, ...]:
        """Select the projects whose facades follow the planned files.

        Returns:
            The FLEXT projects in which a plan writes a file.

        """
        return tuple(
            root
            for root in roots
            if u.Infra.layout(root) is not None
            and any(
                plan.desired_content is not None and plan.path.is_relative_to(root)
                for plan in plans
            )
        )

    @classmethod
    def _publish(
        cls,
        params: p.Infra.ApplyRenamesInput,
        snapshot: p.Infra.WorkspaceSnapshot,
        state: tuple[tuple[Path, p.Cli.AtomicFileState], Sequence[tuple[str, str]]],
        planned: tuple[Sequence[p.Infra.SemanticFilePlan], int],
        *,
        catalogue_inputs: tuple[p.Cli.AtomicFileState, ...],
    ) -> p.Result[tuple[Sequence[Path], int]]:
        """Accept the previewed campaign by a clean re-scan, then publish it.

        The re-scan reads the same snapshot with the candidate changes overlaid
        on its Rope project. A campaign that renames definitions is also imported
        in a fresh process, because only the runtime proves its receivers.

        Returns:
            The changed paths and the residual pending-edit count.

        """
        campaign, pairs = state
        plans, pending = planned
        roots = snapshot.members
        publication_root = Path(commonpath(roots))

        receivers: tuple[str, ...] = ()

        def verify(changes: tuple[p.Cli.FileChange, ...]) -> p.Result[bool]:
            nonlocal pending, receivers
            proved = cls._prove_sources_unchanged(
                snapshot,
                campaign,
                catalogue_inputs,
                [change.path for change in changes],
            )
            if proved.failure:
                return proved
            declared = cls._declared_plans(changes, publication_root)
            with u.Infra.workspace_overlay_project(
                publication_root, roots, declared_files=declared
            ) as overlay:
                _fresh, pending, _scanned = cls._plan(
                    params,
                    pairs,
                    (snapshot, overlay),
                    {
                        plan.path: content
                        for plan in declared
                        if (content := plan.desired_content) is not None
                    },
                )
                if params.rename_definitions:
                    receivers = cls._receivers(
                        overlay, frozenset(plan.path for plan in declared)
                    )
            if pending:
                return r[bool].fail(
                    f"CSV campaign candidate scan found {pending} pending edits",
                )
            return r[bool].ok(value=True)

        projected = cls._facade_roots(roots, plans) if params.bindings else ()
        publisher = FlextInfraTransformersSemantic
        concrete = publisher.plan_semantic_file_plans([
            plan for plan in plans if not cls._generated_facade(plan)
        ])
        if concrete.failure:
            return r[tuple[Sequence[Path], int]].from_failure(concrete)
        publication = publisher.publish_semantic_artifact_plans(
            cls._with_facades(concrete.value, plans, projected),
            repository_root=publication_root,
            options=m.Infra.SemanticPublicationOptions(
                inputs=(campaign[1], *catalogue_inputs),
                plan_validator=verify,
                validator=(
                    (
                        lambda candidate: cls._accept_receivers(
                            candidate, publication_root, projected, receivers
                        )
                    )
                    if params.rename_definitions and projected
                    else None
                ),
                projection_roots=projected,
            ),
        )
        if publication.failure:
            return r[tuple[Sequence[Path], int]].from_failure(publication)
        return r[tuple[Sequence[Path], int]].ok((publication.value, pending))

    @classmethod
    def run(
        cls,
        params: p.Infra.ApplyRenamesInput,
        *,
        catalogue_inputs: tuple[p.Cli.AtomicFileState, ...] = (),
    ) -> p.Result[p.Infra.ApplyRenamesReport]:
        """Apply one declared campaign; check and verification share the planner.

        Returns:
            The resulting ``p.Result[p.Infra.ApplyRenamesReport]``.

        """
        roots = cls._consumer_roots(params)
        error = cls._campaign_error(params, roots)
        if error is not None:
            return r[p.Infra.ApplyRenamesReport].fail(error)
        csv_path = Path(params.csv).resolve()
        driver = next(
            (state for state in catalogue_inputs if state.path == csv_path), None
        )
        if driver is None:
            driver = u.Cli.atomic_read_binary_file_state(
                csv_path, required=True
            ).unwrap()
        if driver.content is None:
            return r[p.Infra.ApplyRenamesReport].fail(
                f"rename CSV disappeared: {csv_path}",
            )
        pairs = FlextInfraCodemodRenameSources.pairs(
            driver.content.decode(c.DEFAULT_ENCODING),
        )
        changed: Sequence[Path] = ()
        root = Path(commonpath(roots))
        with (
            u.Infra.workspace_overlay_project(root, roots) as project,
            u.Infra.workspace_snapshot(root, roots, source_project=project) as snapshot,
        ):
            plans, pending, scanned = cls._plan(
                params, pairs, (snapshot, snapshot.engine), {}
            )
            if params.apply:
                publication = cls._publish(
                    params,
                    snapshot,
                    ((csv_path, driver), pairs),
                    (plans, pending),
                    catalogue_inputs=catalogue_inputs,
                )
                if publication.failure:
                    return r[p.Infra.ApplyRenamesReport].from_failure(publication)
                changed, pending = publication.value
        report = m.Infra.ApplyRenamesReport(
            preview_diff="".join(
                "".join(
                    unified_diff(
                        plan.before.content.decode(c.DEFAULT_ENCODING).splitlines(
                            keepends=True
                        ),
                        plan.desired_content.decode(c.DEFAULT_ENCODING).splitlines(
                            keepends=True
                        ),
                        fromfile=str(plan.path),
                        tofile=str(plan.path),
                    )
                )
                for plan in plans
                if not params.apply
                and plan.before.content is not None
                and plan.desired_content is not None
                and plan.before.content != plan.desired_content
            ),
            label=csv_path.stem,
            files_scanned=scanned,
            occurrences=pending,
            files_changed=len(changed),
            applied=params.apply,
            published_states=tuple(
                u.Cli.atomic_read_binary_file_state(path).unwrap() for path in changed
            ),
        )
        return r[p.Infra.ApplyRenamesReport].ok(report)


__all__: list[str] = ["FlextInfraApplyRenames"]
