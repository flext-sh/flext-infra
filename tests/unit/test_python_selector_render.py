r"""Validate the generated Python selector through its real artifact contract.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import config
from tests import c, tm, u


class TestsFlextInfraPythonSelectorRender:
    """Tests for ``FlextInfraPythonSelectorRender``."""

    @staticmethod
    def test_render_is_the_generator_header_and_the_selector() -> None:
        """The artifact names its generator, then holds only its configured value."""
        rendered = tm.ok(u.Cli.files_read_text(Path(c.Infra.PYTHON_VERSION_FILENAME)))

        header, *content = rendered.splitlines()

        tm.ok(any(marker in header for marker in c.Infra.TEMPLATE_GENERATED_MARKERS))
        tm.that(content, eq=[config.Infra.codegen.toolchain.python_selector])
