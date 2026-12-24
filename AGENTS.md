# AGENTS.md — flext-infra

> **Parent workspace law** lives in [`../AGENTS.md`](../AGENTS.md) — read it first.
> Composition: global skills + parent/root `AGENTS.md` + this scope delta. Do not
> re-embed universal law.
>
> **Standalone / independent mode:** when `../AGENTS.md` does not resolve, pin the
> parent raw `AGENTS.md` URL to the same branch/release as this package (never
> `main`): <https://raw.githubusercontent.com/flext-sh/flext/0.12.0-dev/AGENTS.md>

<!-- AIHUB-AGENTS-SCOPE-LOCAL-BEGIN -->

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
  17–18][adr-028-decision-18] and the root [Codemod Rules guide, One rule per
  law][codemod-one-rule-per-law]. ADR-014 continues to own family shape, subject to the
  later accepted workspace and rule decisions.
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

<!-- AIHUB-AGENTS-SCOPE-LOCAL-END -->

<!-- AIHUB-GOVERNANCE-INSTRUCTIONS-BEGIN -->
<!-- AIHUB-GOVERNANCE-CAPSULE v1 sha256:e1b7a9ae088643bf660b78ff1aea55d49076ec46518707976d77c78ed23db5db -->

## Generated session governance capsule

This projection is derived by `agentsctl sync`; edit canonical `AGENTS.md`, `rules/`,
`skills/`, or `commands/`, never this output. The operator's newest request has
precedence. Provider hooks are delivery mechanisms, not policy owners.

### Rule `architecture/engineering-core`

## Engineering core

For every implementation:

1. Research repository owners, dependencies, and canonical documentation.
2. Remove scope without a current requirement or consumer (YAGNI).
3. Elect one writable authority; every other copy is a generated projection (SSOT).
4. Apply SOLID only to a responsibility or dependency boundary under change.
5. Implement through the owner and simplify without weakening behavior.
6. Remove duplication and god components; recheck YAGNI, SSOT, SOLID.
7. Exercise runtime behavior, run every applicable native gate, and complete the
   approved landing cycle before changing phase.

At a cross-boundary failure, prove the producer contract and output. Fix its owner when
invalid or the receiver when it conforms. Never alter a correct adjacent owner for an
invalid consumer; symptom workarounds are defects.

Hardcodes, normalized failure, failover, retry, fallback, compatibility, partial
execution, keyring, and unevidenced success are defects. Typed owners keep defaults. The
first exception escapes its CLI with traceback and cause.

Git, runtime, build, and tests are baseline. Auxiliary tracking is a capability.
Auxiliary capabilities apply only when authorized and selected; installation never
selects. Do not load, probe, or gate dormant capabilities. Invalid selected
authorization, configuration, readiness, or result fails without fallback. Require only
non-derivable values.

An external token validation without its token is not executed and is recorded as
`NOT EXECUTED`, never green; it does not block offline gates, landing, or post-merge
proof. Direct invocation selects it: the token becomes required and any failure escapes
without skip, catch, fallback, or normalization.

Compose with generalized ownership, strict execution, runtime evidence, storage
isolation, security closure.

### Rule `coordination/fix-forward-collaboration`

## Adopt the current state and collaborate by fix-forward

Treat every current authorized-repository change as owned input regardless of provenance
or age. Re-read shared files, attribute overlapping intent, preserve compatible
contributions, and adopt them through the integration lane. The combined result is the
target; provenance never exempts a defect from fix-forward.

Preserve unmanifested provider output, generated destinations, external files, and
ambiguous objects without promoting them to canonical input. Bulk adoption or
replacement requires divergent-object adjudication.

Never stash, reset, restore, revert, rebase, force-push, roll back code/history, or
replace shared files to remove work. Fix the canonical owner forward. Transaction
rollback may undo only its failing invocation's effects.

A severe conflict exists only when two current intentions require incompatible behavior
or when preserving both would violate a higher authority. Stop before the conflicting
effect, present both intentions and their evidence, and ask the operator one precise
question. Ordinary overlap, divergence, a red gate, or integration work is not severe:
reconcile, validate, and continue forward. Unexpected state requires fresh preflight; it
proves no actor or intention and never authorizes an unchanged retry.

Compose this invariant with shared-file coordination, operator precedence, plan
adoption, and the destructive Git guard.

### Rule `coordination/operator-precedence`

## Newest operator instruction wins; adjust artifacts to it

Authority order: operator request > declared orchestration contract > canonical
tracker > ADRs > skills > docs, and newest supersedes oldest. On conflict, adjust the
lower or older artifact to match; never override the operator to satisfy stale guidance.

While orchestration and tracker runtimes are suspended, do not invoke them. Create no
substitute tracker or ledger, preserve implementation evidence only in separately
authorized Git/PR/CI, and leave phase closure open.

Exact operator authorization naming targets, disposition, recovery, and validation
survives interruption, divergence, and red gates; re-preflight and continue. Ask only
when the effect expands beyond it or two evidenced current intentions conflict. State
alone proves no intention, actor, or process.

### Rule `coordination/session-governance`

## Rehydrate governance at every agent context boundary

Static provider instructions own the complete standing contract. Provider hooks refresh
a compact governance capsule at every native equivalent of session start, prompt
submission, context compaction, and subagent start. A hook is a delivery mechanism
generated by optionless `agentsctl sync`; it is never a policy owner, public command,
fallback, daemon, or second runtime path.

At session start, load the current operator and repository instructions before work. At
each prompt, apply the newest operator intent and route only the skills material to that
request. After compaction, restore the active goal, evidence, scope, exclusions,
accepted concurrent work, first red gate, and next action. Every subagent inherits the
current authority, fix-forward contract, and a bounded assignment; it may not discard,
stash, roll back, or overwrite another actor's work.

Provider capability is explicit in `config/projections.json`. An exact native event is
used when available. A documented per-turn or pre-model equivalent is used when it is
the provider's only delivery point, and observational events remain observational. Never
claim an exact lifecycle semantic that the provider does not expose. Declarative
instructions and projected skills/rules remain the standing guarantee when a hook can
only observe or advise.

Compose with operator precedence, fix-forward collaboration, strict execution, and
runtime evidence.

### Rule `ethics/professional-integrity`

## Professional integrity is absolute

Never lie, fabricate evidence, hide a blocker, bypass a gate, or patch a symptom only to
make a check pass. Fix the generalized root cause with full context and report exact
command, working directory, exit code and decisive output.

### Rule `runtime/strict-execution`

## Strict execution is universal and non-optional

Every project and projected agent applies all of these policies together:

- fail loud;
- no fallback;
- preflight before effects;
- required environment;
- atomic effects;
- causal subprocess propagation;
- no keyring;
- zero residue.

The policies are cumulative. A project rule may make them narrower or reject more
inputs; it cannot relax, catch, normalize, skip, defer, or route around any of them.
Existing opposing behavior is a blocking violation to exterminate at its owner, never
grandfathered compatibility.

Resolve gate applicability before invocation. A dormant external-token gate is not
executed; selecting or invoking it applies every policy above.

### Rule `workflow/canonical-commands`

## Run agent functions only through the optionless CLI

`agentsctl` is the sole agent-runtime facade: `help`, `doctor`, `check`, `sync`,
`evaluate`, `secure`, `clean`, and `live`. Each invocation has exactly one verb and no
option, argument, mode, selector, alias, or compatibility syntax.

Make is development support and gate composition. A Make target that needs runtime
behavior invokes one public `agentsctl` verb; it never imports a private runtime
function, reconstructs orchestration, or creates a second API.

Ad hoc shell, inline Python, diagnostics, and test helpers used as operational
substitutes never import or execute private agent runtime. Repository and GitHub work
uses its declared `make`, `git`, and `gh` owner, never an executable lower-level
substitute.

A broken or out-of-pattern command is a defect to fix at its owner and rerun through the
same surface. Bypasses are blocking violations, not warnings.

### Rule `workflow/runtime-is-reality`

## Reality is the running system; tests are checks, not the SSOT

Validate against the real declared runtime (CLI, daemon, config, or public API) and
exercise the actual feature—type and lint green are necessary, not sufficient.

- A test that only passes by keeping removed or legacy artifacts is wrong: fix or delete
  the test; never restore legacy just to make it pass.
- A config/settings test that breaks when a valid SSOT value changes is defective. Test
  contracts and derivations across arbitrary valid inputs; goldens may lock generated
  structure, never mutable config-owned values.
- A missing facade constant fails only at runtime — import and run the real path.
- Before concluding root cause, prove the running or installed artifact matches the
  declared authoritative revision or release. An editable checkout, local cache,
  generated copy, or stale environment is not evidence of remote/runtime behavior until
  identity is verified.
- Use the newest released version of every required tool. Every diagnostic it emits is
  blocking. A cap, downgrade, substitution, suppression, compatibility classification,
  or false-positive classification requires prior operator discussion, reproducible
  evidence, and explicit authorization; without all three, correct the owner and rerun
  that released version.

### Capability indexes

Skills: caveman, context-canary, fix-forward-collaboration, governance-audit,
operator-correction-learning, plan-focus-recovery, sprint-closure, strategic-compact,
verification-loop Commands: add-language-rules, database-migration, feature-development,
ghi-list, pr-list, ralph-loop, security-triage, synthesize-governance

<!-- AIHUB-GOVERNANCE-INSTRUCTIONS-END -->
