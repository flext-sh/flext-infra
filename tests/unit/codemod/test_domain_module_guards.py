"""The domain layout refuses every move that would change what a reader gets.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import (
    FlextInfraCodegenLazyInit,
    FlextInfraRopeWorkspace,
    FlextInfraTestRunner,
    c,
    e,
    tm,
    u,
)
from tests.unit.codemod import TestsFlextInfraDomainModulesSupport


class TestsFlextInfraDomainModuleGuards(TestsFlextInfraDomainModulesSupport):
    """Prove that a plan is refused at its site, or follows every reader."""

    READER = TestsFlextInfraDomainModulesSupport.READER

    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_part_keeps_its_identity_through_two_candidate_moves(
        self, tmp_path: Path
    ) -> None:
        """A reader follows a native part already relocated in the candidate."""
        root, package = self._project(tmp_path)
        family = package / "_utilities"
        intermediate = family / "docx_reader.py"
        original = intermediate.rename(family / "original_reader.py")
        facade = package / "utilities.py"
        facade.write_text(
            facade.read_text(encoding=c.DEFAULT_ENCODING).replace(
                "flext_sample._utilities.docx_reader import",
                "flext_sample._utilities.original_reader import",
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        self._consumer(
            package,
            "from flext_sample._utilities.original_reader import "
            "FlextSampleUtilitiesDocxReader\n"
            "class Heir(FlextSampleUtilitiesDocxReader):\n    pass",
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            project = workspace.rope_project
            first_move = tm.ok(
                u.Infra.plan_module_move(
                    project,
                    original,
                    destination_file=intermediate,
                    inputs=u.Tests.module_move_inputs(project),
                )
            )
            result = workspace.domain_module_projection(
                declared_files=first_move,
                initializer=FlextInfraCodegenLazyInit.plan_candidate,
            )
        tm.that(
            [plan.path for plan in result.files if plan.move_source == original],
            eq=[family / "_docx" / "reader.py"],
        )
        tm.that(original.is_file(), eq=True)
        tm.that(intermediate.exists(), eq=False)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_new_virtual_part_keeps_its_identity_when_moved(
        self, tmp_path: Path
    ) -> None:
        """A generated part follows a native move before its first publication."""
        root, package = self._project(tmp_path)
        family = package / "_utilities"
        source = family / "docx_reader.py"
        text = source.read_text(encoding=c.DEFAULT_ENCODING)
        homonym = source.rename(package / "homonym.py")
        self._consumer(
            package,
            "from flext_sample._utilities.docx_reader import "
            "FlextSampleUtilitiesDocxReader\n"
            "class Heir(FlextSampleUtilitiesDocxReader):\n    pass",
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            project = workspace.rope_project
            declared = u.Infra.workspace_declared_sources(
                root, (), {source: text}, source_project=project
            )
            result = workspace.domain_module_projection(
                declared_files=tuple(plan for plan in declared if plan.path == source),
                initializer=FlextInfraCodegenLazyInit.plan_candidate,
            )
        destination = family / "_docx" / "reader.py"
        moved = next(plan for plan in result.files if plan.path == destination)
        tm.that(
            tm.not_none(moved.desired_content).decode(c.DEFAULT_ENCODING),
            has="class FlextSampleUtilitiesDocxReader",
        )
        tm.that(moved.move_source, none=True)
        tm.that(source.exists(), eq=False)
        tm.that(homonym.read_text(encoding=c.DEFAULT_ENCODING), eq=text)

    @classmethod
    def _stopped(cls, root: Path, reason: str) -> str:
        """Read the refusal of a plan that must not publish.

        Returns:
            The whole refusal, which names the site its owner must correct.

        """
        before = {
            path: path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and ".git" not in path.parts
        }
        with FlextInfraTestRunner.nodes.raises(
            (e.OperationError, ValueError), match=reason
        ) as refused:
            cls._planned(root)
        tm.that({path: path.read_bytes() for path in before}, eq=before)
        return str(refused.value)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("read", "reasons"),
        [
            (
                True,
                (
                    "_job/start.py:7 job_start: inherited from outside the domain",
                    "_job/state.py:7 job_state: inherited from outside the domain",
                ),
            ),
            (False, ("proc.py:7 def proc() -> str:: authored beside generated calls",)),
        ],
    )
    def test_a_utility_facade_that_reads_a_domain_is_refused_whole(
        self, tmp_path: Path, *, read: bool, reasons: tuple[str, ...]
    ) -> None:
        """A refused utility domain stops the run before any facade is written.

        The facade of a utility domain calls its own parts, so what a part inherits
        from another domain, or what an author wrote beside the calls, would be
        lost: each is refused at its line.
        """
        root, family = self._family(
            tmp_path,
            ("job_start", "JobStart", ""),
            ("job_state", "JobState", ""),
            ("proc", "Proc", "ProcGroup" if read else ""),
            ("proc_group", "ProcGroup", "JobStart"),
        )
        self._also_inherits(family / "proc_group.py", "JobStart", "JobState")
        tm.that(u.Tests.run_lazy_init(root), eq=0)

        refusal = self._stopped(root, "without one canonical layout")

        tm.that(refusal, has=list(reasons))

    @classmethod
    def _consumer(cls, package: Path, body: str) -> None:
        """Write one module that reads the family beside it."""
        (package / "consumer.py").write_text(
            f'"""Consumer."""\n\nfrom __future__ import annotations\n\n{body}\n',
            encoding=c.DEFAULT_ENCODING,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("classes", "method", "reason"),
        [
            (
                "class All(Tables, Reader):\n    pass",
                "docx_read",
                (
                    r"consumer\.py:\d+ would read 'docx_read' from \w+DocxReader"
                    r" instead of \w+DocxReaderTables"
                ),
            ),
            (
                (
                    "class Local:\n    @staticmethod\n    def docx_tables() -> str:\n"
                    "        return 'local'\n\n\n"
                    "class All(Tables, Local, Reader):\n    pass"
                ),
                "docx_tables",
                (
                    r"consumer\.py:\d+ would read 'docx_tables' from Local"
                    r" instead of \w+DocxReaderTables"
                ),
            ),
            (
                "",
                "docx_read",
                (
                    r"utilities\.py:\d+ would read 'docx_read' from \w+DocxReader"
                    r" instead of \w+DocxReaderTables"
                ),
            ),
            (
                (
                    "class All(Tables, Reader):\n    @classmethod\n"
                    "    def docx_read(cls) -> str:\n"
                    "        return 'all:' + super().docx_read()"
                ),
                "docx_read",
                (
                    r"consumer\.py:\d+ would read 'docx_read' from \w+DocxReader"
                    r" instead of \w+DocxReaderTables"
                ),
            ),
            (
                (
                    "class First:\n    @staticmethod\n    def docx_read() -> str:\n"
                    "        return 'first'\n\n\n"
                    "class Next:\n    @classmethod\n    def other(cls) -> str:\n"
                    "        return getattr(super(), 'docx_read')()\n\n\n"
                    "class All(First, Next, Tables, Reader):\n    pass"
                ),
                "docx_read",
                (
                    r"consumer\.py:\d+ would read 'docx_read' from \w+DocxReader"
                    r" instead of \w+DocxReaderTables"
                ),
            ),
        ],
        ids=[
            "part-first",
            "local-between",
            "family-facade",
            "override-with-super",
            "super-from-another-method",
        ],
    )
    def test_a_class_that_would_read_another_member_is_refused(
        cls, tmp_path: Path, classes: str, method: str, reason: str
    ) -> None:
        """The new order would answer from another class, so nothing moves."""
        root, package = cls._project(tmp_path)
        tables = package / "_utilities" / "docx_reader_tables.py"
        tables.write_text(
            tables.read_text(encoding=c.DEFAULT_ENCODING).replace(
                "docx_tables", method
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        if classes:
            facade = package / "utilities.py"
            facade.write_text(
                facade
                .read_text(encoding=c.DEFAULT_ENCODING)
                .replace(
                    "from flext_sample._utilities.docx_reader_tables import (\n"
                    f"    {cls.READER}Tables,\n)\n",
                    "",
                )
                .replace(f"    {cls.READER}Tables,\n", ""),
                encoding=c.DEFAULT_ENCODING,
            )
            cls._consumer(
                package,
                "from flext_sample._utilities import (\n"
                f"    {cls.READER} as Reader,\n"
                f"    {cls.READER}Tables as Tables,\n)\n\n\n"
                f"{classes}\n\n\n__all__ = ['All']",
            )
        tm.that(cls._stopped(root, reason), lacks="Traceback")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_two_domains_that_only_call_each_other_settle(self, tmp_path: Path) -> None:
        """A facade opens its parts inside the call, so no import closes a cycle."""
        names = ("alpha_base", "alpha_top", "beta_base", "beta_top")
        root, family = self._family(
            tmp_path,
            ("alpha_base", "AlphaBase", ""),
            ("alpha_top", "AlphaTop", "BetaBase"),
            ("beta_base", "BetaBase", ""),
            ("beta_top", "BetaTop", "AlphaBase"),
        )

        tm.ok(u.Infra.publish_codegen_plans(root, tm.ok(self._planned(root))))

        tm.that(self._operations(family, *names), eq=names)
        tm.that(tm.ok(self._planned(root)), eq=())

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_part_may_call_the_facade_that_calls_it(cls, tmp_path: Path) -> None:
        """The facade opens the part inside the call, so no import closes a cycle."""
        root, family = cls._family(
            tmp_path,
            ("docx_writer", "DocxWriter", ""),
            ("docx", "Docx", "DocxWriter"),
            ("docx_reader", "DocxReader", ""),
        )
        facade = family / "docx.py"
        facade.write_text(
            facade.read_text(encoding=c.DEFAULT_ENCODING).replace(
                "    @staticmethod\n    def docx() -> str:\n        return 'docx'\n",
                '    """Own the documents."""\n',
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        reader = family / "docx_reader.py"
        reader.write_text(
            reader
            .read_text(encoding=c.DEFAULT_ENCODING)
            .replace(
                f"class {cls.READER}:",
                f"from flext_sample._utilities import {cls.PREFIX}Docx\n\n\n"
                f"class {cls.READER}:",
            )
            .replace("return 'docx_reader'", f"return {cls.PREFIX}Docx.docx_writer()"),
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(root), eq=0)
        tm.ok(u.Infra.publish_codegen_plans(root, tm.ok(cls._planned(root))))
        tm.that((family / "_docx" / "reader.py").is_file(), eq=True)
        tm.that(
            cls._operations(family, "docx_writer", "docx_reader"),
            eq=("docx_writer", "docx_writer"),
        )
        tm.that(tm.ok(cls._planned(root)), eq=())

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("body", "line"),
        [
            (
                f"from flext_sample._utilities.docx_reader import *\npart = {READER}",
                5,
            ),
            ("from flext_sample._utilities.docx_reader import *", 5),
            (
                (
                    "import flext_sample._utilities.other\n"
                    f"part = flext_sample._utilities.{READER}"
                ),
                6,
            ),
            (
                (
                    "import flext_sample._utilities.other\n"
                    f"part = getattr(flext_sample._utilities, '{READER}')"
                ),
                6,
            ),
            (
                (
                    "from importlib import import_module\n"
                    f"part = import_module('flext_sample._utilities').{READER}"
                ),
                6,
            ),
            (
                (
                    "from importlib import import_module\n"
                    "family = import_module(name='flext_sample._utilities')\n"
                    f"part = getattr(family, '{READER}')"
                ),
                7,
            ),
            (
                (
                    "from importlib import import_module\n"
                    "family = import_module('._utilities', 'flext_sample')\n"
                    f"part = family.{READER}"
                ),
                7,
            ),
            (
                (
                    "from importlib import import_module\n"
                    "from flext_sample._utilities import other\n"
                    f"part = import_module('flext_sample')._utilities.{READER}"
                ),
                7,
            ),
            (
                (
                    "from importlib import import_module\n"
                    f"__all__ = ['{READER}']\n"
                    "def __getattr__(name: str) -> object:\n"
                    "    return getattr(import_module('flext_sample._utilities'), name)"
                ),
                6,
            ),
        ],
        ids=[
            "star-import",
            "star-import-unread",
            "package-attribute",
            "named-package-attribute",
            "imported-package",
            "named-imported-package",
            "relative-imported-package",
            "imported-parent-package",
            "lazy-exports",
        ],
    )
    def test_a_reader_that_no_edit_can_follow_is_refused(
        cls, tmp_path: Path, body: str, line: int
    ) -> None:
        """The refusal names the reader of the moved class and nothing moves."""
        root, package = cls._project(tmp_path)
        (package / "_utilities" / "other.py").write_text(
            '"""Other."""\n', encoding=c.DEFAULT_ENCODING
        )
        cls._consumer(package, body)
        cls._stopped(root, rf"consumer\.py:{line}\b")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_an_authored_initializer_follows_the_move_as_a_consumer(
        cls, tmp_path: Path
    ) -> None:
        """No generator renews an authored initializer outside the family."""
        root, package = cls._project(tmp_path)
        tools = package / "tools" / c.Infra.INIT_PY
        tools.parent.mkdir()
        for statement in (
            "from flext_sample._utilities.docx_reader import *",
            "from .._utilities.docx_reader import *",
            "from .._utilities import *",
            f"from .._utilities import {cls.READER}",
        ):
            tools.write_text(
                f'"""Tools."""\n\n{statement}\n\nREAD = {cls.READER}.docx_read()\n',
                encoding=c.DEFAULT_ENCODING,
            )
            cls._stopped(root, r"tools/__init__\.py:3\b")
        tools.write_text(
            '"""Tools."""\n\n'
            f"from flext_sample._utilities import {cls.READER}\n\n"
            f"READ = {cls.READER}.docx_read()\n",
            encoding=c.DEFAULT_ENCODING,
        )
        probe = "from flext_sample.tools import READ\nprint(READ)\n"
        paths = (str(package.parent),)
        before = u.Tests.run_lazy_init_probe(probe, python_paths=paths)
        tm.ok(u.Infra.publish_codegen_plans(root, cls._plan(root)))
        tm.that(u.Tests.run_lazy_init_probe(probe, python_paths=paths), eq=before)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_an_import_of_the_module_itself_still_follows_the_move(
        cls, tmp_path: Path
    ) -> None:
        """The packages a plain import binds hide no read of the moved class."""
        root, package = cls._project(tmp_path)
        module = "flext_sample._utilities.docx_reader"
        cls._consumer(
            package, f"import {module}\n\nREAD = {module}.{cls.READER}.docx_read()"
        )
        (package / "loader.py").write_text(
            '"""Loader."""\n\nfrom importlib import import_module\n\n'
            f"READ = import_module('{module}').{cls.READER}.docx_read()\n",
            encoding=c.DEFAULT_ENCODING,
        )
        probe = (
            "from flext_sample import consumer, loader\n"
            "print(consumer.READ, loader.READ)\n"
        )
        paths = (str(package.parent),)
        before = u.Tests.run_lazy_init_probe(probe, python_paths=paths)
        tm.ok(u.Infra.publish_codegen_plans(root, cls._plan(root)))
        tm.fail((package / "_utilities" / "docx_reader.py").exists())
        tm.that(u.Tests.run_lazy_init_probe(probe, python_paths=paths), eq=before)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_what_the_move_does_not_change_is_not_refused(cls, tmp_path: Path) -> None:
        """Exports, private names and an authored cycle read the same after it."""
        root, package = cls._project(tmp_path)
        family = package / "_utilities"
        for name in ("docx_reader", "docx_reader_tables"):
            part = family / f"{name}.py"
            part.write_text(
                part.read_text(encoding=c.DEFAULT_ENCODING).replace(
                    "    @staticmethod\n", "    __cache = 'c'\n\n    @staticmethod\n", 1
                ),
                encoding=c.DEFAULT_ENCODING,
            )
        reader = family / "docx_reader.py"
        reader.write_text(
            reader.read_text(encoding=c.DEFAULT_ENCODING).replace(
                "class ", "import flext_sample._utilities.other as other\n\n\nclass ", 1
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        (family / "other.py").write_text(
            '"""Other."""\n\n'
            "import flext_sample._utilities.docx_reader as reader\n\n\n"
            "def read() -> str:\n"
            f"    return reader.{cls.READER}.docx_read()\n",
            encoding=c.DEFAULT_ENCODING,
        )
        cls._consumer(
            package,
            "import flext_sample._utilities.other\n"
            "from flext_sample._utilities import (\n"
            f"    {cls.READER},\n"
            f"    {cls.READER}Tables as Tables,\n)\n\n"
            "FAMILY = 'flext_sample._utilities'\n\n\n"
            f"class All(Tables, {cls.READER}):\n    pass\n\n\n"
            "READ = All.docx_read() + All.docx_tables()\n"
            f"__all__ = ['FAMILY', 'READ', 'All', '{cls.READER}']",
        )
        probe = (
            "from flext_sample._utilities.other import read\n"
            "from flext_sample.consumer import READ\n"
            "print(read(), READ)\n"
        )
        paths = (str(package.parent),)
        before = u.Tests.run_lazy_init_probe(probe, python_paths=paths)
        tm.ok(u.Infra.publish_codegen_plans(root, cls._plan(root)))
        tm.fail(reader.exists())
        tm.that(u.Tests.run_lazy_init_probe(probe, python_paths=paths), eq=before)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("place", "text", "reason"),
        [
            (
                "consumer.py",
                "from flext_sample._utilities import _docx_reader as part\n",
                "consumer.py:1 reads _docx_reader as an object",
            ),
            (
                "_utilities/_docx_reader/table.json",
                "{}",
                "_docx_reader/table.json is no governed Python source",
            ),
        ],
        ids=["package-object", "data-file"],
    )
    def test_a_private_package_that_cannot_move_whole_is_refused(
        cls, tmp_path: Path, place: str, text: str, reason: str
    ) -> None:
        """A package read as an object, or holding data, keeps its module."""
        root, package = cls._project(tmp_path)
        held = package / "_utilities" / "_docx_reader"
        held.mkdir()
        (held / c.Infra.INIT_PY).write_text(
            '"""Reader parts."""\n', encoding=c.DEFAULT_ENCODING
        )
        (held / "page.py").write_text(
            '"""Page."""\n\n'
            f"class {cls.READER}Page:\n"
            "    @staticmethod\n"
            "    def docx_page() -> str:\n"
            "        return 'page'\n\n"
            f"__all__ = ['{cls.READER}Page']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(root), eq=0)
        tm.ok(cls._planned(root))
        (package / place).write_text(text, encoding=c.DEFAULT_ENCODING)
        tm.fail(cls._planned(root), has=reason)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_moved_class_keeps_its_name_in_every_text(cls, tmp_path: Path) -> None:
        """Every text names the class through the package that publishes it now."""
        root, package = cls._project(tmp_path)
        family = "flext_sample._utilities"
        setting = root / "config" / "readers.yaml"
        setting.parent.mkdir(exist_ok=True)
        text = (
            f"entry: {family}:{cls.READER}\n"
            f"read: {family}.{cls.READER}.docx_read\n"
            f"tables: {family}.{cls.READER}Tables\n"
            f"import: from {family} import {cls.READER} as Reader\n"
            f"other: vendor.{family}:{cls.READER}\n"
        )
        setting.write_text(text, encoding=c.DEFAULT_ENCODING)
        cls._consumer(
            package,
            f'ENTRY = "{family}:{cls.READER}"\n'
            f"READ = '{family}.{cls.READER}.docx_read'\n"
            f'IMPORT = "from {family} import {cls.READER}"',
        )
        tm.ok(u.Infra.publish_codegen_plans(root, cls._plan(root)))
        domain = f"{family}._docx"
        tm.that(
            setting.read_text(encoding=c.DEFAULT_ENCODING),
            eq=f"entry: {domain}:{cls.READER}\n"
            f"read: {domain}.{cls.READER}.docx_read\n"
            f"tables: {domain}._reader.{cls.READER}Tables\n"
            f"import: from {domain} import {cls.READER} as Reader\n"
            f"other: vendor.{family}:{cls.READER}\n",
        )
        tm.that(
            u.Tests.run_lazy_init_probe(
                "from flext_sample import consumer\n"
                "from pkgutil import resolve_name\n"
                "scope = {}\n"
                "exec(consumer.IMPORT, scope)\n"
                f"print(scope['{cls.READER}'].docx_read())\n"
                "print(resolve_name(consumer.ENTRY).docx_read())\n"
                "module, name, method = consumer.READ.rsplit('.', 2)\n"
                "print(getattr(resolve_name(f'{module}:{name}'), method)())\n",
                python_paths=(str(package.parent),),
            ),
            eq=["read", "read", "read"],
        )
        tm.that(cls._plan(root), eq=())

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("names", "stated"),
        [
            (f"({READER}, {READER}Tables)", READER),
            (f"(\n    {READER},  # reads (it)\n    {READER}Tables,\n)", READER),
            (f"{READER}, \\\\\n    {READER}Tables", READER),
            (f"(\\n    {READER},  # reads\\n    {READER}Tables,\\n)", READER),
            ("docx_reader", "docx_reader"),
        ],
        ids=[
            "two-new-places",
            "comment-between",
            "continued-line",
            "escaped-lines",
            "renamed-module",
        ],
    )
    def test_a_text_that_no_new_import_answers_is_refused(
        cls, tmp_path: Path, names: str, stated: str
    ) -> None:
        """No single package publishes what the statement names now."""
        root, package = cls._project(tmp_path)
        cls._consumer(
            package,
            f'IMPORT = """\nfrom flext_sample._utilities import {names}\n"""',
        )
        cls._stopped(root, rf"consumer\.py:6 names {stated} ")


__all__: list[str] = ["TestsFlextInfraDomainModuleGuards"]
