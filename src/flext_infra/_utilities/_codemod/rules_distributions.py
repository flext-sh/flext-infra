"""Installed-distribution and provider discovery for FlextInfraUtilitiesCodemodRules.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType

from flext_cli import u
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from flext_infra import c, m, p, r, settings, t
from flext_infra._utilities import FlextInfraUtilitiesProjectDiscovery


class FlextInfraUtilitiesCodemodRulesDistributions:
    """Project requirements, installed distributions, and codemod providers."""

    @staticmethod
    def project_requirements(
        root: Path,
    ) -> p.Result[tuple[str, Sequence[str]]]:
        """Read the name and the runtime requirements a project declares.

        Returns:
            The project name and its requirements, or the manifest failure.

        """
        pyproject = root / c.PYPROJECT_FILENAME
        document = u.Cli.toml_read_document(pyproject)
        if document.failure:
            return r[tuple[str, Sequence[str]]].from_failure(document)
        payload = u.Cli.toml_as_mapping(document.value)
        project = payload.get(c.Infra.PROJECT) if payload else None
        if not isinstance(project, Mapping):
            return r[tuple[str, Sequence[str]]].fail(
                f"missing [project] table: {pyproject}",
            )
        raw_name = project.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            return r[tuple[str, Sequence[str]]].fail(
                f"missing project.name: {pyproject}",
            )
        raw_dependencies = project.get(c.Infra.DEPENDENCIES)
        if raw_dependencies is None:
            # ``project.dependencies`` is spec-optional: a project with no
            # declared runtime dependency has an empty runtime closure, not a
            # malformed manifest.
            raw_dependencies = ()
        if not isinstance(raw_dependencies, Sequence) or isinstance(
            raw_dependencies,
            str,
        ):
            return r[tuple[str, Sequence[str]]].fail(
                f"project.dependencies must be a sequence: {pyproject}",
            )
        dependencies: set[str] = set()
        for raw in raw_dependencies:
            if not isinstance(raw, str):
                return r[tuple[str, Sequence[str]]].fail(
                    f"project dependency must be a string: {pyproject}",
                )
            requirement = Requirement(raw)
            if requirement.marker is None or requirement.marker.evaluate():
                dependencies.add(canonicalize_name(requirement.name))
        return r[tuple[str, Sequence[str]]].ok((
            canonicalize_name(raw_name),
            tuple(sorted(dependencies)),
        ))

    @classmethod
    def codemod_runtime_distributions(cls, root: Path) -> Mapping[str, t.StrTuple]:
        """Map import packages to the distributions of the project's own runtime.

        Installed metadata is a fact of the TARGET repository's runtime, the
        same observation its runtime closure reads; the invoking interpreter
        is never read. A project declaring no runtime requirement installs no
        distribution of its own, so nothing is observed.

        Returns:
            The import packages and the distributions providing each.

        """
        if not (root / c.PYPROJECT_FILENAME).is_file():
            return MappingProxyType({})
        if not cls.project_requirements(root).unwrap()[1]:
            return MappingProxyType({})
        observed = cls.codemod_target_environment(root.resolve()).unwrap()
        return observed.package_distributions

    @classmethod
    def codemod_target_environment(
        cls,
        root: Path,
    ) -> p.Result[p.Infra.PythonEnvironmentObservation]:
        """Observe the TARGET repository's own provisioned Python environment.

        The rule plan of a repository is elected against that repository's
        runtime (``runtime_environment_dir``), never against the invoking
        interpreter: a consumer's runtime distributions live only in the
        consumer's environment. The target interpreter reports its own
        ``sys.path`` (editable ``.pth`` entries included) and import-package
        owners, once per environment: attached members share the workspace
        environment, so the interpreter is probed once for all of them.

        Returns:
            The target observation, or the first failure: an unprovisioned
            target environment, a failed interpreter probe, or a foreign
            reported prefix.

        """
        return cls._observed_environment(
            FlextInfraUtilitiesProjectDiscovery.runtime_environment_dir(
                root, runtime_root=settings.fetch_global().Infra.runtime_root
            ).resolve()
        )

    @staticmethod
    @lru_cache(maxsize=8)
    def _observed_environment(
        environment: Path,
    ) -> p.Result[p.Infra.PythonEnvironmentObservation]:
        """Probe one provisioned environment's interpreter once per run.

        Returns:
            The observation, or the first failure.

        """
        outcome = r[p.Infra.PythonEnvironmentObservation]
        python = FlextInfraUtilitiesProjectDiscovery.environment_python(environment)
        if not (environment / c.Infra.ENVIRONMENT_METADATA).is_file():
            return outcome.fail(
                f"target repository environment is not provisioned: "
                f"{environment}; run make setup in {environment.parent}",
            )
        probe = u.Cli.run(
            (str(python), "-I", "-c", c.Infra.BINDING_PACKAGE_SCRIPT),
            m.Cli.RunRequest(cwd=environment.parent),
        )
        if probe.failure:
            return outcome.from_failure(probe)
        facts = m.Infra.PythonEnvironmentObservation.model_validate_json(
            probe.value.stdout,
        )
        if facts.prefix.resolve() != environment:
            return outcome.fail(
                f"target interpreter reports a foreign environment: "
                f"expected={environment}, actual={facts.prefix}",
            )
        return outcome.ok(facts)


__all__: list[str] = ["FlextInfraUtilitiesCodemodRulesDistributions"]
