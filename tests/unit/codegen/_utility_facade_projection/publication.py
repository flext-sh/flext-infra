"""Public evidence for declared utility-facade projection.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import Literal

import flext_infra
from tests import c, m, p, tm, u
from tests.unit.codegen._utility_facade_projection.owner_publication import (
    UtilityFacadeOwnerPublication,
)


class UtilityFacadePublication(UtilityFacadeOwnerPublication):
    """Exercise public facade publication and native contract identities."""

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("family", ["u", "m"])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "departure", ["absent", "moved", "unpublished"]
    )
    def test_departed_generated_owner_ignores_barrel_export_freshness(
        self,
        tmp_path: Path,
        departure: str,
        family: Literal["u", "m"],
        native_consumer: p.Tests.NativeConsumer,
    ) -> None:
        """Current leaf owners determine the first plan without publishing inputs."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        declaration = u.Infra.facade_families()[family]
        owners = package / declaration.directory
        barrel = owners / c.Infra.INIT_PY
        facade = package / f"{declaration.module}.py"
        marker = c.Infra.AUTOGEN_HEADER + "\n"
        original = (
            marker + f"from {package.name}.{declaration.directory} import "
            "ClientOwner, DepartedOwner\n"
            "class Utilities:\n"
            "    class Domain(ClientOwner, DepartedOwner):\n        pass\n"
            f"{family} = Utilities\n__all__ = ['Utilities', {family!r}]\n"
        )
        stale = marker + "__all__ = ['ClientOwner', 'DepartedOwner']\n"
        refreshed = (
            marker + "from .client import ClientOwner\n__all__ = ['ClientOwner']\n"
        )
        if departure == "unpublished":
            stale = (
                marker + "from .client import ClientOwner\n"
                "from .departed import DepartedOwner\n"
                "__all__ = ['ClientOwner', 'DepartedOwner']\n"
            )
        sources = {
            package / c.Infra.INIT_PY: "",
            owners / "client.py": (
                "class ClientOwner:\n    marker = 'current'\n"
                "__all__ = ['ClientOwner']\n"
            ),
            barrel: stale,
            facade: original,
        }
        if departure == "moved":
            sources[package / "services" / "runtime.py"] = (
                "class DepartedOwner:\n    marker = 'moved'\n"
                "__all__ = ['DepartedOwner']\n"
            )
        elif departure == "unpublished":
            sources[owners / "departed.py"] = (
                "class DepartedOwner:\n    departed = 'retained-implementation'\n"
                "__all__ = []\n"
            )
        for path, source in sources.items():
            self._write(path, source)
        originals = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
            for path in sources
        )
        projections: list[str] = []
        for candidate in (stale, refreshed):
            with u.Infra.facade_source_project(
                root,
                planned_sources={barrel: candidate},
            ) as (project, contents):
                rendered = tm.ok(
                    tm.not_none(
                        u.Infra.render_utility_facade(
                            package, family=family, project=project, sources=contents
                        )
                    )
                )
                projections.append(rendered)
            tm.ok(u.Cli.atomic_verify_binary_file_states(originals))
            with u.Infra.facade_source_project(
                root,
                planned_sources={barrel: candidate, facade: rendered},
            ) as (project, contents):
                tm.ok(
                    tm.not_none(
                        u.Infra.render_utility_facade(
                            package, family=family, project=project, sources=contents
                        )
                    ),
                    eq=rendered,
                )
            tm.ok(u.Cli.atomic_verify_binary_file_states(originals))
        tm.that(projections[0], eq=projections[1])
        tm.fail("DepartedOwner" in projections[0])
        candidate = tmp_path / "candidate" / "src" / package.name
        for path, source in sources.items():
            self._write(candidate / path.relative_to(package), source)
        self._write(candidate / facade.name, projections[0])
        self._write(candidate / declaration.directory / c.Infra.INIT_PY, refreshed)
        native_consumer(
            "from flext_tests import tm\n"
            f"sys.path.insert(0, {str(candidate.parent)!r})\n"
            f"from {package.name}.{declaration.module} import {family}\n"
            f"tm.that({family}.Domain.marker, eq='current')\n"
            f"tm.fail(hasattr({family}.Domain, 'departed'))\n",
            cwd=root,
        )
        tm.ok(u.Cli.atomic_verify_binary_file_states(originals))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "ownership",
        [
            "authored-facade",
            "authored-barrel",
            "unrelated-module",
            "declared-alias",
            "unresolved-external",
        ],
    )
    def test_unresolved_base_requires_generated_family_provenance(
        self,
        tmp_path: Path,
        ownership: str,
        native_consumer: p.Tests.NativeConsumer,
    ) -> None:
        """Missing owners are rejected while declared aliases retain native identity."""
        _, package = u.Tests.create_lazy_init_workspace(tmp_path)
        family = u.Infra.facade_family_declared_by(c.Infra.UTILITIES_PY)
        owners = package / family.directory
        marker = c.Infra.AUTOGEN_HEADER + "\n"
        provider = (
            f"{package.name}.unrelated"
            if ownership == "unrelated-module"
            else f"{package.name}.{family.directory}"
        )
        if ownership == "unresolved-external":
            provider = f"{package.name}_absent"
        imported = (
            "ClientOwner as MissingOwner"
            if ownership == "declared-alias"
            else "MissingOwner"
        )
        sources = {
            package / c.Infra.INIT_PY: "",
            owners / c.Infra.INIT_PY: (
                ("" if ownership == "authored-barrel" else marker) + "__all__ = []\n"
            ),
            owners / "client.py": (
                "class ClientOwner:\n    pass\n__all__ = ['ClientOwner']\n"
            ),
            package / "unrelated.py": "__all__ = []\n",
            package / c.Infra.UTILITIES_PY: (
                ("" if ownership == "authored-facade" else marker)
                + f"from {provider} import {imported}\n"
                "class Utilities:\n    class Domain(MissingOwner):\n        pass\n"
                "u = Utilities\n__all__ = ['Utilities', 'u']\n"
            ),
        }
        for path, source in sources.items():
            self._write(path, source)
        originals = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
            for path in sources
        )
        unresolved = provider if ownership == "unresolved-external" else "MissingOwner"
        if ownership == "declared-alias":
            rendered = tm.ok(tm.not_none(u.Infra.render_utility_facade(package)))
            tm.ok(u.Cli.atomic_verify_binary_file_states(originals))
            candidate = tmp_path / "candidate" / package.name
            for path, source in sources.items():
                self._write(candidate / path.relative_to(package), source)
            self._write(candidate / c.Infra.UTILITIES_PY, rendered)
            native_consumer(
                "from flext_tests import tm\n"
                f"sys.path.insert(0, {str(candidate.parent)!r})\n"
                f"from {package.name}.utilities import u\n"
                f"from {package.name}.{family.directory}.client import ClientOwner\n"
                "tm.that(u.Domain.__bases__[0] is ClientOwner, truth=True)\n",
                cwd=candidate.parent,
            )
        else:
            tm.fail(
                tm.not_none(u.Infra.render_utility_facade(package)),
                has=unresolved,
            )
        tm.ok(u.Cli.atomic_verify_binary_file_states(originals))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_owner_inheriting_a_sourceless_stdlib_module_orders_natively(
        self,
        tmp_path: Path,
    ) -> None:
        """An owner based on a frozen stdlib alias keeps its native C3 order.

        ``collections.abc`` has no source file on the supported interpreter;
        the planning project must resolve it like the live project does.
        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        directory = u.Infra.facade_family_declared_by(c.Infra.UTILITIES_PY).directory
        facade = package / c.Infra.UTILITIES_PY
        sources = {
            package / "__init__.py": (
                f"from {package.name}.utilities import Utilities, u\n"
                "__all__ = ['Utilities', 'u']\n"
            ),
            package / directory / "__init__.py": (
                f"from {package.name}.{directory}.registry import RegistryOwner\n"
                "__all__ = ['RegistryOwner']\n"
            ),
            package / directory / "registry.py": (
                "from collections.abc import Iterator, Mapping\n"
                "class RegistryOwner(Mapping):\n"
                "    def __getitem__(self, key: str) -> str:\n"
                "        return key\n"
                "    def __iter__(self) -> Iterator[str]:\n"
                "        return iter(('registry-value',))\n"
                "    def __len__(self) -> int:\n"
                "        return 1\n"
                "__all__ = ['RegistryOwner']\n"
            ),
            facade: (
                f"from {package.name}.{directory} import RegistryOwner\n"
                "class Utilities(RegistryOwner):\n"
                "    pass\n"
                "u = Utilities\n__all__ = ['Utilities', 'u']\n"
            ),
        }
        for path, source in sources.items():
            self._write(path, source)
        rendered = tm.ok(tm.not_none(u.Infra.render_utility_facade(package)))
        self._write(facade, rendered)
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        tm.ok(tm.not_none(u.Infra.render_utility_facade(package)), eq=rendered)
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from collections.abc import Mapping; "
                        f"from {package.name} import u; "
                        "assert issubclass(u, Mapping); "
                        "print(list(u()))"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False, cwd=root, env={"PYTHONPATH": str(package.parent)}
                ),
            ),
        )
        tm.that(u.Cli.process_succeeded(result.outcome), eq=True, msg=result.stderr)
        tm.that(result.stdout.strip(), eq="['registry-value']")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("multiline", [False, True])
    def test_protocol_annotation_projects_owner_and_converges(
        self,
        tmp_path: Path,
        *,
        multiline: bool,
    ) -> None:
        """An owned annotation supplies its protocol without changing other code."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        self._write(package / "__init__.py", "")
        self._write(
            package / "services" / "payload.py",
            "from flext_sample import p\n"
            "def consume(value: p.Sample.Payload) -> None:\n    pass\n"
            "def foreign(value: p.Other.Unused) -> None:\n    pass\n",
        )
        self._write(
            package / "_protocols" / "payload.py",
            "from typing import Protocol, runtime_checkable\n"
            "class PayloadOwner:\n"
            "    preserved = 'unchanged'\n"
            "    @runtime_checkable\n"
            "    class Payload(Protocol):\n"
            "        value: str\n"
            "__all__ = ['PayloadOwner']\n",
        )
        self._write(
            package / "_protocols" / "unused.py",
            "class UnusedOwner:\n    class Unused:\n        pass\n",
        )
        self._write(
            package.parent / "foreign_package" / "__init__.py",
            "from flext_core import p\n__all__ = ['p']\n",
        )
        self._write(
            package / "foreign_consumer.py",
            "from foreign_package import p\n"
            "def foreign(value: p.Sample.Unused) -> None:\n    pass\n",
        )
        self._write(
            package / "shadowed_consumer.py",
            "from flext_sample import p\n"
            "def parameter(p):\n    return p.Sample.Unused\n"
            "def assigned():\n    p = 0\n    return p.Sample.Unused\n",
        )
        facade = package / "protocols.py"
        header = (
            "    class Sample(\n        FlextProtocols,\n    ):\n"
            if multiline
            else ("    class Sample(FlextProtocols):\n")
        )
        original = (
            "from flext_core import FlextProtocols\n\n"
            "class FlextSampleProtocols(FlextProtocols):\n"
            + header
            + "        pass\n\np = FlextSampleProtocols\n\n"
            + '__all__ = ["FlextSampleProtocols", "p"]\n'
        )
        self._write(facade, original)

        service = u.Tests.create_lazy_init_service(root)
        family = u.Infra.facade_family_declared_by(facade.name)
        service.module = f"{package.name}.{family.directory}"
        tm.ok(u.Tests.materialize_lazy_init(service))
        before = tm.ok(u.Cli.atomic_read_binary_file_state(facade, required=True))
        updated = tm.ok(tm.not_none(u.Infra.render_utility_facade(package, family="p")))

        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(facade, required=True)),
            eq=before,
        )
        self._write(facade, updated)
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="p")), eq=updated
        )
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from flext_sample import p\n"
                        "class Value:\n    value = 'payload'\n"
                        "assert isinstance(Value(), p.Sample.Payload)\n"
                        "assert p.Sample.preserved == 'unchanged'\n"
                        "assert not hasattr(p.Sample, 'Unused')\n"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False, cwd=root, env={"PYTHONPATH": str(package.parent)}
                ),
            ),
        )
        tm.that(u.Cli.process_succeeded(result.outcome), eq=True, msg=result.stderr)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("multiline", [False, True])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "organizer_protocol", [False, True]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "import_alias", [False, True]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "owner_state", [(False, False), (False, True), (True, False), (True, True)]
    )
    def test_protocol_owner_precedes_terminal_protocol_base(
        self,
        tmp_path: Path,
        *,
        multiline: bool,
        organizer_protocol: bool,
        import_alias: bool,
        owner_state: tuple[bool, bool],
    ) -> None:
        """Both source forms import and expose the real structural protocol."""
        shadow, inherited_owner = owner_state
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        self._write(package / "__init__.py", "")
        self._write(
            package.parent / "upstream.py",
            "from typing import Protocol\n"
            "class ParentProtocols(Protocol):\n    pass\n"
            "p = ParentProtocols\n__all__ = ['ParentProtocols', 'p']\n",
        )
        self._write(
            package / "services" / "payload.py",
            "from flext_sample import p\n"
            "def consume(value: p.Sample.Payload) -> None:\n    pass\n",
        )
        self._write(
            package / "_protocols" / "payload.py",
            "from typing import Protocol, runtime_checkable\n\n"
            f"class PayloadOwner{'(Protocol)' if organizer_protocol else ''}:\n"
            "    @runtime_checkable\n"
            "    class Payload(Protocol):\n        value: str\n"
            "__all__ = ['PayloadOwner']\n",
        )
        self._write(
            package / "other.py",
            "from typing import Protocol\n"
            "class PayloadOwner:\n"
            "    class Payload(Protocol):\n        other: int\n",
        )
        facade = package / "protocols.py"
        owner_name = "ImportedOwner" if import_alias else "PayloadOwner"
        bases = f"{owner_name}, p" if shadow and inherited_owner else "p"
        header = (
            f"    class Sample(\n        {bases},\n        Protocol,\n    ):\n"
            if multiline
            else f"    class Sample({bases}, Protocol):\n"
        )
        owner_import = (
            f"from flext_sample._protocols import PayloadOwner as {owner_name}\n"
            if shadow
            else ""
        )
        body = (
            (
                f"        Payload: type[{owner_name}.Payload] = (\n"
                f"            {owner_name}.Payload\n"
                "        )\n"
                if multiline
                else (
                    f"        Payload: type[{owner_name}.Payload] = "
                    f"{owner_name}.Payload\n"
                )
            )
            if shadow
            else "        pass\n"
        )
        self._write(
            facade,
            "from typing import Protocol\n\nfrom upstream import p\n\n"
            "from flext_sample.other import PayloadOwner as OtherOwner\n"
            + owner_import
            + "\n"
            + "class FlextSampleProtocols(p):\n"
            + header
            + body
            + "        Unrelated: type[OtherOwner.Payload] = OtherOwner.Payload\n"
            + "\np = FlextSampleProtocols\n\n"
            + '__all__ = ["FlextSampleProtocols", "p"]\n',
        )

        service = u.Tests.create_lazy_init_service(root)
        family = u.Infra.facade_family_declared_by(facade.name)
        service.module = f"{package.name}.{family.directory}"
        tm.ok(u.Tests.materialize_lazy_init(service))
        updated = tm.ok(tm.not_none(u.Infra.render_utility_facade(package, family="p")))
        self._write(facade, updated)
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="p")), eq=updated
        )
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        output = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from flext_sample import p\n"
                        "from typing import get_type_hints\n"
                        "from flext_sample._protocols import PayloadOwner\n"
                        "from flext_sample.other import PayloadOwner as OtherOwner\n"
                        "class Value:\n    value = 'payload'\n"
                        "class Missing:\n    pass\n"
                        "assert p.Sample.Payload is PayloadOwner.Payload\n"
                        "assert p.Sample.Unrelated is OtherOwner.Payload\n"
                        "assert get_type_hints(p.Sample)['Unrelated'] == "
                        "type[OtherOwner.Payload]\n"
                        "assert PayloadOwner in p.Sample.__mro__\n"
                        "assert 'Payload' not in get_type_hints(p.Sample)\n"
                        "assert isinstance(Value(), p.Sample.Payload)\n"
                        "assert not isinstance(Missing(), p.Sample.Payload)\n"
                        "print('protocol-proven')\n"
                    ),
                ),
                m.Cli.RunRequest(
                    check=False, cwd=root, env={"PYTHONPATH": str(package.parent)}
                ),
            ),
        )
        tm.that(u.Cli.process_succeeded(output.outcome), eq=True, msg=output.stderr)
        tm.that(output.stdout.strip(), eq="protocol-proven")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("published", "actual"),
        [("AclAllow", "AclTarget"), ("RegistryBound", "ServerReference")],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("managed", [False, True])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("collision", [False, True])
    def test_protocol_projection_rejects_unproven_renamed_contract(
        self,
        tmp_path: Path,
        published: str,
        actual: str,
        *,
        managed: bool,
        collision: bool,
    ) -> None:
        """Managed projections consume source contracts, never obsolete aliases."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        self._write(package / "__init__.py", "")
        self._write(
            package / "_protocols" / "payload.py",
            "from typing import Protocol\n"
            "class PayloadOwner:\n"
            f"    class {actual}(Protocol):\n        value: str\n"
            + (
                f"    class {published}(Protocol):\n        registry: str\n"
                if collision
                else ""
            )
            + "__all__ = ['PayloadOwner']\n",
        )
        facade = package / "protocols.py"
        self._write(
            facade,
            (f"{c.Infra.AUTOGEN_HEADER}\n" if managed else "")
            + "from flext_sample._protocols import PayloadOwner\n"
            "class FlextSampleProtocols:\n"
            "    class Sample(PayloadOwner):\n"
            f"        {published}: type[PayloadOwner.{actual}] = "
            f"PayloadOwner.{actual}\n"
            "p = FlextSampleProtocols\n"
            "__all__ = ['FlextSampleProtocols', 'p']\n",
        )
        service = u.Tests.create_lazy_init_service(root)
        service.module = f"{package.name}._protocols"
        tm.ok(u.Tests.materialize_lazy_init(service))
        if managed:
            rendered = tm.ok(
                tm.not_none(u.Infra.render_utility_facade(package, family="p"))
            )
            self._write(facade, rendered)
            tm.ok(
                tm.not_none(u.Infra.render_utility_facade(package, family="p")),
                eq=rendered,
            )
            tree = ast.parse(rendered)
            tm.that(
                any(
                    isinstance(node, ast.AnnAssign)
                    and isinstance(node.target, ast.Name)
                    and node.target.id == published
                    for node in ast.walk(tree)
                ),
                eq=False,
            )
            return
        # An authored facade keeps its declared annotation; it is never
        # rewritten into an unproven alias of another contract.
        tm.that(
            tm.ok(tm.not_none(u.Infra.render_utility_facade(package, family="p"))),
            has=(f"{published}: type[PayloadOwner.{actual}] = PayloadOwner.{actual}"),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_empty_subclass_yields_to_declared_model_owner(
        self,
        native_consumer: p.Tests.NativeConsumer,
        tmp_path: Path,
    ) -> None:
        """A retired generated base cannot hide the canonical inherited model."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        directory = u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        facade = package / c.Infra.MODELS_PY
        self._write(package / c.Infra.INIT_PY, "")
        self._write(
            package / directory / "owners.py",
            "class ModelOwner:\n"
            "    class Payload:\n"
            "        pass\n"
            "__all__ = ['ModelOwner']\n",
        )
        self._write(
            facade,
            c.Infra.AUTOGEN_HEADER
            + "\n"
            + f"from {package.name}.{directory}.owners import ModelOwner\n"
            "class Facade(ModelOwner):\n"
            "    class Payload(RetiredGeneratedModel):\n"
            '        """Obsolete generated publication."""\n'
            "m = Facade\n__all__ = ['Facade', 'm']\n",
        )
        service = u.Tests.create_lazy_init_service(root)
        service.module = f"{package.name}.{directory}"
        tm.ok(u.Tests.materialize_lazy_init(service))
        rendered = tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="m"))
        )
        self._write(facade, rendered)
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="m")), eq=rendered
        )
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name} import m as public\n"
            f"from {package.name}.{directory} import ModelOwner\n"
            "assert public.Payload is ModelOwner.Payload\n",
            cwd=root,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("family", ["p", "m"])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "annotation", ["none", "matching", "unresolved"]
    )
    def test_generated_contract_aliases_use_canonical_inherited_declarations(
        self,
        native_consumer: p.Tests.NativeConsumer,
        tmp_path: Path,
        family: Literal["p", "m"],
        *,
        annotation: Literal["none", "matching", "unresolved"],
    ) -> None:
        """Derived aliases cannot replace real contracts or create legacy names."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        declaration = u.Infra.facade_families()[family]
        directory = declaration.directory
        module = f"{declaration.module}{c.Infra.EXT_PYTHON}"
        self._write(package / c.Infra.INIT_PY, "")
        protocol = family == "p"
        base = "Protocol" if protocol else "BaseModel"
        decorator = "    @runtime_checkable\n" if protocol else ""
        self._write(
            package / directory / "payload.py",
            (
                "from typing import Protocol, runtime_checkable\n"
                if protocol
                else "from pydantic import BaseModel\n"
            )
            + "class PayloadOwner:\n"
            + decorator
            + f"    class RegistryBound({base}):\n        registry: str\n"
            + decorator
            + f"    class ServerReference({base}):\n        server_type: str\n"
            + decorator
            + f"    class AclTarget({base}):\n        target_dn: str\n"
            + "__all__ = ['PayloadOwner']\n",
        )
        self._write(
            package / "foreign.py",
            "class ForeignOwner:\n    class Extra:\n        pass\n",
        )
        facade = package / module
        self._write(
            facade,
            c.Infra.AUTOGEN_HEADER
            + "\n"
            + ("from typing import Protocol, runtime_checkable\n" if protocol else "")
            + f"from {package.name}.{directory} import PayloadOwner\n"
            + f"from {package.name}.foreign import ForeignOwner\n"
            + "class Facade:\n"
            + ("    @runtime_checkable\n" if protocol else "")
            + "    class Sample(PayloadOwner"
            + (", Protocol" if protocol else "")
            + "):\n"
            + "".join(
                f"        {published}"
                + (
                    f": type[PayloadOwner.{actual}]"
                    if annotation == "matching"
                    else ": type[MissingContract]"
                    if annotation == "unresolved"
                    else ""
                )
                + f" = PayloadOwner.{actual}\n"
                for published, actual in (
                    ("AclAllow", "AclTarget"),
                    ("RegistryBound", "ServerReference"),
                )
            )
            + "        Extra = ForeignOwner.Extra\n"
            + "        marker = 'retained'\n"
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
            f"from {package.name}.{directory} import PayloadOwner\n"
            f"from {package.name}.foreign import ForeignOwner\n"
            "assert public.Sample.RegistryBound is PayloadOwner.RegistryBound\n"
            "assert public.Sample.ServerReference is PayloadOwner.ServerReference\n"
            "assert public.Sample.AclTarget is PayloadOwner.AclTarget\n"
            "assert public.Sample.Extra is ForeignOwner.Extra\n"
            "assert public.Sample.marker == 'retained'\n"
            "assert not hasattr(public.Sample, 'AclAllow')\n"
            + (
                "class Bound:\n    registry = 'bound'\n"
                "class Reference:\n    server_type = 'reference'\n"
                "bound = Bound()\nreference = Reference()\n"
                "assert isinstance(bound, public.Sample.RegistryBound)\n"
                "assert not isinstance(reference, public.Sample.RegistryBound)\n"
                if protocol
                else "bound = public.Sample.RegistryBound(registry='bound')\n"
            )
            + "assert bound.registry == 'bound'\n",
            cwd=root,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_codegen_models_are_usable_through_the_composed_facade() -> None:
        """Consume both codegen families through the actual generated namespace."""
        context = m.Infra.ModuleSkeletonRenderContext(
            class_name="GeneratedPayload",
            base_class="PayloadBase",
            base_module="fixture_base",
            docstring="Generated payload fixture.",
        )
        tm.that(
            m.Infra.ModuleSkeletonRenderContext.model_validate(context.model_dump()),
            eq=context,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_process_options_is_usable_through_the_inherited_public_model() -> None:
        """The real process producer exposes its payload through the model MRO."""
        payload = b"  process input\n"
        environment = {"FLEXT_PROCESS_FIXTURE": "child value"}
        options = m.Cli.ProcessOptions(env=environment, input_data=payload)

        tm.that(options.input_data, eq=payload)
        tm.that(options.env, eq=environment)
        tm.that(
            m.Cli.ProcessOptions.model_validate(options.model_dump()),
            eq=options,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_model_projection_preserves_inherited_family_order_at_runtime(
        self,
        tmp_path: Path,
    ) -> None:
        """Declared model owners compose before any consumer requests their payload."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        self._write(package / "__init__.py", "from .models import m\n")
        for module, owner, payload in (
            ("render", "RenderOwner", "RenderPayload"),
            ("toolchain", "ToolchainOwner", "ToolchainPayload"),
            ("extra", "ExtraOwner", "ExtraPayload"),
        ):
            self._write(
                package / "_models" / f"{module}.py",
                f"class {owner}:\n    class {payload}:\n        pass\n"
                f"__all__ = ['{owner}']\n",
            )
        self._write(
            package / "_models" / "_codegen" / "base.py",
            "from ..render import RenderOwner\n"
            "from ..toolchain import ToolchainOwner\n"
            "class CodegenOwner(ToolchainOwner, RenderOwner):\n    pass\n"
            "__all__ = ['CodegenOwner']\n",
        )
        facade = package / "models.py"
        self._write(
            facade,
            "from ._models._codegen.base import CodegenOwner\n"
            "class Facade:\n    class Sample(CodegenOwner):\n        pass\n"
            "m = Facade\n__all__ = ['Facade', 'm']\n",
        )
        consumer = package / "consumer.py"
        self._write(
            consumer,
            "from flext_sample import m\n"
            "m.Sample.RenderPayload()\n"
            "m.Sample.ToolchainPayload()\n"
            "completed = True\n",
        )
        rendered = tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="m"))
        )
        self._write(facade, rendered)
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        entrypoint = root / "consume.py"
        self._write(
            entrypoint,
            "from flext_sample.consumer import completed\n"
            "from flext_sample import m\nm.Sample.ExtraPayload()\nassert completed\n",
        )
        result = tm.ok(
            u.Cli.run(
                [sys.executable, str(entrypoint)],
                m.Cli.RunRequest(
                    check=False, cwd=root, env={"PYTHONPATH": str(package.parent)}
                ),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(result.outcome),
            eq=True,
            msg=result.stderr or result.stdout,
        )
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="m")), eq=rendered
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("family", ["p", "m"])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("compact", [False, True])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "header_and_shadow",
        [(False, False), (False, True), (True, False), (True, True)],
    )
    def test_class_alias_removal_obeys_effective_diamond_owner(
        self,
        native_consumer: p.Tests.NativeConsumer,
        tmp_path: Path,
        family: Literal["p", "m"],
        *,
        compact: bool,
        header_and_shadow: tuple[bool, bool],
    ) -> None:
        """C3 retires redundant aliases and keeps explicit shadows and neighbors."""
        generated, shadow = header_and_shadow
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        module = c.Infra.PROTOCOLS_PY if family == "p" else c.Infra.MODELS_PY
        directory = u.Infra.facade_family_declared_by(module).directory
        facade = package / module
        alias_owner = "LeftPart" if shadow else "RightPart"
        other_owner = "RightPart" if shadow else "RootPart"
        self._write(package / c.Infra.INIT_PY, "")
        self._write(
            package / directory / "owners.py",
            "class RootPart:\n    class Payload:\n        pass\n"
            "class LeftPart(RootPart):\n    pass\n"
            "class RightPart(RootPart):\n    class Payload:\n        pass\n"
            "__all__ = ['RootPart', 'LeftPart', 'RightPart']\n",
        )
        self._write(
            facade,
            (c.Infra.AUTOGEN_HEADER + "\n" if generated else "")
            + f"from {package.name}.{directory}.owners import LeftPart, RightPart\n"
            "class Facade(LeftPart, RightPart):"
            + (
                f" Payload = {alias_owner}.Payload; marker = 'retained'\n"
                if compact
                else f"\n    Payload = {alias_owner}.Payload\n"
            )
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
            f"from {package.name}.{directory} import RootPart, LeftPart, RightPart\n"
            "assert LeftPart.Payload is RootPart.Payload\n"
            f"assert public.Payload is {alias_owner}.Payload\n"
            f"assert public.Payload is not {other_owner}.Payload\n"
            f"assert ('Payload' in vars(public)) is {shadow!r}\n"
            + ("assert public.marker == 'retained'\n" if compact else ""),
            cwd=root,
        )
