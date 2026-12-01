"""Prove projection identity against the supplier and member actually selected."""

from __future__ import annotations

from pathlib import Path

from flext_infra._utilities.generation_declarations import FlextInfraGenerationDeclarations
from flext_infra._utilities.generation_inventory import FlextInfraUtilitiesGenerationInventory
from tests import tm, u


class TestsFlextInfraGenerationDeclarations:
    """Follow published suppliers, renamed bases and nested domains in source order."""

    @staticmethod
    def test_lazy_supplier_aliases_and_c3(tmp_path: Path) -> None:
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        supplier = tmp_path / "installed"
        provider = supplier / "supplied"
        provider.mkdir(parents=True)
        (provider / "owners.py").write_text(
            "class Base:\n    class Domain: pass\n    Aliased = Domain\n    Masked = Domain\n"
            "class Left(Base):\n    Masked = 1\nclass Right(Base): pass\n"
        )
        (provider / "__init__.py").write_text(
            "from flext_core.lazy import install_lazy_exports\n"
            "install_lazy_exports(__name__, globals(), "
            "{'First': ('.owners', 'Left'), 'Right': '.owners'})\n"
        )
        source_path = package / "facade.py"
        source_path.write_text(
            "from supplied import First as L, Right\nclass Owner(L, Right): pass\n"
            "class Nested(Owner.Domain): pass\n"
        )
        inventory = tm.ok(FlextInfraUtilitiesGenerationInventory.generation_inventory(
            root, supplier_roots=(supplier,)
        ))
        module = inventory.sources[source_path].module_name
        resolver = FlextInfraGenerationDeclarations(inventory, root)
        tm.that(resolver.class_ancestors(f"{module}.Owner"), eq=(
            f"{module}.Owner", "supplied.owners.Left", "supplied.owners.Right",
            "supplied.owners.Base", "builtins.object",
        ))
        tm.that(resolver.class_members(f"{module}.Owner"), eq={
            "Domain": "supplied.owners.Base.Domain", "Aliased": "supplied.owners.Base.Domain"
        })
        nested = resolver.class_declaration(f"{module}.Nested")[1]
        tm.that(resolver.resolve_reference(module, nested.bases[0]), eq="supplied.owners.Base.Domain")

    @staticmethod
    def test_unavailable_base_fails_at_ancestry_boundary(tmp_path: Path) -> None:
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "facade.py"
        path.write_text("from missing import Unknown\nclass Owner(Unknown): pass\n")
        inventory = tm.ok(FlextInfraUtilitiesGenerationInventory.generation_inventory(root))
        source = inventory.sources[path]
        resolver = FlextInfraGenerationDeclarations(inventory, root)
        with u.Tests.raises(ValueError, match="missing.Unknown"):
            resolver.class_ancestors(f"{source.module_name}.Owner")
