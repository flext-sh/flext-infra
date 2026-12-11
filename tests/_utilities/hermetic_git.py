"""Hermetic Git provider: local bare mirrors that keep fixture sources real.

Governed fixtures declare their internal dependencies with direct Git sources
(a source-less internal dependency fails loudly), so ``uv lock`` inside a
fixture resolves those sources. These helpers serve the exact locked revisions
from local bare mirrors built out of objects this checkout already holds, and
the environment they return makes any network transport fail instead of
silently reaching a remote.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import ClassVar
from urllib.parse import parse_qs, unquote, urlsplit

from flext_infra import u
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, config, m, p, t, tm
from tests._utilities import (
    TestsFlextInfraUtilitiesProjectFixture,
    TestsFlextInfraUtilitiesToml,
)


class TestsFlextInfraUtilitiesHermeticGit:
    """Build and route the fixture provider through local Git mirrors."""

    FIXTURE_GITHUB_CREDENTIAL: ClassVar[str] = "fixture-token"
    """Test-owned credential: hermetic mirrors make the value unreachable."""

    @staticmethod
    def write_native_resolution_project(
        root: Path,
        distribution: str,
        *,
        dependencies: Sequence[str] = (),
        groups: str = "",
        uv: str = "",
    ) -> None:
        """Write static package metadata consumed by the real UV resolver.

        These are actual local packages, rather than command stand-ins. Their
        build backend and supported Python range follow the production owner.
        No build or installation is performed by this metadata fixture.
        ``groups`` carries any extra TOML text inserted after the ``[project]``
        dependencies, such as optional feature tables and dependency groups.
        """
        root.mkdir(parents=True, exist_ok=True)
        build = config.Infra.codegen.scaffold.build
        python = config.Infra.codegen.toolchain.python_required_version
        (root / c.PYPROJECT_FILENAME).write_text(
            "[build-system]\n"
            f"requires = {json.dumps(list(build.requirements))}\n"
            f"build-backend = {json.dumps(build.backend)}\n"
            "[project]\n"
            f"name = {json.dumps(distribution)}\n"
            'version = "1.0.0"\n'
            f"requires-python = {json.dumps(python)}\n"
            f"dependencies = {json.dumps(list(dependencies))}\n"
            f"{groups}\n{uv}\n",
            encoding="utf-8",
        )
        package = root / "src" / distribution.replace("-", "_")
        package.mkdir(parents=True, exist_ok=True)
        (package / "__init__.py").write_text(
            'IDENTITY = "native-resolution-fixture"\n',
            encoding="utf-8",
        )

    @staticmethod
    def resolve_native_identity_fixture(
        root: Path,
        *,
        git_environment: Mapping[str, str] | None = None,
    ) -> p.Result[p.Cli.CommandOutput]:
        """Observe native resolution without network, installation or lock repair.

        The caller is an owned test reached through the repository Make test
        surface. Its local Git origins remain real repositories; no resolver
        command, dependency metadata or failure is substituted.

        Returns:
            The raw resolver command outcome.

        """
        return u.Cli.run(
            [
                c.Infra.UV,
                "lock",
                "--no-index",
                "--python",
                sys.executable,
                "--project",
                str(root),
            ],
            m.Cli.RunRequest.model_validate({
                **dict(
                    m.Cli.ProcessOptions(
                        env={
                            **(git_environment or {}),
                            "GIT_ALLOW_PROTOCOL": "file",
                            "UV_NO_GITHUB_FAST_PATH": c.ParserBooleanToken.ONE,
                        },
                        remove_env_keys=(
                            *c.Tests.MAKE_ISOLATION_ENV_KEYS,
                            "UV_OFFLINE",
                        ),
                    )
                ),
                "cwd": root,
                "check": False,
            }),
        )

    @classmethod
    def checkout_locked_provider(
        cls,
        producer: Path,
        provider_url: str,
        repository: Path,
        options: p.Cli.ProcessOptions,
    ) -> Path:
        """Materialize the provider at the producer's locked Git revision.

        Returns:
            The checkout with its verified commit and origin.

        """
        sources = tuple(
            source
            for source in cls.locked_git_sources(producer)
            if source[0] == provider_url
        )
        tm.that(len(sources), eq=1)
        identity = cls._checkout_provider(sources[0], repository, options)
        cls._authenticate_provider(repository, sources[0], identity)
        return repository

    @staticmethod
    def _checkout_provider(
        source: tuple[str, str, str],
        repository: Path,
        options: p.Cli.ProcessOptions,
    ) -> p.Infra.GitIdentityReport:
        """Check out the already elected source through the native Git owner.

        Returns:
            The materialized checkout's single native identity observation.

        """
        url, _branch, sha = source
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "clone",
                    "--no-checkout",
                    url,
                    str(repository),
                ],
                m.Cli.RunRequest.model_validate({
                    **(
                        m.Cli.ProcessOptions.model_validate(
                            options, from_attributes=True
                        ).model_dump()
                        if options is not None
                        else {}
                    ),
                    "cwd": repository.parent,
                }),
            ).map(lambda _out: True),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "checkout", "--detach", sha],
                m.Cli.RunRequest.model_validate({
                    **(
                        m.Cli.ProcessOptions.model_validate(
                            options, from_attributes=True
                        ).model_dump()
                        if options is not None
                        else {}
                    ),
                    "cwd": repository,
                }),
            ).map(lambda _out: True),
        )
        return tm.ok(u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=repository)))

    @staticmethod
    def locked_git_sources(
        project_root: Path,
    ) -> tuple[tuple[str, str, str], ...]:
        """Return every ``(url, rev, sha)`` Git source the checkout lock pins.

        The checkout itself is not in its lock; it joins as the infrastructure
        repository the fixture provider serves, at the checked-out commit.

        Returns:
            Every ``(url, rev, sha)`` Git source the checkout lock pins.

        """
        context = tm.ok(FlextInfraWorkspaceDetector.resolution_context(project_root))
        lock = context.lock_path.read_text(encoding="utf-8")
        # The runtime workspace declares the identity of itself and of every
        # composed member once; a local lock source is one of those checkouts.
        workspace = tm.ok(
            FlextInfraWorkspaceDetector.load_workspace_spec(context.runtime_root),
        )
        repositories = {
            context.runtime_root.resolve(): workspace.repository,
            **{
                (context.runtime_root / member.path).resolve(): member
                for member in workspace.subprojects
            },
        }
        sources: MutableMapping[str, tuple[str, str, str]] = {}
        for package in TestsFlextInfraUtilitiesToml.toml_tables_at(lock, "package"):
            source = TestsFlextInfraUtilitiesToml.toml_mapping(package.get("source"))
            locator = source.get("git")
            if isinstance(locator, str):
                parts = urlsplit(locator)
                url = f"{parts.scheme}://{parts.netloc}{parts.path}"
                (rev,) = parse_qs(parts.query)["rev"]
                sources[url] = (url, unquote(rev), parts.fragment)
                continue
            local = source.get("editable", source.get("directory"))
            if isinstance(local, str):
                directory = (context.lock_path.parent / local).resolve()
                repository = repositories[directory]
                tm.that(repository.distribution, eq=package.get("name"))
                head = tm.ok(
                    u.Cli.run(
                        [c.Infra.GIT, "rev-parse", c.Infra.GIT_HEAD],
                        m.Cli.RunRequest(cwd=directory),
                    ).map(lambda _out: _out.stdout.strip()),
                ).strip()
                sources[repository.url] = (
                    repository.url,
                    tm.ok(
                        u.Infra.flext_integration_line(
                            codegen=tm.ok(u.Infra.load_codegen_inputs(directory)).spec,
                            repository_root=directory,
                        ),
                    ).branch,
                    head,
                )
        infra = TestsFlextInfraUtilitiesProjectFixture.repository_ref(
            config.Infra.codegen.infra_repository.distribution,
        ).url
        head = tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "rev-parse", c.Infra.GIT_HEAD],
                m.Cli.RunRequest(cwd=project_root),
            ).map(lambda _out: _out.stdout.strip()),
        ).strip()
        sources[infra] = (
            infra,
            TestsFlextInfraUtilitiesProjectFixture.provider_branch(),
            head,
        )
        return tuple(sources.values())

    @classmethod
    def locked_dependency_project(
        cls,
        project_root: Path,
        storage: Path,
        requirement: str,
    ) -> Path:
        """Materialize one locked Git dependency from provisioned local objects.

        Election and authentication propagate ``ValueError`` for a missing or
        ambiguous Git source, unsupported selectors or a mismatched identity.

        Returns:
            The real source project consumed by the existing wheel builder.

        """
        name = tm.not_none(u.Infra.dep_name(requirement))
        source = cls._locked_dependency_source(project_root, requirement)
        owner = storage / "dependency-sources" / name
        destination = owner / hashlib.sha256("\0".join(source).encode()).hexdigest()
        owner.mkdir(parents=True, exist_ok=True)
        with u.Cli.file_changes_lock(owner.with_suffix(".lock")):
            if destination.is_dir():
                identity = tm.ok(
                    u.Infra.git_identity(
                        m.Infra.GitRepoRequest(repo_root=destination),
                    )
                )
                cls._authenticate_dependency_project(
                    destination, name, source, identity
                )
            else:
                cls._materialize_dependency_project(
                    project_root, destination, name, source
                )
        return destination

    @classmethod
    def _locked_dependency_source(
        cls,
        project_root: Path,
        requirement: str,
    ) -> tuple[str, str, str]:
        """Elect one dependency from the current native resolution context.

        Returns:
            The declared URL, ref and exact commit selected by the lock.

        Raises:
            ValueError: If the dependency has no unique locked Git owner.

        """
        name = tm.not_none(u.Infra.dep_name(requirement))
        context = tm.ok(FlextInfraWorkspaceDetector.resolution_context(project_root))
        document = tm.ok(u.Cli.toml_read_json(context.lock_path))
        locked = m.Infra.LockedEnvironment.model_validate_json(json.dumps(document))
        packages = tuple(
            package
            for package in locked.package
            if u.Infra.distribution_identity(package.name) == name
        )
        if len(packages) != 1 or packages[0].source.git is None:
            msg = (
                "Fixture dependency has no unique locked Git source owner: "
                f"{requirement}"
            )
            raise ValueError(msg)
        return cls._fixture_git_source(packages[0], requirement)

    @staticmethod
    def _fixture_git_source(
        package: p.Infra.LockedPackage,
        requirement: str,
    ) -> tuple[str, str, str]:
        """Retain the lock's Git source and reject unsupported source selectors.

        The existing mirror contract carries URL, ref and commit; subdirectory
        and multiple-ref selectors cannot be silently reduced to that contract.

        Returns:
            The source tuple consumed by the existing mirror and checkout owners.

        Raises:
            ValueError: If selectors are unsupported or the declared source differs.

        """
        source = tm.not_none(package.source.git)
        parts = urlsplit(source)
        selectors = parse_qs(parts.query, keep_blank_values=True)
        if (
            set(selectors) != {"rev"}
            or len(selectors["rev"]) != 1
            or not selectors["rev"][0]
            or not parts.fragment
        ):
            msg = f"Unsupported locked fixture Git source selectors: {source}"
            raise ValueError(msg)
        url = f"{parts.scheme}://{parts.netloc}{parts.path}"
        rev = selectors["rev"][0]
        sha = parts.fragment
        declared = tm.ok(u.Infra.declared_git_source(requirement))
        resolved = tm.ok(
            u.Infra.declared_git_source(f"{package.name} @ git+{url}@{rev}")
        )
        if declared != ("", "") and declared not in {
            resolved,
            (resolved[0], sha),
        }:
            msg = (
                f"Fixture dependency differs from its locked Git source: {requirement}"
            )
            raise ValueError(msg)
        return url, rev, sha

    @classmethod
    def _materialize_dependency_project(
        cls,
        project_root: Path,
        destination: Path,
        name: str,
        source: tuple[str, str, str],
    ) -> None:
        """Publish an authenticated source tree from provisioned local Git objects."""
        with TemporaryDirectory(
            dir=destination.parent,
            prefix=".staging-",
        ) as temporary:
            staging = Path(temporary)
            mirrors = staging / "mirrors"
            cls.build_git_mirrors(project_root, mirrors, (source,))
            project = staging / "project"
            environment = cls.hermetic_git_environment(mirrors)
            identity = cls._checkout_provider(
                source,
                project,
                m.Cli.ProcessOptions(
                    env=environment,
                    remove_env_keys=tuple(
                        key
                        for key in c.Tests.GIT_LOCAL_ENV_KEYS
                        if key not in environment
                    ),
                ),
            )
            cls._authenticate_dependency_project(project, name, source, identity)
            project.rename(destination)

    @classmethod
    def _authenticate_dependency_project(
        cls,
        project: Path,
        name: str,
        source: tuple[str, str, str],
        identity: p.Infra.GitIdentityReport,
    ) -> None:
        """Authenticate a fresh or reused tree against its elected locked source.

        Raises:
            ValueError: If native Git identity, source state or distribution differs.

        """
        cls._authenticate_provider(project, source, identity)
        metadata = tm.ok(u.Infra.read_project_metadata_result(project))
        if u.Infra.distribution_identity(metadata.project.name) != name:
            msg = f"Locked fixture source does not own {name}: {project}"
            raise ValueError(msg)

    @staticmethod
    def _authenticate_provider(
        project: Path,
        source: tuple[str, str, str],
        identity: p.Infra.GitIdentityReport,
    ) -> None:
        """Bind the existing native identity observation to the elected source.

        Raises:
            ValueError: If the checkout's root, commit, origin or source state differs.

        """
        if (
            project.is_symlink()
            or identity.repo_root != project.resolve()
            or identity.head_oid != source[2]
            or identity.origin_remote != source[0]
            or identity.dirty
        ):
            msg = f"Fixture source differs from its locked checkout: {project}"
            raise ValueError(msg)

    @staticmethod
    def _commit_origins(
        databases: Sequence[Path],
        commits: Sequence[str],
    ) -> Mapping[str, Path]:
        """Map each commit to the first local Git database that holds it.

        One batched object query per database replaces one process per
        commit and database; a directory that is no Git database answers
        nothing.

        Returns:
            The holding database of every commit found locally.

        """
        origins: t.MutableMappingKV[str, Path] = {}
        for database in databases:
            pending = tuple(sha for sha in commits if sha not in origins)
            if not pending:
                break
            probe = tm.ok(
                u.Cli.run(
                    [c.Infra.GIT, "cat-file", "--batch-check"],
                    m.Cli.RunRequest.model_validate({
                        **dict(
                            m.Cli.ProcessOptions(
                                input_data="".join(
                                    f"{sha}^{{commit}}\n" for sha in pending
                                ),
                            )
                        ),
                        "cwd": database,
                        "check": False,
                    }),
                ),
            )
            if not u.Cli.process_succeeded(probe.outcome):
                continue
            for line in probe.stdout.splitlines():
                oid, _, kind = line.partition(" ")
                if kind.startswith("commit ") and oid in pending:
                    origins.setdefault(oid, database)
        return origins

    @staticmethod
    def build_git_mirrors(
        project_root: Path,
        mirrors: Path,
        sources: Sequence[tuple[str, str, str]],
    ) -> Sequence[str]:
        """Mirror each locked source's exact commit under its host and path.

        ``sources`` is the caller's ``locked_git_sources`` result, read once:
        every caller already holds it to key or verify its mirrors.

        Objects come from this checkout or from the Git databases ``make setup``
        and ``make upg`` fetched into the native uv cache selected by the
        activated environment. Query uv itself so the fixture follows the same
        cache configuration as provisioning. No source is fetched from its remote;
        a commit found nowhere locally fails loudly: ``make setup`` provisions it.
        Each mirror borrows the origin database through ``objects/info/alternates``
        and pins only the branch ref: full history at zero copy cost (git
        refuses to update shallow roots, so a shallow mirror cannot serve a
        client whose uv cache lacks the history).

        Returns:
            The resulting ``Sequence[str]``.

        Raises:
            FileNotFoundError: If locked Git source is not held locally.

        """
        cache = Path(
            tm.ok(
                u.Cli.run(
                    [c.Infra.UV, "cache", "dir"], m.Cli.RunRequest(cwd=project_root)
                ).map(lambda _out: _out.stdout.strip()),
            ).strip(),
        )
        context = tm.ok(FlextInfraWorkspaceDetector.resolution_context(project_root))
        workspace = tm.ok(
            FlextInfraWorkspaceDetector.load_workspace_spec(context.runtime_root),
        )
        origins = TestsFlextInfraUtilitiesHermeticGit._commit_origins(
            (
                project_root,
                context.runtime_root,
                *(
                    context.runtime_root / member.path
                    for member in workspace.subprojects
                ),
                *sorted(cache.glob("git-v*/db/*")),
            ),
            tuple(sha for _, _, sha in sources),
        )
        mirrored: list[str] = []
        for url, rev, sha in sources:
            origin = origins.get(sha)
            if origin is None:
                msg = f"locked Git source is not held locally: {url}@{sha}"
                raise FileNotFoundError(msg)
            parts = urlsplit(url)
            mirror = mirrors / parts.netloc / parts.path.lstrip("/")
            tm.ok(
                u.Cli.run(
                    [
                        c.Infra.GIT,
                        "init",
                        "--quiet",
                        "--bare",
                        str(mirror),
                    ],
                    m.Cli.RunRequest(),
                ).map(lambda _out: True),
            )
            common = tm.ok(
                u.Cli.run(
                    [
                        c.Infra.GIT,
                        "rev-parse",
                        "--path-format=absolute",
                        "--git-common-dir",
                    ],
                    m.Cli.RunRequest(cwd=origin),
                ).map(lambda _out: _out.stdout.strip()),
            ).strip()
            tm.ok(
                u.Cli.atomic_write_text_file(
                    mirror / "objects" / "info" / "alternates",
                    f"{Path(common) / 'objects'}\n",
                ),
            )
            tm.ok(
                u.Cli.run(
                    [c.Infra.GIT, "update-ref", f"refs/heads/{rev}", sha],
                    m.Cli.RunRequest(cwd=mirror),
                ).map(lambda _out: True),
            )
            mirrored.append(f"{url}@{rev}#{sha}")
        return tuple(mirrored)

    @staticmethod
    def hermetic_git_environment(mirrors: Path) -> Mapping[str, str]:
        """Route every mirrored host to its mirror and refuse any other transport.

        Git may speak only the ``file`` protocol, uv makes no network request
        and skips its GitHub API shortcut, so a fixture that still reaches a
        remote fails instead of passing on a live network. Global, system and
        inherited command configuration cannot add competing URL rewrites:
        the numbered configuration consists only of these declared mirrors.

        Returns:
            The resulting ``Mapping[str, str]``.

        """
        hosts = sorted(path.name for path in mirrors.iterdir() if path.is_dir())
        environment = {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_CONFIG_NOSYSTEM": c.ParserBooleanToken.ONE,
            "GIT_CONFIG_PARAMETERS": "",
            "GIT_CONFIG_COUNT": str(len(hosts)),
            "GIT_ALLOW_PROTOCOL": "file",
            "UV_OFFLINE": c.ParserBooleanToken.ONE,
            "UV_NO_GITHUB_FAST_PATH": c.ParserBooleanToken.ONE,
        }
        for index, host in enumerate(hosts):
            environment[f"GIT_CONFIG_KEY_{index}"] = (
                f"url.{(mirrors / host).as_uri()}/.insteadOf"
            )
            environment[f"GIT_CONFIG_VALUE_{index}"] = f"https://{host}/"
        return environment

    @staticmethod
    def route_declared_origins(
        environment: Mapping[str, str],
        origins: Mapping[str, Path],
    ) -> Mapping[str, str]:
        """Serve each declared repository identity from its local bare origin.

        Git applies the longest matching ``insteadOf`` prefix, so an exact
        declared URL routes to its bare origin while every other identity on
        the same host keeps the mirror route. A fixture's forge is then the
        origin it publishes to, and live remote queries read that origin.

        Returns:
            The hermetic environment extended with one route per origin.

        """
        start = int(environment["GIT_CONFIG_COUNT"])
        routed = dict(environment)
        for index, (declared, bare) in enumerate(sorted(origins.items()), start):
            routed[f"GIT_CONFIG_KEY_{index}"] = f"url.{bare.as_uri()}.insteadOf"
            routed[f"GIT_CONFIG_VALUE_{index}"] = declared
        routed["GIT_CONFIG_COUNT"] = str(start + len(origins))
        return routed


__all__: list[str] = ["TestsFlextInfraUtilitiesHermeticGit"]
