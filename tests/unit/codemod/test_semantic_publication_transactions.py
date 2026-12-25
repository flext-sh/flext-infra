"""Real public semantic publication, candidates and consumers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import hashlib
import sys
import threading
from collections.abc import Mapping, Sequence
from pathlib import Path

from tests import (
    FlextInfraCodemodSemanticApply,
    FlextInfraTestRunner,
    FlextInfraTransformersSemantic,
    FlextInfraWorkspaceNativeReference,
    c,
    infra,
    m,
    p,
    r,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraSemanticPublicationTransactions:
    """Publish semantic candidates atomically and prove the real public consumers."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_cold_public_cli_composes_semantic_ports_without_an_import_cycle() -> None:
        """A fresh native CLI process must finish API composition before dispatch."""
        u.Tests.run_native_callable(
            TestsFlextInfraSemanticPublicationTransactions._scenario_cold_cli
        )

    @staticmethod
    def _scenario_cold_cli() -> None:
        """Spawn retains the native thread hook and the real public capture graph."""
        reference = FlextInfraWorkspaceNativeReference
        tm.that(threading.excepthook is threading.__excepthook__, truth=True)
        selections = tm.ok(reference.producer_selections(threading.Thread.__init__, ()))
        before = tm.ok(reference.capture(selections))
        tm.ok(
            any(
                item.kind != "alias"
                and item.supplier == threading.excepthook.__module__
                and item.qualname == threading.excepthook.__qualname__
                for item in before.bindings
            )
        )
        result = tm.ok(u.Cli.run((sys.executable, "-I", "-m", "flext_infra", "--help")))
        tm.ok(u.Cli.process_succeeded(result.outcome))
        tm.ok(reference.compare(before, tm.ok(reference.capture(selections))))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_public_workspace_factory_preserves_selected_rope_root(
        tmp_path: Path,
    ) -> None:
        """The injected factory preserves the existing scoped workspace contract."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "consumer.py"
        source = "VALUE = 1\n"
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with infra.rope_workspace(root, root) as rope:
            tm.not_none(rope.module(path))
            tm.that(rope.source(path), eq=source)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_joint_phases_reconcile_an_unchanged_initializer_later_owned_by_lazy_init(
        self,
        mod_workspace: Path,
    ) -> None:
        """Joint phases reconcile an initializer that lazy init later owns.

        The unchanged initializer is reconciled against the declared exports.

        """
        u.Tests.run_native_callable(self._scenario_initializer_receipt, mod_workspace)

    @staticmethod
    def _scenario_initializer_receipt(mod_workspace: Path) -> None:
        """Keep the historical initializer proof while consuming declared exports."""
        package = mod_workspace / "src" / mod_workspace.name
        declaration = package / "service.py"
        original = (
            "class DeclaredService:\n"
            "    @staticmethod\n"
            "    def normalize(value: str) -> str:\n"
            "        return value.strip().lower()\n\n"
            "__all__ = ('DeclaredService',)\n"
        )
        declaration.write_text(original, encoding=c.DEFAULT_ENCODING)
        initializer = package / c.Infra.INIT_PY
        states = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
            for path in (declaration, initializer)
        )
        plans = tuple(
            m.Infra.CodegenFilePlan(
                project=mod_workspace,
                path=state.path,
                before=state,
                desired_content=(
                    original.replace(".lower()", ".upper()").encode(c.DEFAULT_ENCODING)
                    if state.path == declaration
                    else state.content
                ),
                desired_mode=state.mode,
            )
            for state in states
        )
        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_artifact_plans(
                plans,
                repository_root=mod_workspace,
                options=m.Infra.SemanticPublicationOptions(
                    projection_roots=(mod_workspace,),
                ),
            ),
        )
        output = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {mod_workspace.name} import DeclaredService; "
                        "assert DeclaredService.normalize(' live ') == 'LIVE'"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=mod_workspace,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(output.outcome))

    @FlextInfraTestRunner.nodes.mark.slow
    def test_artifact_publication_creates_absent_parent_directories(
        self,
        mod_workspace: Path,
    ) -> None:
        """Artifact publication creates the absent parents of a new destination."""
        u.Tests.run_native_callable(self._scenario_absent_parents, mod_workspace)

    @staticmethod
    def _scenario_absent_parents(mod_workspace: Path) -> None:
        """Publish a new nested module and import it through its real consumer."""
        publication = FlextInfraTransformersSemantic
        package = mod_workspace / "src" / mod_workspace.name
        target = package / "relocated" / "nested" / "service.py"
        source = (
            "class DeclaredService:\n"
            "    @staticmethod\n"
            "    def normalize(value: str) -> str:\n"
            "        return value.strip().upper()\n\n"
            "__all__ = ('DeclaredService',)\n"
        )
        plan = m.Infra.CodegenFilePlan(
            project=mod_workspace,
            path=target,
            before=tm.ok(u.Cli.atomic_read_binary_file_state(target)),
            desired_content=source.encode(c.DEFAULT_ENCODING),
            desired_mode=package.stat().st_mode & 0o666,
        )
        tm.ok(
            publication.publish_semantic_artifact_plans(
                (plan,),
                repository_root=mod_workspace,
                options=m.Infra.SemanticPublicationOptions(
                    projection_roots=(mod_workspace,),
                ),
            )
        )
        consumer = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {mod_workspace.name}.relocated.nested import "
                        "DeclaredService; "
                        "assert DeclaredService.normalize(' live ') == 'LIVE'"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=mod_workspace,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(consumer.outcome))
        # A new Python destination receives the declared full repair, so the
        # live bytes are the normalized view publication admitted.
        (normalized,) = tm.ok(u.Infra.normalized_codegen_changes((plan,)))
        tm.that(target.read_bytes(), eq=normalized.desired_content)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_artifact_publication_retires_old_package_with_its_move(
        self,
        mod_workspace: Path,
    ) -> None:
        """A package move retires the old module and publishes the new one together."""
        u.Tests.run_native_callable(self._scenario_retired_package, mod_workspace)

    @staticmethod
    def _scenario_retired_package(mod_workspace: Path) -> None:
        """The moved module imports through its real consumer; the old one is gone."""
        package = mod_workspace / c.Infra.DEFAULT_SRC_DIR / mod_workspace.name
        previous = package / "previous" / "service.py"
        current = package / "current" / previous.name
        previous.parent.mkdir()
        previous.write_text('VALUE = "previous"\n', encoding=c.DEFAULT_ENCODING)
        original = tm.ok(u.Cli.atomic_read_binary_file_state(previous, required=True))
        desired = 'VALUE = "current"\n'
        plans = (
            m.Infra.CodegenFilePlan(
                project=mod_workspace,
                path=previous,
                before=original,
                desired_content=None,
                desired_mode=None,
            ),
            m.Infra.CodegenFilePlan(
                project=mod_workspace,
                path=current,
                before=tm.ok(u.Cli.atomic_read_binary_file_state(current)),
                desired_content=desired.encode(c.DEFAULT_ENCODING),
                desired_mode=original.mode,
            ),
        )
        published = tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_artifact_plans(
                plans, repository_root=mod_workspace
            )
        )
        tm.that(set(published), eq={previous, current})
        tm.fail(previous.exists())
        tm.that(current.read_text(encoding=c.DEFAULT_ENCODING), eq=desired)
        consumer = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {package.name}.{current.parent.name}.service "
                        f"import VALUE; assert VALUE == {current.parent.name!r}"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=mod_workspace,
                    env={c.Infra.ORCHESTRATOR_ENV_PYTHONPATH: str(package.parent)},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(consumer.outcome))

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("unchanged", [False, True])
    def test_stub_retirement_and_consumer_annotations_publish_together(
        self,
        mod_workspace: Path,
        *,
        unchanged: bool,
    ) -> None:
        """An authenticated absent-state stub plan shares its consumer's group."""
        u.Tests.run_native_callable(
            self._scenario_stub_retirement,
            mod_workspace,
            unchanged=unchanged,
        )

    @staticmethod
    def _scenario_stub_retirement(mod_workspace: Path, *, unchanged: bool) -> None:
        """The staged real consumer runs without a retiring local stub."""
        package = mod_workspace / c.Infra.DEFAULT_SRC_DIR / mod_workspace.name
        source = package / "consumer.py"
        stub = source.with_suffix(".pyi")
        desired = "def normalize(value: str) -> str:\n    return value.strip()\n"
        source.write_text(
            desired
            if unchanged
            else desired.replace("value: str", "value").replace(" -> str", ""),
            encoding=c.DEFAULT_ENCODING,
        )
        stub.write_text(
            "def normalize(value: str) -> str: ...\n", encoding=c.DEFAULT_ENCODING
        )
        states = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
            for path in (source, stub)
        )
        plans = tuple(
            m.Infra.CodegenFilePlan(
                project=mod_workspace,
                path=state.path,
                before=state,
                desired_content=None
                if state.path == stub
                else desired.encode(c.DEFAULT_ENCODING),
                desired_mode=None if state.path == stub else state.mode,
            )
            for state in states
        )

        def validate(candidate_root: Path) -> p.Result[bool]:
            tm.fail((candidate_root / stub.relative_to(mod_workspace)).exists())
            consumer = tm.ok(
                u.Cli.run(
                    (
                        sys.executable,
                        "-c",
                        (
                            f"from {package.name}.consumer import normalize; assert "
                            f"normalize(' live ') == 'live'"
                        ),
                    ),
                    m.Cli.RunRequest(
                        cwd=candidate_root,
                        env={
                            c.Infra.ORCHESTRATOR_ENV_PYTHONPATH: str(
                                candidate_root / c.Infra.DEFAULT_SRC_DIR
                            ),
                        },
                    ),
                )
            )
            tm.ok(u.Cli.process_succeeded(consumer.outcome))
            return r[bool].ok(value=True)

        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_artifact_plans(
                plans,
                repository_root=mod_workspace,
                options=m.Infra.SemanticPublicationOptions(validator=validate),
            )
        )
        tm.fail(stub.exists())
        tm.that(source.read_text(encoding=c.DEFAULT_ENCODING), eq=desired)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_no_effect_publication_requires_true_acceptance(
        mod_workspace: Path,
    ) -> None:
        """A successful false result rejects publication without filesystem effects."""
        publication = FlextInfraTransformersSemantic
        before = TestsFlextInfraSemanticPublicationTransactions._worktree_effects(
            mod_workspace
        )
        calls = 0
        accepted = False

        def validate(_candidate_root: Path) -> p.Result[bool]:
            nonlocal calls
            calls += 1
            return r[bool].ok(accepted)

        rejected = publication.publish_semantic_file_plans(
            (),
            repository_root=mod_workspace,
            options=m.Infra.SemanticPublicationOptions(validator=validate),
        )
        tm.that(calls, eq=1)
        accepted = True
        published = publication.publish_semantic_file_plans(
            (),
            repository_root=mod_workspace,
            options=m.Infra.SemanticPublicationOptions(validator=validate),
        )
        tm.that(calls, eq=2)
        tm.that(
            TestsFlextInfraSemanticPublicationTransactions._worktree_effects(
                mod_workspace
            ),
            eq=before,
        )
        tm.that(tm.ok(published), eq=())
        tm.fail(rejected)

    @staticmethod
    def _worktree_effects(root: Path) -> tuple[tuple[Path, int, str | None], ...]:
        """Observe every working-tree path by mode and content digest.

        The mutation lease lives in Git storage by contract, so Git storage is
        not a publication effect. Digests keep a mismatch report bounded.

        Returns:
            The sorted path, mode and content digest of every worktree entry.

        """
        git_dir = tm.ok(
            u.Infra.git_mutation_scope(m.Infra.GitRepoRequest(repo_root=root))
        ).git_dir
        return tuple(
            (
                path,
                path.stat().st_mode,
                hashlib.sha256(path.read_bytes()).hexdigest()
                if path.is_file()
                else None,
            )
            for path in sorted(root.rglob("*"))
            if git_dir is None or not path.is_relative_to(git_dir)
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("raises", [False, True])
    def test_no_effect_publication_retains_validator_failure(
        mod_workspace: Path,
        *,
        raises: bool,
    ) -> None:
        """An explicit consumer rejection cannot become a no-effect success."""
        publication = FlextInfraTransformersSemantic
        path = mod_workspace / "consumer.py"
        source = 'raise RuntimeError("consumer rejected")\n'
        path.write_text(source, encoding="utf-8")
        failure = RuntimeError("consumer rejected")

        def reject(candidate_root: Path) -> p.Result[bool]:
            consumer = tm.ok(
                u.Cli.run(
                    (
                        sys.executable,
                        str(candidate_root / path.relative_to(mod_workspace)),
                    ),
                    m.Cli.RunRequest(check=False),
                )
            )
            tm.fail(u.Cli.process_succeeded(consumer.outcome))
            if raises:
                raise failure
            return r[bool].fail(str(failure), exception=failure)

        options = m.Infra.SemanticPublicationOptions(validator=reject)
        if raises:
            with FlextInfraTestRunner.nodes.raises(RuntimeError) as raised:
                publication.publish_semantic_file_plans(
                    (), repository_root=mod_workspace, options=options
                )
            tm.ok(raised.value is failure)
        else:
            rejected = publication.publish_semantic_file_plans(
                (), repository_root=mod_workspace, options=options
            )
            tm.fail(rejected, has=str(failure))
            tm.ok(rejected.exception is failure)
        tm.that(path.read_text(encoding="utf-8"), eq=source)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_unchanged_semantic_entry_has_no_effect(self, tmp_path: Path) -> None:
        """Without a semantic edit, a stale projection stays with its generator."""
        u.Tests.run_native_callable(self._scenario_unchanged_entry, tmp_path)

    @staticmethod
    def _scenario_unchanged_entry(tmp_path: Path) -> None:
        """An entry already in lawful form publishes nothing."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        u.Tests.provision_checkout(root)
        (package / "service.py").write_text(
            "class FlextTestProjectService:\n"
            '    """Lawful owner."""\n\n'
            '__all__ = ["FlextTestProjectService"]\n',
            encoding="utf-8",
        )
        (package / c.Infra.INIT_PY).write_text("", encoding="utf-8")
        before = {path: path.read_bytes() for path in package.rglob("*.py")}
        with infra.rope_workspace(root) as rope:
            applied = FlextInfraCodemodSemanticApply.apply(
                root, rope, workspace_factory=infra.rope_workspace
            )
        tm.that(tm.ok(applied), eq=False)
        tm.that({path: path.read_bytes() for path in before}, eq=before)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("rejected", [False, True])
    def test_changed_semantic_entry_validates_generated_public_consumer(
        self,
        tmp_path: Path,
        *,
        rejected: bool,
    ) -> None:
        """A changed semantic entry validates the generated public consumer.

        Neither the change nor its stale exports land without the gates.

        """
        u.Tests.run_native_callable(
            self._scenario_changed_entry,
            tmp_path,
            rejected=rejected,
        )

    @staticmethod
    def _scenario_changed_entry(tmp_path: Path, *, rejected: bool) -> None:
        """The real semantic entry cannot accept stale exports without its gates."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        tm.ok(u.Tests.provision_python_project_environment(root))
        checked_workspace = u.Tests.checked_rope_workspaces(root)
        notice = u.Infra.copyright_notice(root)
        path = package / "service.py"
        source = (
            f'"""Public candidate service.\n\n{notice}\n"""\n\n'
            "from __future__ import annotations\n\n\n"
            "class FlextTestProjectService:\n"
            '    """Execute the fixture consumer contract."""\n\n'
            + ('    STATE = int("consumer rejected")\n\n' if rejected else "")
            + "    @staticmethod\n"
            "    def execute() -> bool:\n"
            '        """Return the fixture service health.\n\n'
            "        Returns:\n"
            "            Whether the fixture service is healthy.\n\n"
            '        """\n'
            "        return healthy()\n\n\n"
            "def healthy() -> bool:\n"
            '    """Return the measured health.\n\n'
            "    Returns:\n"
            "        The measured health.\n\n"
            '    """\n'
            "    return True\n\n\n"
            '__all__ = ["FlextTestProjectService"]\n'
        )
        path.write_text(source, encoding="utf-8")
        initializer = package / c.Infra.INIT_PY
        initializer.write_text("", encoding="utf-8")
        original = initializer.read_bytes()
        reports = m.Infra.RunCommand(repository_root=root).reports_dir_path
        report_glob = f"*/{c.Infra.CHECK_REPORT_SARIF_FILENAME}"
        before_reports = frozenset(reports.glob(report_glob))
        with checked_workspace(root, None) as rope:
            result = FlextInfraCodemodSemanticApply.apply(
                root,
                rope,
                workspace_factory=checked_workspace,
            )
        if rejected:
            tm.fail(result)
        else:
            tm.ok(result)
        tm.that(initializer.read_bytes() != original, eq=not rejected)
        tm.that(path.read_text(encoding="utf-8") != source, eq=not rejected)
        consumer = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {package.name} import FlextTestProjectService; "
                        "assert FlextTestProjectService.execute()"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=root,
                    env={
                        c.Infra.ORCHESTRATOR_ENV_PYTHONPATH: str(package.parent),
                    },
                ),
            ),
        )
        tm.that(u.Cli.process_succeeded(consumer.outcome), eq=not rejected)
        TestsFlextInfraSemanticPublicationTransactions._assert_staged_gate_receipts(
            root,
            reports,
            sorted(frozenset(reports.glob(report_glob)) - before_reports),
            rejected=rejected,
        )

    @staticmethod
    def _assert_staged_gate_receipts(
        root: Path,
        reports: Path,
        report_paths: Sequence[Path],
        *,
        rejected: bool,
    ) -> None:
        """Staged gates retain producer receipts after candidate cleanup."""
        summaries = tuple(
            tm.not_none(
                m.Infra.SarifReport.model_validate_json(
                    report_path.read_bytes()
                ).properties
            )
            for report_path in report_paths
        )
        # The envelope preview reports beside the candidate; only the candidate
        # runs the fresh import of its public consumer.
        candidates = tuple(
            summary
            for summary in summaries
            if any(target.path != root for target in summary.targets)
            and any(c.Infra.FRESH_IMPORT in item.gates for item in summary.results)
        )
        tm.that(candidates, length_gte=1)
        for summary in candidates:
            tm.that(summary.global_targets, eq=None)
            for target in summary.targets:
                # The stage lives in the Git directory, never in the working tree.
                tm.that(target.path.parent, eq=root / c.Infra.GIT_DIR)
                tm.fail(target.path.exists())
                tm.that(target.source_identity, eq=None)
            for project in summary.results:
                for execution in project.gates.values():
                    receipt = tm.not_none(execution.raw_receipt)
                    tm.ok(receipt.is_file())
                    tm.ok(receipt.is_relative_to(reports))
        imports = tuple(
            project.gates[c.Infra.FRESH_IMPORT]
            for summary in candidates
            for project in summary.results
            if c.Infra.FRESH_IMPORT in project.gates
        )
        tm.that(imports, length_gte=1)
        tm.that(all(execution.result.passed for execution in imports), eq=not rejected)
        if rejected:
            tm.ok(
                any(
                    "consumer rejected"
                    in tm.not_none(execution.raw_receipt).read_text(
                        encoding=c.DEFAULT_ENCODING
                    )
                    for execution in imports
                )
            )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_publication_refreshes_warm_normalized_export_route(
        self,
        mod_workspace: Path,
    ) -> None:
        """Publication refreshes the warm normalized export route.

        A moved declaration routes identically in warm and fresh consumers.

        """
        u.Tests.run_native_callable(self._scenario_warm_exports, mod_workspace)

    @staticmethod
    def _scenario_warm_exports(mod_workspace: Path) -> None:
        """A moved declaration routes identically in warm and fresh consumers."""
        package = mod_workspace / c.Infra.DEFAULT_SRC_DIR / mod_workspace.name
        previous = package / "previous.py"
        current = package / "current.py"
        consumer_path = package / "consumer.py"
        for path, exported in ((previous, True), (current, False)):
            path.write_text(
                "class DeclaredService:\n"
                "    @staticmethod\n"
                "    def execute() -> str:\n"
                f"        return {path.stem!r}\n\n"
                f"__all__ = {['DeclaredService'] if exported else []!r}\n",
                encoding=c.DEFAULT_ENCODING,
            )
        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                (),
                repository_root=mod_workspace,
                options=m.Infra.SemanticPublicationOptions(
                    projection_roots=(mod_workspace,)
                ),
            ),
        )
        original_source = (
            f"from {package.name}.{previous.stem} import DeclaredService\n\n"
            "def run() -> str:\n"
            "    return DeclaredService.execute()\n"
        )
        warmed = tm.ok(
            u.Infra.normalize_import_source(
                project_root=mod_workspace,
                file_path=consumer_path,
                source=original_source,
            ),
        )
        tm.that(warmed, has=f"from {package.name} import DeclaredService\n")
        candidate = original_source.replace(previous.stem, current.stem)
        plans: list[p.Infra.SemanticFilePlan] = []
        for path in (previous, current):
            before = tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
            outgoing: Sequence[str] = ["DeclaredService"] if path == previous else []
            incoming: Sequence[str] = [] if path == previous else ["DeclaredService"]
            plans.append(
                m.Infra.SemanticFilePlan.model_validate({
                    "project": (mod_workspace),
                    "path": (path),
                    "before": (before),
                    "desired_content": (
                        tm
                        .not_none(before.content)
                        .decode(c.DEFAULT_ENCODING)
                        .replace(
                            f"__all__ = {outgoing!r}",
                            f"__all__ = {incoming!r}",
                        )
                        .encode(c.DEFAULT_ENCODING)
                    ),
                    "desired_mode": (before.mode),
                }),
            )

        def validate(candidate_root: Path) -> p.Result[bool]:
            candidate_consumer = candidate_root / consumer_path.relative_to(
                mod_workspace
            )
            normalized = tm.ok(
                u.Infra.normalize_import_source(
                    project_root=candidate_root,
                    file_path=candidate_consumer,
                    source=candidate,
                ),
                eq=warmed,
            )
            tm.ok(
                u.Infra.normalize_import_source(
                    project_root=candidate_root,
                    file_path=candidate_consumer,
                    source=normalized,
                ),
                eq=normalized,
            )
            fresh = tm.ok(
                u.Cli.run(
                    (
                        sys.executable,
                        "-c",
                        (
                            "from pathlib import Path\n"
                            "from flext_infra import u\n"
                            "normalized = u.Infra.normalize_import_source(\n"
                            f"    project_root=Path({str(candidate_root)!r}),\n"
                            f"    file_path=Path({str(candidate_consumer)!r}),\n"
                            f"    source={candidate!r},\n"
                            ").value\n"
                            f"assert normalized == {normalized!r}\n"
                            f"{normalized}\n"
                            f"assert run() == {current.stem!r}\n"
                        ),
                    ),
                    m.Cli.RunRequest(
                        cwd=candidate_root,
                        env={
                            c.Infra.ORCHESTRATOR_ENV_PYTHONPATH: str(
                                candidate_root
                                / package.parent.relative_to(mod_workspace)
                            ),
                        },
                    ),
                ),
            )
            tm.ok(u.Cli.process_succeeded(fresh.outcome))
            return r[bool].ok(value=True)

        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                plans,
                repository_root=mod_workspace,
                options=m.Infra.SemanticPublicationOptions(
                    projection_roots=(mod_workspace,), validator=validate
                ),
            ),
        )
        initializer = package / c.Infra.INIT_PY
        published = initializer.read_bytes()
        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                (),
                repository_root=mod_workspace,
                options=m.Infra.SemanticPublicationOptions(
                    projection_roots=(mod_workspace,), validator=validate
                ),
            ),
        )
        tm.that(initializer.read_bytes(), eq=published)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_projection_only_publication_serves_real_public_consumer(
        self,
        mod_workspace: Path,
    ) -> None:
        """A projection-only publication generates declared exports.

        Authored work in progress stays unchanged.

        """
        u.Tests.run_native_callable(self._scenario_projection_consumer, mod_workspace)

    @staticmethod
    def _scenario_projection_consumer(mod_workspace: Path) -> None:
        """Generate declared exports without changing authored WIP."""
        package = mod_workspace / "src" / mod_workspace.name
        declaration = package / "service.py"
        source = "class DeclaredService:\n    pass\n\n__all__ = ['DeclaredService']\n"
        declaration.write_text(source, encoding="utf-8")
        initializer = package / c.Infra.INIT_PY
        initializer.write_text("", encoding="utf-8")
        original = initializer.read_bytes()
        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                (),
                repository_root=mod_workspace,
                options=m.Infra.SemanticPublicationOptions(
                    projection_roots=(mod_workspace,)
                ),
            )
        )
        tm.that(initializer.read_bytes() != original, eq=True)
        consumer = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {mod_workspace.name} import DeclaredService; "
                        "assert isinstance(DeclaredService(), DeclaredService)"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=mod_workspace,
                    env={c.Infra.ORCHESTRATOR_ENV_PYTHONPATH: str(package.parent)},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(consumer.outcome))
        tm.that(declaration.read_text(encoding="utf-8"), eq=source)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("folder", [".", "_protocols"])
    def test_publication_refuses_a_new_import_cycle(
        self, mod_workspace: Path, folder: str
    ) -> None:
        """A part that reads the facade composing it is refused before any write."""
        u.Tests.run_native_callable(self._scenario_new_cycle, mod_workspace, folder)

    @staticmethod
    def _scenario_new_cycle(mod_workspace: Path, folder: str) -> None:
        """The facade already inherits the part; the second round edits the part."""
        source = mod_workspace / c.Infra.DEFAULT_SRC_DIR
        layer = source / mod_workspace.name / folder
        facade, part = layer / "plugin.py", layer / "_services" / "plugin.py"
        package = ".".join(layer.relative_to(source).parts)

        def publish(contents: Mapping[Path, str]) -> p.Result[tuple[Path, ...]]:
            return FlextInfraTransformersSemantic.publish_semantic_artifact_plans(
                tuple(
                    m.Infra.CodegenFilePlan(
                        project=mod_workspace,
                        path=path,
                        before=tm.ok(u.Cli.atomic_read_binary_file_state(path)),
                        desired_content=text.encode(c.DEFAULT_ENCODING),
                        desired_mode=0o644,
                    )
                    for path, text in contents.items()
                ),
                repository_root=mod_workspace,
                options=m.Infra.SemanticPublicationOptions(
                    projection_roots=(mod_workspace,)
                ),
            )

        declared = (
            'class PluginServices:\n    """Hold one part."""\n\n'
            '    kind = "part"\n\n\n__all__ = ("PluginServices",)\n'
        )
        tm.ok(
            publish({
                facade: (
                    f"from {package}._services import PluginServices\n\n\n"
                    'class PluginFacade(PluginServices):\n    """Compose it."""\n\n\n'
                    '__all__ = ("PluginFacade",)\n'
                ),
                part: declared,
            })
        )
        written = part.read_bytes()

        refusal = tm.fail(
            publish({
                part: f"from {package} import PluginFacade\n\n\n"
                + declared.replace('"part"', "PluginFacade.__name__")
            })
        )

        tm.that(refusal, has="new runtime import cycle")
        tm.that(refusal, has=f"{package}.plugin")
        tm.that(refusal, has=f"{package}._services.plugin")
        tm.that(part.read_bytes(), eq=written)
