"""Generated module-member and import-header rules rewrite module-object access.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import c, m, p, tm, u


class TestsFlextInfraCodemodModuleMemberImportHeader:
    """A member reached through a child package object imports from the child."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def project_tree(
        tmp_path: Path, session_runtime: p.Tests.SessionRuntime
    ) -> tuple[Path, Path]:
        """Build a project whose child package publishes one class.

        Returns:
            The repository root and the package root.

        """
        repository, package = u.Tests.create_lazy_init_workspace(tmp_path)
        gates = package / "gates"
        gates.mkdir()
        (gates / "base.py").write_text(
            'class DemoGate:\n    """Gate."""\n\n__all__ = ["DemoGate"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (gates / c.Infra.INIT_PY).write_text(
            '"""Gates."""\n\nfrom .base import DemoGate\n\n__all__ = ("DemoGate",)\n',
            encoding=c.DEFAULT_ENCODING,
        )
        tm.ok(
            u.Tests.create_python_environment(
                repository,
                dependency_projects=u.Tests.python_dependency_projects(
                    repository, session_runtime=session_runtime
                ),
                session_runtime=session_runtime,
            )
        )
        return repository, package

    @staticmethod
    def _catalog(repository: Path) -> Path:
        """Stage the project's generated rules and utilities as make mod does.

        Returns:
            The catalog configuration path for the native scanner.

        """
        with u.Infra.codemod_workspace_snapshot(repository) as snapshot:
            documents = {
                **u.Infra.codemod_module_member_rules(
                    snapshot,
                    repository,
                    u.Infra.codemod_package_export_facts(snapshot, repository),
                ),
                **u.Infra.codemod_import_header_rules(
                    snapshot,
                    repository,
                    u.Infra.codemod_workspace_export_facts(snapshot, repository),
                ),
            }
            utilities = {
                **u.Infra.codemod_own_package_utilities(snapshot, repository),
                **u.Infra.codemod_facade_package_utilities(snapshot, repository),
                **u.Infra.codemod_package_export_utilities(snapshot, repository),
            }
        catalog = repository.parent / "catalog"
        tm.ok(
            u.Cli.yaml_dump(
                catalog / "sgconfig.yml",
                {"ruleDirs": ["rules"], "utilDirs": ["utils"]},
            )
        )
        (catalog / "utils").mkdir(parents=True, exist_ok=True)
        for identity, rule in utilities.items():
            tm.ok(
                u.Cli.yaml_dump(
                    catalog / "utils" / f"{identity}.yml",
                    u.Infra.codemod_native_utility_document(identity, rule),
                )
            )
        for identity, document in documents.items():
            tm.ok(u.Cli.yaml_dump(catalog / "rules" / f"{identity}.yml", document))
        return catalog / "sgconfig.yml"

    @staticmethod
    def _scan(catalog: Path, sources: Path) -> None:
        """Apply the staged catalog twice through the native scanner."""
        for _pass in range(2):
            tm.ok(
                u.Cli.run(
                    [
                        c.Infra.SG,
                        "scan",
                        "-c",
                        str(catalog),
                        "--update-all",
                        str(sources),
                    ],
                    m.Cli.RunRequest(),
                ).map(lambda output: output.stdout.strip())
            )

    @classmethod
    def _apply(cls, repository: Path, sources: Path) -> None:
        """Stage and apply the generated catalog for a project."""
        cls._scan(cls._catalog(repository), sources)

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def child_package_catalog(
        project_tree: tuple[Path, Path],
    ) -> tuple[Path, Path]:
        """Stage the authored consumer and its generated catalog.

        Returns:
            The consumer path and native catalog configuration.

        """
        repository, package = project_tree
        consumer = package / "consumer.py"
        consumer.write_text(
            "from __future__ import annotations\n\n"
            f"from {package.name} import gates\n\n\n"
            "class Probe(gates.DemoGate):\n"
            '    """Probe."""\n\n'
            "    other: gates.DemoGate | None = None\n",
            encoding=c.DEFAULT_ENCODING,
        )
        catalog = TestsFlextInfraCodemodModuleMemberImportHeader._catalog(repository)
        return consumer, catalog

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_member_and_header_rewrite_a_child_package_object(
        child_package_catalog: tuple[Path, Path],
    ) -> None:
        """``gates.DemoGate`` becomes ``DemoGate`` imported from the child package."""
        consumer, catalog = child_package_catalog
        package = consumer.parent
        TestsFlextInfraCodemodModuleMemberImportHeader._scan(catalog, package)
        rewritten = consumer.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(
            rewritten,
            has=[
                f"from {package.name}.gates import DemoGate\n",
                "class Probe(DemoGate):",
                "other: DemoGate | None = None",
            ],
        )
        tm.that(rewritten, lacks="gates.DemoGate")

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def provider_root_catalog(
        project_tree: tuple[Path, Path],
    ) -> tuple[Path, Path]:
        """Stage a consumer using a member through the actual provider root.

        Returns:
            The consumer path and native catalog configuration.

        """
        repository, package = project_tree
        consumer = package / "provider.py"
        consumer.write_text(
            "from __future__ import annotations\n\n"
            "import flext_core\n\n\n"
            "class Probe:\n"
            '    """Probe."""\n\n'
            "    member: flext_core.FlextResult | None = None\n",
            encoding=c.DEFAULT_ENCODING,
        )
        catalog = TestsFlextInfraCodemodModuleMemberImportHeader._catalog(repository)
        return consumer, catalog

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_provider_root_object_read_imports_the_name(
        provider_root_catalog: tuple[Path, Path],
    ) -> None:
        """``flext_core.FlextResult`` becomes ``FlextResult`` from its root."""
        consumer, catalog = provider_root_catalog
        TestsFlextInfraCodemodModuleMemberImportHeader._scan(catalog, consumer)
        rewritten = consumer.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(
            rewritten,
            has=[
                "from flext_core import FlextResult\n",
                "member: FlextResult | None = None",
            ],
        )
        tm.that(rewritten, lacks="flext_core.FlextResult")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generic_annotation_imports_its_free_member(
        project_tree: tuple[Path, Path],
    ) -> None:
        """Generic arguments use names rather than declaring type parameters."""
        repository, package = project_tree
        consumer = package / "annotation.py"
        consumer.write_text(
            "from __future__ import annotations\n\n"
            f"from {package.name} import gates\n\n"
            "class Probe:\n    values: list[gates.DemoGate]\n",
            encoding=c.DEFAULT_ENCODING,
        )
        TestsFlextInfraCodemodModuleMemberImportHeader._apply(repository, package)
        tm.that(
            consumer.read_text(encoding=c.DEFAULT_ENCODING),
            has=[
                f"from {package.name}.gates import DemoGate\n",
                "values: list[DemoGate]",
            ],
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_type_parameter_bound_imports_its_free_member(
        project_tree: tuple[Path, Path],
    ) -> None:
        """A PEP 695 bound is a use while its declared parameter is a binding."""
        repository, package = project_tree
        consumer = package / "bound.py"
        consumer.write_text(
            "from __future__ import annotations\n\n"
            f"from {package.name} import gates\n\n"
            "class Probe[T: gates.DemoGate]:\n    value: T\n",
            encoding=c.DEFAULT_ENCODING,
        )
        TestsFlextInfraCodemodModuleMemberImportHeader._apply(repository, package)
        tm.that(
            consumer.read_text(encoding=c.DEFAULT_ENCODING),
            has=[
                f"from {package.name}.gates import DemoGate\n",
                "class Probe[T: DemoGate]",
            ],
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_header_preserves_names_bound_by_another_owner(
        project_tree: tuple[Path, Path],
    ) -> None:
        """Importing a free name never also imports an existing local homonym."""
        repository, package = project_tree
        (package / "gates" / c.Infra.INIT_PY).write_text(
            "from .base import DemoGate\n\n"
            "class Existing:\n    pass\n\n"
            '__all__ = ("DemoGate", "Existing")\n',
            encoding=c.DEFAULT_ENCODING,
        )
        consumer = package / "binding.py"
        consumer.write_text(
            "from __future__ import annotations\n\n"
            f"from {package.name} import gates\n\n"
            "class Existing:\n    pass\n\n"
            "class Probe:\n"
            "    value: gates.DemoGate\n"
            "    existing: Existing\n",
            encoding=c.DEFAULT_ENCODING,
        )
        TestsFlextInfraCodemodModuleMemberImportHeader._apply(repository, package)
        rewritten = consumer.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(rewritten, has=f"from {package.name}.gates import DemoGate\n")
        tm.that(rewritten, lacks=f"from {package.name}.gates import Existing")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_local_homonym_of_the_child_is_never_rewritten(
        project_tree: tuple[Path, Path],
    ) -> None:
        """A module rebinding the child's name locally keeps its attribute access."""
        repository, package = project_tree
        consumer = package / "homonym.py"
        source = (
            "from __future__ import annotations\n\n"
            f"from {package.name} import gates\n\n\n"
            "def probe(gates: type[int]) -> int:\n"
            '    """Probe."""\n'
            "    return gates.DemoGate\n"
        )
        consumer.write_text(source, encoding=c.DEFAULT_ENCODING)
        TestsFlextInfraCodemodModuleMemberImportHeader._apply(repository, package)
        tm.that(consumer.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tests_tier_letter_never_falls_back_to_a_production_package(
        project_tree: tuple[Path, Path],
    ) -> None:
        """A tests-tier letter binds only from its tier, never from production.

        The tests package declares no ``u``/``c`` yet (agents before its tier
        facades): binding them from ``flext_core`` would make ``c.Tests`` a
        missing attribute and oscillate with ``test-utilities-tier-facade``,
        which removes a production ``u`` from test modules. A production
        module keeps the provider binding.
        """
        repository, package = project_tree
        tests = repository / c.Infra.DIR_TESTS
        tests.mkdir(exist_ok=True)
        module = tests / "test_tier.py"
        source = (
            "from __future__ import annotations\n\n\n"
            "@c.Tests.MARK.parametrize('value', [1])\n"
            "def test_value(value: int) -> None:\n"
            "    with pytest.raises(ValueError):\n"
            "        raise ValueError(value)\n"
        )
        module.write_text(source, encoding=c.DEFAULT_ENCODING)
        production = package / "uses_letters.py"
        production.write_text(
            "from __future__ import annotations\n\n\n"
            "def probe() -> object:\n"
            '    """Probe."""\n'
            "    return u\n",
            encoding=c.DEFAULT_ENCODING,
        )
        catalog = TestsFlextInfraCodemodModuleMemberImportHeader._catalog(repository)
        TestsFlextInfraCodemodModuleMemberImportHeader._scan(catalog, tests)
        TestsFlextInfraCodemodModuleMemberImportHeader._scan(catalog, package)
        tm.that(module.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        tm.that(
            production.read_text(encoding=c.DEFAULT_ENCODING),
            has="import u\n",
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_a_letter_from_a_package_that_does_not_publish_it_is_rebound(
        project_tree: tuple[Path, Path],
    ) -> None:
        """A letter never stays bound to a package whose ``__all__`` lacks it.

        ``from <package> import u`` where the package publishes no ``u``
        raises ``ImportError`` at runtime; the binding is removed and the
        header law rebinds ``u`` from the package that declares it.
        """
        repository, package = project_tree
        consumer = package / "unpublished.py"
        consumer.write_text(
            "from __future__ import annotations\n\n"
            f"from {package.name} import u\n\n"
            "class Probe:\n"
            '    """Probe."""\n\n'
            "    value: u.Cli | None = None\n",
            encoding=c.DEFAULT_ENCODING,
        )
        TestsFlextInfraCodemodModuleMemberImportHeader._apply(repository, package)
        rewritten = consumer.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(rewritten, lacks=f"from {package.name} import u\n")
        tm.that(rewritten, has="from flext_core import u\n")


__all__: list[str] = ["TestsFlextInfraCodemodModuleMemberImportHeader"]
