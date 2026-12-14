"""Facade-parent alias inheritance elects the nearest re-exporting parent.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

import flext_infra
from tests import c, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


def _external_parent_child_sources(
    repository_root: Path,
    child_root: Path,
    *,
    class_name: str,
) -> Mapping[str, Sequence[str]]:
    """Publish an external-parent child and return its installed module mapping.

    The child ``constants`` module inherits ``c`` from the installed
    ``flext_cli`` facade, so the nearest re-exporting parent owns the letter.
    The helper runs one lazy-init pass and returns the mapping the generated
    package root installs.

    Returns:
        The resulting ``Mapping[str, Sequence[str]]``.

    """
    child_root.joinpath(c.Infra.CONSTANTS_PY).write_text(
        "from __future__ import annotations\n\n"
        "from flext_cli import c as cli_c\n\n"
        f"class {class_name}(cli_c):\n"
        "    pass\n\n"
        f"c = {class_name}\n"
        f'__all__: list[str] = ["{class_name}", "c"]\n',
        encoding=c.Infra.ENCODING_DEFAULT,
    )
    generated = u.Tests.LazyInit.generated(repository_root, child_root)
    entries, _refs = u.Infra.lazy_import_mapping_source(generated)
    return dict(entries)


class TestsFlextInfraLazyInitAliasInheritance:
    """A letter comes from the nearest parent whose published ABI exports it.

    Regression coverage for flext-b3xmn and flext-2rizg: the generated
    ``__init__`` of a parent is read as its published export list whether the
    parent is indexed (workspace) or installed (standalone CI), so both scopes
    render the same bytes. An unresolvable declared parent fails loud.
    """

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "publishes_result", [False, True]
    )
    def test_authored_parent_only_serves_its_published_inherited_letters(
        tmp_path: Path, *, publishes_result: bool
    ) -> None:
        """Class ancestry cannot add missing reexports to a retained initializer."""
        repository, child = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-authored-parent",
            package_name="flext_authored_child",
        )
        parent = repository / "infra" / "contracts"
        parent.mkdir(parents=True)
        (parent.parent / "__init__.py").write_text(
            '"""Infrastructure namespace."""\n', encoding=c.DEFAULT_ENCODING
        )
        authored = '"""Authored contracts boundary."""\n' + (
            "from flext_core import r\n__all__ = ['r']\n"
            if publishes_result
            else "__all__: tuple[str, ...] = ()\n"
        )
        (parent / "__init__.py").write_text(authored, encoding=c.DEFAULT_ENCODING)
        (parent / "constants.py").write_text(
            "from flext_cli import c as upstream\n"
            "class ContractsConstants(upstream):\n    pass\n"
            "c = ContractsConstants\n__all__ = ['ContractsConstants', 'c']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (child / "constants.py").write_text(
            "from infra.contracts.constants import ContractsConstants\n"
            "class ChildConstants(ContractsConstants):\n    pass\n"
            "c = ChildConstants\n__all__ = ['ChildConstants', 'c']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(repository), eq=0)
        first = (child / "__init__.py").read_text(encoding=c.DEFAULT_ENCODING)
        entries, _refs = u.Infra.lazy_import_mapping_source(first)
        targets = dict(entries)
        owner = "infra.contracts" if publishes_result else "flext_cli"
        tm.that(targets.get(owner, ()), has="r")
        tm.that(
            (parent / "__init__.py").read_text(encoding=c.DEFAULT_ENCODING), eq=authored
        )
        tm.that(u.Tests.run_lazy_init(repository), eq=0)
        tm.that(
            (child / "__init__.py").read_text(encoding=c.DEFAULT_ENCODING), eq=first
        )
        tm.that(
            u.Tests.run_lazy_init_probe(
                "from flext_authored_child import r\n"
                "from flext_core import r as upstream\nprint(r is upstream)\n",
                python_paths=(str(repository / "src"), str(repository), *sys.path),
                cwd=repository,
            ),
            eq=["True"],
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "renamed_checkout", [False, True]
    )
    def test_declared_alias_identity_survives_checkout_rename(
        tmp_path: Path,
        *,
        renamed_checkout: bool,
    ) -> None:
        """Physical checkout names never alter the declared namespace or provider."""
        repository, child = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-layout-inheritance",
            package_name="flext_layout_child",
        )
        namespace = child.name
        class_name = f"{u.derive_class_stem(namespace.replace('_', '-'))}Constants"
        child.joinpath(c.Infra.CONSTANTS_PY).write_text(
            "from flext_core import c\n"
            f"class {class_name}(c):\n    VALUE = 'local-value'\n"
            f"c = {class_name}\n__all__ = [{class_name!r}, 'c']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(repository), eq=0)
        expected = child.joinpath(c.Infra.INIT_PY).read_bytes()
        if renamed_checkout:
            relative = child.relative_to(repository)
            repository = repository.rename(tmp_path / "manual-checkout")
            child = repository / relative
        tm.that(u.Tests.run_lazy_init(repository), eq=0)
        tm.that(child.joinpath(c.Infra.INIT_PY).read_bytes(), eq=expected)
        tm.that(
            u.Tests.run_lazy_init_probe(
                f"from {namespace} import c, r\n"
                "from flext_core import c as upstream, r as result\n"
                "print(issubclass(c, upstream))\n"
                "print(c.VALUE)\n"
                "print(r is result)\n"
                "print(r.ok('published-value').value)\n",
                python_paths=(str(repository / c.Infra.DEFAULT_SRC_DIR), *sys.path),
                cwd=repository,
            ),
            eq=["True", "local-value", "True", "published-value"],
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_parent_retains_operational_result_alias_in_child(
        tmp_path: Path,
    ) -> None:
        """A generated parent cannot erase a declared result needed at bootstrap."""
        repository, child = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-bootstrap-result",
            package_name="flext_bootstrap_child",
        )
        parent = repository / c.Infra.DEFAULT_SRC_DIR / "flext_bootstrap_parent"
        parent.mkdir()
        (parent / c.Infra.INIT_PY).write_text(
            c.Infra.AUTOGEN_HEADER + "\n__all__ = []\n",
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.write_lazy_init_namespace_module(
            parent / "constants.py",
            class_name="BootstrapParentConstants",
            alias="c",
        )
        parent_constants = parent / c.Infra.CONSTANTS_PY
        parent_constants.write_text(
            parent_constants.read_text(encoding=c.DEFAULT_ENCODING) + "\nimport re\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (parent / "result.py").write_text(
            "from flext_core import FlextResult\nr = FlextResult\n"
            "__all__ = ['FlextResult', 'r']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (child / "constants.py").write_text(
            "from flext_bootstrap_parent import c as parent_c\n"
            "class BootstrapChildConstants(parent_c):\n    pass\n"
            "c = BootstrapChildConstants\n__all__ = ['BootstrapChildConstants', 'c']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (child / "consumer.py").write_text(
            "from flext_bootstrap_child import r\n"
            "def execute():\n    return r.ok('bootstrap-ready')\n"
            "__all__ = ['execute']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(repository), eq=0)
        first = (child / c.Infra.INIT_PY).read_bytes()
        tm.that(u.Tests.run_lazy_init(repository), eq=0)
        tm.that((child / c.Infra.INIT_PY).read_bytes(), eq=first)
        probe = (
            "from flext_bootstrap_child import execute\n"
            "import flext_bootstrap_child as generated\n"
            "from flext_core import r\n"
            "print(generated.r is r)\n"
            "print('r' in generated.__all__)\n"
            "print('compile' in generated.__all__)\n"
            "print(execute().value)\n"
        )
        tm.that(
            u.Tests.run_lazy_init_probe(
                probe,
                python_paths=(str(repository / c.Infra.DEFAULT_SRC_DIR), *sys.path),
                cwd=repository,
            ),
            eq=["True", "True", "False", "bootstrap-ready"],
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_child_inherits_exactly_the_indexed_parent_letters(
        tmp_path: Path,
    ) -> None:
        """An indexed parent's exact alias set is what the child inherits."""
        repository_root, child_root = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-test-inherit",
            package_name="flext_test_inherit_child",
        )
        parent_root = (
            repository_root / c.Infra.DEFAULT_SRC_DIR / "flext_test_inherit_parent"
        )
        parent_root.mkdir(parents=True)
        parent_root.joinpath(c.Infra.INIT_PY).write_text(
            "",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        u.Tests.write_lazy_init_namespace_module(
            parent_root / "constants_ns.py",
            class_name="FlextTestInheritParentConstantsNs",
            alias="c",
        )
        u.Tests.write_lazy_init_namespace_module(
            parent_root / "models_ns.py",
            class_name="FlextModelsTestInheritParentNs",
            alias="m",
        )
        u.Tests.write_lazy_init_namespace_module(
            parent_root / "protocols_ns.py",
            class_name="FlextTestInheritParentProtocolsNs",
            alias="p",
        )
        child_root.joinpath(c.Infra.CONSTANTS_PY).write_text(
            "from __future__ import annotations\n\n"
            "from flext_test_inherit_parent import c\n\n"
            "class FlextTestInheritChildConstants(c):\n"
            "    pass\n\n"
            '__all__: list[str] = ["FlextTestInheritChildConstants"]\n',
            encoding=c.Infra.ENCODING_DEFAULT,
        )

        generated = u.Tests.LazyInit.generated(repository_root, child_root)

        tm.that(
            generated.splitlines(),
            has="    from flext_test_inherit_parent import c, m, p",
        )
        tm.that(generated, lacks="from flext_test_inherit_parent import c, m, p, ")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_external_parent_letters_come_from_the_nearest_exporter(
        tmp_path: Path,
    ) -> None:
        """The nearest parent re-exporting a letter is its source.

        ``flext_cli`` is not indexed here; its generated ``__init__`` re-exports
        ``r`` from ``flext_core``. The child inherits ``r`` through
        ``flext_cli``, the nearest facade that publishes it. The ``cli``
        singleton is not a facade letter and stays in ``flext_cli``.
        """
        repository_root, child_root = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-test-external",
            package_name="flext_test_external_child",
        )
        sources = _external_parent_child_sources(
            repository_root,
            child_root,
            class_name="FlextTestExternalChildConstants",
        )

        tm.that(sources.get("flext_cli", ()), has="r")
        tm.that(sources.get("flext_cli", ()), lacks="cli")
        tm.that(sources.get("flext_core", ()), lacks="r")
        tm.that(u.Tests.run_lazy_init(repository_root, check_only=True), eq=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dependency_groups_and_entry_points_are_never_inherited(
        tmp_path: Path,
    ) -> None:
        """Dev/codegen dependencies and non-letter names stay out of the root.

        A dev or codegen dependency is a consumer, never a facade ancestor, and
        singletons or entry points (``cli``, ``main``, ``infra``)
        are declared and consumed only from their own namespace root.
        """
        repository_root, child_root = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-test-groups",
            package_name="flext_test_groups_child",
        )
        pyproject = repository_root / c.PYPROJECT_FILENAME
        pyproject.write_text(
            pyproject.read_text(encoding=c.Infra.ENCODING_DEFAULT)
            + '\n[dependency-groups]\ncodegen = ["flext-infra"]\n'
            'dev = ["flext-tests"]\n',
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        sources = _external_parent_child_sources(
            repository_root,
            child_root,
            class_name="FlextTestGroupsChildConstants",
        )
        inherited = {name for names in sources.values() for name in names}

        tm.that(sources, lacks="flext_tests")
        tm.that(sources, lacks="flext_infra")
        tm.that(sources.get("flext_cli", ()), has="r")
        for entry_point in ("cli", "main", "infra"):
            tm.that(inherited, lacks=entry_point)
        tm.that(u.Tests.run_lazy_init(repository_root, check_only=True), eq=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_upstream_letters_survive_regeneration_of_a_literal_map_parent(
        tmp_path: Path,
    ) -> None:
        """Letters a generated parent only maps (no static import) stay entries.

        The parent's initializer binds ``r``, ``d``, ``e``, ``h`` and ``x``
        solely through its literal ``_LAZY_IMPORTS``; regeneration follows that
        map to the declaring module and keeps them as entries of the parent.
        """
        repository_root, child_root = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-literal-parent",
            package_name="flext_literal_child",
        )
        sources = _external_parent_child_sources(
            repository_root,
            child_root,
            class_name="FlextLiteralParentChildConstants",
        )

        tm.that(sources.get("flext_cli", ()), has=["d", "e", "h", "r", "x"])
        tm.that(u.Tests.run_lazy_init(repository_root, check_only=True), eq=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_letters_cross_a_namespace_directory_intermediate_facade(
        tmp_path: Path,
    ) -> None:
        """An intermediate facade under namespace directories forwards its letters.

        The child's constants extend a facade in ``infra/pulumi/lib`` whose
        ``infra`` and ``infra/pulumi`` directories carry no initializer and
        whose own initializer publishes nothing. Its constants extend the
        installed ``flext_cli`` facade, so ``r`` is inherited through that
        chain exactly as through a direct ``flext_cli`` base.
        """
        repository_root, child_root = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-test-namespace-chain",
            package_name="flext_test_namespace_child",
        )
        intermediate = repository_root / "infra" / "pulumi" / "lib"
        intermediate.mkdir(parents=True)
        intermediate.joinpath(c.Infra.INIT_PY).write_text(
            "",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        intermediate.joinpath(c.Infra.CONSTANTS_PY).write_text(
            "from __future__ import annotations\n\n"
            "from flext_cli import FlextCliConstants\n\n"
            "class InfraPulumiConstants(FlextCliConstants):\n"
            "    pass\n\n"
            '__all__: list[str] = ["InfraPulumiConstants"]\n',
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        child_root.joinpath(c.Infra.CONSTANTS_PY).write_text(
            "from __future__ import annotations\n\n"
            "from infra.pulumi.lib.constants import InfraPulumiConstants\n\n"
            "class FlextTestNamespaceChildConstants(InfraPulumiConstants):\n"
            "    pass\n\n"
            "c = FlextTestNamespaceChildConstants\n"
            '__all__: list[str] = ["FlextTestNamespaceChildConstants", "c"]\n',
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        generated = u.Tests.LazyInit.generated(repository_root, child_root)
        entries, _refs = u.Infra.lazy_import_mapping_source(generated)
        inherited = {name for names in dict(entries).values() for name in names}
        tm.that(inherited, has="r")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_declared_parent_resolving_nowhere_fails_loud(tmp_path: Path) -> None:
        """A declared parent that resolves nowhere escapes as the first failure."""
        repository_root, child_root = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-test-ghost",
            package_name="flext_test_ghost_child",
        )
        child_root.joinpath(c.Infra.CONSTANTS_PY).write_text(
            "from __future__ import annotations\n\n"
            "from flext_ghost_parent_zzz import c\n\n"
            "class FlextTestGhostChildConstants(c):\n"
            "    pass\n\n"
            '__all__: list[str] = ["FlextTestGhostChildConstants"]\n',
            encoding=c.Infra.ENCODING_DEFAULT,
        )

        # Planning runs once and exposes the first failure with its traceback;
        # nothing converts it into a result on the way out.
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError,
            match=(
                "lazy-init: declared facade parent 'flext_ghost_parent_zzz'"
                " resolves nowhere in this run's indexed or native source view"
            ),
        ):
            u.Tests.create_lazy_init_service(repository_root).plan_files()
