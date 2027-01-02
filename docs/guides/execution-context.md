# Execution context

<!--
Revision 2026-12-13.14 supersedes 2026-12-13.13.
Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos.
-->

<!-- TOC START -->

- [Runtime is the authority](#runtime-is-the-authority)
  - [Post-install cold atomic resource ownership](#post-install-cold-atomic-resource-ownership)
  - [Native-bootstrap task route: flext-0029c](#native-bootstrap-task-route-flext-0029c)
  - [Amendment 2026-12-22: publish on v\* tag](#amendment-2026-12-22-publish-on-v-tag)
  - [Catalog, Templates, and Semantic Refactoring Boundaries](#catalog-templates-and-semantic-refactoring-boundaries)
- [Canonical architecture checkpoints](#canonical-architecture-checkpoints)
  - [Mod Service, Workspace Sessions, and Receipt Verification](#mod-service-workspace-sessions-and-receipt-verification)
  - [Governance, Layer-0 Config, and Toolchain Repair](#governance-layer-0-config-and-toolchain-repair)
  - [Facade Projection and Model-to-Protocol Generation](#facade-projection-and-model-to-protocol-generation)
  - [Provider Election, Source Bindings, and Native Module Resolution](#provider-election-source-bindings-and-native-module-resolution)
  - [Recursive Component Composition and Holder Election](#recursive-component-composition-and-holder-election)
- [Namespace migration](#namespace-migration)
  - [Independent Native Checks and Testmon Execution (ADR-029)](#independent-native-checks-and-testmon-execution-adr-029)
- [New projects](#new-projects)
- [Environment activation](#environment-activation)
  - [Shell activation published by setup (2026-12-19)](#shell-activation-published-by-setup-2026-12-19)
  - [Make Activation, Packaged Resources, and Hatch Wheel Packaging](#make-activation-packaged-resources-and-hatch-wheel-packaging)
  - [Producer Authentication and Cold-Import Verification](#producer-authentication-and-cold-import-verification)
  - [Editor Settings, Pyrefly Analysis, and Tooling YAML Pairs](#editor-settings-pyrefly-analysis-and-tooling-yaml-pairs)
  - [Mise PATH Composition and Beads Server Environment](#mise-path-composition-and-beads-server-environment)
- [Dependency locks](#dependency-locks)
  - [Member Lock Composition and Upgrade Guard (ADR-030)](#member-lock-composition-and-upgrade-guard-adr-030)
  - [Development Groups, Typing Policy, and Git Requirement Lines](#development-groups-typing-policy-and-git-requirement-lines)
  - [Deptry Detection, Dependency Repair, and Cold Initialization](#deptry-detection-dependency-repair-and-cold-initialization)
- [Runtime environment](#runtime-environment)
  - [Heavy-gate admission (ADR-032)](#heavy-gate-admission-adr-032)
  - [Check engine contract](#check-engine-contract)
- [Setup orchestration and shared capabilities](#setup-orchestration-and-shared-capabilities)
- [Mise toolchain](#mise-toolchain)
  - [Self-Managed Mise and Reality Proof (mise-proof)](#self-managed-mise-and-reality-proof-mise-proof)
  - [Member guide projections](#member-guide-projections)
  - [Generation Staging, Transaction Journals, and Modernization](#generation-staging-transaction-journals-and-modernization)
- [SonarCloud exclusions](#sonarcloud-exclusions)
- [Bootstrap credentials](#bootstrap-credentials)
- [Evidence and checkpoints](#evidence-and-checkpoints)
  - [Publication Receipts and Pytest Profiles](#publication-receipts-and-pytest-profiles)
  - [Architecture Checkpoints and AST Rule Catalogs](#architecture-checkpoints-and-ast-rule-catalogs)
  - [Rope Superclass Resolution, Lazy-Init Planners, and Candidate Overlays](#rope-superclass-resolution-lazy-init-planners-and-candidate-overlays)
  - [cProfile Thread Isolation and Performance Diagnosis](#cprofile-thread-isolation-and-performance-diagnosis)
  - [Runtime Verb Costs Measured 2026-12-12](#runtime-verb-costs-measured-2026-12-12)
  - [Candidate File-Effect Composition and Constant/Model Normalization](#candidate-file-effect-composition-and-constantmodel-normalization)
  - [Lazy Initializer Ownership and Transaction Failure Recovery](#lazy-initializer-ownership-and-transaction-failure-recovery)
- [Check gate partitions](#check-gate-partitions)
  - [File Gate, Type Diagnosis, and Stage Partitioning](#file-gate-type-diagnosis-and-stage-partitioning)
  - [CI Setup, Early Bootstrap Receipts, and Git Reference Migration](#ci-setup-early-bootstrap-receipts-and-git-reference-migration)
  - [Testmon/Toolchain Caching, SSH Gate Receipts, and Smells Enforcement](#testmontoolchain-caching-ssh-gate-receipts-and-smells-enforcement)
- [Census consumer evidence](#census-consumer-evidence)
- [Abstraction-boundary project identity](#abstraction-boundary-project-identity)
- [Service foundation](#service-foundation)
  - [Core, CLI, and Infra ownership](#core-cli-and-infra-ownership)
- [Import normalization](#import-normalization)
- [Mod source inventory contract](#mod-source-inventory-contract)
  - [Source Inventory, Single-Rule Selection, and Source Previews](#source-inventory-single-rule-selection-and-source-previews)
  - [Journal Footprint, Child Profiling, and CLI Route Selection](#journal-footprint-child-profiling-and-cli-route-selection)
  - [SARIF Receipts, Pytest Deadlines, and Duplication Assessment](#sarif-receipts-pytest-deadlines-and-duplication-assessment)
- [Workspace snapshot and analysis engine](#workspace-snapshot-and-analysis-engine)
  - [Single-Project Repository Snapshot and Memoized Facts (ADR-028)](#single-project-repository-snapshot-and-memoized-facts-adr-028)
  - [Profiling a root verb](#profiling-a-root-verb)
- [Related Documentation](#related-documentation)
  - [Workspace settings type correction (2026-11-02)](#workspace-settings-type-correction-2026-11-02)

<!-- TOC END -->

## Runtime is the authority

Local agents run commands through the command wrapper their environment declares,
which forwards the argument vector to `flext-infra run -- COMMAND [ARG...]`.
FLEXT Infra owns platform detection and the configured execution budget.
Linux reads CPU and memory ceilings from the current cgroup and its ancestors.
A process already inside both ceilings stays in its group. Otherwise a probe
checks the effective user scope before launching, retaining tighter inherited
limits. If verification is unavailable, the command runs once with a warning.
A missing executable exits 127 without printing arguments.

In-process CLI owners call `u.Infra.apply_verb_budget()` for the same niceness
floor and tool parallelism limits. `u.Infra.capped_parallel_env(env)` returns
the environment overrides without mutating the caller. The typed
`config.Infra.execution_budget` owns both `nice_floor` and `max_parallel`.
The Make admission queue still controls heavy gates. Keep bootstrap and
internal recipes independent of the installed host runner.

Staged file materialization consumes the CLI pipeline worker setting from its
declaring CLI settings owner. Infra settings declare only their own namespaced
inputs; they do not duplicate or forward that provider-owned setting.

Git porcelain is an external fixed-column protocol: leading status spaces are data.
The Git status report preserves them at its typed field boundary, independently of
the normal whitespace normalization of other contract strings. Fleet census path
extraction consumes that unchanged protocol before applying its configured offset.
The identity snapshot embedded in gate receipts preserves the same raw status
columns when it receives the observation. Re-validating the snapshot must not
strip a leading status space that the original status reader already preserved.

Refactor-policy selection belongs to the existing project policy owner rather than
file discovery. It delegates input loading to the managed-artifact owner. The native
Rope method-transfer catalogue preserves its composed `u.Infra` public capability,
repository override precedence, and configured default scan roots.

Quality and refactor policy reads validate the captured strict YAML declaration
without classifying Python source. Invalid Python remains input to the native lint
and fix consumers, which report its original syntax finding. Consumers that need
governance kind retain native project-fact discovery and its failures.

Parameter retirement must preserve every native body binding. A used parameter
without a declaration default cannot be removed through the SDK's default-inlining
operation. Qualify the SDK's identity-bound replacement on the real consumer before
adding a retirement declaration or capability; an unused-parameter abstraction
does not address that migration.
For an explicit replacement, the existing native Restructure request authenticates
the exact parameter identity before rewriting its body references. The current
Contracts owner stages those changes into its captured source view. The retirement
guard checks identity-bound occurrences within the native function region. It
excludes formal tokens and caller keyword labels while retaining body reads,
writes, deletions, and any remaining occurrence without an identified keyword
role. Native ChangeSignature then removes the parameter and updates positional and
named callers.
The keyword-label query authenticates the SDK's real `Occurrence` at the existing
runtime-type boundary, after the region, formal-token and access checks. This
retains the SDK's treatment of quoted references and supplies its native origin
to the protocol-organization phase. That phase owns relocation of the legacy
capability to its external protocol owner and verifies the public binding in the
same candidate; the legacy generated holder is not an authored update target.

The SDK's `ChangeSignature.get_changes` removal path preserves surviving
keyword-only parameters for changes confined to one declaration. It still refuses
positional-only signatures, hierarchy-wide removal involving keyword-only
parameters, and removal of a variadic binding while keyword-only parameters remain.
The elected revision comes from `Infra.codegen.toolchain.uv_override_dependencies`:
native generation projects that declaration into project metadata before
`make upg` resolves its lock; `setup` installs the locked source.

Audit report publication accepts the JSON writer's Result before writing
Markdown. A failed JSON destination must escape through the current Result
boundary with its original exception; a successful audit cannot discard that
failure or claim that both reports were published.

The first bound source-map access captures membership and source values together
through the same scoped discovery and native source view. A metadata-only key
memo cannot separate that access from its original content observations: a file
changed or deleted before later value access must not establish a second epoch.
Unread bindings fail after closure; captured values remain available without
another filesystem read. Performance repairs reuse authenticated original
inventories rather than postponing their content observations.

A selected package initializer is already an unconditional projection target.
Affected-consumer election excludes that same destination before querying the
bound source map; it still authenticates every other affected initializer through
the original view. Planning retains the member's complete source and import
observations before admission, and publication verifies that same read set.

Generated-rule fingerprints serialize selected rule identifiers through the
canonical JSON value contract while retaining their existing sorted JSON bytes.
Generated facade bases are narrowed through the native class predicate before
class-name queries; unresolved or non-class generated bases retain their existing
reprojection treatment, and authored binding failures remain explicit.
Provider classification composes native types in every family and structural
protocols only in the protocol family. A module-level family class (a model
declared beside its part class) fails generation with the part class it must
move into: facades publish classes through MRO composition. A PEP 695 generic
member class remains inherited from its family part, with its original identity,
parameters, bounds, defaults, variance and constructor. Automatic facade rendering
adds no type-only shadow. An explicit `Name: TypeAlias = Part.Name` specializes
the bare class without its parameters; a PEP 695 `type` declaration creates a
non-callable `TypeAliasType`. Opening a facade loads its direct parts and none of
the subfolders below them. Each render retires only a generated guard made entirely
of exact inherited member aliases, recognizing both the former annotated form and
the direct form. Each binding must repeat the effective native C3 member identity.
Authored specializations and unrelated guarded declarations remain intact. Any
now-unused typing imports retire with their redundant bindings. The public module
skeleton context retains its explicit `publications` input and template behavior;
the facade producer leaves that input empty. This does not change the native
namespace, provider, collision or Protocol-marker admission contracts.
A stale
generated `Name = Name` publication retires with its import once the name is
reached through a retained base or no longer binds a class.
Metaclass ancestry uses the SDK's native `BuiltinType` identity instead of
assuming every MRO entry exposes a class name and a non-null module.

For the active complete facade-generator rewrite, resume from the branch-matched
root plan, section `Handoff de retomada — 2026-10-30, chat 01a18a11`, at
`.kilo/plans/2026-10-28-gen-mod-parametrization-performance/plan.md`, and work record
`flext-u9h2i`. It records the shared owners and failed/partial Make receipts;
source implementation is not runtime acceptance. ADR-018 owns the template
clarification: existing templates are the base of existing-module refactoring,
filled from the current Infra Rope semantic inventory via typed contexts.
Never substitute physical source after a candidate parse failure or repair a
generated initializer manually. Preserve the first cause and fix its producer.

Generation must remain importable before repairing projections. Authored component
facades that share ancestors must impose compatible C3 precedence; reordering a
generated outer facade cannot repair contradictory component hierarchies. Repair
the authored composition first, then regenerate through `make check`. Unresolvable
source ancestry remains an error, never a reason to drop a component silently.
An explicit base already inherited by another component follows that component
in the authored base list, preserving Python's subclass-before-parent precedence.
Outer compositions omit redundant direct ancestors when their declared components
already provide those capabilities.
Documentation components consume shared URL, scope and report behavior from their
base component, never from the outer facade that imports and composes them.
Extracting a facade must preserve its authored methods as well as its bases.
This includes the public Core operation-logging decorators used by generation;
an extracted payload helper does not replace the decorator's executable body.
The Git composition includes the declared-requirement source parser used by
repository discovery. Repository identity validation and dependency parsing share
that owner rather than duplicating URL normalization.

Make applicability is a layer-zero contract, independent of the configuration
singleton and its models. Configuration models and codegen consume the same
`make_contract` owner; importing it must not initialize `config`. This preserves
the acyclic configuration boundary required by ADR-005 during cold CLI startup.

### Post-install cold atomic resource ownership

The SDK CLI owns atomic IO. The post-install authenticated import guard consumes
its existing native `atomic_file_state` implementation before framework imports,
not an Infra-local reader. The declared stdlib closure comprises `atomic_file_state`,
`atomic_file_read`, `atomic_file_descriptor`, `atomic_parent_descriptor`,
`atomic_parent_failure` and `atomic_file_path`. Public SDK wrappers construct typed
states and receipts from the original native capture without rereading it.

Resource declarations explicitly identify their package owner and source closure.
Resolve that package through the existing `declared_package_dir` source boundary,
without importing package initializers, parent-root traversal or checkout discovery.
Rendering captures every original source state, and publication retains the closure
beside the primary resource witness. A cold projection may use its own explicit
bootstrap namespace and the original relative-import sources; it must not fabricate
an initialized SDK package or duplicate the IO implementation. Ordinary SDK import
semantics and backend descriptor identity remain unchanged.

The approved `flext-0029c` cutover below supersedes the `flext-2e7wy.1`
pre-install resource proposal and its HOLD. Do not enroll
`validate/native_bootstrap.py`, a copied bootstrap destination or supplemental
setup dependency group to restore that admission path. Original captured bytes,
source currentness and atomic-reader handoff remain obligations of the actual
post-install guard and its consumer. They do not authorize an authored operation
before native provisioning or authenticate a preceding installation. This ownership
contract is not implementation or runtime acceptance evidence.

### Native-bootstrap task route: flext-0029c

For `flext-0029c` only, diagnosis, real runtime, refactoring and applicable gates
use the **direct public `flext-infra` CLI**. Make integration comes **last**, after
the native public path is proven. This overrides older Make-only instructions for
this task, not the command policy for other projects or work. The
[local FLEXT law](https://github.com/flext-sh/flext/blob/0.12.0-dev/.agents/skills/flext-law/SKILL.md#sources-generation-and-commands)
records this bounded exception; [parent
ADR-010](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/010-unified-project-standardization-via-codegen.md#2-common-verb-surface-for-every-project)
retains the common lifecycle contract. Reuse existing public operations and their
typed owners, not raw tools, private-module execution or a second dispatcher.

The only UV lock writer is generated `make upg`, which runs native `uv lock
--upgrade` at the dependency composition root. Its FLEXT Python steps run from
the runtime environment `<RUNTIME_ROOT>/.venv` that setup provisioned; a missing
environment fails the verb. Before resolution, the FLEXT framework
distributions the lock carries are re-resolved to their declared tips and the
runtime is installed from that resolution, so that environment runs the CLI the
Makefile was generated from. Then `flext-infra deps
cooldown-admission --repository-root <root>` asks native `uv pip compile`, under
each project's own `[tool.uv] exclude-newer` cooldown (ADR-030 release
eligibility), which registry requirement lines it refuses. A refused floor or
pin that `[tool.flext.upg]` records as upg-owned is dropped, so the native `uv
lock --upgrade` chooses the newest release the cooldown admits. Every other
refused line (authored, or projected by a named SSOT key) and every dev-group
pin of a FLEXT-managed tool of `Infra.codegen.scaffold.project.dev` is reported
at once, with its owner and uv's own explanation (cutoff and newest admitted
release), before the upgrading resolution. Before that scan, the same admission
binds every `[tool.uv] override-dependencies`, project, extra and group line of a
distribution that `Infra.codegen.toolchain.uv_override_dependencies` overrides
to the declared direct reference (extras and marker kept). Generation would
project that reference only after it ran on the previously installed fork, so
without this step a stale fork pin (for example a Rope commit missing the API
the upgraded generator calls) survives `make upg` and fails `make check`.
After resolution, `flext-infra deps
upg-bounds --repository-root <root>` writes each upg-owned floor (`floors =
[...]`) or pin (`pins = [...]`) from the project's own `uv.lock`, so an owned
bound is always inside the window, and the locks record it without upgrading.
Current generated `make upg` converges the root Mise lock before this Python
lifecycle: native `mise lock --upgrade`, then `mise lock --bump` only when its
JSON preview is not `[]`. The root and the first governed checkout for each
distinct Mise manifest resolve natively. Later byte-identical members
receive the corresponding lock by atomic rename. A resolution failure stops
`make upg` with the member's committed lock left in place.
No final `deps repair-mise-platforms` pass runs. That public route remains for
direct callers: it admits each governed root's own manifest, lock and installed
reader, runs `mise lock --upgrade` without `--bump`, and requires `mise lock
--check` to prove the configured platform coverage, metadata and sidecars.
Native Mise owns these formats and every write; an absent input or the first
native failure remains a failure. Reader admission and both lock commands share
the existing Mise executable owner's runtime scope: the declared project
filename, the runtime discovery ceiling and runtime-local global/system
configuration, as generated Make uses. The repair route explicitly removes
inherited profile, alternate-file and config-disabling selectors because process
environment mappings are overlays. Native project configuration and tool
data/cache/provider inputs retain their existing owners; other Mise routes keep
their current selection behavior. Installed `workspace verify-lock` delegates
freshness and closure checks to native `uv lock --check`, not an Infra marker
evaluator or graph walker. These commands remove inherited project/interpreter
selectors through `make.native_environment_unset` and pass the elected root and
interpreter explicitly. Verification does not rewrite locks. The new upgrade
route remains a target until native help and execution prove it.

The integration branch owns the issue-comment workflow for exact-head
operations on an open same-repository PR. The generated
`infra-maintenance.yml` listens only for newly created comments. Manual CI
cannot run either maintenance job. The template adds projection-only
generation to native maintenance. A repository writer requests
`/infra-maintain <full PR head SHA>` for native Makefile/package generation,
upgrade, frozen setup and checking. Its outputs remain Makefile,
pyproject.toml, uv.lock and mise.lock.

`/infra-generate <full PR head SHA>` requests projection generation from the
installed locked runtime, independently of dependency upgrade. It invokes the
public `codegen generate` surfaces makefile, pyproject, mise-config, envrc and
workflows. The existing surface contract and captured codegen inputs supply
the destination list, including the declared workflows and
`.pre-commit-config.yaml`. No workflow filename inventory is copied into the
runner. The operation compares lock bytes and modes before and after both
generation passes and qualification. A second pass must preserve every
projection byte, mode and absence. Frozen setup and checking must preserve that
fixed point. Any unexpected tracked or untracked destination blocks export.

Both operations build with read-only repository permissions. A separate job
rechecks the requested PR head, validates the generation payload's bounded
paths and creates an immutable Git candidate from the native outputs. It
executes no candidate code and advances no ref. The connector compares the
candidate against the requested parent and advances the PR ref with an
expected-head lease and `force=false`, triggering ordinary PR validation.
Approval CI continues to install frozen locks. The generation listener becomes
available only after the canonical producer has regenerated and published the
workflow; changing its template alone does not activate it.

Bootstrap rollout uses the existing declared `codegen generate` surfaces for makefile,
pyproject, mise-config, envrc and workflows. Each retains normal native admission and
publication. Component publication does not replace full generation acceptance or
justify a speed claim against a larger workload. The input-stage log includes its
native PID so profile/process evidence is bound to that invocation, not a shared
latest-artifact filename.

Scoped template generation elects the tooling context it consumes without
projecting unrelated Python sources. The `markdown` surface reads the declared
Rumdl policy through the same native tooling election used by scoped metadata;
it publishes only its selected configuration. Source-derived metadata and custom
generation retain their existing initializer and facade planning. A missing
unselected Python provider cannot expand a template-only request into that source
cohort, and invalid selected tooling still propagates its original failure.

The setup integration owner also requires native lazy-export publication in the
initial authorized bootstrap. Its authored
`src/flext_infra/workspace/setup_integration.py` declares
`FlextInfraWorkspaceSetupIntegration` in `__all__`; the owning public package is
`flext_infra.workspace`. The root package and `services` need no new export for
this class. The existing workspace route owner already publishes both commands.

Use the following order in the exact candidate's installed locked runtime:

1. Keep the bootstrap importable while its generated workspace initializer is
   stale. A package-level import of the new class in the generation executor
   would require that export before generation could repair it. The workspace
   route table also resolves both setup handlers when any workspace command is
   registered.

2. Publish the selected package through the existing public generator:

    ```bash
    .venv/bin/flext-infra codegen generate --root "$PWD" --scope self \
      --what lazy-init --module flext_infra.workspace
    ```

   The required destination is
   `src/flext_infra/workspace/__init__.py`. The native generation receipt owns
   the complete path cohort, including any selected descendants and coupled
   dependencies. Preserve that cohort; do not replace it with a manually
   predicted file list or edit the initializer. The separate
   `codegen lazy-init` command checks drift and does not publish.

3. Once that native cohort exists in the bootstrap checkout, migrate the
   authored consumers to their existing package aliases:
   `workspace_services.FlextInfraWorkspaceSetupIntegration.authorize_envrc` in
   `codegen/_conform/execute.py`, and
   `workspace.FlextInfraWorkspaceSetupIntegration.authorize_environments` /
   `workspace.FlextInfraWorkspaceSetupIntegration.install_hooks` in
   `services/cli_routes_workspace.py`. Remove their direct imports from
   `workspace.setup_integration`. Generation does not rewrite authored consumer
   imports; this source change follows the existing import/refactoring owner.

4. Repeat the same native generation after the consumer change, then qualify
   the coherent source-and-projection candidate through frozen setup, checking
   and the real public setup integration tests. Preserve lock bytes and modes
   and require the generated cohort to remain at its fixed point before
   publication.

Lazy-init has a dynamic surface contract: its `destinations` is `None`. It is
not another component of the bounded `/infra-generate` payload. Its existing
path guard remains unchanged; the initial authorized bootstrap owns this
additional native surface and its receipt.

This reconciliation retains the integration branch's checked-in Makefile, Make
protocol projection, Mise configuration, workflow and workspace initializer.
Their source changes still require native publication, together with the generated
Make commands guide whose source belongs to the parent workspace. The retained
projections do not activate the new listener or lazy exports; the retained Makefile
does not invoke the new setup integration routes.
Current provider adoption, native projection publication and the declared CI remain
unqualified for this combined candidate. The resolved maintenance review remains
closed; this status records the remaining publication work.

A read-only conformance CHECK keeps the stale-projection failure and reports each
pending destination's observed and normalized desired SHA256 digests, modes and
escaped-byte diff. The diff remains bounded to 40 lines per destination and states
whether it was truncated; its digests always cover the complete bytes. Absence is
distinct from an existing empty file. This diagnostic neither publishes a projection
nor qualifies a partial diff as a complete artifact.
CHECK compares the admitted normalized plans after verifying their original file
and read-only input observations. APPLY publishes those same admitted bytes and
modes. Neither path repeats normalization after admission; removing that duplicate
work does not establish a measured performance improvement.

The operator approved one narrow pre-proof QA change: expose a named prerequisite-only
stage at the existing Docker proof template owner. It contains the declared operating
system packages and runtime user, without Python, Mise, uv or warmed project caches.
Native Docker may select that stage to run the real generated Makefile against an
isolated candidate. Do not change test cases, assertions or expected results until the
direct subsystem and cold-bootstrap executions have succeeded. This stage is a host
prerequisite, not a second installer or an exception to runtime-first acceptance.

Before worker coding, align the affected authored documentation and local route
with the canonical universal law, the observable-runtime testing rule and the
canonical `make-check` and `verification-loop` skill sources. Do not edit installed `~/.agents/` copies or
duplicate universal rule bodies. Establish the actual public runtime contract,
repair its existing owner and prove the real consumer before changing tests;
tests and gates confirm behavior rather than define it.

An activated local verb runs the checkout's own `make setup` when its physical
runtime interpreter is absent. This also applies to pre-push checks and verbs
with `OPTIONS=N`. Setup rejects credential-bearing global Git URL rewrites
before tool installation. Help and contract display skip provisioning. CI provisions
the checkout before invoking its verbs.

**Approved native cutover (`flext-0029c`).** Provisioning uses native Mise and uv,
not a custom Python bootstrap or its translation into AWK, shell, Taplo or another
lock/installer parser. Acquire Mise through its official installation mechanism;
Mise interprets its own configuration and lock and provisions Python and uv.
Native uv project/workspace discovery then runs `uv sync --frozen` into the
runtime owner's physical `.venv`. No authored Python script, inline admission,
copied bootstrap resource or installed FLEXT operation runs before provisioning
succeeds. Python executed by uv's native build backend is package installation,
not an authored bootstrap. Make sequences native operations and preserves failures.
`mise exec` owns the lifecycle's tool environment and `PATH`; Make must not replace
that result with the caller's pre-execution path. UV owns creation of `.venv`.
The shared native environment boundary removes an inherited
`MISE_PYTHON_UV_VENV_AUTO` request so executable discovery cannot start a second
environment creator. Acquisition passes only options supported by the official
installer, which places Mise at its default `~/.local/bin/mise`
(`~\.local\bin\mise.exe` on Windows): one executable shared by every checkout,
installed with the pinned `MISE_VERSION` only when absent. The rendered
`.mise.toml` declares `min_version` as the pinned release, so Mise itself refuses
an older acquisition executable, and execution resolves the pinned self-managed
release through `mise which mise`. No checkout keeps its own Mise copy.

Native executable discovery uses `mise which <binary>` in the authenticated
configuration root with locked mode retained. Each lookup sets its discovery
ceiling to that physical owner's parent; an inherited caller ceiling cannot elect
another owner's tool. It must not turn the resolved active
version into `--tool <selector>@<version>`: that is a new command-line request,
not the original configured request and its lock binding. In particular, a tool
declared `latest` and already installed from its lock must remain discoverable
before upgrade advances that lock. Direnv's `mise env --shell bash` invocation
runs with `MISE_LOCKED=0`, just as discovery does: reading the configured
selection writes nothing, and a lock that misses one declared tool must not stop
activation. The setting stays local to the activation command so explicit upgrade
operations retain their declared resolution behavior.
Make, its shared runtime reader, setup and
direnv consume the same configured native selection without a host-PATH fallback,
custom lock parser or second resolver. Setup always bootstraps and never fails on
lock drift (operator order 2026-10-24): `uv sync --frozen` installs the committed
`uv.lock` without re-resolving or rewriting it, and a locked `mise install`
installs the committed `mise.lock` entries. When the lock misses a declared tool
(native `mise install --dry-run`), setup installs without locked mode and restores
the lock bytes. A lock that pins no Mise release, and a missing `uv.lock`, still
stop setup. Check
reports drift through `uv lock --check`; upgrade alone advances versions and
writes the native locks, through the declared self-managed Mise release.

Within one Make evaluation or direnv activation, the shared readers authenticate
the physical project and its Git root once. The bootstrap reader receives that
Git root; the runtime reader receives the bootstrap root already elected from
the original submodule declaration. These are distinct inputs, not aliases for
one assumed repository root. Git lists its repository-local variable names
once per evaluation. Each reader uses those names to remove inherited Git
selectors in its own subshell while retaining credential configuration. Outside an
authenticated source composition, native UV elects the workspace and must satisfy
both Git-scope and project containment.
Make transports the roots through its override variables; direnv assigns them
before local overrides can run. No context persists across activations.
Git attachment authenticates the composed runtime. ADR-030 excludes those members
from the UV workspace to retain their own locks while binding their sources as
editable paths in the root. That lock exclusion does not give an attached member
a separate runtime. Independent consumers and standalone checkouts retain their
own physical environments.

Mise election before workspace discovery and activation after `.envrc.local`
remain separate: their roots and inherited environment can differ. The Git
reader simplification does not remove Mise calls or establish a latency gain;
qualify it through native root, attached-member, excluded-member and linked
worktree activation, retaining malformed-marker and foreign-owner refusals.
Upgrade always cures, even from a stale lock or a broken environment (tracker
memories `operator-ruling-2026-10-02-repair-never-deadlocks` and
`operator-ruling-2026-10-09-setup-always-upg-cures`; design D1, operator approval
2026-10-31). Generated `make upg` runs only native stages before any FLEXT
Python, each lock written by its own native writer:

`_upg_toolchain` runs in the `make upg` process itself, which elects the
bootstrap scope without the native workspace reader, so neither a missing
toolchain nor a corrupt lock stops it. After network admission and
the `pre-upg` hook it runs the shared WIP-preserving submodule alignment, because
this stage already writes member Mise locks: a fresh clone initializes its members
before the first one is read.

1. Acquire the pinned Mise through the official installer.

2. The acquired Mise's own TOML reader, `mise fmt --stdin`, which reads no lock,
   first proves itself on an empty document and then reads `uv.lock` and each
   governed `mise.lock`. A lock it classifies as invalid TOML (exit 1) is
   deleted, and its native writer regenerates it in full in the next stage. This
   is a syntax classification, not a provisioning or lock parser.

3. The current generator resolves the root once with `mise lock --upgrade`,
   then runs `mise lock --bump` only when its native JSON preview differs from
   `[]`. A governed member with a byte-identical manifest receives that exact
   lock from the first matching checkout by atomic rename. Each new manifest
   resolves in its own checkout. A failed resolution fails the upgrade with that
   member's committed lock unchanged. Regenerating an invalid or absent lock has
   no native shortcut: Mise locks every declared tool again and verifies each
   provenance artifact for every declared platform.

4. The `mise install` of the declared toolchain, from that lock, so a
   missing, bumped or newly declared tool (Python and uv included) is the one
   the UV stage uses.

5. `_upg_lifecycle`: a project without a committed lock forms it first through
   native `uv lock`; the FLEXT framework distributions the lock carries are then
   re-resolved to their declared tips and installed, so the runtime environment
   `<RUNTIME_ROOT>/.venv` runs the CLI this Makefile was generated from; it then
   runs `deps cooldown-admission`, which binds every line of a declared UV
   override to its declared reference and releases refused upg-owned bounds;
   then native `uv lock --upgrade` with that
   Python, `deps upg-bounds` and a native `uv lock` that records the written
   bounds, then the setup installation of exactly that lock.

6. Mise convergence completes in `_upg_toolchain` before Python; no generated
   recipe invokes `deps repair-mise-platforms`.
   The setup recipe below owns bytecode policy for the resulting environment.

7. A project verb removes no host-wide cache or tool version. The uv cache
   and the Mise installs are shared by every project on the host:
   `uv cache prune` needs an exclusive lock on the shared cache and fails after
   uv's 300 s lock wait while any other uv process runs, and `mise prune`
   decides from every configuration tracked on the host while reading a
   tracked file without that file's own `[vars]` (jdx/mise#15101). Pruning
   either is a host operation, outside project verbs.

Setup runs `uv sync --frozen` in place on the physical `.venv`
under operator decision `operator-decision-2026-11-13-venv-sync-in-place`.
The decision of 2026-12-13 selects `clone` in the source policy and its native
setup and project projections. Each checkout retains its own environment.

Clone uses reflinks where the filesystem supports them. This avoids copying the
shared package closure on the operator's btrfs cache. The earlier `flext-r3rs4`
measurement found about 1 GB copied per environment, twice per upgrade, with
`copy`. The shared cache and the existing setup timeout remain unchanged.

uv's [clone fallback](https://github.com/astral-sh/uv/blob/0.13.9/crates/uv-fs/src/link.rs#L266-L281)
tries hardlinks before copies. On such filesystems a later install from the same
cache can change an existing environment's `st_nlink` and `st_ctime_ns`.
Clone therefore provides no general guarantee of independent package inodes.

A sync that already satisfies the lock preserves its installed files. This
decision does not migrate existing environments. Fresh environments use the
adopted clone policy after native projection, and existing environments receive
it when uv actually installs packages. Each consumer checkout must adopt the
updated producer through its own upgrade and generation.

No run stages, copies or exchanges a second environment. The editable binding,
its environment-owned receipt and the real Python/console validation follow the
sync. Setup leaves bytecode compilation to the first import in every execution
context. Measure setup and the commands that follow together to include the
cost of those first imports.

No sync targets a directory without its
native environment marker or a Mise base interpreter. This contract supersedes the
staged environment and atomic exchange. Native ``--refresh`` retains its
interpreter-cache contract. Full native setup, interruption and cross-platform
acceptance remain open until the original command proves them. Direnv
exports no `UV_PROJECT` or `UV_PROJECT_ENVIRONMENT`. Each governed repository
renders its own `.mise.toml` and commits its own `mise.lock`, and Mise resolves a
member's tools from the member's lock.

Native signature changes preserve each surviving parameter's annotation, defaults
and return contract. The SDK's declaration renderer owns that preservation; caller
adapters must not rebuild typed signatures or accept erased annotations. In
particular, removing an unused injected dependency through `ArgumentRemover`
retains the runtime `__annotations__` of every remaining parameter, while proxy
call rendering continues to emit values without declaration annotations.
Acceptance executes real positional and keyword callers before and after native
body replacement and parameter retirement, and replans the resulting source to
prove convergence. A parameter already absent from the current application proves
only convergence; it does not qualify the SDK's caller argument mapping.
The [projector bootstrap dependency
cut](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/018-generator-declarations.md#projector-bootstrap-dependency-cut)
owns cold import repair. Elect the same projector and original planning models
before the aggregate they repair, retaining public package imports. The former
defining-module workaround is superseded; generated initializers remain owned by
the existing projector and are never repaired manually.

The dated [2026-10-30 consolidation handoff][make-consolidation-handoff]
records the bootstrap source cursor, owners and unqualified command receipts
under `flext-9t6gn`. Read the latest work record before resuming; this contract
does not attest that the CLI is repaired.

[make-consolidation-handoff]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/ways-of-working/make-consolidation-handoff.md

The root has one native uv workspace and composes member locks per
[ADR-030](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/030-member-locks-composition-upg-guard.md).
Root CI checks out its declared submodules and installs that same composed workspace
noneditable; `--no-editable` changes installation mode, not dependency origins.
Independent checkouts and member CI retain their own native project contracts and
committed member locks. Their locks pin the FLEXT distributions they consume.
To develop against a FLEXT checkout, a standalone member or external consumer runs
`make setup FLEXT=<path>` (operator ruling 2026-10-24, tracker memory
`operator-ruling-2026-10-24-setup-flext-editable-param`). After the frozen sync,
setup reinstalls as editable, into that repository's own physical environment,
every FLEXT distribution it installed from its lock and that the workspace at
`<path>` provides (its root and each `.gitmodules` member). The typed owner
`flext-infra workspace flext-editable` performs that selection and records it in
the environment-owned `flext-editable-selection.json` receipt at
`c.Infra.FLEXT_EDITABLE_SELECTION_RELATIVE_PATH` under the runtime root.
The environment provenance gate admits an editable FLEXT distribution only when
that receipt names it and the run is not CI. A plain `make setup` restores the
locked installs and removes the receipt, and CI rejects the input. This replaces
`FLEXT_INFRA_EDITABLE_SUPPLIER_ROOT`, persisted supplier selection and the synthetic
local/standalone/editable resolver, which are retired without a compatibility route.

The existing editable request's `candidate_environment` is an explicit physical
environment owned by the same runtime. Election, package observation, installation
and receipt publication consume that selected path by reference. Native Rope
`signature_additions` propagate it through the existing service calls; referencing
the name without declaring and forwarding it is an incomplete migration and a
runtime failure. Ordinary calls retain their declared runtime-environment default.
This contract does not attest successful candidate provisioning or promotion.
The selected FLEXT workspace's provider declarations own its import packages.
External suppliers expose their packages through the elected interpreter's native
`importlib.metadata.packages_distributions()` relation. Hatch editable installs do
not necessarily expose that relation, so it does not replace the existing FLEXT
provider declarations. A distribution can expose multiple packages; setup verifies
all declared locations against its selected source. A missing declaration or
competing selected owners fails admission. The documentation primary-package helper
does not elect installed imports.
The repository's `package` field is a participation flag, not an import name.
FLEXT selections use the existing `editable_declared_packages` packaging owner,
including its Hatch paths and source mappings; external suppliers retain the
elected interpreter's native distribution-to-package relation.
Distribution keys on both sides of that relation use the packaging owner's
canonical name once; package import names retain their declared spelling.

Setuptools' selected strict PEP 660 mode snapshots its public file links; an
unchanged editable origin does not prove that newly added or removed files are
represented. Setup therefore re-elects the authenticated selections whose declared
backend produces that strict snapshot, while direct source-path editables retain
their existing origin checks. This is an explicit rebuild policy, not a read-only
prediction of backend package membership. The native UV install uses
`--reinstall --refresh` and completes the build before replacing the prior install;
setup never pre-uninstalls the selected distribution. Native source-copy experiments
for Setuptools and Hatch preserved the complete installed file inventory and PEP 610
record on build failure, removed old wheel package paths on successful conversion,
and retained packaging exclusions. The strict snapshot experiment additionally
proved real module addition and removal after reinstall.
Selection classifies absent installation metadata by its native zero-match count;
multiple installed distributions remain an ambiguous provenance failure. Error-text
matching cannot authorize rebinding an ambiguous installation.
The native `uv pip check` status is binding before receipt publication. A selected
requirement owner does not excuse its missing dependencies. An isolated native
FlextCore installation reported eight missing dependencies, including Pydantic.
The former owner-name regex would accept that captured diagnostic, but the actual
process boundary preserves the failed exit without capturing diagnostic text;
the exception branch was unreachable there. Removing it preserves the unchanged
native failure and eliminates an unsupported text-based exception. Read-only checks
of an actual consumer and the executor environments passed with 261 and 220
installed distributions respectively; direct URLs and selected editables receive
no requirement-text exception.
Workspace source and installation captures admit their runtime-checkable atomic
file-state protocols through `t.Port` on each tuple element. The existing concrete
snapshots remain the same objects and retain native model serialization; unrelated
objects fail Pydantic admission rather than enabling blanket arbitrary types.
The shared test filesystem's model-class inputs use the authored runtime-checkable
`p.Tests.ModelReader` capability through `t.InstanceOf`. Its `model_validate` and
`__name__` declarations cover actual reading and content-metadata consumers.
The concrete Pydantic class remains the same object; unrelated objects and model
instances fail admission. `t.Port` has equivalent instance validation here but
omits the capability from JSON Schema, so it is not substituted without a schema
requirement. Neither boundary serializes a model class as JSON.
See the [Setuptools strict editable
contract](https://setuptools.pypa.io/en/latest/userguide/development_mode.html#strict-editable-installs).

Native source declarations and locked consistency are the approved provisioning
trust boundary. The stronger independently selected-supplier pre-install admission
is explicitly retired, not claimed equivalent to uv's lock check. Ordinary installed
Infra environment, lock and provenance checks run only after provision; they cannot
retroactively authenticate the preceding installation. Keep the real authenticated
import guard as a separate runtime concern: preserve original captured source bytes,
stale-pyc rejection, changed-source refusal, atomic-reader handoff and original
tracebacks through its actual producer consumer, not a warm import smoke alone.

The independently consumed post-install stdlib guard hands off as soon as safe to
the existing typed `workspace/environment_provenance`, `lock_completeness`,
`detector` and `environment` owners. Coordinate wider generated Make/direnv
installer integration with `flext-itpd1.4.13`. Repeat bounded native runtime QA
after causal repairs and for convergence; never retry an unchanged failure.
Prove real subsystem behavior and cold native bootstrap before changing tests,
then run applicable gates and revalidate final Make integration on that candidate.
No mocks, fakes, tautologies, policy hardcodes, fallback or duplicate owner are
admitted. Splitting a god component into files alone does not repair ownership.

**Approved public QA target — not yet runtime-proven:**
`flext-infra validate producer --repository-root ROOT` is a thin read-only
diagnostic that calls the existing `FlextInfraValidateFreshImport.capture_producer`
with the real bound `FlextInfraSemanticPublication.publish_semantic_analyses` as
data; it never invokes publication. Reuse `WorkspaceRequest`,
`CodegenPhaseAnalysis` and their existing capture, currentness and native original
payload contracts. Exercise isolated bootstrap, producer capture, original-source
receipts and JSON, the cold worker and `producer_current`, preserving authenticated
original bytes and letting original failures escape. Accept no caller-authored
receipts or maps, synthetic rename, fake candidate or new proof algorithm. This
target is not a warm-import smoke, setup or native Mise/uv installation, lock
resolution, actual publication, race coverage or full-fleet proof. It remains an
approved target until the parent executes the real public command successfully;
documentation alignment alone claims neither implementation nor diagnostic success.
Native receiver admission failures may add a callback-free ownership breadcrumb from
the already recorded incoming edge, binding, supplier, source and first-visit alias
chain. This diagnostic metadata is not source authority or native-state admission.
An exception note preserves the original exception type, arguments, cause and
traceback; it never renders the receiver or invokes its callbacks.

Implementation is approved, with documentation aligned before worker code and real
public runtime before test changes. This documentation slice changes no production
Python, templates, configuration or tests and executes no Make, runtime or publisher.
The coordinator owns serialized runtime/gates and final Make integration. Generated
README and installed governance projections remain unchanged here; their owners are
identified below. Historical plan reconciliation remains a later serial activity;
this slice deletes no plan. This contract records the target, not implemented or
validated provisioning, delivered governance, or Bead closure.

Shared defaults own ordinary FLEXT dependency declarations; a project's codegen
input retains only its identity and genuine dependency/tool deltas. Live editable
source selection does not require clean, committed, or stationary worktrees.
Release builds instead resolve the selected project's committed `HEAD` once and
extract that exact SHA through `git archive`; the build receipt records the SHA
and commit epoch. Shared working-tree, index, and untracked changes remain in place
and never become source inputs. In particular, checkout `dist/` files are not
copied into the audited stage. Required build assets must belong to the committed
source or be produced by its build backend inside the isolated build, not injected
from unauthenticated checkout outputs. Release metadata and snapshotted build
policy retain their existing explicit rendering and attestation boundaries.
Release-version starts its lane from a clean checkout on the integration branch
(see [Durable Git state capture, Git primitives and lane
publication](git-state-capture.md#git-primitives-and-lane-publication)).
A published release lane leaves `HEAD` at its produced commit; a no-op retains the
starting commit. The workflow reads that native result instead of deriving the
version or release decision itself.

The scoped Git API separates `prepare_publication`, `publication_scope`, and
`commit_publications`. Its live admission binds the prior ownership, integration
tip, caller ref and exact original index. Native producers retain their original
`CodegenPhaseOutcome` objects; the existing publication authority verifies their
before/after lineage before the Git owner consumes any output. Only declared
effects enter the alternate index. A versioned target whose original file or
staged entry differs from the selected base is an affected-path conflict, not
permission to publish the whole pre-existing file. Runtime-local index retirement
also uses the scoped index and an explicit native `index_before` witness; it does
not ignore a path by name or modify the shared index. The owned ref is published
through a native ref transaction after hook, original-index and fresh-tip checks,
without switching the caller's checkout. New or copied admission/receipt models
cannot replace the original live authority.
The generated CI runs only on pull requests into the declared integration
branches, on manual dispatch, as a reusable call and on the configured schedule.
A push to the integration branch runs no CI (operator, 2026-12-06). The required
`ci` and `release-plan` contexts still come from the non-draft pull request.

The generated Release workflow starts from the
[`push`](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push)
that integrates a pull request into the declared integration branch. Release
does not use `pull_request` `closed`. The push carries the exact integrated
commit as `github.sha` whatever the merge method. It also covers a direct push,
which then passes the gates in Release. It runs the definition from the
integrated commit with the base repository token. A `pull_request` from a fork
receives a read-only token. Release does not use
[`workflow_run`](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run)
because the integration push no longer produces a CI run to chain from.

Identity checks out `github.sha` with its parents and verifies that `HEAD` is
that exact commit. It lists the `ci.yml` runs of the pushed commit and of each
parent, which include the pull request head, through the
[workflow runs API](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-workflow).
A `pull_request` run validates `refs/pull/N/merge`. The API reports only the head
SHA, so the CI run name ends with the commit the run validated. Identity reads the
tree of that commit through the
[Git commits API](https://docs.github.com/en/rest/git/commits#get-a-commit-object)
and compares it with `git rev-parse HEAD^{tree}`.
The proof is reused only for a successful same-repository `push` or
`pull_request` run whose full validated SHA has the identical tree. In that case,
Release does not repeat setup, primary check and incremental tests. A fork run,
failure, cancellation, empty or abbreviated SHA, unreadable listing or different
tree proves nothing. A different tree means the base moved after the PR check or
the push was direct. In those cases `candidate-ci` runs the canonical CI gates on
the pushed commit before any release effect. No configuration flag selects
between the two paths, and both work before and after CI stopped running on
push.

Dispatch retains the optional `tag` input and always runs canonical candidate CI.
Tag dispatch keeps the existing publication path. Dispatch without a tag validates
the event's exact SHA and runs versioning only. The reusable `candidate-ci`
call retains the caller's event and supplies the identity job's exact SHA.
It grants the permissions required by the called jobs, including package
read access only for declared consumers.
`make release-version` remains the sole owner of planning and release-lane effects.
Its final nonempty SHA receives `version-ci` only when it differs from the candidate
already approved by upstream or manual CI. An unchanged SHA reuses that proof;
a produced release commit still receives its own blocking CI because token-created
pull requests do not trigger another workflow automatically. Publication follows
the [2026-12-22 amendment](#amendment-2026-12-22-publish-on-v-tag).

`version-ci` reads the release branch head and checks it against the version
job's SHA before dispatching CI and Release plan on that branch with that exact
SHA. It needs only `contents: read` and `actions: write`. Each dispatched
workflow receives `workflow_dispatch` and runs with its own job permissions,
which attaches its checks to the release branch head. Release plan reads the
open, non-draft release pull request from the same repository and checks its
head against the checkout before applying the existing title and version guards.
Dispatch accepts no caller-provided title.

The read-only `candidate` job records the checked-out commit. Only non-draft
pull requests can reuse a successful same-tree run. Dispatch always runs the
declared CI gates. The final `proof` job checks the candidate against the event
SHA and the release SHA after CI succeeds or a pull request reuses verified
evidence. A changed branch head, failed gate or missing checkout cannot supply
that proof.

Automatic `candidate-ci` inherits the `push` event. CI saves analysis state per
commit and reserves Mise and tool cache publication for direct CI dispatches on
the integration or default branch, so both release paths attempt the configured
exact-key cache restore without publishing those caches. A version stamp can
change the cache key through `pyproject.toml` while leaving the locks unchanged.
Pull requests then install cold until the next dispatched base run saves the new
entry. This affects cache reuse only; the required checks and test coverage
remain unchanged.

Release serializes its effects by the pushed branch or dispatch ref
with `cancel-in-progress: false`. Its group is distinct from called CI groups,
which retain their event and exact-candidate identities. Both `version` and
`version-ci` use explicit `!cancelled()` and dependency-result checks to prevent
a skipped `candidate-ci` from suppressing them transitively. `version` admits
that skipped dependency only after identity admitted a same-tree CI proof;
`version-ci` requires successful identity and version jobs and a new, nonempty SHA.
A skipped or failed identity never supplies approval. Title edits still trigger
Release plan independently of CI. Docs build/check retains its existing contract.
The lifecycle separates three explicit operations: generation projects native
declarations from their owners, explicit upgrade resolves and writes locks, and
setup installs them without rewriting manifests, locks, source pins or versions.
Ship the native declarations and locks required by a fresh checkout: setup must
not require Python generation of a copied admission resource or synthetic resolver.
It neither generates missing inputs nor relocks stale ones. Missing members,
invalid sources, stale locks and native acquisition failures retain their original
cause and stop the operation without source substitution, retry or later success.
Direnv activates the provisioned native environment; it does not decode or persist
an external supplier selection or run setup admission.

Generation retains the first failed native phase even when that failure is a
structured diagnostic rather than a raised exception. A later docs or receipt
exception cannot replace it. Documentation for a newly admitted project depends
on its authenticated published metadata: when that metadata was not published,
the docs node is blocked by the original failure, not executed against an absent
project and reported as an unrelated selector error.
Each independent consumer keeps its own physical `.venv`; attached members share
their containing workspace's environment. Native source declarations never lend a
supplier's environment. Refuse symlinked or foreign environments and serialize
effects on the same physical runtime without requiring unrelated WIP to stop.
Generated `setup` and `upg` hold one provision lock per host user,
`provision.lock` beside the gate-admission queue in the per-user state home,
for their whole operation. A second provisioning invocation waits for it;
a nested provisioning call inside the held lock runs without waiting on itself.
uv and Mise run with one job, and setup clones absent gitlinks one at a time.
Simulated runs (`-n`, `-q`, `-t`) never take the lock. The lock is taken with
the native `flock` (util-linux or busybox); a host without it fails before any
effect. No admitted gate route invokes provisioning, so the order is always
provision lock first, gate admission second.

Required consumer TOML is read through the canonical typed document reader. A
syntax failure retains the native parser exception and exact declaration path;
it never becomes an optional missing document, an empty mapping or a generic
pathless validation message. Diagnostics identify the physical failing input
before attributing it to a merge, source epoch or supplier. Never repair an
unrelated active merge or select another parser to make that observation pass.

These are the required boundaries for the in-progress lifecycle cutover; the work
record owns current implementation and acceptance receipts. Their documentation is
not a claim that every existing generated consumer already enforces them. Consult
and reconcile the applicable guide, ADR, instructions and canonical skills before
each code change. Only after implementing the real runtime behavior are tests
updated and run to validate it, without mocks, tautologies or policy hardcodes.

Resolve the test entry from the selected repository's current native help. The
current catalog declares `make tests` and the explicitly requested `make tests-full`,
without file or match inputs. The first executes persistent Testmon selection
once. The second executes the complete applicable population once and records
it in the same checkout's Testmon database without an incremental selection
pass. The current execution contract is owned by
[ADR-029](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/029-always-working-one-complete-cycle.md).
Tests execute independently of quality checks; no green check receipt is a
prerequisite. Both operations retain applicability, original failure and the
same complete invocation deadline. Historical commands
are receipts for their own source epochs, not aliases or executable instructions
for this catalog. An undeclared old target is corrected at the documentation
owner, never bypassed through raw pytest or another dispatcher.

### Amendment 2026-12-22: publish on v* tag

Publication triggers on the push of a `v*` tag; the integration-branch push only
versions (opens or updates the release pull request) and never publishes. A tag
publishes only when its commit is a release commit and candidate CI, or an
admitted same-tree proof, is green; the job builds through `make release-build`
and attaches assets through `make release-publish`. Dispatch with an existing tag
rebuilds and republishes. The project's orchestrator verb creates the tag
(for example a host runner's tag verb); the workflow never pushes tags.

Repositories that require explicit publication set
`Infra.codegen.repository.publish_on_tag_push: false` in their repository
declaration. Integration pushes still prepare the release. Publishing an
existing tag in this mode requires explicit workflow dispatch and canonical
candidate CI.

### Catalog, Templates, and Semantic Refactoring Boundaries

The Make catalog owns public builtin names, descriptions, profile applicability and
named inputs. General help and builtin `OPTIONS=Y`/`HELP=Y` views project those inputs
without invoking the operation. Profiling and reports belong to their existing
operation engines, not additional public lifecycle aliases. Domain selectors remain
supported only where explicitly declared by the domain command registry.
The catalog/help cutover is tracked by the consumer; runtime and gate receipts,
not this required contract, establish which generated consumers have adopted it.

Generated README quality guidance is owned by `DocumentationText.QUALITY_BODY`
in `src/flext_infra/_constants/docs.py`, consumed by the `quality_gates` macro in
`templates/docs/_macros.md.j2`. Both languages point to `make help` for the current
command surface and explain the declared lifecycle. After source changes,
`make gen` regenerates managed files and lazy exports before `make lints`.
Local `make check` and
`make check-full` converge generation, repairs and formatting before validating
their selected phase; CI and commit-hook contexts (`Y` and `C`) verify without
that convergence. The
[check-phase contract](#independent-native-checks-and-testmon-execution-adr-029)
distinguishes primary admission from complete validation. Change this authored
contract before its presentation text, then publish through the docs owner, never
by editing a generated README.

Documentation templates resolve from the installed package resource owner exposed
by `FlextInfraConfig.ssot_config_dir().parent`, under `templates/docs/`, never
relative to the renderer module's position. The codegen catalog's `project` root
selects project scaffolding, not documentation templates. Rendering retains the
CLI's authenticated native template loader and source witnesses; a missing source
fails without creating directories or searching alternate roots.

The public `FlextInfraDocGenerator.prepare_bundle()` and `plan_files(bundle)`
surfaces expose the captured render and destination plans before publication.
Inspect the entire inventory: `docs generate` also plans documentation indexes,
guides, site configuration, presentation metadata and stale generated API removal;
`--output-dir` is not a README destination filter. A README-only authorization does
not admit that complete bundle. If the declared public operation cannot isolate
the authorized destinations, leave projections unchanged and return the planned
scope for an owner-level decision; do not invent a CLI selector or another renderer.

When generation supplies candidate files, documentation derives metadata, module
membership and public exports from that same candidate. Reuse the invocation's
Rope source view through the bundle and API readers, including planned additions
and removals. A physical `glob`, initializer read or pyproject read must not replace
the supplied source authority. Keep the engine open only while rendering; the
bundle retains bytes, destinations and physical source witnesses, not a live engine.
Public tests compare literal expected artifacts for published and planned sources,
preserve the input tree during planning, and still require subsequent generation
and CHECK to find no drift.

Ruff's first-party import classification also includes owned auxiliary namespaces
from native source discovery and the candidate view, including custom namespaces.
Production dependency analysis
retains its narrower ownership; installed dependencies remain external. Normalizing
the same candidate before and after publication must produce identical bytes.
The final tooling context derives Ruff, Deptry and Pyrefly from that candidate.
Deptry retains explicitly declared repository namespaces and admits a production
package before its files exist on disk; auxiliary packages stay outside its
production set. Reuse the existing namespace owner at both public context ingress
and final scaffold projection, preserving the unchanged context on a repeated pass.
`u.Infra.first_party_namespaces` is that owner for import order. The projection of
Ruff's `known-first-party`, the import codemod and the initializer renderer all read
it, and every module or member name sorts by `isort_name_key`, Ruff's natural order.
A module that Ruff accepts is therefore never reordered by the codemod.
`--isolated` controls configuration discovery, not filesystem package discovery;
derive the explicit namespace list in the existing tooling owner instead of
changing import order by hand or creating another normalization pass.

A new declared project can still classify as `INTERNAL` before its manifest and
sources exist. Admit its own initial scaffold only when the authenticated workspace
contains both the project declaration and FLEXT provenance, with the same repository
identity. Keep existing internal projects and third-party forks outside this
exception. Do not change the global kind classifier to bootstrap generation.
Member input loading uses the public Result `fold` to choose its failure or
workspace branch. Preserve the complete failure with `from_failure(captured)`;
execute the workspace owner only on success. `fold` dispatches directly, so owner
exceptions still propagate. An exception-capturing combinator is not equivalent.
The scaffold retains its validated project render context while planning sources.
Only its final tooling runtime changes after candidate analysis; copy that field
instead of deriving project, dependency, packaging and integration facts again.
The final template, overlay, TOML formatting and file observations still run.
The first plan must contain control artifacts and managed sources together;
metadata-only publication followed by reclassification is not convergence.
The pre-Python control cohort retains its existing seed outcome instead of
discarding it and rendering the identical single target again. Reuse requires a
one-node dependency order, the invoking root and repository identity, and no
subprojects. Identity election, graph validation, provider scope, original witnesses
and final admission still run. Workspaces with members retain ordered provider
planning because their candidate manifests may change. The removed seed wrapper
adds no replacement cache or DTO. Runtime savings require measured execution.

Pyrefly consumes the injected source view at public context ingress and again
through its existing phase after all source plans are known. Candidate presence
does not require a manifest in that view. It outranks a template catalog marked
complete: retired files and unselected template
roots cannot enter the analysis scope. Resolve diagnostic exception roots through
the same view, accepting planned additions and rejecting planned removals. Preserve
native physical discovery when no candidate is supplied and preserve context
identity when the final Ruff, Deptry and Pyrefly projections are unchanged.
Public contract cases assert literal namespaces, includes and search precedence,
unchanged versionable files during planning, publication parity and the guarded
admission matrix. Plan tests materialize every returned immutable file through the
existing public test utility. They do not add a second production-normalization
pass to that planning contract. End-to-end consumers retain the production
admission, normalization and publication path, with their existing oracles.
The existing parsed document state carries path and payload between phase owners.
Build normalization and dependency consolidation precede the tool phases; workspace
members retain the development requirements elected by the workspace root. Parsing
failures retain their original result, while phase exceptions preserve propagation.
Do not use exception-capturing result transforms merely to shorten that boundary.
The optional workspace-child enumeration still uses the existing physical topology;
these local-source proofs do not establish discovery of members present only in a plan.

Workflow admission errors report the rejected rows' declared input names and
profile coverage against the typed required profile universe. A verb name alone
does not identify an operation selector or a missing profile. Preserve the strict
predicate and inspect its actual inputs rather than disabling admission to proceed.

For a declared script dispatcher, Make transports `WHAT` as literal environment
data and invokes that dispatcher exactly once. The dispatcher owns discovery,
selection, validation and its original exit status. Make runs the dispatcher as a
module from the project root (`python -m scripts.dispatch`), and the dispatcher
runs each Python command the same way from its owner root
(`python -m scripts.<verb>.<what>`), with the command's `if __name__ == "__main__":`
block as its entry. The owner's `scripts` package is therefore importable, and a
command binds its facade letters from it (`from scripts import u`) like any other
module of that package. Shell commands still run as files. Make does not interpolate the
selector into shell source, scan script roots, select an `all.sh` substitute or
probe selector-named private targets. Explicit verb-level custom handlers retain
their declared hook contract; they are not a second selector registry. Generation
renders the script verbs from that same registry: every verb and alias a command
header declares in a declared root gets one public target, without an `all.sh`
entrypoint or a mirroring `extra_verbs` entry.

The facade-base phase keeps its header selection, declared-parent resolution,
source rewrite and combined edit receipt in the existing facade-base rewrite part.
The same declaration and composition owners remain in the same MRO order.
Behavior-reference rewriting retains its own lazy member path; selecting the
base phase does not load the unused behavior import-management capability.
This uses the existing generated exports and source-derived lazy members, without
another import mechanism. Runtime qualification still exercises the complete
phase and its unchanged-source second pass.

The compat-alias and facade-base phases select their own targets natively from the
planned sources; no scanner finding feeds them. The compat-alias phase retires a
top-level `NAME = NEW` binding between two identifiers in a `src` module unless the
module's own `__all__` publishes `NAME`: a published name is that module's declared
facade alias. Dunder and private names never match. The facade-base phase selects a
FLEXT family facade (`Flext*` or `TestsFlext*`) that extends a letter it imported and
rebinds that letter to itself, annotated rebinds included, then closes the import base
and the MRO composition in one candidate. A consumer facade outside the family keeps
its letter base (flext-core ENFORCE-046). The name shapes are the
`COMPAT_ALIAS_NAME_PATTERN`, `COMPAT_ALIAS_TARGET_PATTERN` and
`FACADE_FAMILY_CLASS_PATTERN` constants.

Facade planning preserves the complete import identity elected by the project
discovery owner, including nested and namespace packages. A directory basename is
not a module identity: declarations, proposed imports, C3 references and codemod
contexts must use the same qualified package. Generation must not create package
initializers or relax Rope's class boundary to compensate for a truncated name.
Source ancestry resolves provider identities from their captured physical paths,
then the project's declared namespace discovery. Rope's shortened regular-package
name cannot replace that identity when a namespace ancestor has no initializer.
Native rename queries use the same provider identity owner before calling Rope's
module finder. They retain the elected-resource equality check; a shortened native
package name must not redirect a source rename to an installed package.
Member lineage, package ownership and component discovery share the provider-name
boundary with source ancestry; native external providers retain their own names.
Member classification uses the existing pre-assignment binding owner for class
publications. Native builtin ancestry follows the original builtin class, not the
identity of a Rope wrapper, whose superclass list may be empty.
Kind queries follow the source origin of value aliases as well as class aliases;
ordinary binding queries retain value declarations and their reference identity.
Annotations are classified on that proven origin before unknown inference is rejected.
Opaque binary exports are admitted from their installed stub declaration before
source-only alias traversal; a binary resource is never treated as Python source.
An annotation-only global in that stub declares a value, not a type alias. It
retains the constant owner; duplicate class/value declarations remain ambiguous.
Project dependency inspection and semantic Python transformations must use the
existing native project and its capabilities under
[ADR-028 Decision 17](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md#decision-17).
The owning `c/t/p/m/u` families provide configuration, vocabulary, aliases,
protocols, DTOs and adapters; composition roots inject capability-named contracts
into services instead of exposing library names. Preserve the same native model
and refresh affected resources incrementally; do not add a parallel parser,
semantic index or engine to compensate for repeated work.

Rope is the only Python analysis and rewriting engine (ADR-028 Decision 17).
Retire custom analysis or source rewriting through regex or independent
parsing at the native owner, closing its consumers with public
runtime proof. FLEXT code consumes native scopes, bindings, objects and planned
refactoring changes; it does not interpret an AST itself, including one supplied
by Rope. Prove and report a missing SDK capability at its owner instead of
adding an AST walker, another parser or a fallback. These are target
contracts, not evidence that the remaining migrations or SourceView acceptance
have completed.

This boundary does not remove template generation, non-Python format parsing,
Ruff or other canonical check/fix/format tooling, and does not change
frozen gate policy. Generation must not import the analyzed project or require
its Pulumi SDK in the Infra runtime. Native extensions remain subject to the
supplied project's declared native-module election, without an independent
import-spec probe.

The Rope DSL import organizer constructs the installed native
`ImportOrganizer(project)` once per selected cohort and obtains each resource's
change through `organize_imports(resource)`. File writes narrow native resources
through the existing typed file-resource owner before publication.

Generation retains the shared writer's actual completed-path receipt through
index retirement, directory pruning and callback failures. A failed result never
implies zero effects: the final failure preserves its original cause and metadata
and reports all proven written paths. Receipt propagation alone does not qualify
batch atomicity, crash recovery or transaction compensation.

Repository outcomes and request-local diagnostics retain the original failed
Result by reference, excluded from serialization. Admission propagates that same
failure contract, keeping its exception, error code and error data together.
Additional documentation failures become further issues and cannot replace an
earlier native failure. No-op destinations retain read-input dependency edges to
pending writers, while unchanged providers do not become write dependencies.

Each repository's configuration loader validates its captured YAML policy before
native project classification. Invalid policy retains the contextual `ValueError`
and original schema-validation cause; valid policy then follows the same native
discovery owner and supplied source project. This local ordering preserves
repository selection, per-target planning and publication behavior.

Planning outcomes, conform state and plan coordination are operational mutable
models. Reuse the existing mutable preset and update these objects by reference;
do not freeze and copy their whole state on every failure or phase. A distinct
cohort plan composes the original request, workspace and immutable file witnesses
directly. Expected negative outcomes use typed result branches before effects.

Each new public generation or planning invocation clears only its prior
diagnostics, preserving source sessions, dependencies and authenticated witnesses.
Internal phases use the active invocation's diagnostics without resetting them.
Semantic API-alias rewrites return their original typed normalization failure;
the common checked-edit boundary traverses these results before creating edits.
An incomplete alias cohort never becomes a warning followed by successful output.
Generation publishes atomically: it plans and admits the complete request before
its single publication. Complete generation plans the pre-Python control cohort
first, so a control refusal surfaces before source analysis, then plans the full
request from the same original tree that `check` compares and composes the control
candidates under the full plan's final forms. No phase publishes a projection for
a later phase to read back from disk. Every repository cohort is admitted before
any effect, and the first admission failure, naming its cohort's repositories,
rejects the whole request with nothing written. The admitted cohorts then publish
through one publisher call; the injected cohort-publication callbacks and the
global follow-ups run once after it, and a failed callback's Result retains the
publication receipt.

No execution boundary converts an unexpected `Exception` into an outcome: the
control phase of generation and every repository run of `mod` return typed
Results for their declared failures, and any other exception escapes raw with
its traceback to the CLI. The only conversion is a `mod` phase boundary's typed
module failure (`u.Infra.MOD_MODULE_FAILURE_TYPES`), whose
`c.Infra.MOD_FAILURE_MODULE_KEY` lets the batch apply quarantine that module. A
per-module rewrite that refuses several modules reports them all in one failure, whose
`c.Infra.MOD_FAILURE_CAUSES_KEY` maps each module to its cause; the batch apply
quarantines them together. A step that depends on a refused one runs only in the
next iteration.

A literal that equals several constants refuses nothing. `mod` replaces it only when
the code around it proves exactly one constant:

- For a returned literal, another `return` of the same function returns the constant.
- For a returned literal or a frozenset predicate, the function has the constant's
  name.
- For a `Literal` annotation, the field has the name of the enum member or its enum.

A literal without proof, or with proofs of different constants, keeps its source. The
batch and the semantic owners warn about each one with its file, line and candidate
constants, and replace the list in `c.Infra.AMBIGUOUS_LITERALS_REPORT_RELATIVE_PATH`
for manual treatment. A quarantined module leaves the list; the run fails and names
it. A run that did not finish inspecting the literals keeps the previous list. An
inspection numbers the lines of the source it planned.

`--check` and `--dry-run` do not quarantine: a module failure, or a planned source
that changed meanwhile, fails the inspection and names the files. An interrupted
inspection never reports "no pending" effects.

Incremental workspace indexing accepts its prior typed index and changed paths
as one refresh request. Module evolution and package assembly remain in the
existing workspace-index owner; equal package records retain their prior identity.

Facade export readers receive the elected native source module. Unpublished
rendered source enters the same invocation project's candidate binding before
module lookup and export reading; that binding restores its entry candidate on
exit. A detached string module or a second project cannot supply this identity.
The conform planner consumes the bound native project directly. It skips
materializing a second workspace-wide source map for consumers that query the
project, while the shared binding still authenticates every candidate.
Base ordering and member lookup reuse one resolver per capture. Provider names
stay in that resolver. The native model contract is reused only within the
elected project's module-cache epoch.

Semantic rules use the existing native contract catalog and its typed models,
protocols and constants vocabulary. The unconnected second Rope DSL interpreter,
its private declaration model and its unused operation enums are retired; they
had no Make entry point or configured consumers. New rules extend the active
owner instead of creating another execution pipeline.

Catalog document values remain a JSON-compatible mapping after their single YAML
parse. The loader validates its elected `RopeContractOrigin` separately and passes
that same operational metadata through `config_decode`'s typed document context.
Pydantic binds `owner_root` from that origin before its strict Path schema; no
Path is inserted into the parsed document. A textual rule cannot select its own
owner root, and a Rope document missing its required origin fails before effects.
Ordinary Python/JSON rule construction remains independent of document context.

Private-import export discovery receives the active workspace project through
its planner. Documentation contract extraction opens its existing native project
once for export assignments and symbol validation, passing that project through
recursive imported-assignment resolution.

Assignment docstrings likewise consume the source module elected for the
documentation check, preserving that project through recursive symbol and
inherited-documentation checks instead of reparsing assignment source text.
Their existing admission covers simple assignment names; the native reader
does not expand that documentation surface while replacing its parser.
Assignment lookup elects matching native name spans before resolving lexical
ownership, so unrelated declarations cannot trigger superclass inference.
Absolute import roots come directly from the elected module's native binding
index. That query retains guarded, nested, star and overwritten imports while
excluding relative imports; Infra no longer traverses syntax nodes for this fact.
Semantic capture regions come from the native match's public region query.
The runtime boundary retains its module-range check without fetching captured
syntax nodes or introducing a second interpretation of the match.

Documentation reads module, class and function docstrings from their elected
native objects' `get_doc()` methods. Local declaration admission still excludes
imported bindings; recursive public-symbol documentation owns import traversal.
Inherited class documentation follows the elected class's native superclass
identities, not a second parse of class headers and imported base spellings.
The rendered summary keeps its existing whitespace normalization at the docs
rendering owner. Source-only wrappers for those three SDK capabilities are retired.

Subfacade composition elects a source class's native member kind before visiting
its nested declarations or assignments. Entity roles remain declaration leaves;
their fields, members and bases are not flattened into namespace-supplier
evidence. Ordinary type holders retain recursive namespace discovery, including
empty holders and nested type declarations. This boundary does not remove an
entity or any model/protocol field from its owning projection. Unresolved native
ancestry still fails classification with its original cause.
Alias-only composer election reads the elected module's existing AST, without
rereading and reparsing its source. It retains the direct-module class filter;
conditional declarations, candidate overlays and unchanged provider identities
keep their existing public behavior.
Within one synchronous supplier-discovery invocation and its unchanged native
project, recursive discovery may reuse a nested class's classification only when
the current parent-scope binding resolves to that exact native owner. The caller
supplies no classification for a retained declaration whose name now binds another
object; that call uses canonical member classification. A supplied classification
with a different binding fails explicitly. This is the target reuse contract;
source edits alone prove neither runtime behavior nor profile acceptance.

String-sequence declarations use the elected module's native binding-index query.
Its nullable result distinguishes absent declarations from explicit empty or
invalid declarations. Direct module declarations win; `__all__` alone may use a
single direct class's metadata when the module declaration is absent. Export
consumers preserve that presence boundary before considering implicit exports.
The unused source-only class-base parsing wrapper is also retired; active
declaration readers retain their own elected native source boundary.
Unused source-only import-root and sequence-constructor parsing helpers are
retired as their active consumers already use the elected native query owners.
Inline-import hoisting is planned by its existing candidate owner and published
through that transaction; the unused direct filesystem-writing wrapper is retired.

A DSL consumer that updates one working source binds it through the existing
source-view owner. That binding retains the entry candidate's foreign/provider
plans and their original witnesses and modes; an owned-source mapping must not
silently replace the complete cohort. Explicit declarations still reject
competing bytes before the native view changes.

Type-facade admission evaluates the class, exports and alias bindings from one
parsed view of the planned source. Node identity from a different parse cannot
establish that the owner class is an unsupported declaration. Rebinding imports
must keep both the source text and its syntax-node offsets consistent.

Generation, structural modification, dependency resolution and authored repairs
have separate operation owners. The retired `codegen pipeline` route must not
combine those operations. Generation and `mod` use the existing semantic planners
and publisher for their own complete changes, including dependent generated exports;
neither invokes another public lifecycle verb. Their canonical components remain
available through their respective owners, without a second orchestration route.
All declared checking gates belong to `check`; a separate public-verb exclusion
map must not remove gates from that operation. Pytest's existing typed runner owns
its process deadline. The Make projection passes that policy once, without an
additional outer timeout or independent profiling-report location.

The existing `refactor apply-renames` package-bound mapping also covers bare
imported class references. Native qualified-name metadata authenticates each use;
the native workspace authenticates the destination before planning. Import and
declaration tokens and string payloads are not renamed. The existing publisher
adds the public receiver import and removes the unused private import. A competing
lexical receiver binding rejects the candidate rather than capturing another name.

A package destination in that same campaign retargets a composite's imported
member references to their native declaring class within the selected package.
Only consumers inside that package participate. Native definition resources and
lexical class scopes determine each destination, not facade-name conventions or
field maps. A declaration in the consumer's own module uses its local class name
without importing itself; siblings use their declaring package's lazy export.

The existing native facade-composition phase adopts configuration-declared pure
facade namespaces through `facade_component_source`. Native module and class
bindings authenticate the introducing owner and public facade identity. Authored
ports or executable module bodies require their existing relocation first.
The operation preserves original source witnesses and authored frames while
planning provider composition and its canonical ownership header. It recognizes
no alternate bootstrap marker and never relaxes generation's authored guard.
`require-facade-mro-completeness` is a phase law, not an independently declared
public selector. The current `src/flext_infra/config/infra.yaml` declares `semantic:cutover` and
the distinct `callback:facade-components` domain/nesting/consumer planner.
`make mod RULES=callback:facade-components` selects that concrete owner. A single
`RULES` ID is passed as `--rule` and selects one concrete owner; several IDs are passed
as `--rule-ids` and accept declared text rule IDs or declared Rope contract IDs; an
unknown ID fails with `unknown codemod rule IDs: ...`, and a selection mixing text rule
IDs with Rope contract IDs is refused. The preflight rejects unknown or ambiguous
authored owners before queueing.
Preview and staged runtime admission must precede publication through the native
publisher. A scoped recovery is not complete fleet validation.

Selected syntax rules normalize imports in the files their authenticated candidate
changes, with the complete captured workspace available for resolving providers.
A no-op selection does not turn into an unrelated full import rewrite. Full runs
retain their complete import inventory and runtime-cycle validation.

The existing `refactor rename-plan` CLI action accepts `SemanticRenameSelections`
JSON through `--decisions`. A selection identifies the introducing class,
callable, or module and its intended name. `consumer_roots` is an optional JSON
array of absolute checkout roots for this invocation, not a persistent rename
catalog. The containing workspace and its declared `.gitmodules` members are
discovered automatically, including invocations from one attached member. An
invocation at a workspace root elects every declared member; a requested path that
the election ignores (outside every declared member, or excluded by the governed
inventory) fails with an error naming that path instead of being dropped silently.
External consumers are explicit typed run inputs, not reverse-dependency guesses
or an implicit host-wide inventory. Standalone invocations retain their own scope
plus those declared consumers.

The analysis engine's native multi-project refactoring, reached only through the
`u.Infra` refactoring owner, computes every elected project's changes before
publication. Module selections use the native nullable
offset and produce authenticated create/retire file effects. Planning does not
move or write source files. The artifact retains the original binding epoch,
consumer scope and candidate updates. `refactor rename-preview` and `make mod`
with the existing rename artifact input rederive that candidate and reject
source drift before publishing through the shared semantic transaction. A
candidate mismatch reports the differing candidate fields and the first differing
record's metadata field names, without logging source bytes or configuration
values. Ordered closure differences remain authentication failures; diagnostics
do not normalize, replace or exempt any persisted candidate field.
Each consumer retains its own native source-folder election, so independently owned
`tests` packages do not compete for one module identity. Provider, receivers and
generated exports form one declared dependency group. Projection planning reads
the original authenticated native overlay, including proposed module retirement;
only the fully composed candidate enters the physical runtime. Preparation and
default staged checks consume that same group before its journal publishes. The
existing CLI `mod --rename-plan=<artifact>` composes the artifact with
target-only AST and semantic planning before that group's publication; it writes
unless `--check` or `--dry-run` is given, and accepts no `--apply` option. Ordinary
`mod` accepts repeated `--consumer-roots <absolute-checkout>` options and builds
the same captured read scope without a manual rename catalog. The request root
remains the syntax/declaration target; elected consumers are reference readers
and receive only proven dependency effects. Workspace dispatch retains the exact
consumer selection on each declared member request. The common coordinate parent is not
a discovery root. Staged native module destinations retain the captured origin
mode, as does publication. A plan
captured before a producer upgrade is not a portable release migration history;
a changed epoch must be reconciled causally, never by guessing an old name.

For exact file relocation, the public immutable SDK call is
`u.Infra.plan_module_move(project, source_file, destination_file=target_file,
sources=sources, source_states=states)`. Supply the complete authenticated Python
inventory from the elected project and its original atomic states. Exactly one
destination form is required. The existing positional directory form remains
class-only; the exact-file form uses native resource changes for complete mixed
modules, preserving functions, constants, aliases, class bodies and inheritance.
Quoted type positions are selected by original native module identity and the
existing quoted-type owner, with native import binding election. Ordinary
string payloads are not filename replacements.
Quoted relocation uses one native lexical-declaration map for before/after
validation, rewriting and final identity verification. Keys retain native ancestry,
AST declaration kind, name and same-name sibling occurrence, not breadth-first
cache positions. Declaration order, missing or added declarations and name capture
remain blocking. The installed Rope scope cache also contains synthetic
comprehension objects: only native `ListComp`, `SetComp`, `DictComp` and
`GeneratorExp` AST scopes are excluded from this declaration map, because their
expression grammar cannot declare annotations. An absent scope kind alone never
excludes a scope. The existing quoted-type selector still owns annotation positions,
including nested quoted types and typing-only declarations; ordinary strings,
lambda payloads, literal values and annotation metadata are not replacement targets.
The same native selector treats the type argument of the actual Core
`FlextResult` subscription as a type position, including imported spellings and
nested types. Native binding identity excludes shadowed receivers and unrelated
subscriptions; executable model constructors and schema arguments remain values.
Nested selections retain the outermost complete type region once, including a
Result subscription inside a declared annotation. Partial overlaps remain an
explicit failure before Rope's disjoint content-change validation.
Native annotation-scope rejection reports both declaration counts and the first
differing identity (bounded, without source payloads) in the primary exception
message, so CLI transports that omit exception notes retain the causal evidence.

No directory, module or Rope metadata is created while planning. Native rename
intermediates are lookup-only and never published; an occupied intermediate is
an explicit rejection, not overwritten or assigned an arbitrary alternate name.
The returned `CodegenFilePlan` effects join the existing semantic publication
candidate together with lazy-facade projections. A new package initializer is
only a virtual lookup resource here, not an authored competing export owner.
The existing public `flext-infra refactor move-module` operation exposes this
path with `--repository-root`, `--source-file` and `--destination-file`. Exactly
one of `--destination-file` and the existing `--destination-directory` is required.
The directory mode retains its existing mutable contract. Exact-file mode reads
the native project's complete Python inventory through atomic file states, rejects
foreign owners/effects, and delegates to the public semantic publisher with the
declared root as its projection scope and the semantic dependency group. That
declared root must also match the native Rope repository root, never an
implicitly elected ancestor of a narrower caller scope. The
publisher plans lazy/facade outputs against the proposed graph, then prepares,
validates and publishes the complete group. No raw Rope effects or handwritten
initializers are applied in this mode. Its typed receipt is the existing
`p.Result[tuple[Path, ...]]` published-path result; the CLI preserves its successful
boolean result and plain absolute destination-path output after acceptance.
Neither overload automatically discovers a fleet layout migration or adds a new
Make selector; `make mod` consumers still elect their semantic destinations.

Class relocation derives module names without a leading underscore, including
when the original module or class is private. Family destinations retain their
declared private facade directory; privacy belongs to that directory, not the
Python module filename.

The exact-file relocation overload does not move package directories. Native
string payloads and framework registration are not implicitly renamed; they
remain subject to the existing consumer validation and declaration owners.

When native facade composition replaces a previous generated import with its
declared provider, it retires only retained base expressions bound through that
exact displaced spelling. Keeping both expressions would make the replaced import
bind both to one class and produce duplicate bases. Unrelated identities and
aliases remain intact; occupied authored bindings still fail explicitly. This
native repair belongs to semantic modification and does not waive ADR-018's pure
generation target.

Component consumer analysis and provider lazy bindings read the injected native
candidate only. Syntax errors retain their original cause and abort planning;
neither physical preimages nor skipped invalid consumers substitute for that
candidate. Resource-less native providers have no source lazy declarations;
source-backed providers resolve through the existing native resource owner.

Required keyword parameter additions use the native signature operation in the
same captured project and publisher. Rope owns declaration and call occurrences;
its source-preserving addition retains existing parameter kinds, annotations,
comments and call argument order. The contract catalogue supplies the new type
and caller expression. Ambiguous keyword expansion fails explicitly instead of
guessing a value or using the legacy signature serializer.

Repository-owned method transfers are declared alongside those contract operations
in `config/rules/rope/contracts.yaml`. The existing normalization pass resolves
each source and destination through native module/class identities and delegates
the complete static/class-method batch to Rope's `MoveMethod.get_class_changes`.
Rope owns declaration regions, imports, references and semantic admission; the
same captured-source planner and guarded publisher own the resulting file effects.
No forwarding method, handwritten transplantation or second execution route is
introduced. A completed transfer is a no-op only when the destination's native
declaration owns the exact member and the original class no longer declares it.
Instance transfers inject the existing captured expression resolver into Rope's
native binding port. Rope owns getter, descriptor and source/destination identity
admission; a separate adapter proof must not replace those checks or leave the
native planner unable to consume the same lazy bindings. Qualification requires
the original public transfer, including its negative cases.
Attribute-read admission receives the existing typed source-member resolver from
semantic contract orchestration, bound to that same captured project. The lower
native adapter neither imports nor dynamically loads the source-base composition
owner; this keeps runtime loading acyclic without weakening descriptor checks.
Compiled-literal identity queries belong to the existing native matching owner;
method transfer and signature propagation remain in the refactoring adapter.
Ownership cutover uses the same native method batch and captured consumer closure,
and its operation declaration is retired only after the resulting ownership and
public runtime are qualified.

A consumer acceptance run exposed a same-module transfer that initially failed in
Rope before publication: moving
`FlextTestsUtilitiesHandlerHelpers.create_handler_config`
to its enclosing `FlextTestsUtilitiesFlextHandler` reported a conflicting import of
that destination class. The native planner synthesized an import from the source
module back into itself. The corrected SDK plans that transfer without the
self-import; independent native tests also reject both bound and unbound global
names that cannot retain their original identity. A successful plan does not
prove published ownership or the consumer's global acceptance.
Candidate import facts retain their logical source layer: a provider reached
through original bytes and the same provider reached through proposed bytes can
declare different dependencies. Physical input identity alone does not admit
cross-layer reuse. Any removal of repeated parsing preserves both dependency
closures, their discovery order, input witnesses and final CAS admission.

The `infra-dedup.csv` campaign retires the obsolete
`ENFORCEMENT_CANONICAL_ALIASES` migration row. Neither endpoint has a current
declaration or consumer in the governed workspace; the row itself was the only
remaining reference and stopped the real `csv:infra-dedup` dry-run during native
destination admission. Active campaign destinations retain the same admission.

The existing native class protocol declares `get_bases()` separately from
`get_superclasses()`: the former retains unresolved-base witnesses, while the
latter exposes resolved classes. Consumers retain that SDK distinction.

Source-base analysis consumes the existing runtime leaf owners directly. It
cannot depend on the aggregate runtime facade that also composes refactoring:
that edge closes the refactoring-to-source-analysis import cycle. Native Rope
binding identities elect the exported leaf owner for each consumed member;
no reflective self-import or delayed import substitutes for that dependency cut.

The cross-module transfer preview initially refused unused origin `__all__`
imports. Whole-module import organization preserves export metadata, whereas a
moved fragment needs only its own dependencies. Rope now elects references from
the fragment through `ModuleImports.get_used_names`, including export names only
when the fragment itself declares that metadata. Method transfers preserve
`__future__`, explicit `__all__` reads and genuine destination conflicts; moving
an export declaration preserves its named declarations. Native runtime probes and
the movement/import suites verify those cases. A raw SDK preview still requires
the normal private-import phase before its effects can enter the FLEXT tree.
The transfer catalogue is YAML: its module/class pairs are sequences of exactly
two nonempty strings. Strict ingress must accept the sequences produced by the
native YAML parser while rejecting missing or extra pair members.
Facade base resolution obtains the binding index from its already captured
module; passing the same index separately duplicates an invariant and expands
the resolver's interface without adding a dependency.
Public Infra regression coverage for this SDK boundary uses real source projects:
same-module nested-to-enclosing transfers retain method behavior and names,
while occupied destinations, receiver dependencies and changed global bindings
must refuse the complete plan without modifying any source. A planner result or
an installed SDK version alone does not establish those contracts.

Facade composition imports its component declarations in one statement per
publishing family package, as the import-law owner computes them (ADR-028
Decision 10); it never emits module-path imports.
Existing behavioral base chains retain their native C3 ordering. This is not a
class-only export cutover: qualifying component consumers through the facade
class and retiring module/package exports must join the same authenticated
semantic candidate, including lazy-init projections, before publication. Removing
barrels or behavioral bases independently would break existing consumers.

The AST/semantic candidate is not yet an all-phases atomic guarantee: the legacy
text, CSV and independent loop callbacks still expose effectful operations.
Their existing owners need pure planning ports before those effects can join the
same publication group. Source-only changes are not runtime or gate receipts.

Correct runtime behavior defines the contract; tests verify it. Replace mocks, fake
tools, private-function access, and assertions that only check how code was written
with observable inputs and effects through public interfaces, preserving functional
coverage. First reproduce the real public path and identify the executed artifact. Fix
obsolete tests or fixtures after that proof, never by changing the environment to keep
their expectations. A test result alone does not certify setup, generation, or
consumption at the integrated revision.

Before repeating a broad search, confirm branch, HEAD, local changes, PR, and declared
base. Verify the selected executable and installed identity through the documented
workspace runtime operations; both must match the code under validation. An earlier
log or an installation from a parent
workspace does not certify a standalone checkout. Work on the freshly fetched
integration tip of every repository involved.

## Canonical architecture checkpoints

### Mod Service, Workspace Sessions, and Receipt Verification

The public `mod` handler is inherited by the API from
`services/mod.py`; `FlextInfraCodemodBatchApply` remains its sole execution
engine. The CLI validates the request with `m.Infra.ModCommand`, while consumers
use `p.Infra.ModRequest` and supply an explicit `p.Infra.ModProgress` port. The
API's existing preview and workspace capabilities provide the dependencies by
MRO; there is no second loop in the handler.

A refactoring workspace session is a view over the bound workspace snapshot's
analysis engine and its file listing (see
[Workspace snapshot and analysis engine](#workspace-snapshot-and-analysis-engine));
it opens no project of its own while a snapshot is bound. Sessions are owned by
their invocation and keep their logical roots and teardown isolated, even when they
read one structural workspace. Borrowed projects remain owned by their caller. Content
snapshots
and their authenticated indexes retain their source epoch; a process-global
registry is not a substitute for the existing invocation-scoped DI.

MOD's planning workspace passes its authenticated candidate project into the
existing `workspace_snapshot(..., source_project=project)` boundary. Its DSL,
workspace index and snapshot read the same proposed bytes. The borrowed engine
retains the original physical file states as publication witnesses and keeps
the declared source-folder election. Opening a second physical snapshot inside
that candidate would separate semantic queries from snapshot consumers.

The accessor phase borrows that engine through
`workspace_planned_source_view`. Temporary target sources retain inherited
candidate plans, including initializer exports outside the target mapping.
Success and failure both restore the incoming view. This outer binding creates
no second project and does not close the borrowed engine. The apply path
consumes the authenticated source inventory directly, retaining the captured
physical preimages.

A selected CSV campaign uses the runner's existing occurrence report for
`--check` and `--dry-run`. The handler does not plan the same inspection again
after emitting progress. Applying a campaign still performs its physical
post-publication scan. The batch loop retains its scans after CSV effects,
model refresh and convergence checks; an inspection report does not replace
those boundaries.

The singular callback factory constructs only its configured owner. The batch
composition retains its declared phase order, and facade planning shares its
one phase instance with artifact planning. Selection ambiguity, catalogue
authentication, physical scope and symlink checks remain admission duties.

An accessor rename refuses its whole candidate when the new name is already bound in a
scope between an occurrence and the declaration of the old name, or when code that sees
that declaration reads the new name from an outer scope. The failure lists every
collision of the run with its file, line and both names, and nothing is written. The
rename owner reads the scopes from Rope's binding environment; Ruff and Pyrefly accept a
function that is used and then defined again. An attribute access (`obj.old`) is not
checked: its class may already declare the new name beside the deprecated one, and that
is what the consumer migrates to. A subclass that declares the new name for something
else is therefore not detected.

Publication verification admits the complete cohort of original receipt identities
at its authenticated Rope read owner before observing current sources. Only that
owner allocates fresh directory and topology observations for one verification
boundary. Each receipt retains its full input, negative-query, membership, ancestry
and consumed-effect comparisons, in native file-CAS/query/declaration order.
Caller-supplied observations, copied receipts, foreign issuers and reuse across
proposed overlays or verification boundaries are not admitted. Replay attributes
the same issuer's original closure; verification does not reseal or copy receipts.

A successfully completed consumption scope that only replays one identical, already
admitted original receipt may retain that receipt and its unchanged effect closure
by reference. It does not rebuild snapshots, revalidate the same model graph, or issue
that identity again. Admission still precedes attribution, and an active consumer is
required. Any independent observation, different receipt, added effect, changed overlay
or changed issuance context uses the existing complete accumulation/sealing path.
Failed scopes publish no successful receipt, and physical freshness verification at
publication remains mandatory. This removes duplicate materialization, not validation
at an untrusted boundary or the source/negative-query checks.

Persisted semantic plans use the Core contract preset's matching byte encoder
and decoder. Re-derivation compares every persisted field, including exact
payload bytes, rather than comparing excluded per-effect runtime dependencies.
Those dependencies are reconstructed from the authenticated aggregate inputs
before publication; they are not duplicated into the serialized artifact.

### Governance, Layer-0 Config, and Toolchain Repair

For every bounded engine, generation or namespace repair, compose the
branch-matched workspace law, router and skills from the
[canonical governance sources](../index.md#governance-pointer). The canonical
Make guide applies those owners to command admission and acceptance; this
context is not a parallel law.

Before planning, use the router's global search-first/YAGNI/SSOT/SOLID/simplify/DRY
route to identify the existing domain owner, declaration namespace, consumer
closure and necessary removal set. Use canonical global DI, Clean Architecture
and Pydantic skills for concrete dependency/data boundaries. Do not create another
helper, cache, detector or registry when the correct domain owner already exists.

Before publication, apply FLEXT law **Architecture and imports** and **Sources,
generation, and commands**: preserve facade MRO `c -> t -> p -> m -> u`, inward
imports, pure declarations and explicit dependency composition. Layer zero is the
lazy loader alone and imports no own namespace; settings and config import
through the lazy initializer. Models resolve at their declaring
owner and payloads cross typed Pydantic boundaries once. Repair cycles at the
declaration/dependency owner, not through local-import demotion, fallback,
compatibility exports or suppressions. Generated surfaces change only through
their source and canonical regeneration.

Shared TOML ingress owns Pydantic mapping validation. Pyproject, documentation and
text-rule consumers reuse its validated output directly.

The shared configuration `SchemaRecord` inherits unknown-field rejection from
`ContractModel`. Schema coercion, frozen values and verbatim rendered text remain
separate properties: accepting a numeric string or retaining a final newline does
not admit an undeclared option. Documentation lifecycle, toolchain and codegen
records consume this same preset; a retired field fails at the input boundary
instead of disappearing before its consumer can report it.

Rope DSL closed operation and transform vocabularies belong to `c.Infra`;
`m` validates the composed declarations, while `p` defines injected ports consumed
through Pydantic `t.Port` fields.

Rope aliases retain deferred references to the protocol layer rather than importing
that layer while the type facade initializes. Their source imports are for type
checking only. The actual `FacadeCensus.claims` dependency port still validates its
original mapping and retains it by reference. Cold facade import and construction
of that real model must prove the boundary; late imports, compatibility exports
or removal of port validation cannot repair a dependency cycle.

Family-base import enforcement covers both `from` imports and module imports,
including aliases and imports inside `TYPE_CHECKING`. The semantic import owner
still elects the package, family base and sanctioned compose modules; native
matching preserves the family's declared split-parts imports.

Single-class publication excludes the configured test-suite scopes that forbid
suite exports. Importable source classes still declare their publication; the
same native AST command verifies both contracts.

Rule catalogs, fixture staging and snapshot reconciliation consume YAML streams
through `u.Cli.yaml_parse_documents`. Document separators and literal-block
chomping belong to that shared parser; Infra does not split or normalize their
source text before parsing.

Captured library, project and local configuration layers use the strict YAML
source's list-aware merge. Project tool additions retain the base toolchain.
A projected edit replaces its selected values inside one layer before those
layers are composed, so a replacement does not retain the previous declaration.

Layout planning and `.gitignore` publication load the selected consumer's
codegen layers. Its local declarations supply patterns and file modes; a cohort
does not borrow its root's overrides for members. Publication retains those
configuration snapshots alongside the destination snapshot, including for a
no-op. Workspace rendering also receives the local topology so its member
whitelist agrees with conform; the initial `.gitmodules` snapshot authenticates
that input even when absent. Packaged defaults do not enumerate consumers.
Gas City skill symlinks and ownership manifests are machine-local output for
`.agents`, `.claude`, `.codex` and `.opencode`. The shared ignore sections exclude
those projections. Catalog copies of rules, skills, commands and agent
definitions under `.claude`, `.codex`, `.cursor`, `.gemini`, `.opencode`,
`.github/{agents,instructions,prompts,skills}` and, in member projects,
`.agents` are ignored too. Only hand-written `.claude/settings.json`,
`.agents/projection.json` and the workspace root's own `.agents/` tree stay
trackable. Consumers
regenerate their policy from this owner. An ignore change does not remove an
already tracked file: retire only identified runtime projections and qualify the
existing merge boundary against their reintroduction.
The configured `.trigger-tree/` pattern keeps the agent's local session history,
session state and lock outside versioned project content; it does not remove those
files or exclude product changes from capture.

`flext-infra codegen mise-repair` repairs one explicitly selected native installation
through Mise, using the exact version and checksum authority of the current lock. Set
`FLEXT_INFRA_TOOLCHAIN_REPAIR_TOOL` to a tool name already declared by the project.
Missing or undeclared selections fail before installation. The operation
revalidates its captured configuration and lock, streams the native installer
output, then invokes the existing complete toolchain reality proof. Normal
setup, upgrade and generation do not force reinstallation. The CLI inherits the
shared codegen execution modes: `--dry-run` and `--check` run the complete proof
without replacing an installation.

Before accepting a phase, retain evidence of complete consumer rewiring and
superseded-path removal, domain-correct reuse and net-negative simplification
without functional reduction. Global make-check/verification-loop own runtime,
native gates and receipt requirements. A successful publication is not proof of
lint/type/test success or idempotence: run `make check` twice on the unchanged
candidate, then validate runtime and run `make tests`; report failed or unexecuted
scopes. After a source change, restart with `make setup` before `make check`.

Security gates reuse the gate-base source discovery (`source_scan.roots`) and
native runner. Explicit file targets and generated Python remain auditable;
owner authorization does not grant a Bandit exemption. The only skipped Bandit
tests are declared once in `Infra.tooling.tools.bandit.skips` of the tooling
SSOT: B101 (assert is the tests idiom) and the B404/B603 axiom (operator
decision 2026-11-12: list-form `subprocess` without a shell is the safe pattern,
and the single process-execution owner must import it); B602 (`shell=True`)
stays active. Gate diagnostics cross
parser and aggregation boundaries through `p.Infra.Issue`; their JSON and SARIF
schemas remain owned by the canonical Pydantic models. Schema metadata delegates
to those models rather than duplicating them or reconstructing validated issues.

Configuration vocabulary belongs to the bootstrap-safe `_constants/config.py`
owner, exposed through `c.Infra`; schema modules validate that vocabulary rather
than redeclaring it. Configurable values still come from the effective config or
settings spec. Conform surface groups share their canonical declarations, and
already validated request enums pass through planning without reconstruction.
Dependency-only APPLY is rejected before target initialization; CHECK remains an
observation of published evidence. YAML rule streams use the shared CLI parser
so document separators never change multiline fixture contents.

Protected-edit snapshots reobserve the native checker on every call. They do not
reuse Python-level receipts keyed only by source bytes and gate names: those keys
cannot authenticate effective configuration, tool runtime or imported dependencies.
Native checker caches remain owned by their existing runtime/cache owners. Native
execution and malformed-report failures stay separate from diagnostic occurrences;
neither a repeated failure nor an unchanged finding count proves validation success.

### Facade Projection and Model-to-Protocol Generation

The existing model projection producer admits its native inventory through
`FlextResult` before rendering or retiring generated files. An ambiguous class
alias or competing route returns a scoped failure; class bindings are normalized
once through the same native identity owner used by annotation resolution.
An absent declared facade/layout remains non-applicable. Native failures retain
their original cause at the existing operation boundary; they never become a
silently omitted model or an empty successful inventory.

Facade projection composes constants, utilities and models from the exports and
base order declared in their configured private family. It exposes generic
classes through their native inheritance. Its managed-class replay removes
obsolete type-only aliases of those inherited classes so static consumers
specialize the same class that runtime consumers receive (ADR-031). Authored
dependency ports retain their consumer-owned capability contracts and normal
`p` facade composition.
Protocol placement follows ADR-018: model mirrors correspond to `_models/`,
internal service contracts and DI ports use `_protocols/_services/`, and external
integration capabilities use `_protocols/_external/`. The public `p` identities
stay unchanged. Each public receiver composes its category namespace and keeps
an existing composition verified through native MRO. `make mod` owns the
semantic moves and consumer rewiring. The generation stage of `make check`
projects declarations and retires generated conformance witnesses.
Candidate admission requires no separate model-to-protocol witness module.
The accepted 2026-10-28 [model and service protocol
projection](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/018-generator-declarations.md#model-and-service-protocol-projection)
contract owns the automatic first-party projection, extending the model-to-`p`
restoration tracked by `flext-vjj1s.8`. Its complete native inventory and source
module ownership determine coverage and destinations; a consumed-model filter is
not the accepted scope. The ADR owns the structural data/callable distinction,
runtime boundaries, grouping, collision failure, pilot matrix and expansion order.
The source inventory classifies model declarations by their native Pydantic
ancestry, including inherited presets such as frozen and configuration contracts.
A same-spelled local base is not evidence of model ownership, and unresolved
ancestry fails before rendering instead of silently excluding that declaration.
The operator explicitly authorized drift admission by coherent cohort on
2026-10-28, with pilots published and integrated before fleet rollout. The existing
transaction/admission owner implements this bounded change; it is not a new
projector, loop or a reduction of Python checker scope. Complete workspace
discovery/planning remains visible, and unadmitted cohorts remain explicitly
incomplete. Recompose the admitted candidate through the same planners rather
than filter a final global file list whose shared exports can reference pending
outputs. Staged validation is not evidence of a published pilot. Another pattern
waits for this entire pattern's fleet and consumer cutover, runtime/gates and
integration closure under the ADR. Work records own progress; publisher receipts supply
evidence, not a second tracker.
The accepted DSL integration is `RopeWorkspaceDsl.protocol_projection()` with a
typed invocation-local projection plan, consumed by both generation and an
existing `ModLoopPhase.plan` callback. Share the invocation's authenticated native
session/snapshot across callbacks and refresh changed resources incrementally.
Protocol types used in executable generic arguments require the owning `p` facade
at runtime. A `TYPE_CHECKING` import cannot supply an executed `Result` or service
specialization; model construction remains at its existing concrete owner.
Value-level `r.ok(value)` and `r.fail(...)` retain the native Result inference and
failure contract without an unnecessary executable generic specialization. Their
public annotations still name the owning protocol; this does not establish that
an absent protocol projection or payload schema has been repaired.
Model election admits an authenticated Pydantic BaseModel in the native MRO.
A non-model class with unresolved ancestry remains a failure unless each
synthetic witness resolves to the exact native TypedDict factory. That
exemption classifies a known non-model; it never grants unknown ancestry.
Inside a protocol declaration module, postponed references to the enclosing
protocol facade remain under `TYPE_CHECKING`; importing that facade while it
composes the module creates a self-dependency rather than a runtime capability.
When extending an authored protocol holder, compose the added declarations before
planning its imports. Reuse the existing header owner so postponed facade
references stay deferred, runtime decorators remain available, and header changes
cannot invalidate the captured declaration offsets.
The same rule covers imports from the package root and from its `protocols`
module. Authored protocol extension inserts declarations against the captured
holder extent before changing the import header, preserving class indentation.
Generation is also the single writer under deletion (`flext-b4gw3.6`): a
contract carrying the projection docstring whose model is gone retires from its
authored holder, and a generated protocol module left without models retires
whole. The retirement is hidden from the rest of the same candidate, so the `p`
facade and the `_protocols` lazy exports drop the retired holder in that run.
Authored contracts are never retired.
Persisted model fields name their concrete model directly (ADR-018 amendment
2026-11-09), and consumers receive the `p` contract; the deferred
`t.schema_for_model` form is no longer used at the field boundary. This is
distinct from `t.Port[p.X]` with `m.Field(exclude=True)`, which represents an
injected dependency rather than persisted data. Protocol-typed values build
boundary models through `Model.model_validate({...})`.
The field migration classifies model declarations through the existing native
Rope scope graph and the authenticated Pydantic base identity. It does not build
a second import/ancestry inventory or infer a model role from a class basename.
No fake static restructure patterns or per-symbol catalogs represent this dynamic
projection. The entry, callback, cohort policy and runtime receipts remain
implementation/validation work, not proven capabilities of the current engine.
Authored rewiring and obsolete-owner retirement run through `make mod`; its coherent
candidate includes dependent projection through the existing generation owner.
`make check` continues to derive protocols and fails before effects if publication
needs an unplanned authored cutover. The ADR's retirement safeguard preserves every
consumer in that same candidate; prefix/header matching does not authorize deletion.
Neither operation invokes the other public verb. Protocol sources and every affected
workspace consumer converge with their facades and lazy exports through the same
publisher and read-only drift comparison. No target-package import, separate
scanner, per-model catalog or publication engine supplies the projection. This is
an accepted target; source restoration alone is not generation, pilot coverage,
gate or integration
evidence. The original MRO/Pydantic analyzer/environment plan remains incomplete.
The workspace snapshot and injected native candidate own source authentication;
the projector consumes their existing source-access contract, not a separate
project flag. Builtin annotation identities use the native semantic-module
adapter before attribute lookup. Private renderer helpers preserve that same
inventory, candidate and dependency closure without opening another project.
The utility path delegates
directly to the declaration planner. Static and runtime consumer checks retain
their own import-failure verdicts.
The native annotated-assignment query classifies explicitly annotated scalar values
as well as generic annotations. A proven name or attribute annotation remains a
value declaration even when its factory has no inferred return object; generation
must not reject an ordinary model field or treat that field as a component alias.
Unresolved or ambiguous annotation identities remain failures at the classifier.
The query reuses the native module's syntax and lexical scope; no independent parser
or source cache is introduced. Consumer qualification is tracked by the consumer,
with producer evidence on `flext-6b3zg`.

Generated protocol and model namespace assignments are derived output, not new
contract declarations. When an assignment resolves to an exact inherited class,
projection removes that binding and inherits the canonical private owners in C3
order, including their declared overrides. A stale renamed alias cannot publish
itself or shadow a different inherited contract. The generated ownership marker
and native class identity are both required; unrelated namespace members remain
unchanged, and contradictory authored class bindings still fail before publication.
An upstream owner containing the target class under another name does not prove
that the receiving namespace inherits that publication. Redundancy is resolved
against the effective same-named member of that namespace, not an arbitrary
attribute anywhere in its ancestors. Composed utility providers retain their
separate callable-cohort admission.
This also applies to a generated, declaration-only subclass alias whose name is
already supplied by a canonical inherited class. The inherited declaring owner
wins even when the old alias names a retired top-level model; the generator
removes the obsolete alias instead of turning the facade into another model.
An alias in a generated namespace is also obsolete when its receiver is an exact
inherited owner and that owner no longer provides the referenced attribute. Remove
that proven-invalid projection instead of retaining it or adding a compatibility
declaration; an unrelated unresolved receiver is not evidence for deletion.
For mixed constants namespaces, publishing an owner as a named child does not
replace composition of its members alongside other namespace providers. Preserve
both access paths; enum declarations remain whole-class publications, not bases.
Whole-class publications also retain the upstream namespace inherited by their
facade; publishing local owners must not shadow its existing methods or domains.
Retained class-field expressions are source projected by that same facade renderer.
An absent intermediate attribute may be removed only when its name uniquely elects
an inherited native class owner and the following member has the identical native
declaration binding on that owner and the receiving namespace. Existing nested
publications, ambiguous owners, overrides and unrelated unresolved attributes stay
unchanged; their failures are not suppressed. This operation resolves identifier
chains only, never arbitrary RHS evaluation, and leaves generated-source exclusions
and the existing publication path unchanged.
Generated Python imports use their absolute native package owner. The planner
selects exports once; rendering groups those declarations without another
name-based exclusion policy. Compact lazy-loader targets remain loader data.
The final generated facade also prunes an unused typing guard import through the
native import visitor, even when its export declaration was already canonical.
Runtime-base discovery treats supplied planned bytes as authoritative, including
unpublished packages. Original-file reads and package membership checks retain
their native project-tree scope; planned initializer bytes own alias analysis.
Generated Ruff bases retain the qualified import spelling used by the consumer.
The provider's declaration identity remains separate from that reexport spelling.
Facade base retirement resolves imported member expressions from the lexical
import provenance visible at the class declaration, not a later module-level
alias assignment. The shared source-member resolver follows declared public lazy
exports and native C3 to return the actual declaring binding in the captured,
planned project view. Local scope, value shadowing, module-as-base, cyclic routes
and unknown bindings retain their native failure; spelling alone never proves
that a base can be dropped. No private import or live-disk replacement may bypass
that public source provenance.
Runtime-base regression cases share parameterized public discovery calls for
known/unknown guard bindings and non-class rebinding; consolidation
retains every successful identity and original failure boundary.
Upstream import bindings follow
[ADR-028](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md)
Decision 10: preserve a used bare letter
or a source-proven existing alias according to the declaration's header references.
A later publication of the package's own letter does not alone require aliasing the
upstream import. Diagnose a static/runtime binding disagreement against the same
captured declarations and lazy exports before changing that election; an inferred
duplicate base does not prove that distinct native components may be removed.

### Provider Election, Source Bindings, and Native Module Resolution

The runtime-base inventory retains its exact native declaring module by reference
through binding lookup. A native module display name is not an import path:
search-root election may shorten it or collide with another package. Captured
providers are elected by exact resource identity in the supplied source mapping;
their planned bytes form the declaration and its binding together. Reopening a
provider by a reconstructed name, replacing planned bytes with original source,
or accepting ambiguous resource ownership is forbidden.
The inventory owns provider election for both lexical and runtime-base consumers.
Cached native modules retain identity only when their source matches the captured
bytes; resource equality alone does not authenticate a module cache entry. Derived
text receives a provider built from that capture, and explicit mismatched providers
remain errors. Both consumers pass the same request and elected provider explicitly.
Provider publication reads the completed source-binding inventory, including
declared lazy exports and assignments after class declarations, before using
native import inference. An explicit unknown source value is an error, not
permission to reuse an earlier import. This completed provider view does not
replace the declaration-line lexical view used to resolve that class's bases.
Literal dunder metadata on a bound provider does not bind or replace a class.
Recognize that metadata in both completed and conditional source inventories;
ordinary attribute rebinding still requires its declared class-namespace owner.
Instance attribute stores do not publish class bindings. Classify their receiver
through the elected native source provider and the current source-binding state,
not the assigned value or a library-specific metadata spelling. Native class
objects and source-declared class receivers retain namespace-mutation admission;
structural stores never become instance metadata exemptions.
Exception branches are inventoried independently from the same incoming bindings.
Equal references retain their binding. Differing ordinary function or value
bindings require native object-kind proof for every present alternative, including
unknown lexical values; absence is distinct from an unresolved value. A single
proven function alias remains available to later consumers without claiming that
its return value is a class. Differing class references and unproven potential
class origins retain fail-closed admission. Finally statements apply to the merged
binding state; neither import probing nor executing a branch establishes its kind.
Native value evidence retains literal RHS provenance: looking up a Boolean literal
as a module attribute may yield an opaque native builtin, not its expression type.
For source-function calls, the existing annotation-origin owner resolves the return
annotation in its defining native scope. A concrete builtin-backed data constraint
is separate evidence, never a fabricated instance or class identity. Metaclass and
universal-object constraints, unresolved aliases, and an actually inferred class
cannot receive that data proof. Function aliases remain unchanged for later factory
consumption. Native inference and source-declared return constraints are consumed
together; the annotation does not override a proven class result.
These native queries are public capabilities of the existing runtime MRO:
`call_data_return_constraint` consumes the canonical annotation-origin owner,
while `concrete_data_class` and `definition_location` belong to its lower native
query owner. Consumers use those inherited methods directly, without private
cross-class access, forwarding aliases or a second implementation.
Foreign attribute receivers are checked by their exact native expression binding,
including subscriptions, not by stripping the receiver to its root name. A store
without a source-declared or native class receiver does not invalidate unrelated
class identities; unknown inference does not manufacture a class receiver. Known
class receivers and structural stores retain mutation rejection. Protobuf's
standard builder publishes message descriptors and message classes under separate
bindings: descriptor serialization offsets are value metadata, not class bindings.
Generated protobuf sources remain in whole-code admission, unchanged by this rule;
neither generated headers nor descriptor names grant an exemption.
When a package has no explicit binding for a name, a native submodule of that
name remains a valid import provider. Resolve its remaining class path through
the same native source owner; an explicit value binding keeps precedence and
must not be replaced by a sibling file.
For an explicit `from . import child` source binding, Rope's imported-name
provenance and native child resource establish the submodule before following
its remaining class members. Re-entering the package's same import binding is
not a reexport cycle; completed class or value assignments retain precedence.
This applies even when the supplied source map contains only unrelated scripts:
the native provider's retained source and AST own its final publication. Exact
resource matches elect planned source owners; absent a match, use the captured
native source, never a fresh disk read or the earlier imported binding.
Completed inventories of uncaptured external providers use the collector's
external-provider mode, matching direct native class inventory. An augmented
value mutation becomes an unknown binding; using that value as a class still
fails. Owned resources and captured source declarations retain strict mutation
rejection.
Chained stores to known external class namespaces retain Python's single
right-hand-side binding. Admit every nonstructural receiver before updating any
member map, then apply that binding to each target in source order. A missing or
structural receiver still rejects the complete statement.
Uncaptured native class-constructor functions use the existing constructor
identity resolver. Their callable binding does not require inventorying unrelated
module mutations; captured source still owns any planned binding.
Native module election retains source resources before compiled extensions.
When no source resource exists, an extension import spec elects Rope's native
builtin-module representation at the project boundary. Semantic base resolution
uses that same election instead of constructing its own module representation.
Failed source-member resolution retains the original typed reference target,
attributes and qualified spelling as exception notes. Provider failures also
identify the selected native module, resource and matching captured source path.
These notes preserve the original exception and traceback; they do not retry,
drop members or substitute a different provider.
Repeated member queries within one captured source view bind one explicit
resolver port. Its source mapping is an immutable copy for that binding, and
its existing alias, resolution and C3 memoization remain local to the port.
The resolver retains that supplied capture by reference and derives one exact
path-to-owner index from it. Each path retains every module name in capture
order, including competing owners; the index neither resolves paths nor
normalizes aliases. Native folder providers still use their initializer path.
This index has the same fixed-capture lifetime as the existing derived state.
Rewritten source requires a new binding; no process-global resolver cache may
serve another native project or a changed source view.
The upstream-import pass and its following namespace-base queries reuse that port
when the pass returns identical source. A changed import starts a new source mapping,
native module and port together; it never mutates a mapping already held by a resolver.
Protocol owner additions use the same elected package name as their captured
declarations when inserting imports. A native module's shortened display name
must not introduce a new import root during the recursive projection pass.
Rendering a facade returns source only. Package-form imports require publishing
the owning family's initializer through the existing lazy-init planner before a
fresh consumer loads the generated facade.
A standalone render opens its checkout's native source view, so the declared
source directory remains relative to the checkout. Protocol marker inspection
visits native class scopes without evaluating class attributes that a later
publication pass may retire.

### Recursive Component Composition and Holder Election

Recursive private domains use the same composition owner for every declared
`c`, `t`, `p`, `m`, and `u` family. A domain directory publishes through its
canonical sibling module: `_utilities/rope.py` composes `_utilities/_rope/`,
and `_rope/analysis.py` composes `_rope/_analysis/`. Existing public class
identities survive module relocation. Native source ancestry elects meaningful
providers. The families `c`, `t`, `p` and `m` expose them by generated
inheritance, without delegation wrappers or duplicated entities. Opposing base
precedence and competing owners remain errors.

The XLSX pilot uses the native MRO of its utility parts. The import planner
moves engine values behind a private lazy module and resolves postponed
annotations through the matching type facade. Calls, exception handlers,
runtime generic arguments and class checks read the real engine attributes
inside the operation. A missing binding, conflicting provider or eager read
refuses the candidate. The generator removes only authenticated call groups
and preserves the public owner and its readers. Repeating the plan must
leave both the engine boundary and the inherited facade unchanged.

Outside the pilot, a direct module of `_utilities/` does not inherit the parts of its private
domain (operator order 2026-12-25). It publishes generated calls: each static
method imports its part inside the body, through the domain package, and passes
its arguments on. Opening `u` therefore loads no part through these calls. The
part resolves members in its own order, so generation refuses an operation that
a call cannot answer for, and an heir whose override the part would never see.
It also refuses to drop a name that the subfacade offered, or one that another
module reads. A subfacade publishes only the parts it inherits or already calls;
an author publishes one more part by inheriting it, and the next run converts it.
A subfacade with calls holds nothing else and starts with the generated header: the
import law and Ruff admit an import inside a method only under that header. Generation
refuses, at its line, whatever an author writes beside the calls; the code moves to a
part. It writes each signature and summary again from the part. To rename one operation,
a campaign binds the part and its generated class of calls. A subfacade that only
writes its own operations keeps them, and never opens a part. Generation reports each part imported anywhere else, whatever way
the import is spelled, and each private folder read as a module object; the code that
uses the part moves to a part. An operation that uses the class itself, by passing it
on, comparing it or reading its `__name__`, has no call form. A refused existing domain
keeps its exact source while independent domains convert. Generation sees one project:
a class of another package that reads a private
member of `u` is found only by searching the consumers, and a member read by a name
that the code computes, a cache cleared through another name of its operation, or an
operation that a module replaces on the subfacade, is never found. A class that stands
before the subfacade among the bases of an heir does not change what a call reads. Once nothing else is
pending, generation and `make mod` fail with the file, line and reason of every
refusal (ADR-028 Decision 21). A domain that already publishes calls, or has a pending
adoption, fails before any coupled effects are published.
Domains inside a private folder still compose by inheritance.

`plan_component_facades` stages domains deepest-first, their dependent
initializers, all root family facades, and the final package exports in one
candidate. Native ownership is elected from the observed-source snapshot before
pending initializer projections can withhold a still-consumed export. Moves and
consumer rewrites retain their original witnesses in the current candidate. An
unresolved observed owner remains an error, never an accepted native class.
Later rounds recognize a moved owner only through its recorded creation and
retirement plans and the canonical candidate's native composition proof.
Conformance and other callers inject the same
`FlextInfraCodegenLazyInit.plan_candidate` initializer capability. Module moves
authenticate any existing candidate against its declared `CodegenFilePlan`
bytes and original physical witness. An exact-file move admits one owning project.
The Rope session follows authenticated moves of candidate-only resources when it
compares native class lineages. On-disk retirement still requires the original
physical witness. Lazy installer targets follow their modules, and a later
physical edit fails publication CAS. Planning performs no target-provider imports and publishes no intermediate
source state.

Conform supplies its complete initial lazy plan through the existing
`provider_plans` state for that invocation, restoring the caller's state on exit.
Only the existing unchanged-input and foreign-provider predicate permits seed
reuse; actual facade or consumer effects still require export replanning.
Component composition consumes the caller's existing source-view capability.
The workspace snapshot owns the source-view factory, planned-folder election and
authenticated planned-source witnesses. Publication inherits that factory; native
workspace queries consume it directly without importing the publication facade.
The targeted `facades` surface authenticates its existing destination module and
published family before selecting that package's recursive family cohort. The
same component, initializer, import-normalization and candidate-admission owners
close that scope and all native move consumers; an explicit `None` selection means
all owned families. Unrelated family drift is not added to the selected cohort.
Semantic domain-owner projection receives that same typed selection and applies
it before discovering domains or planning moves. A selected protocol facade
therefore closes its nested protocol domains, initializer effects and native
consumers without relocating unrelated model or utility owners. The original
collision and source-publication guards still apply to the complete candidate.
Native declarations elect an authored methodless composition beside or inside
its private child domain before any missing identity is derived. Suppliers must
come from other native domain modules, not the holder's own nested declarations.
An existing public namespace's native MRO authenticates its composition holder:
that holder's declaration-time class publications may supply its component MRO
without reclassifying ordinary type publications globally. Once the composed
receiver binds identical native callables and their consumer cohort is closed,
stateless method-provider publications retire rather than preserving compatibility
paths. Native entity and stateful-helper publications retain their declarations.
Native module moves retain the holder name, retire its old module and carry every
observed consumer and export effect in that same candidate.
Callable receiver rewrites admit only native load contexts. Assignment, deletion
and augmented assignment retain their mutation owner and block provider-publication
retirement when that owner would otherwise disappear from the candidate.
An inherited component is not a competing owner when another candidate is its
strict native descendant. Elect maximal owners by source ancestry; incomparable
owners still fail. An existing family `base.py` that is already the domain's
canonical sibling stays in place rather than being rejected as a relocation.
An authenticated composition already published at the canonical sibling takes
precedence over broader compositions that reuse its capabilities. Otherwise a
consumer's larger MRO could displace the domain's actual owner. Canonical location
does not waive the native declaration and supplier proofs above.
Once elected, an authored sibling keeps its declared path and class identity.
Only an owner inside the private child domain relocates to the canonical sibling;
without an owner, the declared project and family naming rules derive the seed.
Scanning sibling import text or ignoring read errors cannot elect an alternative
publication. Root-family `base.py` still cannot relocate to another domain.
An ambiguous election reports each candidate's native bases, declaration-member
suppliers and callable receivers separately, with bounded identities and total
counts. Only declaration-time bases and published members establish namespace
composition. Callable receivers are diagnostic consumer evidence, never owner or
containment evidence. If no authored composition exists, derive the canonical
missing facade; do not elect an unrelated caller to avoid creating it. A holder
whose declared suppliers span more than one private domain directory is a
family-root composition and never a single-domain owner; a declaration inside the
native child domain outranks an external composition, and the canonical sibling
outranks both. Relocating one family's elected owner must not retire a file that
another family's election also selected: multi-domain holders are excluded before
any move is planned.
An occupied destination without elected ownership still fails before seeding or
moving source. Its diagnostic records the elected path, class and source owner,
the candidate project's root, and bounded exported native class identities and
base origins from that same authenticated source view. Candidate/native source
agreement is reported as a boolean; source contents and native object reprs are
never included. Physical source alone does not prove candidate ownership.
Nested class composition supplies ownership evidence through its native ancestry
too: a namespace that exposes a derived nested contract consumes the contract's
base. Class-supplier discovery first classifies declared members through the
existing facade-member policy. Positively declared constant values do not become
class suppliers merely because their values originate in another domain module;
their ordinary value inference is not a facade-ownership prerequisite.
Its class name is retained when the native module move places that owner at its
canonical sibling. The complete source inventory, consumer rewrites, dependent
initializers and original file witnesses stay in one candidate. The root private
family's existing `base.py` is not moved or replaced to manufacture a namespace.
Within the repository planning scope, identical root and effective planned bytes,
including retirement tombstones, reuse the same native project and bindings.
Changed candidates bind distinct views before dependent families render; this
does not batch dependency-sensitive renders or replace original physical plan
witnesses. The caller retains snapshot authority and source-view teardown.

Generation, modernization, lint repair and read-only checks consume the same
import planner. The planner elects the nearest lazy publisher from the captured
exports and resolves inherited facade members through their originating
declarations. A facade's construction dependencies retain their upstream owners;
rewriting a consumer must not introduce a runtime cycle or change a referenced
binding. Imports, facade projections and lazy exports form one candidate before
publication. Unsupported or ambiguous bindings fail with their original cause.
Services receive this capability through a typed functional port; native syntax
and analysis objects remain inside the owning facade families.

## Namespace migration

Namespace planning, source iteration and analyzer configuration consume the shared
project discovery owner. Declared scan roots seed discovery; they do not hide active
Python in other owned directories or at the repository root. Foreign repositories,
declared nonparticipants, generated payloads and installed environments retain their
own boundaries. Vendored source is not an installed-environment exclusion.

Class nesting derives one owner from the module's declarations and conventions. It
preserves native symbol identity when moving functions, values and type aliases and
rewires executable and deferred type references without rewriting ordinary string
payloads. Initializers retain their separate export-generation contract. An unresolved
definition-time dependency or framework registration contract fails planning; it is
not a successful exemption from namespace ownership.

Shared pytest fixture modules and enforcement expose class objects through the native
plugin manager. Fixture imports remain deferred until configuration, and the manager
owns registration identity and idempotence. Module-name loading does not discover a
nested plugin automatically: consumers load the installed entry-point declaration.
Registering an auxiliary class is not equivalent to a directory-scoped conftest.

Rule definitions and their generated baselines ship in the same producer artifact.
A source-checkout receipt does not validate a
wheel that still contains older baselines. After adopting a new plugin declaration,
reconcile installed metadata through `make setup` before running its consumer tests.

### Independent Native Checks and Testmon Execution (ADR-029)

`make setup` provisions the declared frozen locks. Only `make upg` resolves
updates and writes them. After editing source, run `make gen`, `make lints`
and incremental `make tests`. Commit hooks and CI run one cycle, in this order:
`make setup`, `make check`, `make tests`.
Run `make check-full` and `make tests-full` only on explicit operator request.
An acceptance that
requires complete checks or slow tests still requires that evidence; primary or
fast CI cannot satisfy it.

`make tests` uses the persistent Testmon owner's native incremental selection over
the complete applicable population
([ADR-029](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/029-always-working-one-complete-cycle.md)).
The 2026-10-26 operator order supersedes the forced complete-run behavior:
unchanged tests are not rerun merely because the verb was invoked again. Selection
and execution share one persistent database and aggregate deadline, with no second
execution pass. The only selector of the common catalog is the typed `TESTS`
list of `make tests`, validated at the CLI boundary. When the selection
cannot finish inside the invocation deadline (a
new Testmon environment selects the whole population), the run stops at its suite
stop instant and reports `outcome=incomplete`, after Testmon has made every
executed result durable: under xdist through the shutdown marker, in a single
process by making the next item the session's last, which Testmon flushes on its
teardown. The next `make tests` selects only the unexecuted remainder, so repeated
invocations converge to a complete run that exits 0. No budget grows, no test is
deselected, and the stop never waits for a batch-size flush. Infra retains native
`load` and bounded dispatch. Its own `config/tooling.yaml` limits this project's
worker override to one, reusing module-scoped bootstrap templates in one process
and avoiding competing planners inside each unchanged 20-second call limit.
The packaged worker policy for other consumers remains unchanged. `loadscope`
was rejected here: it queues whole groups, while the current shutdown reserve
assumes only the running item plus the bounded dispatched chunk. A typed accepted
option alone does not prove compatible deadline behavior. Checkout fixtures
create private paths per case and retain their declared pytest scopes. Both incremental
and coverage commands elect `-n 0` when the admitted budget is one or explicit
serialization is requested; a single worker must not add an xdist child process.
The explicitly
requested `make tests-full` executes the complete
applicable population once and records every item in Testmon without selecting,
under the environment of its own marker scope. Locally that scope, and therefore
the environment, is the one `make tests` reads, so one `make tests-full` warms a
cold lane (a fresh worktree, or a lock or toolchain change) and the next
`make tests` is incremental. It is a distinct operation, not an alias for
incremental execution. Checks and tests are independent native operations.
`flext-infra workspace tests --repository-root <root> --scope all` runs without
requiring a prior check receipt. The public development commands are `make setup`,
`make upg`, `make check`, `make tests`, `make check-full` and `make tests-full`;
`make help` also lists the other declared operations and their inputs. Bare
`make check` selects primary admission. `make check-full` is the canonical public
entry for complete validation through the same checker, activation and
`pre-check`, `_custom-check` and `post-check` extension contract. Its checker phase
is complete even when the invoking Make environment selects primary. It retains
the full form's existing host admission, local convergence and read-only CI and
commit behavior. Ordinary `check` and `tests` selection stays unchanged; generated
CI and documentation workflows run only the primary checker phase and expose no
`full_check` input (operator order 2026-12-01, flext-512yn.6). Existing callers may use
`CHECK_PHASE=complete`; the internal phase and receipt identities remain unchanged.
CI applies the check wrapper-parity requirement to `_custom-check-full` as well:
an extension must chain `_builtin-check-full`, which enters the existing checker
and its hooks.
`MakeOperationSpec.make_command` projects `make check-full` for a complete check
workflow row and an explicit primary phase for a primary row, so neither inherits
an ambient checker phase. The typed workflow retains `check` with `phase=complete`
and also accepts an explicit `check-full` row with complete evidence. The legacy
invocation `make check CHECK_PHASE=complete` remains supported. In both phases,
the commit hook and CI capture with `scope=self` from the selected
`PROJECT_ROOT`: the checker validates the invoked repository itself only, never
its governed members in cascade (operator order 2026-11-15). A local `make
check`, `make check-full` or pre-push run captures with `scope=all`, selecting
that repository and its governed members declared in `.gitmodules`; primary
admission accepts either scope, unfiltered. Provisioning elects the containing
runtime environment independently of this target selection.
Semantic publication validates the staged source tree using the producer
checkout's runtime. The staged gate run produces candidate verdicts, while
Git identity and integration coverage receipts belong to the checkout gate run.
Candidate gate artifacts remain in the producer checkout's report directory when
the temporary staged tree is removed.
Test and internal repair/format handlers always run with `--scope self`: a
workspace-root `make tests` covers the workspace project only (operator order
2026-11-30, superseding flext-bga5y).
The generated Make transport selects the check root before the
checker reads repository governance; it does not substitute workspace policy
or bypass the selected project's declaration. The primary phase
derives its gates from `make.check_prerequisite_gates`; the complete phase
retains the full configured check inventory and its context partitions. Both use
the same native checker, original capture and SARIF publisher. Test owners execute
their native engines and report the original outcome; missing, red or old check
receipts never block testing. Complete check and test evidence remains necessary
when the active integration or completion criteria require it.
The Make handler converges generation, repairs and formatting before either phase
in the local or unset CI context. CI and commit-hook tokens (`Y` and `C`) skip
convergence. The native
`workspace check` route itself is read-only: outside the commit hook, complete
validation adds conformance observation with `scope=self` and documentation
validation/audit for the invoked root after the captured gates. These additional
root checks have their own target selection. A primary receipt does not include
those additional checks.
Full operations run when explicitly requested by the operator; invoking bare
`make check` or `make tests` does not select them. Generated workflows render
approval rows only when their declared `contexts` include `ci`; the complete
checker phase remains the on-demand local form. The CI workflow retains setup,
the primary check and incremental fast tests with `make.ci.value`.
The documentation workflow retains `make setup`, `make build` and one typed
primary check of the tree used to build the site. The check inherits
`make.ci.value`, preserves its original failure and scoped report uploads, and
runs after a successful build and before any site upload. Site publication depends
on `docs-quality`, so its primary check remains a prerequisite independently of
the separate CI workflow. Docs retains its `push` and `workflow_dispatch` triggers
and selects neither `check-full` nor `tests-full`. Neither workflow declares a
`full_check` input. A primary result proves only its declared checker phase.
Infra's authored `Full native test qualification` post-step runs
`make tests-full` after successful prior steps when `github.event_name` is
`workflow_dispatch` and both `expected_sha` and `ref` are empty, without a
`full_check` input. A nonempty `expected_sha` identifies the automatic
`version-ci` dispatch. A nonempty `ref` identifies a reusable call, which retains
its caller's event context: a manually dispatched Release validates its candidate
through that call. Neither is an operator request for the full inventory, so both
run only the canonical gates. Ordinary push, pull-request and release approval
retain setup, primary checking and incremental fast tests.
Native checks emit bounded progress at selection, identity/report preparation,
and prerequisite-wave boundaries before per-gate completion messages. These
messages identify the stage reached by an interrupted producer; they do not
represent acceptance, reduce the declared population, or replace its completed
inventory and original exit status.
Original invocation, policy, report digests, global topology and per-repository
source identities remain mandatory; primary evidence never proves complete
check or publication acceptance. Initial admission does not replace the final
completion-cycle tests. Mutating local operations refresh primary source proof
before any requested complete check and final native incremental tests; the
read-only CI workflow reuses initial proof only while it remains current. These
are separate declared invocations, never a forced second pass inside one tests
invocation.
Ordinary test failures preserve the first original status while every selected
repository is reached. Configuration failures escape unchanged. Existing
receipt-based operations retain their own admission contracts. Full applicable
checks and full-suite tests remain required before completion and integration
whenever the active acceptance requires them; missing required evidence remains
incomplete. A member-only receipt never claims fleet completion.

Every native Ruff diagnostic blocks the lint gate: the lint producer reports each
finding under its Ruff rule name, and no rule, name or source identity removes one.
A findings exit with an empty report, a stderr failure, a timeout or a signal is an
operational error. Operational errors always fail the displayed gate verdict;
a green Markdown row cannot override an error in the original typed SARIF summary.
Native error guards and the original receipt remain intact.
Each global target retains its pre-gate source identity in the digest-bound report.
Independent native identity reads use the checker's configured concurrency bound
and retain the caller's context. Results and failures are consumed in target order;
every capture finishes before any gate starts, including when capture fails.
Green-receipt admission compares that original repository identity and HEAD with
the current state, rejects changed paths newer than the original gate checkpoint,
and rejects symlink traversal. Report-destination CAS protects publication of the
report itself; writing a green Markdown row does not establish source currentness.
Repeating a semantic query is not a substitute for that receipt-admission guard.
Receipt admission continues to consume that same phase-specific report and its
original byte bindings, never a fabricated receipt or an older green invocation.

Within a read-only check invocation, prerequisite gates run first, but their
failed verdicts do not suppress the remaining requested diagnostic gates unless
explicit fail-fast is selected. All native findings and receipts remain in the
same aggregate report; a fully measured red result is not an incomplete target
inventory and never becomes green. Interrupted execution still stops, and
mutating checks retain prerequisite admission. Missing project or gate executions
remain incomplete and fail closed. This diagnostic collection does not admit
tests, publication or any subsequent lifecycle phase on red prerequisite evidence.

The phase-aware Make and CI consumers are generated projections. An older Makefile
must be recovered through the
[declared bootstrap owner](recovery.md#broken-bootstrap-the-checkouts-makefile-misbehaves)
before its commands can establish the current contract. Neither setting
`CHECK_PHASE` on an older projection nor naming `check-full` supplies a missing
handler. Template edits alone are not rollout or runtime evidence.

## New projects

New targets declare their own project and integration identity under
`Infra.codegen.repository` in `config/codegen.yaml`; native Git declares the
repository location and origin. To resolve the integration branch, Infra uses
the repository's own integration declaration, then an explicit declaration
supplied by the caller, then the submodule's branch in the governing
`.gitmodules`. A submodule declaring `.` follows its superproject's resolution.
For a standalone checkout without a declaration, Infra checks the supplied or
configured branch policy against published Git. Each checkout's configuration
is captured once. Only the repository declaration and, when needed, the branch
policy enter validation. This query ignores a key that the repository
declaration does not know, so a checkout can still save the change that removes
a retired key; generation and `make check` refuse that key. The [project-kind guide](project-kinds.md) describes
package identity, upstream dependency, license and authorship inputs.
Prepare the target's Git checkout and follow the
[bootstrap owner](recovery.md#broken-bootstrap-the-checkouts-makefile-misbehaves):
workspace generation consumes a declared new member, while `codegen init` admits
an explicitly declared standalone target. The former `project-new` Make launcher
and `codegen new` route are not part of the current command catalog.

A new project depends at runtime on its declared `project.upstream`: the first
render writes that upstream's distribution, named by its `scaffold.project.config_bases`
dependency profile, into `[project].dependencies` after the repository's own
`runtime_dependency_overlay`, and the FLEXT line pins it like every other FLEXT
requirement. An upstream without a declared profile fails the render. Governance
kind is then detected natively from that dependency; configuration never
declares it.

The generated project owns its declaration, Makefile, CI workflows, package,
examples, and tests. New family stems carry the copyright and license from the
same project declaration as the package templates. Generation derives the first
pyproject's package import scope from the authored seed files in the same
candidate. Package seeds declared by the catalog, including the environment
example, are created with the package and retain their authored ownership.
Provision and validate the checkout through its own `make setup`, `make check`,
`make tests`, and `make build`. Its physical environment belongs to the generated
repository.

First generation authenticates the staged scaffold through the explicitly declared
executor repository's provisioned physical runtime. The executor owns generation
tools before the destination exists; this does not provision, link, or lend its
environment to the generated checkout. The destination's own runtime is provisioned
after generation by its `make setup`. Existing-project conformance continues to
authenticate each consumer through that consumer's native runtime owner. Both
paths require a physical environment and retain interpreter, directory-identity,
and sealed-source authentication.

## Environment activation

### Shell activation published by setup (2026-12-19)

Operator order 2026-12-19: "o make setup bootstrap tem que melhorar para o direnv
seja instalado, ativado e deixar os paths todos ativados por padrão, [o host runner]
complementa com os dele". Locally, `make setup` runs
`flext-infra workspace publish-shell-activation`, which writes
`${XDG_CONFIG_HOME:-$HOME/.config}/flext/shell/activation.bash` and one managed
block (`export BASH_ENV=...` plus a guarded `source`) in `$HOME/.bashrc` and
`$HOME/.profile`. Every new bash, interactive or not, then has the locked `mise` and
`direnv` directories on PATH, and loads the checkout `.envrc` through direnv (hook
when interactive, `direnv export bash` otherwise). Bytes outside the blocks are
preserved, a second run changes nothing, and CI does nothing. The fragment is a
projection regenerated by each setup; it is never hand-edited.

### Make Activation, Packaged Resources, and Hatch Wheel Packaging

The `make setup` contract includes approving the `.envrc` with `direnv allow`.
Every generated `direnv` invocation, in Make and in `.envrc` publication, runs the
executable the project's locked Mise toolchain resolves (`mise which direnv`), never
a `direnv` found on the caller's `PATH`.
An activated verb in a checkout that was never provisioned (its physical
interpreter is absent, so its `.envrc` was never authorized) runs that checkout's
own `make setup` before entering `direnv`. A fresh worktree's first verb, or its
commit hook whose setup row ADR-038 decision 7 admits only for changed setup
inputs, therefore never stops on a blocked `.envrc`; a provisioned checkout skips
the step at once and CI provisions before its verbs.
Make verbs declare their activation requirement in `make.verbs`; activation is
required by default before handlers and hooks. Activated verbs with custom hooks
share the public runner after environment validation. Verbs without activation
retain their physical-interpreter prerequisite. `make check` keeps that boundary:
a missing or invalid environment stops before hooks or convergence. A local check
then converges generation, repairs and formatting through its private phase
handlers; those handlers do not declare public `gen`, `fix` or `fmt` verbs.
Repository verb groups order the sections in `make help`. A verb with a
declared CLI route uses the console script in the elected runtime and passes
each nonempty Make input as one quoted option value. Content-only scaffolds
keep the build no-op and create no package facade stems.
Convergence snapshots the root and each declared workspace member. Each
snapshot starts from that repository's `HEAD` in a temporary Git index, then
captures working tree changes. This preserves gitlinks and the real staging
areas while detecting changes inside a member whose commit stayed the same.
After generation publishes an `.envrc`, the phase authorizes it through the locked
Direnv executable for the next invocation; it does not activate the environment a
second time. CI and the commit hook verify without running convergence.

The generation CLI and its footprint inspection consume the declared physical
interpreter and verify its environment directly. A validated
`CodegenGenerateRequest` passes by reference to the single projection executor,
including guarded `.envrc` publication. It must not construct a
`CodegenConformRequest` in `APPLY` mode or use a `generation_only` flag. Planning,
publication, physical CAS and staged validation retain one shared implementation.
Only Conform owns mode, declaration migration and conformance observation.
Preserve the existing family names; this contract does not establish
implementation or runtime acceptance.
Outside approval contexts, a declared `_custom-check` replaces the complete check
handler. In CI, it must wrap `_builtin-check`; `_custom-check-full` must similarly
wrap `_builtin-check-full`. Each invocation
activates once, runs its pre hook, handler and post hook once, and a failure
prevents later effects. Initial provisioning remains the responsibility of
`make setup`. Public Make commands own the activation boundary and can be
invoked directly.
The builtin for `make check-full` enters the existing private `_activated-check`
dispatch with an explicit `CHECK_PHASE=complete` argument. This entry validates
the environment and elects the existing `pre-check`, chosen handler and
`post-check` family without repeating the public Mise or direnv activation.
The selected context's whole-verb or wrapper contract remains in force, and the
complete phase propagates through private submakes despite an original
`CHECK_PHASE=primary` argument.

<!-- Contract revision 2026-11-28.1; Marlon Costa <marlon.costa@datacosmos.com.br>. -->
The generation CLI reports repository, planned-file and written-file counts from
its returned typed publication receipt. A successful repeated invocation with
zero written files proves that receipt's generated population required no effect;
exit status alone does not prove convergence.
Planning diagnostics without an exception remain failures. Publishing admitted
sibling outputs does not turn such a plan into success, and read-only conformance
retains the same planning failure even when its generated files are current.

Direnv confines its isolated Mise configuration directories to the native
activation subprocess. The activated shell retains the host's native shim
directory behind the project's resolved tool paths, so host-owned tools remain
available without joining the project's tool catalog. Project provisioning and
Make retain their own locked configuration boundary.

Library defaults resolve through the concrete config class's import-package resource,
not its declaration file's depth or the checkout's `config/` directory. Editable and
wheel consumers use the same namespace owner; a missing declared packaged file fails
without borrowing repository or sibling defaults. Target and local overlays remain
explicit repository inputs, separate from the frozen library singleton.

The single-layer schema loader follows that same concrete-package resource contract
through stdlib resource discovery. Parent-depth guesses, worktree paths and fallback
searches are not default owners. Missing required defaults retain their native failure.
Installed-wheel acceptance must identify and exercise the actual distributed artifact;
an editable source read or a prior editable pass cannot retroactively prove wheel
resources, template identity or consumer behavior.

The packaging owner never force-includes a file at an import package's installed
location. Hatch copies forced files into editable wheels too, which installs a
stale namespace portion beside the editable source: static resolvers see it and
runtime resource lookups read the copy instead of the live tree. A package's
`config/` defaults live in `src/<pkg>/config/` and ship once through the ordinary
`only-include` selection of `src/<pkg>`; editable installs read that source
directly. Declared repository data paths ship through `sources` remapping into the
package. The producer `pyproject.toml` ships as wheel `extra-metadata`, installed
at `<dist>.dist-info/extra_metadata/pyproject.toml` in standard and editable wheels
alike. The sdist retains every original source. Configuration values remain owned
by the YAML sources, not by the manifest.

`tool.hatch.build` and `tool.uv.cache-keys` are generator-owned pyproject tables,
declared once in the pyproject ownership `conflict_sections`. Generation and the
modernizer read that same declaration and replace both tables from the packaging
declarations, so a retired or authored entry leaves on the next `make check` or
`deps modernize`.
uv rebuilds a local project only when one of its cache keys changes, and its
defaults cover `pyproject.toml`, `setup.py` and `setup.cfg` alone. A package
project therefore declares every input of its wheel as a key: those defaults,
`src/**`, each packaged data file, each packaged data directory and repository
namespace as `<path>/**`, and the declared Hatch hook. Without them a non-editable
install, such as the `upg` executor, keeps a wheel built from older sources. A
non-package project declares none.
Migration validates these inputs before publishing its declaration. A legacy
manifest explicitly selected as distribution data retains its original bytes;
retaining that resource does not make it a runtime configuration source again.
Scaffold directory preparation applies only before a project's `pyproject.toml`
exists, never to an existing repository's prospective template directories.

Rope qualification reads a receipt only after its consumption context closes,
while the source view remains open. Publication effects use the same configured
source-election exclusions as the captured membership query; explicit path reads
and original input states remain authenticated by the unchanged native observer.

Editable Hatch declarations retain explicit package directories and package remappings
from `tool.hatch.build.targets.wheel.sources`. Every installed `.pth` entry must expose
a declared package at its physical source, and every declared package must be covered.
A distribution containing the application package and an infrastructure namespace does
not lose either declaration merely because it uses `include` and `sources` instead of
`packages`.

Infra owns the full workspace operation receipt and report. CLI's native qualification
receipt and report are non-generic read projections of that original payload; they are
not base classes for domain fields. Original execution, outcome, stage and completion
remain observable when CLI reads the shared native-tool evidence.

Fixture qualification requires an explicit workspace profile. A workspace can
elect it in its [local codegen layer](local-config-overrides.md). A tool
declaration alone does not elect qualification. An elected profile
requires the locked native launcher and compiler SDK, the compiler resource from
the CLI distribution's installed RECORD, the required kernel capabilities and
successful real subprocess observations. Failure in any of these requirements
fails setup. A workspace without a fixture profile issues no fixture evidence.
The elected SDK download and static archive extractor are authenticated by
their declared digests and lock. Setup copies the exact archive into private
staging and invokes the extractor inside the authenticated launcher. The
isolated build reads the extracted sysroot and the exact libseccomp headers
and archive. A changed SDK, extractor or lock invalidates the previous
qualification and requires the profile to run setup again.
Setup validates the compiler's numeric seccomp ABI probe and records the
native machine name used by CLI to admit the qualified process. Run setup
again to replace a receipt that records the token as its architecture.
When a profile is elected, setup installs the locked packages as wheels so
the qualification reads the original resource entries rather than editable paths.
Operating-system restrictions in the native toolchain elect eligible tools before
installation. An eligible tool without a valid lock remains a setup failure.

Upgrade installs the newly resolved lock through its existing frozen provisioning
owner and verifies its runtime provenance before the next producer. Package election
resolves the current physical import path independently of loaded-module caches;
a retired wheel origin does not
prove the source tree that a new producer will execute. Native provisioning failure
stops that producer without rewriting the resolved lock or undoing published files.

Conformance captures producer identity before request prelude, planning, staging,
or journal effects. Cold package election and loaded function/class provenance must
agree. The retained native file states and physical tree manifests include provider
code, package resources, distribution metadata, editable pointer files, and project
metadata read during ownership election. Distribution names and namespace names are
separate identities; ambiguous ownership is a failure. Lexical entrypoints retain
consumed executable sources and provider metadata. Namespace-only class globals retain
storage-type identity; instruction-selected constructor, call and member edges elect
execution.
Explicit inventories and resource trees retain membership checks; unrelated files are
excluded.

Rope source-query ownership comes from the original declared source folders and
native dependency import roots, with the most specific elected owner taking
precedence. Explicit managed effects retain their original destination witnesses.
A dependency runtime nested below the checkout root has the same ownership as an
external dependency runtime; lexical containment alone does not make its module
probes project-source elections. Actual dependency payload reads still retain
immutable file receipts, including metadata, and changed consumed bytes fail
verification in either layout. Physical ancestry and symlink guards for declared
sources remain unchanged.

The project composes the native resource/module/layout interface through MRO;
its authenticated source epoch remains the public consumer boundary. Native
initialization uses the exact upstream class descriptor through the consumed
initializer protocol, including Rope's documented `ropefolder=None` contract.
The project owner fixes that folder to `None` for every opening, so Rope data
files such as the autoimport `globalnames` pickle and its `.json` twin are never
written into a repository root; a missing-imports run indexes in memory.
The physical root and injected filesystem identity are checked after initialization;
the protocol alone is not evidence of the vendor's signature or runtime behavior.

The captured cold module election is retained with the same native manifests in
phase inputs, journal transitions, and publication receipts. Revalidation uses the
same registered-provider selector and compares the complete election, not only
facade ancestors. Newly imported providers and changed physical bindings require
fresh pre-planning authentication. Distinct metadata directory identities remain
distinct even when their declared distribution names match. A Git-locked rendering
engine is checked by the typed environment provenance owner against both URL and
commit; absent PEP 610 provenance never becomes a version-only success.
Registered distribution metadata and physical provider ownership remain the producer
selection authority. Loaded declaration authentication has no separate first-party
package inventory: elected third-party providers retain the same source, descriptor,
and executed-code requirements. Namespace spelling or a `site-packages` path never
authorizes omitting a declaration or accepting an otherwise unproven factory.
Selecting writable editable members authenticates the installed PEP 610 receipt,
editable pointer inventory, and declared Git checkout association. This election
does not import member code or certify its execution. The normal environment
verification separately authenticates the loaded code; producer capture also
retains its own code and resource proof before generation.
Loaded-code checks bind physical declarations, function code, executable wrapper
links, property accessors, and MRO suppliers. They do not require operational class
variables, initialized settings singletons, or config data to equal class-body literals;
the actual consumer captures typed config and resource inputs separately.

Class cache writes require an unchanged classmethod receiver or an exact global class
receiver whose native method writes the declared field. Receiver rebinding prevents
that classification. The writer's executable code remains part of the proof, and
changes to ordinary constants remain violations. Supplier functions are identified
and ordered only after native receiver and field writes prove their relevance;
unrelated generated functions do not participate in class-state writer capture.
Declared staging-path mappings apply
to wrapper storage and nested code units as well as direct function evidence; a
filename change outside those mappings remains observable.

### Producer Authentication and Cold-Import Verification

Producer authentication starts with a passive observation of the original process.
Source preflight elects providers and pins their physical source, resource, metadata
and runtime inputs. It accepts source-backed generated functions without interpreting
their factory grammar or replaying imports, decorators, class bodies or callbacks in
that process. An authored-code mismatch proved directly from pinned source can fail
before the child import.

Provider election includes the installed runtime dependency closure of the
observer SDK and the selected producers. Active installed requirements determine
that closure. Native distribution metadata supplies import names; editable
providers retain their PEP 610 and project-declaration proof. The same physical
ownership and source checks apply to these providers before the isolated import
loads their package initializers.

Full authentication imports the elected sources in an isolated native interpreter.
The child records the physical source receipts used by that import and passively
observes the resulting code and bindings. The owner verifies the executed receipts,
compares the original and cold observations, and rechecks source and runtime inputs
before returning the authenticated reference. This proof creates no source preview
or publication journal. The child retains the real effects of its import; the
original process retains its pre-observation state.

Generated functions use that real import as their independent construction proof.
Comparison retains code, source positions, globals, builtins, annotations, defaults,
closure values, descriptors and dataclass or attrs metadata. Dynamic factory inputs
remain valid when the authenticated import produces the same native behavior and
bindings. A generated filename, advertised module name, serialized model or cached
field table alone supplies no authority.

Bootstrap pins capture resident standard-library files whose physical origin
agrees with their native loader. That file election supplies bytes for the atomic
reader bootstrap; it does not nominate a module as an executable producer.
Producer observation still requires the native module registration and the
complete independent import comparison to authenticate executable bindings.

The original reference remains an immutable expectation throughout the operation.
Its in-process birth is recorded only after full authentication. JSON round-trips,
model validation and copied references preserve a data shape; they do not establish
that birth or grant publication authority. Every effect reobserves the loaded code,
physical inputs, module election and declared tree membership. Authenticated receipts
from the operation's actual earlier publications account for its own source changes.
These barriers compare the running original epoch with its original expectation;
they do not cold-import already updated generator files as a replacement epoch.
Candidate publication still owns its staged source view, journal and real consumer
checks.

Read-only conformance authenticates its current checker before acquiring the
publication lease. That checker compares historical receipt data with current
physical states and passive native observations. Historical references and outcomes
retain their role as expectations; checking them does not establish an in-process
birth. Write admission requires the exact original outcomes from actual earlier
publications and reobserves their producer epochs and effects. Operation completion
uses those original receipts without cold-importing the updated generator again.

Source-declared descriptor aliases authenticate the receiver's physical lexical
declaration and the exact imported supplier binding. Relative imports resolve from
the declaring module's package; class attributes are read as raw descriptors through
the native MRO without invoking descriptor callbacks. The receiver alias must retain
that descriptor identity, and the actual supplier declaration and executed function
must match physical source. Replacing either side, its source, or its code fails;
membership of the supplier in the receiver's MRO does not waive alias authentication.
An alias assigned after a method declaration in the same class resolves from
that class's physical namespace before the module namespace. An assignment
before that declaration retains its source-bound module reference. A later
class-local name never changes an earlier binding. An absent binding remains a
failure; authentication never manufactures an operand from a path or a missing
name.
Native class attribute access preserves method/property identity, exposes a
staticmethod's exact function, and binds a classmethod to the exact accessed class.
Alias checks verify those source-declared forms against raw receiver storage without
calling descriptor hooks. Bound methods enter the same supplier/source/code checks;
matching functions with a different bound class are not equivalent. An alias mismatch
retains its failure and reports bounded receiver/module/attribute, source identifier,
supplier owner, and raw binding-kind metadata, never operand representations.
Class and static method wrappers retain their kind and route their underlying target
through the same class or function admission. Callable operands retain constructor
state and dictionary insertion order. CPython operator intrinsics use their exact
native reduction descriptors after supplier, importer and partial-constructor
authentication; GC references alone cannot prove hidden C scalar state. Python
callable instances require a source-authenticated effective call implementation and
native storage observation. Unsupported native state, including an unproved bound
builtin receiver, fails admission before authored callbacks run.
An unresolved factory binding reports bounded, escaped identifier, module/package
registration, receiver/declaration, physical source path, and supplier-kind context.
Diagnostics never render the operand, its material values, or a source excerpt; they
preserve the failed admission rather than authorizing an unknown factory.
Module-level source aliases may follow one unambiguous runtime declaration through
an imported name or raw provider attribute. A typing-only shadow is excluded only
when its guard is an authenticated import of native `typing.TYPE_CHECKING` (including
import aliases, module-qualified access, and native boolean negation). The runtime
flag must match its freshly read physical declaration. Unknown conditions, competing
active declarations, alias cycles, or replaced runtime/supplier bindings fail without
executing either branch, decorators, or class bodies. The selected metaclass retains
the same physical supplier/source/code authentication as an unconditional import.
Native observations preserve the class's actual bases and declared descriptors.
Inherited and explicitly declared constructors remain distinct. Full authentication
compares these identities with the isolated import while passive capture preserves
the original class body, decorator, metaclass and construction-hook effects.
Defaults, annotation operands and dataclass ancestry retain their native storage and
supplier identities. Value comparison uses native storage without invoking authored
equality, hashing, formatting or attribute access. Module hooks do not supply absent
members. Native regex receivers retain the pattern, flags and actual callable
topology in both observations.
Source bindings retain null literals inside a typed value; a null annotation or
default never becomes a successful null `FlextResult` payload or a substituted type.
Generated methods retain the native filenames and source positions produced by the
real import, including batch positions and closure bindings. Authored functions
retain exact native source positions.

Every phase binds that same captured context to its staged consumer inputs. Journal
transitions preserve it instead of rediscovering loaded origins after publication.
Derived interpreter bytecode is not a source input. Changed consumed bytes, retired
provider roots, changed import election, and membership changes in declared trees
invalidate admission. Exact journal output or staging receipts authorize candidate
membership changes. Independent file work outside a lexical producer's consumed
inputs does not invalidate its proof. Publication still authenticates each
participant's relevant inputs and effects. None of this proves an earlier process
whose source context was not captured.

Documentation targets and the executing producer can have different roots.
Programmatic preparation receives the original authenticated producer explicitly
when the target does not own the executing environment. Both single-bundle and
per-scope preparation verify the actual entrypoints and current producer before
consuming inputs; a target directory never supplies an implicit borrowed runtime.

Native callback identity follows the elected supplier's actual registrations.
Conditional attribute references record native absence as binding evidence;
the cold comparison detects later appearance instead of rejecting an untaken
platform-specific branch. Explicitly selected entrypoints must still exist.
An extension can export a callback at module level while its qualified name
describes a class. Observation checks those native namespaces by object identity;
the qualified name alone does not establish or invalidate registration.
Bound interpreter methods are checked against the registered receiver type and
its native descriptor, and their evidence retains the receiver value.
Instance storage follows effective MRO ownership. The observation distinguishes
an uninitialized native slot from a slot shadowed by a derived declaration;
neither state supplies a fabricated field value or executes the derived accessor.
Optional native reads require the standard attribute reader and no custom missing
attribute hook.
Native callable observations retain both interpreter-exposed descriptor and slot
values and their native argument referents. Neither storage form replaces the
other, so changed callable arguments remain detectable.
Native type-family selection uses identity comparisons and remains passive for
metaclasses with hashing or equality hooks.
Operand observations share one recursive encoder, parameterized by construction
mode, and retain structured JSON values until the transport boundary.
Recursive JSON strings are prohibited: re-encoding their escapes amplifies memory
with nesting depth. Compiler locations compare as a flat structure containing
the root and every nested code unit's position in `co_consts`, without JSON
conversion or repeated root checks. Full operand evidence remains required.
Code observations carry one Pydantic-validated JSON payload with the filename,
unit identity, flat locations and complete native compiler witness bytes.
CPython marshal format 2 encodes the witness without reference or string-interning
flags; Pydantic owns its base64 transport. Witnesses are compared without code
deserialization, hashes or inferred locals layouts. This compiler identity is
stricter than `CodeType.__eq__`: it also retains stack size and locals kinds.
Exact native constants are elected before relocation and encoding. NaN, mutable
constants and buffers retain explicit nonportable markers and cannot compare
equal, even to another rejected observation. Unknown constant types fail before
authored iteration, hashing or buffer conversion. Physical source receipts and
authenticated cold import remain necessary to establish the witness's birth.
Import dependency discovery uses the shared import maps; class-lineage validation
remains
with the queries that request class information. Namespace packages contribute
their physical portions to source authority without requiring an executable
initializer.

### Editor Settings, Pyrefly Analysis, and Tooling YAML Pairs

Revision 2026-12-09.2 — Marlon Costa <marlon.costa@datacosmos.com.br>, Datacosmos.

The shared Pyrefly dependency requirement is declared once in
`Infra.codegen.scaffold.project.dev`. Project generation consumes that requirement
by normalized distribution name, replacing stale constraints in the generated
development group. Each checkout's native `uv.lock` records the exact release;
only `make upg` resolves it, and `make setup` installs the frozen result. A fleet
upgrade must regenerate the consuming declarations, resolve every governed lock
through `make upg`, and qualify the installed checker on each exact revision.
A successful run of an older checker does not qualify the new release.

When the checkout owns the distributed configuration file, its project declaration
uses the derived `<stem>.project.yaml` file beside that default. The local layer
remains `<stem>.local.yaml`. This keeps project editor declarations separate from
the library defaults while preserving the same ordered configuration layers.

VS Code's `.vscode/settings.json` is a versioned projection of those declarations,
regenerated by `make check`. Editor settings, the `[tool.pyrefly]` analyzer table
and Git ignores use the same guarded file publisher. The editor surface renders
each declared destination through its own template and project overlays;
`.qlty/qlty.toml` therefore remains TOML and never receives VS Code JSON.
Consumed declarations remain inputs to the atomic file plans.
The root public Make interface
owns generation; the retired `make gen-editor` spelling is not an execution route.
Its `${workspaceFolder}` environment tokens remain
portable in workspace members, independent checkouts and linked worktrees.
The declared generation-time environment token binds the repository's own
`.venv`, anchored at `${workspaceFolder}`: the committed projection must serve
the repository cloned alone, where that environment lives inside it. An attached
workspace shares one runtime locally, but that convenience never rewrites a
member's committed editor settings (operator decision 2026-12-21).
`relative_runtime_keys` declares consumers that require a raw relative path
instead. The standalone Pyrefly extension's `pyrefly.lspPath` uses that form:
[its native resolver](https://github.com/pyrefly-org/pyrefly/blob/1.5.0/lsp/src/lsp-path.ts)
expands home-relative paths and resolves workspace-relative paths against the
first opened folder, without interpolating `${workspaceFolder}`. Tests consume the emitted
path unchanged and verify the complete executable destination. Other declared
settings and project overrides retain their existing variable binding.
An independent project selects that project's environment; a nearby
`.venv` is never ownership evidence. Setup does not rewrite or untrack editor files.
The workspace uses one analyzer program and its opened interpreter. Its generated
`[tool.pyrefly]` table lists every declared Python root in `project-includes`;
its `search-path` keeps the source import root first and the project root last,
so a module never resolves under two names. Authorized path exceptions scope
their rule levels through `sub-config` entries. Independent checkouts retain their
own equivalent analyzer configuration. Nested virtual workspaces and separate
per-project interpreters are disabled: creating an analyzer for every manifest
duplicates dependency programs and exhausts memory in a large editable workspace.
Diagnostic severity and strict checking remain owned by `[tool.pyrefly]`.

Analyzer environment ownership follows
[ADR-003, Decision 5](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/003-workspace-tooling-hub-distribution.md#5-analyzers-use-the-environment-owned-by-the-checkout-topology).
The 2026-10-28 approved correction is tracked by `flext-itpd1.13.11`: derive
the analyzer's environment binding from checkout attachment. The approved
settings are declared once in that ADR and projected by the existing
tooling/editor owners. A serialized path is not proof that imports resolved
through it. Acceptance exercises root, attached-member and independent
contexts and records the actual engine/configuration/import origin.

Editor diagnostics use `Pylance + Pyrefly`: Pylance combines Pyrefly diagnostics
with its own language features. Its separate `python.analysis.pyreflyVersion`
setting follows the [Pylance contract](https://github.com/microsoft/pylance-release#settings-and-customization):
an empty value permits environment discovery or automatic download; a version
string requests a separate download; a local executable path selects that binary.
The standalone extension's `pyrefly.lspPath` does not configure this backend.
Acceptance verifies the launched version, inferred types, definitions
and published diagnostics through the running editor; a serialized setting is
not runtime evidence. Projection tests do not establish editor activation or
Windows execution. Indexing covers all owned source files, while dependency
sources remain available for import typing without becoming workspace symbols.
The artifact catalog produces file patterns for file artifacts and recursive
patterns for directories across editor watchers and analyzer exclusions. Git's
native ignore semantics govern Explorer and search, including negations.

Native tool options and editor overrides use ordered `settings` pairs in YAML.
For example, `- [python.analysis.indexing, true]` declares an editor option;
values may contain any JSON-compatible scalar, array or object. Adding an option
does not add a Python model field. Later configuration layers replace the complete
value of an earlier pair, including arrays. `map_union_settings` explicitly merges
editor objects; `stripped_keys` explicitly removes inherited or retired settings.
Generated object keys are sorted recursively, while arrays retain their declared
order. In particular, the Pyrefly `search-path` keeps its declared order;
alphabetically sorting that array changes import resolution and is prohibited.
`Infra.tooling.settings` groups native pairs by table path, such as `ruff.format`,
`pytest.ini_options` or `coverage.run`. One elected document drives modernization,
templates and runtime consumers. The full pyproject template consumes its native
TOML serialization rather than reconstructing tool options through model fields.
Markdown rules use the same pair contract in their Markdown owner.
Native JSON values preserve whitespace and nulls during validation. Unsupported
target values, such as TOML nulls, fail at serialization. Option names must satisfy
their declared grammar without trimming invalid input.
Single-option readers validate the elected value directly. Mutable tables are
detached when handed to projection consumers, keeping the canonical document
unchanged without copying every table for each option lookup.
Serialization builds its owned TOML document directly and uses native key sorting,
preserving source tables and array order without a JSON serialization round trip.

Models retain execution budgets, topology and justified rule policy. Derived
options belong to those owners; native pairs cannot shadow protected policy keys.
Python versions come from `Infra.codegen.toolchain.python_version`, translated
to each tool's native spelling. Project layers declare only their differences.
Publication retains the original configuration snapshots, including absent local
layers, and rejects a changed source before publishing its projections.

Generation projects the declared Python requirements before upgrade resolves
dependency locks. This keeps workspace members on one declared source identity
when a Git dependency changes; installing from conflicting stale projections is
a failure. The internal `codegen init` adapter publishes the canonical Make
bootstrap when an existing project's dispatcher predates that lifecycle. It
does not add an `initialize` Make verb.

The `flext_core.lazy` loader imports its implementation from root-level source
modules, never through a generated child initializer. This keeps generation's
own loader available before child projections are repaired. Recovery uses the
same guarded `make check` generation transaction and its post-generation runtime provenance
check; it does not disable the environment guard or replace the generator.

### Mise PATH Composition and Beads Server Environment

The typed `toolchain.mise_activate_aggressive` policy projects Mise's native
`[settings] activate_aggressive` option. It keeps project tool directories ahead
of inherited host directories when evaluating the environment. Without this
option, Mise preserves directories before an inherited shim farm ahead of its
selected tools; a host shim farm placed last can therefore let a global command
shadow the project's installed version. This policy implements the existing
project-first ordering through native Mise configuration, without listing tool
paths or removing host installations. Activation still puts the physical project
virtual environment first after loading Mise's output.

Activation loads the native `mise env --shell bash` output, which puts the
installed tool directories ahead of the host's shared shims. This includes the
self-managed Mise executable: a shim named `mise` otherwise invokes the host
release instead of the project release. The project-only registry selectors
belong to that environment evaluation, not to the caller's resulting shell.
After applying the native output, activation removes those selectors and puts
the existing shared shim farm last in PATH. Project-pinned executable paths
remain first; tools declared exclusively by the host tool registry retain
their existing native shim and lock ownership. Make independently selects its
isolated project registry for its own lifecycle. This follows the host runner's
host/project PATH composition decision without copying host tool declarations.
Activation does not install tools or
write locks. The `.envrc` watches `.mise.toml` and `mise.lock` to reload after
`make upg`. Audit reports a missing pin; only `make upg` may resolve and write it.
A runtime that is not yet installed requires `make setup`, whose provisioning
happens before activation.
Setup and upgrade resolve Python with the elected Mise at the environment-sync
boundary and pass that exact path to uv. After writing the UV lock, upgrade
synchronizes the physical environment with the frozen resolution. The installed
`workspace flext-editable` step receives the same Mise directory first on its
command path for native workspace discovery. Recursive Make calls do not require
a caller-provided `SETUP_PYTHON` environment variable.
Make provisioning and the shared workspace reader restrict global and system
configuration discovery to the elected runtime's `.mise` directory; unrelated
host tool declarations never belong to project provisioning. Direnv activation
also exposes operator-owned host tools, without installing or resolving them.

Setup provisions the available frozen toolchain without writing `mise.lock`;
check owns its pin and completeness verdicts. `make upg` resolves the declared
manifest and writes its lock. Installing the recorded release belongs to setup.
Generation projects the declared Mise configuration without resolving a lock or
regenerating unrelated project files.

flext-infra generates nothing for Beads or Gas City (operator order
2026-12-17: "flext-infra nunca, nunca, pode gerar alguma coisa de gascity e
beads, isso é papel de [o host runner] somente"; confirmed 2026-12-31: ".beads
nao pode ser enforçado e gravado em projetos flext por flext em hipótese
alguma, os hooks muito menos podem travar qq coisa por ser totalmente
opcional, e ai-hub ativa eles por config dos repos que já existe"). Codegen
declares no artifact under `.beads/`, no `config/beads.yaml` identity and no
Beads policy script, carries no Gas City participation flag, and never
creates, rewrites, retires, observes or changes the mode of a `.beads`
directory; flext commands, setup and hooks never read or enforce `.beads`, and
AI Hub activates Beads at runtime from its own configuration for existing
repositories. flext-infra also pins no `bd` or `gc` tool in `.mise.toml`.
Their state is never tracked (operator order 2026-12-25): the default
`.gitignore` every project receives lists `.beads/`, `.beads-credential-key`,
`.beads.gate.lock`, `.dolt/`, `.gc/` and, in every provider skill tree, the links and the manifest
that the Gas City pack runtime writes there. A checkout
that still tracks them untracks them with `git rm --cached`. Codex and OpenCode
hook wiring does not belong in a project: it is ignored, and generation removes
the copies that carry their generator's evidence; a file without it is kept.
`.beads/` is ignored whole: it is runtime state for AI Hub, and setup does not
read it. Source scans skip
`.beads`, `.dolt` and `.gc`.

Project `.envrc` activation is storage-neutral: it does not export
`AGENTS_GAS_CITY_ROOT`, `BEADS_DIR` or `BEADS_DOLT_*`, and no verb reads or
validates Beads files or variables. It preserves operator host
shims before project tool activation. `.envrc.local` contains custom overrides;
Conform removes historical generated activation sections while preserving authored
content. Do not restore those sections, initialize an embedded database or set a
host, port or database manually. Ownership reads use the declared wrapper and the
host's native tools and discovery; a missing managed runtime leaves connectivity
unproven.

## Dependency locks

### Member Lock Composition and Upgrade Guard (ADR-030)

Installed interpreter and distribution fingerprints belong to workspace
environment provenance. Gate receipts and testmon consume that same identity;
reading a gate identity does not load the pytest execution or collection owners.
The producer declares the Markdown collection plugin as a runtime dependency
because its test runner passes that plugin's option.

flext-tests owns the pytest collection plugin (operator decision of 2026-12-31) and
declares its entry point, `flext_infra._pytest_collection`. The test runner activates that
name, including when automatic plugin loading is disabled, so a project that uses the
runner installs flext-tests, as its generated development group does. Plain pytest starts
without it. Loading the plugin leaves the
full utilities facade uncomposed, unless the session requests config receipts.

An associated project installs from the lock and physical environment of its native
UV workspace within the authenticated Git scope, while still tracking its own
`uv.lock` for standalone installs and frozen CI (see below). Its `make setup` and
`make upg` delegate full toolchain provisioning and dependency resolution to that root.
A standalone checkout owns those operations itself. Only `upg` resolves moving
Git branches; `setup` installs the
exact committed lock without changing it.

`help` and its catalog submake require no provisioned runtime; `.envrc` only observes
the runtime association. Setup owns official Mise acquisition and locked native
tool provisioning in the authenticated bootstrap scope. Provisioned native UV
then elects the runtime owner before normal delegation. Upgrade requires those
tools and never installs its workspace reader. CI retains native workspace
election rather than selecting standalone execution from a hosted-provider flag.

The approved native flow uses one root uv workspace in local execution and root
CI; lock ownership follows ADR-030 (below). CI checks out declared submodules
and installs noneditably; it does not select a checkout-free standalone
resolver. Independent repositories keep their own native contracts. Retire synthetic
`make.uv_resolution` views and their hosted-selection consumers rather than
maintaining both routes. Native uv owns
workspace election; the existing installed detector exposes the resulting typed
context without duplicating uv's resolver. Each runtime root owns its physical
`.venv`; no second installer or post-install editable overlay is introduced.

The project's authored dependency categories retain their identity. Native
resolution consumes those declarations without promoting dev or examples
requirements to runtime dependencies. Sources, overrides and Make routing come
from the generator and are never repaired in their projections.
In particular, Infra consumes Tests through its development requirements; Core
consumes Infra and Tests through development and example requirements. These
reciprocal development requirements remain resolver inputs and do not create
runtime dependency cycles. Tests' runtime use of Infra keeps its declared
category.

Fleet execution consumes the canonical runtime dependency waves, with names
ordered within each wave. It invokes each selected member's public Makefile
serially from the workspace root and stops at the first failure. Development
and example dependencies remain resolver inputs rather than runtime ordering
edges. Required member metadata and Makefiles are checked before any member
executes; reports distinguish the declared scope from attempted commands.

Configuration declares `latest`. `make upg` is the only verb that resolves newer
releases and writes the committed `uv.lock` and `mise.lock`. `make setup` installs
from committed locks; `make check` neither installs nor upgrades tools.
Conformance and member propagation preserve existing locks. Release version
stamping uses `make upg UPG_RELEASE_LOCK=1` to refresh only the existing root UV
lock without dependency upgrades. The release regenerates its manifest using
the freshly installed version and refuses other lockfile or gitlink changes.
CI refuses `make upg`; the generated Makefile admits only this mode, and only in
the `version` job of the repository's own Release workflow.
External consumer propagation runs only
the consumer's own `make check`; dependency resolution requires a separate,
explicit `make upg` at the selected workspace or standalone owner.
Git dependencies follow their declared integration branches, and `APPLY` stays removed.

The toolchain elects the native `github:direnv/direnv` backend for Direnv's
official release assets. This keeps platform selection with Mise and the
publisher rather than an intermediate Aqua descriptor that omits the Windows
executable suffix. The `latest` selector, release cooldown and platform matrix
remain declared by the same toolchain owner. Qualify changes through native
generation, `make upg` and the locked-install checks.

One `make upg` resolves the declared native project/workspace and tool manifests.
It has no package selector: except for the release relock described above, every
run upgrades all pins that the manifests allow, in the uv and Mise locks.
Attached members delegate resolution to their elected workspace; standalone
repositories own their own locks. Lock ownership is
[ADR-030](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/030-member-locks-composition-upg-guard.md)
(tracker memory `operator-ruling-2026-10-25-member-locks-uv-mise-upg-guard`), which
supersedes the earlier same-day "only the root lock" decision: member `uv.lock` and
`mise.lock` are kept and formed by each member's own declarations, the workspace
lock is their composition, only `make upg` writes locks, and exact SHAs pin the
dependency hierarchy. Workspace `make upg` still processes every member in one pass
(operator ruling 2026-10-25): members in `.gitmodules` order,
then the root (uv documents that `--upgrade` implies `--refresh`). No clean-tree,
branch, gitlink or editable-HEAD-versus-lock preflight blocks native development,
generation, installation or upgrade. The native `uv_lock_resolution` macro in
`src/flext_infra/templates/project/base/tool_bootstrap_recipe.j2` resolves each
governed member with a `pyproject.toml`, then the root. CI installs
frozen locks and never relocks (tracker memory
`operator-ruling-2026-10-24-ci-frozen-homologated-locks`); in the ADR-030 target,
root CI installs the composed root lock, member CI the member's own committed lock,
and a member checked out without its workspace installs from its own lock.
[ADR-038 §6 and §9](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/038-reproducible-setup-runtime.md)
require member CI to check out the member alone: generated workflows use only the
repository's declarations and never select a containing workspace from the generation
checkout. Attached and standalone generation produce the same workflow bytes. Pins of
internal Git requirements follow the
line each member's `pyproject.toml` declares: the manifest keeps the Git URL and
the lock pins its exact SHA (tracker memory
`operator-ruling-2026-10-24-lock-sha-pyproject-url-waves`). An
internal dependency may require the locking member back by its own Git URL, which
native uv cannot reconcile with the local project. The pyproject generator derives
one internal override per declared internal Git URL requirement of the member
(runtime, optional or development) at exactly that URL, and emits one scoped
`[tool.uv] exclude-dependencies` entry per internal override, removing only that
distribution's requirement on the member. A repository declares an internal override
in `toolchain.uv_override_dependencies` only when the distribution is not its own
requirement and reaches it transitively. An entry does nothing where the distribution
does not require the member; the workspace root, which lowers members through native
workspace sources, derives none.
Each owner supplies its declared paths and
source identities. An editable supplier supplies sources, never its physical
environment. Upgrade does not generate manifests or Makefiles, install tools,
synchronize an environment or invoke another lifecycle operation.

When declarations change, explicitly generate their projections, resolve their
locks and install the frozen resolution through their respective verbs. A missing
generation input fails its prerequisite instead of triggering corrective generation
inside upgrade. The declared lock platforms and release cooldown remain owned by
the typed toolchain. The cooldown binds every resolver (operator decision
2026-11-13): `codegen.toolchain.dependency_cooldown_days` renders the Mise
`minimum_release_age`, the generated Renovate `minimumReleaseAge` and the relative `[tool.uv]`
`exclude-newer` span that pyproject conformance projects into each project, so a
plain `uv lock` honours it and `uv.lock` records the span rather than a date.
uv applies the span to registry distributions only; FLEXT members and `-dc` forks
resolve through git, URL or path sources at their pinned revisions. Registry
packages that must resolve inside the window for a CVE or critical fix are declared
once in `dependency_cooldown_exceptions` (package to advisory or reason), extended
by a repository's own `config/codegen.yaml` overlay, and rendered as
`exclude-newer-package` exemptions and Renovate package rules that set
`minimumReleaseAge` to null for the exempt packages. Consumer
convergence and runtime acceptance are tracked separately by each consumer; this
contract is not a publication receipt.

### Development Groups, Typing Policy, and Git Requirement Lines

`codegen.scaffold.project.retired_dev` declares development distributions that
must no longer reach managed `dev` or `codegen` groups. Conformance filters them
from existing groups and member contributions;
declaring the same distribution as a required development floor fails. Retire
obsolete typing stubs here when their runtime SDK supplies inline typing, then
regenerate, run `make upg` to resolve locks, and run setup to install that resolution.
Member contributions include the requirements parsed from captured declarations;
the composed development group uses the same retirement filter.
Do not uninstall packages manually or weaken the type checker.

Third-party typing comes from the library itself (inline annotations or
`py.typed`) or from a published `types-*`/`*-stubs` distribution declared as a
dependency. No local stub package is generated. Pyrefly analyzes the untyped
library source, and each used surface stays typed through `p` protocols at one
boundary module per library.

PEP 621 optional extras and PEP 735 dependency groups retain their separate
categories, including when both declare a name such as `dev` or `codegen`.
Conformance preserves each extra's requirement strings, bounds, markers and
origins; a matching group name does not authorize moving or deleting the extra.
Authored name-based requirements likewise retain their registry constraints,
extras and markers: the transformer does not infer a Git source from a name
prefix. Generated internal floors use their declared provider provenance;
explicit member Git references retain the existing URL validation. Preserving a
requirement during conformance does not prove its resolution or installation.

A requirement declared in `codegen.scaffold.project.dev` owns its distribution by
name: a project requirement with the same name, extras, marker and origin but
another version constraint, such as a typing-stub floor raised by Dependabot in a
generated `pyproject.toml`, is replaced by the declared one, so each distribution
appears once. The declared floor advances in `codegen.yaml`, never in a projection.

Member contributions carry per-occurrence provenance in both managed development
groups. CUSTOM entries retain their full constraints and origins; removing a
member removes only its generated contributions. The public conform and overlay
paths use canonical resolver-key ordering and preserve these ownership comments
so repeated generation reaches a byte-identical fixed point.

Dependency conformance preserves each explicit Git requirement's URL and ref,
including a declared commit, as required by `AGENTS.md`. A detected provider branch
does not replace that declaration. Only `make upg` advances resolved lock provenance;
`make check` does not choose another revision or write the lock.

Integration-line detection is a separate concern: a commit ref supplies no branch
selector. When the declarations carry no infrastructure line, the existing manifest
or hand-written `project.flext_source` must provide it. That scaffold source declares
a line and rejects a commit. These rules belong to `_pyproject/requirements.py` and
`repository.py`, respectively; preserving a dependency ref does not establish an
integration line, resolve it or prove its runtime. Fix the owning declaration and
regenerate through `make check`; manual installs do not replace the cycle.

A workspace root preserves declared Git requirements and binds its declared package
members as editable paths in `[tool.uv.sources]`, with matching overrides. It
excludes those members from the native workspace so each member retains its own
lock under ADR-030. A declared member's legacy `workspace = true` source migrates
to that binding. Conflicting authored sources for a declared member fail explicitly.

Native source conformance preserves entries outside those declared members. A
package name, `workspace = true` or `editable = true` does not establish generated
ownership or authorize deletion. Unknown declarations remain inputs to native UV;
the resolver owns any resulting source failure. Publishable members retain their
package requirements for independent checkouts, which own their native project
declarations, lock and physical environment.

Development groups, included groups, extras and markers retain their declared
categories. Workspace membership does not promote packages or reciprocal development
requirements into the root's runtime dependencies. Native UV consumes these inputs
directly; generation creates no synthetic non-package identity or
local/standalone/editable resolution view.

Generation publishes the native declarations transactionally; upgrade alone resolves
their lock, and setup installs the frozen resolution into the runtime owner's
physical `.venv`. Root CI obtains the declared members and installs that same
workspace and lock noneditably. An independent checkout resolves its own declared
sources without discovering neighboring repositories or borrowing their environment.
When composition changes, regenerate its declaring owner, upgrade its lock and
install that resolution through the separate lifecycle operations.

Dependency-backed test fixtures elect source owners from the same native resolution
context. Declared workspace members supply their authenticated source trees;
independent checkouts use the exact Git sources and commits recorded in the owning
`uv.lock`. The hermetic Git fixture owner materializes those sources only from
objects already provisioned by setup, retaining distribution identity and refusing
missing or ambiguous ownership. Shared fixture tooling passes the resulting source
projects to its existing real wheel builder and installer. This dependency-backed
path does not borrow the invoking environment or substitute an editable install.

Resolver-wide source election is explicit policy in
`Infra.codegen.toolchain.uv_override_dependencies`, not inferred from an installed
SDK or a direct requirement. The strict library, project and local config layers
append their declarations in that order. Rendering elects the last global override
for each normalized distribution and marker, preserving other marker variants and
native scoped tables. A supplier cannot replace the resolution root's global policy
for a distribution through an environment selector. The same elected policy reaches
the selected native project metadata; the workspace root owns workspace-wide UV
policy, while independent checkouts retain their own native project policy.
Unconfigured conflicting direct and transitive sources remain native UV failures.

Dependency-family provenance validates sources per normalized distribution and
marker, separately from the shared provider identity. Different distributions may
declare different explicit Git refs. Documentation governance resolves its ref from
the exact declared Infra distribution, never Core, requirement order, an installed
package or the consumer's local branch. Conflicting sources for one distribution
and marker, competing family providers, and ambiguous Infra marker variants fail
loudly. Captured documentation inputs and governance-provider authentication remain
required before publication.

Runtime requirements are calculated from the target's import use through the native
dependency analysis. Generation consumes the target's authenticated PEP 621
projection; neither a project-name catalog nor an upstream dependency profile may
inject runtime requirements. The typed `required_flext_dev` policy adds the shared
development suppliers only to `internal_flext` targets and excludes their own
distribution. Dependency-floor updates rewrite only the selected target's PEP 621
requirements and dependency groups, retaining markers, extras, direct sources and
comments. They never write the installed generator's configuration or another
checkout's declarations.

### Deptry Detection, Dependency Repair, and Cold Initialization

Deptry checking and dependency detection consume one capture owner. It records the
exact settings, native process outcome, fresh report and one physical production
tree per scanned root. Every directory the settings' wheel target ships, through
its `only-include` entries and `sources` prefixes, contributes one root: a source
remapped to its own trailing name (`"src/<pkg>" = "<pkg>"`) roots at `src`, and a
namespace or relocated data directory roots at itself. A target declaring neither
keeps `src`. A changed tree, reused report, missing tool or contradictory exit
status fails.
The import extractor's own coverage receipt must report a positive, unambiguous
executed file count over all roots. Empty source trees and exclusions that prevent
all execution therefore remain failures even when the native findings array is
empty.
The dependency repair changes requirement lists, which are resolution metadata,
so only `make upg` runs it (`check run --gate-set upg`, over the freshly installed
environment, before the non-upgrading relock of the same pass). The `make check`
fix phase never selects it, and every check phase first runs the read-only
`workspace verify-lock`, which names `make upg` when the lock is stale (FLEXT
ADR-030 amendment 2026-12-12).
Repairs receive the elected interpreter's import suppliers and its native lock
through typed injection. Missing or ambiguous suppliers remain native findings;
installed package names never establish applicability. Metadata election uses the
distribution's native installation location; vendored `.dist-info` payloads do not
compete with its own metadata identity. The existing requirement strings retain
their markers, extras and sources when promoted from development.
The target's active `Infra.codegen.repository.project.runtime_dependency_overlay`
also retains its explicitly declared runtime requirements, including libraries
loaded through dynamic imports. The collector reads that policy through the
repository declaration owner and evaluates its markers in the elected consumer
interpreter. These canonical requirement identities remain separate from console
script and pytest plugin evidence. Check and repair use the same retention plan;
only unused-dependency findings are explained by that declared usage. The captured
YAML source states accompany the repair inputs, so changed policy rejects
publication instead of authorizing a stale write.
The target's explicit contract also identifies development-only suppliers. Their
metadata remains in the index and their native findings stay visible; an illegal
production import requires a consumer rewire instead of a runtime declaration.

Deptry's generated optional-group setting uses `optional_dependencies_dev_groups`;
the deprecated key is removed by the declaration phase in the same projection.
The fixer holds the repository mutation lease, captures native repair inputs once,
revalidates every metadata, source, lock and report input, and publishes only
`project.dependencies` through the guarded TOML owner. Its receipt retains the
pre-repair diagnostic and whether publication changed the declaration. Completion
describes that repair operation, not a subsequent dependency scan or project
acceptance; independent verification runs only through an explicit check.
Unresolved plans and publication failures retain their original failure. A repair
request with a read-only context fails before scanning or writing; it never
dispatches a different operation.
The native `codegen init` adapter acts on its explicitly selected target only.
An existing project uses the bounded Makefile recovery surface and its declared
artifact dependencies. The shared detector derives governance kind from native
dependency declarations, native source imports and managed workspace composition;
configuration never
declares kind (tracker `operator-order-2026-11-02-kind-detected`).
The native `refactor mod-text --rule-ids retire-repository-kind-declaration --apply`
retires the obsolete YAML key through the existing authenticated text publisher.
Write containment uses native project facts without loading the policy being
rewritten; policy consumers retain their strict full-configuration boundary.
Text rules can select physical YAML sources by explicit include glob, using the
same inventory boundary as shell sources; unrelated YAML keys remain untouched.
Projects without FLEXT consumption retain ordinary internal governance. A distinct
native Git upstream identifies an external fork; its upstream architecture remains
outside FLEXT rewrites. The detector reuses the injected source view or a native
Rope project and its import inventory, without a second parser or stored kind cache.
A target without project metadata must instead pass the workspace detector's
positive new-tree admission using its own complete project and integration
and dependency-provenance declarations and prepared Git checkout. That case uses
the same complete generation planner and publisher as `make check`, with bound
collaborators from the adapter's actual tool runtime. No Beads identity or
dependency provenance is synthesized. A declared new workspace member should
normally be materialized by the workspace's `make check`.
For a standalone target without a Makefile, a preinstalled generation tool
runtime invokes `codegen init`; then the destination runs `make upg`,
`make setup` and `make check`. Native Mise, Python and UV are prerequisites of
the generation tool runtime. Only setup creates the destination's product
environment; initialization and generation neither install nor resolve locks.
Setup and check verify the environment's installed PEP 610 and RECORD-owned editable
paths against that same topology; a frozen Git artifact is not a live local source.

Operational Make prerequisites also verify that provenance before dispatch. An
executable interpreter alone does not establish a valid development runtime.
Submodule provisioning reads the selected checkout's actual `.gitmodules` in both
workspace and standalone modes. A generated member projection cannot omit a newly
declared checkout. An absent management flag inherits participation; explicit values
are parsed by Git's native boolean GET operation. A malformed value fails before
provisioning and preserves Git's diagnostic; it never becomes an exclusion.
Setup initializes every uninitialized governed gitlink and moves each clean governed
member that `git submodule status` reports at another commit (`+`) to its recorded
gitlink, so a new worktree or a merged integration tip needs no manual
`git submodule update`. A member with tracked or untracked changes, or with a
detached HEAD that no ref contains, fails setup loudly and stays untouched; a
member on a branch keeps that branch and its commits.
Run runtime actions through the root Make dispatcher. Its recipes use the
setup-owned interpreter without selecting a member's lock for synchronization. Only
setup provisions dependencies. A stale Git binding requires canonical
generation and `make upg`, then setup; never a manual installer or source override.

## Runtime environment

Code in a checkout runs in the environment of its `RUNTIME_ROOT`. The generated Makefile
exports `RUNTIME_ROOT`, and flext-infra reads it as a typed declaration: the
`fresh-import` validation runs its probes with the platform-specific
Python interpreter in the derived `RUNTIME_VENV`, never
with the interpreter hosting the tool. Without a declaration, the owner derives the
checkout's Git root; a declaration without an interpreter fails.

Each probe grades only the code under test. Its prelude imports the standard
library and no FLEXT package; every probed package (or entry point) is imported
first, and its import-weight budget (`fresh_import_max_modules`) and ADR-018
no-pre-discovery snapshot (no declared export bound before its first access) are
taken at that point, before the third-party validators load. The same budget holds
for the first access to each facade letter and for each entry module, each in its own
process. The budget counts the modules of each FLEXT library on its own; the standard
library and external libraries do not count. An excess is a warning, by operator
decision of 2026-12-25, and will fail the gate once the facades fit. A surface that the
operator allowed above the limit has a row in `fresh_import_budget_exceptions`, with
that decision quoted. A letter must be the class its facade module binds to that name.
Opening it loads the direct parts it inherits; a package below them that loads too is
reported. `u` never loads Pydantic, and only `flext_tests` and a pytest plugin load
pytest. By the same decision, four refusals only warn until the codemod converts the
library chain: Pydantic in `u`, pytest in `u` and `s`, pytest in an entry module, and a
`d` that names the class of a part. Each one fails again when its row leaves the
pending constants. Only then do the check owners load — their
`from flext_core import c, p, r, t, u` resolves Core's letters, which binds names on
`flext_core` — followed by the origin gate and the export resolution. A package whose
own import binds a declared export still fails; the check's own Core import never
counts against `flext_core`.

Fresh-import admission reports each declared probe's start and outcome without
changing probe coverage, isolation, ordering or timeout. When native profiling is
enabled, each probe executes its unchanged source through the existing parent-free
child transport and shared clock. The configured command profile path supplies
separate probe destinations; immutable captures and original exceptions follow
the clock's existing publication contract. Profiling does not replace an import
failure with success or enlarge the generation deadline.
`FLEXT_INFRA_PROFILE_CHILDREN=1` selects child-consumer captures independently of
parent profiling, retaining the invoking verb's configured profile destination.
It does not instrument preview planning or materialization. Their stage diagnostics
identify whether a cold consumer actually launched; only launched probes produce
child captures through the same clock and immutable capture publisher.

The environment belongs to the `RUNTIME_ROOT`. A member attached as a submodule uses
its containing Git superproject's environment. A standalone checkout or linked Git
worktree owns its physical `<RUNTIME_ROOT>/.venv`; it never resolves an environment
from the primary checkout or Git common directory. The generated Makefile, generated
`.envrc`, and `runtime_environment_dir` derive the same path. Neither a caller
variable nor a checkout-local symlink may redirect the environment.

Git and Mise discovery share that boundary: the generated Makefile and `.envrc` set
`GIT_CEILING_DIRECTORIES` and `MISE_CEILING_PATHS` to the parent of `RUNTIME_ROOT`.
An attached member's verbs read workspace paths through the workspace runtime (for
example the staged preview of `make check` loads the workspace layouts), so the ceiling
must not stop Git below the superproject; discovery from inside the member still ends
at the member's own `.git`. A standalone checkout or linked worktree is its own
`RUNTIME_ROOT`, so its ceiling stays at its own parent. The contract relies on
`RUNTIME_ROOT` being a Git toplevel, which the generated runtime-root reader
guarantees by resolving it with `git rev-parse --show-toplevel` (bead `flext-ce0q5`).

An attached member remains governed by the superproject environment even when the
superproject does not declare it as a native uv workspace member. Its own committed
lock is then not the validation owner: a consumer gate that depends on a newer FLEXT
owner revision observes it only after the workspace lock moves through `make upg` at
the superproject. Conversely, a linked Git worktree owns its own
`<RUNTIME_ROOT>/.venv` exactly like a standalone checkout; analyzer bindings follow
that ownership and never resolve the primary checkout or the Git common directory.
The generator derives `venvPath` from the topology: `"."` for an environment owner
and the derived relative path for an attached member. A generated `venvPath` that
resolves through the primary checkout is a defect, never an accepted fallback
(tracked by `flext-itpd1.13.11` and `flext-do3lv.8`). Test fixtures that provision
a scaffolded repository elect their FLEXT dependency sources from the same runtime
owner: a linked member worktree installs its locked dependencies, never the
sibling members of its primary checkout's superproject, whose revisions and
configuration belong to that rig rather than to the code under test.

Editable imports and packaged configuration share one delivery path: both resolve
from the editable source tree, so a configuration edit is live without `make setup`.
Only a declared build hook adds generated native UV cache keys, retaining UV's
ordinary project inputs plus the hook module, because the hook alone changes the
built editable artifact.

Authenticated source previews keep their staged source root separate from this runtime
owner. Candidate validation uses the same typed `RUNTIME_ROOT` selection as
fresh-import;
an explicitly declared root is not re-elected through Git attachment. Managed base
interpreter symlinks inside a physical environment are valid, but the candidate process
must retain that environment's `sys.prefix`. A symlinked environment or an interpreter
borrowed from another checkout fails before candidate checks or publication.

Candidate admission reports documentation preparation, source normalization and
preview entry separately before launching its fresh-import probes. Their diagnostics
identify an unfinished boundary without classifying it as successful admission.
Child-only profiling instruments the cold consumers, leaving source-preview
planning unprofiled so profiler overhead cannot consume the children's unchanged
command budget before they launch. Whole-operation profiling remains owned by the
invoking command's existing profiler.
Governed repository planning selects the existing scaffold or existing-repository
planner once, then passes the same typed target, workspace, configuration and
surface contract through that owner's common call boundary.
Metadata-only scaffold planning obeys that contract's disabled custom source
phase. Complete generation owns family stems, facade composition and analyzer
settings derived from the resulting source cohort. When an existing repository
lacks family files, the scaffold supplies their template and stem seeds. The
existing-repository planner composes those seeds with authored sources in one pass.
Focal facade generation retains its original workspace snapshot through candidate
admission and publication. Normalized plans carry those original source witnesses,
and staging reuses the same captured states and parsed import facts. Closing that
snapshot after planning would force a second read and parse during admission.
Duplicate input references are coalesced only when their captured states agree;
publication still verifies the original witnesses through the existing writer.
The publication adapter passes destination states and read-only input states
separately to CLI's native verifier under the same publication lock. Read-only
inputs permit a leaf inode replacement only when bytes, mode, absence and every
other physical witness agree; destinations retain complete identity. A source
that also names a destination retains that stricter destination contract.
An admitted cohort is indivisible: cohort selection precedes admission, and its
normalized plans reach check or publication together. Shared invocation witnesses
are therefore carried once by its first normalized plan, after that plan's own
inputs; every other plan keeps all its original inputs. Check and the existing
publisher flatten the complete cohort before filtering pending writes, with final
verification under the same publication lock. Reordering the complete cohort or
keeping a no-op first plan must never drop its read set.
Regression coverage exercises public native file verification and publication
with real original observations: successful complete publication, reordered plans,
no-op carriers, drift and conflicting observations. Storage counts or private
executor methods do not establish that behavioral contract; the original public
generation command validates admission integration.
Reusable real-file cohort construction belongs to the existing pytest fixture
owner; the public-behavior tests receive those validated declarations directly.
Candidate bootstrap tests provision the source and target repositories in fixture
setup. Their timed calls exercise recovery, publication, and replay on those repos.
Git worktree-retirement fixtures also construct and initialize their real repositories,
submodules and linked lanes before the timed call. The calls create dirty state or
private history, execute retirement, and assert refusal and preservation or successful
cleanup. Fixture preparation keeps the ordinary timeout, case selection and native
Git error propagation unchanged.
Each target and each post-publication proof receives a fresh conform planner
for its elected checkout. The campaign combines their plans before publication;
prior target identities and pre-publication witnesses stay in their own plan.
The verification pass compares the same normalized Python bytes the publisher
would write, preserving the plan's destination and tracking witnesses.
Repository-wide and initializer generation retain those same passive read states
and import edges in their invocation state before closing each native snapshot.
Candidate staging consumes the original objects after closure; it does not keep
native projects alive, reopen their sources, or elect a smaller validation scope.
Staging elects changed-source roots before traversing their import closure. Each
phase shares the same original read set, preserving first witnesses and ownership
failures without recapturing sources to authorize the candidate.

The conflict-marker gate consumes `GateContext.candidate_files` when an authenticated
candidate explicitly supplies that inventory. A staged source tree does not contain a
Git index. An absent candidate inventory selects the tracked and unpublished Git
inventory, regardless of which physical runtime owns the check; an explicitly empty
candidate remains invalid. Both routes use the same marker scanner.

### Heavy-gate admission (ADR-032)

`workspace check`, `workspace tests` without an explicit selection,
`workspace tests-full`, `codegen generate` and `refactor mod` admit themselves into one
per-host FIFO queue before any work
([ADR-032](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/032-host-wide-heavy-gate-admission.md)).
`make tests TESTS=<selection>` starts at once: it takes no ticket, never waits for a
hot host and keeps the native test deadlines (`u.Infra.gate_admitted_tests`).
`u.Infra.gate_admitted` owns the queue; the routes
enter it in their own process, and the generated Make recipes carry no `timeout`
prefix for these verbs.

- The queue lives in `$XDG_STATE_HOME/flext/gate-admission/v<schema>/` (default
  `~/.local/state/flext/gate-admission/v<schema>/`, `<schema>` being
  `c.Infra.GATE_ADMISSION_SCHEMA_VERSION`). Each ticket schema owns its directory and
  a writer never creates or reads a file in another schema's directory, so
  flext-infra versions that disagree on the ticket format never share a queue; the
  legacy unversioned directory is retired once the fleet pin has advanced. Tests
  isolate the queue with `XDG_STATE_HOME` in a temporary directory. It is shared
  by every checkout and lane of the user on that host. Each `<sequence>.json`
  ticket names its gate, pid and repository.
- `Infra.execution_budget` in `config/infra.yaml` (operator order 2026-12-10) declares
  what one agent-run command may use: `memory_gib`, `max_parallel` (the ceiling of
  every worker pool and xdist worker count), `cpu_pressure_ceiling` (40) and
  `io_pressure_ceiling` (30), the percentages of the last ten seconds in which some
  task waited for a CPU or for disk (the kernel's `some avg10`), and
  `kernel_pressure_root` (the absolute directory of the kernel's `cpu` and `io`
  pressure files; it has one declaration, validated as absolute, and no model
  default). A kernel without those files fails loud: an unreadable measure is never
  taken for an idle host.
  `Infra.gate_admission` declares the batch `capacity`, the `interactive` class
  (its own `capacity`), the heartbeat ceiling and the
  budgets of generation, modification and `converge` (the extra budget a converging
  local check adds for its gen, fix and fmt phases; operator order 2026-12-05).
  Check arms the largest declared budget of the gates it runs; tests keep the
  deadline of the pytest runner.
- When CPU or disk pressure exceeds its ceiling, the queue
  can admit one eligible batch waiter if no batch run is admitted and the host
  publishes a current normal pressure reading. A commit-hook run does not hold it.
  FIFO order, class capacity and workspace conflicts still apply.
  A missing, expired or future reading cannot authorize progress over a
  ceiling. High or critical pressure holds batch work, with one exception: the first
  batch waiter, once it waited `overdue_seconds`, starts between two commits above
  either ceiling and under high pressure, never under critical pressure, nor above a
  ceiling without a current reading. While a commit runs, it reserves the next gap
  for itself, in every other `overdue_seconds` period.
  The snapshot path resolves from `make.admission.pressure_file` under
  `$XDG_STATE_HOME`; `FLEXT_GATE_ADMISSION_PRESSURE_FILE` only overrides it, and the
  Makefile exports it only when the file exists. An expired or missing snapshot never
  makes the host hot: it logs one WARNING per snapshot (path and mtime, recorded in
  the `pressure-warned` marker of the queue directory), without an exception
  traceback. A CI runner (`CI=Y` or `GITHUB_ACTIONS=true`) has no host-budget
  owner: without an explicit `FLEXT_GATE_ADMISSION_PRESSURE_FILE` the snapshot is
  not consulted there and its absence logs nothing (FLEXT ADR-032 amendment
  2026-12-12); the CPU and disk ceilings still apply. A snapshot that exists but is
  corrupt or half-written fails loud (`ValueError` naming its path). A queued waiter
  is never timed out by waiting (operator order 2026-12-18): it obeys FIFO, its class
  and the workspace conflicts until it is admitted, and the route's own budget bounds
  the admitted execution from admission on. One lane holds at most one live ticket,
  whatever its gate: a second enqueue for the same checkout is refused at once,
  naming the live ticket. Every limit (`capacity`, `cpu_pressure_ceiling`,
  `io_pressure_ceiling`, the budget) is declared in config, has no model default and
  is overridden through the standard config layers. A waiter polls every
  `poll_seconds` and doubles that interval up to `poll_seconds_max` while the queue
  state does not change; any change resets it. Every verb holds one ticket
  for its whole run: `make check` converges generation, repair and formatting inside
  the admitted check route, so the child `make` inherits the ticket. No recipe is ever
  wrapped in a transient service or scope launcher. Doing it is a grave offense
  under the operator order of 2026-12-08. There is no cgroup scope,
  `MemoryMax` or `CPUQuota`. The Make admission prelude exports
  `PYTHON_CPU_COUNT` with the verb's declared CPUs, and `u.Infra.process_cpus`
  reads it.
- `u.Infra.pool_width`, `u.Infra.bounded_pool` and `u.Infra.worker_share` are the only
  owners of worker pools and CPU counts (rule `ban-unbounded-pool`, which covers
  `src/`, `tests/` and `scripts/`). A width declared elsewhere is only a request: the
  pool width is the request bounded by `max_parallel`, by the process CPUs and by
  `memory_gib` over the per-worker memory. The remaining width is explicit: a pool
  built by `bounded_pool` reports the `share` each worker may still spend, and a
  worker that builds an inner pool passes it as `remaining`, so the workers times
  their inner pools stay within `min(max_parallel, process CPUs)`.
- Two admission classes share the queue, each with its own capacity and its own
  FIFO ([ADR-032 amendment 2026-12-11][adr-032-interactive], item 3).
  `interactive` is the commit hook's own traffic: the generated
  `.pre-commit-config.yaml` passes the declared `make.admission.hook_admission`
  Make variable (`FLEXT_GATE_ADMISSION_CLASS=interactive`) on its commit rows, and
  under it the commit-stage check (`check`: primary, commit-stage gates, no
  convergence) admits as `check-commit` and the incremental tests as
  `tests-commit` (`c.Infra.GATE_ADMISSION_INTERACTIVE_FORMS`). Every other route is
  `batch`. An interactive waiter counts only interactive holders and waiters, so
  batch convergence, full forms and mod never hold a commit; a batch waiter never
  takes an interactive slot, and a batch gate run under the marker fails loud.
  Workspace conflicts still read every holder.
  Projected commit hooks are exempt from the CPU, disk and pressure-snapshot
  waits. Their FIFO, capacity and workspace conflict checks still apply.
- A second commit borrows the batch slot (operator decision 2027-01-02) while no
  batch gate runs or waits, the CPU and disk are below their ceilings, and the host
  publishes a current normal pressure reading, which carries the memory limit. A
  missing, expired or future reading borrows nothing. A queued batch gate ends the
  borrowing and starts when one of the two commits ends; the tests of a commit that
  kept its turn still enter, if the reading is normal. Otherwise, of two commits that
  kept their turns, the older one runs its tests and the newer one waits. An owner that predates this
  rule neither borrows nor counts a borrowed slot.
- One commit takes one turn. Its check and its tests are two processes of one hook
  runner, so a passed check reserves the interactive slot for that runner, and the
  tests enter ahead of the FIFO. A reservation (a `.turn` file in the queue
  directory) ends when it is used, when its process ends, or after `turn_seconds`.
  An owner that predates turns ignores the file: it can enter first, the tests then
  wait for it, and the capacity still holds.
- The classes never raise the host total. Each admitted run is a Make verb whose
  pools and xdist workers are bounded by the CPUs the admission prelude exports
  (`make.admission.max_processes`, or a verb override), and the configuration load
  refuses `(capacity + interactive.capacity) × widest run` above
  `execution_budget.max_parallel`. The declared values give `(1 + 1) × 2 = 4 ≤ 4`.
  The interactive class is a queue, never a bypass: its routes keep their strict
  budgets (the check's gate budget armed at admission, and the tests' native
  2 s ordinary-test and 240 s suite deadlines from `tooling.yaml`).
- A converging local check is admitted as a mutating batch gate
  (`check-converge`, `check-full-converge`); with one batch run per host, two of
  them serialize.
- A waiter prints its position and the current holders on stderr each time they
  change, and is admitted only when a slot is free and no live ticket is ahead of it.
- The budget is armed after admission through the flext-cli process deadline
  (`u.Cli.process_deadline_scope`), so time in the queue never counts. At
  `budget_seconds - grace_seconds` the kernel one-shot timer fires, the process
  supervisor stops the owned children, and the route exits 124. A test route arms
  the sum of its per-project suite clocks plus the termination reserve; an
  unselected `make tests-full` owns no suite clock and arms no route budget.
- A gate started inside an admitted gate inherits `FLEXT_GATE_ADMISSION_TICKET` while
  the ticket's owner covers it (is the process or a real ancestor), and then neither
  queues nor arms a second budget. A detached or background process is no longer
  covered: it enqueues normally and obeys the queue (ADR-032 amendment 2026-12-18).
  The wait itself has no deadline (operator order 2026-12-18), so a background verb
  waits in the queue instead of dying on it.
- A dead holder frees its slot when the next waiter looks at the queue: no process
  holds its liveness lock. A live holder is not reclaimed while its heartbeat is
  younger than its run budget. The owner renews its heartbeat for its whole declared
  budget (at most `heartbeat_seconds`, at least several renewals before the
  deadline). A renewal that fails expires the route's own deadline, and a vanished
  ticket fails the admission.
- A holder past its ticket's `deadline_at`, or whose heartbeat is older than its run
  budget, is hung. Under the queue lock the first waiter that finds it records
  `expired_at` in the ticket and sends `SIGALRM` (the signal the route deadline arms)
  to the owner alone. Once the termination reserve has passed, one `SIGKILL` goes to
  the holder after `killed_at` is recorded, so it is never killed twice: to every
  member of its process group when it leads its own group, otherwise to the holder and
  its descendants only. Each signal goes through a pidfd pinned after the process's
  start time matched the one recorded in the ticket, so a reused pid is never
  signalled; a mismatch is reported once and recorded as `mismatch_at`. A `/proc`
  read that fails for any reason other than the process being gone propagates.
- A full-weight run that succeeded in a checkout is refused before it queues while
  its repeat window in `Infra.gate_admission.repeat` is open: `make check-full`
  (or `make check CHECK_PHASE=complete`),
  `make tests-full`, `make mod` without `RULES`, and `make mod` repeating the
  same selection. `u.Infra.gate_repeat_refuse` exits 75 and names the earlier run,
  the time left and the declared lighter form. `u.Infra.gate_repeat_record` keeps the
  latest success per gate and selection in `history/<checkout digest>.jsonl` under
  the queue lock. A failed, refused, timed-out or killed run records nothing, so it
  never opens a window. The declared CI token, a remote runner, and prek's pre-push
  stage (`PREK_HOOK_STAGE=pre-push`) are not limited. `CHECK_PHASE=primary`,
  `make tests` and the generation CLI are not limited either; they still queue
  for a slot.

Heavy routes resolve the declared toolchain before entering the queue. Generation
admits the requested root against its workspace topology first. If the admitted
root belongs to another checkout and the selected surface requires a provisioned
environment, generation rejects a missing target interpreter before queueing.
Run `make setup` and `make check` in the target checkout so facade resolution
uses that checkout's own dependencies.
The per-verb load, processor and memory limits are owned by the Make admission
prelude (`make.admission` in `config/codegen.yaml`), not by this queue.

### Check engine contract

One `m.Infra.GateContext` carries everything an invocation shares with its gates,
built once at the check composition root and passed explicitly; no gate reads
ambient or process-global state:

- `reports_dir` and `fail_fast` are the invocation's report base and stop policy.
  `run_projects(projects, gates, ctx)` and `run_projects_report(projects, gates,
  ctx)` take them only through the context; without one the checker's defaults
  apply.
- `scope_facts` (`p.Infra.GitScopeFacts`) is the invocation's tracked Git inventory,
  read once per repository and scope. Applicability (`selected_for(project_dir,
  ctx)`), Markdown collection and doctest discovery all query it.
- `signal_wave` (`p.Cli.SignalWave`) is set only for a gate running inside a
  concurrent stage. Read-only gates of one project run concurrently, bounded by the
  declared memory reservation (`c.Infra.GATE_MEMORY_RESERVATION_BYTES`) of one
  whole-program checker. The main thread
  owns operator-signal forwarding for the wave; every child process subscribes
  through the wave it receives, so an interrupt reaches every owned process group.
  Repairs and explicit fail-fast runs stay serial.

Prerequisite waves construct their mutable project results with the existing
`m.Infra.ProjectResult` model; the protocol namespace describes ports and does
not own a constructible `ProjectResult`. The Core container likewise constructs
`m.ServiceRegistration` for the command bus; `p` cannot instantiate that model.
Core configuration annotations use the native `t.ConfigDict` type; the runtime
constructor remains `m.ConfigDict`. Data and capability annotations use their
real `p` protocols, declared as runtime-checkable structural contracts. Missing
protocols are produced at their owning boundary before consumers switch; a name
that is absent at runtime must not be used in executable generic expressions.
Concrete `m` models remain the owners of construction and validation, and are
passed through those ports by reference. This applies equally to Rope workspace
payloads, Git reports, managed artifacts and CLI document or spreadsheet plans.

Annotation-member contract rules preserve existing native protocol members. A
model source member migrates only after its lexical binding matches the declared
native model owner and its destination exists at the declared protocol owner.
Model destinations fail catalogue and execution admission. Native SDK typing
destinations retain their actual source identity; a nominally similar class is
not a substitute. Runtime constructors and schema metadata remain executable
model references. Nested result type regions are composed once by their existing
annotation-region owner before the native Rope content-change boundary.
Import cleanup authenticates a typing guard only when its condition is a
qualified-name expression accepted by the native name resolver. Comparisons,
boolean expressions and calls remain conditional; they are never submitted as
identifiers or promoted to unconditional imports. Real name-resolution errors
retain their original failure.

Repair invocations execute their complete requested fixable-gate inventory in
declared order, with the same applicability and explicit fail-fast policy. The
read-only prerequisite partition must not strand pending repairs after an ordinary
failed verdict. Repair completion retains every actual finding and receipt; it
does not imply an independent read-only verification pass or project acceptance.
Interrupted or fail-fast executions retain unexecuted targets as incomplete.

Every gate assembles its result through one builder: the native output receipt is
published, every finding blocks acceptance, and an undeclared native outcome is
derived from the findings and the tool verdict.

The duplication and smells gates analyse all owned executable sources, including
generated Python in `src/`, `tests/`, `examples/` and `scripts/`. Generator markers
and generated-artifact catalog membership establish generation ownership, not
third-party provenance or an analysis exemption. Measuring a template does not
replace measuring its executable output. The license header remains the only
clone-content exception. Genuine third-party exclusions require canonical policy
paths and proven provenance; a directory basename such as `protos` proves neither.
The artifact's `generated_source` flag controls tracked generation ownership and
package-initializer production only. It does not feed analyzer exclusions, native
source-scan ignored resources, SonarCloud exclusions or module-cap exemptions.
Native discovery and gate targets admit owned generated Python, including modules
under `protos`, through the same configured source roots as authored Python.
The generated-module rule fact remains available for the specific static import
publication contract; it is not a blanket file-admission exemption.

Tracked Pyrefly configurations contain analysis policy and import roots, without
an interpreter binding to the checkout that generated them. The native gate
passes the runtime owner's interpreter explicitly. Pylance uses the editor-selected
environment. Attached members share the workspace environment; independent
checkouts and worktrees own their physical environment. One tracked member
`pyproject.toml` serves both the attached and the standalone topology, so any
tracked interpreter binding would be wrong in one of them. A direct Pyrefly run
without the gate's interpreter binding resolves whichever interpreter its process
finds first and is therefore invalid evidence; checker results count only from the
gate's own invocation in the real tree under the project configuration.

## Setup orchestration and shared capabilities

Revision 2026-12-08.4; supersedes 2026-12-08.3 — Marlon Costa
<marlon.costa@datacosmos.com.br>, Datacosmos.

The Makefile exposes the project interface and performs the cold native
provisioning that must precede Python. After provisioning, workspace operations
compose the existing package capabilities. Moving code into a helper does not
justify another process runner, file publisher, configuration loader or command
registry.

| Responsibility                                                         | Existing owner                                                           | Infra orchestration                                                          |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------ | ---------------------------------------------------------------------------- |
| Typed requests, results and original failure metadata                  | `flext-core` models and `r`                                              | Compose the declared request and propagate the first failure.                |
| Native processes, explicit environment removals, deadlines and signals | `flext-cli` `u.Cli.run` with `m.Cli.RunRequest`                          | Select the operation and its authenticated runtime.                          |
| File observations, reentrant locks, guarded publication and modes      | `flext-cli` `FileChange`, `file_changes_lock` and `publish_file_changes` | Plan only the hook sections owned by setup.                                  |
| Tools and native platform resolution                                   | Mise and `u.Infra.managed_mise_binary`                                   | Consume the committed tool identity without selecting an ambient executable. |
| Python packages and committed resolution                               | uv and the project's `pyproject.toml`                                    | Setup installs frozen inputs; upgrade owns resolution and lock writes.       |
| Git membership, checkout identity and runtime topology                 | Existing Infra Git and workspace owners                                  | Validate every governed target before the first integration effect.          |

The public `workspace authorize-environments` and `workspace install-hooks`
operations run after native provisioning. Their request is the existing
`WorkspaceRequest`; neither operation provisions a second runtime. Setup
authorizes existing environment projections in all governed checkouts. Codegen
uses the same authorization owner with only the paths it actually published.
A missing governed checkout is an error, including a declared member without
Python metadata. An explicitly unmanaged member remains outside the operation.

Hook publication preserves foreign bytes and changes only setup's marked
sections. The validator runs before foreign integrations and a failed validator
stops the hook. Linked worktrees resolve the invoking checkout at execution time.
Worktrees of one repository share its hooks directory, so the section names no
prek executable: it records the pinned Mise reader, and at hook time
`mise -C <invoking checkout> which prek` selects the prek that checkout's own
`mise.lock` pins. Setup in one lane therefore never switches another lane's
runner. Two different prek releases still share prek's native store under one
`PREK_HOME`; prek 0.5 takes `.lock` exclusively while prek 0.6 holds it shared
for a whole run, so a lane pinned to the older release waits for every newer
run. Each lane converges by merging the integration tip and its `make upg` pin.
The pre-push section restores Git's reference input for the following owners.
The native Prek installer cannot replace this policy directly: its legacy hook
runs before its managed gates, whereas the FLEXT validator must run first.

The implementation reuses the file, process and runtime APIs in the committed
dependency graph. The historical native maintenance output
[3099fc2a](https://github.com/flext-sh/flext-infra/commit/3099fc2aec2adcd08da22529fc69d7c4d00822e9)
resolved
[flext-cli 947e9c35](https://github.com/flext-sh/flext-cli/tree/947e9c35399a64d7a625bd71dc51c015455ecee3)
and
[flext-core c4d82172](https://github.com/flext-sh/flext-core/tree/c4d8217256209095f5d09743d9a526d427cdeb1c).
That receipt belongs to its historical revision. This reconciliation retains the
integration lock `77d7f03321e7070abbe97af9180f026b4343c58a`, produced natively by
[644ad85a](https://github.com/flext-sh/flext-infra/commit/644ad85a77b471983a098ec02ed005dcd43f1d65),
with CLI `9f33897a` and Core `340470b3`. It preserves the newer dependency pins
without byte reconciliation. It does not qualify adoption of current providers
or this combined source. Only native `make upg` writes the resolved locks.

The [historical CI receipt](https://github.com/flext-sh/flext-infra/actions/runs/47853469043)
for `3204b837db0c8103e0198d8aae757b665098151d` records ten public setup integration
cases passing on 2026-12-07 through the then-declared focused route:

```sh
.venv/bin/flext-infra workspace tests --repository-root "$PWD" --scope self --file tests/unit/workspace/test_setup_integration.py
```

That receipt belongs to the historical revision. The current reconciliation retains
the test sources and markers and removes the ad hoc `post-tests` selector hook.
The declared CI sequence is `make setup`, `make check` and `make tests`; normal
Testmon selection remains owned by the test runner. The `TESTS` selector is not
a new closure gate or proof that the current candidate exercised those ten cases.
Native generation remains a separate operation, never a test-hook side effect.

## Mise toolchain

### Self-Managed Mise and Reality Proof (`mise-proof`)

Mise manages itself: the generated `.mise.toml` declares the `toolchain.mise_selector`
release as a `[tools]` entry, and `mise.lock` pins it like every other tool. Setup
provisions its recorded release asset and verifies the checksum before entering
the recursive Make lifecycle. The `_setup_lifecycle`, `_setup_activated` and
`_upg_lifecycle` recipes call `SELF_MAKE` indirectly and must carry GNU Make's `+`
recipe prefix so the native jobserver descriptors reach child Make processes.
Preserve those descriptors and `MAKEFLAGS` through native Mise execution, without
another wrapper or clearing the inherited jobserver contract.
The generated Makefile verifies the physical GNU Make executable before using
it for recursion. A bare invocation name selects the first physical GNU Make
on the caller's `PATH`. An explicit invocation path identifies the candidate
directly.
GitHub Actions mode is selected before host admission, including for Make
invocations launched by test processes. The `--version` identity probe clears
inherited Make flags so database inspection preserves the native version banner.
A complete self-pin does not require a host Mise.
Without that pin, setup stops before provisioning; `make upg` can establish it
using an available native Mise. Setup qualifies the final self-pin before
installing tools. Every later `mise` resolved
through the release's own shims is the pinned release. The declared
`flext-infra codegen mise-proof` route fails when the running Mise differs from
the lock.

The runtime's `.mise.toml` remains a native project configuration. The optional
global configuration has the distinct path `.mise/config.toml` under that same
runtime owner; its absence does not select the operator's global configuration.
Project resolution writes the project lock in project scope. It never classifies
the project manifest as global or updates unrelated host tools.

The Mise template declares native `auto_install = false`, matching Make's
`MISE_AUTO_INSTALL=0` admission. The retained Mise projection still requires native
generation to adopt that declaration. Setup and upgrade install explicitly;
runtime commands consume the installed toolchain. This setting does not
authenticate a same-named binary on `PATH`, so exact executable selection still
uses `mise which`. The pinned release documents this setting in
[its native configuration](https://github.com/jdx/mise/blob/v2026.12.1/settings.toml).

Native probes (`mise --version`, `mise which`, `uv workspace dir` and the
`mise-proof` queries) run through `u.Infra.native_probe`: the child status alone
decides success, as in `u.Cli.run` (ADR-001). A successful child that writes to
stderr, such as uv's deprecation notice for an environment variable the host
exports, is reported once at WARNING with the command and that text. A non-zero,
timed-out or interrupted child fails with its stderr, or its stdout when stderr
is empty. A diagnostic that FLEXT can prevent is silenced at its origin, as
`MISE_DISABLE_UPDATE_WARNING` does for the identity probe.

The Makefile template declares acquisition, staging cleanup, network admission
and locked tool installation once with `override define`. Each existing recipe
expands those operations inside its own shell, preserving its exit status,
traps and native jobserver descriptors. A present acquisition executable that
fails its version probe stops with that failure; it never selects installation
as recovery.

Only explicit generation publishes a changed Makefile. Upgrade consumes that
projection and never regenerates it or reinvokes itself after publication.
An older committed Makefile retains its old behavior until the canonical generator
replaces it; invoking another verb is not a repair of that projection. Separate
bootstrap launchers and lock-convergence scripts are not lifecycle owners.

The packaged `toolchain.tools` declares only tools consumed by the generator's own
verbs. A consumer adds its required tools, including Go, through its own
`config/codegen.yaml` at `Infra.codegen.toolchain.tools`; the captured configuration
loader appends those entries to the packaged base. The generated Mise declaration
renders each effective selector from that composed typed policy. A Go addition does
not alter the independent Beads declaration, and tests obtain version expectations
from the same consumer input instead of requiring a global `go` entry or a literal
moving selector.

Rule-planning fixtures that exercise installed distribution identity provision their
real Git checkout and the declared physical Python runtime before discovery. The
target interpreter reads the fixture metadata through its site-packages; repeated
paths, distinct duplicate installations and provider cycles retain their original
identity and error expectations. An unrelated missing checkout or the reviewer's
ambient environment must not replace the behavior each scenario measures.

Retired projection mappings declare a nonempty tuple of exact evidence variants
at the codegen owner. Publication removes a destination only when one complete
variant occurs in its captured content; it never substitutes a generic generated
marker for that mapping. Multiline evidence remains one variant, preserving its
bytes and ownership boundary. Plain retired paths retain the generated-marker
contract. Generated protocol declarations follow the model through native
regeneration; a source-only change does not qualify stale projections or runtime.

`toolchain.tools` in the packaged `config/codegen.yaml` owns its native declarations;
the toolchain model rejects a Mise `npm:` selector (ADR-025). Every locked tool
carries a checksum: when the upstream registry publishes none, the plain
`mise lock` that `make upg` always runs computes it from the downloaded artifact.
ADR-025's October 9 amendment requires distributed JavaScript tools, including
FLEXT's, to use one owned Bun project, `package.json` and a frozen lock. It does not
restore Mise npm backends or retire native Node wrappers where used. Source-owner
implementation and real installed-consumer proof are required before claiming this
cutover complete; the amendment itself is not a runtime receipt.

`make setup` passes the explicit declared key list
(`toolchain.mise_install_keys`) to `mise install`. A bare `mise install` would also
provision every tool of the operator's global Mise registry, so no generated recipe
runs one. After setup provisions the environment, the
`flext-infra codegen mise-proof` route checks each declared tool. In
order, it stops at the first defect:

1. the `mise.lock` entry exists, names a version the toolchain selector accepts, and
   carries a checksum for the current platform;
2. `mise where <key>@<version>` names the install root;
3. `mise which <binary> --tool <key>@<version>`, and every symlink hop it resolves
   through, stays inside that root;
4. the tool's declared `version_probe` reports the locked version.

The proof has no fallback, retry, or warning-only mode.

**Secret-bound tools (amendment 2026-12-12, FLEXT ADR-025 amendment item 2).** A
`toolchain.tools` entry whose tool cannot run without a secret declares the one
variable it needs in `credential_environment` (an environment-variable name; a
malformed name fails the configuration load). The entry stays in the generated
`.mise.toml` and in `mise.lock` like any other tool, and `toolchain.mise_credential_tools`
projects its key and variable. The generated `mise install` adds the key to its
explicit list only while that variable is non-empty in the process environment;
otherwise it prints `toolchain: <key> NOT EXECUTED: <VARIABLE> is empty` and
continues. `mise-proof` and the heavy-gate toolchain preflight check the same
rule (`u.Infra.mise_dormant_credentials`): a dormant tool is logged
`mise_toolchain_not_executed` with verdict `NOT EXECUTED`, is never reported as
proven, and blocks nothing. Explicitly selecting the tool (`mise-repair`) makes the
variable required and refuses before any effect when it is empty. A tool that
depends on a secret-bound tool must declare the same variable, and a native-isolation
provider is never secret-bound. Installation reads only that variable: it never
depends on, detects or installs Gas City. Lock resolution through `make upg` is
unchanged and still resolves every declared tool.

Executable resolution selects the declared tool explicitly. A binary bundled by
another tool, such as UV inside a Python installation, cannot replace the declared
producer. The proof also checks the executable the Make consumer actually invokes.
Logical tool names select their typed `toolchain.tools` entry; its declared Mise
selector is the exact key shared by the manifest, lock and executable request.
When no selector is declared, that key is the logical name itself. Resolution never
substitutes the logical name for an explicit provider key or searches alternate keys;
the native pinned release and checksum authority remain unchanged.

A project `bin/` never enters PATH (shell, `BASH_ENV`, or CI `GITHUB_PATH`): Mise binds
the shared shims to the first `mise` on PATH. Caches and installations stay out of Git.

Mise reaches GitHub during setup to install a declared tool missing from its cache,
and during upgrade to resolve releases. Only `make upg` writes `mise.lock` and
`uv.lock`;
`make setup` never writes either. Setup provisions current committed locks without
resolving them; `make check` owns missing, stale or incomplete lock verdicts, and CI
runs it after setup. Functional installation failures remain red with their original
diagnostic and exit status, without retrying. The one unlocked install is for a
`mise.lock` that misses a declared tool (the dry run reports it `is not in the
lockfile`, and setup echoes that to stderr); any other dry-run failure is left to
the locked install. The committed lock is restored after it, and a
`mise.lock.committed.tmp` left by a killed setup is restored by the next one only
while the lock committed at `HEAD` is the one that was there when the backup was
taken; otherwise it is set aside as `mise.lock.stale.tmp` with the reason printed. `make upg` never installs unlocked. Setup installs
`uv.lock` with `--frozen`, without a lock verdict or rewrite. A missing `uv.lock` stops
setup; only `make upg` forms it. `make check` judges manifest
satisfaction and lock integrity; drift remains red until canonical upgrade repairs
it. A failed native resolver or installer
retains its original failure; no downgrade, retry or disabled lock policy masks it.
Only successful resolution, installation and generation establish alignment.
The platforms declared by `toolchain.mise_lockfile_platforms` compose the lock
together with the platform of the machine running the upgrade, which Mise always
includes.

### Member guide projections

The workspace owns `docs/guides`; a member never receives a copy of a root guide
([FLEXT ADR-010, member guide link pages](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/010-unified-project-standardization-via-codegen.md#member-guide-link-pages-amended-2026-12-12),
operator decision 2026-12-12). For each root `docs/guides/<name>.md` each member
receives a short link-page projection whose first two lines name the regeneration
route and the workspace source. Its third line records
`Projection digest: sha256:<hex>`, the digest of the projection's bytes without that
line. The body carries the member title and one link to
`https://github.com/flext-sh/flext/blob/<ref>/docs/guides/<name>.md`, where `<ref>` is
the governance reference the bundle captured for that scope; a scope without one fails
before effects. The page changes only with the root title, the guide set or that
reference, so a root body change publishes nothing in members. The page is final
before sealing: its body is wrapped at the member's configured Markdown width and its
managed table of contents is already in place, so later normalization and the Markdown
gates change no byte and the recorded digest stays valid. An attached member
regenerates from the workspace source. A standalone checkout has no workspace source,
so `make check` verifies each owned projection against its recorded digest instead: a
hand-edited or unsealed projection fails closed and names the file. Guidance belongs
in the workspace source, followed by regeneration from the workspace root.

### Generation Staging, Transaction Journals, and Modernization

Local source binding remains part of `make setup FLEXT=<workspace>`. The frozen
UV installation is mandatory and continues to own the complete dependency
graph. The subsequent source-only pip step runs in the consumer's physical
Python environment with native `--no-config --no-deps`: supplier configuration
cannot replace explicit editable paths, and no second dependency graph is resolved.
Dependency checking and validation of each installed PEP 610 editable origin must
succeed before the existing selection receipt is published. Explicit local selection
uses the current checkout; it does not require its HEAD to equal a locked Git build.
An empty promoted-command registry contributes no discovered verbs; it does not
invalidate an explicitly declared dispatcher or the consumer's authored Make verbs.
When the supplier workspace provides the consumer's own distribution, selection
binds that distribution to the consumer's physical root, not the supplier's
sibling checkout. Executor bootstrap may replace the initial frozen build; the
typed selection must restore the consumer before publishing its receipt. Native
lock, distribution identity and import-origin validation remain mandatory.
Additional installed distributions, such as the dirty Rope checkout, are
declared through `toolchain.editable_sources` in the existing local codegen
override layer. They must identify the same project name as their source
manifest and cannot conflict with the selected FLEXT workspace. Production
pins and locks remain unchanged; a plain setup restores the locked environment.
The typed selection owner reads that override at setup time. Makefile rendering
must not freeze its local paths or install a second projected selection before
that owner validates the inputs. Bootstrapping the executor after frozen
installation is a separate prerequisite: an older locked executor does not prove
that the current override was consumed merely because setup exits successfully.
The executor's source-only bootstrap remains an implementation prerequisite,
not a qualified capability. It must derive only the required local executor
dependencies through the existing native declaration owners, retain the
consumer's physical Python and preserve the original installer failure. A fresh
process must then run the existing typed selection owner, validate the full
graph and editable origins, and only then publish its receipt. CI rejects local
binding. Neither step may write locks or qualify the dirty SDK. The native
requirements artifact is declared once in the template catalog, where
`bootstrap_distribution` identifies its executor and the destination key owns
its path. Only a workspace that explicitly provides that distribution projects
the artifact. A consumer fixture provisioned from a standalone Infra checkout uses
its frozen installation. It passes an editable supplier only when Infra has a
real FLEXT superproject with that workspace contract.
The existing dependency owner derives its minimal local closure
from `WorkspaceSpec` and PEP 621 declarations; the native DAG owner closes and
orders it. Native pip reads the relative editable requirements with the supplier
as its working directory and `--no-deps`, targeting the consumer's physical
Python. Make derives the artifact location from the same declaration and never
embeds a local override or its resolved directories. Read-only topology and
manifest observations remain separate from effects through
`CodegenFilePlan.inputs`; the existing publisher verifies them under its native
file-change lock. Metadata ingress retains its original atomic source in
`ProjectMetadataState`; repository and workspace elections retain those same
observations and the configuration sources. The `.gitmodules` observation precedes
native Git topology parsing and is verified before that election is accepted;
capturing a newer file after deriving the workspace would not authenticate it.
No Infra-authored manifest parser, second dependency graph or
fake input destination is admitted. The original cold consumer setup and gates
are required before acceptance. UV workspace-only export was rejected for this
bootstrap because it cannot select the excluded path providers in ADR-030.

For the operator-directed causal repair of 2026-10-29, the original Make/gen/mod
plan remains active. Rope and the declared FLEXT suppliers are loaded editable
in the physical environments of two consumer checkouts, each with its own `.venv`;
those environments are not borrowed from the supplier.
Installation uses the existing package installer against each explicit Python
environment, without changing production pins or locks. Reproduce the public
consumer command immediately after an owner repair. Auxiliary SDK probes do not
establish acceptance or justify changing Rope to accommodate an incorrect
consumer. Preserve valid WIP and establish which side violates its contract
before extending either side. This development installation is distinct from
the final locked-package, CI and integrated-runtime proofs.

The generation stage of `make check` invokes the generation engine at `PROJECT_ROOT`,
with `all` scope locally and `self` scope in its declared CI context. A local
workspace invocation covers its root and declared members, while a standalone
repository has only itself. The request model's default remains
`SELF` for callers that do not select a scope, including file-only surfaces.
**Accepted contract, implementation pending (2026-10-28):** ordinary
projections, Mise artifacts, lazy exports and docs participate in bounded
dependency-complete transactions under campaign `flext-pipol`; see ADR-018
[single-read, single-batch publication](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/018-generator-declarations.md#single-read-single-batch-publication-amended-2026-10-28-campaign-flext-pipol).

Native filesystem consumers that need both original bytes and a publication witness
use the CLI reader's joint `atomic_read_binary_file_capture` operation. Its
`AtomicFileState` and payload-free `AtomicFileReceipt` come from the same
authenticated descriptor observation, including parent identity and exact absence.
The receipt keeps the native version key and digest; it never stores original bytes.
This reader capability does not materialize directories or authorize publication,
and it does not replace the existing state-only or streaming receipt APIs.
Semantic class ancestry delegates to the installed SDK's native `get_mro` on
abstract classes, including builtins. Its C3 order, unresolved-base witnesses and
original hierarchy errors are preserved without a local walk or cache. The separate
direct-base query retains authenticated specialization facts; generic inheritance
must be qualified through consumers before this cutover is accepted.
Consumers requiring complete ancestry reject unresolved native entries before
classification or publication, identifying the source class. Missing SDK coverage
keeps those scenarios unqualified; a local parser or partial ancestry cannot replace
the native result or authorize publication.
Source-cut state (2026-10-29): the unused Infra generic-base ancestry helpers
and unresolved-base predicate are removed without a replacement walk. Component
ancestry admits every native MRO entry through the strict class guard; an unresolved
entry propagates its admission failure. SDK completeness and the original public
Make runtime remain pending acceptance under `flext-u9h2i`.
An incomplete-ancestry error includes the native MRO and immediate base witnesses
from the failing class itself. Those diagnostic observations neither filter the
witnesses nor supply an alternative ancestry calculation.
Facade-supplier diagnosis retains the nested owner's native binding, declaration
role, source project and ancestry identities from the same view. An unknown member
keeps its original exception and receives those observations as notes; names or
paths alone never justify treating a model field as a composition supplier.
Candidate overlays do not authorize converting hierarchy failures into a singleton,
empty bindings or unchanged source. A later pass in another project cannot attest
the current candidate's ownership or import-retirement proof.
Codemod utility requests sharing a library use one complete native classification
within their existing workspace snapshot. Requested facade letters select from that
classification; they do not trigger independent scans or omit unknown public members.
The same producer collects its catalog prefixes together, preserving every requested
identity and the original classification failure. This operation-local sharing adds
no cache or secondary index. Its performance and document equivalence require the
same public `make mod` reproduction; source consolidation alone proves neither.
One native project retains unchanged observations and refreshes changed
resources and dependent facts incrementally in the same engine. Candidate
validation, publication, index/mode/directory effects and refresh share the
existing publication owner. ADR-018 defines the barrier before live Make/Rope
reads, protection of later lazy reads, durable interrupted-state admission
and narrow CAS rollback of the failed transaction's own effects. This gives
atomic visibility to cooperating readers, not operating-system atomicity
across files or an invocation-wide rollback promise.

An external edit invalidates the affected candidate; reading a new preimage
immediately before writing is not permission to adopt it silently. Preserve
foreign WIP, completed independent transactions and the original causal failure.
Failure stops dependent execution; unreached work remains unexecuted. These
obligations supersede the historical no-preimage-restore wording only for
authorized owned-effect rollback. Existing journal mechanics below are
implementation context, not proof of the accepted transaction target.
Generated output must already satisfy STRICT at its template/renderer;
post-render repair or formatting is not admission. The owner is
[ADR-028 Decision 8](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md#decision-8).
A planned deletion has no staged replacement, but its successful result still
carries a journal receipt: absence belongs inside the typed receipt, never in
`r.ok(None)`. Repeated unchanged generation must converge before publication.

File phases share each participant's already journaled transaction root. Flat,
phase-qualified staging leaves replace intermediate phase directories; the existing
manifest verifier authenticates the root and its residents before staging. Each leaf's
absent-parent identity must match that original created-root receipt before its intent
is durably persisted. Directory creation receipts, file intents, CAS writes and fsync
remain required at their existing boundaries. Recovery consumes recorded paths, not
the staging filename layout, including paths in previously prepared journals.

Interrupted no-clobber staging can leave the atomic writer's temporary name and
its intended staging leaf linked to one inode. Physical equivalence, matching
bytes and a producer-shaped filename do not prove who created that temporary.
The journal's private-directory identity grants no blanket disposition authority
over unregistered residents. Recovery must preserve and refuse a linked temporary
unless exact producer attribution was persisted before publication; the original
staging-intention contract records no such temporary name or inode receipt.
Existing retention of published destinations does not authorize ignoring foreign
transaction residents. Ordinary cleanup inventory still rejects hard-linked
files. The normal writer defers catchable termination signals across link,
ownership bookkeeping and temporary unlink; this prevents that catchable-signal
window but is not a crash-recovery ownership receipt.

An exception-only repository outcome is a failed plan even when it has no diagnostic
message yet. Planning progress and persisted evidence must agree on that failure;
an `OK` planning row never attests publication. The managed executor retains
the first failure and confirmed effects; it does not continue publishing
bootstrap, lazy-init or documentation targets after failure. Secondary
diagnostics never replace the original cause. Incomplete receipts retain
failed and unreached work alongside completed transactions and cannot
qualify as complete.

Input dependency evidence remains fail-closed. A module-selected lazy-init invocation
plans that package and its descendants, not every package in its source/test surface
or its production sibling. The shared repository index still authenticates native
namespace selection and negative discovery witnesses. Prefetched originals are not
semantic consumption: each artifact retains its actual native reads, transitive
ancestry and cache-dependency replay, including dependencies outside the target tree.
The executor never drops those guards or exempts `conftest.py` to tolerate edits.
A rejected dependent component remains rejected, while authenticated independent
components keep their published gains. A fresh canonical invocation after repairing
the causal input renders from fresh inputs rather than retrying a stale candidate
inside the failed invocation.

Dependency modernization and conformance derive distribution roots and packaged
data through automatic detection of the project's own declarations — the typed
`config/workspace.yaml` declaration was exterminated in `flext-a0cjp`, and no
legacy list or inventory replaces it.
Modernization must retain those declarations when rebuilding Hatch targets;
an empty topology cannot replace a declared one. Wheel and source-distribution
templates use the same bounded `only-include` selection as modernization, with
the declared wheel source mappings and explicit file inclusions.

Analyzer search paths retain the precedence order derived by
`FlextInfraExtraPathsManager`. The Pyrefly declaration phase consumes that same
order; its list operation must not alphabetize it and create a competing change
in the same pass. Generic TOML
list operations keep their declared sorting behavior. Modernization acceptance
requires a byte-identical second render and an audit that reports every remaining
drift, including formatting-only drift; phase notes alone do not prove that
contract.
The ordinary renderer orders plain mappings through the shared JSON key-ordering
owner before constructing TOML nodes, retaining configured leading sections and
array order. It does not move existing TOML tables with order-dependent trivia.
The separate Git-reference migration continues to preserve the original TOML
tree. The audit compares the final bytes with the original bytes exactly and
describes layout drift even when no semantic phase added a change note.

## SonarCloud exclusions

The committed-lock contract also removes the former SonarCloud exclusion for a missing
lock. `codegen.sonarcloud.issue_exclusions` remains the single source of the server
configuration. With `SONAR_TOKEN` in the environment, the declared
`flext-infra maintenance sonarcloud-sync` route sends a
non-empty list through the `settings/set` API; an empty list uses
[`settings/reset`](https://sonarcloud.io/web_api/api/settings/reset) with `component`
and `keys`. The command rereads `settings/values` and requires the exact effective
value, including inherited exclusions. If the reset reveals an exclusion from a higher
level, the divergence remains a failure.

## Bootstrap credentials

Local tools inherit the checkout environment prepared by the host. Make preserves
exported `GITHUB_TOKEN`, `GH_TOKEN` and `MISE_GITHUB_TOKEN` as supplied; each native
tool owns the interpretation and precedence of its supported credentials. Make
does not discover a credential producer, invoke `gh auth token`, or copy a token
between aliases. Credentials remain in the environment, never recursive Make
arguments. The unrelated `GITHUB_API_TOKEN` remains unexported.

An offline verb requires no authentication. When the requested operation needs
network access, its backend retains the native authentication diagnostic and
failure status. An invalid supplied token does not select an anonymous retry,
another source or a fallback producer. The bootstrap report continues to record
the actual failed stage and its effects.

The existing Git workspace, physical-environment and credential-bearing global
URL-rewrite guards retain their own diagnostics and failure status. Host and
runtime Mise scope isolation remains in force. `make status` retains its runtime
operation; Make no longer invents credential-selection or extraction metadata.

Hosted workflows supply the job identity declared in their workflow. CI
classification is unchanged. Containers receive their credential variable or a
BuildKit secret explicitly. The Make test launcher strips inherited credential
aliases; authentication scenarios supply their own environment and exercise the
real native child without extracting the host's stored token.

## Evidence and checkpoints

### Publication Receipts and Pytest Profiles

Each piece of evidence identifies command, directory, observed revision, exit code, and
decisive result. A run that is in progress, interrupted, or missing its exit code is not
green. Concurrent changes require a fresh read before writing and revalidation of the
affected paths. A published work-in-progress commit preserves work and enables review;
completion requires integration and runtime measured at the integrated SHA.

Generation publication receipts identify their transaction and retain immutable
digest-addressed history before updating the latest report. Their effect targets
come from the journal's physical destination resolver. Written, retained and failed
targets account for attempted effects; remaining targets stay pending. Final
accounting cannot mark an invocation complete while any authorized effect is
pending. This inventory covers publication effects, not unchanged files or a
repository's unexecuted checks.

The operation receipt separately records its requested surface, elected repository
roots, and the actual completed transaction batches, including unchanged outputs.
The internal initialization adapter qualifies its elected surface: an existing
project's Makefile bootstrap or an admitted new tree's complete generation. Its
read-only verification requires that same recorded coverage. Complete generation
qualifies its managed and documentation batches after each has settled. A
complete `all` scope can verify the `self` subset only when that repository
root is in its recorded coverage. Checks authenticate source, generator, output
and physical identities without planning, rendering, repairing or replacing the
receipt. Missing coverage and changed identities remain failures.

Workspace Make bootstrap composes the root and eligible members' actual receipts
after each has published once. A member failure prevents completed aggregate
coverage. Member eligibility reads PEP 610 metadata, editable path inventory and
package resolution from the elected physical Python environment. A foreign API
caller does not lend its installed packages to that decision. Resolution observed
in that Python is distinguished from loaded-code execution; loaded-code provenance
remains checked when the caller is the elected interpreter. Hosted topology uses
the declared hosted-provider flag independently of the local CI gate partition.

Installed metadata comes from that Python's physical `purelib` and `platlib`
directories. Its `sys.path` supplies separate import-resolution observations.
Editable source-tree `egg-info` stays outside the installed inventory; duplicate
installed metadata and directories outside the elected prefix remain failures.

PEP 735 dependency groups retain string requirements and `include-group` tables
in order, including repeated occurrences. Group references are local to their
declaring project; absent references, cycles and normalized name collisions fail.
Runtime and optional dependency metadata retain PEP 508 strings. Development
groups remain groups and are never promoted into distribution runtime metadata.

The pytest runner retains the native exit code when startup fails before a final
JUnit report is produced. Its process-outcome receipt and raw log remain available,
but no completed-suite summary or run accounting is published. A graceful failing
suite with JUnit still follows the normal diagnostics and accounting path; neither
an interruption nor a missing report is evidence that tests passed.

Suite profiles are bound only after successful execution or a completed failing
suite with its final JUnit report. An interrupted profiling child keeps its native
process outcome and raw log without attempting to read an unfinished profile.
A missing profile from a completed suite remains an artifact failure.
FULL execution, including a selected test file, has no preliminary Testmon
inventory or selection profile. Its report uses the recorded FULL intent and
authenticates only the suite/process captures that operation produced. An
interrupted FULL operation remains incomplete even when its profile is readable.
Startup instrumentation, the pytest launcher and the profiling entrypoint share
one process-local profiler. Nested profiling subprocesses retain their own profiles
and still execute the original site customization.
Tests that need sample pstats reuse `native_cprofile`, whose stdlib workload runs
in a separate process so it cannot compete with the worker's active profiler.

Profile reports select the nearest project manifest owning the profile artifact.
This keeps member reports confined to their member when Make starts at the
workspace root. Profiling imports the runner through its published validation
package.

Each authenticated parent, collection and worker profile retains its own full
view and repository-source view. Source filtering uses the configured scan roots
and direct repository Python modules, with full filenames preserved. The native
filter runs before the row limit so startup and waiting functions cannot consume
the source view's budget. These views expose the captured calls and timings;
they do not combine independent processes or prove that a timed-out operation
completed.

Distributed stop requests validate the initialized native controller through
`p.Infra.PytestStopController` at report time, not during session startup. The
runner requests a stop through its real `shouldstop` field and leaves shutdown
to xdist. A present incompatible controller fails instead of taking the serial
session path. Plugin autoload and enforcement remain active.

### Architecture Checkpoints and AST Rule Catalogs

For namespace automation, investigate catalog, classifier, transformation, publication,
and consumers in that order. Preserve mutability, inheritance, imports, and
collection; validate the transformation through the public interface before widening
the batch. Structural refactors go through `make mod`.

Follow the [canonical governance sources](../index.md#governance-pointer):
workspace law, FLEXT law, ADR-005, ADR-014 as amended by ADR-018, ADR-015 and
ADR-024. Read their linked universal skills; this checklist is an execution
checkpoint, not another architecture SSOT:

1. Elect one domain/namespace/location owner from live declarations. Preserve
   `c → t → p → m → u`, layer-0 config/settings and pure declaration layers.
2. Consume facade exports through MRO; use typed Pydantic ingress/egress and `t`/`p`
   contracts. The owning service composes its ports; `api.py` selects no implementation
   (ADR-019 Decision 2).
3. Reuse the existing correct-domain helpers under SSOT/YAGNI/DRY/SOLID/DI/CA.
   Rewire every producer/export/consumer and remove superseded routes together,
   without losing functionality or weakening runtime contracts.
4. Repair canonical sources, not projections; run `make setup` and `make check`,
   repeating after changes until two consecutive checks publish no changes.
   Generalize recurring causes at the existing rule/semantic owner.
5. Use `make mod` and the existing `refactor` CLI owners, verifying their current
   help. Record per-rule before/after and full-catalog
   collateral evidence for the root and every declared member (currently 32 projects),
   including
   zero, applicability, failed and unexecuted rows. Changed detectors require a new
   baseline; lower totals never excuse introduced findings.
6. Prove global lint/type/test/coverage/docs/build and real public runtime over the
   declared scope, including tests/scripts/examples; retain command/cwd/candidate/exit
   and decisive output. Missing coverage or prerequisite skips do not prove fleet green.

Private approved plans remain local execution context. Do not collect, project, copy
or link them into published documentation without explicit publication authorization.

`flext-infra refactor mod --check` inspects the governed source inventory without
rewriting it. Its typed rule selectors retain their declared scope.
The elected `TEST_ASSERT_TO_MATCHER` phase plans matcher rewrites from logical
assertion statements ([PR #2195](https://github.com/flext-sh/flext-infra/pull/2195)).
Multi-line asserts with an internal comment remain for review to preserve their
content.
Checks of function-local names use `name = tm.instance(name, Type)` for a
single `isinstance` type and `name = tm.not_none(name)` for `name is not None`,
preserving the typed return. Global and nonlocal names remain observations
without a new local assignment. Messages other than literal strings must remain
unevaluated until failure: `if not (...): tm.reject(message)`. Literal string
messages use `msg=`. Explicit matcher calls remain available for observations.
The text catalog composes Infra's shared rules with each project's local
`config/rules/mod/sed.yaml`. A domain-specific rule belongs to that project's
catalog; copying it into the shared catalog creates an ambiguous owner and blocks
the scan. Rule IDs remain unique across the composed catalogs. Before
queueing, a text-only selection authenticates its IDs in the same text
catalog the modification handler consumes.

Rule planning elects rules separately for each governed project's declared
distribution and runtime dependencies. A library owner's imports remain within its
domain; the same imports in a consumer remain violations.
Catalog election and staging share the same YAML ingress. Validated streams are
memoized by their exact text as immutable JSON; each caller receives fresh mappings.
Current file reads and canonical rule digests still detect drift before publication.
Catalog rule resource loading fully consumes `u.Cli.atomic_iter_binary_file` before
decoding each file. The existing descriptor owner authenticates the live path,
parent and leaf through the end of the read, without constructing discarded file
state or receipt models.

### Rope Superclass Resolution, Lazy-Init Planners, and Candidate Overlays

Generated facades compose declarations published by their current private family.
Explicit class-owner recognition and rendering resolve each declaration through
the physical path in the authenticated source map and its native Rope resource.
The declaration's import spelling indexes that captured map; it is not a fresh
global module election. Separate packages may share an import spelling without
sharing a physical provider. Neither basename matching, reconstructed module paths
nor fallback lookup may replace the captured resource identity.
Lazy aliases use the captured alias inventory and the provider's native source
bindings. A missing indexed provider or declaration remains a resolution error;
walking physical ancestors or rereading an initializer cannot repair that epoch.
An authenticated final local class declaration is elected before evaluating an
earlier import that the candidate replaces. Native lookup is performed only
when that election still requires it, and its failure is never normalized.
The resolver propagates the original failure instead of reporting a skipped
binding and returning an unresolved placeholder.
Namespace bases are read through the native source class's `get_superclasses()`
on the authenticated candidate module. Rope evaluates its original header AST
in the defining parent's lexical environment, before namespace-body bindings.
A separately parsed AST has no native node-identity context and must not replace
that lookup. Every declared base must resolve; an omitted native superclass is
an error, not permission to drop a base. Same-name class publications inside the
namespace remain authored bindings and do not change header lookup semantics.
Metaclass source bases such as `type(Protocol)` use that captured module's native
source-binding context at the original expression offset. The SDK evaluates the
complete expression and supplies the actual metaclass object; Infra admits it
through the existing native-class contract and retains its declaring module and
complete nested class path. Resolving this source fact never imports the target
module or reflects on a target runtime class. Local and external source owners
follow the same native identity contract. Missing inference, class identity or
declaring provenance remains a failure, without a package-name exception.
The existing native object identity conversion is owned by the runtime module
utilities as `native_object_identity`. Source inventory and metaclass base
resolution consume that same conversion. It preserves the original native scope
path and builtin class metadata; the former private inventory helper is retired
with its callers rather than retained as a second route.
Ancestor traversal admits both source and builtin SDK classes through the existing
native-class contract. A genuine builtin may have no ancestors; an unresolved
object is rejected rather than treated as that builtin leaf.
The class query protocol requires native superclass and MRO queries, without a
source-only mutation capability. Component and model-protocol ancestry consume
one native MRO result and admit every entry through the strict class guard.
Read-only ancestry queries never invalidate bases, retry resolution or filter an
unresolved witness; the original admission failure escapes unchanged.
Upstream import collision checks use that same declaration-time binding for
every nested class header. A preceding enclosing-class binding still reserves
its name; an already imported alias for the same captured owner does not.
After completeness validation, each returned superclass is paired in declaration
order with its AST base and admitted by the strict native-class guard before any
ancestor traversal. A rejection names that exact expression, position, physical
facade, namespace and Python SDK type without querying the rejected object.
An ancestry admission failure retains its original exception and reports the
rejected object's concrete SDK type through Python type metadata only. Diagnostics
never call native name, module, type, attribute or ancestry APIs on that rejected
object: those calls can trigger inference rather than observe stored metadata.
The introducing class is already admitted; only its name and SDK type are queried.
Uncaptured resources remain explicit `None`, without diagnostic module resolution.
The physical facade and its declared AST base expressions supply source context.
Diagnostics do not admit unknown objects, skip ancestors or widen the class
contract without evidence from the real consumer.
Component composition uses that same admission: a rejected base stops the whole
query and retains its original exception, never a partial ancestry result.
Native identifier resolution likewise preserves hierarchy and integrity errors;
only an absent binding or attribute produces an absent result.
Native startup imports Core utilities before planning. A syntax error in an
authored declaration means generation has not run. Repair its minimal bootstrap
declaration without changing tuple arity or parameter separators, then repair the
rewriter's candidate validation at its owner; do not substitute an older runtime
or bypass the import. Annotation rewrites must preserve surrounding punctuation
and validate the complete candidate before publication.
Rope resolves existing bases before composition: upstream bases remain, while an
own provider moved outside that family leaves its MRO and unused imports.
Unresolved providers fail before publication. Class-move previews and immutable
plans leave absent destination directories absent; only an authorized apply
creates them after source and identifier validation.
Module-move publication edits use the same candidate module's native binding
index. Literal installer arguments retain their lexical provider and token spans;
unsupported or ambiguous publications return a typed refusal before file plans
are published. Executable imports remain native Rope move effects. Existing
initializer templates own generated structure; these edits preserve the authored
body, comments and all unrelated literals.
Class renames compose publication edits into that same native source transaction.
Rope supplies the mapping, call argument, sequence-token, import and occurrence
facts; the consumer keeps the shared context type in the Rope typings owner.
The selected installer must have one preceding source import and receive the
current module name and authenticated builtin globals. A lexical binding elected
only by a later import cannot establish ownership at the call. Qualified calls
refuse a competing member write unless Rope proves a distinct receiver with a
stable preceding import or a single alias of such an import. A nested write
cannot establish execution order from its source position. Explicitly occupied
destinations and masked foreign bindings remain refusals before publication.
Source-owned wildcard imports are refused earlier by the existing explicit
class-binding collector, before publication destination or installer admission.
The native import layouts discover direct installers and qualified candidates.
The publication owner admits direct imports of `install_lazy_exports` from
`flext_core` or `flext_core.lazy`, including function aliases. Qualified calls
require the real `flext_core` root namespace, with or without an import alias.
Core publishes `lazy` as a `FlextLazy` instance, not a namespace exposing
`install_lazy_exports`. Imports of that singleton remain discovered candidates
so the owner refuses them before file effects instead of returning an empty plan.
The selected binding is admitted once, before using its native object. Competing
module or installer-member writes remain refusals for every supported import form.
Native consumer fixtures verify their original cold import before planning the
rename, then exercise the transformed publication in a fresh consumer process.
Native import layouts retain wildcard installer candidates. A class rename in
source-owned code reaches the explicit class-binding refusal first; its tests
preserve that original error and prove that every source byte remains unchanged.
Literal aliases must have one consuming use across all elected project snapshots.
Unrelated aliases and metadata remain intact. Opaque mapping keys, shared literals
and later competing writes or deletions of `__all__` cannot authorize a partial
rename. A nested write is also refused when Rope cannot prove a local binding.
Its position in a helper's definition does not establish when it will execute.
Qualification covers the existing renderer, eager and deferred public access,
independent homonyms,
cross-project sharing and atomic refusal; static compilation alone does not
qualify this transaction.
Scoped alias relocation stays in the existing Rope imports owner. It consumes
native import layouts and original scope identities, uses native ImportInfo for
new import declarations and ChangeCollector for indexed alias/provider spans.
Mixed imports keep comments and their original guard or local suite. Refusals
remain typed before any resource write; callers propagate the same failure.
Snapshot resources derive existence, children and observer indicators from the
authenticated source inventory. External providers keep their native Rope
identity through a snapshot-owned external project and read the captured bytes.
Physical file changes remain inputs to publication CAS, rather than changing
the source graph while a plan is being computed.
Payload relocation follows nested declaration owners only inside the target
package. For an external import, Rope's declared module resource establishes
the boundary. The payload keeps that import and alias, including when a public
Python module reexports a native extension. Destination conflicts still fail.
Before replacing a reference, the planner checks function parameters and
local bindings so a moved payload cannot be captured by a different name.
Rope owns module, regular-package and namespace precedence; Infra validates the
native resource it returns without maintaining another election algorithm.
Absolute and relative lookups share one native-folder validation boundary.
Absent relative context remains `None`: resource lookup reports absence and
module lookup raises Rope's native missing-module exception.
An unavailable provider is never replaced by the first sibling declaring the
same class name, whether that sibling is found in candidate strings or on disk.
Class moves must publish their native consumer rewires in the same candidate
before dependent base projections run. The external-reference owner reads the
module elected by the injected project and retains its resource identity; a
missing provider or failed binding escapes unchanged. Captured file contents and
lazy-export aliases are not evidence of an old-to-new declaration relationship.
The same epoch rule applies to ancestry and initializer bindings. A candidate
cannot borrow a physical initializer's old export or a physical class's old
superclasses after its own resolution fails. Native hierarchy errors propagate;
an unresolved ancestry witness blocks decisions requiring complete ancestry.
Component ancestry follows native C3 order rather than a separate superclass
walk, and a failed member lookup never means an empty public surface.
An ancestry failure cannot reclassify a class as a function or another role.
Repair the candidate's declarations and consumer rewires, then recompute its affected
native facts before publication.
Restructuring overrides use the SDK's native input types. The existing module
admission exposes semantic capabilities to filters, and identity alternatives
share one injected default matcher.
Import capture retains one typed lookup keyed by native root, module and relative
level; it does not transport unused copies of the SDK's search roots.

Rope owns loaded frozen stdlib aliases through its existing extension cache and
`import_dynload_stdmods` preference. Its native module election preserves explicit
extension precedence and searches source resources, including the supplied folder,
before returning a frozen alias. A cached alias cannot shadow a source created
later. Live and captured projects consume that same SDK contract without copying
loaded module names into extension preferences.
Blocked-import sentinels in `sys.modules` remain blocked.

Import normalization treats exception targets and structural pattern captures
as local bindings. These names do not load a package facade or reintroduce an
unused import removed by `make check`.
Static facade imports group symbols and module reexports by their emitted
absolute owner. Module reexports retain their explicit same-name binding;
ordinary symbols keep their published names. The rename rule distinguishes
that static reexport from a changed local name in both runtime and
`TYPE_CHECKING` imports.
When one name is bound from different providers, the import-law election decides
the single binding (ADR-028 Decision 10) and rewrites the others. Only distinct
native identities that the election cannot reconcile fail before publication, with
both providers as evidence.

Layer-zero config/settings obey their own-namespace boundary in every lexical
scope, including `TYPE_CHECKING`. Private family assembly retains its declared
role and import-layer contract. Defaults, decorators and a comprehension's first
iterable resolve in their enclosing scope; a local capture cannot hide a provider
needed by another scope.

Binding snapshots elect providers from rules actually found by the scan.
Resolved-symbol and same-binding captures authenticate their complete consumer
source and carry requested member paths through local dependencies, reexports,
lazy publications and class ancestry. Module operations derive requested imports
from their authenticated source bytes through the same capture owner.
Unrestricted snapshot requests retain the complete closure, including inactive
import suites. Both scan and check use the same typed admissions and
authenticated snapshots.

Lazy-init planners keep native semantic objects and ancestry-receipt caches local
to each publication consumer. The authenticated structural index can be shared
with its original selection receipt, but an observation scope alone does not
isolate native caches. Each read-only consumer uses the existing `frozen_layout`
context to resolve its elected source and Python-path folders once during that
consumer's lifetime; source-consumption receipts and epoch validation remain active.
Declaration ancestry reads each class header from Rope's existing cached logical-line
index. It does not rebuild the module's complete statement models for each class;
payload-body admission still checks the full declaration body.
Decorator admission compares native names, preserving imported aliases and
rejecting shadowed declarations. Builtin descriptor wrappers compare their
underlying Python object by identity because Rope's lexical and imported builtin
modules can hold different wrappers for the same object.
Cross-consumer ancestry reuse requires an independently
captured complete dependency closure: sealing a scope after native resolution has
already warmed does not recover its earlier provider or negative-query reads.
Builtin classes have no source scope and are traversed without a source-receipt
cache key. A newly built package decision is not propagated as sealed evidence
before its consumption receipt has been issued.

Conform's initial lazy plan supplies the provider overlay consumed by facade
composition. When that composition changes Python sources, the final lazy plan
must observe those proposed facades, not reuse the baseline export decisions.
Original-file currentness alone does not prove overlay equivalence. Receipt replay
is restricted to its issuing source authority; changed-overlay reuse requires that
owner to prove the complete consumed effects, negative queries and export decisions
against the final candidate before retaining any package result. Until that proof
exists, retain final planning and measure its index, snapshot, package-decision and
receipt-verification costs through the existing generation profiling owner, without
raising deadlines or sharing native caches across source authorities.

Deriving candidate views must remain an operation of the existing authenticated
read owner. One original authority owns its physical files, import election,
directory inventories and negative witnesses. Each candidate owns immutable
declared effects, its semantic graph and the receipts it issues. Opening candidate
B must neither mutate candidate A's overlay nor reinterpret A's receipts under B.
The original issuer must still reject copied or foreign receipts. Added and retired
paths retain their original physical witnesses and candidate-specific query results.
Import roots introduced by declared effects are derived virtually by this owner;
their admission must preserve the same resolution as a fresh candidate binding.
They do not re-elect the physical authority or admit unrelated roots. An ordinary
same-effects consumer retains its existing election and source-folder preference.
The orchestrator injects this authority; it does not copy a source inventory or
merge a parallel path/text map. Final candidate planning, source-publication
verification and physical CAS remain required. This is the derivation acceptance
contract for a consumer's generation repair, not evidence that
the current API or generation already satisfies it.

### cProfile Thread Isolation and Performance Diagnosis

The sole clock implementation is the stdlib-only
`flext_infra._pytest.clock` owner. Public lazy exports retain
`FlextInfraPytestClock`; they do not require a duplicate root-level implementation.
The profiled-child transport resolves the top-level package spec without importing
its runtime, then follows every relative component of the configured clock module
to its Python source file. It loads that canonical file directly, retaining the
same signal callbacks, native interpreter profiler and publication behavior.
Flattening a nested module to a root filename is not a valid bootstrap route;
missing canonical source remains an error rather than selecting an older copy.

Fresh-import probe profiling executes its actual program through `runpy.run_path`
from one securely created temporary script, owned and removed by the transport.
The native `__main__` namespace and raised failures remain observable; the
transport neither evaluates code strings with `exec` nor suppresses security
findings. The existing profiling owner still captures the operation and signal
checkpoints.

The ordinary generation handler admits `settings.Infra.profile` around its actual
typed `codegen_generate` call. The shared profiler preserves the returned Result
and classifies failure from `Result.failure`, not its truth value. Its output uses
the existing Git report-evidence owner and publication-report path with a `.pstats`
suffix; native termination checkpoints and atomic publication remain shared with
command profiling. Disabled profiling performs the original direct call and creates
no profile. Capture measures the generation operation, not CLI startup, and never
certifies successful generation or replaces its first failure.
A failed operation's return value also survives a secondary profile diagnostic
write failure on closed or unavailable stderr. Profile finalization still fails an
otherwise successful operation; missing evidence never becomes capture acceptance.
Publication emits one stderr identity line containing the PID, publishing thread and
exact immutable raw path, without argv or credentials. Bind that line to the real
command receipt; mutable latest paths and unassociated older captures are not
performance evidence. Native temporary-file contexts own descriptors and staging
cleanup for both raw and text publication, preserving captured inode checks and
the original failure. Finalization also releases a successfully acquired profiler
when signal registration fails; a cleanup diagnostic cannot replace that cause.

The existing opt-in public CLI form is
`FLEXT_INFRA_PROFILE=true FLEXT_INFRA_PROFILE_OUTPUT=<file> flext-infra <command> ...`.
The console script and `python -m flext_infra` load the CLI directly. Only that setting
makes them load the profiler, which loads and runs the CLI inside one capture of the
whole command. The generated gen, mod, check and
tests recipes declare the destination through `FLEXT_INFRA_PROFILE_OUTPUT` (make
`generation_profile_path`, `modification_profile_path`, `check_profile_path` and
`tests_profile_path`).
The clock elects the immutable capture path and asks the report owner to prepare
its publication before creating directories, starting the profiler or invoking
the command. That preparation validates one report model. Finalization rechecks
the current paths through the report owner's single admission policy before
reading or rendering the same model; the captured operation may have moved its
directory. Nested operations join the current capture before this preparation
and create no additional report destination. When execution refuses a current
report path, its typed result carries the original exception; the CLI finalizer
propagates that cause through `unwrap()`.
The check route's captured checker child writes its own profile beside its gate
receipts. Profiling enters through the public `python -m flext_infra` CLI. Raw profiles,
including the existing clock's immutable per-invocation versions, remain in the
authenticated exact worktree Git control directory's report tree; they are not
copied into the source repository. The report reader admits a selected native
profile from that owned Git-control report root or the repository's `.reports`
tree, never an arbitrary external path. Already admitted repository profiles do
not require Git lookup; a selected Git-control profile requires the existing exact
owner authentication, whose original failure escapes without fallback or guessing.
Text output and pytest run receipts remain confined to the repository's `.reports`
tree. This is capture-only plumbing correctness, not performance optimization:
execution, deadlines, outcomes and gates remain unchanged. Report row limits affect
display only; all raw statistics remain retained. The parent owns real capture,
rendering and native-gate evidence; source alignment alone proves no timing gain.

Profiling has one owner per synchronous execution context. When the Make launcher
already profiles the CLI, the generation handler joins that capture instead of
starting a second cProfile instance. The outer invocation owns its artifact and
signal checkpoint; the nested operation keeps its exact return value and exception.
Direct CLI generation still owns its operation capture when no launcher capture
exists. This is profiling composition, not permission to skip generation work or
reuse an earlier source observation.

Selected capture delegates to native `cProfile.Profile` without callback wrappers
or thread filters. The recorded publishing thread owns the artifact; it does not
delimit the interpreter events collected by cProfile. Other threads, logging and
the productive workload continue unchanged. Native `pstats.Stats.total_tt` is not
the operation's external elapsed time or worker CPU usage. A ContextVar joins a
nested selected capture only on its publishing thread; an explicit capture on
another thread must acquire its own native profiler and fail when
`sys.monitoring.PROFILER_ID` is occupied, never join a foreign capture.

The shared stdlib-only clock starts the actual standard `cProfile.Profile` through
its native `enable()` operation. It does not replace monitoring callbacks, install
a thread gate or filter statistics after collection. Publication identity and
immutable capture bytes do not prove that the native caller graph is suitable
for causal attribution.

Tool ownership is exclusive and cooperative, as native cProfile already requires.
An occupied tool fails without cleaning up or mutating the foreign owner. This is
not protection against uncooperative direct monitoring-registry hijacks. Exceptional
partial acquisition preserves the first cause and reports any unrecovered native
state explicitly; it must never report a clean release it could not establish.
Disabled profiling does not probe monitoring capabilities.

Use the actual native `cProfile.Profile` directly. Its public `snapshot_stats()`
reads native `getstats()` into `Profile.stats` without disabling or flushing active
frames (`cProfile.py:54-91` in the managed CPython 3.13.15 source). A signal
checkpoint uses that primitive while capture continues unchanged: it is partial
completed-entry evidence, not full operation duration or proof that active frames
were flushed. Final publication disables the native engine first, then calls
`snapshot_stats()` for the full captured window. No session controller, segment
list, replay, aggregation, restart, re-enable or productive-stat clearing is needed.
Publication serializes the actual native `Profile.stats`, never a mirrored SDK
interface or manually populated Stats stub. Keep immutable invocation artifacts.
A final snapshot records capture completion, not operation success. A caller graph
that attributes unrelated stacks to each other cannot qualify a cumulative ranking
or select a performance repair. Native capture ownership alone does not establish
thread isolation. The parent must prove the actual `FLEXT_INFRA_PROFILE=true`
operation and report at the same root-loop scope, plus occupied-tool capability QA.
No Rope or staged-package optimization is authorized by this profiling repair.

Diagnose slowness from the actual immutable cProfile artifact before changing the
implementation. Queue or lock waiting in a parent identifies a native execution
boundary, not the supplier algorithm's cost; obtain the supplier's own profile when
that distinction matters. Follow measured callers to their canonical owner, preserve
the full source/receipt/invalidation contract, and compare the same productive work
after repair. Raising deadlines, dropping the final candidate pass, weakening source
checks, adding cross-authority caches or replacing runtime with a smaller workload
does not establish a performance correction.

The packaged `Infra.codegen.toolchain.uv_override_dependencies` declaration owns
the Rope reference consumed by generated project metadata. It names the fork's
`dc-use` branch, never a commit, so every `make upg` moves consumers to the
newest Rope and `uv.lock` records the commit. A supplier repair reaches
consumers once it is integrated on `dc-use` through that supplier's native
lifecycle. Generation projects the declaration, upgrade resolves its native lock
and setup installs it; these operations remain separate.
Confirm the installed Git provenance before attributing a new generation profile
to the supplier repair.

The cProfile report retains native callers for its bounded hot-function selection in
addition to the selected repository's source callers. A workspace operation can spend
its time inside a declared provider repository or the standard library; source-root
filtering must not hide that caller chain from diagnosis. Both views use native pstats
and the same complete immutable profile, without running or reconstructing the workload.

Render a recorded pytest run through the public `validate cprofile-report` command,
passing a captured profile and its paired `.pstats.json` as `--run-receipt`. The
report owner authenticates the run context, selection and profile digests and elects
all captured workers from that run; an anchor profile does not select tests or omit
workers. Ordinary report ordering and row limits come from the pytest policy
projected into Make. An explicit diagnostic invocation may expand the public
report limit to expose installed-provider call chains; it changes only the printed
rows, never the capture, test selection or deadlines.
Render after the original operation has retained its native outcome, and keep
that first failure if diagnostics also fail. A missing or corrupt capture is a
reporting failure, never a successful measurement. Diagnostic rendering does not
select another capture or rerun the workload.

The standard Make operations admit the same opt-in setting:
`FLEXT_INFRA_PROFILE=true make mod`,
`FLEXT_INFRA_PROFILE=true make check` and `FLEXT_INFRA_PROFILE=true make tests`
(each pytest child also profiles into the pytest policy's process directory; the
incremental selection narrows the run to the affected tests).
`settings.Infra.profile` defaults to false; it never selects a different operation
or changes source admission, target scope, publication or native failure handling.
The recipes use the existing shared CLI profiling transport. Their report paths
come from `Infra.codegen.make.generation_profile_path`,
`Infra.codegen.make.modification_profile_path`,
`Infra.codegen.make.check_profile_path` and
`Infra.codegen.make.tests_profile_path`, bound to the selected `PROJECT_ROOT`,
not the caller's working directory. Disabled capture retains the direct CLI call
and creates no profile. There is no common profiling verb or legacy alias.

`make mod` reports every stage with its duration (rule planning, campaign seed,
joint candidate planning, publication, catalog and import-law verdicts). A
focused selection whose scan has no actionable finding, claims no semantic phase
and declares no rename has nothing to plan: it goes straight to the fixed-point
verdict, and an empty publication is never rescanned. The runtime import graph
is read from the run's Rope model and kept in memory for that run only; no
persistent fact store backs it. The generated-rule rendering cache digests the
project's own sources together with its FLEXT dependencies, so a source edit
renders the generated rules again.

A project opts into service isolation with `Infra.tooling.import-law` in its own
`config/tooling.yaml`. `pending-services` lists service names and `pending-tests`
lists project-relative test modules that still import outside the law; an absent
list leaves that surface unjudged. An unlisted service may import settings, config,
base, the facade families, the letters `c t p m u r s e h x`, public FLEXT roots and
the standard library; a test may also import the project's `api` and `cli`. `x.py`
and `_x/` are one service. The verdict follows lazy exports to the module that owns
each name and includes type-only and function-local imports. A listed entry that
already obeys the law is a finding, so the lists only shrink.

Make transport capture starts after settings admission and transport imports; those
startup costs and Make/environment preflight are outside its raw statistics. Child
process waits are parent wall time, not child CPU or evidence of child hot functions.
Native compiled-module election reads each distribution's declared metadata. For
PEP 376 records, the standard CSV reader selects extension paths before checking
their existence through `Distribution.locate_file`; unrelated package files need
no filesystem probe. Other metadata formats retain `Distribution.files`. Both
routes preserve the complete provider population, extension-suffix ordering and
actual file-existence admission; metadata optimization never trusts absent files.
Snapshot source ownership elects the nearest governed ancestor from the existing
authenticated member set. It walks each source's ancestry once instead of expanding
that ancestry for every member; the deepest-owner result, outside-member refusal
and complete source-state, content and digest admission remain unchanged.
Candidate input-layout election reuses nearest-owner results only for sources
sharing one parent directory in the current invocation. It retains every source
observation and its authenticated witness; it does not cache bytes, resolve a
different path, cross a nested project boundary or survive the invocation.
Pydantic warning and exception classes are native Core `c` facts. Fresh-import
probes and their emitted child programs use that same owner, preserving the SDK
warning identity, error filter, source note and re-raise. A new warning observation
does not authorize a direct Pydantic dependency in Infra or a relaxed supplier gate.
SDK annotation-owner repair authenticates the source protocol facade and its native
ancestry before considering any member. Existing authored protocol members retain
their identities. Destinations come from the declared narrow SDK bridge, including
its actual native member bindings; an unavailable first-party model projection is
never replaced by a concrete model merely because its spelling matches.
Retain the existing immutable raw captures and termination checkpoints, rendering
them only through the public `validate cprofile-report` owner. Bind evidence to the
actual source, runtime, configuration, command and selected scope; an interrupted
capture is incomplete failure, never successful modification. The active Make
deadline includes startup, preflight, lock waits, children and termination within
sixty seconds. Reserve termination time inside that bound and use an enclosing
deadline when the native operation has none; do not allocate a fresh budget to
each stage. Capture repair alone proves neither a timing improvement nor a green
generation, modification or gate result.

Rendering and filesystem preparation preserve their original exceptions and
tracebacks. Publication returns the existing atomic writer's typed Result
directly, without rebuilding its success payload or failure metadata.

The transport delegates directly to the single native capture owner. Existing
run receipts remain with their producer; there is no separate command-context
model, writer or receipt-admission branch. An older capture without a receipt
remains unbound. Preserve its raw, native failure and declared installed source;
neither inferred settings nor post-capture source hashes authenticate its epoch.

Caller edges that attribute YAML parsing to queue waits or native locks contradict
the actual call contracts and cannot justify a latency optimization. Preserve the
raw and its native caller report, repair the collector owner, and obtain a new
capture from the correctly delivered source before attributing causal costs.

Within one package decision, module export policies receive the already elected
package layout. An authenticated empty export inventory terminates that module's
export planning before policy resolution; it does not synthesize aliases or omit
the original source observation that proved the inventory empty.

Native source-folder enumeration excludes runtime cache artifacts already
classified outside the source epoch. Otherwise an authenticated directory listing
can retain a bytecode-cache name after the physical cache disappears, and Rope's
child-resource lookup fails before source verification can run. The physical
directory-membership receipt remains strict: cache removal still invalidates that
receipt and is handled as source-epoch drift, not silently accepted.

Internal transport preserves existing typed instances, including immutable physical
observations, by reference; consumer selectors do not clone them for every probe.
The canonical receipt owner merges consumption once at the boundary, preserving
identity, negative queries, membership, symlink and physical-alias checks. Construct
the final model once, at the owner where all its real fields are available, rather
than constructing a partial result for later completion. `model_copy(update=...)`,
dumps followed by revalidation, `model_construct` and custom clones are not internal
transport mechanisms and cannot replace that ownership. Reuse `c/t/p/m/u` with `r`
and canonical defaults; closed domains use `c.StrEnum`, while free-form text stays
open. Type narrowing and redundant conversions are not transport mechanisms.
Conflicting observations still fail.

### Runtime Verb Costs Measured 2026-12-12

Measured on a 4-vCPU host at load 4.8 to 7.9, in a superproject worktree whose
flext-infra (f4955853a4) and flext-core (150a35cdc) were at their `0.12.0-dev` tips,
and in a consumer application worktree at `origin/dev` bound with
`make setup FLEXT=<worktree>`. Wall times at that load are indicative only; the
process counts come from `strace -f -e trace=execve,chdir`, with one count per child
PID and the failed `PATH` probes excluded, and do not depend on load.

| Operation                                 | Wall   | Dominant cost                                                            |
| ----------------------------------------- | ------ | ------------------------------------------------------------------------ |
| superproject `make setup`, fresh worktree | 33.1 s | uv sync of 32 members, hook refresh per member                           |
| consumer `make setup`                     | 43.1 s | uv sync and editable rebind                                              |
| consumer `make setup FLEXT=<worktree>`    | 51.9 s | editable rebuild of 7 FLEXT distributions                                |
| consumer CLI `--help`                     | 3.9 s  | import: flext-infra `c/t/m/u` 1.2 s, consumer `m` 0.8 s, flext-cli 0.4 s |
| consumer status command                   | 9.8 s  | 424 Git/forge processes, import 3.4 s, consumer `api` 1.4 s              |

Import findings (cProfile and `-X importtime` of the consumer CLI `--help`): every process
that touches a flext-infra letter builds about 2,300 Pydantic classes
(`collect_model_fields` 1.5 s of profiled time). The generated
`FlextInfraConstants.Infra` composes `FlextInfraConstantsCst` and
`FlextInfraConstantsPytest` into its eager MRO, so reading `c` imports libcst
(0.32 s) and pytest (0.06 s), despite the Cst module's documented deferral and the
no-pre-discovery law.
LibCST was retired after this measurement (ADR-028 Decision 17).
The config-receipt recorder, which flext-tests now owns, imported
pytest-testmon at module import. These are generator-owned; their repair belongs to
the lazy-init and facade generator.

Worktree registry: `git_list_worktrees` previously ran seven Git processes per
storage-only primary row (common directory, Git directory, top-level, Git and common
directory again, `gitdir` backpointer, inside-work-tree). It now reads each fact
once: one `rev-parse` for the caller's common and Git directories and one for the
primary checkout's work-tree flag, top-level, Git and common directories. The
backpointer and the optional `core.worktree` read depend on those answers and stay
separate. The consumer status command over the 40-checkout FLEXT family drops from 424 to
301 processes; repeated same-directory commands drop from 101 to 38. The remaining
repeats are 30 `git status --porcelain=2` spawned internally by one
`git submodule status --recursive`, and paginated forge queries.

Submodule paths: `git_submodule_paths` (consumed by a consumer application's lane ports
and the workspace-discovery scanner) previously ran `git submodule status --recursive`
only to read paths. On the 31-member superproject that spawned 32 `submodule--helper`
processes plus a `git status`, `rev-parse` and `describe` per member: 85 processes
and 0.68 to 0.90 s (0.90 to 1.27 s under `strace`) at load 2.5 to 4.6.
It now reads the index gitlinks with one
`ls-files --stage -z` and maps them through `.gitmodules` with one `git config` per
visited repository, descending only into initialized, unconflicted members that
declare their own `.gitmodules`. The same call takes 6 processes (the interpreter,
three GitPython `git version` probes, `ls-files` and `config`) and 0.016 to 0.021 s
(0.020 to 0.063 s under `strace`).
The facts are unchanged: a path is reported when its checkout carries `.git`, an
unmapped gitlink fails as `git submodule status` fails, and the order is depth then
text. `tests/unit/test_infra_git_submodule_paths.py` compares the result with Git's
own recursive status on a real nested superproject.

Small-project conform (`codegen conform --scope self --mode apply` of the
packaged-data wheel fixture, one package with five facade families): a conform
called in-process by a test enters no host admission queue. `codegen conform` is
not an admitted route under ADR-032 (only `codegen generate`, `refactor mod` and
the `workspace check/tests` routes are); the stage the logs call `admission` is
candidate admission (normalization, staged preview and the fresh-import probe).
Each conform spawned 265 processes. Two of the repeats are now read once:

- The Git source inventory of a scope (`git ls-files --cached --others`, with
  its work-tree probe) was read for every discovery bound to the run's native
  project: 24 inventories for two scopes. The native project answers each scope
  once per frozen read-only pass (`source_scope_inventory`), beside its frozen
  module elections, and reads again after `rescan_sources` starts a new physical
  epoch. Discoveries without a bound project still read directly.
- A new file's Ruff normalization listed E501 rows explicitly and then ran the
  destination's lint selection only to look for E501 again. When the explicit
  listing reported no row for the returned bytes, the second run is skipped; a
  rewrite of existing bytes reuses the codes of its original bytes instead of
  reading them twice.

Measured over nine interleaved conforms each (host load 8 to 9, 4 vCPU): 265 to
212 processes per conform, child CPU 1.88 s to 1.57 s and in-process CPU 6.11 s to
5.88 s. Wall time at that load did not move measurably (10.5 s both): the in-process
remainder dominates it. Its largest parts are the facade projection (Rope inference
of the external providers' class bases for each of the five facades, about 3.5 s
wall), the protocol model projection (1.2 s), template rendering (1.1 s) and the
admission-stage Ruff normalization, which still runs three passes per new file.

### Candidate File-Effect Composition and Constant/Model Normalization

The exhaustive-enum contract action resolves each reference through the installed
Rope source-binding index's token context, including class headers and shadowed
aliases. Structural class scopes establish field ownership; they do not replace
the token's binding environment. Annotation payload protection uses absolute spans
from the authenticated complete module, observed once per invocation alongside
references and statements. All domain/default proofs precede candidate import views.

Candidate file-effect admission reports duplicate destination paths with bounded
producer ownership, original and desired byte digests, modes and tracking metadata,
never source payloads. This diagnostic consumes the declared plans already in memory;
it does not reread physical files. A duplicate is not proof of a sequential producer
chain: composition must authenticate that chain and retain its original physical CAS
witness before admission. Independent competing desired contents remain failures.
Managed generation and documentation can independently declare the same unchanged
`pyproject.toml`. Before normalization, their shared file-plan composition owner
coalesces only effects with equal project, complete original source state (including
lexical source metadata), ownership, policy, tracking, index witness, desired bytes
and desired mode. It retains the first original witness by reference and unions
tracking dependencies in producer order. Hash equality alone never admits a plan.
Only explicitly ordered, source-derived projection composition may advance desired
contents; independent documentation effects cannot claim that lineage.
Every mutable candidate index stages declarations through that same composition
owner before replacing an entry. Ordered stages may advance desired bytes and mode,
but never original witnesses or publication authority. Peer declarations, including
same-depth domain moves, compose unordered before joining the ordered candidate;
different peer effects conflict. Semantic seed edits retain preceding declared-plan
metadata through the canonical semantic-edit conversion. Only genuinely absent
sources use the creation path.
Semantic publication normalizes the composed file changes once. Candidate validators
consume that same admitted change tuple, and publication passes it by reference to
the existing normalized-file publisher. Validation must not discard the accepted
bytes and normalize the original plans again. Input verification, containment and
publication leases remain owned by that publisher; no cache or second candidate
representation replaces those checks.
When complete generation invokes documentation, it supplies the composed managed
file plans to the presentation-metadata producer. That producer projects the locale
leaf from the candidate's desired bytes, not the physical pre-generation manifest,
and retains the original witness, publication metadata and dependencies. Only these
explicitly derived metadata effects join the managed plans as an ordered phase;
independent rendered documentation effects retain strict identical-effect admission.

Repository rendering owns one assignment-validated `CodegenRenderInputs` state
per planning operation. Its static target, workspace, codegen policy, artifact
snapshot and branch references are read-only; only planned requirements and the
resolved tooling context advance. No state is shared between repository workers.
An unchanged tooling derivation returns that same state and original tooling
receipt, without a second template pass. Changed tooling replaces only that
state's tooling reference. File plans retain their original source witnesses;
configuration and durable publication receipts remain frozen. These are ownership
contracts, not runtime acceptance.

The census refreshes its Rope inventory after constant-consumer publication and
declaration removal, before collecting the resulting report. Deleted or added
initializer projections must be reflected in the source inventory it reads.

Constant source discovery is separate from consumer orchestration. Native import
provenance,FlextInfraUtilitiess, assignment identities and inert literal discovery
belong to `FlextInfraUtilitiesSemanticConstantSources`, exposed only through the
consumer facade's `ConstantSources` class binding. Project-owned native
`ownership_transfer` contracts in the constant-consumer phase authenticate
the existing method identities and all receivers before retiring their original
declarations in the same candidate; there are no forwarding methods, manual cuts
or module-cap exemptions. Consumer orchestration retains its shared consumption
receipts. A flat facade constant can retire only at one explicitly published,
equivalent authored component declaration; its complete value and native type
identity must agree. Declaration retirement and consumer rewrites share one
authenticated candidate. Layer-zero modules retain their configured runtime roles,
and generation still rejects genuinely mixed scalar/class facades.

The same ownership-transfer candidate admits native PEP 695 alias declarations
through Rope's existing alias binding and assignment-layout queries. Alias values
remain lazy and are not inferred to establish ownership. A parameterized alias
requires native parameter-definition proof; a transfer without that proof is refused.
An exported compatibility assignment may retire only after its direct native value
binding resolves to the declared destination. Assignment expressions with effects,
ambiguous writes and local-function bindings are not retirement candidates. Native
consumer, quoted-annotation, import and export completeness checks remain mandatory;
no source scanner or alternate publisher participates.
For wildcard consumers, alias relocation checks the provider's native public
bindings when it has no module export declaration. A read of a declared
export list can change or escape the list, so the declaration alone cannot
prove that it excludes the relocated identity.

Installed-distribution import metadata supplies candidates, not executable facade
providers. Provider election resolves each candidate package initializer through the
same native source project and reads its declared lazy aliases with the existing
lazy-binding owner. Only that source declaration establishes a public facade family.
Ordinary libraries, extension modules and metadata names without a package initializer
do not become providers. Classification never imports arbitrary dependency packages;
native source-read and declaration failures retain their original cause.
Before facade model-owner validation, generation may repair exported singleton
model entities declared directly in model-family modules through the existing
class-nesting engine. This bounded entry uses
the authenticated candidate's repository workspace and native model ancestry;
it does not run helper promotion, family flattening or unrelated nesting. The
entity retains its name, bases, fields and methods inside a same-named namespace
holder. Native identity consumer rewrites and structural edits join the shared
source plan with their original CAS witnesses; generated consumers remain excluded
and are regenerated after rebinding. No intermediate publication, parallel project
model or recursive public operation participates. Runtime acceptance remains with
the coordinator's serialized generation and gate cycle.
Fieldless namespace declarations are not singleton entities merely because they
inherit a model preset. Before wrapping, the same semantic owner proves that the
declaration contains only nested payload models and inert documentation, has no
decorators, class keywords, type parameters, fields, configuration or methods,
and directly inherits the exact native canonical arbitrary-types model preset.
The existing wrapper consumer census must prove no constructor, type, base,
value or inherited-member use, including quoted annotations. Only then may its
incorrect model ancestry be removed. Arbitrary custom bases are never discarded.
A plain holder containing that same-named, otherwise pure model namespace is
recovered by the existing identity-bound wrapper promotion and source-region
unwrapping machinery, without prefixing or copying the nested payloads. All
payload declarations, defaults and subtype relationships remain unchanged; the
facade regains those members through canonical holder MRO. Real entity uses
block promotion, and field-bearing singleton entities retain their nesting rule.
The existing seed owner rebinds its authenticated source view between private
repair epochs until no source edit remains, retaining original file witnesses
through every epoch and rejecting repeated nonconvergent candidates. Namespace
normalization and real entity nesting therefore complete before facade validation
in one unpublished candidate, even when both shapes occur in one repository.
Selected model-facade planning restricts declaration repair to its admitted package
while retaining the repository's authored consumer population; selecting another
family does not schedule model repair.
Family discovery returns textual catalogue letters; singleton admission compares
their values, not object identity with the facade-family enumeration. This
selection precedes native model-ancestry proof and never replaces it.
The rule catalogue belongs to the elected repository root, not the physical Rope
workspace root that an attached member shares with its containing workspace.

Typing-alias relocation plans the declaration, destination and consumer changes
before one protected publication. Explicit imports retain their lexical scopes
and local bindings. Unsupported references, ambiguous bindings and uncertain
star exports reject the entire move before publication, including creation of a
previously absent destination. Wildcard imports from an enclosing package use
the declaration in its package initializer and compare public export identities
with the selected aliases. Quoted type expressions participate in semantic
identity checks; ordinary strings, `Literal` values and `Annotated` metadata do not.

Parent lookups share one canonical owner: the family-leaf `rope_ast`
`ast_parent_map`, keyed by child node id with native AST-node values. The leaf
imports nothing from the rope family, so runtime members load it at module top
level and analysis members inherit it; per-module `ast.walk` parent-map
constructors and deferred family imports are consolidation defects. Consumers adopt
the native identity-keyed contract instead of retaining a private key shape. Module
relocation compares quoted-annotation scopes through one lexical identity map
(ancestry, native kind, AST kind, name and same-name sibling occurrence), not
positional correspondence; Rope's cached synthetic comprehension scopes are
excluded by their native AST identity, and every declaration, ordering, capture
and module-identity change still fails the move.

### Lazy Initializer Ownership and Transaction Failure Recovery

When `Infra.codegen.repository.project.namespace_scan_dirs` is nonempty, lazy
initializers and Ruff's `known-first-party` folders belong to those roots, the
standard `Infra.source_scan.roots` and declared repository namespace packages;
`u.Infra.declared_namespace_roots` is the single owner of that admission. The
namespace roots stay implicit. Elsewhere the planner removes only marked
generated initializers and preserves authored files. An absent or empty list
keeps all indexed roots eligible. Rope still indexes scripts in data
directories for analysis, and the gates still lint them.

Lazy initializer planning publishes only explicit exports of a package's direct
declaring modules. A child's `__all__` never adds symbols to an ancestor
initializer, regardless of the family, source tier or directory depth.
`child_packages_for_lazy` records importable direct child packages as metadata;
it does not authorize reexports. Explicit facade letters and inherited serving
contracts continue through the existing letter election. Authored initializers
retain their declared publications and content.

Import normalization reads the planned initializer when deciding which
publication survives. The retired route identifies the original owner, and
the native resolver proves that the destination exposes the same binding.
The initializer and its consumer rewrites publish in one transaction.

When facade composition needs to add a nested domain class, it expands an
inline class body into an indented suite before appending the domain class.
The original statements retain their order and remain in the outer class.

Generated initializers publish through `flext_core.lazy.install_lazy_exports` and one
`_LAZY_IMPORTS` map. The first access to a name imports the module that owns it and
stores the value in the package, so the next access is a plain read. The map is the
generator's output contract: the `flext-infra` lazy-init planner writes it in
`make check`, and nobody edits it by hand. An initializer publishes the real object
only; a name listed in `c.Infra.LAZY_REMOVED_NAMES` fails generation.

Facade inheritance never treats the package currently being planned as its own
parent. Its direct modules have already elected its local publications; reading
that package's previous generated initializer would reintroduce retired exports.
Other packages still inherit from this root through its completed plan. Missing
bindings in authored declaration owners remain errors, not optional exports.

A facade part follows the root ADR-018 composition law. A base
that another package's generated initializer publishes is shared as
`(package, export)` exactly as the source imports it, whether the source names the
class or its published letter. The route comes from that package's generator-owned
plan in the same run, or else from the generated initializer that the project's
module finder elects, searching the project's source folders before its python
path, read without import. The facade walk stops at such a base, because the
publishing package's own plan decides its parts, so workspace, standalone and
consumer runs select the same parts and render the same initializer. A base that is
neither a class of its package nor published by a generated FLEXT initializer, such
as a builtin or third-party class, fails generation by name. So does an in-package
base flattened after such a route or derived from one, because the flattened order
could differ from the real MRO. A module-less ancestor directory receives its
initializer unless the project declares it a repository namespace.

Lazy initializer planning keeps facade exports lazy. A version metadata export
whose name collides with its child module uses the existing eager-dunder contract:
the scalar is bound before lazy installation and omitted from the lazy map. Public
export traversal must not replace that scalar with the imported child module.
Initializer ownership is elected from actual content and the accepted generator
markers. Absent or empty initializers and explicitly marked projections may be
generated. A shell containing only documentation and future imports is derivable:
the existing native syntax facts prove that it has no executable publication.
A nonempty authored initializer with loaders, declarations or constants is retained
in full; its public exports remain part of discovery. Custom facade planning first
seeds derived export plans into its declared-source cohort, then converges facades
and exports over that same authority. It does not publish a bootstrap initializer
or replace a missing upstream publication with a private import.
The lazy planning report records `ownership=authored`, `disposition=retained` and the
existing RETAIN action. Publication reelects ownership from the current target before
its single write, so a later authored replacement is retained and is not counted as
a generated file. No directory-name exemption list selects this behavior.
Initializer planning honors same-run facade parents before their inheriting
packages. A parent initializer being generated in the same run supplies its planned
export set on the first render, including when its checkout path sorts after the
child's. Unrelated packages retain the existing bottom-up planning preference.
Shared input snapshots document the planner's inputs; later source edits do not
invalidate an entire generation. Directed validation checks the actual generated
targets rather than comparing every source with an earlier workspace snapshot.
Each repository plans once against one original source epoch. A source that
changes while it is being planned fails verification and raises its original
exception; there is no in-process successor, receipt adoption, conflict
classification or bounded re-plan. The repository outcome records that exception
and no files, and generation is rerun with `make check` once the sources are stable.
Changed external member dependencies are source inputs, not exclusions.

Repository generation plans treat malformed source as a failed input. The
direct-module export collector propagates the original native syntax exception;
an elected source that cannot be parsed is not an absent publication. Candidate
election, not a parser-error handler or a later convergence pass, decides which
module sources participate. The planning report at `.reports/codegen-plan.json`
under the worktree's Git directory
(never the source tree) records each selected repository's
outcome, exception type and original traceback. Generation reports failures at
their affected files and retains successfully generated files. Changes made
outside the generator do not authorize restoration of earlier workspace bytes.
Transaction recovery and public `abort_locked` consume native `p.FailureLike` values,
not error strings. A successful result is rejected before journal inspection or cleanup;
an empty failure remains a failure. The initiating exception, error code and metadata
survive recovery, while `cleanup_error`, `recovery_context` and exception notes record
secondary diagnostics. A validator's `ok(False)` is an explicit publication rejection,
not a native failure whose metadata may be reconstructed from its message.
Lazy binding discovery parses package initializers only, so unrelated malformed
consumer code cannot invalidate an otherwise valid declaration projection.

Text codemods validate replacement Python before publishing any planned writes.
An invalid replacement returns a failed result carrying the original `SyntaxError`,
including its filename and source text. The complete batch remains unchanged.

## Check gate partitions

### File Gate, Type Diagnosis, and Stage Partitioning

The public `flext-infra check run --file` route selects a literal
repository-relative path through the existing typed request, never bare analyzers
or a second gate engine. Selection rejects empty, absolute, traversal, missing,
non-Python and symlink-component paths before creating reports or invoking tools.
Only the literal file reaches each gate's existing `check_files`; no mutation is
permitted.
The caller selects registered gates through `RunCommand.gates` and `resolve_gates`;
no separate gate vocabulary or configuration is introduced. The route requires
explicit `--gates`, never silently falls back to whole-project gates, and rejects
unknown names before scanner execution.
Every selected gate retains its native diagnostics and verdict; failures, missing
tools/configuration and malformed reports remain blocking.
Codemod uses its elected, staged provider configurations and native report owner.

A project finding is an operation result, not an engine exception. Independent
registered gates continue in declared order after a failed verdict, including
repair operations; only an explicitly selected fail-fast contract stops that
sequence. The combined result remains unsuccessful and retains each native
diagnostic. A repair selection is validated for supported operations before its
first effect. Unexpected engine exceptions retain their original traceback;
continuation never catches or normalizes them into findings or success.

The Make-engine stabilization scope covers dispatch, report fidelity, execution
boundaries and measured performance. Local project violations are inputs to that
engine validation, not an instruction to repair their application code or weaken
their gates. A truthful nonzero project result can prove engine behavior while
remaining a failed project acceptance result.

Persistent analyzer caches are namespaced by the selected physical project root.
Their allocation does not parse packaging metadata or require `[project].name`;
Ruff also supports tool-only configuration, as its
[native configuration contract](https://docs.astral.sh/ruff/configuration/) documents.
The cache owner derives one deterministic digest from the resolved root, with no
metadata-name route or fallback. Native tools retain responsibility for their input
diagnostics. Packaging operations still require their own declared metadata.

The former bare `typos` hook existed only in the Make recipe, help and tests,
always under `|| true`. This branch declares no canonical typos runner,
configuration or provisioned toolchain capability. Removing that ownerless
best-effort advertisement removes no supported acceptance capability: it never
contributed a truthful verdict. Registered rule diagnostics remain unchanged;
no dictionary, installation, provider or suppression replaces the hook.
The file check remains bounded; request `make check-full` when the active
acceptance requires complete checking.

Trailing comma layout has one owner: Ruff's formatter. The tooling SSOT records
the removal of redundant `missing-trailing-comma` (COM812) lint enforcement using
its official rule name and rationale. This must be regenerated before runtime
validation; changing the SSOT alone does not update existing projections.

Selected functional gates remain blocking. `make check` fails when the selection
contains no projects or when a selected project has no `pyproject.toml`; no project is
skipped silently.

The retired type-check and type-mod Make subverbs, including their former
member-Makefile dispatch examples, are historical interfaces. Use the active
root's selector-free `make check` for declared Pyrefly validation and native
reports, and `make mod` for the existing semantic transformation pipeline.
Missing declared coverage is repaired at those owners, never by reviving a
subverb or manually selecting a member Makefile. The native engine verifies rule
fixtures, resolves bindings and repeats safe rewrites to its fixed point.
Source models and protocols own the resulting contracts: consumers pass
declared state models directly, and field defaults remain visible to both Pydantic
and synthesized constructors. Required private attributes use their annotations;
attributes with actual defaults or factories retain those declarations.

Local runs, CI, and hooks derive their gates from the same active set and from
each gate's declared stage (`c.Infra.GateStage` in the registry row, or `stage` on a
`make.project_check_gates` entry); no hand-kept gate list exists. Phase selection
comes first: primary uses `make.check_prerequisite_gates` in every context.
For complete checking (`make check-full`), the local or unset CI context selects
the complete active set, the CI context selects `make.check_gates_ci`, and the
commit context selects `make.pre_commit_check_gates`. Ruff and
Pyrefly are the only Python analyzers: Ruff owns formatting and lint, Pyrefly
owns whole-program type analysis, and no second type checker runs beside them
(operator order 2026-11-13, `ag-6w7a`). Ruff uses one shared external cache
(`u.Infra.ruff_cache_directory`) and keys its own entries by its version and
package root inside it; FLEXT adds no namespace of its own. The commit hook
first provisions the checkout with `make setup`, then runs the workflow's primary
check with `make.ci.pre_commit_value` through that installed engine. The generated
workflow hooks set `pass_filenames: false`: their checker receives the selected
repository, not a file list. The commit workflow runs no tests, convergence or
complete conformance/documentation phase. Native Markdown gates retain their
declared foreign projected-block contract when selected through the checker;
a raw `rumdl` invocation does not replace it. When enabled, the generated pre-push hook
drops inherited `CI` and runs the workflow's primary check once, then the
incremental tests; CI runs setup, the primary check and the fast tests, without
external infrastructure or Docker (operator decision 2026-11-22). The local
workflow retains the complete check and test steps for acceptance that requires
them. Every gate blocks in every context that runs it; there is no informative
or advisory gate.
Conflict detection uses the canonical Git inventory, including unpublished files,
and the shared merge-control classifier. It reads literal source-link targets without
following them. Every finding, including a native warning, blocks approval while its
original severity remains in the receipt.

Generated hooks and the CI workflow project `make.workflow`. CI invokes its
separate approval verbs in their declared order; it never substitutes the fast hook
for approval, and no verb requires
a clean or unchanged tree. The configured CI token selects the blocking CI gate
partition. Audit is read-only conformance and installed-lock provenance, not
generation or a dirty-tree check; legitimate staged changes are not rejected simply
for being staged.

### CI Setup, Early Bootstrap Receipts, and Git Reference Migration

CI setup reconciles the owned physical environment through locked, noneditable
installation, including an existing venv. Root CI checks out declared members
before installing the composed workspace lock per
[ADR-030](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/030-member-locks-composition-upg-guard.md);
member and standalone CI retain their own committed member lock and project contract.
The CI token does not replace native source
declarations or select a synthetic resolver. Only explicit upgrade resolves or
writes locks; setup preserves the first install error without another lock mode.

After installation, local setup authorizes the published `.envrc` with native
`direnv allow`; CI skips that authorization. Setup never renders, compares or
repairs environment files: `make check` verifies environment provenance and
projection drift, and local `make check` owns regeneration. The repository batch
utility accepts an explicit `all` or `self` scope. Git declarations own discovery
order, and each operation runs serially through its original validator or consumer.
Missing required roots remain failed inventory entries. Explicit Git management,
repository code-generation and read-only policies determine applicability; inapplicable
entries retain their reason and receive no successful native outcome. Independent roots
continue after a returned failure, and the original first failure remains the command
result. The batch utility publishes typed receipts in the invoking root's
`.reports/setup-operations/`, including a valid standalone scaffold before Git
initialization. Each receipt records actual roots, execution, native outcomes,
returned paths and central issues. Publication uses the native atomic file owners
and verifies the observed bytes and mode. Refactor evidence keeps its separate,
Git-owned journal; batch validation does not acquire that prerequisite.

The original tool bootstrap also publishes the elected operation report before
Python or the installed Infra CLI is available. Its shell EXIT handler records
the observed Git candidate, native exit status, reached bootstrap stage and
explicit completion. The rendered report schema comes from the same Pydantic
model; the runtime substitutes only validated scalar facts. Root and scope `.` in
this early receipt resolve against the repository containing the report, rather
than the invoking workspace's current directory. An interrupted bootstrap reports
only that attempted root, with no invented member inventory or effect paths.
Report transport errors preserve an earlier native failure and turn an otherwise
successful operation into a reporting failure. CI uploads this structured receipt
on every outcome without exporting command payloads, environment values or logs.
Authentication admission runs inside this same bootstrap after its report
handler is installed. The original credential failure therefore publishes its
native exit status and `network-auth` stage before tool provisioning starts.
Source archives without Git metadata retain a null candidate and the original
Git read status separately; metadata absence does not add an installation
prerequisite or confer eligibility for a candidate attestation.

Explicit Git reference migration precedes a consumer's dependency resolution.
Run the current tool owner's root Make operation with all four explicit inputs:

```bash
make -f "$TOOL_MAKEFILE" upg-sources \
  SOURCE_ROOT="$CONSUMER_ROOT" SOURCE_URL_PREFIX="$GIT_SCOPE_PREFIX" \
  SOURCE_REF_FROM="$RETIRED_REF" SOURCE_REF_TO="$INTEGRATED_REF"
```

The dispatcher uses the current elected tool environment and passes the typed
reference triplet to the existing `deps modernize` owner. It does not depend on
the consumer installing a newer Infra before repairing its own references.
Missing inputs fail rather than selecting an implicit target. The URL directory
prefix selects the authorized source owner; the old reference selects only the
retired explicit reference. This mode preserves original URL transport,
subdirectories, extras, markers and unrelated version constraints, including
native UV and Poetry source selectors. It retains the consumer's TOML layout,
integration branch and build backend, without running FLEXT architecture or
runtime-floor phases. A partial request fails before writing; `--check` audits
the same transition without mutation. The consumer's own `make upg` then owns
resolution and lock publication.

### Testmon/Toolchain Caching, SSH Gate Receipts, and Smells Enforcement

The ordinary `tests` operation uses incremental Testmon selection
([ADR-029](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/029-always-working-one-complete-cycle.md)).
The explicit `tests-full` operation executes the applicable suite once and records
dependencies in Testmon without an incremental pre-run. The declared execution
context determines which markers apply to each operation.
The incremental database is Testmon's native `.testmondata` at the checkout root,
ignored by `.gitignore`. The runner binds Testmon to that path for selection and
execution, even when pytest discovers a nested configuration root. The same
path goes into the run receipt and SQLite integrity inspection. The runner
discards an inherited `TESTMON_DATAFILE` value.
A declared `TESTS` selection runs exactly its entries once and records them in the
same database. It uses the full execution mode with per-item deadlines, including
for its declared slow tests, and keeps the configured suite deadline.
No empty marker phase is invoked or converted to success. Zero execution is accepted
only as an integrity-checked cache hit with complete inventory/deselection accounting.
The SQLite owner checkpoints and checks the integrity of that database before
and after the run.
The installed toolchain identity includes the full package version and its native
PEP 610 provenance. For a noneditable local-directory installation, it also needs
the installer's RECORD: a rebuild may change code without changing the version or
the local URL. Editable paths keep their existing source-tracking semantics; Git
receipts already distinguish immutable revisions. Missing or empty RECORD cannot
establish this local installation's identity and must fail visibly. This is an
incremental-selection requirement, not a claim that Python packaging universally
requires RECORD. The [installed-project specification](https://packaging.python.org/en/latest/specifications/recording-installed-packages/)
permits missing RECORD and unhashed entries; its content identifies the installer's
recorded files, not unrecorded tampering after installation. Reuse the existing
identity owner and its process cache; do not add a source crawler, parser or cache.

The CI of head `7fb442c` built Infra 0.12.5 from the checkout's unchanged local URL.
Its primary phase collected and deselected all 7,042 items; 40 explicit Make
contracts passed. The additional selection collected 67, deselected two and selected
65. JUnit retained 26 passed cases, including all four generated-project E2E, before
the aggregate deadline interrupted the process (`raw_return_code=-9`,
`timed_out=true`, receipt `20261214T044843.895816Z-10178`). The other 39 selected cases
have no final result. The installed Testmon 2.4.1 source omits sysconfig library
paths. This establishes an identity gap for rebuilt local noneditable packages,
but does not prove that gap caused this run's empty primary selection. New slow
contracts were explicitly selected. Keep that distinction until inventory and a
real same-version reinstall establish the consumer behavior.

Public identity tests use real on-disk distribution metadata and a fresh process
for each observation. Seven rows cover Git revision, rebuilt and unchanged local
RECORD, editable and registry preservation, and missing/empty local RECORD; the
existing editable-path case remains. The eight identity cases passed in receipt
`20261214T050956.716862Z-267`, before an unrelated upload-template assertion failed.
This verifies the public fingerprint and refusal, not a complete install/reinstall
Testmon scenario. After repairing the template's empty path line, five public
upload, progress and first-plan cases passed in 29.70 seconds with zero captured
warnings (`20261214T051120.883698Z-267`). The first-plan case took 16.85 seconds;
neither that measurement nor the earlier runs proves a percentage speedup.

Generated standalone consumers are a distinct CI operation: their four cases keep
both shared bootstrap templates, private per-case trees, CHECK/docs, CLI and the
generated tests. Infrastructure/plugin/planning and consumer selections retain
every prior node exactly once. Both use the same job, environment and native Make
route with unchanged deadlines and fail-fast behavior. Consumer triggers
conservatively include the whole installed SDK, its configuration, locks and shared
fixtures. This includes the runner, plugins and policy used by generated tests and
admits new provider modules without another hand-maintained map.
Grouping follows responsibility and lifecycle, never a case-count threshold; it
does not demonstrate a reduction in total CI time or certify an incomplete run.

When the runner records a suite interruption, a node may report setup and its
call before teardown is interrupted. Keep those phases in the receipt. JUnit
continues to count completed cases, and the incomplete run retains its native
nonzero outcome.

A caller supplying a qualified fixture to `workspace_tests` elects a single
source project and a disjoint private working checkout. Testmon uses its
regular checkout-root database and SQLite sidecars in that working checkout.
Project identity reads Git status without optionally refreshing the index.
The fixture supplies authenticated read-only inputs for the child's native
Git source inventory. Pytest's benchmark plugin initializes its storage in
the private phase output directory even when benchmarking is disabled.
The configuration receipt recorder uses its declared directory beside the
database, preserving configuration dependencies across invocations.
The runner holds one checkout lease from preflight through native child
termination, integrity inspection and the run receipt. The complete-suite
operation takes the same lease. Each isolated fixture uses the elected
operation deadline to qualify the native policy compiler and child lifecycle.

Each pytest child receives authenticated source and runtime inputs and a
separate writable report directory. Its home, temporary files and Python
bytecode output use that private directory. A qualified whole-project fixture
selects and executes incrementally in one native Testmon invocation with its
default environment. Native worker observations bind the complete inventory and
selection to the suite receipt. The original source identity still binds
the parent receipts. The requested fixture uses the
bootstrap-qualified launcher and policy compiler from the original setup
report. The receipt binds their physical identities. A guest that changes
those identities obtains a fresh receipt from `make setup` before replaying
the fixture.

A project may elect an independently prepared private fixture with
`Infra.tooling.tools.pytest.fixture` in its effective `config/tooling.yaml`.
The declaration identifies its physical `checkout-root`, the original
`setup-root`, approved repository-relative `git-inputs`, and the admitted
`runtime-trees` and `runtime-files`. Its optional environment contains only
executable, loader and terminal inputs. The runner captures the project's
native Git inventory and the declared head, index, refs and object files
after the existing Make admission. The Git metadata belongs to
the source project itself, with its own object store. The selected checkout
owns its own Testmon state.
The launcher authenticates the declared runtime roots on the retained
read-only mount descriptors for a whole-project incremental run. A scoped
or complete run captures the elected runtime version before its first phase
and verifies that version at each launch.
Projects without this election keep the ordinary checkout database.

CI keeps three cache scopes keyed by OS and architecture. Mise adds hashes of
`mise.lock` and `.mise.toml`; tool and analysis scopes also track `uv.lock`,
`pyproject.toml` and the Python runtime. Mise and tool scopes restore only an
exact key. Only direct manual CI on the integration or default branch, without
a ref override, writes those scopes. The analysis scope
(`make.clean.analysis_cache_dirs`, the Testmon
database and the configuration receipts) restores by lock-hash prefix and is
saved by every CI run, pull requests included, under a key that ends with the
tested revision. Docs and Release only restore. A pull request restores caches
of its base branch and the default branch
([dependency caching](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)).

Saves run under `always()`: a failed gate still publishes the state it reached,
and the manual `cache-maintenance` workflow (report, prune or purge) owns any
cleanup beyond the automatic steps. Before saving, a successful setup minimizes
the tool caches with `uv cache prune --ci` and `mise prune --yes` on the
disposable GitHub-hosted runner. A restored Testmon database that fails SQLite
`PRAGMA quick_check` is deleted with the other analysis paths before any gate
reads it. After failed setup, eviction deletes only listed IDs matching a
restored key and the run's ref. Empty listings do no work; API failures remain
failures. Setup failure does not prove cache corruption. The
[hosted tool cache boundaries](make-provisioning.md#hosted-tool-cache-boundaries)
record the ownership and operational validation limits. After saving, each scope deletes
the older entries of the same ref whose key differs from the one just saved.
An existing key is immutable. A reusable call passes `inputs.ref` and keeps its
caller's `github.workflow_ref`, so it cannot become a second tool writer.

The shared `_fragments/toolchain_cache_paths.j2` manifest selects the immediate
children of the uv and Mise directories before excluding `git-v*` and `shims`,
then re-selects `git-v*/db`: the locked Git objects stay cached for fixtures
that materialize locked sources offline, while working-tree checkouts do not.
A warm cache can install a locked Git dependency from its built wheel without
fetching it, so the objects must travel with the cache.
The [Actions cache resolver](https://github.com/actions/cache/blob/55cc8345863c7cc4c66a329aec7e433d2d1c52a9/dist/save-only/index.js#L43322)
disables implicit descendants. Its [archive step](https://github.com/actions/cache/blob/55cc8345863c7cc4c66a329aec7e433d2d1c52a9/dist/save-only/index.js#L94082)
passes the matched paths to tar. A matched parent would recursively archive even
an excluded child. Keep Mise installations and let setup regenerate runner-local
shims. Preserve uv wheels, their extracted contents and relative links. Git
history and working trees can dominate the archive for pinned Git dependencies.
This filter changes the archive only. It never deletes files from a live cache.

`uv cache prune --ci` keeps wheels built from source, their metadata and the Git
bucket, and removes downloaded pre-built wheels and unzipped built-wheel trees
([uv cache](https://docs.astral.sh/uv/concepts/cache/)): a warm job downloads
registry wheels again instead of restoring them. Offline tests run in the same
job after setup, before the prune, so they still find every wheel. Measure restore
plus setup time against a cold job with the locked uv version before changing
this policy. Keep shared host caches outside project cleanup. Cache layout is an
implementation detail of uv. Recheck the archive on a uv upgrade.

Regenerate all workflows from the same producer revision with
`flext-infra codegen conform --root . --what workflows --mode apply` and repeat
with `--mode check`. [GitHub versions caches by path and compression](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching).
Expect one cold install after changing paths. Verify the saved key and byte count
in the writer log, then check an exact restore in a fresh job. Compare total
restore and setup time, network fetches, dependency versions and test inventory.
A successful save step can still report a reservation collision. If a warm run
regresses, revert the manifest and regenerate writer and readers together.

For a non-cancelled job, CI uploads the existing structured reports after at least
one post-setup approval row has succeeded or failed. Its allowlist includes
structured check summaries from successful checks, completed failures and interrupted
operations. Both the normal upload and the existing failure upload use the same
`gate_receipt_globs.j2` allowlist. It also includes the pytest JUnit, run context,
accounting, selection plan, selection and inventory manifests, selection and suite
outcomes, and before/after cache integrity receipts actually produced under
`make.testmon_cache.reports_directory`. The normal upload retains these on a green
zero-execution cache hit as well as on failure. It also runs when no test workflow
row is selected, preserving check reports independently. Raw process/test logs,
profiles, coverage databases and arbitrary JSON files stay outside both uploads;
other diagnostics retain their local report owners. A later custom post-step
failure retains the declared receipts even when the approval rows succeeded.
A setup failure alone does not trigger this upload.
Generation publication receipts include the latest
receipt and immutable transaction history, retaining written, retained, attempted and
pending targets without source snapshots. Planning evidence records candidate HEAD
and dirty state when the selected root owns a Git repository, otherwise an explicit
unversioned candidate, plus destination identities, planned modes and content digests,
counts and native failures. It excludes desired source bytes, captured file state and
environment command payloads. Original plan objects remain local to execution.
An early failure publishes only the receipts reached
by the operation; a missing report remains an artifact error, never a manufactured
complete execution. Uploading reports does not change the native command status or
authorize cache publication from an incomplete run.

The SSH gate-receipt owner signs a clean original producer receipt (see below). It
does not invoke Make and creates no Git object or ref. An unborn repository has no tree
and therefore no proof. The receipt retains the
actual process outcome, portable operation intent and diagnostic classification. It
binds the exact argv digest; command bytes and the working directory remain in private
execution checkpoints, outside the CI artifact allowlist.
The runtime identity records external scanner availability and fingerprints present
executables. Each native gate still owns applicability. A missing executable for
an applicable scanner is an operational error, retained in the native check report;
it cannot supply an accepted receipt or a signed gate attestation under either
clean-quality or complete-execution policy. An unselected optional scanner never
runs and is not recorded as an executed gate.
Requested gates remain visible in the report; pending work contains only gates
selected by the captured per-target applicability.

Cubic and Qlty classify operational failures, invalid reports and process
interruptions as `ERROR`. Executed commands retain their native process outcome
and raw receipt.
Findings already parsed from a published report remain present after the native
interruption diagnostic; retaining those findings does not make the execution
successful or eligible for an accepted gate attestation.

Admission derives from the original typed reports rather than caller success flags.
Checks require complete target and requested-gate coverage in SARIF. Tests require
original process, accounting and diagnostics reports with complete positive execution.
Timeouts, signals, collection errors, operational failures, missing artifacts and
changed digests remain failures. The complete-execution policy may admit finished
findings while preserving their nonzero status; the clean-quality policy rejects them.
Workspace routes retain the documentation module as a public dependency and resolve
its validator and auditor only when the complete check selects documentation.
Setup, provenance and generation discovery must not import unselected documentation
services. This keeps the native producer reachable when it must reconcile a stale
generated documentation namespace; the complete check still requires both services.
CLI route selection follows the same boundary: validation and maintenance commands
resolve only their selected route family. Documentation command construction still
requires every declared documentation handler and fails on an invalid publication.
The check request's repository elects its analyzer runtime through the native
runtime owner. A CLI process started in another checkout cannot substitute its
own interpreter or dependency graph for that declared target.
Literal assignment metadata belongs to Rope's already parsed module. Reading
`__all__` must not construct or complete its semantic binding index: the measured
metadata query did not consume that index but forced every function body through
it. The module owns the single query, retaining class metadata, alias and cycle
semantics; native Rope refactoring propagates its consumer cutover.
Split-package naming authenticates its actual composition owner. Family packages
retain their facade-letter proof; a service split requires one locally declared,
publicly exported class in a sibling module whose declared native import targets
the split package and whose native direct base belongs to that captured package.
A service remains a behavior owner, without
acquiring a declaration-facade letter. Missing or competing roots fail before any
native package move or publication.

Bare `make check` uses the existing workspace capture route to execute the original
checker once. It preserves that producer's native process outcome and owns an exclusive
report base, then writes an immutable receipt when the original reports and execution
context remain valid. Dirty, changed or unversioned workspaces still execute and can
retain original execution receipts with observational Git metadata, never
commit-validation proof. Tracked and untracked WIP, unknown Git identity, missing origin
and HEAD/tree movement are not acceptance failures. Observations retain `true` or `null`
rather than pretending to be clean. Unrelated changes do not invalidate the run;
relevant inputs require affected-scope revalidation, not a globally frozen tree. No
receipt certifies all WIP. Signature verification authenticates the named execution
history. Reuse by a new operation still requires that operation's consumed-source and
native-context checks; the signed receipt is not a substitute for affected-input
revalidation. Configuration or runtime drift still prevents receipt publication. The
native pytest runner captures its candidate immediately before the original suite
process and publishes original receipts after accounting and diagnostics are written. It
retains its existing deadline and testmon execution. Both producers share the same
capture and report-binding owner. The regular structured CI artifact preserves the
public original receipts and their required structured reports, while omitting private
checkpoints, commands and capture errors. The Make policy and receipt directory come
from the typed codegen specification.
Each receipt binds the converged worktree tree: the tree written from a scratch copy of
the index after `git add -A`, so unstaged and untracked files are in it and the real
index is untouched (the scratch `add -A` writes their blobs into the object database as
unreachable objects, which `git gc` collects). It equals `HEAD^{tree}` on a clean
checkout. `dirty` covers submodule changes that the candidate cannot prove.
An ordinary staged gitlink update is clean only when the member is initialized,
its HEAD equals the index commit and Git reports no worktree changes with
`git status --porcelain=v2 --ignore-submodules=none --untracked-files=all`.
Divergent commits, modified or untracked content, added, removed or renamed
gitlinks and new nested repositories remain dirty. An unchanged uninitialized
submodule has no worktree and is clean.
A dirty candidate is refused at admission, and the same predicate runs before and
after the gate. Every Git command the capture runs is bounded by
`git_command_timeout_seconds`, and a Git failure fails the capture; the residual limit
is that GitPython's own object-database reads (`head.commit`, `is_valid`,
`active_branch`) and `Git.refresh` are not bounded by that setting. The commit hook runs
`check-primary` and `tests-primary`, so
one commit records one receipt per gate (ADR-038 decision 7, attestation amendment
2026-12-04). Infra produces receipts only: signing, tag publication, verification and
admission belong to the attestation signer named by ADR-037, which reads these
receipts; the existing `workspace` attestation routes move there. Verifying a setup
proof never provisions a fresh runner.

Capture receives the selected repository's full `CodegenInputs` through the canonical
layer loader. Its policy and report directory come from that typed target specification.
The context binds the effective specification, ordered input filename/content digests,
portable operation intent and actual runtime. Tests also bind their existing native
`testmon_environment` identity. Completion reloads the same target loader and rejects
configuration or runtime drift while preserving the original process outcome. Config
payloads and machine paths are not exported with these fingerprints.
Signed verification selects the original receipt explicitly and checks the tag's blob
bytes against it. Neither current HEAD nor a caller-supplied commit selects the proof.
Missing origin does not
select a remote effect or prevent local capture, signing or verification. Toolchain
verification reads the elected live resolver inputs and effective configuration,
including uncommitted values; membership in a Git commit is not required.

`flext-infra workspace signing-identity` reads the selected repository's native
Git signing configuration. The report names the declared signing format,
file references and each setting's effective origin/scope and native process outcome.
It does not read key/trust files, invoke signing/default-key commands or consult a
keyring. Undeclared settings preserve Git's absent-key outcome (`1`, with no stdout
or stderr) and nullable references, not an empty path. Empty declarations, unsupported
signing formats and native query failures remain errors. File references can point to
unavailable files; discovery does not claim verified trust or an observed fingerprint.
For SSH, Git's `key::` form and its accepted deprecated raw `ssh-` form are literal
public declarations, never paths. Their base64 envelope and encoded key-type agreement
are checked without reading files or contacting an agent; malformed declarations fail
without exporting their payload. Algorithm usability and trust still require the
selected native signing or verification action, not this observation.
The CLI emits the typed report as JSON, excluding native values. Neither this
observation nor original check/test capture selects signing: capture binds the
typed target policy and producer evidence. Direct
`u.Infra.gate_receipt_sign(lane, receipt, tree)` and
`u.Infra.gate_receipts_verify(documents, tree, target=..., ...)` select signing or
signature verification; their native key/signature failures remain fail-loud. A valid
observation is never signed proof, and absent signing material does not gate unrelated
offline producers.

flext-infra is the single owner of the gate receipt signature format. A tree `T` (the
converged `git write-tree` sha) is proven by one signed receipt document per gate:
the exact receipt bytes, their sha256 hex digest and an `ssh-keygen -Y sign` signature
over those bytes in the `flext-gate-receipt` namespace, made with the key that the
native `gpg.format=ssh` and `user.signingkey` declare. Signing refuses any receipt that
is not CLEAN, started or ended dirty, or whose tree is not `T`. Verification requires
the bytes to match the digest, `ssh-keygen -Y verify` to accept the signature for a
principal of the given allowed signers file in that namespace, and each receipt to be
clean on `T` and name the expected repository and one stable commit before and after
the run. The `GitCommitishRequest` binds the expected repository to its native
origin. Git must prove the receipt commit is the target or its ancestor and the
target names `T`. A caller that supplies no tree uses the target's native tree.
The default gate set is `(c.Infra.VERB_CHECK,)`. flext-infra neither stores nor
transports documents: the consumer that owns the forge publishes and reads them.

`smells` belongs to the registered push-stage gates. The local complete check
includes it through `make.check_gates_default`. Primary admission uses its declared
prerequisites, while the CI partition excludes push-stage gates. The gate runs the
qlty smell scan. Each smell
finding carries the repair text declared under `smells.fix-text` in
`config/tooling.yaml`, keyed by the qlty check. Static enforcement has no
hand-maintained catalog: each owner that detects a law claims its `ENFORCE-NNN`
id where it is declared (the Ruff rules'
`tools.ruff.lint.enforce`, the qlty checks' `smells.enforce`, the gate registry's
`GATE_ENFORCES`, a codegen template entry's `enforce`). The `enforcement-catalog`
gate in `make check` derives the catalog from those claims and fails on a claim
its owner repeats or on an id whose only owners are disabled or unregistered.
An empty or
malformed qlty SARIF response is a failed scan, not a zero-finding receipt.
Native primary source spans and all `relatedLocations` pass through the typed issue
and SARIF report contracts without dropping comparison locations outside the primary
project. Coordinates are emitted only when the scanner supplies them, including explicit
zeros; line-only and regionless native locations do not acquire invented coordinates.
Point-only diagnostics from other gates remain point-only. The Markdown summary still
uses the primary location, while the SARIF artifact carries the comparison evidence.

## Census consumer evidence

Family classification uses the facade catalog and the semantic module's owning
package. An exported declaration's full class name does not replace its family
suffix. A containing family directory takes precedence over a facade filename;
the filename is considered only outside a family directory. Conflicting family
directories fail before classification instead of selecting by catalog order.
Package-relative filenames alone cannot identify a nested family.

The census is the single evaluator of the classes it owns: compatibility
aliases, pass-through wrappers, ceremony declarations, identity duplicates,
single-statement helpers and helper duplication. A declarative rule never
evaluates the same fact beside it: when the census covers a rule's fact, the rule
is retired together with the census row that replaces it (ADR-028 Decision 18,
one law one owner). Every fixable census row runs its owned cure inside the same
semantic transaction, and the rescan must return no remaining fixable row; a
class whose cure is not yet expressible stays detect-only with its owner
declared, never as a second engine.

Census classification is policy data: selectors, owners and cure commands live
in typed configuration (`c.Infra.CENSUS_*` today), and a new class is a
configuration row consumed by the one engine, not a new detector. Each class
carries a benchmark with its typed budget, and a regression fails the gate.

The public refactor census report retains `Object.all_reference_sites` separately
from `runtime_reference_sites` and `script_reference_sites`. Each evidence site
includes the Rope character offset, path, line and surface. Exact path/offset
identities are deduplicated and sorted deterministically; distinct references on
the same line remain distinct. Every hit's absolute path and nonnegative character
offset are validated before definition filtering. Evidence excludes a definition only by
its exact normalized path/offset; the older line/path fallback remains confined
to reachability counts. Indexed source, script, test and example consumers and
static `__init__.py` reexports are retained,
including occurrences of private names and facade members.

This is report-only migration evidence, not a change to production reachability.
The existing reachability resource eligibility, line-level deduplication, private
and facade exclusions, test/example exclusions and reexport exclusions still own
the old counts and unused/removal classification. All-surface evidence must never
be interpreted as permission to delete a helper or as a dynamic closure proof.

The existing `refactor census` request also accepts explicit `consumer_roots`
and an optional `source_plan_output` destination for the authenticated
`SemanticSourcePlan`. This invocation remains read-only: `--check` or the
existing dry-run mode must be selected before collecting external consumers or
exporting the source plan. The same captured native closure feeds both census
evidence and the optional artifact; exporting it does not start a second source
scan or require a placeholder rename decision. The ordinary census contract is
unchanged when neither option is supplied. External roots remain exact request
inputs and never expand through an implicit host-wide inventory. Declaration
relocation resolves each source namespace from its own manifest, including when
the producer and its external consumer are sibling Git checkouts.
Source-only capture returns that authenticated closure directly; it does not
enter declaration-renaming analysis or recapture the same candidate. Explicit
rename plans continue to require real, nonempty naming decisions.

`reference_evidence_collected` distinguishes an empty collected result from a
disabled search (`include_references=False`, or census rule selection without
`unused`). Evidence covers only the active Rope workspace's indexed files and its
existing name-index candidate selection. Untracked files in indexed wrapper
surfaces participate; ignored paths, nested ungoverned repositories, files outside
the workspace, alias-only downstream files without the original identifier, and
reflection/dynamic imports are not proven covered. Lazy export strings are not
semantic reexport occurrences. Source and reference-resolution failures propagate;
definition-token candidates are checked against the inventoried Rope binding using
the existing Rope identity comparator, not selected by spelling order. Separate
function/parameter bindings on a declaration line remain separate. If multiple
tokens on that line resolve to the same binding (for example, a one-line declaration
and use), the search fails with explicit ambiguity instead of guessing the
definition. An unlocatable definition identifier or occurrence without an absolute
path/valid offset fails instead of producing an apparently complete empty report.
A collected result is therefore bounded static evidence, never a whole-program
absence proof. Collecting
private/facade evidence expands reference-resolution work but adds no scanner or
registry.

## Abstraction-boundary project identity

The boundary gate reads the declared project identity through
`u.Infra.read_project_metadata_result`. Owner exemptions and TOML allowances use that
typed identity, so renaming a checkout or creating a linked worktree does not change its
policy. A consumer placed in an owner's named directory remains a consumer. Missing or
malformed project metadata blocks the gate and preserves the metadata reader's
diagnostic; directory names are never identity fallbacks.

Conformance target election reuses the identity already admitted by workspace
discovery. The original `.gitmodules` observation, including an absent file,
binds that workspace to the requested checkout; the repository's original
metadata and declaration observations are verified before its distribution name
is reused. A stale or foreign workspace is rejected rather than reparsed into a
new authority. An explicitly declared scaffold retains its admitted identity
while no manifest exists; a manifest appearing afterward requires the existing
workspace election to run again. Member observations are not reread to elect the
local target. This reuse still requires qualification through the public command.
Git declaration construction uses `m.Infra.GitSubmoduleDeclaration`. Transport
annotations use its runtime-checkable protocol from `p.Infra`, preserving the
constructed model by reference. A missing protocol is repaired at its declaring
producer before consumers change; protocols never replace model constructors.

The external-model semantic utility consumes the existing native symbol planner
through `p.Infra.NativeSemanticRenamePlanner`, injected into the Rope workspace
at the API and semantic-operation composition roots. It does not import the
codemod planner through the aggregate utility namespace. Deferring that internal
import into a method does not repair the dependency cycle and leaves other
methods without their binding. Native method/receiver identity audits remain
diagnostic evidence; the unneeded leaf-receiver rewrite was not published.

## Service foundation

Expected failures follow
[FLEXT ADR-001](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/001-railway-oriented-programming.md#decision).
The service or CLI that understands the operation owns its treatment and logging.
APIs retain the original Result or declared exception, including cause, code and
structured data. Independent healthy work continues under its declared policy;
failed or unreached work remains explicit in the aggregate outcome.

Core's public `u.trace`, `u.debug`, `u.info`, `u.warning`, `u.error` and
`u.fatal` methods own structured logging. Infra must not add another logger,
infer recovery from a message or emit the same failure at each propagation layer.
WARNING requires evidence of no functional impact. ERROR records verified recovery,
or a daemon's declared permission to continue after failure. The final failed CLI
exit emits FATAL once, including a controlled nonzero exit; a daemon emits FATAL
only for grave unrecoverable termination. Only the process owner or supervisor
terminates; logging itself never exits.

Native finding severities, original child statuses and gate verdicts remain report
data; operational logging cannot rewrite them. Expected input rejection retains its
typed failure or declared exception contract and never becomes a success string.
The installed provider and public boundary still require runtime qualification;
this source reconciliation does not establish that terminal adoption.

Hook publication and the existing no-validator retirement rule use `u.info`.
The service preserves the elected Core composition and threshold; it neither creates
a logger nor configures its sinks. These completed operations do not invent a
recovered failure or change the original failure returns. Native OSError or ValueError
from a diagnostic sink returns through the service's existing Result boundary with
its original cause. Notification failure does not roll back files already published.

The real no-validator test elects INFO and requires one diagnostic while retaining
its filesystem and provisioning checks. A public CLI service test closes its real
synchronous sink and requires a failed Result, original ValueError and traceback,
with the already-published foreign hook bytes preserved.

Cold Make/Mise/uv bootstrap retains native stderr, statuses and early receipts;
this logging contract does not introduce Python or an installed SDK before
provisioning succeeds.

The project service foundation must preserve the local service and its canonical
command-context inheritance through the public `s` export. Rebinding an imported
type alias to another class can retain the upstream identity in static consumers.
Command fields remain declared once in the canonical model owner; duplicate fields,
casts and suppressed diagnostics are not repairs. `ScopeMixin` owns repository,
project and verbosity inputs. Module and namespace selection each have one
narrow mixin, composed only by a request or service that consumes it. Namespace
enforcement requests compose module selection; accessor migration requests
compose both selections. Lazy initializer planning and runtime census services
compose module selection, and accessor migration services compose both. The
common command context and general read/write request mixins declare neither
selector.
The local service-import law is
authoritative: a conflicting named-import candidate requires explicit contract
resolution rather than silently substituting an import or inventing undeclared exports.

### Core, CLI, and Infra ownership

Core supplies Results, typed models, settings, context and service runtime.
CLI supplies command argument normalization, JSON serialization,
and process and file primitives. Infra's API composes these capabilities
with its repository scope, dependency order and release policy. Services receive their
collaborators through explicit protocol ports.

Terminal failure handling follows
[FLEXT ADR-001](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/001-railway-oriented-programming.md#decision).
The public CLI finalizer owns the single FATAL event for a final failed exit.
Infra's dispatcher passes the original Result to `finalize_result`.
The native CLI finalizer derives `ProcessExit` status from the Result metadata;
logging preserves the original code, data and cause.
Missing groups, unknown groups and missing subcommands retain their help and
status 1 through failed Results. Explicit help retains status 0.

The `deps modernize` route propagates the modernizer's Result to that finalizer.
It does not emit a second terminal event before the dispatcher owns the exit.
Native finding severities, child statuses and published bytes retain their
existing contracts. Qualification uses the installed CLI provider, including
its native causal formatter: one terminal event, preserved failure metadata,
normal and trace diagnostics, and unchanged successful help and payload output.
The provider and this consumer must be qualified together after native dependency
upgrade; documentation and source preparation alone do not attest adoption.

Generation handles a missing file during admission through the existing Core
operation-failure factory. Only entry into the admission context is covered:
the failed Result retains that same exception and traceback. Collaborator binding,
generation and context cleanup keep their original exception behavior. The CLI
finalizer emits the terminal event for an admission failure; the API propagates it
without logging or provisioning a replacement runtime.

A Mise lookup that finds nothing on PATH does not establish that provisioning is
absent. Activate the provisioned environment or invoke the installed Mise
executable with `exec --`. Run `make setup` only when Mise has not been provisioned.

The workspace JSON formatter unwraps the CLI serializer's Result. An encoding
failure propagates with its available cause. Group argument normalization consumes
the `list[str]` returned by `FlextCli.reorder_prefixed_options` directly. The shared
option declarations remain the input to that owner. Module execution uses the public
`FlextCliProcess.process_main` to preserve the CLI signal and exit contract through
the static package root.

The existing Infra dependency owner, exposed as
`u.Infra.workspace_dependency_roots`, receives the already observed repository
references and explicit governed roots from both `mod` and workspace tests.
It checks coverage of physical roots and rejects duplicate or missing roots before
reading dependency manifests. It then returns dependency order and the mapping
from distributions to their roots. Scope remains the caller's observed scope.
Mod retains its invocation root; tests order the elected runtime workspace and
reuse the submitted context for that repository. The dependency reader retains
its existing manifest authority and native exception behavior.

## Import normalization

Each parsed module owns one index of runtime reads by binding. Placement and
diagnostics read the same ordered nodes. A rewrite rebuilds that index with
the new tree, parent links and deferred class facts. A typing guard excludes
its body only. Its else branch still contributes runtime reads.

The import-law utility owns one source planner for generation, modification,
lint repair and verification. It consumes the existing workspace snapshot and
proposed source cohort through a functional port; native source-engine objects
remain inside the utility boundary. Applying operations publish its typed file
plans through their existing journal. Verification reports the same pending
changes without publishing them, and no operation invokes another public verb.
Batch consumers use `u.Infra.plan_import_normalization`; single-source lint and
semantic callbacks use `u.Infra.normalize_import_source`. Both public capabilities
compose the same import-law implementation through the utility facade.
Batch callers supply their existing `declared_files` plans explicitly, including
retirements; a live cohort supplies an empty tuple. Both planning and runtime-cycle
verification retain those tombstones and their original file witnesses.

Protocol extension reconciles imports through the existing module-header owner.
Bare imported names, renamed providers and plain module imports retain their
lexical bindings. Annotation-only providers stay deferred; decorators, class
construction and runtime model schemas keep the imports they execute.
Header injection and cold protocol normalization share that classification.
Postponed annotations do not defer class bases or executable protocol references,
and deferral retains the original provider instead of substituting the local facade.
If a rewrite removes the last typing guard, normalization also removes its
unused typing binding before returning the fixed point.
An own-root import of a facade defined by the current module is retired before
guarded imports are evaluated for promotion to runtime.
Unparsable source retains its original `SyntaxError` location. Import and protocol
projection never delete an unattached decorator to manufacture a parseable input;
the owning producer must restore the missing declaration or correct its emission.
Native AST spans use UTF-8 byte columns. Source patches apply to the same encoded
bytes so non-ASCII annotations and metadata cannot shift adjacent declarations.

Concrete class imports use the nearest package that actually publishes that
source identity. Application modules consume their local facade when its native
MRO includes the imported provider and the consumed member paths resolve through
that composition. Inside declaration families, letters follow the calculated
election: the own letter never appears, earlier layers come from the own package
root, and the own and later layers come from the elected upstream. Facade
construction composes the aliased upstream letters. A binding that would close a
cycle is placed by the import law's cycle calculation, never kept by exemption.
Import aliases keep their lexical binding. Unknown origins, conflicting owners
and incompatible member paths fail before publication; a matching letter or
directory name never proves identity.

A name another module passes on is declared by a class, a function, a `type`
statement or an assignment. A bare annotation, and an assignment whose value starts
at a name the provider never binds, declare nothing and are refused.

A source tree declared by `generated_source` in `codegen.yaml` is read and checked
like any other, but only its generator writes it. Normalization reports each region
that differs from the law by file and line and leaves the bytes unchanged.

Annotation-member migration validates its declared destination before planning.
An absent protocol never selects an `m` typing destination. Canonical protocol
and native SDK typing destinations still require their actual source and target
bindings; required imports use that elected destination's facade name.

Before boundary validation, normalization may repair an own-family facade import
only when its published provider belongs to that namespace's family. A root
publication that forwards an upstream facade retains the upstream identity;
sharing the same facade letter does not make it an own-family dependency.
A member declared upstream keeps the letter the module already imports when that
letter's native MRO composes the declaring package's and publishes every consumed
member unchanged; no second provider is added. A letter that redefines a consumed
member is refused.
Native member identity must also prove every consumed reference's declaring
owner and its nearest published export through the same captured member resolver.
Its source project supplies the physical root for a derived source view; a member
repository does not replace the enclosing workspace's physical identity.
The semantic cutover owner preserves
lexical bindings and the placement the import law calculates. Same-module owners
are spelled locally and quoted annotations are rewritten by the same owner; only
unresolved native identities and captured bindings fail, with their evidence.
Neither `gen` nor `mod` relaxes the own-family ban. The rewritten candidate is
reparsed and subject to the unchanged boundary, placement and native runtime-cycle
validation.
Corrective imports are emitted as separate native statement lines, never as
semicolon-separated small statements. This preserves each import's physical span
for subsequent line-based placement, including when runtime reads promote only
some imports out of a typing guard. Leading and trailing comments remain attached
to the rewritten statement group; no empty guard is masked with a synthetic pass.

The import-law owner renders module-level imports in the formatter's own isort
order: `__future__`, standard library, third party, then first party (the module's
namespace and the project's `src` packages); inside each section every `import x`
precedes every `from x import y`, each by module path without case. Generated and
rewritten modules are therefore gate-clean by construction, and no Ruff post-pass
decides or repairs imports (ADR-028 Decision 8.2; epic `flext-lqfqo`). When authored
bytes carry formatting debt, normalization passes only changed line ranges to Ruff,
which owns their logical-statement expansion. Untouched format debt and pre-existing
lint findings stay for the repair and format stages of `make check`; generation never
reformats untouched authored statements.

Deferred class annotations stay typing-only when native source ancestry proves
ordinary class construction through `object`: undecorated declarations, no class
keywords and no class-construction hook. Inheritance alone does not make annotations
runtime reads. Decorated, metaclass-driven and unresolved external classes remain
runtime-sensitive. Initialized `Final` alone does not exempt a field, because
dataclasses can consume it. Reverse-import failures report runtime-read positions.
Family ownership comes from catalog-declared private directories or a facade module
at its namespace root, not a similarly named test category such as
`tests/unit/utilities/`. Bare nested categories do not assign an import layer.

## Mod source inventory contract

### Source Inventory, Single-Rule Selection, and Source Previews

Source-file discovery uses one pruned traversal per selected project, without a
preliminary walk to elect directories or repeated ancestor checks for every file.
The same walker handles filesystem and authenticated Rope reads. Nested repositories,
ignored trees and declared non-participants are pruned before descent; top-level
exclusions remain relative to the selected project, not matching nested tier names.
Semantic migration consumes the root scanner's complete governed inventory directly;
it does not rediscover import-provider roots and recursively rescan each member.

Binding inference captures the source files and symbol owners required by
rules with actual occurrences. Syntax-only findings need no import closure.
Native module queries use the shared parsed and semantic module admission
owners, retaining SDK object identity while exposing their declared protocols.
Rejected semantic providers report their native type. Qualified identity lookup adds
the requested module and identity as an exception note, retaining the original
exception and traceback; neither failed admission nor a rule is silently skipped.

`flext-infra refactor mod --rule <id>` is the diagnostic and repair route for
one concrete rule identity. It resolves the ID before fact binding and loads only
the owning text, CSV, or semantic rule engine; unrelated rules, receipts,
callbacks and campaigns do not enter its candidate or fixed-point verification. The
same resolved identity governs `--check`, `--dry-run`, and fix mode. Empty, ambiguous,
duplicate, or unknown IDs fail before source observation or publication. A preparation
binds the validated request and physical root; a different execution request is
refused before any prepared operation runs. Plain `make mod` remains the
complete-catalog route and is not weakened by the single-rule command: one joint fixed
point of the Rope semantic phases, the mod-loop phase callbacks and the declared text
rules. It reports `mod: joint iteration N` and ends with `mod: joint semantic,
callback and text fixed point verified with zero text findings`. Its dry-run reports
pending sed-by-list findings, semantic publications, module renames, runtime import
cycles and CSV-rename occurrences.
The selected semantic route verifies its exact rule's fixed point and the real
fresh-import consumer on the complete staged composition, including required lazy
initializer projections, before publication. An explicitly supplied candidate
validator also runs during dry-run; pending file counts alone do not establish
runtime acceptance. The same admitted bytes reach the existing atomic publisher.
The public mod handler delegates single-ID election once to its existing
cross-domain arbiter, which rejects an ID shared by a CSV, text or semantic owner
before dispatch. The native provider composer retains universal, runtime, local and
generated precedence, and each dispatched engine returns its original Result unchanged.

Facade consumer discovery resolves each native Rope `ImportedModule` once within
the current source file. Repeated occurrences retain their binding and owner checks;
the resolution map holds the native import objects, not a separate name registry.
Rope's line tables convert AST byte columns to character offsets before resolving
each binding. Each receiver is already a native AST `Name`: the same parsed
module supplies its lexical scope at that offset, and Rope resolves the existing
node without tokenizing and parsing its text again. Local shadows and native
import identity remain checked. The resolution map does not persist across source
observations or replace source, producer, or publication proof.

Failed semantic passes retain accepted writes for fix-forward. They propagate
the operation's failure or first exception without restoring an earlier repository
inventory. Each publication still validates its planned files and expected source
identities before writing; a stale later batch cannot replace newer independent edits
or undo an earlier accepted batch.

Source previews use the mandatory `p.Infra.SourcePreview` capability composed by
the public API. Census, accessor migration and mod services receive that capability;
they do not construct a generation transaction inside their execution. The existing
transaction owner materializes authenticated candidate bytes and removes only its
staging after validation. Parser or validator exceptions retain their original cause
and leave live source bytes and modification times unchanged. Native Ruff uses the
declared external project cache so its cache files never enter the authenticated
source view.

A nonempty admitted file phase with no required byte, permission, or directory
effects publishes a fresh observation under the same root lease. It still verifies
its producer, input and output identities, and rejects pending journals or foreign
residue. It does not materialize a publication staging tree. Mandatory runtime
admission still consumes the sealed candidate in its read-only view, including
unchanged Python proposals. Equal desired bytes alone do not authorize this path.

Generation seals the exact bytes proposed by its renderer, without running source
repairs or the full workspace checker. Its physical runtime authentication, sealed
import origins and runtime census remain mandatory; a negative census report is
rejected even when the subprocess itself succeeded. Semantic publication explicitly
selects normalization before sealing and adds every native default check inside
the guarded candidate consumer. Reusing a sealed receipt never removes that
operation's selected preparation or admission policy. Both operations retain
source, membership, inode, candidate-tree, lease and journal verification. The
independent `make check-full` surface owns complete validation
within the selected context's gate partition.

### Journal Footprint, Child Profiling, and CLI Route Selection

Journal footprint inspection and authorization hold the same root journal lease
as publication. Authorization observes the current journal under that lease;
an earlier read-only snapshot does not become a global generation precondition.
The public footprint diagnostic authorizes the recorded effects against current
physical participant policy, then returns that current observation with its journal
identity and pending-effect fields. It never invokes prospective conform planning,
source scans or report publication; its root-only request has no generation
selectors. The native journal lease retains its persistent lock identity, but no
participant lease or recovery is acquired. Recovery and publication retain their
own exact journal receipts and physical-state guards. Generation planning reports
continue to use the compact `CodegenPlanningReport` evidence projection rather than
serializing native file-plan authorization snapshots.

Documentation generation publishes one scope batch before capturing and rendering
the next scope. A member batch captures its own sources, the shared root guides and
configuration, and the renderer templates; the aggregate root captures its complete
workspace inputs. File plans carry those authenticated inputs to the existing guarded
journal writer. Changed current-batch inputs reject the affected publication without
discarding accepted earlier batches. Generation does not re-render the full workspace
at commit or run formatting, linting, or test gates; the corresponding Make verbs own
those operations.

Plan collection uses its own `docs-collection` phase and source topology rather
than the renderer's input inventory. Publication passes the same durable journal
to the existing source-state verifier. An absent file's parent identity can change
only when that journal proves directory creation; published file receipts then
replace their authenticated preimages. Directory receipts are captured once per
batch and shared across targets.

The native `workspace check` validation route never invokes generation, repairs,
formatting or codemod application. Its complete phase runs conform in read-only
`--mode check` and validates documentation without rendering replacements. Local
Make checks first compose generation, repairs and formatting through their private
convergence handlers; CI and commit hooks omit that stage. Environment verification
checks installed dependency provenance. Installation provenance identifies
the installed origin and explicitly selected physical checkout; an editable
selection need not equal a committed lock or gitlink. Operation admission
separately authenticates the content and epoch of its consumed sources and accepts
changed inputs only through its actual publisher's effects. Persisted publication
reports never authorize those changes. Staged, unstaged and untracked work is
never a check condition (Shared Worktree Contract).
Generation retains the setup-owned environment policy: local workspace setup binds
the declared subprojects as editable, and local generation may publish their managed
artifacts. CI setup installs its locked noneditable dependencies, and generation in
that context publishes only the invoked repository. The dependency and editable
declarations remain owned by the established setup and provenance contracts.

Protected compilation and pytest validation use the same environment boundary as
lint validation: the child keeps its project's working directory and configured
plugins while removing the orchestrator's `PYTHONPATH` and forced-color setting.
An importing parent cannot supply source modules or startup hooks to that child.
When canonical child profiling is selected, pytest runs through the existing
explicit profiler launcher and records a unique artifact in the run's child
profile directory. Profiling does not reintroduce the parent's import path or
change plugin selection, native arguments, or validation deadlines.
The launcher admits its artifact destination once at the child boundary: the
destination must be absolute and normalized, and its resolved directory must
stay under the declared child profile root. Before preserving a replaced
artifact, the publisher proves the preservation destination is that artifact's
sibling in the same resolved directory with no symlink at the destination, so a
checkpoint can never link across directories.
The shared profiler clock checkpoints measured progress on SIGTERM, then restores
and delegates the previous native termination handling. Timed-out or signalled
children therefore remain failures with their original outcomes; a partial profile
does not become execution-completion evidence.
All profiler output paths use one stdlib-only atomic publisher: native marshal
data is staged on the destination filesystem, flushed and replaced atomically.
An interrupted write preserves the previous readable profile. Corruption still
fails the report reader explicitly; neither profiling nor reporting skips it.
The existing CLI route selector constructs a separate tuple for each of the
codegen, check, dependency, release and workspace groups. These groups retain their
current owners, which resolve service classes through the existing public barrels
when constructing that group. Refactor resolves directly through its own owner;
docs, maintenance and validate still share their existing eager table. The
command models, handler bindings, messages and ordering remain unchanged. In
particular, workspace propagation retains the facade that injects its conform
collaborators. Shared facades, every command in the selected group and their real
transitive dependencies remain available; this boundary does not promise lazy
resolution per subcommand or measured startup gains. It does not combine native
processes or replace their interpreter and outcome receipts.

The generate and conform command declarations belong to the codegen handler
family inherited by the public API. Their request models and caller-bound
handlers supply the existing CLI result-route contract directly. The CLI
formats the typed receipt only at its output boundary; API callers retain the
original receipt and the caller's settings, context and injected ports.
The shared CLI result-route factory receives the framework-validated request
instance without serializing or revalidating it. Failure metadata and causes
retain their original Result boundary, and no success marker replaces the
operation's receipt before formatting.

Generation's public execution class is
`codegen.FlextInfraCodegenConform.Generate`. Bootstrap and tests consume its
inherited planning and execution methods through this facade. The private
execution part remains an implementation supplier and has no public export.

With profiling enabled, the module entrypoint admits the destination and starts
the profiler before resolving the lazy public CLI facade. The console facade
uses the same command owner when called directly. A signal during import leaves
a native checkpoint and prints the interrupted stack. Direct calls preserve
the caller's SIGTERM action. The module runs under the process adapter, whose
forwarded signal status is preserved after checkpoint publication.
Each completed invocation retains a uniquely named raw profile beside the latest
profile through that same publisher. It also retains the previous completed
artifact before replacing the latest path, including profiles from older launchers
that did not yet retain per-invocation artifacts. Termination checkpoints have their own
invocation-owned artifact and never overwrite the last completed profile.
Each raw profile's text report records the publishing process ID and its monotonic
capture timestamp. Bind that report to the invocation's process interval and consumed
source identities before comparing captures; UUIDs and filesystem timestamps alone
do not establish which concurrent invocation produced an artifact.
Make parsing, guards, hooks and subprocess internals remain outside that Python
window, so comparable generation measurements also record external elapsed time.

The root facade export rule preserves literal tuple values and order while removing
an unnecessary type-only annotation dependency. It does not change classes, aliases
or inheritance, and it does not rewrite initializer projections.

### SARIF Receipts, Pytest Deadlines, and Duplication Assessment

`GateExecution.issues` retains each finding's original file, position, rule, message,
and severity. SARIF reports each finding at its native level. Raw scanner output
remains available on the live execution and is published verbatim once at
`raw_receipt`; serialized execution summaries retain that receipt and all issues
without embedding the native output again. Receipt consumers read the original
file when they need its bytes. This prevents large native source excerpts from
being duplicated during SARIF publication and consumption. A passing gate
therefore proves both the scanner contract and zero rule findings.

The same repair validates projected Ruff first-party namespaces strictly: a malformed
value cannot be replaced with discovered namespaces. A declared empty list remains
empty; namespace discovery applies only when the list is absent. A bare Python
annotation does not replace an existing facade binding.

For budgeted pytest operations, each selected project owns one absolute
entrypoint clock across collection and execution. Workspace dispatch starts a
new clock for each member, so earlier suites do not consume a later member's
budget. The typed tooling policy owns the values: `ordinary-timeout-seconds`
(2 s) measures the test call, `slow-timeout-seconds` (20 s) applies to `slow`
and the heavy capability markers, and `run-timeout-seconds` (240 s) is the
per-project suite clock. Collection, session setup, fixture teardown and plugin
bookkeeping belong to that deadline, which reserves its own shutdown time.
Termination grace stays inside the budget. Historical 300-, 600- and
1200-second exceptions are superseded by the current performance requirement,
rather than retained as measurement modes.

Two policy discrepancies remain in the current sources. For FULL outside
isolated fixtures, the runner elects no suite deadline, as root AGENTS describes;
ADR-029 still assigns `tests-full` the configured clock. In CI, the runner's
`GLOBAL_INCREMENTAL` branch deselects `slow` through `carries_slow_items`, while
`ci-excluded-markers` is empty and the typed tooling model rejects `slow` in
that list. Changing `slow` marking therefore changes current CI selection as
well as the item budget. These observations do not settle either policy conflict
or authorize changes to deadlines, markers or selection. The owners are
`src/flext_infra/api.py:639`, `src/flext_infra/validate/_pytest_runner/base.py:279`,
`src/flext_infra/validate/_pytest_runner/command.py:37` and
`src/flext_infra/_models/deps_tool_config.py:529`,
alongside root AGENTS and ADR-029.

Run-context receipts carry the project's elected absolute deadline when one
applies, including when collection fails. The existing process owner retains
native timeout and signal outcomes; incomplete collection or execution remains
red. Disabling a per-item timeout is independent of a configured suite deadline.
This correction does not by itself prove a bound on Make activation or Python
work outside supervised children. Until the complete native boundary is
verified, the required outer command deadline still applies.
Exercise the current public `make tests` operation before changing its regression
tests; the retired common file and profiling targets are not validation routes.

A failed native pytest collection is a failed project operation, not an exception
of the runner. Preserve its raw exit, timeout and signal receipt and its original
log unchanged. Publish the existing typed collection diagnostics and identify the
unexecuted suite without fabricating JUnit or complete inventory accounting. The
terminal identifies those receipts rather than embedding the entire collection
log in another traceback. A startup failure can precede report-plugin
configuration: record the missing native report paths as unavailable, retaining
the failed process status and unknown diagnostic counts rather than manufacturing
empty diagnostics. Existing malformed reports, filesystem errors and runner
defects still escape unchanged; no catch or success normalization hides them.

The check engine must retain its current aggregate reports before the first gate
and after every completed gate, using its existing invocation report directory and
report models. The optional external report destination does not enable this
preservation. An interrupted run leaves the reached outcomes and marks required
unreached work incomplete; it cannot publish a passing project or invocation.
Results retain their declared target order, including real attempted projects
without applicable gates. Such an attempt is published before advancing and
remains incomplete; equal directory basenames never identify the same target.
The existing progress callback and Markdown/SARIF owners implement this contract.
No extra reporter, latest pointer or alternative acceptance path is introduced.
Native SARIF model serializers delegate child serialization to Pydantic once;
they only arrange the resulting JSON values into the declared SARIF shape.
Collection conversion belongs to that final shape, preserving arrays in Python
and JSON output without another field serializer traversing the same payload.
Optimization preserves each per-gate aggregate publication, including interrupted
and partial execution, rather than reducing its frequency.

Duplication assessment consumes every candidate from its scanner. Within one
assessment, its existing captured-source owner must parse and tokenize each
physical Python source once and reuse that analysis across candidate spans.
Classification, measurements, original scanner data and final source
revalidation remain unchanged. This is invocation-owned analysis, not a
persistent cache or a substitute scanner. The interrupted check at
`20261023T222230.866234Z-2924444` retained the scanner's complete raw output but
stopped during assessment; its timings do not quantify individual Python
functions. Native before/after execution and current profiling must establish
the performance result without reducing scope or raising deadlines.

## Workspace snapshot and analysis engine

**Approved facade-planner cutover, 2026-10-29; implementation and runtime proof
pending.** [ADR-018's nested projection
contract](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/018-generator-declarations.md#nested-facade-projection)
requires a total rewrite of `codegen_facades.py` into a few declarative
composition lines, extending the existing workspace DSL with facade planning.
Reuse its native session, source bindings, queries and the existing utility
operations through `c/t/p/m/u`. Retire `CodegenFacadeSyntax` and the authored
CST/AST routes with their consumers; neither a moved monolith, a wrapper nor
visitors over native syntax nodes satisfies this cutover. Existing typed
candidate, initializer planner, injected ports and publisher remain the sole
owners of their responsibilities. Preserve all features and establish net code
reduction across the complete change. The mechanism descriptions below retain
their behavioral requirements, not permission to preserve superseded analysis.

Scope failures through the existing typed result/model and publication owners,
at the smallest coherent transaction or cohort. Retain cause, traceback and
context in diagnostics, and account for failed and unreached units. Continue
only proven independent work; an integrity failure blocks unsafe dependents.
The final command remains nonzero if errors occurred, preserving valid effects
and WIP. A local failure must neither crash unrelated independent work nor
become a silent skip or fake success. Unexpected exceptions are not broadly
captured and normalized; no second error framework is introduced. This is the
current target under ADR-018, not proof that the executor implements it.
Facade source rendering returns its existing typed Result; a package without
that family retains explicit absence outside Result. Facade-path election
likewise returns a successful native path, a typed ownership failure, or
legitimate absence. Accessor selector binding consumes that Result at its
existing planning boundary, rather than throwing during resolver construction.
Borrowed source projects already supply their source epoch; a separate text
mapping is an optional planned overlay, not a second mandatory input.

Recursive component facades use the existing family declaration renderer and
native C3 ordering. Each private component domain publishes through its sibling
module and the child package's generated initializer. Discovery follows the
declared facade family and source ownership, including nested domains; it does
not maintain a separate directory or class catalog. Existing authored
declarations retain their identity and behavior.
The existing module-skeleton context and template are the structural base for
both missing declarations and refactoring existing modules. The same native
session inventories declarations, imports, bases/MRO, aliases, authored bodies,
exports and ownership, and fills that typed context by reference. Its generated
slots own class structure and publications; Rope preserves and repositions
authored source through authenticated regions and native refactorings. No
parallel Python string emitter, parser, registry or rendering engine replaces
those slots. The optional base module and class remain paired for ordinary
skeleton consumers. Missing domains start without an invented first provider;
their initializer owns the required documentation. Existing authored regions
remain actual source inputs, never placeholder Config/Settings/Ping content.
An owning composition's base order is part of that semantic contract.
Repeated rendering recognizes a retained base by its native declaration
identity across source views and keeps its precedence. Two
individually valid domains can impose opposite precedence on shared ancestors,
making their generated aggregate impossible to import. Repair the contradictory
owning composition and preserve its consumed capabilities; do not hand-reorder
the generated root, drop a capability, or suppress the native C3 failure.
Generation must retain a jointly valid ancestry for dependent facades before
publication. A failure while importing that aggregate does not prove any gate ran.
An ordinary facade whose normalized text equals both its previously proved module
and the current candidate source reuses that same C3 proof. Every preceding
ownership, initializer, provider and normalization check still runs. A changed
rendering keeps its final proof; a recomposed domain also keeps its enclosing
consumer checks. This is invocation-local proof reuse, not a new cache. The public
regression changes only a candidate provider to an impossible C3 diamond while
the facade stays identical, expects refusal, then verifies view restoration and
unchanged physical sources. No timing improvement is established without a run.
Native composition ownership includes both domain superclasses and published
class members supplied by that domain. A facade that publishes input entities
through aliases retains its authored identity and nested declarations.
Supplier admission reads native declarations lazily; it does not infer every
inherited attribute to establish a direct domain publication.
Within one unchanged candidate, domain-owner election retains the exact member
suppliers authenticated during admission for its subsequent composition comparison.
This reuse ends with that election call; it neither skips the initial integrity
checks nor adds superclass or callable suppliers to the comparison's evidence.
Member classification receives an operation-owned lazy factory for the existing
native member resolver. It captures the same declared source mapping and constructs
that resolver only at the first model-contract query. Subsequent queries reuse its
native resolution state, not cached declaration kinds. Exception, enum and protocol
classification still precede that query; unresolved contracts, empty contracts and
invalid ancestry retain their failures. The factory is discarded when its operation
or captured source view ends, never retained across publication or source changes.
Method admission must use the existing DSL's native declaration, callable and
descriptor queries, retaining conditional definitions and excluding methods
owned by nested classes. The former predicate over cached native AST is a
superseded implementation path, not a permitted replacement for Rope's native
queries.
Native member bindings are evaluated only when superclass suppliers do not elect it.
Domains at one depth stage their seeds together before one dependent initializer
pass; shallower domains then consume the completed child publications.
An unchanged module owner retains its captured native view while seeding.
Actual module moves rebind their candidate before the seed consumes it.
Provider reexports retain Rope's imported-name provenance through resolution.

One generation process runs several publishing surfaces. The workspace snapshot
records each source's read state once; after a surface publishes effects, the
executor rebases the recorded states of exactly the written paths, so a later
surface verifies its plans against the bytes this run wrote. External mutations
still fail the unchanged-file proof, because only the run's own publisher may
rebase. CLI failure rendering emits native exception notes (owner, base index,
inferred kind, scope identities) after the message: producers attach the causal
annotations, and dropping them turns a precise diagnosis into a bare string.
The existing captured-source override decides rebinding before the imported
module is elected; a declared leaf import does not restart at an ancestor
package and mistake namespace traversal for a provider cycle. Campaign
`flext-pipol` (2026-10-28) owns the accepted, implementation-pending
single-read contract across lazy planning, model→protocol and docs: reuse
unchanged observations in the same native engine, refresh changed resources
incrementally and retire routes that reopen projects for later phases.

Component-call correction follows the same native family composition through
all ancestor components and nested namespaces. It rewrites a direct component
method call only when the bound public facade resolves the identical callable.
Class construction, base expressions and entity/type references retain their
existing declarations. Consumers without a bound facade and calls within the
owning private family require the separate semantic receiver cutover; textual
class-name replacement does not authorize those rewrites.

`FlextInfraConformWiring.codegen_conform_collaborators` binds the component planner
through `p.Infra.CodegenConformPorts`, using the public utility facade. The orchestrator
passes the same typed candidate and snapshot to those injected capabilities.
The component planner receives the existing initializer planner by reference;
it does not construct a second lazy-export implementation.
It retains original physical witnesses, additions and retirements through each
fresh candidate view, and returns file plans to the same atomic publisher.
Domain discovery uses the snapshot's repository ownership inventory, so nested
members retain their own generation pass while remaining native import providers.
Dependent child initializers and the root family facade belong to that same
candidate before runtime acceptance.

| Infra declaration                                                 | FLEXT architectural declaration                                                                                                                                            |
| ----------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| This subproject's Workspace snapshot and analysis engine section. | [ADR-028 Decision 17](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md)                |
| ADR backlink to this exact Infra section.                         | [ADR-028 bidirectional traceability](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md) |

### Single-Project Repository Snapshot and Memoized Facts (ADR-028)

The complete same-engine incremental refresh contract below is accepted
and pending implementation/runtime proof. Dated partial-implementation
observations do not attest fulfillment of that contract.

The operator-approved 2026-10-28 STRICT campaign starts with the documentation
and work-record alignment described in
[ADR-029](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/029-always-working-one-complete-cycle.md#current-state-and-recovery-order).
`flext-brr3y` tracks the campaign; `flext-ir794`, `flext-jskve`, `flext-s9r3a`
and `flext-1engx.15` keep their existing bounded responsibilities. A command that
cannot import its implementation has executed no downstream gate. Only the
causally necessary bootstrap repair belongs to that initial documentation
delivery; structural application waits for its native acceptance.

In the subsequent discussion about moving the incremental repair before
documentary publication/validation, the operator replied, "continue para
executar o plano até o final". The adopted execution boundary advances only
the causally demonstrated candidate-planning repair needed to publish and
validate those documents, after the affected owners are aligned. S0 remains
open through native documentary acceptance. This continuation does not waive
the specification: post-publication rebase and atomic-publisher receipts remain
separate S3 obligations and do not explain or prove repair of the present
planning timeout. Pilot order, complete gates, budgets and the analyzer freeze
remain unchanged.

The approved rollout qualifies three peripheral pilots, one dbt, one tap and
one target, before structural foundation rollout. Their identities and proof
belong to the active plan and work record, not a fixed project list in this guide.
The completion and admission owner remains
[ADR-029](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/029-always-working-one-complete-cycle.md).

Generation and modification run through one workspace organizer. It loops over the
selected repositories in dependency order without worker pools; each repository
invocation owns one planner and one native workspace model. The model is injected as
`p.Infra.WorkspaceSnapshot` into that repository's planners, renderers and queries. A
service that can run standalone opens its own snapshot only when none is injected; no
consumer opens a second snapshot or analysis project while one is bound. Generated
rule builders pass the same snapshot to their classifiers and library-prefix discovery;
they do not discard it before calling snapshot-owned package or layer queries.
Declaration-scope ancestry and payload inspection also use that snapshot's original
engine and frozen epoch. Opening another project rereads unbound source and repeats
its layout work; re-entering `frozen_layout()` would clear the outer epoch on exit.
The public `mod` composition preflights the selected repository references and
uses the existing dependency-order owner before invoking each repository handler
in the same process. Each rule plan contains only that repository's staged provider:
the authored catalog with that repository's computed fact utilities. Authored
fixture discovery collects resources from separate repository plans and verifies
each fixture owner once.

Each repository snapshot owns exactly one analysis project rooted at that repository's
runtime owner root (`u.Infra.runtime_owner_root`). It does not merge sibling repository
trees into one project. A cross-repository operation passes its separately owned native
projects to the native multi-project refactoring capability rather than building a
parallel cross-repository model. Only the `u.Infra` snapshot and adapter owners name the
underlying implementation; orchestrators, models, protocols and external consumers see
the generic `p.Infra` capability.

The snapshot supplies its authenticated filesystem to that project's first native
constructor, before preference or source-root election can read a file. Binding the
elected roots and candidate completes that same instance; it does not construct a
second project from the election. The original native core, resource observers and
first-read witnesses survive this initialization, and the lifecycle owner closes the
project once. Independent callers retain the native filesystem default unless they
explicitly inject a source view through the same factory.

The native project's identity remains stable across candidate bindings; identity
alone therefore does not authenticate a derived memo. Derived facade census and
resolver observations belong to the active source binding, rather than a
process-global `id(project)` key. Reuse the native parsed facts and their own
invalidation. A new source epoch discards cached finder results. Rope elects
a module against the current roots when a consumer next requests it. Physical
before-images remain authenticated separately and retain their original baseline
across candidate transitions.

Source-base lazy declarations read the bound candidate through the injected
project's authenticated source access. A captured module path identifies its
declared owner and takes precedence over native election by import spelling;
only modules without a captured owner use the native elected resource. Earlier
captured text never replaces missing candidate bytes. The
resolver retains a lazy declaration inventory for that binding, including an
absent name, rather than discarding it and rereading live files. Namespace
descent uses captured module identities and native module election; it never
constructs a sibling filename from a namespace segment. Physical publication
witnesses remain owned by `source_state`, separate from candidate `source_text`.
This correction still requires the original public runtime and native gates;
source changes alone provide no acceptance receipt.

Import-origin repair requires a declared public destination and the same native
declaration, not merely an attribute with the same spelling. A package's implicit
child module cannot replace a facade instance, and a retired lazy route does not
authorize importing an unpublished name from its former provider. Route election
therefore checks the destination package's explicit exports and proves the original
provider binding identical before changing the consumer import. Direct module
lookup retains its existing contract; the stricter publication requirement belongs
to public import routing.
Native provider capture owns resource addressing and source selection. Route traversal
consumes that capture and one module/name binding identity, so publication policy does
not duplicate filesystem discovery or expand the resolver's independent inputs.
The typing-scaffold cleaner skips Rope's unused-import analysis when the candidate
contains no import of `typing`: only typing imports are eligible for removal there.
It still authenticates and removes empty typing guards before that decision.
Facade collision analysis separates lexical guard provenance from declaration
collection: only a native import binding to `typing.TYPE_CHECKING` or its
`typing_extensions` counterpart makes a branch type-only. Runtime redeclarations
still participate in collision detection. Its consumer checks use the existing
typed test matchers without changing the collision contract.

Every derived fact is a lazy memo on the snapshot, computed on first query and
reused for the rest of the run:

- `workspace_python_files`: the governed source inventory for this repository;
- `workspace_source` / `workspace_sources`: authenticated reads carrying the
  atomic file state, digest, module and member of each source;
- `workspace_module_tree`, `workspace_module_imports`,
  `workspace_module_closure`: the engine's parsed module, its runtime and
  `TYPE_CHECKING` import edges, and their transitive closure;
- `workspace_resolve` / `workspace_class_ancestors`: the defining identity of a
  name and its linearized class ancestry, from the engine's own object model;
- receiver bindings, facade paths, pyproject texts and codemod renderings, each
  keyed by the identity that determines it.

A memo is valid only for the source state it was computed from. After a batch
publishes, the publisher refreshes the snapshot for exactly the published paths:
the engine revalidates those resources and the snapshot drops every memo entry
derived from them. A later query recomputes from the new bytes. Publication and
source authentication still belong to the existing transaction owner; the
snapshot never authorizes a write.

Each repository snapshot lives only for its invocation. There is no cross-run cache,
persisted import index, or automatic-import database; the engine's object database is
persisted only for the generation and modification verbs that declare it.
`workspace_snapshot_verify` rechecks the captured source states before that repository
invocation accepts its plans.

The lazy-provider pass consumes the authenticated repository root and the
snapshot's source inventory only. Configuration, local workspace metadata and
the conformance target are resolved by the managed pass that consumes them;
initializer planning does not repeat that resolution for every member. Both
passes retain the same source authentication and publication boundaries.
Declared facade parents outside that inventory resolve through the bound native
project's elected package resources, including the consumer's admitted editable
suppliers. They remain read-only inputs, never additional plan targets. Namespace
spelling does not establish a sibling directory; do not construct substitute
paths or run another ambient-import election beside the native source model.
Local FLEXT setup binds only the selected distributions after frozen installation.
That source-binding step uses native no-dependency installation and then native
dependency compatibility checks before publishing its selection receipt; it never
re-resolves third-party dependencies or replaces the consumer's locked SDK origin.
The setup composition must load this declared source owner in the same physical
consumer environment, including on a cold installation, without Python-path shadows
or borrowing another workspace's interpreter.
After frozen provisioning, the executor bootstrap must satisfy the contract in
[Generation Staging, Transaction Journals, and Modernization](#generation-staging-transaction-journals-and-modernization).
The local `toolchain.editable_sources` declaration is consumed only by the fresh
typed source-selection process, never captured in Makefile rendering. That owner
validates the entire selection before publishing its existing receipt. Already
correct editable origins are observed through native PEP 610 metadata, without
another installation or a separate inventory. The bootstrap alone is not an
editable-selection or dependency-qualification receipt.
The bounded Make-bootstrap operation receives the same publication collaborators
as generation; a missing publication capability is an error, never permission to
edit the generated Makefile directly.
Native scalar match captures use the SDK's `get_capture_region(name)` boundary.
Infra's `semantic_capture_region(module, match, name)` validates the returned
half-open offsets against that same module's source. It does not obtain an AST
node or reconstruct its region. An absent capture raises explicitly; the selected
SDK must supply this capability without an Infra parser or fallback.

The native-query cutover is not complete: snapshot import classification and
remaining source transformation consumers still require migration and runtime
proof. Reusing one project does not prove incremental refresh. Creation, movement,
removal and export changes must invalidate the affected native and derived facts
before readers resume. Source, built wheel, installed SDK and the original public
Make invocation require separate receipts. A source-derived MRO failure belongs
to the native SDK owner; its repair must preserve the installed capture and
source-binding query capabilities rather than replacing them with an older SDK.

The codemod generic-specialization fact is declaration-only, before migration:
it passes the injected `snapshot.engine` to the facade-member owner, resolves
the published `p` and `t` classes and their inherited members through native
source identities, and reads PEP 695 alias declarations without evaluating
their values. Only a `p` alias whose immediate subscript origin is the exact
same-named `t` binding contributes. Target and dependency packages are never
imported to derive this fact. Unresolved or dynamic candidate identities fail
explicitly; no runtime retry, omitted fact or second analysis engine is allowed.
This contract is not runtime acceptance; the consuming public `make mod` and
subsequent global gates remain the integration owner's proof.
Facade-member census, ownership and component metadata use that same injected
source project, including external-library classification. Their canonical APIs
accept native bindings, not arbitrary runtime objects. Published facade selection
is shared across the requested letters; qualified publishers remain qualified
(`infra.contracts` and `infra.pulumi.lib` are independent publication boundaries).
Source ancestry and declaration kinds retain the configured owner precedence;
direct protocol declarations are not confused with concrete protocol descendants.
Facade namespace admission identifies `Protocol` among the direct effective bases
returned by the native source engine, including aliased imports and parameterized
bases such as `Protocol[T]`. The engine owns their `__mro_entries__` expansion;
this decision does not compare generic alias identities or discard their arguments.
An unresolved provider retained by a previous generated facade is not a protocol
marker; its admission and re-derivation remain with the existing generated-provider
owners, while authored unresolved bases retain their explicit failure. A namespace
that directly combines `Protocol` with a concrete part still fails before
publication. The same rule applies to nested namespace classes.
Generated facade header rewrites retain the source offsets of the enclosing owner
until stale bases have been removed.
Binding identity is proven by the same alias declaration or exact nominal binding,
never by equal expression text or generic origins with their arguments erased.
Facade class targets use the existing native object identity, including the module
and the complete enclosing scope path. Equal short names in different nested
scopes do not make an authored shadow redundant under C3.
Unknown kinds and unsupported dynamic identity proofs fail explicitly. No metadata
producer imports the target to bootstrap its own migration, and no runtime API
compatibility branch or second classifier is retained.
Repository planning emits an exception's original traceback when capturing its
failed outcome. The final report retains that same cause; interruption before
the cohort finishes cannot hide the first failure behind a timeout.
Returned planning failures retain and emit the same original exception as raised
failures. Publication-identity diagnostics attach the already-observed route,
binding kind and expected/observed owner to that exception; they do not resolve
another candidate, manufacture a cause or replace the failing publication check.
Each repository keeps its own module index and name bindings, including internal
packages whose names may also occur in another member. The source engine shares
directory facts keyed by physical path and module facts keyed by native parsed-module
identity. Resource invalidation cannot reuse facts from the replaced parse. An explicit
planned source view derives its own facts and cannot populate the original snapshot's
facts.
Semantic campaigns with explicit consumer roots carry the snapshot's elected
member roots into behavior-consumer ownership and source-view discovery. Their
shared native project may be anchored at the common parent of independent
checkouts. Each source belongs to its deepest elected repository; an unselected
source fails ownership admission. The physical source inventory remains Git-owned
within each elected checkout.
Facade-letter election consumes the parsed module from that same source
project, including candidate overlays. It must not parse the module's text
again or keep a separate source-text cache to identify its exported letters.
Export declarations retain the shared literal and named-sequence semantics.
This query does not authorize publication or replace source-state verification.
Protocol-consumer discovery likewise reads the native module's tree and lexical
scope together. It must not construct a string module after separately parsing
the same source to find receiver references.
Tooling derived from planned Python sources uses that same injected view for
first-party namespace discovery as well as runtime bases. Its source walk
includes directories such as a planned `src/` before they exist on disk.
Namespace discovery prunes hidden and excluded directories before descending
into them, including a provisioned checkout runtime.
Physical checkout discovery continues to use Git's inventory.
The lazy-initializer orchestrator binds its existing planning, rendering, source-view
and snapshot owners directly. It likewise reads the first-party set from the discovery
utility, which needs no runtime detector and no dependency service. Neither
initializer planning nor source-view
namespace discovery composes the generated root utility facade that it may need to
repair. Publication remains with the same conformance publisher; these dependency
boundaries introduce no alternate generator or initializer writer.

The lazy-map freshness validator consumes that same planner in verification mode.
Its unchanged-source comparison must be paired with independent fresh-process
public consumption: resolve the declared export, its owning identity and the
consumed MRO capability. Account for legitimate eager metadata separately from
lazy bindings. A child package's exports never become an ancestor export cohort.
The generated initializer's bootstrap must be usable before its target package
is repaired; the Core specialization remains at
[ADR-014](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/014-family-part-shape-rope-codemod-rules.md#core-lazy-bootstrap).
This acceptance contract is not evidence of an implemented or integrated repair.

Conformance binds source-planning capabilities through the existing Codegen domain
facade, never through the generated root utility aggregate or a mirrored `u` facade.
That domain composes the existing capability owners by MRO; public orchestrators do
not flatten their private helper methods into another implementation. Runtime-only
workspace, dependency and validation services remain lazily selected from their
existing package exports when their operations are exercised. These bindings retain
the same planner, source snapshot, admission guards and injected publisher.
Native project construction belongs with the existing source-project factories;
module queries inherit that capability through the runtime facade. Catalog
utility rules use the declared provider-rule owner directly, without a second
catalog reader.

Current state (2026-10-26): the one-project-per-repository contract is accepted in
ADR-028 Decision 17. Module-level identity reuse is partially implemented; nested class
qualnames, publication refresh, and the remaining consumers of source-base analysis are
still in the `flext-1engx.15` cutover. Generation retains a separate repository
snapshot through its lazy-provider and managed passes; nested inventory membership
does not enlarge that repository's native source election. Managed source views
without declared effects reuse that repository's engine and authenticated reads.
Scoped lazy planning indexes that repository's own inventory; the outer declared
repository loop owns the nested checkouts rather than indexing them again for
each ancestor's initializer plan.
Effectful candidate views still open a distinct overlay, so the complete target
remains unmet until provider invalidation updates the one bound project safely.
This status is not a performance or convergence receipt.

### Profiling a root verb

The generation start message includes the resolved profiling flag and destination
beside its native PID. These process settings are evidence of selection, not evidence
of a completed capture; the raw capture and readable report must still be verified.

Profiling is opt-in: export `FLEXT_INFRA_PROFILE=1`. The private generation and
public `mod` handlers set `FLEXT_INFRA_PROFILE_OUTPUT` from the typed Make spec
(`generation_profile_path`, `modification_profile_path`), so an output path
exported by the caller is overridden. A profiled run writes
`<reports>/codegen/gen-<id>.pstats` (and `<reports>/refactor/mod-<id>.pstats`)
with a readable `.txt` beside it. The signal checkpoint observes termination
through the CLI's existing parent-signal observer while a native child is
active. It captures completed profile entries without disabling the profiler,
restoring handlers or invoking the displaced terminating action; the process
owner first cancels and reaps its child. Direct termination outside that
containment retains the previous native signal action. A checkpoint publication
failure remains visible without replacing the command's first failure.

The native profile owner prepares its configured output directory before starting
the operation or registering signal checkpoints. A planning rejection can occur
before generation creates any report artifacts; it must still leave the same
immutable profile and readable report. Directory preparation errors fail before
the profiled operation, not during finalization after its original failure.

The CLI composition injects the existing `CProfileReport` renderer into the
stdlib-only clock's finalization. It renders and emits a bounded summary from
that invocation's immutable capture, using the canonical tooling sort and row
limit, after native profile publication. The clock only transports the callback
and capture path; it does not import application models or configuration.
Report failures remain visible through the same finalization owner without
replacing the operation's first exception or nonzero status. A report failure
after an otherwise successful operation is an error. This applies when Python
finalization runs; it does not change signal actions or promise cleanup after
an uncatchable process termination.
For a nonzero `SystemExit`, the existing diagnostic emitter prints a secondary
report failure because Python does not display that exception's attached notes;
the original exception object and exit code remain unchanged.

The complete invocation, including profile publication and child cleanup, keeps
the operator's 60-second budget. Reserve termination time inside that budget;
never increase it to finish a profile. An interrupted capture remains partial,
and absence of a readable capture is a profiling defect, never a speed result.
When an external deadline encloses the shared heavy-operation lock, use the
native `flock --no-fork` form: the monitored child must remain the actual Make
invocation. If a forking lock holder exits on TERM first, the deadline monitor
may return while its descendants remain alive. Consume the command result and
verify termination of its owned processes; the monitor's disappearance alone
does not prove cleanup.

The first structural optimization retains the invocation's snapshot and
precomposed rule plan through fixture verification and the initial scan. No
source transformation precedes that scan. Later candidate changes still require
their own current analysis; this first cut does not authorize reusing the
original plan after publication. Native tool caches and per-invocation facts
are the approved reuse boundary; Infra adds no persistent semantic index or
derived-fact database. The existing shared workspace, candidate and report
owners remain the implementation boundary; ADR-026 is still proposed.

Scope producers share the snapshot's explicit-export facts, read from the
engine's existing module tree with the canonical assignment reader. Membership
queries use the same elected file inventory as a set; they do not traverse the
member's full path sequence for each module or ancestor. Declaration discovery
uses that same native tree instead of parsing its captured text a second time.
The original authenticated source states remain the verification inputs.
Imported-package discovery also consumes that native tree. The existing
absolute-import reader owns the statement traversal for both source-text and
parsed-module callers, preserving nested imports and excluding relative imports.
Its member-wide result is retained on the same source-epoch snapshot, so utility
producers and renderers share one traversal of that member's native trees.
Namespace-location questions also share that snapshot, keyed by the consumer root
and source path. The import law remains their sole classifier; a captured
non-package result is reusable only within that same source epoch.
Runtime dependency facts are keyed by requirements and the interpreter import
path, not by the facade or mixin class through which the producer was called.
Both callers consume the same existing metadata owner and closure calculation.
The existing progress channel records each scope producer, utility producer and
renderer before invocation and on exit, with its wall duration and a completion
flag. A failed producer remains incomplete and its original exception escapes.
A timeout therefore identifies the unfinished producer without
mistaking an earlier completed log line for the current work.
Routine negative annotation-deferral predicates do not emit per-class debug
messages; phase summaries and original exceptions carry actionable feedback.
Singleton-model classification propagates the original native ancestry failure.
An incomplete hierarchy is not a no-op and cannot be deferred to a later
fixed-point pass as proof that no model transformation is needed.
Facade-member classification also preserves that failure; an unresolved class
cannot be reclassified as a function to continue library-owner discovery.
Import-boundary failures identify the consumer path, imported binding and
provider so a structural-repair request locates the actual source owner.
The reverse-import producer receives the same snapshot inventory and native
trees for syntactic service pre-election and layer ranking. It retains its
member-scoped ancestry resolver; sharing syntax does not change import
resolution or merge homonymous internal packages across repositories.
Native staging serializes already validated rule mappings through the existing
JSON adapter, using JSON-form YAML rather than the generic runtime-value YAML
normalizer. A scan stage writes its elected rules as one native document stream;
global utilities remain single-document files. The same document writer serves
staged providers and staged fixture rules. Source catalogs and golden
snapshots are not rewritten by this optimization.
Fixture staging retains each source rule's filename for its bound native
document stream, so native configuration failures identify the owning catalog
file. Every declared rule and test remains present; durability stays with the
existing atomic publisher.
Computed fact selectors use their declared JSON form: derived selector keys may be
longer than a YAML flow mapping permits. The staged provider's content identity
hashes the exact serialized paths and bytes, including that format choice, so a
different encoding cannot reuse an older directory's identity. Reusing a staged
provider also verifies its complete physical inventory and
every expected file digest through the existing authenticated tree owner.
Directory existence alone does not admit a materialization; missing, unexpected
or altered entries fail before native execution.
Read-only member ancestry passes use the existing native project's frozen
layout context, reusing folder and module elections for that pass without
changing its consumer root. Facade component discovery obtains each holder's
member inventory once before comparing component bindings; it does not repeat
the same directory query for every member. The same facade-member owner builds
its declaration inventory once per class and passes it by reference to package
ownership checks, rather than rebuilding ancestry for each method. The inventory
belongs to that source view and is never retained across candidate transitions.
Owned-member reference election also
captures each facade's member names once per census, rather than enumerating
the facade again for every owner/member/receiver combination.
An explicitly empty reference selection retains the authenticated lineage and
native hierarchy validation, but does not enumerate foreign member bindings
that cannot contribute. The project's own member declarations remain census
inputs, including inherited bindings, even without consumer references.
Protocol-member consumption resolves every receiver through Rope's lexical
scope and original imported identity. It does not infer a module-wide binding
from a FLEXT AST census: repeated imports, shadowing and nested scopes remain
the native resolver's responsibility. Removing that shortcut adds no alternate
index or cache and does not establish a performance improvement; the full
generator and its invocation-owned profile remain the validation boundary.
Family-composition checks retain the explicit-export contract and the facade's
declared namespace, but derive membership from the governed snapshot inventory
and compare native declaration identities through the same `snapshot.engine`.
The facade must compose every class exported by its family modules; homonymous
classes in different modules do not establish that relationship. Native scope,
binding and ancestry queries own the proof. A missing or ambiguous required
identity fails explicitly; no AST interpretation, physical `rglob` census,
name-keyed ancestry reconstruction or fallback authorizes a composition result.
Required declaration names filter native class scopes before binding inference:
the selected namespace elects only its own name, and family modules elect only
their explicit exports. Admit required identities incrementally per module.
Compute the facade's complete native MRO once, only after the first nonempty
required set, and return false at the first missing required identity. Errors in
visited bindings or ancestry remain failures; they are never treated as empty sets.
A known replacement does not retain the former class declaration. When the family
exports no owned class, a unique valid namespace satisfies the composition contract
without an MRO query. This uses the same snapshot and adds no separate semantic
index or cache. The native Make
profile measured composition in the hot path; source changes alone do not prove
an improvement or complete the public command.
This is the active Rope-only cutover contract under ADR-028 Decision 17. At the
initial 2026-10-29 source inspection, `composes_family_package` still used the former
tree/class-info and name-traversal path. That implementation is migration input,
not a permitted alternate engine, and this documentation update proves no runtime
recovery or completed cutover. Qualification must rerun the public Make boundary
with preserved exports, aliases, nested namespace ownership and unrelated homonyms.
Authored catalog parses and provider mappings are memoized by their exact current
contents in process memory. The custom persistent parsed-catalog store and its
configuration are retired; native tool caches retain their existing contracts.
The ancestry inventory may reuse its member-scoped native module only when the
resource bytes and that module's source both equal the captured source. Proposed
or changed text keeps its existing native string-module path. This does not
combine member projects or change resolution of homonymous packages.
Source-module reads require the native source-bearing capability before using its
captured text. A single-file export query reuses its current native module when
the captured text already matches; otherwise it binds only that candidate through
the existing source-view owner. It does not discover or copy the repository's
complete source inventory for each queried provider.
Facade-owner derivation reads package exports through its existing captured-source
reader; a native package object is not passed to the source-module guard.
Callback admission uses Rope's native restructuring hook once;
the adapter counts observed/admitted matches there and leaves change computation
to the native implementation. It does not filter the same occurrence again in a
second change-computer override. Snapshot consumers use the shared source ports,
including their mutable-map value contracts, rather than concrete model classes.
Untyped SDK core and match results enter through strict native adapter admission;
the project subclass does not override SDK methods merely to replace their inferred
return annotations.
Own-method MRO promotion authenticates builtin decorators by native identity,
including imported aliases. The emitted classmethod decorator must retain the
builtin object identity in its actual lexical scope; a shadowed same-spelled name does
not satisfy the publication contract.
Post-promotion reads the selected scope's indexed decorator bindings and uses
the shared native binding comparison. SDK module wrappers for the same Python
builtin retain that identity; a source declaration that shadows it is refused.
The existing native import owner elects a deterministic capability-derived alias
only when the canonical member binding is shadowed in a participating lexical
scope. It checks native bindings for each candidate spelling, publishes the
elected alias through native import operations, and authenticates the rebound
candidate before publication. This is source-local collision avoidance, not a
registry, compatibility alias, or alternate import pipeline.
Documentation collection and pytest collection publish distinct manifest methods;
their different inputs must not collide in the composed utilities facade.

The joint loop consumes its returned post-phase scan instead of discarding it
and repeating the same scan. Semantic publication retains the canonical
publisher's acknowledged paths. CSV campaigns additionally return authenticated
post-publication states; their count must agree with the published file count.
An actual CSV effect refreshes the model and requires a new complete scan before
the loop returns its report. Empty campaign effects do not authorize stale input
reuse or waive the existing post-publication scan and cycle checks.

Current state (2026-10-25): the root `rename-plan` closure and the quadratic
scan-target discovery of the semantic source closure are being reduced under epic
`flext-1engx`.

## Related Documentation

- [Make Commands Guide](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/guides/make-commands.md)
- [Codemod Rules Guide](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/guides/codemod-rules.md)
- [CSV Rename Campaigns](csv-campaigns.md)
- [Repository Configuration and Local Overrides](local-config-overrides.md)
- [Model-Class Boundary Migration](model-fields-migration.md)
- [Git State Capture](git-state-capture.md)
- [Plan Collection](plan-collection.md)
- [Recovery Runbook](recovery.md)
- [ADR Index](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/README.md)

### Workspace settings type correction (2026-11-02)

`src/flext/settings.py` annotated `model_config` as the nonexistent
`p.SettingsConfigDict`. The annotation now uses the existing `t.SettingsConfigDict` type
while `m.SettingsConfigDict` continues to construct the configuration. Root Pyrefly
decreased from 15 to 14 findings, all concerning the missing `p.Root.PipelineStageData`;
focused Ruff passed. The global primary gate still exits before checks because
`p.Infra.GitIdentityReport` is missing. Rope wrote the change but reported
`ResourceNotFoundError` while scanning the pre-existing dangling `.hadolint.yaml` link;
the link target `.qlty/configs/.hadolint.yaml` is absent. The reported Rope operation is
therefore not treated as a successful complete transaction.

The Rope resource failure was reproduced independently with a real temporary project
containing a dangling symbolic link: `Project.root.get_children()` raised
`ResourceNotFoundError` for the link. An isolated `ChangeContents` operation did not
itself fail without the workspace's observer path, so this narrower reproduction does
not establish that every write fails. The loaded Rope distribution reports version
`1.15.0+dc.10` and VCS revision `d56a179adcb2a8d932d96e742cdc42abebaf3885`; its loaded
file is in the workspace virtual environment.

After the carrier-analysis correction, `make check CHECK_PHASE=primary` reached all 32
projects and exited 2 with 7,986 findings. The complete native report is
`.reports/gates/20261102T082916.268560Z-1692474/check/310876b0-67cb-4d33-ba82-9a2f461d9ee5/check-report.md`
relative to the FLEXT root. This run occurred while shared source was changing and is
not exact-revision acceptance. Direct root Ruff and Pyrefly diagnostics reported 2,296
and 14 findings respectively under their own scopes; they are not equivalent to the
coordinated gate.

The workspace duplication census used the installed `cpd 5.1.1` through `jscpd --config
.jscpd.json --format python src flext-*/src` on 2026-11-02. It covered 32 source roots
and 2,314 Python files, reporting 1,267 clones and 13,003 duplicated lines (2.78%). The
configured minimum is eight lines and the report is `/tmp/flext-jscpd-20261102.log`.
Exit 0 only means the scan completed; it does not mean duplication is resolved. The scan
excludes tests and other paths, and its live shared sources are not an exact-revision
release receipt.

`qlty 0.662.0 smells --no-snippets src flext-*/src` completed with exit 0, reported
analysis of 32 paths and 2,690 files, and produced
`/tmp/flext-qlty-smells-20261102.log`. The output contains 626 similarity entries and
452 lines mentioning complexity; these are report-line counts, not deduplicated defect
counts. The output also references matches in example and test paths, so its comparison
population is broader than the requested source roots. Findings require causal triage;
exit 0 is not a clean-quality claim.

[adr-032-interactive]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/032-host-wide-heavy-gate-admission.md#amendment-2026-12-11-the-holder-budget-is-enforced-independently-of-cooperation
