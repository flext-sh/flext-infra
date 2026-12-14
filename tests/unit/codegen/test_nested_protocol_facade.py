"""Native owner identity for protocol facades in nested packages.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import infra
from tests import c, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsNestedProtocolFacade:
    """Exercise qualified imports and rendering convergence through public utilities."""

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("package_name", "inherited", "nested_owner"),
        (
            ("contracts", False, False),
            ("contracts", True, True),
            ("flext_sample", False, True),
            ("flext_sample", True, True),
        ),
    )
    def test_nested_package_protocol_owners_keep_native_identity(
        self,
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
        package_name: str,
        *,
        inherited: bool,
        nested_owner: bool,
    ) -> None:
        """A nested package never binds an unrelated top-level namesake."""
        root, source_package = u.Tests.create_lazy_init_workspace(tmp_path)
        package = source_package / package_name
        qualified = f"{source_package.name}.{package.name}"
        self._write(source_package / "__init__.py", "")
        self._write(package / "__init__.py", "")
        self._write(package / "_protocols" / "__init__.py", "")
        owner = (
            "from typing import Protocol, runtime_checkable\n"
            "class PayloadOwner:\n"
            "    @runtime_checkable\n"
            "    class Payload(Protocol):\n        value: str\n"
            "__all__ = ['PayloadOwner']\n"
        )
        self._write(package / "_protocols" / "payload.py", owner)
        self._write(source_package.parent / package.name / "__init__.py", "")
        self._write(
            source_package.parent / package.name / "_protocols" / "__init__.py", ""
        )
        self._write(
            source_package.parent / package.name / "_protocols" / "payload.py", owner
        )
        facade = package / "protocols.py"
        self._write(
            facade,
            f"from {qualified}._protocols.payload import PayloadOwner\n"
            "class PublicProtocols:\n"
            + (
                "    class Sample(PayloadOwner):\n"
                if inherited
                else "    class Sample:\n"
            )
            + "        Payload: type[PayloadOwner.Payload] = PayloadOwner.Payload\n"
            "p = PublicProtocols\n__all__ = ['PublicProtocols', 'p']\n",
        )
        for mode in (
            c.Infra.CodegenConformMode.APPLY,
            c.Infra.CodegenConformMode.CHECK,
        ):
            result = tm.ok(
                infra.codegen_conform(
                    u.Tests.conform_request(
                        root,
                        what=c.Infra.CodegenConformSurface.FACADES,
                        mode=mode,
                        module=f"{qualified}.protocols",
                    )
                )
            )
            if mode == c.Infra.CodegenConformMode.CHECK:
                tm.that(result.written_files, eq=())
        native_consumer(
            f"sys.path.insert(0, {str(source_package.parent)!r})\n"
            f"from {qualified}.protocols import p\n"
            f"from {qualified}._protocols import PayloadOwner as published_owner\n"
            f"from {qualified}._protocols.payload import PayloadOwner\n"
            "assert published_owner is PayloadOwner\n"
            "assert p.Sample.Payload is PayloadOwner.Payload\n"
            f"assert (PayloadOwner in p.Sample.__mro__) is {nested_owner!r}\n"
            f"assert (PayloadOwner in p.__mro__) is {not nested_owner!r}\n",
            cwd=root,
        )

    @staticmethod
    def _write(path: Path, source: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
