"""CSV symbol plans delegated to Rope's identity-aware restructuring owner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import (
    Callable,
    Iterator,
    Mapping,
    MutableMapping,
    MutableSequence,
    Sequence,
)
from functools import partial
from hashlib import sha256
from pathlib import Path

from flext_infra import c, m, p, t, u


class FlextInfraCodemodRenameSymbols:
    """Supply domain decisions and translate rename plans into Rope constraints."""

    def __init__(self, decisions: Sequence[p.Infra.SemanticRenameDecision]) -> None:
        self.decisions = tuple(decisions)

    def rename_decision(
        self, declaration: p.Infra.Object
    ) -> p.Infra.SemanticRenameDecision | None:
        """Return the unique explicit decision for this introducing declaration.

        Returns:
            The domain decision, or no candidate when the domain declared none.

        Raises:
            ValueError: If the domain supplied competing decisions for one owner.

        """
        decisions = tuple(
            decision
            for decision in self.decisions
            if decision.declaration == declaration
        )
        if len(decisions) > 1:
            msg = f"competing semantic rename decisions: {declaration.scope_path}"
            raise ValueError(msg)
        return next(iter(decisions), None)

    @classmethod
    def inventoried_declaration(
        cls, workspace: p.Infra.RopeWorkspaceDsl, qualified_name: str
    ) -> p.Infra.Object:
        """Resolve an explicit identity through native bindings and actual inventory.

        Returns:
            The inventoried module, package initializer, or introducing callable.

        Raises:
            ValueError: If the identity is missing, inherited, or ambiguous.

        """
        module_resource = workspace.rope_project.find_module(qualified_name)
        if module_resource is not None:
            path = Path(module_resource.real_path).resolve()
            if not module_resource.is_folder() and path.name == c.Infra.INIT_PY:
                msg = (
                    "native initializer rename requires its package identity: "
                    f"{qualified_name}"
                )
                raise ValueError(msg)
            if module_resource.is_folder():
                path /= c.Infra.INIT_PY
            indexed = workspace.module(path)
            if indexed is None:
                msg = (
                    f"semantic rename requires an inventoried "
                    f"module file: {qualified_name}"
                )
                raise ValueError(msg)
            return m.Infra.Object(
                project=(u.Infra.project_root(path) or workspace.repository_root).name,
                file_path=str(path),
                line=0,
                name=qualified_name.rpartition(".")[2],
                kind="module",
                module_name=qualified_name,
                scope_path="",
            )
        owner, _, name = qualified_name.rpartition(".")
        binding = cls.resolve_member(workspace.rope_project, owner, name)
        module, _ = (
            binding.get_definition_location() if binding is not None else (None, None)
        )
        resource = module.get_resource() if module is not None else None
        if resource is None:
            msg = f"semantic rename has no inventoried source: {qualified_name}"
            raise ValueError(msg)
        if workspace.module(Path(resource.real_path)) is None:
            msg = (
                f"semantic rename target is not an elected source of this workspace: "
                f"{qualified_name} resolves to {resource.real_path}, which belongs to "
                "a declared member or an ignored path; run the plan from the "
                "owning repository root"
            )
            raise ValueError(msg)
        matches = tuple(
            item
            for item in workspace.objects(
                Path(resource.real_path), include_references=False
            )
            if f"{item.module_name}.{item.scope_path}" == qualified_name
            and item.kind in {"class", "method", "function"}
        )
        if len(matches) != 1:
            msg = f"semantic rename requires one introducing object: {qualified_name}"
            raise ValueError(msg)
        return matches[0]

    @classmethod
    def plan_native_candidates(
        cls,
        projects: Sequence[p.Infra.RopeProject],
        sources: Mapping[Path, str],
        decisions: Sequence[p.Infra.SemanticRenameDecision],
    ) -> tuple[Mapping[Path, str | None], tuple[tuple[Path, Path], ...]]:
        """Compose native class/callable/module/package effects across elected roots.

        Returns:
            Complete desired bytes and native moves, without performing effects.

        Raises:
            ValueError: If identity, input, destination, or independent edits conflict.

        """
        rewrites: MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]] = {}
        moves: dict[Path, Path] = {}
        selected: set[tuple[Path, str]] = set()
        cls._reject_overlapping_packages(decisions)
        for decision in decisions:
            cls._plan_native_decision(
                projects, sources, decision, selected, (rewrites, moves)
            )
        updates: dict[Path, str | None] = {}
        for path, edits in rewrites.items():
            if not edits:
                continue
            project = cls._native_producer(projects, path)
            updates[path] = u.Infra.content_change(
                project.get_resource(
                    path.relative_to(Path(project.root.real_path)).as_posix()
                ),
                sources[path],
                edits,
            ).new_contents
        for origin, target in moves.items():
            if target in updates:
                msg = f"native module destination also owns a content effect: {target}"
                raise ValueError(msg)
            updates[target] = updates.get(origin, sources[origin])
            updates[origin] = None
        return dict(sorted(updates.items())), tuple(sorted(moves.items()))

    @staticmethod
    def _reject_overlapping_packages(
        decisions: Sequence[p.Infra.SemanticRenameDecision],
    ) -> None:
        """Require a package rename to own no other selected identity.

        Raises:
            ValueError: If another selection lies inside a renamed package.

        """
        packages = tuple(
            (decision.declaration, Path(decision.declaration.file_path).resolve())
            for decision in decisions
            if decision.declaration.kind == "module"
            and Path(decision.declaration.file_path).name == c.Infra.INIT_PY
        )
        for declaration, path in packages:
            for other in decisions:
                for item in (other.declaration, *other.contracts):
                    other_path = Path(item.file_path).resolve()
                    if item != declaration and other_path.is_relative_to(path.parent):
                        msg = (
                            "native package rename requires separate virtual waves for "
                            f"overlapping selections: {path.parent} and {other_path}"
                        )
                        raise ValueError(msg)

    @staticmethod
    def _native_producer(
        projects: Sequence[p.Infra.RopeProject], path: Path
    ) -> p.Infra.RopeProject:
        """Elect the deepest project containing a native declaration.

        Returns:
            The owning Rope project.

        """
        return max(
            (
                project
                for project in projects
                if path.is_relative_to(Path(project.root.real_path))
            ),
            key=lambda project: len(Path(project.root.real_path).parts),
        )

    @classmethod
    def _plan_native_decision(
        cls,
        projects: Sequence[p.Infra.RopeProject],
        sources: Mapping[Path, str],
        decision: p.Infra.SemanticRenameDecision,
        selected: set[tuple[Path, str]],
        effects: tuple[
            MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]],
            MutableMapping[Path, Path],
        ],
    ) -> None:
        """Validate one introducing identity before planning its native effects.

        Raises:
            ValueError: If names, identities or callable contracts conflict.

        """
        if not decision.replacement_name.isidentifier():
            msg = "native rename requires one Python identifier"
            raise ValueError(msg)
        declaration = decision.declaration
        producer = cls._native_producer(projects, Path(declaration.file_path))
        signature = (
            cls._candidate_signature(producer, sources, declaration)
            if declaration.kind != "module"
            else None
        )
        for item in (declaration, *decision.contracts):
            identity = (Path(item.file_path).resolve(), item.scope_path)
            if identity in selected:
                msg = f"native rename repeats an introducing identity: {identity}"
                raise ValueError(msg)
            selected.add(identity)
            if (
                item != declaration
                and cls._candidate_signature(producer, sources, item, contract=True)
                != signature
            ):
                msg = f"semantic rename has incompatible contract: {identity}"
                raise ValueError(msg)
            cls._plan_native_item(
                u.Infra.binding_projects(producer, projects, Path(item.file_path)),
                sources,
                item,
                decision.replacement_name,
                effects,
            )

    @classmethod
    def _native_identifier_offset(
        cls,
        producer: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        item: p.Infra.Object,
        replacement: str,
    ) -> int | None:
        """Resolve the introducing identifier and reject occupied destinations.

        Returns:
            The native identifier offset, or no offset for module renames.

        Raises:
            ValueError: If the binding, destination or identifier is invalid.

        """
        if item.kind == "module":
            return None
        path = Path(item.file_path).resolve()
        identity = (path, item.scope_path)
        owner, _, name = item.scope_path.rpartition(".")
        owner = f"{item.module_name}.{owner}".rstrip(".")
        binding = cls.resolve_member(producer, owner, name)
        if binding is None:
            msg = f"declaration rename binding disappeared: {identity}"
            raise ValueError(msg)
        if cls.resolve_member(producer, owner, replacement) is not None:
            msg = f"declaration rename destination is occupied: {identity}"
            raise ValueError(msg)
        offset = u.Infra.find_identifier_offset_in_lines(
            sources[path].splitlines(keepends=True),
            line=item.line,
            symbol=item.name,
            pyname=binding,
        )
        if offset is None:
            msg = f"declaration rename has no identifier: {identity}"
            raise ValueError(msg)
        return offset

    @staticmethod
    def _native_rename_path(
        producer: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        item: p.Infra.Object,
        replacement: str,
    ) -> Path | None:
        """Validate a module rename and elect the resource Rope renames.

        A module outside the authenticated inventory is not governed source:
        the Git-owned inventory decides what may be renamed, so the item stays
        untouched instead of failing the whole campaign.

        Returns:
            The declaration file, a renamed package's folder, or ``None`` when
            the module is not governed.

        Raises:
            ValueError: If a module rename destination is occupied.

        """
        path = Path(item.file_path).resolve()
        if item.kind != "module":
            return path
        if path not in sources:
            return None
        destination = ".".join((*item.module_name.split(".")[:-1], replacement))
        occupied = producer.find_module(destination)
        if occupied is not None:
            occupied_path = Path(occupied.real_path).resolve()
            if (
                path.name == c.Infra.INIT_PY
                or not occupied.is_folder()
                or any(source.is_relative_to(occupied_path) for source in sources)
                or any(
                    name.endswith((".py", ".pyi"))
                    for _, _, files in producer.source_walk(occupied_path)
                    for name in files
                )
            ):
                msg = f"native module destination is occupied: {destination}"
                raise ValueError(msg)
        return path.parent if path.name == c.Infra.INIT_PY else path

    @classmethod
    def _record_native_changes(
        cls,
        project: p.Infra.RopeProject,
        changes: p.Infra.RopeChangeSet,
        sources: Mapping[Path, str],
        effects: tuple[
            MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]],
            MutableMapping[Path, Path],
        ],
        root: Path,
    ) -> None:
        """Record one project's native content changes and module moves.

        Raises:
            TypeError: If Rope emits an unsupported native effect.

        """
        for change in changes.changes:
            if isinstance(change, p.Infra.RopeChangeContents):
                cls._record_campaign_change(
                    change,
                    context=(project, sources),
                    identity=(),
                    planned=effects[0],
                    rename_definitions=True,
                )
            elif isinstance(change, p.Infra.RopeMoveResource):
                cls._record_native_move(change, sources, effects[1], root)
            else:
                msg = "native rename produced an unsupported effect"
                raise TypeError(msg)

    @classmethod
    def _plan_native_item(
        cls,
        projects: Sequence[p.Infra.RopeProject],
        sources: Mapping[Path, str],
        item: p.Infra.Object,
        replacement: str,
        effects: tuple[
            MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]],
            MutableMapping[Path, Path],
        ],
    ) -> None:
        """Collect authenticated native changes and quoted-reference rewrites."""
        producer = projects[0]
        root = Path(producer.root.real_path)
        path = cls._native_rename_path(producer, sources, item, replacement)
        if path is None:
            return
        resource = producer.get_resource(path.relative_to(root).as_posix())
        offset = cls._native_identifier_offset(producer, sources, item, replacement)
        for project, changes in u.Infra.rename_all_changes(
            projects, resource, offset, replacement, sources=sources
        ):
            cls._record_native_changes(project, changes, sources, effects, root)
        if item.kind == "class":
            cls._plan_class_publications(
                projects, sources, item, replacement, effects[0]
            )
        elif item.kind == "module":
            cls._plan_module_publications(
                projects, sources, item, replacement, effects[0]
            )

    @classmethod
    def _plan_module_publications(
        cls,
        projects: Sequence[p.Infra.RopeProject],
        sources: Mapping[Path, str],
        item: p.Infra.Object,
        replacement: str,
        planned: MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]],
    ) -> None:
        """Retarget every lazy publication that names the renamed module."""
        parent, _, name = item.module_name.rpartition(".")
        moves = {item.module_name: f"{parent}.{replacement}".lstrip(".")}
        for path, project, module in cls._publication_modules(
            projects, {path: text for path, text in sources.items() if name in text}
        ):
            cls._record_publication(
                (path, project, module),
                u.Infra.module_move_literal_edits(
                    module,
                    package=module.get_name().removesuffix(".__init__"),
                    moves=moves,
                ),
                sources,
                planned,
            )

    @classmethod
    def _publication_modules(
        cls, projects: Sequence[p.Infra.RopeProject], sources: Mapping[Path, str]
    ) -> Iterator[tuple[Path, p.Infra.RopeProject, p.Infra.RopeSourceModule]]:
        """Read every owned package initializer through its producing project.

        Yields:
            The initializer path, its project and its native module.

        Raises:
            ValueError: If an initializer differs from its source snapshot.

        """
        for path in sources:
            if path.name != c.Infra.INIT_PY:
                continue
            owners = tuple(
                project
                for project in projects
                if path.is_relative_to(Path(project.root.real_path))
                and project.source_owned(path)
            )
            if not owners:
                continue
            project = cls._native_producer(owners, path)
            module = u.Infra.require_source_module(
                project.get_pymodule(
                    project.get_resource(
                        path.relative_to(Path(project.root.real_path)).as_posix()
                    )
                )
            )
            if module.source_code != sources[path]:
                msg = f"native publication differs from its source snapshot: {path}"
                raise ValueError(msg)
            yield path, project, module

    @classmethod
    def _record_publication(
        cls,
        owner: tuple[Path, p.Infra.RopeProject, p.Infra.RopeSourceModule],
        publication: p.Result[tuple[p.Infra.SourceRewrite, ...]],
        sources: Mapping[Path, str],
        planned: MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]],
    ) -> None:
        """Record one initializer's literal edits in the native plan.

        Raises:
            ValueError: If the publication is ambiguous.

        """
        path, project, _module = owner
        if publication.failure:
            raise ValueError(publication.error)
        if publication.value:
            cls._record_campaign_change(
                u.Infra.content_change(
                    project.get_resource(
                        path.relative_to(Path(project.root.real_path)).as_posix()
                    ),
                    sources[path],
                    publication.value,
                ),
                context=(project, sources),
                identity=(),
                planned=planned,
                rename_definitions=True,
            )

    @classmethod
    def _plan_class_publications(
        cls,
        projects: Sequence[p.Infra.RopeProject],
        sources: Mapping[Path, str],
        item: p.Infra.Object,
        replacement: str,
        planned: MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]],
    ) -> None:
        """Include identity-proven lazy class publications in the native plan.

        Raises:
            ValueError: If the declaration is ambiguous.

        """
        binding = cls.resolve_member(projects[0], item.module_name, item.scope_path)
        if binding is None:
            msg = f"native publication declaration disappeared: {item.scope_path}"
            raise ValueError(msg)
        identity = u.Infra.native_object_identity(binding.get_object())
        if not identity:
            msg = f"native publication declaration has no identity: {item.scope_path}"
            raise ValueError(msg)
        for path, project, module in cls._publication_modules(projects, sources):
            cls._record_publication(
                (path, project, module),
                u.Infra.class_rename_publication_edits(
                    module,
                    identity=identity,
                    replacement=replacement,
                    projects=projects,
                ),
                sources,
                planned,
            )

    @classmethod
    def _record_native_move(
        cls,
        change: p.Infra.RopeMoveResource,
        sources: Mapping[Path, str],
        moves: MutableMapping[Path, Path],
        root: Path,
    ) -> None:
        """Record a unique native move inside its authenticated producer root.

        Raises:
            ValueError: If the move escapes inventory or conflicts with another effect.

        """
        origin = Path(change.resource.real_path).resolve()
        target = Path(change.new_resource.real_path).resolve()
        if not origin.is_relative_to(root) or not target.is_relative_to(root):
            msg = f"native module move is foreign: {origin} -> {target}"
            raise ValueError(msg)
        if change.resource.is_folder():
            if origin / c.Infra.INIT_PY not in sources:
                msg = f"native package move has no authenticated initializer: {origin}"
                raise ValueError(msg)
            if target.exists():
                msg = f"native package destination is occupied: {target}"
                raise ValueError(msg)
            cls._record_package_moves(change.resource, target, sources, moves, root)
            return
        if origin not in sources:
            msg = f"native module move escapes authenticated file inventory: {origin}"
            raise ValueError(msg)
        if origin in moves and moves[origin] == target:
            return
        if origin in moves or target in moves.values():
            msg = f"native module moves conflict: {origin}"
            raise ValueError(msg)
        if not target.is_relative_to(root) or target.exists():
            msg = f"native module destination is occupied or foreign: {target}"
            raise ValueError(msg)
        moves[origin] = target

    @classmethod
    def _record_package_moves(
        cls,
        resource: p.Infra.RopeResource,
        target: Path,
        sources: Mapping[Path, str],
        moves: MutableMapping[Path, Path],
        root: Path,
    ) -> None:
        """Expand only complete snapshot directory inventories into file effects.

        Raises:
            ValueError: If topology, payloads, or destinations cannot be preserved.

        """
        children = (
            resource.get_children() if isinstance(resource, p.Infra.RopeRoot) else None
        )
        if children is None:
            msg = f"native package has no directory inventory: {resource.real_path}"
            raise ValueError(msg)
        if not children:
            msg = (
                f"native package cannot preserve empty directory: {resource.real_path}"
            )
            raise ValueError(msg)
        for child in children:
            origin = Path(child.real_path).resolve()
            destination = target / child.name
            if (
                not origin.is_relative_to(root)
                or origin.parent != Path(resource.real_path).resolve()
            ):
                msg = f"native package payload is foreign: {origin}"
                raise ValueError(msg)
            if child.is_folder():
                cls._record_package_moves(child, destination, sources, moves, root)
                continue
            if origin not in sources or origin.suffix not in {".py", ".pyi"}:
                msg = f"native package cannot preserve uninventoried payload: {origin}"
                raise ValueError(msg)
            if origin in moves or destination in moves.values() or destination.exists():
                msg = f"native package moves conflict: {origin} -> {destination}"
                raise ValueError(msg)
            moves[origin] = destination

    @staticmethod
    def _member_paths(source: str, path: Path) -> frozenset[tuple[str, ...]]:
        """Index AST attribute paths that can match a declared Rope pattern.

        Returns:
            The resulting ``frozenset[tuple[str, ...]]``.

        """
        paths: set[tuple[str, ...]] = set()
        for node in ast.walk(ast.parse(source, filename=str(path))):
            if not isinstance(node, ast.Attribute):
                continue
            parts: list[str] = []
            cursor: ast.expr = node
            while isinstance(cursor, ast.Attribute):
                parts.append(cursor.attr)
                paths.add(tuple(reversed(parts)))
                cursor = cursor.value
        return frozenset(paths)

    @staticmethod
    def resolve_member(
        project: p.Infra.RopeProject,
        owner: str,
        suffix: str,
    ) -> p.Infra.RopePyName | None:
        """Resolve the current destination without importing a retired object.

        Returns:
            The resulting ``p.Infra.RopePyName | None``.

        """
        parts = (*owner.split("."), *suffix.split("."))
        module = parts[0]
        for end in range(2, len(parts) + 1):
            candidate = ".".join(parts[:end])
            if project.find_module(candidate) is None:
                break
            module = candidate
        attributes = parts[len(module.split(".")) :]
        value: p.Infra.RopeSemanticModule | p.Infra.RopePyObject = (
            u.Infra.require_semantic_module(project.get_module(module))
        )
        binding: p.Infra.RopePyName | None = None
        for attribute in attributes:
            if attribute not in value.get_attributes():
                return None
            binding = value.get_attribute(attribute)
            value = binding.get_object()
        return binding

    @classmethod
    def plan_candidates(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        declarations: Sequence[p.Infra.Object],
        provider: p.Infra.SemanticRenameCandidateProvider,
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Compose explicit domain decisions through the existing Rope planner.

        Independent typing stubs enter only as declared contracts of the observed
        introducer. No lexical prefix policy chooses a replacement or a consumer.
        The returned original bytes make the plan reversible and publication-free.

        Returns:
            Complete changed-source plans against one authenticated snapshot.

        Raises:
            ValueError: If a decision changes identity, repeats an owner, or names
                an inherited declaration or incompatible independent contract.

        """
        planned: MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]] = {}
        selected: set[tuple[str, str]] = set()
        for declaration in declarations:
            decision = provider.rename_decision(declaration)
            if decision is None:
                continue
            if decision.declaration != declaration:
                msg = "semantic rename decision changed its observed declaration"
                raise ValueError(msg)
            signature = cls._candidate_signature(project, sources, declaration)
            for item in (declaration, *decision.contracts):
                owner, _, name = item.scope_path.rpartition(".")
                identity = (f"{item.module_name}.{owner}".rstrip("."), name)
                identities = (identity, (identity[0], decision.replacement_name))
                if not selected.isdisjoint(identities):
                    msg = f"semantic rename has competing owner names: {identity}"
                    raise ValueError(msg)
                selected.update(identities)
                if (
                    cls._candidate_signature(
                        project, sources, item, contract=item != declaration
                    )
                    != signature
                ):
                    msg = f"semantic rename has incompatible contract: {identity}"
                    raise ValueError(msg)
                changes = cls.plan(
                    project,
                    sources,
                    (((name, decision.replacement_name),), {"": (identity[0],)}),
                    rename_definitions=True,
                )
                for path, edits in changes.items():
                    target = planned.setdefault(path, [])
                    target.extend(edit for edit in edits if edit not in target)
        root = Path(project.root.real_path)
        return tuple(
            m.Infra.SemanticMigrationEdit(
                file_path=path,
                original_source=sources[path],
                updated_source=u.Infra.content_change(
                    project.get_resource(path.relative_to(root).as_posix()),
                    sources[path],
                    edits,
                ).new_contents,
                changes=("applied explicit domain semantic rename decisions",),
            )
            for path, edits in sorted(planned.items())
        )

    @classmethod
    def _candidate_signature(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        declaration: p.Infra.Object,
        *,
        contract: bool = False,
    ) -> tuple[str, str]:
        """Authenticate a direct method/function and retain its callable contract.

        Returns:
            The AST argument and return-annotation identities.

        Raises:
            ValueError: If discovery does not identify the actual declaration.

        """
        owner, _, name = declaration.scope_path.rpartition(".")
        binding = cls.resolve_member(
            project, f"{declaration.module_name}.{owner}".rstrip("."), name
        )
        if binding is None:
            msg = (
                f"semantic rename declaration has no binding: {declaration.scope_path}"
            )
            raise ValueError(msg)
        module, line = binding.get_definition_location()
        resource = module.get_resource() if module is not None else None
        path = Path(declaration.file_path)
        if (
            module is None
            or resource is None
            or Path(resource.real_path) != path
            or line != declaration.line
            or path not in sources
        ):
            msg = (
                "semantic rename is not an observed direct declaration: "
                f"{declaration.scope_path}"
            )
            raise ValueError(msg)
        if (
            declaration.kind not in {"class", "function", "method"}
            or name != declaration.name
        ):
            msg = (
                "semantic rename requires a callable identity: "
                f"{declaration.scope_path}"
            )
            raise ValueError(msg)
        tree = ast.parse(sources[path])
        function = next(
            (
                node
                for node in ast.walk(tree)
                if isinstance(node, c.Infra.AST_DEFINITION_TYPES)
                and node.lineno == line
                and node.name == name
            ),
            None,
        )
        if function is None:
            msg = f"semantic rename declaration has no callable body: {path}:{line}"
            raise ValueError(msg)
        if isinstance(function, ast.ClassDef):
            if contract:
                msg_0 = "independent typing companions require a callable contract"
                raise ValueError(msg_0)
            return ("class", ast.dump(function))
        owner_binding = cls.resolve_member(project, declaration.module_name, owner)
        scope = (
            u.Infra.require_source_object(owner_binding.get_object(), owner).get_scope()
            if owner_binding is not None
            else module.get_scope()
        )
        if not u.Infra.same_name(binding, scope.get_defined_names().get(name)):
            msg = (
                "semantic rename is inherited rather than introduced: "
                f"{declaration.scope_path}"
            )
            raise ValueError(msg)
        if contract and not all(
            isinstance(node, ast.Pass)
            or (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant)
                and (node.value.value is Ellipsis or isinstance(node.value.value, str))
            )
            for node in function.body
        ):
            msg = (
                "semantic rename companion has behavior, not a typing contract: "
                f"{path}:{line}"
            )
            raise ValueError(msg)
        return (
            f"{type(function).__name__}:{ast.dump(function.args)}",
            ast.dump(function.returns) if function.returns else "",
        )

    @classmethod
    def _eligible_spans(
        cls,
        project: p.Infra.RopeProject,
        change: p.Infra.RopeChangeContents,
        source: str,
        symbols: tuple[str, str, str],
        rewrites: Sequence[p.Infra.SourceRewrite],
    ) -> tuple[tuple[int, int, bool], ...]:
        """Retain effective-member identity after Rope's receiver/MRO match.

        Returns:
            The resulting ``tuple[tuple[int, int, bool], ...]``.

        Raises:
            TypeError: If CSV symbol campaign does not own attribute mutation.
            ValueError: If CSV destination disappeared during planning; or if CSV symbol
                has no authenticated expression span; or if CSV target overrides the
                declared destination; or if retired member has an independently owned
                namespace.

        """
        module = u.Infra.resolve_pymodule(
            project,
            u.Infra.require_file_resource(change.resource, change.resource.path),
        )
        owner, old, new = symbols
        expected = cls.resolve_member(project, owner, old)
        destination = cls.resolve_member(project, owner, new)
        if destination is None:
            msg = f"CSV destination disappeared during planning: {owner}.{new}"
            raise ValueError(msg)
        spans: MutableSequence[tuple[int, int, bool]] = []
        old_parts = old.split(".")
        for node in ast.walk(ast.parse(source)):
            receiver = cls._matched_receiver(node, old_parts)
            if receiver is None:
                continue
            span = cls._authenticated_span(source, node, receiver, rewrites)
            if span is None:
                continue
            scope = u.Infra.scope_at(module, span[0])
            actual = u.Infra.resolve_symbol(scope, node)
            if actual is not None and (
                expected is None or not u.Infra.same_name(expected, actual)
            ):
                spans.append((span[0], span[0] + len(span[1]), False))
                continue
            if isinstance(node, ast.Attribute) and not isinstance(node.ctx, ast.Load):
                msg = "CSV symbol campaign does not own attribute mutation"
                raise TypeError(msg)
            cls._validate_prefix_ownership(
                project,
                owner,
                scope,
                old_parts,
                (span[2], span[1]),
            )
            target = u.Infra.resolve_symbol(
                scope,
                ast.parse(f"{span[2]}.{new}", mode="eval").body,
            )
            if not u.Infra.same_name(destination, target):
                msg = f"CSV target overrides the declared destination: {span[1]}"
                raise ValueError(msg)
            spans.append((span[0], span[0] + len(span[1]), True))
        return tuple(spans)

    @staticmethod
    def _matched_receiver(node: ast.AST, old_parts: Sequence[str]) -> ast.AST | None:
        """Return the expression whose member chain matches the old symbol path.

        Returns:
            The matched receiver expression, or ``None`` when the node's chain
            does not spell the declared member path.

        """
        receiver = node
        for part in reversed(old_parts):
            if not isinstance(receiver, ast.Attribute) or receiver.attr != part:
                return None
            receiver = receiver.value
        return receiver

    @staticmethod
    def _authenticated_span(
        source: str,
        node: ast.AST,
        receiver: ast.AST,
        rewrites: Sequence[p.Infra.SourceRewrite],
    ) -> tuple[int, str, str] | None:
        """Return one rewritten expression's authenticated source span.

        Returns:
            The ``(start, text, receiver_text)`` triple, or ``None`` when no
            declared rewrite covers the expression span.

        Raises:
            ValueError: If CSV symbol has no authenticated expression span.

        """
        text = ast.get_source_segment(source, node)
        receiver_text = ast.get_source_segment(source, receiver)
        if text is None or receiver_text is None:
            msg = "CSV symbol has no authenticated expression span"
            raise ValueError(msg)
        start = u.Infra.source_offset(source, node)
        if not any(
            start <= edit.start and edit.end <= start + len(text) for edit in rewrites
        ):
            return None
        return (start, text, receiver_text or "")

    @classmethod
    def _validate_prefix_ownership(
        cls,
        project: p.Infra.RopeProject,
        owner: str,
        scope: p.Infra.RopeScope,
        old_parts: Sequence[str],
        texts: tuple[str, str],
    ) -> None:
        """Reject a retired prefix that resolves to an independent namespace.

        Raises:
            ValueError: If retired member has an independently owned namespace.

        """
        receiver_text, text = texts
        for depth in range(1, len(old_parts)):
            prefix = ".".join(old_parts[:depth])
            declared_prefix = cls.resolve_member(project, owner, prefix)
            actual_prefix = u.Infra.resolve_symbol(
                scope,
                ast.parse(f"{receiver_text}.{prefix}", mode="eval").body,
            )
            if actual_prefix is not None and (
                declared_prefix is None
                or not u.Infra.same_name(declared_prefix, actual_prefix)
            ):
                msg = f"retired member owns an independent namespace: {text}"
                raise ValueError(msg)

    @classmethod
    def plan(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        campaign: tuple[Sequence[tuple[str, str]], Mapping[str, Sequence[str]]],
        *,
        rename_definitions: bool = False,
        resource_paths: Sequence[Path] | None = None,
    ) -> Mapping[Path, tuple[p.Infra.SourceRewrite, ...]]:
        """Merge non-overlapping Rope previews against one immutable snapshot.

        Returns:
            The resulting ``Mapping[Path, tuple[p.Infra.SourceRewrite, ...]]``.

        Raises:
            ValueError: If Rope input changed after authentication; or if CSV
                destination has no declared current public owner; or if symbol campaign
                requires identifier paths; or if CSV Rope campaign escaped authenticated
                inventory; or if Rope CSV edit has no single authenticated member span.

        """
        pairs, bindings = campaign
        root = Path(project.root.real_path)
        # Only the closure the operation reads is authenticated and parsed: a
        # concurrent edit outside it cannot affect the plan, while a change to
        # any closure file still raises.
        ordered_paths = tuple(
            sorted(sources if resource_paths is None else resource_paths)
        )
        members = {
            path: cls._member_paths(sources[path], path) for path in ordered_paths
        }
        resources = cls._assert_rope_inputs(project, sources, ordered_paths, root)
        planned: MutableMapping[
            Path,
            MutableSequence[p.Infra.SourceRewrite],
        ] = {}
        for old, new in pairs:
            accepted = cls._plan_pair(
                project,
                ((old, new), bindings),
                (sources, members),
                (ordered_paths, resources),
                (planned, rename_definitions, resource_paths is None),
            )
            if bindings and not accepted:
                msg = f"CSV destination has no declared current public owner: {new}"
                raise ValueError(msg)
        return {path: tuple(edits) for path, edits in planned.items()}

    @staticmethod
    def _assert_rope_inputs(
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        ordered_paths: Sequence[Path],
        root: Path,
    ) -> Mapping[Path, t.Infra.RopeFile]:
        """Authenticate every planned source against its live Rope resource.

        Returns:
            The authenticated ``path -> resource`` inventory.

        Raises:
            TypeError: If a planned source is not a Rope file resource.
            ValueError: If Rope input changed after authentication.

        """
        resources: MutableMapping[Path, t.Infra.RopeFile] = {}
        for path in ordered_paths:
            resource = project.get_resource(path.relative_to(root).as_posix())
            if not u.Infra.file_resource(resource):
                msg = f"expected a Rope file resource: {path}"
                raise TypeError(msg)
            observed = resource.read()
            authenticated = sources[path]
            # Rope reads text with universal newlines; authenticate the same
            # representation so a CRLF checkout is not a false mismatch
            # (newline_equivalent below reports exactly that difference).
            normalized = authenticated.replace("\r\n", "\n").replace("\r", "\n")
            if observed != normalized:
                msg = (
                    f"Rope input changed after authentication: {path}; "
                    f"authenticated_sha256={
                        sha256(authenticated.encode()).hexdigest()
                    }; "
                    f"native_sha256={sha256(observed.encode()).hexdigest()}; "
                    f"newline_equivalent={observed == normalized}"
                )
                raise ValueError(msg)
            resources[path] = resource
        return resources

    @classmethod
    def _plan_pair(
        cls,
        project: p.Infra.RopeProject,
        campaign: tuple[tuple[str, str], Mapping[str, Sequence[str]]],
        corpus: tuple[
            Mapping[Path, str],
            Mapping[Path, frozenset[tuple[str, ...]]],
        ],
        inventory: tuple[Sequence[Path], Mapping[Path, t.Infra.RopeResource]],
        plan: tuple[
            MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]],
            bool,
            bool,
        ],
    ) -> bool:
        """Plan one old-to-new pair against every declared owner binding.

        Returns:
            Whether any declared owner accepted the pair.

        Raises:
            ValueError: If symbol campaign requires identifier paths; or if CSV Rope
                campaign escaped authenticated inventory; or if Rope CSV edit has no
                single authenticated member span.

        """
        (old, new), bindings = campaign
        members = corpus[1]
        ordered_paths, resources = inventory
        accepted = False
        for prefix, owners in bindings.items():
            qualifier = prefix + "." if prefix else ""
            if not old.startswith(qualifier) or not new.startswith(qualifier):
                continue
            old_suffix, new_suffix = (
                old.removeprefix(qualifier),
                new.removeprefix(qualifier),
            )
            if not all(
                part.isidentifier()
                for part in (*old_suffix.split("."), *new_suffix.split("."))
            ):
                msg = f"symbol campaign requires identifier paths: {old}, {new}"
                raise ValueError(msg)
            member_path = tuple(old_suffix.split("."))
            elected = tuple(
                resources[path]
                for path in ordered_paths
                if member_path in members[path]
            )
            for owner in owners:
                if plan[1]:
                    resolved = cls._plan_declaration_owner(
                        project,
                        (owner, old_suffix, new_suffix),
                        (corpus[0], resources),
                        plan[0],
                        complete_inventory=plan[2],
                    )
                    accepted = accepted or resolved
                    continue
                if cls._package_path(project, f"{owner}.{new_suffix}") is not None:
                    cls._plan_imported_names(
                        project,
                        (owner, old_suffix, new_suffix),
                        corpus[0],
                        (ordered_paths, resources),
                        plan[0],
                    )
                    accepted = True
                    continue
                if cls.resolve_member(project, owner, new_suffix) is None:
                    continue
                accepted = True
                cls._plan_imported_names(
                    project,
                    (owner, old_suffix, new_suffix),
                    corpus[0],
                    (ordered_paths, resources),
                    plan[0],
                )
                if not elected:
                    continue
                changes = u.Infra.restructure_changes(
                    project,
                    m.Infra.RopeRestructureRequest(
                        pattern=f"${{owner}}.{old_suffix}",
                        goal=f"${{owner}}.{new_suffix}",
                        arguments={"owner": "instance=" + owner},
                        resources=elected,
                    ),
                )
                for change in changes.changes:
                    cls._record_campaign_change(
                        change,
                        context=(project, corpus[0]),
                        identity=(owner, old_suffix, new_suffix),
                        planned=plan[0],
                    )
        return accepted

    @classmethod
    def _plan_imported_names(
        cls,
        project: p.Infra.RopeProject,
        identity: tuple[str, str, str],
        sources: Mapping[Path, str],
        inventory: tuple[Sequence[Path], Mapping[Path, t.Infra.RopeResource]],
        planned: MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]],
    ) -> None:
        """Extend the existing campaign to bare imports of its native source owner."""
        owner, old, new = identity
        expected = cls.resolve_member(project, owner, old)
        if (
            expected is None
            or project.find_module(owner) is None
            or not u.Infra.py_class(expected.get_object())
        ):
            return
        module, _ = expected.get_definition_location()
        resource = module.get_resource() if module is not None else None
        if resource is None:
            return
        declaring_root = u.Infra.project_root(Path(resource.real_path))
        package_path = cls._package_path(project, f"{owner}.{new}")
        qualified = f"{owner}.{old}"
        for path in inventory[0]:
            source = sources[path]
            if old.rsplit(".", 1)[-1] not in source:
                continue
            if u.Infra.project_root(path) != declaring_root:
                continue
            if package_path is not None and not path.is_relative_to(package_path):
                continue
            current = u.Infra.content_change(
                inventory[1][path], source, planned.get(path, ())
            ).new_contents
            edits = cls._imported_name_edits(
                u.Infra.build_string_module(
                    project, current, resource=inventory[1][path]
                ),
                (qualified, expected, package_path is not None),
                {qualified: (owner, new)}.get
                if package_path is None
                else partial(
                    cls._declaring_member_target,
                    u.Infra.source_member_resolver(project, sources={}),
                    (path, package_path, qualified),
                ),
            )
            if edits:
                updated = u.Infra.content_change(
                    inventory[1][path], current, edits
                ).new_contents
                planned[path] = list(u.Infra.source_content_rewrites(source, updated))

    @classmethod
    def _imported_name_edits(
        cls,
        module: p.Infra.RopeSourceModule,
        identity: tuple[str, p.Infra.RopePyName, bool],
        route: Callable[[str], tuple[str, str] | None],
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Retarget each import of one declaration together with its own reads.

        Every statement is replaced in place, so a rewritten import stays under
        its typing guard or inside its function.

        Returns:
            The disjoint edits, none when no read reaches the old name.

        """
        source = module.source_code
        index = module.get_source_binding_index()
        exported = index.assignment_string_sequence(c.Infra.DUNDER_ALL) or ()
        edits: dict[tuple[int, int], str] = {}
        for layout in index.import_layouts():
            kept: list[str] = []
            clauses: dict[str, None] = {}
            for name, alias, _region in layout.aliases:
                reads, retained = cls._imported_reads(
                    module,
                    layout,
                    (name, alias or name),
                    identity,
                    route,
                )
                receivers = {
                    expression.partition(".")[0]: package
                    for package, expression in reads.values()
                }
                if retained or (
                    (alias or name) in exported and (alias or name) not in receivers
                ):
                    kept.append(f"{name} as {alias}" if alias else name)
                clauses |= {
                    f"from {package} import {receiver}": None
                    for receiver, package in sorted(receivers.items())
                    if package
                }
                edits |= {region: text for region, (_, text) in reads.items()}
            if len(kept) == len(layout.aliases) and not clauses:
                continue
            start = layout.region[0]
            indent = source[source.rfind("\n", 0, start) + 1 : start]
            if kept:
                provider = f"{'.' * layout.level}{layout.module_name or ''}"
                clauses = {f"from {provider} import {', '.join(kept)}": None} | clauses
            edits[layout.region] = ("; " if indent.strip() else f"\n{indent}").join(
                clauses
            ) or ("pass" if indent else "")
        return tuple(
            m.Infra.SourceRewrite(start=start, end=end, text=text)
            for (start, end), text in edits.items()
        )

    @classmethod
    def _imported_reads(
        cls,
        module: p.Infra.RopeSourceModule,
        layout: p.Infra.RopeSourceImportLayout,
        names: tuple[str, str],
        identity: tuple[str, p.Infra.RopePyName, bool],
        route: Callable[[str], tuple[str, str] | None],
    ) -> tuple[dict[tuple[int, int], tuple[str, str]], bool]:
        """Route the reads that Rope's occurrence finder binds to one import.

        Returns:
            The target of each rewritten region, and whether the statement keeps
            the name.

        """
        name, local = names
        qualified, expected, members = identity
        index = module.get_source_binding_index()
        binding = index.context_at(layout.region[0]).environment.lookup(local)
        path = f"{layout.module_name}.{name}"
        if name == qualified.rpartition(".")[2] and u.Infra.same_name(
            expected, binding
        ):
            path = qualified
        reads: dict[tuple[int, int], tuple[str, str]] = {}
        if (
            binding is None
            or layout.module_region is None
            or not (path == qualified or (members and qualified.startswith(f"{path}.")))
        ):
            return reads, True
        retained = False
        for occurrence in u.Infra.create_occurrence_finder(
            module.pycore.project, local, binding, imports=False
        ).find_occurrences(pymodule=module):
            start, end = occurrence.get_word_range()
            if (
                occurrence.get_primary_range()[0] != start
                or index.context_at(start).environment.lookup(local) is not binding
            ):
                continue
            stops = {end} | {
                fragment.end
                for fragment in index.fragments
                if fragment.start == start and fragment.end > end
            }
            elected = next(
                (
                    ((start, stop), target)
                    for stop in sorted(stops, reverse=True)
                    if (target := route(path + module.source_code[end:stop]))
                    is not None
                ),
                None,
            )
            if elected is None:
                retained = True
                continue
            cls._reject_shadowed_receiver(module, start, binding, elected[1])
            reads[elected[0]] = elected[1]
        return reads, retained or not reads

    @staticmethod
    def _reject_shadowed_receiver(
        module: p.Infra.RopeSourceModule,
        offset: int,
        binding: p.Infra.RopePyName,
        target: tuple[str, str],
    ) -> None:
        """Refuse a read whose public receiver another binding would capture.

        Raises:
            ValueError: If the receiver is already bound to something else.

        """
        package, expression = target
        receiver = expression.partition(".")[0]
        scope = module.get_source_binding_index().context_at(offset).environment
        bound = scope.lookup(receiver)
        if bound is None or bound is binding:
            return
        if (
            (bound.imported_module.module_name, bound.imported_name)
            != (package, receiver)
            if isinstance(bound, p.Infra.RopeImportedName)
            else package or bound is not module.get_scope().lookup(receiver)
        ):
            msg = f"public import receiver is shadowed: {receiver}"
            raise ValueError(msg)

    @staticmethod
    def _package_path(project: p.Infra.RopeProject, qualified: str) -> Path | None:
        """Return the native directory of a selected package destination.

        Returns:
            The directory, or no package when the destination is an object.

        """
        package = project.find_module(qualified)
        return (
            Path(package.real_path)
            if package is not None and package.is_folder()
            else None
        )

    @staticmethod
    def _declaring_member_target(
        resolver: p.Infra.RopeSourceMemberResolver,
        location: tuple[Path, Path, str],
        qualified: str,
    ) -> tuple[str, str] | None:
        """Elect a member's actual source class and nearest package export.

        Returns:
            The import package and class path, or no member within this family.

        Raises:
            ValueError: If the native declaration lacks a source namespace.

        """
        if not qualified.startswith(f"{location[2]}.") or not all(
            part.isidentifier() for part in qualified.split(".")
        ):
            return None
        binding = resolver(qualified)
        if not u.Infra.py_class(binding.get_object()):
            return None
        module, _line = binding.get_definition_location()
        resource = module.get_resource() if module is not None else None
        if resource is None or not Path(resource.real_path).is_relative_to(location[1]):
            return None
        value = u.Infra.require_source_object(binding.get_object(), qualified)
        scope = value.get_scope()
        names: list[str] = []
        while scope.get_kind() == "Class":
            names.append(scope.pyobject.get_name())
            if scope.parent is None:
                break
            scope = scope.parent
        path = Path(resource.real_path)
        root = u.Infra.project_root(path)
        namespace = u.Infra.import_namespace(root, path) if root is not None else None
        if namespace is None or not names:
            msg = f"native member has no declaring namespace: {qualified}"
            raise ValueError(msg)
        return (
            "" if path == location[0] else namespace[1].rpartition(".")[0],
            ".".join(reversed(names)),
        )

    @classmethod
    def _plan_declaration_owner(
        cls,
        project: p.Infra.RopeProject,
        identity: tuple[str, str, str],
        corpus: tuple[
            Mapping[Path, str],
            Mapping[Path, t.Infra.RopeResource],
        ],
        planned: MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]],
        *,
        complete_inventory: bool = True,
    ) -> bool:
        """Plan a declaration rename without weakening its authenticated inventory.

        Returns:
            Whether the old or already-renamed destination has a declared owner.

        Raises:
            ValueError: A rename has no source or identifier, or its target conflicts.

        """
        owner, old_suffix, new_suffix = identity
        sources, resources = corpus
        expected = cls.resolve_member(project, owner, old_suffix)
        destination = cls.resolve_member(project, owner, new_suffix)
        if expected is None:
            return destination is not None
        if destination is not None or not new_suffix.isidentifier():
            msg = f"declaration rename destination is occupied: {owner}.{new_suffix}"
            raise ValueError(msg)
        module, line = expected.get_definition_location()
        resource = module.get_resource() if module is not None else None
        if resource is None or line is None:
            msg = f"declaration rename has no source: {owner}.{old_suffix}"
            raise ValueError(msg)
        path = Path(resource.real_path)
        if path not in sources:
            msg = f"declaration rename escapes authenticated inventory: {path}"
            raise ValueError(msg)
        offset = u.Infra.find_identifier_offset_in_lines(
            sources[path].splitlines(keepends=True),
            line=line,
            symbol=old_suffix.split(".")[-1],
            pyname=expected,
        )
        if offset is None:
            msg = f"declaration rename has no identifier: {owner}.{old_suffix}"
            raise ValueError(msg)
        changes = u.Infra.rename_changes(
            project,
            resource,
            offset,
            new_suffix,
            options=m.Infra.RopeRenameOptions(
                resources=tuple(
                    {
                        resource.real_path: resource
                        for resource in (
                            *resources.values(),
                            *(project.get_python_files() if complete_inventory else ()),
                        )
                    }.values()
                ),
                in_hierarchy=True,
                docs=True,
            ),
        )
        for change in changes.changes:
            cls._record_campaign_change(
                change,
                context=(project, sources),
                identity=identity,
                planned=planned,
                rename_definitions=True,
            )
        return True

    @classmethod
    def _record_campaign_change(
        cls,
        change: p.AttributeProbe,
        *,
        context: tuple[p.Infra.RopeProject, Mapping[Path, str]],
        identity: Sequence[str],
        planned: MutableMapping[Path, MutableSequence[p.Infra.SourceRewrite]],
        rename_definitions: bool = False,
    ) -> None:
        """Validate and record one Rope content change from a CSV campaign.

        Raises:
            TypeError: If the campaign produced a non-content effect.
            ValueError: If an edit has no single authenticated span or escapes
                the known inventory.

        """
        project, sources = context
        if not isinstance(change, p.Infra.RopeChangeContents):
            msg = "CSV Rope campaign produced a non-content effect"
            raise TypeError(msg)
        path = Path(change.resource.real_path)
        if path not in sources:
            msg = f"CSV Rope campaign escaped known inventory: {path}"
            raise ValueError(msg)
        original = sources[path]
        rewrites = u.Infra.source_content_rewrites(original, change.new_contents)
        if rename_definitions:
            edits = planned.setdefault(path, [])
            edits.extend(edit for edit in rewrites if edit not in edits)
            return
        owner, old_suffix, new_suffix = identity
        spans = cls._eligible_spans(
            project,
            change,
            original,
            (owner, old_suffix, new_suffix),
            rewrites,
        )
        for edit in rewrites:
            containing = tuple(
                allowed
                for begin, finish, allowed in spans
                if begin <= edit.start and edit.end <= finish
            )
            if not containing:
                msg = f"Rope CSV edit has no single authenticated member span: {path}"
                raise ValueError(msg)
            if not all(containing):
                continue
            edits = planned.setdefault(path, [])
            if edit not in edits:
                edits.append(edit)


__all__: list[str] = ["FlextInfraCodemodRenameSymbols"]
