# AUTO-GENERATED FILE — Regenerate with: make check
"""Project model data contracts by authenticated declaring source module.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from flext_infra import p


class _FlextInfraUtilitiesModelsProtocolProjectionCache:
    """Calls to ``FlextInfraUtilitiesModelsProtocolProjectionCache``."""

    @staticmethod
    def cached_protocol_projection(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        package_name: str | None,
        project: Callable[
            [], p.Result[tuple[Mapping[Path, str], frozenset[Path], tuple[str, ...]]]
        ],
    ) -> p.Result[tuple[Mapping[Path, str], frozenset[Path]]]:
        """Serve the stored projection whose inputs all answer alike, else project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolProjectionCache,
        )

        part = FlextInfraUtilitiesModelsProtocolProjectionCache
        return part.cached_protocol_projection(
            repository_root, source_project, package_name, project
        )

    @staticmethod
    def protocol_projection_cache_key(
        repository_root: Path, package_name: str | None
    ) -> p.Result[str]:
        """Key one package projection by everything outside its source view.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolProjectionCache,
        )

        part = FlextInfraUtilitiesModelsProtocolProjectionCache
        return part.protocol_projection_cache_key(repository_root, package_name)


class _FlextInfraUtilitiesModelsProtocolSources:
    """Calls to ``FlextInfraUtilitiesModelsProtocolSources``."""

    @staticmethod
    def is_mirror_package_seed(plan: p.Infra.CodegenFilePlan) -> bool:
        """Whether ``plan`` is a mirror package seed that lazy-init replaces.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.is_mirror_package_seed(plan)

    @staticmethod
    def model_protocol_declarations(
        repository_root: Path, source_project: p.Infra.RopeProject
    ) -> tuple[tuple[str, str, Path], ...]:
        """Compose native declaration witnesses for selected model suppliers.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.model_protocol_declarations(repository_root, source_project)

    @staticmethod
    def model_protocol_routes(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
    ) -> Mapping[str, str]:
        """Map every model route of the workspace to its projected protocol.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.model_protocol_routes(repository_root, source_project)

    @staticmethod
    def protocol_model_declarations_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        package_name: str | None = None,
    ) -> tuple[tuple[str, str, Path], ...]:
        """Read native model, protocol and destination witnesses from one projector.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_declarations_from_source(
            repository_root, source_project, package_name=package_name
        )

    @staticmethod
    def protocol_model_package_names(
        repository_root: Path, source_project: p.Infra.RopeProject
    ) -> tuple[str, ...]:
        """Name every package the model projection covers, namespaces first.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_package_names(repository_root, source_project)

    @staticmethod
    def protocol_model_projection_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        package_name: str | None = None,
    ) -> p.Result[tuple[Mapping[Path, str], frozenset[Path]]]:
        """Plan protocol mirrors and the generated modules no model owns anymore.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )
        layout = projection.source_layout()
        if layout is None:
            return ()
        inventory = projection.source_model_inventory()
        return () if inventory is None else projection.source_model_declarations()

    class _ModelProtocolProjection(
        FlextInfraUtilitiesSemanticCutover,
        FlextInfraUtilitiesModelsProtocolContracts,
    ):
        """Bind declaring-module projection to one native source candidate."""

        def __init__(
            self,
            repository_root: Path,
            source_project: p.Infra.RopeProject,
            *,
            workspace: p.Infra.RopeWorkspaceDsl | None = None,
            package_name: str | None = None,
        ) -> None:
            self.repository_root = repository_root
            self.project = source_project
            self._workspace = workspace
            self._bound_package_name = package_name
            self._documentation_language: t.Infra.DocumentationLanguage | None = None
            self.models: dict[str, p.Infra.RopePyName] = {}
            self.destinations: dict[str, Path] = {}
            self.canonical_routes: dict[str, str] = {}
            self.facades: dict[str, p.Infra.RopePyName] = {}
            self.package: Path | None = None
            self.package_name = ""
            self.class_stem = ""
            self.imports: dict[str, str] = {}
            self.selected: set[str] = set()
            self.references: dict[str, str] = {}
            self.parameters: set[str] = set()
            self.type_parameters: dict[str, list[t.Infra.AstTypeParameter]] = {}
            self.dependencies: set[str] = set()
            self.member_cache: dict[str, p.Infra.RopePyName | None] = {}
            self.source_package_name = ""
            self.source_model_protocols: dict[str, str] = {}
            self.source_model_protocol_destinations: dict[str, Path] = {}
            self.source_model_protocol_classes: dict[
                Path, list[tuple[ast.ClassDef, tuple[str, ...], ast.Module]]
            ] = {}
            self.source_field_cache: dict[str, tuple[_SourceFieldProjection, ...]] = {}
            self.source_frozen_heir_bases: frozenset[str] | None = None
            # Invocation-local: a native resource's real path resolves once.
            self.resolved_paths: dict[str, Path] = {}
            self.source_model_protocol_routes: dict[str, str] = {}
            self.source_protocol_retirements: dict[
                Path, tuple[tuple[str, str], ...]
            ] = {}
            # Generated protocol modules whose models are all gone.
            self.retired_projections: frozenset[Path] = frozenset()
            # Warnings this projection emitted; a cache hit replays them.
            self.diagnostics: list[str] = []
            self.source_protocol_rewrites: dict[
                Path, tuple[p.Infra.SourceRewrite, ...]
            ] = {}
            self.source_model_aliases: dict[
                str,
                tuple[Path, ast.TypeAlias, ast.Module, ast.ClassDef],
            ] = {}
            self.source_model_facade_protocols: dict[str, str] = {}
            self.source_model_facade_import_roots: frozenset[str] = frozenset()
            # Invocation-local: one facade owner's published attributes resolve
            # once, shared by every root walk of the run.
            self.source_facade_attributes: dict[
                str,
                list[
                    tuple[
                        str,
                        p.Infra.RopePyName,
                        p.Infra.RopePyObject | None,
                    ]
                ],
            ] = {}
            # Invocation-local: a native class's elected identity resolves once.
            self.source_class_identities: dict[str, tuple[str, str]] = {}
            # Invocation-local: one facade ownership walk per package.
            self.source_model_facade_results: dict[
                str,
                tuple[
                    dict[str, str],
                    dict[str, str],
                    dict[str, str],
                    frozenset[str],
                ],
            ] = {}
            self.source_model_facade_model_routes: dict[str, str] = {}
            self.source_model_frozen: dict[str, bool] = {}
            self.source_model_root_annotations: dict[str, ast.expr] = {}
            self.source_model_package_exports: dict[tuple[str, str], str] = {}
            self.source_module_names: dict[int, str] = {}
            self.source_family_classes: dict[str, tuple[str, str, bool]] = {}
            self.source_copy_facade: tuple[str, str] | None = None
            self.source_copy_siblings: dict[str, str] = {}
            self.source_field_trees: dict[int, ast.Module] = {}
            self.source_method_cache: dict[
                str, tuple[ast.FunctionDef | ast.AsyncFunctionDef, ...]
            ] = {}
            # Invocation-local identity memos: one annotation compare resolves
            # the same declared route and native expression repeatedly.
            self.source_qualified_names: dict[tuple[str, str], p.Infra.RopePyName] = {}
            self.source_denotations: dict[tuple[int, str, str, str], bool] = {}
            # Keep each compared scope alive so its id cannot be reused by a
            # different scope while a memo entry is still addressable.
            self.source_denotation_scopes: list[p.Infra.RopeScope] = []

        @property
        def workspace(self) -> p.Infra.RopeWorkspaceDsl:
            """Semantic workspace required by the full projector.

            Raises:
                RuntimeError: The source-only bootstrap has no Rope workspace.

            """
            if self._workspace is None:
                message = "semantic protocol projection requires a Rope workspace"
                raise RuntimeError(message)
            return self._workspace

        @property
        def documentation_language(self) -> t.Infra.DocumentationLanguage:
            """The owning project's authenticated generated documentation language."""
            if self._documentation_language is None:
                artifacts = FlextInfraUtilitiesProjectManagedArtifacts
                declaration = artifacts.load_repository_declaration_inputs(
                    self.repository_root, source_project=self.project
                ).unwrap()
                project = declaration.spec.project
                self._documentation_language = (
                    project.documentation_language
                    if project is not None
                    else FlextInfraUtilitiesDocsScopeState.docs_documentation_language({
                        "documentation_language": m.Infra.ProjectSpec.model_fields[
                            "documentation_language"
                        ].get_default(),
                    })
                )
            return self._documentation_language

        def sources(self) -> p.Result[Mapping[Path, str]]:
            """Inventory declaring model sources before any semantic module opens.

            Returns:
                Generated data contracts, or the inventory or render failure;
                ``retired_projections`` names the modules this run retires.

            """
            # Pydantic evaluates annotations while Rope opens a semantic module.
            # Bootstrap must therefore derive the first mirror from the overlaid
            # source bytes, before a missing ``p`` facade member can make a model
            # declaration unopenable.
            return self._source_model_sources()

        def domain_sources(
            self, reference: p.Infra.SourceClassReference
        ) -> p.Result[Mapping[Path, str]]:
            """Project one declared domain composition without electing other owners.

            The selection names a native source holder already composed by both
            public facades. Its part contracts remain authenticated inputs; a
            complete projection still validates every model and collision.

            Returns:
                The selected canonical sibling protocol source.

            Raises:
                ValueError: The reference is not one public local domain owner.

            """
            layout = self.source_layout()
            if layout is None or len(reference.attributes) != 1:
                message = "domain projection requires one declared holder"
                raise ValueError(message)
            package_dir, class_stem, package_name = layout
            self.package = package_dir
            self.package_name = package_name
            self.class_stem = class_stem
            owner = self._source_class(
                self.qualified_name(
                    self.project,
                    reference.attributes[0],
                    module_name=reference.target,
                )
            )
            qualified = ".".join((reference.target, *reference.attributes))
            if ".".join(self._source_class_identity(owner)) != qualified or (
                reference.qualified_base and reference.qualified_base != qualified
            ):
                message = "domain projection reference has another owner"
                raise ValueError(message)
            facade = (
                self.project
                .get_module(f"{package_name}.models")
                .get_attribute("m")
                .get_object()
            )
            if not self._source_facade_composes(facade, owner):
                message = "domain owner is not composed by its model facade"
                raise ValueError(message)
            rendered = self._source_domain_facade_protocols(
                package_dir, package_name, {}, selected_owner=owner
            )
            if len(rendered) != 1:
                message = "domain owner has no unique protocol sibling"
                raise ValueError(message)
            relative, content = next(iter(rendered.items()))
            declarations = [
                node.name
                for node in ast.parse(content).body
                if isinstance(node, ast.ClassDef)
            ]
            if len(declarations) != 1:
                message = "domain protocol has no unique declared holder"
                raise ValueError(message)
            owner = self._source_class(
                self.project.get_module(self.module_name_for(relative)).get_attribute(
                    declarations[0]
                )
            )
            facade = (
                self.project
                .get_module(f"{package_name}.protocols")
                .get_attribute("p")
                .get_object()
            )
            if not self._source_facade_composes(facade, owner):
                message = "domain holder is not composed by its protocol facade"
                raise ValueError(message)
            return r[Mapping[Path, str]].ok(rendered)

        def _source_facade_composes(
            self,
            facade: p.Infra.RopePyObject,
            owner: p.Infra.RopeSourceClass,
        ) -> bool:
            """Prove a holder through native MRO and declared facade namespaces.

            Returns:
                Whether a public facade composition reaches the selected holder.

            """
            model_base = self.qualified_name(
                self.project, "BaseModel", module_name="pydantic"
            ).get_object()
            pending = [facade]
            visited: set[str] = set()
            while pending:
                current = pending.pop()
                if not self.py_class(current):
                    continue
                identity = FlextInfraUtilitiesRopeRuntime.native_object_identity(
                    current
                )
                if identity in visited:
                    continue
                visited.add(identity)
                if owner in current.get_mro():
                    return True
                pending.extend(
                    value
                    for binding in current.get_attributes().values()
                    if self.py_class(value := binding.get_object())
                    and model_base not in value.get_mro()
                )
            return False

        def _source_class_identity(
            self, value: p.Infra.RopeSourceClass
        ) -> tuple[str, str]:
            """Retain native qualnames under the declaring module's elected identity.

            Returns:
                The authenticated module import path and native class scope path.

            Raises:
                ValueError: The native declaration has no qualified scope path.

            """
            identity = FlextInfraUtilitiesRopeRuntime.native_object_identity(value)
            remembered = self.source_class_identities.get(identity)
            if remembered is not None:
                return remembered
            _module, separator, declaration = identity.partition("::")
            if not separator or not declaration:
                message = "source class has no native declaration identity"
                raise ValueError(message)
            elected = (
                FlextInfraUtilitiesProjectDiscovery.module_name_for_provider(
                    value.get_module(), source_project=self.project
                ),
                declaration,
            )
            self.source_class_identities[identity] = elected
            return elected

        def source_model_declarations(self) -> tuple[tuple[str, str, Path], ...]:
            """Pair native models with existing contracts or planned projections.

            Returns:
                Model identity, protocol identity and its existing or planned source.

            Raises:
                ValueError: An admitted declaration has no native binding or source.

            """
            declarations: list[tuple[str, str, Path]] = []
            facade = self._source_class(
                self.qualified_name(
                    self.project,
                    "p",
                    module_name=f"{self.source_package_name}.protocols",
                )
            )
            for destination, classes in self.source_model_protocol_classes.items():
                for _node, path, tree in classes:
                    module_name = self.source_module_names[id(tree)]
                    model = ".".join((module_name, *path))
                    source = self.qualified_name(
                        self.project, ".".join(path), module_name=module_name
                    )
                    target_binding = self.resolve_symbol(
                        facade.get_scope(),
                        self.source_model_protocol_routes[model].removeprefix("p."),
                    )
                    if target_binding is None:
                        protocol = ".".join((
                            FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
                                destination,
                                project_root=self.repository_root,
                                source_project=self.project,
                            ),
                            self._source_destination_holder(destination),
                            self.source_model_protocols[model],
                        ))
                        protocol_source = destination
                    else:
                        target = self._source_class(target_binding)
                        resource = target.get_module().get_resource()
                        if resource is None:
                            message = f"protocol declaration has no source: {model}"
                            raise ValueError(message)
                        protocol = ".".join(self._source_class_identity(target))
                        protocol_source = Path(resource.real_path)
                    declarations.append((
                        ".".join(
                            self._source_class_identity(self._source_class(source))
                        ),
                        protocol,
                        protocol_source,
                    ))
            return tuple(declarations)

        def source_model_inventory(
            self,
            *,
            index_inherited_only: bool = True,
        ) -> (
            tuple[
                Path,
                str,
                dict[Path, list[tuple[ast.ClassDef, tuple[str, ...], ast.Module]]],
            ]
            | None
        ):
            """Inventory and index local model declarations from the source view.

            Both the protocol projection and its consumer route table read this
            one index, so a model identity resolves to the same public Protocol
            route wherever it is projected or received. A consumer of routes
            also needs inherited routes when the package declares no models.

            Returns:
                The package directory, its name and the grouped declarations, or
                None when source declares no model layout.

            """
            self.source_field_cache.clear()
            layout = self.source_layout()
            if layout is None:
                return None
            package_dir, class_stem, package_name = layout
            self.package = package_dir
            self.package_name = package_name
            self.class_stem = class_stem
            self.source_package_name = package_name
            models_root = package_dir / "_models"
            grouped: dict[
                Path, list[tuple[ast.ClassDef, tuple[str, ...], ast.Module]]
            ] = {}
            for directory, _children, files in self.project.source_walk(models_root):
                for filename in sorted(files):
                    source_path = directory / filename
                    if (
                        source_path.suffix != ".py"
                        or source_path.name == c.Infra.INIT_PY
                    ):
                        continue
                    model_module = ".".join((
                        package_name,
                        "_models",
                        *source_path.relative_to(models_root).with_suffix("").parts,
                    ))
                    if self.project.find_module(model_module) is None:
                        # A file under _models that the package's import tree
                        # does not expose has no projection owner; it is
                        # reported and skipped, never a reason to abort the
                        # whole census.
                        diagnostic = (
                            "protocol inventory skips a non-importable "
                            f"model module: {model_module}"
                        )
                        self.diagnostics.append(diagnostic)
                        u.Cli.warning(diagnostic)
                        continue
                    tree = ast.parse(
                        self.project.source_text(source_path), filename=str(source_path)
                    )
                    self.source_module_names[id(tree)] = model_module
                    classes = [
                        (*entry, tree)
                        for entry in self._source_model_classes(tree, model_module)
                    ]
                    classes.extend(
                        self._source_composed_model_classes(
                            package_dir, models_root, model_module, tree
                        )
                    )
                    if not classes:
                        continue
                    destination = (
                        package_dir
                        / "_protocols"
                        / source_path.relative_to(models_root)
                    )
                    grouped[destination] = classes
            if grouped or index_inherited_only:
                self._source_index_model_protocols(package_dir, package_name, grouped)
            return package_dir, package_name, grouped

        def _source_composed_model_classes(
            self,
            package_dir: Path,
            models_root: Path,
            family_module: str,
            family_source: ast.Module,
        ) -> Iterator[tuple[ast.ClassDef, tuple[str, ...], ast.Module]]:
            """Elect layer-zero models composed by the authored family module.

            Yields:
                The native declarations from same-package superclass owners.

            """
            module = self.project.get_module(family_module)
            owners: dict[str, tuple[Path, set[tuple[str, ...]]]] = {}
            # A nested model the family redeclares shadows the inherited one
            # under MRO; only the family's own declaration is projected.
            shadowed: dict[str, set[tuple[str, ...]]] = {}
            for statement in family_source.body:
                if not isinstance(statement, ast.ClassDef) or not statement.bases:
                    continue
                overrides = {
                    member.name
                    for member in statement.body
                    if isinstance(member, ast.ClassDef)
                }
                family = self._source_class(module.get_attribute(statement.name))
                for base in family.get_superclasses():
                    if not self.py_class(base):
                        continue
                    resource = base.get_module().get_resource()
                    if resource is None:
                        continue
                    path = Path(resource.real_path)
                    if not path.is_relative_to(package_dir) or path.is_relative_to(
                        models_root
                    ):
                        continue
                    name, owner = self._source_class_identity(base)
                    scope = tuple(owner.split("."))
                    owners.setdefault(name, (path, set()))[1].add(scope)
                    shadowed.setdefault(name, set()).update(
                        (*scope, member) for member in overrides
                    )
            for name, (source, scopes) in owners.items():
                tree = ast.parse(self.project.source_text(source), filename=str(source))
                self.source_module_names[id(tree)] = name
                for model, path in self._source_model_classes(tree, name):
                    if any(
                        path[: len(scope)] == scope
                        and path[: len(scope) + 1] not in shadowed[name]
                        for scope in scopes
                    ):
                        yield model, path, tree

        def _source_model_sources(self) -> p.Result[Mapping[Path, str]]:
            """Project local Pydantic declarations using only the source view.

            The source inventory deliberately does not consult ``m`` or ``p``.
            Those facades are consumers of this projection and may be incomplete
            during bootstrap. Projections whose models are gone retire in the
            same candidate, hidden from the rest of the projection so no facade
            composes them; ``retired_projections`` records the retired modules.

            Returns:
                Same-path protocol mirror sources derived from local model files.

            """
            result_type = r[Mapping[Path, str]]
            inventory = self.source_model_inventory(index_inherited_only=False)
            if inventory is None:
                return result_type.ok({})
            package_dir, package_name, grouped = inventory
            # Every module a model declaration still maps to stays owned, even
            # when no public Protocol owner is elected for it in this run.
            retired = self._source_retired_projections(package_dir, grouped)
            self.retired_projections = frozenset(
                relative for relative, source in retired.items() if source is None
            )
            grouped = self._source_owned_model_protocols(grouped)
            declared = FlextInfraUtilitiesWorkspaceSnapshot.workspace_declared_sources(
                self.repository_root,
                (),
                {
                    self.repository_root / relative: source
                    for relative, source in retired.items()
                },
                source_project=self.project,
            )
            with self.project.source_view(
                declared_files=declared, additional_source_folders=None
            ):
                rendered = self._source_rendered_model_sources(
                    package_dir, package_name, grouped
                )
            return result_type.ok({
                **{
                    relative: source
                    for relative, source in retired.items()
                    if source is not None
                },
                **rendered,
            })

        def _source_retired_projections(
            self,
            package_dir: Path,
            grouped: Mapping[
                Path, list[tuple[ast.ClassDef, tuple[str, ...], ast.Module]]
            ],
        ) -> dict[Path, str | None]:
            """Retire the projections of protocol modules no model owns anymore.

            A generated module whose every contract is a projection retires
            whole, and so does a mirror an earlier run left with no contract;
            an authored module keeps its authored contracts and loses only the
            projected ones. Modules a model still owns are reconciled
            by their own render.

            Returns:
                Relative paths mapped to the pruned source, or ``None`` to retire.

            """
            protocols = package_dir / "_protocols"
            retired: dict[Path, str | None] = {}
            if not self.project.source_query(protocols, "isdir"):
                return retired
            owned = {destination.resolve() for destination in grouped}
            normalize = FlextInfraUtilitiesProtectedEditLinting.normalize_python_text
            # Nested mirror packages (``_protocols/_config``) are walked too: an
            # authored port never carries the projection docstring, so only
            # projected contracts retire wherever they live.
            for directory, _children, files in self.project.source_walk(protocols):
                for name in files:
                    path = directory / name
                    if (
                        not name.endswith(c.Infra.EXT_PYTHON)
                        or name.startswith("_")
                        or path.resolve() in owned
                    ):
                        continue
                    source = self.project.source_text(path)
                    pruned = self._source_retire_stale_contracts(source, frozenset())
                    generated = source.startswith(c.Infra.AUTOGEN_MARKER)
                    if pruned == source and not (
                        generated and self._source_is_empty_mirror(source)
                    ):
                        continue
                    relative = path.relative_to(self.repository_root)
                    contracts = [
                        node
                        for holder in ast.parse(pruned).body
                        if isinstance(holder, ast.ClassDef)
                        for node in holder.body
                        if isinstance(node, ast.ClassDef)
                    ]
                    retired[relative] = (
                        None
                        if generated and not contracts
                        else normalize(path, pruned).unwrap()
                    )
            return retired

        @staticmethod
        def _source_is_empty_mirror(source: str) -> bool:
            """Tell a mirror left without contracts from a composing facade.

            Returns:
                Whether every holder is a projected one with no base and nothing
                but its docstring.

            """
            projected = c.Infra.DocumentationText.MODEL_PROTOCOL_OWNER.value
            holders = [
                node
                for node in ast.parse(source).body
                if isinstance(node, ast.ClassDef)
            ]
            return bool(holders) and all(
                not holder.bases
                and len(holder.body) == 1
                and ast.get_docstring(holder) in projected
                for holder in holders
            )

        @staticmethod
        def _source_retire_stale_contracts(source: str, kept: frozenset[str]) -> str:
            """Remove the projected contracts whose model no longer exists.

            Only a contract carrying the projection docstring is generated
            output; authored contracts are never removed.

            Returns:
                ``source`` without the projected contracts absent from ``kept``.

            Raises:
                ValueError: A holder would keep no declaration at all.

            """
            projected = c.Infra.DocumentationText.MODEL_PROTOCOL_CONTRACT.value
            lines = source.splitlines(keepends=True)
            spans: list[tuple[int, int]] = []
            for holder in ast.parse(source).body:
                if not isinstance(holder, ast.ClassDef):
                    continue
                stale = [
                    node
                    for node in holder.body
                    if isinstance(node, ast.ClassDef)
                    and node.name not in kept
                    and ast.get_docstring(node) in projected
                ]
                if stale and len(stale) == len(holder.body):
                    message = (
                        f"protocol holder {holder.name} keeps no declaration "
                        "after retiring its projected contracts"
                    )
                    raise ValueError(message)
                spans.extend(
                    (
                        (
                            node.decorator_list[0].lineno
                            if node.decorator_list
                            else node.lineno
                        )
                        - 1,
                        node.end_lineno or node.lineno,
                    )
                    for node in stale
                )
            for start, end in reversed(spans):
                del lines[start:end]
            return "".join(lines)

        def _source_rendered_model_sources(
            self,
            package_dir: Path,
            package_name: str,
            grouped: Mapping[
                Path, list[tuple[ast.ClassDef, tuple[str, ...], ast.Module]]
            ],
        ) -> dict[Path, str]:
            """Render every owned protocol module and the facades composing them.

            Returns:
                Relative paths mapped to their projected sources.

            """
            rendered: dict[Path, str] = {}
            for destination, classes in sorted(grouped.items()):
                owner = self._source_generated_holder(destination)
                content = self._source_render_module(
                    destination, owner, classes, package_name
                )
                normalized = (
                    FlextInfraUtilitiesProtectedEditLinting.normalize_python_text(
                        destination,
                        normalize_protocol_source(
                            content,
                            package_name=package_name,
                            filename=str(destination),
                        ),
                    ).unwrap()
                )
                self._source_validate_generated_module(normalized, destination, owner)
                rendered[destination.relative_to(self.repository_root)] = normalized
            rendered.update(
                self._source_domain_facade_protocols(
                    package_dir, package_name, rendered
                )
            )
            facade = self._source_protocol_aggregate(
                package_dir, self.class_stem, rendered
            )
            if facade is not None:
                rendered[
                    (package_dir / c.Infra.PROTOCOLS_PY).relative_to(
                        self.repository_root
                    )
                ] = facade
            self._source_apply_protocol_rewrites(package_dir, rendered)
            # Displaced authored Protocols retire in the candidate that composes
            # their projected owners, so no public route is ever unbound.
            # A module this run retires whole already leaves with its contracts.
            root = self.repository_root.resolve()
            for (
                relative,
                source,
            ) in FlextInfraUtilitiesModelsProtocolRetirement.retired_sources(
                self.project,
                self.repository_root,
                {
                    path: entries
                    for path, entries in self.source_protocol_retirements.items()
                    if path.relative_to(root) not in self.retired_projections
                },
                rendered,
            ).items():
                rendered[relative] = (
                    FlextInfraUtilitiesProtectedEditLinting.normalize_python_text(
                        self.repository_root / relative, source
                    ).unwrap()
                )
            for relative, source in rendered.items():
                self._source_validate_generated_module(
                    source,
                    self.repository_root / relative,
                    relative.with_suffix("").name,
                )
            return rendered

        def _source_apply_protocol_rewrites(
            self, package_dir: Path, rendered: dict[Path, str]
        ) -> None:
            """Move uses of displaced Protocols to their planned routes in ``rendered``.

            Raises:
                ValueError: If retired Protocol route has no planned holder.

            """
            # Uses that named a displaced Protocol move to its facade route in
            # the same candidate, before the declaration itself retires.
            # Inside the package's own families the facade letter is either
            # forbidden or another package's: a use moves to the generated
            # holder class, imported through its family package; elsewhere it
            # moves to the facade route.
            package_root = package_dir.resolve()
            for site, rewrites in self.source_protocol_rewrites.items():
                relative = site.relative_to(self.repository_root.resolve())
                original = rendered.get(relative, self.project.source_text(site))
                planned_rewrites = list(rewrites)
                family_imports: list[tuple[str, str]] = []
                if site.is_relative_to(package_root) and site.relative_to(
                    package_root
                ).parts[0].startswith("_"):
                    planned_rewrites = []
                    for rewrite in rewrites:
                        planned = self._source_planned_protocol(rewrite.text)
                        if planned is None:
                            message = (
                                "retired Protocol route has no planned holder: "
                                f"{rewrite.text} at {site}"
                            )
                            raise ValueError(message)
                        _member, holder, module = planned
                        planned_rewrites.append(
                            rewrite.model_copy(
                                update={
                                    "text": ".".join((
                                        holder,
                                        rewrite.text.rpartition(".")[2],
                                    ))
                                }
                            )
                        )
                        family_imports.append((module.rpartition(".")[0], holder))
                if relative in rendered:
                    # The module was already rendered by this candidate, so the
                    # native offsets no longer apply: each original qualified
                    # expression is replaced as a whole token instead.
                    disk = self.project.source_text(site)
                    source = original
                    for rewrite in planned_rewrites:
                        source = re.sub(
                            rf"(?<![\w.]){re.escape(disk[rewrite.start : rewrite.end])}"
                            r"(?![\w])",
                            rewrite.text,
                            source,
                        )
                else:
                    source = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
                        resource=FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                            self.project, site
                        ),
                        source=original,
                        rewrites=planned_rewrites,
                    ).new_contents
                # Model annotations are evaluated by validation at runtime.
                runtime_required = not site.is_relative_to(package_root / "_protocols")
                for family, holder in dict.fromkeys(family_imports):
                    source = FlextInfraUtilitiesTransformerHeader.ensure_alias_import(
                        source, family, holder, runtime_required=runtime_required
                    )
                normalized = (
                    FlextInfraUtilitiesProtectedEditLinting.normalize_python_text(
                        self.repository_root / relative, source
                    ).unwrap()
                )
                rendered[relative] = self._source_wrap_overflowing_spellings(
                    self.repository_root / relative,
                    normalized,
                    tuple(rewrite.text for rewrite in planned_rewrites),
                )

        def _source_domain_facade_protocols(
            self,
            package_dir: Path,
            package_name: str,
            rendered: Mapping[Path, str],
            *,
            selected_owner: p.Infra.RopeSourceClass | None = None,
        ) -> dict[Path, str]:
            """Derive missing sibling holders from authenticated model compositions.

            A model owner, base or Protocol counterpart that is ambiguous or
            absent fails the per-domain projection with ``ValueError``.

            Returns:
                Canonical protocol composition modules for private model domains.

            """
            models_root = package_dir / "_models"
            prefixes, public_ancestry = self._source_domain_public_ancestry(
                package_name
            )
            model_base = self.qualified_name(
                self.project, "BaseModel", module_name="pydantic"
            ).get_object()
            template = (
                FlextInfraUtilitiesGitignore.codegen_templates_root(
                    config.Infra.codegen
                )
                / c.Infra.TEMPLATE_MODEL_PROTOCOL
            )
            result: dict[Path, str] = {}
            for model_domain, _children, _files in self.project.source_walk(
                models_root
            ):
                entry = self._source_domain_protocol_entry(
                    model_domain,
                    (package_dir, package_name),
                    rendered,
                    (prefixes, (prefixes[0], public_ancestry, model_base), template),
                    selected_owner,
                )
                if entry is not None:
                    result[entry[0]] = entry[1]
            return result

        def _source_domain_protocol_entry(
            self,
            model_domain: Path,
            package: tuple[Path, str],
            rendered: Mapping[Path, str],
            scope: tuple[
                tuple[str, str], tuple[str, set[str], p.Infra.RopePyObject], Path
            ],
            selected_owner: p.Infra.RopeSourceClass | None,
        ) -> tuple[Path, str] | None:
            """Project one private model domain's protocol composition holder.

            Returns:
                The relative holder path and its source, or None when the domain
                declares no applicable public composition.

            Raises:
                ValueError: If the domain owner mismatches its path or declares
                    no part composition.

            """
            prefixes, publics, template = scope
            composed = self._source_domain_composition(
                model_domain, package, publics, selected_owner
            )
            if composed is None:
                return None
            (declaration, owner, chain), (model_sibling, protocol_sibling, in_place) = (
                composed
            )
            models_root = package[0] / "_models"
            protocol_owner = self._source_domain_protocol_owner(
                declaration.name,
                chain,
                (model_sibling, models_root),
                prefixes,
                in_place=in_place,
            )
            bases, imports = self._source_domain_part_bases(
                self._source_domain_part_classes(
                    declaration, owner, model_sibling, models_root
                ),
                package,
                rendered,
            )
            if not bases:
                msg = f"model domain owner has no part composition: {model_sibling}"
                raise ValueError(msg)
            return protocol_sibling.relative_to(
                self.repository_root
            ), self._source_domain_protocol_source(
                (protocol_owner, bases, imports),
                package,
                protocol_sibling,
                rendered,
                template,
            )

        def _source_domain_composition(
            self,
            model_domain: Path,
            package: tuple[Path, str],
            publics: tuple[str, set[str], p.Infra.RopePyObject],
            selected_owner: p.Infra.RopeSourceClass | None,
        ) -> (
            tuple[
                tuple[ast.ClassDef, p.Infra.RopeSourceClass, list[str]],
                tuple[Path, Path, bool],
            ]
            | None
        ):
            """Locate and unwrap the public composition owning one model domain.

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_projection_from_source(
            repository_root, source_project, package_name=package_name
        )

    @staticmethod
    def protocol_model_routes_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        package_name: str | None = None,
    ) -> Mapping[str, str]:
        """Map model identity routes to public protocol routes without publishing.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_routes_from_source(
            repository_root, source_project, package_name=package_name
        )

    @staticmethod
    def protocol_model_sources(
        workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[Mapping[Path, str]]:
        """Return protocol sources without importing or publishing the target.

        The part documents the rest.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_sources(workspace)

    @staticmethod
    def protocol_model_sources_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        domain_owner: p.Infra.SourceClassReference | None = None,
        package_name: str | None = None,
    ) -> p.Result[Mapping[Path, str]]:
        """Plan protocol mirrors directly from an overlaid source project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_sources_from_source(
            repository_root,
            source_project,
            domain_owner=domain_owner,
            package_name=package_name,
        )


class FlextInfraUtilitiesModelsProtocol(
    _FlextInfraUtilitiesModelsProtocolProjectionCache,
    _FlextInfraUtilitiesModelsProtocolSources,
):
    """Own the model protocol projector behind one public contract."""


__all__: list[str] = ["FlextInfraUtilitiesModelsProtocol"]
