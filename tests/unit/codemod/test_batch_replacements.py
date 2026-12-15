"""Public replacement transport preserves generator authority and exact CAS.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli, codemod
from tests import c, m, p, t, tm, u


class TestsFlextInfraBatchReplacements:
    """Only authenticated authored bytes may receive engine-proposed edits."""

    @staticmethod
    def _scanned_consumer(
        root: Path,
    ) -> tuple[p.Infra.ModScanReport, Path]:
        """Scan a real public consumer against a locally declared rewrite.

        Returns:
            The admitted report and its consumer path.

        """
        rule_name = "publish-consumer-value"
        u.Tests.declare_rules(
            root,
            {
                rule_name: (
                    f"id: {rule_name}\n"
                    "language: Python\n"
                    "severity: warning\n"
                    "rule:\n"
                    "  pattern: '\"before\"'\n"
                    "fix: '\"after\"'\n"
                ),
            },
        )
        stem = u.derive_class_stem(root.name.replace("_", "-"))
        consumer = root / "public_consumer.py"
        consumer.write_text(
            '"""Public value consumer."""\n'
            "from __future__ import annotations\n"
            "from typing import ClassVar\n\n"
            f"class {stem}Consumer:\n"
            '    """Own a value observed by a real process."""\n'
            '    value: ClassVar[str] = "before"\n\n'
            f"print({stem}Consumer.value)\n"
            f'__all__ = ["{stem}Consumer"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        report = tm.ok(
            codemod.FlextInfraModGateEngine.scan(
                root,
                fix=False,
                selection=(rule_name,),
            )
        )
        return report, consumer

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_admitted_report_publishes_the_real_consumer(mod_workspace: Path) -> None:
        """Reuse admitted bytes through the same public CAS publisher."""
        report, consumer = TestsFlextInfraBatchReplacements._scanned_consumer(
            mod_workspace
        )
        tm.ok(codemod.FlextInfraModGateEngine.apply_report(mod_workspace, report))
        output = tm.ok(
            u.Cli.run(
                (sys.executable, "-I", str(consumer)), m.Cli.RunRequest(check=False)
            )
        )
        tm.that(u.Cli.process_succeeded(output.outcome), eq=True, msg=output.stderr)
        tm.that(output.stdout.strip(), eq="after")
        published = consumer.read_bytes()
        tm.fail(codemod.FlextInfraModGateEngine.apply_report(mod_workspace, report))
        tm.that(consumer.read_bytes(), eq=published)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "mutation", ["source-change", "source-remove"]
    )
    def test_admitted_report_rejects_changed_destination(
        mod_workspace: Path,
        mutation: str,
    ) -> None:
        """A destination changed after scanning never receives stale replacements."""
        report, consumer = TestsFlextInfraBatchReplacements._scanned_consumer(
            mod_workspace
        )
        original = consumer.read_bytes()
        if mutation == "source-change":
            consumer.write_bytes(original + b"\n# changed consumer\n")
        else:
            consumer.unlink()
        before = consumer.read_bytes() if consumer.exists() else None
        tm.fail(codemod.FlextInfraModGateEngine.apply_report(mod_workspace, report))
        tm.that(
            consumer.read_bytes() if consumer.exists() else None,
            eq=before,
        )

    @staticmethod
    def _report(
        path: Path,
        content: bytes,
        *,
        generated: bool = False,
        replacement: bytes = b"after",
        matched: bytes = b"before",
    ) -> p.Infra.ModOccurrenceReport[p.Infra.ModOccurrence]:
        policy = path.parent / c.PYPROJECT_FILENAME
        if not policy.exists():
            policy.write_text(
                "[project]\nname = 'sample'\nversion = '1.0.0'\n"
                "[tool.ruff.lint]\nselect = ['F401', 'F821']\n",
            )
        path.write_bytes(content)
        state = tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
        start = content.index(matched)
        offsets: t.JsonDict = {"start": start, "end": start + len(matched)}
        finding = m.Infra.ModOccurrence.model_validate({
            "rule_file": str(path.parent / "rule.yaml"),
            "rule_id": "fixture-rewrite",
            "repository": path.parent.name,
            "file": path,
            "source_owner": "generator" if generated else "authored",
            "source_state": state,
            "range": {"byteOffset": offsets},
            "text": matched.decode(),
            "replacement": replacement.decode(),
            "actionable": True,
            "classification": c.Infra.ModScanFindingClass.ACTIONABLE,
            "replacement_offsets": m.Infra.ModReplacementOffsets.model_validate(
                offsets
            ),
        })
        return m.Infra.ModOccurrenceReport(
            files=frozenset({path}),
            entries=(finding,),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("first", "second", "expected"),
        [
            (b"abcdef", b"bcd", b'value = "left"\n'),
            (b"ab", b"ef", b'value = "leftcdright"\n'),
            (b"abcd", b"cdef", None),
            (b"abc", b"abc", None),
        ],
    )
    def test_native_replacements_preserve_nested_and_reject_conflicting_spans(
        self,
        tmp_path: Path,
        first: bytes,
        second: bytes,
        expected: bytes | None,
    ) -> None:
        """Compose independent native rules without silently losing a conflict."""
        root = u.Tests.git_repository(tmp_path)
        path = root / "subject.py"
        original = b'value = "abcdef"\n'
        report = self._report(path, original, matched=first, replacement=b"left")
        start = original.index(second)
        offsets: t.JsonDict = {"start": start, "end": start + len(second)}
        replacement_offsets = m.Infra.ModReplacementOffsets.model_validate(offsets)
        other = report.entries[0].model_copy(
            update={
                "rule_id": "second-native-rule",
                "text": second.decode(),
                "replacement": "right",
                "range": {"byteOffset": offsets},
                "replacement_offsets": replacement_offsets,
            }
        )
        report = report.model_copy(update={"entries": (*report.entries, other)})
        composed = codemod.FlextInfraModReplacements.compose(root, report)
        if expected is None:
            tm.fail(composed, has="native replacement")
            tm.fail(
                codemod.FlextInfraModReplacements.publish(root, report),
                has="native replacement",
            )
        else:
            plans = tm.ok(composed)
            tm.that(len(plans), eq=1)
            tm.that(plans[0].desired_content, eq=expected)
        tm.that(path.read_bytes(), eq=original)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_utf8_replacements_use_engine_byte_offsets(self, tmp_path: Path) -> None:
        """Test utf8 replacements use engine byte offsets."""
        root = u.Tests.git_repository(tmp_path)
        path = root / "subject.py"
        original = '# ação\nvalue = "before"\n'.encode()
        report = self._report(path, original)
        tm.ok(codemod.FlextInfraModReplacements.publish(root, report))
        tm.that(path.read_bytes(), eq=original.replace(b"before", b"after"))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_removed_references_leave_no_type_only_import_scaffold(
        self,
        tmp_path: Path,
    ) -> None:
        """Publishing a rewrite normalizes imports as well as formatting."""
        root = u.Tests.git_repository(tmp_path)
        path = root / "subject.py"
        original = (
            b"from __future__ import annotations\n\n"
            b"from typing import TYPE_CHECKING\n\n"
            b"if TYPE_CHECKING:\n    from pathlib import Path\n\n"
            b'value: Path = "before"\n__all__ = ("value",)\n'
        )
        report = self._report(path, original)
        statement = b'value: Path = "before"'
        start = original.index(statement)
        offsets: t.JsonDict = {"start": start, "end": start + len(statement)}
        finding = report.entries[0].model_copy(
            update={
                "text": statement.decode(),
                "replacement": 'value = "after"',
                "range": {"byteOffset": offsets},
                "replacement_offsets": m.Infra.ModReplacementOffsets.model_validate(
                    offsets
                ),
            }
        )
        report = report.model_copy(update={"entries": (finding,)})
        tm.ok(codemod.FlextInfraModReplacements.publish(root, report))
        tm.that(path.read_text(), lacks="TYPE_CHECKING")
        tm.that(path.read_text(), lacks="from pathlib import Path")
        tm.that(path.read_text(), has='value = "after"')
        tm.that(path.read_text(), has='__all__ = ("value",)')

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_existing_reexport_and_side_effect_import_survive_normalization(
        self,
        tmp_path: Path,
    ) -> None:
        """A fewer-findings cleanup never deletes an unchanged public binding."""
        root = u.Tests.git_repository(tmp_path)
        path = root / "subject.py"
        original = b'from pathlib import Path\nimport os\nvalue = "before"\n'
        tm.ok(
            codemod.FlextInfraModReplacements.publish(
                root,
                self._report(path, original),
            )
        )
        output = tm.ok(
            u.Cli.run([
                sys.executable,
                "-I",
                "-c",
                (
                    "import runpy; "
                    f"exports = runpy.run_path({str(path)!r}); "
                    "print(exports['Path']('survives')); print(exports['os'].name)"
                ),
            ])
        )
        tm.that(output.stdout, has="survives")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generator_findings_remain_visible_and_unmodified(
        self,
        tmp_path: Path,
    ) -> None:
        """Test generator findings remain visible and unmodified."""
        root = u.Tests.git_repository(tmp_path)
        path = root / "generated.py"
        original = b'value = "before"\n'
        report = self._report(path, original, generated=True)
        result = codemod.FlextInfraModReplacements.publish(root, report)
        tm.fail(result)
        tm.that(result.error, has=f"generator:{path}:fixture-rewrite")
        tm.that(report.findings, eq=1)
        tm.that(path.read_bytes(), eq=original)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("selected", [False, True])
    def test_generator_evidence_never_blocks_authored_rewrites(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
        *,
        selected: bool,
    ) -> None:
        """Generated findings block acceptance without blocking authored progress."""
        tm.ok(u.Tests.create_python_environment(mod_workspace))
        rule_id = "mixed-generator-boundary"
        u.Tests.declare_rules(
            mod_workspace,
            {
                rule_id: (
                    f"id: {rule_id}\nlanguage: Python\nseverity: warning\n"
                    'rule:\n  pattern: value = "before"\n'
                    'fix: value = "after"\n'
                ),
            },
        )
        stem = u.derive_class_stem(mod_workspace.name.replace("_", "-"))
        sources = {
            label: (
                (f"{c.Infra.AUTOGEN_HEADER}\n" if label == "generated" else "")
                + '"""Generator boundary fixture."""\n\n'
                + "from __future__ import annotations\n\n\n"
                + f"class {stem}{label.title()}:\n"
                + '    """Independent rewrite target."""\n\n'
                + '    value = "before"\n'
            )
            for label in ("authored", "generated")
        }
        for label, source in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(mod_workspace / f"{label}.py", source))
        applied = tm.ok(
            codemod.FlextInfraModGateEngine.scan(
                mod_workspace,
                fix=True,
                selection=(rule_id,) if selected else None,
            )
        )
        entries = tuple(entry for entry in applied.entries if entry.rule_id == rule_id)
        tm.that(len(entries), eq=2)
        tm.that({entry.source_owner for entry in entries}, eq={"authored", "generator"})
        tm.ok(all(entry.actionable for entry in entries))
        tm.that(
            all(
                entry.classification is c.Infra.ModScanFindingClass.ACTIONABLE
                for entry in entries
            ),
            eq=True,
        )
        receipt = m.Infra.ModScanEvidence.model_validate_json(
            (mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH).read_bytes(),
        )
        tm.that(receipt.command, eq=c.Infra.ModScanCommand.APPLY)
        tm.that(receipt.totals_by_rule[rule_id], eq=2)
        expected = tm.ok(
            u.Infra.publish_mod_scan_evidence(
                mod_workspace,
                applied,
                publication=m.Infra.ModScanPublication(
                    command=receipt.command, scope=receipt.scope
                ),
            )
        ).evidence
        tm.that(
            tuple(entry for entry in receipt.entries if entry.rule_id == rule_id),
            eq=tuple(entry for entry in expected.entries if entry.rule_id == rule_id),
        )
        authored = mod_workspace / "authored.py"
        generated = mod_workspace / "generated.py"
        tm.that(
            authored.read_text(encoding=c.DEFAULT_ENCODING),
            eq=sources["authored"].replace('value = "before"', 'value = "after"'),
        )
        tm.that(
            generated.read_bytes(), eq=sources["generated"].encode(c.DEFAULT_ENCODING)
        )
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "ast",
            "--repository-root",
            str(mod_workspace),
            "--apply",
        ])
        capture = capsys.readouterr()
        tm.that(exit_code, ne=0, msg=capture.out + capture.err)
        tm.that(capture.out + capture.err, lacks="fixed point verified")
        remaining = m.Infra.ModScanEvidence.model_validate_json(
            (mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH).read_bytes(),
        )
        blocking = tuple(
            entry for entry in remaining.entries if entry.rule_id == rule_id
        )
        tm.that(len(blocking), eq=1)
        tm.that(blocking[0].source_owner, eq="generator")
        tm.ok(blocking[0].actionable)
        tm.that(blocking[0].classification, eq=c.Infra.ModScanFindingClass.ACTIONABLE)
        tm.that(
            generated.read_bytes(), eq=sources["generated"].encode(c.DEFAULT_ENCODING)
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "changed",
        [b'value = "before"\n\n', b'value = "third-party"\n'],
    )
    def test_changed_source_is_not_overwritten(
        self,
        tmp_path: Path,
        changed: bytes,
    ) -> None:
        """Test changed source is not overwritten.

        A drifted source is deferred with a receipt: the publication succeeds
        for every authenticated file and the drifted bytes stay untouched —
        the next scan re-authenticates or stops reporting the finding.

        """
        root = u.Tests.git_repository(tmp_path)
        path = root / "subject.py"
        report = self._report(path, b'value = "before"\n')
        path.write_bytes(changed)
        tm.ok(codemod.FlextInfraModReplacements.publish(root, report))
        tm.that(path.read_bytes(), eq=changed)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_missing_actionable_snapshot_is_rejected(self, tmp_path: Path) -> None:
        """Test missing actionable snapshot is rejected."""
        root = u.Tests.git_repository(tmp_path)
        path = root / "subject.py"
        report = self._report(path, b'value = "before"\n')
        finding = report.entries[0].model_copy(update={"source_state": None})
        invalid = report.model_copy(update={"entries": (finding,)})
        tm.fail(codemod.FlextInfraModReplacements.publish(root, invalid))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("original", "replacement", "accepted"),
        [
            (b"value = before\n", c.ParserBooleanToken.ONE, True),
            (b"before = 1\nvalue = before\n", "after", False),
            (b"value = before\nvalue = missing\n", "1\n\n# shifted", True),
            (b"value = before\nvalue = before\n", "another_missing", False),
            (b"before = missing\n", "after = missing\npeer", False),
        ],
    )
    def test_ruff_occurrences_judge_normalized_candidate_before_publication(
        self,
        tmp_path: Path,
        original: bytes,
        replacement: str,
        *,
        accepted: bool,
    ) -> None:
        """Rule reductions and line shifts pass; new occurrence identities fail."""
        root = u.Tests.git_repository(tmp_path)
        (root / c.PYPROJECT_FILENAME).write_text(
            "[tool.ruff.lint]\nselect = ['F821']\n",
        )
        path = root / "subject.py"
        report = self._report(path, original)
        finding = report.entries[0].model_copy(update={"replacement": replacement})
        result = codemod.FlextInfraModReplacements.publish(
            root,
            report.model_copy(update={"entries": (finding,)}),
        )
        tm.that(result.success, eq=accepted)
        if accepted:
            tm.that(path.read_bytes(), ne=original)
        else:
            tm.that(result.error, has="F821")
            tm.that(path.read_bytes(), eq=original)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_one_regressive_rule_rejects_the_whole_candidate(
        self, tmp_path: Path
    ) -> None:
        """A valid peer rewrite never publishes ahead of a rejected rule."""
        root = u.Tests.git_repository(tmp_path)
        good = root / "a_good.py"
        bad = root / "z_bad.py"
        good_before = b'value = "before"\n'
        bad_before = b"before = 1\nvalue = before\n"
        accepted = self._report(good, good_before).entries[0]
        rejected = self._report(bad, bad_before).entries[0]
        result = codemod.FlextInfraModReplacements.publish(
            root,
            m.Infra.ModOccurrenceReport(
                entries=(accepted, rejected),
                files=frozenset({good, bad}),
            ),
        )
        tm.fail(result)
        tm.that(result.error, has="F821")
        tm.that(good.read_bytes(), eq=good_before)
        tm.that(bad.read_bytes(), eq=bad_before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_emptied_statement_publishes_formatter_clean_file(
        tmp_path: Path,
    ) -> None:
        """An emptied statement fix publishes skeleton-free, format-clean bytes.

        The remove-breakpoint-debugger-statement rule rewrites its match to
        ``""``; the byte-splice leaves the source line blank and the mod
        circuit enforces canonical formatting on the first pass after applying.
        """
        root = u.Tests.git_repository(tmp_path)
        path = root / "tests" / "unit" / "test_demo.py"
        (root / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'sample'\nversion = '1.0.0'\n"
            "[tool.ruff.lint]\nselect = ['F401', 'F821']\n",
        )
        path.parent.mkdir(parents=True)
        original = (
            b'"""Demo."""\n\nbreakpoint()\n\n\ndef t() -> None:\n    assert True\n'
        )
        path.write_bytes(original)
        state = tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
        statement = b"breakpoint()"
        start = original.index(statement)
        offsets: t.JsonDict = {"start": start, "end": start + len(statement)}
        finding = m.Infra.ModOccurrence.model_validate({
            "rule_file": str(root / "rule.yaml"),
            "rule_id": "remove-breakpoint-debugger-statement",
            "repository": root.name,
            "file": path,
            "source_owner": "authored",
            "source_state": state,
            "range": {"byteOffset": offsets},
            "text": statement.decode(),
            "replacement": "",
            "actionable": True,
            "classification": c.Infra.ModScanFindingClass.ACTIONABLE,
            "replacement_offsets": m.Infra.ModReplacementOffsets.model_validate(
                offsets
            ),
        })
        report = m.Infra.ModOccurrenceReport(
            files=frozenset({path}),
            entries=(finding,),
        )
        tm.ok(codemod.FlextInfraModReplacements.publish(root, report))
        tm.that(
            path.read_bytes(),
            eq=b'"""Demo."""\n\n\ndef t() -> None:\n    assert True\n',
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("replacement", "accepted"),
        [
            (b"from pathlib import Path\nvalue = Path('after')", True),
            (b"value = Path('after')", False),
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_candidate_owns_its_import_bindings(
        self, tmp_path: Path, replacement: bytes, *, accepted: bool
    ) -> None:
        """Publish complete imports; reject unbound names without invented bindings."""
        root = u.Tests.git_repository(tmp_path)
        path = root / "subject.py"
        original = b'value = "before"\n'
        report = self._report(
            path, original, matched=original.strip(), replacement=replacement
        )
        result = codemod.FlextInfraModReplacements.publish(root, report)
        tm.that(result.success, eq=accepted)
        if not accepted:
            tm.that(result.error, has="F821")
            tm.that(path.read_bytes(), eq=original)
            return
        published = path.read_bytes()
        tm.that(published.count(b"from pathlib import Path"), eq=1)
        tm.ok(u.Cli.run([sys.executable, "-I", str(path)]))
        tm.ok(codemod.FlextInfraModReplacements.publish(root, report))
        tm.that(path.read_bytes(), eq=published)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("seeded", [True, False])
    def test_admit_judges_seed_created_module_against_seed_bytes(
        tmp_path: Path, *, seeded: bool
    ) -> None:
        """A renamed module exists only in the seed; absent bytes stay refused."""
        root = u.Tests.git_repository(tmp_path)
        (root / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'sample'\nversion = '1.0.0'\n"
        )
        path = root / "config.py"
        absent = tm.ok(u.Cli.atomic_read_binary_file_state(path))
        desired = b'value = "after"\n'
        plan = m.Infra.SemanticFilePlan.model_validate({
            "project": (root),
            "path": (path),
            "before": (absent),
            "desired_content": (desired),
            "desired_mode": (0o644),
            "changes": (("fixture-rewrite",)),
        })
        created = {path: 'value = "before"\n'} if seeded else {}
        admitted = codemod.FlextInfraModReplacements.admit(root, (plan,), created)
        if seeded:
            tm.that(tm.ok(admitted)[0].desired_content, eq=desired)
        else:
            tm.fail(admitted, has="syntax candidate lacks authenticated bytes")
        tm.ok(not path.exists())
