"""Native occurrence evidence shares complete authenticated source inputs.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import infra
from tests import tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraModEvidenceInputs:
    """Validate public evidence round-trips without duplicated input bodies."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "newline", ["\n", "\r\n", "\r"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("declarations", "expected_lines"),
        [
            (
                (
                    "def load():\n"
                    "    import first_owner as selected\n"
                    "    import second_owner as selected\n"
                ),
                ((4, 5), (5, 6)),
            ),
            (
                (
                    "enabled = True\n"
                    "if enabled: from first_owner import Value\n"
                    "else: import second_owner\n"
                ),
                ((4, 5), (5, 6)),
            ),
            (
                (
                    "def load():\n"
                    "    yield from (); import first_owner; import second_owner\n"
                ),
                ((4, 5), (4, 5)),
            ),
            (
                (
                    "def load():\n"
                    "    message = 'café'; from first_owner import (\n"
                    "        Value as selected,\n"
                    "    )\n"
                    "    import second_owner\n"
                ),
                ((4, 7), (7, 8)),
            ),
            (
                (
                    "try:\n"
                    "    pass\n"
                    "except* Exception:\n"
                    "    import first_owner\n"
                    "match 0:\n"
                    "    case 0:\n"
                    "        import second_owner\n"
                ),
                ((6, 7), (9, 10)),
            ),
            (
                (
                    "class Holder:\n"
                    "    import first_owner\n"
                    "    def method(self):\n"
                    "        import second_owner\n"
                ),
                ((4, 5), (6, 7)),
            ),
        ],
    )
    def test_binding_snapshot_captures_all_native_import_scopes(
        mod_workspace: Path,
        newline: str,
        declarations: str,
        expected_lines: tuple[tuple[int, int], ...],
    ) -> None:
        """Capture conditional and rebound imports while excluding textual decoys."""
        owners = tuple(
            mod_workspace / f"{name}_owner.py" for name in ("first", "second")
        )
        for owner in owners:
            tm.ok(
                u.Cli.atomic_write_text_file(
                    owner,
                    "class Value:\n    pass\n",
                ),
            )
        decoy = mod_workspace / "decoy_owner.py"
        tm.ok(u.Cli.atomic_write_text_file(decoy, "class Value:\n    pass\n"))
        consumer = mod_workspace / "consumer.py"
        source = (
            "# import decoy_owner\n"
            "message = 'from decoy_owner import Value'\n" + declarations
        ).replace("\n", newline)
        tm.ok(
            u.Cli.atomic_write_text_file(
                consumer,
                source,
            ),
        )
        with infra.rope_workspace(mod_workspace) as workspace:
            statements = u.Infra.source_import_statements(
                workspace.rope_project,
                source,
            )
        tm.that(
            tuple((item.start_line, item.end_line) for item in statements),
            eq=expected_lines,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_import_inventory_keeps_repeated_native_declarations(
        mod_workspace: Path,
    ) -> None:
        """Reading a native import table does not organize or deduplicate it."""
        source = "import first_owner\nimport first_owner\nimport second_owner\n"
        with infra.rope_workspace(mod_workspace) as workspace:
            statements = u.Infra.source_import_statements(
                workspace.rope_project, source
            )
        tm.that(
            tuple(
                statement.import_info.get_import_statement() for statement in statements
            ),
            eq=("import first_owner", "import first_owner", "import second_owner"),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_same_spelling_imports_keep_each_project_owner(tmp_path: Path) -> None:
        """Each project's same-spelling import resolves to its own real owner."""
        for name in ("left", "right"):
            project_root = u.Tests.mk_project(
                tmp_path,
                name,
                pyproject=f'[project]\nname = "{name}"\nversion = "0.1.0"\n',
                with_src=True,
            )
            owner = project_root / "owner.py"
            owner.write_text(f"class Public:\n    value = '{name}'\n", encoding="utf-8")
            consumer = project_root / "consumer.py"
            source = (
                "from __future__ import annotations\n"
                "from owner import Public\nvalue = Public\n"
            )
            consumer.write_text(source, encoding="utf-8")
            with u.Infra.open_project(project_root) as project:
                module = u.Infra.resolve_pymodule(
                    project,
                    u.Infra.require_file_resource(
                        project.get_resource(consumer.name), consumer
                    ),
                )
                tm.that(
                    u.Infra.name_definition_resource_path(
                        module, source.rindex("Public")
                    ),
                    eq=str(owner),
                )
