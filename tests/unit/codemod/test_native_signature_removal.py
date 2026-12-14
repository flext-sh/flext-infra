"""Real consumer qualification of native parameter replacement and retirement.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import runpy
from pathlib import Path

import flext_infra
from tests import c, m, p, tm, u


class TestsFlextInfraNativeSignatureRemoval:
    """Native plans retain actual calls, annotations and repeatability."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("source", "target", "replacement"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import inspect\n"
                "def build(value: str, index: str, suffix: str = '!') -> str:\n"
                "    return value + index + suffix\n"
                "evidence = (build('a', 'b'), "
                "build(value='a', index='b', suffix='?'))\n"
                "annotations = tuple((name, value) for name, value in "
                "build.__annotations__.items() if name != 'index')\n"
                "parameter_names = tuple(inspect.signature(build).parameters)\n",
                "build",
                "'b'",
                id="middle-positional-and-keyword-callers",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import inspect\n"
                "from rope.base.pyobjectsdef import PyModule\n"
                "class Owner:\n"
                "    @staticmethod\n"
                "    def build(module: PyModule, index: object, *, "
                "directory: str, declared_names: frozenset[str]) -> bool:\n"
                "        return index is module.get_source_binding_index() "
                "and directory in declared_names\n"
                "evidence = (\n"
                "    Owner.build(module, module.get_source_binding_index(), "
                "directory='member', declared_names=frozenset({'member'})),\n"
                "    Owner.build(module=module, "
                "index=module.get_source_binding_index(), "
                "directory='member', declared_names=frozenset({'member'})),\n"
                ")\n"
                "annotations = tuple((name, value) for name, value in "
                "Owner.build.__annotations__.items() if name != 'index')\n"
                "parameter_names = tuple(inspect.signature(Owner.build).parameters)\n",
                "Owner.build",
                "module.get_source_binding_index()",
                id="native-module-and-required-keyword-only-parameters",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import inspect\n"
                "def build(value: str, index: str) -> str: return value + index\n"
                "evidence = (build('a', 'b'), build(value='a', index='b'))\n"
                "annotations = tuple((name, value) for name, value in "
                "build.__annotations__.items() if name != 'index')\n"
                "parameter_names = tuple(inspect.signature(build).parameters)\n",
                "build",
                "'b'",
                id="inline-body-and-keyword-callers",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import inspect\n"
                "def build(value: str, index: str, count: int) -> str:\n"
                "    if count:\n"
                "        return build(value=value, index='b', count=count - 1)\n"
                "    return value + index\n"
                "evidence = (build('a', 'b', 1), "
                "build(value='a', index='b', count=2))\n"
                "annotations = tuple((name, value) for name, value in "
                "build.__annotations__.items() if name != 'index')\n"
                "parameter_names = tuple(inspect.signature(build).parameters)\n",
                "build",
                "'b'",
                id="recursive-keyword-caller",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "import inspect\n"
                "def build(value: int, index: str, *, suffix: str = '!') -> str:\n"
                "    if value:\n"
                "        return index + build(value - 1, index=index, suffix=suffix)\n"
                "    return suffix\n"
                "evidence = (build(2, 'b'), "
                "build(value=1, index='b', suffix='?'))\n"
                "annotations = tuple((name, value) for name, value in "
                "build.__annotations__.items() if name != 'index')\n"
                "parameter_names = tuple(inspect.signature(build).parameters)\n",
                "build",
                "'b'",
                id="recursive-keyword-caller-inside-the-body",
            ),
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_used_parameter_retirement_preserves_real_consumer(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
        source: str,
        target: str,
        replacement: str,
    ) -> None:
        """Retiring the middle parameter preserves both native caller forms."""
        workspace, path = rope_contract_consumer
        module = workspace.rope_project.get_pymodule(
            u.Infra.file_resource_at(
                workspace.rope_project, path.parent / "__init__.py"
            )
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        before = runpy.run_path(str(path), init_globals={"module": module})
        removal = m.Infra.RopeSignatureRemoval(
            id="native-middle-parameter-retirement",
            target=f"{path.parent.name}.{path.stem}.{target}",
            parameter="index",
            replacement=replacement,
        )
        options = m.Infra.ContractAdmissionOptions(signature_removals=(removal,))
        planned = tm.ok(
            u.Infra.plan_contract_rules(workspace, {path: source}, (), options=options)
        )
        tm.that(len(planned), eq=1)
        updated = planned[0].updated_source
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        after = runpy.run_path(str(path), init_globals={"module": module})
        tm.that(after["evidence"], eq=before["evidence"])
        tm.that(after["annotations"], eq=before["annotations"])
        tm.fail(removal.parameter in after["parameter_names"])
        tm.that(
            tm.ok(
                u.Infra.plan_contract_rules(
                    workspace, {path: updated}, (), options=options
                )
            ),
            empty=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("source", "message"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                "def build(index: str) -> str: return index\n",
                "parameter still has native body references",
                id="inline-reference",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "def build(index: str):\n"
                "    def consume():\n"
                "        return index\n"
                "    return consume\n",
                "replacement escapes its declared lexical scope",
                id="closure-reference",
            ),
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_retirement_refuses_unreplaced_native_references(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
        source: str,
        message: str,
    ) -> None:
        """A real parameter reference cannot be retired through an identity rewrite."""
        workspace, path = rope_contract_consumer
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        removal = m.Infra.RopeSignatureRemoval(
            id="native-referenced-parameter-retirement",
            target=f"{path.parent.name}.{path.stem}.build",
            parameter="index",
            replacement="index",
        )
        options = m.Infra.ContractAdmissionOptions(signature_removals=(removal,))
        with flext_infra.FlextInfraTestRunner.nodes.raises(ValueError, match=message):
            u.Infra.plan_contract_rules(workspace, {path: source}, (), options=options)
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_retirement_refuses_parameter_unpacking_write(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
    ) -> None:
        """A comma before a parameter write cannot make it a keyword label."""
        workspace, path = rope_contract_consumer
        source = (
            "def build(index: str) -> str:\n"
            "    other, index = ('kept', 'changed')\n"
            "    return other\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        project = workspace.rope_project
        removal = m.Infra.RopeSignatureRemoval(
            id="native-written-parameter-retirement",
            target=f"{path.parent.name}.{path.stem}.build",
            parameter="index",
            replacement="'unused'",
        )
        with (
            u.Infra.workspace_planned_source_view(project, {path: source}),
            flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="parameter still has native body references"
            ),
        ):
            u.Infra.signature_removal_changes(project, removal, (path,))
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_unreplaced_parameter_read_is_rejected(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
    ) -> None:
        """Caller keyword filtering cannot authorize a retained body reference."""
        workspace, path = rope_contract_consumer
        source = (
            "def build(index: str) -> str:\n"
            "    return index\n"
            "evidence = build(index='retained')\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        removal = m.Infra.RopeSignatureRemoval(
            id="retained-parameter-reference",
            target=f"{path.parent.name}.{path.stem}.build",
            parameter="index",
            replacement="index",
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="parameter still has native body references"
        ):
            u.Infra.plan_contract_rules(
                workspace,
                {path: source},
                (),
                options=m.Infra.ContractAdmissionOptions(signature_removals=(removal,)),
            )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "body",
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                "    return index\n", id="direct-read"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "    def read() -> str:\n        return index\n    return read()\n",
                id="captured-read",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                '    def describe(value: "index") -> str:\n'
                "        return 'retained'\n"
                "    return 'retained'\n",
                id="quoted-parameter-annotation",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "    value: \"index\"\n    return 'retained'\n",
                id="quoted-local-annotation",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "    index = 'changed'\n    return 'retained'\n",
                id="write",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "    del index\n    return 'retained'\n",
                id="delete",
            ),
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_retirement_preserves_live_body_bindings(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
        body: str,
    ) -> None:
        """Refuse retirement while direct or captured reads bind the parameter."""
        workspace, path = rope_contract_consumer
        source = "def build(index: str) -> str:\n" + body
        original = source.encode(c.DEFAULT_ENCODING)
        path.write_bytes(original)
        project = workspace.rope_project
        removal = m.Infra.RopeSignatureRemoval(
            id="native-live-parameter-retirement",
            target=f"{path.parent.name}.{path.stem}.build",
            parameter="index",
            replacement="'replacement'",
        )
        with (
            u.Infra.workspace_planned_source_view(project, {path: source}),
            flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="parameter still has native body references"
            ),
        ):
            u.Infra.signature_removal_changes(project, removal, (path,))
        tm.that(path.read_bytes(), eq=original)
