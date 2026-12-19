"""Projection-only contract for repository-owned Beads configuration.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import pytest

import flext_infra
from flext_infra import config
from flext_infra.codegen import FlextInfraCodegenConform
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, p, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


@flext_infra.FlextInfraTestRunner.nodes.fixture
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

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "distribution",
        ["sample-library", "acme-service"],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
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
        """Plan a standalone fixture with city participation disabled.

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
        tm.ok(
            u.Cli.yaml_dump(
                root / "config" / c.Infra.CODEGEN_CONFIG_FILENAME,
                {"Infra": {"codegen": {"repository": {"gascity_enabled": False}}}},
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

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "prefix", [None, ("tracker-wrapper", "read", "beads")]
    )
    def test_ownership_policy_roundtrips_through_repository_identity(
        self,
        tmp_path: Path,
        prefix: t.StrTuple | None,
    ) -> None:
        """Project the selected command without assuming a particular backend."""
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
            custom_issue_types=("triage",),
        )
        identity = tm.ok(FlextInfraWorkspaceDetector.load_beads_spec(root))
        if prefix is not None:
            tm.ok(
                u.Cli.yaml_dump(
                    root / "config" / c.Infra.CODEGEN_CONFIG_FILENAME,
                    {
                        "Infra": {
                            "codegen": {
                                "toolchain": {
                                    "beads": {"ownership_command_prefix": list(prefix)},
                                },
                            },
                        },
                    },
                ),
            )
        policy = tm.ok(u.Infra.load_codegen_inputs(root)).spec.toolchain.beads
        rendered = tm.not_none(
            u.Tests.planned_text(
                u.Tests.governed_project_plan(root),
                "config/beads.yaml",
            ),
        )
        (root / "config" / "beads.yaml").write_text(rendered, encoding="utf-8")

        observed = tm.ok(FlextInfraWorkspaceDetector.load_beads_spec(root))

        tm.that(observed.ownership_command_prefix, eq=policy.ownership_command_prefix)
        tm.that(observed.custom_issue_types, eq=identity.custom_issue_types)
        tm.that(observed.workspace, eq=identity.workspace)
        tm.that(observed.database, eq=identity.database)
        tm.that(observed.issue_prefix, eq=identity.issue_prefix)
        if prefix is not None:
            tm.that(observed.ownership_command_prefix, eq=prefix)
        cwd = tm.not_none(observed.ownership_command_cwd)
        tm.fail(cwd.is_absolute())
        tm.that((root / cwd).resolve(), eq=root.resolve())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "prefix", [None, (), ("",)]
    )
    def test_ownership_policy_requires_a_nonempty_command(
        prefix: t.StrTuple | None,
    ) -> None:
        """Missing or empty selected policy never becomes a default backend."""
        policy = config.Infra.codegen.toolchain.beads
        payload = policy.model_dump(round_trip=True)
        if prefix is None:
            del payload["ownership_command_prefix"]
        else:
            payload["ownership_command_prefix"] = prefix
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="ownership_command_prefix"
        ):
            type(policy).model_validate(payload)

    @staticmethod
    def _project(
        root: Path,
        *,
        database: str,
        issue_prefix: str,
        custom_issue_types: t.StrTuple = (),
    ) -> Path:
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            "fixture-project",
            beads=u.Tests.BeadsIdentity(
                workspace="fixture-workspace",
                database=database,
                issue_prefix=issue_prefix,
            ),
            custom_issue_types=custom_issue_types,
        )
        return root

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_local_identity_renders_declarative_beads_routing(
        self,
        tmp_path: Path,
    ) -> None:
        """Test local identity renders declarative beads routing."""
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
        )

        plan = u.Tests.governed_project_plan(root)
        rendered_config = u.Tests.planned_text(plan, c.Infra.BEADS_CONFIG_RELPATH)
        rendered_metadata = u.Tests.planned_text(plan, c.Infra.BEADS_METADATA_RELPATH)

        if rendered_config is None:
            pytest.fail("local identity must produce the declarative Beads config")
        # `issue_prefix` is the key bd itself resolves (`bd config get
        # issue_prefix`); a hyphen-only prefix reads as unset, so bd appended its
        # own key on first write.
        beads = config.Infra.codegen.toolchain.beads
        parsed = tm.ok(u.Cli.yaml_parse(rendered_config))
        tm.that(parsed["issue_prefix"], eq="project-prefix")
        tm.that(parsed["export.auto"], eq=beads.export_auto)
        tm.that(parsed["backup.enabled"], eq=beads.backup_enabled)
        tm.that(rendered_config, has="types.custom:")
        # Gas City is opt-in only (operator order 2026-12-12): a repository
        # that declares no participation resolves the model default, and the
        # projection presumes no city endpoint; bd owns its local Dolt server.
        tm.that(
            m.Infra.RepositoryDeltaSpec.model_fields["gascity_enabled"].default,
            eq=False,
        )
        declared = tm.ok(u.Infra.load_codegen_inputs(root)).spec.repository
        tm.fail(declared.gascity_enabled)
        for city_key in (
            "issue-prefix",
            "dolt.auto-start",
            "gc.endpoint_origin",
            "gc.endpoint_status",
            "dolt.mode",
            "dolt",
        ):
            tm.fail(city_key in parsed, msg=city_key)
        if rendered_metadata is None:
            pytest.fail("local identity must produce the declarative Beads marker")
        metadata = u.Tests.json_payload(rendered_metadata)
        tm.that(metadata["backend"], eq="dolt")
        tm.that(metadata["database"], eq="dolt")
        tm.that(metadata["dolt_database"], eq="project_database")
        tm.that(
            metadata["dolt_mode"],
            eq=config.Infra.codegen.toolchain.beads.dolt_mode,
        )
        # A fresh checkout has no checkout-owned identity.toml. Conform owns
        # the portable routing marker but never mints the ledger identity.
        tm.fail("project_id" in metadata)
        tm.that(set(metadata), eq={"backend", "database", "dolt_mode", "dolt_database"})
        # gc writes this marker as a sorted-key JSON object; the projection uses
        # the same order so gc's first write after adoption is byte-identical.
        tm.that(list(metadata), eq=sorted(metadata))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_gascity_opt_in_renders_city_endpoint_mirror(
        self,
        tmp_path: Path,
    ) -> None:
        """Only an explicit opt-in renders the Gas City endpoint mirror.

        gc rewrites a managed rig's config into exactly this key set on every
        adopt and start, so an opted-in projection carries the same keys and a
        gc pass changes nothing.
        """
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
        )
        tm.ok(
            u.Cli.yaml_dump(
                root / "config" / c.Infra.CODEGEN_CONFIG_FILENAME,
                {"Infra": {"codegen": {"repository": {"gascity_enabled": True}}}},
            ),
        )
        inputs = tm.ok(u.Infra.load_codegen_inputs(root))
        tm.ok(inputs.spec.repository.gascity_enabled)
        beads = inputs.spec.toolchain.beads

        rendered_config = u.Tests.planned_text(
            u.Tests.governed_project_plan(root),
            c.Infra.BEADS_CONFIG_RELPATH,
        )

        if rendered_config is None:
            pytest.fail("an opted-in identity must produce the Beads config")
        parsed = tm.ok(u.Cli.yaml_parse(rendered_config))
        tm.that(parsed["issue_prefix"], eq="project-prefix")
        tm.that(parsed["issue-prefix"], eq="project-prefix")
        tm.that(parsed["dolt.auto-start"], eq=False)
        tm.that(parsed["gc.endpoint_origin"], eq=beads.endpoint_origin)
        tm.that(parsed["gc.endpoint_status"], eq=beads.endpoint_status)
        tm.that(parsed["dolt.mode"], eq=beads.gascity_dolt_mode)
        rendered_metadata = u.Tests.planned_text(
            u.Tests.governed_project_plan(root),
            c.Infra.BEADS_METADATA_RELPATH,
        )
        if rendered_metadata is None:
            pytest.fail("an opted-in identity must produce the Beads marker")
        metadata = u.Tests.json_payload(rendered_metadata)
        tm.that(metadata["dolt_mode"], eq=beads.gascity_dolt_mode)
        tm.that(
            parsed["dolt"],
            eq={"disable-event-flush": beads.dolt_disable_event_flush},
        )
        tm.fail("dolt.disable-event-flush" in parsed)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_embedded_mode_renders_marker_without_server_keys(
        self,
        tmp_path: Path,
    ) -> None:
        """The SSOT default is embedded: the marker carries no server keys."""
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
        )
        beads = tm.ok(u.Infra.load_codegen_inputs(root)).spec.toolchain.beads
        rendered_metadata = u.Tests.planned_text(
            u.Tests.governed_project_plan(root),
            c.Infra.BEADS_METADATA_RELPATH,
        )
        if rendered_metadata is None:
            pytest.fail("local identity must produce the declarative Beads marker")
        metadata = u.Tests.json_payload(rendered_metadata)
        tm.that(metadata["dolt_mode"], eq=beads.dolt_mode)
        tm.fail(any(key.startswith("dolt_server") for key in metadata))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_gascity_disabled_renders_standalone_beads_config(
        self,
        tmp_path: Path,
    ) -> None:
        """A disabled city never moves runtime ownership into generated config."""
        root = tmp_path / "project"
        plan = self._standalone_governed_plan(root)
        rendered_config = u.Tests.planned_text(plan, c.Infra.BEADS_CONFIG_RELPATH)
        rendered_mise = u.Tests.planned_text(plan, ".mise.toml")

        if rendered_config is None:
            pytest.fail("standalone identity must produce the declarative Beads config")
        tm.that(rendered_config, has='issue_prefix: "project-prefix"')
        tm.that(rendered_config, lacks="issue-prefix:")
        tm.that(rendered_config, lacks="dolt.auto-start:")
        # The mode mirror and the event-flush switch are read only by gc; a
        # standalone ledger carries neither (bd takes the flush switch from its
        # environment and the mode from metadata.json).
        tm.that(rendered_config, lacks="dolt.mode:")
        tm.that(rendered_config, lacks="disable-event-flush")
        tm.that(rendered_config, lacks="gc.endpoint_origin")
        tm.that(rendered_config, lacks="gc.endpoint_status")
        tm.that(rendered_config, lacks="Gas City contract")
        if rendered_mise is None:
            pytest.fail("standalone identity must produce the managed Mise manifest")
        # City participation changes routing, not the declared native tools.
        toolchain = tm.ok(u.Infra.load_codegen_inputs(root)).spec.toolchain
        declared_tools = {
            "python",
            toolchain.mise_selector,
            *(entry.selector or entry.name for entry in toolchain.tools),
        }
        tm.that(
            set(u.Tests.toml_table_at(rendered_mise, "tools")),
            eq=declared_tools,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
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
            pytest.fail("conform must produce the managed .mise.toml")
        tm.fail("make" in config.Infra.codegen.toolchain.tool_versions)
        tm.that(rendered_mise, lacks="\nmake = ")
        tm.that(rendered_mise, lacks="conda")
        tm.that(rendered_mise, lacks="stale")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_envrc_excludes_storage_routing(self, tmp_path: Path) -> None:
        """The project activation leaves Beads routing to native discovery."""
        plan = self._standalone_governed_plan(tmp_path / "project")
        rendered_envrc = u.Tests.planned_text(plan, ".envrc")

        if rendered_envrc is None:
            pytest.fail("standalone identity must produce the managed .envrc")
        tm.that(rendered_envrc, lacks="AGENTS_GAS_CITY_ROOT")
        tm.that(rendered_envrc, lacks="dolt-state.json")
        tm.that(rendered_envrc, lacks="jq -er")
        tm.that(rendered_envrc, lacks="BEADS_DOLT_")
        tm.that(rendered_envrc, lacks="BEADS_DIR")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_envrc_freezes_one_mise_data_root(self, tmp_path: Path) -> None:
        """Reader, bootstrap binary and shims share a data root frozen early.

        MISE_DATA_DIR is exported and readonly before ``.envrc.local`` is
        sourced, so a local override fails loudly instead of splitting the
        reader from the shims (flext-s2ugf.3.13).
        """
        plan = self._standalone_governed_plan(tmp_path / "project")
        rendered_envrc = u.Tests.planned_text(plan, ".envrc")

        if rendered_envrc is None:
            pytest.fail("standalone identity must produce the managed .envrc")
        frozen = rendered_envrc.index("readonly MISE_DATA_DIR mise_data_root\n")
        reader = rendered_envrc.index('\n  RUNTIME_ROOT="$(')
        local = rendered_envrc.index(
            'source_env_if_exists "${PROJECT_ROOT}/.envrc.local"'
        )
        shims = rendered_envrc.index('host_shims="${mise_data_root}/shims"')
        tm.that(frozen, lt=reader)
        tm.that(reader, lt=local)
        tm.that(local, lt=shims)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_envrc_places_the_host_shims_before_mise(
        self, tmp_path: Path
    ) -> None:
        """The managed host tools outrank same-named system binaries."""
        plan = self._standalone_governed_plan(tmp_path / "project")
        rendered_envrc = u.Tests.planned_text(plan, ".envrc")

        if rendered_envrc is None:
            pytest.fail("standalone identity must produce the managed .envrc")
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

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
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
            pytest.fail("custom overrides must keep .envrc.local planned")
        desired = entry.desired_content.decode("utf-8")
        tm.that(desired, has="export CUSTOM_OVERRIDE=1")
        tm.that(desired, lacks="SECTION")
        tm.that(desired, lacks="Generated by")
        tm.that(desired, lacks="GT_ROOT")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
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
            pytest.fail("residue-only .envrc.local must be planned for removal")
        tm.that(entry.desired_content, none=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "gascity_enabled", [True, False]
    )
    def test_envrc_is_storage_neutral_in_both_workspace_modes(
        self,
        tmp_path: Path,
        *,
        gascity_enabled: bool,
    ) -> None:
        """Workspace association never changes the storage-neutral activation."""
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
        )
        tm.ok(
            u.Cli.yaml_dump(
                root / "config" / c.Infra.CODEGEN_CONFIG_FILENAME,
                {
                    "Infra": {
                        "codegen": {"repository": {"gascity_enabled": gascity_enabled}},
                    },
                },
            ),
        )

        rendered_envrc = u.Tests.planned_text(
            u.Tests.governed_project_plan(root),
            ".envrc",
        )

        if rendered_envrc is None:
            pytest.fail("a governed identity must produce the managed .envrc")
        tm.that(rendered_envrc, lacks="AGENTS_GAS_CITY_ROOT")
        tm.that(rendered_envrc, lacks="BEADS_DOLT_")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_metadata_projection_preserves_a_minted_ledger_identity(
        self,
        tmp_path: Path,
    ) -> None:
        """Regenerating must not strip the checkout's own ledger identity.

        Rendering the marker without `project_id` stripped the key on every
        generation run, and Beads then minted a fresh identity on next access —
        rig `gmn` lost 2b1a0582-… that way (commit 3e7ba1e).
        """
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
        )
        minted = "e9a551fc-a6f8-4e0e-a961-2505f49bc8a3"
        identity = root / ".beads" / "identity.toml"
        identity.parent.mkdir(parents=True, exist_ok=True)
        identity.write_text(f'[project]\nid = "{minted}"\n')
        (root / c.Infra.BEADS_METADATA_RELPATH).write_text(
            '{"backend":"dolt"}\n',
            encoding="utf-8",
        )

        rendered = u.Tests.planned_text(
            u.Tests.governed_project_plan(root),
            c.Infra.BEADS_METADATA_RELPATH,
        )
        if rendered is None:
            pytest.fail("local identity must produce the Beads marker")
        metadata = u.Tests.json_payload(rendered)
        tm.that(metadata["project_id"], eq=minted)
        tm.that(
            set(metadata),
            eq={"database", "backend", "dolt_mode", "dolt_database", "project_id"},
        )
        tm.that(list(metadata), eq=sorted(metadata))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_projection_preserves_the_manual_identity_input(
        self,
        tmp_path: Path,
    ) -> None:
        """Test projection preserves the manual identity input."""
        root = self._project(
            tmp_path / "project",
            database="project_database",
            issue_prefix="project-prefix",
        )
        identity = root / "config" / "beads.yaml"
        before = identity.read_bytes()

        _ = u.Tests.governed_project_plan(root)

        tm.that(identity.read_bytes(), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_beads_gate_lock_is_tolerated_runtime_state(tmp_path: Path) -> None:
        """The bd gate serialization marker never fails composed verification.

        The bd client writes ``dolt.gate.lock`` beside the ledger on every gate
        transaction — the same projection class as ``.exclusive-lock`` and
        ``.sync.lock``. A composed project whose member holds one (live or left
        by a dead holder) must still verify; an actual stranger file must not.
        """
        route = tmp_path / c.Infra.BEADS_DIRNAME
        route.mkdir(mode=0o700)
        (route / Path(c.Infra.BEADS_CONFIG_RELPATH).name).write_text(
            "{}\n",
            encoding="utf-8",
        )
        (route / "dolt.gate.lock").write_text("", encoding="utf-8")

        state = FlextInfraCodegenConform.beads_route_state(tmp_path)

        tm.fail(state.failure)
        tm.ok(state.value)

        (route / "stranger.txt").write_text("unexpected\n", encoding="utf-8")

        broken = FlextInfraCodegenConform.beads_route_state(tmp_path)

        tm.ok(broken.failure)
        tm.ok(broken.error is not None and "stranger.txt" in broken.error)
