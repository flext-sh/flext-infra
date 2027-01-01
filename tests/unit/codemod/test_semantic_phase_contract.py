"""Real-source regression evidence for staged semantic cutovers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import MutableMapping
from typing import TYPE_CHECKING

import pytest
from flext_core import FlextUtilities

from tests import (
    FlextInfraCodemodSemanticApply,
    FlextInfraTestRunner,
    c,
    infra,
    m,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraSemanticPhaseContract:
    """Require planned and published sources to reach the same fixed point."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_utility_factory_preserves_public_empty_roundtrips(
        tmp_path: Path,
    ) -> None:
        """Utility-owned factories preserve model defaults and JSON round-trips."""
        consumer = tmp_path / "declaration_factory_consumer.py"
        consumer.write_text(
            "from collections.abc import MutableSequence\n"
            "from flext_core import m, p, t, u\n"
            "from typing_extensions import TypeForm\n"
            "type Bag[T] = MutableSequence[T]\n"
            "class Consumer(m.ContractModel):\n"
            "    values: Bag[str] = m.Field(default_factory=u.empty("
            'TypeForm(Bag[str])), description="Consumer values")\n'
            "def verify():\n"
            "    first, second = Consumer(), Consumer()\n"
            "    explicit = Consumer.model_validate_json('{\"values\": []}')\n"
            "    first.values.append('consumer value')\n"
            "    assert second.model_dump_json() == explicit.model_dump_json()\n"
            "    restored = Consumer.model_validate_json(first.model_dump_json())\n"
            "    assert restored.values == first.values\n"
            "verify()\n",
            encoding=c.DEFAULT_ENCODING,
        )
        specification = importlib.util.spec_from_file_location(
            consumer.stem,
            consumer,
        )
        if specification is None or specification.loader is None:
            FlextInfraTestRunner.nodes.fail(
                "real declaration consumer has no import loader"
            )
        module = importlib.util.module_from_spec(specification)
        sys.modules[specification.name] = module
        try:
            specification.loader.exec_module(module)
        finally:
            sys.modules.pop(specification.name)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("shadowed", [False, True])
    def test_member_contextual_packages_keep_independent_owners(
        tmp_path: Path, *, shadowed: bool
    ) -> None:
        """Equal contextual import names in separate projects remain independent."""
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        sources = TestsFlextInfraSemanticPhaseContract._adapter_provider_sources(
            root / c.Infra.DEFAULT_SRC_DIR
        )
        consumers: list[Path] = []
        for name in ("first_member", "second_member"):
            member = u.Tests.mk_project(
                root,
                name,
                pyproject=f'[project]\nname = "{name}"\nversion = "1.0.0"\n',
                with_src=True,
            )
            u.Tests.initialize_git_repo(member)
            provider = member / "src" / name / "utilities.py"
            sources[provider] = (
                "from flext_cli import FlextCliUtilities\n"
                "class MemberUtilities(FlextCliUtilities):\n    pass\n"
            )
            context = member / "consumer_context"
            context.mkdir()
            path = context / "consumer.py"
            consumers.append(path)
            sources.update({
                context / "__init__.py": (
                    "from .utilities import ConsumerContextUtilities as u\n"
                ),
                context / "utilities.py": (
                    "from first_member.utilities import MemberUtilities\n"
                    "class ConsumerContextUtilities(MemberUtilities):\n"
                    + (
                        "    json_dict_adapter = None\n"
                        if shadowed and name == "second_member"
                        else "    pass\n"
                    )
                ),
                path: (
                    "from flext_cli import t\n"
                    "from consumer_context import u\n"
                    "value = t.json_dict_adapter().validate_python({'name': 'value'})\n"
                ),
            })
        u.Tests.declare_workspace_projects(root, ("first_member", "second_member"))
        for path, source in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, source))
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                rope_workspace=rope,
                sources=sources,
            )
        if shadowed:
            tm.fail(planned, has="receiver is shadowed")
            for path, source in sources.items():
                tm.that(path.read_text(encoding="utf-8"), eq=source)
            return
        edits = tm.ok(planned)
        tm.that(tuple(edit.file_path for edit in edits), eq=tuple(consumers))
        for edit in edits:
            tm.that(edit.updated_source, has="u.json_dict_adapter()")
            tm.that(
                edit.file_path.read_text(encoding="utf-8"), eq=sources[edit.file_path]
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_local_utility_binding_preserves_global_cli_runtime(tmp_path: Path) -> None:
        """Reusing a sufficient local core import must not replace global CLI u."""
        tm.that(tm.ok(u.Cli.env_read("FIELD", {"FIELD": "value"})), eq="value")
        tm.that(hasattr(FlextUtilities, "Cli"), eq=False)
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "consumer.py"
        unaffected = (
            "class Existing:\n    @staticmethod\n    def read():\n"
            '        return u.Cli.env_read("FIELD", {"FIELD": "value"})\n'
        )
        source = (
            "from flext_cli import u\n"
            "def main():\n"
            "    from flext_core import t, u\n"
            '    return t.scalar_mapping_adapter().validate_python({"name": "value"})\n'
            + unaffected
        )
        sources = {
            **TestsFlextInfraSemanticPhaseContract._adapter_provider_sources(
                package.parent
            ),
            path: source,
        }
        for source_path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(source_path, content))
        phase = c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=rope, sources=sources
                )
            )
            tm.that(len(planned), eq=1)
            updated = planned[0].updated_source
            tm.that(updated, has="from flext_cli import u")
            tm.that(updated, has="    from flext_core import u")
            tm.that(updated, has=unaffected)
            tm.that(updated, has="    return u.scalar_mapping_adapter()")
            tm.that(updated.count("from flext_core import"), eq=1)
            remaining = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=rope, sources={**sources, path: updated}
                )
            )
        tm.that(remaining, empty=True)
        tm.that(path.read_text(encoding="utf-8"), eq=source)

    @staticmethod
    def _reviewed_behavior_provider(
        package: Path,
        variant: str,
    ) -> MutableMapping[Path, str]:
        """Declare a governed provider with real core inheritance and utility MRO.

        Returns:
            Source declarations consumed by the real semantic planner.

        """
        provider = package.parent / "flext_reviewed"
        private = provider / "_utilities"
        private.mkdir(parents=True)
        sources = {
            provider / "__init__.py": (
                "from .typings import t\nfrom .utilities import u\n"
                '__all__ = ["t", "u"]\n'
            ),
            provider / "typings.py": (
                "from flext_core import t as core_t\n"
                "class FlextReviewedTypes(core_t):\n    pass\n"
                't = FlextReviewedTypes\n__all__ = ["FlextReviewedTypes", "t"]\n'
            ),
            private / "base.py": (
                "from flext_core import u\n"
                "class FlextReviewedBase(u):\n"
                "    @classmethod\n"
                "    def scalar_mapping_adapter(cls):\n"
                "        return cls.type_adapter(str)\n"
                '__all__ = ["FlextReviewedBase"]\n'
            ),
            private / "derived.py": (
                "from .base import FlextReviewedBase\n"
                "class FlextReviewedDerived(FlextReviewedBase):\n"
                "    @classmethod\n"
                "    def scalar_mapping_adapter(cls):\n"
                "        return cls.type_adapter(int)\n"
                '__all__ = ["FlextReviewedDerived"]\n'
            ),
            private / "unused.py": (
                "class FlextReviewedUnused:\n"
                "    @staticmethod\n"
                "    def scalar_mapping_adapter():\n        return None\n"
                '__all__ = ["FlextReviewedUnused"]\n'
            ),
            provider / "utilities.py": (
                "from ._utilities.derived import FlextReviewedDerived\n"
                "class FlextReviewedUtilities(FlextReviewedDerived):\n    pass\n"
                "u = FlextReviewedUtilities\n"
                '__all__ = ["FlextReviewedUtilities", "u"]\n'
            ),
        }
        if variant == "orphan":
            sources.pop(private / "derived.py")
            sources.pop(private / "unused.py")
            sources[provider / "utilities.py"] = (
                "class FlextReviewedUtilities:\n    pass\n"
                "u = FlextReviewedUtilities\n"
                '__all__ = ["FlextReviewedUtilities", "u"]\n'
            )
        elif variant == "diamond":
            sources[private / "right.py"] = (
                "from .base import FlextReviewedBase\n"
                "class FlextReviewedRight(FlextReviewedBase):\n    pass\n"
                '__all__ = ["FlextReviewedRight"]\n'
            )
            sources[provider / "utilities.py"] = (
                "from ._utilities.derived import FlextReviewedDerived\n"
                "from ._utilities.right import FlextReviewedRight\n"
                "class FlextReviewedUtilities("
                "FlextReviewedDerived, FlextReviewedRight):\n"
                "    pass\n"
                "u = FlextReviewedUtilities\n"
                '__all__ = ["FlextReviewedUtilities", "u"]\n'
            )
        elif variant == "masked":
            sources[private / "derived.py"] = sources[private / "derived.py"].replace(
                "        return cls.type_adapter(int)\n",
                "        return cls.type_adapter(int)\n"
                "    scalar_mapping_adapter = None\n",
            )
        elif variant in {"static-internal", "unpublished"}:
            sources[private / "__init__.py"] = (
                "from .derived import FlextReviewedDerived\n"
                '__all__ = ["FlextReviewedDerived"]\n'
                if variant == "static-internal"
                else ""
            )
            sources[private / "derived.py"] = (
                sources[private / "derived.py"]
                .replace("@classmethod", "@staticmethod")
                .replace(
                    "def scalar_mapping_adapter(cls)", "def scalar_mapping_adapter()"
                )
                .replace("cls.type_adapter", "FlextReviewedBase.type_adapter")
            )
        return sources

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_reviewer_counterexamples_reject_atomically(tmp_path: Path) -> None:
        """Reproduce each unsafe identity, pending import and public-owner election."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "consumer.py"
        provider = TestsFlextInfraSemanticPhaseContract._reviewed_behavior_provider(
            package, "orphan"
        )
        adapters = TestsFlextInfraSemanticPhaseContract._adapter_provider_sources(
            package.parent
        )
        cases = {
            "unresolved competitor": (
                "if condition:\n    from flext_core import t\n"
                "else:\n    from unrelated_package import t\n"
                "value = t.scalar_mapping_adapter()\n"
            ),
            "pending imports": (
                "from flext_core import t as core_t\n"
                "from flext_cli import t as cli_t\n"
                "def first():\n    return core_t.scalar_mapping_adapter()\n"
                "def second():\n    return cli_t.json_dict_adapter()\n"
            ),
            "pending module imports": (
                "from flext_core import t as core_t\n"
                "from flext_cli import t as cli_t\n"
                "first = core_t.scalar_mapping_adapter()\n"
                "second = cli_t.json_dict_adapter()\n"
            ),
            "unreachable owner": (
                "from flext_reviewed import t\nvalue = t.scalar_mapping_adapter()\n"
            ),
        }
        accepted: list[str] = []
        for case, source in cases.items():
            sources = {**adapters, **provider, path: source}
            for source_path, content in sources.items():
                tm.ok(u.Cli.atomic_write_text_file(source_path, content))
            with infra.rope_workspace(root) as rope:
                planned = u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                    rope_workspace=rope,
                    sources=sources,
                )
            if planned.success:
                accepted.append(case)
            else:
                expected = (
                    "ambiguous imported identity"
                    if case == "unresolved competitor"
                    else "not reachable through public utilities"
                    if case == "unreachable owner"
                    else "conflicting relocated behavior import destination"
                )
                tm.fail(planned, has=expected)
            for source_path, content in sources.items():
                tm.that(source_path.read_text(encoding="utf-8"), eq=content)
        tm.that(accepted, eq=[])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "variant", [c.MergeStrategy.OVERRIDE, "diamond", "static-internal"]
    )
    def test_public_utility_c3_elects_effective_owner(
        tmp_path: Path,
        variant: str,
    ) -> None:
        """A reachable derived override wins; exported uncomposed helpers do not."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = (
            package.parent / "flext_reviewed" / "consumer.py"
            if variant == "static-internal"
            else package / "consumer.py"
        )
        source = "from flext_reviewed import t\nvalue = t.scalar_mapping_adapter()\n"
        sources = {
            **TestsFlextInfraSemanticPhaseContract._reviewed_behavior_provider(
                package, variant
            ),
            path: source,
        }
        for source_path, content in sources.items():
            source_path.write_text(content, encoding="utf-8")
        phase = c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=rope, sources=sources
                )
            )
            tm.that(tuple(edit.file_path for edit in planned), eq=(path,))
            updated = planned[0].updated_source
            if variant == "static-internal":
                tm.that(
                    updated,
                    has="from flext_reviewed._utilities import FlextReviewedDerived",
                )
                tm.that(
                    updated, has="value = FlextReviewedDerived.scalar_mapping_adapter()"
                )
            else:
                tm.that(updated, has="from flext_reviewed import u")
                tm.that(updated, has="value = u.scalar_mapping_adapter()")
            remaining = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=rope, sources={**sources, path: updated}
                )
            )
        tm.that(remaining, empty=True)
        for source_path, content in sources.items():
            tm.that(source_path.read_text(encoding="utf-8"), eq=content)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("variant", "refusal"),
        [
            ("masked", "not reachable through public utilities"),
            ("internal", "requires facade dispatch"),
            (
                "unpublished",
                (
                    "consumer.py:2: behavior owner "
                    "flext_reviewed._utilities.derived.FlextReviewedDerived "
                    "is not published by flext_reviewed._utilities"
                ),
            ),
        ],
    )
    def test_utility_owner_masks_and_context_reject_atomically(
        tmp_path: Path,
        variant: str,
        refusal: str,
    ) -> None:
        """Reject masked, class-dependent and unpublished owners before any write."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        sources = TestsFlextInfraSemanticPhaseContract._reviewed_behavior_provider(
            package, variant
        )
        path = (
            package / "consumer.py"
            if variant == "masked"
            else package.parent / "flext_reviewed" / "consumer.py"
        )
        sources[path] = (
            "from flext_reviewed import t\nvalue = t.scalar_mapping_adapter()\n"
        )
        for source_path, content in sources.items():
            source_path.write_text(content, encoding="utf-8")
        before = {
            source_path: source_path.read_bytes()
            for source_path in package.parent.rglob("*")
            if source_path.is_file()
        }
        with infra.rope_workspace(root) as rope:
            refused = FlextInfraCodemodSemanticApply.census_constants(
                root, rope, apply=True, workspace_factory=infra.rope_workspace
            )
        tm.fail(refused, has=refusal)
        tm.that(
            {
                source_path: source_path.read_bytes()
                for source_path in package.parent.rglob("*")
                if source_path.is_file()
            },
            eq=before,
        )

    @staticmethod
    def _adapter_provider_sources(src: Path) -> MutableMapping[Path, str]:
        """Declare the governed adapter owners and the public facade inheritance.

        Returns:
            Source files that expose the named factories through public facades.

        """
        core = src / "flext_core"
        cli = src / "flext_cli"
        return {
            core / "__init__.py": (
                "from .typings import t\nfrom .utilities import u\n"
                "__all__ = ['t', 'u']\n"
            ),
            core / "typings.py": "class FlextTypes: pass\nt = FlextTypes\n",
            core / "utilities.py": (
                "from ._utilities.adapters import AdapterFactories\n"
                "class FlextUtilities(AdapterFactories): pass\n"
                "u = FlextUtilities\n"
            ),
            core / "_utilities/__init__.py": "",
            core / "_utilities/adapters.py": (
                "from pydantic import TypeAdapter\n"
                "class AdapterFactories:\n"
                "    @staticmethod\n"
                "    def strict_str_sequence_adapter():\n"
                "        return TypeAdapter(tuple[str, ...])\n"
                "    @staticmethod\n"
                "    def scalar_mapping_adapter():\n"
                "        return TypeAdapter(dict[str, str])\n"
                "    @staticmethod\n"
                "    def json_dict_adapter():\n"
                "        return TypeAdapter(dict[str, str])\n"
                "    @staticmethod\n"
                "    def json_list_adapter():\n"
                "        return TypeAdapter(list[str])\n"
                "__all__ = ['AdapterFactories']\n"
            ),
            cli / "__init__.py": (
                "from .typings import t\nfrom .utilities import FlextCliUtilities, u\n"
                "__all__ = ['FlextCliUtilities', 't', 'u']\n"
            ),
            cli / "typings.py": (
                "from flext_core.typings import FlextTypes\n"
                "class FlextCliTypes(FlextTypes): pass\nt = FlextCliTypes\n"
            ),
            cli / "utilities.py": (
                "from flext_core.utilities import FlextUtilities\n"
                "class FlextCliUtilities(FlextUtilities): pass\nu = FlextCliUtilities\n"
            ),
        }

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "utilities_import", ["", "from flext_core import u\n"]
    )
    def test_named_adapter_factories_bind_public_utilities(
        tmp_path: Path,
        utilities_import: str,
    ) -> None:
        """Discover real core factory owners and insert the missing public import."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "consumer.py"
        source = (
            "from flext_core import t\n"
            + utilities_import
            + "value = t.strict_str_sequence_adapter().validate_python(['scope'])\n"
            + "other = t.scalar_mapping_adapter().validate_python({'name': 'value'})\n"
            + "untouched = 't.scalar_mapping_adapter()'\n"
            + "def main(t):\n    return t.scalar_mapping_adapter()\n"
        )
        sources = {
            **TestsFlextInfraSemanticPhaseContract._adapter_provider_sources(
                package.parent
            ),
            path: source,
        }
        for source_path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(source_path, content))
        phase = c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=rope, sources=sources
                )
            )
            tm.that(len(planned), eq=1)
            updated = planned[0].updated_source
            tm.that(updated, has="u.strict_str_sequence_adapter()")
            tm.that(updated, has="u.scalar_mapping_adapter()")
            tm.that(updated, has="from flext_core import u")
            tm.that(updated, has="def main(t):\n    return t.scalar_mapping_adapter()")
            tm.that(updated, has="'t.scalar_mapping_adapter()'")
            remaining = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=rope, sources={**sources, path: updated}
                )
            )
        tm.that(remaining, empty=True)
        tm.that(path.read_text(encoding="utf-8"), eq=source)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("consumer", "imported", "bound", "rebound"),
        [
            ("flext_test_project/consumer.py", "t", "from flext_core import u", "u"),
            (
                "flext_core/_utilities/consumer.py",
                "u",
                "from flext_core._utilities import AdapterFactories",
                "AdapterFactories",
            ),
            (
                "flext_core/_models/consumer.py",
                "u",
                "from flext_core._utilities import AdapterFactories",
                "AdapterFactories",
            ),
            (
                "flext_test_project/_models/consumer.py",
                "u",
                "from flext_core import m",
                "m",
            ),
        ],
        ids=["typing", "own-utility", "own-model", "external-model"],
    )
    def test_behavior_routes_read_type_parameters_and_aliases(
        tmp_path: Path, consumer: str, imported: str, bound: str, rebound: str
    ) -> None:
        """Each route rebinds alias and generic bodies, never a type parameter."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        core = package.parent / "flext_core"
        path = package.parent / consumer
        body = (
            "class Rows:\n"
            "    type Row[T] = dict[str, T]\n"
            "    type Adapter = {receiver}.scalar_mapping_adapter\n"
            "class Reader[T]:\n"
            "    adapter = {receiver}.scalar_mapping_adapter()\n"
            "    def read(self, value: Rows.Row[T]) -> Rows.Row[T]:\n"
            "        return {receiver}.json_dict_adapter()\n"
            f"class Shadow[{imported}]:\n"
            "    def read(self):\n"
            f"        return {imported}.scalar_mapping_adapter()\n"
            f"def main[{imported}](value: {imported}):\n"
            f"    return {imported}.scalar_mapping_adapter()\n"
        )
        kept = "m, " if rebound == "m" else ""
        source = f"from flext_core import {kept}{imported}\n" + body.format(
            receiver=imported
        )
        sources = {
            **TestsFlextInfraSemanticPhaseContract._adapter_provider_sources(
                package.parent
            ),
            core / "__init__.py": (
                "from .typings import t\nfrom .utilities import u\n"
                "from .models import m\n__all__ = ['m', 't', 'u']\n"
            ),
            core / "models.py": (
                "from ._utilities.adapters import AdapterFactories\n"
                "class FlextModels(AdapterFactories): pass\nm = FlextModels\n"
            ),
            core / "_utilities/__init__.py": (
                "from .adapters import AdapterFactories\n"
                "__all__ = ['AdapterFactories']\n"
            ),
            path: source,
        }
        for source_path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(source_path, content))
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                    rope_workspace=rope,
                    sources=sources,
                )
            )
        tm.that([edit.file_path for edit in planned], eq=[path])
        tm.that(
            [line for line in planned[0].updated_source.splitlines() if line],
            eq=[bound, *body.format(receiver=rebound).splitlines()],
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("consumer", "source", "expected"),
        [
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "from flext_core.typings import FlextTypes\n"
                "from flext_core import t\n\n"
                "value = t.scalar_mapping_adapter()\n"
                "from flext_core import typings\n",
                "from flext_core.typings import FlextTypes\n"
                "from flext_core import u\n\n"
                "value = u.scalar_mapping_adapter()\n"
                "from flext_core import typings\n",
                id="provider-imported-again-after-the-use",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "from flext_core import t\n\n"
                "value = t.scalar_mapping_adapter()\n"
                "from flext_core import u\n",
                "from flext_core import u\n\n"
                "value = u.scalar_mapping_adapter()\n"
                "from flext_core import u\n",
                id="receiver-imported-after-the-use",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "class Loader:\n    @staticmethod\n    def load():\n"
                "        global t\n        from flext_core import t\n\n\n"
                "def main():\n    return t.scalar_mapping_adapter()\n\n\n"
                "Loader.load()\nvalue = main()\n",
                "from flext_core import u\n"
                "class Loader:\n    @staticmethod\n    def load():\n"
                "        global t\n\n\n"
                "def main():\n    return u.scalar_mapping_adapter()\n\n\n"
                "Loader.load()\nvalue = main()\n",
                id="global-import-read-elsewhere",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "def main():\n    global t\n    from flext_core import t\n"
                "    return t.scalar_mapping_adapter()\n\n\n"
                "value = main()\nowner = t.__name__\n",
                "from flext_core import u\n"
                "def main():\n    global t\n    from flext_core import t\n"
                "    return u.scalar_mapping_adapter()\n\n\n"
                "value = main()\nowner = t.__name__\n",
                id="global-import-kept-for-its-other-reader",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                '"""Doc."""\n\nfrom __future__ import annotations\n\n'
                "# keep: standard library\nimport sys\n\n\n"
                "def main():\n    from flext_core import t\n\n"
                "    return t.scalar_mapping_adapter()\n\n\nvalue = main()\n",
                '"""Doc."""\n\nfrom __future__ import annotations\n\n'
                "# keep: standard library\nimport sys\nimport flext_core\n\n\n"
                "def main():\n\n"
                "    return flext_core.u.scalar_mapping_adapter()\n\n\n"
                "value = main()\n",
                id="import-comment-and-future-spacing",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "from __future__ import annotations\n\n"
                "# Read on demand.\n"
                "def main():\n\tfrom flext_core import t\n"
                "\treturn t.scalar_mapping_adapter()\n\n\nvalue = main()\n",
                "from __future__ import annotations\n\nimport flext_core\n\n"
                "# Read on demand.\n"
                "def main():\n"
                "\treturn flext_core.u.scalar_mapping_adapter()\n\n\n"
                "value = main()\n",
                id="tabs-and-future-only",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "@(\n    staticmethod\n)\n@staticmethod\n"
                "def main():\n    from flext_core import t\n"
                "    return t.scalar_mapping_adapter()\n\n\nvalue = main()\n",
                "import flext_core\n@(\n    staticmethod\n)\n@staticmethod\n"
                "def main():\n"
                "    return flext_core.u.scalar_mapping_adapter()\n\n\n"
                "value = main()\n",
                id="decorated-first-statement",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "\f@staticmethod\n"
                "def main():\n    from flext_core import t\n"
                "    return t.scalar_mapping_adapter()\n\n\nvalue = main()\n",
                "import flext_core\n\f@staticmethod\n"
                "def main():\n"
                "    return flext_core.u.scalar_mapping_adapter()\n\n\n"
                "value = main()\n",
                id="form-feed-before-the-first-decorator",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                '"""Doc."""  # Kept in C:\\\n'
                "def main():\n    from flext_core import t\n"
                "    return t.scalar_mapping_adapter()\n\n\nvalue = main()\n",
                '"""Doc."""  # Kept in C:\\\n\nimport flext_core\n'
                "def main():\n"
                "    return flext_core.u.scalar_mapping_adapter()\n\n\n"
                "value = main()\n",
                id="docstring-comment-ends-with-a-backslash",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "import os; path = (\n    os.sep)\n\n\n"
                "def main():\n    from flext_core import t\n"
                "    return t.scalar_mapping_adapter()\n\n\nvalue = main()\n",
                "import flext_core\nimport os; path = (\n    os.sep)\n\n\n"
                "def main():\n"
                "    return flext_core.u.scalar_mapping_adapter()\n\n\n"
                "value = main()\n",
                id="import-shares-its-line-with-a-bracket",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "import os; \\\npath = os.sep\n\n\n"
                "def main():\n    from flext_core import t\n"
                "    return t.scalar_mapping_adapter()\n\n\nvalue = main()\n",
                "import flext_core\nimport os; \\\npath = os.sep\n\n\n"
                "def main():\n"
                "    return flext_core.u.scalar_mapping_adapter()\n\n\n"
                "value = main()\n",
                id="import-continues-past-its-line",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "from flext_core.typings import t; "
                "value = t.scalar_mapping_adapter()\n",
                "from flext_core import u\nvalue = u.scalar_mapping_adapter()\n",
                id="import-shares-its-line-with-the-use",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "from flext_core import u\n"
                "x = 1; from flext_core import t; from flext_core import t as ct\n"
                "t.scalar_mapping_adapter()\n"
                "value = ct.scalar_mapping_adapter()\n",
                "from flext_core import u\nx = 1\n"
                "u.scalar_mapping_adapter()\n"
                "value = u.scalar_mapping_adapter()\n",
                id="two-dropped-imports-after-code",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "from flext_core import u\n"
                "from flext_core import t; from flext_core import t as ct; x = 1\n"
                "from flext_core import t as at; from flext_core import t as bt\n"
                "t.scalar_mapping_adapter()\nct.scalar_mapping_adapter()\n"
                "at.scalar_mapping_adapter()\n"
                "value = bt.scalar_mapping_adapter()\n",
                "from flext_core import u\nx = 1\n"
                "u.scalar_mapping_adapter()\nu.scalar_mapping_adapter()\n"
                "u.scalar_mapping_adapter()\n"
                "value = u.scalar_mapping_adapter()\n",
                id="two-dropped-imports-before-code-or-alone",
            ),
            *(
                FlextInfraTestRunner.nodes.param(
                    "flext_test_project/consumer.py",
                    source.replace("\n", newline),
                    expected.replace("\n", newline),
                    id=f"{shape}-{ending}",
                )
                for ending, newline in (("lf", "\n"), ("crlf", "\r\n"))
                for shape, source, expected in (
                    (
                        "dropped-import-continues-the-last-line",
                        (
                            "from flext_core import t\n"
                            "value = t.scalar_mapping_adapter()\n"
                            "x = '#'; \\\nfrom flext_core import t\n"
                        ),
                        (
                            "from flext_core import u\n"
                            "value = u.scalar_mapping_adapter()\nx = '#'\n"
                        ),
                    ),
                    (
                        "dropped-import-continues-into-its-separator",
                        (
                            "from flext_core import u\n"
                            "from flext_core import t \\\n; x = 1\n"
                            "value = t.scalar_mapping_adapter()\n"
                        ),
                        (
                            "from flext_core import u\nx = 1\n"
                            "value = u.scalar_mapping_adapter()\n"
                        ),
                    ),
                    (
                        "dropped-import-after-a-lone-continuation",
                        (
                            "from flext_core import t\n"
                            "value = t.scalar_mapping_adapter()\n"
                            "x = 1\n\\\nfrom flext_core import t\n"
                        ),
                        (
                            "from flext_core import u\n"
                            "value = u.scalar_mapping_adapter()\nx = 1\n"
                        ),
                    ),
                    (
                        "comment-ending-in-a-backslash-stays",
                        (
                            "from flext_core import u\nx = 1\n# note; \\\n"
                            "from flext_core import t  # types \\\n"
                            "value = t.scalar_mapping_adapter()\n"
                        ),
                        (
                            "from flext_core import u\nx = 1\n# note; \\\n"
                            "value = u.scalar_mapping_adapter()\n"
                        ),
                    ),
                )
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                '"""Doc."""\r\nfrom __future__ import annotations\r\n\r\n'
                "def main():\r\n    from flext_core import t\r\n"
                "    return t.scalar_mapping_adapter()\r\n\r\nvalue = main()\r\n",
                '"""Doc."""\r\nfrom __future__ import annotations\r\n\r\n'
                "import flext_core\r\n\r\ndef main():\r\n"
                "    return flext_core.u.scalar_mapping_adapter()\r\n\r\n"
                "value = main()\r\n",
                id="carriage-return-lines",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "import sys\n\nfrom flext_core import u\n\nif sys.version_info:\n"
                "    from flext_core import t  # runtime\n"
                "    from pathlib import Path\n\n"
                "value = t.scalar_mapping_adapter()\n",
                "import sys\n\nfrom flext_core import u\n\nif sys.version_info:\n"
                "    from pathlib import Path\n\n"
                "value = u.scalar_mapping_adapter()\n",
                id="suite-keeps-its-other-import",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "import sys\n\nfrom flext_core import u\n\nif sys.version_info:\n"
                "    from flext_core import t\n"
                "    from flext_core import t as types\n\n"
                "t.scalar_mapping_adapter()\n"
                "value = types.scalar_mapping_adapter()\n",
                "import sys\n\nfrom flext_core import u\n\nif sys.version_info:\n"
                "    pass\n\n"
                "u.scalar_mapping_adapter()\n"
                "value = u.scalar_mapping_adapter()\n",
                id="emptied-suite-keeps-one-pass",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "import sys\n\nif sys.version_info:\n"
                "    from flext_core import t\n\n"
                "value = t.scalar_mapping_adapter()\n",
                "import sys\n\nif sys.version_info:\n"
                "    from flext_core import u\n\n"
                "value = u.scalar_mapping_adapter()\n",
                id="guarded-letter-keeps-its-guard",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_test_project/consumer.py",
                "from typing import TYPE_CHECKING\n\nfrom flext_core import t\n\n"
                "if TYPE_CHECKING:\n    from flext_core import u\n\n"
                "value = t.scalar_mapping_adapter()\n",
                "from typing import TYPE_CHECKING\n\nfrom flext_core import u\n\n"
                "if TYPE_CHECKING:\n    from flext_core import u\n\n"
                "value = u.scalar_mapping_adapter()\n",
                id="type-only-receiver-gains-its-runtime-import",
            ),
            FlextInfraTestRunner.nodes.param(
                "flext_core/_models/consumer.py",
                "from flext_core import u\n\n\n"
                "class Base:\n    def read(self, adapter):\n"
                "        return adapter\n\n\n"
                "class Reader(Base):\n    @classmethod\n    def build(cls):\n"
                "        return cls().read(u.scalar_mapping_adapter())\n\n"
                "    def read(self, adapter):\n        self.seen = adapter\n"
                "        return super().read(u.scalar_mapping_adapter())\n\n\n"
                "value = Reader.build()\n",
                "from flext_core._utilities import AdapterFactories\n\n\n"
                "class Base:\n    def read(self, adapter):\n"
                "        return adapter\n\n\n"
                "class Reader(Base):\n    @classmethod\n    def build(cls):\n"
                "        return cls().read("
                "AdapterFactories.scalar_mapping_adapter())\n\n"
                "    def read(self, adapter):\n        self.seen = adapter\n"
                "        return super().read("
                "AdapterFactories.scalar_mapping_adapter())\n\n\n"
                "value = Reader.build()\n",
                id="model-route-through-self-cls-and-super",
            ),
        ],
    )
    def test_receiver_is_bound_before_every_rewritten_use(
        tmp_path: Path, consumer: str, source: str, expected: str
    ) -> None:
        """The rebound consumer keeps its layout and runs with its new import."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        core = package.parent / "flext_core"
        path = package.parent / consumer
        sources = {
            **TestsFlextInfraSemanticPhaseContract._adapter_provider_sources(
                package.parent
            ),
            core / "_utilities/__init__.py": (
                "from .adapters import AdapterFactories\n"
                "__all__ = ['AdapterFactories']\n"
            ),
            path: source,
        }
        for source_path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(source_path, content))
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                    rope_workspace=rope,
                    sources=sources,
                )
            )
        tm.that([edit.file_path for edit in planned], eq=[path])
        tm.that(planned[0].updated_source, eq=expected)
        tm.ok(u.Cli.atomic_write_text_file(path, expected))
        module = ".".join(path.relative_to(package.parent).with_suffix("").parts)
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {module} import value; "
                        "print(value.validate_python({'name': 'bound'})['name'])"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=root,
                    env={
                        c.Infra.ORCHESTRATOR_ENV_PYTHONPATH: str(package.parent),
                    },
                ),
            )
        )
        tm.that(result.stdout.strip(), eq="bound")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_named_adapter_factories_reject_shadowed_utilities(tmp_path: Path) -> None:
        """A locally bound utilities receiver cannot receive a factory rewrite."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "consumer.py"
        source = (
            "from flext_core import t\n"
            "def local(u):\n    return t.scalar_mapping_adapter()\n"
        )
        sources = {
            **TestsFlextInfraSemanticPhaseContract._adapter_provider_sources(
                package.parent
            ),
            path: source,
        }
        for source_path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(source_path, content))
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                rope_workspace=rope,
                sources=sources,
            )
        tm.fail(planned, has="receiver is shadowed")
        tm.that(path.read_text(encoding="utf-8"), eq=source)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "binding", ["inherited", c.MergeStrategy.OVERRIDE, "mask"]
    )
    def test_contextual_utilities_resolve_real_inherited_members(
        tmp_path: Path,
        binding: str,
    ) -> None:
        """Contextual lazy facades reuse only the identical effective declaration.

        Raises:
            RuntimeError: If the published fixture has no source module loader.

        """
        root = u.Tests.create_lazy_init_workspace(tmp_path)[0]
        contextual = root / "consumer_context"
        contextual.mkdir()
        path = contextual / "consumer.py"
        source = (
            "from flext_cli import t\n"
            "from consumer_context import u\n"
            "value = t.json_dict_adapter().validate_python({'name': 'value'})\n"
            "items = t.json_list_adapter().validate_python(['value'])\n"
        )
        member = (
            "    @staticmethod\n    def json_dict_adapter():\n        return None\n"
            if binding == c.MergeStrategy.OVERRIDE
            else "    json_dict_adapter = None\n"
            if binding == "mask"
            else "    pass\n"
        )
        sources = {
            **TestsFlextInfraSemanticPhaseContract._adapter_provider_sources(
                root / c.Infra.DEFAULT_SRC_DIR
            ),
            contextual / "__init__.py": (
                "from types import MappingProxyType\n"
                "from flext_core.lazy import install_lazy_exports\n"
                "__all__ = ('ConsumerContextUtilities', 'u')\n"
                "install_lazy_exports(__name__, globals(), MappingProxyType({"
                "'ConsumerContextUtilities': '.utilities', 'u': '.utilities'}), "
                "public_exports=__all__)\n"
            ),
            contextual / "utilities.py": (
                "from flext_tests import FlextTestsUtilities\n"
                "from flext_cli import FlextCliUtilities\n"
                "class ConsumerContextUtilities("
                "FlextTestsUtilities, FlextCliUtilities):\n"
                + member
                + "u = ConsumerContextUtilities\n"
                + "__all__ = ['ConsumerContextUtilities', 'u']\n"
            ),
            path: source,
        }
        for source_path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(source_path, content))
        phase = c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION
        updated = source
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                phase, rope_workspace=rope, sources=sources
            )
            if binding != "inherited":
                tm.fail(planned, has="receiver is shadowed")
                tm.that(
                    tm.not_none(planned.error_data)[c.Infra.MOD_FAILURE_MODULE_KEY],
                    eq=str(path),
                )
            else:
                edits = tm.ok(planned)
                tm.that(tuple(edit.file_path for edit in edits), eq=(path,))
                updated = edits[0].updated_source
                tm.that(updated, has="from consumer_context import u")
                tm.that(updated, has="u.json_dict_adapter()")
                tm.that(updated, has="u.json_list_adapter()")
                tm.fail("from flext_cli import u" in updated)
                tm.that(
                    tm.ok(
                        u.Infra.plan_semantic_cutover(
                            phase,
                            rope_workspace=rope,
                            sources={**sources, path: updated},
                        )
                    ),
                    empty=True,
                )
        for source_path, content in sources.items():
            tm.that(source_path.read_text(encoding="utf-8"), eq=content)
        if binding == "inherited":
            tm.ok(u.Cli.atomic_write_text_file(path, updated))
            package_spec = importlib.util.spec_from_file_location(
                contextual.name, contextual / "__init__.py"
            )
            consumer_spec = importlib.util.spec_from_file_location(
                f"{contextual.name}.consumer", path
            )
            if (
                package_spec is None
                or package_spec.loader is None
                or consumer_spec is None
                or consumer_spec.loader is None
            ):
                msg = "Published contextual consumer has no loader"
                raise RuntimeError(msg)
            loaded_package = importlib.util.module_from_spec(package_spec)
            consumer = importlib.util.module_from_spec(consumer_spec)
            tm.fail(contextual.name in sys.modules)
            sys.modules[contextual.name] = loaded_package
            try:
                package_spec.loader.exec_module(loaded_package)
                consumer_spec.loader.exec_module(consumer)
                tm.that(consumer.value, eq={"name": "value"})
                tm.that(consumer.items, eq=["value"])
            finally:
                sys.modules.pop(f"{contextual.name}.utilities", None)
                sys.modules.pop(contextual.name)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("binding", "refusal"),
        [
            FlextInfraTestRunner.nodes.param(
                "from flext_core import t\nfrom flext_cli import t\n",
                "behavior reference has ambiguous imported identity",
                id="two-imports",
            ),
            FlextInfraTestRunner.nodes.param(
                "t = None\ndef load():\n    global t\n    from flext_core import t\n",
                "behavior reference has ambiguous imported identity",
                id="global-import-over-an-assignment",
            ),
            FlextInfraTestRunner.nodes.param(
                "from __future__ import annotations; "
                "from flext_core.typings import t; ",
                "no line can hold a new import",
                id="no-line-for-the-import",
            ),
        ],
    )
    def test_named_adapter_factories_reject_ambiguous_imports(
        tmp_path: Path, binding: str, refusal: str
    ) -> None:
        """A receiver without one identity and one place to import it is refused."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "consumer.py"
        source = f"{binding}value = t.scalar_mapping_adapter()\n"
        sources = {
            **TestsFlextInfraSemanticPhaseContract._adapter_provider_sources(
                package.parent
            ),
            path: source,
        }
        for source_path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(source_path, content))
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                rope_workspace=rope,
                sources=sources,
            )
        line = binding.count("\n") + 1
        tm.fail(planned, has=f"{path}:{line}: {refusal}")
        tm.that(path.read_text(encoding="utf-8"), eq=source)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("inherited_import", [False, True])
    def test_relocated_behavior_runs_through_its_real_consumer(
        tmp_path: Path,
        *,
        inherited_import: bool,
    ) -> None:
        """Repeated typing references relocate while the real utility runs."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        typing_family = u.Infra.facade_family_declared_by(c.Infra.TYPINGS_PY)
        utility_family = u.Infra.facade_family_declared_by(c.Infra.UTILITIES_PY)
        stem = u.derive_class_stem(root.name)
        typing_owner = f"{stem}{typing_family.suffix}"
        utility_owner = f"{stem}{utility_family.suffix}"
        parser_owner = f"{utility_owner}Parser"
        utility_directory = package / utility_family.directory
        utility_directory.mkdir()
        sources = {
            package / c.Infra.INIT_PY: (
                f"from {package.name}.typings import t\n"
                f"from {package.name}.utilities import u\n"
                '__all__ = ["t", "u"]\n'
            ),
            package / c.Infra.TYPINGS_PY: (
                f"class {typing_owner}:\n    pass\nt = {typing_owner}\n"
            ),
            utility_directory / c.Infra.INIT_PY: (
                f'from .parser import {parser_owner}\n__all__ = ["{parser_owner}"]\n'
            ),
            utility_directory / "parser.py": (
                f"class {parser_owner}:\n"
                "    @staticmethod\n"
                "    def parse(value: str) -> str:\n"
                "        return value.upper()\n"
                f'__all__ = ["{parser_owner}"]\n'
            ),
            package / c.Infra.UTILITIES_PY: (
                f"from {package.name}.{utility_family.directory}.parser "
                f"import {parser_owner}\n"
                f"class {utility_owner}({parser_owner}):\n    pass\n"
                f"u = {utility_owner}\n"
            ),
            package / "consumer.py": (
                f"from {package.name}.typings import {typing_owner}\n"
                f"value = {typing_owner}.parse({typing_owner}.parse('aligned'))\n"
            ),
            package / "unrelated.py": (
                f"from {package.name}.typings import {typing_owner}\n"
                f"owner = {typing_owner}.__name__\n"
                "value = 'unchanged'.upper()\n"
            ),
        }
        if inherited_import:
            consumer_package = package.with_name(f"{package.name}_consumer")
            consumer_package.mkdir()
            consumer_owner = f"{utility_owner}Consumer"
            sources[consumer_package / c.Infra.INIT_PY] = (
                f"from {package.name}.utilities import {utility_owner}\n"
                f"class {consumer_owner}({utility_owner}):\n    pass\n"
                f"u = {consumer_owner}\n"
                f'__all__ = ["{consumer_owner}", "u"]\n'
            )
            sources[package / "consumer.py"] = (
                f"from {consumer_package.name} import u\n"
                f"from {package.name}.typings import {typing_owner}\n"
                f"value = {typing_owner}.parse({typing_owner}.parse('aligned'))\n"
                "existing = u.parse('existing')\n"
            )
        for path, source in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, source))
        with infra.rope_workspace(root) as rope:
            native = u.Infra.require_source_module(
                rope.rope_project.get_pymodule(
                    rope.rope_project.get_resource(
                        (utility_directory / "parser.py").relative_to(root).as_posix()
                    )
                )
            )
            tm.that(u.Infra.public_export_names_source(native), eq=(parser_owner,))
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                    rope_workspace=rope,
                    sources=sources,
                ),
            )
        tm.that(edits, empty=False)
        for edit in edits:
            tm.ok(u.Cli.atomic_write_text_file(edit.file_path, edit.updated_source))
        result = tm.ok(
            u.Cli.run(
                [
                    sys.executable,
                    "-c",
                    (
                        f"from {package.name}.consumer import value; "
                        f"from {package.name}.unrelated import "
                        "owner, value as unrelated; "
                        "print(value, unrelated, owner)"
                    ),
                ],
                m.Cli.RunRequest(
                    cwd=root,
                    env={
                        c.Infra.ORCHESTRATOR_ENV_PYTHONPATH: str(
                            root / c.Infra.DEFAULT_SRC_DIR,
                        ),
                    },
                ),
            ),
        )
        tm.that(result.stdout.strip(), eq=f"ALIGNED UNCHANGED {typing_owner}")

    @staticmethod
    def test_consumer_outside_every_governed_project_is_refused(
        tmp_path: Path,
    ) -> None:
        """A consumer no governed repository contains is refused by its path."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        consumer = tmp_path / "elsewhere" / "consumer.py"
        consumer.parent.mkdir()
        source = f"from {package.name} import u\nVALUE = u.render('input')\n"
        consumer.write_text(source, encoding=c.DEFAULT_ENCODING)
        with infra.rope_workspace(root) as rope:
            refused = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                rope_workspace=rope,
                sources={consumer: source},
            )
        tm.fail(
            refused,
            has=f"behavior consumer project owner is unresolved: {consumer}",
        )
        tm.that(
            tm.not_none(refused.error_data)[c.Infra.MOD_FAILURE_MODULE_KEY],
            eq=str(consumer),
        )
        tm.that(consumer.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @pytest.mark.parametrize(
        ("source", "cause"),
        [
            (
                (
                    "from flext_up import m, u\nfrom flext_other import m as other\n"
                    "VALUE = u.make()\nPAIR = m.make() + other.make()\n"
                ),
                "ambiguous lower declaration receiver: flext_up.u.make",
            ),
            (
                "from flext_test_project import u\nVALUE = u.missing()\n",
                "model utility has no declared binding: flext_test_project.u.missing",
            ),
        ],
        ids=["ambiguous-lower-owner", "undeclared-model-helper"],
    )
    def test_unresolved_consumer_reference_names_its_module(
        tmp_path: Path, source: str, cause: str
    ) -> None:
        """A model consumer with no unique helper owner is refused by its path."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        upstream = package.parent / "flext_up"
        other = package.parent / "flext_other"
        consumer = package / "_models" / "consumer.py"
        sources = {
            upstream / c.Infra.INIT_PY: (
                "from .models import m\nfrom .utilities import u\n"
                "__all__ = ['m', 'u']\n"
            ),
            upstream / "shared.py": (
                "class Shared:\n    @staticmethod\n"
                "    def make() -> str:\n        return 'made'\n"
            ),
            upstream / "models.py": (
                "from .shared import Shared\nclass UpModels(Shared):\n    pass\n"
                "m = UpModels\n"
            ),
            upstream / c.Infra.UTILITIES_PY: (
                "from .shared import Shared\nclass UpUtilities(Shared):\n    pass\n"
                "u = UpUtilities\n"
            ),
            other / c.Infra.INIT_PY: "from .models import m\n__all__ = ['m']\n",
            other / "models.py": (
                "from flext_up.shared import Shared\n"
                "class OtherModels(Shared):\n    pass\nm = OtherModels\n"
            ),
            package / c.Infra.INIT_PY: "from .utilities import u\n__all__ = ['u']\n",
            package / c.Infra.UTILITIES_PY: (
                "class Utilities:\n    pass\nu = Utilities\n"
            ),
            consumer.parent / c.Infra.INIT_PY: "",
            consumer: source,
        }
        for path, text in sources.items():
            path.parent.mkdir(exist_ok=True)
            path.write_text(text, encoding=c.DEFAULT_ENCODING)
        with infra.rope_workspace(root) as rope:
            refused = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                rope_workspace=rope,
                sources=sources,
            )
        tm.fail(refused, has=cause)
        tm.that(
            tm.not_none(refused.error_data)[c.Infra.MOD_FAILURE_MODULE_KEY],
            eq=str(consumer),
        )
