"""Load and compose project-owned managed-artifact configuration.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import stat
from collections.abc import Mapping, MutableMapping
from copy import deepcopy
from functools import lru_cache, partial
from pathlib import Path
from typing import TYPE_CHECKING

from flext_cli import u
from flext_core import FlextStrictYamlConfigSource

import flext_infra
from flext_infra import _typings, c, p, t
from flext_infra._utilities import FlextInfraUtilitiesNativeTooling, _project

if TYPE_CHECKING:
    from collections.abc import Callable, MutableSequence, Sequence


class FlextInfraUtilitiesProjectManagedArtifacts(FlextInfraUtilitiesNativeTooling):
    """Single owner for ``ManagedArtifacts`` across ``config/*.yaml`` files."""

    @staticmethod
    def codegen_bootstrap_provider_available(
        entry: p.Infra.TemplateEntrySpec,
        workspace: p.Infra.WorkspaceSpec,
    ) -> bool:
        """Apply a bootstrap artifact only where its executor is provided.

        Returns:
            True when the artifact applies to this workspace.

        """
        return entry.bootstrap_distribution is None or any(
            _typings.FlextInfraTypesAdapters.DISTRIBUTION.validate_python(
                repository.distribution
            )
            == entry.bootstrap_distribution
            for repository in (workspace.repository, *workspace.subprojects)
        )

    @classmethod
    def load_codegen_inputs(
        cls,
        repository_root: Path,
        *,
        projections: tuple[p.Infra.CodegenLayerProjection, ...] = (),
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[p.Infra.CodegenInputs]:
        """Load one root's full policy through the ordered strict YAML source.

        An injected source project serves the same file observations to its
        consumer, including read-only dependency projects.

        Returns:
            The effective codegen declaration and exact consulted file snapshots.

        """
        result_type = flext_infra.r[p.Infra.CodegenInputs]
        document = cls.load_config_document_inputs(
            repository_root,
            filename=c.Infra.CODEGEN_CONFIG_FILENAME,
            projections=projections,
            source_project=source_project,
        )
        if document.failure:
            return result_type.from_failure(document)
        loaded = flext_infra.r[
            tuple[p.Infra.CodegenConfigSpec, c.Infra.ProjectKind]
        ].create_from_callable(
            partial(
                cls._repository_codegen_spec,
                document.value.values,
                repository_root.resolve(),
                source_project=source_project,
            ),
        )
        if loaded.failure:
            return result_type.from_failure(loaded)
        spec, kind = loaded.value
        ceiling = flext_infra.config.Infra.execution_budget.max_parallel
        admission = spec.make.admission
        workers = {
            "max_processes": admission.max_processes,
            **{
                f"overrides.{verb}.max_processes": limits.max_processes
                for verb, limits in admission.verb_limits.items()
            },
        }
        for key, count in workers.items():
            if count > ceiling:
                return result_type.fail(
                    f"make.admission {key} {count} exceeds execution_budget "
                    f"max_parallel {ceiling}"
                )
        return result_type.ok(
            flext_infra.m.Infra.CodegenInputs.model_validate({
                "spec": (spec),
                "kind": (kind),
                "sources": (document.value.sources),
            }),
        )

    @classmethod
    def load_codegen_policy(
        cls,
        repository_root: Path,
    ) -> p.Result[p.Infra.CodegenConfigSpec]:
        """Read strict policy without parsing the source it will govern.

        Returns:
            The effective declaration or its original configuration failure.

        """
        document = cls.load_config_document_inputs(
            repository_root, filename=c.Infra.CODEGEN_CONFIG_FILENAME
        )
        if document.failure:
            return flext_infra.r[p.Infra.CodegenConfigSpec].from_failure(document)
        return flext_infra.r[p.Infra.CodegenConfigSpec].create_from_callable(
            partial(
                cls._validated_codegen_policy, document.value.values, repository_root
            )
        )

    @classmethod
    def contained_write_targets(
        cls,
        project_root: Path,
        targets: Sequence[Path],
        *,
        authority: Path | None = None,
    ) -> tuple[Path, ...]:
        """Admit write targets only inside one declared FLEXT-writable project.

        Every target resolves with its symbolic links, so a path that merely
        reaches a file through a link (an editable install's link tree, a
        Python-path entry) is judged by the file it would write. The project
        is classified through native project facts: a third-party fork is
        never a FLEXT write target. A project outside ``authority`` (the root
        a verb runs on) is admitted only when its native facts establish FLEXT
        governance.

        Returns:
            The resolved targets, in the given order.

        Raises:
            ValueError: A target escapes the project, the project is a
                third-party fork, or a foreign project has no FLEXT consumption.

        """
        project = project_root.resolve()
        # Containment must not parse the obsolete policy a migration replaces.
        kind = (
            _project.FlextInfraUtilitiesProjectDiscoveryShape
        ).detected_project_kind(project)
        if kind is c.Infra.ProjectKind.THIRD_PARTY_FORK:
            msg = f"third-party fork is never a FLEXT write target: {project}"
            raise ValueError(msg)
        if (
            authority is not None
            and not project.is_relative_to(authority.resolve())
            and kind not in c.Infra.TOOLCHAIN_GOVERNED_KINDS
        ):
            msg = (
                f"write project {project} is outside the selected root "
                f"{authority.resolve()} and has no native FLEXT consumption"
            )
            raise ValueError(msg)
        resolved = tuple(target.resolve() for target in targets)
        for target, physical in zip(targets, resolved, strict=True):
            if not physical.is_relative_to(project):
                msg = (
                    f"write target escapes its declared project root {project}: "
                    f"{target} -> {physical}"
                )
                raise ValueError(msg)
        return resolved

    @classmethod
    def load_tooling_inputs(
        cls,
        repository_root: Path,
        *,
        projections: tuple[p.Infra.CodegenLayerProjection, ...] = (),
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[p.Infra.ToolingInputs]:
        """Elect tooling policy and capture every consulted configuration layer.

        Returns:
            The project-specific document and unchanged source snapshots.

        """
        result_type = flext_infra.r[p.Infra.ToolingInputs]
        document = cls.load_config_document_inputs(
            repository_root,
            filename="tooling.yaml",
            projections=projections,
            source_project=source_project,
        )
        if document.failure:
            return result_type.from_failure(document)
        raw = u.Cli.json_walk_path(document.value.values, ("Infra", "tooling"))
        try:
            section = u.Cli.config_decode(
                u.json_mapping_adapter().validate_python(raw),
                flext_infra.m.Infra.ToolConfigDocument,
            )
        except flext_infra.m.ValidationError as exc:
            return result_type.fail(str(exc))
        admitted_paths = cls.native_tool_search_path_admission(section, repository_root)
        if admitted_paths.failure:
            return result_type.from_failure(admitted_paths)
        return result_type.ok(
            flext_infra.m.Infra.ToolingInputs(
                document=section,
                sources=document.value.sources,
            ),
        )

    @classmethod
    def load_repository_declaration_inputs(
        cls,
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[p.Infra.RepositoryDeclarationInputs]:
        """Validate only repository policy through the same captured YAML layers.

        An absent optional repository subsection declares no self-owned deltas.
        Invalid declared policy retains its cause; unrelated editor or tool policy
        belongs to its own typed consumer and does not determine topology.

        Returns:
            Strict repository policy with current consulted source snapshots.

        """
        return cls._repository_declaration_inputs(
            repository_root, source_project=source_project
        )

    @classmethod
    def _repository_declaration_inputs(
        cls,
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[p.Infra.RepositoryDeclarationInputs]:
        """Validate repository policy from the selected view's captured YAML layers.

        Returns:
            Strict repository policy with current consulted source snapshots.

        """
        result_type = flext_infra.r[p.Infra.RepositoryDeclarationInputs]
        document = cls.load_config_document_inputs(
            repository_root,
            filename=c.Infra.CODEGEN_CONFIG_FILENAME,
            source_project=source_project,
        )
        if document.failure:
            return result_type.from_failure(document)
        codegen = u.Cli.json_walk_path(document.value.values, ("Infra", "codegen"))
        section = flext_infra.r[t.JsonMapping].create_from_callable(
            partial(u.json_mapping_adapter().validate_python, codegen),
        )
        if section.failure:
            return result_type.from_failure(section)
        repository = section.value.get("repository", {})
        detected = flext_infra.r[c.Infra.ProjectKind].create_from_callable(
            partial(
                _project.FlextInfraUtilitiesProjectDiscoveryShape.detected_project_kind,
                repository_root,
                source_project=source_project,
            )
        )
        if detected.failure:
            return result_type.from_failure(detected)
        try:
            loaded = u.Cli.config_decode(
                u.json_mapping_adapter().validate_python(repository),
                flext_infra.m.Infra.RepositoryDeltaSpec,
            )
        except flext_infra.m.ValidationError as exc:
            return result_type.fail(str(exc))
        return result_type.ok(
            flext_infra.m.Infra.RepositoryDeclarationInputs(
                spec=loaded,
                kind=detected.value,
                sources=document.value.sources,
            ),
        )

    @classmethod
    def load_config_document_inputs(
        cls,
        repository_root: Path,
        *,
        filename: str,
        projections: tuple[p.Infra.CodegenLayerProjection, ...] = (),
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[p.Infra.ConfigDocumentInputs]:
        """Capture and compose one F.yaml through the same strict layer reader.

        Returns:
            The typed document and ordered snapshots, with no ambient source lookup.

        """
        result_type = flext_infra.r[p.Infra.ConfigDocumentInputs]
        captured = cls._captured_config_layers(
            repository_root,
            filename=filename,
            projections=projections,
            source_project=source_project,
        )
        if captured.failure:
            return result_type.from_failure(captured)
        selected, snapshots = captured.value
        loaded = flext_infra.r[t.JsonMapping].create_from_callable(
            partial(
                cls._repository_config_document,
                selected,
                snapshots,
                projections,
                source_project=source_project,
            ),
        )
        if loaded.failure:
            return result_type.from_failure(loaded)
        return result_type.ok(
            flext_infra.m.Infra.ConfigDocumentInputs(
                values=loaded.value,
                sources=snapshots,
            ),
        )

    @staticmethod
    def _captured_config_layers(
        repository_root: Path,
        *,
        filename: str,
        projections: tuple[p.Infra.CodegenLayerProjection, ...],
        source_project: p.Infra.RopeProject | None,
    ) -> p.Result[tuple[tuple[Path, ...], tuple[p.Cli.AtomicFileState, ...]]]:
        """Elect one F.yaml's ordered layers and capture each layer's bytes once.

        Returns:
            The elected layer paths and their exact captured states.

        """
        result_type = flext_infra.r[
            tuple[tuple[Path, ...], tuple[p.Cli.AtomicFileState, ...]]
        ]
        elected = (
            flext_infra.r[tuple[Path, ...]].create_from_callable(
                partial(
                    flext_infra.FlextInfraConfig.config_sources_for_repository,
                    repository_root,
                    filename=filename,
                ),
            )
            if source_project is None
            else flext_infra.r[tuple[Path, ...]].ok(())
        )
        if elected.failure:
            return result_type.from_failure(elected)
        layers = flext_infra.FlextInfraConfig.config_layer_paths_for_repository(
            repository_root,
            filename=filename,
        )
        selected = tuple(dict.fromkeys(layers))
        if any(projection.path not in selected[1:] for projection in projections):
            error = ValueError(
                "projected codegen declaration is outside elected layers"
            )
            return result_type.fail(str(error), exception=error)
        snapshots: list[p.Cli.AtomicFileState] = []
        for path in selected:
            if source_project is not None:
                snapshots.append(
                    source_project.source_state(path, required=path == selected[0])
                )
                continue
            observed = u.Cli.atomic_read_binary_file_state(
                path,
                required=path == selected[0] or path in elected.value,
            )
            if observed.failure:
                return result_type.from_failure(observed)
            snapshots.append(observed.value)
        return result_type.ok((selected, tuple(snapshots)))

    @classmethod
    def load_refactor_csv_campaigns(
        cls,
        repository_root: Path,
        *,
        catalogue_inputs: MutableSequence[p.Cli.AtomicFileState] | None = None,
    ) -> p.Result[p.Infra.RefactorCsvCampaignsSpec]:
        """Elect only this target's declared campaigns through its F.yaml layers.

        Returns:
            The validated campaign declaration; generic defaults own an empty set.

        """
        document = cls.load_config_document_inputs(
            repository_root,
            filename=c.Infra.INFRA_CONFIG_FILENAME,
        )
        if document.failure:
            return flext_infra.r[p.Infra.RefactorCsvCampaignsSpec].from_failure(
                document
            )
        if catalogue_inputs is not None:
            catalogue_inputs.extend(document.value.sources)
        try:
            campaigns = u.Cli.config_decode(
                u.json_mapping_adapter().validate_python(
                    u.Cli.json_walk_path(
                        document.value.values,
                        ("Infra", "refactor_csv_campaigns"),
                    ),
                ),
                flext_infra.m.Infra.RefactorCsvCampaignsSpec,
            )
        except flext_infra.m.ValidationError as exc:
            return flext_infra.e.fail_validation(
                error=exc,
                result_type=flext_infra.r[p.Infra.RefactorCsvCampaignsSpec],
            )
        return flext_infra.r[p.Infra.RefactorCsvCampaignsSpec].ok(campaigns)

    @classmethod
    def project_codegen_inputs(
        cls,
        repository_root: Path,
        captured: p.Infra.CodegenInputs,
        *,
        projections: tuple[p.Infra.CodegenLayerProjection, ...] = (),
        include_local: bool = True,
    ) -> p.Result[p.Infra.CodegenInputs]:
        """Project pending layers from captured bytes without rereading their sources.

        Returns:
            A validated preview retaining the original input identities.

        """
        result_type = flext_infra.r[p.Infra.CodegenInputs]
        layers = flext_infra.FlextInfraConfig.config_layer_paths_for_repository(
            repository_root,
            filename=c.Infra.CODEGEN_CONFIG_FILENAME,
        )
        if not captured.sources:
            error = ValueError("codegen projection requires captured library inputs")
            return result_type.fail(str(error), exception=error)
        if captured.sources[0].path != layers[0] or any(
            state.path not in layers for state in captured.sources
        ):
            error = ValueError("captured codegen inputs do not belong to this root")
            return result_type.fail(str(error), exception=error)
        selected = tuple(
            dict.fromkeys(
                layers if include_local else layers[:2],
            ),
        )
        if any(projection.path not in selected[1:] for projection in projections):
            error = ValueError(
                "projected codegen declaration is outside elected layers"
            )
            return result_type.fail(str(error), exception=error)
        loaded = flext_infra.r[
            tuple[p.Infra.CodegenConfigSpec, c.Infra.ProjectKind]
        ].create_from_callable(
            lambda: cls._repository_codegen_spec(
                cls._repository_config_document(
                    selected, captured.sources, projections
                ),
                repository_root,
            ),
        )

        def codegen_inputs(
            validated: tuple[p.Infra.CodegenConfigSpec, c.Infra.ProjectKind],
        ) -> p.Infra.CodegenInputs:
            spec, kind = validated
            return flext_infra.m.Infra.CodegenInputs.model_validate({
                "spec": (spec),
                "kind": (kind),
                "sources": (captured.sources),
            })

        return loaded.map(codegen_inputs)

    @staticmethod
    def read_codegen_config_document(content: bytes) -> p.Result[t.JsonMapping]:
        """Parse captured YAML bytes through the single strict config transport.

        Returns:
            A mapping, including the source's defined empty-document representation.

        """
        return flext_infra.r[t.JsonMapping].create_from_callable(
            partial(
                FlextInfraUtilitiesProjectManagedArtifacts._parse_codegen_config_document,
                content,
            ),
        )

    @staticmethod
    def _parse_codegen_config_document(content: bytes) -> t.JsonMapping:
        """Apply the strict source's mapping and empty-document contracts.

        Returns:
            Validated configuration values from immutable source bytes.

        """
        return FlextInfraUtilitiesProjectManagedArtifacts._copied_config_content(
            content
        )

    @staticmethod
    def _copied_config_content(content: bytes) -> t.JsonMapping:
        """Copy the memoized parse into a document the caller owns.

        The parse is memoized per exact immutable source bytes; each caller
        receives a fresh copy, so no consumer can alter another's view.

        Returns:
            A configuration document owned by this caller.

        """
        return deepcopy(
            FlextInfraUtilitiesProjectManagedArtifacts._parsed_config_content(content),
        )

    @staticmethod
    @lru_cache(maxsize=c.Infra.CONTENT_CACHE_MAXSIZE)
    def _parsed_config_content(content: bytes) -> t.JsonMapping:
        """Memoize successful strict parsing of exact immutable source bytes.

        Exceptions leave unchanged and are never cached. The admission owner
        copies each successful value before exposing it to consumers.

        Returns:
            The validated document owned by this content memo.

        """
        parsed = FlextStrictYamlConfigSource.unique_key_load(
            content.decode(c.DEFAULT_ENCODING),
        )
        return (
            {} if parsed is None else u.json_mapping_adapter().validate_python(parsed)
        )

    @staticmethod
    def _repository_codegen_spec(
        document: t.JsonMapping,
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> tuple[p.Infra.CodegenConfigSpec, c.Infra.ProjectKind]:
        """Validate composed policy with its model's already-compiled schema.

        Returns:
            The validated full repository codegen policy and the governance
            kind detected from native project facts.

        """
        spec = FlextInfraUtilitiesProjectManagedArtifacts._validated_codegen_policy(
            document, repository_root
        )
        kind = _project.FlextInfraUtilitiesProjectDiscoveryShape.detected_project_kind(
            repository_root,
            source_project=source_project,
        )
        return spec, kind

    @staticmethod
    def _validated_codegen_policy(
        document: t.JsonMapping,
        repository_root: Path,
    ) -> p.Infra.CodegenConfigSpec:
        """Validate one captured declaration through its compiled schema.

        Returns:
            The validated codegen policy.

        Raises:
            ValueError: The declaration violates its schema.

        """
        codegen = u.Cli.json_walk_path(document, ("Infra", "codegen"))
        try:
            return u.Cli.config_decode(
                u.json_mapping_adapter().validate_python(codegen),
                flext_infra.m.Infra.CodegenConfigSpec,
            )
        except flext_infra.m.ValidationError as error:
            # Config-authoring failures surface as the service contract's own
            # error type, never as a raw third-party validation exception.
            message = f"{repository_root}: {error}"
            raise ValueError(message) from error

    @classmethod
    def _repository_config_document(
        cls,
        sources: tuple[Path, ...],
        snapshots: tuple[p.Cli.AtomicFileState, ...],
        projections: tuple[p.Infra.CodegenLayerProjection, ...],
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Merge ordered captured F.yaml bytes and explicitly projected layers.

        Projections replace values within their source layer. Distinct layers
        use the strict YAML source's recursive mapping and list composition.

        Returns:
            The composed document; schema consumers validate their owned section.

        Raises:
            ValueError: If a tracked project layer declares the host load gate.

        """
        merged: t.JsonDict = {}
        for path in sources:
            captured = next((item for item in snapshots if item.path == path), None)
            content = (
                (captured.content if captured is not None else None)
                if source_project is None
                else (
                    source_project.source_text(path).encode(c.DEFAULT_ENCODING)
                    if source_project.source_query(path, "isfile")
                    else None
                )
            )
            if content is None:
                payload: t.JsonMapping = {}
            else:
                payload = cls._parse_codegen_config_document(content)
            projected = next(
                (item for item in projections if item.path == path),
                None,
            )
            values = (
                u.config_merge(dict(payload), dict(projected.values))
                if projected is not None
                else dict(payload)
            )
            # A command is one ordered invocation, not an additive rule list.
            beads_path = ("Infra", "codegen", "toolchain", "beads")
            declared_beads = u.Cli.json_walk_path(values, beads_path)
            if isinstance(declared_beads, Mapping) and (
                "ownership_command_prefix" in declared_beads
            ):
                retained_beads: t.JsonValue = merged
                for namespace in beads_path:
                    if not isinstance(retained_beads, dict):
                        break
                    retained_beads = retained_beads.get(namespace)
                if isinstance(retained_beads, dict):
                    retained_beads.pop("ownership_command_prefix", None)
            # ADR-032: a tracked project layer never disables or bypasses the
            # host load gate; only the packaged SSOT and an untracked local
            # layer declare it (operator decision 2026-11-19, flext-lgbai).
            for gate_key in ("host_load_gate",):
                gate_path = ("Infra", "codegen", "make", "admission", gate_key)
                if (
                    len(sources) > 1
                    and path == sources[1]
                    and u.Cli.json_walk_path(values, gate_path) is not None
                ):
                    msg = (
                        f"{path}: make.admission.{gate_key} is declared only by "
                        "the packaged SSOT or the untracked local layer (ADR-032)"
                    )
                    raise ValueError(msg)
            merged = FlextStrictYamlConfigSource.merge_values(merged, values)
        return merged

    @classmethod
    def _validated_config_roots(
        cls,
        project_dir: Path,
    ) -> p.Result[tuple[Path, tuple[int, ...], tuple[int, ...], tuple[Path, ...]]]:
        """Validate the physical project and config directories, list yaml paths.

        An absent ``config/`` directory keeps the validated identity empty; the
        caller renders that as a project with no config sources.

        Returns:
            The resulting
                ``(config dir, project identity, config identity, yaml paths)``
                quadruple.

        """
        quad = flext_infra.r[
            tuple[
                Path,
                tuple[int, ...],
                tuple[int, ...],
                tuple[Path, ...],
            ]
        ]
        project_identity = cls._required_directory_identity(
            project_dir,
            purpose="project root",
        )
        if project_identity.failure:
            return quad.from_failure(project_identity)
        config_dir = project_dir / c.CONFIG_DIR_NAME
        identity = cls._config_directory_identity(config_dir)
        if identity.failure:
            return quad.from_failure(identity)
        if not identity.value:
            return quad.ok((config_dir, project_identity.value, (), ()))
        paths = cls._config_yaml_paths(config_dir, identity.value)
        if paths.failure:
            return quad.from_failure(paths)
        return quad.ok((
            config_dir,
            project_identity.value,
            identity.value,
            paths.value,
        ))

    @classmethod
    def _stable_snapshot_identity(
        cls,
        project_dir: Path,
        config_dir: Path,
        identity_value: tuple[int, ...],
        paths_value: tuple[Path, ...],
        project_identity_value: tuple[int, ...],
    ) -> p.Result[tuple[int, ...]]:
        """Re-read both identities and require the snapshot topology to hold.

        Returns:
            The resulting ``p.Result[tuple[int, ...]]``.

        """
        stable_paths = cls._config_yaml_paths(config_dir, identity_value)
        if stable_paths.failure:
            return flext_infra.r[tuple[int, ...]].from_failure(stable_paths)
        if stable_paths.value != paths_value:
            return flext_infra.r[tuple[int, ...]].fail(
                f"{c.Infra.CONFIG_SNAPSHOT_TOPOLOGY_RACE_MARKER}: {config_dir}",
            )
        stable_project = cls._required_directory_identity(
            project_dir,
            purpose="project root",
        )
        if stable_project.failure:
            return flext_infra.r[tuple[int, ...]].from_failure(stable_project)
        if stable_project.value != project_identity_value:
            return flext_infra.r[tuple[int, ...]].fail(
                f"{c.Infra.CONFIG_SNAPSHOT_ROOT_RACE_MARKER}: {project_dir}",
            )
        return stable_project

    @classmethod
    def _snapshot_sources(
        cls,
        project_dir: Path,
        config_dir: Path,
        identity_value: tuple[int, ...],
        paths_value: tuple[Path, ...],
        project_identity_value: tuple[int, ...],
    ) -> p.Result[tuple[p.Cli.AtomicFileState, ...]]:
        """Read every config source, then require the topology to stay stable.

        Returns:
            The resulting
                ``p.Result[tuple[p.Cli.AtomicFileState, ...]]``.

        """
        sources: list[p.Cli.AtomicFileState] = []
        for path in paths_value:
            source = u.Cli.atomic_read_binary_file_state(path, required=True)
            if source.failure:
                return flext_infra.r[tuple[p.Cli.AtomicFileState, ...]].from_failure(
                    source
                )
            sources.append(source.value)
        stable_project = cls._stable_snapshot_identity(
            project_dir,
            config_dir,
            identity_value,
            paths_value,
            project_identity_value,
        )
        if stable_project.failure:
            return flext_infra.r[tuple[p.Cli.AtomicFileState, ...]].from_failure(
                stable_project,
            )
        return flext_infra.r[tuple[p.Cli.AtomicFileState, ...]].ok(tuple(sources))

    @staticmethod
    def direct_config_source(project_dir: Path, path: Path) -> bool:
        """Whether ``path`` is one direct ``config/*.yaml`` source of the project.

        Returns:
            True for a direct YAML child of the project's config directory.

        """
        return path.parent == project_dir / c.CONFIG_DIR_NAME and path.suffix == ".yaml"

    @classmethod
    def snapshot_config_sources(
        cls,
        project_dir: Path,
    ) -> p.Result[tuple[p.Cli.AtomicFileState, ...]]:
        """Capture one stable, physical, direct ``config/*.yaml`` file set.

        A project root that is not materialized yet (a scaffold planned
        read-only) owns no config sources, exactly like an absent ``config/``.

        Returns:
            The resulting ``p.Result[tuple[p.Cli.AtomicFileState, ...]]``.

        """
        if not project_dir.exists() and not project_dir.is_symlink():
            return flext_infra.r[tuple[p.Cli.AtomicFileState, ...]].ok(())
        roots = cls._validated_config_roots(project_dir)
        if roots.failure:
            return flext_infra.r[tuple[p.Cli.AtomicFileState, ...]].from_failure(roots)
        config_dir, project_identity, identity, paths = roots.value
        if not identity:
            return flext_infra.r[tuple[p.Cli.AtomicFileState, ...]].ok(())
        return cls._snapshot_sources(
            project_dir,
            config_dir,
            identity,
            paths,
            project_identity,
        )

    @classmethod
    def _required_directory_identity(
        cls,
        path: Path,
        *,
        purpose: str,
    ) -> p.Result[tuple[int, ...]]:
        try:
            state = path.lstat()
        except OSError as exc:
            return flext_infra.r[tuple[int, ...]].fail_op(f"inspect {purpose}", exc)
        attributes = getattr(state, "st_file_attributes", 0)
        reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        if not stat.S_ISDIR(state.st_mode) or attributes & reparse:
            return flext_infra.r[tuple[int, ...]].fail(
                f"{purpose} is not a physical directory: {path}",
            )
        return flext_infra.r[tuple[int, ...]].ok(cls._directory_state_key(state))

    @classmethod
    def _config_directory_identity(
        cls,
        config_dir: Path,
    ) -> p.Result[tuple[int, ...]]:
        try:
            state = config_dir.lstat()
        except FileNotFoundError:
            return flext_infra.r[tuple[int, ...]].ok(())
        except OSError as exc:
            return flext_infra.r[tuple[int, ...]].fail_op(
                "inspect project config directory",
                exc,
            )
        attributes = getattr(state, "st_file_attributes", 0)
        reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        if not stat.S_ISDIR(state.st_mode) or attributes & reparse:
            return flext_infra.r[tuple[int, ...]].fail(
                f"project config path is not a physical directory: {config_dir}",
            )
        return flext_infra.r[tuple[int, ...]].ok(cls._directory_state_key(state))

    @staticmethod
    def empty_snapshot() -> p.Infra.ProjectManagedArtifactsSnapshot:
        """Return the explicit managed-artifact state for a future scaffold.

        Returns:
            The explicit managed-artifact state for a future scaffold.

        """
        return flext_infra.m.Infra.ProjectManagedArtifactsSnapshot(
            sources=(),
            resolution=flext_infra.m.Infra.ProjectManagedArtifactsResolution(
                artifacts=flext_infra.m.Infra.ProjectManagedArtifactsConfig(
                    Mise=flext_infra.m.Infra.ProjectMiseConfig(tools={}),
                    Gitignore=flext_infra.m.Infra.ProjectGitignoreConfig(patterns=()),
                ),
                mise_tool_sources={},
            ),
        )

    @classmethod
    def _config_yaml_paths(
        cls,
        config_dir: Path,
        expected_identity: tuple[int, ...],
    ) -> p.Result[tuple[Path, ...]]:
        try:
            paths = tuple(
                sorted(
                    path
                    for path in config_dir.iterdir()
                    if cls.direct_config_source(config_dir.parent, path)
                ),
            )
        except OSError as exc:
            return flext_infra.r[tuple[Path, ...]].fail_op(
                "enumerate project config sources",
                exc,
            )
        current = cls._config_directory_identity(config_dir)
        if current.failure:
            return flext_infra.r[tuple[Path, ...]].from_failure(current)
        if current.value != expected_identity:
            return flext_infra.r[tuple[Path, ...]].fail(
                f"project config directory changed during snapshot: {config_dir}",
            )
        return flext_infra.r[tuple[Path, ...]].ok(paths)

    @staticmethod
    def _directory_state_key(state: os.stat_result) -> tuple[int, ...]:
        return (
            state.st_dev,
            state.st_ino,
            state.st_mode,
            state.st_uid,
            state.st_gid,
            state.st_size,
            state.st_mtime_ns,
            state.st_ctime_ns,
        )

    @classmethod
    def load_project_managed_artifacts(
        cls,
        project_dir: Path,
    ) -> p.Result[p.Infra.ProjectManagedArtifactsResolution]:
        """Snapshot every YAML once and parse that exact source set.

        Returns:
            The resulting ``p.Result[p.Infra.ProjectManagedArtifactsResolution]``.

        """
        snapshot = cls.snapshot_project_managed_artifacts(project_dir)
        if snapshot.failure:
            return flext_infra.r[
                p.Infra.ProjectManagedArtifactsResolution
            ].from_failure(snapshot)
        return flext_infra.r[p.Infra.ProjectManagedArtifactsResolution].ok(
            snapshot.value.resolution,
        )

    @classmethod
    def snapshot_project_managed_artifacts(
        cls,
        project_dir: Path,
    ) -> p.Result[p.Infra.ProjectManagedArtifactsSnapshot]:
        """Capture and parse exactly one immutable project configuration view.

        Returns:
            The resulting ``p.Result[p.Infra.ProjectManagedArtifactsSnapshot]``.

        """
        source_snapshot = cls.snapshot_config_sources(project_dir)
        if source_snapshot.failure:
            return flext_infra.r[p.Infra.ProjectManagedArtifactsSnapshot].from_failure(
                source_snapshot,
            )
        resolution = cls.load_project_managed_artifacts_from_snapshot(
            source_snapshot.value,
        )
        if resolution.failure:
            return flext_infra.r[p.Infra.ProjectManagedArtifactsSnapshot].from_failure(
                resolution
            )
        return flext_infra.r[p.Infra.ProjectManagedArtifactsSnapshot].ok(
            flext_infra.m.Infra.ProjectManagedArtifactsSnapshot.model_validate({
                "sources": source_snapshot.value,
                "resolution": resolution.value,
            }),
        )

    @classmethod
    def load_committed_project_managed_artifacts(
        cls,
        project_dir: Path,
        *,
        read_committed_directory: Callable[[Path, str], p.Result[Mapping[str, bytes]]],
    ) -> p.Result[p.Infra.ProjectManagedArtifactsResolution]:
        """Load ManagedArtifacts from the project's committed ``HEAD`` catalog.

        Render inputs are ``f(SSOT, templates, PINS)``. A worktree can carry
        concurrent WIP, so codegen renders project overlays only from the
        immutable commit catalog; uncommitted declarations never enter a
        projection.

        Returns:
            The resulting ``p.Result[p.Infra.ProjectManagedArtifactsResolution]``.

        """
        snapshot = cls.snapshot_committed_project_managed_artifacts(
            project_dir,
            read_committed_directory=read_committed_directory,
        )
        if snapshot.failure:
            return flext_infra.r[
                p.Infra.ProjectManagedArtifactsResolution
            ].from_failure(snapshot)
        return flext_infra.r[p.Infra.ProjectManagedArtifactsResolution].ok(
            snapshot.value.resolution,
        )

    @classmethod
    def snapshot_committed_project_managed_artifacts(
        cls,
        project_dir: Path,
        *,
        read_committed_directory: Callable[[Path, str], p.Result[Mapping[str, bytes]]],
    ) -> p.Result[p.Infra.ProjectManagedArtifactsSnapshot]:
        """Capture and parse the committed catalog without physical source states.

        ``sources`` stays empty because Git objects are already immutable, so a
        physical re-read is meaningless.

        Returns:
            The resulting ``p.Result[p.Infra.ProjectManagedArtifactsSnapshot]``.

        """
        resolved = project_dir.expanduser().resolve()
        blobs = read_committed_directory(
            resolved,
            c.CONFIG_DIR_NAME,
        )
        if blobs.failure:
            return flext_infra.r[p.Infra.ProjectManagedArtifactsSnapshot].fail(
                f"cannot open committed project config catalog at {resolved}: "
                f"{blobs.error}",
            )
        payloads: MutableMapping[Path, bytes] = {
            resolved / c.CONFIG_DIR_NAME / name: content
            for name, content in sorted(blobs.value.items())
            if name.endswith(".yaml")
        }
        if not payloads:
            return flext_infra.r[p.Infra.ProjectManagedArtifactsSnapshot].ok(
                cls.empty_snapshot()
            )
        resolution = cls._load_project_managed_artifacts_from_payloads(payloads)
        if resolution.failure:
            return flext_infra.r[p.Infra.ProjectManagedArtifactsSnapshot].from_failure(
                resolution
            )
        return flext_infra.r[p.Infra.ProjectManagedArtifactsSnapshot].ok(
            flext_infra.m.Infra.ProjectManagedArtifactsSnapshot.model_validate({
                "sources": (),
                "resolution": resolution.value,
            }),
        )

    @classmethod
    def load_project_managed_artifacts_from_snapshot(
        cls,
        source_snapshot: tuple[p.Cli.AtomicFileState, ...],
    ) -> p.Result[p.Infra.ProjectManagedArtifactsResolution]:
        """Parse one caller-owned immutable project YAML snapshot.

        Returns:
            The resulting ``p.Result[p.Infra.ProjectManagedArtifactsResolution]``.

        """
        payloads: MutableMapping[Path, bytes] = {}
        for source_state in source_snapshot:
            if source_state.content is None:
                return flext_infra.r[p.Infra.ProjectManagedArtifactsResolution].fail(
                    f"project config snapshot is absent: {source_state.path}",
                )
            payloads[source_state.path] = source_state.content
        return cls._load_project_managed_artifacts_from_payloads(payloads)

    @classmethod
    def _load_project_managed_artifacts_from_payloads(
        cls,
        payloads: Mapping[Path, bytes],
    ) -> p.Result[p.Infra.ProjectManagedArtifactsResolution]:
        """Parse one immutable path-to-bytes project YAML catalog.

        Returns:
            The resulting ``p.Result[p.Infra.ProjectManagedArtifactsResolution]``.

        """
        if not payloads:
            return flext_infra.r[p.Infra.ProjectManagedArtifactsResolution].ok(
                cls.empty_snapshot().resolution,
            )
        fragments: list[tuple[Path, p.Infra.ProjectManagedArtifactsFragment]] = []
        for source, content in sorted(payloads.items()):
            parsed = cls._parse_project_fragment(source, content)
            if parsed.failure:
                return flext_infra.r[
                    p.Infra.ProjectManagedArtifactsResolution
                ].from_failure(parsed)
            fragments.append((source, parsed.value))
        return cls._compose_project_fragments(fragments)

    @staticmethod
    def _parse_project_fragment(
        source: Path,
        content: bytes,
    ) -> p.Result[p.Infra.ProjectManagedArtifactsFragment]:
        """Decode one project YAML source into its managed-artifact fragment.

        Returns:
            The fragment, empty when the source declares no ``ManagedArtifacts``.

        """
        try:
            source_text = content.decode(c.DEFAULT_ENCODING)
        except UnicodeDecodeError as exc:
            return flext_infra.r[p.Infra.ProjectManagedArtifactsFragment].fail_op(
                f"decode project config source {source}",
                exc,
            )
        loaded = u.Cli.yaml_parse(source_text)
        if loaded.failure:
            return flext_infra.r[p.Infra.ProjectManagedArtifactsFragment].from_failure(
                loaded
            )
        managed = loaded.value.get("ManagedArtifacts")
        if not managed:
            return flext_infra.r[p.Infra.ProjectManagedArtifactsFragment].ok(
                flext_infra.m.Infra.ProjectManagedArtifactsFragment(),
            )
        try:
            document = u.Cli.config_decode(
                {"ManagedArtifacts": managed},
                flext_infra.m.Infra.ProjectConfigDocument,
                source_path=source,
            )
        except flext_infra.m.ValidationError as exc:
            return flext_infra.e.fail_validation(
                error=exc,
                result_type=flext_infra.r[p.Infra.ProjectManagedArtifactsFragment],
            )
        return flext_infra.r[p.Infra.ProjectManagedArtifactsFragment].ok(
            document.ManagedArtifacts
        )

    @staticmethod
    def _merge_unique_keys[V](
        label: str,
        source: Path,
        items: Mapping[str, V],
        merged: MutableMapping[str, V],
        owners: MutableMapping[str, Path],
    ) -> str | None:
        """Merge keyed entries of one source, refusing keys another source owns.

        Returns:
            The duplicate-key failure message, or ``None`` when every key merged.

        """
        for key, value in items.items():
            previous = owners.get(key)
            if previous is not None:
                return f"duplicate project {label} {key!r}: {previous} and {source}"
            merged[key] = value
            owners[key] = source
        return None

    @staticmethod
    def _merge_gitignore(
        source: Path,
        gitignore: p.Infra.ProjectGitignoreConfig | None,
        patterns: list[str],
        blocks: list[p.Infra.ProjectGitignorePreservedBlock],
        markers: MutableMapping[str, Path],
    ) -> str | None:
        """Merge one source's gitignore patterns and uniquely owned blocks.

        Returns:
            The duplicate-marker failure message, or ``None`` when all merged.

        """
        if gitignore is None:
            return None
        patterns.extend(
            pattern
            for pattern in dict.fromkeys(gitignore.patterns)
            if pattern not in patterns
        )
        for block in gitignore.preserved_blocks:
            failure = FlextInfraUtilitiesProjectManagedArtifacts._merge_unique_keys(
                "gitignore preserved marker",
                source,
                dict.fromkeys((block.begin, block.end), source),
                markers,
                markers,
            )
            if failure is not None:
                return failure
            blocks.append(block)
        return None

    @classmethod
    def _compose_project_fragments(
        cls,
        fragments: Sequence[tuple[Path, p.Infra.ProjectManagedArtifactsFragment]],
    ) -> p.Result[p.Infra.ProjectManagedArtifactsResolution]:
        """Compose source fragments in path order into one resolution.

        Returns:
            The resulting ``p.Result[p.Infra.ProjectManagedArtifactsResolution]``.

        """
        mise_tools: MutableMapping[str, p.Infra.ProjectMiseTool] = {}
        mise_sources: MutableMapping[str, Path] = {}
        gitignore_patterns: list[str] = []
        gitignore_blocks: list[p.Infra.ProjectGitignorePreservedBlock] = []
        gitignore_markers: MutableMapping[str, Path] = {}
        for source, fragment in fragments:
            failure = cls._merge_gitignore(
                source,
                fragment.Gitignore,
                gitignore_patterns,
                gitignore_blocks,
                gitignore_markers,
            ) or cls._merge_unique_keys(
                "Mise selector",
                source,
                fragment.Mise.tools if fragment.Mise else {},
                mise_tools,
                mise_sources,
            )
            if failure is not None:
                return flext_infra.r[p.Infra.ProjectManagedArtifactsResolution].fail(
                    failure
                )
        artifacts = flext_infra.m.Infra.ProjectManagedArtifactsConfig(
            Mise=flext_infra.m.Infra.ProjectMiseConfig.model_validate({
                "tools": dict(sorted(mise_tools.items()))
            }),
            Gitignore=flext_infra.m.Infra.ProjectGitignoreConfig.model_validate({
                "patterns": tuple(gitignore_patterns),
                "preserved_blocks": tuple(gitignore_blocks),
            }),
        )
        return flext_infra.r[p.Infra.ProjectManagedArtifactsResolution].ok(
            flext_infra.m.Infra.ProjectManagedArtifactsResolution(
                artifacts=artifacts,
                mise_tool_sources=dict(sorted(mise_sources.items())),
            ),
        )

    @classmethod
    def compose_mise_toml_from_snapshot(
        cls,
        source_snapshot: tuple[p.Cli.AtomicFileState, ...],
        rendered: str,
    ) -> p.Result[str]:
        """Add local tools from one caller-owned immutable YAML snapshot.

        Returns:
            The resulting ``p.Result[str]``.

        """
        resolved = cls.load_project_managed_artifacts_from_snapshot(source_snapshot)
        if resolved.failure:
            return flext_infra.r[str].from_failure(resolved)
        return cls.compose_mise_toml_from_resolution(resolved.value, rendered)

    @classmethod
    def compose_mise_toml_from_resolution(
        cls,
        resolution: p.Infra.ProjectManagedArtifactsResolution,
        rendered: str,
    ) -> p.Result[str]:
        """Add local tools from one caller-owned immutable parsed catalog.

        Returns:
            The resulting ``p.Result[str]``.

        """
        local_tools = resolution.artifacts.Mise.tools
        if not local_tools:
            return flext_infra.r[str].ok(rendered)
        doc = u.Cli.toml_parse_text(rendered)
        if doc is None:
            return flext_infra.r[str].fail("canonical .mise.toml template is invalid")
        tools = u.Cli.toml_ensure_table(doc, "tools")
        for selector, tool in local_tools.items():
            if selector in tools:
                source = resolution.mise_tool_sources[selector]
                return flext_infra.r[str].fail(
                    f"project Mise selector {selector!r} ({source}) "
                    "duplicates its packaged owner",
                )
            tools[selector] = tool.version
        return flext_infra.r[str].ok(u.Cli.toml_dumps(doc))


__all__: tuple[str, ...] = ("FlextInfraUtilitiesProjectManagedArtifacts",)
