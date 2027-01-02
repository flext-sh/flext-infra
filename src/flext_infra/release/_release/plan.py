"""Release plan phase: the next version, derived only from Git and its titles.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from itertools import batched
from pathlib import Path
from typing import ClassVar

from flext_infra import c, config, m, p, r, u
from flext_infra.release._release import FlextInfraReleaseReleasePublish


class FlextInfraReleaseReleasePlan(FlextInfraReleaseReleasePublish):
    """Decide the release and prove no version changed outside the protocol."""

    _LOG_FORMAT: ClassVar[tuple[str, ...]] = ("-z", "--format=%P%x00%s%x00%b")
    "NUL-delimited parents, subject and body keep commit text out of the framing."

    def phase_plan(
        self, ctx: p.Infra.ReleasePhaseDispatchConfig
    ) -> p.Result[p.Infra.ReleasePlan]:
        """Derive the next version and record it as the plan receipt.

        Returns:
            The resulting ``p.Result[p.Infra.ReleasePlan]``.

        """
        root = ctx.repository_root
        if ctx.pr_title and not c.Infra.CONVENTIONAL_SUBJECT_RE.match(ctx.pr_title):
            return r[p.Infra.ReleasePlan].fail(
                "pull-request title must follow Conventional Commits "
                f"(type(scope)!: description): {ctx.pr_title!r}",
            )
        guard = self._guard_version_change(root, ctx.version)
        if guard.failure:
            return r[p.Infra.ReleasePlan].from_failure(guard)
        plan = self._requested_target(ctx).flat_map(
            lambda target: (
                self._requested_plan(root, ctx.version, target)
                if target
                else self._derive_plan(root, ctx.version)
            )
        )
        if plan.failure:
            return plan
        admitted = self._guard_maintenance_line(root, plan.value)
        if admitted.failure:
            return r[p.Infra.ReleasePlan].from_failure(admitted)
        written = u.Cli.json_write(
            self._release_dir(root) / c.Infra.RELEASE_PLAN_FILENAME,
            plan.value.model_dump(mode="json", exclude_computed_fields=True),
            m.Cli.JsonWriteOptions(sort_keys=True),
        )
        if written.failure:
            return r[p.Infra.ReleasePlan].from_failure(written)
        self.logger.info(
            "release_plan",
            current=plan.value.current,
            next=plan.value.next,
            bump=str(plan.value.bump),
            releasable=plan.value.releasable,
        )
        return plan

    def _requested_target(
        self, ctx: p.Infra.ReleasePhaseDispatchConfig
    ) -> p.Result[str]:
        """Name the version asked for now, else the one the open lane holds.

        A run that asks for a version replaces the held one; a landed one is no
        longer newer than the declared version.

        Returns:
            The version, or ``""`` when the plan is derived.

        """
        if ctx.target_version:
            return r[str].ok(ctx.target_version)
        root = ctx.repository_root
        lane = m.Infra.GitRemoteBranchRequest(
            repo_root=root, branch=c.Infra.RELEASE_BRANCH
        )
        return (
            self
            ._integration_branch(root)
            .flat_map(
                lambda base: u.Infra.git_lane_trailer(
                    lane, base, c.Infra.RELEASE_REQUEST_TRAILER
                )
            )
            .flat_map(
                lambda held: (
                    u.Infra.version_is_newer(held, ctx.version).map(
                        lambda newer: held if newer else ""
                    )
                    if held
                    else r[str].ok("")
                )
            )
        )

    @classmethod
    def _guard_maintenance_line(
        cls,
        root: Path,
        plan: p.Infra.ReleasePlan,
    ) -> p.Result[bool]:
        """Reject every out-of-line candidate before publishing its receipt.

        Returns:
            Admission or a diagnostic retaining the derived semantic bump.

        """
        policy = cls._release_policy(root)
        if policy.failure:
            return r[bool].from_failure(policy)
        line = policy.value.maintenance_line
        if line is not None:
            candidate = u.Infra.parse_semver(plan.next)
            if candidate.failure:
                return r[bool].from_failure(candidate)
            if candidate.value[:2] != line:
                return r[bool].fail(
                    f"release maintenance line violation in {root}: "
                    f"allowed={line[0]}.{line[1]}.x current={plan.current} "
                    f"previous_tag={plan.previous_tag} candidate={plan.next} "
                    f"bump={plan.bump} merges={plan.merges!r}; "
                    "semantic bumps are not clamped to the maintenance line",
                )
        return r[bool].ok(value=True)

    @staticmethod
    def _release_policy(root: Path) -> p.Result[p.Infra.ReleasePolicySpec]:
        """Read the release policy of the authenticated containing workspace.

        Returns:
            The workspace policy, or the repository policy for a standalone checkout.

        """
        result_type = r[p.Infra.ReleasePolicySpec]
        owner = u.Infra.git_repository_root(m.Infra.GitRepoRequest(repo_root=root))
        if owner.failure:
            return result_type.from_failure(owner)
        workspace = owner.value.repository_root.resolve()
        if workspace != root.resolve():
            members = u.Infra.git_submodule_declarations(workspace)
            if members.failure:
                return result_type.from_failure(members)
            if not any(
                (workspace / member.path).resolve() == root.resolve()
                for member in members.value
            ):
                return result_type.fail(
                    f"release policy root is not a declared workspace member: {root}",
                )
        document = u.Infra.load_config_document_inputs(
            workspace,
            filename=c.Infra.INFRA_CONFIG_FILENAME,
        )
        if document.failure:
            return result_type.from_failure(document)
        try:
            return result_type.ok(
                u.Cli.config_decode(
                    u.json_mapping_adapter().validate_python(
                        u.Cli.json_walk_path(
                            document.value.values, ("Infra", "release")
                        )
                    ),
                    m.Infra.ReleasePolicySpec,
                )
            )
        except m.ValidationError as exc:
            return result_type.fail(str(exc))

    @classmethod
    def _derive_plan(cls, root: Path, current: str) -> p.Result[p.Infra.ReleasePlan]:
        """Apply the protocol's decision rules to the repository state.

        Returns:
            The resulting ``p.Result[p.Infra.ReleasePlan]``.

        """
        tagged = cls._tag_and_history(root, current)
        if tagged.failure:
            return r[p.Infra.ReleasePlan].from_failure(tagged)
        latest, history = tagged.value
        if latest != c.Infra.TAG_FORMAT.format(version=current) and any(
            u.Infra.release_subject(subject, current) for subject in history
        ):
            return cls._untagged_release_plan(root, latest, current)
        development = u.Infra.is_development_version(current)
        if development.failure:
            return r[p.Infra.ReleasePlan].from_failure(development)
        # A pre-release segment is kept: ``0.12.0`` is ahead of ``v0.12.0rc2``.
        ahead = (
            u.Infra.version_is_newer(
                current,
                latest.removeprefix(c.Infra.TAG_PREFIX),
            )
            if latest
            else r[bool].ok(value=True)
        )
        if ahead.failure:
            return r[p.Infra.ReleasePlan].from_failure(ahead)
        if development.value or ahead.value:
            # A first release or a version declared beyond the last tag was
            # decided when it was written: the titles merged since the tag are
            # not consulted. It ships as declared, and a development version
            # does not ship.
            return r[p.Infra.ReleasePlan].ok(
                m.Infra.ReleasePlan(
                    current=current,
                    next=current,
                    bump=c.Infra.VersionBump.NONE,
                    previous_tag=latest or None,
                    declared=not development.value,
                ),
            )
        return cls._bump_plan(root, current, latest)

    @classmethod
    def _requested_plan(
        cls,
        root: Path,
        current: str,
        target: str,
    ) -> p.Result[p.Infra.ReleasePlan]:
        """Plan the version the operator asks for, which only moves forward.

        Returns:
            The plan for the requested ``-dev``, ``-rc`` or final version.

        """
        tagged = cls._tag_and_history(root, current)
        if tagged.failure:
            return r[p.Infra.ReleasePlan].from_failure(tagged)
        latest = tagged.value[0]
        newer = (
            u.Infra
            .parse_semver(current)
            .flat_map(lambda _: u.Infra.parse_semver(target))
            .flat_map(lambda _: u.Infra.version_is_newer(target, current))
        )
        if newer.failure:
            return r[p.Infra.ReleasePlan].from_failure(newer)
        if not newer.value:
            return r[p.Infra.ReleasePlan].fail(
                f"requested version {target} does not follow the declared "
                f"{current} in {root}",
            )
        return cls._subjects(root, latest, merges_only=True).map(
            lambda merges: m.Infra.ReleasePlan(
                current=current,
                next=target,
                bump=c.Infra.VersionBump.NONE,
                previous_tag=latest or None,
                merges=merges,
                declared=True,
            ),
        )

    @classmethod
    def _untagged_release_plan(
        cls,
        root: Path,
        latest: str,
        current: str,
    ) -> p.Result[p.Infra.ReleasePlan]:
        """Plan around a merged release commit whose tag does not exist.

        Returns:
            The awaiting-tag plan, or a patch past a superseded version.

        """
        superseded = cls._release_superseded(root, latest, current)
        if superseded.failure:
            return r[p.Infra.ReleasePlan].from_failure(superseded)
        # Work landed after the untagged release commit: that version never
        # shipped, so the next release steps past it. Otherwise the release
        # commit awaits its tag and nothing is bumped. Its notes already list
        # the merges it contains, so only the later ones are reported.
        merges: tuple[str, ...] = ()
        bump = c.Infra.VersionBump.NONE
        if superseded.value:
            subjects = cls._release_commit(root, latest, current).flat_map(
                lambda commit: cls._subjects(root, commit, merges_only=True)
            )
            if subjects.failure:
                return r[p.Infra.ReleasePlan].from_failure(subjects)
            merges = tuple(
                subject
                for subject in subjects.value
                if not u.Infra.release_subject(subject, current)
            )
            bump = c.Infra.VersionBump.PATCH
        return u.Infra.bump_version(current, bump).map(
            lambda next_version: m.Infra.ReleasePlan(
                current=current,
                next=next_version,
                bump=bump,
                previous_tag=latest or None,
                merges=merges,
            ),
        )

    @staticmethod
    def _release_commit(root: Path, latest: str, current: str) -> p.Result[str]:
        """Find the commit that last wrote the notes of ``current``.

        Every rerun of the release lane adopts the base and commits the notes
        again, so the newest commit of the lane lists the most. The merge that
        landed it is skipped: a pull request merged after that last commit is
        outside the notes, and the next ones report it. A squash keeps no lane
        commit, so one that reached the base between the last notes and the
        squash is not reported.

        Returns:
            The commit id, or the failure when no commit carries the subject.

        """
        log = u.Cli.run(
            [
                c.Infra.GIT,
                "log",
                "--topo-order",
                "--no-merges",
                "--format=%H %s",
                f"{latest}..{c.Infra.GIT_HEAD}" if latest else c.Infra.GIT_HEAD,
            ],
            m.Cli.RunRequest(cwd=root),
        )
        if log.failure:
            return r[str].from_failure(log)
        for line in log.value.stdout.splitlines():
            commit, _, subject = line.partition(" ")
            if u.Infra.release_subject(subject, current):
                return r[str].ok(commit)
        return r[str].fail(f"no commit in {root} carries the release of {current}")

    @classmethod
    def _release_superseded(
        cls,
        root: Path,
        latest: str,
        current: str,
    ) -> p.Result[bool]:
        """Whether work landed on the integration line after the release commit.

        Only the first-parent line counts: CI's synthetic pull-request merge
        carries the release commit off that line, or sits above it as a test
        merge that lands nothing, and neither supersedes the release.

        Returns:
            True when a landed commit follows the untagged release commit.

        """
        log = u.Cli.run(
            [
                c.Infra.GIT,
                "log",
                "--first-parent",
                *cls._LOG_FORMAT,
                f"{latest}..{c.Infra.GIT_HEAD}" if latest else c.Infra.GIT_HEAD,
            ],
            m.Cli.RunRequest(cwd=root),
        ).map(lambda output: cls._record_subjects(output.stdout))
        if log.failure:
            return r[bool].from_failure(log)
        subjects = log.value
        position = next(
            (
                index
                for index, subject in enumerate(subjects)
                if u.Infra.release_subject(subject, current)
            ),
            None,
        )
        return r[bool].ok(position is not None and position > 0)

    @classmethod
    def _tag_and_history(
        cls,
        root: Path,
        current: str,
    ) -> p.Result[tuple[str, Sequence[str]]]:
        """Resolve the latest merged release tag and the subjects since it.

        Why: CI plans on the pull request's synthetic merge commit, so the
        merged release commit is looked up in the whole history since the tag.
        The listing glob demands a digit after the prefix: foreign tag
        namespaces that only collide with it (cycle-control markers like
        ``val<date>t<hhmm>``) are excluded at the source, so ``latest`` can
        never name one.

        Returns:
            The resulting ``(latest_tag, subjects)`` pair.

        """
        result_type = r[tuple[str, Sequence[str]]]
        tags = u.Cli.run(
            [
                c.Infra.GIT,
                "tag",
                "--merged",
                c.Infra.GIT_HEAD,
                "--list",
                c.Infra.TAG_FORMAT.format(version="[0-9]*"),
            ],
            m.Cli.RunRequest(cwd=root),
        ).map(lambda output: output.stdout.strip())
        if tags.failure:
            return result_type.from_failure(tags)
        selected = u.Infra.latest_release_tag(tuple(tags.value.splitlines()))
        if selected.failure:
            return result_type.from_failure(selected)
        latest = selected.value
        if latest:
            stale = u.Infra.version_is_newer(
                latest.removeprefix(c.Infra.TAG_PREFIX),
                current,
            )
            if stale.failure:
                return result_type.from_failure(stale)
            if stale.value:
                return result_type.fail(
                    f"declared current version {current} in {root} is older than "
                    f"latest merged release {latest}; refusing a release downgrade",
                )
        history = cls._subjects(root, latest, merges_only=False)
        if history.failure:
            return result_type.from_failure(history)
        return result_type.ok((latest, history.value))

    @classmethod
    def _bump_plan(
        cls,
        root: Path,
        current: str,
        latest: str,
    ) -> p.Result[p.Infra.ReleasePlan]:
        """Derive the bump from the merge titles since the last release tag.

        Returns:
            The resulting release plan.

        """
        merges = cls._subjects(root, latest, merges_only=True)
        if merges.failure:
            return r[p.Infra.ReleasePlan].from_failure(merges)
        policy = cls._release_policy(root)
        if policy.failure:
            return r[p.Infra.ReleasePlan].from_failure(policy)
        if policy.value.finalize_maintenance:
            bump = r[c.Infra.VersionBump].ok(c.Infra.VersionBump.PATCH)
        else:
            bump = u.Infra.plan_bump(merges.value, policy.value.bump_types)
        if bump.failure:
            return r[p.Infra.ReleasePlan].from_failure(bump)
        return u.Infra.bump_version(current, bump.value).map(
            lambda next_version: m.Infra.ReleasePlan(
                current=current,
                next=next_version,
                bump=bump.value,
                previous_tag=latest,
                merges=tuple(merges.value),
            ),
        )

    @classmethod
    def _guard_version_change(cls, root: Path, version: str) -> p.Result[bool]:
        """Reject a pyproject version that differs from the integration base.

        The only legitimate diff is the protocol's release commit, looked up in
        the whole base..HEAD range: CI checks out a synthetic merge commit and
        an open release lane may carry integration merges above it.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        resolved = cls._integration_base(root)
        if resolved.failure:
            return r[bool].from_failure(resolved)
        base_oid, head_oid = resolved.value
        if base_oid == head_oid:
            return r[bool].ok(value=True)
        base = (
            u.Cli
            .run(
                [c.Infra.GIT, "show", f"{base_oid}:{c.PYPROJECT_FILENAME}"],
                m.Cli.RunRequest(cwd=root),
            )
            .map(lambda output: output.stdout.strip())
            .flat_map(u.Infra.project_version_from_text)
        )
        if base.failure:
            return r[bool].from_failure(base)
        base_version = base.value
        subjects = cls._subjects(root, base_oid, merges_only=False)
        if subjects.failure:
            return r[bool].from_failure(subjects)
        if base_version == version or any(
            u.Infra.release_subject(subject, version) for subject in subjects.value
        ):
            return r[bool].ok(value=True)
        subject = c.Infra.RELEASE_COMMIT_SUBJECT.format(version=version)
        return r[bool].fail(
            f"{c.PYPROJECT_FILENAME} version changed outside the release "
            f"protocol: {base_version} -> {version} (HEAD {head_oid[:12]} "
            f"carries no {subject!r}); run `make release-version "
            f"TARGET_VERSION={version}` instead",
        )

    @classmethod
    def _integration_base(cls, root: Path) -> p.Result[tuple[str, str]]:
        """Resolve the merge base against the published integration branch.

        Returns:
            The resulting ``(base_oid, head_oid)`` pair.

        """
        result_type = r[tuple[str, str]]
        branch = cls._integration_branch(root)
        if branch.failure:
            return result_type.from_failure(branch)
        base = u.Cli.run(
            [
                c.Infra.GIT,
                "merge-base",
                f"{c.Infra.GIT_ORIGIN}/{branch.value}",
                c.Infra.GIT_HEAD,
            ],
            m.Cli.RunRequest(cwd=root),
        ).map(lambda output: output.stdout.strip())
        head = u.Cli.run(
            [c.Infra.GIT, "rev-parse", c.Infra.GIT_HEAD], m.Cli.RunRequest(cwd=root)
        ).map(lambda output: output.stdout.strip())
        if base.failure or head.failure:
            return result_type.from_failure(base if base.failure else head)
        return result_type.ok((base.value.strip(), head.value.strip()))

    @staticmethod
    def _integration_branch(root: Path) -> p.Result[str]:
        """Resolve the integration branch this repository releases from.

        The repository's own declaration (``repository.integration.branch``
        in its codegen layers) wins over the workspace policy line: a consumer
        integrating on ``dev`` releases from ``dev``, never from the fleet line.

        Returns:
            The resulting ``p.Result[str]``.

        """
        return u.Infra.resolve_integration_branch(
            root,
            policy_branch=config.Infra.codegen.branch_policy.integration_branch,
        )

    @classmethod
    def _titles_without_notes(
        cls,
        root: Path,
        plan: p.Infra.ReleasePlan,
        base: str,
    ) -> p.Result[str]:
        """Titles of the merged pull requests that brought no note of their own.

        A project that keeps no notes lists every title.

        Returns:
            One title per line.

        """
        if not (root / c.Infra.RELEASE_NOTES_CONFIG).is_file():
            return r[str].ok("\n".join(plan.merges))
        return cls._subjects(
            root,
            plan.previous_tag or "",
            merges_only=True,
            head=base,
            adding=c.Infra.RELEASE_NOTES_DIRECTORY,
        ).map(
            # Counted, not matched: two pull requests may share one title and
            # only one of them bring a note.
            lambda noted: "\n".join((Counter(plan.merges) - Counter(noted)).elements())
        )

    @classmethod
    def _subjects(
        cls,
        root: Path,
        since: str,
        *,
        merges_only: bool,
        head: str = c.Infra.GIT_HEAD,
        adding: str = "",
    ) -> p.Result[tuple[str, ...]]:
        """Return commit subjects reachable from ``head`` since ``since``.

        ``adding`` keeps only the commits that add a file under that directory.

        Follow the integration line for pull-request titles. A squash has
        one parent and GitHub's PR-number suffix. A regular merge has
        multiple parents. Merges inside a lane (base adoption, lane-to-lane) are not
        releases and stay out. GitHub's default merge message puts the
        pull-request title in the body under a ``Merge pull request #N``
        subject; the title is read there, so a repository left on that
        default still states its release information.

        Returns:
            Commit subjects reachable from HEAD since ``since``.

        """
        log = u.Cli.run(
            [
                c.Infra.GIT,
                "log",
                *(("--first-parent",) if merges_only else ()),
                *cls._LOG_FORMAT,
                *(("--diff-filter=A",) if adding else ()),
                f"{since}..{head}",
                *(("--", adding) if adding else ()),
            ],
            m.Cli.RunRequest(cwd=root),
        )
        return log.map(
            lambda output: cls._record_subjects(output.stdout, merges_only=merges_only)
        )

    @staticmethod
    def _record_subjects(text: str, *, merges_only: bool = False) -> tuple[str, ...]:
        """Return one subject per log record, a default merge by its body title.

        Returns:
            The subjects in log order, excluding blanks and synthetic CI merges.

        """
        if not text:
            return ()
        subjects: list[str] = []
        fields = text.removesuffix("\0").split("\0")
        for parents, raw_subject, body in batched(fields, 3, strict=True):
            subject = raw_subject.strip()
            if (
                merges_only
                and " " not in parents
                and not c.Infra.PULL_REQUEST_SUFFIX_RE.search(subject)
            ):
                continue
            if c.Infra.PULL_REQUEST_TEST_MERGE_SUBJECT_RE.match(subject):
                continue
            if c.Infra.PULL_REQUEST_MERGE_SUBJECT_RE.match(subject):
                title = next(
                    (line.strip() for line in body.splitlines() if line.strip()),
                    "",
                )
                subject = title or subject
            if subject:
                subjects.append(subject)
        return tuple(subjects)


__all__: list[str] = ["FlextInfraReleaseReleasePlan"]
