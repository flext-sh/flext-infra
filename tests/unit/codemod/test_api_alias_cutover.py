"""Public utility evidence for semantic API-alias cutovers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path

from tests import FlextInfraTestRunner, c, infra, m, tm, u


class TestsFlextInfraApiAliasCutover:
    """Exercise owner-first alias removal only through ``u.Infra``."""

    @staticmethod
    def _service_workspace(
        tmp_path: Path,
        consumer: str,
    ) -> tuple[Path, Mapping[Path, str]]:
        """Build a real local foundation with the existing lazy root publisher.

        Returns:
            The project root and its declared source contents.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        sources = {
            package / "foundation.py": (
                "from flext_core import p, s\nfrom flext_infra import m\n\n"
                "class FlextSampleService[T: p.Base](s[T], m.Infra.CommandContext):\n"
                "    @staticmethod\n    def delayed():\n        return s\n\n"
                "s = FlextSampleService\n"
                '__all__ = ["FlextSampleService", "s"]\n'
            ),
            package / "__init__.py": (
                "from types import MappingProxyType\n"
                "from typing import TYPE_CHECKING\n"
                "if TYPE_CHECKING:\n"
                "    from .foundation import FlextSampleService, s\n"
                "from flext_core.lazy import install_lazy_exports\n"
                "install_lazy_exports(__name__, globals(), MappingProxyType({\n"
                '    "FlextSampleService": ".foundation", "s": ".foundation",\n'
                "}))\n"
                '__all__ = ["FlextSampleService", "s"]\n'
            ),
            package / "consumer.py": consumer.replace("sample_pkg", package.name),
            package / "kernel.py": (
                "from flext_core import s\nclass Kernel(s[str]):\n    pass\n"
            ),
        }
        for path, source in sources.items():
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        return root, sources

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("statement", "base", "expected"),
        [
            ("from sample_pkg import s", "s", "FlextSampleService"),
            ("from sample_pkg.foundation import s", "s", "FlextSampleService"),
            ("import sample_pkg as own", "own.s", "own.FlextSampleService"),
            (
                "import sample_pkg.foundation",
                "sample_pkg.foundation.s",
                "sample_pkg.FlextSampleService",
            ),
        ],
    )
    def test_service_retirement_preserves_kernel_context_and_shadowing(
        tmp_path: Path,
        statement: str,
        base: str,
        expected: str,
    ) -> None:
        """No scanner finding or filename convention substitutes for real identity.

        Slow by nature: it ends with a fresh interpreter importing the rewritten
        consumer, the end-to-end runtime proof of the planned cutover.
        """
        root, sources = TestsFlextInfraApiAliasCutover._service_workspace(
            tmp_path,
            f"{statement}\nclass Consumer({base}[str]):\n    pass\n"
            'def shadowed(s):\n    return s\nliteral = "s"\n',
        )
        with infra.rope_workspace(root) as workspace:
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                    import_normalizer=u.Infra.normalize_import_source,
                    rope_workspace=workspace,
                    sources=sources,
                )
            )
            updated = {
                **sources,
                **{edit.file_path: edit.updated_source for edit in edits},
            }
            owner = next(path for path in sources if path.name == "foundation.py")
            consumer = owner.with_name("consumer.py")
            tm.that(updated[owner], has="class FlextSampleService[T: p.Base](s[T],")
            tm.that(updated[owner], has="from flext_core import p, s")
            tm.that(updated[owner], has="return FlextSampleService")
            tm.that(updated[owner], lacks="s = FlextSampleService")
            tm.that(updated[owner], lacks='"s"')
            destination = expected.replace("sample_pkg", owner.parent.name)
            tm.that(updated[consumer], has=f"class Consumer({destination}[str]):")
            if base == "s":
                tm.that(
                    updated[consumer],
                    has=f"from {owner.parent.name} import FlextSampleService",
                )
            tm.that(updated[consumer], has="def shadowed(s):\n    return s")
            tm.that(updated[consumer], has='literal = "s"')
            tm.that(
                updated[owner.with_name("kernel.py")],
                eq=sources[owner.with_name("kernel.py")],
            )
            tm.that(
                tm.ok(
                    u.Infra.plan_semantic_cutover(
                        c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                        import_normalizer=u.Infra.normalize_import_source,
                        rope_workspace=workspace,
                        sources=updated,
                    )
                ),
                eq=(),
            )
        for path, source in updated.items():
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        command = (
            sys.executable,
            "-c",
            (
                f"import sys; sys.path.insert(0, {str(owner.parent.parent)!r}); "
                f"from {owner.parent.name} import FlextSampleService; "
                f"from {owner.parent.name}.consumer import Consumer; "
                "from pathlib import Path; "
                f"service = Consumer(repository_root={str(root)!r}); "
                f"assert service.repository_root == Path({str(root)!r}); "
                "assert service.delayed() is FlextSampleService"
            ),
        )
        outcome = tm.ok(u.Cli.run(command, m.Cli.RunRequest(check=False)))
        tm.ok(u.Cli.process_succeeded(outcome.outcome))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("consumer", "reason"),
        [
            (
                (
                    "from sample_pkg import s\n"
                    "def capture(FlextSampleService):\n    return s\n"
                ),
                "shadowed",
            ),
            ('import sample_pkg\nvalue = getattr(sample_pkg, "s")\n', "reflective"),
        ],
    )
    def test_service_retirement_refuses_uncovered_bindings(
        tmp_path: Path,
        consumer: str,
        reason: str,
    ) -> None:
        """A captured destination or reflective access prevents owner retirement."""
        root, sources = TestsFlextInfraApiAliasCutover._service_workspace(
            tmp_path, consumer
        )
        with (
            infra.rope_workspace(root) as workspace,
            FlextInfraTestRunner.nodes.raises(ValueError, match=reason),
        ):
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=workspace,
                sources=sources,
            )
        tm.that(
            {path: path.read_text(encoding=c.DEFAULT_ENCODING) for path in sources},
            eq=sources,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("owner_file", "owner_module"),
        [
            ("api.py", "flext_sample.api"),
            ("models.py", "flext_sample.models"),
        ],
    )
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "consumer_source",
        [
            "from {owner_module} import sample\n\nfacade = sample\n",
            (
                "if condition:\n"
                "    from {owner_module} import sample\n"
                "else:\n"
                "    from flext_sample import sample\n"
                "facade = sample\n"
            ),
        ],
    )
    def test_rewires_consumer_before_removing_owner(
        tmp_path: Path,
        consumer_source: str,
        owner_file: str,
        owner_module: str,
    ) -> None:
        """Plan the complete owner/export/import/reference cutover together."""
        owner = tmp_path / "flext-sample/src/flext_sample" / owner_file
        consumer = tmp_path / "flext-sample/tests/test_api.py"
        consumer_source = consumer_source.format(owner_module=owner_module)
        sources = {
            owner: (
                "class FlextSample:\n"
                "    pass\n\n"
                "sample = FlextSample\n"
                "facade = sample\n"
                '__all__ = ["FlextSample", "facade"]\n'
            ),
            consumer: consumer_source,
        }
        # Source discovery inventories a real Git checkout, as in production.
        u.Tests.initialize_git_repo(tmp_path)

        u.Tests.initialize_git_repo(tmp_path)
        with infra.rope_workspace(tmp_path) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
        tm.ok(planned)
        edits = planned.value
        by_path = {edit.file_path: edit.updated_source for edit in edits}

        tm.that(len(edits), eq=2)
        tm.that(by_path[owner], lacks="sample = FlextSample")
        tm.that(by_path[owner], lacks='"sample"')
        tm.that(by_path[owner], has="facade = FlextSample")
        tm.that(by_path[consumer], has=f"from {owner_module} import FlextSample")
        tm.that(by_path[consumer], has="facade = FlextSample")
        tm.that(by_path[consumer], lacks="import sample")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("module", "receiver"),
        [
            ("flext_sample.api as sample_api", "sample_api"),
            ("flext_sample as sample_api", "sample_api"),
            ("flext_sample.api", "flext_sample.api"),
        ],
    )
    def test_module_attributes_require_import_identity(
        tmp_path: Path,
        module: str,
        receiver: str,
    ) -> None:
        """Rewrite proven module reads without changing shadowed or literal uses."""
        owner = tmp_path / "flext-sample/src/flext_sample/api.py"
        consumer = tmp_path / "flext-sample/tests/test_api.py"
        binding = receiver.split(".", maxsplit=1)[0]
        unchanged = (
            f"def shadowed({binding}):\n"
            f"    return {receiver}.sample\n\n"
            "def rebound(values):\n"
            f"    {binding} = values\n"
            f"    return {receiver}.sample\n\n"
            "def homonym():\n"
            f"    import unrelated as {binding}\n"
            f"    return {receiver}.sample\n\n"
            "def comprehension(values):\n"
            f"    return [{receiver}.sample for {binding} in values]\n\n"
            'payload = "sample_api.sample"\n'
            'literal = Literal["sample_api.sample"]\n'
            'metadata = Annotated[str, "sample_api.sample"]\n'
            'reflection_name = "sample"\n'
            f'reflected_target = getattr({receiver}, "FlextSample")\n'
            f'other_attribute = getattr({receiver}, "__name__")\n'
            f"def reflective_shadowed({binding}):\n"
            f'    return getattr({receiver}, "sample")\n\n'
            "def getter_shadowed(getattr, value):\n"
            '    return getattr(value, "sample")\n\n'
            "def local_getter(value):\n"
            "    def getattr(value, name):\n"
            "        return name\n"
            '    return getattr(value, "sample")\n\n'
            "def reflective_homonym():\n"
            f"    import unrelated as {binding}\n"
            f'    return getattr({receiver}, "sample")\n\n'
            f"def reflective_dynamic_shadowed({binding}, attribute):\n"
            f"    return getattr({receiver}, attribute)\n"
        )
        sources = {
            owner: (
                "class FlextSample:\n"
                "    pass\n\n"
                "sample = FlextSample\n"
                '__all__ = ["FlextSample"]\n'
            ),
            consumer: (
                f"import {module}\n"
                "from typing import Annotated, Literal\n\n"
                f"facade = {receiver}.sample\n\n"
                "def local_import():\n"
                f"    import {module}\n"
                f"    return {receiver}.sample\n\n" + unchanged
            ),
        }
        # Source discovery inventories a real Git checkout, as in production.
        u.Tests.initialize_git_repo(tmp_path)

        u.Tests.initialize_git_repo(tmp_path)
        with infra.rope_workspace(tmp_path) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
            tm.ok(planned)
            rewritten = {edit.file_path: edit.updated_source for edit in planned.value}
            tm.that(len(rewritten), eq=2)
            tm.that(rewritten[consumer], has=f"facade = {receiver}.FlextSample")
            tm.that(
                rewritten[consumer],
                has=f"    import {module}\n    return {receiver}.FlextSample",
            )
            tm.that(rewritten[consumer], has=unchanged)
            tm.that(rewritten[owner], lacks="sample = FlextSample")
            converged = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=rewritten,
            )
        tm.ok(converged, eq=())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("consumer_source", "diagnostic"),
        [
            (
                (
                    "if condition:\n    from flext_sample.api import sample\n"
                    "else:\n    from unrelated.api import sample\nfacade = sample\n"
                ),
                "ambiguous qualified alias",
            ),
            (
                (
                    "from flext_sample.api import sample\n"
                    "if condition:\n    sample = value\nfacade = sample\n"
                ),
                "ambiguous qualified alias",
            ),
            (
                "from flext_sample.api import sample as selected\nfacade = selected\n",
                "ambiguous compatibility import alias",
            ),
            (
                "from flext_sample.api import sample as sample\nfacade = sample\n",
                "ambiguous compatibility import alias",
            ),
            ("import flext_sample.api as api\nmodule = api\n", "module escape"),
            ("import flext_sample.api\nmodule = flext_sample.api\n", "module escape"),
            (
                "import flext_sample.api as api\ndef expose():\n    return api\n",
                "module escape",
            ),
            ("import flext_sample.api as api\nconsume(api)\n", "module escape"),
            ("import flext_sample.api as api\nmodules = [api]\n", "module escape"),
            (
                (
                    "import flext_sample.api as api\n"
                    'def opaque(getattr):\n    return getattr(api, "sample")\n'
                ),
                "module escape",
            ),
            (
                (
                    "def ambiguous(condition):\n"
                    "    if condition:\n        import flext_sample.api as sample_api\n"
                    "    else:\n        import unrelated.api as sample_api\n"
                    "    return sample_api.sample\n"
                ),
                "ambiguous qualified alias",
            ),
            (
                (
                    "import flext_sample.api\n"
                    "if condition:\n    flext_sample = value\n"
                    "facade = flext_sample.api.sample\n"
                ),
                "ambiguous qualified alias",
            ),
            (
                (
                    "import flext_sample.api\n"
                    "if condition:\n    import unrelated as flext_sample\n"
                    'facade = getattr(flext_sample.api, "sample")\n'
                ),
                "ambiguous qualified alias",
            ),
            (
                (
                    "import flext_sample.api as api\nimport builtins\n"
                    "def opaque(builtins):\n"
                    '    return builtins.getattr(api, "FlextSample")\n'
                ),
                "module escape",
            ),
        ],
    )
    def test_unproven_consumers_reject_complete_plan(
        tmp_path: Path,
        consumer_source: str,
        diagnostic: str,
    ) -> None:
        """Refuse mixed bindings, import-as bindings and opaque module escapes."""
        owner = tmp_path / "flext-sample/src/flext_sample/api.py"
        consumer = tmp_path / "flext-sample/tests/test_api.py"
        sources = {
            owner: (
                "class FlextSample:\n"
                "    pass\n\n"
                "sample = FlextSample\n"
                '__all__ = ["FlextSample"]\n'
            ),
            consumer: consumer_source,
        }
        # Source discovery inventories a real Git checkout, as in production.
        u.Tests.initialize_git_repo(tmp_path)

        u.Tests.initialize_git_repo(tmp_path)
        with infra.rope_workspace(tmp_path) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
        tm.fail(planned, has=diagnostic)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("module_import", "receiver"),
        [
            ("import flext_sample.api as sample_api", "sample_api"),
            ("import flext_sample as sample_api", "sample_api"),
            ("from flext_sample import api as sample_api", "sample_api"),
            ("import flext_sample.api", "flext_sample.api"),
        ],
    )
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "reflection",
        [
            'getattr(sample_api, "sample")',
            'getattr(sample_api, "sample", None)',
            'getattr(sample_api, "sam" "ple")',
            "getattr(sample_api, attribute)",
            "getattr(sample_api, *attributes)",
            'hasattr(sample_api, "sample")',
            'setattr(sample_api, "sample", None)',
            'delattr(sample_api, "sample")',
            'builtins.getattr(sample_api, "sample")',
            'lookup(sample_api, "sample")',
        ],
    )
    def test_reflective_alias_access_rejects_complete_plan(
        tmp_path: Path,
        module_import: str,
        receiver: str,
        reflection: str,
    ) -> None:
        """Retain the complete owner when a proven reflective consumer is unsafe."""
        owner = tmp_path / "flext-sample/src/flext_sample/api.py"
        consumer = tmp_path / "flext-sample/tests/test_api.py"
        sources = {
            owner: (
                "class FlextSample:\n"
                "    pass\n\n"
                "sample = FlextSample\n"
                '__all__ = ["FlextSample"]\n'
            ),
            consumer: (
                "import builtins\n"
                "from builtins import getattr as lookup\n"
                f"{module_import}\n\n"
                "def reflective(attribute, attributes):\n"
                f"    return {reflection.replace('sample_api', receiver)}\n"
            ),
        }
        # Source discovery inventories a real Git checkout, as in production.
        u.Tests.initialize_git_repo(tmp_path)

        u.Tests.initialize_git_repo(tmp_path)
        with infra.rope_workspace(tmp_path) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
        tm.fail(planned, has="reflective")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_published_alias_is_a_declared_facade_alias(tmp_path: Path) -> None:
        """A name the owner publishes in its own ``__all__`` is never retired."""
        owner = tmp_path / "flext-sample/src/flext_sample/api.py"
        consumer = tmp_path / "flext-sample/tests/test_api.py"
        sources = {
            owner: (
                "class FlextSample:\n"
                "    pass\n\n"
                "sample = FlextSample\n"
                '__all__ = ["FlextSample", "sample"]\n'
            ),
            consumer: "from flext_sample.api import sample\n\nfacade = sample\n",
        }
        u.Tests.initialize_git_repo(tmp_path)
        with infra.rope_workspace(tmp_path) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
        tm.that(tm.ok(planned), eq=())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_cutover_covers_class_annotated_dotted_and_tests_tier(
        tmp_path: Path,
    ) -> None:
        """Retire native alias forms the legacy module scanner never saw."""
        repository, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        tests_dir = repository / "tests"
        tests_dir.mkdir()
        (tests_dir / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        canonical = package / "canonical.py"
        canonical.write_text(
            "class FlextSample:\n"
            "    pass\n\n"
            "class FlextHolder:\n"
            "    class Inner:\n"
            "        pass\n\n"
            "Loose = FlextHolder.Inner\n"
            "Chained = Loose\n"
            '__all__ = ["FlextSample", "FlextHolder"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        family = package / "family.py"
        family.write_text(
            "from flext_sample.canonical import FlextSample\n\n"
            "class FlextFamily:\n"
            "    Alias: type[FlextSample] = FlextSample\n\n"
            '__all__ = ["FlextFamily"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        consumer = tests_dir / "test_consumer.py"
        consumer.write_text(
            "from flext_sample.canonical import Chained\n"
            "from flext_sample.family import FlextFamily\n\n"
            "payload = Chained\n"
            "family = FlextFamily.Alias\n",
            encoding=c.DEFAULT_ENCODING,
        )
        sources = {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in (canonical, family, consumer)
        }
        with infra.rope_workspace(repository) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
            tm.ok(planned)
            updated = dict(sources)
            updated.update(
                (edit.file_path, edit.updated_source) for edit in planned.value
            )
            tm.that(updated[canonical.resolve()], lacks="Loose = FlextHolder.Inner")
            tm.that(updated[canonical.resolve()], lacks="Chained = Loose")
            tm.that(updated[family.resolve()], lacks="Alias: type[FlextSample]")
            tm.that(
                updated[family.resolve()],
                lacks="from flext_sample.canonical import FlextSample",
            )
            tm.that(updated[consumer.resolve()], lacks="Chained")
            tm.that(
                updated[consumer.resolve()],
                lacks="FlextFamily.Alias",
            )
            tm.that(
                updated[consumer.resolve()],
                has="payload = FlextHolder.Inner",
            )
            tm.that(updated[consumer.resolve()], has="family = FlextSample")
            tm.that(
                tm.ok(
                    u.Infra.plan_semantic_cutover(
                        c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                        import_normalizer=u.Infra.normalize_import_source,
                        rope_workspace=rope,
                        sources=updated,
                    )
                ),
                eq=(),
            )
        for path, source in updated.items():
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        command = (
            sys.executable,
            "-c",
            (
                f"import sys; sys.path.insert(0, {str(repository)!r}); "
                f"sys.path.insert(0, {str(package.parent)!r}); "
                "from flext_sample import canonical; "
                "from tests import test_consumer as consumer; "
                "assert consumer.payload is canonical.FlextHolder.Inner; "
                "assert consumer.family is canonical.FlextSample"
            ),
        )
        outcome = tm.ok(u.Cli.run(command, m.Cli.RunRequest(check=False)))
        tm.ok(u.Cli.process_succeeded(outcome.outcome))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_cutover_preserves_canonical_bindings_and_dedups_mro(
        tmp_path: Path,
    ) -> None:
        """Keep fields and external reexports while retiring both MRO layers."""
        repository, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        canonical = package / "canonical.py"
        canonical.write_text(
            "from enum import Enum\n"
            "from pydantic import BaseModel\n\n"
            "class FlextSample:\n"
            "    pass\n\n"
            "class FlextHolder(BaseModel):\n"
            "    value: str = 'x'\n\n"
            "class FlextBaseConstants:\n"
            "    Alias = FlextSample\n\n"
            "class FlextChildConstants(FlextBaseConstants):\n"
            "    Alias = FlextSample\n\n"
            "class FlextInheritedConstants(FlextBaseConstants):\n"
            "    pass\n\n"
            "class FlextExternalFamily:\n"
            "    BaseModel = BaseModel\n\n"
            "class FlextNestedHolder:\n"
            "    class FlextNested:\n"
            "        pass\n\n"
            "    LocalAlias = FlextNested\n\n"
            "class FlextEnum(Enum):\n"
            "    SAMPLE = FlextSample\n\n"
            '__all__ = ["FlextSample", "FlextHolder", '
            '"FlextBaseConstants", "FlextChildConstants", '
            '"FlextInheritedConstants", "FlextExternalFamily", '
            '"FlextNestedHolder", "FlextEnum"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        tests_dir = repository / "tests"
        tests_dir.mkdir()
        (tests_dir / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        consumer = tests_dir / "test_consumer.py"
        consumer.write_text(
            "from flext_sample.canonical import (\n"
            "    FlextBaseConstants,\n"
            "    FlextChildConstants,\n"
            "    FlextEnum,\n"
            "    FlextExternalFamily,\n"
            "    FlextHolder,\n"
            "    FlextInheritedConstants,\n"
            ")\n\n"
            "base = FlextBaseConstants.Alias\n"
            "child = FlextChildConstants.Alias\n"
            "inherited = FlextInheritedConstants.Alias\n"
            "external = FlextExternalFamily.BaseModel\n"
            "enum_value = FlextEnum.SAMPLE\n"
            "literal = FlextHolder(value='y')\n",
            encoding=c.DEFAULT_ENCODING,
        )
        sources = {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in (canonical, consumer)
        }
        with infra.rope_workspace(repository) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
            tm.ok(planned)
            updated = dict(sources)
            updated.update(
                (edit.file_path, edit.updated_source) for edit in planned.value
            )
            tm.that(updated[canonical.resolve()], lacks="Alias = FlextSample")
            tm.that(
                updated[canonical.resolve()],
                has="class FlextExternalFamily:\n    BaseModel = BaseModel",
            )
            tm.that(
                updated[canonical.resolve()],
                has="class FlextEnum(Enum):\n    SAMPLE = FlextSample",
            )
            tm.that(
                updated[canonical.resolve()],
                has="class FlextNestedHolder:\n"
                "    class FlextNested:\n"
                "        pass\n\n"
                "    LocalAlias = FlextNested",
            )
            tm.that(
                updated[canonical.resolve()],
                has="    value: str = 'x'",
            )
            tm.that(
                updated[consumer.resolve()],
                has="enum_value = FlextEnum.SAMPLE",
            )
            tm.that(updated[consumer.resolve()], has="base = FlextSample")
            tm.that(updated[consumer.resolve()], has="child = FlextSample")
            tm.that(updated[consumer.resolve()], has="inherited = FlextSample")
            tm.that(
                updated[consumer.resolve()],
                has="external = FlextExternalFamily.BaseModel",
            )
            tm.that(
                tm.ok(
                    u.Infra.plan_semantic_cutover(
                        c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                        import_normalizer=u.Infra.normalize_import_source,
                        rope_workspace=rope,
                        sources=updated,
                    )
                ),
                eq=(),
            )
        for path, source in updated.items():
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        command = (
            sys.executable,
            "-c",
            (
                f"import sys; sys.path.insert(0, {str(repository)!r}); "
                f"sys.path.insert(0, {str(package.parent)!r}); "
                "from flext_sample import canonical; "
                "from tests import test_consumer as consumer; "
                "assert consumer.base is canonical.FlextSample; "
                "assert consumer.child is canonical.FlextSample; "
                "assert consumer.inherited is canonical.FlextSample; "
                "assert consumer.external is canonical.FlextExternalFamily.BaseModel; "
                "assert consumer.literal.value == 'y'"
            ),
        )
        outcome = tm.ok(u.Cli.run(command, m.Cli.RunRequest(check=False)))
        tm.ok(u.Cli.process_succeeded(outcome.outcome))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_cutover_skips_exception_and_nested_member_containers(
        tmp_path: Path,
    ) -> None:
        """Model, Enum and Exception member containers are never alias owners."""
        repository, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        canonical = package / "canonical.py"
        source = (
            "from enum import Enum\n"
            "from typing import ClassVar\n"
            "from pydantic import BaseModel\n\n"
            "class FlextSample:\n"
            "    pass\n\n"
            "class FlextTopError(Exception):\n"
            "    params_cls: ClassVar[type[FlextSample]] = FlextSample\n\n"
            "class FlextExceptions:\n"
            "    class FlextNestedError(Exception):\n"
            "        params_cls: ClassVar[type[FlextSample]] = FlextSample\n\n"
            "class FlextContainers:\n"
            "    class FlextNestedModel(BaseModel):\n"
            "        value: str = 'x'\n\n"
            "    class FlextNestedEnum(Enum):\n"
            "        SAMPLE = FlextSample\n"
        )
        canonical.write_text(source, encoding=c.DEFAULT_ENCODING)
        sources = {canonical.resolve(): source}
        with infra.rope_workspace(repository) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
        tm.that(tm.ok(planned), eq=())
        tm.that(canonical.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("base", ["BaseModel", "Exception"])
    def test_native_cutover_retires_unannotated_alias_of_member_containers(
        tmp_path: Path,
        base: str,
    ) -> None:
        """Unannotated aliases of models and exceptions go; annotated members stay."""
        repository, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        canonical = package / "canonical.py"
        source = (
            "from pydantic import BaseModel\n\n"
            "class FlextSample:\n"
            "    pass\n\n"
            f"class FlextTop({base}):\n"
            "    Params = FlextSample\n"
            "    kind: type[FlextSample] = FlextSample\n\n"
            "class FlextContainers:\n"
            f"    class FlextNested({base}):\n"
            "        Params = FlextSample\n"
            "        kind: type[FlextSample] = FlextSample\n"
        )
        canonical.write_text(source, encoding=c.DEFAULT_ENCODING)
        with infra.rope_workspace(repository) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources={canonical.resolve(): source},
            )
        updated = {edit.file_path: edit.updated_source for edit in tm.ok(planned)}
        tm.that(set(updated), eq={canonical.resolve()})
        tm.that(updated[canonical.resolve()], lacks="Params")
        tm.that(
            updated[canonical.resolve()].count("kind: type[FlextSample] = FlextSample"),
            eq=2,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_cutover_handles_annotated_src_and_model_fields(
        tmp_path: Path,
    ) -> None:
        """Retire annotated src aliases while preserving Pydantic fields."""
        repository, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        canonical = package / "canonical.py"
        canonical.write_text(
            "class FlextSample:\n"
            "    pass\n\n"
            "type OptionalSample = FlextSample | None\n"
            "LocalAlias: type[FlextSample] = FlextSample\n"
            "Unreferenced: type[FlextSample] = FlextSample\n"
            '__all__ = ["FlextSample"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        annotated = package / "annotated.py"
        annotated.write_text(
            "from flext_sample.canonical import FlextSample\n\n"
            "ImportedAlias: type[FlextSample] = FlextSample\n",
            encoding=c.DEFAULT_ENCODING,
        )
        model = package / "model.py"
        model_source = (
            "from pydantic import BaseModel\n"
            "from flext_sample.canonical import FlextSample\n\n"
            "class FlextModelHolder(BaseModel):\n"
            "    kind: type[FlextSample] = FlextSample\n"
            "    value: str = 'x'\n"
        )
        model.write_text(model_source, encoding=c.DEFAULT_ENCODING)
        tests_dir = repository / "tests"
        tests_dir.mkdir()
        (tests_dir / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        consumer = tests_dir / "test_consumer.py"
        consumer.write_text(
            "from flext_sample.annotated import ImportedAlias\n"
            "from flext_sample.canonical import LocalAlias\n\n"
            "local = LocalAlias\n"
            "imported = ImportedAlias\n",
            encoding=c.DEFAULT_ENCODING,
        )
        sources = {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in (canonical, annotated, model, consumer)
        }
        with infra.rope_workspace(repository) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
            tm.ok(planned)
            updated = dict(sources)
            updated.update(
                (edit.file_path, edit.updated_source) for edit in planned.value
            )
            tm.that(
                updated[canonical.resolve()],
                has="type OptionalSample = FlextSample | None",
            )
            tm.that(updated[canonical.resolve()], lacks="LocalAlias")
            tm.that(updated[canonical.resolve()], lacks="Unreferenced")
            tm.that(updated[annotated.resolve()], lacks="ImportedAlias:")
            tm.that(
                updated[annotated.resolve()],
                lacks="from flext_sample.canonical import FlextSample",
            )
            tm.that(updated[model.resolve()], eq=model_source)
            tm.that(updated[consumer.resolve()], has="local = FlextSample")
            tm.that(updated[consumer.resolve()], has="imported = FlextSample")
            tm.that(
                tm.ok(
                    u.Infra.plan_semantic_cutover(
                        c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                        import_normalizer=u.Infra.normalize_import_source,
                        rope_workspace=rope,
                        sources=updated,
                    )
                ),
                eq=(),
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_cutover_refuses_reflection_and_mro_conflict(
        tmp_path: Path,
    ) -> None:
        """Refuse reflected aliases and same-name MRO bindings of other objects."""
        reflected = tmp_path / "reflected"
        reflected_repo, reflected_package = u.Tests.create_lazy_init_workspace(
            reflected,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        (reflected_package / "canonical.py").write_text(
            "class FlextSample:\n"
            "    pass\n\n"
            "class FlextFamily:\n"
            "    Alias = FlextSample\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (reflected_repo / "tests").mkdir()
        (reflected_repo / "tests" / "test_consumer.py").write_text(
            "from flext_sample.canonical import FlextFamily\n"
            'value = getattr(FlextFamily, "Alias")\n',
            encoding=c.DEFAULT_ENCODING,
        )
        reflected_sources = {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in reflected_repo.rglob("*.py")
        }
        with infra.rope_workspace(reflected_repo) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=reflected_sources,
            )
        tm.fail(planned, has="reflective alias access blocks cutover")
        conflict = tmp_path / "conflict"
        conflict_repo, conflict_package = u.Tests.create_lazy_init_workspace(
            conflict,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        (conflict_package / "canonical.py").write_text(
            "class FlextSample:\n"
            "    pass\n\n"
            "class FlextOther:\n"
            "    pass\n\n"
            "class FlextBase:\n"
            "    Alias = FlextSample\n\n"
            "class FlextChild(FlextBase):\n"
            "    Alias = FlextOther\n",
            encoding=c.DEFAULT_ENCODING,
        )
        conflict_sources = {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in conflict_repo.rglob("*.py")
        }
        with infra.rope_workspace(conflict_repo) as rope:
            planned_conflict = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=conflict_sources,
            )
        tm.fail(planned_conflict, has="conflicting MRO compatibility alias")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_cutover_preserves_pep695_type_aliases(tmp_path: Path) -> None:
        """Keep PEP 695 type declarations as canonical typing owners."""
        repository, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        canonical = package / "canonical.py"
        canonical.write_text(
            "class FlextSample:\n    pass\n\n"
            "type Alias = FlextSample\n"
            "type OptionalSample = FlextSample | None\n",
            encoding=c.DEFAULT_ENCODING,
        )
        source = canonical.read_text(encoding=c.DEFAULT_ENCODING)
        sources = {canonical.resolve(): source}
        with infra.rope_workspace(repository) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
        tm.that(tm.ok(planned), eq=())
        tm.that(canonical.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_cutover_refuses_module_and_nested_dynamic_reflection(
        tmp_path: Path,
    ) -> None:
        """Refuse dynamic reflection when the receiver reaches the alias owner."""
        module_repo, module_package = u.Tests.create_lazy_init_workspace(
            tmp_path / "module",
            project_name="flext-sample",
            package_name="flext_sample",
        )
        (module_package / "canonical.py").write_text(
            "class FlextSample:\n    pass\n",
            encoding=c.DEFAULT_ENCODING,
        )
        module_tests = module_repo / "tests"
        module_tests.mkdir()
        (module_tests / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        (module_tests / "helpers.py").write_text(
            "from flext_sample.canonical import FlextSample\n\nLoose = FlextSample\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (module_tests / "test_reflect.py").write_text(
            "from tests import helpers\n\n"
            "def read(attribute):\n"
            "    return getattr(helpers, attribute)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        module_sources = {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in module_repo.rglob("*.py")
        }
        with infra.rope_workspace(module_repo) as rope:
            planned_module = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=module_sources,
            )
        tm.fail(planned_module, has="reflective alias access blocks cutover")

        nested_repo, nested_package = u.Tests.create_lazy_init_workspace(
            tmp_path / "nested",
            project_name="flext-sample",
            package_name="flext_sample",
        )
        (nested_package / "canonical.py").write_text(
            "class FlextSample:\n    pass\n\n"
            "class FlextOuter:\n"
            "    class FlextInner:\n"
            "        Alias = FlextSample\n",
            encoding=c.DEFAULT_ENCODING,
        )
        nested_tests = nested_repo / "tests"
        nested_tests.mkdir()
        (nested_tests / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        (nested_tests / "test_reflect.py").write_text(
            "from flext_sample import canonical\n\n"
            "def read(attribute):\n"
            "    return getattr(canonical.FlextOuter.FlextInner, attribute)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        nested_sources = {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in nested_repo.rglob("*.py")
        }
        with infra.rope_workspace(nested_repo) as rope:
            planned_nested = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=nested_sources,
            )
        tm.fail(planned_nested, has="reflective alias access blocks cutover")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_cutover_ignores_unrelated_reflection(tmp_path: Path) -> None:
        """Literal reflection on an unrelated class does not block the cutover."""
        repository, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        (package / "canonical.py").write_text(
            "class FlextSample:\n    pass\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tests_dir = repository / "tests"
        tests_dir.mkdir()
        (tests_dir / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        helpers = tests_dir / "helpers.py"
        helpers.write_text(
            "from flext_sample.canonical import FlextSample\n\nLoose = FlextSample\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (tests_dir / "test_other.py").write_text(
            'class Other:\n    pass\n\nvalue = getattr(Other, "Loose")\n',
            encoding=c.DEFAULT_ENCODING,
        )
        sources = {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in repository.rglob("*.py")
        }
        with infra.rope_workspace(repository) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
        tm.that(tm.ok(planned), eq=())
        tm.that(sources[helpers.resolve()], has="Loose = FlextSample")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_cutover_ignores_external_facade_named_root(
        tmp_path: Path,
    ) -> None:
        """An external module aliased as a facade letter is not FLEXT-owned."""
        repository, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        canonical = package / "canonical.py"
        source = (
            "import requests as r\n\n"
            "class FlextSample:\n"
            "    pass\n\n"
            "SessionAlias = r.Session\n"
        )
        canonical.write_text(source, encoding=c.DEFAULT_ENCODING)
        sources = {canonical.resolve(): source}
        with infra.rope_workspace(repository) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
        tm.that(tm.ok(planned), eq=())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "consumer_body",
        [
            (
                "from builtins import getattr as lookup\n"
                "from flext_sample.canonical import FlextFamily\n\n"
                "def read():\n"
                '    return lookup(FlextFamily, "Alias")\n'
            ),
            (
                "from flext_sample.canonical import FlextFamily\n\n"
                "def read():\n"
                '    return getattr(FlextFamily(), "Alias")\n'
            ),
            (
                "from flext_sample.canonical import FlextFamily\n\n"
                "class Consumer(FlextFamily):\n"
                "    def read(self):\n"
                '        return getattr(self, "Alias")\n'
            ),
            (
                "from flext_sample.canonical import FlextFamily\n\n"
                "class Consumer(FlextFamily):\n"
                "    def read(self):\n"
                '        return getattr(type(self), "Alias")\n'
            ),
        ],
        ids=("lookup", "instance", "self", "type-self"),
    )
    def test_native_cutover_refuses_reflection_forms(
        tmp_path: Path,
        consumer_body: str,
    ) -> None:
        """Refuse lookup aliases, instances, self and type(self) reflectors."""
        repository, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        (package / "canonical.py").write_text(
            "class FlextSample:\n    pass\n\n"
            "class FlextFamily:\n"
            "    Alias = FlextSample\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / "consumer.py").write_text(
            consumer_body,
            encoding=c.DEFAULT_ENCODING,
        )
        sources = {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in (package / "canonical.py", package / "consumer.py")
        }
        with infra.rope_workspace(repository) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
        tm.fail(planned, has="reflective alias access blocks cutover")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_cutover_refuses_package_initializer_dynamic_reflection(
        tmp_path: Path,
    ) -> None:
        """Package-init aliases cannot evade dynamic reflection detection."""
        repository, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        (package / "__init__.py").write_text(
            "class FlextSample:\n    pass\n\nTarget: type[FlextSample] = FlextSample\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tests_dir = repository / "tests"
        tests_dir.mkdir()
        (tests_dir / "__init__.py").write_text("", encoding=c.DEFAULT_ENCODING)
        (tests_dir / "test_reflect.py").write_text(
            "import flext_sample as package\n\n"
            "def read(attribute):\n"
            "    return getattr(package, attribute)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        sources = {
            path.resolve(): path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in repository.rglob("*.py")
        }
        with infra.rope_workspace(repository) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.COMPAT_ALIAS,
                import_normalizer=u.Infra.normalize_import_source,
                rope_workspace=rope,
                sources=sources,
            )
        tm.fail(planned, has="reflective alias access blocks cutover")
