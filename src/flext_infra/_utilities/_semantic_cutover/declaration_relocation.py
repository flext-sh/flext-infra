"""Immutable, identity-bound payload relocation and settings/config import rewires.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import builtins
import keyword
from collections.abc import Mapping, MutableMapping, Sequence
from itertools import takewhile
from pathlib import Path
from textwrap import dedent, indent
from typing import cast

from flext_infra import c, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesImportLaw,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._codemod import FlextInfraUtilitiesCodemodProject
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeImports,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeSourceBasesAliases,
    FlextInfraUtilitiesRopeStructure,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesDeclarationPayload,
    FlextInfraUtilitiesSemanticCutoverEdits,
    FlextInfraUtilitiesSemanticFamilyTypeReferences,
)


class FlextInfraUtilitiesSemanticDeclarationRelocation(
    FlextInfraUtilitiesDeclarationPayload,
    FlextInfraUtilitiesSemanticCutoverEdits,
):
    """Relocate payloads and bind config imports to existing permitted owners."""

    _COMPOSED_REFERENCE_SEGMENTS = 2

    @staticmethod
    def contract_rule_root(
        repository_root: t.Infra.RopeSourcePath,
        rule: p.Infra.RopeContractRule,
        *,
        source_project: p.Infra.RopeProject,
    ) -> t.Infra.RopeSourcePath:
        """Bind retirement to the project owning the rule's declaring catalogue.

        Returns:
            The catalogue's project owner, or the repository for packaged rules.

        Raises:
            ValueError: If the catalogue has no project owner inside the workspace.

        """
        if rule.owner_root is None:
            return repository_root
        if rule.owner_root.is_relative_to(repository_root):
            # The catalogue already names a project inside this workspace; the
            # upward search would resolve the enclosing superproject instead.
            return rule.owner_root
        owner = FlextInfraUtilitiesProjectDiscovery.nearest_project_root(
            repository_root,
            rule.owner_root / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH,
            source_project=source_project,
        )
        if owner is None or not owner.is_relative_to(repository_root):
            msg = f"{rule.id}: contract owner is outside its workspace"
            raise ValueError(msg)
        return owner

    @classmethod
    def _plan_declaration_relocation(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan every resolvable relocation; unresolved owners are findings.

        Returns:
            The edits of every declaration whose owners resolved.

        """
        edits, _findings = cls._declaration_relocation_outcome(workspace, sources)
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(edits)

    @classmethod
    def declaration_relocation_findings(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> tuple[p.Infra.DeclarationRelocationFinding, ...]:
        """Return one finding per payload declaration whose owner is unresolved.

        Returns:
            The unresolved declarations, each naming the owner it expected.

        """
        _edits, findings = cls._declaration_relocation_outcome(workspace, sources)
        return findings

    @classmethod
    def _declaration_relocation_outcome(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> tuple[
        tuple[p.Infra.SemanticMigrationEdit, ...],
        tuple[p.Infra.DeclarationRelocationFinding, ...],
    ]:
        project = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
            workspace.rope_project,
            sources,
        )
        working = dict(sources)
        findings: list[p.Infra.DeclarationRelocationFinding] = []
        unresolved: set[tuple[Path, str, str]] = set()
        try:
            working, import_findings = cls._declaration_import_rewrites(
                project, working, project_roots=workspace.snapshot.members
            )
            findings.extend(import_findings)
            if working != sources:
                project.close()
                project = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
                    workspace.rope_project,
                    working,
                )
            producer_root = Path(workspace.repository_root).resolve()
            for path in sorted(sources):
                if not path.resolve().is_relative_to(producer_root):
                    continue
                if sources[path].startswith(c.Infra.AUTOGEN_MARKER):
                    continue
                policy = workspace.convention(path).module_policy
                family = cls._source_family(path)
                # Tests and config/settings are not production declaration owners.
                if family is None or family == "m" or "tests" in path.parts:
                    continue
                while True:
                    candidate = cls._next_payload(
                        project,
                        path,
                        working[path],
                        unresolved,
                    )
                    if candidate is None:
                        break
                    outer_name = candidate[0].pyobject.get_name()
                    node_name = candidate[1].pyobject.get_name()
                    declaration = f"{outer_name}.{node_name}"
                    resolved = (
                        cls._declaration_target(
                            workspace,
                            project,
                            working,
                            (path, declaration),
                        )
                        if policy.expected_family == outer_name
                        or cls._split_source_owner(project, path, outer_name, family)
                        else m.Infra.DeclarationRelocationFinding(
                            file_path=path,
                            declaration=declaration,
                            expected_owner=policy.expected_family or "<undeclared>",
                            reason=f"unresolved source owner {outer_name}",
                        )
                    )
                    if isinstance(resolved, m.Infra.DeclarationRelocationFinding):
                        findings.append(resolved)
                        unresolved.add((path, outer_name, node_name))
                        continue
                    working = cls._relocate_payload(
                        project,
                        working,
                        (path, candidate[1], candidate[2]),
                        cast(tuple[Path, str, str], resolved),
                    )
                    # Subsequent candidates bind to the proposed graph and coordinates.
                    project.close()
                    project = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
                        workspace.rope_project,
                        working,
                    )
            cls._preflight_declaration_graph(workspace, sources, working)
            return (
                tuple(
                    m.Infra.SemanticMigrationEdit(
                        file_path=path,
                        original_source=source,
                        updated_source=working[path],
                        changes=("relocated bound declaration/import",),
                    )
                    for path, source in sources.items()
                    if source != working[path]
                ),
                tuple(findings),
            )
        finally:
            project.close()

    @classmethod
    def _split_source_owner(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        owner: str,
        family: str,
    ) -> bool:
        """Prove a split-source owner is composed into its public family.

        Returns:
            Whether the exact authored class identity occurs in public ancestry.

        """
        directory = FlextInfraUtilitiesCodegenNamespace.facade_families()[
            family
        ].directory
        parents = [parent for parent in path.parents if parent.name == directory]
        if len(parents) != 1 or path.parent == parents[0]:
            return False
        root = Path(project.root.real_path)
        public = cls._resolve_binding(project, parents[0].parent.name, family, root, {})
        if public is None:
            return False
        declared = (
            FlextInfraUtilitiesRopeCore
            .resolve_pymodule(
                project,
                project.get_resource(path.relative_to(root).as_posix()),
            )
            .get_attribute(owner)
            .get_object()
        )
        return declared in cls.class_ancestry(public.get_object())

    @staticmethod
    def _source_family(path: Path) -> str | None:
        """Discover the nearest declared family directory for a source.

        Returns:
            The owning family letter, including split-source descendants.

        """
        return FlextInfraUtilitiesCodegenNamespace.facade_family_of_source(path)

    @classmethod
    def _declaration_import_rewrites(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        *,
        project_roots: tuple[Path, ...],
    ) -> tuple[
        MutableMapping[Path, str],
        tuple[p.Infra.DeclarationRelocationFinding, ...],
    ]:
        """Rebind declarations only to identity-proven external public exports.

        An own-namespace provider has to relocate; importing its defining leaf
        does not repair the dependency. Unresolved identities remain typed red
        findings while the other safe semantic edits can proceed. Each source
        retains its elected checkout owner when the native project spans
        independent repositories; namespace queries use the planned source view.
        Namespace discovery propagates ``ValueError`` for a source without an
        elected project owner.

        Returns:
            Proposed sources and every dependency lacking a permitted owner.

        """
        layers = FlextInfraUtilitiesImportLaw
        root = Path(project.root.real_path)
        proposed = dict(sources)
        findings: list[p.Infra.DeclarationRelocationFinding] = []
        graph, _modules = layers.snapshot_import_graph(
            project,
            resources=tuple(
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, path)
                for path in sources
                if path.suffix == c.Infra.EXT_PYTHON
            ),
        )
        for path, source in sources.items():
            # An initializer publishes declarations and never owns one.
            if path.name == c.Infra.INIT_PY or source.startswith(
                c.Infra.AUTOGEN_MARKER
            ):
                continue
            located = cls._declaration_import_namespace(
                path, project_roots=project_roots, source_project=project
            )
            if located is None:
                continue
            namespace, module, package = located
            if (
                layers.import_module_role(
                    module,
                    namespace=package,
                    bootstrap=layers.import_bootstrap_dependency(
                        package, module, graph
                    ),
                )
                != "layer0"
            ):
                continue
            exports = cls._collect_settings_exports(
                (
                    project,
                    path,
                    source,
                    namespace,
                    FlextInfraUtilitiesRopeRuntimeModules,
                    root,
                    sources,
                ),
                findings,
            )
            if exports:
                proposed[path] = cls._relocate_settings_exports(
                    project,
                    path,
                    source,
                    exports,
                )
        return proposed, tuple(findings)

    @staticmethod
    def _declaration_import_namespace(
        path: Path,
        *,
        project_roots: tuple[Path, ...],
        source_project: p.Infra.RopeProject,
    ) -> tuple[Path, str, str] | None:
        """Resolve a declaration namespace through its elected checkout owner.

        Returns:
            The namespace, dotted module and declared package, or no namespace.

        Raises:
            ValueError: If a source has no elected project owner.

        """
        resolved = path.resolve()
        boundary = max(
            (member for member in project_roots if resolved.is_relative_to(member)),
            key=lambda member: len(member.parts),
            default=None,
        )
        owner = (
            FlextInfraUtilitiesProjectDiscovery.nearest_project_root(
                boundary, resolved, source_project=source_project
            )
            if boundary is not None
            else None
        )
        if owner is None or owner not in project_roots:
            msg = f"declaration source project owner is unresolved: {path}"
            raise ValueError(msg)
        located = FlextInfraUtilitiesImportLaw.import_namespace(
            owner, path, source_project=source_project
        )
        if located is None:
            return None
        namespace, module = located
        return (
            namespace,
            module,
            FlextInfraUtilitiesProjectDiscovery.package_name_for_dir(
                namespace, project_root=owner, source_project=source_project
            ),
        )

    @classmethod
    def _collect_settings_exports(
        cls,
        context: tuple[
            p.Infra.RopeProject,
            Path,
            str,
            Path,
            type[FlextInfraUtilitiesRopeRuntimeModules],
            Path,
            Mapping[Path, str],
        ],
        findings: list[p.Infra.DeclarationRelocationFinding],
    ) -> MutableMapping[str, tuple[str, str]]:
        project, path, _source, namespace, runtime, root, sources = context
        exports: MutableMapping[str, tuple[str, str]] = {}
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(path.relative_to(root).as_posix()),
        )
        for statement in runtime.module_imports_for_pymodule(project, module).imports:
            information = statement.import_info
            if not isinstance(information, p.Infra.RopeFromImport) or information.level:
                continue
            module_name = information.module_name
            if module_name.split(".")[0] != namespace.name:
                continue
            for name, _alias in information.names_and_aliases:
                if name == "*":
                    continue
                alias_context = (
                    project,
                    module_name,
                    name,
                    namespace,
                    runtime,
                    root,
                    sources,
                )
                resolved = cls._resolve_settings_export(alias_context)
                if resolved is not None:
                    exports[resolved[0]] = resolved[1]
                else:
                    findings.append(
                        m.Infra.DeclarationRelocationFinding(
                            file_path=path,
                            declaration=f"{module_name}.{name}",
                            expected_owner="external public declaration",
                            reason=(
                                "own-namespace dependency has no "
                                "identity-proven external export"
                            ),
                        )
                    )
        return exports

    @staticmethod
    def _resolve_settings_export(
        context: tuple[
            p.Infra.RopeProject,
            str,
            str,
            Path,
            type[FlextInfraUtilitiesRopeRuntimeModules],
            Path,
            Mapping[Path, str],
        ],
    ) -> tuple[str, tuple[str, str]] | None:
        project, module_name, name, namespace, runtime, root, sources = context
        binding = FlextInfraUtilitiesSemanticDeclarationRelocation._resolve_binding(
            project,
            module_name,
            name,
            root,
            sources,
        )
        if binding is None:
            return None
        owner = binding.get_definition_location()[0]
        resource = owner.get_resource() if owner is not None else None
        if resource is None:
            return None
        target = Path(resource.real_path).resolve()
        if target.is_relative_to(namespace):
            return None
        destination = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
        destination_name = destination.get_name().split(".")[0]
        declared = FlextInfraUtilitiesSemanticDeclarationRelocation._resolve_binding(
            project,
            destination_name,
            name,
            root,
            sources,
        )
        if (
            declared is None
            or not runtime.same_name(binding, declared)
            or destination_name == module_name
        ):
            return None
        return (
            f"{module_name}.{name}",
            (destination_name, name),
        )

    @classmethod
    def _relocate_settings_exports(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        source: str,
        exports: Mapping[str, tuple[str, str]],
    ) -> str:
        """Rebind native import records while retaining their lexical aliases.

        Returns:
            The rewritten source text with rebound import records.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        resource = project.get_resource(
            path.relative_to(Path(project.root.real_path)).as_posix(),
        )
        imports = runtime.module_imports_for_pymodule(
            project,
            FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource),
        )
        rewrites: list[p.Infra.SourceRewrite] = []
        lines = cls._source_lines(source)
        for statement in imports.imports:
            information = statement.import_info
            if not isinstance(information, p.Infra.RopeFromImport):
                continue
            grouped: MutableMapping[str, list[tuple[str, str | None]]] = {}
            changed = False
            for name, alias in information.names_and_aliases:
                destination = exports.get(f"{information.module_name}.{name}")
                bound_alias = alias
                if destination is None:
                    destination = (information.module_name, name)
                else:
                    changed = True
                    bound_alias = alias or (name if destination[1] != name else None)
                grouped.setdefault(destination[0], []).append((
                    destination[1],
                    bound_alias,
                ))
            if not changed:
                continue
            start = lines.get_line_start(statement.start_line)
            end = min(lines.get_line_start(statement.end_line), len(source))
            rewrites.append(
                m.Infra.SourceRewrite(
                    start=start,
                    end=end,
                    text="\n".join(
                        runtime.from_import(
                            module, information.level, tuple(names)
                        ).get_import_statement()
                        for module, names in grouped.items()
                    )
                    + "\n",
                ),
            )
        return FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource,
            source,
            tuple(rewrites),
        ).new_contents

    @staticmethod
    def _source_lines(source: str) -> p.Infra.RopeSourceLines:
        lines = FlextInfraUtilitiesRopeRuntimeRefactors.runtime_callable(
            "rope.base.codeanalyze",
            "SourceLinesAdapter",
        )(source)
        if not isinstance(lines, p.Infra.RopeSourceLines):
            msg = "declaration-relocation: missing native source lines"
            raise TypeError(msg)
        return lines

    @staticmethod
    def _resolve_binding(
        project: p.Infra.RopeProject,
        module_name: str,
        alias_name: str,
        root: Path,
        sources: Mapping[Path, str],
    ) -> p.Infra.RopePyName | None:
        return FlextInfraUtilitiesImportLaw.resolve_declared_binding(
            project, (module_name, alias_name), root, sources
        )

    @classmethod
    def _next_payload(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        _source: str,
        unresolved: set[tuple[Path, str, str]],
    ) -> tuple[p.Infra.RopeScope, p.Infra.RopeScope, p.Infra.RopePyName] | None:
        """Return the first bound payload declaration not already reported.

        Returns:
            The outer owner, payload node and its binding, or ``None``.

        """
        del _source
        root = Path(project.root.real_path)
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(path.relative_to(root).as_posix()),
        )
        module_scope = module.get_scope()
        for outer in module_scope.get_scopes():
            if outer.get_kind() != "Class":
                continue
            for node in outer.get_scopes():
                outer_name = outer.pyobject.get_name()
                node_name = node.pyobject.get_name()
                if (
                    node.get_kind() != "Class"
                    or (path, outer_name, node_name) in unresolved
                ):
                    continue
                binding = cls.payload_declaration(
                    project,
                    path,
                    f"{outer_name}.{node_name}",
                )
                if binding is not None:
                    return outer, node, binding
        return None

    @classmethod
    def _declaration_target(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        declaration: tuple[Path, str],
    ) -> tuple[Path, str, str] | p.Infra.DeclarationRelocationFinding:
        origin, name = declaration
        root = Path(project.root.real_path)
        packages = tuple(
            parent
            for parent in origin.parents
            if (parent / c.Infra.MODELS_PY) in sources
        )
        if len(packages) != 1:
            return m.Infra.DeclarationRelocationFinding(
                file_path=origin,
                declaration=name,
                expected_owner=f"one package {c.Infra.MODELS_PY} facade",
                reason=f"unresolved model facade; found {len(packages)}",
            )
        package = packages[0]
        routes = cls._public_model_routes(project, package)
        if not routes:
            return m.Infra.DeclarationRelocationFinding(
                file_path=origin,
                declaration=name,
                expected_owner=f"lazy m export of {package / c.Infra.MODELS_PY}",
                reason=f"unresolved public lazy model export for {package}",
            )
        targets: list[tuple[Path, str, str]] = []
        for path, source in sources.items():
            if path.parent.parent != package or source.startswith(
                c.Infra.AUTOGEN_MARKER,
            ):
                continue
            family = FlextInfraUtilitiesCodegenNamespace.facade_family_of_directory(
                path.parent.name,
            )
            if family is None or family != "m":
                continue
            owner = workspace.convention(path).module_policy.expected_family
            module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
                project,
                project.get_resource(path.relative_to(root).as_posix()),
            )
            if owner is None or owner not in module.get_attributes():
                continue
            value = module.get_attribute(owner).get_object()
            for composed, route in routes:
                if value in cls.class_ancestry(composed):
                    targets.append((path, owner, route))
        targets = cls._preset_owned_targets(project, declaration, targets)
        if len(targets) != 1:
            return m.Infra.DeclarationRelocationFinding(
                file_path=origin,
                declaration=name,
                expected_owner=(
                    "one authored model owner composed into "
                    f"{package / c.Infra.MODELS_PY}"
                ),
                reason=(
                    "expected one authored composed model owner; found "
                    f"{[f'{path}:{owner}' for path, owner, _route in targets]}"
                ),
            )
        return targets[0]

    @classmethod
    def _preset_owned_targets(
        cls,
        project: p.Infra.RopeProject,
        declaration: tuple[Path, str],
        targets: list[tuple[Path, str, str]],
    ) -> list[tuple[Path, str, str]]:
        """Resolve local composition owners by nested preset source identity.

        Returns:
            Preset-owning candidates, or the unresolved composition candidates.

        """
        root = Path(project.root.real_path)
        outer, name = declaration[1].split(".", 1)
        declared = (
            FlextInfraUtilitiesRopeCore
            .resolve_pymodule(
                project,
                project.get_resource(
                    declaration[0].relative_to(root).as_posix(),
                ),
            )
            .get_attribute(outer)
            .get_object()
            .get_attribute(name)
            .get_object()
        )
        bases = cls.direct_bases(declared)
        related: list[tuple[Path, str, str]] = []
        for path, owner, route in targets:
            value = (
                FlextInfraUtilitiesRopeCore
                .resolve_pymodule(
                    project,
                    project.get_resource(
                        path.relative_to(root).as_posix(),
                    ),
                )
                .get_attribute(owner)
                .get_object()
            )
            # Split-source ancestry is part of the authored declaration graph.
            if any(
                child.pyobject in bases
                for ancestor in cls.class_ancestry(value)
                if FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor)
                for child in ancestor.get_scope().get_scopes()
                if child.get_kind() == "Class"
            ):
                related.append((path, owner, route))
        return related or targets

    @staticmethod
    def _public_model_routes(
        project: p.Infra.RopeProject,
        package: Path,
    ) -> Sequence[tuple[p.Infra.RopePyObject, str]]:
        root = Path(project.root.real_path)
        facade = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(
                (package / c.Infra.MODELS_PY).relative_to(root).as_posix(),
            ),
        )
        initializer = package / c.Infra.INIT_PY
        resource = project.get_resource(initializer.relative_to(root).as_posix())
        initializer_module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project, resource
        )
        exports = FlextInfraUtilitiesRopeSourceBasesAliases.lazy_module_aliases(
            initializer_module.get_name(),
            initializer,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                resource,
                initializer,
            ).read(),
            project=project,
            pymodule=initializer_module,
        )
        if exports.get("m") != facade.get_name():
            return ()
        public = FlextInfraUtilitiesRopeRuntimeTypes.require_source_object(
            facade.get_attribute("m").get_object(), "public model facade"
        )
        routes: list[tuple[p.Infra.RopePyObject, str]] = [(public, "m")]
        scope = public.get_scope()
        routes.extend(
            (child.pyobject, f"m.{child.pyobject.get_name()}")
            for child in scope.get_scopes()
            if child.get_kind() == "Class"
        )
        return routes

    @staticmethod
    def _checked_payload_facade(
        project: p.Infra.RopeProject,
        target: Path,
        exposure: str,
        name: str,
    ) -> p.Infra.RopePyObject:
        """Resolve the destination facade object and reject occupied names.

        Args:
            project: The Rope project owning the cutover sources.
            target: Destination module path of the relocated declaration.
            exposure: Public facade exposure path below the ``m`` namespace.
            name: Public name the relocated declaration will occupy.

        Returns:
            The facade object at the destination exposure path.

        Raises:
            ValueError: If the destination name is already occupied publicly.

        """
        root = Path(project.root.real_path)
        facade = (
            FlextInfraUtilitiesRopeCore
            .resolve_pymodule(
                project,
                project.get_resource(
                    (target.parent.parent / c.Infra.MODELS_PY)
                    .relative_to(root)
                    .as_posix(),
                ),
            )
            .get_attribute("m")
            .get_object()
        )
        for segment in exposure.split(".")[1:]:
            facade = facade.get_attribute(segment).get_object()
        if name in facade.get_attributes():
            msg = (
                f"declaration-relocation: occupied public destination {exposure}.{name}"
            )
            raise ValueError(msg)
        return facade

    @classmethod
    def _relocate_payload(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        declaration: tuple[Path, p.Infra.RopeScope, p.Infra.RopePyName],
        destination: tuple[Path, str, str],
    ) -> MutableMapping[Path, str]:
        origin, node, _binding = declaration
        name = node.pyobject.get_name()
        target, _owner, exposure = destination
        root = Path(project.root.real_path)
        cls._checked_payload_facade(project, target, exposure, name)
        updated = dict(sources)
        for path, source in sources.items():
            resource = project.get_resource(path.relative_to(root).as_posix())
            rewrites = cls._payload_reference_rewrites(
                project,
                resource,
                source,
                declaration,
                f"{exposure}.{name}",
            )
            executable = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
                resource,
                source,
                rewrites,
            ).new_contents
            updated[path] = cls._import_payload_facade(
                project,
                resource,
                (source, executable),
                target,
            )
        imports, dependencies = cls._payload_imports(project, origin, target, node)
        transplanted = cls._payload_transplant(
            project,
            updated,
            declaration,
            dependencies,
        )
        cls._payload_insert(project, updated, destination, imports, transplanted)
        for path, source in sources.items():
            if updated[path] != source:
                updated[path] = cls.remove_orphaned_imports(
                    project,
                    project.get_resource(path.relative_to(root).as_posix()),
                    source,
                    updated[path],
                )
        return updated

    @classmethod
    def remove_orphaned_imports(
        cls,
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        original: str,
        proposed: str,
    ) -> str:
        """Remove only native imports whose last proven use this cutover removed.

        Rope's module query supplies lexical and exported names once; quoted
        type references retain their native lexical-scope identity checks.

        Args:
            project: The Rope project owning the cutover sources.
            resource: Source resource of the rewritten module.
            original: Source text before this cutover's rewrites.
            proposed: Source text after this cutover's rewrites.

        Returns:
            The proposed text with newly orphaned imports removed.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        before = runtime.build_string_module(project, original, resource=resource)
        after = runtime.build_string_module(project, proposed, resource=resource)
        orphaned = cls._used_import_names(project, before) - cls._used_import_names(
            project,
            after,
        )
        if not orphaned:
            return proposed
        reduced: dict[int, tuple[p.Infra.RopeImportStatement, str]] = {}
        for statement in FlextInfraUtilitiesRopeImports.source_import_statements(
            project,
            proposed,
            resource=resource,
        ):
            information = statement.import_info
            retained = tuple(
                (name, alias)
                for name, alias in information.names_and_aliases
                if (alias or name.partition(".")[0]) not in orphaned
            )
            if retained == tuple(information.names_and_aliases):
                continue
            replacement = (
                runtime.from_import(
                    information.module_name,
                    information.level,
                    retained,
                )
                if isinstance(information, p.Infra.RopeFromImport)
                else runtime.normal_import(retained)
            )
            reduced[statement.start_line] = (
                statement,
                replacement.get_import_statement() if retained else "",
            )
        lines = cls._source_lines(proposed)
        return FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource,
            proposed,
            tuple(
                m.Infra.SourceRewrite(
                    start=lines.get_line_start(statement.start_line),
                    end=min(lines.get_line_start(statement.end_line), len(proposed)),
                    text=text,
                )
                for statement, text in cls._laid_out_imports(proposed, reduced)
            ),
        ).new_contents

    @staticmethod
    def _laid_out_imports(
        source: str, reduced: Mapping[int, tuple[p.Infra.RopeImportStatement, str]]
    ) -> Sequence[tuple[p.Infra.RopeImportStatement, str]]:
        """Keep each reduced import in its block and no block without a statement.

        Args:
            source: The source text that holds the imports.
            reduced: By first line, each import with its remaining text; an
                empty text removes it.

        Returns:
            Each import with its complete replacement lines.

        """
        facts = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        laid_out: list[tuple[p.Infra.RopeImportStatement, str]] = []
        for index, fact in enumerate(facts):
            if fact.line not in reduced:
                continue
            statement, text = reduced[fact.line]
            opens = index > 0 and facts[index - 1].indent < fact.indent
            if not text and opens:
                block = takewhile(
                    lambda item, column=fact.indent: item.indent >= column,
                    facts[index:],
                )
                if not any(reduced.get(item.line, (None, "kept"))[1] for item in block):
                    text = "pass"
            laid_out.append((
                statement,
                f"{fact.text[: fact.indent]}{text}\n" if text else "",
            ))
        return laid_out

    @classmethod
    def _used_import_names(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
    ) -> set[str]:
        imports = cls.native_import_infos(project, module)
        names = {
            alias or name.partition(".")[0]
            for information in imports
            for name, alias in information.names_and_aliases
        }
        used = names & (
            FlextInfraUtilitiesRopeRuntimeModules.module_imports_for_pymodule(
                project, module
            ).get_used_names(module)
        )
        types = FlextInfraUtilitiesSemanticFamilyTypeReferences
        for _begin, _end, literal, scope in types.quoted_type_regions(
            module.source_code,
            project,
            module,
        ):
            used.update(cls._quoted_dependency_names(project, scope, literal) & names)
        return used

    @classmethod
    def _payload_reference_rewrites(
        cls,
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        source: str,
        declaration: tuple[Path, p.Infra.RopeScope, p.Infra.RopePyName],
        expression: str,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                resource, resource.path
            ),
        )
        changes: list[p.Infra.SourceRewrite] = []
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.create_occurrence_finder(
            project,
            declaration[1].pyobject.get_name(),
            declaration[2],
            imports=True,
        )
        protected = (
            declaration[1].get_start(),
            declaration[1].get_end(),
        )
        for occurrence in finder.find_occurrences(resource=resource):
            if occurrence.is_defined():
                continue
            if (
                Path(resource.real_path) == declaration[0]
                and protected[0] <= occurrence.lineno <= protected[1]
            ):
                msg = "declaration-relocation: self-dependent payload"
                raise ValueError(msg)
            start, end = FlextInfraUtilitiesRopeRuntimeRefactors.word_primary_range(
                source,
                occurrence.offset,
            )
            changes.append(
                m.Infra.SourceRewrite(
                    start=start,
                    end=end,
                    text=cls._checked_relocation_reference(
                        runtime.scope_at(module, start),
                        expression,
                    ),
                ),
            )

        changes.extend(
            cls._type_identity_rewrites(
                project,
                resource,
                source,
                (declaration[2], expression),
                protected=protected
                if Path(resource.real_path) == declaration[0]
                else None,
            ),
        )
        return cls._non_overlapping_rewrites(changes)

    @staticmethod
    def _non_overlapping_rewrites(
        changes: Sequence[p.Infra.SourceRewrite],
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Keep one replacement per span, dropping those a wider one covers.

        One native content change carries every rewrite of a module, so the
        spans must be disjoint. A span inside another is obsolete: the wider
        replacement rewrites its whole text. A partial overlap is a real
        conflict and fails loud instead of applying either edit.

        Returns:
            The disjoint rewrites in source order.

        Raises:
            ValueError: If two rewrites overlap without one containing the other.

        """
        merged: list[p.Infra.SourceRewrite] = []
        for change in sorted(
            {(item.start, item.end): item for item in changes}.values(),
            key=lambda item: (item.start, item.end),
        ):
            previous = merged[-1] if merged else None
            if previous is None or change.start >= previous.end:
                merged.append(change)
                continue
            if change.end <= previous.end:
                continue
            msg = (
                "declaration-relocation: overlapping payload rewrites "
                f"{previous.start}:{previous.end} and {change.start}:{change.end}"
            )
            raise ValueError(msg)
        return tuple(merged)

    @classmethod
    def _checked_relocation_reference(
        cls, scope: p.Infra.RopeScope, expression: str
    ) -> str:
        root = expression.partition(".")[0]
        if not all(part.isidentifier() for part in expression.split(".")):
            msg = f"quoted type destination is not an identifier chain: {expression}"
            raise TypeError(msg)
        current = scope
        while current.parent is not None:
            names = (
                current.get_names()
                if current.get_kind() == c.Infra.RopeScopeKind.FUNCTION
                else current.get_defined_names()
            )
            if root in names:
                msg = f"shadowed quoted type destination: {expression}"
                raise ValueError(msg)
            current = current.parent
        return expression

    @classmethod
    def _type_identity_rewrites(
        cls,
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        source: str,
        identity: tuple[p.Infra.RopePyName, str],
        *,
        protected: tuple[int, int] | None,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        binding, expression = identity
        types = FlextInfraUtilitiesSemanticFamilyTypeReferences
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                resource, resource.path
            ),
        )
        lines = cls._source_lines(source)
        edits: list[p.Infra.SourceRewrite] = []

        def replace(lexical: p.Infra.RopeScope, value: str) -> str | None:
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            return (
                cls._checked_relocation_reference(lexical, expression)
                if runtime.same_name(binding, runtime.expression_name(lexical, value))
                else None
            )

        runtime = FlextInfraUtilitiesRopeRuntimeModules
        for begin, end, line in types.annotation_regions(source, module):
            if protected is not None and (
                protected[0] <= lines.get_line_number(begin) <= protected[1]
            ):
                continue
            scope = runtime.scope_at(module, begin, declaration_line=line)
            for first, last in types.reference_regions(source[begin:end]):
                start, stop = begin + first, begin + last
                changed = replace(scope, source[start:stop])
                if changed is not None:
                    edits.append(
                        m.Infra.SourceRewrite(start=start, end=stop, text=changed)
                    )
        for begin, end, literal, scope in types.quoted_type_regions(
            source,
            project,
            module,
        ):
            if protected is not None and (
                protected[0] <= lines.get_line_number(begin) <= protected[1]
            ):
                continue
            updated = types.rewrite_type_source(literal, project, scope, replace)
            if updated != literal:
                edits.append(
                    m.Infra.SourceRewrite(start=begin, end=end, text=repr(updated)),
                )
        return tuple(edits)

    @staticmethod
    def _import_payload_facade(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        content: tuple[str, str],
        target: Path,
    ) -> str:
        if content[0] == content[1]:
            return content[0]
        if content[0].startswith(c.Infra.AUTOGEN_MARKER):
            msg = f"declaration-relocation: generated consumer {resource.path}"
            raise ValueError(msg)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        scope = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project, resource
        ).get_scope()
        existing = scope.get_names().get("m")
        expected = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(
                (target.parent.parent / c.Infra.MODELS_PY)
                .relative_to(Path(project.root.real_path))
                .as_posix(),
            ),
        ).get_attribute("m")
        if existing is not None and not runtime.same_name(expected, existing):
            msg = (
                f"declaration-relocation: conflicting model binding in {resource.path}"
            )
            raise ValueError(msg)
        imports = runtime.module_imports_for_pymodule(
            project,
            runtime.build_string_module(project, content[1], resource=resource),
        )
        imports.add_import(
            runtime.from_import(target.parent.parent.name, 0, (("m", None),)),
        )
        return imports.get_changed_source()

    @classmethod
    def _payload_transplant(
        cls,
        project: p.Infra.RopeProject,
        updated: MutableMapping[Path, str],
        declaration: tuple[Path, p.Infra.RopeScope, p.Infra.RopePyName],
        dependencies: Mapping[tuple[int, int], str],
    ) -> tuple[str, str]:
        """Cut the payload body out of its origin and return its text.

        Args:
            project: The Rope project owning the cutover sources.
            updated: Mutable source map mutated in place for the origin file.
            declaration: Origin path, payload scope, and binding triple.
            dependencies: Attribute replacements applied to the payload body.

        Returns:
            The dedented payload text and its original indentation.

        Raises:
            TypeError: A payload or its enclosing declaration lacks a source scope.

        """
        origin, node, _binding = declaration
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        origin_module = runtime.build_string_module(
            project,
            updated[origin],
            resource=project.get_resource(
                origin.relative_to(Path(project.root.real_path)).as_posix(),
            ),
        )
        if node.parent is None:
            message = "payload declaration has no enclosing source scope"
            raise TypeError(message)
        outer_name = node.parent.pyobject.get_name()
        outer = FlextInfraUtilitiesRopeRuntimeTypes.require_source_object(
            origin_module.get_attribute(outer_name).get_object(), outer_name
        ).get_scope()
        payload = FlextInfraUtilitiesRopeRuntimeTypes.require_source_object(
            outer.pyobject.get_attribute(node.pyobject.get_name()).get_object(),
            node.pyobject.get_name(),
        ).get_scope()
        lines = cls._source_lines(updated[origin])
        start = lines.get_line_start(payload.get_start())
        end = min(lines.get_line_end(payload.get_end()) + 1, len(updated[origin]))
        transferred = dedent(
            cls._dependency_source(
                updated[origin][start:end],
                dependencies,
            )
        )
        body_statements = tuple(
            statement
            for statement in FlextInfraUtilitiesRopeStructure.logical_statements(
                updated[origin]
            )
            if outer.get_start() < statement.line <= outer.get_end()
            and not start <= statement.start_offset < end
        )
        indentation = lines.get_line(payload.get_start())[
            : len(lines.get_line(payload.get_start()))
            - len(lines.get_line(payload.get_start()).lstrip())
        ]
        updated[origin] = (
            updated[origin][:start]
            + ("" if body_statements else indentation + "pass\n")
            + updated[origin][end:]
        )
        return transferred, indentation

    @classmethod
    def _payload_insert(
        cls,
        project: p.Infra.RopeProject,
        updated: MutableMapping[Path, str],
        target: tuple[Path, str, str],
        imports: tuple[p.Infra.RopeImportInfo, ...],
        transplanted: tuple[str, str],
    ) -> None:
        """Insert the transplanted payload into its destination owner scope.

        Args:
            project: The Rope project owning the cutover sources.
            updated: Mutable source map mutated in place for the target file.
            target: Destination path, owner name, and exposure triple.
            imports: Required imports added to the destination module.
            transplanted: Payload text and indentation from the origin cut.

        """
        transferred, indentation = transplanted
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        resource = project.get_resource(
            target[0].relative_to(Path(project.root.real_path)).as_posix()
        )
        destination = runtime.build_string_module(
            project, updated[target[0]], resource=resource
        )
        owner = FlextInfraUtilitiesRopeRuntimeTypes.require_source_object(
            destination.get_attribute(target[1]).get_object(), target[1]
        ).get_scope()
        target_lines = cls._source_lines(updated[target[0]])
        first = target_lines.get_line_start(owner.get_body_start())
        last = min(
            target_lines.get_line_end(owner.get_end()) + 1, len(updated[target[0]])
        )
        body = updated[target[0]][first:last]
        whitespace = body[: len(body) - len(body.lstrip())]
        if not whitespace or "\n" in whitespace:
            whitespace = " " * (
                len(target_lines.get_line(owner.get_start()))
                - len(target_lines.get_line(owner.get_start()).lstrip())
                + len(indentation)
            )
        inserted = indent(transferred.rstrip() + "\n", whitespace)
        if body.strip() == "pass":
            updated[target[0]] = (
                updated[target[0]][:first] + inserted + updated[target[0]][last:]
            )
        else:
            # Local preset references bind only after the target's original body.
            updated[target[0]] = (
                updated[target[0]][:last] + "\n" + inserted + updated[target[0]][last:]
            )
        organized = runtime.module_imports_for_pymodule(
            project,
            runtime.build_string_module(project, updated[target[0]], resource=resource),
        )
        for information in imports:
            organized.add_import(information)
        updated[target[0]] = organized.get_changed_source()

    @classmethod
    def _payload_imports(
        cls,
        project: p.Infra.RopeProject,
        origin: Path,
        target: Path,
        node: p.Infra.RopeScope,
    ) -> tuple[
        tuple[p.Infra.RopeImportInfo, ...],
        Mapping[tuple[int, int], str],
    ]:
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        root = Path(project.root.real_path)
        source = FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
            project.get_resource(origin.relative_to(root).as_posix()),
            origin,
        ).read()
        destination = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(target.relative_to(root).as_posix()),
        ).get_scope()
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                project.get_resource(origin.relative_to(root).as_posix()), origin
            ),
        )
        scope = module.get_scope()
        imports: MutableMapping[str, p.Infra.RopeImportInfo] = {}
        for information in cls.native_import_infos(project, module):
            for name, alias in information.names_and_aliases:
                imports[alias or name.split(".")[0]] = information
        dependencies, required = cls._payload_dependency_routes(
            (project, scope),
            destination,
            target,
            node,
        )
        for name in sorted(
            cls._payload_dependency_names(project, module, node, source, dependencies)
        ):
            if hasattr(builtins, name) and name not in scope.get_defined_names():
                continue
            statement = imports.get(name)
            if statement is None or (
                isinstance(statement, p.Infra.RopeFromImport) and statement.level
            ):
                msg = (
                    "declaration-relocation: unresolved/outer dependency "
                    f"{origin}:{node.pyobject.get_name()} -> {name}"
                )
                raise ValueError(msg)
            existing = destination.get_names().get(name)
            original = scope.get_names().get(name)
            if existing is not None and (
                original is None or not runtime.same_name(original, existing)
            ):
                msg = f"declaration-relocation: conflicting dependency {target}:{name}"
                raise ValueError(msg)
            if existing is None:
                aliases = tuple(
                    (imported_name, alias)
                    for imported_name, alias in statement.names_and_aliases
                    if (alias or imported_name.split(".")[0]) == name
                )
                imported = (
                    runtime.from_import(statement.module_name, statement.level, aliases)
                    if isinstance(statement, p.Infra.RopeFromImport)
                    else runtime.normal_import(aliases)
                )
                required.append(imported)
        return tuple(required), dependencies

    @classmethod
    def native_import_infos(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
    ) -> tuple[p.Infra.RopeImportInfo, ...]:
        """Read native import records, including native guarded source regions.

        Returns:
            Every native import record of the module, top-level and guarded.

        Raises:
            ValueError: If native import records differ from their lexical occurrences;
                or if native import token has no enclosing logical statement.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        records = FlextInfraUtilitiesRopeImports.source_import_statements(
            project,
            module.source_code,
        )
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.lexical_occurrence_finder(
            project, "import"
        )
        tokens = tuple(
            occurrence.offset for occurrence in finder.find_occurrences(pymodule=module)
        )
        if len(tokens) != len(records):
            msg = "native import records differ from their lexical occurrences"
            raise ValueError(msg)
        guard = cls.identity_name(project, c.Infra.TYPING_GUARD_IDENTITY)
        facts = FlextInfraUtilitiesRopeStructure.logical_statements(module.source_code)
        selected: list[p.Infra.RopeImportInfo] = []
        conditions: list[tuple[int, bool]] = []
        position = 0
        for statement in facts:
            while conditions and statement.indent <= conditions[-1][0]:
                conditions.pop()
            words = statement.text.strip().split(maxsplit=1)
            head = words[0].rstrip(":") if words else ""
            if head in {
                "else",
                "elif",
                "except",
                "finally",
                "try",
                "with",
                "for",
                "while",
            }:
                # Module scope does not make a conditional import unconditional.
                # Only the explicitly proven typing guard may be promoted.
                conditions.append((statement.indent, False))
            if statement.category == c.Infra.StatementCategory.IF_GUARD:
                expression = (
                    statement.text.strip().removeprefix("if ").partition(":")[0]
                )
                expression = expression.removesuffix(" is True").strip()
                conditions.append((
                    statement.indent,
                    all(
                        part.isidentifier() and not keyword.iskeyword(part)
                        for part in expression.split(".")
                    )
                    and runtime.same_name(
                        guard,
                        runtime.expression_name(module.get_scope(), expression),
                    ),
                ))
            while position < len(tokens) and tokens[position] < statement.end_offset:
                offset = tokens[position]
                record = records[position]
                position += 1
                if offset < statement.start_offset:
                    msg = "native import token has no enclosing logical statement"
                    raise ValueError(msg)
                if runtime.scope_at(module, offset).get_kind() == "Module" and all(
                    condition for _indent, condition in conditions
                ):
                    selected.append(record.import_info)
        return tuple(selected)

    @staticmethod
    def _dependency_source(
        source: str,
        dependencies: Mapping[tuple[int, int], str],
    ) -> str:
        """Rewrite only bound executable attributes, retaining ordinary strings.

        Returns:
            Source rebound to the resolved dependency owners.

        """
        rewrites = sorted(
            (start, stop - start, text) for (start, stop), text in dependencies.items()
        )
        end = -1
        selected: list[tuple[int, int, str]] = []
        for start, length, replacement in sorted(
            rewrites, key=lambda row: (row[0], -row[1])
        ):
            if start >= end:
                selected.append((start, length, replacement))
                end = start + length
        for start, length, replacement in reversed(selected):
            source = source[:start] + replacement + source[start + length :]
        return source

    @classmethod
    def _payload_dependency_names(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        node: p.Infra.RopeScope,
        source: str,
        dependencies: Mapping[tuple[int, int], str],
    ) -> set[str]:
        """Keep original imports only when transferred code still loads them.

        Returns:
            The unreplaced original dependency roots.

        """
        lines = cls._source_lines(source)
        begin = lines.get_line_start(node.get_start())
        end = min(lines.get_line_end(node.get_end()) + 1, len(source))
        types = FlextInfraUtilitiesSemanticFamilyTypeReferences
        changed = cls._dependency_source(source[begin:end], dependencies)
        remaining = {
            changed[start:stop].split(".")[0]
            for start, stop in types.reference_regions(changed)
        }
        original = cls._payload_loaded_names(project, module, node, source)
        replaced = {
            source[begin + first : begin + last].split(".", maxsplit=1)[0]
            for first, last in dependencies
            if source[begin + first : begin + last]
            .split(".", maxsplit=1)[0]
            .isidentifier()
        }
        for (first, last), text in dependencies.items():
            old = types.string_constant(source[begin + first : begin + last])
            new = types.string_constant(text)
            if old is not None and new is not None:
                replaced.update(
                    cls._quoted_dependency_names(project, module.get_scope(), old)
                    - cls._quoted_dependency_names(project, module.get_scope(), new),
                )
                remaining.update(
                    cls._quoted_dependency_names(project, module.get_scope(), new),
                )
        return original - (replaced - remaining)

    @classmethod
    def _payload_dependency_routes(
        cls,
        context: tuple[p.Infra.RopeProject, p.Infra.RopeScope],
        destination: p.Infra.RopeScope,
        target: Path,
        node: p.Infra.RopeScope,
    ) -> tuple[
        Mapping[tuple[int, int], str],
        list[p.Infra.RopeImportInfo],
    ]:
        """Resolve nested dependencies to their authored declaration identities.

        Conflicting owners surface as ``ValueError`` during owner resolution.

        Returns:
            Attribute replacements and required direct owner imports.

        Raises:
            TypeError: The dependency scope lacks its native source module.

        """
        dependencies: MutableMapping[tuple[int, int], str] = {}
        imports: MutableMapping[str, p.Infra.RopeImportInfo] = {}
        module = context[1].pyobject.get_module()
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module):
            message = "payload dependency scope has no native source module"
            raise TypeError(message)
        source = module.source_code
        lines = cls._source_lines(source)
        first = lines.get_line_start(node.get_start())
        last = min(lines.get_line_end(node.get_end()) + 1, len(source))
        types = FlextInfraUtilitiesSemanticFamilyTypeReferences
        annotations = types.annotation_regions(source, module)
        for (
            begin,
            end,
        ) in FlextInfraUtilitiesSemanticFamilyTypeReferences.reference_regions(
            source[first:last]
        ):
            item = source[first + begin : first + end]
            if "." not in item:
                continue
            line = next(
                (
                    declaration_line
                    for start, stop, declaration_line in annotations
                    if start <= first + begin < first + end <= stop
                ),
                None,
            )
            lexical = FlextInfraUtilitiesRopeRuntimeModules.scope_at(
                module,
                first + begin,
                declaration_line=line,
            )
            replacement = cls._dependency_replacement(
                (context[0], lexical),
                destination,
                target,
                item,
                imports,
            )
            if replacement is None:
                continue
            dependencies[begin, end] = replacement
        for begin, end, literal, lexical in types.quoted_type_regions(
            source,
            context[0],
            module,
        ):
            if not first <= begin < end <= last:
                continue
            changed = types.rewrite_type_source(
                literal,
                context[0],
                lexical,
                lambda scope, value: cls._dependency_replacement(
                    (context[0], scope),
                    destination,
                    target,
                    value,
                    imports,
                ),
            )
            if changed != literal:
                dependencies[begin - first, end - first] = repr(changed)
        return dependencies, list(imports.values())

    @classmethod
    def _dependency_replacement(
        cls,
        context: tuple[p.Infra.RopeProject, p.Infra.RopeScope],
        destination: p.Infra.RopeScope,
        target: Path,
        expression: str,
        imports: MutableMapping[str, p.Infra.RopeImportInfo],
    ) -> str | None:
        owner = cls._payload_dependency_owner(context, expression, target)
        if owner is None:
            return None
        provider, outer, child = owner
        resource = provider.get_resource()
        if resource is not None and Path(resource.real_path).resolve() == target:
            return child
        existing = destination.get_names().get(outer)
        declared = provider.get_attribute(outer)
        if existing is not None and not FlextInfraUtilitiesRopeRuntimeModules.same_name(
            existing,
            declared,
        ):
            msg = f"declaration-relocation: conflicting dependency {target}:{outer}"
            raise ValueError(msg)
        if existing is None:
            imports[outer] = FlextInfraUtilitiesRopeRuntimeModules.from_import(
                provider.get_name(),
                0,
                ((outer, None),),
            )
        return f"{outer}.{child}"

    @classmethod
    def _payload_dependency_owner(
        cls,
        context: tuple[p.Infra.RopeProject, p.Infra.RopeScope],
        item: str,
        target: Path,
    ) -> tuple[p.Infra.RopePyModule, str, str] | None:
        """Find a unique same-package nested declaration, never a facade alias.

        External providers retain their declared import. Native source admission
        errors propagate for unresolved declarations inside the target package.

        Returns:
            The declaring module, outer class and nested declaration, if unique.

        """
        project, scope = context
        segments = item.split(".")
        imported = FlextInfraUtilitiesRopeRuntimeModules.expression_name(
            scope,
            segments[0],
        )
        if (
            isinstance(imported, p.Infra.RopeImportedName)
            and imported.imported_module.module_name is not None
            and not imported.imported_module.level
        ):
            provider_path = FlextInfraUtilitiesRopeRuntimeModules.imported_module_path(
                project, imported
            )
            if not provider_path.is_relative_to(target.parent.parent):
                return None
            binding = cls._resolve_binding(
                project,
                imported.imported_module.module_name,
                imported.imported_name,
                Path(project.root.real_path),
                {},
            )
            if (
                binding is not None
                and len(segments) == cls._COMPOSED_REFERENCE_SEGMENTS
            ):
                owned = cls._composed_dependency_owner(
                    binding.get_object(), segments[1], target
                )
                if owned is not None:
                    return owned
            for segment in segments[1:]:
                if binding is None:
                    break
                binding = binding.get_object().get_attributes().get(segment)
        else:
            binding = FlextInfraUtilitiesRopeRuntimeModules.expression_name(scope, item)
        if binding is None:
            return None
        provider, line = binding.get_definition_location()
        if provider is None or line is None:
            return None
        source = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            provider.get_module()
        )
        resource = source.get_resource()
        if (
            resource is None
            or Path(resource.real_path).resolve().parent.parent != target.parent.parent
        ):
            return None
        owners = [
            (outer, child)
            for outer in source.get_scope().get_scopes()
            if outer.get_kind() == "Class"
            for child in outer.get_scopes()
            if child.get_kind() == "Class" and child.get_start() == line
        ]
        return (
            (
                source,
                owners[0][0].pyobject.get_name(),
                owners[0][1].pyobject.get_name(),
            )
            if len(owners) == 1
            else None
        )

    @classmethod
    def _composed_dependency_owner(
        cls,
        composed: p.Infra.RopePyObject,
        name: str,
        target: Path,
    ) -> tuple[p.Infra.RopePyModule, str, str] | None:
        """Bind preset and primitive exports to the class that declares them.

        Returns:
            The unique authored declaring owner, including assigned primitives.

        Raises:
            TypeError: An authored declaring owner has no native source module.
            ValueError: If multiple authored owners declare the dependency.

        """
        owners: list[tuple[p.Infra.RopePyModule, str, str]] = []
        for ancestor in cls.class_ancestry(composed):
            if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor):
                continue
            scope = ancestor.get_scope()
            provider = ancestor.get_module()
            resource = provider.get_resource()
            if resource is None:
                continue
            if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(provider):
                message = "declaration owner requires a native source module"
                raise TypeError(message)
            path = Path(resource.real_path).resolve()
            if (
                path.parent.parent == target.parent.parent
                and name in scope.get_defined_names()
            ):
                owners.append((provider, ancestor.get_name(), name))
        if len(owners) > 1:
            msg = f"declaration-relocation: ambiguous dependency owner {name}"
            raise ValueError(msg)
        return owners[0] if owners else None

    @classmethod
    def _payload_loaded_names(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        node: p.Infra.RopeScope,
        source: str,
    ) -> set[str]:
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        first, last = node.get_region()
        resource = module.get_resource()
        loaded: set[str] = set()
        for name, binding in module.get_scope().get_names().items():
            finder = FlextInfraUtilitiesRopeRuntimeRefactors.create_occurrence_finder(
                project,
                name,
                binding,
                imports=False,
            )
            if any(
                not occurrence.is_defined() and first <= occurrence.offset < last
                for occurrence in finder.find_occurrences(resource=resource)
            ):
                loaded.add(name)
        types = FlextInfraUtilitiesSemanticFamilyTypeReferences
        for begin, end, literal, lexical in types.quoted_type_regions(
            source, project, module
        ):
            if first <= begin < end <= last:
                for name in cls._quoted_dependency_names(project, lexical, literal):
                    binding = runtime.expression_name(lexical, name)
                    supplier, line = (
                        binding.get_definition_location()
                        if binding is not None
                        else (None, None)
                    )
                    if (
                        supplier is module
                        and line is not None
                        and (node.get_start() <= line <= node.get_end())
                    ):
                        continue
                    loaded.add(name)
        return loaded

    @classmethod
    def _quoted_dependency_names(
        cls,
        project: p.Infra.RopeProject,
        scope: p.Infra.RopeScope,
        source: str,
    ) -> set[str]:
        names: set[str] = set()

        def collect(_scope: p.Infra.RopeScope, expression: str) -> None:
            del _scope
            names.add(expression.partition(".")[0])

        FlextInfraUtilitiesSemanticFamilyTypeReferences.rewrite_type_source(
            source,
            project,
            scope,
            collect,
        )
        return names

    @classmethod
    def preflight_semantic_import_graph(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        original: Mapping[Path, str],
        proposed: Mapping[Path, str],
        *,
        moves: Mapping[Path, Path] | None = None,
    ) -> None:
        """Expose the existing graph guard for a composed semantic candidate."""
        cls._preflight_declaration_graph(workspace, original, proposed, moves=moves)

    @staticmethod
    def _preflight_declaration_graph(
        workspace: p.Infra.RopeWorkspaceDsl,
        original: Mapping[Path, str],
        proposed: Mapping[Path, str],
        *,
        moves: Mapping[Path, Path] | None = None,
    ) -> None:
        """Reject new runtime cycles in the proposed immutable import graph.

        A cycle of the original graph is not new when ``moves`` only gave some
        of its modules another place.

        Raises:
            ValueError: If declaration-relocation.

        """
        project = workspace.rope_project
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            project, original
        ) as before:
            old, named = FlextInfraUtilitiesCodemodProject.snapshot_import_graph(before)
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            project, proposed
        ) as after:
            new, placed = FlextInfraUtilitiesCodemodProject.snapshot_import_graph(after)
        cycles = FlextInfraUtilitiesCodemodProject.project_import_cycles(new)
        renamed = {
            named[source]: placed[target]
            for source, target in (moves or {}).items()
            if source in named and target in placed
        }
        baseline = {
            renamed.get(name, name): frozenset(
                renamed.get(member, member) for member in members
            )
            for name, members in (
                FlextInfraUtilitiesCodemodProject.project_import_cycles(old).items()
            )
        }
        introduced = {
            name: members
            for name, members in cycles.items()
            if baseline.get(name) != members
        }
        if introduced:
            edges = {
                name: sorted(new[name] & members)
                for name, members in introduced.items()
            }
            msg = (
                "declaration-relocation: proposed runtime import cycle; "
                f"nothing published: {edges}"
            )
            raise ValueError(msg)


__all__: list[str] = ["FlextInfraUtilitiesSemanticDeclarationRelocation"]
