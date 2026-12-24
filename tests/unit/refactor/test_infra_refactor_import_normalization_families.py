"""Import-law engine: tier letters, layer-zero, and family facade contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import sys
from os import pathsep
from typing import TYPE_CHECKING

import flext_infra
from tests import c, m, tm, u
from tests.unit.refactor.import_normalization_support import (
    TestsFlextInfraRefactorImportNormalizationSupport,
)

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraRefactorImportNormalizationFamilies(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """Family, tier, and layer-zero rules observed through ``normalize_source``."""

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_script_stage_uses_its_inherited_facades_at_runtime(
        cls, tmp_path: Path
    ) -> None:
        """A script application consumes its own c/m/u across native MRO levels."""
        project, package = cls._inherited_project(tmp_path)
        scripts = project / "scripts"
        families = u.Infra.facade_families()
        cls._lazy_init(
            scripts,
            {letter: f".{families[letter].module}" for letter in ("c", "m", "u")},
        )
        cls._lazy_init(scripts / "run", {"stage": ".media_source_stage"})
        for letter in ("c", "m", "u"):
            (scripts / f"{families[letter].module}.py").write_text(
                f"from demo_pkg import {letter} as application_{letter}\n"
                f"class {letter}(application_{letter}):\n"
                "    pass\n"
                f"__all__ = [{letter!r}]\n",
                encoding=c.DEFAULT_ENCODING,
            )
        target = scripts / "run" / "media_source_stage.py"
        source = (
            "from demo_pkg import c, m, u\n"
            "def stage(value: str) -> str:\n"
            "    return u.render(m.render(c.render(value)))\n"
        )
        target.write_text(source, encoding=c.DEFAULT_ENCODING)
        normalized = cls._normalize(project, target, source)
        tm.that(normalized, has="from scripts import c, m, u")
        target.write_text(normalized, encoding=c.DEFAULT_ENCODING)
        process = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    "from scripts.run import stage; assert stage('script') == 'script'",
                ),
                m.Cli.RunRequest(
                    cwd=project,
                    env={
                        "PYTHONPATH": pathsep.join((str(project), str(package.parent)))
                    },
                ),
            )
        )
        tm.ok(u.Cli.process_succeeded(process.outcome))
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=target, source=normalized
            ),
            eq=normalized,
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_family_keeps_upstream_own_letter(cls, tmp_path: Path) -> None:
        """A family package keeps its own letter from the upstream namespace."""
        project, package = cls._project(tmp_path)
        source = (
            "from __future__ import annotations\n"
            "\n"
            "from flext_cli import m\n"
            "\n"
            "\n"
            "class DemoRecord(m.ContractModel):\n"
            "    name: str\n"
        )
        result = u.Infra.normalize_import_source(
            project_root=project,
            file_path=package / "_models" / "record.py",
            source=source,
        )

        tm.ok(result, eq=source)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "local_alias", ["tm", "u", "payload_models"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "imported_name", ["m", "FlextTestsModels"]
    )
    def test_renamed_model_letter_preserves_public_payload_identity(
        cls,
        tmp_path: Path,
        local_alias: str,
        imported_name: str,
    ) -> None:
        """An imported model alias never becomes the root's unrelated receiver."""
        project, package = cls._project(tmp_path)
        tier = project / "tests"
        cls._lazy_init(
            tier,
            {"m": ".models", "tm": "flext_tests", "u": "flext_tests"},
        )
        (tier / "models.py").write_text(
            "from flext_tests import FlextTestsModels\n\n"
            "class TestsLocalModels(FlextTestsModels):\n"
            "    class Tests(FlextTestsModels.Tests):\n"
            "        class User(FlextTestsModels.Tests.User):\n"
            "            local: bool = FlextTestsModels.Field("
            "default=True, description='Local consumer field')\n\n"
            "m = TestsLocalModels\n__all__ = ['TestsLocalModels', 'm']\n",
            encoding="utf-8",
        )
        module = tier / "consumer.py"
        source = (
            "from __future__ import annotations\n"
            "from tests import m\n"
            f"from flext_tests import {imported_name} as {local_alias}\n\n"
            "local_models = m\n"
            "class ClassScope:\n    m = 'class-local'\n\n"
            "def local(m: str = 'default-local') -> str:\n    return m\n\n"
            f"def sibling({local_alias}: str) -> str:\n"
            f"    return {local_alias}\n\n"
            f"def build(value: '{local_alias}.Tests.User') "
            f"-> '{local_alias}.Tests.User':\n"
            f"    return {local_alias}.Tests.User.model_validate(value.model_dump())\n"
        )
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=module,
                source=source,
            )
        )
        module.write_text(normalized, encoding="utf-8")
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=module,
                source=module.read_text(encoding="utf-8"),
            ),
            eq=module.read_text(encoding="utf-8"),
        )
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from typing import get_type_hints; "
                        "from flext_tests import m, tm; "
                        "from tests import m as local_m; "
                        "from tests.consumer import "
                        "ClassScope, build, local, local_models, sibling; "
                        "user = m.Tests.User.model_validate("
                        "{'id': 'user-1', 'name': 'Native User', "
                        "'email': 'native@example.test'}); "
                        "assert type(build(user)) is m.Tests.User; "
                        "assert build(user).model_dump() == user.model_dump(); "
                        "assert get_type_hints(build)['value'] is m.Tests.User; "
                        "assert get_type_hints(build)['return'] is m.Tests.User; "
                        "assert local_models is local_m and local_m is not m; "
                        "assert local_models.Tests.User is not m.Tests.User; "
                        "local_user = local_models.Tests.User.model_validate("
                        "user.model_dump()); "
                        "assert type(local_user) is local_models.Tests.User; "
                        "assert tm is not m; "
                        "assert ClassScope.m == 'class-local'; "
                        "assert local() == 'default-local'; "
                        "assert sibling('sibling-local') == 'sibling-local'"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=project,
                    env={"PYTHONPATH": f"{project}:{package.parent}"},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(result.outcome))

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_leaf_object_routes_through_lazy_package(cls, tmp_path: Path) -> None:
        """A leaf-module object binds through the package that publishes it."""
        project, package = cls._project(tmp_path)
        (package / "_models" / "record.py").write_text(
            "class DemoRecord:\n    pass\n\n__all__ = ['DemoRecord']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        normalized = cls._normalize(
            project,
            package / "services" / "worker.py",
            "from __future__ import annotations\n"
            "\n"
            "from demo_pkg._models.record import DemoRecord\n"
            "\n"
            "\n"
            "def run() -> object:\n"
            "    return DemoRecord\n",
        )

        tm.that(normalized, has="from demo_pkg._models import DemoRecord\n")
        tm.that(normalized, lacks="demo_pkg._models.record")

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("reexport", [True, False])
    def test_published_package_binding_preserves_provider_identity(
        cls,
        tmp_path: Path,
        *,
        reexport: bool,
    ) -> None:
        """Reexports share identity; independent declarations remain conflicts."""
        project, package = cls._project(tmp_path)
        family = package / "_models"
        cls._lazy_init(family / "parts", {"DemoRecord": ".record"})
        (family / "parts" / "record.py").write_text(
            "class DemoRecord:\n    pass\n\n__all__ = ['DemoRecord']\n",
            encoding="utf-8",
        )
        (family / "record.py").write_text(
            (
                "from demo_pkg._models.parts.record import DemoRecord\n"
                if reexport
                else "class DemoRecord:\n    pass\n"
            )
            + "\n__all__ = ['DemoRecord']\n",
            encoding="utf-8",
        )
        source = "from demo_pkg._models import DemoRecord\n\nvalue = DemoRecord\n"
        if not reexport:
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="Ambiguous declared public import"
            ):
                u.Infra.normalize_import_source(
                    project_root=project,
                    file_path=package / "consumer.py",
                    source=source,
                )
            return
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / "consumer.py",
                source=source,
            ),
            eq=source,
        )

        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from demo_pkg._models import DemoRecord; "
                        "from demo_pkg._models.parts.record import "
                        "DemoRecord as provider; "
                        "assert DemoRecord is provider"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=project,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(result.outcome))

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "base_binding", ["module", "direct", "alias", "generic"]
    )
    def test_exception_factory_mro_reexports_have_one_terminal_owner(
        cls,
        tmp_path: Path,
        *,
        base_binding: str,
    ) -> None:
        """An explicit MRO chain and its reexport route to one canonical class."""
        project, package = cls._project(tmp_path)
        family = package / "exceptions"
        parts = family / "parts"
        cls._lazy_init(family, {"FlextExceptionsFactories": ".factories"})
        cls._lazy_init(parts, {"FlextExceptionsFactories": ".second"})
        (parts / "first.py").write_text(
            (
                "class FlextExceptionsFactories[T]:\n"
                if base_binding == "generic"
                else "class FlextExceptionsFactories:\n"
            )
            + "    pass\n\n__all__ = ['FlextExceptionsFactories']\n",
            encoding="utf-8",
        )
        (parts / "second.py").write_text(
            (
                "from demo_pkg.exceptions.parts.first import "
                "FlextExceptionsFactories as Previous\n\n"
                "class FlextExceptionsFactories(Previous):\n"
                if base_binding == "direct"
                else "from demo_pkg.exceptions.parts import first\n\n"
                "previous = first\n\n"
                "class FlextExceptionsFactories(previous.FlextExceptionsFactories):\n"
                if base_binding == "alias"
                else "from demo_pkg.exceptions.parts import first\n\n"
                "class FlextExceptionsFactories[T]("
                "first.FlextExceptionsFactories[T]):\n"
                if base_binding == "generic"
                else "from demo_pkg.exceptions.parts import first\n\n"
                "class FlextExceptionsFactories(first.FlextExceptionsFactories):\n"
            )
            + "    pass\n\n__all__ = ['FlextExceptionsFactories']\n",
            encoding="utf-8",
        )
        (family / "factories.py").write_text(
            "from demo_pkg.exceptions.parts import FlextExceptionsFactories\n\n"
            "__all__ = ['FlextExceptionsFactories']\n",
            encoding="utf-8",
        )
        source = (
            "from demo_pkg.exceptions import FlextExceptionsFactories\n\n"
            "value = FlextExceptionsFactories\n"
        )
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / "consumer.py",
                source=source,
            ),
            eq=source,
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "same_package", [False, True]
    )
    def test_unpublished_name_rejects_competing_descendant_declarations(
        cls,
        tmp_path: Path,
        *,
        same_package: bool,
    ) -> None:
        """Without a package binding, independent public declarations stay ambiguous."""
        project, package = cls._project(tmp_path)
        for child in ("first", "second"):
            directory = (
                package / "services" if same_package else package / "services" / child
            )
            filename = child if same_package else "record"
            cls._lazy_init(directory, {"DemoRecord": f".{filename}"})
            (directory / f"{filename}.py").write_text(
                "class DemoRecord:\n    pass\n\n__all__ = ['DemoRecord']\n",
                encoding="utf-8",
            )
        source = "from demo_pkg.services import DemoRecord\n\nvalue = DemoRecord\n"
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="Ambiguous declared public import"
        ):
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / "consumer.py",
                source=source,
            )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tier_long_letter_forms_collapse_to_tier_root(
        cls,
        tmp_path: Path,
    ) -> None:
        """The operator's flext-auth shape: tier letters and helpers bind lazily."""
        project, _ = cls._project(tmp_path)
        tier = project / "tests"
        cls._lazy_init(
            tier,
            {"c": ".constants", "m": ".models", "u": ".utilities"},
        )
        for letter, name in (("c", "TestsDemoConstants"), ("u", "TestsDemoUtilities")):
            family = u.Infra.facade_families()[letter]
            (tier / f"{family.module}.py").write_text(
                f"class {name}:\n    pass\n{letter} = {name}\n"
                f"__all__ = ['{name}', '{letter}']\n",
                encoding="utf-8",
            )
        (tier / "models.py").write_text(
            "from demo_pkg import m\n__all__ = ['m']\n", encoding="utf-8"
        )
        cls._lazy_init(
            tier / "unit" / "api_cases",
            {"DemoApiTestDataHelper": ".support"},
        )
        normalized = cls._normalize(
            project,
            tier / "unit" / "test_api.py",
            "from __future__ import annotations\n"
            "\n"
            "from tests.constants import TestsDemoConstants as c\n"
            "from tests.unit.api_cases.support import DemoApiTestDataHelper\n"
            "from tests.utilities import TestsDemoUtilities as u\n"
            "from demo_pkg import DemoApi, m\n"
            "\n"
            "\n"
            "def test_api() -> None:\n"
            "    assert DemoApi(c, m, u, DemoApiTestDataHelper)\n",
        )

        tier_imports = sorted(
            alias.name
            for node in ast.parse(normalized).body
            if isinstance(node, ast.ImportFrom) and node.module == "tests"
            for alias in node.names
        )
        tm.that(tier_imports, eq=["c", "m", "u"])
        tm.that(normalized, has="from demo_pkg import DemoApi\n")
        tm.that(
            normalized,
            has="from tests.unit.api_cases import DemoApiTestDataHelper\n",
        )
        tm.that(normalized, lacks="TestsDemoConstants")
        tm.that(normalized, lacks="TestsDemoUtilities")

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "namespace", ["primary_pkg", "secondary_pkg"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "relative",
        [
            "consumer.py",
            "_models/record.py",
            "_constants/value.py",
            "constants.py",
            "domain_records.py",
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("guarded", [False, True])
    def test_native_facade_role_and_identity_are_project_independent(
        cls, tmp_path: Path, namespace: str, relative: str, *, guarded: bool
    ) -> None:
        """Only consumers converge on an identical public alias; producers do not."""
        project = tmp_path / namespace
        package = u.Tests.src_package(
            project,
            namespace,
            pyproject=f"[project]\nname='{namespace}'\nversion='1.0.0'\n",
        )
        parent = package.parent / "ancestor_pkg"
        cls._lazy_init(parent, {"c": ".constants", "r": ".result"})
        (parent / "constants.py").write_text(
            "class AncestorConstants:\n    marker = 'native'\n\n"
            "c = AncestorConstants\n__all__ = ['c']\n",
            encoding="utf-8",
        )
        (parent / "result.py").write_text(
            "class Result:\n    pass\n\nr = Result\n__all__ = ['r']\n",
            encoding="utf-8",
        )
        producer = relative in {
            "_constants/value.py",
            "constants.py",
            "domain_records.py",
        }
        provider = u.Infra.facade_families()["c"].module
        if producer and relative != "domain_records.py":
            provider = relative[:-3].replace("/", ".")
        cls._lazy_init(package, {"c": f".{provider}", "r": "ancestor_pkg"})
        if not producer:
            (package / f"{provider}.py").write_text(
                "from ancestor_pkg import c\n__all__ = ['c']\n", encoding="utf-8"
            )
        if relative == "domain_records.py":
            (package / f"{provider}.py").write_text(
                f"from {namespace}.domain_records import DomainConstants\n"
                "class PublicConstants(DomainConstants):\n    pass\n"
                "c = PublicConstants\n__all__ = ['c']\n",
                encoding="utf-8",
            )
        module = package / relative
        if module.parent != package:
            cls._lazy_init(module.parent, {})
        statement = (
            f"from {namespace} import c\nfrom ancestor_pkg import c, r\n"
            if producer and relative != "domain_records.py"
            else "from ancestor_pkg import c, r\n"
        )
        source = (
            "from __future__ import annotations\nfrom typing import TYPE_CHECKING\n"
            + (
                "if TYPE_CHECKING:\n"
                + "".join(f"    {line}\n" for line in statement.splitlines())
                if guarded
                else statement
            )
            + (
                "\nclass DomainConstants(c):\n    pass\n__all__ = ['DomainConstants']\n"
                if relative == "domain_records.py"
                else "\nclass LocalConstants(c):\n    pass\nc = LocalConstants\n"
                "__all__ = ['c']\n"
                if producer
                else "\ndef read() -> c:\n    return r\n"
            )
        )
        module.write_text(source, encoding="utf-8")
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            )
        )
        module.write_text(normalized, encoding="utf-8")
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=normalized
            ),
            eq=normalized,
        )
        imports = [
            node.module
            for node in ast.walk(ast.parse(normalized))
            if isinstance(node, ast.ImportFrom)
            and any(alias.name == "c" for alias in node.names)
        ]
        tm.that(imports, eq=["ancestor_pkg" if producer else namespace])
        if guarded:
            normalized = normalized.replace("if TYPE_CHECKING:", "if True:")
            module.write_text(normalized, encoding="utf-8")
        outcome = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {namespace}.{relative[:-3].replace('/', '.')} "
                        "import c, r; "
                        "from ancestor_pkg import c as original_c, r as original_r; "
                        + (
                            "assert c.__bases__[0] is original_c; "
                            if producer and relative != "domain_records.py"
                            else "assert c is original_c; "
                        )
                        + "assert r is original_r"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            )
        )
        tm.that(outcome.exit_code, eq=0)
        tm.that(outcome.stderr, eq="")

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "namespace", ["checks", "verification"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("distinct", [False, True])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("guarded", [False, True])
    def test_native_alias_collision_requires_identity_before_effects(
        cls, tmp_path: Path, namespace: str, *, distinct: bool, guarded: bool
    ) -> None:
        """Inherited operational aliases deduplicate; independent classes reject."""
        project = tmp_path / namespace
        application = u.Tests.src_package(
            project,
            "application_pkg",
            pyproject=f"[project]\nname='{namespace}'\nversion='1.0.0'\n",
        )
        package = project / namespace
        parent = application.parent / "ancestor_pkg"
        cls._lazy_init(parent, {"r": ".result"})
        (parent / "result.py").write_text(
            "class Result:\n    pass\n\nr = Result\n__all__ = ['r']\n", encoding="utf-8"
        )
        cls._lazy_init(package, {"r": ".result" if distinct else "ancestor_pkg"})
        if distinct:
            (package / "result.py").write_text(
                "from ancestor_pkg import r\nclass LocalResult(r):\n    pass\n"
                "r = LocalResult\n__all__ = ['r']\n",
                encoding="utf-8",
            )
        module = package / "consumer.py"
        source = (
            "from typing import TYPE_CHECKING\n"
            f"from {namespace} import r\n"
            + (
                "if TYPE_CHECKING:\n    from ancestor_pkg import r\n"
                if guarded
                else "from ancestor_pkg import r\n"
            )
            + "value = r\n"
        )
        module.write_text(source, encoding="utf-8")
        if distinct:
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="ambiguous facade binding"
            ):
                u.Infra.normalize_import_source(
                    project_root=project, file_path=module, source=source
                )
            tm.that(module.read_text(encoding="utf-8"), eq=source)
            return
        normalized = cls._normalize(project, module, source)
        module.write_text(normalized, encoding="utf-8")
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=normalized
            ),
            eq=normalized,
        )
        tm.that(
            sum(
                alias.name == "r"
                for node in ast.walk(ast.parse(normalized))
                if isinstance(node, ast.ImportFrom)
                for alias in node.names
            ),
            eq=1,
        )
        outcome = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {namespace}.consumer import r, value; "
                        "from ancestor_pkg import r as native; "
                        "assert r is native; assert value is native"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env={"PYTHONPATH": f"{project}:{application.parent}"},
                ),
            )
        )
        tm.that(outcome.exit_code, eq=0)
        tm.that(outcome.stderr, eq="")

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_settings_config_modules_keep_upstream_contracts(
        cls,
        tmp_path: Path,
    ) -> None:
        """Layer-zero modules retain native/upstream contracts, not own imports."""
        project, package = cls._project(tmp_path)
        source = (
            "from __future__ import annotations\n"
            "from typing import ClassVar\n"
            "from pydantic import JsonValue\n"
            "from flext_core import FlextConfig\n"
            "class DemoConfig(FlextConfig):\n"
            "    CONFIG_FILENAMES: ClassVar[tuple[str, ...]] = ()\n"
            "    value: JsonValue = 'native'\n"
        )
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / "_config.py",
                source=source,
            )
        )
        tm.that(normalized, has="from flext_core import FlextConfig")
        tm.that(normalized, has="from pydantic import JsonValue")
        tm.that(normalized, lacks="from demo_pkg import")
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / "_config.py",
                source=normalized,
            ),
            eq=normalized,
        )
        (package / "_config.py").write_text(normalized, encoding="utf-8")
        outcome = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from demo_pkg._config import DemoConfig; "
                        "value = DemoConfig(value={'native': [1, 'contract']}); "
                        "assert value.model_dump()['value'] == "
                        "{'native': [1, 'contract']}"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            )
        )
        tm.that(outcome.exit_code, eq=0)
        tm.that(outcome.stderr, eq="")

    @classmethod
    def _bootstrap_project(cls, tmp_path: Path, module: str) -> tuple[Path, Path]:
        """Materialize ``demo_pkg`` whose root runs ``module`` before lazy exports.

        Returns:
            The project root and the package directory.

        """
        project, package = cls._project(tmp_path)
        (package / f"{module}.py").write_text("BOOT = 1\n", encoding="utf-8")
        init = package / "__init__.py"
        init.write_text(
            init.read_text(encoding="utf-8").replace(
                "install_lazy_exports(\n",
                f"from demo_pkg.{module} import BOOT\n\ninstall_lazy_exports(\n",
            ),
            encoding="utf-8",
        )
        return project, package

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "role", sorted({"boot", *c.Infra.IMPORT_LAW_ROOT_SINGLETONS})
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "statement",
        [
            "from demo_pkg import t",
            "from demo_pkg import settings",
            "from demo_pkg import settings as own",
            "import demo_pkg as own",
        ],
    )
    def test_layer_zero_rejects_own_root_namespace_imports(
        cls, tmp_path: Path, role: str, statement: str
    ) -> None:
        """Layer zero runs before the facades exist: no own-root runtime import."""
        project, package = cls._bootstrap_project(tmp_path, f"_{role}")
        tm.fail(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / f"_{role}.py",
                source=f"from __future__ import annotations\n{statement}\n",
            ),
            has="layer-zero module imports its own",
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bootstrap_module_admits_typing_only_facade_imports(
        cls, tmp_path: Path
    ) -> None:
        """A type-checking import never executes, so it cannot close a cycle."""
        project, package = cls._bootstrap_project(tmp_path, "_boot")
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / "_boot.py",
                source=(
                    "from __future__ import annotations\n"
                    "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n"
                    "    from demo_pkg import t\n"
                ),
            )
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "role", sorted(c.Infra.IMPORT_LAW_ROOT_SINGLETONS)
    )
    def test_bootstrap_singleton_rejects_typing_only_facade_imports(
        cls, tmp_path: Path, role: str
    ) -> None:
        """ADR-005 bans own facades in settings and config even for typing."""
        project, package = cls._bootstrap_project(tmp_path, f"_{role}")
        tm.fail(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / f"_{role}.py",
                source=(
                    "from __future__ import annotations\n"
                    "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n"
                    "    from demo_pkg import t\n"
                ),
            ),
            has="layer-zero module imports its own",
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "role", sorted({"boot", *c.Infra.IMPORT_LAW_ROOT_SINGLETONS})
    )
    def test_bootstrap_module_admits_direct_leaf_imports(
        cls, tmp_path: Path, role: str
    ) -> None:
        """A direct leaf is the provider a bootstrap module may name."""
        project, package = cls._bootstrap_project(tmp_path, f"_{role}")
        (package / "_leaf.py").write_text(
            "class DemoLeaf:\n    pass\n", encoding="utf-8"
        )
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / f"_{role}.py",
                source=(
                    "from __future__ import annotations\n"
                    "from demo_pkg._leaf import DemoLeaf\n"
                ),
            )
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "role", sorted(c.Infra.IMPORT_LAW_ROOT_SINGLETONS)
    )
    def test_layer_zero_comes_from_bootstrap_not_from_a_name(cls, role: str) -> None:
        """No module or path name grants layer zero; only the bootstrap fact does."""
        for module in (
            f"demo_pkg._{role}",
            f"demo_pkg.{role}_sources",
            f"demo_pkg.helpers.{role}",
        ):
            tm.that(u.Infra.import_module_role(module), eq="consumer")
            tm.that(u.Infra.import_module_role(module, bootstrap=True), eq="layer0")
        for family in u.Infra.facade_families().values():
            tm.that(
                u.Infra.import_module_role(f"demo_pkg.{family.directory}._{role}.base"),
                eq="family",
            )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_family_base_routes_its_own_letter_to_the_declaring_sibling(
        cls, tmp_path: Path
    ) -> None:
        """A family ``base.py`` reading its own letter is repaired, not refused.

        The base module keeps direct providers, which is exactly what the
        own-family repair writes: the sibling owner through the family package.
        """
        project, package = cls._project(tmp_path)
        family = u.Infra.facade_families()["p"]
        directory = package / family.directory
        cls._lazy_init(
            directory,
            {"DemoProtocolsBase": ".base", "DemoProtocolsResults": ".results"},
        )
        (directory / "results.py").write_text(
            "from typing import Protocol\n\n\n"
            "class DemoProtocolsResults:\n"
            "    class Record(Protocol):\n"
            "        name: str\n\n\n"
            "__all__: list[str] = ['DemoProtocolsResults']\n",
            encoding="utf-8",
        )
        (package / f"{family.module}.py").write_text(
            f"from demo_pkg.{family.directory} import DemoProtocolsResults\n\n\n"
            "class DemoProtocols(DemoProtocolsResults):\n"
            "    pass\n\n\n"
            "p = DemoProtocols\n"
            "__all__: list[str] = ['DemoProtocols', 'p']\n",
            encoding="utf-8",
        )
        cls._lazy_init(package, {"p": f".{family.module}", "DemoApi": ".api"})
        source = (
            "from __future__ import annotations\n\n"
            "from demo_pkg import p\n\n\n"
            "class DemoProtocolsBase:\n"
            "    def first(self) -> p.Record:\n"
            "        raise NotImplementedError\n\n\n"
            "__all__: list[str] = ['DemoProtocolsBase']\n"
        )

        repaired = cls._normalize(project, directory / "base.py", source)

        tm.that(repaired, lacks="from demo_pkg import p")
        tm.that(repaired, has="DemoProtocolsResults.Record")

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("redefines", "reads_own", "sibling"),
        [
            (False, True, ""),
            (False, False, ""),
            (False, False, "    from pathlib import Path\n"),
            (True, True, ""),
        ],
    )
    def test_own_letter_repair_keeps_only_a_letter_with_the_same_member(
        cls, tmp_path: Path, *, redefines: bool, reads_own: bool, sibling: str
    ) -> None:
        """A used upstream letter stays when it serves the same member.

        The own ``p`` composes ``base_pkg``; the imported ``p`` of ``mid_pkg``
        extends it: no second provider is added, unless ``mid_pkg`` declares
        another ``Result``, which is refused.
        """
        project, package = cls._project(tmp_path)
        family = u.Infra.facade_families()["p"]
        base = "class BaseProtocols:\n    class Result(Protocol):\n        base: str\n"
        mid = (
            "from base_pkg.protocols import BaseProtocols\n\n\n"
            "class MidProtocols(BaseProtocols):\n"
        )
        mid += (
            "    class Result(Protocol):\n        mid: str\n"
            if redefines
            else "    pass\n"
        )
        for facade, body in (("Base", base), ("Mid", mid)):
            provider = package.parent / f"{facade.lower()}_pkg"
            name = f"{facade}Protocols"
            cls._lazy_init(provider, {name: ".protocols", "p": ".protocols"})
            (provider / "protocols.py").write_text(
                f"from typing import Protocol\n\n{body}\n\np = {name}\n"
                f"__all__: list[str] = ['{name}', 'p']\n",
                encoding="utf-8",
            )
        directory = package / family.directory
        cls._lazy_init(
            directory,
            {"DemoProtocolsClient": ".client", "DemoProtocolsResults": ".results"},
        )
        (directory / "results.py").write_text(
            "from typing import Protocol\n\n\n"
            "class DemoProtocolsResults:\n"
            "    class Record(Protocol):\n"
            "        name: str\n\n\n"
            "__all__: list[str] = ['DemoProtocolsResults']\n",
            encoding="utf-8",
        )
        (package / f"{family.module}.py").write_text(
            "from base_pkg.protocols import BaseProtocols\n\n"
            f"from demo_pkg.{family.directory} import DemoProtocolsResults\n\n\n"
            "class DemoProtocols(BaseProtocols, DemoProtocolsResults):\n"
            "    pass\n\n\n"
            "p = DemoProtocols\n"
            "__all__: list[str] = ['DemoProtocols', 'p']\n",
            encoding="utf-8",
        )
        cls._lazy_init(package, {"p": f".{family.module}"})
        returned = "Record" if reads_own else "Result"
        source = (
            "from __future__ import annotations\n\n"
            "from typing import TYPE_CHECKING, Protocol\n\n"
            "from mid_pkg import p\n\n"
            f"if TYPE_CHECKING:\n{sibling}"
            "    from demo_pkg import p\n\n\n"
            "class DemoProtocolsClient:\n"
            "    class Pipeline(p.Result, Protocol):\n"
            f"        def run(self) -> p.{returned}: ...\n"
            f"{'        def at(self) -> Path: ...' if sibling else ''}\n\n\n"
            "__all__: list[str] = ['DemoProtocolsClient']\n"
        )
        module = directory / "client.py"
        if redefines:
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="ambiguous facade binding"
            ):
                u.Infra.normalize_import_source(
                    project_root=project, file_path=module, source=source
                )
            return

        repaired = cls._normalize(project, module, source)

        tm.that(repaired, has=["from mid_pkg import p", "class Pipeline(p.Result"])
        tm.that(repaired, lacks=["demo_pkg import p", "base_pkg"])
        tm.that("DemoProtocolsResults.Record" in repaired, eq=reads_own)
        tm.that("TYPE_CHECKING" in repaired, eq=reads_own or bool(sibling))
        tm.that(repaired, lacks="pass")

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "letter", sorted(u.Infra.facade_families())
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("guarded", [False, True])
    def test_family_rejects_own_facade_but_preserves_private_assembly(
        cls, tmp_path: Path, letter: str, *, guarded: bool
    ) -> None:
        """Every family retains private MRO sources and rejects its own facade."""
        project, package = cls._project(tmp_path)
        family = u.Infra.facade_families()[letter]
        cls._lazy_init(package, {letter: f".{family.module}"})
        directory = package / family.directory
        directory.mkdir(exist_ok=True)
        module = directory / "declaration.py"
        source = "from typing import TYPE_CHECKING\n" + (
            f"if TYPE_CHECKING:\n    from demo_pkg import {letter} as own\n"
            if guarded
            else f"from demo_pkg import {letter} as own\n"
        )
        tm.fail(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            has=[str(module), f"demo_pkg.{letter}"],
        )
        native = f"from demo_pkg.{family.directory}.part import Declaration\n"
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=directory / "base.py", source=native
            ),
            eq=native,
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_nearest_tier_reexport_is_a_fixed_point(cls, tmp_path: Path) -> None:
        """A concrete object uses its nearest package's lazy publication."""
        project, _ = cls._project(tmp_path)
        tier = project / "tests"
        fixtures = tier / "fixtures"
        cls._lazy_init(fixtures, {"DemoSettings": ".settings"})
        (fixtures / "settings.py").write_text(
            "class DemoSettings:\n"
            "    marker = 'fixture'\n"
            "__all__: list[str] = ['DemoSettings']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        cls._lazy_init(tier, {"DemoSettings": ".fixtures"})
        cls._lazy_init(tier / "_utilities", {"DemoTools": ".tools"})
        target = tier / "_utilities" / "tools.py"
        source = (
            "from tests import DemoSettings\n"
            "\n"
            "\n"
            "class DemoTools:\n"
            "    SETTINGS = DemoSettings\n"
            "\n"
            "\n"
            "__all__: list[str] = ['DemoTools']\n"
        )
        first = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=target,
                source=source,
            )
        )
        second = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=target,
                source=first,
            )
        )
        tm.that(first, has="from tests.fixtures import DemoSettings")
        tm.that(first, lacks="from tests.fixtures.settings import DemoSettings")
        tm.that(second, eq=first)
