"""A prefixed module moves into its private domain behind one MRO facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import (
    FlextInfraApplyRenames,
    FlextInfraCodemodLoopPhaseFacadeComponents,
    FlextInfraRopeWorkspace,
    FlextInfraTestRunner,
    c,
    e,
    m,
    p,
    tm,
    u,
)
from tests.unit.codemod import TestsFlextInfraDomainModulesSupport


class TestsFlextInfraDomainModules(TestsFlextInfraDomainModulesSupport):
    """Prove the ADR-014 domain layout and its published consumers."""

    ROOT = Path("/workspace/src/sample/_utilities")

    @classmethod
    def _paths(cls, *names: str) -> tuple[Path, ...]:
        """Place module names below one synthetic family.

        Returns:
            The absolute module paths, without touching the filesystem.

        """
        return tuple(cls.ROOT / f"{name}.py" for name in names)

    @classmethod
    def _moves(cls, *names: str) -> dict[str, str]:
        """Read the elected layout relative to the synthetic package.

        Returns:
            Each moved module name with its destination.

        """
        return {
            source.relative_to(cls.ROOT).as_posix(): target.relative_to(
                cls.ROOT
            ).as_posix()
            for source, target in u.Infra.domain_module_moves(
                u.Infra.DomainModuleSources(cls._paths(*names))
            ).items()
        }

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("names", "moves"),
        [
            # Siblings sharing a prefix move together and drop the prefix.
            (
                ("docx_reader", "docx_writer", "other"),
                {
                    "docx_reader.py": "_docx/reader.py",
                    "docx_writer.py": "_docx/writer.py",
                },
            ),
            # A facade or a private domain already names the owner of one part.
            (("docx", "docx_reader"), {"docx_reader.py": "_docx/reader.py"}),
            (("_docx/__init__", "docx_reader"), {"docx_reader.py": "_docx/reader.py"}),
            # One underscored name without a sibling domain is not a domain.
            (("rate_limiter", "user"), {}),
            # A part whose own name is a domain reaches its final place at once.
            (
                ("auth_identity", "auth_identity_request"),
                {"auth_identity_request.py": "_auth_identity/request.py"},
            ),
            (
                ("auth", "auth_user", "auth_user_extras"),
                {
                    "auth_user.py": "_auth/user.py",
                    "auth_user_extras.py": "_auth/_user/extras.py",
                },
            ),
            # The directory already states the prefix the module repeats.
            (
                ("_docx/__init__", "_docx/docx_reader"),
                {"_docx/docx_reader.py": "_docx/reader.py"},
            ),
        ],
    )
    def test_each_module_reaches_its_canonical_place_at_once(
        self, names: tuple[str, ...], moves: dict[str, str]
    ) -> None:
        """A prefix shared with a domain becomes that domain's directory."""
        tm.that(self._moves("__init__", *names), eq=moves)

    @classmethod
    def test_collected_tests_keep_the_name_pytest_selects(cls) -> None:
        """Pytest collection names are a contract of the runner."""
        suite = Path("/workspace/tests/unit")
        tm.that(
            u.Infra.domain_module_moves(
                u.Infra.DomainModuleSources(
                    tuple(
                        suite / f"{name}.py"
                        for name in ("__init__", "test_docx_a", "test_docx_b")
                    )
                )
            ),
            eq={},
        )

    @classmethod
    def test_a_domain_without_one_canonical_layout_is_refused(cls) -> None:
        """Numbered parts and occupied destinations never move by halves."""
        numbered = cls._paths("__init__", "case_01", "case_reader")
        occupied = cls._paths(
            "__init__", "_docx/__init__", "_docx/reader", "docx_reader"
        )
        for paths, reason in ((numbered, "numbered"), (occupied, "occupied")):
            sources = u.Infra.DomainModuleSources(paths)
            tm.that(u.Infra.domain_module_moves(sources), eq={})
            refusals = u.Infra.domain_module_refusals(sources)
            tm.that(len(refusals), eq=1)
            tm.that(next(iter(refusals.values())), has=reason)

    @classmethod
    def test_a_domain_outside_the_families_declares_its_own_facade(cls) -> None:
        """Inheritance would merge alternatives of one contract into the first."""
        services = Path("/workspace/src/sample/services")
        names = ("__init__", "hook_install", "hook_status")
        paths = tuple(services / f"{name}.py" for name in names)
        sources = u.Infra.DomainModuleSources(paths)
        tm.that(u.Infra.domain_module_moves(sources), eq={})
        tm.that(
            u.Infra.domain_module_refusals(sources)[services / "hook.py"],
            has="hook.py",
        )
        tm.that(
            u.Infra.domain_module_moves(
                u.Infra.DomainModuleSources((*paths, services / "hook.py"))
            ),
            eq={
                services / f"hook_{part}.py": services / "_hook" / f"{part}.py"
                for part in ("install", "status")
            },
        )

    @classmethod
    def test_a_generated_contract_follows_its_model(cls) -> None:
        """The generator writes a contract at the place of its model."""
        package = Path("/workspace/src/sample")
        contract, model = (
            package / family / "cell_row.py" for family in ("_protocols", "_models")
        )
        models = tuple(
            package / "_models" / f"{name}.py" for name in ("__init__", "cell_column")
        )
        authored = tuple(
            package / "_protocols" / f"{name}.py"
            for name in ("__init__", "cell_service")
        )
        pairs = ((contract, model),)
        moved = u.Infra.domain_module_moves(
            u.Infra.DomainModuleSources(
                (*models, *authored, model, contract), contracts=pairs
            )
        )
        tm.that(moved[model], eq=package / "_models" / "_cell" / "row.py")
        tm.that(moved[contract], eq=package / "_protocols" / "_cell" / "row.py")
        tm.that(
            u.Infra.domain_module_moves(
                u.Infra.DomainModuleSources(
                    (models[0], *authored, model, contract), contracts=pairs
                )
            ),
            eq={},
        )

    @staticmethod
    def test_an_authored_module_yields_to_a_contract() -> None:
        """The contract keeps its place; the authored module is refused."""
        package = Path("/workspace/src/sample")
        model, contract = (
            package / family / "_cell" / "cell_row.py"
            for family in ("_models", "_protocols")
        )
        authored = package / "_protocols" / "cell_row.py"
        sources = u.Infra.DomainModuleSources(
            (
                *(
                    package / family / name
                    for family in ("_models", "_protocols")
                    for name in ("__init__.py", "cell.py", "_cell/__init__.py")
                ),
                model,
                contract,
                authored,
            ),
            contracts=((contract, model),),
        )
        tm.that(
            u.Infra.domain_module_moves(sources),
            eq={
                model: package / "_models" / "_cell" / "row.py",
                contract: package / "_protocols" / "_cell" / "row.py",
            },
        )
        tm.that(
            u.Infra.domain_module_refusals(sources)[package / "_protocols" / "cell.py"],
            has="destination of cell_row.py is occupied",
        )

    @classmethod
    def test_a_private_package_goes_with_its_module(cls) -> None:
        """The parts of a moved module stay behind the module that owns them."""
        tm.that(
            cls._moves(
                "__init__",
                "docx",
                "docx_reader",
                "_docx_reader/__init__",
                "_docx_reader/docx_reader_tables",
            ),
            eq={
                "docx_reader.py": "_docx/reader.py",
                "_docx_reader/__init__.py": "_docx/_reader/__init__.py",
                "_docx_reader/docx_reader_tables.py": "_docx/_reader/tables.py",
            },
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_missing_facade_is_generated_and_keeps_the_public_surface(
        cls, tmp_path: Path
    ) -> None:
        """Parts move, the facade inherits them, and a second plan is empty."""
        root, package = cls._project(tmp_path)
        probe = (
            "from flext_sample import u\n"
            "print(u.docx_read(), u.docx_tables(), u.docx_write())\n"
        )
        before = u.Tests.run_lazy_init_probe(probe, python_paths=(str(package.parent),))
        tm.ok(u.Infra.publish_codegen_plans(root, cls._plan(root)))
        family = package / "_utilities"
        tm.fail((family / "docx_reader.py").exists())
        tm.that(
            (family / "_docx" / "reader.py").read_text(encoding=c.DEFAULT_ENCODING),
            has="FlextSampleUtilitiesDocxReaderTables,",
        )
        tm.ok((family / "_docx" / "_reader" / "tables.py").is_file())
        facade = (family / "docx.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(
            facade,
            has=(
                "        from flext_sample._utilities._docx import"
                " FlextSampleUtilitiesDocxReader\n"
            ),
        )
        tm.that(facade, lacks="\nfrom flext_sample")
        tm.that(
            u.Tests.run_lazy_init_probe(probe, python_paths=(str(package.parent),)),
            eq=before,
        )
        tm.that(cls._plan(root), eq=())

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("old", "new", "bound", "operation"),
        [
            (
                "FlextSampleUtilitiesDocxWriter",
                "FlextSampleUtilitiesDocxWriterText",
                ("_docx.writer",),
                "docx_write",
            ),
            (
                "docx_write",
                "docx_emit",
                (
                    "_docx.writer.FlextSampleUtilitiesDocxWriter",
                    "docx._FlextSampleUtilitiesDocxWriter",
                ),
                "docx_emit",
            ),
        ],
        ids=["class", "operation"],
    )
    def test_a_renamed_part_reaches_its_generated_facade(
        cls,
        tmp_path: Path,
        old: str,
        new: str,
        bound: tuple[str, ...],
        operation: str,
    ) -> None:
        """The generator rewrites the facade inside the rename transaction."""
        root, package = cls._project(tmp_path)
        tm.ok(u.Tests.provision_python_project_environment(root))
        tm.ok(u.Infra.publish_codegen_plans(root, cls._plan(root)))
        driver = root / "renames.csv"
        driver.write_text(f"old,new\n{old},{new}\n", encoding=c.DEFAULT_ENCODING)
        request = m.Infra.ApplyRenamesInput(
            csv=str(driver),
            roots=(str(root),),
            bindings={"": tuple(f"flext_sample._utilities.{name}" for name in bound)},
            rename_definitions=True,
            apply=True,
        )
        tm.ok(FlextInfraApplyRenames.run(request))
        tm.that(
            (package / "_utilities" / "docx.py").read_text(encoding=c.DEFAULT_ENCODING),
            has=new,
        )
        tm.that(
            u.Tests.run_lazy_init_probe(
                f"from flext_sample import u\nprint(u.{operation}())\n",
                python_paths=(str(package.parent),),
            ),
            eq=["write"],
        )
        tm.that(tm.ok(FlextInfraApplyRenames.run(request)).files_changed, eq=0)

    @classmethod
    def _refused(cls, root: Path) -> str:
        """Publish what the callback can settle, then read what it refuses.

        Returns:
            What the owner of each refused domain must correct.

        """
        tm.ok(u.Infra.publish_codegen_plans(root, cls._plan(root)))
        planned = cls._planned(root)
        tm.fail(planned)
        return str(planned.error)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "statement",
        [
            "from flext_sample import _utilities",
            "from . import _utilities",
            "import flext_sample._utilities as _utilities",
        ],
        ids=["absolute", "relative", "aliased"],
    )
    def test_a_module_that_a_move_would_change_is_refused(
        cls, tmp_path: Path, statement: str
    ) -> None:
        """Its own location and a family read as an object keep a domain in place."""
        root, package = cls._project(tmp_path)
        writer = package / "_utilities" / "docx_writer.py"
        text = writer.read_text(encoding=c.DEFAULT_ENCODING)
        writer.write_text(
            text.replace("return 'write'", "return __file__"),
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(cls._refused(root), has="docx_writer.py:6 reads __file__")
        writer.write_text(text, encoding=c.DEFAULT_ENCODING)
        held = writer.with_name("_docx_writer")
        held.mkdir()
        (held / c.Infra.INIT_PY).write_text(
            '"""Writer parts."""\n', encoding=c.DEFAULT_ENCODING
        )
        place = held / "place.py"
        place.write_text("PLACE = __file__\n", encoding=c.DEFAULT_ENCODING)
        tm.that(cls._refused(root), has="place.py:1 reads __file__")
        place.write_text('PLACE = "here"\n', encoding=c.DEFAULT_ENCODING)
        reader = package / "report.py"
        reader.write_text(
            '"""Report."""\n\n'
            f"{statement}\n\n\n"
            "class FlextSampleReport:\n"
            '    """Report."""\n\n'
            "    @staticmethod\n"
            "    def read() -> str:\n"
            '        """Read.\n\n        Returns:\n            Text.\n\n        """\n'
            "        return _utilities.FlextSampleUtilitiesDocxReader.docx_read()\n\n\n"
            '__all__ = ["FlextSampleReport"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(cls._refused(root), has="report.py:3 reads _utilities as an object")
        tm.ok((package / "_utilities" / "docx_reader.py").is_file())

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_moved_module_keeps_its_name_in_every_text(cls, tmp_path: Path) -> None:
        """A setting, a guide and a docstring name the module at its new place."""
        root, package = cls._project(tmp_path)
        guide = root / "docs" / "readers.md"
        guide.parent.mkdir(exist_ok=True)
        guide.write_text(
            "See `src/flext_sample/_utilities/docx_reader.py`.\n",
            encoding=c.DEFAULT_ENCODING,
        )
        archive = root / "docs" / "readers.bin"
        archive.write_bytes(b"\0src/flext_sample/_utilities/docx_reader.py")
        setting = root / "config" / "readers.yaml"
        setting.parent.mkdir(exist_ok=True)
        setting.write_text(
            "module: flext_sample._utilities.docx_reader\n"
            "source: src/flext_sample/_utilities/docx_reader_tables.py\n"
            "other: vendor/src/flext_sample/_utilities/docx_reader.py\n",
            encoding=c.DEFAULT_ENCODING,
        )
        facade = package / "utilities.py"
        facade.write_text(
            facade.read_text(encoding=c.DEFAULT_ENCODING).replace(
                '"""Utilities."""',
                '"""Compose flext_sample._utilities.docx_writer and its siblings."""',
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        tm.ok(u.Infra.publish_codegen_plans(root, cls._plan(root)))
        tm.that(
            setting.read_text(encoding=c.DEFAULT_ENCODING),
            eq="module: flext_sample._utilities._docx.reader\n"
            "source: src/flext_sample/_utilities/_docx/_reader/tables.py\n"
            "other: vendor/src/flext_sample/_utilities/docx_reader.py\n",
        )
        tm.that(
            guide.read_text(encoding=c.DEFAULT_ENCODING),
            eq="See `src/flext_sample/_utilities/_docx/reader.py`.\n",
        )
        tm.that(
            archive.read_bytes(),
            eq=b"\0src/flext_sample/_utilities/docx_reader.py",
        )
        tm.that(
            facade.read_text(encoding=c.DEFAULT_ENCODING),
            has="Compose flext_sample._utilities._docx.writer and",
        )

    @staticmethod
    def _facade_plans(root: Path) -> tuple[p.Infra.CodegenFilePlan, ...]:
        """Run the facade-component phase over the current sources.

        Returns:
            The planned effects that change a file.

        """
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            planned = FlextInfraCodemodLoopPhaseFacadeComponents().plan(
                root,
                workspace,
                sources={
                    path: source.text
                    for path, source in u.Infra.workspace_sources(
                        workspace.snapshot
                    ).items()
                },
            )
        return tuple(
            plan
            for plan in tm.ok(planned)
            if plan.desired_content != plan.before.content
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_part_gives_its_name_to_the_facade(self, tmp_path: Path) -> None:
        """The facade takes the name; the part states its own responsibility."""
        root, family = self._family(
            tmp_path,
            ("channel_models", "ChannelModels", ""),
            ("channel_protocols", "Channel", ""),
            ("runtime", "Runtime", "Channel"),
        )
        names = ("channel_models", "channel_protocols", "runtime")

        tm.ok(u.Infra.publish_codegen_plans(root, tm.ok(self._planned(root))))

        part = (family / "_channel" / "protocols.py").read_text(
            encoding=c.DEFAULT_ENCODING
        )
        tm.that(part, has=f"class {self.PREFIX}ChannelProtocols:")
        tm.that(part, has=f'"{self.PREFIX}ChannelProtocols"')
        facade = (family / "channel.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(facade, has=f"class {self.PREFIX}Channel(")
        reader = (family / "runtime.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(
            reader, has=f"from flext_sample._utilities import {self.PREFIX}Channel\n"
        )
        tm.that(reader, has=f"class {self.PREFIX}Runtime({self.PREFIX}Channel):")
        tm.that(self._operations(family, *names), eq=names)
        tm.that(tm.ok(self._planned(root)), eq=())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_domain_inside_the_family_base_gets_its_own_facade(
        self, tmp_path: Path
    ) -> None:
        """The facade that composes the outer domain never owns the inner one."""
        root, family = self._family(tmp_path, ("base", "Base", ""))
        names = ("atomic_paths", "atomic_tree", "command")
        parts = tuple(
            f"{self.PREFIX}Base{name.title().replace('_', '')}" for name in names
        )
        private = family / "_base"
        private.mkdir()
        (private / c.Infra.INIT_PY).write_text(
            '"""Base parts."""\n', encoding=c.DEFAULT_ENCODING
        )
        for name, part in zip(names, parts, strict=True):
            (private / f"{name}.py").write_text(
                f'"""Own {name}."""\n\n\nclass {part}:\n    @staticmethod\n'
                f"    def {name}() -> str:\n        return '{name}'\n\n\n"
                f"__all__ = ['{part}']\n",
                encoding=c.DEFAULT_ENCODING,
            )
        (family / "base.py").write_text(
            '"""Base."""\n\n'
            "from __future__ import annotations\n\n"
            f"from flext_sample._utilities._base import {', '.join(parts)}\n\n\n"
            f"class {self.PREFIX}Base({', '.join(parts)}):\n"
            '    """Base."""\n\n\n'
            f"__all__ = ['{self.PREFIX}Base']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(root), eq=0)

        tm.ok(u.Infra.publish_codegen_plans(root, tm.ok(self._planned(root))))

        inner = (family / "_base" / "atomic.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(inner, has=f"class {self.PREFIX}BaseAtomic(")
        outer = (family / "base.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(outer, has=f"import {self.PREFIX}BaseAtomic\n")
        tm.that(outer, lacks=f"import {self.PREFIX}BaseAtomicPaths")
        tm.that(self._operations(family, *names), eq=names)
        tm.that(tm.ok(self._planned(root)), eq=())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_the_facade_phase_settles_a_nested_domain_in_one_pass(
        self, tmp_path: Path
    ) -> None:
        """The outer facade keeps its place while the inner domain gains its own."""
        root, family = self._family(tmp_path, ("services", "Services", ""))
        outer = family / "_services"
        inner = outer / "_base"
        inner.mkdir(parents=True)
        modules = {
            inner / "process_handle.py": "ServicesBaseProcessHandle",
            inner / "process_tree.py": "ServicesBaseProcessTree",
            outer / "command.py": "ServicesCommand",
        }
        for folder in (outer, inner):
            (folder / c.Infra.INIT_PY).write_text(
                '"""Owned parts."""\n', encoding=c.DEFAULT_ENCODING
            )
        for path, part in modules.items():
            path.write_text(
                f'"""Own {path.stem}."""\n\n\nclass {self.PREFIX}{part}:\n'
                "    @staticmethod\n"
                f"    def {path.stem}() -> str:\n        return '{path.stem}'\n\n\n"
                f"__all__ = ['{self.PREFIX}{part}']\n",
                encoding=c.DEFAULT_ENCODING,
            )
        parts = tuple(f"{self.PREFIX}{part}" for part in modules.values())
        (family / "services.py").write_text(
            '"""Services."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_sample._utilities._services import "
            f"{parts[2]}\n"
            "from flext_sample._utilities._services._base import "
            f"{', '.join(parts[:2])}\n\n\n"
            f"class {self.PREFIX}Services({', '.join(parts)}):\n"
            '    """Services."""\n\n\n'
            f"__all__ = ['{self.PREFIX}Services']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(root), eq=0)

        tm.ok(u.Infra.publish_codegen_plans(root, self._facade_plans(root)))

        owner = (outer / "base.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(owner, has=f"class {self.PREFIX}ServicesBase(")
        names = tuple(path.stem for path in modules)
        tm.that(self._operations(family, *names), eq=names)
        tm.that(self._facade_plans(root), eq=())

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "extra", [(), (("sheet_style_names", "SheetStyleNames"),)]
    )
    def test_a_generated_facade_keeps_the_order_an_heir_wrote(
        self, tmp_path: Path, extra: tuple[tuple[str, str], ...]
    ) -> None:
        """An heir of some or of all parts composes beside their new facade."""
        names = (
            "sheet_style_fills",
            "sheet_style_marks",
            "sheet_styles",
            *(name for name, _part in extra),
        )
        parts = (
            "SheetStyleFills",
            "SheetStyleMarks",
            "SheetStyles",
            *(part for _name, part in extra),
        )
        root, family = self._family(
            tmp_path,
            *((name, part, "") for name, part in zip(names, parts, strict=True)),
        )
        heir = family / "sheet_styles.py"
        heir.write_text(
            heir.read_text(encoding=c.DEFAULT_ENCODING).replace(
                f"class {self.PREFIX}SheetStyles:",
                "from flext_sample._utilities import (\n"
                f"    {self.PREFIX}SheetStyleFills,\n"
                f"    {self.PREFIX}SheetStyleMarks,\n)\n\n\n"
                f"class {self.PREFIX}SheetStyles(\n"
                f"    {self.PREFIX}SheetStyleMarks,\n"
                f"    {self.PREFIX}SheetStyleFills,\n):",
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        facade = family.parent / "utilities.py"
        source = facade.read_text(encoding=c.DEFAULT_ENCODING)
        for part in parts[:2]:
            source = source.replace(f"    {self.PREFIX}{part},\n", "")
        facade.write_text(source, encoding=c.DEFAULT_ENCODING)
        tm.that(u.Tests.run_lazy_init(root), eq=0)

        tm.ok(u.Infra.publish_codegen_plans(root, tm.ok(self._planned(root))))

        tm.that((family / "_sheet" / "style.py").is_file(), eq=True)
        tm.that(self._operations(family, *names), eq=names)
        tm.that(tm.ok(self._planned(root)), eq=())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_module_with_its_own_operations_owns_its_nested_domain(
        self, tmp_path: Path
    ) -> None:
        """A module that has both a body and parts stays the owner of its parts."""
        names = (
            "atomic_file",
            "atomic_file_mode",
            "atomic_file_path",
            "atomic_tree_query",
            "atomic_tree_state",
        )
        root, family = self._family(
            tmp_path,
            *((name, name.title().replace("_", ""), "") for name in names),
        )

        tm.ok(u.Infra.publish_codegen_plans(root, tm.ok(self._planned(root))))

        owner = (family / "_atomic" / "file.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(owner, has="def atomic_file() -> str:")
        tm.that((family / "_atomic" / "_file" / "mode.py").is_file(), eq=True)
        tm.that((family / "atomic.py").is_file(), eq=True)
        tm.that(self._operations(family, *names), eq=names)
        tm.that(tm.ok(self._planned(root)), eq=())

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("read", [True, False])
    def test_a_facade_never_becomes_the_facade_of_a_domain_it_reads(
        self, tmp_path: Path, *, read: bool
    ) -> None:
        """The only heir of a domain keeps its own file when it owns another one.

        The parts of a constants domain are inherited, so the layout publishes and
        each facade stays the owner of its own domain.
        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        prefix = "FlextSampleConstants"
        family = package / "_constants"
        family.mkdir()
        parts = {
            "job_start": ("JobStart", ()),
            "job_state": ("JobState", ()),
            "proc": ("Proc", ("ProcGroup",) if read else ()),
            "proc_group": ("ProcGroup", ("JobStart", "JobState")),
            "proc_monitor": ("ProcMonitor", ()),
        }
        composed = (
            ("Proc", "ProcMonitor") if read else ("Proc", "ProcGroup", "ProcMonitor")
        )

        def bases(names: tuple[str, ...]) -> tuple[str, str]:
            listed = ", ".join(f"{prefix}{name}" for name in names)
            return (
                f"from flext_sample._constants import {listed}\n" if names else "",
                f"({listed})" if names else "",
            )

        imported, inherited = bases(composed)
        (package / "constants.py").write_text(
            f'"""Constants."""\n\n{imported}\n\nclass {prefix}{inherited}:\n'
            f'    """Constants facade."""\n\n\nc = {prefix}\n\n'
            f"__all__ = ['{prefix}', 'c']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (family / c.Infra.INIT_PY).write_text(
            '"""Constants family."""\n', encoding=c.DEFAULT_ENCODING
        )
        for module, (name, needs) in parts.items():
            imported, inherited = bases(needs)
            (family / f"{module}.py").write_text(
                f'"""Own {module}."""\n\nfrom typing import ClassVar\n\n{imported}\n\n'
                f"class {prefix}{name}{inherited}:\n"
                f'    """Own {module}."""\n\n'
                f"    {module.upper()}: ClassVar[str] = '{module}'\n\n\n"
                f"__all__ = ['{prefix}{name}']\n",
                encoding=c.DEFAULT_ENCODING,
            )
        tm.that(u.Tests.run_lazy_init(root), eq=0)

        tm.ok(u.Infra.publish_codegen_plans(root, tm.ok(self._planned(root))))

        for facade, owner in (("proc", True), ("job", False)):
            source = (family / f"{facade}.py").read_text(encoding=c.DEFAULT_ENCODING)
            tm.that(f"class {prefix}Proc" in source, eq=owner)
            tm.that(f"class {prefix}Job" in source, eq=not owner)
        tm.that(
            tuple(
                u.Tests.run_lazy_init_probe(
                    "from flext_sample import c\n"
                    + "".join(f"print(c.{name.upper()})\n" for name in parts),
                    python_paths=(str(package.parent),),
                )
            ),
            eq=tuple(parts),
        )
        tm.that(tm.ok(self._planned(root)), eq=())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_reader_of_one_part_adopts_the_facade(self, tmp_path: Path) -> None:
        """No module outside the domain keeps an import of its parts."""
        root, family = self._family(
            tmp_path,
            ("docx_reader", "DocxReader", ""),
            ("docx_writer", "DocxWriter", ""),
            ("report", "Report", "DocxReader"),
        )
        names = ("docx_reader", "docx_writer", "report")

        tm.ok(u.Infra.publish_codegen_plans(root, tm.ok(self._planned(root))))

        reader = (family / "report.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(reader, has=f"from flext_sample._utilities import {self.PREFIX}Docx\n")
        tm.that(reader, lacks="DocxReader")
        tm.that(self._operations(family, *names), eq=names)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_an_heir_of_one_alternative_keeps_its_part(self, tmp_path: Path) -> None:
        """A part that another one overrides answers differently from its facade."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        prefix = "FlextSampleConstants"
        family = package / "_constants"
        family.mkdir()
        sources = {
            family / c.Infra.INIT_PY: '"""Constants family."""\n',
            package / "constants.py": (
                '"""Constants."""\n\nfrom flext_sample._constants import (\n'
                f"    {prefix}CodecText,\n    {prefix}CodecYaml,\n)\n\n\n"
                f"class {prefix}({prefix}CodecText, {prefix}CodecYaml):\n"
                '    """Constants facade."""\n\n\n'
                f"c = {prefix}\n\n__all__ = ['{prefix}', 'c']\n"
            ),
            package / "profile.py": (
                '"""Profile."""\n\n'
                f"from flext_sample._constants import {prefix}CodecJson\n\n\n"
                f"class FlextSampleProfile({prefix}CodecJson):\n"
                '    """Profile."""\n\n\n'
                "__all__ = ['FlextSampleProfile']\n"
            ),
        } | {
            family / f"codec_{part}.py": (
                f'"""Own {part}."""\n\nfrom typing import ClassVar\n{base}\n\n'
                f"class {prefix}Codec{part.title()}{heir}:\n"
                f'    """Own {part}."""\n\n'
                f"    {member}: ClassVar[str] = '{part}'\n\n\n"
                f"__all__ = ['{prefix}Codec{part.title()}']\n"
            )
            for part, member, base, heir in (
                ("text", "TEXT_NAME", "", ""),
                ("json", "CODEC_NAME", "", ""),
                (
                    "yaml",
                    "CODEC_NAME",
                    f"\nfrom flext_sample._constants import {prefix}CodecJson\n",
                    f"({prefix}CodecJson)",
                ),
            )
        }
        for path, source in sources.items():
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        tm.that(u.Tests.run_lazy_init(root), eq=0)

        tm.ok(u.Infra.publish_codegen_plans(root, tm.ok(self._planned(root))))

        tm.that((family / "_codec" / "yaml.py").is_file(), eq=True)
        tm.that(
            u.Tests.run_lazy_init_probe(
                "from flext_sample.profile import FlextSampleProfile\n"
                "print(FlextSampleProfile.CODEC_NAME)\n",
                python_paths=(str(package.parent),),
            ),
            eq=["json"],
        )
        refused = self._planned(root)
        tm.fail(refused)
        tm.that(str(refused.error), has="overrides its CODEC_NAME")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_two_domains_that_need_each_other_are_refused_whole(
        self, tmp_path: Path
    ) -> None:
        """Both sites are named before any module moves."""
        root, family = self._family(
            tmp_path,
            ("alpha_base", "AlphaBase", ""),
            ("alpha_top", "AlphaTop", "AlphaBase"),
            ("beta_base", "BetaBase", ""),
            ("beta_top", "BetaTop", "BetaBase"),
        )
        for reader, first, second in (
            ("alpha_top", "AlphaBase", "BetaBase"),
            ("beta_top", "BetaBase", "AlphaBase"),
        ):
            self._also_inherits(family / f"{reader}.py", first, second)
        tm.that(u.Tests.run_lazy_init(root), eq=0)

        with FlextInfraTestRunner.nodes.raises(
            e.OperationError, match="would import each other"
        ) as refused:
            self._planned(root)

        for site in ("alpha.py", "beta.py"):
            tm.that(str(refused.value), has=f"_utilities/{site}")
        names = ("alpha_base", "alpha_top", "beta_base", "beta_top")
        tm.that(sorted(path.stem for path in family.glob("*_*.py")), has=list(names))
        tm.that(self._operations(family, *names), eq=names)


__all__: list[str] = ["TestsFlextInfraDomainModules"]
