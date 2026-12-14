"""Public contract for governed repository-root artifact ownership.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config, infra
from tests import c, m, tm, u
from tests.unit.codegen import conform_support

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraRootArtifactOwnership:
    """Prove codegen config is the sole root-artifact ownership catalog."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_envrc_template_covers_every_repository_profile() -> None:
        """Every generated repository owns the same direnv activation contract."""
        entry = next(
            item
            for item in config.Infra.codegen.templates.entries
            if item.destination == c.Infra.ENVRC_FILENAME
        )

        tm.that(set(entry.profiles), eq=set(c.Infra.MakeProfile))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_governed_artifacts_have_one_explicit_policy() -> None:
        """Test governed artifacts have one explicit policy."""
        configured = config.Infra.codegen.managed_file_specs
        paths = tuple(item.path.as_posix() for item in configured)

        tm.that(len(paths), eq=len(set(paths)))
        github_templates = {
            Path(entry.destination)
            for entry in config.Infra.codegen.templates.entries
            if Path(entry.destination).parts[:1] == (".github",)
        }
        github_managed = {
            item.path: item
            for item in configured
            if item.path.parts[:1] == (".github",)
        }
        tm.that(set(github_managed), eq=github_templates)
        tm.that(github_templates, empty=False)
        for owned in github_managed.values():
            tm.that(owned.policy, eq="full")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_every_packaged_github_template_is_declared() -> None:
        """Keep the packaged GitHub tree and typed render manifest bijective."""
        template_root = (
            Path(__file__).parents[3]
            / "src"
            / "flext_infra"
            / "templates"
            / "project"
            / "base"
        )
        physical = {
            path.relative_to(template_root).as_posix().removesuffix(".j2")
            for path in (template_root / ".github").rglob("*.j2")
            if "_fragments" not in path.relative_to(template_root).parts
        }
        declared = {
            entry.destination
            for entry in config.Infra.codegen.templates.entries
            if Path(entry.destination).parts[:1] == (".github",)
        }

        tm.that(physical, eq=declared)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_github_managed_owner_must_be_full() -> None:
        """Reject weaker policies for every config-declared GitHub artifact.

        Raises:
            TypeError: If a templates payload is not a mapping.

        """
        spec = config.Infra.codegen
        payload = spec.model_dump(exclude_computed_fields=True)
        templates = payload["templates"]
        if not isinstance(templates, dict):
            msg = "templates payload is not a mapping"
            raise TypeError(msg)
        entries = templates["entries"]
        if not isinstance(entries, dict):
            msg = "templates entries payload is not a mapping"
            raise TypeError(msg)
        for destination, entry in entries.items():
            if not isinstance(entry, dict):
                continue
            ownership = entry.get("ownership")
            if not isinstance(ownership, dict):
                continue
            if Path(destination).parts[:1] == (".github",):
                ownership["policy"] = "merge"

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="must be full-managed"
        ):
            type(spec).model_validate(payload)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_conform_uses_one_fixed_point_plan(infra_git_repo: Path) -> None:
        """Test conform uses one fixed point plan."""
        root = infra_git_repo
        project = u.Tests.project_spec("flext-demo")
        u.Tests.write_project_beads_config(root, "flext-demo")
        package_root = root / "src" / "flext_demo"
        tm.ok(u.Cli.ensure_dir(package_root))
        tm.ok(u.Cli.atomic_write_text_file(package_root / "__init__.py", ""))
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / c.PYPROJECT_FILENAME,
                (
                    "[project]\n"
                    'name = "flext-demo"\n'
                    'version = "0.1.0"\n'
                    f'authors = [{{name = "{project.author_name}", '
                    f'email = "{project.author_email}"}}]\n'
                    f'license = "{project.license}"\n'
                    'requires-python = "'
                    f'{config.Infra.codegen.toolchain.python_required_version}"\n'
                    f'dependencies = ["{u.Tests.flext_source(project.upstream)}"]\n'
                    "[project.urls]\n"
                    'Repository = "https://github.com/flext-sh/flext-demo"\n'
                ),
            ),
        )
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.MAKEFILE,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        tm.ok(infra.codegen_conform(request))
        manual = {"custom.mk": b"# manual project extension\n"}
        (root / "custom.mk").write_bytes(manual["custom.mk"])
        destinations = config.Infra.codegen.templates.artifact_closure(
            c.Infra.MAKEFILE_BOOTSTRAP_DESTINATIONS
        )
        configured_policies = {
            root / item.path: item.policy
            for item in config.Infra.codegen.managed_file_specs
            if item.path.as_posix() in destinations
        }
        before = conform_support.TestsFlextInfraConformSupport.project_tree(root)

        plan = tm.ok(u.Tests.conform_plan_result(root, request))
        governed = tuple(file for file in plan.files if file.policy is not None)
        tm.that(
            {file.path: file.policy for file in governed},
            eq=configured_policies,
        )
        result = tm.ok(infra.codegen_conform(request))
        tm.that(result.written_files, eq=())
        after = conform_support.TestsFlextInfraConformSupport.project_tree(root)
        tm.that(after, eq=before)
        for relative, expected in manual.items():
            tm.that((root / relative).read_bytes(), eq=expected)

    class TestsConformPlanNetworkBoundary:
        """The conform plan is a repository-local, offline inventory."""

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_plan_never_fetches_origin(infra_git_repo: Path) -> None:
            """Planning consumes the existing origin ref without network access."""
            root = infra_git_repo
            dist = u.Tests.repository_ref(config.Infra.name).distribution
            u.Tests.write_project_beads_config(root, dist)
            tm.ok(
                u.Cli.atomic_write_text_file(
                    root / c.PYPROJECT_FILENAME,
                    f'[project]\nname = "{dist}"\nversion = "0.12.0.dev0"\n'
                    f'description = "{dist} governed fixture"\n'
                    'requires-python = "'
                    f'{config.Infra.codegen.toolchain.python_required_version}"\n'
                    'authors = [{name = "FLEXT Team", email = "team@flext.dev"}]\n'
                    f'license = "{u.Tests.project_spec(dist).license}"\n'
                    'dependencies = ["flext-core>=0.1.0"]\n',
                ),
            )
            package_init = root / "src" / dist.replace("-", "_") / "__init__.py"
            package_init.parent.mkdir(parents=True, exist_ok=True)
            tm.ok(u.Cli.atomic_write_text_file(package_init, ""))
            tests_init = root / "tests" / "__init__.py"
            tests_init.parent.mkdir(parents=True, exist_ok=True)
            tm.ok(u.Cli.atomic_write_text_file(tests_init, ""))
            for relative_parent in (
                ".beads",
                ".github/ci-template",
                ".github/prompts",
                ".github/scripts",
                ".github/workflows",
                "config",
                "tests/fixtures/ci/docker",
            ):
                root.joinpath(relative_parent).mkdir(parents=True, exist_ok=True)
            u.Tests.commit_git_changes(root, "Seed manifest-less topology")
            # Ownership is resolved from the declared provider URL, so the remote
            # keeps it. What is removed is the local rewrite target the fixture
            # installed: any fetch would then have to leave this machine, and a
            # plan that stays offline never notices.
            (root.parent / "origin.git").rename(root.parent / "origin.git.removed")
            request = m.Infra.CodegenConformRequest(root=root)
            tm.ok(
                u.Tests.conform_plan_result(root, request),
            )
