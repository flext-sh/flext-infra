"""Declarative sed-by-list text rules for the ``make mod`` cascade.

Each declaration owns its match count and converges before publication.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import functools
import re
from collections.abc import Mapping, MutableMapping, MutableSequence, Sequence
from fnmatch import fnmatch
from pathlib import Path

from rope.base import exceptions, libutils, project

import flext_infra
from flext_infra import FlextInfraConfig, c, m, p, r, t, u


class FlextInfraModTextGateEngine:
    """Scan, apply, and prove the declarative sed-by-list rule cascade."""

    @classmethod
    def run(
        cls,
        root: Path,
        *,
        apply: bool,
        rule_ids: tuple[str, ...] = (),
        catalogue_inputs: tuple[p.Cli.AtomicFileState, ...] | None = None,
    ) -> p.Result[t.Cli.ResultValue]:
        """Replay only text rules through their authenticated transaction.

        Returns:
            The resulting ``p.Result[t.Cli.ResultValue]``.

        """
        pending = cls.scan(
            root,
            fix=apply,
            validate_receipts=True,
            rule_ids=rule_ids,
            catalogue_inputs=catalogue_inputs,
        )
        if pending.failure:
            return r[t.Cli.ResultValue].from_failure(pending)
        # No publication without apply: the verifying scan would replan it.
        remaining = pending
        if apply:
            remaining = cls.scan(
                root, fix=False, rule_ids=rule_ids, catalogue_inputs=catalogue_inputs
            )
            if remaining.failure:
                return r[t.Cli.ResultValue].from_failure(remaining)
        if remaining.value.findings:
            return r[t.Cli.ResultValue].fail(
                f"mod-text has {remaining.value.findings} pending finding(s)",
                error_data={"text": remaining.value.model_dump(mode="json")},
            )
        return r[t.Cli.ResultValue].ok(
            f"mod-text: {pending.value.actionable if apply else 0} "
            "actionable finding(s) applied; fixed point verified",
        )

    @classmethod
    def load_rules(
        cls,
        root: Path,
        *,
        catalogue_inputs: MutableSequence[p.Cli.AtomicFileState] | None = None,
    ) -> p.Result[tuple[p.Infra.ModTextRule, ...]]:
        """Load package and workspace text rules into one validated tuple.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.ModTextRule, ...]]``.

        """
        snapshots = cls._catalogue_states(root.absolute())
        if snapshots.failure:
            return r[tuple[p.Infra.ModTextRule, ...]].from_failure(snapshots)
        if catalogue_inputs is not None:
            catalogue_inputs.extend(snapshots.value)
        return cls._rules_from_states(snapshots.value)

    @classmethod
    def source_paths(cls, root: Path) -> p.Result[tuple[Path, ...]]:
        """Return every source a text rewrite of ``root`` may publish to.

        Returns:
            The Python sources and declared Markdown globs of the elected
            cascade. Rules outside this root's distribution are not elected,
            so their Markdown includes never fail the inventory.

        """
        paths: set[Path] = set()
        for project in u.Infra.governed_project_roots(root.absolute()):
            elected = cls._elected_rules(project)
            if elected.failure:
                return r[tuple[Path, ...]].from_failure(elected)
            issues = cls._include_issues(project, elected.value[2])
            if issues:
                error = ValueError(issues[0].message)
                return r[tuple[Path, ...]].fail(
                    "\n".join(issue.formatted for issue in issues),
                    exception=error,
                    error_data={
                        "issues": [issue.model_dump(mode="json") for issue in issues]
                    },
                )
            sources = cls._source_paths(
                project,
                elected.value[2],
                members=cls._workspace_members(project),
            )
            if sources.failure:
                return sources
            paths.update(sources.value)
        return r[tuple[Path, ...]].ok(tuple(sorted(paths)))

    @staticmethod
    def _selected_rules(
        identity: p.Cli.AtomicFileState,
        rules: tuple[p.Infra.ModTextRule, ...],
    ) -> p.Result[tuple[p.Infra.ModTextRule, ...]]:
        """Select rules from the exact project bytes authenticated for publication.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.ModTextRule, ...]]``.

        """
        if identity.content is None:
            return r[tuple[p.Infra.ModTextRule, ...]].fail(
                f"text rule project identity is absent: {identity.path}",
            )
        recovered = u.Infra.recover_live_pyproject_text(
            identity.content.decode(c.DEFAULT_ENCODING),
        )
        if recovered.failure:
            if recovered.error_code == c.ErrorCode.VALIDATION_ERROR:
                recovered = recovered.map_error(
                    lambda error: (
                        "text rule project identity is invalid TOML: "
                        f"{identity.path}: {error}"
                    ),
                )
            return r[tuple[p.Infra.ModTextRule, ...]].from_failure(recovered)
        payload = u.Cli.toml_mapping_from_text(recovered.value)
        if payload is None:
            return r[tuple[p.Infra.ModTextRule, ...]].fail(
                f"text rule project identity is invalid TOML: {identity.path}",
            )
        distribution = u.Infra.project_name_from_payload(identity.path, payload)
        return r[tuple[p.Infra.ModTextRule, ...]].ok(
            tuple(
                rule
                for rule in rules
                if not rule.distributions or distribution in rule.distributions
            ),
        )

    @staticmethod
    def _catalogue_states(
        root: Path,
    ) -> p.Result[tuple[p.Cli.AtomicFileState, ...]]:
        """Capture the packaged rules and the consumer overlay exactly once.

        Returns:
            The resulting ``p.Result[tuple[p.Cli.AtomicFileState, ...]]``.

        """
        # The packaged rules live at the same sub-path of whichever SSOT
        # config directory is active, including a declared relocation.

        provider = FlextInfraConfig.ssot_config_dir() / (
            c.Infra.CODEMOD_TEXT_RULES_RELPATH.relative_to(c.CONFIG_DIR_NAME)
        )
        consumer = root / c.Infra.CODEMOD_TEXT_RULES_RELPATH
        snapshots: list[p.Cli.AtomicFileState] = []
        for path, required in ((provider, True), (consumer, False)):
            if snapshots and path == snapshots[0].path:
                continue
            # The consumer overlay is optional: a repository without the
            # overlay's directory declares no overlay, the same typed absence
            # as a missing file (the atomic read rejects an absent parent).
            if not required and not path.parent.is_dir():
                continue
            snapshot = u.Cli.atomic_read_binary_file_state(path, required=required)
            if snapshot.failure:
                return r[tuple[p.Cli.AtomicFileState, ...]].from_failure(snapshot)
            snapshots.append(snapshot.value)
        return r[tuple[p.Cli.AtomicFileState, ...]].ok(tuple(snapshots))

    @classmethod
    def _rules_from_states(
        cls,
        snapshots: tuple[p.Cli.AtomicFileState, ...],
    ) -> p.Result[tuple[p.Infra.ModTextRule, ...]]:
        """Compose provider rules before local rules and reject ambiguous ids.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.ModTextRule, ...]]``.

        """
        rules: list[p.Infra.ModTextRule] = []
        owners: MutableMapping[str, Path] = {}
        for snapshot in snapshots:
            parsed = cls._rules_from_state(snapshot)
            if parsed.failure:
                return r[tuple[p.Infra.ModTextRule, ...]].from_failure(parsed)
            for rule in parsed.value:
                previous = owners.get(rule.rule_id)
                if previous is not None:
                    return r[tuple[p.Infra.ModTextRule, ...]].fail(
                        f"duplicate text rule id {rule.rule_id} in "
                        f"{previous} and {snapshot.path}",
                    )
                owners[rule.rule_id] = snapshot.path
                rules.append(rule)
        return r[tuple[p.Infra.ModTextRule, ...]].ok(tuple(rules))

    @classmethod
    def _rules_from_state(
        cls,
        snapshot: p.Cli.AtomicFileState,
    ) -> p.Result[tuple[p.Infra.ModTextRule, ...]]:
        """Parse only the exact authenticated catalogue bytes used by the plan.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.ModTextRule, ...]]``.

        """
        if snapshot.content is None:
            return r[tuple[p.Infra.ModTextRule, ...]].ok(())
        source = snapshot.path
        rules: list[p.Infra.ModTextRule] = []
        seen: set[str] = set()
        parsed = u.Cli.yaml_parse(snapshot.content.decode(c.DEFAULT_ENCODING))
        if parsed.failure:
            return r[tuple[p.Infra.ModTextRule, ...]].from_failure(parsed)
        listing = parsed.value.get(c.Infra.CODEMOD_TEXT_RULES_KEY)
        if not isinstance(listing, list):
            return r[tuple[p.Infra.ModTextRule, ...]].fail(
                f"text rule file declares no rules list: {source}",
            )
        for raw in listing:
            rule = cls._build_rule(raw, source)
            if rule.failure:
                return r[tuple[p.Infra.ModTextRule, ...]].from_failure(rule)
            if rule.value.rule_id in seen:
                return r[tuple[p.Infra.ModTextRule, ...]].fail(
                    f"duplicate text rule id {rule.value.rule_id} in {source}",
                )
            seen.add(rule.value.rule_id)
            rules.append(rule.value)
        return r[tuple[p.Infra.ModTextRule, ...]].ok(tuple(rules))

    @staticmethod
    def _validated_entry(
        raw: t.JsonValue,
        source: Path,
    ) -> p.Result[Mapping[str, t.JsonValue]]:
        """Require one catalogue entry to be a mapping with only known keys.

        Returns:
            The resulting ``p.Result[Mapping[str, t.JsonValue]]``.

        """
        if not isinstance(raw, dict):
            return r[Mapping[str, t.JsonValue]].fail(
                f"text rule entry must be a mapping in {source}: {raw!r}",
            )
        unknown = set(raw).difference((
            c.Infra.CODEMOD_TEXT_KEY_ID,
            c.Infra.CODEMOD_TEXT_KEY_DESCRIPTION,
            c.Infra.CODEMOD_TEXT_KEY_INCLUDE,
            c.Infra.CODEMOD_TEXT_KEY_EXCLUDE,
            c.Infra.CODEMOD_TEXT_KEY_FIND,
            c.Infra.CODEMOD_TEXT_KEY_REPLACE,
            c.Infra.CODEMOD_TEXT_KEY_FLAGS,
            c.Infra.CODEMOD_TEXT_KEY_EXPECTED,
            c.Infra.CODEMOD_TEXT_KEY_CAPTURE_EQUALS,
            c.Infra.CODEMOD_TEXT_KEY_DISTRIBUTIONS,
            c.Infra.CODEMOD_TEXT_KEY_RENDER,
        ))
        if unknown:
            return r[Mapping[str, t.JsonValue]].fail(
                f"unknown text rule keys {sorted(unknown)} in {source}",
            )
        render = FlextInfraModTextGateEngine._validated_render(raw, source)
        if render.failure:
            return r[Mapping[str, t.JsonValue]].from_failure(render)
        return r[Mapping[str, t.JsonValue]].ok(raw)

    @staticmethod
    def _entry_sequence(
        entry: Mapping[str, t.JsonValue],
        key: str,
    ) -> tuple[t.JsonValue, ...]:
        """Read one entry field as a JSON sequence under bare iteration semantics.

        Returns:
            The declared sequence contents; a mapping contributes its keys and
            scalar or absent values contribute nothing.

        """
        declared = entry.get(key, ())
        if isinstance(declared, (list, tuple, str, dict)):
            return tuple(declared)
        return ()

    @staticmethod
    def _validated_pattern_fields(
        entry: Mapping[str, t.JsonValue],
        source: Path,
    ) -> p.Result[tuple[str, tuple[str, ...], t.RegexPattern]]:
        """Validate the find regex and its declared flag names.

        Returns:
            The resulting validated ``(find, flags, compiled)`` pattern triple.

        """
        flag_names = tuple(
            str(flag)
            for flag in FlextInfraModTextGateEngine._entry_sequence(
                entry,
                c.Infra.CODEMOD_TEXT_KEY_FLAGS,
            )
        )
        unknown_flags = set(flag_names).difference(c.Infra.CODEMOD_TEXT_FLAG_NAMES)
        if unknown_flags:
            return r[tuple[str, tuple[str, ...], t.RegexPattern]].fail(
                f"unknown regex flag names {sorted(unknown_flags)} in {source}",
            )
        find = entry.get(c.Infra.CODEMOD_TEXT_KEY_FIND)
        if not isinstance(find, str) or not find:
            return r[tuple[str, tuple[str, ...], t.RegexPattern]].fail(
                f"text rule requires a non-empty find regex in {source}",
            )
        try:
            compiled = re.compile(find)
        except re.error as error:
            return r[tuple[str, tuple[str, ...], t.RegexPattern]].fail(
                f"invalid find regex in {source}: {error}",
            )
        return r[tuple[str, tuple[str, ...], t.RegexPattern]].ok(
            (find, flag_names, compiled),
        )

    @staticmethod
    def _validated_captures(
        entry: Mapping[str, t.JsonValue],
        source: Path,
        compiled: t.RegexPattern,
    ) -> p.Result[Mapping[str, str]]:
        """Validate the capture_equals map against the compiled pattern groups.

        Returns:
            The resulting ``p.Result[Mapping[str, str]]``.

        """
        raw_captures = entry.get(c.Infra.CODEMOD_TEXT_KEY_CAPTURE_EQUALS, {})
        if not isinstance(raw_captures, dict):
            return FlextInfraModTextGateEngine._captures_failure(source)
        captures: t.MutableStrMapping = {}
        for name, value in raw_captures.items():
            if not isinstance(value, str):
                return FlextInfraModTextGateEngine._captures_failure(source)
            captures[name] = value
        unknown_captures = set(captures).difference(compiled.groupindex)
        if unknown_captures:
            return r[Mapping[str, str]].fail(
                f"unknown regex captures {sorted(unknown_captures)} in {source}",
            )
        return r[Mapping[str, str]].ok(captures)

    @staticmethod
    def _validated_selector_fields(
        entry: Mapping[str, t.JsonValue],
        source: Path,
        compiled: t.RegexPattern,
    ) -> p.Result[tuple[tuple[str, ...], Mapping[str, str], int | None]]:
        """Validate distributions, the capture map, and the expected receipt.

        Returns:
            The resulting validated ``(distributions, captures, expected)`` triple.

        """
        raw_declared = entry.get(c.Infra.CODEMOD_TEXT_KEY_DISTRIBUTIONS, ())
        if not isinstance(raw_declared, c.SEQUENCE_PAIR_TYPES) or any(
            not isinstance(name, str) or not name.strip() or name != name.strip()
            for name in raw_declared
        ):
            return FlextInfraModTextGateEngine._selector_failure(source)
        distributions = tuple(name for name in raw_declared if isinstance(name, str))
        if len(set(distributions)) != len(distributions):
            return FlextInfraModTextGateEngine._selector_failure(source)
        captures = FlextInfraModTextGateEngine._validated_captures(
            entry,
            source,
            compiled,
        )
        if captures.failure:
            return r[
                tuple[tuple[str, ...], Mapping[str, str], int | None]
            ].from_failure(captures)
        expected = entry.get(c.Infra.CODEMOD_TEXT_KEY_EXPECTED)
        if expected is not None and (
            not isinstance(expected, int) or isinstance(expected, bool) or expected < 0
        ):
            return r[tuple[tuple[str, ...], Mapping[str, str], int | None]].fail(
                f"text rule expected receipt must be non-negative in {source}",
            )
        return r[tuple[tuple[str, ...], Mapping[str, str], int | None]].ok((
            distributions,
            captures.value,
            expected,
        ))

    @staticmethod
    def _validated_render(
        entry: Mapping[str, t.JsonValue],
        source: Path,
    ) -> p.Result[bool]:
        """Validate the optional renderer that replaces each match.

        Returns:
            Acceptance of a template rule or of one closed renderer declared
            without ``replace``, or the failure of any other declaration.

        """
        declared = entry.get(c.Infra.CODEMOD_TEXT_KEY_RENDER)
        if declared is None or (
            isinstance(declared, str)
            and declared in {render.value for render in c.Infra.ModTextRender}
            and c.Infra.CODEMOD_TEXT_KEY_REPLACE not in entry
        ):
            return r[bool].ok(value=True)
        return r[bool].fail(
            "text rule render must name one of "
            f"{sorted(render.value for render in c.Infra.ModTextRender)} "
            f"and declare no replace in {source}",
        )

    @staticmethod
    def _selector_failure(
        source: Path,
    ) -> p.Result[tuple[tuple[str, ...], Mapping[str, str], int | None]]:
        """Report invalid distribution declarations with the canonical message.

        Returns:
            The resulting failure for one invalid distributions declaration.

        """
        return r[tuple[tuple[str, ...], Mapping[str, str], int | None]].fail(
            f"text rule distributions must be unique non-empty names in {source}",
        )

    @staticmethod
    def _captures_failure(
        source: Path,
    ) -> p.Result[Mapping[str, str]]:
        """Report invalid capture maps with the canonical message.

        Returns:
            The resulting failure for one invalid capture_equals mapping.

        """
        return r[Mapping[str, str]].fail(
            f"text rule capture_equals must map captures to strings in {source}",
        )

    @staticmethod
    def _build_rule(
        raw: t.JsonValue,
        source: Path,
    ) -> p.Result[p.Infra.ModTextRule]:
        """Validate one raw list entry into a frozen text rule.

        Returns:
            The resulting ``p.Result[p.Infra.ModTextRule]``.

        """
        entry = FlextInfraModTextGateEngine._validated_entry(raw, source)
        if entry.failure:
            return r[p.Infra.ModTextRule].from_failure(entry)
        pattern = FlextInfraModTextGateEngine._validated_pattern_fields(
            entry.value,
            source,
        )
        if pattern.failure:
            return r[p.Infra.ModTextRule].from_failure(pattern)
        find, flags, compiled = pattern.value
        selector = FlextInfraModTextGateEngine._validated_selector_fields(
            entry.value,
            source,
            compiled,
        )
        if selector.failure:
            return r[p.Infra.ModTextRule].from_failure(selector)
        distributions, captures, expected = selector.value
        render = entry.value.get(c.Infra.CODEMOD_TEXT_KEY_RENDER)
        scopes: MutableMapping[str, tuple[str, ...]] = {}
        for key in (
            c.Infra.CODEMOD_TEXT_KEY_INCLUDE,
            c.Infra.CODEMOD_TEXT_KEY_EXCLUDE,
        ):
            if key not in entry.value:
                continue
            declared = entry.value[key]
            if not isinstance(declared, c.SEQUENCE_PAIR_TYPES) or any(
                not isinstance(glob, str) or not glob.strip() for glob in declared
            ):
                return r[p.Infra.ModTextRule].fail(
                    f"text rule {key} must be a list of non-empty strings in {source}",
                )
            scopes[key] = tuple(glob for glob in declared if isinstance(glob, str))
        rule = m.Infra.ModTextRule(
            rule_id=str(entry.value.get(c.Infra.CODEMOD_TEXT_KEY_ID, "")),
            description=str(entry.value.get(c.Infra.CODEMOD_TEXT_KEY_DESCRIPTION, "")),
            distributions=distributions,
            find=find,
            replace=str(entry.value.get(c.Infra.CODEMOD_TEXT_KEY_REPLACE, "")),
            flags=flags,
            capture_equals=captures,
            expected=expected,
            render=c.Infra.ModTextRender(render) if isinstance(render, str) else None,
            **scopes,
        )
        if not rule.rule_id:
            return r[p.Infra.ModTextRule].fail(
                f"text rule requires a non-empty id in {source}",
            )
        return r[p.Infra.ModTextRule].ok(rule)

    @classmethod
    def _include_issues(
        cls,
        root: Path,
        rules: tuple[p.Infra.ModTextRule, ...],
    ) -> tuple[p.Infra.Issue, ...]:
        """Reject text input declarations outside the repository boundary.

        Returns:
            Central issues for escaping explicit input declarations.

        """
        return tuple(
            m.Infra.Issue(
                file=str(root / pattern),
                line=0,
                column=0,
                code=c.Infra.ToolOutcome.ERROR.value,
                message=f"text rule {rule.rule_id} declares an escaping input: "
                f"{pattern}",
            )
            for rule in rules
            for pattern in rule.include
            if Path(pattern).is_absolute() or ".." in Path(pattern).parts
        )

    @staticmethod
    def _workspace_members(root: Path) -> tuple[Path, ...]:
        """Return the declared members governed below one project root.

        Returns:
            Every governed project below ``root`` in declaration order.

        """
        return tuple(
            member for member in u.Infra.governed_project_roots(root) if member != root
        )

    @classmethod
    def _source_paths(
        cls,
        root: Path,
        rules: tuple[p.Infra.ModTextRule, ...],
        *,
        members: Sequence[Path],
        sources: Mapping[Path, str] | None = None,
    ) -> p.Result[tuple[Path, ...]]:
        """Inventory Python sources and only explicitly declared Markdown globs.

        Returns:
            The resulting ``p.Result[tuple[Path, ...]]``.

        """
        paths: set[Path] = set()
        if sources is None:
            for target in u.Infra.ast_grep_scan_targets(root):
                candidate = root / target
                if candidate.is_dir():
                    paths.update(candidate.rglob(f"*{c.Infra.EXT_PYTHON}"))
                else:
                    paths.add(candidate)
        else:
            paths.update(
                path
                for path in sources
                if path.is_relative_to(root) and path.suffix == c.Infra.EXT_PYTHON
            )
        markdown = cls._markdown_source_paths(root, rules, sources)
        if markdown.failure:
            return markdown
        paths.update(markdown.value)
        declared = cls._declared_source_paths(root, rules)
        if declared.failure:
            return declared
        paths.update(declared.value)
        return r[tuple[Path, ...]].ok(
            tuple(
                path
                for path in sorted(paths)
                if not any(path.is_relative_to(member) for member in members)
            )
        )

    @classmethod
    def _markdown_source_paths(
        cls,
        root: Path,
        rules: tuple[p.Infra.ModTextRule, ...],
        sources: Mapping[Path, str] | None,
    ) -> p.Result[tuple[Path, ...]]:
        """Authenticate the explicitly elected Markdown sources.

        Returns:
            The declared physical or staged Markdown paths.

        """
        paths: set[Path] = set()
        for rule in rules:
            for pattern in rule.include:
                declared = Path(pattern)
                if declared.suffix != ".md":
                    continue
                if declared.is_absolute() or ".." in declared.parts:
                    return r[tuple[Path, ...]].fail(
                        f"text Markdown include escapes repository: {pattern}",
                    )
                staged = {
                    path
                    for path in sources or ()
                    if path.is_relative_to(root)
                    and fnmatch(path.relative_to(root).as_posix(), pattern)
                }
                matches = tuple(sorted(staged | set(root.glob(pattern))))
                if not matches:
                    return r[tuple[Path, ...]].fail(
                        f"text Markdown include has no source: {pattern}",
                    )
                for path in matches:
                    if sources is not None and path in sources:
                        paths.add(path)
                        continue
                    if not cls._physical_source(path):
                        return r[tuple[Path, ...]].fail(
                            f"text Markdown source must be physical: {path}",
                        )
                    paths.add(path)
        return r[tuple[Path, ...]].ok(tuple(paths))

    @classmethod
    def _declared_source_paths(
        cls,
        root: Path,
        rules: tuple[p.Infra.ModTextRule, ...],
    ) -> p.Result[tuple[Path, ...]]:
        """Authenticate the non-Python text sources explicitly declared by rules.

        Shell sources are a repository inventory, like Python, not named
        documents, like Markdown: a declared glob that selects nothing is no
        failure, so one packaged rule elects shell commands wherever a
        repository has them.

        Returns:
            The declared physical shell paths, or the first boundary failure.

        """
        patterns = [
            Path(pattern)
            for rule in rules
            for pattern in rule.include
            if Path(pattern).suffix not in {c.Infra.EXT_PYTHON, ".md"}
        ]
        escaped = [
            pattern
            for pattern in patterns
            if pattern.is_absolute() or ".." in pattern.parts
        ]
        if escaped:
            return r[tuple[Path, ...]].fail(
                f"text source include escapes repository: {escaped[0]}",
            )
        paths = sorted({
            path
            for pattern in patterns
            for path in root.glob(str(pattern))
            if path.is_file()
        })
        aliased = [path for path in paths if not cls._physical_source(path)]
        if aliased:
            return r[tuple[Path, ...]].fail(
                f"text source must be physical: {aliased[0]}",
            )
        return r[tuple[Path, ...]].ok(tuple(paths))

    @staticmethod
    def _physical_source(path: Path) -> bool:
        """Check that a declared source has one physical, non-symlink identity.

        Returns:
            Whether the source is a regular, unaliased file.

        """
        return (
            path.is_file()
            and not path.is_symlink()
            and path.resolve() == path.absolute()
            and path.stat().st_nlink == 1
        )

    @classmethod
    def _elected_rules(
        cls,
        root: Path,
        *,
        catalogue_inputs: tuple[p.Cli.AtomicFileState, ...] | None = None,
    ) -> p.Result[
        tuple[
            tuple[p.Cli.AtomicFileState, ...],
            p.Cli.AtomicFileState,
            tuple[p.Infra.ModTextRule, ...],
        ]
    ]:
        """Authenticate the catalogues and the project identity, then elect rules.

        Returns:
            The resulting authenticated ``(catalogues, identity, rules)`` triple.

        """
        catalogues = cls._catalogue_states(root)
        if catalogues.failure:
            return r[
                tuple[
                    tuple[p.Cli.AtomicFileState, ...],
                    m.Cli.AtomicFileState,
                    tuple[p.Infra.ModTextRule, ...],
                ]
            ].from_failure(catalogues)
        if catalogue_inputs is not None and catalogues.value != catalogue_inputs:
            return r[
                tuple[
                    tuple[p.Cli.AtomicFileState, ...],
                    m.Cli.AtomicFileState,
                    tuple[p.Infra.ModTextRule, ...],
                ]
            ].fail(f"text rule catalogues changed after selection: {root}")
        loaded = cls._rules_from_states(catalogues.value)
        if loaded.failure:
            return r[
                tuple[
                    tuple[p.Cli.AtomicFileState, ...],
                    m.Cli.AtomicFileState,
                    tuple[p.Infra.ModTextRule, ...],
                ]
            ].from_failure(loaded)
        identity = u.Cli.atomic_read_binary_file_state(
            root / c.PYPROJECT_FILENAME,
            required=True,
        )
        if identity.failure:
            return r[
                tuple[
                    tuple[p.Cli.AtomicFileState, ...],
                    m.Cli.AtomicFileState,
                    tuple[p.Infra.ModTextRule, ...],
                ]
            ].from_failure(identity)
        selected = cls._selected_rules(identity.value, loaded.value)
        if selected.failure:
            return r[
                tuple[
                    tuple[p.Cli.AtomicFileState, ...],
                    m.Cli.AtomicFileState,
                    tuple[p.Infra.ModTextRule, ...],
                ]
            ].from_failure(selected)
        return r[
            tuple[
                tuple[p.Cli.AtomicFileState, ...],
                m.Cli.AtomicFileState,
                tuple[p.Infra.ModTextRule, ...],
            ]
        ].ok((catalogues.value, identity.value, selected.value))

    @classmethod
    def _scan_paths(
        cls,
        root: Path,
        paths: Sequence[Path],
        rules: tuple[p.Infra.ModTextRule, ...],
        *,
        sources: Mapping[Path, str] | None = None,
    ) -> p.Result[tuple[p.Infra.ModTextReport, tuple[p.Infra.CodegenFilePlan, ...]]]:
        """Plan each elected source; the first unsafe target fails loud.

        Returns:
            Reported matches and the final file plans, or the first failure.

        """
        outcome = r[tuple[p.Infra.ModTextReport, tuple[p.Infra.CodegenFilePlan, ...]]]
        entries: list[p.Infra.ModTextFinding] = []
        plans: list[p.Infra.CodegenFilePlan] = []
        for path in paths:
            relative = path.relative_to(root).as_posix()
            elected = tuple(rule for rule in rules if cls._rule_elects(rule, relative))
            if not elected:
                continue
            before = u.Infra.codegen_target_snapshot(path)
            if before.failure:
                return outcome.from_failure(before)
            if sources is not None and path in sources:
                source = sources[path]
            elif before.value.content is None:
                return outcome.fail(f"text source disappeared during inventory: {path}")
            else:
                source = before.value.content.decode(c.DEFAULT_ENCODING)
            updated, found = cls._rewrite_source(source, relative, elected, root)
            entries.extend(found)
            if updated == source:
                continue
            if source.startswith(c.Infra.AUTOGEN_MARKER):
                return outcome.fail(
                    f"generated findings require canonical generator repair: {path}",
                    error_code=c.Infra.ToolOutcome.ERROR.value,
                )
            if path.suffix == c.Infra.EXT_PYTHON:
                try:
                    libutils.get_string_module(
                        project.get_no_project(), updated, force_errors=True
                    )
                except exceptions.ModuleSyntaxError as exc:
                    return outcome.fail(
                        f"{path}:{exc.lineno}: {exc.message_}",
                        error_data={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)},
                    )
            plans.append(
                m.Infra.CodegenFilePlan(
                    project=root,
                    path=path,
                    before=before.value,
                    desired_content=updated.encode(c.DEFAULT_ENCODING),
                    desired_mode=before.value.mode
                    if before.value.content is not None
                    else flext_infra.config.Infra.codegen.modes.file_default,
                    owner="mod-text",
                )
            )
        return outcome.ok((
            m.Infra.ModTextReport.model_validate({
                "findings": (len(entries)),
                "actionable": (
                    sum(entry.text != entry.replacement for entry in entries)
                ),
                "files": (frozenset(entry.file for entry in entries)),
                "entries": (tuple(entries)),
            }),
            tuple(plans),
        ))

    @classmethod
    def plan(
        cls,
        root: Path,
        *,
        sources: Mapping[Path, str] | None = None,
        validate_receipts: bool = False,
        rule_ids: tuple[str, ...] = (),
        catalogue_inputs: tuple[p.Cli.AtomicFileState, ...] | None = None,
    ) -> p.Result[tuple[p.Infra.ModTextReport, tuple[p.Infra.CodegenFilePlan, ...]]]:
        """Plan the complete text cascade without publishing any source.

        A bound catalogue belongs to the one project the caller already elected.

        Returns:
            The workspace report and its final file plans, or the first failure.

        """
        outcome = r[tuple[p.Infra.ModTextReport, tuple[p.Infra.CodegenFilePlan, ...]]]
        root = root.absolute()
        entries: list[p.Infra.ModTextFinding] = []
        files: set[Path] = set()
        plans: list[p.Infra.CodegenFilePlan] = []
        actionable = 0
        for project in (
            u.Infra.governed_project_roots(root)
            if catalogue_inputs is None
            else (root,)
        ):
            scanned = cls._scan_project(
                project,
                sources=sources,
                validate_receipts=validate_receipts,
                rule_ids=rule_ids,
                catalogue_inputs=catalogue_inputs,
            )
            if scanned.failure:
                return scanned
            report, project_plans = scanned.value
            prefix = project.relative_to(root)
            entries.extend(
                entry.model_copy(update={"file": prefix / entry.file})
                for entry in report.entries
            )
            files.update(prefix / path for path in report.files)
            plans.extend(project_plans)
            actionable += report.actionable
        return outcome.ok((
            m.Infra.ModTextReport.model_validate({
                "findings": (len(entries)),
                "actionable": (actionable),
                "files": (frozenset(files)),
                "entries": (tuple(entries)),
            }),
            tuple(plans),
        ))

    @classmethod
    def scan(
        cls,
        root: Path,
        *,
        fix: bool,
        validate_receipts: bool = False,
        rule_ids: tuple[str, ...] = (),
        catalogue_inputs: tuple[p.Cli.AtomicFileState, ...] | None = None,
    ) -> p.Result[p.Infra.ModTextReport]:
        """Observe or publish the same complete text plan.

        Returns:
            The observed or published report, or the first phase failure.

        """
        planned = cls.plan(
            root,
            validate_receipts=validate_receipts,
            rule_ids=rule_ids,
            catalogue_inputs=catalogue_inputs,
        )
        if planned.failure:
            return r[p.Infra.ModTextReport].from_failure(planned)
        report, plans = planned.value
        if fix and plans:
            published = u.Infra.publish_codegen_plans(root, plans)
            if published.failure:
                return r[p.Infra.ModTextReport].from_failure(published)
        return r[p.Infra.ModTextReport].ok(report)

    @classmethod
    def _scan_project(
        cls,
        root: Path,
        *,
        validate_receipts: bool,
        sources: Mapping[Path, str] | None = None,
        rule_ids: tuple[str, ...] = (),
        catalogue_inputs: tuple[p.Cli.AtomicFileState, ...] | None = None,
    ) -> p.Result[tuple[p.Infra.ModTextReport, tuple[p.Infra.CodegenFilePlan, ...]]]:
        """Plan one member's rules using its declared distribution identity.

        Returns:
            Reported matches and final file plans, or the first failure.

        """
        outcome = r[tuple[p.Infra.ModTextReport, tuple[p.Infra.CodegenFilePlan, ...]]]
        context = cls._elected_rules(root, catalogue_inputs=catalogue_inputs)
        if context.failure:
            return outcome.from_failure(context)
        catalogues, identity, rules = context.value
        if rule_ids:
            known = {rule.rule_id for rule in rules}
            unknown = set(rule_ids) - known
            if unknown:
                return outcome.fail(
                    f"unknown text rule IDs: {', '.join(sorted(unknown))}"
                )
            rules = tuple(rule for rule in rules if rule.rule_id in rule_ids)
        include_issues = cls._include_issues(root, rules)
        if include_issues:
            return outcome.fail(
                "\n".join(issue.formatted for issue in include_issues),
                error_code=c.Infra.ToolOutcome.ERROR.value,
            )
        members = cls._workspace_members(root)
        paths = cls._source_paths(root, rules, members=members, sources=sources)
        if paths.failure:
            return outcome.from_failure(paths)
        scanned = cls._scan_paths(
            root,
            tuple(
                sorted(
                    set(paths.value)
                    | {
                        path
                        for path in sources or ()
                        if path.is_relative_to(root)
                        and path.suffix == c.Infra.EXT_PYTHON
                        and not any(path.is_relative_to(member) for member in members)
                    }
                )
            ),
            rules,
            sources=sources,
        )
        if scanned.failure:
            return scanned
        report, plans = scanned.value
        if validate_receipts:
            cls._validate_expected_receipts(rules, report)
        return outcome.ok((
            report,
            tuple(
                plan.model_copy(
                    update={"inputs": (*plan.inputs, *catalogues, identity)}
                )
                for plan in plans
            )
            if catalogue_inputs is not None
            else plans,
        ))

    @staticmethod
    def _validate_expected_receipts(
        rules: tuple[p.Infra.ModTextRule, ...],
        report: p.Infra.ModTextReport,
    ) -> None:
        """Require exact migration preconditions, including zero-match mismatches.

        A positive expected count is a one-invocation precondition, not an
        idempotence promise after that migration has consumed its matches.

        Raises:
            RuntimeError: If text rule.

        """
        counts: MutableMapping[str, int] = {}
        for entry in report.entries:
            counts[entry.rule_id] = counts.get(entry.rule_id, 0) + 1
        for rule in rules:
            if rule.expected is not None and counts.get(rule.rule_id, 0) != (
                rule.expected
            ):
                msg = (
                    f"text rule {rule.rule_id} expected {rule.expected} finding(s), "
                    f"scan produced {counts.get(rule.rule_id, 0)}"
                )
                raise RuntimeError(msg)

    @classmethod
    def _rewrite_source(
        cls,
        source: str,
        target: str,
        rules: tuple[p.Infra.ModTextRule, ...],
        project: Path,
    ) -> tuple[str, list[p.Infra.ModTextFinding]]:
        """Rewrite one source text through every elected rule entry.

        Returns:
            The rewritten text and the findings of every applied rule.

        """
        updated = source
        entries: list[p.Infra.ModTextFinding] = []
        for rule in rules:
            found: list[p.Infra.ModTextFinding] = []
            pattern = cls._compiled(rule)
            expand = functools.partial(
                cls._expand_match,
                rule,
                target,
                project,
                found,
            )
            candidate = pattern.sub(expand, updated)
            if found:
                updated = candidate
                entries.extend(found)
        return (updated, entries)

    @staticmethod
    def _expand_match(
        rule: p.Infra.ModTextRule,
        target: str,
        project: Path,
        found: list[p.Infra.ModTextFinding],
        match: t.RegexMatch,
    ) -> str:
        """Record and expand one match, binding every loop value explicitly.

        Returns:
            The resulting ``str``.

        Raises:
            ValueError: If text rule.

        """
        for name, expected in rule.capture_equals.items():
            actual = match.group(name)
            if actual != expected:
                msg = (
                    f"text rule {rule.rule_id} capture {name} expected "
                    f"{expected!r}, matched {actual!r} in {target}"
                )
                raise ValueError(msg)
        replacement = (
            match.expand(rule.replace)
            if rule.render is None
            else FlextInfraModTextGateEngine._rendered(rule, project, target, match)
        )
        found.append(
            m.Infra.ModTextFinding(
                rule_id=rule.rule_id,
                file=Path(target),
                line=match.string.count("\n", 0, match.start()) + 1,
                text=match.group(0),
                replacement=replacement,
            ),
        )
        return replacement

    @staticmethod
    def _rendered(
        rule: p.Infra.ModTextRule,
        project: Path,
        target: str,
        match: t.RegexMatch,
    ) -> str:
        """Render one match, a structured comment block, as the rule declares.

        ``promoted-command-header`` reads the block's TOML as PEP 723 does and
        renders it through the canonical promoted header renderer at the
        project's configured Ruff line length.

        Returns:
            The rendered replacement.

        Raises:
            ValueError: If the match is not exactly one structured block of
                valid TOML.

        """
        blocks = u.Infra.script_metadata_blocks(match.group(0))
        if len(blocks) != 1:
            msg = (
                f"text rule {rule.rule_id} matched no single structured block "
                f"in {target}"
            )
            raise ValueError(msg)
        parsed = u.Cli.toml_mapping_from_text_result(
            u.Infra.script_metadata_toml(blocks[0])
        )
        if parsed.failure:
            msg = f"text rule {rule.rule_id} matched invalid TOML in {target}"
            raise ValueError(msg) from parsed.exception
        width: int = u.Infra.native_tool_setting(
            u.Infra.load_tooling_inputs(project).unwrap().document,
            "ruff",
            "line-length",
            int,
        )
        return u.Infra.promoted_render_header(parsed.value, width=width)

    @staticmethod
    def _rule_elects(rule: p.Infra.ModTextRule, target: str) -> bool:
        """Return whether one target path is elected by the rule globs.

        Returns:
            Whether one target path is elected by the rule globs.

        """
        if rule.exclude and any(fnmatch(target, glob) for glob in rule.exclude):
            return False
        return not (
            rule.include and not any(fnmatch(target, glob) for glob in rule.include)
        )

    @staticmethod
    def _compiled(rule: p.Infra.ModTextRule) -> t.RegexPattern:
        """Compile one rule pattern with its declared SSOT flag names.

        Returns:
            The resulting ``t.RegexPattern``.

        """
        flags = 0
        for name in rule.flags:
            flags |= c.Infra.CODEMOD_TEXT_FLAG_NAMES[name]
        return re.compile(rule.find, flags)


__all__: list[str] = ["FlextInfraModTextGateEngine"]
