"""Generation retires the protocol projection of a deleted model.

``make check`` is the single writer of model protocol projections, so it must
stay idempotent under deletions too: once a source model disappears, the same
stage removes its projected contract from an authored protocol module and
retires a generated protocol module whose models are all gone, so the protocol
facade and the lazy exports drop it. Regression for flext-b4gw3.6, starting
from the projection a previous run left behind (a consumer application shape).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from tests import FlextInfraTestRunner, c, tm, u


class TestsProtocolRetiredModelProjection:
    """Regenerate over stale projections and prove nothing of them stays."""

    _PAYLOAD_MODELS = (
        "from flext_core import m\n"
        "class FlextInfraModelsPayload:\n"
        "    class Packet(m.ContractModel):\n"
        "        visible: str\n"
        "__all__ = ['FlextInfraModelsPayload']\n"
    )
    _MODEL_FACADE = (
        "from flext_infra._models.payload import FlextInfraModelsPayload\n"
        "class FlextInfraModels(FlextInfraModelsPayload): pass\n"
        "m = FlextInfraModels\n"
        "__all__ = ['FlextInfraModels', 'm']\n"
    )
    _PROTOCOL_FACADE = (
        "from flext_cli import FlextCliProtocols\n"
        "from flext_infra._protocols.legacy import FlextInfraProtocolsLegacy\n"
        "from flext_infra._protocols.payload import FlextInfraProtocolsPayload\n"
        "class FlextInfraProtocols(\n"
        "    FlextCliProtocols, FlextInfraProtocolsPayload, FlextInfraProtocolsLegacy\n"
        "): pass\n"
        "p = FlextInfraProtocols\n"
        "__all__ = ['FlextInfraProtocols', 'p']\n"
    )

    # An authored service port: it carries no projection marker and must
    # survive byte for byte.
    _AUTHORED_PORT = (
        "from typing import Protocol, runtime_checkable\n"
        "class FlextInfraProtocolsServicesPort:\n"
        '    """Service ports."""\n'
        "    @runtime_checkable\n"
        "    class Reader(Protocol):\n"
        '        """Authored port."""\n'
        "        def read(self) -> str: ...\n"
        "__all__ = ['FlextInfraProtocolsServicesPort']\n"
    )

    @staticmethod
    def _stale_contract(name: str, field: str) -> str:
        """Render one contract exactly as a previous projection emitted it.

        Returns:
            The nested contract source, marked by the owner's projection text.

        """
        projected = c.Infra.DocumentationText.MODEL_PROTOCOL_CONTRACT.value[0]
        return (
            "    @runtime_checkable\n"
            f"    class {name}(Protocol):\n"
            f'        """{projected}"""\n'
            "        @property\n"
            f"        def {field}(self) -> str: ...\n"
        )

    @classmethod
    def _stale_sources(cls, package: Path) -> dict[Path, str]:
        """Write the tree a previous run left after its models were deleted.

        Returns:
            The model sources, the authored protocol module still holding the
            projection of the deleted ``Retired`` model, and the generated
            module of the deleted ``legacy`` model module.

        """
        owner = c.Infra.DocumentationText.MODEL_PROTOCOL_OWNER.value[0]
        imports = "from typing import Protocol, runtime_checkable\n"
        return {
            package / "_models" / "payload.py": cls._PAYLOAD_MODELS,
            package / "models.py": cls._MODEL_FACADE,
            package / "protocols.py": cls._PROTOCOL_FACADE,
            package / "_protocols" / "payload.py": (
                imports + "class FlextInfraProtocolsPayload:\n"
                '    """Payload protocols."""\n'
                "    @runtime_checkable\n"
                "    class Reader(Protocol):\n"
                '        """Authored reader contract."""\n'
                "        def read(self) -> str: ...\n"
                + cls._stale_contract("Retired", "name")
                + "__all__ = ['FlextInfraProtocolsPayload']\n"
            ),
            package / "_protocols" / "legacy.py": (
                f"{c.Infra.AUTOGEN_HEADER}\n"
                + imports
                + "class FlextInfraProtocolsLegacy:\n"
                f'    """{owner}"""\n'
                + cls._stale_contract("Ledger", "total")
                # An alias of the deleted module never keeps its mirror.
                + "    type Total = str\n"
                + "__all__ = ['FlextInfraProtocolsLegacy']\n"
            ),
            # A mirror of a deleted nested model package retires as well.
            package / "_protocols" / "_config" / "archive.py": (
                f"{c.Infra.AUTOGEN_HEADER}\n"
                + imports
                + "class FlextInfraProtocolsConfigArchive:\n"
                f'    """{owner}"""\n'
                + cls._stale_contract("Archive", "path")
                + "__all__ = ['FlextInfraProtocolsConfigArchive']\n"
            ),
            # So does a mirror an earlier run already left without contracts.
            package / "_protocols" / "_config" / "emptied.py": (
                f"{c.Infra.AUTOGEN_HEADER}\n"
                "class FlextInfraProtocolsConfigEmptied:\n"
                f'    """{owner}"""\n'
                "__all__ = ['FlextInfraProtocolsConfigEmptied']\n"
            ),
            package / "_protocols" / "_services" / "port.py": cls._AUTHORED_PORT,
        }

    @staticmethod
    def _write(sources: Mapping[Path, str]) -> None:
        # Fixture inputs need no durable atomic publication.
        for path, source in sources.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")

    @classmethod
    def _generate(cls, root: Path, *, check_only: bool = False) -> int:
        """Run one model protocol projection and its lazy exports.

        ``check_only`` publishes nothing and counts the pending effects.

        Returns:
            How many files the projection and the lazy exports would change.

        """
        with u.Infra.facade_source_project(root) as binding:
            sources, retired = tm.ok(
                u.Infra.protocol_model_projection_from_source(root, binding[0])
            )
        changed = [
            relative
            for relative, source in sources.items()
            if not (root / relative).is_file()
            or (root / relative).read_text(encoding="utf-8") != source
        ]
        if check_only:
            return (
                len(changed)
                + len(retired)
                + u.Tests.run_lazy_init(root, check_only=True)
            )
        cls._write({root / relative: sources[relative] for relative in changed})
        for relative in retired:
            (root / relative).unlink()
        tm.that(u.Tests.run_lazy_init(root), eq=0)
        return len(changed) + len(retired)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_deleted_model_leaves_no_projection_and_converges(
        self, tmp_path: Path
    ) -> None:
        """Stale projected contracts, modules and exports retire in one run."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-infra", package_name="flext_infra"
        )
        authored = package / "_protocols" / "payload.py"
        generated = package / "_protocols" / "legacy.py"
        initializer = package / "_protocols" / c.Infra.INIT_PY
        self._write(self._stale_sources(package))

        self._generate(root)

        projection = authored.read_text(encoding="utf-8")
        tm.that(projection, lacks="Retired")
        tm.that(projection, has="class Packet(")
        tm.that(projection, has="class Reader(Protocol)")
        tm.fail(generated.exists())
        tm.fail((package / "_protocols" / "_config" / "archive.py").exists())
        tm.fail((package / "_protocols" / "_config" / "emptied.py").exists())
        tm.that(
            (package / "_protocols" / "_services" / "port.py").read_text(
                encoding="utf-8"
            ),
            eq=self._AUTHORED_PORT,
        )
        for facade in (initializer, package / "protocols.py"):
            tm.that(
                facade.read_text(encoding="utf-8"), lacks="FlextInfraProtocolsLegacy"
            )
        tm.that(self._generate(root, check_only=True), eq=0)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_model_moved_to_another_module_retires_its_old_mirror(
        self, tmp_path: Path
    ) -> None:
        """The mirror a model left retires; the mirrors that read it follow."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-infra", package_name="flext_infra"
        )
        old_mirror = package / "_protocols" / "legacy.py"
        sources = self._stale_sources(package)
        sources[old_mirror] = sources[old_mirror].replace(
            self._stale_contract("Ledger", "total"),
            self._stale_contract("Packet", "visible"),
        )
        # Another generated mirror still names the holder the model left.
        reader = package / "_protocols" / "envelope.py"
        sources[package / "_models" / "envelope.py"] = (
            "from flext_core import m\n"
            "from flext_infra._models.payload import FlextInfraModelsPayload\n"
            "class FlextInfraModelsEnvelope:\n"
            "    class Envelope(m.ContractModel):\n"
            "        packet: FlextInfraModelsPayload.Packet\n"
            "__all__ = ['FlextInfraModelsEnvelope']\n"
        )
        sources[package / "models.py"] = self._MODEL_FACADE.replace(
            "class FlextInfraModels(",
            "from flext_infra._models.envelope import FlextInfraModelsEnvelope\n"
            "class FlextInfraModels(FlextInfraModelsEnvelope, ",
        )
        sources[reader] = (
            f"{c.Infra.AUTOGEN_HEADER}\n"
            "from typing import Protocol, runtime_checkable\n"
            "from flext_infra._protocols.legacy import FlextInfraProtocolsLegacy\n"
            "class FlextInfraProtocolsEnvelope:\n"
            f'    """{c.Infra.DocumentationText.MODEL_PROTOCOL_OWNER.value[0]}"""\n'
            + self._stale_contract("Envelope", "packet").replace(
                "-> str", "-> FlextInfraProtocolsLegacy.Packet"
            )
            + "__all__ = ['FlextInfraProtocolsEnvelope']\n"
        )
        self._write(sources)

        self._generate(root)

        tm.fail(old_mirror.exists())
        tm.that(
            (package / "_protocols" / "payload.py").read_text(encoding="utf-8"),
            has="class Packet(",
        )
        tm.that(
            reader.read_text(encoding="utf-8"),
            has="-> FlextInfraProtocolsPayload.Packet",
        )
        tm.that(
            (package / "protocols.py").read_text(encoding="utf-8"),
            lacks="FlextInfraProtocolsLegacy",
        )
        tm.that(self._generate(root, check_only=True), eq=0)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_mirror_already_without_contracts_retires(self, tmp_path: Path) -> None:
        """An empty mirror left by an earlier run retires; its heirs drop it."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-infra", package_name="flext_infra"
        )
        empty_mirror = package / "_protocols" / "legacy.py"
        composed = package / "_protocols" / "composed.py"
        sources = self._stale_sources(package)
        sources[empty_mirror] = sources[empty_mirror].replace(
            self._stale_contract("Ledger", "total"), ""
        )
        # The facade composes the mirror in its nested namespace and beside it.
        sources[package / "protocols.py"] = (
            "from flext_cli import FlextCliProtocols\n"
            "from flext_infra._protocols import (\n"
            "    FlextInfraProtocolsLegacy, FlextInfraProtocolsPayload\n"
            ")\n"
            "class FlextInfraProtocols(FlextCliProtocols, FlextInfraProtocolsLegacy):\n"
            "    class Infra(FlextInfraProtocolsPayload, FlextInfraProtocolsLegacy):\n"
            '        """Package namespace."""\n'
            "p = FlextInfraProtocols\n"
            "__all__ = ['FlextInfraProtocols', 'p']\n"
        )
        sources[composed] = (
            f"{c.Infra.AUTOGEN_HEADER}\n"
            "from flext_infra._protocols.payload import FlextInfraProtocolsPayload\n"
            "class FlextInfraProtocolsComposed(FlextInfraProtocolsPayload):\n"
            f'    """{c.Infra.DocumentationText.MODEL_PROTOCOL_OWNER.value[0]}"""\n'
            "__all__ = ['FlextInfraProtocolsComposed']\n"
        )
        # A generated module that composes only the empty mirror leaves with it.
        only_empty = package / "_protocols" / "only_empty.py"
        sources[only_empty] = (
            sources[composed]
            .replace("_protocols.payload", "_protocols.legacy")
            .replace("ProtocolsPayload", "ProtocolsLegacy")
            .replace("ProtocolsComposed", "ProtocolsOnlyEmpty")
        )
        # An authored module inherits the mirror beside a surviving module.
        heir = package / "_protocols" / "heir.py"
        sources[heir] = (
            "from typing import Protocol\n"
            "from flext_infra._protocols.legacy import FlextInfraProtocolsLegacy\n"
            "from flext_infra._protocols.payload import FlextInfraProtocolsPayload\n"
            "class FlextInfraProtocolsHeir(\n"
            "    FlextInfraProtocolsPayload, FlextInfraProtocolsLegacy\n"
            "):\n"
            '    """Authored heir."""\n'
            "    class Port(Protocol):\n"
            '        """Authored port."""\n'
            "        def read(self) -> str: ...\n"
            "__all__ = ['FlextInfraProtocolsHeir']\n"
        )
        # The retired base is the only one, spelled as the template wraps it.
        sole_heir = package / "_protocols" / "sole_heir.py"
        sources[sole_heir] = (
            sources[heir]
            .replace(
                "    FlextInfraProtocolsPayload, FlextInfraProtocolsLegacy\n",
                "    FlextInfraProtocolsLegacy,  # left behind (v1)\n",
            )
            .replace(
                "from flext_infra._protocols.payload import "
                "FlextInfraProtocolsPayload\n",
                "",
            )
            .replace("ProtocolsHeir", "ProtocolsSoleHeir")
        )
        # Losing its last contract does not retire a module that composes.
        emptied = package / "_protocols" / "emptied.py"
        sources[emptied] = (
            sources[composed]
            .replace("ProtocolsComposed", "ProtocolsEmptied")
            .replace("__all__", self._stale_contract("Ledger", "total") + "__all__")
        )
        # A mirror whose model module only republishes a model keeps its alias.
        republished = package / "_protocols" / "republished.py"
        sources[package / "_models" / "republished.py"] = (
            "from flext_infra._models.payload import FlextInfraModelsPayload\n"
            "class FlextInfraModelsRepublished:\n"
            "    Parcel = FlextInfraModelsPayload.Packet\n"
            "__all__ = ['FlextInfraModelsRepublished']\n"
        )
        sources[republished] = (
            sources[composed]
            .replace("ProtocolsComposed(FlextInfraProtocolsPayload)", "ProtocolsKept")
            .replace(
                "__all__",
                "    type Parcel = FlextInfraProtocolsPayload.Packet\n__all__",
            )
            .replace("ProtocolsComposed", "ProtocolsKept")
            .replace("ProtocolsKept", "ProtocolsRepublished")
        )
        self._write(sources)

        self._generate(root)

        tm.fail(empty_mirror.exists())
        tm.fail(only_empty.exists())
        tm.that(
            sole_heir.read_text(encoding="utf-8"),
            has="class FlextInfraProtocolsSoleHeir:",
        )
        tm.that(
            emptied.read_text(encoding="utf-8"),
            has="class FlextInfraProtocolsEmptied(FlextInfraProtocolsPayload)",
        )
        tm.that(emptied.read_text(encoding="utf-8"), lacks="class Ledger")
        tm.that(republished.read_text(encoding="utf-8"), eq=sources[republished])
        inherited = heir.read_text(encoding="utf-8")
        tm.that(inherited, lacks="Legacy")
        tm.that(
            inherited, has="class FlextInfraProtocolsHeir(FlextInfraProtocolsPayload)"
        )
        tm.that(inherited, has="class Port(Protocol)")
        tm.that(composed.read_text(encoding="utf-8"), eq=sources[composed])
        for facade in (
            package / "_protocols" / c.Infra.INIT_PY,
            package / "protocols.py",
        ):
            tm.that(
                facade.read_text(encoding="utf-8"), lacks="FlextInfraProtocolsLegacy"
            )
        tm.that(self._generate(root, check_only=True), eq=0)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_renamed_part_keeps_its_domain_facade(self, tmp_path: Path) -> None:
        """A domain facade outlives the rename of the only part it composes."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-infra", package_name="flext_infra"
        )
        sources = self._stale_sources(package)
        part = package / "_models" / "_git" / "part.py"
        owner = package / "_models" / "git.py"
        sources[part] = self._PAYLOAD_MODELS.replace(
            "ModelsPayload", "ModelsGitPart"
        ).replace("Packet", "Scope")
        sources[part.with_name(c.Infra.INIT_PY)] = ""
        sources[owner] = (
            "from flext_infra._models._git.part import FlextInfraModelsGitPart\n"
            "class FlextInfraModelsGit(FlextInfraModelsGitPart): pass\n"
            "__all__ = ['FlextInfraModelsGit']\n"
        )
        sources[package / "models.py"] = self._MODEL_FACADE.replace(
            "class FlextInfraModels(",
            "from flext_infra._models.git import FlextInfraModelsGit\n"
            "class FlextInfraModels(FlextInfraModelsGit, ",
        )
        self._write(sources)
        self._generate(root)
        facade = package / "_protocols" / "git.py"
        tm.that(facade.read_text(encoding="utf-8"), has="FlextInfraProtocolsGitPart")

        self._write({
            part.with_name("other.py"): sources[part].replace("GitPart", "GitOther"),
            owner: sources[owner].replace("part", "other").replace("Part", "Other"),
        })
        part.unlink()
        self._generate(root)

        renamed = facade.read_text(encoding="utf-8")
        tm.that(renamed, has="FlextInfraProtocolsGitOther")
        tm.that(renamed, lacks="FlextInfraProtocolsGitPart")
        tm.fail((package / "_protocols" / "_git" / "part.py").exists())
        tm.that(self._generate(root, check_only=True), eq=0)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("module", "source", "site"),
        [
            (
                "_protocols/consumer.py",
                (
                    "from flext_infra._protocols.legacy import "
                    "FlextInfraProtocolsLegacy\n"
                    "HOLDER = FlextInfraProtocolsLegacy\n"
                ),
                r"consumer\.py:2",
            ),
            (
                "_protocols/consumer.py",
                (
                    "from flext_infra._protocols.legacy import (\n"
                    "    FlextInfraProtocolsLegacy as Legacy\n"
                    ")\n"
                    "class Heir(Legacy): ...\n"
                ),
                r"consumer\.py:2",
            ),
            (
                "authored/__init__.py",
                (
                    "from flext_infra._protocols.legacy import "
                    "FlextInfraProtocolsLegacy\n"
                    "HOLDER = FlextInfraProtocolsLegacy\n"
                ),
                r"authored/__init__\.py:2",
            ),
            (
                "_protocols/consumer.py",
                "import flext_infra._protocols.legacy\n",
                r"consumer\.py:1",
            ),
            (
                "_protocols/consumer.py",
                "from flext_infra._protocols import legacy\n",
                r"consumer\.py:1",
            ),
            ("_protocols/consumer.py", "from . import legacy\n", r"consumer\.py:1"),
        ],
        ids=[
            "value",
            "aliased-base",
            "authored-init",
            "module",
            "module-from-package",
            "relative-module",
        ],
    )
    def test_retired_mirror_with_another_consumer_fails(
        self, tmp_path: Path, module: str, source: str, site: str
    ) -> None:
        """A use the candidate cannot rewire refuses the retirement, located."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-infra", package_name="flext_infra"
        )
        sources = self._stale_sources(package)
        sources[package / module] = source
        self._write(sources)

        with (
            u.Infra.facade_source_project(root) as binding,
            FlextInfraTestRunner.nodes.raises(ValueError, match=site),
        ):
            u.Infra.protocol_model_projection_from_source(root, binding[0])


__all__: list[str] = ["TestsProtocolRetiredModelProjection"]
