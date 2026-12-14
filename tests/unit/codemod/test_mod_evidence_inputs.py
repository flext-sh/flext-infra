"""Native occurrence evidence shares complete authenticated source inputs.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli, _typings, config, infra
from flext_infra.codemod import FlextInfraModGateEngine
from tests import c, m, p, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraModEvidenceInputs:
    """Validate public evidence round-trips without duplicated input bodies."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "source", ["  Symbol  ", "block\n", "\tSymbol\t"]
    )
    def test_native_capture_preserves_exact_source_bytes(source: str) -> None:
        """Whitespace belongs to the authenticated source, not normalization."""
        capture = m.Infra.AstGrepCapture.model_validate({
            "text": source,
            "range": {"byteOffset": {"start": 0, "end": len(source.encode("utf-8"))}},
        })
        tm.that(capture.text, eq=source)
        tm.that(capture.end_byte, eq=len(capture.text.encode("utf-8")))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "newline", ["\n", "\r\n", "\r"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("declarations", "expected_lines"),
        [
            (
                (
                    "def load():\n"
                    "    import first_owner as selected\n"
                    "    import second_owner as selected\n"
                ),
                ((4, 5), (5, 6)),
            ),
            (
                (
                    "enabled = True\n"
                    "if enabled: from first_owner import Value\n"
                    "else: import second_owner\n"
                ),
                ((4, 5), (5, 6)),
            ),
            (
                (
                    "def load():\n"
                    "    yield from (); import first_owner; import second_owner\n"
                ),
                ((4, 5), (4, 5)),
            ),
            (
                (
                    "def load():\n"
                    "    message = 'café'; from first_owner import (\n"
                    "        Value as selected,\n"
                    "    )\n"
                    "    import second_owner\n"
                ),
                ((4, 7), (7, 8)),
            ),
            (
                (
                    "try:\n"
                    "    pass\n"
                    "except* Exception:\n"
                    "    import first_owner\n"
                    "match 0:\n"
                    "    case 0:\n"
                    "        import second_owner\n"
                ),
                ((6, 7), (9, 10)),
            ),
            (
                (
                    "class Holder:\n"
                    "    import first_owner\n"
                    "    def method(self):\n"
                    "        import second_owner\n"
                ),
                ((4, 5), (6, 7)),
            ),
        ],
    )
    def test_binding_snapshot_captures_all_native_import_scopes(
        mod_workspace: Path,
        newline: str,
        declarations: str,
        expected_lines: tuple[tuple[int, int], ...],
    ) -> None:
        """Capture conditional and rebound imports while excluding textual decoys."""
        owners = tuple(
            mod_workspace / f"{name}_owner.py" for name in ("first", "second")
        )
        for owner in owners:
            tm.ok(
                u.Cli.atomic_write_text_file(
                    owner,
                    "class Value:\n    pass\n",
                ),
            )
        decoy = mod_workspace / "decoy_owner.py"
        tm.ok(u.Cli.atomic_write_text_file(decoy, "class Value:\n    pass\n"))
        consumer = mod_workspace / "consumer.py"
        source = (
            "# import decoy_owner\n"
            "message = 'from decoy_owner import Value'\n" + declarations
        ).replace("\n", newline)
        tm.ok(
            u.Cli.atomic_write_text_file(
                consumer,
                source,
            ),
        )
        with infra.rope_workspace(mod_workspace) as workspace:
            statements = u.Infra.source_import_statements(
                workspace.rope_project,
                source,
            )
        tm.that(
            tuple((item.start_line, item.end_line) for item in statements),
            eq=expected_lines,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_import_inventory_keeps_repeated_native_declarations(
        mod_workspace: Path,
    ) -> None:
        """Reading a native import table does not organize or deduplicate it."""
        source = "import first_owner\nimport first_owner\nimport second_owner\n"
        with infra.rope_workspace(mod_workspace) as workspace:
            statements = u.Infra.source_import_statements(
                workspace.rope_project, source
            )
        tm.that(
            tuple(
                statement.import_info.get_import_statement() for statement in statements
            ),
            eq=("import first_owner", "import first_owner", "import second_owner"),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_composed_native_scan_preserves_provider_utils_and_local_shadows(
        mod_workspace: Path,
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """One invocation keeps provider bindings and local utilities separate."""
        rules: list[p.Infra.CodemodRule] = []
        rulesets: list[p.Infra.CodemodRuleset] = []
        for provider in ("left", "right"):
            catalog = tmp_path / "providers" / provider
            rule_directory = catalog / c.Infra.CODEMOD_RULE_DIRS_KEY
            utility_directory = catalog / c.Infra.CODEMOD_UTIL_DIRS_KEY
            rule_directory.mkdir(parents=True)
            utility_directory.mkdir()
            configuration = catalog / c.Infra.CODEMOD_CONFIG_FILENAME
            tm.ok(
                u.Cli.yaml_dump(
                    configuration,
                    {
                        c.Infra.CODEMOD_RULE_DIRS_KEY: [rule_directory.name],
                        c.Infra.CODEMOD_UTIL_DIRS_KEY: [utility_directory.name],
                    },
                )
            )
            tm.ok(
                u.Cli.yaml_dump(
                    utility_directory / f"shared{c.Infra.CODEMOD_RULE_SUFFIX}",
                    {
                        "id": "shared",
                        "language": "Python",
                        "rule": {"pattern": repr(provider)},
                    },
                )
            )
            tm.ok(
                u.Cli.yaml_dump(
                    rule_directory / f"global{c.Infra.CODEMOD_RULE_SUFFIX}",
                    {
                        "id": f"{provider}-global",
                        "language": "Python",
                        "severity": "error",
                        "rule": {"matches": "shared"},
                    },
                )
            )
            if provider == "left":
                tm.ok(
                    u.Cli.yaml_dump(
                        rule_directory / f"local{c.Infra.CODEMOD_RULE_SUFFIX}",
                        {
                            "id": f"{provider}-local",
                            "language": "Python",
                            "severity": "error",
                            "utils": {"shared": {"pattern": repr("local")}},
                            "rule": {"matches": "shared"},
                        },
                    )
                )
            selected = tm.ok(u.Infra.codemod_catalog_rules(provider, configuration))
            rules.extend(selected)
            rulesets.append(
                m.Infra.CodemodRuleset(
                    provider=provider,
                    config=configuration,
                    rule_ids=tuple(rule.id for rule in selected),
                    fixable_rule_ids=tuple(
                        rule.id for rule in selected if rule.fixable
                    ),
                )
            )
        plan = m.Infra.CodemodRulePlan.model_validate({
            "provider_order": (tuple(ruleset.provider for ruleset in rulesets)),
            "rules": (tuple(rules)),
            "rulesets": (tuple(rulesets)),
            "project_rule_ids": ({
                mod_workspace.resolve(): tuple(rule.id for rule in rules)
            }),
        })
        source = mod_workspace / "consumer.py"
        source.write_text("a = 'left'\nb = 'right'\nc = 'local'\n", encoding="utf-8")
        report = tm.ok(
            FlextInfraModGateEngine.scan(
                mod_workspace, fix=False, selection=plan, source_files=(source,)
            )
        )
        tm.that(capsys.readouterr().err.count(f"mod: start {c.Infra.SG} scan"), eq=1)
        tm.that(
            sorted((entry.rule_id, entry.text) for entry in report.entries),
            eq=[
                ("left-global", "'left'"),
                ("left-local", "'local'"),
                ("right-global", "'right'"),
            ],
        )
        duplicate_rules = tuple(
            rule.model_copy(update={"id": rules[0].id})
            if rule.provider == rules[-1].provider
            else rule
            for rule in rules
        )
        for index, conflicting in enumerate((
            m.Infra.CodemodRulePlan.model_validate({
                "provider_order": (plan.provider_order),
                "rules": (duplicate_rules),
                "rulesets": (plan.rulesets),
                "project_rule_ids": (plan.project_rule_ids),
            }),
            plan.model_copy(update={"rules": duplicate_rules}),
        )):
            destination = tmp_path / f"conflicting-native-{index}"
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="native codemod rule IDs"
            ):
                u.Infra.codemod_stage_scan_ruleset(conflicting, destination)
            tm.fail(destination.exists())
        before = tm.ok(u.Cli.atomic_read_binary_file_state(source, required=True))
        resource = rules[0].resource
        declaration = tm.ok(u.Cli.yaml_safe_load(resource))
        tm.ok(
            u.Cli.yaml_dump(
                resource,
                {**declaration, "rule": {"pattern": repr("changed")}},
            ),
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="elected codemod rule changed before projection"
        ):
            FlextInfraModGateEngine.scan(
                mod_workspace, fix=False, selection=plan, source_files=(source,)
            )
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(source, required=True)),
            eq=before,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_record_digest_and_operational_fields_fail_closed(
        mod_workspace: Path,
    ) -> None:
        """Complete native evidence refuses altered references and mismatched fields."""
        source = mod_workspace / "consumer.py"
        source.write_text(
            "def edge(value: str) -> str:\n    return str(value)\n",
            encoding="utf-8",
        )
        report = tm.ok(
            FlextInfraModGateEngine.scan(
                mod_workspace, fix=False, selection=("ban-pass-through-wrapper",)
            )
        )
        tm.that(report.findings, eq=1)
        finding = report.entries[0]
        with u.Infra.mod_native_readers(report.native_artifacts) as readers:
            raw = u.Infra.mod_native_payload(finding, readers)
            tm.that(raw["text"], eq=finding.text)
            corrupted = finding.model_copy(
                update={
                    "native_record": m.Infra.ModNativeRecord(
                        offset=finding.native_record.offset,
                        length=finding.native_record.length,
                        sha256=u.Cli.sha256_bytes(b"foreign record"),
                    ),
                }
            )
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="record digest"
            ):
                u.Infra.mod_native_payload(corrupted, readers)
            changed = finding.model_copy(update={"text": "foreign source"})
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="operational fields"
            ):
                u.Infra.mod_native_payload(changed, readers)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_report_requires_output_even_when_no_occurrences(
        mod_workspace: Path,
    ) -> None:
        """A zero report still records and authenticates the scanner's real output."""
        report = tm.ok(
            FlextInfraModGateEngine.scan(
                mod_workspace, fix=False, selection=("ban-pass-through-wrapper",)
            )
        )
        tm.that(report.findings, eq=0)
        tm.that(bool(report.native_artifacts))
        evidence = m.Infra.ModScanEvidence.model_validate_json(
            (mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH).read_bytes()
        )
        tm.that(evidence.native_artifacts, eq=report.native_artifacts)
        with u.Infra.mod_native_readers(evidence.native_artifacts) as readers:
            artifact = evidence.native_artifacts[0]
            tm.that(
                u.Cli.sha256_bytes(
                    readers[artifact.path].read_range(0, tm.not_none(artifact.size))
                ),
                eq=artifact.sha256,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_jsonl_preserves_large_unicode_record(mod_workspace: Path) -> None:
        """A real native record spanning read blocks retains complete evidence."""
        source = mod_workspace / "consumer.py"
        preamble = "from typing import Annotated\n\n"
        content = (
            'def edge(value: Annotated[str, "'
            + "é\u2028" * 600_000
            + '"]) -> str:\n    return str(value)\n'
        )
        source.write_text(preamble + content, encoding="utf-8")
        report = tm.ok(
            FlextInfraModGateEngine.scan(
                mod_workspace, fix=False, selection=("ban-pass-through-wrapper",)
            )
        )
        tm.that(report.findings, eq=1)
        finding = report.entries[0]
        tm.that(finding.text, eq=content.rstrip("\n"))
        with u.Infra.mod_native_readers(report.native_artifacts) as readers:
            native = u.Infra.mod_native_payload(finding, readers)
        tm.that(native["text"], eq=finding.text)
        tm.that(
            tm.not_none(finding.source_state).content,
            eq=(preamble + content).encode("utf-8"),
        )
        evidence = m.Infra.ModScanEvidence.model_validate_json(
            (mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH).read_bytes()
        )
        with u.Infra.mod_native_readers(evidence.native_artifacts) as readers:
            restored = u.Infra.mod_native_payload(evidence.entries[0], readers)
        tm.that(restored, eq=native)
        tm.that(evidence.native_artifacts, eq=report.native_artifacts)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_full_diagnostic_runs_one_native_scan(
        mod_workspace: Path, capsys: t.Tests.CaptureFixture[str]
    ) -> None:
        """The public whole-catalog summary consumes the existing scan receipt."""
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "ast",
            "--repository-root",
            str(mod_workspace),
        ])
        console = capsys.readouterr()
        evidence = m.Infra.ModScanEvidence.model_validate_json(
            (mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH).read_bytes()
        )
        tm.that(console.err.count(f"mod: start {c.Infra.SG} scan"), eq=1)
        if evidence.findings:
            tm.that(exit_code, ne=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_same_spelling_imports_keep_each_project_owner(tmp_path: Path) -> None:
        """Each project's same-spelling import resolves to its own real owner."""
        for name in ("left", "right"):
            project_root = u.Tests.mk_project(
                tmp_path,
                name,
                pyproject=f'[project]\nname = "{name}"\nversion = "0.1.0"\n',
                with_src=True,
            )
            owner = project_root / "owner.py"
            owner.write_text(f"class Public:\n    value = '{name}'\n", encoding="utf-8")
            consumer = project_root / "consumer.py"
            source = (
                "from __future__ import annotations\n"
                "from owner import Public\nvalue = Public\n"
            )
            consumer.write_text(source, encoding="utf-8")
            with u.Infra.open_project(project_root) as project:
                module = u.Infra.resolve_pymodule(
                    project,
                    u.Infra.require_file_resource(
                        project.get_resource(consumer.name), consumer
                    ),
                )
                tm.that(
                    u.Infra.name_definition_resource_path(
                        module, source.rindex("Public")
                    ),
                    eq=str(owner),
                )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("occurrences", [2, 96])
    def test_native_occurrences_share_authenticated_inputs(
        mod_workspace: Path, occurrences: int
    ) -> None:
        """Every occurrence shares one stored source input in both publications."""
        report, snapshot, source = (
            TestsFlextInfraModEvidenceInputs._scanned_shared_occurrences(
                mod_workspace, occurrences
            )
        )
        report = report.model_copy(
            update={
                "entries": tuple(
                    entry.model_copy(
                        update={
                            "source_state": None,
                            "classification": (
                                c.Infra.ModScanFindingClass.DEFERRED_SOURCE_DRIFT
                            ),
                            "actionable": False,
                        }
                    )
                    if index == occurrences - 1
                    else entry
                    for index, entry in enumerate(report.entries)
                )
            }
        )
        receipt = tm.ok(
            u.Infra.publish_mod_scan_evidence(
                mod_workspace,
                report,
                publication=m.Infra.ModScanPublication(
                    command=c.Infra.ModScanCommand.SCAN, scope=(str(source),)
                ),
            )
        )
        encoded = receipt.path.read_bytes()
        restored = m.Infra.ModScanEvidence.model_validate_json(encoded)
        source_state = tm.not_none(report.entries[0].source_state)
        content = _typings.FlextInfraTypesAdapters.STR.dump_json(
            _typings.FlextInfraTypesAdapters.STR.validate_python(
                source_state.model_dump(mode="json")["content"],
                strict=True,
            ),
        )
        tm.that(encoded.count(content), eq=1)
        tm.that(
            sum(state.path == source for state in restored.inputs.states),
            eq=1,
        )
        tm.that(u.Cli.sha256_bytes(encoded), eq=receipt.sha256)
        tm.that(restored.deferred, eq=1)
        for original, occurrence in zip(report.entries, restored.entries, strict=True):
            tm.that(occurrence.native_record, eq=original.native_record)
            tm.that(occurrence.source_state, eq=original.source_state)
            tm.that(occurrence.classification, eq=original.classification)
        TestsFlextInfraModEvidenceInputs._verified_nested_evidence(
            mod_workspace, receipt, restored
        )
        TestsFlextInfraModEvidenceInputs._rejected_tampered_evidence(restored, snapshot)

    @staticmethod
    def _scanned_shared_occurrences(
        mod_workspace: Path,
        occurrences: int,
    ) -> tuple[p.Infra.ModScanReport, p.Infra.CodemodBindingSnapshot, Path]:
        """Scan the shared-occurrence workspace with its authenticated input.

        Args:
            mod_workspace: The governed mod workspace root.
            occurrences: The expected native finding count.

        Returns:
            The scanned report, the snapshot of its source and the source path.

        """
        source = mod_workspace / "consumer.py"
        source.write_text(
            "# descriptor evidence sentinel\nfrom __future__ import annotations\n"
            + "".join(
                f"def call_{index}(value: str) -> str:\n    return str(value)\n"
                for index in range(occurrences)
            ),
            encoding="utf-8",
        )
        report = tm.ok(
            FlextInfraModGateEngine.scan(
                mod_workspace, fix=False, selection=("ban-pass-through-wrapper",)
            )
        )
        tm.that(report.findings, eq=occurrences)
        snapshot = m.Infra.CodemodBindingSnapshot(
            states=(
                m.Cli.AtomicFileState.model_validate(
                    tm.not_none(report.entries[0].source_state)
                ),
            )
        )
        return report, snapshot, source

    @staticmethod
    def _verified_nested_evidence(
        mod_workspace: Path,
        receipt: p.Infra.ModScanEvidenceReceipt,
        restored: p.Infra.ModScanEvidence,
    ) -> None:
        """Publish the evidence again and prove nested identity sharing.

        Args:
            mod_workspace: The governed mod workspace root.
            receipt: The original evidence publication receipt.
            restored: The restored evidence payload.

        """
        nested_path = tm.ok(
            u.Infra.publish_refactor_report_evidence(
                mod_workspace, receipt, relative_path=Path("nested-evidence.json")
            )
        )
        nested = m.Infra.ModScanEvidenceReceipt.model_validate_json(
            nested_path.read_bytes()
        )
        tm.that(nested.evidence, eq=restored)
        tm.that(nested.sha256, eq=u.Cli.sha256_bytes(nested.path.read_bytes()))
        indexed = {state.path: state for state in nested.evidence.inputs.states}
        for occurrence in nested.evidence.entries:
            if occurrence.source_path is not None:
                tm.that(occurrence.source_state is indexed[occurrence.source_path])

    @staticmethod
    def _rejected_tampered_evidence(
        restored: p.Infra.ModScanEvidence,
        snapshot: p.Infra.CodemodBindingSnapshot,
    ) -> None:
        """Reject every tampered evidence projection at its validation boundary.

        Args:
            restored: The restored evidence payload to tamper with.
            snapshot: The source snapshot whose duplicate states are invalid.

        """
        tampered = restored.model_copy(
            update={
                "entries": (
                    restored.entries[0].model_copy(
                        update={"source_path": Path("absent_source.py")}
                    ),
                    *restored.entries[1:],
                )
            }
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(KeyError) as missing:
            m.Infra.ModScanEvidence.model_validate_json(
                tampered.model_dump_json(round_trip=True)
            )
        tm.that(missing.value.args, eq=(Path("absent_source.py"),))
        for field in ("totals_by_repository", "totals_by_rule"):
            totals = dict(getattr(restored, field))
            totals[next(iter(totals))] += 1
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                m.ValidationError, match="totals differ"
            ):
                m.Infra.ModScanEvidence.model_validate_json(
                    restored.model_copy(update={field: totals}).model_dump_json(
                        round_trip=True
                    )
                )
        with flext_infra.FlextInfraTestRunner.nodes.raises(m.ValidationError):
            m.Infra.ModScanEvidence.model_validate_json(
                restored.model_copy(
                    update={
                        "schema_version": c.Infra.MOD_SCAN_REPORT_SCHEMA_VERSION - 1
                    }
                ).model_dump_json(round_trip=True)
            )
        with flext_infra.FlextInfraTestRunner.nodes.raises(m.ValidationError):
            m.Infra.CodemodBindingSnapshot(
                states=(
                    m.Cli.AtomicFileState.model_validate(snapshot.states[0]),
                    m.Cli.AtomicFileState.model_validate(
                        snapshot.states[0].model_copy(update={"content": b"changed"})
                    ),
                )
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_empty_scan_retains_zero_inventory(mod_workspace: Path) -> None:
        """An empty native result publishes a complete zero-count inventory."""
        source = mod_workspace / "consumer.py"
        source.write_text("value = 1\n", encoding="utf-8")
        report = tm.ok(
            FlextInfraModGateEngine.scan(
                mod_workspace, fix=False, selection=("ban-pass-through-wrapper",)
            )
        )
        tm.that(report.findings, eq=0)
        receipt = tm.ok(
            u.Infra.publish_mod_scan_evidence(
                mod_workspace,
                report,
                publication=m.Infra.ModScanPublication(
                    command=c.Infra.ModScanCommand.SCAN,
                    scope=(str(source),),
                    repositories=(mod_workspace.name,),
                    rule_ids=("ban-pass-through-wrapper",),
                ),
            )
        )
        restored = m.Infra.ModScanEvidence.model_validate_json(
            receipt.path.read_bytes()
        )
        tm.that(restored.entries, eq=())
        tm.that(restored.totals_by_repository, eq={mod_workspace.name: 0})
        tm.that(restored.totals_by_rule, eq={"ban-pass-through-wrapper": 0})

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_evidence_with_findings_round_trips_json(mod_workspace: Path) -> None:
        """Published evidence with native records is valid JSON on re-entry."""
        source = mod_workspace / "consumer.py"
        source.write_text(
            "def wrapper(value):\n    return value\n",
            encoding="utf-8",
        )
        report = tm.ok(
            FlextInfraModGateEngine.scan(
                mod_workspace, fix=False, selection=("ban-pass-through-wrapper",)
            )
        )
        tm.that(report.findings > 0, truth=True)
        receipt = tm.ok(
            u.Infra.publish_mod_scan_evidence(
                mod_workspace,
                report,
                publication=m.Infra.ModScanPublication(
                    command=c.Infra.ModScanCommand.SCAN,
                    scope=(str(source),),
                    repositories=(mod_workspace.name,),
                    rule_ids=("ban-pass-through-wrapper",),
                ),
            )
        )
        tm.ok(receipt.path.is_file())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_publication_removes_only_stale_unreferenced_artifacts(
        mod_workspace: Path,
    ) -> None:
        """Evidence keeps its own bytes and recent ones; older unreferenced go."""
        source = mod_workspace / "consumer.py"
        source.write_text("value = 1\n", encoding="utf-8")
        report = tm.ok(
            FlextInfraModGateEngine.scan(
                mod_workspace, fix=False, selection=("ban-pass-through-wrapper",)
            )
        )
        store = mod_workspace / c.Infra.MOD_NATIVE_ARTIFACT_RELATIVE_PATH
        store.mkdir(parents=True, exist_ok=True)
        stale, recent = store / "stale-unreferenced", store / "recent-unreferenced"
        stale.write_bytes(b"stale")
        recent.write_bytes(b"recent")
        active = store / "active-stage"
        active.mkdir()
        staged = active / "stdout"
        staged.write_bytes(b"retained")
        past = (
            stale.stat().st_mtime
            - config.Infra.mod_evidence.native_artifact_retention_seconds
            - 1
        )
        os.utime(stale, (past, past))
        os.utime(active, (past, past))
        receipt = tm.ok(
            u.Infra.publish_mod_scan_evidence(
                mod_workspace,
                report,
                publication=m.Infra.ModScanPublication(
                    command=c.Infra.ModScanCommand.SCAN,
                    scope=(str(source),),
                    repositories=(mod_workspace.name,),
                    rule_ids=("ban-pass-through-wrapper",),
                ),
            )
        )
        restored = m.Infra.ModScanEvidence.model_validate_json(
            receipt.path.read_bytes()
        )
        tm.fail(stale.exists())
        tm.ok(recent.exists())
        tm.that(staged.read_bytes(), eq=b"retained")
        tm.ok(all(artifact.path.exists() for artifact in restored.native_artifacts))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_published_evidence_revalidates_from_its_own_json() -> None:
        """Persisted evidence declares concrete models and round-trips as JSON."""
        digest = "0" * 64
        evidence = m.Infra.ModScanEvidence.model_validate({
            "schema_version": c.Infra.MOD_SCAN_REPORT_SCHEMA_VERSION,
            "inputs": {
                "states": (
                    {
                        "path": "/workspace/source.py",
                        "parent_device": 1,
                        "parent_inode": 2,
                        "mode": 0o600,
                        "device": 1,
                        "inode": 3,
                        "link_count": 1,
                        "content": b"value = 1\n",
                    },
                ),
            },
            "native_artifacts": (
                {
                    "path": "/workspace/native/records.jsonl",
                    "parent_device": 1,
                    "parent_inode": 2,
                    "mode": 0o600,
                    "device": 1,
                    "inode": 4,
                    "link_count": 1,
                    "size": 32,
                    "sha256": digest,
                    "version_key": [0],
                },
            ),
            "command": c.Infra.ModScanCommand.SCAN,
            "root": Path("/workspace"),
            "scope": ("source.py",),
            "entries": (
                {
                    "rule_file": "/workspace/rules/example.yml",
                    "rule_id": "example-rule",
                    "repository": "workspace",
                    "file": Path("source.py"),
                    "range": {"byteOffset": {"start": 0, "end": 9}},
                    "text": "value = 1",
                    "severity": "error",
                    "classification": c.Infra.ModScanFindingClass.ACTIONABLE,
                    "actionable": True,
                    "native_record": m.Infra.ModNativeRecord(
                        offset=0, length=9, sha256=digest
                    ),
                    "source_path": Path("/workspace/source.py"),
                    "native_artifact": 0,
                },
            ),
            "totals_by_class": {
                classification: 1
                if classification is c.Infra.ModScanFindingClass.ACTIONABLE
                else 0
                for classification in c.Infra.MOD_SCAN_CLASS_COUNT_FIELDS
            },
            "totals_by_repository": {"workspace": 1},
            "totals_by_rule": {"example-rule": 1},
        })
        published = evidence.model_dump_json(
            exclude=set(getattr(type(evidence), "model_computed_fields", ()))
        )
        restored = m.Infra.ModScanEvidence.model_validate_json(published)
        tm.that(restored, eq=evidence)
        tm.that(restored.native_artifacts[0].sha256, eq=digest)
        tm.that(restored.inputs.states[0].path, eq=Path("/workspace/source.py"))
