"""Conform projects nothing for Beads or Gas City; activation stays neutral.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner, config
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, p, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


@FlextInfraTestRunner.nodes.fixture
def governed_beads_project(
    tmp_path: Path,
    distribution: str,
) -> tuple[Path, p.Infra.ProjectSpec, p.Infra.CodegenInputs, p.Infra.WorkspaceSpec]:
    """Provision a real governed checkout with its declared project catalogue.

    Returns:
        The checkout and the typed declarations consumed by its planner.

    """
    root = tmp_path / distribution
    pyproject = u.Tests.WorktreeFixture.initialize_governed_project(
        root,
        distribution,
        beads=u.Tests.BeadsIdentity(
            workspace=distribution,
            database=distribution.replace("-", "_"),
            issue_prefix=distribution,
        ),
    )
    catalogue = tm.ok(u.Infra.load_codegen_inputs(root)).spec
    tm.ok(
        u.Cli.toml_write_mapping(
            pyproject,
            {
                **tm.ok(u.Cli.toml_read_json(pyproject)),
                "build-system": {
                    "requires": list(catalogue.scaffold.build.requirements),
                    "build-backend": catalogue.scaffold.build.backend,
                },
            },
        ),
    )
    project = u.Tests.project_spec(distribution)
    tm.ok(
        u.Cli.yaml_dump(
            root / "config" / c.Infra.CODEGEN_CONFIG_FILENAME,
            {
                "Infra": {
                    "codegen": {
                        "repository": {
                            "project": project.model_dump(mode="json"),
                        },
                    },
                },
            },
        ),
    )
    inputs = tm.ok(u.Infra.load_codegen_inputs(root))
    declared = tm.ok(
        FlextInfraWorkspaceDetector.load_workspace_spec(root, inputs=inputs),
    )
    return root, project, inputs, declared


class TestsFlextInfraCodegenBeadsProjection:
    """Keep codegen on its declarative projection boundary."""

    @FlextInfraTestRunner.nodes.mark.slow
    def test_conform_leaves_beads_and_gas_city_state_untouched(
        self,
        tmp_path: Path,
    ) -> None:
        """flext-infra never projects a Beads or Gas City artifact.

        Operator order of 2026-12-17: Beads and Gas City projections belong to
        ai-hub only. A Gas City rig's committed ledger files must survive
        conform byte for byte, and the catalogue declares no destination under
        ``.beads`` nor the retired identity and policy-script projections.
        """
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
        )
        committed = {
            ".beads/config.yaml": (
                'issue_prefix: "algar"\n'
                'issue-prefix: "algar"\n'
                "dolt.auto-start: false\n"
                'gc.endpoint_origin: "inherited_city"\n'
                'gc.endpoint_status: "verified"\n'
                'dolt.mode: "server"\n'
                "dolt:\n"
                "  disable-event-flush: true\n"
                'types.custom: "stalled-bead-episode"\n'
            ),
            ".beads/metadata.json": '{"backend":"dolt","dolt_database":"algar"}\n',
            "config/beads.yaml": "version: 1\nworkspace: algar\n",
        }
        for relative, text in committed.items():
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            (root / relative).write_text(text, encoding="utf-8")
        retired = {
            "config/beads.yaml",
            ".github/scripts/check-beads-policy.sh",
        }

        plan = u.Tests.governed_project_plan(root)

        touched = sorted(
            relative.as_posix()
            for relative in (
                item.path.relative_to(root) if item.path.is_absolute() else item.path
                for item in plan.files
            )
            if relative.parts[:1] == (".beads",) or relative.as_posix() in retired
        )
        tm.that(touched, eq=[])
        declared = {
            entry.destination
            for entry in tm.ok(u.Infra.load_codegen_inputs(root)).spec.templates.entries
        }
        tm.that(
            sorted(
                path
                for path in declared
                if path.startswith(".beads/") or path in retired
            ),
            eq=[],
        )
        for relative, text in committed.items():
            tm.that(
                (root / relative).read_text(encoding="utf-8"),
                eq=text,
                msg=relative,
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "distribution",
        ["sample-library", "acme-service"],
    )
    @FlextInfraTestRunner.nodes.mark.slow
    def test_governed_builder_uses_project_owned_catalogue(
        governed_beads_project: tuple[
            Path, p.Infra.ProjectSpec, p.Infra.CodegenInputs, p.Infra.WorkspaceSpec
        ],
    ) -> None:
        """Plan real repositories without borrowing another project's identity."""
        root, project, inputs, declared = governed_beads_project
        plan = u.Tests.governed_project_plan(root)

        tm.that(plan.workspace.repository, eq=declared.repository)
        tm.that(
            plan.workspace.repository.kind,
            eq=u.Infra.detected_project_kind(root),
        )
        tm.that(plan.workspace.repository.package, eq=True)
        tm.that(plan.workspace.project, eq=declared.project)
        package_name = tm.not_none(project.package_name)
        runtime_names = u.Infra.runtime_module_names(
            project_name=declared.repository.distribution, codegen=inputs.spec
        )
        for entry in inputs.spec.templates.entries:
            if (
                entry.ownership is None
                or declared.repository.role not in entry.profiles
            ):
                continue
            destination = root / entry.destination.format(
                package_name=package_name,
                ns=project.namespace_attribute,
                **runtime_names,
            )
            tm.that(destination.parent.is_dir(), eq=True, msg=destination.as_posix())
        package_dir = root / c.Infra.DEFAULT_SRC_DIR / package_name
        for family in u.Infra.facade_families().values():
            if (package_dir / family.directory).is_dir():
                tm.that(
                    (package_dir / f"{family.module}.py").read_text(encoding="utf-8"),
                    has=f"class {project.class_stem}{family.suffix}:",
                )
        tm.that(
            tuple(path.name for path in (root / c.Infra.DEFAULT_SRC_DIR).iterdir()),
            eq=(project.package_name,),
        )

    @staticmethod
    def _standalone_governed_plan(root: Path) -> p.Infra.CodegenPlan:
        """Plan a standalone governed fixture.

        Returns:
            The governed codegen plan for the standalone project.

        """
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            "fixture-project",
            beads=u.Tests.BeadsIdentity(
                workspace="fixture-workspace",
                database="project_database",
                issue_prefix="project-prefix",
            ),
        )
        return u.Tests.governed_project_plan(root)

    @staticmethod
    def _planned_envrc_local_entry(root: Path) -> p.Infra.CodegenFilePlan | None:
        """Return the planned local activation artifact.

        Returns:
            The local activation entry, or None when it is unplanned.

        """
        plan = u.Tests.governed_project_plan(root)
        return next(
            (item for item in plan.files if item.path.name == ".envrc.local"),
            None,
        )

    @staticmethod
    def _project(
        root: Path,
        *,
        database: str,
        issue_prefix: str,
    ) -> Path:
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            "fixture-project",
            beads=u.Tests.BeadsIdentity(
                workspace="fixture-workspace",
                database=database,
                issue_prefix=issue_prefix,
            ),
        )
        return root

    @FlextInfraTestRunner.nodes.mark.slow
    def test_mise_manifest_declares_exactly_the_native_tools(
        self,
        tmp_path: Path,
    ) -> None:
        """The managed Mise manifest pins exactly the declared tools, never bd.

        bd and gc are AI Hub runtime components (operator order 2026-12-17,
        ai-hub#2734); flext-infra never projects them.
        """
        root = tmp_path / "project"
        plan = self._standalone_governed_plan(root)
        rendered_mise = u.Tests.planned_text(plan, ".mise.toml")

        if rendered_mise is None:
            FlextInfraTestRunner.nodes.fail(
                "standalone identity must produce the managed Mise manifest"
            )
        toolchain = tm.ok(u.Infra.load_codegen_inputs(root)).spec.toolchain
        declared_tools = {
            "python",
            toolchain.mise_selector,
            *(entry.selector or entry.name for entry in toolchain.tools),
        }
        rendered_tools = set(u.Tests.toml_table_at(rendered_mise, "tools"))
        tm.that(rendered_tools, eq=declared_tools)
        tm.that(
            {tool for tool in rendered_tools if "beads" in tool or "gascity" in tool},
            eq=set(),
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_mise_manifest_leaves_make_system_owned(self, tmp_path: Path) -> None:
        """The generated ``.mise.toml`` never declares make.

        Make, curl and Git are system-owned: the generated Makefile resolves the
        physical make that invoked it before changing PATH, so recursive
        lifecycle calls keep that invoker instead of a Mise shim (toolchain
        tools table, config/codegen.yaml).
        """
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
        )

        plan = u.Tests.governed_project_plan(root)
        rendered_mise = u.Tests.planned_text(plan, ".mise.toml")

        if rendered_mise is None:
            FlextInfraTestRunner.nodes.fail(
                "conform must produce the managed .mise.toml"
            )
        tm.fail("make" in config.Infra.codegen.toolchain.tool_versions)
        tm.that(rendered_mise, lacks="\nmake = ")
        tm.that(rendered_mise, lacks="conda")
        tm.that(rendered_mise, lacks="stale")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_generated_envrc_excludes_storage_routing(self, tmp_path: Path) -> None:
        """The project activation leaves Beads routing to native discovery."""
        plan = self._standalone_governed_plan(tmp_path / "project")
        rendered_envrc = u.Tests.planned_text(plan, ".envrc")

        if rendered_envrc is None:
            FlextInfraTestRunner.nodes.fail(
                "standalone identity must produce the managed .envrc"
            )
        tm.that(rendered_envrc, lacks="AGENTS_GAS_CITY_ROOT")
        tm.that(rendered_envrc, lacks="dolt-state.json")
        tm.that(rendered_envrc, lacks="jq -er")
        tm.that(rendered_envrc, lacks="BEADS_DOLT_")
        tm.that(rendered_envrc, lacks="BEADS_DIR")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_generated_envrc_freezes_one_mise_data_root(self, tmp_path: Path) -> None:
        """Reader, bootstrap binary and shims share a data root frozen early.

        MISE_DATA_DIR is exported and readonly before ``.envrc.local`` is
        sourced, so a local override fails loudly instead of splitting the
        reader from the shims (flext-s2ugf.3.13).
        """
        plan = self._standalone_governed_plan(tmp_path / "project")
        rendered_envrc = u.Tests.planned_text(plan, ".envrc")

        if rendered_envrc is None:
            FlextInfraTestRunner.nodes.fail(
                "standalone identity must produce the managed .envrc"
            )
        frozen = rendered_envrc.index("readonly MISE_DATA_DIR mise_data_root\n")
        reader = rendered_envrc.index('\n  RUNTIME_ROOT="$(')
        local = rendered_envrc.index(
            'source_env_if_exists "${PROJECT_ROOT}/.envrc.local"'
        )
        shims = rendered_envrc.index('host_shims="${mise_data_root}/shims"')
        tm.that(frozen, lt=reader)
        tm.that(reader, lt=local)
        tm.that(local, lt=shims)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_generated_envrc_places_the_host_shims_before_mise(
        self, tmp_path: Path
    ) -> None:
        """The managed host tools outrank same-named system binaries."""
        plan = self._standalone_governed_plan(tmp_path / "project")
        rendered_envrc = u.Tests.planned_text(plan, ".envrc")

        if rendered_envrc is None:
            FlextInfraTestRunner.nodes.fail(
                "standalone identity must produce the managed .envrc"
            )
        host_rm = rendered_envrc.find('PATH_rm "${host_shims}"')
        host_add = rendered_envrc.find('PATH_add "${host_shims}"')
        mise = rendered_envrc.find('mise_environment="$(')
        tm.that(
            host_rm != -1
            and host_add != -1
            and mise != -1
            and host_rm < host_add < mise,
            eq=True,
            msg="host shims must precede mise:\n" + rendered_envrc,
        )
        tm.that(rendered_envrc.count('PATH_rm "${host_shims}"'), eq=1)
        tm.that(rendered_envrc, lacks='export PATH="${PATH}:${MISE_DATA_DIR')

    @FlextInfraTestRunner.nodes.mark.slow
    def test_envrc_local_generated_residue_is_normalized(self, tmp_path: Path) -> None:
        """The merge keeps custom overrides and strips stale generated sections.

        Every member checkout carries a historical generated ``Gas City Beads
        activation`` section in ``.envrc.local`` duplicating the managed
        ``.envrc`` block with drifted jq conditions; conform is the single
        activation owner and removes exactly that residue.
        """
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
        )
        _ = (root / ".envrc.local").write_text(
            "# Generated by `flext-infra codegen conform`.\n"
            "# === SECTION: Gas City Beads activation (managed) ===\n"
            "unset GT_ROOT\n"
            "source_env_if_exists "
            '"${HOME}/.config/environment.d/projects/agent-tools.envrc"\n'
            "# End SECTION: Gas City Beads activation\n"
            "export CUSTOM_OVERRIDE=1\n",
            encoding="utf-8",
        )

        entry = self._planned_envrc_local_entry(root)

        if entry is None or entry.desired_content is None:
            FlextInfraTestRunner.nodes.fail(
                "custom overrides must keep .envrc.local planned"
            )
        desired = entry.desired_content.decode("utf-8")
        tm.that(desired, has="export CUSTOM_OVERRIDE=1")
        tm.that(desired, lacks="SECTION")
        tm.that(desired, lacks="Generated by")
        tm.that(desired, lacks="GT_ROOT")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_envrc_local_without_custom_content_is_removed(
        self,
        tmp_path: Path,
    ) -> None:
        """A .envrc.local carrying only generated residue is deleted."""
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
        )
        _ = (root / ".envrc.local").write_text(
            "# Generated by `flext-infra codegen conform`.\n"
            "# === SECTION: Gas City Beads activation (managed) ===\n"
            "unset GT_ROOT\n"
            "# End SECTION: Gas City Beads activation\n",
            encoding="utf-8",
        )

        entry = self._planned_envrc_local_entry(root)

        if entry is None:
            FlextInfraTestRunner.nodes.fail(
                "residue-only .envrc.local must be planned for removal"
            )
        tm.that(entry.desired_content, none=True)
