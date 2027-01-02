"""Release orchestration service: one repository, one phase, one typed result.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, override

from flext_infra import c, m, p, r, settings, t, u
from flext_infra.release import FlextInfraReleaseRelease


class FlextInfraReleaseOrchestrator(
    FlextInfraReleaseRelease,
    m.Infra.ReleaseOptions,
):
    """Run one phase of the release protocol against the repository root.

    The version lives only in ``pyproject.toml``; the protocol derives every
    change from merged pull-request titles and is its sole writer.
    """

    conform_collaborators: Annotated[
        t.Port[p.Infra.CodegenConformPorts] | None,
        m.Field(
            exclude=True,
            description=(
                "Docs port bound by the FlextInfra facade; the settling "
                "conform fails before any effect without it"
            ),
        ),
    ] = None
    release_forge: Annotated[
        t.Port[p.Infra.ReleaseForge] | None,
        m.Field(
            exclude=True,
            description=(
                "Release forge port bound by the FlextInfra facade; the "
                "publish phase fails before any effect without it"
            ),
        ),
    ] = None

    def codegen_conform_collaborators(self) -> p.Infra.CodegenConformPorts | None:
        """Return the capabilities already bound to this release invocation.

        Returns:
            The exact supplied ports, including explicit absence.

        """
        return self.conform_collaborators

    def _plan_title(self) -> p.Result[str]:
        """Bind a token-created release request to the live forge title.

        Returns:
            The event title, or the authenticated title on release dispatch.

        """
        if (
            self.phase != c.Infra.ReleasePhase.PLAN
            or self.pr_title
            or settings.Infra.github_actions != c.ParserBooleanToken.TRUE
        ):
            return r[str].ok(self.pr_title)
        if settings.Infra.github_ref_name != c.Infra.RELEASE_BRANCH:
            return r[str].fail("Missing pull request title outside the release branch")
        if self.release_forge is None:
            return r[str].fail("Release plan requires a release forge")
        head = u.Infra.git_rev_parse(
            m.Infra.GitCommitishRequest(repo_root=self.root, commitish=c.Infra.GIT_HEAD)
        )
        if head.failure:
            return r[str].from_failure(head)
        return self.release_forge.release_forge_pr_title(self.root, head.value.oid)

    @override
    def execute(self) -> p.Result[bool]:
        """Resolve the declared version once and dispatch the selected phase.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        current = u.Infra.current_workspace_version(self.root)
        if current.failure:
            return r[bool].from_failure(current)
        title = self._plan_title()
        if title.failure:
            return r[bool].from_failure(title)
        ctx = m.Infra.ReleasePhaseDispatchConfig(
            phase=self.phase,
            repository_root=self.root,
            version=current.value,
            tag=c.Infra.TAG_FORMAT.format(version=current.value),
            project_names=self.project_names or (),
            dry_run=self.effective_dry_run,
            index=self.index,
            pr_title=title.value,
            target_version=self.target_version,
        )
        self.logger.info(
            "release_phase_started",
            phase=str(ctx.phase),
            current=ctx.version,
        )
        return self._run_phase(ctx)

    def _run_phase(self, ctx: p.Infra.ReleasePhaseDispatchConfig) -> p.Result[bool]:
        """Dispatch the resolved release context to its phase owner.

        Returns:
            The outcome of the selected phase.

        """
        match ctx.phase:
            case c.Infra.ReleasePhase.PLAN:

                def planned(_plan: p.Infra.ReleasePlan) -> bool:
                    return True

                return self.phase_plan(ctx).map(planned)
            case c.Infra.ReleasePhase.VERSION:
                return self.phase_version(ctx)
            case c.Infra.ReleasePhase.TAG:
                return self.phase_tag(ctx)
            case c.Infra.ReleasePhase.BUILD:
                return self.phase_build(ctx)
            case c.Infra.ReleasePhase.PUBLISH:
                return self.phase_publish(ctx, self.release_forge)

    def phase_version(self, ctx: p.Infra.ReleasePhaseDispatchConfig) -> p.Result[bool]:
        """Open or update the release pull request for the planned version.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        root = ctx.repository_root
        plan = self._held_request(ctx).flat_map(lambda held: self.phase_plan(ctx, held))
        if plan.failure:
            return r[bool].from_failure(plan)
        if not plan.value.releasable:
            self.logger.info("release_version_none", current=ctx.version)
        if not plan.value.releasable or ctx.dry_run:
            return r[bool].ok(value=True)
        exists = u.Cli.run(
            [c.Infra.GIT, "tag", "-l", plan.value.tag], m.Cli.RunRequest(cwd=root)
        ).map(lambda output: output.stdout.strip())
        if exists.failure:
            return r[bool].from_failure(exists)
        if exists.value.strip():
            return r[bool].fail(f"release tag already exists: {plan.value.tag}")
        target = self._integration_branch(root).flat_map(
            lambda branch: u.Infra.read_project_metadata_result(root).map(
                lambda metadata: (branch, metadata.project.name)
            )
        )
        if target.failure:
            return r[bool].from_failure(target)
        branch, name = target.value
        published = u.Infra.git_publish_lane(
            m.Infra.GitLaneRequest(
                repo_root=root,
                branch=c.Infra.RELEASE_BRANCH,
                base=branch,
                subject=c.Infra.RELEASE_COMMIT_SUBJECT.format(version=plan.value.next),
                body_file=self._release_dir(root, plan.value.tag)
                / c.Infra.RELEASE_PULL_REQUEST_BODY_FILENAME,
                trailer=(
                    f"{c.Infra.RELEASE_REQUEST_TRAILER}: {ctx.target_version}"
                    if ctx.target_version
                    else ""
                ),
            ),
            lambda: self._stamp_release(ctx, plan.value, branch),
            replay={
                c.Infra.UV_LOCK_FILENAME: lambda content: u.Infra.render_release_lock(
                    content, name, plan.value.next
                ),
            },
        )
        if published.success:
            self.logger.info("release_version_pull_request", version=plan.value.next)
        return published

    def _held_request(self, ctx: p.Infra.ReleasePhaseDispatchConfig) -> p.Result[str]:
        """Read what the open lane was asked for, while it is still ahead.

        A run that asks for a version replaces it; a landed one is no longer
        newer than the declared version.

        Returns:
            The held version, or ``""`` when the plan is derived.

        """
        if ctx.target_version:
            return r[str].ok("")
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

    def _project_release_version(
        self, root: Path, version: str, base: str
    ) -> p.Result[bool]:
        """Stamp the manifest and its documentation before the native relock.

        Releases must preserve the admitted dependencies and tooling. Full
        conformance and dependency resolution belong to separate operations.

        Returns:
            The guarded publisher outcome or the original planning failure.

        """
        ports = self.codegen_conform_collaborators()
        if ports is None:
            return r[bool].fail("release requires the facade-wired docs planner")
        metadata = u.Infra.read_project_metadata_result(root)
        if metadata.failure:
            return r[bool].from_failure(metadata)
        name = metadata.value.project.name
        manifest = u.Infra.project_version_plan(root, version)
        if manifest.failure:
            return r[bool].from_failure(manifest)
        lock = u.Infra.expected_release_lock(root, name, version, base=base)
        if lock.failure:
            return r[bool].from_failure(lock)
        planner = ports.docs_planner(
            repository_root=root, projects=(name,), include_root=True
        )
        rendered = planner.prepare_bundle(declared_files=(manifest.value,)).flat_map(
            planner.plan_files
        )
        if rendered.failure:
            return r[bool].from_failure(rendered)
        docs = tuple(
            plan for plan in rendered.value if plan.path != manifest.value.path
        )
        return (
            u.Infra
            .verify_release_committed_paths(root, base)
            .flat_map(
                lambda _: ports.file_publisher.publish_codegen_plans(
                    root, (manifest.value, *docs)
                )
            )
            .flat_map(lambda _: self._relock_release(root, lock.value, base))
            .flat_map(
                lambda _: self._make_release(root, c.Infra.VERB_GEN, "WHAT=pyproject")
            )
            .flat_map(lambda _: u.Infra.verify_release_locks(root, lock.value, base))
        )

    @staticmethod
    def _make_release(root: Path, *args: str) -> p.Result[bool]:
        """Run the release step in the repository's native Make environment.

        Returns:
            The native step's outcome.

        """
        return u.Cli.run(
            (c.Infra.MAKE, *args),
            m.Cli.RunRequest(
                cwd=root,
                env={"MISE_AUTO_INSTALL": c.ParserBooleanToken.ZERO},
                remove_env_keys=c.Infra.ORCHESTRATOR_REMOVE_ENV_KEYS,
                timeout=c.Infra.TIMEOUT_LONG,
            ),
        ).map(lambda _: True)

    @classmethod
    def _relock_release(cls, root: Path, expected: bytes, base: str) -> p.Result[bool]:
        """Use the supported release mode of the sole lock writer.

        Returns:
            The update and verification outcome.

        """
        return cls._make_release(
            root, "-j1", "_upg_release_supported", "upg", "UPG_RELEASE_LOCK=1"
        ).flat_map(lambda _: u.Infra.verify_release_locks(root, expected, base))

    def _stamp_release(
        self,
        ctx: p.Infra.ReleasePhaseDispatchConfig,
        plan: p.Infra.ReleasePlan,
        base: str,
    ) -> p.Result[bool]:
        """Write the version SSOT, settle its projections, then the notes and body.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        root = ctx.repository_root
        return (
            self
            ._project_release_version(root, plan.next, base)
            .flat_map(lambda _: u.Infra.is_development_version(plan.next))
            .flat_map(
                lambda development: (
                    self._describe_development_line(root, plan)
                    if development
                    else self._write_release_documents(ctx, plan, base)
                )
            )
        )

    def _write_release_documents(
        self,
        ctx: p.Infra.ReleasePhaseDispatchConfig,
        plan: p.Infra.ReleasePlan,
        base: str,
    ) -> p.Result[bool]:
        """Take the notes into the release notes, pull-request body and changelog.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        root = ctx.repository_root
        projects = u.Infra.resolve_projects(root, ctx.project_names)
        if projects.failure:
            return r[bool].from_failure(projects)
        release_dir = self._release_dir(root, plan.tag)
        notes = release_dir / c.Infra.RELEASE_NOTES_FILENAME
        generated = self._titles_without_notes(root, plan, base).flat_map(
            lambda titles: u.Infra.release_take_notes(root, base, plan.next).flat_map(
                lambda written: u.Infra.generate_notes(
                    plan.tag,
                    projects.value,
                    None if plan.previous_tag and not titles else titles,
                    notes,
                    written=written,
                )
            )
        )
        if generated.failure:
            return generated
        summarized = u.Infra.generate_pull_request_body(
            plan.next,
            plan.tag,
            projects.value,
            len(plan.merges),
            release_dir / c.Infra.RELEASE_PULL_REQUEST_BODY_FILENAME,
        )
        if summarized.failure:
            return summarized
        return u.Infra.update_changelog(root, plan.next, plan.tag, notes)

    def _describe_development_line(
        self, root: Path, plan: p.Infra.ReleasePlan
    ) -> p.Result[bool]:
        """Open a ``.devN`` line: nothing ships, so the pending notes stay.

        The stamp has nothing to tell a user, which an internal note declares
        to the release-notes gate.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        if (root / c.Infra.RELEASE_NOTES_CONFIG).is_file():
            name = f"+line-{plan.next.replace('.', '-')}.internal.md"
            declared = u.Cli.atomic_write_text_file(
                root / c.Infra.RELEASE_NOTES_DIRECTORY / name,
                f"Opens the {plan.next} development line.\n",
            )
            if declared.failure:
                return declared
        return u.Cli.atomic_write_text_file(
            self._release_dir(root, plan.tag)
            / c.Infra.RELEASE_PULL_REQUEST_BODY_FILENAME,
            f"Opens the {plan.next} development line: nothing is tagged or "
            "published.\n",
        )

    @classmethod
    def phase_tag(cls, ctx: p.Infra.ReleasePhaseDispatchConfig) -> p.Result[bool]:
        """Tag the merged release commit; idempotent when the tag already points here.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        root = ctx.repository_root
        head = u.Cli.run(
            [c.Infra.GIT, "log", "-1", "--format=%s%n%H", c.Infra.GIT_HEAD],
            m.Cli.RunRequest(cwd=root),
        ).map(lambda output: output.stdout.strip())
        if head.failure:
            return r[bool].from_failure(head)
        subject, _, head_oid = head.value.strip().partition("\n")
        located = u.Infra.is_development_version(ctx.version).flat_map(
            lambda development: (
                r[tuple[str, str]].fail(
                    f"{ctx.version} is a development version: it is never tagged"
                )
                if development
                else cls._release_commit_oid(root, ctx.version, subject, head_oid)
            )
        )
        if located.failure:
            return r[bool].from_failure(located)
        subject, oid = located.value
        if ctx.dry_run:
            return r[bool].ok(value=True)
        existing = u.Cli.run(
            [c.Infra.GIT, "rev-list", "-n", c.ParserBooleanToken.ONE, ctx.tag],
            m.Cli.RunRequest(cwd=root),
        ).map(lambda output: output.stdout.strip())
        if existing.success and existing.value.strip():
            if existing.value.strip() != oid:
                return r[bool].fail(f"release tag {ctx.tag} already points elsewhere")
        else:
            created = u.Cli.run(
                # Tag the release commit's own oid: when HEAD moved past it
                # (hot lane), the tag must still mark the released state.
                [
                    c.Infra.GIT,
                    "tag",
                    "-a",
                    ctx.tag,
                    "-m",
                    f"release: {ctx.tag}",
                    oid,
                ],
                m.Cli.RunRequest(cwd=root),
            ).map(lambda _: True)
            if created.failure:
                return created
        return u.Cli.run(
            [c.Infra.GIT, "push", c.Infra.GIT_ORIGIN, ctx.tag],
            m.Cli.RunRequest(cwd=root),
        ).map(lambda _: True)

    @staticmethod
    def _release_commit_oid(
        root: Path,
        version: str,
        subject: str,
        head_oid: str,
    ) -> p.Result[tuple[str, str]]:
        """Locate the merged release commit, or fail loud when it is absent.

        A hot integration lane keeps landing after the release commit: the
        contract is to tag the MERGED release commit wherever it now sits,
        not to demand the lane stop. Locate it in history and fail loud only
        when it truly is not there.

        Returns:
            The resulting ``(subject, oid)`` pair of the release commit.

        """
        result_type = r[tuple[str, str]]
        if u.Infra.release_subject(subject, version):
            return result_type.ok((subject, head_oid))
        expected = c.Infra.RELEASE_COMMIT_SUBJECT.format(version=version)
        located = u.Cli.run(
            [
                c.Infra.GIT,
                "log",
                f"--grep={expected}",
                "-n",
                c.ParserBooleanToken.ONE,
                "--format=%H",
                c.Infra.GIT_HEAD,
            ],
            m.Cli.RunRequest(cwd=root),
        ).map(lambda output: output.stdout.strip())
        if located.failure:
            return result_type.from_failure(located)
        located_oid = located.value.strip()
        if not located_oid:
            return result_type.fail(
                f"release tag requires the release commit {expected!r} in "
                f"history, found head subject {subject!r}",
            )
        return result_type.ok((subject, located_oid))


__all__: list[str] = ["FlextInfraReleaseOrchestrator"]
