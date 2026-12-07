"""Removing a family provider from a consumer re-derives its generated facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING

from flext_infra.workspace import FlextInfraRopeWorkspace
from tests import c, p, t, tm, u

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path


class TestsFlextInfraFacadeProviderRemovalModels:
    """A generated facade never keeps a provider the family no longer declares."""

    @staticmethod
    @c.Tests.MARK.parametrize(
        "stale_models_checkout",
        ["FlextSampleModelsMediaSource, FlextSampleModelsKept", "FlextSampleModelsKept"],
        indirect=True,
    )
    def test_removed_part_module_retires_its_stale_base(
        stale_models_checkout: tuple[p.Infra.RopeProject, Path, Path],
    ) -> None:
        """The previous projection names a deleted provider; the new one drops it.

        Premise: a consumer deleted ``_models/media_source.py`` (zero-residue
        cutover). The generated lazy initializer and the generated facade still
        name ``FlextSampleModelsMediaSource`` from the previous run; regeneration
        must derive the facade from the providers that exist, not resolve the
        stale base of its own previous projection — including through a class
        nested inside the stale holder, through an attribute base reached via
        the stale provider (``Provider.Nested``, the algar-oud-mig 333k shape),
        and in the header of the owner class that holds the elected namespace.
        """
        project, directory, facade = stale_models_checkout
        rendered = tm.ok(
            u.Infra.facade_component_source(
                project, facade, directory, family=c.Infra.FacadeFamily.M
            )
        )
        ast.parse(rendered)
        tm.that(rendered, has="FlextSampleModelsKept")
        tm.that(rendered, lacks="FlextSampleModelsMediaSource")


@u.Tests.fixture
def stale_models_checkout(
    tmp_path: Path,
    request: t.Tests.FixtureRequest,
) -> Generator[tuple[p.Infra.RopeProject, Path, Path]]:
    """Prepare the previous generated facade and the provider that survives.

    ``request.param`` is the owner class base list: with the stale base the
    owner itself defers; with only the surviving base (the shape measured in
    algar-oud-mig 333k) the owner resolves and only the nested holder is stale.

    Yields:
        The open native project, family directory and facade source.

    """
    root, package = u.Tests.create_lazy_init_workspace(
        tmp_path,
        project_name="flext-sample",
        package_name="flext_sample",
    )
    family = u.Infra.facade_family_declared_by(c.Infra.MODELS_PY)
    directory = package / family.directory
    directory.mkdir(parents=True, exist_ok=True)
    (package / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
    (directory / "kept.py").write_text(
        '"""Provider that stays."""\n\n'
        "class FlextSampleModelsKept:\n"
        "    KEPT = 'kept'\n\n"
        "    class FlextSample:\n"
        "        pass\n\n"
        "__all__ = ['FlextSampleModelsKept']\n",
        encoding=c.DEFAULT_ENCODING,
    )
    (directory / c.Infra.INIT_PY).write_text(
        f"{c.Infra.AUTOGEN_HEADER}\n"
        '"""Previous lazy projection."""\n\n'
        "from __future__ import annotations\n\n"
        "from types import MappingProxyType\n"
        "from typing import TYPE_CHECKING\n\n"
        "from flext_core.lazy import install_lazy_exports\n\n"
        "if TYPE_CHECKING:\n"
        "    from flext_sample._models.media_source import FlextSampleModelsMediaSource\n"
        "    from flext_sample._models.kept import FlextSampleModelsKept\n\n"
        "__all__: tuple[str, ...] = (\n"
        "    'FlextSampleModelsMediaSource',\n"
        "    'FlextSampleModelsKept',\n"
        ")\n\n"
        "install_lazy_exports(\n"
        "    __name__,\n"
        "    globals(),\n"
        "    MappingProxyType({\n"
        "        'FlextSampleModelsMediaSource': '.media_source',\n"
        "        'FlextSampleModelsKept': '.kept',\n"
        "    }),\n"
        "    public_exports=__all__,\n"
        ")\n",
        encoding=c.DEFAULT_ENCODING,
    )
    facade = package / c.Infra.MODELS_PY
    facade.write_text(
        f"{c.Infra.AUTOGEN_HEADER}\n"
        '"""Previous facade projection."""\n\n'
        "from __future__ import annotations\n\n"
        "from flext_sample._models import (\n"
        "    FlextSampleModelsMediaSource,\n"
        "    FlextSampleModelsKept,\n"
        ")\n\n\n"
        f"class FlextSampleModels({request.param}):\n"
        "    class FlextSample(FlextSampleModelsMediaSource, FlextSampleModelsKept):\n"
        "        class Inner(FlextSampleModelsKept):\n"
        "            pass\n\n"
        "    class Attr(\n"
        "        FlextSampleModelsMediaSource.FlextSample,\n"
        "        FlextSampleModelsKept.FlextSample,\n"
        "    ):\n"
        "        pass\n\n\n"
        "m = FlextSampleModels\n"
        "__all__ = ['FlextSampleModels', 'm']\n",
        encoding=c.DEFAULT_ENCODING,
    )
    with FlextInfraRopeWorkspace.open_workspace(root) as rope:
        yield rope.rope_project, directory, facade
