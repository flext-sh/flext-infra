"""Fail-closed validation of local editables and locked CI build provenance.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import hashlib
import os
import site
import sys
from collections.abc import Mapping, MutableSequence, Sequence
from functools import lru_cache
from importlib.metadata import Distribution
from json import dumps
from pathlib import Path, PurePath, PureWindowsPath
from sys import modules
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

import flext_infra
from flext_infra import c, m, p, r, u
from flext_infra.workspace import (
    FlextInfraBindingService,
    FlextInfraWorkspaceDetector,
    FlextInfraWorkspaceEnvironment,
    FlextInfraWorkspaceFlextEditable,
)


class FlextInfraWorkspaceEnvironmentProvenance(
    FlextInfraWorkspaceEnvironment,
):
    """Bind installed packages to live local or immutable CI workspace sources."""

    @staticmethod
    @lru_cache(maxsize=1)
    def installed_toolchain_identity() -> str:
        """Fingerprint the interpreter and installed distribution provenance.

        PEP 610 records distinguish Git revisions with equal package versions.
        Editable source paths are excluded because consumers track their source
        files independently. Registry distributions have no direct-URL receipt.
        Local noneditable builds require RECORD in FLEXT's identity contract:
        their installed file hashes distinguish rebuilds at the same URL/version.

        Returns:
            The installed environment's deterministic SHA-256 identity.

        Raises:
            ValueError: If a local noneditable build has no nonempty RECORD.

        """
        provenance: MutableSequence[str] = []
        for distribution in u.installed_distributions():
            receipt = distribution.read_text(c.Infra.DISTRIBUTION_DIRECT_URL_FILE)
            dir_info = (
                None
                if receipt is None
                else m.Infra.DirectUrlReceipt.model_validate_json(receipt).dir_info
            )
            identity = (
                "editable" if dir_info is not None and dir_info.editable else receipt
            )
            if dir_info is not None and not dir_info.editable:
                record = distribution.read_text("RECORD")
                if record is None or not record.strip():
                    msg = (
                        "installed local distribution requires a nonempty RECORD "
                        f"for toolchain identity: {distribution.name}"
                    )
                    raise ValueError(msg)
                identity = f"{receipt}\x00{record}"
            provenance.append(
                f"{distribution.name}={distribution.version}:{identity!r}",
            )
        fingerprint = "\n".join((sys.version, *sorted(provenance)))
        return hashlib.sha256(fingerprint.encode()).hexdigest()

    @classmethod
    def editable_members(
        cls,
        repository_root: Path,
        *,
        metadata_paths: Sequence[str] | None = None,
    ) -> p.Result[tuple[p.Infra.RepositoryRef, ...]]:
        """Elect declared mutable members with authenticated installed editables.

        Frozen or registry-installed dependencies remain libraries even when
        their checkouts are present. The invocation's CI variable does not
        change the observed installation's ownership.

        Returns:
            Members whose installed metadata and physical source match declaration.

        """
        root = repository_root.expanduser().resolve()
        workspace = FlextInfraWorkspaceDetector.load_workspace_spec(root)
        if workspace.failure:
            return r[tuple[p.Infra.RepositoryRef, ...]].from_failure(workspace)
        repositories = tuple(
            repository
            for repository in u.Infra.mutable_flext_members(workspace.value)
            if repository.package
        )
        if metadata_paths is None and repositories:
            native = cls._observe_environment(root, repositories)
            if native.failure:
                return r[tuple[p.Infra.RepositoryRef, ...]].from_failure(native)
            metadata_paths = tuple(str(path) for path in native.value.metadata_paths)
        selected: list[p.Infra.RepositoryRef] = []
        for repository in repositories:
            matches = u.installed_distributions(
                name=repository.distribution,
                path=metadata_paths,
            )
            if len(matches) != 1:
                return r[tuple[p.Infra.RepositoryRef, ...]].fail(
                    "member provenance distribution count mismatch: "
                    f"distribution={repository.distribution} expected=1 "
                    f"actual={len(matches)}",
                )
            raw = matches[0].read_text(c.Infra.DISTRIBUTION_DIRECT_URL_FILE)
            if raw is None:
                continue
            receipt = m.Infra.DirectUrlReceipt.model_validate_json(raw, strict=True)
            if receipt.dir_info is None or not receipt.dir_info.editable:
                continue
            if not repository.editable:
                return r[tuple[p.Infra.RepositoryRef, ...]].fail(
                    f"member is installed editable against declaration: "
                    f"{repository.distribution}",
                )
            authenticated = cls.validate_editable_installation(
                repository,
                root,
                matches[0],
                receipt,
            )
            if authenticated.failure:
                return r[tuple[p.Infra.RepositoryRef, ...]].from_failure(
                    authenticated,
                )
            selected.append(repository)
        return r[tuple[p.Infra.RepositoryRef, ...]].ok(tuple(selected))

    @classmethod
    def validate_editable_installation(
        cls,
        repository: p.Infra.RepositoryRef,
        resolved_root: Path,
        distribution: Distribution,
        receipt: p.Infra.DirectUrlReceipt,
    ) -> p.Result[bool]:
        """Authenticate installation ownership without importing member code.

        Args:
            repository: The repository reference to validate.
            resolved_root: The resolved root path of the repository.
            distribution: The distribution object representing the installed package.
            receipt: The direct URL receipt for the editable installation.

        Returns:
            A result indicating whether the installation is authenticated.

        """
        expected_root = (resolved_root / repository.path).resolve()
        origin = cls._editable_url_verdict(
            repository.distribution,
            receipt,
            expected_root,
        )
        if origin.failure:
            return r[bool].from_failure(origin)
        inventory = cls._validate_pth_inventory(
            repository.distribution,
            distribution,
            expected_root,
        )
        if inventory.failure:
            return r[bool].from_failure(inventory)
        return r[bool].ok(value=True)

    @classmethod
    def execute_request(
        cls,
        request: p.Infra.WorkspaceRequest,
    ) -> p.Result[int]:
        """Validate one CLI request without mutating the environment.

        Returns:
            The resulting ``p.Result[int]``.

        """
        return cls.validate(request.repository_root)

    @classmethod
    def validate(
        cls,
        repository_root: Path,
        *,
        metadata_paths: Sequence[str] | None = None,
    ) -> p.Result[int]:
        """Validate installed sources against the elected native lock.

        Returns:
            The resulting ``p.Result[int]``.

        """
        return cls.validate_locked(repository_root, metadata_paths=metadata_paths)

    @staticmethod
    def _observe_environment(
        root: Path,
        repositories: tuple[p.Infra.RepositoryRef, ...],
    ) -> p.Result[p.Infra.PythonEnvironmentObservation]:
        """Read package facts exclusively through the elected physical runtime.

        Args:
            root: The root path of the repository.
            repositories: The repository references to observe.

        Returns:
            A result containing the observed Python environment.

        """
        context = FlextInfraWorkspaceDetector.resolution_context(root)
        if context.failure:
            return r[p.Infra.PythonEnvironmentObservation].from_failure(context)
        return FlextInfraBindingService.consumer_package_environment(
            consumer_root=root,
            python=u.Infra.runtime_python(
                root,
                runtime_root=context.value.runtime_root,
            ),
            packages=tuple(
                # The binding probe resolves through importlib (module names:
                # dash-free), while the pyproject declares the distribution
                # name — "example-engine" imports as "example_engine".
                u.Infra.project_package_name(root / repository.path).replace("-", "_")
                for repository in repositories
            ),
        )

    @classmethod
    def _editable_import_verdict(
        cls,
        distribution: str,
        expected_root: Path,
        observation: p.Infra.PythonEnvironmentObservation | None,
    ) -> p.Result[bool]:
        """Bind editable import election to the already observed owned runtime.

        Returns:
            The same loaded-binding or resolver-only observation verdict.

        """
        if observation is None:
            return r[bool].ok(value=True)
        package_name = u.Infra.project_package_name(expected_root).replace("-", "_")
        directories = observation.package_directories.get(package_name, ())
        if (
            len(directories) != 1
            or not directories[0].is_dir()
            or not directories[0].resolve().is_relative_to(expected_root)
        ):
            return r[bool].fail(
                "editable provenance import source differs from declaration: "
                f"distribution={distribution} expected={expected_root} "
                f"actual={directories}",
            )
        if Path(sys.prefix).resolve() == observation.prefix.resolve():
            return cls._validate_import_source(distribution, expected_root)
        u.Cli.info(
            f"environment distribution={distribution} "
            f"import_source={directories[0].resolve()} "
            "loaded_import_binding=unobserved resolver_only=True",
        )
        return r[bool].ok(value=False)

    @classmethod
    def _validate_pth_inventory(
        cls,
        name: str,
        distribution: Distribution,
        expected_root: Path,
    ) -> p.Result[bool]:
        """Prove the installed file inventory yields exactly one editable .pth.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        files = distribution.files
        if files is None:
            return r[bool].fail(
                "editable provenance has no installed file inventory: "
                f"distribution={name}",
            )
        u.Cli.info(
            f"environment distribution={name} "
            f"installed_version={distribution.version} "
            f"installed_location={distribution.locate_file('')} "
            f"record_files={len(files)} expected_source={expected_root}",
        )
        pth_files = tuple(
            Path(str(distribution.locate_file(file)))
            for file in files
            if str(file).endswith(".pth")
        )
        if len(pth_files) != 1:
            return r[bool].fail(
                "editable provenance pth count mismatch: "
                f"distribution={name} expected=1 "
                f"actual={len(pth_files)}",
            )
        return cls._validate_pth(
            name,
            pth_files[0],
            expected_root,
        )

    @classmethod
    def _validate_import_source(
        cls,
        distribution: str,
        expected_root: Path,
    ) -> p.Result[bool]:
        """Authenticate physical import bindings against the installed declaration.

        Returns:
            The resulting ``p.Result[bool]``.

        Executable declarations have a separate producer/check admission owner.
        Environment verification never traverses functions, classes or libraries
        exported by these module namespaces.

        """
        package_name = u.Infra.project_package_name(expected_root).replace("-", "_")
        package = u.Infra.declared_package_dir(
            package_name,
            # src/ layout e flat layout: o pacote pode morar em qualquer um.
            search_paths=(
                str(expected_root / c.Infra.DEFAULT_SRC_DIR),
                str(expected_root),
            ),
        )
        if (
            package is None
            or not package.is_dir()
            or not package.resolve().is_relative_to(expected_root)
        ):
            return r[bool].fail(
                "editable provenance import source differs from declaration: "
                f"distribution={distribution} expected={expected_root} "
                f"actual={package}",
            )
        u.Cli.info(
            f"environment distribution={distribution} "
            f"import_source={package.resolve()}",
        )
        names = tuple(
            name
            for name in tuple(modules)
            if name == package_name or name.startswith(f"{package_name}.")
        )
        for name in names:
            elected = cls.module_source(name)
            if elected.failure:
                return r[bool].from_failure(elected)
            if not elected.value.resolve().is_relative_to(expected_root):
                return r[bool].fail(
                    "editable provenance loaded import escapes declaration: "
                    f"distribution={distribution} "
                    f"module={name} expected={expected_root} actual={elected.value}",
                )
        if not names:
            u.Cli.info(
                f"environment distribution={distribution} "
                "loaded_import_binding=unobserved resolver_only=True",
            )
            return r[bool].ok(value=False)
        return r[bool].ok(value=True)

    @classmethod
    def validate_locked(
        cls,
        repository_root: Path,
        *,
        metadata_paths: Sequence[str] | None = None,
    ) -> p.Result[int]:
        """Prove locked artifacts and declared local members match their origins.

        Provenance compares the installed environment with the committed lock;
        it does not judge the lock's freshness against the manifests. Setup
        installs the lock frozen and never fails on lock drift (operator order
        2026-10-24); freshness is the ``deps verify-locks`` check gate.

        Returns:
            The resulting ``p.Result[int]``.

        """
        context = FlextInfraWorkspaceDetector.resolution_context(repository_root)
        if context.failure:
            return r[int].from_failure(context)
        repository_root = context.value.runtime_root
        document = u.Cli.toml_read_json(context.value.lock_path)
        if document.failure:
            return r[int].from_failure(document)
        # TOML arrays are wire arrays; JSON mode preserves the strict tuple contract.
        locked = m.Infra.LockedEnvironment.model_validate_json(dumps(document.value))
        observed = FlextInfraWorkspaceDetector.load_workspace_spec(
            repository_root,
        )
        if observed.failure:
            return r[int].from_failure(observed)
        workspace = observed.value
        members = {
            repository.distribution: repository
            for repository in workspace.subprojects
            if repository.package
        }
        if workspace.repository.package or any(
            item.name == workspace.repository.distribution
            and (item.source.editable is not None or item.source.directory is not None)
            for item in locked.package
        ):
            members[workspace.repository.distribution] = workspace.repository
        observation: p.Infra.PythonEnvironmentObservation | None = None
        if metadata_paths is None:
            native = FlextInfraBindingService.consumer_package_environment(
                consumer_root=repository_root,
                python=u.Infra.runtime_python(
                    repository_root,
                    runtime_root=context.value.runtime_root,
                ),
                packages=tuple(
                    sorted({
                        u.Infra.project_package_name(
                            (
                                context.value.resolution_root / item.source.editable
                            ).resolve(),
                        ).replace("-", "_")
                        for item in locked.package
                        if item.source.editable is not None
                    }),
                ),
            )
            if native.failure:
                return r[int].from_failure(native)
            observation = native.value
            metadata_paths = tuple(str(path) for path in observation.metadata_paths)
        hooks = cls._validate_path_hooks(metadata_paths)
        if hooks.failure:
            return r[int].from_failure(hooks)
        return cls._validate_required(
            members,
            locked,
            context.value,
            metadata_paths=metadata_paths,
            observation=observation,
        )

    @classmethod
    def _validate_required(
        cls,
        members: Mapping[str, p.Infra.RepositoryRef],
        locked: p.Infra.LockedEnvironment,
        context: p.Infra.WorkspaceRuntimeContext,
        *,
        metadata_paths: Sequence[str] | None,
        observation: p.Infra.PythonEnvironmentObservation | None,
    ) -> p.Result[int]:
        """Prove every declared member and natively sourced lock entry.

        Native sources, including explicit suppliers outside this workspace,
        come from the elected lock rather than an independently selected graph.

        Returns:
            The number of validated installed distributions.

        """
        required = set(members)
        required.update(
            item.name
            for item in locked.package
            if item.source.git is not None
            or item.source.editable is not None
            or item.source.directory is not None
            or item.source.url is not None
        )
        validated = 0
        for name in sorted(required):
            installed = cls._locked_installation(name, locked, context, metadata_paths)
            if installed.failure:
                return r[int].from_failure(installed)
            item, distribution = installed.value
            provenance = cls._validate_locked_provenance(
                item,
                distribution,
                context,
                repository=members.get(name),
                observation=observation,
            )
            if provenance.failure:
                u.Cli.info(
                    f"environment distribution={item.name} "
                    f"installed_version={distribution.version}"
                )
                return r[int].from_failure(provenance)
            validated += int(provenance.value)
        return r[int].ok(validated)

    @staticmethod
    def _locked_installation(
        name: str,
        locked: p.Infra.LockedEnvironment,
        context: p.Infra.WorkspaceRuntimeContext,
        metadata_paths: Sequence[str] | None,
    ) -> p.Result[tuple[p.Infra.LockedPackage, Distribution]]:
        """Bind one installed distribution inside the owned environment to its lock.

        Returns:
            The unique locked package and its installed distribution.

        """
        result_type = r[tuple[p.Infra.LockedPackage, Distribution]]
        distributions = u.installed_distributions(name=name, path=metadata_paths)
        if len(distributions) != 1:
            return result_type.fail(
                f"locked provenance needs one installed distribution: {name}",
            )
        distribution = distributions[0]
        location = Path(str(distribution.locate_file(""))).resolve()
        if not location.is_relative_to(context.environment_path.resolve()):
            return result_type.fail(
                f"locked dependency is outside the owned environment: {name}",
            )
        matches = tuple(
            item
            for item in locked.package
            if item.name == name and item.version == distribution.version
        )
        if len(matches) != 1:
            return result_type.fail(
                f"installed version differs from committed lock: {name}",
            )
        return result_type.ok((matches[0], distribution))

    @classmethod
    def _validate_locked_provenance(
        cls,
        item: p.Infra.LockedPackage,
        distribution: Distribution,
        context: p.Infra.WorkspaceRuntimeContext,
        *,
        repository: p.Infra.RepositoryRef | None,
        observation: p.Infra.PythonEnvironmentObservation | None = None,
    ) -> p.Result[bool]:
        """Prove one locked dependency's installed origin and path containment.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        local_source = (
            item.source.editable
            if item.source.editable is not None
            else item.source.directory
        )
        if local_source is not None:
            if repository is not None:
                checkout = cls._workspace_checkout_verdict(
                    item,
                    repository,
                    context.runtime_root,
                    context.resolution_root,
                )
                if checkout.failure:
                    return r[bool].from_failure(checkout)
            return cls.validate_local_installation(
                item,
                context,
                distribution,
                observation=observation,
                repository=repository,
            )
        # A local `make setup FLEXT=<path>` receipt names the only editable
        # FLEXT installs this environment admits; CI never honours it.
        admitted = FlextInfraWorkspaceFlextEditable.admitted_sources(
            context.runtime_root,
        )
        if admitted.failure:
            return r[bool].from_failure(admitted)
        if item.name in admitted.value:
            return cls._workspace_origin_verdict(
                item.name,
                distribution.read_text(c.Infra.DISTRIBUTION_DIRECT_URL_FILE),
                admitted.value[item.name],
                editable=True,
            )
        origin = cls.locked_origin_verdict(
            item.name,
            item,
            distribution.read_text(c.Infra.DISTRIBUTION_DIRECT_URL_FILE),
        )
        if origin.failure:
            return r[bool].from_failure(origin)
        return cls._locked_pth_verdict(
            item.name,
            distribution,
            environment_root=context.environment_path,
        )

    @classmethod
    def validate_local_installation(
        cls,
        item: p.Infra.LockedPackage,
        context: p.Infra.WorkspaceRuntimeContext,
        distribution: Distribution,
        *,
        observation: p.Infra.PythonEnvironmentObservation | None,
        repository: p.Infra.RepositoryRef | None,
    ) -> p.Result[bool]:
        """Authenticate installed local sources without resolving dependencies.

        uv owns declaration lowering and lock consistency. This post-install
        boundary checks its physical PEP 610, editable paths and observed imports.

        Returns:
            The original source-binding verdict or its first provenance failure.

        """
        source = (
            item.source.editable
            if item.source.editable is not None
            else item.source.directory
        )
        if source is None:
            return r[bool].fail(
                f"native local dependency has no locked path: {item.name}",
            )
        expected_root = (context.resolution_root / source).resolve()
        raw = distribution.read_text(c.Infra.DISTRIBUTION_DIRECT_URL_FILE)
        if raw is None:
            return r[bool].fail(
                f"native local dependency lacks PEP 610 provenance: {item.name}",
            )
        receipt = m.Infra.DirectUrlReceipt.model_validate_json(raw, strict=True)
        if receipt.dir_info is not None and receipt.dir_info.editable:
            return cls._validate_editable_installation(
                item, distribution, expected_root, raw, observation
            )
        if repository is not None:
            return cls._validate_workspace_build(
                item, repository, context, distribution
            )
        origin = cls._workspace_origin_verdict(item.name, raw, expected_root)
        if origin.failure:
            return r[bool].from_failure(origin)
        return cls._locked_pth_verdict(
            item.name,
            distribution,
            environment_root=context.environment_path,
        )

    @classmethod
    def _validate_editable_installation(
        cls,
        item: p.Infra.LockedPackage,
        distribution: Distribution,
        expected_root: Path,
        raw: str,
        observation: p.Infra.PythonEnvironmentObservation | None,
    ) -> p.Result[bool]:
        """Authenticate an editable installation against its native lock entry.

        Returns:
            The editable import verdict, or the first provenance failure.

        """
        if item.source.editable is None:
            return r[bool].fail(
                f"editable installation differs from native lock: {item.name}",
            )
        declaration = u.Cli.toml_read_document(expected_root / c.PYPROJECT_FILENAME)
        if declaration.failure:
            return r[bool].from_failure(declaration)
        project = u.Cli.toml_table_path(declaration.value, ("project",))
        name = None if project is None else u.Cli.toml_value(project, "name")
        if not isinstance(name, str) or u.Infra.dep_name(name) != u.Infra.dep_name(
            item.name,
        ):
            return r[bool].fail(
                f"editable declaration differs from native lock: {item.name}",
            )
        origin = cls._workspace_origin_verdict(
            item.name,
            raw,
            expected_root,
            editable=True,
        )
        if origin.failure:
            return r[bool].from_failure(origin)
        inventory = cls._validate_pth_inventory(
            item.name,
            distribution,
            expected_root,
        )
        if inventory.failure:
            return r[bool].from_failure(inventory)
        return cls._editable_import_verdict(item.name, expected_root, observation)

    @classmethod
    def _validate_workspace_build(
        cls,
        item: p.Infra.LockedPackage,
        repository: p.Infra.RepositoryRef,
        context: p.Infra.WorkspaceRuntimeContext,
        distribution: Distribution,
    ) -> p.Result[bool]:
        """Authenticate a workspace checkout before accepting its installed build.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        checkout = cls._workspace_checkout_verdict(
            item,
            repository,
            context.runtime_root,
            context.resolution_root,
            immutable=u.Infra.env_value(
                (flext_infra.config).Infra.codegen.make.ci.variable
            )
            == flext_infra.config.Infra.codegen.make.ci.value,
        )
        if checkout.failure:
            return r[bool].from_failure(checkout)
        origin = cls._workspace_origin_verdict(
            item.name,
            distribution.read_text(c.Infra.DISTRIBUTION_DIRECT_URL_FILE),
            (context.runtime_root / repository.path).resolve(),
        )
        if origin.failure:
            return r[bool].from_failure(origin)
        return cls._locked_pth_verdict(
            item.name,
            distribution,
            environment_root=context.environment_path,
        )

    @classmethod
    def _workspace_checkout_verdict(
        cls,
        item: p.Infra.LockedPackage,
        repository: p.Infra.RepositoryRef,
        repository_root: Path,
        resolution_root: Path,
        *,
        immutable: bool = False,
    ) -> p.Result[bool]:
        """Bind native local sources, checking gitlinks only for immutable CI builds.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        expected_root = (repository_root / repository.path).resolve()
        local_source = (
            item.source.editable
            if item.source.editable is not None
            else item.source.directory
        )
        source_kinds = sum(
            source is not None
            for source in (
                item.source.editable,
                item.source.directory,
                item.source.git,
                item.source.registry,
                item.source.virtual,
                item.source.url,
            )
        )
        if (
            source_kinds != 1
            or local_source is None
            or not expected_root.is_relative_to(repository_root)
            or (resolution_root / local_source).resolve() != expected_root
        ):
            return r[bool].fail(
                f"locked workspace source differs from declaration: {item.name}",
            )
        if not immutable:
            return r[bool].ok(value=True)
        identity = u.Infra.git_identity(
            m.Infra.GitRepoRequest(repo_root=expected_root),
        )
        if identity.failure:
            return r[bool].from_failure(identity)
        if (
            identity.value.repo_root.resolve() != expected_root
            or identity.value.origin_remote is None
            or u.Infra.git_remote_identity(identity.value.origin_remote)
            != u.Infra.git_remote_identity(repository.url)
        ):
            return r[bool].fail(
                f"workspace checkout identity differs from declaration: {item.name}",
            )
        if expected_root == repository_root:
            return r[bool].ok(value=True)
        return cls._workspace_gitlink_verdict(
            repository,
            repository_root,
            identity.value.head_oid,
        )

    @staticmethod
    def _workspace_gitlink_verdict(
        repository: p.Infra.RepositoryRef,
        repository_root: Path,
        head_oid: str | None,
    ) -> p.Result[bool]:
        """Require the member HEAD, index and committed gitlink to be identical.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        if head_oid is None:
            return r[bool].fail(
                "workspace member has no committed HEAD for its gitlink: "
                f"{repository.distribution}",
            )
        if repository.checkout != c.Infra.CheckoutKind.SUBMODULE:
            return r[bool].fail(
                "workspace member has no declared gitlink checkout: "
                f"{repository.distribution}",
            )
        gitlink = u.Infra.git_staged_gitlink_oid(
            m.Infra.GitRefRequest(
                repo_root=repository_root,
                reference=repository.path.as_posix(),
            ),
        )
        if gitlink.failure:
            return r[bool].from_failure(gitlink)
        committed = u.Infra.git_rev_parse(
            m.Infra.GitCommitishRequest(
                repo_root=repository_root,
                commitish=f"{c.Infra.GIT_HEAD}:{repository.path.as_posix()}",
            ),
        )
        if committed.failure:
            return r[bool].from_failure(committed)
        if head_oid != gitlink.value.oid or gitlink.value.oid != committed.value.oid:
            return r[bool].fail(
                "workspace checkout differs from locked gitlink: "
                f"{repository.distribution}",
            )
        return r[bool].ok(value=True)

    @staticmethod
    def _workspace_origin_verdict(
        name: str,
        raw: str | None,
        expected_root: Path,
        *,
        editable: bool = False,
    ) -> p.Result[bool]:
        """Prove a native local-directory receipt's source and installation mode.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        if raw is None:
            return r[bool].fail(
                f"locked workspace build lacks PEP 610 provenance: {name}",
            )
        receipt = m.Infra.DirectUrlReceipt.model_validate_json(raw)
        if not editable and receipt.dir_info is not None and receipt.dir_info.editable:
            return r[bool].fail(f"CI dependency is editable: {name}")
        parsed = urlparse(receipt.url)
        local_url = (
            parsed.scheme == "file"
            and parsed.netloc in {"", "localhost"}
            and not parsed.query
            and not parsed.fragment
        )
        actual_root = Path(url2pathname(unquote(parsed.path)))
        located = (
            local_url
            and actual_root.is_absolute()
            and actual_root.resolve() == expected_root
        )
        if (
            receipt.dir_info is None
            or receipt.dir_info.editable != editable
            or receipt.vcs_info is not None
            or not located
        ):
            revision = (
                receipt.vcs_info.commit_id if receipt.vcs_info is not None else None
            )
            return r[bool].fail(
                f"locked workspace build direct_url mismatch: {name} "
                f"expected={expected_root} actual={receipt.url} "
                f"installed_revision={revision}",
            )
        return r[bool].ok(value=True)

    @classmethod
    def locked_origin_verdict(
        cls,
        name: str,
        item: p.Infra.LockedPackage,
        raw: str | None,
    ) -> p.Result[bool]:
        """Prove one locked dependency's PEP 610 origin against the lock entry.

        Native local sources use ``_validate_native_local_installation`` with
        their explicit resolution root before this artifact-only boundary.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        if raw is None and (item.source.git is not None or item.source.url is not None):
            return r[bool].fail(
                f"locked dependency lacks PEP 610 provenance: {name}",
            )
        receipt = (
            m.Infra.DirectUrlReceipt.model_validate_json(raw)
            if raw is not None
            else None
        )
        if (
            receipt is not None
            and receipt.dir_info is not None
            and receipt.dir_info.editable
        ):
            return r[bool].fail(f"CI dependency is editable: {name}")
        if (
            item.source.git is None
            and item.source.registry is None
            and item.source.url is None
        ):
            return r[bool].fail(f"CI member needs a locked artifact source: {name}")
        expected = (
            urlparse(item.source.git.removeprefix("git+"))
            if item.source.git is not None
            else None
        )
        git_differs = expected is not None and (
            receipt is None
            or receipt.vcs_info is None
            or receipt.vcs_info.vcs != "git"
            or receipt.vcs_info.commit_id != expected.fragment
            or u.Infra.git_remote_identity(receipt.url)
            != u.Infra.git_remote_identity(expected.geturl())
        )
        url_differs = item.source.url is not None and (
            receipt is None
            or receipt.url != item.source.url
            or receipt.dir_info is not None
            or receipt.vcs_info is not None
        )
        if git_differs or url_differs:
            return r[bool].fail(
                f"installed dependency origin differs from committed lock: {name}",
            )
        if item.source.registry is not None and receipt is not None:
            return r[bool].fail(
                f"registry dependency has a foreign direct origin: {name}"
            )
        return r[bool].ok(value=True)

    @staticmethod
    def _validate_path_hooks(metadata_paths: Sequence[str]) -> p.Result[bool]:
        """Prove every site ``.pth`` hook is recorded by an installed artifact.

        A ``.pth`` in an install directory runs at interpreter start and can
        put any path on ``sys.path``. Only a hook an installed distribution
        lists in its RECORD is environment-owned; that covers the editable
        hooks the setup selection receipt admits, because their reinstall
        records them. Any other hook is a borrowed environment and fails.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        owned: set[Path] = set()
        for distribution in u.installed_distributions(path=metadata_paths):
            files = distribution.files
            if files is None:
                return r[bool].fail(
                    "installed artifact has no file inventory: "
                    f"{distribution.metadata['Name']}",
                )
            owned.update(
                Path(str(distribution.locate_file(file))).resolve()
                for file in files
                if file.suffix == ".pth"
            )
        for directory in sorted({Path(path).resolve() for path in metadata_paths}):
            for hook in sorted(directory.glob("*.pth")):
                if hook.resolve() in owned:
                    continue
                injected = tuple(
                    line
                    for line in hook.read_text(encoding="utf-8").splitlines()
                    if line.strip() and not line.startswith("#")
                )
                return r[bool].fail(
                    "environment path hook has no installed owner: "
                    f"file={hook} injects={injected}",
                )
        return r[bool].ok(value=True)

    @classmethod
    def _locked_pth_verdict(
        cls,
        name: str,
        distribution: Distribution,
        *,
        environment_root: Path,
    ) -> p.Result[bool]:
        """Prove one installed artifact's path inventory stays environment-owned.

        Relative entries use the path file's directory. Literal paths are checked
        even when their targets do not exist.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        files = distribution.files
        if files is None:
            return r[bool].fail(f"installed artifact has no file inventory: {name}")
        root = environment_root.resolve()
        declared_root = Path(
            os.path.normpath(cls._locked_pth_absolute_path(environment_root)),
        )
        pth_files = (file for file in files if str(file).endswith(".pth"))
        for file in pth_files:
            path = cls._locked_pth_absolute_path(
                Path(str(distribution.locate_file(file))),
            )
            hook = cls._locked_pth_path(
                path,
                environment_root=root,
                declared_root=declared_root,
            )
            if hook is None:
                return r[bool].fail(
                    f"CI artifact records an external path hook: {name}",
                )
            for raw_line in hook.read_text(encoding="utf-8-sig").splitlines():
                line = raw_line.rstrip()
                if not line or line.startswith(("#", "import ", "import\t")):
                    continue
                candidate = Path(site.makepath(path.parent, line)[0])
                if (
                    cls._locked_pth_path(
                        candidate,
                        environment_root=root,
                        declared_root=declared_root,
                    )
                    is None
                ):
                    return r[bool].fail(
                        f"CI artifact exposes an external source path: {name}",
                    )
        return r[bool].ok(value=True)

    @classmethod
    def _locked_pth_path(
        cls,
        path: Path,
        *,
        environment_root: Path,
        declared_root: Path,
    ) -> Path | None:
        """Resolve a path and validate its final physical containment.

        The caller normalizes the .pth entry lexically, as ``site.makepath``
        does. Resolve symlink targets using filesystem component order after
        that normalization. This checks an observed environment; it does not
        freeze its directories against concurrent mutation.

        Returns:
            The owned path, or None for invalid paths, escapes or link cycles.

        """
        parts = cls._locked_pth_components(path, environment_root, declared_root)
        if parts is None:
            return None
        current = environment_root
        pending: list[str | Path] = list(reversed(parts))
        active_links: set[Path] = set()
        resolved_links: dict[Path, Path] = {}
        while pending:
            part = pending.pop()
            if isinstance(part, Path):
                active_links.remove(part)
                resolved_links[part] = current
                continue
            current = Path(os.path.normpath(current / part))
            if current in active_links:
                return None
            observation = cls._locked_pth_observation_path(current)
            if not (observation.is_symlink() or observation.is_junction()):
                continue
            resolved = resolved_links.get(current)
            if resolved is not None:
                current = resolved
                continue
            parts = cls._locked_pth_components(
                current.parent / observation.readlink(),
                environment_root,
                declared_root,
            )
            if parts is None:
                return None
            active_links.add(current)
            pending.append(current)
            pending.extend(reversed(parts))
            current = environment_root
        resolved = cls._locked_pth_observation_path(current).resolve()
        comparison_root = cls._locked_pth_comparison_path(environment_root)
        if not cls._locked_pth_comparison_path(resolved).is_relative_to(
            comparison_root,
        ):
            return None
        return resolved

    @classmethod
    def _locked_pth_components(
        cls, path: PurePath, environment_root: PurePath, declared_root: PurePath
    ) -> tuple[str, ...] | None:
        """Reanchor known roots and preserve absolute path components.

        Returns:
            Components to resolve, or None for an invalid or non-absolute path.

        """
        if "\x00" in str(path):
            return None
        comparison_path = cls._locked_pth_comparison_path(path)
        for root in (declared_root, environment_root):
            comparison_root = cls._locked_pth_comparison_path(root)
            if comparison_path.is_relative_to(comparison_root):
                return comparison_path.relative_to(comparison_root).parts
        return path.parts if path.is_absolute() else None

    @staticmethod
    def _locked_pth_comparison_path(path: PurePath) -> PurePath:
        """Compare documented Windows device roots without filesystem access.

        Returns:
            A lexical comparison copy, preserving unknown namespaces.

        """
        if not isinstance(path, PureWindowsPath) or not path.is_absolute():
            return path
        drive = path.drive
        if drive.casefold().startswith("\\\\?\\unc\\"):
            drive = "\\\\" + drive[8:]
        elif drive.startswith("\\\\?\\") and drive.endswith(":"):
            letter = drive[4:-1]
            if len(letter) != 1 or not (letter.isascii() and letter.isalpha()):
                return path
            drive = drive[4:]
        else:
            return path
        return path.with_segments(drive + path.root, *path.parts[1:])

    @staticmethod
    def _locked_pth_absolute_path(path: Path) -> Path:
        """Normalize ordinary Windows paths without changing POSIX link order.

        Returns:
            The absolute path, preserving an existing extended namespace.

        """
        path = path.absolute()
        if isinstance(path, PureWindowsPath) and not path.drive.startswith("\\\\?\\"):
            return Path(site.makepath(path)[0])
        return path

    @staticmethod
    def _locked_pth_observation_path(path: Path) -> Path:
        """Observe Windows components without normalizing each prefix again.

        Returns:
            An extended drive or UNC path, preserving other namespaces.

        """
        if not isinstance(path, PureWindowsPath) or not path.is_absolute():
            return path
        drive = path.drive
        if drive.startswith(("\\\\?\\", "\\\\.\\")):
            return path
        if drive.startswith("\\\\"):
            drive = "\\\\?\\UNC\\" + drive[2:]
        elif drive.endswith(":"):
            letter = drive[:-1]
            if len(letter) != 1 or not (letter.isascii() and letter.isalpha()):
                return path
            drive = "\\\\?\\" + drive
        else:
            return path
        return path.with_segments(drive + path.root, *path.parts[1:])


__all__: list[str] = ["FlextInfraWorkspaceEnvironmentProvenance"]
