"""Exercise the dependency-declaration gate through the public registry.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import sys
import venv
from importlib.metadata import distribution
from json import dumps
from pathlib import Path
from typing import ClassVar

from tests import (
    FlextInfraGateRegistry,
    FlextInfraRuntimeDependencyCollector,
    FlextInfraTestRunner,
    FlextInfraToolTablesPhase,
    c,
    config,
    m,
    p,
    t,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraDepsGate:
    """Undeclared imports fail at check time, never deep inside generation."""

    _INFRA_SOURCE: ClassVar[str] = "https://github.com/fixture-org/flext-infra.git"
    _SHIPPED_INFRA: ClassVar[str] = (
        "\n[tool.hatch.build.targets.wheel]\n"
        'only-include = ["src/fixturepkg", "infra"]\n'
        "\n[tool.hatch.build.targets.wheel.sources]\n"
        '"src/fixturepkg" = "fixturepkg"\ninfra = "infra"\n'
    )
    _SHIPPED_DATA: ClassVar[str] = (
        "\n[tool.hatch.build.targets.wheel]\n"
        'only-include = ["src/fixturepkg", "deploy/infra"]\n'
        "\n[tool.hatch.build.targets.wheel.sources]\n"
        '"src/fixturepkg" = "fixturepkg"\n'
        '"deploy/infra" = "fixturepkg/deploy/infra"\n'
    )

    @staticmethod
    def _ship_second_root(
        root: Path,
        declaration: str,
        directory: str,
        imports: str,
    ) -> None:
        """Write a second root and append the wheel declaration shipping it."""
        pyproject = root / c.PYPROJECT_FILENAME
        pyproject.write_text(
            pyproject.read_text(encoding="utf-8") + declaration,
            encoding="utf-8",
        )
        (root / directory).mkdir(parents=True)
        (root / directory / "deploy.py").write_text(imports, encoding="utf-8")

    @staticmethod
    def _project(tmp_path: Path, dependencies: str, imports: str) -> Path:
        root = tmp_path / "repository"
        (root / "src" / "fixturepkg").mkdir(parents=True)
        (root / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "fixture"\nversion = "0.1.0"\n'
            f"dependencies = [{dependencies}]\n"
            '[tool.deptry]\nknown_first_party = ["fixturepkg"]\n',
            encoding="utf-8",
        )
        (root / "src" / "fixturepkg" / "__init__.py").write_text(
            imports,
            encoding="utf-8",
        )
        return root

    @staticmethod
    def _dependency_inputs(root: Path) -> p.Infra.RuntimeDependencyInputs:
        """Capture a real installed supplier and a target-owned native lock input.

        Returns:
            Runtime dependency inputs binding the elected supplier to the
            target's own lock, metadata state and executed source.

        """
        artifact = distribution("requests")
        files = tm.not_none(artifact.files)
        metadata_path = next(
            Path(str(artifact.locate_file(item)))
            for item in files
            if item.name == "METADATA"
        )
        package = m.Infra.LockedPackage(
            name=tm.not_none(artifact.metadata["Name"]),
            version=artifact.version,
            source=m.Infra.LockedPackageSource(registry="https://pypi.org/simple"),
        )
        lock_path = root / c.Infra.UV_LOCK_FILENAME
        lock_path.write_text(
            u.Cli.toml_dumps(
                u.Cli.toml_document_from_mapping({
                    "version": 1,
                    "package": [package.model_dump(mode="json", exclude_none=True)],
                })
            ),
            encoding="utf-8",
        )
        return m.Infra.RuntimeDependencyInputs.model_validate({
            "target_root": (root),
            "python": (Path(sys.executable).absolute()),
            "lock": (
                u.Cli.atomic_read_binary_file_state(lock_path, required=True).unwrap()
            ),
            "providers": ((
                m.Infra.RuntimeDependencyProvider(
                    modules=tuple(
                        sorted({
                            item.parts[0]
                            for item in files
                            if len(item.parts) > 1 and item.parts[1] == "__init__.py"
                        })
                    ),
                    package=package,
                    requirement=f"{package.name}>={package.version}",
                    inputs=(
                        u.Cli.atomic_read_binary_file_state(
                            metadata_path, required=True
                        ).unwrap(),
                    ),
                ),
            )),
            "development_only": (()),
            "invoked_executables": (()),
            "loaded_plugins": (()),
            "declared_runtime_requirements": (()),
            "inputs": ((
                u.Cli.atomic_read_binary_file_state(
                    root / "src" / "fixturepkg" / "__init__.py",
                    required=True,
                ).unwrap(),
            )),
        })

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_undeclared_import_blocks_at_check_time(tmp_path: Path) -> None:
        """An import the dependency list never declares is a loud finding."""
        root = TestsFlextInfraDepsGate._project(
            tmp_path,
            '"pyyaml>=6"',
            "import requests\n\n\ndef handler() -> int:\n"
            "    return len(requests.get)\n",
        )
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(c.Infra.DEPS, root),
        )
        result = gate.check(
            root,
            m.Infra.GateContext(repository_root=root, reports_dir=tmp_path / "reports"),
        )

        tm.fail(result.result.passed)
        tm.that(result.outcome, eq=c.Infra.ToolOutcome.FINDINGS)
        tm.that(
            result.issues, truth=True, msg="undeclared import must produce an issue"
        )
        tm.that(
            result.issues[0].code.startswith(f"{c.Infra.DEPS}-"),
            eq=True,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_declared_imports_pass_the_gate(tmp_path: Path) -> None:
        """A checkout whose imports the dependency list declares stays green."""
        root = TestsFlextInfraDepsGate._project(
            tmp_path,
            '"pyyaml>=6", "requests>=2"',
            "import requests\nimport yaml\n\n\ndef handler() -> str:\n"
            "    return yaml.safe_dump(requests.models.__name__)\n",
        )
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(c.Infra.DEPS, root),
        )
        result = gate.check(
            root,
            m.Infra.GateContext(repository_root=root, reports_dir=tmp_path / "reports"),
        )

        tm.ok(result.result.passed)
        tm.that(result.outcome, eq=c.Infra.ToolOutcome.CLEAN)
        tm.that(result.issues, eq=())
        tm.fail((root / ".reports").exists())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_fix_requires_target_supplier_provenance(tmp_path: Path) -> None:
        """A native finding cannot authorize an ambient dependency repair."""
        root = TestsFlextInfraDepsGate._project(tmp_path, "", "import requests\n")
        pyproject = root / c.PYPROJECT_FILENAME
        before = pyproject.read_bytes()
        gate = tm.not_none(FlextInfraGateRegistry.default().create(c.Infra.DEPS, root))

        result = gate.fix(
            root,
            m.Infra.GateContext(
                repository_root=root,
                reports_dir=tmp_path / "reports",
                apply_fixes=True,
            ),
        )

        tm.that(result.outcome, eq=c.Infra.ToolOutcome.ERROR)
        tm.fail(result.result.passed)
        tm.that(pyproject.read_bytes(), eq=before)
        tm.that(
            any(issue.code.startswith(f"{c.Infra.DEPS}-") for issue in result.issues),
            truth=True,
        )
        tm.that(result.raw_output, has="selected interpreter")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_capture_rejects_an_existing_report(tmp_path: Path) -> None:
        """Checking and detection share one fresh native report contract."""
        root = TestsFlextInfraDepsGate._project(
            tmp_path,
            '"pyyaml>=6", "requests>=2"',
            "import requests\nimport yaml\n",
        )
        report_path = tmp_path / "native-deptry.json"
        scan = u.Infra.capture_deptry_scan(
            root,
            Path(sys.executable).parent,
            config_path=root / c.PYPROJECT_FILENAME,
            json_output_path=report_path,
        ).unwrap()
        before = report_path.read_bytes()

        reused = u.Infra.capture_deptry_scan(
            root,
            Path(sys.executable).parent,
            config_path=root / c.PYPROJECT_FILENAME,
            json_output_path=report_path,
        )

        tm.ok(u.Cli.process_succeeded(scan.native.outcome))
        tm.that(scan.report.root, eq=())
        tm.that(
            tuple(source.root.path for source in scan.source),
            eq=(root / c.Infra.DEFAULT_SRC_DIR,),
        )
        tm.that(scan.report_sha256, eq=u.Cli.sha256_bytes(before))
        tm.ok(reused.failure)
        tm.that(reused.error, has="already exists")
        tm.that(report_path.read_bytes(), eq=before)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("declaration", "directory", "roots", "unused"),
        [
            (
                "",
                "infra",
                (c.Infra.DEFAULT_SRC_DIR,),
                ("pyyaml", "requests"),
            ),
            (
                _SHIPPED_INFRA,
                "infra",
                ("infra", c.Infra.DEFAULT_SRC_DIR),
                ("pyyaml",),
            ),
            (
                _SHIPPED_DATA,
                "deploy/infra",
                ("deploy/infra", c.Infra.DEFAULT_SRC_DIR),
                ("pyyaml",),
            ),
        ],
        ids=["undeclared", "namespace", "relocated-data"],
    )
    def test_native_scan_covers_every_declared_wheel_root(
        tmp_path: Path,
        declaration: str,
        directory: str,
        roots: t.StrTuple,
        unused: t.StrTuple,
    ) -> None:
        """Imports in every shipped root count; unshipped siblings stay outside."""
        root = TestsFlextInfraDepsGate._project(
            tmp_path,
            '"pyyaml>=6", "requests>=2"',
            "import os\n",
        )
        TestsFlextInfraDepsGate._ship_second_root(
            root,
            declaration,
            directory,
            "import requests\n",
        )
        ((root / directory).parent / "unshipped.py").write_text(
            "import yaml\n",
            encoding="utf-8",
        )

        scan = u.Infra.capture_deptry_scan(
            root,
            Path(sys.executable).parent,
            config_path=root / c.PYPROJECT_FILENAME,
            json_output_path=tmp_path / "native.json",
        ).unwrap()

        tm.that(
            tuple(source.root.path for source in scan.source),
            eq=tuple(root / item for item in roots),
        )
        # Each root holds exactly one module; the unshipped sibling is not one.
        tm.that(scan.scanned_files, eq=len(roots))
        tm.that(
            tuple(
                sorted(
                    item.module
                    for item in scan.report.root
                    if item.error.code == c.Infra.DEPTRY_UNUSED_DEPENDENCY_CODE
                )
            ),
            eq=unused,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("excluded", [False, True])
    def test_native_capture_requires_executed_sources(
        tmp_path: Path, *, excluded: bool
    ) -> None:
        """An empty tree and native exclusions cannot produce a clean receipt."""
        root = TestsFlextInfraDepsGate._project(tmp_path, "", "import os\n")
        if excluded:
            pyproject = root / c.PYPROJECT_FILENAME
            pyproject.write_text(
                pyproject.read_text(encoding="utf-8") + 'exclude = ["src/.*"]\n',
                encoding="utf-8",
            )
        else:
            (root / "src" / "fixturepkg" / "__init__.py").unlink()

        scan = u.Infra.capture_deptry_scan(
            root,
            Path(sys.executable).parent,
            config_path=root / c.PYPROJECT_FILENAME,
            json_output_path=tmp_path / "empty-native.json",
        )

        tm.ok(scan.failure)
        tm.that(scan.error, has="native scan coverage")
        tm.that(scan.error, has="Scanning 0 file")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_development_only_supplier_requires_consumer_rewire(tmp_path: Path) -> None:
        """Identity stays present while its contract forbids runtime promotion.

        A development-only supplier cannot become a runtime requirement, so
        the repair refuses the unresolved import before any publication and
        the check keeps reporting it until the consumer is rewired.
        """
        root = TestsFlextInfraDepsGate._project(tmp_path, "", "import requests\n")
        inputs = TestsFlextInfraDepsGate._dependency_inputs(root)
        provider = inputs.providers[0]
        inputs = inputs.model_copy(update={"development_only": (provider.requirement,)})
        pyproject = root / c.PYPROJECT_FILENAME
        pyproject.write_text(
            pyproject.read_text(encoding="utf-8")
            + f"\n[dependency-groups]\ndev = [{dumps(provider.requirement)}]\n",
            encoding="utf-8",
        )
        before = pyproject.read_bytes()
        before_lock = inputs.lock.path.read_bytes()
        gate = tm.not_none(FlextInfraGateRegistry.default().create(c.Infra.DEPS, root))
        context = m.Infra.GateContext.model_validate({
            "repository_root": root,
            "reports_dir": tmp_path / "reports",
            "apply_fixes": True,
            "runtime_dependency_inputs": inputs,
        })

        with FlextInfraTestRunner.nodes.raises(
            RuntimeError,
            match="runtime import requires one authored, installed, locked supplier",
        ) as rejected:
            gate.fix(root, context)
        checked = gate.check(root, context)

        tm.that(
            str(rejected.value),
            eq=(
                "Cannot unwrap failed result: runtime import requires one authored, "
                "installed, locked supplier: requests"
            ),
        )
        tm.that(checked.outcome, eq=c.Infra.ToolOutcome.FINDINGS)
        tm.fail(checked.result.passed)
        tm.ok(any(issue.code.endswith("DEP004") for issue in checked.issues))
        tm.that(pyproject.read_bytes(), eq=before)
        tm.that(inputs.lock.path.read_bytes(), eq=before_lock)
        tm.that(inputs.providers, eq=(provider,))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_fix_preserves_authored_requirement_policy_and_lock(tmp_path: Path) -> None:
        """Real deptry promotes exact authored extras and markers, then converges."""
        root = TestsFlextInfraDepsGate._project(tmp_path, "", "import requests\n")
        inputs = TestsFlextInfraDepsGate._dependency_inputs(root)
        supplier = inputs.providers[0]
        authored = (
            f"{supplier.package.name}[socks]>={supplier.package.version};"
            " python_version > '0'"
        )
        pyproject = root / c.PYPROJECT_FILENAME
        pyproject.write_text(
            pyproject.read_text(encoding="utf-8")
            + f"\n[dependency-groups]\ndev = [{dumps(authored)}]\n",
            encoding="utf-8",
        )
        before_lock = inputs.lock.path.read_bytes()
        gate = tm.not_none(FlextInfraGateRegistry.default().create(c.Infra.DEPS, root))
        context = m.Infra.GateContext.model_validate({
            "repository_root": root,
            "reports_dir": tmp_path / "reports",
            "apply_fixes": True,
            "runtime_dependency_inputs": inputs,
        })

        repaired = gate.fix(root, context)
        after = pyproject.read_bytes()
        tm.that(len(tuple((tmp_path / "reports").rglob("*.json"))), eq=1)
        verified = gate.check(
            root,
            m.Infra.GateContext(
                repository_root=root,
                reports_dir=tmp_path / "verification",
            ),
        )
        repeated = gate.fix(root, context)

        tm.that(repaired.outcome, eq=c.Infra.ToolOutcome.CLEAN)
        tm.that(verified.outcome, eq=c.Infra.ToolOutcome.CLEAN)
        tm.that(repeated.outcome, eq=c.Infra.ToolOutcome.CLEAN)
        tm.that(
            u.Tests.toml_strings_at(after.decode("utf-8"), "project", "dependencies"),
            eq=(authored,),
        )
        tm.that(
            u.Tests.toml_strings_at(after.decode("utf-8"), "dependency-groups", "dev"),
            eq=(authored,),
        )
        tm.that(pyproject.read_bytes(), eq=after)
        tm.that(inputs.lock.path.read_bytes(), eq=before_lock)
        tm.that(len(tuple((tmp_path / "reports").rglob("*.json"))), eq=2)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("invoked", [False, True])
    def test_executable_only_dependency_stays_runtime(
        tmp_path: Path,
        *,
        invoked: bool,
    ) -> None:
        """A dependency used only through its console script is never demoted."""
        name = distribution("deptry").metadata["Name"]
        root = TestsFlextInfraDepsGate._project(tmp_path, dumps(name), "")
        inputs = TestsFlextInfraDepsGate._dependency_inputs(root).model_copy(
            update={"invoked_executables": (name,) if invoked else ()},
        )
        scan = u.Infra.capture_deptry_scan(
            root,
            Path(sys.executable).parent,
            config_path=root / c.PYPROJECT_FILENAME,
            json_output_path=tmp_path / "native.json",
        ).unwrap()
        plan = u.Infra.runtime_dependency_plan(scan, inputs).unwrap()
        tm.that(plan.dependencies, eq=(name,) if invoked else ())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("loaded", [False, True])
    def test_pytest_plugin_only_dependency_stays_runtime(
        tmp_path: Path,
        *,
        loaded: bool,
    ) -> None:
        """A dependency pytest only autoloads is never pruned (flext-czazx)."""
        plugin = distribution("pytest-timeout")
        name = plugin.metadata["Name"]
        identity = u.Infra.distribution_identity(name)
        root = TestsFlextInfraDepsGate._project(tmp_path, dumps(name), "")
        loaded_plugins = (
            FlextInfraRuntimeDependencyCollector.pytest_plugin_distributions({
                identity: plugin
            })
            if loaded
            else ()
        )
        tm.that(loaded_plugins, eq=(identity,) if loaded else ())
        inputs = TestsFlextInfraDepsGate._dependency_inputs(root).model_copy(
            update={"loaded_plugins": loaded_plugins},
        )
        scan = u.Infra.capture_deptry_scan(
            root,
            Path(sys.executable).parent,
            config_path=root / c.PYPROJECT_FILENAME,
            json_output_path=tmp_path / "native.json",
        ).unwrap()
        plan = u.Infra.runtime_dependency_plan(scan, inputs).unwrap()
        tm.that(plan.dependencies, eq=(name,) if loaded else ())

    @staticmethod
    def _flext_line_project(
        tmp_path: Path,
        pinned: str,
        consumer_branch: str | None = None,
    ) -> tuple[Path, str]:
        """Write a consumer declaring the infra source on the fleet FLEXT line.

        ``consumer_branch`` overrides the consumer's own integration branch in
        its ``config/codegen.yaml``; the FLEXT line stays the fleet line.

        Returns:
            The project root and the FLEXT line it consumes.

        """
        line = config.Infra.codegen.branch_policy.integration_branch
        infra = f"flext-infra @ git+{TestsFlextInfraDepsGate._INFRA_SOURCE}@{line}"
        root = TestsFlextInfraDepsGate._project(
            tmp_path, f"{dumps(pinned)}, {dumps(infra)}", ""
        )
        policy = (
            ""
            if consumer_branch is None
            else f"    branch_policy:\n      integration_branch: {consumer_branch}\n"
        )
        (root / "config").mkdir()
        (root / "config" / "codegen.yaml").write_text(
            f"Infra:\n  codegen:\n{policy}" if policy else "Infra:\n  codegen: {}\n",
            encoding="utf-8",
        )
        flext_line = (
            u.Infra
            .flext_integration_line(
                codegen=u.Infra.load_codegen_inputs(root).unwrap().spec,
                repository_root=root,
            )
            .unwrap()
            .branch
        )
        return root, flext_line

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "candidate_selector",
        [None, "rev", "branch", "tag", "tag-on-line", "git-only", "ambiguous-source"],
        ids=[
            "global",
            "candidate-rev",
            "candidate-branch",
            "candidate-tag",
            "tag-on-line",
            "git-only",
            "ambiguous-source",
        ],
    )
    def test_internal_reference_off_the_line_is_flagged_and_fixed(
        tmp_path: Path,
        monkeypatch: t.Tests.MonkeyPatch,
        *,
        candidate_selector: str | None,
    ) -> None:
        """Align ordinary sources without rewriting an exact local candidate."""
        if candidate_selector in {"tag-on-line", "git-only"}:
            TestsFlextInfraDepsGate._check_native_source_off_line(
                tmp_path, tagged=candidate_selector == "tag-on-line"
            )
            return
        if candidate_selector == "ambiguous-source":
            TestsFlextInfraDepsGate._check_ambiguous_sources()
            return
        source = "https://github.com/fixture-org/flext-fixture.git"
        sibling = "https://github.com/fixture-org/flext-sibling.git"
        commit = "a" * 40
        pinned = f"flext-fixture @ git+{source}@{commit}"
        root, integration = TestsFlextInfraDepsGate._flext_line_project(
            tmp_path, pinned
        )
        monkeypatch.delenv(config.Infra.codegen.make.ci.variable, raising=False)
        monkeypatch.delenv(config.Infra.codegen.make.ci.remote_variable, raising=False)
        if candidate_selector is not None:
            (root / "config" / "codegen.local.yaml").write_text(
                "Infra:\n  codegen:\n    repository:\n      candidate_dependencies:\n"
                f"      - distribution: flext-fixture\n        url: {source}\n"
                f"        commit: {commit}\n",
                encoding=c.DEFAULT_ENCODING,
            )
        pyproject = root / c.PYPROJECT_FILENAME
        key = candidate_selector or "branch"
        reference = (
            commit if candidate_selector is not None else f"{integration}-retired"
        )
        overrides = dumps([pinned, f"flext-sibling @ git+{sibling}@{commit}"])
        pyproject.write_text(
            pyproject.read_text(encoding="utf-8")
            + f"\n[tool.uv]\noverride-dependencies = {overrides}\n"
            f'\n[tool.uv.sources.flext-fixture]\ngit = "{source}"\n'
            f'{key} = "{reference}"\n',
            encoding="utf-8",
        )
        infra_source = TestsFlextInfraDepsGate._INFRA_SOURCE
        gate = tm.not_none(FlextInfraGateRegistry.default().create(c.Infra.DEPS, root))
        checked = gate.check(
            root,
            m.Infra.GateContext(repository_root=root, reports_dir=tmp_path / "check"),
        )
        tm.fail(checked.result.passed)
        expected = (
            pinned
            if candidate_selector is not None
            else f"flext-fixture @ git+{source}@{integration}"
        )
        tm.that(
            any(
                issue.code == f"{c.Infra.DEPS}-internal-ref" for issue in checked.issues
            ),
            truth=True,
        )
        gate.fix(
            root,
            m.Infra.GateContext(
                repository_root=root,
                reports_dir=tmp_path / "fix",
                apply_fixes=True,
            ),
        )
        tm.that(
            u.Tests.toml_strings_at(
                (root / c.PYPROJECT_FILENAME).read_text(encoding="utf-8"),
                "project",
                "dependencies",
            ),
            eq=(
                expected,
                f"flext-infra @ git+{infra_source}@{integration}",
            ),
        )
        native = u.Cli.toml_mapping_path(
            u.Cli.toml_read_json(pyproject).unwrap(),
            ("tool", "uv", "sources", "flext-fixture"),
        )
        tm.that(
            dict(tm.not_none(native)),
            eq=(
                {"git": source, "rev": commit}
                if key == "rev"
                else {"git": source, "branch": integration}
            ),
        )
        tm.that(
            u.Tests.toml_strings_at(
                pyproject.read_text(encoding="utf-8"),
                "tool",
                "uv",
                "override-dependencies",
            ),
            eq=(expected, f"flext-sibling @ git+{sibling}@{integration}"),
        )
        if candidate_selector is not None:
            TestsFlextInfraDepsGate._check_candidate_scopes(root, tmp_path, monkeypatch)

    @staticmethod
    def _check_candidate_scopes(
        root: Path, tmp_path: Path, monkeypatch: t.Tests.MonkeyPatch
    ) -> None:
        """Allow the local candidate while preserving the CI and global verdicts."""
        gate = tm.not_none(FlextInfraGateRegistry.default().create(c.Infra.DEPS, root))
        context = m.Infra.GateContext(
            repository_root=root, reports_dir=tmp_path / "check-local"
        )
        marker = f"{c.Infra.DEPS}-internal-ref"
        local = gate.check(root, context)
        tm.that(any(issue.code == marker for issue in local.issues), eq=False)
        ci = config.Infra.codegen.make.ci
        monkeypatch.setenv(ci.variable, ci.value)
        remote = gate.check(root, context)
        tm.that(any(issue.code == marker for issue in remote.issues), eq=True)
        monkeypatch.delenv(ci.variable)
        (root / "config" / "codegen.local.yaml").unlink()
        global_check = gate.check(root, context)
        tm.that(any(issue.code == marker for issue in global_check.issues), eq=True)

    @staticmethod
    def _check_native_source_off_line(tmp_path: Path, *, tagged: bool) -> None:
        """A tag or the remote's default branch must be aligned for internal use."""
        source = "https://github.com/fixture-org/flext-fixture.git"
        external = "https://github.com/fixture-org/ordinary-fixture.git"
        line = config.Infra.codegen.branch_policy.integration_branch
        root, integration = TestsFlextInfraDepsGate._flext_line_project(
            tmp_path, f"flext-fixture @ git+{source}@{line}"
        )
        pyproject = root / c.PYPROJECT_FILENAME
        selector = f'tag = "{integration}"\n' if tagged else ""
        with pyproject.open("a", encoding=c.DEFAULT_ENCODING) as stream:
            stream.write(
                f'\n[tool.uv.sources.flext-fixture]\ngit = "{source}"\n'
                f"{selector}"
                f'\n[tool.uv.sources.ordinary-fixture]\ngit = "{external}"\n'
                f"{selector}"
            )
        gate = tm.not_none(FlextInfraGateRegistry.default().create(c.Infra.DEPS, root))
        context = m.Infra.GateContext(
            repository_root=root, reports_dir=tmp_path / "check"
        )
        marker = f"{c.Infra.DEPS}-internal-ref"
        tm.that(
            any(issue.code == marker for issue in gate.check(root, context).issues),
            eq=True,
        )

        gate.fix(
            root,
            m.Infra.GateContext(
                repository_root=root, reports_dir=tmp_path / "fix", apply_fixes=True
            ),
        )

        sources = tm.not_none(
            u.Cli.toml_mapping_path(
                u.Cli.toml_read_json(pyproject).unwrap(), ("tool", "uv", "sources")
            ),
        )
        native = u.Tests.toml_mapping(sources["flext-fixture"])
        tm.that(dict(native), eq={"git": source, "branch": integration})
        tm.that(
            sources["ordinary-fixture"],
            eq={"git": external, "tag": integration} if tagged else {"git": external},
        )
        tm.that(
            any(issue.code == marker for issue in gate.check(root, context).issues),
            eq=False,
        )
        TestsFlextInfraDepsGate._assert_native_lock(
            tmp_path, source, integration, native
        )

    @staticmethod
    def _assert_native_lock(
        tmp_path: Path, source: str, integration: str, native: t.JsonMapping
    ) -> None:
        """Resolve the repaired source with uv against the real local Git fixture."""
        provider = tmp_path / "provider"
        u.Tests.write_native_resolution_project(provider, "flext-fixture")
        u.Tests.initialize_git_repo(provider)
        if not u.Tests.git_ref_exists(provider, f"refs/heads/{integration}"):
            tm.ok(
                u.Infra.git_create_branch(
                    m.Infra.GitBranchCreateRequest(
                        repo_root=provider,
                        branch=integration,
                        start=c.Infra.GIT_HEAD,
                    )
                )
            )
        tm.that(u.Tests.git_ref_exists(provider, f"refs/tags/{integration}"), eq=False)
        (provider / "default-branch.txt").write_text("remote default\n", encoding="utf-8")
        u.Tests.commit_git_changes(provider, "Differentiate the default Git branch")

        consumer = tmp_path / "native-lock"
        u.Tests.write_native_resolution_project(
            consumer,
            "fixture-consumer",
            dependencies=("flext-fixture",),
            uv=(
                "[tool.uv.sources.flext-fixture]\n"
                + "".join(f"{key} = {dumps(value)}\n" for key, value in native.items())
            ),
        )
        environment = u.Tests.route_declared_origins(
            u.Tests.hermetic_git_environment(consumer), {source: provider}
        )
        locked = tm.ok(
            u.Tests.resolve_native_identity_fixture(
                consumer, git_environment=environment
            ),
        )
        tm.that(
            u.Cli.process_succeeded(locked.outcome),
            eq=True,
            msg=locked.stdout + locked.stderr,
        )
        lock = consumer / c.Infra.UV_LOCK_FILENAME
        packages = u.Tests.toml_tables_at(
            lock.read_text(encoding=c.DEFAULT_ENCODING), "package"
        )
        resolved = next(
            package for package in packages if package["name"] == "flext-fixture"
        )
        git_locator = u.Tests.toml_mapping(resolved["source"])["git"]
        tm.that(git_locator, has=f"branch={integration}")
        revision = u.Tests.git_capture(provider, "rev-parse", integration).strip()
        tm.that(git_locator, has=f"#{revision}")
        tm.that(
            u.Tests.git_capture(provider, "rev-parse", c.Infra.GIT_HEAD).strip(),
            ne=revision,
        )
        TestsFlextInfraDepsGate._assert_ambiguous_uv_source_preserves_lock(
            consumer, integration, environment
        )

    @staticmethod
    def _assert_ambiguous_uv_source_preserves_lock(
        consumer: Path, integration: str, environment: t.StrMapping
    ) -> None:
        """Keep the last valid lock when uv rejects two selectors on one source."""
        lock = consumer / c.Infra.UV_LOCK_FILENAME
        valid_lock = lock.read_bytes()
        with (consumer / c.PYPROJECT_FILENAME).open(
            "a", encoding=c.DEFAULT_ENCODING
        ) as stream:
            stream.write(f'tag = "{integration}"\n')
        rejected = tm.ok(
            u.Tests.resolve_native_identity_fixture(
                consumer, git_environment=environment
            ),
        )
        tm.that(u.Cli.process_succeeded(rejected.outcome), eq=False)
        tm.that(rejected.stderr, has="branch")
        tm.that(rejected.stderr, has="tag")
        tm.that(lock.read_bytes(), eq=valid_lock)

    @staticmethod
    def _check_ambiguous_sources() -> None:
        """Validate selectors only after selecting the distribution and Git origin."""
        prefix = "https://github.com/fixture-org/"
        source = f"{prefix}flext-fixture.git"
        external = f"{prefix}ordinary-fixture.git"
        migration = m.Infra.GitSourceReferenceMigration(
            url_prefix=prefix,
            integration_source=("flext-fixture", source),
            source_ref="retired",
            target_ref="integration",
        )
        sources: t.JsonDict = {
            "flext-fixture": [
                {"git": source, "tag": "retired"},
                {"git": external, "branch": "external", "tag": "retired"},
            ],
            "ordinary-fixture": {"git": source, "branch": "external", "tag": "retired"},
        }
        payload: t.MutableJsonMapping = {"tool": {"uv": {"sources": sources}}}

        tm.ok(u.Infra.rewrite_git_source_references(payload, migration))
        tm.that(
            sources,
            eq={
                "flext-fixture": [
                    {"git": source, "branch": "integration"},
                    {"git": external, "branch": "external", "tag": "retired"},
                ],
                "ordinary-fixture": {
                    "git": source,
                    "branch": "external",
                    "tag": "retired",
                },
            },
        )

        scoped_sources: t.JsonDict = {
            "flext-fixture": {"git": source, "branch": "integration", "tag": "retired"},
        }
        invalid: t.MutableJsonMapping = {"tool": {"uv": {"sources": scoped_sources}}}
        rejected = u.Infra.rewrite_git_source_references(invalid, migration)
        tm.that(
            rejected.error, has="ambiguous explicit Git reference for flext-fixture"
        )
        tm.that(
            scoped_sources["flext-fixture"],
            eq={"git": source, "branch": "integration", "tag": "retired"},
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_consumer_branch_never_becomes_the_flext_line(tmp_path: Path) -> None:
        """A consumer integrating on its own branch keeps the FLEXT line.

        The consumer's ``branch_policy.integration_branch`` names the
        consumer's repository line only; internal FLEXT references stay on the
        FLEXT line the checkout consumes, in check and in fix alike.
        """
        source = "https://github.com/fixture-org/flext-fixture.git"
        consumer_branch = "consumer-own-line"
        root, flext_line = TestsFlextInfraDepsGate._flext_line_project(
            tmp_path, f"flext-fixture @ git+{source}@{'b' * 40}", consumer_branch
        )
        tm.that(flext_line, ne=consumer_branch)
        gate = tm.not_none(FlextInfraGateRegistry.default().create(c.Infra.DEPS, root))
        gate.fix(
            root,
            m.Infra.GateContext(
                repository_root=root,
                reports_dir=tmp_path / "fix",
                apply_fixes=True,
            ),
        )
        declared = u.Tests.toml_strings_at(
            (root / c.PYPROJECT_FILENAME).read_text(encoding="utf-8"),
            "project",
            "dependencies",
        )
        tm.that(all(item.endswith(f"@{flext_line}") for item in declared), truth=True)
        tm.that(
            any(item.endswith(f"@{consumer_branch}") for item in declared), truth=False
        )
        checked = gate.check(
            root,
            m.Infra.GateContext(repository_root=root, reports_dir=tmp_path / "check"),
        )
        tm.that(
            any(
                issue.code == f"{c.Infra.DEPS}-internal-ref" for issue in checked.issues
            ),
            truth=False,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_import_only_distribution_is_not_a_pytest_plugin() -> None:
        """A distribution without the plugin entry point is not plugin evidence."""
        library = distribution("requests")
        identity = u.Infra.distribution_identity(library.metadata["Name"])
        tm.that(
            FlextInfraRuntimeDependencyCollector.pytest_plugin_distributions({
                identity: library
            }),
            eq=(),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "change",
        ["ambiguous", "source", "shipped-source", "wrong-lock", "bytecode"],
    )
    def test_dependency_plan_authenticates_publication_inputs(
        tmp_path: Path,
        change: str,
    ) -> None:
        """Source changes block publication; derived Python caches do not."""
        root = TestsFlextInfraDepsGate._project(tmp_path, "", "import requests\n")
        if change == "shipped-source":
            TestsFlextInfraDepsGate._ship_second_root(
                root,
                TestsFlextInfraDepsGate._SHIPPED_INFRA,
                "infra",
                "import os\n",
            )
        inputs = TestsFlextInfraDepsGate._dependency_inputs(root)
        scan = u.Infra.capture_deptry_scan(
            root,
            Path(sys.executable).parent,
            config_path=root / c.PYPROJECT_FILENAME,
            json_output_path=tmp_path / "native.json",
        ).unwrap()
        before = scan.settings.path.read_bytes()
        if change == "ambiguous":
            before_lock = inputs.lock.path.read_bytes()
            inputs = inputs.model_copy(update={"providers": inputs.providers * 2})
            plan = u.Infra.runtime_dependency_plan(scan, inputs).unwrap()
            tm.that(plan.unresolved_modules, has="requests")
            tm.that(plan.dependencies, eq=())
            rejected = u.Infra.publish_runtime_dependency_plan(plan)
            tm.fail(rejected)
            tm.that(
                rejected.error,
                eq=(
                    "runtime import requires one authored, installed, "
                    "locked supplier: requests"
                ),
            )
            tm.that(inputs.lock.path.read_bytes(), eq=before_lock)
        elif change == "bytecode":
            plan = u.Infra.runtime_dependency_plan(scan, inputs).unwrap()
            tm.ok(
                u.Cli.run(
                    [sys.executable, "-m", "compileall", "-q", c.Infra.DEFAULT_SRC_DIR],
                    m.Cli.RunRequest(cwd=root),
                ).map(lambda output: output.stdout.strip())
            )
            tm.that(
                bool(tuple((root / c.Infra.DEFAULT_SRC_DIR).rglob("*.pyc"))), eq=True
            )
            tm.that(u.Infra.publish_runtime_dependency_plan(plan).unwrap(), eq=True)
            tm.that(scan.settings.path.read_bytes(), ne=before)
            return
        elif change in {"source", "shipped-source"}:
            plan = u.Infra.runtime_dependency_plan(scan, inputs).unwrap()
            changed = "infra" if change == "shipped-source" else "src"
            (root / changed / "new_module.py").write_text(
                "import os\n",
                encoding="utf-8",
            )
            rejected = u.Infra.publish_runtime_dependency_plan(plan)
            tm.ok(rejected.failure)
            tm.that(rejected.error, has="source changed")
        else:
            supplier = inputs.providers[0]
            invalid = supplier.model_copy(
                update={
                    "package": supplier.package.model_copy(
                        update={"version": c.ParserBooleanToken.ZERO}
                    ),
                }
            )
            rejected = u.Infra.runtime_dependency_plan(
                scan,
                inputs.model_copy(update={"providers": (invalid,)}),
            )
            tm.ok(rejected.failure)
            tm.that(rejected.error, has="selected lock")
        tm.that(scan.settings.path.read_bytes(), eq=before)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("attached_peer", [False, True])
    def test_peer_import_remains_a_dependency_after_projection(
        tmp_path: Path,
        *,
        attached_peer: bool,
    ) -> None:
        """Composition never makes an installed peer a local production package."""
        root = TestsFlextInfraDepsGate._project(
            tmp_path,
            "",
            "import requests\n",
        )
        if attached_peer:
            peer = root / "peer" / "src" / "requests"
            peer.mkdir(parents=True)
            (peer / "__init__.py").write_text('"""Peer package."""\n', encoding="utf-8")
            (root / ".gitmodules").write_text(
                '[submodule "peer"]\npath = peer\n'
                "url = https://example.org/peer.git\nflext-managed = false\n",
                encoding="utf-8",
            )
        u.Tests.initialize_git_repo(root)
        pyproject = root / c.PYPROJECT_FILENAME
        payload = t.Infra.MUTABLE_INFRA_MAPPING_ADAPTER.validate_python(
            u.Cli.toml_read_json(pyproject).unwrap(),
        )
        FlextInfraToolTablesPhase(
            config.Infra.tooling,
            codegen=u.Infra.load_codegen_inputs(root).unwrap().spec,
        ).apply_payload(
            payload,
            path=pyproject,
        )
        u.Cli.atomic_write_text_file(
            pyproject,
            u.Cli.toml_dumps(u.Cli.toml_document_from_mapping(payload)),
        ).unwrap()
        gate = tm.not_none(FlextInfraGateRegistry.default().create(c.Infra.DEPS, root))

        result = gate.check(
            root,
            m.Infra.GateContext(repository_root=root, reports_dir=tmp_path / "reports"),
        )

        tm.that(result.outcome, eq=c.Infra.ToolOutcome.FINDINGS)
        tm.fail(result.result.passed)
        tm.that(any("requests" in issue.message for issue in result.issues), truth=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_invalid_config_is_native_execution_error(tmp_path: Path) -> None:
        """The real scanner's configuration failure is not an empty findings run."""
        root = TestsFlextInfraDepsGate._project(tmp_path, "", "import os\n")
        (root / c.PYPROJECT_FILENAME).write_text("[project", encoding="utf-8")
        gate = tm.not_none(FlextInfraGateRegistry.default().create(c.Infra.DEPS, root))
        result = gate.check(
            root,
            m.Infra.GateContext(repository_root=root, reports_dir=tmp_path),
        )
        tm.that(result.outcome, eq=c.Infra.ToolOutcome.ERROR)
        tm.fail(result.result.passed)
        tm.that(result.issues, truth=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_missing_deptry_binary_fails_loud(
        tmp_path: Path,
    ) -> None:
        """A real interpreter without the console script emits native ERROR."""
        root = TestsFlextInfraDepsGate._project(tmp_path, '"pyyaml>=6"', "import os\n")
        environment = tmp_path / "runtime"
        venv.EnvBuilder(system_site_packages=True, symlinks=True).create(environment)
        executed = u.Cli.run(
            (
                str(environment / "bin" / "python"),
                "-c",
                (
                    "from pathlib import Path; "
                    "from flext_infra import c, m; "
                    "from flext_infra.check import FlextInfraGateRegistry; "
                    f"root = Path({str(root)!r}); "
                    "gate = FlextInfraGateRegistry.default()."
                    "create(c.Infra.DEPS, root); "
                    "print(gate.check(root, m.Infra.GateContext("
                    "repository_root=root, reports_dir=root)).model_dump_json("
                    "round_trip=True))"
                ),
            ),
            m.Cli.RunRequest(
                check=False,
                cwd=root,
                env={
                    "PYTHONPATH": os.pathsep.join(
                        str(Path(path).absolute()) for path in sys.path
                    ),
                },
            ),
        ).unwrap()
        tm.ok(u.Cli.process_succeeded(executed.outcome))
        result = m.Infra.GateExecution.model_validate_json(executed.stdout)
        tm.that(result.outcome, eq=c.Infra.ToolOutcome.ERROR)
        tm.fail(result.result.passed)
        tm.that(result.issues, truth=True)
        tm.that(c.Infra.DEPTRY in result.issues[0].message, truth=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_missing_config_does_not_consume_stale_report(tmp_path: Path) -> None:
        """A stale clean report cannot attest a command with missing inputs."""
        root = TestsFlextInfraDepsGate._project(tmp_path, "", "import os\n")
        stale = root / ".reports" / "deptry-check.json"
        stale.parent.mkdir()
        stale.write_text("[]", encoding="utf-8")
        (root / c.PYPROJECT_FILENAME).unlink()
        gate = tm.not_none(
            FlextInfraGateRegistry.default().create(c.Infra.DEPS, root),
        )
        result = gate.check(
            root,
            m.Infra.GateContext(repository_root=root, reports_dir=tmp_path),
        )
        tm.that(result.outcome, eq=c.Infra.ToolOutcome.ERROR)
        tm.fail(result.result.passed)
        tm.that(result.issues, truth=True)
        tm.that(stale.read_text(encoding="utf-8"), eq="[]")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "payload",
        [
            "{}",
            "null",
            "[null]",
            "[{}]",
            "[",
            "[1]",
            '[{"error":{},"module":"x","location":{}}]',
            (
                '[{"error":{"code":"DEP001","message":"missing"},"module":"x",'
                '"location":{"file":"src/x.py","line":"1","column":0}}]'
            ),
        ],
    )
    def test_native_report_rejects_unrecognized_payload(
        tmp_path: Path,
        payload: str,
    ) -> None:
        """The public owned JSON boundary rejects malformed or incomplete records."""
        report = tmp_path / "deptry.json"
        report.write_text(payload, encoding="utf-8")
        with FlextInfraTestRunner.nodes.raises(ValueError, match="validation error"):
            m.Infra.DeptryNativeReport.model_validate_json(
                report.read_bytes(),
                strict=True,
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_report_retains_dependency_null_locations(tmp_path: Path) -> None:
        """The external protocol permits null positions, not missing fields."""
        report = tmp_path / "deptry.json"
        report.write_text(
            '[{"error":{"code":"DEP002","message":"dependency is unused"},'
            f'"module":"unused","location":{{"file":"{c.PYPROJECT_FILENAME}",'
            '"line":null,"column":null}}]',
            encoding="utf-8",
        )
        parsed = m.Infra.DeptryNativeReport.model_validate_json(
            report.read_bytes(),
            strict=True,
        )
        tm.that(parsed.root[0].error.code, eq="DEP002")
        tm.that(parsed.root[0].location.line, eq=None)
