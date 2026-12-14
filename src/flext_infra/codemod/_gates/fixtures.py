"""Rule fixture staging, validation, and snapshot regeneration for codemods.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import flext_infra
from flext_infra import c, m, p, r, t, u
from flext_infra.codemod._gates import FlextInfraModGateRunner
from flext_infra.codemod.snapshot_reconciler import FlextInfraCodemodSnapshotReconciler


class FlextInfraModGateFixtures(FlextInfraModGateRunner):
    """Require active coverage before accepting a rule fixture set."""

    @classmethod
    def validate_rule_fixtures(
        cls,
        root: Path,
        rules: Sequence[Path],
        *,
        rule_ids: Sequence[str] = (),
    ) -> p.Result[bool]:
        """Execute selected native cases and compare their committed projections.

        Returns:
            Acceptance only after every selected case and snapshot is verified.

        """
        preview = cls.refresh_rule_snapshots(
            root, rules, apply=False, rule_ids=rule_ids
        )
        if preview.failure:
            return r[bool].from_failure(preview)
        if preview.value:
            return r[bool].fail(
                "native rule snapshot drift: " + "; ".join(preview.value)
                + f"; {c.Infra.CODEMOD_SNAPSHOT_REFRESH_HINT}"
            )
        return r[bool].ok(value=True)

    @classmethod
    def refresh_rule_snapshots(
        cls,
        root: Path,
        rules: Sequence[Path],
        *,
        apply: bool,
        rule_ids: Sequence[str] = (),
    ) -> p.Result[Sequence[str]]:
        """Plan native fixture projections and publish only explicitly owned effects.

        Returns:
            Created, updated and removed snapshots, without writes in preview.

        """
        result = r[Sequence[str]]
        if not rules:
            return (
                result.fail("selected native fixture IDs have no catalog")
                if rule_ids else result.ok(())
            )
        try:
            plans, inputs = cls._snapshot_plans(root.resolve(), rules, rule_ids)
        except (OSError, ValueError, TypeError) as exc:
            return result.fail(str(exc), exception=exc)
        verified = u.Cli.atomic_verify_binary_file_states(inputs)
        if verified.failure:
            return result.from_failure(verified)
        changed = tuple(
            plan for plan in plans if plan.before.content != plan.desired_content
        )
        if apply:
            governed = frozenset(u.Infra.governed_project_roots(root))
            for plan in changed:
                if (
                    not plan.path.is_relative_to(root.resolve())
                    or plan.project not in governed
                ):
                    return result.fail(f"snapshot owner is not governed: {plan.path}")
            for plan in changed:
                if plan.desired_content is None:
                    published = u.Cli.atomic_delete_binary_file_guarded(plan.before)
                else:
                    published = u.Cli.atomic_write_binary_file_guarded(
                        plan.before, plan.desired_content,
                        permission_mode=plan.desired_mode,
                    )
                if published.failure:
                    return result.from_failure(published)
        return result.ok(tuple(
            f"{'removed' if plan.desired_content is None else 'created' if plan.before.content is None else 'updated'} {plan.path}"
            for plan in changed
        ))

    @classmethod
    def _snapshot_plans(
        cls, root: Path, resources: Sequence[Path], rule_ids: Sequence[str]
    ) -> tuple[tuple[p.Infra.CodegenFilePlan, ...], tuple[p.Cli.AtomicFileState, ...]]:
        """Capture catalogs, execute fixtures and form guarded snapshot effects.

        Returns:
            Desired snapshot files and every authenticated policy input.

        Raises:
            ValueError: If selection is unknown, duplicated or lacks executed cases.

        """
        selected = frozenset(rule_ids)
        if len(selected) != len(rule_ids) or any(not item.strip() for item in selected):
            raise ValueError("native fixture selection requires unique exact IDs")
        inputs: list[p.Cli.AtomicFileState] = []
        catalogs: dict[Path, p.Infra.RopeContractRules] = {}
        known: set[str] = set()
        packaged = (
            flext_infra.config.ssot_config_dir().parent
            / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH
        ).resolve()
        for resource in dict.fromkeys(path.absolute() for path in resources):
            owner = None if resource == packaged else u.Infra.project_root(resource)
            if resource != packaged and owner is None:
                raise ValueError(f"native fixture catalog has no project owner: {resource}")
            catalog, state = u.Infra.declared_contract_catalog(resource, owner)
            inputs.append(state)
            identities = [rule.id for rule in catalog.rules]
            if len(set(identities)) != len(identities) or known.intersection(identities):
                raise ValueError(f"ambiguous native fixture rule identity: {resource}")
            known.update(identities)
            catalogs[resource] = catalog
        if selected.difference(known):
            raise ValueError(
                "unknown native fixture rule IDs: " + ", ".join(sorted(selected-known))
            )
        plans: list[p.Infra.CodegenFilePlan] = []
        directory_rules: dict[Path, dict[str, p.Infra.RopeContractRule]] = {}
        elected_directories: set[Path] = set()
        for resource, catalog in catalogs.items():
            elected_catalog = not selected or any(
                rule.id in selected for rule in catalog.rules
            )
            directories = FlextInfraCodemodSnapshotReconciler.fixture_directories(
                resource.parent, require_tests=elected_catalog
            )
            for directory in directories.test_dirs:
                directory_rules.setdefault(directory, {}).update(
                    (rule.id, rule) for rule in catalog.rules
                )
                if elected_catalog:
                    elected_directories.add(directory)
        coverage: dict[str, set[bool]] = {}
        with flext_infra.FlextInfra().rope_workspace(root) as workspace:
            for directory in sorted(elected_directories):
                declared = directory_rules[directory]
                elected = {
                    rule.id: rule for rule in declared.values()
                    if not selected or rule.id in selected
                }
                projections = cls._directory_projections(
                    workspace, directory, elected, inputs, coverage
                )
                snapshot_dir = directory / c.Infra.CODEMOD_SNAPSHOT_DIRNAME
                if snapshot_dir.is_symlink():
                    raise ValueError(f"snapshot directory must not be a symlink: {snapshot_dir}")
                desired = {
                    snapshot_dir / f"{identity}{c.Infra.CODEMOD_SNAPSHOT_SUFFIX}":
                    u.Cli.yaml_dump_str({"id": identity, "snapshots": cases}).encode(c.DEFAULT_ENCODING)
                    for identity, cases in projections.items()
                }
                existing = {
                    path for path in snapshot_dir.glob(f"*{c.Infra.CODEMOD_SNAPSHOT_SUFFIX}")
                    if not selected
                    or path.name.removesuffix(c.Infra.CODEMOD_SNAPSHOT_SUFFIX) in selected
                    or path.name.removesuffix(c.Infra.CODEMOD_SNAPSHOT_SUFFIX) not in declared
                }
                for path in sorted(existing | desired.keys()):
                    before = u.Cli.atomic_read_binary_file_state(path).unwrap()
                    plans.append(m.Infra.CodegenFilePlan(
                        project=u.Infra.project_root(directory) or root,
                        path=path, before=before,
                        desired_content=desired.get(path),
                        desired_mode=(
                            before.mode if before.mode is not None else 0o644
                        ) if path in desired else None,
                    ))
        missing = (selected or known).difference(coverage)
        if missing:
            raise ValueError("native rules have no executed fixtures: " + ", ".join(sorted(missing)))
        unilateral = tuple(
            identity for identity in sorted(selected or known)
            if coverage[identity] != {False, True}
        )
        if unilateral:
            raise ValueError(
                "native repairs require valid and invalid fixtures: "
                + ", ".join(unilateral)
            )
        return tuple(plans), tuple(inputs)

    @classmethod
    def _directory_projections(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        directory: Path,
        rules: Mapping[str, p.Infra.RopeContractRule],
        inputs: list[p.Cli.AtomicFileState],
        coverage: dict[str, set[bool]],
    ) -> dict[str, t.JsonDict]:
        """Execute only elected IDs from the declared native fixture directory.

        Returns:
            Independently executed source cases keyed by exact rule identity.

        Raises:
            ValueError: If a source case has no distinct native contract verdict.

        """
        projections: dict[str, t.JsonDict] = {}
        for path in sorted(directory.glob(f"*{c.Infra.CODEMOD_RULE_SUFFIX}")):
            state = u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
            inputs.append(state)
            if state.content is None:
                raise ValueError(f"native fixture disappeared: {path}")
            for document in u.Cli.yaml_parse_documents(state.content.decode(c.DEFAULT_ENCODING)).unwrap():
                identity = document.get("id")
                if not isinstance(identity, str) or identity not in rules:
                    continue
                fixture = u.Cli.config_decode(document, m.Infra.CodemodRuleFixture, source_path=path)
                if not fixture.valid and not fixture.invalid:
                    raise ValueError(f"native rule fixture has no cases: {path}")
                if fixture.file.is_absolute() or ".." in fixture.file.parts:
                    raise ValueError(f"native fixture source escapes its repository: {fixture.file}")
                owner = rules[identity].owner_root or workspace.repository_root
                source_path = (owner / fixture.file).resolve()
                if not source_path.is_relative_to(owner):
                    raise ValueError(f"native fixture source escapes its repository: {fixture.file}")
                for source, invalid in (
                    *((source, False) for source in fixture.valid),
                    *((source, True) for source in fixture.invalid),
                ):
                    edits = u.Infra.plan_contract_rules(
                        workspace, {source_path: source}, (rules[identity],)
                    ).unwrap()
                    if bool(edits) != invalid:
                        raise ValueError(f"{path}: {identity} {'invalid' if invalid else 'valid'} fixture disagrees with the native owner: {source!r}")
                    coverage.setdefault(identity, set()).add(invalid)
                    if invalid:
                        if len(edits) != 1 or edits[0].file_path != source_path or edits[0].retire_file:
                            raise ValueError(f"{path}: fixture requires its complete multi-file native contract")
                        snapshots = projections.setdefault(identity, {})
                        if source in snapshots:
                            raise ValueError(f"{path}: duplicate native fixture case for {identity}")
                        snapshots[source] = {"fixed": edits[0].updated_source}
        return projections


__all__: list[str] = ["FlextInfraModGateFixtures"]
