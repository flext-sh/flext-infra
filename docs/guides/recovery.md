# Recovery runbook

<!-- Revision 2026-11-28.1; Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos. -->
<!-- Revision 2026-11-29.1; Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos: named complete validation on demand. -->
<!-- Revision 2026-12-08.1; Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos: coherent Make and Mise bootstrap publication. -->

<!-- TOC START -->

- [Broken bootstrap (the checkout's Makefile misbehaves)](#broken-bootstrap-the-checkouts-makefile-misbehaves)
- [Protocol candidate admission](#protocol-candidate-admission)
- [Install-mode mismatch](#install-mode-mismatch)
- [The recovery loop](#the-recovery-loop)
- [Orphan imports](#orphan-imports)
- [Racing-lane merges](#racing-lane-merges)
- [Render provenance](#render-provenance)

<!-- TOC END -->

How to diagnose and heal a checkout whose own tooling is the broken part.
Every cure here is owned state re-applied by a verb — never a hand patch
that the next generation cannot reproduce (consolidation postmortem,
2026-10-13).

For `flext-0029c`, the [native-bootstrap task route](execution-context.md#native-bootstrap-task-route-flext-0029c)
overrides the general Make-first recovery sequence below: use the direct public
Infra CLI for subsystem diagnosis, runtime, refactoring and gates; integrate Make
last with `flext-itpd1.4.13`. The confirmed trust decision retires pre-install
Python setup admission and copied resources, not the post-install stdlib import
guard. Recover native declarations/locks at their existing owners, provision via
Mise/uv, then verify installed imports and provenance at the existing typed owners.
Never restore the retired installer, persist supplier selection, or translate it
to shell. Repeat bounded native QA after causal repair; change tests only after
real subsystem and cold-bootstrap proof. These are requirements, not receipts.

## Broken bootstrap (the checkout's Makefile misbehaves)

Symptom: `make setup` fails inside the emitted recipe (unbound shell
variables, references to template features the pinned motor never emits).

Use the internal `codegen init` adapter from a provisioned generation tool
runtime, selecting the affected repository with `--repository-root`. An existing
project receives the canonical Makefile and its declared bootstrap dependencies
through the existing guarded planner and publisher. The artifact catalog declares
`.mise.toml` and `.envrc` as Makefile dependencies: provisioning and subsequent
direnv activation consume the same toolchain declaration. The existing Mise
composer retains the project's declared overlays. Planning and candidate admission
use that dependency closure. Neither initialization nor its fixed-point
verification writes `mise.lock` or `uv.lock`.
Change the renderer or its configuration when that projection is wrong, then
publish through this owner. The adapter adds no public Make verb.

Creation normally runs through the workspace's `make check` after the new member
declares its own metadata and its Git checkout is prepared. A standalone target
without a Makefile uses the same initialization adapter. A prepared tree with its
own complete project, integration, kind and source provenance receives the declared
generated layer, including Python automation files. This also applies to an
established non-Python repository that never tracked `pyproject.toml`; having a
commit does not prohibit generation. Missing metadata alone never declares that
intent. The Detector owns admission for ordinary generation and initialization,
including the checks for removed tracked metadata and existing authored Python
sources. Beads and Gas City are runtime components of the environment that enables
them; generation reads and writes nothing for them (operator order 2026-12-17).
Generation materializes files; installation and runtime bootstrap belong to `setup`.

For that standalone cold entry, run `codegen init`, `make upg`, `make setup`,
then `make check`. The provisioned generation tool runtime owns its native Mise,
Python and UV prerequisites. Setup installs the resolved destination dependencies
into that destination's physical environment. Initialization and generation do
not install dependencies, resolve locks, initialize Git or create commits.
The approved native target consumes shipped declarations and locks: official Mise
acquisition, native locked tool provisioning, then `uv sync --frozen`. A cold
checkout must not require Python generation of a copied bootstrap resource or
synthetic resolver. Missing inputs belong to explicit generation/upgrade, not an
AWK/shell parser or automatic lifecycle operation inside setup. This target still
requires real cold and repeated setup proof; it is not a recovery acceptance claim.

## Protocol candidate admission

Protocol recovery uses the same injected candidate validator as ordinary generation.
The bootstrap planner normalizes captured source without changing live files, stages
normalization, owner consolidation and barrel updates, then validates the exact
normalized candidate before guarded publication. A missing execution context is an
admission error. Failed static or cold-import validation must produce no live effects.
Source drift requires a fresh candidate; it never authorizes reverting shared work.

The source projector owns domain composition and its aggregate facade. The bootstrap
barrel publisher only exposes declared holders; it must not append every leaf holder
back to the aggregate, which can reverse native C3 precedence. Explicit exports are
read through the native source binding index, including annotated `__all__` declarations.
Generated modules are projections, not independent declaration authorities.

The shared candidate validator checks cold imports of the actual staged declarations.
Ordinary native type gates check their real consumers; no generated conformance witness
is required. Generation retires obsolete generated witnesses through its existing
retirement publisher. Runtime-checkable membership checks attribute presence and does
not replace static signature validation. Protocol family placement and ownership follow
the workspace ADR-018 model and service projection contract.

Independent native field-schema checks include the declaring class's PEP 695
type parameters in its lexical namespace. This preserves actual generic identities;
it neither skips generic fields nor admits an unresolved annotation name.

| Owner                           | Failure mechanism                                                                                      | Required correction                                                                                |
| ------------------------------- | ------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------- |
| Protocol source inventory       | A top facade's MRO omits holders composed by nested namespaces                                         | Authenticate the declaring source export and native owner identity                                 |
| Domain and aggregate projection | Existing sibling holders lose inherited contracts; flat re-publication adds conflicting ancestor bases | Preserve holder bodies and compose nearest native owners once                                      |
| Source import completion        | Root and declaration-module imports bind the same facade twice                                         | Authenticate their identity and retain one provider                                                |
| Native field-schema admission   | A generic field's forward reference loses its lexical type parameters                                  | Bind the actual class parameters before native schema verification; preserve unknown-name failures |
| Native declaration retirement   | Walking every qualifier treats an unrelated full attribute chain as a use of the retiring member       | Resolve complete carrier chains while retaining dynamic-owner rejection                            |
| Retirement resolution           | Repeated lexical resolution re-enters native inference                                                 | Memoize only within the same captured module proof, then discard the cache                         |

Acceptance requires positive and negative static witnesses, cold imports of the staged
and published artifacts, and fixed-point generation. Compilation, a completed source
preview, or a runtime-only membership check does not establish production readiness.

## Install-mode mismatch

`verify-environment` rejects a checkout synced in the other mode (CI's
locked noneditable build vs the local editable binding). Per
[ADR-030](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/030-member-locks-composition-upg-guard.md),
root CI checks out declared submodules and installs the composed workspace lock, while
member CI and standalone checkouts install their own committed member lock. Operation prerequisites
require the selected physical interpreter; they do not install or retry setup.
Run setup explicitly to consume the declared locked inputs and verify the
result. Under the confirmed native flow, physical ownership and symlink refusal
remain prerequisites, but an authored Python pre-install admission is not restored.
Installed FLEXT provenance verification follows native installation and fails at
its existing owner; it does not retroactively authenticate that installation.

## The recovery loop

Run generation and structural modification as separate operations, preserving
their original failures and publication receipts. Repeat `make check` after its
inputs change or to prove convergence on unchanged inputs. A failed or interrupted
run does not count as convergence and is not retried without repairing its cause.

In a workspace, ordinary generation covers its declared eligible projects;
`CI=Y` restricts generation to the selected project. Runtime isolation is a
separate contract. Shared WIP is an admitted input: Git dirtiness neither
invalidates a receipt by itself nor authorizes discarding work to obtain a clean
tree. Physical source, declaration, topology and destination checks still apply.

The transaction owner holds the journal lease during recovery and publication.
Temporary retirement authenticates the current exact Git control directory,
caller-authorized participant roots, journal version and transaction, original
path closure, manifests and registered staging intentions. Historical device,
inode and mount numbers are observations of the originating execution; their
equality across mounts is not durable ownership. The original records remain
unchanged, including their internal parent bindings. Retirement authorizes the
recorded logical tree in the currently authorized scope; it does not establish
physical continuity across indistinguishable clones or snapshots.

The durable manifest comparison preserves entry paths and kinds, permissions,
owner/group and host attributes. Manifested files also retain their size, digest,
link count and modification/change timestamps. Incomplete intentions retain only
the fields actually recorded, their available original parent bindings and the
same current transaction-path closure. Unregistered residents, aliases and changed
recorded file metadata remain refusals. After that authorization, the existing cleanup
primitive receives the complete newly observed manifest and applies its exact
device, inode, mount, descriptor and journal CAS checks. Registration, active
publication, source validation and selected dependent-group compensation retain
their physical identity contracts, including the physical topology verifier used
by active journal preparation and committed-destination checks. The retirement
entry point composes its durable authorization with the same directory/entry
binding engine. An incompatible journal remains a blocking
input, not permission to rewrite its version or widen its authority.

## Orphan imports

The `deps` gate (deptry) fails any import the declared dependencies do not
cover, at check time. Cure the repository's dependency declaration or its declared
native source, never the consumer's import merely to hide the missing dependency.
`make upg` applies the declaration repair and relocks in the same pass; `make check`
never changes a requirement and fails on a lock that no longer matches them.

## Racing-lane merges

Before an administrative merge of diverged lanes: realign the branch
(`git merge --no-ff` the declared integration base), then run the repository's
applicable `make mod` rule or law selection and the declared check/test workflow on
the realigned sources. The ordinary validation operations are `make check` and
`make tests`. Local `make check` owns generation, repair and formatting
convergence. Request `make check-full` and `make tests-full` on demand or when the
active acceptance requires complete evidence. The private generation/repair/format
handlers are not additional public Make commands.
Repair a broken Make projection through the documented bootstrap owner first.
Textual mergeability is not semantic integrity.

## Render provenance

Generated artifacts carry `# @flext-rendered-by: flext-infra <version>`.
A drift between this stamp and the consumed motor is a regeneration order:
local `make check` re-renders with the declared generator. In CI, the complete
check phase validates projections and their provenance without regenerating them;
the default primary phase does not establish that complete verdict. Retain the actual
diagnostic and receipt rather than treating the stamp alone as proof.
