"""Public Rope workspace DSL and facade mixin.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import (
    Iterable,
    Mapping,
    MutableMapping,
    Sequence,
    Set as AbstractSet,
)
from contextlib import ExitStack
from functools import partial
from keyword import iskeyword
from pathlib import Path
from types import TracebackType
from typing import Annotated, Self, override

from flext_infra import c, m, p, r, t, u
from flext_infra._utilities import FlextInfraUtilitiesFacadeOperations
from flext_infra.workspace._rope import FlextInfraWorkspaceRopeQuery


class FlextInfraRopeWorkspace(FlextInfraWorkspaceRopeQuery):
    """Open one shared Rope workspace with cached public DSL methods."""

    def facade_projection(
        self,
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None,
    ) -> p.Infra.CodegenRepositoryPlanOutcome:
        """Plan dependency-closed facade cohorts through this native session.

        The first cohort failure stops the projection with its original cause.
        A domain that no call can publish stops it only when nothing else is
        pending, so the other domains are repaired first.

        Returns:
            The complete source effects of every planned cohort.

        """
        self._refusals.clear()
        self._projection_moves.clear()
        planned = self._projection_facades(declared_files, selection)
        self._projection_calls_proved(planned, declared_files, selection)
        self._projection_settled()
        return planned

    def _projection_facades(
        self,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None,
    ) -> p.Infra.CodegenRepositoryPlanOutcome:
        """Render every facade cohort over the declared sources.

        Returns:
            The complete source effects of every planned cohort.

        """
        root, project = self.repository_root, self.rope_project
        layout = self.layout(root)
        # Publication writes reach the filesystem outside the Rope resource
        # API, so the native module cache never sees the change events; the
        # validation walk is Rope's public route to drop stale PyModules.
        project.validate(project.root)
        self.bind_candidate(declared_files=declared_files)
        original = {plan.path: plan for plan in declared_files}
        self._projection_edited(declared_files, selection=selection)
        packages = sorted({
            path.parent
            for path in (
                Path(resource.real_path) for resource in project.get_python_files()
            )
            if path.is_relative_to(root)
            and path.name == c.Infra.INIT_PY
            and (selection is None or path.parent.is_relative_to(selection[0].parent))
        })
        for package in packages:
            for letter, family in u.Infra.facade_families().items():
                self._projection_family((package, letter, family), selection=selection)
        return m.Infra.CodegenRepositoryPlanOutcome(
            repository=layout.project_name if layout is not None else root.as_posix(),
            files=tuple(
                plan
                for plan in self._candidate_files
                if original.get(plan.path) != plan
            ),
        )

    def _projection_edited(
        self,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        *,
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None,
    ) -> None:
        """Write again each domain facade whose parts can have changed.

        A rename reaches a facade as references to its parts: the facade still
        names its owner, and only the generator settles its final form. A utility
        facade repeats the signature of each operation of its parts, so settle
        the selected package or family and the domain that owns it. A complete
        run settles every domain, deepest first.
        """
        project = self.rope_project
        scope = self.repository_root
        settled = True
        if selection is not None:
            destination, selected_family = selection
            scope = destination.parent
            if selected_family is not None:
                scope /= u.Infra.facade_families()[selected_family].directory
        families = {
            family.directory: c.Infra.FacadeFamily(letter)
            for letter, family in u.Infra.facade_families().items()
        }
        marker = c.Infra.AUTOGEN_MARKER.encode(c.DEFAULT_ENCODING)
        edited = {
            plan.path
            for plan in declared_files
            if plan.desired_content is not None
            and plan.desired_content.startswith(marker)
        }
        for resource in project.get_python_files():
            path = Path(resource.real_path)
            if (
                path.is_relative_to(self.repository_root)
                and families.get(path.parent.name) is c.Infra.FacadeFamily.U
            ):
                edited.add(path)
        for path in sorted(edited, key=lambda path: (-len(path.parts), path)):
            domain = path.with_name(f"_{path.stem}")
            if not (path.is_relative_to(scope) or scope.is_relative_to(domain)):
                continue
            family = next(
                (families[part] for part in path.parts if part in families), None
            )
            if family is None or not project.source_query(domain, "isdir"):
                continue
            for target, name in u.Infra.facade_domain_owner_observation(
                project,
                domain,
                u.Infra.facade_component_declarations(project, path.parent),
            ):
                settled &= self._projection_domain(domain, (target, name), family)
        if not settled:
            self._projection_adoptions_refused()

    def domain_module_projection(
        self,
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        initializer: p.Infra.SourceInitializerPlanner,
    ) -> p.Infra.CodegenRepositoryPlanOutcome:
        """Move prefixed modules into their private domains and compose them.

        ADR-014 §1 owns the layout: ``<domain>_<part>.py`` is
        ``_<domain>/<part>.py`` and ``<domain>.py`` is its MRO facade. The plan
        is proved against the declared sources before anything is published.

        Returns:
            The moves, their consumers, the domain facades and the exports.

        """
        root, project = self.repository_root, self.rope_project
        project.validate(project.root)
        self._refusals.clear()
        self._projection_moves.clear()
        self.bind_candidate(declared_files=declared_files)
        original = {plan.path: plan for plan in declared_files}
        moves = u.Infra.domain_module_moves(
            u.Infra.domain_module_sources(root, source_project=project)
        )
        published = u.Infra.domain_module_publications(project, root, moves)
        for source, target in moves.items():
            # The generator owns initializers: it writes the new package's own.
            if source.name == c.Infra.INIT_PY:
                continue
            moved = self._projection_move(source, target)
            if moved.failure:
                u.Infra.codegen_raise_failure(source, moved)
        self._projection_sources(u.Infra.domain_module_mentions(project, root, moves))
        if moves:
            self._projection_exports(root, initializer=initializer, selection=None)
        self._projection_owners(self._candidate_files, initializer, None)
        if self._projection_readers():
            # Once a part inherits another facade, its own facade no longer
            # lists what that one already composes.
            self._projection_owners(self._candidate_files, initializer, None)
        composed = self._projection_facades(self._candidate_files, None)
        self._projection_exports(root, initializer=initializer, selection=None)
        named, unnamed = u.Infra.domain_export_mentions(project, root, published)
        self._projection_refused_sites(unnamed)
        self._projection_sources(named)
        self._projection_proved(declared_files)
        self._projection_settled()
        return m.Infra.CodegenRepositoryPlanOutcome(
            repository=composed.repository,
            files=tuple(
                plan
                for plan in self._candidate_files
                if original.get(plan.path) != plan
            ),
        )

    def _projection_refused(self, refusals: Iterable[str]) -> None:
        """Stop the projection and name every site only its owner can settle."""
        reasons = "; ".join(refusals)
        if reasons:
            u.Infra.codegen_raise_failure(
                self.repository_root,
                r[bool].fail(f"domain modules without one canonical layout: {reasons}"),
            )

    def _projection_settled(self) -> None:
        """Fail at the domains without a call form once nothing else is pending."""
        if not any(map(u.Infra.codegen_file_requires_effect, self._candidate_files)):
            self._projection_refused(self._projection_refusals())

    def _projection_refusals(self) -> tuple[str, ...]:
        """List each operation without a call form that this run met.

        Returns:
            Its place and reason, by domain.

        """
        return tuple(
            f"{reason}; its domain still publishes no generated call"
            for domain in sorted(self._refusals)
            for reason in self._refusals[domain].splitlines()
        )

    def _projection_adoptions_refused(self) -> None:
        """Stop before a refused adoption publishes, naming every refused site.

        Domains that need each other are the cause their owner must settle, so
        they are named beside the operations that have no call form.
        """
        root, project = self.repository_root, self.rope_project
        cycles = u.Infra.domain_reader_projection(
            project,
            root,
            u.Infra.domain_module_sources(root, source_project=project).paths,
        )[3]
        self._projection_refused((
            *self._projection_cycles(cycles),
            *self._projection_refusals(),
        ))

    def _projection_cycles(self, cycles: Mapping[Path, str]) -> tuple[str, ...]:
        """List each reader whose domain needs the one it reads.

        Returns:
            Its place and reason, in path order.

        """
        return tuple(
            f"{path.relative_to(self.repository_root)}: {reason}"
            for path, reason in sorted(cycles.items())
        )

    def _projection_refused_sites(self, sites: Iterable[tuple[Path, int, str]]) -> None:
        """Stop the projection at the exact lines its owners must correct."""
        root = self.repository_root
        self._projection_refused(
            f"{path.relative_to(root)}:{line} {reason}" for path, line, reason in sites
        )

    def _projection_proved(
        self, declared_files: tuple[p.Infra.CodegenFilePlan, ...]
    ) -> None:
        """Prove that the candidate still imports and answers as declared.

        A new facade changes what its heirs inherit, and a part that reads the
        facade composing it would import itself. Both show only in the settled
        candidate, so both are compared with the declared sources here.
        """
        if self._candidate_files == declared_files:
            return
        project = self.rope_project

        def sources() -> Mapping[Path, str]:
            return {
                path: project.source_text(path)
                for path in (
                    Path(resource.real_path) for resource in project.get_python_files()
                )
            }

        moves = self._projection_lineages(declared_files)
        settled = sources()
        with project.source_view(
            declared_files=declared_files,
            additional_source_folders=None,
            analysis_files=None,
        ):
            authored = sources()
        u.Infra.preflight_semantic_import_graph(self, authored, settled, moves=moves)

    def _projection_calls_proved(
        self,
        planned: p.Infra.CodegenRepositoryPlanOutcome,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None,
    ) -> None:
        """Prove the answers of the utility subfacades.

        Only that form replaces inheritance by calls; any other facade keeps
        the order its class declares. An heir written after the calls changes
        no plan, so its overrides are read even when nothing is written.
        """
        utilities = u.Infra.facade_families()[c.Infra.FacadeFamily.U].directory
        if any(plan.path.parent.name == utilities for plan in planned.files):
            self._projection_lineages(declared_files)
        elif selection is None or selection[1] in {None, c.Infra.FacadeFamily.U}:
            self._projection_refused_sites(
                u.Infra.ignored_overrides(u.Infra.domain_lineages(self.rope_project))
            )

    def _projection_lineages(
        self, declared_files: tuple[p.Infra.CodegenFilePlan, ...]
    ) -> Mapping[Path, Path]:
        """Refuse a candidate whose classes would answer a member otherwise.

        Returns:
            The final path of each moved source, by its former path.

        """
        project = self.rope_project
        after = u.Infra.domain_lineages(project)
        moves = {
            plan.move_source: plan.path
            for plan in self._candidate_files
            if plan.move_source is not None
        }
        # A native move of a candidate-only resource has no physical
        # retirement, but its known destination still owns the declaration.
        for source, target in reversed(self._projection_moves):
            moves[source] = moves.get(target, target)
        # A projection may declare a destination even when its bytes already
        # match. Compare distinct views only, but always check existing heirs.
        if any(
            plan.move_source is not None or u.Infra.codegen_file_requires_effect(plan)
            for plans in (declared_files, self._candidate_files)
            for plan in plans
        ):
            with project.source_view(
                declared_files=declared_files,
                additional_source_folders=None,
                analysis_files=None,
            ):
                before = u.Infra.domain_lineages(project)
            # The earlier view may already show the resource at a virtual
            # destination. Both plans retain the same physical move witness.
            moves |= {
                plan.path: moves[origin]
                for plan in declared_files
                if (origin := plan.move_source) is not None and origin in moves
            }
            self._projection_refused_sites(
                u.Infra.domain_lineage_changes(before, after, moves)
            )
        self._projection_refused_sites(u.Infra.ignored_overrides(after))
        return moves

    def _projection_readers(self) -> bool:
        """Move every reader outside a domain from its parts to its facade.

        Two parts of one class become one base, and a base may now inherit the
        facade it stands beside: the inherited-bases owner settles both. Two
        domains that need each other have no such order: their owner divides
        them, and nothing of the plan is published before that.

        Returns:
            Whether a part of another domain adopted a facade.

        """
        root, project = self.repository_root, self.rope_project
        sources, facades, _kept, cycles = u.Infra.domain_reader_projection(
            project,
            root,
            u.Infra.domain_module_sources(root, source_project=project).paths,
        )
        self._projection_refused(self._projection_cycles(cycles))
        self._projection_sources(sources)
        for facade, name in facades.items():
            self._projection_sources(
                u.Infra.facade_inherited_base_sources(self.rope_project, facade, name)
            )
        families = {family.directory for family in u.Infra.facade_families().values()}
        return any(
            path.parent.name.startswith("_") and path.parent.name not in families
            for path in sources
        )

    def _projection_part_name(self, domain: Path, name: str) -> p.Result[bool]:
        """Free the facade's class name when one of its parts carries it.

        The part takes the facade name plus the stem of its own module. Every
        reference follows it, so a reader the facade cannot serve stays valid;
        the reader projection then hands the old name to the other readers.

        Returns:
            Success once no part of the domain carries the facade name.

        """
        project = self.rope_project
        declared = {
            owner.get_name(): path
            for directory in sorted({
                path.parent
                for path in (
                    Path(resource.real_path) for resource in project.get_python_files()
                )
                if path.is_relative_to(domain)
            })
            for path, owner in u.Infra.facade_component_declarations(project, directory)
        }
        source = declared.get(name)
        if source is None:
            return r[bool].ok(value=True)
        replacement = name + u.derive_class_stem(source.stem.replace("_", "-"))
        occupied = declared.get(replacement)
        if occupied is not None:
            return r[bool].fail(
                f"Domain part {source}:{name} cannot leave its facade name: "
                f"{occupied} already declares {replacement}"
            )
        scope = {
            path: text
            for path, text in (
                (path, project.source_text(path))
                for path in (
                    Path(resource.real_path) for resource in project.get_python_files()
                )
            )
            if name in text
        }
        declaration = next(
            node
            for node in ast.parse(scope[source]).body
            if isinstance(node, ast.ClassDef) and node.name == name
        )
        self._projection_sources({
            path: text
            for path, text in u.Infra.class_rename_sources(
                project, source, (declaration, replacement), scope
            ).items()
            if text != scope[path]
        })
        return r[bool].ok(value=True)

    def _projection_move(self, source: Path, target: Path) -> p.Result[bool]:
        """Stage one native module move over the current candidate.

        Returns:
            Success once the move and its consumers joined the candidate.

        """
        project = self.rope_project
        captured = {
            Path(resource.real_path): project.source_text(Path(resource.real_path))
            for resource in project.get_python_files()
        }
        moved = u.Infra.plan_module_move(
            project,
            source,
            destination_file=target,
            inputs=(
                captured,
                tuple(project.source_state(path, required=False) for path in captured),
                self._candidate_files,
            ),
        )
        if moved.failure:
            return r[bool].from_failure(moved)
        self._projection_stage(moved.value)
        self._projection_moves.append((source, target))
        return r[bool].ok(value=True)

    def domain_owner_projection(
        self,
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        initializer: p.Infra.SourceInitializerPlanner,
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None = None,
    ) -> p.Infra.CodegenRepositoryPlanOutcome:
        """Relocate each private family domain's owner into its composing module.

        Composed-part publication is single-owner: the public name of a private
        ``_x`` domain is published by the sibling module ``x.py`` that composes
        its parts by native MRO. Moving an authored owner there transforms
        sources, which ``make mod`` owns; generation only renders the family
        facades.

        Returns:
            The source effects of every seeded and rendered selected domain owner.

        """
        self._refusals.clear()
        self._projection_moves.clear()
        planned = self._projection_owners(declared_files, initializer, selection)
        self._projection_calls_proved(planned, declared_files, selection)
        return planned

    def _projection_owners(
        self,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        initializer: p.Infra.SourceInitializerPlanner,
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None,
    ) -> p.Infra.CodegenRepositoryPlanOutcome:
        """Settle every selected domain owner over the declared sources.

        Returns:
            The source effects of every seeded and rendered selected domain owner.

        Raises:
            ValueError: If selection leaves the workspace or has no native owner.

        """
        root, project = self.repository_root, self.rope_project
        layout = self.layout(root)
        project.validate(project.root)
        self.bind_candidate(declared_files=declared_files)
        original = {plan.path: plan for plan in declared_files}
        paths = tuple(
            path
            for path in (
                Path(resource.real_path) for resource in project.get_python_files()
            )
            if path.is_relative_to(root)
        )
        families = u.Infra.facade_families()
        if selection is not None:
            destination, selected = selection
            if not destination.is_relative_to(root):
                message = f"domain selection leaves workspace: {destination}"
                raise ValueError(message)
            if selected is not None:
                elected = u.Infra.facade_module_path(
                    destination.parent, selected.value, project=project
                )
                if elected is None or (
                    elected.success and elected.value != destination
                ):
                    message = f"domain selection has no matching facade: {destination}"
                    raise ValueError(message)
                if elected.failure:
                    u.Infra.codegen_raise_failure(destination, elected)
                families = {selected.value: families[selected.value]}
            elif destination.name != c.Infra.INIT_PY or destination not in paths:
                message = f"domain selection has no native initializer: {destination}"
                raise ValueError(message)
        packages = (
            (selection[0].parent,)
            if selection is not None and selection[1] is not None
            else sorted({
                path.parent
                for path in paths
                if path.name == c.Infra.INIT_PY
                and (
                    selection is None or path.parent.is_relative_to(selection[0].parent)
                )
            })
        )
        for package in packages:
            layers = []
            for family in families.values():
                directory = package / family.directory
                if not project.source_query(directory, "isdir"):
                    continue
                domains = {
                    parent
                    for path in paths
                    if path.is_relative_to(directory)
                    for parent in path.parents
                    if parent != directory
                    and parent.is_relative_to(directory)
                    and all(
                        part.startswith("_")
                        for part in parent.relative_to(directory).parts
                    )
                }
                with project.source_view(
                    declared_files=(), additional_source_folders=None
                ):
                    observed = self._projection_observed(directory, domains)
                layers.append((directory, family, domains, observed))
            self._projection_domains(
                layers, initializer=initializer, selection=selection
            )
        return m.Infra.CodegenRepositoryPlanOutcome(
            repository=layout.project_name if layout is not None else root.as_posix(),
            files=tuple(
                plan
                for plan in self._candidate_files
                if original.get(plan.path) != plan
            ),
            refusals=self._projection_refusals(),
        )

    def _projection_observed(
        self, directory: Path, domains: AbstractSet[Path]
    ) -> dict[Path, Sequence[tuple[Path, str]]]:
        """Observe the owner of every domain the bound source view contains.

        A nested domain is owned beside it, so the declarations of its own
        parent are read before the ones of the family directory. The facade of
        that parent composes the nested parts too, and never owns them; nor
        does the facade of a nested domain own the outer one. A utility part
        that writes operations stays a part beside a nested domain that it does
        not compose: an authored operation never stands beside generated calls.

        Returns:
            The observed owners of the present domains.

        """
        project = self.rope_project
        family = u.Infra.facade_component_declarations(project, directory)
        utilities = u.Infra.facade_families()[c.Infra.FacadeFamily.U].directory

        def stays_a_part(domain: Path, target: Path, name: str) -> bool:
            nested = [
                part
                for item in domains
                if item.parent == domain
                for _path, part in u.Infra.facade_component_declarations(project, item)
            ]
            return domain.parent.name == utilities and any(
                path == target
                and part.get_name() == name
                and part.get_scope().get_defined_names()
                and any(item not in part.get_mro() for item in nested)
                for path, part in u.Infra.facade_component_declarations(project, domain)
            )

        return {
            domain: [
                (path, name)
                for path, name in u.Infra.facade_domain_owner_observation(
                    project,
                    domain,
                    family
                    if domain.parent == directory
                    else (
                        *u.Infra.facade_component_declarations(project, domain.parent),
                        *(
                            (path, owner)
                            for path, owner in family
                            if path
                            != domain.parent.parent
                            / f"{domain.parent.name.lstrip('_')}{c.Infra.EXT_PYTHON}"
                        ),
                    ),
                )
                if path.parent != domain
                or not (
                    project.source_query(domain / f"_{path.stem}", "isdir")
                    or stays_a_part(domain, path, name)
                )
            ]
            for domain in sorted(domains)
            if project.source_query(domain, "isdir")
        }

    def _projection_family(
        self,
        item: tuple[Path, str, p.Infra.FacadeFamily],
        *,
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None,
    ) -> None:
        """Plan one facade family of one package."""
        package, letter, family = item
        selected = c.Infra.FacadeFamily(letter)
        if (
            selection is not None
            and selection[1] is not None
            and (package != selection[0].parent or selected is not selection[1])
        ):
            return
        directory = package / family.directory
        if not self.rope_project.source_query(directory, "isdir"):
            return
        self._projection_directory((package, directory, letter))

    def _projection_directory(self, item: tuple[Path, Path, str]) -> None:
        """Plan one family directory."""
        package, directory, letter = item
        project = self.rope_project
        selected = c.Infra.FacadeFamily(letter)
        elected = u.Infra.facade_module_path(package, letter, project=project)
        if elected is None:
            if u.Infra.facade_component_declarations(project, directory):
                u.Infra.codegen_raise_failure(
                    directory,
                    r[tuple[p.Infra.CodegenFilePlan, ...]].fail(
                        f"Family declarations have no facade: {directory}"
                    ),
                )
            return
        if elected.failure:
            u.Infra.codegen_raise_failure(directory, elected)
        self._projection_finish((directory, elected.value, selected))

    def _projection_domains(
        self,
        layers: Sequence[
            tuple[
                Path,
                p.Infra.FacadeFamily,
                AbstractSet[Path],
                Mapping[Path, Sequence[tuple[Path, str]]],
            ]
        ],
        *,
        initializer: p.Infra.SourceInitializerPlanner,
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None,
    ) -> None:
        """Seed and render one package's domains from the deepest level upward.

        A layer is one family directory, its domains and the owners the original
        source declares for them. A domain the candidate creates has none to
        preserve, so its owner is observed when its level comes, beside the
        facades its nested domains gained. The families share each level: one
        export pass serves all of them.
        """
        depths = {
            len(domain.parts) for _, _, domains, _ in layers for domain in domains
        }
        for depth in sorted(depths, reverse=True):
            cohort: list[
                tuple[Path, Path, p.Infra.FacadeFamily, Sequence[tuple[Path, str]]]
            ] = []
            for directory, family, domains, observed in layers:
                level = {domain for domain in domains if len(domain.parts) == depth}
                owners = {
                    **self._projection_observed(directory, level - observed.keys()),
                    **{domain: observed[domain] for domain in level & observed.keys()},
                }
                cohort.extend(
                    (domain, directory, family, owners[domain])
                    for domain in sorted(owners)
                    if u.Infra.facade_component_declarations(self.rope_project, domain)
                )
            if cohort:
                self._projection_depth(
                    tuple(cohort), initializer=initializer, selection=selection
                )

    def _projection_depth(
        self,
        cohort: tuple[
            tuple[Path, Path, p.Infra.FacadeFamily, Sequence[tuple[Path, str]]], ...
        ],
        *,
        initializer: p.Infra.SourceInitializerPlanner,
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None,
    ) -> None:
        """Seed one same-depth cohort, refresh exports, then render its domains."""
        seeds: list[tuple[Path, Path, str]] = []
        for item in cohort:
            seeded = self._projection_seed(item)
            if seeded.failure:
                u.Infra.codegen_raise_failure(item[1], seeded)
            seeds.append(seeded.value)
        self._projection_exports(
            cohort[0][1].parent, initializer=initializer, selection=selection
        )
        settled = True
        for (_, _, family, _), (domain, target, name) in zip(
            cohort, seeds, strict=True
        ):
            settled &= self._projection_domain(
                domain, (target, name), c.Infra.FacadeFamily(family.letter)
            )
            self._projection_sources(
                u.Infra.facade_inherited_base_sources(self.rope_project, target, name)
            )
        if not settled:
            self._projection_adoptions_refused()

    def _projection_domain(
        self, domain: Path, owner: tuple[Path, str], family: c.Infra.FacadeFamily
    ) -> bool:
        """Render one domain owner in the form its family needs.

        A utility part is reached by a call, so the subfacade beside the family
        opens it only then. A domain inside a private folder is already behind
        that call, and the other families declare: those owners inherit.
        An existing domain with no publishable call keeps its source and reports
        the refusal. A new or changed public surface must have a valid projection
        before its coupled source effects can be published: the caller stops the
        run once it met every domain of the cohort.
        The renderer is imported by its class: it must run while the utility
        facade it writes does not compose it yet.

        Returns:
            Whether the domain has no refused adoption.

        """
        target, name = owner
        project = self.rope_project
        composed = partial(
            u.Infra.facade_component_source,
            project,
            target,
            domain,
            family=family,
            owner_name=name,
        )
        if (
            family is not c.Infra.FacadeFamily.U
            or target.parent.name != u.Infra.facade_families()[family].directory
        ):
            rendered = composed()
        else:
            renderer = FlextInfraUtilitiesFacadeOperations
            pilot = renderer.engine_domain(project, domain)
            if pilot:
                engines = renderer.engine_sources(project, domain)
                if engines.failure:
                    u.Infra.codegen_raise_failure(domain, engines)
                if engines.value:
                    self._projection_sources(engines.value)
            adopts = {
                domain if plan.path == target else plan.path
                for plan in self._candidate_files
                if (plan.path == target and plan.before.content is None)
                or (
                    plan.move_source is not None
                    and plan.path.is_relative_to(domain)
                    and not plan.move_source.is_relative_to(domain)
                )
            }
            rendered = renderer.facade_operation_source(
                project,
                target,
                domain,
                name,
                adopts=adopts,
            )
            if pilot and rendered.failure:
                u.Infra.codegen_raise_failure(domain, rendered)
            form = (
                renderer.subfacade_form(project, target, domain, name)
                if rendered.failure
                else "calls"
            )
            if form != "calls":
                self._refusals[domain] = str(rendered.error)
                return not adopts
        if rendered.failure:
            u.Infra.codegen_raise_failure(domain, rendered)
        self._projection_sources({target: rendered.value})
        return True

    def _projection_finish(
        self,
        item: tuple[Path, Path, c.Infra.FacadeFamily],
    ) -> None:
        """Render the generated family facade.

        A family facade reads declarations and declaring packages, never the
        planned initializers, so the run refreshes exports once, after every
        family is rendered.
        """
        directory, destination, selected = item
        rendered = u.Infra.facade_component_source(
            self.rope_project, destination, directory, family=selected
        )
        if rendered.failure:
            u.Infra.codegen_raise_failure(destination, rendered)
        self._projection_sources({destination: rendered.value})

    def _projection_exports(
        self,
        scope: Path,
        *,
        initializer: p.Infra.SourceInitializerPlanner,
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None,
    ) -> None:
        """Stage the initializer exports of the current candidate."""
        exports = initializer(
            self.repository_root,
            declared_files=self._candidate_files,
            snapshot=self.snapshot,
            selection=selection,
        )
        if exports.failure:
            u.Infra.codegen_raise_failure(scope, exports)
        self._projection_stage(exports.value)

    def _projection_stage(self, plans: Sequence[p.Infra.CodegenFilePlan]) -> None:
        """Advance the existing candidate while preserving physical witnesses."""
        self.bind_candidate(
            declared_files=u.Infra.codegen_compose_file_plans(
                (*self._candidate_files, *plans), ordered=True
            )
        )

    def _projection_sources(self, sources: Mapping[Path, str]) -> None:
        """Compose sources through the existing authenticated plan owner."""
        project = self.rope_project
        plans = u.Infra.workspace_declared_sources(
            Path(project.root.real_path),
            (),
            sources,
            source_project=project,
        )
        self._projection_stage(tuple(plan for plan in plans if plan.path in sources))

    def _projection_seed(
        self,
        item: tuple[Path, Path, p.Infra.FacadeFamily, Sequence[tuple[Path, str]]],
    ) -> p.Result[tuple[Path, Path, str]]:
        """Preserve observed ownership while following authenticated source moves.

        Returns:
            The seeded domain, its destination module and its owner class name.

        """
        domain, directory, family, observed = item
        target = domain.parent / f"{domain.name.lstrip('_')}.py"
        owners = self._projection_seed_owners(domain, target, observed)
        if owners.failure:
            return r[tuple[Path, Path, str]].from_failure(owners)
        named = (
            self._projection_seed_move(domain, directory, target, owners.value[0])
            if owners.value
            else self._projection_seed_create(domain, directory, family, target)
        )
        if named.failure:
            return r[tuple[Path, Path, str]].from_failure(named)
        return r[tuple[Path, Path, str]].ok((domain, target, named.value))

    def _projection_seed_owners(
        self,
        domain: Path,
        target: Path,
        observed: Sequence[tuple[Path, str]],
    ) -> p.Result[Sequence[tuple[Path, str]]]:
        """Elect the native owner of a domain whose destination the candidate created.

        Returns:
            The observed owners, or the elected owner of a created destination.

        """
        result_type = r[Sequence[tuple[Path, str]]]
        if len(observed) > 1:
            return result_type.fail(
                f"Competing native domain owners: {domain}: {observed}"
            )
        candidate = {plan.path: plan for plan in self._candidate_files}
        created = candidate.get(target)
        if created is None or created.before.content is not None:
            return result_type.ok(observed)
        origin = candidate.get(observed[0][0]) if observed else None
        if observed and (origin is None or origin.desired_content is not None):
            return result_type.ok(observed)
        elected = u.Infra.family_subfacade_owners(self.rope_project, domain)
        if (
            len(elected) != 1
            or elected[0][0] != target
            or (observed and elected[0][1] != observed[0][1])
        ):
            return result_type.fail(
                f"Recorded domain destination has no native ownership: {target}"
            )
        return result_type.ok(elected)

    def _projection_seed_move(
        self,
        domain: Path,
        directory: Path,
        target: Path,
        owner: tuple[Path, str],
    ) -> p.Result[str]:
        """Follow an owned domain to its destination through a native module move.

        Returns:
            The preserved owner class name.

        """
        previous, name = owner
        if (
            previous == directory / c.Infra.IMPORT_LAW_FAMILY_BASE_FILE
            and previous != target
        ):
            return r[str].fail(f"Root family base cannot move to a domain: {domain}")
        if previous != target:
            moved = self._projection_move(previous, target)
            if moved.failure:
                return r[str].from_failure(moved)
        return r[str].ok(name)

    def _projection_seed_create(
        self,
        domain: Path,
        directory: Path,
        family: p.Infra.FacadeFamily,
        target: Path,
    ) -> p.Result[str]:
        """Render the owner skeleton of an unowned domain destination.

        Returns:
            The derived owner class name.

        """
        project = self.rope_project
        if project.source_query(target, "exists"):
            return r[str].fail(f"Domain destination has unrelated ownership: {target}")
        prefix = u.Infra.project_prefix(target, source_project=project)
        if not prefix:
            return r[str].fail(f"Domain has no native project identity: {domain}")
        module = project.get_pymodule(
            project.get_folder(
                domain.relative_to(Path(project.root.real_path)).as_posix()
            )
        )
        documentation = module.get_doc()
        if not documentation:
            return r[str].fail(f"Domain has no declared documentation: {domain}")
        name = (
            prefix
            + family.suffix
            + u.derive_class_stem(
                "-".join(
                    part.lstrip("_").replace("_", "-")
                    for part in domain.relative_to(directory).parts
                )
            )
        )
        freed = self._projection_part_name(domain, name)
        if freed.failure:
            return r[str].from_failure(freed)
        rendered = u.Infra.generate_module_skeleton(
            context=m.Infra.ModuleSkeletonRenderContext(
                class_name=name,
                base_class=None,
                base_module=None,
                docstring=documentation,
            )
        )
        if rendered.failure:
            return r[str].from_failure(rendered)
        self._projection_sources({target: rendered.value})
        return r[str].ok(name)

    rope_repository_root_override: Annotated[
        Path | None,
        m.Field(description="Optional Rope project root; defaults to repository_root"),
    ] = None

    _projection_moves: list[tuple[Path, Path]] = m.PrivateAttr(default_factory=list)
    _refusals: MutableMapping[Path, str] = m.PrivateAttr(default_factory=dict)
    _codegen_projects: tuple[p.Infra.ProjectInfo, ...] | None = m.PrivateAttr(
        default_factory=lambda: None,
    )
    _project_layout_cache: MutableMapping[str, p.Infra.RopeProjectLayout | None] = (
        m.PrivateAttr(default_factory=dict)
    )
    _package_context_cache: MutableMapping[str, p.Infra.LazyInitPackageContext] = (
        m.PrivateAttr(default_factory=dict)
    )
    _module_policy_cache: MutableMapping[
        tuple[str, str, str],
        p.Infra.NamespaceModulePolicy,
    ] = m.PrivateAttr(default_factory=dict)
    _module_convention_cache: MutableMapping[str, p.Infra.RopeModuleConvention] = (
        m.PrivateAttr(default_factory=dict)
    )
    _module_object_cache: MutableMapping[
        tuple[str, bool, frozenset[str] | None],
        tuple[p.Infra.Object, ...],
    ] = m.PrivateAttr(default_factory=dict)

    @override
    def model_post_init(self, __context: Mapping[str, t.Scalar] | None, /) -> None:
        """Resolve the canonical Rope root once for the full session."""
        super().model_post_init(__context)
        self._rope_repository_root = (
            self.rope_repository_root_override
            or u.Infra.rope_repository_root(self.repository_root)
        )

    @classmethod
    def open_workspace(
        cls,
        repository_root: Path,
        *,
        rope_repository_root: Path | None = None,
        source_project: p.Infra.RopeProject | None = None,
        workspace_index: p.Infra.RopeWorkspaceIndex | None = None,
        snapshot: p.Infra.WorkspaceSnapshot | None = None,
    ) -> Self:
        """Create one ready-to-use Rope workspace session.

        The caller owns this session's lifetime. Explicitly supplied projects
        and indexes are borrowed; independent invocations never share state.

        Returns:
            The resulting ``Self``.

        Raises:
            ValueError: If an explicit source project does not match the
                declared workspace root, or an index is reused without it.

        """
        # Scan policy is owned only by the
        # validated config singleton, never copied into a session.
        resolved_rope_root = rope_repository_root or u.Infra.rope_repository_root(
            repository_root,
        )
        workspace = cls(
            repository_root=repository_root,
            rope_repository_root_override=resolved_rope_root,
        )
        if source_project is not None:
            if Path(source_project.root.real_path) != Path(
                source_project.fscommands.realpath(str(resolved_rope_root))
            ):
                msg = "Rope source project does not match the declared workspace root"
                raise ValueError(msg)
            workspace._rope_project = source_project
            workspace._view_project = source_project
            workspace._owns_rope_project = False
        if snapshot is not None:
            workspace._snapshot = snapshot
        if workspace_index is not None:
            if source_project is None:
                msg = "Rope structural index reuse requires its source project"
                raise ValueError(msg)
            workspace._workspace_index = workspace_index
        _ = workspace.rope_project
        return workspace

    @override
    def execute(self) -> p.Result[p.Infra.RopeWorkspaceSession]:
        """Materialize the public Rope session snapshot.

        Returns:
            The resulting ``p.Result[p.Infra.RopeWorkspaceSession]``.

        """
        snapshot: p.Infra.RopeWorkspaceSession = self.session_snapshot()
        return r[p.Infra.RopeWorkspaceSession].ok(snapshot)

    def session_snapshot(self) -> p.Infra.RopeWorkspaceSession:
        """Return the current public Rope session state.

        Returns:
            The current public Rope session state.

        """
        return m.Infra.RopeWorkspaceSession.model_validate({
            "repository_root": (self.repository_root),
            "rope_repository_root": (self._rope_repository_root),
            "workspace_index": (self.workspace_index),
        })

    def bind_candidate(
        self,
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        additional_source_folders: t.StrTuple | None = None,
    ) -> None:
        """Advance this session to authenticated planned bytes without disk effects.

        Native source views remain bound until the session closes, so the next
        phase evolves the current candidate rather than reopening the original
        project. The native project owns resource notifications and inference
        invalidation; this method updates the DSL's derived query state. Callers
        re-elect native objects after binding rather than retaining an earlier
        view's inference objects as current declarations.

        Args:
            declared_files: Complete file declarations of the next candidate.
            additional_source_folders: Explicit roots, or the currently elected roots.

        Raises:
            ValueError: More than one declaration targets the same resource.

        """
        project = self.rope_project
        current_folders = tuple(folder.path for folder in project.get_source_folders())
        folders = (
            current_folders
            if additional_source_folders is None
            else additional_source_folders
        )
        if (
            self._candidate_scope is not None
            and declared_files == self._candidate_files
            and folders == self._candidate_source_folders
        ):
            return
        previous = {plan.path: plan for plan in self._candidate_files}
        prospective = {plan.path: plan for plan in declared_files}
        if len(prospective) != len(declared_files):
            message = "candidate contains multiple declarations for one resource"
            raise ValueError(message)
        changed = tuple(
            sorted(
                path
                for path in previous.keys() | prospective.keys()
                if previous.get(path) != prospective.get(path)
            )
        )
        index = self._workspace_index
        if (
            index is not None
            and changed
            and (self._module_object_cache or self._module_policy_cache)
        ):
            first = next(
                (
                    entry.module_name
                    for entry in index.modules_by_path.values()
                    if entry.module_name
                ),
                "",
            )
            if first:
                self.import_dependents(first)
        imports = dict(self._import_dependents_index or {})
        affected = self._candidate_dependents(index, changed, imports)
        scope = self._candidate_scope
        if scope is None:
            scope = ExitStack()
        scope.enter_context(
            project.source_view(
                declared_files=declared_files,
                additional_source_folders=folders,
            )
        )
        self._candidate_scope = scope
        self._candidate_files = declared_files
        self._candidate_source_folders = folders
        self._view_project = project
        if current_folders != tuple(
            folder.path for folder in project.get_source_folders()
        ):
            # A new native import-root election affects every namespace query.
            # The source-view owner has already notified its observers.
            self.refresh(validate_project=False)
            return
        if index is not None:
            self._workspace_index = u.Infra.index_rope_workspace(
                self.snapshot,
                self.repository_root,
                project=project,
                refresh=(index, changed),
            )
        if self._import_dependents_index is not None:
            self._refresh_candidate_imports(changed)
            affected.update(
                self._candidate_dependents(
                    self._workspace_index,
                    changed,
                    self._import_dependents_index,
                )
            )
        self._invalidate_candidate_queries(affected, changed, previous_index=index)

    @staticmethod
    def _candidate_dependents(
        index: p.Infra.RopeWorkspaceIndex | None,
        changed: Sequence[Path],
        imports: Mapping[str, tuple[Path, ...]],
    ) -> set[Path]:
        """Close source changes through the existing native import query index.

        Returns:
            Changed resources and consumers of their elected namespaces.

        """
        affected = set(changed)
        pending = list(changed)
        while pending and index is not None:
            path = pending.pop()
            entry = index.modules_by_path.get(str(path))
            if entry is None or not entry.module_name:
                continue
            namespace = entry.module_name.partition(".")[0]
            for target, consumers in imports.items():
                if target != namespace and not target.startswith(f"{namespace}."):
                    continue
                for consumer in consumers:
                    if consumer not in affected:
                        affected.add(consumer)
                        pending.append(consumer)
        return affected

    def _refresh_candidate_imports(self, changed: Sequence[Path]) -> None:
        """Replace only changed sources in the existing native import index."""
        index = self._import_dependents_index
        if index is None:
            return
        selected = frozenset(changed)
        updated = {
            target: {path for path in consumers if path not in selected}
            for target, consumers in index.items()
        }
        for path in changed:
            if self.module(path) is None or self.resource(path) is None:
                continue
            for target in self.semantic(path).semantic_imports.values():
                if target:
                    updated.setdefault(target, set()).add(path)
        self._import_dependents_index = {
            target: tuple(sorted(consumers))
            for target, consumers in updated.items()
            if consumers
        }

    def _invalidate_candidate_queries(
        self,
        affected: set[Path],
        changed: Sequence[Path],
        *,
        previous_index: p.Infra.RopeWorkspaceIndex | None,
    ) -> None:
        """Discard per-view facts while retaining unchanged structural entries."""
        affected_names = {str(path) for path in affected}
        metadata_roots = {
            path.parent for path in changed if path.name == c.PYPROJECT_FILENAME
        }
        affected_names.update(
            str(entry.file_path)
            for index in (previous_index, self._workspace_index)
            if index is not None
            for entry in index.modules_by_path.values()
            if entry.project_root in metadata_roots
        )
        roots = self._invalidation_roots(affected_names, previous_index)
        roots.update(metadata_roots)
        for root in roots:
            self._project_layout_cache.pop(str(root), None)
        if affected and not roots:
            self._project_layout_cache.clear()
        self._invalidate_module_caches(affected_names)
        self._invalidate_package_contexts(changed, metadata_roots)
        for path in affected_names:
            self._resource_cache.pop(path, None)
        if changed:
            # This legacy query is global. Its owner must rebuild its derived
            # occurrence facts; it is not the native structural/module index.
            self._name_index = None
        if self._codegen_projects_stale(changed, previous_index):
            self._codegen_projects = None

    def _invalidation_roots(
        self,
        affected_names: set[str],
        previous_index: p.Infra.RopeWorkspaceIndex | None,
    ) -> set[Path]:
        """Collect project roots owning any affected module.

        Returns:
            The project roots whose layout facts are stale.

        """
        roots: set[Path] = set()
        for index in (previous_index, self._workspace_index):
            if index is None:
                continue
            roots.update(
                entry.project_root
                for path in affected_names
                if (entry := index.modules_by_path.get(path)) is not None
                and entry.project_root is not None
            )
        return roots

    def _invalidate_module_caches(self, affected_names: set[str]) -> None:
        """Drop module-object, policy and convention facts of affected modules."""
        for key in tuple(self._module_object_cache):
            # Reference counts/sites are workspace-wide facts: a changed use
            # affects a provider even when its own declaration is unchanged.
            if key[0] in affected_names or key[2] != frozenset():
                del self._module_object_cache[key]
        for key in tuple(self._module_policy_cache):
            if key[0] in affected_names:
                del self._module_policy_cache[key]
        for key in tuple(self._module_convention_cache):
            if any(key.startswith(f"{path}::") for path in affected_names):
                del self._module_convention_cache[key]

    def _invalidate_package_contexts(
        self,
        changed: Sequence[Path],
        metadata_roots: set[Path],
    ) -> None:
        """Drop package-context facts under changed directories or metadata roots."""
        directories = {path.parent for path in changed}
        for key in tuple(self._package_context_cache):
            package = Path(key)
            if any(
                directory.is_relative_to(package) for directory in directories
            ) or any(package.is_relative_to(root) for root in metadata_roots):
                del self._package_context_cache[key]

    def _codegen_projects_stale(
        self,
        changed: Sequence[Path],
        previous_index: p.Infra.RopeWorkspaceIndex | None,
    ) -> bool:
        """Decide whether derived codegen projects must be rebuilt.

        Returns:
            Whether the codegen project cache is stale.

        """
        return bool(changed) and (
            previous_index is None
            or self._workspace_index is not previous_index
            or any(
                path.suffix not in c.Infra.PYTHON_SOURCE_SUFFIXES for path in changed
            )
        )

    def refresh(
        self,
        *,
        preserve_indexes: bool = False,
        validate_project: bool = True,
    ) -> p.Infra.RopeWorkspaceSession:
        """Invalidate Rope caches without reopening the Rope project.

        ``preserve_indexes=True`` is reserved for flows that temporarily wrote
        files and already restored the original on-disk content before the
        refresh runs. ``validate_project=False`` is used after those reverted
        previews or an authenticated native source-view transition whose own
        resource observers already ran; neither needs another physical rescan.
        Normal refresh also begins a new physical source epoch, invalidates
        module inventory and project discovery;
        reverted previews retain those unchanged indexes. Layouts always
        invalidate.

        Returns:
            The resulting ``p.Infra.RopeWorkspaceSession``.

        """
        if not preserve_indexes:
            if self._rope_project is not None:
                self._rope_project.rescan_sources()
            if self._snapshot is not None:
                self._snapshot.python_files.clear()
                self._snapshot.directory_facts.clear()
        if validate_project and self._rope_project is not None:
            self._rope_project.validate()
        self._package_context_cache.clear()
        self._module_policy_cache.clear()
        self._module_convention_cache.clear()
        self._module_object_cache.clear()
        self._resource_cache.clear()
        self._project_layout_cache.clear()
        if not preserve_indexes:
            self._workspace_index = None
            self._codegen_projects = None
            self._name_index = None
            self._import_dependents_index = None
        return self.session_snapshot()

    def reload(self) -> p.Infra.RopeWorkspaceSession:
        """Reopen the shared Rope project and drop all transient caches.

        Returns:
            The resulting ``p.Infra.RopeWorkspaceSession``.

        """
        self.close()
        _ = self.rope_project
        return self.session_snapshot()

    def projects(self) -> Sequence[p.Infra.ProjectInfo]:
        """Return the canonical codegen project selection for this workspace.

        Returns:
            The canonical codegen project selection for this workspace.

        """
        if self._codegen_projects is None:
            projects_result = u.Infra.projects(
                self.repository_root, source_project=self.rope_project
            )
            self._codegen_projects = tuple(projects_result.unwrap())
        return self._codegen_projects

    def layout(self, project_root: Path) -> p.Infra.RopeProjectLayout | None:
        """Return one centralized project layout contract for codegen pipelines.

        Returns:
            One centralized project layout contract for codegen pipelines.

        """
        resolved_root = self._source_path(project_root)
        cache_key = str(resolved_root)
        if cache_key not in self._project_layout_cache:
            self._project_layout_cache[cache_key] = u.Infra.layout(
                resolved_root, rope_project=self.rope_project
            )
        return self._project_layout_cache[cache_key]

    def package_context(self, package_dir: Path) -> p.Infra.LazyInitPackageContext:
        """Return one centralized lazy-init package context for a package dir.

        Returns:
            One centralized lazy-init package context for a package dir.

        """
        resolved_dir = self._source_path(package_dir)
        cache_key = str(resolved_dir)
        if cache_key in self._package_context_cache:
            return self._package_context_cache[cache_key]
        package_entry = self.package(resolved_dir)
        init_path = resolved_dir / c.Infra.INIT_PY
        current_pkg = package_entry.package_name if package_entry is not None else ""
        init_resource = self.resource(init_path)
        generated_init = init_resource is not None and init_resource.read().startswith(
            c.Infra.AUTOGEN_MARKER,
        )
        context = m.Infra.LazyInitPackageContext(
            pkg_dir=resolved_dir,
            init_path=init_path,
            current_pkg=current_pkg,
            surface=current_pkg.split(".", maxsplit=1)[0] if current_pkg else "",
            generated_init=generated_init,
            importable=bool(current_pkg)
            and all(
                part.isidentifier() and not iskeyword(part)
                for part in current_pkg.split(".")
            ),
        )
        self._package_context_cache[cache_key] = context
        return context

    def policy(
        self,
        file_path: Path,
        *,
        rel_path: Path | None = None,
        current_pkg: str = "",
    ) -> p.Infra.NamespaceModulePolicy:
        """Return the centralized naming policy for one module path.

        Returns:
            The centralized naming policy for one module path.

        """
        resolved_file = self._source_path(file_path)
        resolved_rel_path = (
            rel_path if rel_path is not None else Path(resolved_file.name)
        )
        cache_key = (str(resolved_file), str(resolved_rel_path), current_pkg)
        if cache_key in self._module_policy_cache:
            return self._module_policy_cache[cache_key]
        module_entry = self.module(resolved_file)
        project_root = (
            module_entry.project_root
            if module_entry is not None and module_entry.project_root is not None
            else u.Infra.project_root(resolved_file)
        )
        policy: p.Infra.NamespaceModulePolicy = u.Infra.policy(
            resolved_file,
            rope_project=self.rope_project,
            rel_path=resolved_rel_path,
            current_pkg=current_pkg,
            project_layout=self.layout(project_root)
            if project_root is not None
            else None,
        )
        self._module_policy_cache[cache_key] = policy
        return policy

    def convention(
        self,
        file_path: Path,
        *,
        rel_path: Path | None = None,
    ) -> p.Infra.RopeModuleConvention:
        """Return one unified project/package/module convention contract.

        Returns:
            One unified project/package/module convention contract.

        """
        resolved_file = self._source_path(file_path)
        cache_key = f"{resolved_file}::{rel_path or ''}"
        if cache_key in self._module_convention_cache:
            return self._module_convention_cache[cache_key]
        module_entry = self.module(resolved_file)
        package_dir = (
            self._source_path(module_entry.package_dir)
            if module_entry is not None
            else resolved_file.parent
        )
        resolved_rel_path = (
            rel_path
            if rel_path is not None
            else resolved_file.relative_to(package_dir)
            if resolved_file.is_relative_to(package_dir)
            else Path(resolved_file.name)
        )
        package_context = self.package_context(package_dir)
        policy = self.policy(
            resolved_file,
            rel_path=resolved_rel_path,
            current_pkg=package_context.current_pkg,
        )
        project_root = (
            module_entry.project_root
            if module_entry is not None and module_entry.project_root is not None
            else u.Infra.project_root(resolved_file)
        )
        project_layout = self.layout(project_root) if project_root is not None else None
        convention = m.Infra.RopeModuleConvention.model_validate({
            "file_path": (resolved_file),
            "relative_path": (resolved_rel_path),
            "module_name": (
                module_entry.module_name
                if module_entry is not None
                else resolved_file.stem
            ),
            "package_name": (package_context.current_pkg),
            "package_dir": (package_dir),
            "package_context": (package_context),
            "module_policy": (policy),
            "project_layout": (project_layout),
        })
        self._module_convention_cache[cache_key] = convention
        return convention

    def exports(
        self,
        file_path: Path,
        *,
        export_options: p.Infra.ExportOptions | None = None,
    ) -> Sequence[str]:
        """Return public export names for one module path from its parsed source.

        Returns:
            Public export names for one module path.

        """
        return u.Infra.module_export_names_source(
            u.Infra.resolve_pymodule(
                self.rope_project,
                u.Infra.require_file_resource(self.resource(file_path), file_path),
            ),
            export_options=export_options,
        )

    def close(self) -> None:
        """Close the shared Rope project and clear transient caches."""
        self.release_candidate()
        if self._rope_project is not None:
            if self._owns_rope_project:
                self._rope_project.close()
            self._rope_project = None
        self._view_project = None
        if self._snapshot_scope is not None:
            self._snapshot_scope.close()
            self._snapshot_scope = None
            self._snapshot = None
        self._workspace_index = None
        self._codegen_projects = None
        self._project_layout_cache.clear()
        self._package_context_cache.clear()
        self._module_policy_cache.clear()
        self._module_convention_cache.clear()
        self._module_object_cache.clear()
        self._resource_cache.clear()
        self._name_index = None
        self._import_dependents_index = None

    def __enter__(self) -> Self:
        """Open the Rope project on context-manager entry.

        Returns:
            The resulting ``Self``.

        """
        _ = self.rope_project
        return self

    def __exit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc: BaseException | None,
        _tb: TracebackType | None,
    ) -> None:
        """Close the Rope project on context-manager exit."""
        self.release_candidate(_exc_type, _exc, _tb)
        self.close()

    def objects(
        self,
        file_path: Path,
        *,
        include_local_scopes: bool = True,
        include_references: bool = True,
        reference_kinds: frozenset[str] | None = None,
    ) -> Sequence[p.Infra.Object]:
        """Return Rope-only discovered objects for one module path.

        Returns:
            Rope-only discovered objects for one module path.

        """
        resolved_file = self._source_path(file_path)
        cache_key = (
            str(resolved_file),
            include_local_scopes,
            reference_kinds if include_references else frozenset[str](),
        )
        if cache_key in self._module_object_cache:
            return self._module_object_cache[cache_key]
        objects = u.Infra.objects(
            self,
            resolved_file,
            include_local_scopes=include_local_scopes,
            include_references=include_references,
            reference_kinds=reference_kinds,
        )
        self._module_object_cache[cache_key] = objects
        return objects


__all__: Sequence[str] = ("FlextInfraRopeWorkspace",)
