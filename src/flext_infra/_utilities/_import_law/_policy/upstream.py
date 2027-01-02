"""Import-law election of the upstream package that provides a facade letter.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from flext_infra import c, config, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesProjectManagedArtifacts,
    FlextInfraUtilitiesSemanticCutover,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAnalysis,
    FlextInfraUtilitiesRopeRuntime,
)


class FlextInfraUtilitiesImportLawPolicyUpstream:
    """Elect one direct parent of a package's facade for one letter.

    The generator, the codemod and the codemod gate share this election. The
    rule row declares the governed families; this class only computes facts.
    """

    @staticmethod
    def letter_upstream_rule(family: str) -> p.Infra.RopeLetterUpstreamRule | None:
        """Return the catalogue row that governs one facade family.

        Returns:
            The declared row, or ``None`` when no row names the family.

        """
        declared, _state = FlextInfraUtilitiesSemanticCutover.declared_contract_catalog(
            config.ssot_config_dir().parent / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH,
            None,
        )
        return next(
            (rule for rule in declared.letter_upstreams if family in rule.families),
            None,
        )

    @classmethod
    def letter_upstream_candidates(
        cls,
        project: p.Infra.RopeProject,
        namespace: str,
        letter: str,
        facade: p.Infra.RopePyObject,
    ) -> Mapping[str, p.Infra.RopeSourceClass]:
        """Find the direct foreign parents of a package's own facade.

        Own intermediate bases are traversed. A foreign base counts only when
        its module publishes it under the letter.

        Returns:
            The parent facade class of each providing package.

        """
        candidates: dict[str, p.Infra.RopeSourceClass] = {}
        pending = [facade]
        while pending:
            base = pending.pop()
            if not isinstance(base, p.Infra.RopeSourceClass):
                continue
            name = FlextInfraUtilitiesProjectDiscovery.module_name_for_provider(
                base.get_module(), source_project=project
            )
            if name == namespace or name.startswith(f"{namespace}."):
                pending.extend(base.get_superclasses())
                continue
            package = cls._facade_package(project, letter, base)
            if package is not None:
                candidates[package] = base
        return candidates

    @classmethod
    def elect_letter_upstream(
        cls,
        project: p.Infra.RopeProject,
        location: tuple[Path, str, str],
        candidates: Mapping[str, p.Infra.RopeSourceClass],
        consumed: tuple[p.Infra.RopePyObject, Sequence[t.StrTuple]],
    ) -> p.Result[str]:
        """Elect the package one module imports a facade letter from.

        A candidate must expose every consumed member unchanged. The project's
        primary upstream wins among them; otherwise the facade that composes
        the longest chain of libraries wins.

        Args:
            project: Captured source project of the module.
            location: Module path, its facade family and the imported letter.
            candidates: Direct parent facades per package.
            consumed: Facade the members are read from and their paths.

        Returns:
            The elected package, or the refusal that names what to repair. Only
            a tie carries the configuration error code.

        """
        file_path, family, letter = location
        rule = cls.letter_upstream_rule(family)
        if rule is None:
            return r[str].fail(f"{file_path}: no upstream rule governs family {family}")
        facade, paths = consumed
        exposing = {
            package: candidate
            for package, candidate in candidates.items()
            if cls.letter_exposes(facade, candidate, paths)
        }
        if not exposing:
            members = sorted(".".join((letter, *path)) for path in paths)
            return r[str].fail(
                f"{file_path}: letter {letter}: no direct upstream of "
                f"{sorted(candidates)} exposes every consumed member {members}"
            )
        if len(exposing) > 1:
            law = cls._project_import_law(project, file_path)
            primary = None if law is None else law.primary_upstream
            if primary in exposing:
                return r[str].ok(primary)
        chains = {
            package: cls._library_chain(project, letter, candidate)
            for package, candidate in exposing.items()
        }
        longest = max(chains.values())
        elected = sorted(
            package for package, chain in chains.items() if chain == longest
        )
        if len(elected) > 1:
            return r[str].fail(
                f"{file_path}: letter {letter}: upstream packages {elected} tie; "
                f"declare {rule.primary_key} in {c.Infra.PROJECT_TOOLING_PATH}",
                error_code=c.ErrorCode.CONFIGURATION_ERROR,
            )
        return r[str].ok(elected[0])

    @staticmethod
    def letter_exposes(
        facade: p.Infra.RopePyObject,
        candidate: p.Infra.RopePyObject,
        paths: Sequence[t.StrTuple],
    ) -> bool:
        """Prove that a candidate facade serves every member unchanged.

        A path is proven at its first member of equal native identity: what
        follows is read from the same object.

        Returns:
            Whether every path keeps its native identity on the candidate.

        """
        for path in paths:
            expected, actual = facade, candidate
            for segment in path:
                member = expected.get_attributes().get(segment)
                served = actual.get_attributes().get(segment)
                if member is None or served is None:
                    return False
                if FlextInfraUtilitiesRopeRuntime.same_name(member, served):
                    break
                expected, actual = member.get_object(), served.get_object()
            else:
                return False
        return True

    @staticmethod
    def _facade_package(
        project: p.Infra.RopeProject, letter: str, facade: p.Infra.RopeSourceClass
    ) -> str | None:
        """Name the package whose module publishes one class as its facade.

        Returns:
            The complete package name, or ``None`` for a class that is no facade.

        """
        module = facade.get_module()
        published = module.get_attributes().get(letter)
        if published is None or published.get_object() is not facade:
            return None
        name = FlextInfraUtilitiesProjectDiscovery.module_name_for_provider(
            module, source_project=project
        )
        resource = module.get_resource()
        return (
            name.rpartition(".")[0]
            if resource is None
            else FlextInfraUtilitiesRopeAnalysis.package_name_for_module(name, resource)
        )

    @classmethod
    def _library_chain(
        cls, project: p.Infra.RopeProject, letter: str, facade: p.Infra.RopeSourceClass
    ) -> int:
        """Count the distinct libraries whose facades one facade composes.

        Returns:
            The number of packages publishing the letter along the native MRO.

        """
        return len({
            package
            for base in facade.get_mro()
            if isinstance(base, p.Infra.RopeSourceClass)
            and (package := cls._facade_package(project, letter, base)) is not None
        })

    @classmethod
    def letter_upstreams_enforced(
        cls, project: p.Infra.RopeProject, file_path: Path, family: str
    ) -> bool:
        """Decide whether one project repairs its letters or only reports them.

        Returns:
            Whether the project's own severity, or else the row's, is ``error``.

        """
        rule = cls.letter_upstream_rule(family)
        law = cls._project_import_law(project, file_path)
        declared = None if law is None else law.letter_severity
        return rule is not None and (declared or rule.severity) == "error"

    @staticmethod
    def _project_import_law(
        project: p.Infra.RopeProject, file_path: Path
    ) -> p.Infra.ImportLawConfig | None:
        """Read the import law the module's own project declares.

        Returns:
            The declared law, or ``None`` when the project declares none.

        """
        root = FlextInfraUtilitiesProjectDiscovery.nearest_project_root(
            Path(project.root.real_path), file_path, source_project=project
        )
        if root is None or not (root / c.Infra.PROJECT_TOOLING_PATH).is_file():
            return None
        return (
            FlextInfraUtilitiesProjectManagedArtifacts
            .load_tooling_inputs(root)
            .unwrap()
            .document.import_law
        )


__all__: list[str] = ["FlextInfraUtilitiesImportLawPolicyUpstream"]
