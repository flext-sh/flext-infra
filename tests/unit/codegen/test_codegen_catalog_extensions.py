"""Repository-local codegen extension contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from flext_infra.codegen import FlextInfraCodegenConform
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenCatalogExtensions:
    """Prove generic extensions without a repository registry or second manifest."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_scaffold_source_resolves_before_the_project_exists(
        tmp_path: Path,
    ) -> None:
        """An explicit source supplies provenance without guessing from the consumer."""
        root = tmp_path / "unborn"
        line = tm.ok(
            u.Infra.flext_integration_line(
                codegen=config.Infra.codegen,
                repository_root=root,
                bootstrap_source=m.Infra.CodegenBootstrapSource(
                    url=u.Tests.repository_ref(config.Infra.name).url,
                    ref=u.Tests.provider_branch(),
                ),
            ),
        )
        tm.that(line.base_url, eq=u.Tests.provider().base_url)
        tm.that(line.branch, eq=u.Tests.provider_branch())
        tm.fail(root.exists())

    @staticmethod
    def _repository(
        name: str,
        *,
        path: str,
        role: c.Infra.MakeProfile,
    ) -> p.Infra.RepositoryRef:
        reference = u.Tests.repository_ref(name, path=Path(path), role=role)
        is_standalone = role is c.Infra.MakeProfile.STANDALONE
        return reference.model_copy(
            update={"package": is_standalone, "editable": is_standalone},
        )

    @staticmethod
    def _member_remote(
        tmp_path: Path,
        member: p.Infra.RepositoryRef,
    ) -> tuple[Path, str]:
        """Publish one governed member source as a bare provider remote.

        Returns:
            The bare repository path and its published head revision.

        """
        member_source = tmp_path / "member-source"
        u.Tests.WorktreeFixture.initialize_governed_project(
            member_source,
            member.distribution,
            beads=u.Tests.BeadsIdentity(
                workspace=member.name,
                database=member.name,
                issue_prefix=member.name,
            ),
        )
        member_head = tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "rev-parse", "HEAD"], m.Cli.RunRequest(cwd=member_source)
            ).map(lambda output: output.stdout.strip()),
        )
        bare_repo = tmp_path / f"{member.name}.git"
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "clone",
                    "--bare",
                    member_source.as_posix(),
                    bare_repo.as_posix(),
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "--git-dir",
                    bare_repo.as_posix(),
                    "update-ref",
                    f"refs/heads/{u.Tests.provider_branch()}",
                    member_head,
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )
        return bare_repo, member_head

    @staticmethod
    def _attach_member_submodule(
        repository_root: Path, member: p.Infra.RepositoryRef, remote: tuple[Path, str]
    ) -> Path:
        """Attach the governed member submodule and publish its remote ref.

        Returns:
            The member checkout directory.

        """
        bare_repo, member_head = remote
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "-c",
                    "protocol.file.allow=always",
                    "submodule",
                    "add",
                    "-b",
                    u.Tests.provider_branch(),
                    bare_repo.as_posix(),
                    member.name,
                ],
                m.Cli.RunRequest(cwd=repository_root),
            ).map(lambda _: True),
        )
        member_checkout = repository_root / member.name
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "remote", "set-url", "origin", member.url],
                m.Cli.RunRequest(cwd=member_checkout),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "config",
                    "remote.origin.skipDefaultUpdate",
                    c.ParserBooleanToken.TRUE,
                ],
                m.Cli.RunRequest(cwd=member_checkout),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "update-ref",
                    f"refs/remotes/origin/{u.Tests.provider_branch()}",
                    member_head,
                ],
                m.Cli.RunRequest(cwd=member_checkout),
            ).map(lambda _: True),
        )
        return member_checkout

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_infra_repository_identity_is_detected_from_the_checkout(
        tmp_path: Path,
    ) -> None:
        """The infra URL is detected from the checkout's own dependency line."""
        codegen = config.Infra.codegen
        source = codegen.infra_repository
        provider = u.Tests.provider()
        root = tmp_path / "infra-checkout"
        root.mkdir()
        (root / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "acme-platform"\nversion = "0.1.0"\n'
            "dependencies = []\n"
            "[dependency-groups]\n"
            f'codegen = ["flext-infra @ git+{provider.base_url}/flext-infra.git@'
            f'{u.Tests.provider_branch()}"]\n',
            encoding="utf-8",
        )

        resolved = tm.ok(
            u.Infra.configured_repository_ref(codegen=codegen, repository_root=root),
        )

        tm.that(resolved.distribution, eq=source.distribution)
        tm.that(resolved.provider, eq=source.provider)
        tm.that(resolved.url, eq=f"{provider.base_url}/{source.distribution}.git")
        tm.that(source.internal_distribution_prefix, eq="flext-")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_flext_line_follows_the_declared_infra_source_not_the_consumer(
        tmp_path: Path,
    ) -> None:
        """Every internal floor renders from the infra dependency's own source."""
        codegen = config.Infra.codegen
        provider = u.Tests.provider()
        branch = u.Tests.provider_branch()
        root = tmp_path / "other-org-consumer"
        root.mkdir()
        (root / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "acme-platform"\nversion = "0.1.0"\n'
            f'dependencies = ["flext-core @ git+{provider.base_url}/flext-core.git@'
            f'{branch}"]\n'
            "[dependency-groups]\n"
            f'codegen = ["flext-infra @ git+{provider.base_url}/flext-infra.git@'
            f'{branch}"]\n',
            encoding="utf-8",
        )
        line = tm.ok(
            u.Infra.flext_integration_line(codegen=codegen, repository_root=root),
        )
        tm.that(line.provider, eq=codegen.infra_repository.provider)
        tm.that(line.branch, eq=branch)
        tm.that(line.base_url, eq=provider.base_url)
        tm.that(line.organization, eq=provider.organization)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "group", ["dev", "codegen", "DeV", "CODEGEN"]
    )
    def test_flext_line_ignores_only_generated_group_occurrences(
        tmp_path: Path,
        group: str,
    ) -> None:
        """Stale member projections cannot compete with the authored family line."""
        provider = u.Tests.provider()
        branch = u.Tests.provider_branch()
        distribution = config.Infra.codegen.infra_repository.distribution
        requirement = f"{distribution} @ git+{provider.base_url}/{distribution}.git"
        stale = f"{requirement}@retired-member-line"
        source = (
            '[project]\nname = "consumer"\nversion = "0.1.0"\n'
            f'dependencies = ["{requirement}@{branch}"]\n'
            "[dependency-groups]\n"
            f"{group} = [\n"
            f'    "{stale}", # flext: derived member environment\n'
            '    {include-group = "authored"},\n'
            "]\n"
            f'authored = ["{requirement}@{branch}"]\n'
        )
        path = tmp_path / c.PYPROJECT_FILENAME
        path.write_text(source, encoding=c.DEFAULT_ENCODING)

        line = tm.ok(
            u.Infra.flext_integration_line(
                codegen=config.Infra.codegen,
                repository_root=tmp_path,
            ),
        )

        tm.that((line.base_url, line.branch), eq=(provider.base_url, branch))
        admitted = tm.ok(u.Infra.declared_dependency_payload(path))
        tm.that(
            admitted[c.Infra.DEPENDENCY_GROUPS],
            eq={
                group: [{"include-group": "authored"}],
                "authored": [f"{requirement}@{branch}"],
            },
        )
        tm.that(
            admitted[c.Infra.PROJECT],
            eq={
                "name": "consumer",
                "version": "0.1.0",
                "dependencies": [f"{requirement}@{branch}"],
            },
        )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("source_only", "policy"),
        [
            (False, ""),
            (True, ""),
            (True, "[tool.uv]\nexclude-newer = 2026-01-01T00:00:00Z\n"),
        ],
        ids=("complete", "source", "source-temporal"),
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "groups",
        ["", "[dependency-groups]\n", '[dependency-groups]\nqa = ["authored>=1"]\n'],
    )
    def test_dependency_admission_preserves_absent_native_groups(
        tmp_path: Path,
        groups: str,
        policy: str,
        *,
        source_only: bool,
    ) -> None:
        """Source scoping retains absence and the complete default read contract."""
        source = '[project]\nname = "consumer"\nversion = "0.1.0"\n' + groups + policy
        path = tmp_path / c.PYPROJECT_FILENAME
        path.write_text(source, encoding=c.DEFAULT_ENCODING)

        tm.that(
            tm.ok(u.Infra.declared_dependency_payload(path, source_only=source_only)),
            eq=tm.not_none(
                u.Cli.toml_mapping_from_text(groups if source_only else source)
            ),
        )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("group", "comment"),
        [
            ("dev", ""),
            ("codegen", ""),
            ("dev", "# note # flext: derived member environment"),
            ("codegen", "# note # flext: derived member environment"),
            ("qa", "# flext: derived member environment"),
        ],
    )
    def test_flext_line_retains_authored_conflicts_beside_generated_occurrences(
        tmp_path: Path,
        group: str,
        comment: str,
    ) -> None:
        """Ownership is per native occurrence, not per value or comment substring."""
        provider = u.Tests.provider()
        branch = u.Tests.provider_branch()
        distribution = config.Infra.codegen.infra_repository.distribution
        requirement = f"{distribution} @ git+{provider.base_url}/{distribution}.git"
        stale = f"{requirement}@retired-member-line"
        source = (
            '[project]\nname = "consumer"\nversion = "0.1.0"\n'
            f'dependencies = ["{requirement}@{branch}"]\n'
            "[dependency-groups]\n"
            f"{group} = [\n"
            f'    # "{stale}", # flext: derived member environment\n'
            f'    "{stale}", # flext: derived member environment\n'
            f'    "{stale}", {comment}\n'
            "]\n"
        )
        path = tmp_path / c.PYPROJECT_FILENAME
        path.write_text(source, encoding=c.DEFAULT_ENCODING)

        tm.fail(
            u.Infra.flext_integration_line(
                codegen=config.Infra.codegen,
                repository_root=tmp_path,
            ),
            has="conflicting flext-* line sources",
        )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "infra_first", [False, True]
    )
    def test_infra_authority_preserves_distinct_distribution_refs(
        tmp_path: Path,
        *,
        infra_first: bool,
    ) -> None:
        """Exact Infra provenance is independent of another distribution's order/ref."""
        provider = u.Tests.provider()
        branch = u.Tests.provider_branch()
        distribution = config.Infra.codegen.infra_repository.distribution
        requirements = [
            f"flext-core @ git+{provider.base_url}/flext-core.git@other-line",
            f"{distribution} @ git+{provider.base_url}/{distribution}.git@{branch}",
        ]
        if infra_first:
            requirements.reverse()
        source = (
            '[project]\nname = "consumer"\nversion = "0.1.0"\n'
            f"dependencies = {requirements!r}\n"
        )
        path = tmp_path / c.PYPROJECT_FILENAME
        path.write_text(source, encoding=c.DEFAULT_ENCODING)

        line = tm.ok(
            u.Infra.flext_integration_line(
                codegen=config.Infra.codegen,
                repository_root=tmp_path,
            ),
        )
        tm.that((line.base_url, line.branch), eq=(provider.base_url, branch))
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("requirements", "error"),
        [
            (
                ["flext-core @ git+https://github.com/flext-sh/flext-core.git@core"],
                "is undeclared by this checkout",
            ),
            (
                [
                    (
                        "flext-infra @ git+https://github.com/flext-sh/"
                        'flext-infra.git@one ; python_version < "3.14"'
                    ),
                    (
                        "flext-infra @ git+https://github.com/flext-sh/"
                        'flext-infra.git@two ; python_version >= "3.14"'
                    ),
                ],
                "ambiguous flext-infra authority",
            ),
            (
                [
                    "flext-core @ git+https://other.example.org/team/flext-core.git@core",
                    "flext-infra @ git+https://github.com/flext-sh/flext-infra.git@infra",
                ],
                "conflicting flext-* line sources",
            ),
            (
                ["flext-infra @ git+https://github.com/flext-sh/flext-core.git@infra"],
                "must be the flext-infra repository",
            ),
        ],
    )
    def test_infra_authority_rejects_missing_ambiguous_or_invalid_source(
        tmp_path: Path,
        requirements: list[str],
        error: str,
    ) -> None:
        """No other distribution, marker variant or provider elects Infra authority."""
        path = tmp_path / c.PYPROJECT_FILENAME
        source = (
            '[project]\nname = "consumer"\nversion = "0.1.0"\n'
            f"dependencies = {requirements!r}\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        tm.fail(
            u.Infra.flext_integration_line(
                codegen=config.Infra.codegen,
                repository_root=tmp_path,
            ),
            has=error,
        )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_flext_line_fails_loud_on_conflicting_infra_sources(
        tmp_path: Path,
    ) -> None:
        """Family members declared from two lines in one document are a defect."""
        codegen = config.Infra.codegen
        provider = u.Tests.provider()
        branch = u.Tests.provider_branch()
        root = tmp_path / "split-consumer"
        root.mkdir()
        (root / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "acme-platform"\nversion = "0.1.0"\n'
            f'dependencies = ["flext-infra @ git+{provider.base_url}/flext-infra.git@'
            f'{branch}"]\n'
            "[dependency-groups]\n"
            'codegen = ["flext-infra @ git+https://github.com/other-org/'
            'flext-infra.git@dev"]\n',
            encoding="utf-8",
        )
        result = u.Infra.flext_integration_line(codegen=codegen, repository_root=root)
        tm.ok(result.failure)
        tm.that(result.error, has="conflicting flext-* line sources")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "section",
        [
            None,
            *next(
                item
                for item in config.Infra.codegen.managed_file_specs
                if item.path.as_posix() == c.PYPROJECT_FILENAME
            ).conflict_sections,
        ],
    )
    def test_infra_identity_respects_managed_conflict_ownership(
        tmp_path: Path,
        section: str | None,
    ) -> None:
        """Identity planning recovers managed bytes without touching the file."""
        codegen = config.Infra.codegen
        source = codegen.infra_repository
        provider = u.Tests.provider()
        branch = u.Tests.provider_branch()
        root = tmp_path / "consumer"
        root.mkdir()
        declaration = (
            '[project]\nname = "acme-platform"\nversion = "0.1.0"\n'
            f'dependencies = ["{source.distribution} @ git+{provider.base_url}/'
            f'{source.distribution}.git@{branch}"]\n'
        )
        conflict = (
            "<<<<<<< HEAD\nprobe = 'current'\n"
            "=======\nprobe = 'incoming'\n>>>>>>> incoming\n"
        )
        content = (
            declaration + f"[{section}.identity_probe]\n" + conflict
            if section is not None
            else conflict + declaration
        )
        path = root / c.PYPROJECT_FILENAME
        path.write_text(content, encoding=c.DEFAULT_ENCODING)

        result = u.Infra.flext_integration_line(codegen=codegen, repository_root=root)

        if section is not None:
            line = tm.ok(result)
            tm.that(line.branch, eq=branch)
            tm.that(line.base_url, eq=provider.base_url)
        else:
            tm.ok(result.failure)
            tm.that(result.error, has="outside owner-declared TOML sections")
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=content)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "exclude_newer",
        [None, "2026-01-01T00:00:00Z"],
        ids=("empty", "managed-member-temporal"),
    )
    def test_infra_repository_identity_fails_loud_when_undeclared(
        self,
        tmp_path: Path,
        exclude_newer: str | None,
    ) -> None:
        """A checkout that declares the infra distribution nowhere fails loudly."""
        codegen = config.Infra.codegen
        root = tmp_path / "undeclared-checkout"
        root.mkdir()
        u.Tests.initialize_git_repo(root)
        (root / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "acme-platform"\nversion = "0.1.0"\ndependencies = []\n',
            encoding="utf-8",
        )

        if exclude_newer is not None:
            member = self._repository(
                "acme-charts",
                path="acme-charts",
                role=c.Infra.MakeProfile.STANDALONE,
            )
            remote = self._member_remote(tmp_path, member)
            member_root = self._attach_member_submodule(root, member, remote)
            (member_root / c.PYPROJECT_FILENAME).write_text(
                f'[project]\nname = "{member.distribution}"\nversion = "0.1.0"\n'
                f"[tool.uv]\nexclude-newer = {exclude_newer}\n",
                encoding=c.DEFAULT_ENCODING,
            )

        result = u.Infra.configured_repository_ref(
            codegen=codegen,
            repository_root=root,
        )

        tm.ok(result.failure)
        tm.that(result.error, has="is undeclared by this checkout")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bootstrap_recovers_exactly_the_locked_mise_release(
        tmp_path: Path,
    ) -> None:
        """The bootstrap recovers only the mise.lock pin and proves its receipt.

        The native bootstrap installs the declared selector in locked mode,
        reads its active pin, and verifies the resolved reader's version.
        """
        makefile = u.Tests.scaffold_text(
            tmp_path / "fixture-project",
            c.Infra.MAKEFILE_FILENAME,
        )
        toolchain = config.Infra.codegen.toolchain
        # Each writer runs behind its admission prefix; the reader needs none.
        bootstrap = '"$(BOOTSTRAP_MISE)" -C "$(PROJECT_ROOT)"'
        tm.that(
            makefile,
            has=[
                (
                    f"MISE_LOCKED=1 $(MISE_ENSURE) {bootstrap} "
                    f'install --yes "{toolchain.mise_selector}"'
                ),
                f'MISE_LOCKED=1 {bootstrap} tool "{toolchain.mise_selector}" --active',
                (
                    f"MISE_LOCKED=1 $(MISE_INSTALL_WRITE) {bootstrap} "
                    f'install --force --yes "{toolchain.mise_selector}"'
                ),
                'MISE_LOCKFILE=0 "$$mise_reader" --version',
                "does not report the locked %s after the locked reinstall",
            ],
            lacks=["latest_release_url", "--retry", "mise_install_path="],
        )
        mise_toml = u.Tests.scaffold_text(
            tmp_path / "fixture-project",
            c.Infra.MISE_TOML_FILENAME,
        )
        tools = u.Tests.toml_mapping(u.Tests.toml_payload(mise_toml)["tools"])
        tm.that(tools[toolchain.mise_selector], eq=toolchain.mise_version)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_setup_provisions_only_and_check_owns_conformance(
        tmp_path: Path,
    ) -> None:
        """``make setup`` provisions tooling; ``make check`` owns conformance."""
        plan = u.Tests.scaffold_plan(
            tmp_path / "fixture-project", what=c.Infra.CodegenConformSurface.MAKEFILE
        )
        content = tm.not_none(u.Tests.planned_text(plan, c.Infra.MAKEFILE_FILENAME))
        tm.that(content, lacks="_builtin_setup_conform")
        before, setup_target, setup_env = content.partition("_setup_lifecycle:")
        tm.that(setup_target, empty=False)
        tm.that(before, has="_setup_native_prepare:")
        tm.that(
            setup_env.split("\n\n", 1)[0], lacks=["codegen conform", "codegen generate"]
        )
        toolchain = config.Infra.codegen.toolchain
        mise = tm.not_none(u.Tests.planned_text(plan, c.Infra.MISE_TOML_FILENAME))
        payload = u.Tests.toml_payload(mise)
        tools = u.Tests.toml_mapping(payload["tools"])
        tm.that(tools["python"], eq=toolchain.python_version)
        direnv = next(entry for entry in toolchain.tools if entry.name == "direnv")
        direnv_tool = u.Tests.toml_mapping(tools[toolchain.tool_keys[direnv.name]])
        tm.that(
            direnv_tool["version"],
            eq=toolchain.tool_versions[direnv.name],
        )
        tm.that(direnv_tool["bin"], eq=direnv.bin)
        # operator-ruling-2026-10-10-make-system-go-per-project: make is
        # system-owned and go is a per-project addition, never a fleet tool.
        tm.that(tools, lacks=["make", "go"])
        mise_settings = u.Tests.toml_mapping(payload["settings"])
        tm.that(mise_settings, lacks="credential_command")
        tm.that(
            mise_settings["minimum_release_age"],
            eq=f"{toolchain.dependency_cooldown_days}d",
        )
        # S1 (operator law 2026-09-14): gen has one always-apply recipe; the
        # CHECK_ONLY-selected check/apply pair no longer exists.
        tm.that(content, lacks="_builtin_gen_check:")
        tm.that(content, lacks="_builtin_gen_apply:")
        tm.that(content, has="_builtin_gen_all:")
        # The gh configuration is the operator's: auth diagnostics may read it,
        # the Makefile never assigns or exports it.
        tm.that(
            content,
            lacks=["export GH_CONFIG_DIR", "GH_CONFIG_DIR :=", "GH_CONFIG_DIR ="],
        )
        tm.that(content, lacks="self-update")
        tm.that(content, lacks="mise launcher version mismatch")
        verb_names = {verb.name for verb in config.Infra.codegen.make.verbs}
        tm.that(verb_names, has=["setup", "check"])

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_codegen_composes_project_mise_tools_through_toml(
        tmp_path: Path,
    ) -> None:
        """The codegen artifact boundary consumes the project YAML overlay."""
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        (config_dir / "tooling.yaml").write_text(
            "ManagedArtifacts:\n  Mise:\n    tools:\n"
            "      node:\n        version: '26'\n",
            encoding="utf-8",
        )
        # The composer reads the committed catalog: the overlay must be in HEAD.
        u.Tests.initialize_git_repo(tmp_path)

        result = FlextInfraCodegenConform.Generate.compose_project_artifact(
            tmp_path,
            c.Infra.MISE_TOML_FILENAME,
            '[tools]\npython = "3.13"\n',
        )

        rendered = u.Tests.toml_payload(tm.ok(result))
        tm.that(rendered["tools"], eq={"python": "3.13", "node": "26"})

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_local_manifest_conforms_without_global_repository_rows(
        self,
        tmp_path: Path,
    ) -> None:
        """Local topology renders Makefiles without a global repository registry."""
        root = self._repository(
            "acme-platform",
            path=".",
            role=c.Infra.MakeProfile.WORKSPACE,
        )
        member = self._repository(
            "acme-charts",
            path="acme-charts",
            role=c.Infra.MakeProfile.STANDALONE,
        )
        workspace = u.Tests.workspace_spec(
            root,
            project=u.Tests.project_spec(root.name),
            subprojects=(member,),
        )
        remote = self._member_remote(tmp_path, member)

        repository_root = tmp_path / "workspace"
        u.Tests.WorktreeFixture.initialize_governed_project(
            repository_root,
            root.distribution,
            beads=u.Tests.BeadsIdentity(
                workspace=root.name,
                database=root.name,
                issue_prefix=root.name,
            ),
        )
        self._attach_member_submodule(repository_root, member, remote)
        gitmodules = u.Tests.WorktreeFixture.write_gitmodules(
            repository_root,
            (member.name,),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "add", c.Infra.GITMODULES, member.name],
                m.Cli.RunRequest(cwd=repository_root),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-q", "-m", "Attach governed member"],
                m.Cli.RunRequest(cwd=repository_root),
            ).map(lambda _: True),
        )
        root_head = tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "rev-parse", "HEAD"],
                m.Cli.RunRequest(cwd=repository_root),
            ).map(lambda output: output.stdout.strip()),
        )
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "update-ref",
                    f"refs/remotes/origin/{u.Tests.provider_branch()}",
                    root_head,
                ],
                m.Cli.RunRequest(cwd=repository_root),
            ).map(lambda _: True),
        )
        declared_gitmodules = gitmodules.read_bytes()
        # Topology rendering must not require the fixture member to be installed
        # for the unrelated Pyproject provenance surface selected by ALL.
        request = u.Tests.conform_request(
            repository_root,
            what=c.Infra.CodegenConformSurface.MAKEFILE,
            scope=c.Infra.CodegenConformScope.ALL,
            mode=c.Infra.CodegenConformMode.CHECK,
        )
        # Planning consumes the detector's authenticated workspace, never a
        # hand-built specification without its observed inputs.
        detected = tm.ok(
            FlextInfraWorkspaceDetector.load_workspace_spec(repository_root)
        )
        result = u.Tests.conform_plan_result(
            repository_root, request, workspace=detected
        )

        plan = tm.ok(result)
        tm.that(
            tuple(item.name for item in plan.repositories),
            eq=(root.name, member.name),
        )
        makefiles = {
            file.path: file
            for file in plan.files
            if file.path.name == c.Infra.MAKEFILE_FILENAME
        }
        tm.that(
            set(makefiles),
            eq={
                (
                    repository_root / repository.path / c.Infra.MAKEFILE_FILENAME
                ).resolve()
                for repository in plan.repositories
            },
        )
        root_makefile = makefiles[repository_root.resolve() / c.Infra.MAKEFILE_FILENAME]
        subproject_rows = tuple(
            tuple(value.split())
            for line in u.Tests.codegen_file_text(root_makefile).splitlines()
            for variable, operator, value in (line.partition(":="),)
            if variable.strip() == "WORKSPACE_SUBPROJECTS" and operator
        )
        tm.that(
            subproject_rows,
            eq=(
                tuple(
                    repository.path.as_posix() for repository in workspace.subprojects
                ),
            ),
        )
        # .gitmodules is externally owned: conform plans no file for it and
        # leaves the declared topology bytes untouched.
        tm.that(tuple(file.path for file in plan.files), lacks=gitmodules.resolve())
        tm.that(gitmodules.read_bytes(), eq=declared_gitmodules)
