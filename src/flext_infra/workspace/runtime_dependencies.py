"""Collect target-authored dependency suppliers from the elected native runtime.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from importlib.machinery import all_suffixes
from importlib.metadata import Distribution
from pathlib import Path

from flext_infra import c, m, p, r, t, u
from flext_infra.workspace import (
    FlextInfraBindingService,
    FlextInfraWorkspaceDetector,
    FlextInfraWorkspaceEnvironmentProvenance,
)


class FlextInfraRuntimeDependencyCollector:
    """Authenticate suppliers without resolving or inventing requirement policy."""

    def __init__(self, *, python: Path, development_only: Sequence[str]) -> None:
        """Receive the interpreter and runtime exclusions from composition."""
        self._python = python.absolute()
        self._development_only = tuple(development_only)

    def __call__(
        self,
        project_root: Path,
        scan: p.Infra.DeptryScan,
        /,
    ) -> p.Result[p.Infra.RuntimeDependencyInputs]:
        """Bind native import findings to exact installed and locked suppliers.

        Returns:
            Provenance for the existing planner, never a second dependency plan.

        """
        result = r[p.Infra.RuntimeDependencyInputs]
        if (
            scan.settings.path != project_root / c.PYPROJECT_FILENAME
            or self._python.parent != scan.venv_bin
        ):
            return result.fail("dependency collector belongs to another scan runtime")
        declaration = u.Infra.load_repository_declaration_inputs(project_root)
        if declaration.failure:
            return result.from_failure(declaration)
        return self._collect_runtime_inputs(project_root, scan, declaration.value)

    def _collect_runtime_inputs(
        self,
        project_root: Path,
        scan: p.Infra.DeptryScan,
        declaration: p.Infra.RepositoryDeclarationInputs,
    ) -> p.Result[p.Infra.RuntimeDependencyInputs]:
        """Collect native runtime proof after repository policy admission.

        Returns:
            Installed supplier and declared usage evidence for the selected target.

        """
        result = r[p.Infra.RuntimeDependencyInputs]
        context = FlextInfraWorkspaceDetector.resolution_context(project_root).unwrap()
        observed = FlextInfraBindingService.consumer_package_environment(
            consumer_root=project_root,
            python=self._python,
            packages=(),
        ).unwrap()
        lock = u.Cli.atomic_read_binary_file_state(
            context.lock_path,
            required=True,
        ).unwrap()
        if lock.content is None or scan.settings.content is None:
            return result.fail("dependency collector lacks native lock or declarations")
        payload = u.Cli.toml_mapping_from_text(lock.content.decode(c.DEFAULT_ENCODING))
        document = u.Cli.toml_parse_text(
            scan.settings.content.decode(c.DEFAULT_ENCODING),
        )
        if payload is None or document is None:
            invalid = lock.path if payload is None else scan.settings.path
            return result.fail(f"invalid native dependency input: {invalid}")
        locked = u.Cli.config_decode(
            payload, m.Infra.LockedEnvironment, source_path=lock.path
        )
        markers = FlextInfraBindingService.consumer_marker_environment(
            consumer_root=project_root,
            python=self._python,
        ).unwrap()
        authored: Mapping[str, str] = {
            u.Infra.requirement_identity(item): item
            for item in u.Infra.document_requirement_lines(document).unwrap()
            if u.Infra.active_requirement(item, environment=markers) is not None
        }
        providers = self._collect_providers(
            context,
            scan,
            locked,
            authored,
            observed.metadata_paths,
        )
        if providers.failure:
            return result.from_failure(providers)
        unused = {
            u.Infra.distribution_identity(item.module)
            for item in scan.report.root
            if item.error.code == c.Infra.DEPTRY_UNUSED_DEPENDENCY_CODE
        }
        unused_distributions = {
            identity: distribution
            for distribution in u.installed_distributions(
                path=tuple(str(path) for path in observed.metadata_paths),
            )
            if (
                identity := u.Infra.distribution_identity(distribution.metadata["Name"])
            )
            in unused
        }
        invoked = self.invoked_console_scripts(
            project_root,
            {
                identity: tuple(
                    entry.name
                    for entry in distribution.entry_points
                    if entry.group == c.Infra.CONSOLE_SCRIPTS_ENTRY_POINT_GROUP
                )
                for identity, distribution in unused_distributions.items()
            },
        )
        if invoked.failure:
            return result.from_failure(invoked)
        return result.ok(
            m.Infra.RuntimeDependencyInputs.model_validate({
                "target_root": (project_root),
                "python": (self._python),
                "lock": (lock),
                "providers": (providers.value),
                "development_only": (self._development_only),
                "invoked_executables": (invoked.value),
                "loaded_plugins": (
                    self.pytest_plugin_distributions(unused_distributions)
                ),
                "declared_runtime_requirements": tuple(
                    u.Infra.requirement_identity(requirement)
                    for requirement in (
                        declaration.spec.project.runtime_dependency_overlay
                        if declaration.spec.project is not None
                        else ()
                    )
                    if u.Infra.active_requirement(requirement, environment=markers)
                    is not None
                ),
                "inputs": ((
                    *declaration.sources,
                    scan.settings,
                    u.Cli.atomic_read_binary_file_state(
                        context.pyproject_path,
                        required=True,
                    ).unwrap(),
                    u.Cli.atomic_read_binary_file_state(
                        context.runtime_root / c.Infra.GITMODULES,
                        required=False,
                    ).unwrap(),
                )),
            }),
        )

    @staticmethod
    def pytest_plugin_distributions(
        distributions: Mapping[str, Distribution],
    ) -> t.StrTuple:
        """Elect distributions pytest autoloads through their plugin entry point.

        A pytest plugin is used by loading, never by import: its installed
        metadata registering the plugin entry-point group is the usage evidence.

        Args:
            distributions: Canonical distribution names with their installation.

        Returns:
            Canonical names of the distributions registering a pytest plugin.

        """
        return tuple(
            sorted(
                identity
                for identity, distribution in distributions.items()
                if any(
                    entry.group == c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP
                    for entry in distribution.entry_points
                )
            )
        )

    @staticmethod
    def invoked_console_scripts(
        project_root: Path,
        distributions: Mapping[str, Sequence[str]],
    ) -> p.Result[t.StrTuple]:
        """Elect distributions whose console scripts the project's own files invoke.

        A dependency used only through its executable (a Make recipe running it,
        code resolving it beside the interpreter) never appears as an import. Its
        console-script name, referenced as a whole token in a tracked or
        unpublished project file, is the usage evidence.

        Args:
            project_root: Repository root whose Git-visible files are searched.
            distributions: Canonical distribution names with their console scripts.

        Returns:
            Canonical names of the distributions with at least one invoked script.

        """
        scripts = {
            script: name for name, names in distributions.items() for script in names
        }
        if not scripts:
            return r[t.StrTuple].ok(())
        paths = u.Infra.git_source_scope_paths(project_root)
        if paths is None:
            return r[t.StrTuple].fail(
                f"console script usage requires a Git project: {project_root}"
            )
        pattern = re.compile(
            r"(?<![\w.-])("
            + "|".join(
                re.escape(script) for script in sorted(scripts, key=len, reverse=True)
            )
            + r")(?![\w.-])"
        )
        invoked: set[str] = set()
        for path in paths:
            content = path.read_bytes()
            if b"\0" in content:
                continue
            invoked.update(
                scripts[match.group(1)]
                for match in pattern.finditer(
                    content.decode(c.DEFAULT_ENCODING, errors="surrogateescape")
                )
            )
        return r[t.StrTuple].ok(tuple(sorted(invoked)))

    def _collect_providers(
        self,
        context: p.Infra.WorkspaceRuntimeContext,
        scan: p.Infra.DeptryScan,
        locked: p.Infra.LockedEnvironment,
        authored: Mapping[str, str],
        metadata_paths: Sequence[Path],
    ) -> p.Result[tuple[p.Infra.RuntimeDependencyProvider, ...]]:
        """Elect suppliers in one native pass against this operation's inputs.

        Returns:
            All matching authored suppliers, preserving ambiguity for the planner.

        """
        result = r[tuple[p.Infra.RuntimeDependencyProvider, ...]]
        needed = {
            item.module
            for item in scan.report.root
            if item.error.code in {"DEP001", "DEP003", "DEP004"}
        }
        workspace = FlextInfraWorkspaceDetector.load_workspace_spec(
            context.runtime_root,
        ).unwrap()
        repositories: Mapping[str, p.Infra.RepositoryRef] = {
            u.Infra.distribution_identity(repository.distribution): repository
            for repository in (workspace.repository, *workspace.subprojects)
        }

        def provider(
            distribution: Distribution,
        ) -> p.Result[tuple[p.Infra.RuntimeDependencyProvider, ...]]:
            """Elect and authenticate one native distribution without another scan.

            Returns:
                The required supplier collection, or its original failure.

            """
            selected = r[tuple[p.Infra.RuntimeDependencyProvider, ...]]
            states = self._metadata_states(distribution, context.environment_path)
            name = distribution.metadata.get("Name")
            if name is None:
                return selected.fail("installed dependency metadata lacks its Name")
            identity = u.Infra.distribution_identity(name)
            receipt = (
                m.Infra.DirectUrlReceipt.model_validate_json(states[-1].content)
                if states[-1].content is not None
                else None
            )
            supplied = tuple(
                sorted(
                    needed.intersection(
                        self._distribution_modules(
                            distribution,
                            name,
                            repositories.get(identity),
                            context.runtime_root,
                            receipt,
                        ),
                    ),
                ),
            )
            if not supplied:
                return selected.ok(())
            package = self._locked_package(distribution, name, locked)
            extra_inputs = package.flat_map(
                lambda locked_package: self._provider_inputs(
                    context,
                    distribution,
                    locked_package,
                    repositories.get(identity),
                    states[-1],
                ),
            )
            if extra_inputs.failure:
                return selected.from_failure(extra_inputs)
            requirement = authored.get(identity)
            if requirement is None:
                # An import only reachable through a sibling's edge is still a
                # direct import of this project: elect its unique installed and
                # locked supplier so the planner can declare it. A source that
                # is not the package registry has no authored source to
                # preserve, so it stays unresolved instead of being invented.
                if package.value.source.registry is None:
                    return selected.ok(())
                requirement = package.value.name
            return selected.ok((
                m.Infra.RuntimeDependencyProvider.model_validate({
                    "modules": (supplied),
                    "package": (package.value),
                    "requirement": (requirement),
                    "inputs": ((*states, *extra_inputs.value)),
                }),
            ))

        providers: list[p.Infra.RuntimeDependencyProvider] = []
        for distribution in u.installed_distributions(
            path=tuple(str(path) for path in metadata_paths),
        ):
            selected = provider(distribution)
            if selected.failure:
                return result.from_failure(selected)
            providers.extend(selected.value)
        return result.ok(tuple(providers))

    @classmethod
    def _distribution_modules(
        cls,
        distribution: Distribution,
        name: str,
        repository: p.Infra.RepositoryRef | None,
        runtime_root: Path,
        receipt: p.Infra.DirectUrlReceipt | None,
    ) -> set[str]:
        """Combine native file modules with an authenticated editable declaration.

        Returns:
            The installed modules available for this dependency election.

        """
        modules = cls._record_modules(distribution)
        if (
            receipt is not None
            and receipt.dir_info is not None
            and receipt.dir_info.editable
            and repository is not None
        ):
            modules.update(
                module
                for module, _path in (
                    FlextInfraWorkspaceEnvironmentProvenance.editable_declared_packages(
                        name,
                        (runtime_root / repository.path).resolve(),
                    ).unwrap()
                )
            )
        return modules

    @staticmethod
    def _locked_package(
        distribution: Distribution,
        name: str,
        locked: p.Infra.LockedEnvironment,
    ) -> p.Result[p.Infra.LockedPackage]:
        """Require the same unique native name and version in the captured lock.

        Returns:
            The one matching locked package, or the original ownership failure.

        """
        identity = u.Infra.distribution_identity(name)
        matches = tuple(
            item
            for item in locked.package
            if u.Infra.distribution_identity(item.name) == identity
            and item.version == distribution.version
        )
        if len(matches) != 1:
            return r[p.Infra.LockedPackage].fail(
                f"dependency supplier lacks one exact lock entry: {name}"
            )
        return r[p.Infra.LockedPackage].ok(matches[0])

    @staticmethod
    def _provider_inputs(
        context: p.Infra.WorkspaceRuntimeContext,
        distribution: Distribution,
        package: p.Infra.LockedPackage,
        repository: p.Infra.RepositoryRef | None,
        receipt_state: p.Cli.AtomicFileState,
    ) -> p.Result[tuple[p.Cli.AtomicFileState, ...]]:
        """Authenticate the installed supplier's locked origin and editable inputs.

        Returns:
            Additional declaration inputs, or the original provenance failure.

        """
        result = r[tuple[p.Cli.AtomicFileState, ...]]
        name = package.name
        local_source = (
            package.source.editable
            if package.source.editable is not None
            else package.source.directory
        )
        if local_source is not None:
            FlextInfraWorkspaceEnvironmentProvenance.validate_local_installation(
                package,
                context,
                distribution,
                observation=None,
                repository=repository,
            ).unwrap()
            if package.source.editable is not None:
                return result.ok((
                    u.Cli.atomic_read_binary_file_state(
                        context.resolution_root / local_source / c.PYPROJECT_FILENAME,
                        required=True,
                    ).unwrap(),
                ))
            return result.ok(())
        receipt = (
            m.Infra.DirectUrlReceipt.model_validate_json(receipt_state.content)
            if receipt_state.content is not None
            else None
        )
        if receipt is None or receipt.dir_info is None or not receipt.dir_info.editable:
            if package.source.registry is not None and receipt is not None:
                return result.fail(
                    f"registry dependency has a foreign direct origin: {name}"
                )
            FlextInfraWorkspaceEnvironmentProvenance.locked_origin_verdict(
                name,
                package,
                receipt_state.content.decode(c.DEFAULT_ENCODING)
                if receipt_state.content is not None
                else None,
            ).unwrap()
            return result.ok(())
        return result.fail(f"editable dependency lacks a native locked path: {name}")

    @staticmethod
    def _record_modules(distribution: Distribution) -> set[str]:
        """Derive import roots only from the distribution's native file inventory.

        Returns:
            Python module names the distribution actually ships.

        """
        return {
            file.parts[0].removesuffix(suffix)
            for file in distribution.files or ()
            for suffix in all_suffixes()
            if str(file).endswith(suffix)
            and file.parts[0].removesuffix(suffix).isidentifier()
        }

    @staticmethod
    def _metadata_states(
        distribution: Distribution,
        environment: Path,
    ) -> tuple[p.Cli.AtomicFileState, ...]:
        """Capture metadata, RECORD, origin absence/presence and editable path files.

        Returns:
            Guardable input states inside the physical selected environment.

        Raises:
            ValueError: Distribution metadata or RECORD has no unique owned path.

        """
        files = distribution.files
        location = Path(str(distribution.locate_file(""))).resolve()
        metadata = tuple(
            path
            for file in files or ()
            if file.name == "METADATA"
            and file.parent.name.endswith(".dist-info")
            and (path := Path(str(distribution.locate_file(file))))
            .resolve()
            .parent.parent
            == location
        )
        if files is None or len(metadata) != 1:
            msg = (
                f"dependency supplier {distribution.name!r} lacks one native "
                f"metadata inventory: expected=1 observed={len(metadata)}"
            )
            raise ValueError(msg)
        paths = (
            metadata[0],
            metadata[0].with_name("RECORD"),
            *(
                Path(str(distribution.locate_file(file)))
                for file in files
                if file.suffix == ".pth"
            ),
            metadata[0].with_name(c.Infra.DISTRIBUTION_DIRECT_URL_FILE),
        )
        if any(
            not path.resolve().is_relative_to(environment.resolve()) for path in paths
        ):
            msg = "dependency supplier metadata leaves the selected environment"
            raise ValueError(msg)
        return tuple(
            u.Cli.atomic_read_binary_file_state(
                path,
                required=index != len(paths) - 1,
            ).unwrap()
            for index, path in enumerate(paths)
        )


__all__: list[str] = ["FlextInfraRuntimeDependencyCollector"]
