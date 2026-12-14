"""Public evidence for declared utility-facade owner publication.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Literal

import flext_infra
from flext_infra import config
from flext_infra.codegen import FlextInfraCodegenConform
from tests import c, m, p, tm, u


class UtilityFacadeOwnerPublication:
    """Exercise public facade publication and native contract identities."""

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "binding", ["canonical", "foreign", "renamed", "duplicate", "annotation"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("model", [False, True])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "constructor", ["ConfigDict", "m.ConfigDict"]
    )
    def test_explicit_owner_config_requires_canonical_metadata(
        self,
        tmp_path: Path,
        binding: str,
        native_consumer: p.Tests.NativeConsumer,
        constructor: str,
        *,
        model: bool,
    ) -> None:
        """Preserve native owner configuration and retain authored metadata bodies."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        directory = u.Infra.facade_families()["u"].directory
        self._write(package / "__init__.py", "")
        self._write(
            package / directory / "__init__.py",
            "from .owner import Owner, Foreign\n__all__ = ['Owner', 'Foreign']\n",
        )
        self._write(
            package / directory / "owner.py",
            "from pydantic import BaseModel, ConfigDict\n"
            "from flext_core import m\n"
            + ("class Owner(BaseModel):\n" if model else "class Owner:\n")
            + f"    model_config = {constructor}(ignored_types=(type,))\n"
            "class Foreign:\n    model_config = {}\n"
            "__all__ = ['Owner']\n",
        )
        metadata = {
            "canonical": "    model_config = Owner.model_config\n",
            "foreign": "    model_config = Foreign.model_config\n",
            "renamed": "    Other = Owner.model_config\n",
            "duplicate": (
                "    model_config = Owner.model_config\n    model_config = Owner\n"
            ),
            "annotation": "    model_config: type[Owner] = Owner.model_config\n",
        }[binding]
        facade = package / "utilities.py"
        self._write(
            facade,
            f"from {package.name}.{directory} import Owner, Foreign\n"
            "class Utilities:\n" + metadata + "    Cli = Owner\nu = Utilities\n"
            "__all__ = ['Utilities', 'u']\n",
        )
        if binding != "canonical":
            # Authored source bodies are retained verbatim; only class
            # publications are projected (duplicate model_config is deduplicated).
            expected = (
                "    model_config = Owner.model_config\n    Cli = Owner\n"
                if binding == "duplicate"
                else metadata
            )
            tm.that(
                tm.ok(tm.not_none(u.Infra.render_utility_facade(package))),
                has=expected,
            )
            return
        rendered = tm.ok(tm.not_none(u.Infra.render_utility_facade(package)))
        # An authored class binding stays verbatim; nothing rewrites it.
        tm.that(rendered, has="    Cli = Owner\n")
        tm.that(rendered, lacks="TypeAlias")
        self._write(facade, rendered)
        tm.ok(tm.not_none(u.Infra.render_utility_facade(package)), eq=rendered)
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name}.utilities import u\n"
            f"from {package.name}.{directory}.owner import Owner\n"
            "assert Owner not in u.__mro__\n"
            "assert u.model_config == Owner.model_config\n"
            "assert u.Cli is Owner\n",
            cwd=root,
        )

    # Measured 2026-11-18: the native_consumer probe spawns a fresh interpreter
    # (run_lazy_init_probe) by contract; 1.89 s call uncovered and 3.50 s under
    # coverage at load 14.6, and the canonical gate timed out at the 2 s
    # ordinary call budget while the child was still running.
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_initializer_retires_exports_moved_into_class_owners(
        self,
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
    ) -> None:
        """Generated barrels follow live owners, not their obsolete export map."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        child = package / "services"
        module = child / "engine.py"
        self._write(package / "__init__.py", "")
        self._write(child / "__init__.py", "")
        self._write(
            module, "def build_plan():\n    return 7\n__all__ = ['build_plan']\n"
        )
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        self._write(
            module,
            "class Engine:\n    @staticmethod\n"
            "    def build_plan():\n        return 7\n"
            "__all__ = ['Engine']\n",
        )
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        rendered = (child / "__init__.py").read_text(encoding="utf-8")
        tm.that("build_plan" in rendered, eq=False)
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        tm.that((child / "__init__.py").read_text(encoding="utf-8"), eq=rendered)
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name}.services import Engine\n"
            "assert Engine.build_plan() == 7\n",
            cwd=root,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "family", tuple(u.Infra.facade_families())
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("nested", [False, True])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "publication",
        [
            (origin, source_root)
            for origin in ("leaf", "barrel")
            for source_root in (
                None,
                *(
                    directory
                    for directory in (
                        config.Infra.tooling.tools.pyrefly.path_rules.env_dirs
                    )
                    if directory
                    != config.Infra.tooling.tools.pyrefly.path_rules.source_dir
                ),
                "auxiliary",
            )
        ],
    )
    def test_explicit_owner_classes_preserve_publication_identity(
        self,
        tmp_path: Path,
        family: Literal["c", "t", "p", "m", "u"],
        publication: tuple[str, str | None],
        *,
        nested: bool,
    ) -> None:
        """Class publications remain usable as real Pydantic annotation owners."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        u.Tests.standalone_workspace(root, root.name)
        if publication[1] is not None:
            package = root / publication[1]
        u.Tests.copy_tracked_mise_seeds(root)
        families = u.Infra.facade_families()
        definition = families[family]
        self._write(package / "__init__.py", "")
        self._write(
            package / definition.directory / "__init__.py",
            "from .base import OwnerBase\n"
            "from .vocabulary import OwnerVocabulary\n"
            "__all__ = ['OwnerBase', 'OwnerVocabulary']\n",
        )
        for module, name in (("base", "OwnerBase"), ("vocabulary", "OwnerVocabulary")):
            self._write(
                package / definition.directory / f"{module}.py",
                "from pydantic import BaseModel\n"
                + (
                    f"class {name}(BaseModel):\n    value: int = 7\n"
                    if module == "base"
                    else f"class {name}:\n    value = 7\n"
                )
                + f"    class {name}Entity:\n        pass\n"
                f"__all__ = [{name!r}]\n",
            )
        facade = package / f"{definition.module}.py"
        facade_class = f"PublicFacade{definition.suffix}"
        if family == c.Infra.FacadeFamily.M:
            protocol_class = f"PublicFacade{families[c.Infra.FacadeFamily.P].suffix}"
            self._write(
                package / "protocols.py",
                '"""Explicit public protocol facade."""\n'
                f"class {protocol_class}:\n    pass\n"
                f"p = {protocol_class}\n"
                f"__all__ = [{protocol_class!r}, 'p']\n",
            )
        indent = "        " if nested else "    "
        owner_module = f"{package.name}.{definition.directory}"
        imports = (
            f"from {owner_module}.base import OwnerBase as LocalBase\n"
            f"from {owner_module}.vocabulary import OwnerVocabulary\n"
            if publication[0] == "leaf"
            else f"from {owner_module} import OwnerBase as LocalBase, OwnerVocabulary\n"
        )
        self._write(
            facade,
            '"""Explicit public class facade."""\n'
            + imports
            + f"class {facade_class}:\n"
            + ("    class Sample:\n" if nested else "")
            + f"{indent}Base = LocalBase\n"
            + f"{indent}Vocabulary = OwnerVocabulary\n"
            + f"{family} = {facade_class}\n"
            + f"__all__ = [{facade_class!r}, {family!r}]\n",
        )
        with u.Infra.facade_source_project(root) as (project, sources):
            rendered = tm.ok(
                u.Infra.render_type_facade(package, facade, sources, project=project)
                if family == "t"
                else tm.not_none(
                    u.Infra.render_utility_facade(
                        package, family=family, project=project, sources=sources
                    )
                )
            )
        plan = tm.ok(
            u.Tests.conform_plan_result(
                root,
                u.Tests.conform_request(
                    root,
                    what=c.Infra.CodegenConformSurface.FACADES,
                    scope=c.Infra.CodegenConformScope.SELF,
                    mode=c.Infra.CodegenConformMode.CHECK,
                    module=f"{package.name}.{facade.stem}",
                ),
            )
        )
        tm.that(
            u.Tests.codegen_file_text(
                next(file for file in plan.files if file.path == facade)
            ),
            eq=rendered,
        )
        self._write(facade, rendered)
        with u.Infra.facade_source_project(root) as (project, sources):
            repeated = tm.ok(
                u.Infra.render_type_facade(package, facade, sources, project=project)
                if family == "t"
                else tm.not_none(
                    u.Infra.render_utility_facade(
                        package, family=family, project=project, sources=sources
                    )
                )
            )
        tm.that(repeated, eq=rendered)
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    "from importlib import import_module\n"
                    f"facade = import_module('{package.name}.{definition.module}')"
                    f".{facade_class}\n"
                    + ("facade = facade.Sample\n" if nested else "")
                    + f"base = import_module('{package.name}."
                    f"{definition.directory}.base').OwnerBase\n"
                    + f"vocabulary = import_module('{package.name}."
                    f"{definition.directory}.vocabulary').OwnerVocabulary\n"
                    + "assert facade.Base is base\n"
                    + "assert facade.Vocabulary is vocabulary\n"
                    + "assert facade.__bases__ == (object,)\n"
                    + "assert not hasattr(facade, 'value')\n"
                    + "assert not hasattr(facade, 'OwnerBaseEntity')\n"
                    + "from pydantic import BaseModel\n"
                    + "class Payload(BaseModel):\n    item: facade.Base\n"
                    + "payload = Payload.model_validate({'item': {'value': 9}})\n"
                    + "assert type(payload.item) is base\n"
                    + "assert payload.model_dump() == {'item': {'value': 9}}\n",
                ),
                m.Cli.RunRequest(
                    check=False, cwd=root, env={"PYTHONPATH": str(package.parent)}
                ),
            )
        )
        tm.that(u.Cli.process_succeeded(result.outcome), eq=True, msg=result.stderr)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "family", ["c", "m", "p", "u"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "stale_base", [False, True]
    )
    def test_explicit_class_bindings_preserve_authored_upstream_contract(
        self,
        tmp_path: Path,
        family: Literal["c", "m", "p", "u"],
        *,
        stale_base: bool,
    ) -> None:
        """Keep authored bindings and upstream bases without inventing publications."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        spec = u.Infra.facade_families()[family]
        self._write(package / "__init__.py", "")
        self._write(package / spec.directory / "__init__.py", "")
        for name in ("Contracts", "Schema"):
            self._write(
                package / spec.directory / f"{name.lower()}.py",
                f"class SampleFacade{name}:\n"
                f"    class {name}Entity:\n        pass\n"
                f"    {name.upper()}_VALUE = 7\n"
                f"__all__ = ['SampleFacade{name}']\n",
            )
        self._write(
            package.parent / "upstream.py",
            "class Framework:\n    class Sample:\n        pass\n",
        )
        facade = package / f"{spec.module}.py"
        self._write(
            facade,
            "from typing import ClassVar\n"
            "from upstream import Framework\n"
            f"from {package.name}.{spec.directory}.contracts "
            "import SampleFacadeContracts\n\n"
            "class SampleFacade(Framework):\n"
            "    class Sample("
            + ("SampleFacadeContracts, Framework.Sample" if stale_base else "")
            + "):\n"
            "        Contracts: ClassVar[type[SampleFacadeContracts]] = "
            "SampleFacadeContracts\n"
            f"{family} = SampleFacade\n"
            f"__all__ = ['SampleFacade', '{family}']\n",
        )
        rendered = tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family=family))
        )
        tm.that(
            rendered,
            has=(
                "Contracts: ClassVar[type[SampleFacadeContracts]] = "
                "SampleFacadeContracts"
            ),
        )
        self._write(facade, rendered)
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family=family)),
            eq=rendered,
        )
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {package.name}.{spec.module} import {family} as facade\n"
                        f"from {package.name}.{spec.directory}.contracts "
                        "import SampleFacadeContracts\n"
                        f"from {package.name}.{spec.directory}.schema "
                        "import SampleFacadeSchema\n"
                        "from upstream import Framework\n"
                        "assert facade.__bases__ == (Framework,)\n"
                        "assert facade.Sample.__bases__ == "
                        + ("(Framework.Sample,)\n" if stale_base else "(object,)\n")
                        + "assert facade.Sample.Contracts is SampleFacadeContracts\n"
                        "assert facade.Sample.Contracts.ContractsEntity is "
                        "SampleFacadeContracts.ContractsEntity\n"
                        "assert not hasattr(facade.Sample, 'Schema')\n"
                        "assert not hasattr(facade.Sample, 'CONTRACTS_VALUE')\n"
                        "assert not hasattr(facade.Sample, 'SampleFacadeContracts')\n"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False, cwd=root, env={"PYTHONPATH": str(package.parent)}
                ),
            )
        )
        tm.that(u.Cli.process_succeeded(result.outcome), eq=True, msg=result.stderr)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "family", ["c", "m", "p", "u"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "mode", ["explicit", "aggregate", "generated"]
    )
    def test_publication_selection_preserves_upstream_and_new_components(
        self,
        native_consumer: p.Tests.NativeConsumer,
        tmp_path: Path,
        family: Literal["c", "m", "p", "u"],
        mode: Literal["explicit", "aggregate", "generated"],
    ) -> None:
        """Keep selected ancestry while open compositions admit new descendants."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        directory = u.Infra.facade_families()[family].directory
        facade = package / f"{u.Infra.facade_families()[family].module}.py"
        self._write(package / c.Infra.INIT_PY, "")
        self._write(package / directory / c.Infra.INIT_PY, "")
        for name in ("Published", "Selected"):
            self._write(
                package / directory / f"{name.lower()}.py",
                "from typing import ClassVar\n"
                f"class {name}Part:\n"
                f"    {name.upper()}_VALUE: ClassVar[str] = {name.lower()!r}\n"
                f"    class {name}Contract:\n        pass\n"
                f"__all__ = ['{name}Part']\n",
            )
        self._write(
            package / directory / "added.py",
            "from typing import ClassVar\n"
            "from .selected import SelectedPart\n"
            "class AddedPart(SelectedPart):\n"
            "    ADDED_VALUE: ClassVar[str] = 'added'\n"
            "    class AddedContract:\n        pass\n"
            "__all__ = ['AddedPart']\n",
        )
        self._write(
            package.parent / "upstream.py",
            "class Framework:\n"
            "    class Sample:\n"
            "        @classmethod\n"
            "        def read_upstream(cls) -> str:\n"
            "            return 'upstream'\n",
        )
        publication = (
            "        class Registry:\n            Published = PublishedPart\n"
            if mode == "aggregate"
            else "        Published = PublishedPart\n"
            "        Upstream = Framework.Sample\n"
        )
        self._write(
            facade,
            (c.Infra.AUTOGEN_HEADER + "\n" if mode == "generated" else "")
            + f"from {package.name}.{directory} import (\n"
            "    PublishedPart,\n"
            "    SelectedPart,\n"
            ")\n"
            "from upstream import Framework\n"
            "class Facade(Framework):\n"
            "    class Sample(Framework.Sample, SelectedPart, PublishedPart):\n"
            + publication
            + f"{family} = Facade\n__all__ = ['Facade', '{family}']\n",
        )
        service = u.Tests.create_lazy_init_service(root)
        service.module = f"{package.name}.{directory}"
        tm.ok(u.Tests.materialize_lazy_init(service))
        rendered = tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family=family))
        )
        self._write(facade, rendered)
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family=family)),
            eq=rendered,
        )
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name} import {family} as public\n"
            f"from {package.name}.{directory} import (\n"
            "    AddedPart, PublishedPart, SelectedPart,\n"
            ")\n"
            "from upstream import Framework\n"
            "assert public.__bases__ == (Framework,)\n"
            "assert public.Sample.__bases__[0] is Framework.Sample\n"
            "assert public.Sample.read_upstream() == 'upstream'\n"
            "assert SelectedPart in public.Sample.__mro__\n"
            "assert public.Sample.SelectedContract is SelectedPart.SelectedContract\n"
            "assert public.Sample.SELECTED_VALUE == 'selected'\n"
            + (
                "assert public.Sample.Registry.Published is PublishedPart\n"
                "assert PublishedPart in public.Sample.__mro__\n"
                "assert public.Sample.PUBLISHED_VALUE == 'published'\n"
                if mode == "aggregate"
                else "assert public.Sample.Published is PublishedPart\n"
                "assert public.Sample.Upstream is Framework.Sample\n"
                "assert PublishedPart not in public.Sample.__mro__\n"
                "assert not hasattr(public.Sample, 'PUBLISHED_VALUE')\n"
            )
            + (
                "assert AddedPart not in public.Sample.__mro__\n"
                "assert not hasattr(public.Sample, 'ADDED_VALUE')\n"
                "assert not hasattr(public.Sample, 'AddedContract')\n"
                if mode == "explicit"
                else "assert AddedPart in public.Sample.__mro__\n"
                "assert public.Sample.ADDED_VALUE == 'added'\n"
                "assert public.Sample.AddedContract is AddedPart.AddedContract\n"
            ),
            cwd=root,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "family", ["c", "t", "p", "m", "u"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "invalid",
        [
            "Other = missing",
            "Other = Owner.value",
            "Base = Owner\n    Base = Owner",
            "Other: type[str] = Owner",
            "type Other = str",
        ],
    )
    def test_explicit_publication_rejects_ambiguous_bindings(
        self,
        tmp_path: Path,
        family: Literal["c", "t", "p", "m", "u"],
        invalid: str,
    ) -> None:
        """Invalid publications fail loud; authored annotations are never rewritten.

        An alias to an unresolved name fails naming that name, a non-class
        binding and a duplicated binding fail loud, a contradictory annotation
        and a native ``type`` alias survive projection, and the type family
        neither duplicates the owner import nor injects the owner as a base.
        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        spec = u.Infra.facade_families()[family]
        self._write(package / "__init__.py", "")
        self._write(package / spec.directory / "__init__.py", "")
        self._write(
            package / spec.directory / "owner.py",
            "class Owner:\n    value = 7\n__all__ = ['Owner']\n",
        )
        facade = package / f"{spec.module}.py"
        self._write(
            facade,
            '"""Explicit publication."""\n'
            f"from {package.name}.{spec.directory}.owner import Owner\n"
            "class PublicFacade:\n    Base = Owner\n"
            f"    {invalid}\n{family} = PublicFacade\n"
            f"__all__ = ['PublicFacade', '{family}']\n",
        )
        with u.Infra.facade_source_project(root) as (project, sources):
            rendered = (
                u.Infra.render_type_facade(package, facade, sources, project=project)
                if family == "t"
                else tm.not_none(
                    u.Infra.render_utility_facade(
                        package, family=family, project=project, sources=sources
                    )
                )
            )
        failures = {
            # An alias to an unresolved name fails loud, naming that name.
            "Other = missing": "missing",
            "Other = Owner.value": "Non-class binding",
            "Base = Owner\n    Base = Owner": "Ambiguous",
        }
        if invalid in failures:
            tm.fail(rendered, has=failures[invalid])
            return
        projected = tm.ok(rendered)
        # The authored annotation and native alias are never rewritten away.
        tm.that(projected, has=invalid)
        if family == "t":
            tm.that(projected.count(" import Owner\n"), eq=1)
            tm.that(projected, has="class PublicFacade:\n", lacks="class PublicFacade(")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "family", ["c", "t", "m", "p", "u"]
    )
    def test_unselected_inherited_sdk_contract_keeps_real_mro(
        self,
        tmp_path: Path,
        family: Literal["c", "t", "m", "p", "u"],
        native_consumer: p.Tests.NativeConsumer,
    ) -> None:
        """Class-only publication does not globally migrate existing SDK inheritance."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        spec = u.Infra.facade_families()[family]
        self._write(package / "__init__.py", "")
        self._write(package / spec.directory / "__init__.py", "")
        self._write(
            package / spec.directory / "owner.py",
            "from pydantic import BaseModel\n"
            "class Owner(BaseModel):\n    value: int\n"
            "__all__ = ['Owner']\n",
        )
        facade = package / f"{spec.module}.py"
        self._write(
            facade,
            '"""Inherited SDK facade."""\n'
            f"from {package.name}.{spec.directory}.owner import Owner\n"
            "class PublicFacade(Owner):\n    pass\n"
            f"{family} = PublicFacade\n__all__ = ['PublicFacade', '{family}']\n",
        )
        with u.Infra.facade_source_project(root) as (project, sources):
            rendered = tm.ok(
                u.Infra.render_type_facade(package, facade, sources, project=project)
                if family == "t"
                else tm.not_none(
                    u.Infra.render_utility_facade(
                        package, family=family, project=project, sources=sources
                    )
                )
            )
        self._write(facade, rendered)
        with u.Infra.facade_source_project(root) as (project, sources):
            repeated = tm.ok(
                u.Infra.render_type_facade(package, facade, sources, project=project)
                if family == "t"
                else tm.not_none(
                    u.Infra.render_utility_facade(
                        package, family=family, project=project, sources=sources
                    )
                )
            )
        tm.that(repeated, eq=rendered)
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name}.{spec.module} import PublicFacade\n"
            f"from {package.name}.{spec.directory}.owner import Owner\n"
            "assert PublicFacade.__bases__ == (Owner,)\n"
            "assert PublicFacade.model_validate({'value': 8}).value == 8\n",
            cwd=root,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "header", ["plain", "protocol", "commented"]
    )
    def test_long_protocol_owner_bases_are_canonical_before_publication(
        self,
        tmp_path: Path,
        header: str,
    ) -> None:
        """Long owner composition preserves comments, identities and a fixed point."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        self._write(package / "__init__.py", "")
        self._write(package / "_protocols" / "__init__.py", "")
        width = u.Infra.native_tool_setting(
            config.Infra.tooling, "ruff", "line-length", int
        )
        names = tuple(f"Owner{index}" + "X" * (width // 4) for index in range(5))
        imports: list[str] = []
        aliases: list[str] = []
        for index, name in enumerate(names):
            self._write(
                package / "_protocols" / f"owner_{index}.py",
                "from typing import Protocol\n\n"
                f"class {name}:\n"
                f"    class Contract{index}(Protocol):\n"
                "        value: str\n"
                f"__all__ = [{name!r}]\n",
            )
            imports.append(
                f"from {package.name}._protocols.owner_{index} import {name}\n"
            )
            aliases.append(f"        Contract{index} = {name}.Contract{index}\n")
        self._write(
            package / "_protocols" / "__init__.py",
            "".join(
                f"from .owner_{index} import {name}\n"
                for index, name in enumerate(names)
            )
            + f"__all__ = {list(names)!r}\n",
        )
        self._write(
            package.parent / "upstream.py",
            "class ExistingOwner:\n    pass\n",
        )
        declaration = {
            "plain": "    class Sample:\n",
            "protocol": "    class Sample(Protocol):\n",
            "commented": (
                "    class Sample(  # Preserve opening\n"
                "        ExistingOwner,  # Preserve existing owner\n"
                "    ):\n"
            ),
        }[header]
        facade = package / "protocols.py"
        self._write(
            facade,
            "from typing import Protocol\nfrom upstream import ExistingOwner\n"
            + "".join(imports)
            + "\nclass SampleProtocols:\n"
            + declaration
            + "".join(aliases)
            + "\np = SampleProtocols\n__all__ = ['SampleProtocols', 'p']\n",
        )
        rendered = tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="p"))
        )
        tm.that(max(map(len, rendered.splitlines())), lte=width)
        for name in names:
            tm.that(rendered, has=f"        {name},\n")
        if header == "commented":
            tm.that(rendered, has="# Preserve opening")
            tm.that(rendered, has="# Preserve existing owner")
        self._write(facade, rendered)
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="p")), eq=rendered
        )
        output = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from importlib import import_module\n"
                        f"p = import_module({(package.name + '.protocols')!r}).p\n"
                        f"names = {names!r}\n"
                        "owners = tuple(import_module("
                        f"{(package.name + '._protocols.owner_')!r} + str(index))"
                        ".__dict__[name] for index, name in enumerate(names))\n"
                        "assert tuple(base for base in p.Sample.__mro__ "
                        "if base in owners)"
                        " == owners\n"
                        "for index, owner in enumerate(owners):\n"
                        "    name = 'Contract' + str(index)\n"
                        "    assert getattr(p.Sample, name) is getattr(owner, name)\n"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False, cwd=root, env={"PYTHONPATH": str(package.parent)}
                ),
            ),
        )
        tm.that(u.Cli.process_succeeded(output.outcome), eq=True, msg=output.stderr)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_source_bootstrap_protocol_facade_reuses_canonical_holder_mro(
        self,
        tmp_path: Path,
    ) -> None:
        """Public planning follows the bootstrap owner instead of stale Base parts."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        self._write(package / "__init__.py", "")
        self._write(package / "_protocols" / "__init__.py", "")
        self._write(
            package / "_protocols" / "base.py",
            "from typing import Protocol, runtime_checkable\n\n"
            "class ProtocolsBase:\n"
            "    @runtime_checkable\n"
            "    class Contract(Protocol):\n"
            "        @property\n"
            "        def stale(self) -> str: ...\n"
            "__all__ = ['ProtocolsBase']\n",
        )
        self._write(
            package / "_protocols" / "owner.py",
            "from typing import Protocol, runtime_checkable\n\n"
            "class ProtocolsOwner:\n"
            "    @runtime_checkable\n"
            "    class Contract(Protocol):\n"
            "        @property\n"
            "        def canonical(self) -> str: ...\n"
            "__all__ = ['ProtocolsOwner']\n",
        )
        facade = package / "protocols.py"
        self._write(
            facade,
            "# AUTO-GENERATED FILE - Source bootstrap protocol facade.\n"
            "from typing import Protocol\n"
            f"from {package.name}._protocols.owner import ProtocolsOwner\n\n"
            "class Protocols:\n"
            "    class Infra(ProtocolsOwner):\n"
            "        pass\n\n"
            "p = Protocols\n"
            "__all__ = ['Protocols', 'p']\n",
        )

        rendered = tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="p"))
        )
        tm.that(rendered, has="class Infra(ProtocolsOwner):")
        tm.that(rendered, lacks="ProtocolsBase")
        plan = tm.ok(
            FlextInfraCodegenConform.Generate(
                state=m.Infra.CodegenConformState(repository_root=root),
            ).plan(
                u.Tests.conform_request(
                    root,
                    what=c.Infra.CodegenConformSurface.FACADES,
                    scope=c.Infra.CodegenConformScope.SELF,
                    mode=c.Infra.CodegenConformMode.CHECK,
                    module=f"{package.name}.{facade.stem}",
                )
            )
        )
        tm.that(
            u.Tests.codegen_file_text(
                next(file for file in plan.files if file.path == facade)
            ),
            eq=rendered,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("length_delta", [0, 16])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "parenthesized", [False, True]
    )
    def test_published_import_width_preserves_mro_and_lazy_exports(
        self,
        tmp_path: Path,
        length_delta: int,
        *,
        parenthesized: bool,
    ) -> None:
        """Preserve MRO and lazy exports around the configured import budget.

        Verify generated exports in the fresh consumer, not the publisher's
        previously imported empty initializer, which file publication cannot reload.
        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        self._write(package / c.Infra.INIT_PY, "")
        width = u.Infra.native_tool_setting(
            config.Infra.tooling, "ruff", "line-length", int
        )
        owner = "Owner" + "X" * ((width + length_delta) // 2)
        family = u.Infra.facade_family_declared_by(c.Infra.UTILITIES_PY)
        self._write(package / family.directory / c.Infra.INIT_PY, "")
        module = "owner_" + "x" * max(
            0, width - len(f"from {package.name}.{family.directory}.owner_ import (")
        )
        self._write(
            package / family.directory / f"{module}.py",
            f'class {owner}:\n    """Canonical behavior owner."""\n'
            '    marker = "owner"\n'
            "    @classmethod\n    def read(cls) -> str:\n"
            "        return cls.marker\n"
            f'__all__ = ["{owner}"]\n',
        )
        barrel_name = f"{package.name}.{family.directory}"
        owner_module = f"{barrel_name}.{module}"
        facade = package / c.Infra.UTILITIES_PY
        self._write(
            facade,
            '"""Public utility facade.\n\n'
            "Copyright (c) 2026 FLEXT Team. All rights reserved.\n"
            'SPDX-License-Identifier: MIT\n"""\n\n'
            f"from {package.name}.{family.directory}.{module} import "
            f"{f'({owner})' if parenthesized else owner}\n\n\n"
            f'class Utilities({owner}):\n    """Compose the canonical owner."""\n\n\n'
            'u = Utilities\n\n__all__ = ["Utilities", "u"]\n',
        )
        script = (
            "from pathlib import Path\n"
            "from flext_infra import config, u\n"
            "from tests import c, r, tm, u as test_u\n"
            f"root = Path({str(root)!r})\n"
            f"package = Path({str(package)!r})\n"
            f"facade = Path({str(facade)!r})\n"
            "tm.that(u.Infra.native_tool_setting("
            "config.Infra.tooling, 'ruff', 'line-length', int), "
            f"eq={width})\n"
            "from importlib import import_module\n"
            f"before = import_module({(package.name + '.utilities')!r}).u\n"
            "expected = tuple(item.__name__ for item in before.__mro__)\n"
            "class Receiver(before):\n    marker = 'facade'\n"
            "tm.that(before.read(), eq='owner')\n"
            "tm.that(Receiver.read(), eq='facade')\n"
            "rendered = tm.ok(tm.not_none(u.Infra.render_utility_facade(package)))\n"
            "tm.ok(u.Cli.atomic_write_text_file(facade, rendered))\n"
            "from runpy import run_path\n"
            "projected = run_path(str(facade))['u']\n"
            "tm.that(projected.read(), eq='owner')\n"
            "class ProjectedReceiver(projected):\n    marker = 'facade'\n"
            "tm.that(ProjectedReceiver.read(), eq='facade')\n"
            "service = test_u.Tests.create_lazy_init_service(root)\n"
            "tm.ok(test_u.Tests.materialize_lazy_init(service))\n"
            "tm.ok(tm.not_none(u.Infra.render_utility_facade(package)), eq=rendered)\n"
            "initializer = package / '__init__.py'\n"
            "published = tm.ok(u.Cli.atomic_read_binary_file_state(\n"
            "    initializer, required=True))\n"
            "tm.ok(test_u.Tests.materialize_lazy_init(service))\n"
            "tm.that(tm.ok(u.Cli.atomic_read_binary_file_state(\n"
            "    initializer, required=True)), eq=published)\n"
            "tm.ok(tm.not_none(u.Infra.render_utility_facade(package)), eq=rendered)\n"
            "with u.Infra.facade_source_project(root) as binding:\n"
            f"    barrel = binding[0].get_module({barrel_name!r})\n"
            f"    leaf = binding[0].get_module({owner_module!r})\n"
            f"    tm.that(barrel.get_attributes()[{owner!r}].get_object() is "
            f"leaf.get_attributes()[{owner!r}].get_object(), eq=True)\n"
            "for path in (initializer, package / "
            f"{family.directory!r} / '__init__.py', facade):\n"
            "    state = tm.ok(u.Cli.atomic_read_binary_file_state(\n"
            "        path, required=True))\n"
            "    tm.that(max(map(len, state.content.decode().splitlines())), "
            f"lte={width})\n"
            "print(repr(expected))\n"
        )
        environment = {
            "PYTHONPATH": str(Path(__file__).resolve().parents[4])
            + ":"
            + str(package.parent),
        }
        result = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", script),
                m.Cli.RunRequest(check=False, cwd=root, env=environment),
            )
        )
        tm.that(u.Cli.process_succeeded(result.outcome), eq=True, msg=result.stderr)
        consumer = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from importlib import import_module\n"
                        "from tests import c, r, tm\n"
                        f"from {package.name} import u\n"
                        f"barrel = import_module({barrel_name!r})\n"
                        f"leaf = import_module({owner_module!r})\n"
                        f"tm.that(barrel.{owner} is leaf.{owner}, eq=True)\n"
                        "class Receiver(u):\n    marker = 'facade'\n"
                        "tm.that(u.read(), eq='owner')\n"
                        "tm.that(Receiver.read(), eq='facade')\n"
                        "print(repr(tuple(item.__name__ for item in u.__mro__)))\n"
                    ),
                ),
                m.Cli.RunRequest(check=False, cwd=root, env=environment),
            )
        )
        tm.that(
            u.Cli.process_succeeded(consumer.outcome),
            eq=True,
            msg=(
                f"consumer stderr:\n{consumer.stderr}\n"
                f"consumer stdout:\n{consumer.stdout}\n"
                f"publisher stdout:\n{result.stdout}\n"
                "published __init__.py:\n"
                f"{
                    (package / c.Infra.INIT_PY).read_text(encoding=c.DEFAULT_ENCODING)
                }\n"
                "published utilities.py:\n"
                f"{facade.read_text(encoding=c.DEFAULT_ENCODING)}"
            ),
        )
        tm.ok(result.stdout.endswith(consumer.stdout))
        checked = tm.ok(
            u.Cli.run(
                (
                    c.Infra.RUFF,
                    c.Infra.CHECK,
                    "--no-fix",
                    "--config",
                    str(Path(__file__).resolve().parents[4] / c.PYPROJECT_FILENAME),
                    "--line-length",
                    str(width),
                    str(facade),
                    str(package / c.Infra.INIT_PY),
                ),
                m.Cli.RunRequest(check=False, cwd=root),
            )
        )
        tm.that(
            u.Cli.process_succeeded(checked.outcome),
            eq=True,
            msg=checked.stdout + checked.stderr,
        )
        consumer_path = package.parent / "consumer.py"
        self._write(
            consumer_path,
            f"from {barrel_name} import (\n    {owner},\n)\n\n"
            f"value: {owner} = {owner}()\n"
            f"owner: type[{owner}] = {owner}\n",
        )
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    c.Infra.PYREFLY,
                    c.Infra.CHECK,
                    "--search-path",
                    str(package.parent),
                    "--python-interpreter-path",
                    sys.executable,
                    str(consumer_path),
                ),
                m.Cli.RunRequest(check=False, cwd=root, env=environment),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(result.outcome),
            eq=True,
            msg=result.stdout + result.stderr,
        )

    @staticmethod
    def _write(path: Path, source: str) -> None:
        """Create one fixture source through the canonical atomic writer."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(u.Cli.atomic_write_text_file(path, source))
        root = next(
            (parent for parent in path.parents if (parent / c.GIT_DIR_NAME).exists()),
            None,
        )
        if root is not None:
            u.Tests.git_bootstrap(root, ("add", "--", str(path.relative_to(root))))
