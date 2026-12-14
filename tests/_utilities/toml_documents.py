"""TOML, JSON, and typed-mapping test utilities for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path

from flext_infra import _typings, config, u
from tests import c, p, r, t, tm


class TestsFlextInfraUtilitiesToml:
    """TOML, JSON payload, and typed-mapping test helpers."""

    @staticmethod
    def write_mise_lock(
        root: Path,
        tool: str,
        version: str,
        selector: str = "latest",
    ) -> None:
        """Pin ``tool`` in a fixture mise.lock the way ``make upg`` writes it."""
        (root / c.Infra.MISE_LOCK_FILENAME).write_text(
            f"[[tools.{tool}]]\n"
            f'version = "{version}"\n'
            f'backend = "aqua:tamasfe/{tool}"\n'
            f'specifiers = ["{selector}"]\n',
            encoding=c.DEFAULT_ENCODING,
        )

    @staticmethod
    def repo_mise_lock() -> str:
        """Return the repository's committed mise.lock text.

        Returns:
            The repository's committed mise.lock text.

        """
        lock = (
            tm.not_none(u.Infra.project_root(Path(__file__)))
            / c.Infra.MISE_LOCK_FILENAME
        )
        return lock.read_text(encoding=c.DEFAULT_ENCODING)

    @staticmethod
    def pinned_mise_version(lock_text: str, tool: str) -> str:
        """Return the ``str`` version a mise.lock text pins for ``tool``.

        Returns:
            The ``str`` version a mise.lock text pins for ``tool``.

        """
        entry = TestsFlextInfraUtilitiesToml.toml_tables_at(
            lock_text,
            "tools",
            tool,
        )[0]
        return u.type_adapter(str).validate_python(entry["version"], strict=True)

    @staticmethod
    def seed_locked_taplo(root: Path) -> None:
        """Seed the complete committed mise.lock into ``root``.

        For a root whose Mise declaration the conform publishes itself: that
        declaration resolves only against its sibling lock. Native tool
        identities and metadata are preserved; no selector is resolved.
        """
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / c.Infra.MISE_LOCK_FILENAME,
                TestsFlextInfraUtilitiesToml.repo_mise_lock(),
            ),
        )

    @staticmethod
    def codegen_file_text(plan: p.Infra.CodegenFilePlan) -> str:
        """Decode the present text payload of a generated-file test plan.

        Returns:
            The resulting ``str``.

        """
        return tm.not_none(plan.desired_content).decode(c.DEFAULT_ENCODING)

    @staticmethod
    def infra_mapping(value: t.JsonMapping) -> t.JsonMapping:
        """Provide the typed test helper `infra_mapping`.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        result: t.JsonMapping = (
            _typings.FlextInfraTypesAdapters.MAPPING.validate_python(value)
        )
        return result

    @staticmethod
    def toml_table_at(content: str, *path: str) -> t.JsonMapping:
        """Provide ``toml_table_at``.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        current = TestsFlextInfraUtilitiesToml.toml_doc_mapping(
            TestsFlextInfraUtilitiesToml.toml_doc(content),
        )
        for segment in path:
            current = TestsFlextInfraUtilitiesToml.toml_mapping(
                current[segment],
            )
        return current

    @staticmethod
    def toml_strings_at(content: str, *path: str) -> Sequence[str]:
        """Provide ``toml_strings_at``.

        Returns:
            The resulting ``Sequence[str]``.

        """
        if not path:
            return ()
        table = TestsFlextInfraUtilitiesToml.toml_table_at(content, *path[:-1])
        return TestsFlextInfraUtilitiesToml.toml_strings(table[path[-1]])

    @staticmethod
    def toml_tables_at(content: str, *path: str) -> Sequence[t.JsonMapping]:
        """Provide ``toml_tables_at``.

        Returns:
            The resulting ``Sequence[t.JsonMapping]``.

        """
        if not path:
            return ()
        table = TestsFlextInfraUtilitiesToml.toml_table_at(content, *path[:-1])
        values = TestsFlextInfraUtilitiesToml.toml_list(table[path[-1]])
        return tuple(
            TestsFlextInfraUtilitiesToml.toml_mapping(value) for value in values
        )

    @staticmethod
    def infra_mapping_result(value: t.JsonMapping) -> p.Result[t.JsonMapping]:
        """Provide the typed test helper `infra_mapping_result`.

        Returns:
            The resulting ``p.Result[t.JsonMapping]``.

        """
        return r[t.JsonMapping].ok(
            TestsFlextInfraUtilitiesToml.infra_mapping(value),
        )

    @staticmethod
    def tool_config_document() -> p.Infra.ToolConfigDocument:
        # Tests consume the validated config singleton; the removed utility
        # loader must not survive as a hidden test path.
        """Provide the typed test helper `tool_config_document`.

        Returns:
            The resulting ``m.Infra.ToolConfigDocument``.

        """
        return config.Infra.tooling

    @staticmethod
    def toml_doc(text: str) -> t.Cli.TomlDocument:
        """Parse fixture TOML text into a document, failing closed.

        ``u.Cli.toml_parse_text`` is fail-soft because production parses
        untrusted files. A fixture literal is authored valid, so a ``None``
        here means the fixture itself is broken and the test must fail with
        that reason instead of propagating an optional into every call.

        Returns:
            The resulting ``t.Cli.TomlDocument``.

        Raises:
            TypeError: If fixture TOML failed to parse.

        """
        document = u.Cli.toml_parse_text(text)
        tm.that(document, none=False, msg="fixture TOML failed to parse")
        if document is None:
            msg = "fixture TOML failed to parse"
            raise TypeError(msg)
        return document

    @staticmethod
    def toml_doc_mapping(doc: t.Cli.TomlDocument) -> t.JsonMapping:
        """Provide the typed test helper `toml_doc_mapping`.

        Returns:
            The resulting ``t.JsonMapping``.

        Raises:
            TypeError: If normalized TOML document is not a mapping.

        """
        normalized = u.Cli.normalize_json_value(doc.unwrap())
        tm.that(normalized, is_=Mapping)
        if not isinstance(normalized, Mapping):
            msg = "normalized TOML document is not a mapping"
            raise TypeError(msg)
        result: MutableMapping[str, t.JsonValue] = dict(normalized)
        return result

    @staticmethod
    def toml_mapping(value: t.JsonPayload | None) -> t.JsonMapping:
        """Provide the typed test helper `toml_mapping`.

        Returns:
            The resulting ``t.JsonMapping``.

        Raises:
            TypeError: If normalized TOML value is not a mapping.

        """
        normalized = u.Cli.normalize_json_value(value)
        tm.that(normalized, is_=Mapping)
        if not isinstance(normalized, Mapping):
            msg = "normalized TOML value is not a mapping"
            raise TypeError(msg)
        result: MutableMapping[str, t.JsonValue] = dict(normalized)
        return result

    @staticmethod
    def toml_list(value: t.JsonPayload | None) -> t.JsonList:
        """Provide the typed test helper `toml_list`.

        Returns:
            The resulting ``t.JsonList``.

        Raises:
            TypeError: If normalized TOML value is not a list.

        """
        normalized = u.Cli.normalize_json_value(value)
        tm.that(normalized, is_=list)
        if not isinstance(normalized, list):
            msg = "normalized TOML value is not a list"
            raise TypeError(msg)
        result: list[t.JsonValue] = []
        result.extend(normalized)
        return tuple(result)

    @staticmethod
    def toml_strings(value: t.JsonPayload | None) -> Sequence[str]:
        """Provide the typed test helper `toml_strings`.

        Returns:
            The resulting ``Sequence[str]``.

        Raises:
            TypeError: If normalized TOML strings are not a list.

        """
        normalized = u.Cli.normalize_json_value(value)
        tm.that(normalized, is_=list)
        if not isinstance(normalized, list):
            msg = "normalized TOML strings are not a list"
            raise TypeError(msg)
        return tuple(str(item) for item in normalized)

    @staticmethod
    def strings(value: t.JsonPayload | None) -> Sequence[str]:
        """Validate and return one JSON payload as a string sequence.

        Returns:
            The resulting ``Sequence[str]``.

        """
        result: Sequence[str] = (
            _typings.FlextInfraTypesAdapters.STR_SEQ.validate_python(value)
        )
        return result

    @staticmethod
    def json_rows(payload: t.JsonMapping, key: str) -> list[t.JsonDict]:
        """Narrow one payload sequence key into its mutable row mappings.

        Model dumps reach ``model_validate`` fixtures as ``JsonValue`` trees;
        a payload test that rewrites one declared row list narrows it once
        here and works on typed mappings afterwards.

        Returns:
            The resulting ``list[t.JsonDict]``.

        Raises:
            TypeError: If payload key is not a sequence of row mappings.

        """
        rows = payload[key]
        if not isinstance(rows, list):
            msg = "payload key must hold a sequence of rows"
            raise TypeError(msg)
        return [u.json_dict_adapter().validate_python(row) for row in rows]

    @staticmethod
    def json_strings(value: t.JsonValue) -> tuple[str, ...]:
        """Narrow one payload value into its declared string sequence.

        Returns:
            The resulting ``tuple[str, ...]``.

        Raises:
            TypeError: If payload value is not a sequence of strings.

        """
        if not isinstance(value, list):
            msg = "payload value must hold a sequence of strings"
            raise TypeError(msg)
        strings: list[str] = []
        for item in value:
            if not isinstance(item, str):
                msg = "payload sequence must hold strings"
                raise TypeError(msg)
            strings.append(item)
        return tuple(strings)


__all__: list[str] = ["TestsFlextInfraUtilitiesToml"]
