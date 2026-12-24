"""Public file-collection contracts with real source and destination states.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.docs import FlextInfraDocCollector
from tests import c, m, p, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


def _projection_config(projection: Path) -> p.Infra.PlanCollectionConfig:
    """Build the projection-rooted home source configuration.

    Returns:
        The resulting ``m.Infra.PlanCollectionConfig``.

    """
    return m.Infra.PlanCollectionConfig(
        enabled=True,
        canonical_dir=Path("docs/plans"),
        projection_root=projection,
        sources=(
            m.Infra.PlanCollectionSource(
                id="home",
                provider="files",
                root=projection,
                adapter="files",
                driver="fixture",
                driver_version=c.ParserBooleanToken.ONE,
                plan_globs=("*.md",),
                publication="plan-artifacts",
            ),
        ),
    )


class TestsFlextInfraPlanCollection:
    """Collection plans are reproducible and preserve curated documentation."""

    @staticmethod
    def _write(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(u.Cli.atomic_write_text_file(path, text))
        path.chmod(0o644)

    @staticmethod
    def _config() -> p.Infra.PlanCollectionConfig:
        return m.Infra.PlanCollectionConfig(
            enabled=True,
            canonical_dir=Path("docs/plans"),
            sources=(
                m.Infra.PlanCollectionSource(
                    id="fixture",
                    provider="files",
                    root=Path("input"),
                    adapter="files",
                    driver="fixture",
                    driver_version=c.ParserBooleanToken.ONE,
                    plan_globs=("*.md",),
                    publication="plan-artifacts",
                ),
            ),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_public_collector_publishes_configured_plans_and_repeats(
        self,
        infra_git_repo: Path,
    ) -> None:
        """The public collector publishes plans and repeats without new effects."""
        root = infra_git_repo
        configuration = self._config()
        configuration_path = root / "collection.yaml"
        self._write(
            configuration_path,
            u.Cli.yaml_dump_str(configuration.model_dump(mode="json")),
        )
        self._write(root / "input" / "plan.md", "# Collected plan\n\nOwned input.\n")
        guide = root / "docs" / "guides" / "unrelated.md"
        self._write(guide, "# Independent documentation\n\nNot a collected plan.\n")
        guide_state = tm.ok(
            u.Cli.atomic_read_binary_file_state(guide, required=True),
        )
        configuration_state = tm.ok(
            u.Cli.atomic_read_binary_file_state(configuration_path, required=True),
        )
        request = m.Infra.DocsCollectRequest(
            repository_root=root,
            configuration=configuration_path,
        )

        tm.ok(FlextInfraDocCollector.collect(request))
        bundle = u.Infra.docs_collect_plan_files(root, configuration)
        outputs = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(plan.path, required=True))
            for plan in bundle.files
            if plan.desired_content is not None
        )
        tm.ok(FlextInfraDocCollector.collect(request))

        tm.that(
            tm.ok(
                u.Cli.atomic_read_binary_file_state(configuration_path, required=True),
            ),
            eq=configuration_state,
        )
        tm.that(
            tuple(
                tm.ok(u.Cli.atomic_read_binary_file_state(state.path, required=True))
                for state in outputs
            ),
            eq=outputs,
        )
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(guide, required=True)),
            eq=guide_state,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_yaml_shaped_configuration_parses_at_the_typed_boundary() -> None:
        """Test yaml shaped configuration parses at the typed boundary."""
        document: t.JsonDict = {
            "enabled": True,
            "canonical_dir": "docs/plans",
            "sources": [
                {
                    "id": "kilo-local-plans",
                    "provider": "kilo",
                    "root": ".kilo/plans",
                    "adapter": "files",
                    "driver": "flext-infra-files",
                    "driver_version": c.ParserBooleanToken.ONE,
                    "plan_globs": ["**/*.md"],
                    "exclude_globs": [],
                    "publication": "plan-artifacts",
                },
            ],
        }
        config = u.Cli.config_decode(document, m.Infra.PlanCollectionConfig)
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="valid tuple"
        ):
            m.Infra.PlanCollectionConfig.model_validate(document)

        tm.that(config.canonical_dir, eq=Path("docs/plans"))
        tm.that(config.sources[0].root, eq=Path(".kilo/plans"))
        tm.that(config.sources[0].plan_globs, eq=("**/*.md",))
        tm.that(config.sources[0].exclude_globs, eq=())

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_configuration_preserves_tuple_models_and_paths(self) -> None:
        """Validate the same public configuration with native Python values."""
        original = self._config()
        validated = m.Infra.PlanCollectionConfig.model_validate({
            "enabled": original.enabled,
            "canonical_dir": original.canonical_dir,
            "sources": original.sources,
        })

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="canonical_dir"
        ):
            m.Infra.PlanCollectionConfig.model_validate({
                **original.model_dump(),
                "canonical_dir": "docs/plans",
            })
        tm.that(validated.canonical_dir, eq=original.canonical_dir)
        tm.that(validated.sources, eq=original.sources)
        tm.that(validated.sources[0].root, eq=original.sources[0].root)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_source_sequence_fields_reject_scalar_strings(self) -> None:
        """Keep scalar strings invalid at the public source model boundary."""
        source = self._config().sources[0]
        payload = source.model_dump()
        for field_name in ("plan_globs", "exclude_globs", "updated_fields"):
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="valid tuple"
            ):
                m.Infra.PlanCollectionSource.model_validate({
                    **payload,
                    field_name: source.plan_globs[0],
                })

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_disabled_configuration_has_no_publication_sources(self) -> None:
        """Test disabled configuration has no publication sources."""
        config = m.Infra.PlanCollectionConfig(
            enabled=False,
            canonical_dir=Path("docs/plans"),
        )

        tm.that(config.sources, eq=())
        disabled = {**self._config().model_dump(), "enabled": False}
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="disabled plan collection"
        ):
            m.Infra.PlanCollectionConfig.model_validate(disabled)
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="requires at least one source"
        ):
            m.Infra.PlanCollectionConfig(enabled=True, canonical_dir=Path("docs/plans"))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_yaml_sequence_fields_reject_scalar_strings() -> None:
        """Test yaml sequence fields reject scalar strings."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="valid tuple"
        ):
            m.Infra.PlanCollectionConfig.model_validate({
                "enabled": True,
                "canonical_dir": "docs/plans",
                "sources": "kilo-local-plans",
            })

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "field",
        ["plan_globs", "exclude_globs", "updated_fields"],
    )
    def test_yaml_sequence_items_keep_their_strict_contract(
        self,
        field: str,
    ) -> None:
        """Accept YAML lists without coercing their invalid item values."""
        source = self._config().sources[0].model_dump(mode="json")
        source[field] = [3]
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="valid string"
        ):
            u.Cli.config_decode(source, m.Infra.PlanCollectionSource)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_plan_and_companion_are_snapshotted_without_writing(
        self,
        tmp_path: Path,
    ) -> None:
        """Test plan and companion are snapshotted without writing."""
        self._write(tmp_path / "input" / "design.md", "# Design\n")
        self._write(tmp_path / "input" / "design" / "research.md", "# Research\n")
        config = self._config()

        bundle = u.Infra.docs_collect_plan_files(tmp_path, config)

        tm.that(len(bundle.revisions), eq=1)
        tm.that(bundle.revisions[0].attachments, eq=("research.md",))
        tm.fail((tmp_path / config.canonical_dir).exists())
        repeated = u.Infra.docs_collect_plan_files(tmp_path, config)
        tm.that(repeated.revisions[0].digest, eq=bundle.revisions[0].digest)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_changed_attachment_creates_revision_without_overwriting_curated_plan(
        self,
        tmp_path: Path,
    ) -> None:
        """Test changed attachment creates revision without overwriting curated plan."""
        self._write(tmp_path / "input" / "design.md", "# Source\n")
        attachment = tmp_path / "input" / "design" / "research.md"
        self._write(attachment, "# Initial research\n")
        config = self._config()
        first = u.Infra.docs_collect_plan_files(tmp_path, config)
        canonical = tmp_path / config.canonical_dir / first.revisions[0].canonical_path
        curated = "# Reconciled with implementation evidence\n"
        self._write(canonical, curated)
        self._write(attachment, "# Additional research\n")

        second = u.Infra.docs_collect_plan_files(tmp_path, config)

        tm.that(second.revisions[0].identity, eq=first.revisions[0].identity)
        tm.ok(second.revisions[0].digest != first.revisions[0].digest)
        plan = next(item for item in second.files if item.path == canonical)
        tm.that(plan.desired_content, eq=curated.encode())
        tm.that(canonical.read_text(), eq=curated)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_modified_generated_revision_is_repaired_from_unchanged_source(
        self,
        tmp_path: Path,
    ) -> None:
        """Test modified generated revision is repaired from unchanged source."""
        source = tmp_path / "input" / "design.md"
        self._write(source, "# Source\n")
        config = self._config()
        first = u.Infra.docs_collect_plan_files(tmp_path, config)
        for plan in first.files:
            self._write(plan.path, tm.not_none(plan.desired_content).decode())
        revision = first.revisions[0]
        generated = (
            tmp_path
            / config.canonical_dir
            / revision.canonical_path.with_suffix("")
            / "incoming"
            / revision.digest
            / "plan.md"
        )
        self._write(generated, "# Hand-edited generated output\n")

        repaired = u.Infra.docs_collect_plan_files(tmp_path, config)

        plan = next(item for item in repaired.files if item.path == generated)
        tm.that(plan.desired_content, eq=source.read_bytes())
        tm.ok(u.Infra.codegen_file_requires_effect(plan))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_disabled_collection_plans_manifest_owned_pruning(
        self,
        tmp_path: Path,
    ) -> None:
        """Test disabled collection plans manifest owned pruning."""
        self._write(tmp_path / "input" / "design.md", "# Private source\n")
        published = u.Infra.docs_collect_plan_files(tmp_path, self._config())
        for plan in published.files:
            self._write(plan.path, tm.not_none(plan.desired_content).decode())
        disabled = m.Infra.PlanCollectionConfig(
            enabled=False,
            canonical_dir=Path("docs/plans"),
        )

        pruning = u.Infra.docs_collect_plan_files(tmp_path, disabled)

        tm.ok(bool(pruning.files))
        tm.that(pruning.revisions, eq=())
        tm.that(pruning.coverage, eq=())
        tm.ok(bool(pruning.prunable_directories))
        for plan in pruning.files:
            tm.that(plan.desired_content, eq=None)
            tm.ok(plan.path.is_relative_to(tmp_path / "docs" / "plans"))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_private_inventory_never_publishes_session_contents(
        self,
        tmp_path: Path,
    ) -> None:
        """Test private inventory never publishes session contents."""
        private_session_text = "Private session text must stay at its source."
        session = tmp_path / "sessions" / "session.jsonl"
        self._write(session, private_session_text)
        config = m.Infra.PlanCollectionConfig(
            enabled=True,
            canonical_dir=Path("docs/plans"),
            sources=(
                m.Infra.PlanCollectionSource(
                    id="private",
                    provider="fixture",
                    root=Path("sessions"),
                    adapter="private-inventory",
                    driver="fixture",
                    driver_version=c.ParserBooleanToken.ONE,
                    plan_globs=("*.jsonl",),
                    publication="private",
                ),
            ),
        )

        bundle = u.Infra.docs_collect_plan_files(tmp_path, config)

        tm.that(bundle.coverage[0].status, eq="private-inventory")
        tm.that(bundle.coverage[0].private_paths, eq=(session,))
        tm.that(bundle.revisions, eq=())
        for plan in bundle.files:
            tm.that(
                private_session_text.encode() not in tm.not_none(plan.desired_content),
                eq=True,
            )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_missing_source_is_not_empty_coverage(self, tmp_path: Path) -> None:
        """Test missing source is not empty coverage."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            FileNotFoundError, match="input"
        ):
            u.Infra.docs_collect_plan_files(tmp_path, self._config())

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_projection_is_explicit_and_carries_its_own_owner(
        self,
        tmp_path: Path,
    ) -> None:
        """Test projection is explicit and carries its own owner."""
        self._write(tmp_path / "input" / "design.md", "# Design\n")
        projection = tmp_path / "home-docs" / "plans"
        config = self._config().model_copy(update={"projection_root": projection})

        bundle = u.Infra.docs_collect_plan_files(tmp_path, config)

        projected = tuple(item for item in bundle.files if item.project == projection)
        tm.ok(bool(projected))
        for item in projected:
            tm.ok(item.path.is_relative_to(projection))
        tm.fail(projection.exists())

    def _require_source_reobservation(
        self,
        root: Path,
        config: p.Infra.PlanCollectionConfig,
        source: p.Infra.PlanCollectionBundle,
        amended: p.Infra.PlanCollectionBundle,
    ) -> None:
        """Require the source as current again once its projection is published.

        Publication restores the edited projection, so the next pass observes
        the source alone: it is current with its original provenance, the
        amendment stays as immutable evidence, and a further pass is a no-op.
        """
        reobserved = u.Infra.docs_collect_plan_files(root, config)
        tm.that(reobserved.revisions, eq=source.revisions)
        for plan in reobserved.files:
            self._write(plan.path, tm.not_none(plan.desired_content).decode())
        revision = amended.revisions[0]
        incoming = (
            root
            / config.canonical_dir
            / revision.canonical_path.with_suffix("")
            / "incoming"
            / revision.digest
        )
        tm.that((incoming / "plan.md").is_file(), eq=True)
        tm.that((incoming / "provenance.json").is_file(), eq=True)
        settled = u.Infra.docs_collect_plan_files(root, config)
        tm.that(settled.revisions, eq=source.revisions)
        for plan in settled.files:
            tm.fail(u.Infra.codegen_file_requires_effect(plan))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_second_collection_ignores_unchanged_projection_but_detects_home_edit(
        self,
        tmp_path: Path,
    ) -> None:
        """Test second collection ignores unchanged projection but detects home edit."""
        projection = tmp_path / "home" / "plans"
        self._write(projection / "design.md", "# Original home plan\n")
        config = _projection_config(projection)
        first = u.Infra.docs_collect_plan_files(tmp_path, config)
        for plan in first.files:
            self._write(plan.path, tm.not_none(plan.desired_content).decode())

        second = u.Infra.docs_collect_plan_files(tmp_path, config)

        tm.that(second.revisions, eq=first.revisions)
        for plan in second.files:
            tm.fail(u.Infra.codegen_file_requires_effect(plan))
        imported = first.revisions[0]
        home_copy = projection / imported.canonical_path.name
        edited = "# Home amendment requiring semantic review\n"
        self._write(home_copy, edited)

        third = u.Infra.docs_collect_plan_files(tmp_path, config)

        tm.that(len(third.revisions), eq=1)
        tm.that(third.revisions[0].identity, eq=imported.identity)
        tm.ok(third.revisions[0].digest != imported.digest)
        tm.that(
            any(item.desired_content == edited.encode() for item in third.files),
            eq=True,
        )
        tm.that(
            (tmp_path / config.canonical_dir / imported.canonical_path).read_text(),
            eq="# Original home plan\n",
        )
        for plan in third.files:
            self._write(plan.path, tm.not_none(plan.desired_content).decode())
        self._require_source_reobservation(tmp_path, config, first, third)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("value", "expected"),
        [
            ("2026-09-14T17:20:28Z", "2026-09-14T17:20:28Z"),
            ("2026-09-14T14:20:28-03:00", "2026-09-14T17:20:28Z"),
            ("2026-09-14", "2026-09-14"),
            ("2026-09-14T14:20:28", "2026-09-14T14:20:28"),
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("newline", ["\n", "\r\n"])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("prefix", ["", "\ufeff"])
    def test_native_yaml_timestamp_preserves_precision(
        self,
        tmp_path: Path,
        value: str,
        expected: str,
        newline: str,
        prefix: str,
    ) -> None:
        """Test native yaml timestamp preserves precision."""
        self._write(
            tmp_path / "input" / "design.md",
            prefix
            + newline.join((
                "---",
                f"source_updated_at: {value}",
                "---",
                "# Design",
                "",
            )),
        )

        bundle = u.Infra.docs_collect_plan_files(tmp_path, self._config())

        tm.that(bundle.revisions[0].source_updated_at, eq=expected)
        tm.ok(bundle.revisions[0].source_updated_at_original is not None)
        if value in {"2026-09-14", "2026-09-14T14:20:28"}:
            tm.that(bundle.revisions[0].source_updated_at_utc, eq=None)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_projected_attachment_edit_is_collected_when_plan_is_unchanged(
        self,
        tmp_path: Path,
    ) -> None:
        """Test projected attachment edit is collected when plan is unchanged."""
        projection = tmp_path / "home" / "plans"
        self._write(projection / "design.md", "# Original\n")
        self._write(projection / "design" / "research.md", "# Research\n")
        config = _projection_config(projection)
        initial = u.Infra.docs_collect_plan_files(tmp_path, config)
        for plan in initial.files:
            self._write(plan.path, tm.not_none(plan.desired_content).decode())
        revision = initial.revisions[0]
        attachment = (
            projection
            / revision.canonical_path.stem
            / "incoming"
            / revision.digest
            / "attachments"
            / "research.md"
        )
        amendment = "# Updated projected research\n"
        self._write(attachment, amendment)

        changed = u.Infra.docs_collect_plan_files(tmp_path, config)

        tm.that(changed.revisions[0].identity, eq=revision.identity)
        tm.ok(changed.revisions[0].digest != revision.digest)
        tm.that(
            any(plan.desired_content == amendment.encode() for plan in changed.files),
            eq=True,
        )
        for plan in changed.files:
            self._write(plan.path, tm.not_none(plan.desired_content).decode())
        self._require_source_reobservation(tmp_path, config, initial, changed)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_corpus_relocation_preserves_identity_and_exact_revisions(
        self,
        tmp_path: Path,
    ) -> None:
        """Test corpus relocation preserves identity and exact revisions."""
        first_root, next_root = tmp_path / "first", tmp_path / "next"
        config = self._config()
        for root in (first_root, next_root):
            self._write(root / "input" / "design.md", "# Portable source\n")
        first = u.Infra.docs_collect_plan_files(first_root, config)
        for plan in first.files:
            self._write(
                next_root / plan.path.relative_to(first_root),
                tm.not_none(plan.desired_content).decode(),
            )

        relocated = u.Infra.docs_collect_plan_files(next_root, config)

        tm.that(relocated.revisions, eq=first.revisions)
        for revision in relocated.revisions:
            tm.fail(revision.canonical_path.is_absolute())
            tm.fail(revision.source_path.is_absolute())
        for plan in relocated.files:
            tm.fail(u.Infra.codegen_file_requires_effect(plan))
            tm.that(
                str(first_root).encode() not in tm.not_none(plan.desired_content),
                eq=True,
            )
