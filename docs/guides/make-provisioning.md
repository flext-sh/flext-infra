# Make provisioning and inventory

Revision 2026-12-12.1 · 2026-12-12 · Marlon Costa <marlon.costa@datacosmos.com.br> · Datacosmos

This is the producer change record for the [FLEXT integration runbook](https://github.com/flext-sh/flext/pull/829).
It applies to outputs rendered from this revision. A member still pinned to
another Infra revision retains its previous behavior. See the
[execution context](execution-context.md) for runtime ownership and
[Make commands](make-commands.md) for the command catalog.

## What to change and where

| Entry point | Owner under `src/flext_infra/` | Invariant and observable result |
| --- | --- | --- |
| Plain `make`, `make help` | `templates/project/base/Makefile.j2` | Use the loaded catalog directly. An explicit pre, replacement or post hook keeps the existing dispatcher and order. A help request can still read Git metadata. |
| `make check OPTIONS=Y` and equivalent contracts | Same template and verb definitions in `config/codegen.yaml` | No tool acquisition or project activation. Do not implement a second argument parser in a wrapper. |
| `make setup` and `make upg` | Same Make template | Guard nonexecuting modes before reaching recursive recipes. Preserve CI authorization, physical owner checks, normal jobserver propagation and explicit setup. |
| Setup and lock publication | `templates/project/base/submodule_setup_recipe.j2` | One shared Git reader. A missing manifest means no members. The upgrade root still participates. Preserve initialized and excluded checkouts. |
| Installation | `config/codegen.yaml`, `templates/project/base/Makefile.j2` and generated `.envrc` | Keep acquisition separate from activation. Reconcile the selected runtime once per install recipe with frozen inputs. Keep the dependency update in the upgrade path. |
| Release guard | `templates/project/base/.github/workflows/release-plan.yml.j2` | Restore the existing key and run the guard on PRs. The removed save step was ineligible on this event. No measured upload or billing reduction follows from its removal. |

Regenerate projections at the producer. Do not patch individual generated
Makefiles. Keep custom actions in the supported local extension. The direct
catalog path depends on the existing detection of explicitly declared targets.
A hook generated dynamically outside that contract needs a separate test.

## Admission and failure behavior

1. GNU Make may run recursive recipes in simulation modes. For the two public
   provisioning verbs, `-n` shows the operation, `-q` reports pending work
   (exit 1) and `-t` must leave the checkout untouched. A simultaneous
   command-line override of both native flag channels fails closed for these
   verbs. Prefer `OPTIONS=Y` for a contract. Arbitrary included makefiles,
   other verbs and mixed invocations can still execute independently.
2. The shared fragment asks Git once for paths and once for normalized
   booleans per inventory read. Missing flags participate. A false value
   excludes the path. Malformed booleans, duplicate keys or paths, whitespace
   in paths and unsafe relative components abort the reader. Preserve the
   distinction between no matching key and a Git error. Keep paths compatible
   with the existing space-separated Make interface. This reader is a native
   bootstrap subset, not a replacement for project-level validation.
3. Setup queries actual checkout status and initializes only absent governed
   members. Upgrade requires them to exist. Each stage re-reads membership
   across mutation boundaries. The two Git queries are separate reads, not
   a transaction. Serialize writers when the manifest, locks or environment
   may change. Never reuse the result across worktrees or revisions.
4. A digest of lock, root metadata, interpreter and arguments cannot prove
   what remains installed. Old `.flext-setup-sync` markers are ignored. No
   deletion, extra check before sync or second environment is needed. A warm
   installation now pays for native reconciliation. Measure that cost separately.
   Frozen synchronization does not establish lock freshness, repair every
   corrupted file or select new versions. Keep the independent lock check.
5. Strip inherited selectors at the same policy source as other native
   environment overrides. This change covers `UV_NO_SOURCES_PACKAGE`,
   `UV_NO_DEV`, `UV_NO_GROUP`, `UV_NO_DEFAULT_GROUPS`, `UV_NO_EDITABLE`,
   `UV_NO_INSTALL_PROJECT`, `UV_NO_INSTALL_WORKSPACE` and `UV_NO_INSTALL_LOCAL`.
   Retain user transport and cache configuration according to the existing policy.
6. Declare action-only helper targets phony. A file named like a helper must
   never suppress a requested build. Resolve Ruff directories only on demand.
   Repeated use by a custom recipe may still expand the directory probe again.

## Evidence and reproducibility

Base [3c2b376](https://github.com/flext-sh/flext-infra/commit/3c2b376fc7bc43f5fcc7cfe18699eab9075e948b).
Local Linux probes used GNU Make 4.4.1, Git 2.56.1 and uv 0.13.13.
Jinja with a reconstructed Infra context reproduced the previous Makefile,
direnv file and release guard byte for byte before rendering the changes.
This checks template behavior independently of the packaged generator.
Require native convergence and CI separately.

| Experiment | Baseline | Candidate | Scope |
| --- | --- | --- | --- |
| Default, help and two contract selectors for each of 18 verbs | 38 outputs | Same stdout and stderr | Standalone Make in an isolated Git repository |
| Plain help, 31 interleaved pairs | 12 Git starts, median 32.22 ms | 6 starts, 16.74 ms | Make process wall time, no hooks |
| Inventory for 31 declared paths, 25 interleaved pairs | 32 Git config starts, 36.71 ms | 2 starts, 4.59 ms | Extracted upgrade reader, identical selected list, no network or locks |
| Remove one distribution after a second setup | Setup returned 0, native check returned 1 | Both returned 0 | Offline fixture with real wheels and the rendered sync fragment, same lock bytes |
| File named `_builtin_build_artifacts` | Make reported up to date | Recipe visible in dry run | Planning only, no artifact build |

Use two disposable checkouts with the same interpreter, filesystem and
configuration. Warm both before timing. Alternate the order and report the
sample count, medians and process counts. Trace outside the checkout using
`GIT_TRACE2_EVENT` on a separate untimed run. Count start events, restricting
to `config` for the isolated inventory. Never publish raw trace arguments.
Do not extrapolate these small samples to a complete upgrade or a CI bill.

### Verification sequence

- Render the standalone, attached and workspace cases. Check the second
  generator pass for a clean diff. Inspect the workflow events, cache paths,
  action versions and job permissions. A release PR should restore only.
- In disposable roots run `make help`, `make setup OPTIONS=Y`, then each
  provisioning goal separately with `-n`, `-q` and `-t`. Compare the tree,
  HOME, tool state, hook output and exit codes. Test a conflicting file and
  pre, replacement and post hooks. Retain failure if the runtime is absent
  for a hook that requires it.
- Run the real Git fixtures with absent, initialized, dirty and opted-out
  members. Repeat with invalid booleans and duplicate declarations. Assert
  unchanged locks and checkout state on reader failure. Compare the inventory
  with the Python declarations on the supported subset.
- In a disposable provisioned fixture repeat setup, uninstall one fixture
  distribution using its own interpreter and run setup again. Assert installed
  metadata from the real post-setup hook and compare lock bytes. Repeat with
  each selector above, then a malformed lock that must fail.
- Run the codegen tests below including slow cases. Run `make check` and
  `make tests`. Use `make check-full` and `make tests-full` for promotion.
  Reserve ordinary `make upg` for an authorized dependency change in a
  disposable lane. It can change locks and member manifests.

The regression tests live in `tests/unit/codegen/`.

| Contract | Files |
| --- | --- |
| Simulation, help and public selectors | `test_codegen_make_upgrade.py`, `test_codegen_make_verb_contract.py` |
| Inherited environment and recovery | `makefile_bootstrap_soundness_tests.py`, `test_codegen_make_environment.py`, `test_codegen_setup_submodules.py` |
| Initialization and publication | `test_workspace_root_setup_submodules.py`, `mise_lock_publish_tests.py` |
| Restore-only release guard | `test_ci_integration_branch_triggers.py` |

## Promotion and reversal

First integrate a verified producer revision. Then align the consuming
workspace pin and its dependency inputs in a separate change. Regenerate all
owned surfaces with that revision and run the same checks on a standalone
consumer, a workspace and a linked member. Compare selected gates, exit codes,
outputs and cold and warm time. Preserve the current CI checkout until member
coverage and locked dependency equivalence have independent evidence.
A change to checkout scope needs reconciliation with the
[workspace ADR](https://github.com/flext-sh/flext/blob/3013c44a0f41823dbca717e589e79b89620c9987/docs/architecture/adr/038-reproducible-setup-runtime.md).

Stop on drift, lost coverage, a changed lock during setup, an unexpected
writer or a failed guard. Revert the consumer pin and projections together.
Revert the producer change separately if its contract is responsible. Keep
the failed report and never discard unrelated work or remove a shared cache.

## Sources and revision history

- [GNU Make execution modes](https://www.gnu.org/software/make/manual/html_node/Instead-of-Execution.html)
  and [phony targets](https://www.gnu.org/software/make/manual/html_node/Phony-Targets.html).
- [Git config](https://git-scm.com/docs/git-config) and
  [submodule status and update](https://git-scm.com/docs/git-submodule).
- [uv synchronization](https://docs.astral.sh/uv/concepts/projects/sync/),
  [environment settings](https://docs.astral.sh/uv/reference/environment/)
  and [cache behavior](https://docs.astral.sh/uv/concepts/cache/).
- [Mise lockfiles](https://mise.jdx.dev/dev-tools/mise-lock.html) and
  [GitHub cache access](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching).
- 2026-12-12.1 · Marlon Costa · Recorded the producer changes, bounded
  measurements, regression coverage and consumer admission criteria.
