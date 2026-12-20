"""Compose inherited ast-grep rules from FLEXT distribution metadata.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
import tempfile
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from contextlib import closing
from functools import cache, partial
from pathlib import Path, PurePosixPath

from flext_cli import u
from packaging.utils import canonicalize_name

from flext_infra import FlextInfraConfig, c, config, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesBase,
    FlextInfraUtilitiesRuntimeOwner,
)
from flext_infra._utilities._codemod import (
    FlextInfraUtilitiesCodemodRulesDistributions,
    FlextInfraUtilitiesCodemodScopes,
)


class FlextInfraUtilitiesCodemodRules(
    FlextInfraUtilitiesCodemodRulesDistributions,
):
    """Resolve universal, runtime-transitive, and local ast-grep rule layers."""

    @staticmethod
    def tests_tier_documents(
        document: t.JsonMapping, delta_ignores: Sequence[t.JsonValue]
    ) -> Mapping[str, t.JsonMapping]:
        """A library-boundary document and its pytest tests-tier delta copy.

        ``conftest.py`` and each module directly in a declared scenario data
        root (``codegen.exclusions.scenario_data_roots``) declare pytest
        fixtures and hooks (flext-law, ADR-028 p.6): pytest is their direct
        library there, and only there. The document ignores those files; the
        copy ``<id>--tests-tier`` scans them with the document's own
        ``MODULE`` constraint, further excluding the pytest module.

        Returns:
            The document and its delta copy keyed by rule id.

        Raises:
            TypeError: If the document declares no ``MODULE`` constraint.

        """
        files: list[t.JsonValue] = [
            c.Infra.CODEMOD_CONFTEST_GLOB,
            *(
                f"**/{PurePosixPath(root).as_posix()}/*{c.Infra.EXT_PYTHON}"
                for root in config.Infra.codegen.exclusions.scenario_data_roots
            ),
        ]
        rule_id = str(document["id"])
        delta_id = (
            f"{rule_id}{c.Infra.CODEMOD_GENERATED_ID_SEPARATOR}"
            f"{c.Infra.CODEMOD_TESTS_TIER_DELTA_SUFFIX}"
        )
        constraints = document.get("constraints")
        if not isinstance(constraints, Mapping) or "MODULE" not in constraints:
            msg = f"{rule_id}: a library-boundary document constrains MODULE"
            raise TypeError(msg)
        module = constraints["MODULE"]
        pytest_module: t.JsonDict = {"regex": rf"^{re.escape(c.Infra.PYTEST)}(?:\.|$)"}
        ignores = document.get("ignores")
        delta: t.JsonDict = {
            **document,
            "id": delta_id,
            "files": files,
            "constraints": {"MODULE": {"all": [module, {"not": pytest_module}]}},
        }
        delta.pop("ignores", None)
        if delta_ignores:
            delta["ignores"] = list(delta_ignores)
        return {
            rule_id: {
                **document,
                "ignores": [*(ignores if isinstance(ignores, list) else ()), *files],
            },
            delta_id: delta,
        }

    @staticmethod
    def _read_provider_declaration(config_path: Path) -> t.JsonMapping:
        """Read and parse one provider's codemod config declaration.

        Returns:
            The parsed provider declaration mapping.

        Raises:
            ValueError: If the provider config content is absent.


        """
        state = u.Cli.atomic_read_binary_file_state(config_path, required=True).unwrap()
        if state.content is None:
            msg = f"codemod provider config is absent: {config_path}"
            raise ValueError(msg)
        return FlextInfraUtilitiesCodemodRules._provider_document(
            state.content.decode(c.DEFAULT_ENCODING)
        ).unwrap()

    @staticmethod
    @cache
    def _provider_document(text: str) -> p.Result[t.JsonMapping]:
        """Parse a single provider mapping once per exact current content.

        Returns:
            The native single-document parser's result, including its failure.

        """
        return u.Cli.yaml_parse(text)

    @staticmethod
    def _merge_native_config(
        native_config: t.JsonDict,
        declaration: t.JsonMapping,
        config_path: Path,
    ) -> None:
        """Merge the declaration's non-projected keys into the native config.

        Raises:
            ValueError: If two providers declare conflicting native values.

        """
        projected_inputs = {
            c.Infra.CODEMOD_RULE_DIRS_KEY,
            c.Infra.CODEMOD_UTIL_DIRS_KEY,
            c.Infra.CODEMOD_TEST_CONFIGS_KEY,
            c.Infra.CODEMOD_SCOPE_KEY,
        }
        for key, value in declaration.items():
            if key in projected_inputs:
                continue
            if key in native_config and native_config[key] != value:
                msg = f"native codemod configuration conflicts for {key}: {config_path}"
                raise ValueError(msg)
            native_config[key] = value

    @staticmethod
    def _validated_utility_directories(
        raw_directories: t.JsonValue,
        config_path: Path,
    ) -> tuple[Path, ...]:
        """Validate and resolve one declaration's utility directories.

        Returns:
            The resolved utility directories contained in the provider owner.

        Raises:
            ValueError: If the directories are not a sequence of existing
                paths inside the provider owner.
            TypeError: If codemod utility directories are not a sequence; or if codemod
                utility directory is not a path.

        """
        if not isinstance(raw_directories, Sequence) or isinstance(
            raw_directories, str
        ):
            msg = f"codemod utility directories are not a sequence: {config_path}"
            raise TypeError(msg)
        directories: list[Path] = []
        for relative in raw_directories:
            if not isinstance(relative, str):
                msg = f"codemod utility directory is not a path: {config_path}"
                raise TypeError(msg)
            directory = (config_path.parent / relative).resolve()
            if not directory.is_relative_to(config_path.parent):
                msg = f"codemod utility directory escapes its owner: {directory}"
                raise ValueError(msg)
            if not directory.is_dir():
                msg = f"codemod utility directory is absent: {directory}"
                raise ValueError(msg)
            directories.append(directory)
        return tuple(directories)

    @staticmethod
    @cache
    def _utility_documents(text: str) -> Sequence[t.JsonMapping]:
        """Parse one utility file's documents once per exact content.

        Every provider and stage reads the same packaged utilities; their
        parse is a pure function of the bytes, so one parse serves the process.

        Returns:
            The file's validated documents in stream order.

        """
        return u.Cli.yaml_parse_documents(text).unwrap()

    @staticmethod
    def _admit_utility_documents(
        path: Path,
        global_documents: MutableMapping[tuple[str, str], t.JsonMapping],
    ) -> None:
        """Admit one utility file's documents under a unique identity.

        Raises:
            ValueError: If the utility input is absent or one of its
                documents lacks a unique native identity and language.
            TypeError: If codemod utility lacks native identity/language.

        """
        observed = u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
        if observed.content is None:
            msg = f"codemod utility input is absent: {path}"
            raise ValueError(msg)
        for document in FlextInfraUtilitiesCodemodRules._utility_documents(
            observed.content.decode(c.DEFAULT_ENCODING)
        ):
            identity = document.get("id")
            language = document.get("language")
            if not isinstance(identity, str) or not isinstance(language, str):
                msg = f"codemod utility lacks native identity/language: {path}"
                raise TypeError(msg)
            key = (language, identity)
            if key in global_documents and global_documents[key] != document:
                msg = f"codemod utility identity is ambiguous: {path}:{identity}"
                raise ValueError(msg)
            global_documents[key] = document

    @classmethod
    def _collect_utility_documents(
        cls,
        declaration: t.JsonMapping,
        config_path: Path,
    ) -> MutableMapping[tuple[str, str], t.JsonMapping]:
        """Collect one provider's utility documents by language and identity.

        Returns:
            The provider's utility documents keyed by (language, identity).
            Malformed directories or ambiguous documents fail through the
            validation helpers with ``ValueError``.

        """
        global_documents: MutableMapping[tuple[str, str], t.JsonMapping] = {}
        raw_directories = declaration.get(c.Infra.CODEMOD_UTIL_DIRS_KEY)
        if raw_directories is None:
            return global_documents
        for directory in cls._validated_utility_directories(
            raw_directories, config_path
        ):
            for path in sorted(directory.rglob(f"*{c.Infra.CODEMOD_RULE_SUFFIX}")):
                cls._admit_utility_documents(path, global_documents)
        return global_documents

    @classmethod
    def codemod_provider_utility_rule(
        cls,
        config_path: Path,
        identity: str,
        *,
        snapshot: p.Infra.WorkspaceSnapshot | None = None,
    ) -> t.JsonMapping:
        """Return the native rule of one utility a provider declares.

        Returns:
            The utility document's ``rule`` mapping.

        Raises:
            ValueError: If the provider declares no single such utility.

        """
        rules = cls.codemod_provider_utility_rules(config_path, snapshot=snapshot)
        if identity not in rules:
            msg = f"provider {config_path} declares no single utility {identity}"
            raise ValueError(msg)
        return rules[identity]

    @classmethod
    def codemod_provider_utility_rules(
        cls,
        config_path: Path,
        *,
        snapshot: p.Infra.WorkspaceSnapshot | None = None,
    ) -> Mapping[str, t.JsonMapping]:
        """Return the native rule of every utility a provider declares.

        Returns:
            Each utility's ``rule`` mapping keyed by its identity.

        Raises:
            ValueError: If two utilities share one identity.
            TypeError: If a utility document carries no rule mapping.

        """
        if snapshot is not None:
            observed = snapshot.codemod_utility_catalogs.get(config_path)
            if observed is not None:
                return observed
        rules: dict[str, t.JsonMapping] = {}
        for (_language, declared), document in cls._collect_utility_documents(
            cls._read_provider_declaration(config_path), config_path
        ).items():
            rule = document.get("rule")
            if not isinstance(rule, Mapping):
                msg = f"utility {declared} of {config_path} declares no rule mapping"
                raise TypeError(msg)
            if declared in rules:
                msg = f"provider {config_path} declares utility {declared} twice"
                raise ValueError(msg)
            rules[declared] = rule
        if snapshot is not None:
            snapshot.codemod_utility_catalogs[config_path] = rules
        return rules

    @classmethod
    def _project_provider_utilities(
        cls,
        config_path: Path,
        native_config: t.JsonDict,
        aliases: MutableMapping[Path, t.MutableStrMapping],
        utilities: MutableMapping[str, t.JsonMapping],
        *,
        stable: bool,
    ) -> None:
        """Project one provider's utilities under their stage identities.

        A catalog provider's utilities are qualified by the provider's content
        so two catalogs never collide. The project's generated provider keeps
        its stable ids: they are the project facts every catalog rule of the
        same stage references through ``matches``.

        Raises:
            TypeError: If projected codemod utility is not a mapping.

        """
        declaration = cls._read_provider_declaration(config_path)
        cls._merge_native_config(native_config, declaration, config_path)
        global_documents = cls._collect_utility_documents(declaration, config_path)
        namespace = u.Cli.sha256_content(
            u.Cli.json_dumps(
                [dict(global_documents[key]) for key in sorted(global_documents)],
                sort_keys=True,
            ).unwrap()
        )
        qualified = {
            identity: (
                identity
                if stable
                else u.Cli.sha256_content(namespace + "\0" + identity)
            )
            for _language, identity in global_documents
        }
        aliases[config_path] = qualified
        for document in global_documents.values():
            projected = cls._qualified_global_matches(document, qualified)
            if not isinstance(projected, Mapping):
                msg = "projected codemod utility is not a mapping"
                raise TypeError(msg)
            projected = {**projected, "id": qualified[str(document["id"])]}
            serialized = u.Cli.json_dumps(projected, sort_keys=True).unwrap()
            utilities[u.Cli.sha256_content(serialized)] = projected

    @classmethod
    def _project_rule_document(
        cls,
        rule: p.Infra.CodemodRule,
        documents: MutableMapping[Path, Sequence[t.JsonMapping]],
        aliases: Mapping[Path, t.MutableStrMapping],
        context: tuple[
            Mapping[str, Sequence[str]],
            tuple[Mapping[str, t.JsonMapping], frozenset[str]],
        ],
    ) -> t.JsonMapping:
        """Project one elected rule document under its owning provider aliases.

        A document naming ``in``/``not-in`` file scopes under
        ``metadata.scope`` receives them as its native ``files``/``ignores``.
        Explicit labels remain unchanged. Native metavariable captures,
        including relational anchors, remain part of the complete output.
        Every binding-sensitive utility
        the document references is embedded as a local, the only scope in
        which ast-grep shares the rule's metavariables with it.

        Returns:
            The elected native document with its scoped bindings.

        Raises:
            ValueError: If the rule input is absent, its election is
                ambiguous, or it changed before projection.
            TypeError: If projected codemod rule is not a mapping.

        """
        path = rule.resource.resolve()
        if path not in documents:
            observed = u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
            if observed.content is None:
                msg = f"codemod rule input is absent: {path}"
                raise ValueError(msg)
            documents[path] = u.Cli.yaml_parse_documents(
                observed.content.decode(c.DEFAULT_ENCODING)
            ).unwrap()
        elected = [
            document for document in documents[path] if document.get("id") == rule.id
        ]
        if len(elected) != 1:
            msg = f"elected codemod rule document is ambiguous: {path}:{rule.id}"
            raise ValueError(msg)
        document = elected[0]
        canonical = u.Cli.json_dumps(dict(document), sort_keys=True).unwrap()
        if u.Cli.sha256_content(canonical) != rule.digest:
            msg = f"elected codemod rule changed before projection: {path}:{rule.id}"
            raise ValueError(msg)
        owner = max(
            (config for config in aliases if path.is_relative_to(config.parent)),
            key=lambda config: len(config.parent.parts),
        )
        projected = cls._qualified_global_matches(document, aliases[owner])
        if not isinstance(projected, Mapping):
            msg = f"projected codemod rule is not a mapping: {path}:{rule.id}"
            raise TypeError(msg)
        scopes, (bodies, sensitive) = context
        projected = FlextInfraUtilitiesCodemodScopes.codemod_bound_document(
            projected, bodies, sensitive
        )
        return {
            c.Infra.CODEMOD_RULE_LABELS_KEY: {},
            **FlextInfraUtilitiesCodemodScopes.codemod_scoped_document(
                projected, scopes, rule.id
            ),
        }

    @staticmethod
    def codemod_native_documents_text(
        documents: Sequence[t.JsonMapping],
    ) -> str:
        """Serialize typed mappings as a native JSON-form YAML document stream.

        Returns:
            The exact native document stream.

        Raises:
            ValueError: If no native document was supplied.

        """
        if not documents:
            msg = "native rule document stream must not be empty"
            raise ValueError(msg)
        return (
            c.Infra.CODEMOD_NATIVE_DOCUMENT_SEPARATOR.join(
                u.Cli.json_dumps(dict(document)).unwrap() for document in documents
            )
            + "\n"
        )

    @staticmethod
    def codemod_write_native_documents(
        path: Path,
        documents: Sequence[t.JsonMapping],
        *,
        atomic: bool = True,
    ) -> None:
        """Publish the exact native document stream through the atomic owner."""
        owner = FlextInfraUtilitiesCodemodRules
        text = owner.codemod_native_documents_text(documents)
        if not atomic:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding=c.DEFAULT_ENCODING)
            return
        u.Cli.atomic_write_text_file(path, text).unwrap()

    @classmethod
    def _merge_generated_scopes(
        cls, generated: Sequence[p.Infra.CodemodRuleset]
    ) -> dict[str, list[str]]:
        """Merge file scopes published by the generated providers.

        Returns:
            Project-relative file lists keyed by selector.

        """
        scopes: dict[str, list[str]] = {}
        for ruleset in generated:
            for key, values in FlextInfraUtilitiesCodemodScopes.codemod_stage_scopes(
                ruleset.config
            ).items():
                scopes.setdefault(key, []).extend(values)
        return scopes

    @classmethod
    def codemod_stage_scan_ruleset(
        cls, plan: p.Infra.CodemodRulePlan, destination: Path
    ) -> p.Infra.CodemodRuleset:
        """Project elected documents and scoped utilities into one native scan.

        Absent inputs, conflicting native configuration, ambiguous utility
        identities, and rule drift fail through the validation helpers with
        ``ValueError``.

        ``destination`` is the caller's private staging directory: every
        caller creates it fresh and either reads it back in place or exposes
        it through one directory rename, the atomic commit point. Its
        documents are therefore written plainly, never one atomic replace
        (and fsync) per document.

        Returns:
            The staged native scan ruleset and its projected configuration.

        Raises:
            ValueError: If native rule IDs collide across the elected providers.

        """
        if len({rule.id for rule in plan.rules}) != len(plan.rules):
            msg = "native codemod rule IDs must be unique across providers"
            raise ValueError(msg)
        # The native Rope contracts execute in the semantic engine; this
        # ruleset is ast-grep's, so only syntax rules are projected into it.
        syntax_rules = tuple(
            rule for rule in plan.rules if rule.native_contract is None
        )
        syntax_ids = frozenset(rule.id for rule in syntax_rules)
        rule_directory = destination / c.Infra.CODEMOD_RULE_DIRS_KEY
        utility_directory = destination / c.Infra.CODEMOD_UTIL_DIRS_KEY
        u.Cli.ensure_dir(rule_directory).unwrap()
        u.Cli.ensure_dir(utility_directory).unwrap()
        native_config: t.JsonDict = {}
        aliases: MutableMapping[Path, t.MutableStrMapping] = {}
        documents: MutableMapping[Path, Sequence[t.JsonMapping]] = {}
        utilities: MutableMapping[str, t.JsonMapping] = {}
        generated = [
            ruleset
            for ruleset in plan.rulesets
            if ruleset.provider == c.Infra.CODEMOD_GENERATED_PROVIDER
        ]
        scopes = cls._merge_generated_scopes(generated)
        for ruleset in plan.rulesets:
            if not syntax_ids.intersection(ruleset.rule_ids):
                continue
            cls._project_provider_utilities(
                ruleset.config.resolve(),
                native_config,
                aliases,
                utilities,
                stable=ruleset.provider == c.Infra.CODEMOD_GENERATED_PROVIDER,
            )
        for digest, document in utilities.items():
            cls.codemod_write_native_documents(
                utility_directory / f"{digest}{c.Infra.CODEMOD_RULE_SUFFIX}",
                (document,),
                atomic=False,
            )
        for ruleset in plan.rulesets:
            if not syntax_ids.intersection(ruleset.rule_ids):
                continue
            cls.codemod_catalog_rules(
                ruleset.provider, ruleset.config, documents=documents
            ).unwrap()
        bodies: Mapping[str, t.JsonMapping] = {
            str(document["id"]): rule_body
            for document in utilities.values()
            if not document.get("arguments")
            if isinstance(rule_body := document.get("rule"), Mapping)
        }
        sensitive = FlextInfraUtilitiesCodemodScopes.codemod_binding_sensitive(bodies)
        if syntax_rules:
            cls.codemod_write_native_documents(
                rule_directory / c.Infra.CODEMOD_NATIVE_RULE_BUNDLE_FILENAME,
                tuple(
                    cls._project_rule_document(
                        rule, documents, aliases, (scopes, (bodies, sensitive))
                    )
                    for rule in syntax_rules
                ),
                atomic=False,
            )
        native_config[c.Infra.CODEMOD_RULE_DIRS_KEY] = [rule_directory.name]
        native_config[c.Infra.CODEMOD_UTIL_DIRS_KEY] = [utility_directory.name]
        config_path = destination / c.Infra.CODEMOD_CONFIG_FILENAME
        cls.codemod_write_native_documents(config_path, (native_config,), atomic=False)
        cls.codemod_validate_native_ruleset(
            destination, rule_ids=tuple(rule.id for rule in syntax_rules)
        )
        return m.Infra.CodemodRuleset(
            provider=",".join(plan.provider_order),
            config=config_path,
            rule_ids=tuple(rule.id for rule in syntax_rules),
            fixable_rule_ids=tuple(rule.id for rule in syntax_rules if rule.fixable),
        )

    @classmethod
    def codemod_validate_native_ruleset(
        cls, destination: Path, *, rule_ids: Sequence[str] = ()
    ) -> None:
        """Fail at staging when ast-grep cannot parse the projected ruleset.

        The projection shapes catalog documents into native rules; a shape
        ast-grep refuses must fail here, naming the staged ruleset, instead of
        failing a consumer's scan with no rule attribution. The staged ids are
        passed through so the validation never re-parses the bundle it wrote.

        Raises:
            ValueError: If ast-grep refuses to parse the projected ruleset.

        """
        bundle = (
            destination
            / c.Infra.CODEMOD_RULE_DIRS_KEY
            / c.Infra.CODEMOD_NATIVE_RULE_BUNDLE_FILENAME
        )
        if not bundle.is_file():
            return
        binary = FlextInfraUtilitiesRuntimeOwner.codemod_tool_binary(c.Infra.SG)
        command = FlextInfraUtilitiesBase.ast_grep_scan_command(
            bundle, rule_ids=rule_ids, targets=(".",)
        )
        config_path = bundle.parent.parent
        prefix = "projected codemod ruleset cannot be parsed by ast-grep"
        # The parse probe is scratch, not a derivation: it lives only for
        # this validation and never under the Infra work directory.
        try:
            with tempfile.TemporaryDirectory() as scratch:
                probe = Path(scratch) / f"probe{c.Infra.EXT_PYTHON}"
                u.Cli.atomic_write_text_file(probe, "").unwrap()
                executed = u.Cli.run(
                    (str(binary), *command[1:-1], str(probe)),
                    m.Cli.RunRequest(check=False, cwd=probe.parent),
                )
        except ValueError as exc:
            msg = f"{prefix}: {config_path}: {exc}"
            raise ValueError(msg) from exc
        if executed.failure:
            msg = f"{prefix}: {config_path}: {(executed.error or '').strip()}"
            raise ValueError(msg)
        output = (executed.value.stderr or executed.value.stdout).strip()
        if any(marker in output for marker in c.Infra.CODEMOD_RULESET_PARSE_ERRORS):
            msg = f"{prefix}: {config_path}: {output}"
            raise ValueError(msg)

    @staticmethod
    def project_targets(
        plan: p.Infra.CodemodRulePlan, targets: Sequence[str]
    ) -> Sequence[tuple[Path, Sequence[str]]]:
        """Assign each scan target to its deepest governed project.

        Each project scans in its own native stage: its generated provider
        owns the stable utility ids its catalog rules reference. Targets are
        relative to the shallowest governed project of the plan.

        Returns:
            Every project with targets, deepest first, with its targets.

        """
        projects = sorted(
            plan.project_rule_ids, key=lambda path: len(path.parts), reverse=True
        )
        base = projects[-1]
        owned: dict[Path, list[str]] = {}
        for target in targets:
            owner = next(
                project
                for project in projects
                if project == base
                or Path(target).is_relative_to(project.relative_to(base))
            )
            owned.setdefault(owner, []).append(target)
        return tuple(
            (project, tuple(owned[project])) for project in projects if project in owned
        )

    @staticmethod
    def project_plan(
        plan: p.Infra.CodemodRulePlan,
        project: Path,
        rule_ids: frozenset[str] | None = None,
    ) -> p.Infra.CodemodRulePlan:
        """Restrict a composed plan to one governed project's native stage.

        A stage holds the project's elected rules (optionally narrowed to
        ``rule_ids``) and always its own generated provider, whose stable
        utilities the catalog rules reference through ``matches``; another
        project's generated provider never enters it.

        Returns:
            The one-project plan a single stage and scan consume.

        """
        root = project.resolve()
        elected = frozenset(plan.project_rule_ids[root]) & (
            frozenset(plan.project_rule_ids[root]) if rule_ids is None else rule_ids
        )
        rules = tuple(rule for rule in plan.rules if rule.id in elected)
        rulesets = tuple(
            ruleset.model_copy(
                update={
                    field: tuple(
                        item for item in getattr(ruleset, field) if item in elected
                    )
                    for field in ("rule_ids", "fixable_rule_ids")
                }
            )
            for ruleset in plan.rulesets
            if (
                ruleset.config.resolve().is_relative_to(
                    root
                    / c.Infra.MOD_NATIVE_STAGE_RELATIVE_PATH
                    / c.Infra.CODEMOD_GENERATED_PROVIDER
                )
                if ruleset.provider == c.Infra.CODEMOD_GENERATED_PROVIDER
                else bool(elected.intersection(ruleset.rule_ids))
            )
        )
        return m.Infra.CodemodRulePlan.model_validate({
            "provider_order": (tuple(ruleset.provider for ruleset in rulesets)),
            "rules": (rules),
            "rulesets": (rulesets),
            "project_rule_ids": ({root: tuple(rule.id for rule in rules)}),
            "selected_rule_ids": plan.selected_rule_ids,
            "catalogue_inputs": plan.catalogue_inputs,
        })

    @classmethod
    def _qualified_utility_call(
        cls,
        value: t.JsonValue | t.JsonMapping,
        aliases: Mapping[str, str],
        shadows: frozenset[str],
    ) -> t.JsonValue:
        """Qualify native callees while retaining their argument bindings.

        Returns:
            The same native call with provider-global identities qualified.

        """
        if isinstance(value, str):
            return aliases.get(value, value) if value not in shadows else value
        if isinstance(value, Mapping):
            return {
                (aliases.get(callee, callee) if callee not in shadows else callee): (
                    cls._qualified_global_matches(arguments, aliases, shadows)
                )
                for callee, arguments in value.items()
            }
        return value

    @classmethod
    def _qualified_global_matches(
        cls,
        value: t.JsonMapping | t.JsonValue,
        aliases: Mapping[str, str],
        local_names: frozenset[str] = frozenset(),
    ) -> t.JsonValue:
        """Preserve native local utility shadows while qualifying provider globals.

        Returns:
            The value with provider-global ``matches`` references qualified.

        Raises:
            ValueError: If a qualified global utility conflicts with a
                native local utility.

        """
        if isinstance(value, Mapping):
            local = value.get("utils")
            arguments = value.get("arguments")
            shadows = (
                local_names
                | frozenset(
                    argument for argument in arguments if isinstance(argument, str)
                )
                if isinstance(arguments, list)
                else local_names
            )
            shadows = (
                shadows | frozenset(local) if isinstance(local, Mapping) else shadows
            )
            qualified_aliases = {
                alias for origin, alias in aliases.items() if origin != alias
            }
            if isinstance(local, Mapping) and qualified_aliases.intersection(local):
                msg = "qualified global utility conflicts with a native local utility"
                raise ValueError(msg)
            return {
                key: (
                    item
                    if key == c.Infra.CODEMOD_RULE_METADATA_KEY
                    else cls._qualified_utility_call(item, aliases, shadows)
                    if key == "matches"
                    else cls._qualified_global_matches(item, aliases, shadows)
                )
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [
                cls._qualified_global_matches(item, aliases, local_names)
                for item in value
            ]
        return value

    @classmethod
    def _select_rule_ids(
        cls,
        plan: p.Infra.CodemodRulePlan,
        rule_ids: Sequence[str],
    ) -> p.Result[p.Infra.CodemodRulePlan]:
        if not rule_ids or any(not rule_id.strip() for rule_id in rule_ids):
            return r[p.Infra.CodemodRulePlan].fail(
                "codemod rule selection requires non-empty exact rule IDs",
            )
        selected = frozenset(rule_ids)
        if len(selected) != len(rule_ids):
            return r[p.Infra.CodemodRulePlan].fail(
                "duplicate codemod rule IDs in selection",
            )
        unknown = selected.difference(rule.id for rule in plan.rules)
        if unknown:
            return r[p.Infra.CodemodRulePlan].fail(
                "unknown codemod rule IDs: " + ", ".join(sorted(unknown)),
                error_code=c.ErrorCode.NOT_FOUND,
            )
        # Import-header is the mechanical binding stage of every selected fix,
        # not an independently elected law: a focused run whose fix emits a
        # facade name must still render the header that binds it, or the run
        # publishes code Ruff rejects with F821. The scan binds it only on the
        # files the selection matches (``selected_rule_ids``).
        header_prefix = (
            f"{c.Infra.CODEMOD_IMPORT_HEADER_SHAPE}"
            f"{c.Infra.CODEMOD_GENERATED_ID_SEPARATOR}"
        )
        kept = selected.union(
            rule.id for rule in plan.rules if rule.id.startswith(header_prefix)
        )
        return r[p.Infra.CodemodRulePlan].ok(
            cls.codemod_plan_restricted(plan, kept).model_copy(
                update={"selected_rule_ids": tuple(rule_ids)}
            ),
        )

    @staticmethod
    def codemod_plan_restricted(
        plan: p.Infra.CodemodRulePlan,
        rule_ids: frozenset[str],
    ) -> p.Infra.CodemodRulePlan:
        """Keep only ``rule_ids`` in every view of ``plan``.

        Args:
            plan: The composed rule plan.
            rule_ids: Exact rule IDs that stay planned.

        Returns:
            The plan with its rules, rulesets, provider order and project
            elections restricted to ``rule_ids``. The generated provider's
            ruleset always stays: its utilities and file scopes back the
            authored rules a selection keeps.

        """
        rulesets = tuple(
            ruleset.model_copy(
                update={
                    field: tuple(
                        rule_id
                        for rule_id in getattr(ruleset, field)
                        if rule_id in rule_ids
                    )
                    for field in ("rule_ids", "fixable_rule_ids")
                }
            )
            for ruleset in plan.rulesets
            if ruleset.provider == c.Infra.CODEMOD_GENERATED_PROVIDER
            or any(rule_id in rule_ids for rule_id in ruleset.rule_ids)
        )
        return plan.model_copy(
            update={
                "provider_order": tuple(ruleset.provider for ruleset in rulesets),
                "rules": tuple(rule for rule in plan.rules if rule.id in rule_ids),
                "rulesets": rulesets,
                "project_rule_ids": {
                    project: tuple(rule for rule in rules if rule in rule_ids)
                    for project, rules in plan.project_rule_ids.items()
                },
            }
        )

    @classmethod
    def codemod_compose_rule_plan(
        cls,
        root: Path,
        generated: Mapping[Path, tuple[str, Path] | None],
        *,
        rule_ids: Sequence[str] | None = None,
        snapshot: p.Infra.WorkspaceSnapshot | None = None,
        catalogs: t.Infra.CodemodCatalogLedger,
    ) -> p.Result[p.Infra.CodemodRulePlan]:
        """Compose one repository's catalogs and generated provider.

        An independent plan reads current rule files. A plan with an injected
        snapshot can reuse its already authenticated catalogs. ``generated``
        contains only the selected repository and its materialized provider,
        elected after the catalogs. ``catalogs`` is the caller's read ledger:
        every provider catalog it holds is reused, and every catalog read here
        is recorded with its parsed documents, so compositions sharing one
        ledger elect from one read of each catalog.
        Workspace orchestration visits each repository separately as required
        by ADR-028 Decision 17.

        Returns:
            The resulting ``p.Result[p.Infra.CodemodRulePlan]``.

        """
        resolved_root = root.resolve()
        if set(generated) != {resolved_root}:
            return r[p.Infra.CodemodRulePlan].fail(
                "rule plan requires exactly the selected repository root"
            )
        composed = cls._project_rule_plan(
            resolved_root, generated[resolved_root], snapshot, catalogs
        )
        if composed.failure or rule_ids is None:
            return composed
        return cls._select_rule_ids(composed.value, rule_ids)

    @classmethod
    def _project_rule_plan(
        cls,
        root: Path,
        generated: tuple[str, Path] | None,
        snapshot: p.Infra.WorkspaceSnapshot | None,
        catalogs: t.Infra.CodemodCatalogLedger,
    ) -> p.Result[p.Infra.CodemodRulePlan]:
        """Elect providers against one project's declared runtime dependencies.

        The generated provider is elected last, including utility-only
        providers: its declarations derive from the project's sources of truth.

        Returns:
            The project's applicable rule plan.

        """
        project = cls.project_requirements(root)
        if project.failure:
            return r[p.Infra.CodemodRulePlan].from_failure(project)
        root_name, direct_runtime = project.value
        target_paths = cls.codemod_target_import_paths(root)
        if target_paths.failure:
            return r[p.Infra.CodemodRulePlan].from_failure(target_paths)
        paths = target_paths.value
        indexed = cls._indexed_distributions(paths)
        discovered = cls._indexed_provider_configs(paths)
        runtime_closure = cls.codemod_runtime_closure(direct_runtime, indexed)
        # Universal scope is a fleet law: it applies to every project,
        # the provider's own home repository included. Runtime scope is
        # consumer-targeting (see the provider sgconfig contract), so a
        # distribution never elects itself through its consumers' graph.
        universal_result = cls._providers(
            discovered,
            scope=c.Infra.CODEMOD_SCOPE_UNIVERSAL,
            selected=frozenset(indexed),
        )
        if universal_result.failure:
            return r[p.Infra.CodemodRulePlan].from_failure(universal_result)
        runtime_result = cls._providers(
            discovered,
            scope=c.Infra.CODEMOD_SCOPE_RUNTIME,
            selected=runtime_closure.difference({root_name}),
        )
        if runtime_result.failure:
            return r[p.Infra.CodemodRulePlan].from_failure(runtime_result)
        universal, runtime = universal_result.value, runtime_result.value
        providers: list[tuple[str, Path]] = []
        for name in (
            *cls._provider_order(universal, indexed),
            *cls._provider_order(runtime, indexed),
        ):
            provider_config = universal.get(name) or runtime.get(name)
            if provider_config is None:
                return r[p.Infra.CodemodRulePlan].fail(
                    f"codemod provider disappeared from resolved graph: {name}",
                )
            providers.append((name, provider_config))
        local_config = root / c.Infra.CODEMOD_CONFIG_RELPATH
        if local_config.is_file():
            providers = [
                (name, local_config if name == root_name else provider_config)
                for name, provider_config in providers
            ]
            if all(name != root_name for name, _config in providers):
                providers.append((root_name, local_config))
        if generated is not None:
            providers.append(generated)
        return cls._required_plan(
            cls._compose(
                tuple(providers),
                root_name,
                runtime_closure,
                root,
                partial(cls._provider_catalog, snapshot, catalogs),
            ),
            ast_grep_declared=bool(discovered) or local_config.is_file(),
        )

    @staticmethod
    def _required_plan(
        composed: p.Result[p.Infra.CodemodRulePlan],
        *,
        ast_grep_declared: bool,
    ) -> p.Result[p.Infra.CodemodRulePlan]:
        """Refuse an empty election only when the project declared ast-grep rules.

        Returns:
            The composed plan, or the declared-catalog failure.

        """
        if composed.failure:
            return composed
        if not composed.value.rules and ast_grep_declared:
            return r[p.Infra.CodemodRulePlan].fail(
                "no provider rules discovered", error_code=c.ErrorCode.NOT_FOUND
            )
        return composed

    @staticmethod
    def codemod_rule_filter(rule_ids: Sequence[str]) -> str:
        """Return one exact ast-grep rule-ID filter for an elected ruleset.

        Returns:
            One exact ast-grep rule-ID filter for an elected ruleset.

        Raises:
            ValueError: If codemod rule filter requires at least one rule ID.

        """
        if not rule_ids:
            msg = "codemod rule filter requires at least one rule ID"
            raise ValueError(msg)
        return "^(?:" + "|".join(re.escape(rule_id) for rule_id in rule_ids) + ")$"

    @staticmethod
    def _rule_out_of_scope(
        rule: p.Infra.CodemodRule,
        root_name: str,
        runtime_closure: frozenset[str],
    ) -> bool:
        """Whether one rule's declared distribution excludes this plan.

        A rule that bans a library outside its owning project declares the
        owner's distribution under ``metadata.owner``: the owner's own plan
        never elects it, every other project's plan does. A rule that binds
        only the consumers of a facade declares that distribution under
        ``metadata.consumers_of``: a plan elects it only when the facade is in
        the project's runtime closure, so the facade itself and the projects
        below it never do. A partitioned rule is never elected as authored:
        each project's generated provider renders its per-group documents.

        Returns:
            The resulting ``bool``.

        """
        if rule.partitioned:
            return True
        if rule.owner is not None and canonicalize_name(rule.owner) == root_name:
            return True
        return (
            rule.consumers_of is not None
            and canonicalize_name(rule.consumers_of) not in runtime_closure
        )

    @staticmethod
    def _existing_rule_conflict(
        previous: p.Infra.CodemodRule,
        rule: p.Infra.CodemodRule,
        provider: str,
    ) -> str | None:
        """Return the conflict message when a selected rule id clashes.

        Returns:
            The resulting ``str | None``.

        """
        if previous.provider == provider:
            return f"duplicate codemod rule id in {provider}: {rule.id}"
        if previous.digest != rule.digest:
            return (
                "conflicting codemod rule id "
                f"{rule.id}: {previous.provider}:{previous.resource} "
                f"({previous.digest}) != {rule.provider}:{rule.resource} "
                f"({rule.digest})"
            )
        return None

    @staticmethod
    def _infra_catalog_key() -> tuple[str, Path]:
        """Identify the packaged catalog as a ``(provider, config)`` key.

        Returns:
            The packaged provider name and its resolved catalog config.

        """
        return (
            canonicalize_name(c.Infra.PKG_INFRA_UNDERSCORE),
            (
                FlextInfraConfig.ssot_config_dir().parent
                / c.Infra.CODEMOD_CONFIG_RELPATH
            ).resolve(),
        )

    @classmethod
    def codemod_infra_catalog(
        cls, snapshot: p.Infra.WorkspaceSnapshot
    ) -> p.Result[t.Infra.CodemodCatalogRead]:
        """Read the packaged catalog once per snapshot.

        The snapshot holds the only read: rule plans and every catalog
        renderer of that snapshot share it.

        Returns:
            The packaged catalog's rules and parsed documents.

        """
        provider, catalog = cls._infra_catalog_key()
        return cls._read_catalog(snapshot.codemod_catalogs, provider, catalog)

    @classmethod
    def _read_catalog(
        cls,
        reads: t.Infra.CodemodCatalogLedger,
        provider: str,
        provider_config: Path,
    ) -> p.Result[t.Infra.CodemodCatalogRead]:
        """Serve one catalog from ``reads``, reading and recording it once.

        Returns:
            The catalog's rules and parsed documents.

        """
        key = (provider, provider_config.resolve())
        observed = reads.get(key)
        if observed is None:
            documents: dict[Path, Sequence[t.JsonMapping]] = {}
            parsed = cls.codemod_catalog_rules(
                provider, provider_config, documents=documents
            )
            if parsed.failure:
                return r[t.Infra.CodemodCatalogRead].from_failure(parsed)
            observed = reads[key] = (parsed.value, documents)
        return r[t.Infra.CodemodCatalogRead].ok(observed)

    @classmethod
    def _provider_catalog(
        cls,
        snapshot: p.Infra.WorkspaceSnapshot | None,
        catalogs: t.Infra.CodemodCatalogLedger,
        provider: str,
        provider_config: Path,
    ) -> p.Result[Sequence[p.Infra.CodemodRule]]:
        """Read one provider's catalog once for this composition.

        Returns:
            The provider's rules: the packaged catalog from the injected
            snapshot's single read, every other catalog from the caller's
            ledger, read once from current bytes and recorded there.

        """
        key = (provider, provider_config.resolve())
        from_snapshot = snapshot is not None and key == cls._infra_catalog_key()
        read = (
            cls.codemod_infra_catalog(snapshot)
            if from_snapshot
            else cls._read_catalog(catalogs, provider, provider_config)
        )
        if read.failure:
            return r[Sequence[p.Infra.CodemodRule]].from_failure(read)
        if from_snapshot:
            catalogs[key] = read.value
        return r[Sequence[p.Infra.CodemodRule]].ok(read.value[0])

    @classmethod
    def _provider_ruleset(
        cls,
        source: tuple[str, Path],
        parsed: p.Result[Sequence[p.Infra.CodemodRule]],
        selected: MutableMapping[str, p.Infra.CodemodRule],
        root_name: str,
        runtime_closure: frozenset[str],
    ) -> p.Result[Sequence[p.Infra.CodemodRuleset]]:
        """Elect one provider's rules into its zero-or-one ruleset sequence.

        Returns:
            The resulting ``p.Result[Sequence[p.Infra.CodemodRuleset]]``.

        """
        provider, provider_config = source
        if parsed.failure:
            return r[Sequence[p.Infra.CodemodRuleset]].from_failure(parsed)
        elected: list[str] = []
        fixable: list[str] = []
        for rule in parsed.value:
            if cls._rule_out_of_scope(rule, root_name, runtime_closure):
                continue
            previous = selected.get(rule.id)
            if previous is not None:
                conflict = cls._existing_rule_conflict(previous, rule, provider)
                if conflict is not None:
                    return r[Sequence[p.Infra.CodemodRuleset]].fail(conflict)
                continue
            selected[rule.id] = rule
            elected.append(rule.id)
            if rule.fixable:
                fixable.append(rule.id)
        if not elected and provider != c.Infra.CODEMOD_GENERATED_PROVIDER:
            return r[Sequence[p.Infra.CodemodRuleset]].ok(())
        return r[Sequence[p.Infra.CodemodRuleset]].ok(
            (
                m.Infra.CodemodRuleset(
                    provider=provider,
                    config=provider_config,
                    rule_ids=tuple(elected),
                    fixable_rule_ids=tuple(fixable),
                ),
            ),
        )

    @classmethod
    def _compose(
        cls,
        providers: Sequence[tuple[str, Path]],
        root_name: str,
        runtime_closure: frozenset[str],
        root: Path,
        catalog: Callable[[str, Path], p.Result[Sequence[p.Infra.CodemodRule]]],
    ) -> p.Result[p.Infra.CodemodRulePlan]:
        """Elect every provider rule once, honouring each rule's declared scope.

        An empty election is a valid plan: the caller decides whether the
        project declared any rule engine that must have produced rules.

        Returns:
            The resulting ``p.Result[p.Infra.CodemodRulePlan]``.

        """
        selected: MutableMapping[str, p.Infra.CodemodRule] = {}
        rulesets: list[p.Infra.CodemodRuleset] = []
        provider_order: list[str] = []
        for provider, provider_config in providers:
            if provider in provider_order:
                return r[p.Infra.CodemodRulePlan].fail(
                    f"codemod provider declared more than once: {provider}",
                )
            provider_order.append(provider)
            ruleset = cls._provider_ruleset(
                (provider, provider_config),
                catalog(provider, provider_config),
                selected,
                root_name,
                runtime_closure,
            )
            if ruleset.failure:
                return r[p.Infra.CodemodRulePlan].from_failure(ruleset)
            rulesets.extend(ruleset.value)
        return r[p.Infra.CodemodRulePlan].ok(
            m.Infra.CodemodRulePlan.model_validate({
                "provider_order": (tuple(provider_order)),
                "rules": (tuple(selected.values())),
                "rulesets": (tuple(rulesets)),
                "project_rule_ids": ({root.resolve(): tuple(selected)}),
            }),
        )

    @classmethod
    def codemod_catalog_rules(
        cls,
        provider: str,
        config: Path,
        *,
        documents: MutableMapping[Path, Sequence[t.JsonMapping]] | None = None,
    ) -> p.Result[Sequence[p.Infra.CodemodRule]]:
        """Read every validated catalog declaration before execution election.

        Returns:
            The resulting ``p.Result[Sequence[p.Infra.CodemodRule]]``.

        """
        parsed_config = FlextInfraUtilitiesCodemodRules._provider_document(
            config.read_text(encoding=c.DEFAULT_ENCODING),
        )
        if parsed_config.failure:
            return r[Sequence[p.Infra.CodemodRule]].from_failure(parsed_config)
        raw_dirs = parsed_config.value.get(c.Infra.CODEMOD_RULE_DIRS_KEY)
        if not isinstance(raw_dirs, Sequence) or isinstance(raw_dirs, str):
            return r[Sequence[p.Infra.CodemodRule]].fail(
                f"codemod config ruleDirs must be a sequence: {config}",
            )
        sources: list[tuple[Path, str]] = []
        config_root = config.parent.resolve()
        for raw_dir in raw_dirs:
            if not isinstance(raw_dir, str) or not raw_dir.strip():
                return r[Sequence[p.Infra.CodemodRule]].fail(
                    f"codemod config has invalid ruleDirs entry: {config}",
                )
            rule_dir = (config_root / raw_dir).resolve()
            if not rule_dir.is_relative_to(config_root):
                return r[Sequence[p.Infra.CodemodRule]].fail(
                    f"codemod ruleDirs escapes provider root: {rule_dir}",
                )
            if not rule_dir.is_dir():
                return r[Sequence[p.Infra.CodemodRule]].fail(
                    f"codemod ruleDirs entry is missing: {rule_dir}",
                )
            sources.extend(cls._catalog_file_sources(rule_dir))
        # The memo key must not depend on the composed class that calls it.
        cached = FlextInfraUtilitiesCodemodRules._cached_rules(provider, tuple(sources))
        if documents is not None and cached.success:
            documents.update(cached.value[1])
        return (
            r[Sequence[p.Infra.CodemodRule]].from_failure(cached)
            if cached.failure
            else r[Sequence[p.Infra.CodemodRule]].ok(cached.value[0])
        )

    @staticmethod
    def _catalog_file_sources(rule_dir: Path) -> list[tuple[Path, str]]:
        """Authenticate live catalog bytes before selecting the parsed-rule memo.

        Fully consume the native stream before decoding. Its descriptor owner
        preserves path, identity and read failures without unused file receipts.

        Returns:
            Authenticated source text in deterministic resource order.

        """
        sources: list[tuple[Path, str]] = []
        for resource in sorted(rule_dir.rglob("*.yml")):
            if any(
                part.startswith("_") for part in resource.relative_to(rule_dir).parts
            ):
                continue
            with closing(u.Cli.atomic_iter_binary_file(resource)) as chunks:
                content = b"".join(chunks)
            sources.append((resource, content.decode(c.DEFAULT_ENCODING)))
        return sources

    @classmethod
    @cache
    def _cached_rules(
        cls,
        provider: str,
        sources: tuple[tuple[Path, str], ...],
    ) -> p.Result[
        tuple[
            Sequence[p.Infra.CodemodRule],
            Mapping[Path, Sequence[t.JsonMapping]],
        ]
    ]:
        """Reuse a provider's rules in memory by exact resource content.

        The same content-keyed entry retains the parsed documents by reference for
        native projection. Callers still read current bytes before selecting it.
        A new process builds its own catalog; no Infra cache is read or written.

        Returns:
            Validated rules and their original parsed document inventory.

        """
        result = r[
            tuple[
                Sequence[p.Infra.CodemodRule],
                Mapping[Path, Sequence[t.JsonMapping]],
            ]
        ]
        documents: MutableMapping[Path, Sequence[t.JsonMapping]] = {}
        for resource, text in sources:
            loaded = u.Cli.yaml_parse_documents(text)
            if loaded.failure:
                return result.from_failure(loaded)
            documents[resource] = loaded.value
        parsed = cls._parse_rules(provider, sources, documents=documents)
        if parsed.failure:
            return result.from_failure(parsed)
        return result.ok((parsed.value, documents))

    @classmethod
    def _validated_rule_identity(
        cls,
        parsed_rule: t.JsonMapping,
        resource: Path,
    ) -> p.Result[tuple[str, str, tuple[int, ...]]]:
        """Validate the rule id, canonical form and declared finding receipt.

        Returns:
            The rule id with its canonical JSON and declared receipt, or the
            first validation failure.

        """
        rule_id = parsed_rule.get("id")
        if not isinstance(rule_id, str) or not rule_id.strip():
            return r[tuple[str, str, tuple[int, ...]]].fail(
                f"ast-grep rule document missing id: {resource}",
            )
        canonical = u.Cli.json_dumps(
            dict(parsed_rule),
            sort_keys=True,
        )
        if canonical.failure:
            return r[tuple[str, str, tuple[int, ...]]].from_failure(canonical)
        declared = cls._declared_expected(parsed_rule)
        if declared.failure:
            return r[tuple[str, str, tuple[int, ...]]].fail(
                f"{declared.error}: {resource}",
            )
        return r[tuple[str, str, tuple[int, ...]]].ok(
            (rule_id, canonical.value, declared.value),
        )

    @classmethod
    def _validated_document_rule(
        cls,
        provider: str,
        resource: Path,
        parsed_rule: t.JsonMapping,
    ) -> p.Result[p.Infra.CodemodRule]:
        """Validate one parsed rule document and build its rule record.

        Returns:
            The resulting ``p.Result[p.Infra.CodemodRule]``.

        """
        identity = cls._validated_rule_identity(parsed_rule, resource)
        if identity.failure:
            return r[p.Infra.CodemodRule].from_failure(identity)
        rule_id, canonical_json, declared_receipt = identity.value
        metadata = parsed_rule.get(c.Infra.CODEMOD_RULE_METADATA_KEY)
        declared_metadata: t.JsonMapping = (
            metadata if isinstance(metadata, Mapping) else {}
        )
        detector = parsed_rule.get("rule")
        negative = detector.get("not") if isinstance(detector, Mapping) else None
        alternatives = negative.get("any") if isinstance(negative, Mapping) else None
        module_absence = (
            isinstance(detector, Mapping)
            and str(parsed_rule["language"]).casefold() == "python"
            and set(detector) == {"kind", "not"}
            and detector.get("kind") == "module"
            and isinstance(negative, Mapping)
            and (
                (set(negative) == {"has"} and isinstance(negative.get("has"), Mapping))
                or (
                    set(negative) == {"any"}
                    and isinstance(alternatives, list)
                    and bool(alternatives)
                    and all(
                        isinstance(item, Mapping)
                        and set(item) == {"has"}
                        and isinstance(item.get("has"), Mapping)
                        for item in alternatives
                    )
                )
            )
        )
        payload = u.Cli.json_dumps({
            "id": rule_id,
            "digest": u.Cli.sha256_content(canonical_json),
            "provider": provider,
            "resource": str(resource),
            "fixable": parsed_rule.get("fix") is not None,
            "owned_path_suffix": declared_metadata.get("owned_path_suffix"),
            "message": parsed_rule.get("message", ""),
            "module_absence": module_absence,
            "expected": declared_receipt[0] if declared_receipt else None,
            "owner": declared_metadata.get(
                c.Infra.CODEMOD_RULE_OWNER_KEY,
            ),
            "consumers_of": declared_metadata.get(
                c.Infra.CODEMOD_RULE_CONSUMERS_OF_KEY,
            ),
            "enforce": declared_metadata.get(c.Infra.CODEMOD_RULE_ENFORCE_KEY, []),
            "disabled": parsed_rule.get(c.Infra.CODEMOD_RULE_SEVERITY_KEY)
            == c.Infra.CODEMOD_RULE_SEVERITY_OFF,
            "partitioned": isinstance(
                scope := declared_metadata.get(c.Infra.CODEMOD_SCOPE_METADATA_KEY),
                Mapping,
            )
            and c.Infra.CODEMOD_SCOPE_PARTITION_KEY in scope,
            "partition_of": declared_metadata.get(c.Infra.CODEMOD_PARTITION_OF_KEY),
            "relocation": declared_metadata.get(
                c.Infra.CODEMOD_RULE_RELOCATION_KEY,
            ),
        })
        return payload.map(m.Infra.CodemodRule.model_validate_json)

    @classmethod
    def _parse_rules(
        cls,
        provider: str,
        sources: tuple[tuple[Path, str], ...],
        *,
        documents: Mapping[Path, Sequence[t.JsonMapping]] | None = None,
    ) -> p.Result[Sequence[p.Infra.CodemodRule]]:
        """Validate one provider's rule documents from their exact text.

        Returns:
            The provider's validated rules, in resource and document order.

        """
        rules: list[p.Infra.CodemodRule] = []
        for resource, text in sources:
            parsed_documents = (
                r[Sequence[t.JsonMapping]].ok(documents[resource])
                if documents is not None
                else u.Cli.yaml_parse_documents(text)
            )
            if parsed_documents.failure:
                return r[Sequence[p.Infra.CodemodRule]].from_failure(parsed_documents)
            for payload in parsed_documents.value:
                validated = cls._validated_document_rule(provider, resource, payload)
                if validated.failure:
                    return r[Sequence[p.Infra.CodemodRule]].from_failure(validated)
                rules.append(validated.value)
        return r[Sequence[p.Infra.CodemodRule]].ok(tuple(rules))

    @staticmethod
    def _declared_expected(
        document: Mapping[str, t.JsonValue],
    ) -> p.Result[tuple[int, ...]]:
        """Read one rule's declared finding-count receipt from its metadata.

        The receipt is the same contract the sed-by-list phase already owns
        (``ModTextRule.expected``): a rule that declares how many findings it
        must produce turns a silent drift — a guard that stopped matching, a
        pattern that started over-matching — into a loud failure. ast-grep
        rejects unknown top-level keys, so the declaration lives under the
        ``metadata`` mapping it does accept. Absence is the empty tuple: a
        declared `expected: 0` is a real receipt ("this rule must never match
        again") and must not collapse into "no receipt declared".

        Returns:
            The resulting ``p.Result[tuple[int, ...]]``.

        """
        metadata = document.get(c.Infra.CODEMOD_RULE_METADATA_KEY)
        if metadata is None:
            return r[tuple[int, ...]].ok(())
        if not isinstance(metadata, Mapping):
            return r[tuple[int, ...]].fail(
                "ast-grep rule metadata must be a mapping",
            )
        expected = metadata.get(c.Infra.CODEMOD_TEXT_KEY_EXPECTED)
        if expected is None:
            return r[tuple[int, ...]].ok(())
        if not isinstance(expected, int) or isinstance(expected, bool) or expected < 0:
            return r[tuple[int, ...]].fail(
                "ast-grep rule expected receipt must be a non-negative integer",
            )
        return r[tuple[int, ...]].ok((expected,))


__all__: list[str] = ["FlextInfraUtilitiesCodemodRules"]
