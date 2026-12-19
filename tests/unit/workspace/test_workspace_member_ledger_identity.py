"""Workspace members keep their own coordinates; no ledger identity is read.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, tm, u

# Real workspace-ledger work dominates this module; measured up to 2.08 s at
# load5 55 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraWorkspaceMemberLedgerIdentity:
    """Prove parent and member identities remain in their own coordinates."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "root_requires_activation", [False, True]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "member_requires_activation", [False, True]
    )
    def test_manifest_load_preserves_each_activation_requirement(
        tmp_path: Path,
        *,
        root_requires_activation: bool,
        member_requires_activation: bool,
    ) -> None:
        """Load both declared command boundaries without losing typed fields."""
        root_verb = m.Infra.MakeVerbSpec(
            name="fixture-runtime",
            description="Consume the root runtime",
            requires_activation=root_requires_activation,
        )
        member_verb = m.Infra.MakeVerbSpec(
            name="fixture-runtime",
            description="Consume the member runtime",
            requires_activation=member_requires_activation,
        )
        repository = u.Tests.repository_ref(
            "fixture-workspace",
            role=c.Infra.MakeProfile.WORKSPACE,
        ).model_copy(update={"extra_verbs": (root_verb,)})
        member = u.Tests.repository_ref(
            "fixture-member",
            path=Path("members/fixture-member"),
        ).model_copy(update={"extra_verbs": (member_verb,)})
        project = u.Tests.project_spec(repository.distribution)
        declaration = m.Infra.WorkspaceManifestSpec.model_validate({
            "version": (c.Infra.WORKSPACE_MANIFEST_VERSION),
            "name": (repository.name),
            "repository": (repository),
            "project": (project),
            "members": ((member,)),
        })
        manifest = u.Infra.workspace_manifest_path(tmp_path)
        manifest.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(
            u.Cli.yaml_dump(
                manifest,
                declaration.model_dump(
                    mode="json",
                    exclude_none=True,
                    exclude_computed_fields=True,
                ),
            ),
        )

        loaded = tm.ok(u.Infra.load_workspace_manifest(tmp_path))

        tm.that(loaded, len=1)
        tm.that(loaded[0].repository.extra_verbs, eq=(root_verb,))
        tm.that(loaded[0].members, len=1)
        tm.that(loaded[0].members[0].extra_verbs, eq=(member_verb,))

    @staticmethod
    def _attach_member_to_workspace(tmp_path: Path) -> tuple[Path, Path]:
        """Create one governed, committed workspace/member checkout pair.

        Returns:
            The resulting ``tuple[Path, Path]``.

        """
        parent = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.copied_member(
            parent,
            "fixture-workspace",
            workspace="root-workspace",
            database="root-database",
            issue_prefix="root-prefix",
        )
        u.Tests.WorktreeFixture.link_member_beads(
            member,
            parent,
            workspace_name="root-workspace",
            database="root-database",
            issue_prefix="root-prefix",
        )
        u.Tests.WorktreeFixture.attach_submodule(
            parent,
            member,
            distribution="fixture-member",
            relative_path="apps/member",
        )
        return member, parent

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_parent_preserves_member_commands_and_git_coordinates(
        self,
        tmp_path: Path,
    ) -> None:
        """A member's commands survive composition without importing its topology.

        The member declares its commands in its own ``Infra.codegen.repository``
        layer; the parent's reference carries them beside the member's Git
        coordinates, while the parent's own repository stays command-free.
        """
        member, parent = self._attach_member_to_workspace(tmp_path)
        verb = m.Infra.MakeVerbSpec(name="charts", description="Render charts")
        dispatch = m.Infra.ScriptDispatchSpec(
            dispatcher="scripts/dispatch.py",
            roots=("scripts",),
        )
        u.Tests.override_repository_declaration(
            member,
            {
                "examples_module": "examples.member_runtime",
                "extra_verbs": [{"name": verb.name, "description": verb.description}],
                "script_dispatch": {
                    "dispatcher": dispatch.dispatcher,
                    "roots": list(dispatch.roots),
                },
            },
        )

        workspace = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(parent))

        reference = workspace.subprojects[0]
        tm.that(reference.path, eq=Path("apps/member"))
        tm.that(reference.editable, eq=True)
        tm.that(reference.examples_module, eq="examples.member_runtime")
        tm.that(reference.extra_verbs, eq=(verb,))
        tm.that(reference.script_dispatch, eq=dispatch)
        tm.that(workspace.repository.extra_verbs, empty=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_member_ledger_input_never_reaches_the_workspace_contract(
        self,
        tmp_path: Path,
    ) -> None:
        """A divergent member ledger input is not read: Beads belongs to ai-hub.

        Operator order 2026-12-17: flext-infra reads, routes and validates no
        Beads identity, so a member carrying its own ledger input self-loads
        exactly like any other checkout.
        """
        member, _ = self._attach_member_to_workspace(tmp_path)
        u.Tests.WorktreeFixture.write_beads_project(
            member,
            workspace="rogue-workspace",
            database="rogue-database",
            issue_prefix="rogue-prefix",
        )

        workspace = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(member))

        tm.that(workspace.name, eq=workspace.repository.name)
        tm.fail("beads" in m.Infra.WorkspaceSpec.model_fields)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_parent_rejects_invalid_member_command_declaration(
        self,
        tmp_path: Path,
    ) -> None:
        """Selected command metadata must pass the declaration's typed contract."""
        member, parent = self._attach_member_to_workspace(tmp_path)
        u.Tests.override_repository_declaration(
            member,
            {"extra_verbs": "not-a-command-sequence"},
        )

        tm.fail(
            FlextInfraWorkspaceDetector.load_workspace_spec(parent),
            has="extra_verbs",
        )
