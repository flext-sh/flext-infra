"""Verify CI publishes the declared tool caches and consumers only restore.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from collections.abc import MutableMapping
from pathlib import Path

from tests import FlextInfraTestRunner, c, config, m, t, tm, u


class TestsFlextInfraCiToolCacheReuse:
    """A cold tool cache must not be recomputed on every run."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_ci_reuses_and_saves_the_declared_tool_caches() -> None:
        """Test ci reuses and saves the declared tool caches."""
        spec = u.Tests.Ci.workflow_spec(
            dist="mcb",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches("0.12.0-dev"),
        )
        steps = u.Tests.Ci.ci_job_steps(u.Tests.render_ci_workflow(spec))
        named: MutableMapping[str, t.JsonMapping] = {}
        for step in steps:
            name = step.get("name")
            if isinstance(name, str):
                named[name] = step
        cache = config.Infra.codegen.github_actions["cache"]
        clean = config.Infra.codegen.make.clean
        manifests = {
            "Mise tools": (
                "mise-cache",
                ["~/.local/share/mise/*", "!~/.local/share/mise/shims"],
            ),
            "tool caches": (
                "tool-cache",
                [
                    *(
                        name
                        for name in clean.cache_dirs
                        if name not in clean.analysis_cache_dirs
                    ),
                    "~/.cache/uv/*",
                    "!~/.cache/uv/git-v*",
                    "~/.cache/uv/git-v*/db",
                ],
            ),
            "analysis caches": (
                "analysis-cache",
                [
                    *clean.analysis_cache_dirs,
                    config.Infra.codegen.make.testmon_cache.database_filename,
                    config.Infra.codegen.make.testmon_cache.config_receipts_directory,
                ],
            ),
        }
        for label, (scope, paths) in manifests.items():
            restore = named[f"Restore {label}"]
            save = named[f"Save {label}"]
            tm.that(restore["id"], eq=scope)
            tm.that(restore["uses"], eq=f"{cache.repository}/restore@{cache.version}")
            tm.that(save["uses"], eq=f"{cache.repository}/save@{cache.version}")
            restore_with = u.Cli.json_as_mapping(restore["with"])
            save_with = u.Cli.json_as_mapping(save["with"])
            if scope == "analysis-cache":
                # Analysis state is per commit, restored by its lock prefix.
                tm.that(
                    str(restore_with["key"]),
                    has=str(restore_with["restore-keys"]).strip(),
                )
            else:
                tm.that(list(restore_with), lacks="restore-keys")
            tm.that(str(restore_with["path"]).split(), eq=paths)
            tm.that(save_with["path"], eq=restore_with["path"])
            tm.that(
                save_with["key"],
                eq="${{ steps." + scope + ".outputs.cache-primary-key }}",
            )
            key = str(restore_with["key"])
            tm.that(key, has=["runner.os", "runner.arch", "mise.lock", ".mise.toml"])
            if scope == "mise-cache":
                tm.that(key, lacks=["pyproject.toml", "uv.lock"])
            else:
                tm.that(key, has=["pyproject.toml", "uv.lock", spec.python_version])
        tm.that(steps[-1], eq=named["Prune superseded caches"])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_only_manual_base_ci_writes_tool_caches() -> None:
        """Only a manual CI run on the base saves the tool caches.

        Every such run saves, failed ones included (operator order
        2026-12-13); the next run validates what it restores. The analysis
        cache is per commit and saved by every run of every ref.
        """
        codegen = config.Infra.codegen
        branch = codegen.branch_policy.integration_branch
        spec = u.Tests.Ci.workflow_spec(
            dist="cache-writer",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch=branch,
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches(branch),
        )
        rendered = u.Tests.render_ci_workflow(spec)
        document = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            tm.ok(u.Cli.yaml_parse(rendered)),
        )
        triggers = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            document[c.ParserBooleanToken.ON]
        )
        tm.that(triggers, has="workflow_dispatch")
        tm.that(triggers, lacks=["push", "schedule"])
        cache = codegen.github_actions["cache"]
        steps = u.Tests.Ci.ci_job_steps(rendered)
        saves = [
            step
            for step in steps
            if str(step.get("uses", "")).startswith(f"{cache.repository}/save@")
        ]
        tm.that(len(saves), eq=3)
        analysis = " ".join(str(saves[-1]["if"]).split())
        tm.that(analysis.startswith("${{ always() && "), eq=True)
        tm.that(analysis, lacks=["github.event_name", "success()"])
        for scope, save in zip(("mise-cache", "tool-cache"), saves[:2], strict=True):
            condition = " ".join(str(save["if"]).split())
            tm.that(condition.startswith("${{ always() && "), eq=True)
            tm.that(
                condition,
                lacks=["success()", "!cancelled()", "push", "pull_request", "schedule"],
            )
            workflow = f"{c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH}/ci.yml"
            tm.that(
                condition,
                has=[
                    "github.event_name == 'workflow_dispatch'",
                    (
                        "github.workflow_ref == format('{0}/" + workflow + "@{1}', "
                        "github.repository, github.ref)"
                    ),
                    "inputs.ref == ''",
                    f"github.ref_name == '{branch}'",
                    f"steps.{scope}.outcome == 'success'",
                    f"steps.{scope}.outputs.cache-hit != 'true'",
                    f"steps.{scope}.outputs.cache-primary-key != ''",
                ],
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "workflow",
        ["docs.yml.j2", "release-plan.yml.j2", "release.yml.j2"],
    )
    def test_consumer_workflows_only_restore_tool_caches(workflow: str) -> None:
        """A cold lock must not make Docs and Release compete with CI."""
        codegen = config.Infra.codegen
        spec = u.Tests.Ci.workflow_spec(
            dist="cache-consumer",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="dev",
            ci_trigger_branches=("dev", "main"),
        )
        template = (
            u.Infra.codegen_templates_root(codegen)
            / "base"
            / c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH
            / workflow
        )
        rendered = tm.ok(u.Cli.template_render(template, spec))
        cache = codegen.github_actions["cache"]
        tm.that(rendered, has=["id: mise-cache", "id: tool-cache"])
        tm.that(rendered, has=f"{cache.repository}/restore@{cache.version}")
        tm.that(rendered, lacks=[f"{cache.repository}/save@", "id: analysis-cache"])

    @staticmethod
    def test_ci_validates_evicts_and_prunes_its_caches() -> None:
        """CI heals and bounds its caches without manual work.

        A corrupt restored Testmon database is dropped before use. Failed
        setup can evict only returned IDs matching its restored key and ref.
        Native pruning runs before saving and superseded entries of the same
        ref are deleted after saving.
        """
        codegen = config.Infra.codegen
        spec = u.Tests.Ci.workflow_spec(
            dist="cache-lifecycle",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch=codegen.branch_policy.integration_branch,
            ci_trigger_branches=(),
        )
        steps = u.Tests.Ci.ci_job_steps(u.Tests.render_ci_workflow(spec))
        named = {str(step.get("name", "")): step for step in steps}
        order = list(named)
        validate = named["Validate analysis caches"]
        tm.that(str(validate["run"]), has=["PRAGMA quick_check", "rm -rf"])
        tm.that(
            str(validate["run"]),
            has=codegen.make.testmon_cache.database_filename,
        )
        evict = named["Evict caches that failed setup"]
        tm.that(str(evict["if"]), has=["failure()", "outcome == 'failure'"])
        tm.that(
            str(evict["run"]),
            has=[
                "--method GET",
                '--raw-field "key=${key}"',
                '--raw-field "ref=${GITHUB_REF}"',
                "--paginate",
                '[ "${cache_ref}" = "${GITHUB_REF}" ]',
                '[ "${matched_key}" = "${key}" ]',
                "--method DELETE",
                '"repos/${REPOSITORY}/actions/caches/${id}"',
            ],
            lacks=["actions/caches?key=", "--all"],
        )
        prune = named["Prune tool caches before saving"]
        tm.that(str(prune["run"]), has=["uv cache prune --ci", "mise prune --yes"])
        superseded = named["Prune superseded caches"]
        tm.that(str(superseded["run"]), has=["select(.key != ", "--method DELETE"])
        tm.that(
            order.index("Restore analysis caches"),
            lt=order.index("Validate analysis caches"),
        )
        tm.that(
            order.index("Evict caches that failed setup"),
            lt=order.index("Save Mise tools"),
        )
        tm.that(
            order.index("Save analysis caches"),
            lt=order.index("Prune superseded caches"),
        )

    @staticmethod
    def _execute(
        tmp_path: Path, script: str, gh: str, env: t.StrMapping
    ) -> tuple[bool, tuple[str, ...]]:
        """Run one rendered script against a ``gh`` that logs each deletion.

        Returns:
            Whether the script succeeded, and the endpoints it deleted in order.

        """
        deletions = tmp_path / "deletions"
        deletions.touch()
        u.Tests.write_executable(
            tmp_path / "bin" / "gh",
            "#!/usr/bin/env bash\n"
            'case " $* " in *" DELETE "*) '
            f'echo "${{!#}}" >> "{deletions}"; exit 0;; esac\n'
            f"{gh}",
        )
        executed = tm.ok(
            u.Cli.run(
                ("bash", "-ec", script),
                m.Cli.RunRequest(
                    check=False,
                    cwd=tmp_path,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                    env={
                        **env,
                        "PATH": os.pathsep.join((
                            str(tmp_path / "bin"),
                            os.environ["PATH"],
                        )),
                        "REPOSITORY": "owner/name",
                    },
                ),
            )
        )
        return (
            u.Cli.process_succeeded(executed.outcome),
            tuple(deletions.read_text(encoding="utf-8").splitlines()),
        )

    def test_superseded_prune_deletes_entries_of_every_page(
        self, tmp_path: Path
    ) -> None:
        """An entry past the first page of the listing is deleted too."""
        spec = u.Tests.Ci.workflow_spec(
            dist="cache-pages",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch=config.Infra.codegen.branch_policy.integration_branch,
            ci_trigger_branches=(),
        )
        prune = next(
            step
            for step in u.Tests.Ci.ci_job_steps(u.Tests.render_ci_workflow(spec))
            if step.get("name") == "Prune superseded caches"
        )
        succeeded, deleted = self._execute(
            tmp_path,
            str(prune["run"]),
            'echo first\ncase " $* " in *" --paginate "*) echo second;; esac\n',
            {
                "REF": "refs/heads/work",
                "ANALYSIS_CACHE_PREFIX": "analysis-",
                "ANALYSIS_CACHE_KEY": "analysis-new",
            },
        )
        tm.that(succeeded, eq=True)
        tm.that(
            deleted,
            eq=(
                "repos/owner/name/actions/caches/first",
                "repos/owner/name/actions/caches/second",
            ),
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("retention_days", "accepted"),
        [("7", True), ("9999", True), ("-7", False), ("", False), ("999999", False)],
    )
    def test_maintenance_prune_refuses_an_invalid_retention(
        self, tmp_path: Path, retention_days: str, *, accepted: bool
    ) -> None:
        """A refused retention deletes nothing; a recent entry survives prune."""
        codegen = config.Infra.codegen
        spec = u.Tests.Ci.workflow_spec(
            dist="cache-maintenance",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch=codegen.branch_policy.integration_branch,
            ci_trigger_branches=(),
        )
        template = (
            u.Infra.codegen_templates_root(codegen)
            / "base"
            / c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH
            / "cache-maintenance.yml.j2"
        )
        document = u.Cli.json_as_mapping(
            tm.ok(u.Cli.yaml_parse(tm.ok(u.Cli.template_render(template, spec))))
        )
        job = u.Cli.json_as_mapping(u.Cli.json_as_mapping(document["jobs"])["maintain"])
        step = u.Cli.json_as_mapping(u.Cli.json_as_sequence(job["steps"])[0])
        succeeded, deleted = self._execute(
            tmp_path,
            str(step["run"]),
            'case "$*" in *"page=1&"*) '
            "printf '1\\trefs/pull/1/merge\\tkey-a\\t1\\t%s\\n' "
            '"$(date -u +%Y-%m-%dT%H:%M:%SZ)";; esac\n',
            {
                "ACTION": "prune",
                "RETENTION_DAYS": retention_days,
                "RUNNER_TEMP": str(tmp_path),
                "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
            },
        )
        tm.that(succeeded, eq=accepted)
        tm.that(deleted, eq=())
