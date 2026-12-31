"""Removing a family provider from a consumer re-derives its generated facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING

from tests import FlextInfraRopeWorkspace, FlextInfraTestRunner, c, p, tm, u

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path


class TestsFlextInfraFacadeProviderRemoval:
    """A generated facade never keeps a provider the family no longer declares."""

    @staticmethod
    # Why (suite budget): the call regenerates a facade from a real Rope
    # project; a loaded host measured 1.57 s against the 2 s ordinary budget.
    @FlextInfraTestRunner.nodes.mark.slow
    def test_removed_provider_leaves_the_regenerated_facade(
        stale_facade_checkout: tuple[p.Infra.RopeProject, Path, Path],
    ) -> None:
        """The previous projection names a deleted provider; the new one drops it.

        Premise: a consumer deleted ``_utilities/gone.py`` (zero-residue
        cutover). The generated lazy initializer and the generated facade still
        name ``FlextSampleUtilitiesGone`` from the previous run; regeneration
        must derive the facade from the providers that exist, not resolve the
        stale base of its own previous projection — including through a class
        nested inside the stale holder, in the header of the owner class that
        holds the elected namespace, and in the published names. A function,
        a constant, an alias namespace and a class of a nested family package
        that the family still declares stay published, although the stale barrel
        does not bind them, and so does an imported name that a family module
        lists in ``__all__``. A class that moved out of the family leaves, even
        when a nested module imports it from its new place.
        """
        project, directory, facade = stale_facade_checkout
        rendered = tm.ok(
            u.Infra.facade_component_source(
                project, facade, directory, family=c.Infra.FacadeFamily.U
            )
        )
        ast.parse(rendered)
        tm.that(rendered, has="FlextSampleUtilitiesKept")
        tm.that(rendered, lacks=["FlextSampleUtilitiesGone", "SampleMoved"])
        tm.that(
            rendered,
            has=[
                "SAMPLE_LIMIT",
                "SampleAliases",
                "SampleNested",
                "sample_helper",
                "tau",
            ],
        )


@FlextInfraTestRunner.nodes.fixture
def stale_facade_checkout(
    tmp_path: Path,
) -> Generator[tuple[p.Infra.RopeProject, Path, Path]]:
    """Prepare the previous generated facade and the provider that survives.

    Yields:
        The open native project, family directory and facade source.

    """
    root, package = u.Tests.create_lazy_init_workspace(
        tmp_path,
        project_name="flext-sample",
        package_name="flext_sample",
    )
    family = u.Infra.facade_family_declared_by(c.Infra.UTILITIES_PY)
    directory = package / family.directory
    directory.mkdir(parents=True, exist_ok=True)
    (package / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
    (directory / "kept.py").write_text(
        '"""Provider that stays."""\n\n'
        "class FlextSampleUtilitiesKept:\n"
        "    KEPT = 'kept'\n\n"
        "__all__ = ['FlextSampleUtilitiesKept']\n",
        encoding=c.DEFAULT_ENCODING,
    )
    (directory / "extra.py").write_text(
        '"""Names that are no provider class."""\n\n'
        "from math import tau\n\n"
        "from flext_sample._utilities.kept import FlextSampleUtilitiesKept\n\n"
        "SAMPLE_LIMIT = 3\n\n\n"
        "def sample_helper() -> int:\n"
        "    return SAMPLE_LIMIT\n\n\n"
        "class SampleAliases:\n"
        "    Kept = FlextSampleUtilitiesKept\n\n\n"
        "__all__ = ['SAMPLE_LIMIT', 'SampleAliases', 'sample_helper', 'tau']\n",
        encoding=c.DEFAULT_ENCODING,
    )
    nested = directory / "_domain"
    nested.mkdir()
    (nested / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
    (nested / "owner.py").write_text(
        '"""Part of a nested family package."""\n\n'
        "from flext_sample.moved import SampleMoved\n\n\n"
        "class SampleNested:\n"
        "    NESTED = SampleMoved\n\n"
        "__all__ = ['SampleNested']\n",
        encoding=c.DEFAULT_ENCODING,
    )
    (package / "moved.py").write_text(
        '"""New place of a class that left the family."""\n\n'
        "class SampleMoved:\n"
        "    MOVED = 'moved'\n\n"
        "__all__ = ['SampleMoved']\n",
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
        "    from flext_sample._utilities.gone import FlextSampleUtilitiesGone\n"
        "    from flext_sample._utilities.kept import FlextSampleUtilitiesKept\n\n"
        "__all__: tuple[str, ...] = (\n"
        "    'FlextSampleUtilitiesGone',\n"
        "    'FlextSampleUtilitiesKept',\n"
        ")\n\n"
        "install_lazy_exports(\n"
        "    __name__,\n"
        "    globals(),\n"
        "    MappingProxyType({\n"
        "        'FlextSampleUtilitiesGone': '.gone',\n"
        "        'FlextSampleUtilitiesKept': '.kept',\n"
        "    }),\n"
        "    public_exports=__all__,\n"
        ")\n",
        encoding=c.DEFAULT_ENCODING,
    )
    facade = package / c.Infra.UTILITIES_PY
    facade.write_text(
        f"{c.Infra.AUTOGEN_HEADER}\n"
        '"""Previous facade projection."""\n\n'
        "from __future__ import annotations\n\n"
        "from flext_sample._utilities import (\n"
        "    FlextSampleUtilitiesGone,\n"
        "    FlextSampleUtilitiesKept,\n"
        "    SAMPLE_LIMIT,\n"
        "    SampleAliases,\n"
        "    SampleMoved,\n"
        "    SampleNested,\n"
        "    sample_helper,\n"
        "    tau,\n"
        ")\n\n\n"
        "class FlextSampleUtilities(FlextSampleUtilitiesGone, "
        "FlextSampleUtilitiesKept):\n"
        "    class Sample(FlextSampleUtilitiesGone, FlextSampleUtilitiesKept):\n"
        "        class Inner(FlextSampleUtilitiesKept):\n"
        "            pass\n\n\n"
        "u = FlextSampleUtilities\n"
        "__all__ = [\n"
        "    'FlextSampleUtilities',\n"
        "    'FlextSampleUtilitiesGone',\n"
        "    'FlextSampleUtilitiesKept',\n"
        "    'SAMPLE_LIMIT',\n"
        "    'SampleAliases',\n"
        "    'SampleMoved',\n"
        "    'SampleNested',\n"
        "    'sample_helper',\n"
        "    'tau',\n"
        "    'u',\n"
        "]\n",
        encoding=c.DEFAULT_ENCODING,
    )
    with FlextInfraRopeWorkspace.open_workspace(root) as rope:
        yield rope.rope_project, directory, facade
