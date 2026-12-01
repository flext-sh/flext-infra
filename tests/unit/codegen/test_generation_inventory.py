"""Exercise authenticated declaration inputs, module election and overlays."""

from __future__ import annotations

import ast
from pathlib import Path

from flext_infra._utilities.generation_inventory import FlextInfraUtilitiesGenerationInventory
from tests import c, infra, m, tm, u


class TestsFlextInfraGenerationInventory:
    """Validate candidate source bytes through the same boundary generation uses."""

    @staticmethod
    def test_effective_modules_retain_their_original_witnesses(tmp_path: Path) -> None:
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        gone = package / "gone.py"
        gone.write_bytes(b"class Old: pass\n")
        created = package / "nested" / "new.py"
        absent = tm.ok(u.Cli.atomic_read_binary_file_state(created, required=False))
        original = tm.ok(u.Cli.atomic_read_binary_file_state(gone, required=True))
        plans = (
            m.Infra.CodegenFilePlan(project=root, path=gone, before=original, desired_content=None, desired_mode=None),
            m.Infra.CodegenFilePlan(project=root, path=created, before=absent, desired_content=b"class New: pass\n", desired_mode=original.mode),
        )
        inventory = tm.ok(FlextInfraUtilitiesGenerationInventory.generation_inventory(root, declared_files=plans))
        parsed = inventory.sources[created]
        tm.that(parsed.module_name, eq=f"{package.name}.nested.new")
        tm.that(ast.unparse(parsed.tree.body[0]), eq="class New:\n    pass")
        tm.that(inventory.source_state(created, required=False), eq=absent)
        tm.that(inventory.source_state(gone), eq=original)
        tm.that(inventory.source_query(gone, "isfile"), eq=False)
        tm.that(inventory.source_children(created.parent), eq=(created,))
        tm.that(inventory.module_source(parsed.module_name, member=root) is parsed, eq=True)

    @staticmethod
    def test_authored_stubs_and_generated_stub_observations(tmp_path: Path) -> None:
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        authored = package / "contract.pyi"
        authored.write_bytes(b"class Contract: ...\n")
        generated = package / c.Infra.INIT_PYI
        generated.write_text(c.Infra.AUTOGEN_MARKER + "\ninvalid syntax!", encoding=c.DEFAULT_ENCODING)
        inventory = tm.ok(FlextInfraUtilitiesGenerationInventory.generation_inventory(root))
        tm.that(inventory.sources[authored].tree.body[0].__class__, eq=ast.ClassDef)
        tm.that(generated in inventory.sources, eq=False)
        tm.that(inventory.source_state(generated).content, eq=generated.read_bytes())

    @staticmethod
    def test_stub_only_and_paired_runtime_modules_follow_native_election(tmp_path: Path) -> None:
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        stub = package / "contract.pyi"
        paired = package / "paired.py"
        stub.write_bytes(b"class StubOnly: ...\n")
        paired.with_suffix(".pyi").write_bytes(b"class TypeOnly: ...\n")
        paired.write_bytes(b"class Implementation: pass\n")
        inventory = tm.ok(FlextInfraUtilitiesGenerationInventory.generation_inventory(root, supplier_roots=()))
        with infra.rope_workspace(root) as workspace:
            for name, expected in (("contract", None), ("paired", paired)):
                identifier = f"{package.name}.{name}"
                native = workspace.rope_project.find_module(identifier)
                generated = inventory.module_source(identifier, member=root)
                tm.that(Path(native.real_path) if native else None, eq=expected)
                tm.that(generated.path if generated else None, eq=expected)

    @staticmethod
    def test_invalid_python_preserves_the_parse_error(tmp_path: Path) -> None:
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        broken = package / "broken.py"
        broken.write_bytes(b"def broken(:\n")
        result = FlextInfraUtilitiesGenerationInventory.generation_inventory(root)
        tm.fail(result, has=f"generation source cannot be parsed: {broken}")
        error = result.exception
        assert isinstance(error, SyntaxError)
        tm.that(error.filename, eq=str(broken))
        tm.that(error.lineno, eq=1)

    @staticmethod
    def test_supplier_election_uses_native_package_precedence(tmp_path: Path) -> None:
        root, _ = u.Tests.create_lazy_init_workspace(tmp_path)
        first, second = tmp_path / "earlier", tmp_path / "later"
        for folder in (first, second):
            (folder / "supplied").mkdir(parents=True)
        (first / "supplied" / "shadow.py").write_bytes(b"value = 1\n")
        (second / "supplied" / "__init__.py").write_bytes(b"")
        module = second / "supplied" / "owner.py"
        module.write_bytes(b"class Supplier: pass\n")
        inventory = tm.ok(FlextInfraUtilitiesGenerationInventory.generation_inventory(root, supplier_roots=(first, second)))
        source = inventory.module_source("supplied.owner", member=root)
        assert source is not None
        tm.that(source.path, eq=module)
        tm.that(inventory.module_source("supplied.shadow", member=root), eq=None)
        module.write_bytes(b"class Changed: pass\n")
        tm.that(inventory.source_text(module), eq=source.text)
        tm.that(inventory.module_source("supplied.owner", member=root) is source, eq=True)
        tm.that(inventory.source_state(module).content, eq=b"class Supplier: pass\n")
