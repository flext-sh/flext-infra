"""Pydantic census rows mounted over the existing authenticated inventory.

The part classifies facts its owners already computed: the census object
inventory, native Rope class bases, the live preset facade, the existing
duplicate payload groups and the canonical model projector. It adds no second
inventory, parse or projection route.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import _utilities, m
from flext_infra._utilities import _rope

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from flext_infra import p


class FlextInfraUtilitiesPydanticCensus:
    """Assemble the typed Pydantic section of the workspace census report."""

    @classmethod
    def pydantic_census(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        duplicates: Sequence[p.Infra.DuplicateGroup] = (),
    ) -> p.Infra.PydanticCensus:
        """Build the Pydantic census from the authenticated source inventory.

        Returns:
            The complete Pydantic section.

        """
        presets = _rope.FlextInfraUtilitiesRopePydantic.preset_names()
        facts = {
            path: _rope.FlextInfraUtilitiesRopePydantic.class_facts(workspace, path)
            for path in sorted(sources)
        }
        models = tuple(
            m.Infra.PydanticModelCensus(
                package=cls._package(path),
                name=name,
                file_path=path,
                line=line,
                base=base,
                preset=base if base in presets else "",
                raw=base == flext_infra.c.Infra.PYDANTIC_RAW_MODEL_NAME,
                generated=cls._generated(source),
            )
            for path, source in sorted(sources.items())
            for name, (base, line) in facts[path].items()
            if base
            and (
                base.endswith(flext_infra.c.Infra.PYDANTIC_MODEL_SUFFIX)
                or base in presets
            )
        )
        model_names = {model.name for model in models}
        return m.Infra.PydanticCensus(
            models=models,
            enums=tuple(
                m.Infra.PydanticEnumCensus(
                    package=cls._package(path),
                    name=name,
                    tier=_rope.FlextInfraUtilitiesRopePydantic.tier(path),
                    file_path=path,
                    line=line,
                    generated=cls._generated(sources[path]),
                )
                for path in sorted(sources)
                for name, (base, line) in facts[path].items()
                if base == flext_infra.c.Infra.PYDANTIC_STR_ENUM_NAME
            ),
            literals=tuple(
                m.Infra.PydanticLiteralCensus(
                    package=cls._package(path),
                    owner=owner,
                    values=values,
                    kind=kind,
                    file_path=path,
                    line=line,
                    generated=cls._generated(sources[path]),
                )
                for path in sorted(sources)
                for (
                    owner,
                    values,
                    kind,
                    line,
                ) in _rope.FlextInfraUtilitiesRopePydantic.literals(workspace, path)
            ),
            fields=tuple(
                m.Infra.PydanticFieldCensus(
                    package=cls._package(path),
                    owner=owner,
                    name=name,
                    annotation=annotation,
                    described=described,
                    file_path=path,
                    generated=cls._generated(sources[path]),
                )
                for path in sorted(sources)
                for owner, name, annotation, described in (
                    _rope.FlextInfraUtilitiesRopePydantic.field_facts(workspace, path)
                )
            ),
            rebuilds=tuple(
                m.Infra.PydanticRebuildCensus(
                    package=cls._package(path),
                    file_path=path,
                    line=line,
                    generated=cls._generated(sources[path]),
                )
                for path in sorted(sources)
                for _, line in (
                    _rope.FlextInfraUtilitiesRopePydantic
                ).model_rebuild_calls(
                    workspace,
                    path,
                )
            ),
            parity=cls._parity(workspace),
            duplicate_models=tuple(
                m.Infra.PydanticDuplicateModelCensus(
                    fingerprint=group.definitions[0].payload_fingerprint,
                    models=tuple(
                        f"{definition.project}.{Path(definition.file_path).stem}."
                        f"{definition.name}"
                        for definition in group.definitions
                    ),
                )
                for group in duplicates
                if group.definitions
                and group.definitions[0].kind == "class"
                and all(
                    definition.name in model_names for definition in group.definitions
                )
            ),
        )

    @classmethod
    def _parity(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
    ) -> tuple[m.Infra.PydanticParityCensus, ...]:
        """Compare shipped protocol projections with their canonical render.

        Returns:
            One row per missing or drifted projection file.

        Raises:
            ValueError: If the canonical projector refuses the source.

        """
        root = workspace.repository_root
        rows: list[m.Infra.PydanticParityCensus] = []
        packages = (
            _utilities.FlextInfraUtilitiesModelsProtocol
        ).protocol_model_package_names(root, workspace.rope_project)
        for package in packages:
            rendered = (
                _utilities.FlextInfraUtilitiesModelsProtocol
            ).protocol_model_sources_from_source(
                root, workspace.rope_project, package_name=package
            )
            if rendered.failure:
                raise ValueError(rendered.error)
            for relative, expected in rendered.value.items():
                path = root / relative
                actual = (
                    path.read_text(encoding=flext_infra.c.DEFAULT_ENCODING)
                    if path.is_file()
                    else None
                )
                if actual is None:
                    rows.append(
                        m.Infra.PydanticParityCensus(
                            package=package,
                            kind="missing-protocol",
                            protocol=path.stem,
                            file_path=path,
                            line=1,
                            detail="canonical projection missing on disk",
                        )
                    )
                elif actual != expected:
                    rows.extend(
                        cls._member_diff_rows(
                            package=package,
                            path=path,
                            expected=expected,
                            workspace=workspace,
                        )
                    )
        return tuple(rows)

    @classmethod
    def _member_diff_rows(
        cls,
        *,
        package: str,
        path: Path,
        expected: str,
        workspace: p.Infra.RopeWorkspaceDsl,
    ) -> tuple[m.Infra.PydanticParityCensus, ...]:
        """Return one parity row per member divergence, exact and typed.

        Returns:
            Missing, extra and type-drifted members between disk and render.

        """
        rope_project = workspace.rope_project
        disk_module = rope_project.get_pymodule(
            rope_project.get_resource(
                path.relative_to(
                    Path(rope_project.root.real_path),
                ).as_posix(),
            ),
        ).get_ast()
        disk = _rope.FlextInfraUtilitiesRopePydantic.member_map(disk_module)
        render = _rope.FlextInfraUtilitiesRopePydantic.member_map(
            _rope.FlextInfraUtilitiesRopePydantic.module_from_text(expected, str(path)),
        )
        rows: list[m.Infra.PydanticParityCensus] = []

        def row(kind: str, detail: str) -> m.Infra.PydanticParityCensus:
            return m.Infra.PydanticParityCensus(
                package=package,
                kind=kind,
                protocol=path.stem,
                file_path=path,
                line=1,
                detail=detail,
            )

        rows.extend(
            row(
                flext_infra.c.Infra.PARITY_MISSING_MEMBER,
                f"{name}: expected {render[name]}",
            )
            for name in sorted(render)
            if name not in disk
        )
        rows.extend(
            row(flext_infra.c.Infra.PARITY_EXTRA_MEMBER, f"{name}: disk {disk[name]}")
            for name in sorted(disk)
            if name not in render
        )
        rows.extend(
            row(
                flext_infra.c.Infra.PARITY_TYPE_DRIFT,
                f"{name}: disk {disk[name]} != render {render[name]}",
            )
            for name in sorted(render.keys() & disk.keys())
            if disk[name] != render[name]
        )
        return tuple(rows)

    @staticmethod
    def _generated(source: str) -> bool:
        """Whether the source is a generated projection.

        Returns:
            ``True`` for generated content.

        """
        return source.lstrip().startswith(flext_infra.c.Infra.AUTOGEN_MARKER)

    @staticmethod
    def _package(path: Path) -> str:
        """Resolve the owning package from the source layout.

        Returns:
            The package directory after ``src``, or an empty string.

        """
        parts = path.parts
        return parts[parts.index("src") + 1] if "src" in parts else ""


__all__: list[str] = ["FlextInfraUtilitiesPydanticCensus"]
