"""Generated Make verb rendering and dispatch contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


def _run_make_help(
    project_root: Path,
    *extra_args: str,
) -> p.Cli.CommandOutput:
    """Run the generated ``help`` verb in isolation and require success.

    The literal-description proof and the inert-override proof share one real
    invocation against the same generated checkout, so the rendered verb has a
    single owner. ``extra_args`` are the trailing command words a caller adds
    to prove they are inert.

    Returns:
        The resulting ``p.Cli.CommandOutput``.

    """
    process = tm.ok(
        u.Cli.run(
            [c.Infra.MAKE, "--no-print-directory", "help", *extra_args],
            m.Cli.RunRequest(
                check=False,
                cwd=project_root,
                remove_env_keys=c.Infra.ORCHESTRATOR_REMOVE_ENV_KEYS,
            ),
        ),
    )
    tm.that(
        u.Cli.process_succeeded(process.outcome),
        eq=True,
        msg=process.stdout + process.stderr,
    )
    return process


class TestsFlextInfraCodegenMakeVerbs:
    """Prove every declared verb renders one reachable, inert-input target."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile",
        [c.Infra.MakeProfile.WORKSPACE, c.Infra.MakeProfile.STANDALONE],
    )
    def test_build_verb_renders_uv_build_for_packaged_repositories(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """A repository that publishes a package keeps the real build recipe.

        The `package` flag is an input of the fixture, not a frozen constant:
        both branches of the flag are exercised (the false branch lives in the
        twin test) so the contract holds for any valid manifest value.
        """
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            profile,
            shape=u.Tests.MakeEnvironmentShape(package=True),
        )
        makefile = (project_root / "Makefile").read_text(encoding="utf-8")
        tm.ok('$(UV) build --project "$(PROJECT_ROOT)"' in makefile)
        tm.that(makefile, lacks="package=false (content-only root)")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile",
        [c.Infra.MakeProfile.WORKSPACE, c.Infra.MakeProfile.STANDALONE],
    )
    def test_build_verb_renders_typed_noop_for_package_false_roots(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """A content-only root (package=false) builds nothing and says so.

        `uv build` on a package:false root cannot produce a wheel (no content
        to ship) and fails the wheel step after wasting an sdist — the invest
        root proof (92MB sdist, wheel failure, exit 2). The generated verb
        must instead emit a typed receipt and exit zero. The `package` flag is
        the fixture input; both branches are exercised across the twins.
        """
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            profile,
            shape=u.Tests.MakeEnvironmentShape(package=False),
        )
        makefile = (project_root / "Makefile").read_text(encoding="utf-8")
        tm.fail('$(UV) build --project "$(PROJECT_ROOT)"' in makefile)
        tm.that(makefile, has="package=false (content-only root)")
        # The noop verb itself exists with one body in both profiles.
        tm.that(makefile, has="_builtin-build: _builtin_build_artifacts")
        tm.that(makefile, has="_builtin_build_artifacts:")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile",
        [c.Infra.MakeProfile.WORKSPACE, c.Infra.MakeProfile.STANDALONE],
    )
    def test_every_declared_check_gate_reaches_the_runtime(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Every declared gate is scheduled by the one check handler, both profiles.

        The Make layer no longer publishes a per-gate `WHAT=` selector with a
        `_builtin_check_<gate>` target behind it; `check` has no
        APPLY/check-mode selector of its own — it is read-only and never
        renders `--apply`, which only the `fix` handlers carry.
        Reachability is therefore proved where it now lives: the single
        generated handler passes the complete declared gate list to the typed
        `check run` owner, so a gate the owner declares cannot be left
        unscheduled by the projection.
        """
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            profile,
        )
        makefile = (project_root / "Makefile").read_text(encoding="utf-8")
        phony_declarations = tuple(
            line.removeprefix(".PHONY:").strip()
            for line in makefile.splitlines()
            if line.startswith(".PHONY:")
        )

        # `check` is phony through the verb vocabulary, and its dispatch target
        # through the generated `_builtin-` prefix expansion of that same list.
        tm.that(
            phony_declarations,
            has="$(PUBLIC_VERBS) $(addprefix _builtin-,$(PUBLIC_VERBS))",
        )
        verbs = tuple(verb.name for verb in config.Infra.codegen.make.verbs)
        tm.that(verbs, has="check")
        tm.that(verbs, has=c.Infra.VERB_CHECK_FULL)
        # The dispatch chain that carries the declared gate list to the runtime.
        tm.that(makefile, has="_builtin-check: _builtin_check_all")
        tm.that(
            makefile,
            has=(
                f"_builtin-{c.Infra.VERB_CHECK_FULL}:\n"
                f"\t+@$(SELF_MAKE) _activated-{c.Infra.VERB_CHECK} "
                f"CHECK_PHASE={c.Infra.CheckPhase.COMPLETE}"
            ),
        )
        tm.that(makefile, has="_builtin_check_all: _builtin_require_environment")
        # The check handler enumerates no gate id: it asks the checker, which
        # resolves the gate inventory from the typed Make spec at runtime. The
        # one gate list a projection carries is the configured `lints` subset.
        gate_lists = tuple(line for line in makefile.splitlines() if "--gates" in line)
        tm.that(gate_lists, length=1)
        tm.that(
            gate_lists[0],
            has="--gates " + ",".join(config.Infra.codegen.make.lints_gates),
        )
        check_invocations = tuple(
            line
            for line in makefile.splitlines()
            if f"{c.Infra.CLI_GROUP_WORKSPACE} {c.Infra.VERB_CHECK} " in line
        )
        tm.that(check_invocations, length=1)
        for invocation in check_invocations:
            tm.that(invocation, lacks="--apply")
        for gate_set in (c.Infra.CheckGateSet.FIX, c.Infra.CheckGateSet.FMT):
            apply_calls = tuple(
                line
                for line in makefile.splitlines()
                if f"--gate-set {gate_set.value} " in line and "--apply" in line.split()
            )
            tm.that(apply_calls, length=1)
        tm.that(makefile, lacks="--report-findings")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", tuple(c.Infra.MakeProfile)
    )
    def test_help_prints_description_as_literal_data(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Help preserves quotes and expansion syntax without executing them."""
        description = (
            'Print checkout\'s "${HOME}", $(shell touch make-effect), '
            "and `touch shell-effect`."
        )
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            profile,
            shape=u.Tests.MakeEnvironmentShape(
                extra_verbs=(
                    m.Infra.MakeVerbSpec(name="literal-help", description=description),
                ),
            ),
        )
        process = _run_make_help(project_root)
        tm.that(process.stdout, has=description)
        tm.fail((project_root / "make-effect").exists())
        tm.fail((project_root / "shell-effect").exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_make_ignores_forbidden_makeflags_overrides(
        tmp_path: Path,
    ) -> None:
        """An undeclared MAKEFLAGS override is inert, never a validation error.

        GNU Make propagates any variable on MAKEFLAGS (or the command line) as
        a ``command line override`` to every child process. S1 (operator law
        2026-09-14) removed the caller-input guard entirely — the generated
        Makefile validates no input at all — so an unrelated MAKEFLAGS entry
        is simply ignored and `help` still succeeds.
        """
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
        )

        hostile_env = {"MAKEFLAGS": "FORBIDDEN_VAR=hostile"}
        process = tm.ok(
            u.Cli.run(
                [c.Infra.MAKE, "--no-print-directory", "help"],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project_root,
                    env=hostile_env,
                    remove_env_keys=tuple(
                        key
                        for key in c.Infra.ORCHESTRATOR_REMOVE_ENV_KEYS
                        if key not in hostile_env
                    ),
                ),
            ),
        )

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        output = process.stdout + process.stderr
        tm.that(output, lacks="Unsupported Make input")
        tm.that(output, lacks="declared public inputs are")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_make_dispatches_script_verbs_to_builtin_targets(
        tmp_path: Path,
    ) -> None:
        """A header-declared script verb gets its _builtin-<verb> dispatch target."""
        script_dispatch = m.Infra.ScriptDispatchSpec(
            dispatcher="scripts/dispatch.py",
            roots=("scripts",),
        )
        command = {
            "verb": "sync",
            "what": "all",
            "domain": "sync",
            "summary": "List sync actions",
            "description": "List the declared sync actions.",
            "example": "make sync",
            "mutates": False,
        }
        workspace = u.Tests.standalone_workspace(tmp_path)
        u.Tests.write_promoted_command(tmp_path / "scripts/sync/all.sh", command)
        repository = workspace.repository.model_copy(
            update={"script_dispatch": script_dispatch},
        )
        makefile = u.Tests.conform_makefile_text(
            tmp_path,
            workspace.model_copy(update={"repository": repository}),
        )
        tm.that(
            makefile,
            has="_builtin-sync: _builtin_require_environment\n\t$(call _dispatch,sync)",
        )
        dispatcher = Path(script_dispatch.dispatcher).with_suffix("")
        tm.that(makefile, has=f"python -m {'.'.join(dispatcher.parts)}")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_arbitrary_unknown_command_line_variable_is_ignored(
        tmp_path: Path,
    ) -> None:
        """An arbitrary unknown command-line variable never blocks a verb.

        There is no declared-input allowlist left in the generated Makefile
        (S1, operator law 2026-09-14): passing any undeclared `NAME=value`
        is inert.
        """
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
        )

        _run_make_help(project_root, "FOO=bar")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_makefile_routes_every_verb_unconditionally(
        tmp_path: Path,
    ) -> None:
        """Every public verb maps unconditionally to its one implementation.

        S1 (operator law 2026-09-14) removed the CHECK_ONLY/APPLY selector
        entirely: there is no longer a check-mode sibling recipe for any
        verb, so the public mapping is a single fixed target per verb.
        """
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            makefile_only=True,
        )
        makefile = (project_root / "Makefile").read_text(encoding="utf-8")

        tm.that(
            makefile,
            has="_upg_locked: _builtin_require_workspace _upg_toolchain",
            lacks="_builtin_require_github_credential",
        )
        # A fresh checkout is trusted before anything resolves a Mise-managed
        # executable.
        tm.that(makefile, has="_setup_locked: _setup_trust")
        tm.that(makefile, has="setup upg: $$(if $$(PROVISION_SIMULATED),")
        for operation in ("setup", "upg"):
            tm.that(
                makefile,
                has=(
                    f"_provision-{operation}:\n"
                    f"\t+@$(PROVISION_LOCKED) _{operation}_locked"
                ),
            )
        tm.that(makefile, has="_setup_trust: _builtin_require_workspace\n")
        # An activated verb provisions a never-set-up checkout before direnv.
        tm.that(
            makefile, has="_builtin_require_provisioned: _builtin_require_workspace\n"
        )
        tm.that(makefile, has="_setup_provision: _bootstrap_setup_tools\n")
        tm.that(
            makefile,
            has=("_bootstrap_setup_tools: _builtin_require_workspace\n"),
        )
        tm.that(makefile, has="ifneq ($(MAKECMDGOALS),help)")
        tm.that(makefile, has="_builtin-check: _builtin_check_all")
        tm.that(makefile, has="_builtin_gen_all: _builtin_require_interpreter")
        for phase in ("fmt", "fix"):
            tm.that(
                makefile,
                has=f"_builtin_{phase}_all: _builtin_require_environment",
            )
        tm.that(makefile, has="_builtin-gen: _builtin_gen_all")
        for retired in ("gen-scope", "fmt", "fix"):
            tm.that(makefile, lacks=f"_builtin-{retired}:")
        # Each repository evaluates only itself: no _builtin-self-* fan-out.
        tm.that(makefile, lacks="_builtin-self-")
        tm.that(makefile, has="_builtin-mod: _builtin_mod_apply")
        profile = c.Infra.MakeProfile.STANDALONE
        for verb in config.Infra.codegen.make.verbs:
            if profile not in verb.profiles:
                continue
            rendered = re.search(
                rf"^_(?:builtin|provision)-{re.escape(verb.name)}:(\s|$)"
                rf"|^{re.escape(verb.name)}:(\s|$)",
                makefile,
                re.MULTILINE,
            )
            tm.that(
                rendered is not None,
                eq=True,
                msg=f"declared verb {verb.name!r} renders no Make target",
            )
        for forbidden in (
            "CHECK_ONLY",
            "APPLY",
            "PUBLIC_INPUTS",
            "_builtin_gen_check",
            "_builtin-conform",
        ):
            tm.that(makefile, lacks=forbidden)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_every_declared_verb_renders_implementation_target(
        tmp_path: Path,
    ) -> None:
        """Every codegen.yaml-declared verb renders a reachable implementation.

        Derived from the typed SSOT (``config.Infra.codegen.make.verbs``), never
        a hand list: a verb declared in config without a rendered body in the
        template — the silent ``Nothing to be done`` exit-0 class reported on
        ``fix-accessors`` — fails here for the profile it declares.
        """
        declared = tuple(config.Infra.codegen.make.verbs)
        # Template-declared shapes without a _builtin twin: setup/upg carry
        # their own bootstrap recipes; help/clean render short bodies.
        body_free = frozenset({"setup", "upg", "help", "clean"})
        for profile in c.Infra.MakeProfile:
            project_root, _repository_root = u.Tests.render_make_environment(
                tmp_path / profile.value,
                profile,
            )
            makefile = (project_root / "Makefile").read_text(encoding="utf-8")
            lines = makefile.splitlines()
            public_tokens = next(
                line[len("override PUBLIC_VERBS :=") :].split()
                for line in lines
                if line.startswith("override PUBLIC_VERBS :=")
            )
            expected = [verb.name for verb in declared if profile in verb.profiles]
            tm.that(public_tokens, eq=expected)
            for verb in declared:
                if profile not in verb.profiles:
                    continue
                if verb.name not in body_free:
                    tm.that(makefile, has=f"_builtin-{verb.name}:")

    @staticmethod
    def _grouped_shape() -> u.Tests.MakeEnvironmentShape:
        """Declare two product sections and one CLI-transported verb per section.

        Returns:
            The fixture shape carrying the declared sections and verbs.

        """
        common = config.Infra.codegen.make.common_verb_group
        return u.Tests.MakeEnvironmentShape(
            extra_verbs=(
                m.Infra.MakeVerbSpec(
                    name="diag-route",
                    group="diag",
                    cli=("fixture-cli", "diag", "route"),
                    arguments=("ADDRESS",),
                    description="Consulta a rota efetiva.",
                ),
                m.Infra.MakeVerbSpec(
                    name="infra-preview",
                    group="infra",
                    cli=("fixture-cli", "infra", "preview"),
                    arguments=("STACK", "FORMAT"),
                    description="Pré-visualiza a stack.",
                ),
            ),
            verb_groups=(
                m.Infra.MakeVerbGroupSpec(name=common, title="Desenvolvimento"),
                m.Infra.MakeVerbGroupSpec(name="infra", title="Infraestrutura"),
                m.Infra.MakeVerbGroupSpec(name="diag", title="Diagnóstico"),
            ),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_help_renders_declared_sections_in_order(self, tmp_path: Path) -> None:
        """Declared sections print in order, each listing only its own verbs."""
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=self._grouped_shape(),
        )
        stdout = _run_make_help(project_root).stdout
        development = stdout.index("Desenvolvimento:")
        infra = stdout.index("Infraestrutura:")
        diag = stdout.index("Diagnóstico:")
        tm.that(development < infra < diag, eq=True, msg=stdout)
        tm.that(development < stdout.index("  setup ") < infra, eq=True, msg=stdout)
        tm.that(infra < stdout.index("  infra-preview ") < diag, eq=True, msg=stdout)
        tm.that(diag < stdout.index("  diag-route "), eq=True, msg=stdout)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_cli_verb_renders_quoted_transport(self, tmp_path: Path) -> None:
        """A CLI verb forwards each declared input as one quoted option."""
        project_root, _repository_root = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
            shape=self._grouped_shape(),
        )
        makefile = (project_root / "Makefile").read_text(encoding="utf-8")
        target = makefile.split("_builtin-infra-preview:", 1)[1].split("\n\n", 1)[0]
        tm.that(target, has='--stack "$$FLEXT_VERB_STACK"')
        tm.that(target, has='--format "$$FLEXT_VERB_FORMAT"')
        tm.that(target, has='"$(RUNTIME_BIN)/fixture-cli" infra preview "$$@"')
        tm.that(makefile, has="export FLEXT_VERB_STACK := $(value STACK)")
        tm.that(target, lacks="_dispatch")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("verb_group", "declared"),
        [("diag", ()), ("unknown", ("diag",))],
    )
    def test_verb_group_must_name_a_declared_section(
        verb_group: str,
        declared: tuple[str, ...],
    ) -> None:
        """A verb names a declared section; a section exists only by declaration."""
        provider = u.Tests.provider()
        with flext_infra.FlextInfraTestRunner.nodes.raises(m.ValidationError):
            m.Infra.RepositoryRef(
                name="demo",
                distribution="demo",
                url=f"{provider.base_url}/demo.git",
                path=Path(),
                role=c.Infra.MakeProfile.STANDALONE,
                provider=provider.name,
                kind=c.Infra.ProjectKind.INTERNAL_FLEXT,
                codegen=c.Infra.CodegenKind.CONFORM,
                package=False,
                editable=False,
                read_only=False,
                extra_verbs=(
                    m.Infra.MakeVerbSpec(
                        name="diag-route", group=verb_group, description="Rota."
                    ),
                ),
                verb_groups=tuple(
                    m.Infra.MakeVerbGroupSpec(name=name, title=name.title())
                    for name in declared
                ),
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "token", ["infra;rm", "Infra", "$(X)", ""]
    )
    def test_cli_route_tokens_are_shell_inert(token: str) -> None:
        """Route words are lowercase identifiers; anything else is refused."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(m.ValidationError):
            m.Infra.MakeVerbSpec(
                name="infra-preview",
                cli=("fixture-cli", token),
                description="Pré-visualiza.",
            )
