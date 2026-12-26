# AGENTS.md — flext-infra

Law: `~/.agents/rules/law.md`. Workspace contract: the branch-matched
[FLEXT root](https://github.com/flext-sh/flext/blob/0.12.0-dev/AGENTS.md)
(`../AGENTS.md` inside the workspace). This file holds only this package's facts.

<!-- Revision 2026-12-24.1; supersedes 2026-12-08.4; Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos. -->

**Package:** `flext_infra` · ~207k src code lines (2026-12-24) · deps: `flext-cli`, `flext-core`

## Overview

Build/tooling package for codegen, workspace conformance, dependency modernization, and
declarative enforcement. Drives canonical Make verbs; generates package facets and
`[MANAGED]` pyproject sections. Not a runtime dependency — reach via CLI or pytest
plugin (only `flext-tests` may depend on it).

## Structure

```text
src/flext_infra/
├── api.py cli.py __main__.py base.py git.py worktree.py promoted.py
├── codegen/ codemod/ refactor/ transformers/ templates/
├── deps/ gates/ check/ validate/ docs/ maintenance/
├── release/ workspace/ services/ _promoted/
├── constants.py typings.py protocols.py models.py utilities.py
└── _constants/ _typings/ _protocols/ _models/ _utilities/
```

## Code Map

| Symbol                               | Kind  | Location                          | Role                                                                                          |
| ------------------------------------ | ----- | --------------------------------- | --------------------------------------------------------------------------------------------- |
| `FlextInfra`                         | class | `api.py`                          | workspace analysis/refactoring capability and health facade                                   |
| `FlextInfraCli`                      | class | `cli.py`                          | CLI entry                                                                                     |
| `FlextInfraCodegenLazyInit`          | class | `codegen/lazy_init.py`            | lazy-init orchestrator over the `u.Infra.lazy_init_*` owners                                  |
| `FlextInfraUtilitiesLazyInitPlan`    | class | `_utilities/lazy_init_plan.py`    | `u.Infra` package planning, collision election, file plans                                    |
| `FlextInfraUtilitiesLazyInitLetters` | class | `_utilities/lazy_init_letters.py` | `u.Infra` facade-letter election (nearest declaring, then serving)                            |
| `FlextInfraUtilitiesLazyInitRender`  | class | `_utilities/lazy_init_render.py`  | `u.Infra` Ruff fixed-point initializer rendering                                              |
| `FlextInfraUtilitiesPythonModel`     | class | `_utilities/python_model.py`      | `u.Infra` static facts derived from the source engine's existing parse                        |
| `FlextInfraPyprojectModernizer`      | class | `deps/modernizer.py`              | managed pyproject enforcement                                                                 |
| `FlextInfraCodegenConform`           | class | `codegen/conform.py`              | explicit conform composition over the shared projection executor, without Service inheritance |
| `FlextInfraModelsConfig`             | class | `_models/_config/base.py`         | config model facade over `_models/_config/*` families                                         |
| `FlextInfraPromoted`                 | class | `promoted.py`                     | promoted command framework facade                                                             |

## Promoted command framework

Repository-owned `scripts/<verb>/<WHAT>.{py,sh}` commands declare their header as one
PEP 723 `# /// script` block holding the `[tool.flext.command]` table, with `params` as
`[[tool.flext.command.params]]`, and are reached only through `make <verb>
WHAT=<action>` when the repository declares `script_dispatch`. Ruff exempts that block
from commented-out-code; `u.Infra.promoted_render_header` lays it out within the
configured Ruff line length, and `make check` never wraps a `# /// <type>` block. The
parser reads only that block: a consumer converts each retired `# /// flext-command`
block once, after `make upg`, with `make mod RULES=promoted-command-header-pep723`.
A shell command's file stem is its WHAT; a Python command is a module, so its stem is
the identifier form of WHAT (`WHAT=capacity-check` lives in `capacity_check.py`).
`u.Infra.promoted_command_stem(what, suffix)` is the only owner of that mapping, and
discovery rejects any other stem.

- `FlextInfraPromoted` (`promoted.py`) composes registry state, discovery and dispatch
  from `_promoted/{registry,discovery,dispatch}.py`. `main(argv)` is the dispatcher
  entry; `dispatch(registry, verb, what)` receives WHAT already resolved once at the CLI
  boundary.
- Stateless primitives are `u.Infra.promoted_*` (`_utilities/_promoted/`):
  `promoted_main`, `promoted_run`, `promoted_workspace_spec(root)`,
  `promoted_discovered_workspace_spec`, `promoted_find_owner_root` (the start directory
  itself is a valid owner), `promoted_render_help(registry, selector)` with `verb` or
  `verb/what`, and `promoted_validate_command_contract`. Dynamic command parameters are
  read through `u.Infra.env_value`.
- Vocabulary is `c.Infra.Promoted*` (`_constants/promoted*.py`); the registry contract
  is `p.Infra.PromotedRegistry`.
- An empty, `help` or undeclared `all` WHAT renders the verb help; a verb that declares
  an `all` command still runs it.

## Conventions (specific to this package)

- Rules-as-data: policy in `rules/*.yaml` + `config/*.yaml` (Pydantic); add a YAML row,
  not a detector class.

### ADR-028 Decision 5: Declarative enforcement

This catalog is the enforcement owner; any remaining Core declarations are migration
inputs. Follow [FLEXT ADR-028 Decision 5][adr-028-decision-5]
and track the complete owner census in Bead `flext-43iz8`.

- Codegen owns facets / `py.typed` / `[MANAGED]` sections — change SSOT/templates, run
  the generator; never hand-edit output.
- Lazy exports reject competing owners of one published name in a package. Identical
  class names in independent modules or packages are valid; declarations that are not
  published do not compete for export ownership.
- Public contracts and facade member names follow
  [FLEXT ADR-028 Decision 15][adr-028-decision-15];
  external consumers use capability names, never implementation-library names.
- This subproject's CA/DI and zero-duplication/smell
  contract is [FLEXT ADR-028 Decision 16][adr-028-decision-16];
  this file creates no alternate threshold or exception.
- Structural analysis and refactoring follow [FLEXT ADR-028 Decisions 5 and
  17–18][adr-028-decision-17]: reuse the repository-scoped workspace model and native
  refactorings when they express the operation; declarative, generalized rules own the
  remaining source checks. Duplicate parse, discovery, import-graph, and refactoring
  layers are migration defects, not alternate owners. The active code cutover is tracked
  by `flext-1engx.15`; this instruction does not claim it is complete.
- Config/settings canonical pattern: ADR-005 §§1–2 and the declaring settings/config
  docstrings (flext-z0zkq; fleet follow-up flext-la3z5).
- Codemod authoring and application follow [FLEXT ADR-028 Decisions
  17–18][adr-028-decision-18] and 21, and the root [Codemod Rules guide, One rule per
  law][codemod-one-rule-per-law]. ADR-014 continues to own family shape, subject to the
  later accepted workspace and rule decisions.
- Test laws become one group of `contracts.yaml` rows in one call, not a second engine:
  [plan][test-law-plan]. Forms that Rope silently does not match are listed in the
  [Rope rules README](src/flext_infra/config/rules/rope/README.md#patterns-that-never-match).
- The laws on import form, loaders, module places, names and composition follow the
  [import-law PRD][import-law-prd] and its [plan][import-law-plan], which starts after
  task 4 of the test-law plan. Until then `ban-noncanonical-import` only warns, and its
  report is not a list of violations: the PRD measured its false and missing verdicts.
- Family-wrapper flattening preserves the domain prefix in every promoted name.
  Semantic rewrites use the native workspace symbol identity for executable references
  and quoted type positions, including generic bases and deferred annotations. Ordinary
  strings, `Literal` values, and `Annotated` metadata retain their payloads. Using the
  wrapper itself as an entity type preserves that wrapper instead of emitting a partial
  cutover; the implementation and its gates remain owned by `flext-1engx.15`.

## Recovering this work

For namespace/runtime stabilization, read `docs/guides/execution-context.md` and the
active canonical Bead before restarting discovery. Preserve the declared scope,
branch/PR, measured runtime, first failed gate and next action. Historical receipts
do not validate a changed revision; execution context never becomes another tracker.

## Commands

For `flext-0029c` native-bootstrap work only, follow the
[direct public CLI route](docs/guides/execution-context.md#native-bootstrap-task-route-flext-0029c)
and its parent local-law citation, overriding the general Make-only instructions
for that task. Align documentation before worker coding, prove real runtime before
test changes, and leave Make integration until last. Implementation is approved;
the documentation-only slice executes neither surface and proves no runtime result.

The approved target uses one native root uv workspace in local execution and root
CI; CI checks out declared submodules and installs noneditable. Locks follow
[ADR-030](../docs/architecture/adr/030-member-locks-composition-upg-guard.md)
(tracker memory `operator-ruling-2026-10-25-member-locks-uv-mise-upg-guard`,
superseding the earlier root-only lock decision): member `uv.lock` and `mise.lock`
are kept and formed by each member, the workspace lock is their composition, only
`make upg` writes locks behind its guard (implementation pending), and exact SHAs
pin the dependency hierarchy. Independent
checkouts retain their native contracts. External suppliers use native pyproject
sources, not environment variables, persisted selection or synthetic resolvers.
Official Mise acquisition and native locked tool provisioning precede
`uv sync --frozen` into the owned physical `.venv`. Retire authored Python setup
admission and copied resources, not just their filename: no replacement AWK/shell
lock parser or installer. Native declarations and lock consistency replace the
stronger independent pre-install supplier admission. Ordinary installed Infra
verification runs after provision and cannot attest the preceding install. Keep
the real source-authenticated import guard separate, with its actual consumer.
The active Bead records cutover and runtime acceptance; this prose does not prove them.

Keep the independently consumed post-install stdlib guard, handing off to the
existing typed environment, lock and provenance owners after provisioning.
Coordinate wider generated Make/direnv integration with `flext-itpd1.4.13`.
Repeat bounded native QA after causal repairs and for convergence; change tests
only after real subsystem and cold-bootstrap execution, never from a smoke alone.

Before changing an implementation, reconcile its documented contract in
`docs/guides/execution-context.md`, the active Bead and parent ADR-010. README and
instruction projections remain owned by their declared generators; canonical
governance and skill changes belong to `agents-governance`, not installed copies.

Correct runtime behavior is the authority. Exercise the real setup, generation and
consumer paths first. Change tests only after implementation, using real functionality
and observable effects without mocks, tautologies or duplicated policy values. Never
alter the environment to preserve an obsolete fixture or treat a passing test as proof
of integrated runtime behavior. No fallback producer or lifecycle operation is allowed.

Generation journals file effects and reports failures at each affected target.
Independently valid effects remain published when another target fails; a changed
unrelated file cannot invalidate the whole invocation. Preserve the first original
exception and its traceback. Never roll back published files or restore old source;
repair the causal owner forward and resume through the canonical command.
Journal contention waits only for native EACCES/EAGAIN/EWOULDBLOCK and retains the lock
file's identity. Other lease errors escape unchanged. Apply [law 8][agents-law],
[ADR-0043][agents-adr-0043] and [ADR-001's error contract][adr-001-errors] at the
responsible service/CLI boundary: known conditions
are handled and reported, and APIs propagate the original failure. The handling
service/CLI records its decision through Core's public `u.trace`, `u.debug`,
`u.info`, `u.warning`, `u.error` or `u.fatal` method. A final failed CLI exit,
including a controlled nonzero exit, emits FATAL once. A daemon emits ERROR when
its owner policy permits continuation after failure, and FATAL only for grave
unrecoverable termination. The process owner or supervisor decides termination;
logging itself never exits. Preserve the original cause and native verdict, and
qualify provider adoption at the installed revision.

Mise diagnostics remain visible. A warning label alone does not reject publication:
the native operation, affected capability and declared admission checks establish
its impact. A failed required entrypoint still blocks its dependent effects; no
message classifier turns native failure or a red gate into success. Cold bootstrap
keeps native diagnostics and receipts until the installed SDK is available.

Configuration declares `latest`; only `make upg` resolves newer releases and writes
the committed `uv.lock` and `mise.lock`. `make setup` installs from those locks (the CI
path), never writes them, and preserves the first failed install: a drifted Mise lock
stops setup without disabling the declared lock policy or retrying. Repair the lock
through `make upg`. Generation and runtime verbs use those installed identities without
installing or upgrading tools, and ignore host Mise tool declarations. Fix the
configuration/templates when the lifecycle is wrong; do not install, resolve or
synchronize dependencies manually. `APPLY` stays removed. Preserve each dependency's
declared source, constraints, extras and markers: a name/version requirement uses its
package registry, and an explicit Git requirement keeps its declared URL and ref.
Only upgrade advances resolved lock provenance. Git and `pyproject.toml` own
repository identity, `.gitmodules` owns composition, and each repository owns its
configuration differences. Local editable bindings are development environment
facts, not distributed dependency metadata. Publish the validated change through a
merge-commit PR into the declared integration branch and verify the remote merge SHA
before claiming delivery.

Every checkout owns its physical `.venv` directory. Setup and runtime verbs reject
symlinked environments before bootstrap, environment activation, or hooks; they never
borrow another checkout's environment or infer unselected editable sources. An explicit
external supplier declares native sources, not its environment. Caller environment and
command-line variables cannot redirect the derived workspace or interpreter paths.
Attached members use only their containing workspace's environment. Managed base
interpreter symlinks inside the environment remain valid; the environment itself must
belong to this workspace.

```bash
make setup
make check
make tests
make build
```

[adr-001-errors]: https://github.com/flext-sh/flext/blob/6051b2dedb0c103a4dfa7144e0bd0945ce96f32e/docs/architecture/adr/001-railway-oriented-programming.md#decision
[adr-028-decision-15]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md#decision-15
[adr-028-decision-16]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md#decision-16
[adr-028-decision-17]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md#decision-17
[adr-028-decision-18]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md#decision-18
[adr-028-decision-5]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md#decision-5
[agents-law]: https://github.com/datacosmos-br/agents/blob/dev/rules/law.md
[agents-adr-0043]: https://github.com/datacosmos-br/agents/blob/dev/docs/adr/ADR-0043-expected-errors-and-fatal-abort.md
[codemod-one-rule-per-law]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/guides/codemod-rules.md#one-rule-per-law
[test-law-plan]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/plans/2026-12-25-test-law-codemod.md
[import-law-prd]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/prd/infra/import-law-codemod.md
[import-law-plan]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/plans/2026-12-25-import-law-codemod.md
