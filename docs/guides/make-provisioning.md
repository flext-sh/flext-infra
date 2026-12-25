# Make provisioning and inventory

<!-- TOC START -->

- [What to change and where](#what-to-change-and-where)
- [Admission and failure behavior](#admission-and-failure-behavior)
- [Mixed goals and attached members](#mixed-goals-and-attached-members)
- [Evidence and reproducibility](#evidence-and-reproducibility)
  - [Verification sequence](#verification-sequence)
  - [Selecting the provisioning regressions](#selecting-the-provisioning-regressions)
  - [Runtime and profile controls](#runtime-and-profile-controls)
- [Hosted tool cache boundaries](#hosted-tool-cache-boundaries)
- [Promotion and reversal](#promotion-and-reversal)
- [Sources and revision history](#sources-and-revision-history)

<!-- TOC END -->

Revision 2026-12-13.5 · 2026-12-13 · Marlon Costa <marlon.costa@datacosmos.com.br> · Datacosmos

This is the producer change record for the [FLEXT integration runbook](https://github.com/flext-sh/flext/pull/829).
It applies to outputs rendered from this revision. A member still pinned to
another Infra revision retains its previous behavior. See the
[execution context](execution-context.md) for runtime ownership and
[Make commands](make-commands.md) for the command catalog.

## What to change and where

| Entry point                                     | Owner under `src/flext_infra/`                                                     | Invariant and observable result                                                                                                                                           |
| ----------------------------------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Plain `make`, `make help`                       | `templates/project/base/Makefile.j2`                                               | Use the loaded catalog directly. An explicit pre, replacement or post hook keeps the existing dispatcher and order. A help request can still read Git metadata.           |
| `make check OPTIONS=Y` and equivalent contracts | Same template and verb definitions in `config/codegen.yaml`                        | No tool acquisition or project activation. Do not implement a second argument parser in a wrapper.                                                                        |
| `make setup` and `make upg`                     | Same Make template                                                                 | Guard nonexecuting modes before reaching recursive recipes. Preserve CI authorization, physical owner checks, normal jobserver propagation and explicit setup.            |
| Setup and lock publication                      | `templates/project/base/submodule_setup_recipe.j2`                                 | One shared Git reader. A missing manifest means no members. The upgrade root still participates. Preserve initialized and excluded checkouts.                             |
| Runtime ownership                               | `templates/project/base/runtime_context_recipe.j2`                                 | Batch path lookup for Make and direnv. Prove physical identity. Keep runtime attachment separate from the upgrade participation flag.                                     |
| Installation                                    | `config/codegen.yaml`, `templates/project/base/Makefile.j2` and generated `.envrc` | Keep acquisition separate from activation. Reconcile the selected runtime once per install recipe with frozen inputs. Keep the dependency update in the upgrade path.     |
| Release guard                                   | `templates/project/base/.github/workflows/release-plan.yml.j2`                     | Restore the existing key and run the guard on PRs. Reuse the upstream restore-only policy from PR 3130. Preserve deferred bytecode only for hosted release metadata jobs. |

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
7. Treat the absolute state directory as path data at both expansion boundaries:
   GNU Make and the recipe shell. Preserve literal dollar signs when reading
   environment variables, then export the derived lock path for a quoted shell
   expansion. Do not interpolate a path into shell source. The same rule applies
   to the inherited lock identity: nested provisioning must recognize the exact
   path already held. Keep the native `flock` and existing failure policy.
8. A generated Git hook resolves its toolchain in the invoking checkout's
   Mise scope. Provisioning a worktree must not require trusting a parent
   checkout or accepting an unrelated host tool declaration. Apply the native
   scope before resolving prek, then keep the declared hook and its gates.
   Repair this boundary in `workspace/setup_integration.py`; never bypass the
   hook or grant trust to an unrelated parent to obtain a commit.

## Mixed goals and attached members

GNU Make normalizes the flags before secondary expansion. Defer choosing
the provisioning prerequisite until then. Test both `MAKEFLAGS=--dry` and
`MAKEFLAGS=-Otarget`. A substring search of unparsed arguments confused
normal output options with touch mode and missed abbreviated long options.
The ordinary and maintenance handlers retain the recursive prefix.

When a single invocation names several goals including setup or upgrade,
conditionally serialize that Make process. A named prerequisite restriction
would still permit sibling goals to overlap. Preserve explicit keep-going
behavior. A single goal and unrelated multi-goal commands retain normal
scheduling. This restriction is local to one Make process. The separate native
provision lock serializes `setup` and `upg` for the same physical workspace.
Independent workspaces share a lock only while writing the Mise installation
or trust store. Nested Make inherits the workspace lock identity.
Use `mise install --dry-run-code` to avoid installation when every tool is
present. During installation, Mise rebuilds shims by reading tracked configs.
Only the install writer uses the workspace's own Mise state directory beside
its provision lock. This confines tracking to the workspace while explicit
trust commands keep the caller's state and installed tools remain shared.
Each distinct manifest resolves once with `mise lock --upgrade --bump`.
After source changes run `make gen` to regenerate managed files and lazy
exports, then `make lints` to validate the result.
Updating dependencies remains a separate authorized operation.

The bootstrap reader still asks Git for a superproject, reads paths with the
existing configuration syntax and compares filesystem identity. It now reads
all matching path records once. Disable pathname expansion and split records
only on newlines in the isolated shell. Reject duplicate keys or two names
claiming the same physical member. Keep the Git error when reading fails.
A linked worktree without a superproject keeps its own runtime. Do not infer
permission to upgrade a checkout from its ability to use the workspace.
The supported manifest uses single-line entries. Broader path support needs
a record-safe transport through Git, Make, the shell and the native reader.

## Evidence and reproducibility

The measurements below describe the 12 December baseline and its implemented
changes. They do not measure the current complete lifecycle or establish a
financial saving. In particular, the later removal of forced bytecode
compilation changes the workload; do not reuse the compiled-sync timing as a
current setup comparison.

Base [3c2b376](https://github.com/flext-sh/flext-infra/commit/3c2b376fc7bc43f5fcc7cfe18699eab9075e948b).
The [integration update](https://github.com/flext-sh/flext-infra/pull/3130)
at [9ee49fd](https://github.com/flext-sh/flext-infra/commit/9ee49fd65f17b9041aaebfcd2aa5725df59179e7)
already supplies the restore-only release guard and the cache writer tests.
The timing sample below predates that integration update; retain this revision
when reproducing the historical comparison.
A second 31-pair help sample after that update measured 32.36 and 16.56 ms.
All six hosted and self-hosted bytecode cases matched the upstream policy
in both rendered contexts. The release guard remained byte-identical.
Local Linux probes used GNU Make 4.4.1, Git 2.56.1 and uv 0.13.13.
Jinja with a reconstructed Infra context reproduced the previous Makefile,
direnv file and release guard byte for byte before rendering the changes.
This checks template behavior independently of the packaged generator.
Require native convergence and CI separately.

| Experiment                                                    | Baseline                                  | Candidate                                                   | Scope                                                                                                     |
| ------------------------------------------------------------- | ----------------------------------------- | ----------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| Default, help and two contract selectors for each of 18 verbs | 38 outputs                                | Same stdout and stderr                                      | Standalone Make in an isolated Git repository                                                             |
| Plain help, 31 interleaved pairs                              | 12 Git starts, median 29.73 ms            | 6 starts, 15.18 ms                                          | Make process wall time, no hooks                                                                          |
| Inventory for 31 declared paths, 25 interleaved pairs         | 32 Git config starts, 36.71 ms            | 2 starts, 4.59 ms                                           | Extracted upgrade reader, identical selected list, no network or locks                                    |
| Member positions 1, 4 and 31                                  | 2, 5 and 32 Git config calls              | 1 each                                                      | Real local submodules, standalone and workspace template contexts, 7 total Git starts each after batching |
| Two goals under `-j2`, no downloader available                | Both writers attempted acquisition        | Only the first attempted it, both still attempted with `-k` | Inverted goal order tested too, no successful installation claimed                                        |
| Remove one distribution after a second setup                  | Setup returned 0, native check returned 1 | Both returned 0                                             | Offline fixture with real wheels and the rendered sync fragment, same lock bytes                          |
| File named `_builtin_build_artifacts`                         | Make reported up to date                  | Recipe visible in dry run                                   | Planning only, no artifact build                                                                          |

Use two disposable checkouts with the same interpreter, filesystem and
configuration. Warm both before timing. Alternate the order and report the
sample count, medians and process counts. Trace outside the checkout using
`GIT_TRACE2_EVENT` on a separate untimed run. Count start events, restricting
to `config` for the isolated inventory. Never publish raw trace arguments.
Do not extrapolate these small samples to a complete upgrade or a CI bill.

The final local matrix exercised 72 nonexecuting cases in each of two
rendered contexts. Each had 26 positive controls that reached acquisition
with the downloader intentionally unavailable. These controls prove dispatch,
not a completed install. For the three attached positions, compare
`make check OPTIONS=Y` with the isolated bootstrap expression from the
rendered direnv file. Exercise ordered pre, replacement and post help hooks,
renamed sections, missing and malformed declarations, a duplicate claimant
and a detached linked worktree. Keep the approval tests on real platforms.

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

For the provision lock, use an absolute state directory containing a space,
apostrophe, double quote and literal dollar sign. Hold the workspace lock
before invoking each public provisioning verb. Require the process to wait
without changing the fixture; stop the waiter before releasing the lock. Check
an inherited lock separately through real recursive Make, and retain the
missing-`flock` negative control. Reuse the existing provisioning fixture so
these inputs strengthen coverage without adding another test execution.

At producer base `393826532a9167c5486fa97c1c2cc35a1b29f0b7`, both `setup` and
`upg` returned 2 for the state component `state's "$dollar"`, with an
unterminated shell quote before bootstrap. The candidate reached `flock` on
the exact path; a separate `flock` → child Make → nested Make probe returned
0 with identical state, lock and inherited identity. These Linux boundary
probes used GNU Make 4.4.1 and util-linux 2.41.5. They do not establish a
complete setup or platform coverage beyond that environment. Native producer
generation, the existing regression cases and exact-head CI qualify delivery.
On the lane incorporating integration `7889dc47`, native `make check` published
the Makefile and CI workflow, then reached a second generation with zero writes.
Ruff and Pyrefly reported zero errors. The six selected lock and simulation
cases passed in 47.83 s with zero runtime warnings under the strict pytest
policy. The eight existing configuration-invalidation cases also passed
(116.99 s); that result proves the recorder. The distinct 49-case
deduplication experiment below qualifies the actual consumers.

The actual commit then exposed an unscoped lookup in the installed Git hook:
Mise tried to read an untrusted parent checkout before starting prek. The owner
now renders its existing managed Mise policy into that lookup. The strengthened
native hook case passed in 13.48 s with zero runtime warnings. It runs real prek
with an untrusted parent and hostile inherited selectors, preserves the foreign
section's original environment, and still blocks a failing declared hook. The
installed hook must be refreshed through `make setup` before retrying the commit.
The next native setup rebuilt and installed the local distribution without the
cross-filesystem hardlink warning after placing `UV_CACHE_DIR` on the workspace
filesystem. It refreshed the installed hook through the public lifecycle.

The [first hosted run of PR 3246](https://github.com/flext-sh/flext-infra/actions/runs/49176666815/job/151279703008)
passed 972 primary cases and both hook contracts, but exposed a pre-existing
fixture defect before Make ran: repeated PATH entries containing a dangling
symlink made `Path.exists()` report absence and attempted a second creation.
The fixture now checks the directory entry without following symlinks. It
includes a real dangling link in a repeated directory, so this input is covered
on every host. The missing-flock rejection and no-effects assertion remain.

The generation regressions, including cache and bytecode cases, live in
`tests/unit/codegen/`. The installed-hook contracts live in
`tests/unit/workspace/test_setup_integration.py`.

| Contract                              | Files                                                                                                           |
| ------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| Simulation, help and public selectors | `test_codegen_make_upgrade.py`, `test_codegen_make_verb_contract.py`                                            |
| Inherited environment and recovery    | `makefile_bootstrap_soundness_tests.py`, `test_codegen_make_environment.py`, `test_codegen_setup_submodules.py` |
| Attached runtime                      | `test_codegen_make_member_runtime.py`                                                                           |
| Initialization and publication        | `test_workspace_root_setup_submodules.py`, `mise_lock_publish_tests.py`                                         |
| Hosted bytecode and cache writer      | `toolchain_make_tests.py`, `test_ci_tool_cache_reuse.py`, `test_ci_integration_branch_triggers.py`              |

### Selecting the provisioning regressions

The default PR suite excludes slow cases. Its pass count alone cannot
certify a change to provisioning. The Infra project extension in
[`ci-custom-post-steps.yml`](https://github.com/flext-sh/flext-infra/blob/0.12.0-dev/.github/ci-custom-post-steps.yml) owns
one explicit selection of slow node IDs. Keep those IDs there when moving
tests. The generated workflow mirrors the extension. Do not add new jobs,
a second checkout or a second installation to execute this selection.
The selection includes the existing host-lock wait, nested-lock,
missing-`flock` and native hook-isolation cases. A green primary suite
excludes these slow cases and cannot stand in for their execution.

On a PR, compare the checked-out merge result with the event base SHA.
Watch the rendered Makefile, direnv file, extension, scaffold planner,
facade planning cases and the test modules derived from each selector.
Pass the paths as separate arguments. With [Git diff](https://git-scm.com/docs/git-diff),
exit 0 skips the test process, 1 selects the contracts and other errors
fail the step. Quote the list in one `make tests TESTS="$MAKE_CONTRACTS"`
invocation. Each pytest run owns its own timestamped JUnit receipt under
`.reports/tests/`. Compare the executed node IDs across both receipts.
This extension is specific to Infra. No downstream project should inherit
these test paths.

**Selection is not execution.** A [pytest collection hook](https://docs.pytest.org/en/stable/reference/reference.html#pytest.hookspec.pytest_collection_modifyitems)
can still deselect an explicit node. Count the expanded parameter cases in
the job. The CI fixture exclusions in `tests/conftest.py` and
`src/flext_infra/config/tooling.yaml` also apply to a manual CI run of
`make tests-full`. Run the external installation case on a provisioned
developer machine outside CI, in an isolated checkout with registry access.
Local agents run these verbs through the command wrapper their environment declares.

```sh
make tests TESTS='tests/unit/codegen/test_codegen_setup_submodules.py::TestsFlextInfraCodegenSetupSubmodules::test_setup_is_repeatable_without_gitmodules'
```

The `resolved_make_templates` fixture obtains its own dependency locks via
`make upg`. Keep that operation in its disposable roots. Check for the
specific test name and a pass in the receipt. A skipped or deselected case
leaves that installation claim open.

**Why generation matters.** The
[first targeted run](https://github.com/flext-sh/flext-infra/actions/runs/48967898382/job/150611783151)
passed 2,419 primary cases and then stopped at an occupied
`FixtureProjectModelsConfig` binding in both activation cases. A new
facade entered composition before receiving its generated-file marker.
In `codegen/_conform/scaffold_plan.py`, use the existing
`_mark_facade_seeds` for both absent-file seeding and immediate stem
composition. Restrict it to catalog facades with no previous content.
Preserve the regular binding checks in Rope. Make tests read the published
Makefile when the fixture already generated it.

Exercise the full scaffold through `test_codegen_catalog_extensions.py`.
In the type facade test, import the provider from the fixture module that
actually defines it. An authored name collision must fail. An alias must
survive a second render and import in a fresh interpreter. Both projections
must leave the original file bytes untouched before publication.

The installation test proves three states. Check installed metadata after
a normal setup, repeat setup without changing the lock and remove the
fixture distribution. Require the isolated environment's interpreter to
observe [PackageNotFoundError](https://docs.python.org/3/library/importlib.metadata.html#exception-importlib.metadata.PackageNotFoundError)
before asking setup to repair it. A successful uninstall that only printed
a warning about an absent package is insufficient proof.

The [next run](https://github.com/flext-sh/flext-infra/actions/runs/48968719888/job/150614385382)
exposed an invalid precondition in the Mise publication fixture. Its root
has no tools. [Mise 2026.12.1](https://github.com/jdx/mise/blob/v2026.12.1/src/cli/lock.rs#L1446-L1501)
can leave an empty target without a lock. Seed a prior version-3 root lock
for native migration. Require the publication message, equality of root
and included bytes, and the original excluded bytes. Retain process output
on failure. Never fabricate a missing production lock.

The Git fixture declares a managed path named `flext-cor[e]` and excludes
`flext-core`. Both refer to the same local source commit. The original
recipe selected both checkouts. Disabling shell expansion does not disable
Git pathspec matching. Use [literal pathspecs](https://git-scm.com/docs/git#Documentation/git.txt---literal-pathspecs)
for both the status query and the update. Keep the option local to the
two commands. Require the declared package and an untouched excluded
checkout. No external clone or package index is needed for this test.

### Runtime and profile controls

The [third targeted run](https://github.com/flext-sh/flext-infra/actions/runs/48969271112/job/150616106222)
confirmed the authored collision and alias controls. It also exposed
a missing workspace precondition on help hooks. A parent runtime passed
explicitly on the command line can serve its child project. An unrelated
root must fail before a help hook executes. Environment variables cannot
select that session runtime. Apply the existing workspace prerequisite
only on hooked help. Plain help retains its direct catalog path.

A workspace-shaped member without an Infra supplier refuses provisioning
during Makefile parsing. Keep that refusal intact. Use the configured
workspace root distribution when exercising simulated provisioning and
the ordinary standalone distribution for the other profile. Check the
negative member case in `test_make_gen_root_contract.py` separately.

The [fourth targeted run](https://github.com/flext-sh/flext-infra/actions/runs/48969869618/job/150617994585)
passed native lock publication but exposed a second context source.
Pytest collection uses the CI token before each test fixture runs.
The existing test-scoped environment fixture must also isolate the
configured runner signal. Make independently detects GitHub Actions
even after the approval token is cleared. Exercise both contracts in each
profile. Explicit runner detection must reject `make -n upg` before any
recipe. Inside the local test scenario, verify all simulated flags and
unchanged files. Keep approval, collection and deployment contexts intact.

The [next run](https://github.com/flext-sh/flext-infra/actions/runs/48970410993/job/150619688427)
passed both simulation profiles. The explicit session case reached its
final assertion and tried to rediscover a Git owner from a directory that
only hosts a runtime. Compare all environment paths to the selected root
plus the configured environment directory. No new Git election belongs
in that assertion. Keep the independent checkout and runtime checks.

An additional offline experiment with the combined catalog and producer
used 25 interleaved warm samples. The old digest shortcut took a median
5.15 ms, frozen synchronization 44.19 ms and check-before-sync 9.10 ms.
The shortcut returned success after the distribution was removed.
A metadata lookup still raised `PackageNotFoundError`. Frozen sync restored
version 0.0.1 without changing the lock. After deleting an installed
module's bytecode, the check-before-sync variant left it absent. The
single compiled sync restored it. Keep these tradeoffs separate from
end-to-end workflow measurements.

## Hosted tool cache boundaries

The shared workflow fragments separate Mise from the Python cache. Both
keys include the runner OS and architecture. Mise depends on `mise.lock`
and `.mise.toml`. The Python key also tracks the Python version, `uv.lock`
and `pyproject.toml`. Changing only Python dependencies can now reuse
the Mise installation. An interpreter change invalidates both caches.

Mise and Python tool caches use exact keys. CI, Docs, Release and Release plan
restore those scopes; a miss uses normal provisioning. Only direct manual CI
on the integration or default branch, without a ref override, can save a
missing tool scope. There is no scheduled writer. A failed run can still save
reusable state under the declared `always()` conditions; setup success guards
the native prune step. PRs, releases and reusable invocations do not publish
these tool caches.

CI has a third, separate analysis scope. It contains the native analyzer and
Testmon state, restores the newest compatible lock-key prefix and saves per
commit. A SQLite `quick_check` verifies a restored Testmon database before use;
native analysis still validates source changes. An analysis cache hit is not a
proof that gates passed. Keep its writer policy distinct from tool-cache
publication.

Expect two tool lookups and, in CI, one analysis lookup. Compare restore plus
setup time, archive bytes and per-scope hits for matching runner images.
Recheck end-to-end duration and gate coverage. The current writer prunes
superseded entries of each scope on its own ref after a successful save;
manual cache maintenance owns wider cleanup. A setup failure alone does not
identify which restored entry caused it, so cache invalidation needs separate
causal evidence.

After setup failure, `toolchain_cache_save.j2` lists restored tool keys with
the current `GITHUB_REF`, verifies exact returned key/ref equality and
deletes only returned IDs. A borrowed base-branch cache is outside that
ownership. An empty listing does no work; GET or DELETE failure remains
a failure, including a concurrent deletion after listing.

This adds one GET per restored tool key on the failure path when its
listing fits one page; `--paginate` fetches more pages only when needed.
There is no added request on successful setup. GitHub CLI 2.106.0 restricts
`--succeed-on-no-caches` to `--all`, so key/ref absence is handled by
listing, not broad deletion or ignored HTTP errors. The tool writers and
analysis-cache lifecycle keep their existing conditions.

`test_ci_validates_evicts_and_prunes_its_caches` remains fast. The read-only
native Testmon snapshot from the configuration experiment recorded 34 file
dependencies for that node, including 13 Jinja files. They include
`toolchain_cache_save.j2`, `ci.yml.j2` and the typed templates receipt
`.testmondata-config/Infra.codegen.templates.sha256`, in environment
`toolchain-335cadf5adb3-e5b2bb45-1fc6939a`. These are recorded dependency edges;
the experiment changed the scaffold leaf, not only Jinja, so it does not
establish a separate Jinja-only invalidation result. The affected post-step
elects the existing slow writer contract.

Operational cache API validation was unavailable in the 2026-12-13 session:
the connector rejected the caches endpoint. No deletion was attempted.
Official API/CLI documentation supports the remote semantics; the rendered
contract checks configuration. Report native test and CI outcomes separately
from operational validation of the remote cache API.

Place a shared local uv cache on the same filesystem as the physical project
environment. Across filesystems, uv cannot use its link optimization and copies
files instead. Fix cache placement through native `UV_CACHE_DIR` configuration;
do not force copy mode merely to hide the warning, clone caches per invocation,
or remove a shared cache to make a run appear cold. Measure a real installation,
not only an already-synchronized environment.

Adopt the reviewed producer through the consumer's local
`make upg UPG_PACKAGES=flext-infra` path where available. Run `make setup`,
`make check` and `make tests` and review the generated diff before merging.
Align any authored cache readers with the consumer's actual pin. The
manifest and writer tests live in `test_ci_tool_cache_reuse.py`.

## Promotion and reversal

Count useful work at the execution boundary. A smaller Makefile, shorter
selector or successful cache restore does not by itself reduce cost while
preserving correctness. Reuse the current owners before adding a selector,
receipt, cache layer or wrapper.

| Boundary                 | Existing owner                                                                 | Proof required before removing work                                                                                                                                                                |
| ------------------------ | ------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Repeated test cases      | Native Testmon, configuration-dependency receipts and the project CI extension | Compare executed node IDs in the same job. After warming the database, change a consumed configuration leaf and require the affected tests to run. Preserve all cases and meaningful invalidation. |
| Reused gate proof        | `ci_tree_proof.j2` and the workflow's candidate checkout                       | The proof must name the actual candidate tree and applicable gates. A caller-event SHA cannot prove a different explicit `inputs.ref`. Cache integrity is not gate evidence.                       |
| Repeated inventory reads | `submodule_setup_recipe.j2` and `uv_lock_resolution`                           | Count Git/Mise starts within one unchanged phase. Reuse only after proving that the manifest, interpreter and declared inputs cannot change at the intervening boundary.                           |
| Shared cache eviction    | `toolchain_cache_save.j2` and native GitHub cache maintenance                  | Identify the failing entry and its ref. A setup failure does not prove cache corruption; deletion by key without a ref can affect other refs.                                                      |
| Consumer adoption        | Consumer locks, generated projections and the producer's integration SHA       | Upgrade through Make, regenerate, validate the consumer and compare its actual pin. Root-only CI is not evidence for every member.                                                                 |

The audit of base `39382653` found 13 repeated overlay cases in the same
[CI job](https://github.com/flext-sh/flext-infra/actions/runs/49135296831/job/151147600866).
The additional Make selection also included 36 fast dependency-group cases;
those 36 did not repeat in that run. Treat 49 as the potentially overlapping
population, not a fixed saving per run. The public configuration-invalidation
test in `pytest_runner_public_tests.py` exercises the existing recorder; a
selection change still needs evidence for the actual consumers it removes.

The follow-up used the native pre-commit suite as its warm baseline: 972 cases,
including all 49 from `test_pyproject_conform_overlay_ownership.py` (13) and
`test_pyproject_dependency_groups.py` (36), with complete accounting and zero
warnings. A read-only Testmon snapshot recorded all 49 against
`.testmondata-config/Infra.codegen.scaffold.sha256`, not the whole YAML file.
It also recorded 156 consumers of the scaffold receipt and 52 of the owner
YAML file, with nine in both sets: 199 distinct consumers. The unchanged root
overlay has the same 52 readers and adds no cases to that union. Receipts track
three-level sections: changing `retired_dev` invalidates other scaffold
consumers too. This is the recorded dependency set, not a claim of minimal
semantic coverage for that single nested field.

The experiment added only `flext-testmon-invalidation-probe` to
`src/flext_infra/config/codegen.yaml` at
`Infra.codegen.scaffold.project.retired_dev`, then invoked normal `make tests`.
The same environment (`toolchain-335cadf5adb3-e5b2bb45-1fc6939a`) selected and
executed exactly those 199 recorded node IDs, including all 49 cases and both
retirement parameters. The other 773 eligible tests were deselected. There
were no errors, failures, warnings or skips; accounting was complete. Suite
time was 23.53 s; total command time was 48.58 s. The execution uses
`--testmon-noselect` only to freeze the manifest already selected by collection.

The temporary item was removed without resetting Testmon. The source returned
byte for byte to SHA-256
`48c5e9cda8d435f08db699677b5c315cfd0e11786a7595bf8fe0a39361f0d902`.
HEAD, control-file hashes, installed-package fingerprint and the environment
record remained unchanged. The baseline capture-start SHA predates the local
commit; comparison used the actual checkout and file hashes, not that field
as a candidate identity. No third test pass was needed to establish selection.

This evidence permits removing the two fast modules from the additional
selection while keeping them in the primary suite. Relative to the selection
introduced in [PR 3246](https://github.com/flext-sh/flext-infra/pull/3246), that
removal reduced the historical complement from 87 to 38 parameter cases,
with all slow lock and hook contracts retained. It removed 49 forced additional
executions when the step runs, without establishing a fixed time or monetary
saving. This qualification covers the observed leaf and environment, not
every possible configuration change.

The later cache-writer and candidate-ref changes add two existing slow
selectors whose definitions have no parametrization decorators. The 87-to-38
comparison is historical; it does not report the new combined inventory.
Use a native collection receipt for that count.

Only non-draft pull requests without an explicit `inputs.ref` can reuse
same-tree evidence. Release dispatch runs the gates and binds the final
`proof` to the checked-out SHA requested by Release. An explicit reusable
workflow candidate skips `candidate` and `proof`. For an otherwise admitted run, `ci`
uses `!cancelled()` so a skipped dependency does not block its gates through
an implicit `success()` check. The existing failure, draft and event guards
still apply, and checkout uses `inputs.ref || github.sha`. GitHub's
[reusable workflow context](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations#github-context)
belongs to the caller; its event SHA cannot attest a different explicit
candidate. The [status-function contract](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions#status-check-functions)
supports this admission after a skipped candidate job.

The cache correction limits failed-setup invalidation to returned IDs for
an exact key and the run's ref. It does not attribute corruption to setup
failure. These are implemented producer behaviors with rendered configuration
contracts. No live scheduler experiment with distinct caller and candidate
SHAs was executed in this session, and operational cache API validation was
unavailable as recorded above. Keep native test and CI outcomes distinct from
those operational limits. Record their evidence and disposition in the linked
project record. Do not claim adoption from producer integration alone or
repeat a published optimization already present at the consumer's pin.

First integrate a verified producer revision. Then align the consuming
workspace pin and its dependency inputs in a separate change. Regenerate all
owned surfaces with that revision and run the same checks on a standalone
consumer, a workspace and a linked member. Compare selected gates, exit codes,
outputs and cold and warm time. Preserve the current CI checkout until member
coverage and locked dependency equivalence have independent evidence.
A change to checkout scope needs reconciliation with the
[workspace ADR](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/038-reproducible-setup-runtime.md).

Stop on drift, lost coverage, a changed lock during setup, an unexpected
writer or a failed guard. Revert the consumer pin and projections together.
Revert the producer change separately if its contract is responsible. Keep
the failed report and never discard unrelated work or remove a shared cache.

## Sources and revision history

- [GNU Make execution modes](https://www.gnu.org/software/make/manual/make.pdf#page=123)
  and [phony targets](https://www.gnu.org/software/make/manual/html_node/Phony-Targets.html),
  [unexpanded variable values](https://www.gnu.org/software/make/manual/html_node/Value-Function.html)
  and [exported variables](https://www.gnu.org/software/make/manual/html_node/Variables_002fRecursion.html).
- [Git config](https://git-scm.com/docs/git-config) and
  [submodule status and update](https://git-scm.com/docs/git-submodule).
- [uv synchronization](https://docs.astral.sh/uv/concepts/projects/sync/),
  [environment settings](https://docs.astral.sh/uv/reference/environment/)
  and [cache behavior](https://docs.astral.sh/uv/concepts/cache/).
- [Mise lockfiles](https://mise.jdx.dev/dev-tools/mise-lock.html),
  [configuration discovery](https://mise.jdx.dev/configuration.html#how-config-files-combine),
  [ceiling paths](https://mise.jdx.dev/configuration/settings.html#ceiling-paths) and
  [GitHub cache access](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching).
- [GitHub cache API](https://docs.github.com/en/rest/actions/cache),
  [GitHub CLI API parameters and pagination](https://cli.github.com/manual/gh_api)
  and [cache deletion in CLI 2.106.0](https://github.com/cli/cli/blob/v2.106.0/pkg/cmd/cache/delete/delete.go).
- [GitHub reusable workflow context](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations#github-context)
  and [expression status functions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions#status-check-functions).
- 2026-12-13.5 · Marlon Costa <marlon.costa@datacosmos.com.br> · Require
  canonical gates for an explicit candidate ref, distinguish implementation
  from operational qualification, and retain the historical selection counts.
- 2026-12-13.4 · Marlon Costa <marlon.costa@datacosmos.com.br> · Limit
  failed-setup cache eviction to exact key/ref IDs, preserve HTTP failures,
  and record request cost, causal limits and native template dependencies.
- 2026-12-13.3 · Marlon Costa <marlon.costa@datacosmos.com.br> · Qualify
  native invalidation before removing 49 repeated fast cases; repair the
  missing-flock fixture for repeated dangling symlinks exposed by hosted CI.
- 2026-12-13.2 · Marlon Costa <marlon.costa@datacosmos.com.br> · Preserve
  literal provision-lock paths, distinguish process and host serialization,
  scope the generated Git hook to its invoking checkout, and reconcile
  tool/analysis cache boundaries with the current producer.
- 2026-12-13.1 · Marlon Costa <marlon.costa@datacosmos.com.br> · Split
  hosted tool caches by lock inputs and documented consumer rollout.
- 2026-12-12.8 · Marlon Costa · Verified session paths against the elected
  root without repeated repository discovery in the test.
- 2026-12-12.7 · Marlon Costa · Isolated runner detection inside tests
  and added explicit checks that CI rejects simulated upgrades.
- 2026-12-12.6 · Marlon Costa · Applied the workspace prerequisite to help
  hooks, corrected the workspace simulation fixture and measured warm repair.
- 2026-12-12.5 · Marlon Costa · Traced CI selection and receipt boundaries,
  fixed first-generation ownership and retained authored collision controls.
- 2026-12-12.4 · Marlon Costa · Restricted Git to literal submodule paths,
  strengthened the repair proof and connected selected slow tests to CI.
- 2026-12-12.3 · Marlon Costa · Reused the integrated cache policy, removed
  duplicate producer changes and kept the hosted bytecode conditions.
- 2026-12-12.2 · Marlon Costa · Added mixed-goal scheduling, normalized
  flags, attached checkout discovery and repeated the measurements.
- 2026-12-12.1 · Marlon Costa · Recorded the producer changes, bounded
  measurements, regression coverage and consumer admission criteria.
