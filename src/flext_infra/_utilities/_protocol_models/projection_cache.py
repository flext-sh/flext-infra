"""Reuse a model protocol projection while all of its inputs are unchanged.

The persisted entry follows ADR-028 Decision 16 R1 (amendment 2026-12-12): the
key authenticates the release, the resolved configuration and the Ruff
normalizer; the entry records every source-view question the projection asked,
and a lookup asks each one again before serving.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from pathlib import Path

from flext_cli import u

import flext_infra
from flext_infra import _utilities, c, m, p, r, t


class FlextInfraUtilitiesModelsProtocolProjectionCache:
    """Serve or record one package's protocol projection by its inputs."""

    @classmethod
    def protocol_projection_cache_key(
        cls, repository_root: Path, package_name: str | None
    ) -> p.Result[str]:
        """Key one package projection by everything outside its source view.

        Returns:
            The hex key, or the Ruff normalizer identity's failure.

        """
        return (
            (_utilities.FlextInfraUtilitiesProtectedEditLinting)
            .normalize_python_identity(repository_root / c.PYPROJECT_FILENAME)
            .map(
                lambda normalizer: hashlib.sha256(
                    "\x00".join((
                        (
                            _utilities.FlextInfraUtilitiesDerivationCache
                        ).derivation_release_identity(),
                        flext_infra.config.Infra.model_dump_json(),
                        normalizer,
                        str(repository_root),
                        package_name or "",
                    )).encode()
                ).hexdigest()
            )
        )

    @classmethod
    def cached_protocol_projection(
        cls,
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        package_name: str | None,
        project: Callable[
            [], p.Result[tuple[Mapping[Path, str], frozenset[Path], tuple[str, ...]]]
        ],
    ) -> p.Result[tuple[Mapping[Path, str], frozenset[Path]]]:
        """Serve the stored projection whose inputs all answer alike, else project.

        A hit replays the warnings the projection recorded. A miss projects
        while recording every source-view question, then atomically replaces
        the entry with the answers the current view gives.

        Returns:
            The projected sources and retired modules, or the first failure.

        """
        result_type = r[tuple[Mapping[Path, str], frozenset[Path]]]
        cache = c.Infra.DerivationCache.PROTOCOL_PROJECTION
        key = cls.protocol_projection_cache_key(repository_root, package_name)
        if key.failure:
            return result_type.from_failure(key)
        stored = cls._served_entry(cache, key.value, source_project)
        if stored is not None:
            _utilities.FlextInfraUtilitiesDerivationCache.derivation_cache_report(
                cache, hits=1, misses=0
            )
            for diagnostic in stored.diagnostics:
                u.Cli.warning(diagnostic)
            return result_type.ok((
                {Path(relative): text for relative, text in stored.sources.items()},
                frozenset(Path(relative) for relative in stored.retired),
            ))
        with source_project.recorded_source_inputs() as inputs:
            projected = project()
        if projected.failure:
            return result_type.from_failure(projected)
        sources, retired, diagnostics = projected.value
        entry = m.Infra.ProtocolProjectionEntry(
            inputs=tuple(
                m.Infra.ProtocolProjectionInput(
                    kind=kind,
                    path=path,
                    answer=cls._source_answer(source_project, kind, path),
                )
                for kind, path in sorted(inputs)
            ),
            sources={relative.as_posix(): text for relative, text in sources.items()},
            retired=tuple(sorted(relative.as_posix() for relative in retired)),
            diagnostics=diagnostics,
        )
        published = (
            _utilities.FlextInfraUtilitiesDerivationCache
        ).derivation_cache_store(
            cache,
            key.value,
            c.Infra.DERIVATION_CACHE_MODEL_SUFFIX,
            entry.model_dump_json(),
        )
        if published.failure:
            return result_type.from_failure(published)
        _utilities.FlextInfraUtilitiesDerivationCache.derivation_cache_report(
            cache, hits=0, misses=1
        )
        return result_type.ok((sources, retired))

    @classmethod
    def _served_entry(
        cls,
        cache: c.Infra.DerivationCache,
        key: str,
        source_project: p.Infra.RopeProject,
    ) -> p.Infra.ProtocolProjectionEntry | None:
        """Return the stored entry only when every recorded input answers alike.

        Returns:
            The valid, current entry, or None for an absent, invalid or stale one.

        """
        text = _utilities.FlextInfraUtilitiesDerivationCache.derivation_cache_lookup(
            cache, key, c.Infra.DERIVATION_CACHE_MODEL_SUFFIX
        )
        if text is None:
            return None
        try:
            entry = m.Infra.ProtocolProjectionEntry.model_validate_json(text)
        except ValueError as error:
            # Recovery: an invalid entry is recomputed and atomically
            # replaced, so it is never served.
            u.Cli.warning(f"{cache.value}: invalid cache entry {key}: {error}")
            return None
        for recorded in entry.inputs:
            if (
                cls._source_answer(source_project, recorded.kind, recorded.path)
                != recorded.answer
            ):
                return None
        return entry

    @staticmethod
    def _source_answer(
        source_project: p.Infra.RopeProject,
        kind: t.Infra.RopeSourceInputKind,
        path: Path,
    ) -> t.Infra.RopeSourceInputAnswer:
        """Ask the current source view one recorded question.

        Returns:
            A content digest or None when absent, a probe result, or child names.

        """
        if kind in {"isfile", "isdir"}:
            return source_project.source_query(
                path, "isfile" if kind == "isfile" else "isdir"
            )
        if kind == "listdir":
            return tuple(child.name for child in source_project.source_children(path))
        if kind == "state":
            content = source_project.source_state(path, required=False).content
        elif source_project.source_query(path, "isfile"):
            content = source_project.source_bytes(path)
        else:
            content = None
        return None if content is None else hashlib.sha256(content).hexdigest()


__all__: list[str] = ["FlextInfraUtilitiesModelsProtocolProjectionCache"]
