"""Root-owned guide projections through the public immutable docs planner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import FlextInfraTestRunner
from flext_infra.docs import FlextInfraDocGenerator
from tests import c, p, r, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraDocsGeneratorGuides:
    """Root-owned guide projections through the public immutable docs planner."""

    @staticmethod
    def test_member_guide_links_branch_matched_root_guide_without_copy(
        tmp_path: Path,
    ) -> None:
        """Project a link page; a root body change leaves the member unchanged."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )
        source = workspace / "docs/guides/operator.md"
        source.write_text("# Operator\n\nFirst body.\n", encoding="utf-8")
        destination = workspace / "flext-a/docs/guides/operator.md"
        scope = next(
            item.scope
            for item in u.Tests.prepare_docs_bundle(generator).scopes
            if item.scope.path == workspace / "flext-a"
        )
        governance = scope.governance_source
        tm.that(governance, none=False)
        ref = governance.ref if governance is not None else ""
        guide_url = f"{c.Infra.GITHUB_REPO_URL}/blob/{ref}/docs/guides/operator.md"
        plans = u.Tests.plan_docs_bundle(generator)
        guide_plan = next(plan for plan in plans if plan.path == destination)
        desired = (guide_plan.desired_content or b"").decode("utf-8")
        tm.that(desired, has=f"[Operator]({guide_url})")
        tm.that(desired, has="# flext-a - Operator")
        tm.that(desired, lacks="First body.")
        tm.that(guide_plan.owner, eq="docs")
        tm.fail(destination.exists())
        tm.ok(
            u.Tests.materialize_codegen_plans(
                r[tuple[p.Infra.CodegenFilePlan, ...]].ok(plans),
            ),
        )
        index = destination.parent / "README.md"
        tm.that(index.read_text(encoding="utf-8"), has="(operator.md)")
        tm.ok(FlextInfraDocGenerator(repository_root=scope.path).prepare_bundle())
        tm.that(
            any(
                u.Infra.codegen_file_requires_effect(plan)
                for plan in u.Tests.plan_docs_bundle(generator)
            ),
            eq=False,
        )

        source.write_text("# Operator\n\nChanged root body.\n", encoding="utf-8")
        tm.that(
            any(
                plan.path == destination and u.Infra.codegen_file_requires_effect(plan)
                for plan in u.Tests.plan_docs_bundle(generator)
            ),
            eq=False,
        )

        source.write_text("# Operations\n\nChanged root body.\n", encoding="utf-8")
        changed = u.Tests.publish_docs_bundle(generator)
        tm.that(
            any(
                plan.path == destination and u.Infra.codegen_file_requires_effect(plan)
                for plan in changed
            ),
            eq=True,
        )
        published = destination.read_text(encoding="utf-8")
        tm.that(published, has=f"[Operations]({guide_url})")
        tm.that(published, lacks="Changed root body.")
        # A standalone checkout verifies exactly the published bytes.
        tm.ok(u.Infra.docs_verify_owned_guide_projections(destination.parent))
        fixed_point = u.Tests.plan_docs_bundle(generator)
        tm.that(
            any(u.Infra.codegen_file_requires_effect(plan) for plan in fixed_point),
            eq=False,
        )
        tm.that(
            source.read_text(encoding="utf-8"),
            eq="# Operations\n\nChanged root body.\n",
        )

    @staticmethod
    def test_member_link_page_is_sealed_and_gate_clean(tmp_path: Path) -> None:
        """Bundle normalization keeps the seal valid and prose within width."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )
        (workspace / "docs/guides/a-guide-with-a-rather-long-name.md").write_text(
            "# A Guide With A Rather Long Descriptive Title\n\nBody.\n",
            encoding="utf-8",
        )
        _ = u.Tests.publish_docs_bundle(generator)
        page = (
            workspace / "flext-a/docs/guides/a-guide-with-a-rather-long-name.md"
        ).read_text(encoding="utf-8")
        recorded, actual = u.Infra.docs_guide_projection_digest(page)
        tm.that(recorded, eq=actual)
        width = u.Infra.docs_markdown_line_length(
            tm.ok(u.Infra.load_tooling_inputs(workspace / "flext-a")).document,
        )
        tm.that(
            [
                line
                for line in page.splitlines()
                if not line.startswith("<!--") and " " in line[width:]
            ],
            eq=[],
        )

    @staticmethod
    def test_removed_root_guide_plans_only_exact_owned_member_deletion(
        tmp_path: Path,
    ) -> None:
        """Retain custom and differently owned guides; journal only our stale target."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )
        source = workspace / "docs/guides/operator.md"
        source.write_text("# Operator\n\nBody.\n", encoding="utf-8")
        _ = u.Tests.publish_docs_bundle(generator)
        guides = workspace / "flext-a/docs/guides"
        custom = guides / "custom.md"
        custom.write_text("# Custom\n\nKeep.\n", encoding="utf-8")
        foreign = guides / "foreign.md"
        foreign.write_text(
            "<!-- AUTO-GENERATED FILE by another owner -->\n",
            encoding="utf-8",
        )
        mismatched = guides / "mismatched.md"
        mismatched.write_bytes((guides / "operator.md").read_bytes())
        retained = {path: path.read_bytes() for path in (custom, foreign, mismatched)}
        source.unlink()

        plans = u.Tests.plan_docs_bundle(generator)
        deleted = next(plan for plan in plans if plan.path == guides / "operator.md")
        tm.that(deleted.desired_content, eq=None)
        tm.that(deleted.desired_mode, eq=None)
        tm.fail(any(plan.path in retained for plan in plans))
        tm.ok(deleted.path.exists())
        tm.ok(
            u.Tests.materialize_codegen_plans(
                r[tuple[p.Infra.CodegenFilePlan, ...]].ok(plans),
            ),
        )
        tm.fail(deleted.path.exists())
        tm.that({path: path.read_bytes() for path in retained}, eq=retained)
        index = (guides / "README.md").read_text(encoding="utf-8")
        tm.that(index, lacks="(operator.md)")
        tm.that(index, has="(custom.md)")
        tm.that(
            any(
                u.Infra.codegen_file_requires_effect(plan)
                for plan in u.Tests.plan_docs_bundle(generator)
            ),
            eq=False,
        )

    @staticmethod
    def test_root_guide_cannot_overwrite_protected_custom_collision(
        tmp_path: Path,
    ) -> None:
        """Reject a filename collision without adopting or overwriting custom text."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )
        source = workspace / "docs/guides/operator.md"
        source.write_text("# Canonical\n", encoding="utf-8")
        destination = workspace / "flext-a/docs/guides/operator.md"
        destination.parent.mkdir(parents=True)
        destination.write_text("# Custom\n", encoding="utf-8")

        prepared = generator.prepare_bundle()

        tm.fail(prepared)
        tm.that(prepared.error or "", has="protected custom guide")
        tm.that(destination.read_text(encoding="utf-8"), eq="# Custom\n")

    @staticmethod
    def test_previous_generated_guide_header_is_adopted_by_current_owner(
        tmp_path: Path,
    ) -> None:
        """Test previous generated guide header is adopted by current owner."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )
        source = workspace / "docs/guides/operator.md"
        source.write_text("# Operator\n\nCurrent.\n", encoding="utf-8")
        destination = workspace / "flext-a/docs/guides/operator.md"
        destination.parent.mkdir(parents=True)
        destination.write_text(
            "<!-- AUTO-GENERATED FILE — regenerate through `make check`"
            " from the workspace root. -->\n"
            "<!-- Source of truth: `docs/guides/operator.md`;"
            " adjust that source, never this projection. -->\n\n"
            "# flext-a - Operator\n\n> Project profile: `flext-a`\n\nPrevious.\n",
            encoding="utf-8",
        )

        plan = next(
            item
            for item in u.Tests.plan_docs_bundle(generator)
            if item.path == destination
        )

        tm.that(
            plan.desired_content or b"",
            has=b"`<workspace-root>/docs/guides/operator.md`",
        )
        tm.that(plan.desired_content or b"", has=b"/docs/guides/operator.md)")
        tm.that(plan.desired_content or b"", lacks=b"Previous.")

    @staticmethod
    def test_stale_guide_ownership_change_rejects_prepared_delete(
        tmp_path: Path,
    ) -> None:
        """Do not delete a member guide converted to custom text after planning."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )
        source = workspace / "docs/guides/operator.md"
        source.write_text("# Operator\n", encoding="utf-8")
        _ = u.Tests.publish_docs_bundle(generator)
        source.unlink()
        destination = workspace / "flext-a/docs/guides/operator.md"
        target = next(
            plan
            for plan in u.Tests.plan_docs_bundle(generator)
            if plan.path == destination
        )
        destination.write_text("# Now custom\n", encoding="utf-8")

        tm.fail(
            u.Cli.publish_file_changes(
                (target,), lock_path=u.Infra.mutation_lock_path(target.project).unwrap()
            )
        )
        tm.that(destination.read_text(encoding="utf-8"), eq="# Now custom\n")

    @staticmethod
    def test_standalone_guides_never_read_parent_or_project_their_own_heading(
        tmp_path: Path,
    ) -> None:
        """Standalone has no implicit umbrella context, even beside root guides.

        A declared member is attached and projects its workspace guides; a
        checkout nested in the workspace directory without that declaration
        is standalone and owns its guides.
        """
        workspace = u.Tests.create_docs_workspace(tmp_path)
        (workspace / "docs/guides/operator.md").write_text(
            "# Parent\n",
            encoding="utf-8",
        )
        # The workspace runtime's UV answers that the nested checkout is no
        # member of it.
        u.Tests.copy_tracked_mise_seeds(workspace)
        project = u.Tests.create_docs_workspace(workspace)
        guide = project / "docs/guides/operator.md"
        guide.write_text("# Local\n\nKeep local content.\n", encoding="utf-8")
        generator = FlextInfraDocGenerator(repository_root=project)

        first = u.Tests.plan_docs_bundle(generator)
        second = u.Tests.plan_docs_bundle(generator)

        tm.fail(any(plan.path == guide for plan in (*first, *second)))
        tm.that(
            guide.read_text(encoding="utf-8"),
            eq="# Local\n\nKeep local content.\n",
        )
