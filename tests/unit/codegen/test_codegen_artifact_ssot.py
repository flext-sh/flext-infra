"""Artifact projections validated against the typed production SSOT.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from tests import FlextInfraCodegenConform, FlextInfraTestRunner, c, config, m, p, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenArtifactSsot:
    """Property contracts that remain valid for arbitrary configured artifacts."""

    @FlextInfraTestRunner.nodes.fixture(scope="module")
    @staticmethod
    def codegen() -> p.Infra.CodegenConfigSpec:
        """Return the production configuration consumed by every projection.

        Returns:
            The production configuration consumed by every projection.

        """
        return config.Infra.codegen

    @staticmethod
    def _linked_catalog(codegen: p.Infra.CodegenConfigSpec, *, cycle: bool) -> bytes:
        """Link two always available entries into a cycle or a dangling edge.

        Returns:
            The production catalog as JSON text with the two linked entries.

        """
        payload = u.json_dict_adapter().validate_python(
            codegen.templates.model_dump(
                mode="json", by_alias=True, exclude_computed_fields=True
            )
        )
        entries = u.json_dict_adapter().validate_python(payload["entries"])
        first, second = sorted(
            name
            for name, entry in codegen.templates.catalog.items()
            if entry.ownership is not None
            and not entry.requires_release_protocol
            and set(entry.profiles) == set(c.Infra.MakeProfile)
        )[:2]
        first_entry = u.json_dict_adapter().validate_python(entries[first])
        second_entry = u.json_dict_adapter().validate_python(entries[second])
        first_entry["requires_artifacts"] = [second]
        second_entry["requires_artifacts"] = (
            [first] if cycle else [f"{second}.undeclared"]
        )
        entries[first] = first_entry
        entries[second] = second_entry
        payload["entries"] = entries
        return u.json_dict_adapter().dump_json(payload)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_undeclared_artifact_dependency_rejects_the_catalog(
        cls, codegen: p.Infra.CodegenConfigSpec
    ) -> None:
        """A dependency on an undeclared artifact fails while the catalog validates."""
        with FlextInfraTestRunner.nodes.raises(
            c.ValidationError, match="outside the graph:"
        ):
            m.Infra.TemplatesSpec.model_validate_json(
                cls._linked_catalog(codegen, cycle=False)
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("change", "admitted"),
        [("none", True), ("managed", False), ("packageless", False)],
    )
    def test_only_an_equally_available_seed_requires_a_seed(
        codegen: p.Infra.CodegenConfigSpec, change: str, *, admitted: bool
    ) -> None:
        """A seed may require a seed; a managed or packageless artifact may not."""
        catalog = codegen.templates.catalog
        requirer = min(
            name
            for name, entry in catalog.items()
            if entry.requires_package
            and any(
                catalog[required].ownership is None
                for required in entry.requires_artifacts
            )
        )
        payload = u.json_dict_adapter().validate_python(
            codegen.templates.model_dump(
                mode="json", by_alias=True, exclude_computed_fields=True
            )
        )
        entries = u.json_dict_adapter().validate_python(payload["entries"])
        changed = u.json_dict_adapter().validate_python(entries[requirer])
        if change == "managed":
            managed = min(
                name for name, entry in catalog.items() if entry.ownership is not None
            )
            changed["ownership"] = u.json_dict_adapter().validate_python(
                entries[managed]
            )["ownership"]
        elif change == "packageless":
            changed["requires_package"] = False
        entries[requirer] = changed
        payload["entries"] = entries
        document = u.json_dict_adapter().dump_json(payload)
        if admitted:
            linked = m.Infra.TemplatesSpec.model_validate_json(document)
            tm.that(
                set(catalog[requirer].requires_artifacts)
                <= linked.artifact_closure(frozenset({requirer})),
                eq=True,
            )
            return
        with FlextInfraTestRunner.nodes.raises(
            c.ValidationError, match="dependency is not always available"
        ):
            m.Infra.TemplatesSpec.model_validate_json(document)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_plan_without_the_required_seed_is_refused(
        codegen: p.Infra.CodegenConfigSpec, tmp_path: Path
    ) -> None:
        """Every seed that requires a part needs its rendered path in the plan."""
        templates = codegen.templates
        rendered = {
            name: name.replace("{package_name}", "sample") for name in templates.catalog
        }
        requirers = tuple(
            name
            for name, entry in templates.catalog.items()
            if entry.requires_artifacts and rendered[name] != name
        )
        tm.ok(bool(requirers))
        for requirer in requirers:
            closure = templates.artifact_closure(frozenset({requirer}))
            plans = {
                name: m.Infra.CodegenFilePlan(
                    project=tmp_path,
                    path=tmp_path / rendered[name],
                    before=u.Infra.codegen_target_snapshot(
                        tmp_path / rendered[name]
                    ).unwrap(),
                    desired_content=b"",
                    desired_mode=c.Infra.DOCS_ARTIFACT_MODE,
                )
                for name in closure
            }
            tm.ok(
                FlextInfraCodegenConform.Generate.artifact_dependency_plans(
                    codegen, tmp_path, tuple(plans.values()), rendered=rendered
                )
            )
            tm.fail(
                FlextInfraCodegenConform.Generate.artifact_dependency_plans(
                    codegen, tmp_path, (plans[requirer],), rendered=rendered
                ),
                has="unplanned dependencies",
            )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_cyclic_artifact_dependencies_fail_every_graph_query(
        cls, codegen: p.Infra.CodegenConfigSpec
    ) -> None:
        """A cycle fails the first order or closure query that generation runs."""
        catalog = m.Infra.TemplatesSpec.model_validate_json(
            cls._linked_catalog(codegen, cycle=True)
        )
        first = min(catalog.catalog)
        with FlextInfraTestRunner.nodes.raises(
            ValueError, match="cyclic dependency graph:"
        ):
            _ = catalog.artifact_order
        with FlextInfraTestRunner.nodes.raises(
            ValueError, match="cyclic dependency graph:"
        ):
            catalog.artifact_closure(frozenset({first}))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_configuration_load_never_starts_the_graph_engine() -> None:
        """A fresh process validates the whole configuration without NetworkX."""
        loaded = tm.ok(
            u.Cli.run(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    (
                        "import sys\n"
                        "from flext_infra import config\n"
                        "config.Infra.codegen.templates.entries\n"
                        "print('networkx' in sys.modules)"
                    ),
                ],
                m.Cli.RunRequest(),
            ).map(lambda output: output.stdout.strip())
        )
        tm.that(loaded, eq="False")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_artifact_order_puts_every_dependency_first(
        codegen: p.Infra.CodegenConfigSpec,
    ) -> None:
        """Each artifact follows everything it requires, and closures stay closed."""
        templates = codegen.templates
        position = {name: index for index, name in enumerate(templates.artifact_order)}
        tm.that(set(position), eq=set(templates.catalog))
        for name, requirements in templates.artifact_requirements.items():
            tm.ok(
                all(
                    position[dependency] < position[name] for dependency in requirements
                )
            )
            closure = templates.artifact_closure(frozenset({name}))
            tm.ok(set(requirements) <= closure)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_artifact_names_are_unique(codegen: p.Infra.CodegenConfigSpec) -> None:
        """Reject ambiguous projection keys at the typed owner."""
        names = tuple(artifact.name for artifact in codegen.artifacts)
        tm.ok(bool(names))
        tm.that(len(names), eq=len(set(names)))
        tm.ok(all(names))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_template_entries_keep_every_declared_field(
        codegen: p.Infra.CodegenConfigSpec,
    ) -> None:
        """Each derived entry carries its declaration verbatim plus its key."""
        catalog = codegen.templates.catalog
        entries = codegen.templates.entries
        tm.that(len(entries), eq=len(catalog))
        for entry in entries:
            declaration = m.Infra.TemplateDeclarationSpec.model_validate(
                catalog[entry.destination]
            )
            for name in type(declaration).model_fields:
                tm.that(getattr(entry, name), eq=getattr(declaration, name))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_vscode_maps_are_exact_projections(
        codegen: p.Infra.CodegenConfigSpec,
    ) -> None:
        """Derive every expected mapping from the same typed artifact records."""
        expected_files = {
            f"**/{artifact.name}": True
            for artifact in codegen.artifacts
            if artifact.vscode_exclude
        }
        expected_watchers = {
            (
                f"**/{artifact.name}/**" if artifact.is_dir else f"**/{artifact.name}"
            ): True
            for artifact in codegen.artifacts
            if artifact.watch_exclude
        }
        tm.that(dict(codegen.vscode_files_exclude_map), eq=expected_files)
        tm.that(dict(codegen.vscode_search_exclude_map), eq=expected_files)
        tm.that(dict(codegen.vscode_watcher_exclude_map), eq=expected_watchers)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_source_scan_is_exact_projection(
        codegen: p.Infra.CodegenConfigSpec,
    ) -> None:
        """Derive ignored source names from their owner flag only.

        Generated sources are owned Python and stay in native discovery.
        """
        expected = tuple(
            artifact.name
            for artifact in codegen.artifacts
            if artifact.source_scan_ignore
        )
        tm.that(codegen.source_scan_ignored, eq=expected)
        tm.that(len(expected), eq=len(set(expected)))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_ignore_artifacts_are_exact_projection(
        codegen: p.Infra.CodegenConfigSpec,
    ) -> None:
        """Project the configured gitignored artifacts in their declared order."""
        expected = tuple(
            f"{artifact.name}/" if artifact.is_dir else artifact.name
            for artifact in codegen.artifacts
            if artifact.gitignore and not artifact.generated_source
        )
        tm.that(codegen.gitignore_artifact_patterns, eq=expected)
        tm.that(len(expected), eq=len(set(expected)))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "profile",
        [c.Infra.MakeProfile.WORKSPACE, c.Infra.MakeProfile.STANDALONE],
    )
    def test_generated_source_is_tracked_and_analyzed(
        codegen: p.Infra.CodegenConfigSpec,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """One generated_source key keeps a tree tracked and inside analysis.

        The flag owns tracked generation and the package initializer only;
        owned generated Python stays in native discovery and analysis.
        """
        name = "wire_contracts"
        declared = codegen.model_copy(
            update={
                "artifacts": (
                    *codegen.artifacts,
                    m.Infra.CodegenArtifactSpec(name=name, generated_source=True),
                ),
            },
        )
        rendered = tm.ok(
            u.Infra.render_project_gitignore(
                declared,
                profile=profile,
                project_name="fixture-project",
            ),
        )

        tm.that(declared.generated_sources, has=name)
        tm.that(declared.source_scan_ignored, lacks=name)
        tm.that(declared.generated_source_globs, has=f"**/{name}/**")
        tm.that(declared.gitignore_artifact_patterns, lacks=f"{name}/")
        tm.that(
            u.Tests.is_tracked_under(rendered, f"src/fixture/{name}/wire_pb2.py"),
            eq=True,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_generated_source_must_be_a_directory() -> None:
        """A generated source names a package tree, never a single file."""
        with FlextInfraTestRunner.nodes.raises(
            c.ValidationError, match="must be a directory"
        ):
            m.Infra.CodegenArtifactSpec(
                name="wire_pb2.py",
                is_dir=False,
                generated_source=True,
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_ignore_sections_account_for_every_artifact(
        codegen: p.Infra.CodegenConfigSpec,
    ) -> None:
        """Require every derived pattern to be governed or appended."""
        emitted = {
            pattern
            for section in codegen.gitignore_sections
            for pattern in section.patterns
        }
        governed = {
            pattern.lstrip("!")
            for section in codegen.scaffold.gitignore_sections
            for pattern in section.patterns
        }
        unaccounted = tuple(
            pattern
            for pattern in codegen.gitignore_artifact_patterns
            if pattern not in emitted and pattern not in governed
        )
        tm.that(unaccounted, eq=())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "profile",
        [c.Infra.MakeProfile.WORKSPACE, c.Infra.MakeProfile.STANDALONE],
    )
    def test_ignore_tracks_governed_provider_projections(
        codegen: p.Infra.CodegenConfigSpec,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Track portable governance and exclude machine-owned provider settings."""
        rendered = tm.ok(
            u.Infra.render_project_gitignore(
                codegen,
                profile=profile,
                project_name="fixture-project",
            ),
        )
        authored_tree = (
            ".agents/runner-hooks/antigravity-preinvocation.py",
            ".agents/skills/flext-development/SKILL.md",
        )
        copies = (
            ".claude/skills/flext-development/SKILL.md",
            ".cursor/hooks.json",
            ".github/skills/flext-development/SKILL.md",
            ".opencode/skills/flext-development/SKILL.md",
            ".claude/settings.local.json",
            ".codex/hooks.json",
            ".gemini/settings.json",
            ".agents/skills/flext-development/report.json",
        )
        workspace_root = profile is c.Infra.MakeProfile.WORKSPACE
        tracked = (
            ".agents/projection.json",
            ".claude/settings.json",
            *(authored_tree if workspace_root else ()),
        )
        machine_owned = (*copies, *(() if workspace_root else authored_tree))
        tm.that(
            sorted(u.Tests.tracked_under(rendered, (*tracked, *machine_owned))),
            eq=sorted(tracked),
            msg=profile.value,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_makefile_has_one_owner_for_every_declared_profile(
        codegen: p.Infra.CodegenConfigSpec,
    ) -> None:
        """Cover repository profiles through one generic template entry."""
        entries = tuple(
            entry
            for entry in codegen.templates.entries
            if entry.destination == c.Infra.MAKEFILE_FILENAME
        )
        tm.that(entries, len=1)
        declared_profiles = {
            c.Infra.MakeProfile.WORKSPACE,
            c.Infra.MakeProfile.STANDALONE,
        }
        tm.that(set(entries[0].profiles), eq=declared_profiles)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_commit_workflow_provisions_before_primary_validation(
        codegen: p.Infra.CodegenConfigSpec,
    ) -> None:
        """Commit provisions the toolchain before the read-only primary check."""
        pre_commit = tuple(
            step for step in codegen.make.workflow if "pre_commit" in step.contexts
        )
        tm.that(
            tuple(step.verb for step in pre_commit),
            eq=(c.Infra.VERB_SETUP, c.Infra.VERB_CHECK, c.Infra.VERB_TEST),
        )
        tm.that(pre_commit[1].phase, eq=c.Infra.CheckPhase.PRIMARY)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_rendered_vscode_document_consumes_projection_maps(
        tmp_path: Path,
        codegen: p.Infra.CodegenConfigSpec,
    ) -> None:
        """Validate the public renderer output instead of private implementation."""
        project = u.Tests.mk_project(
            tmp_path,
            "artifact-ssot",
            pyproject='[project]\nname = "artifact-ssot"\nversion = "0.1.0"\n',
            with_src=True,
        )
        u.Tests.write_project_beads_config(project, "artifact-ssot")
        u.Tests.initialize_git_repo(
            project,
            origin_url=u.Tests.repository_ref("artifact-ssot").url,
        )
        rendered: str = tm.ok(
            FlextInfraCodegenConform.Generate.render_vscode_settings(project)
        )
        settings = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(rendered)
        )
        tm.that(settings["files.exclude"], eq=dict(codegen.vscode_files_exclude_map))
        tm.that(settings["search.exclude"], eq=dict(codegen.vscode_search_exclude_map))
        tm.that(
            settings["files.watcherExclude"],
            eq=dict(codegen.vscode_watcher_exclude_map),
        )
