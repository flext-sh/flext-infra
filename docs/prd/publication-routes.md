# Root publication routes: flext-infra requirements

- **Status:** Draft
- **Owner:** FLEXT operator
- **Decision date:** pending
- **Target phase:** 0.12.x (integration `0.12.0-dev`)
- **Parent PRD:** [root publication and import routes](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/prd/platform/root-publication.md),
  owner of the publication forms (P-02) and of the consumers
- **Owning documents this PRD does not repeat:**
  - [hierarchical reuse](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/prd/platform/hierarchical-reuse.md):
    owner of each capability, loading, and the `settings` and `config` hook;
  - [flext-infra with less code](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/prd/infra/infra-least-code.md):
    destination of the 366 laws of the old catalog, the `production-usage` phase,
    test-only code, large fixtures and the Git runtime owner;
  - [codegen and gates that enforce reuse](hierarchy-enforcement.md): generated facades,
    loading wiring, owner-above and import-budget gates.
- **Owning ADRs:** [ADR-015 R1](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/015-consumer-consumption-law.md#r1--facade-only-import-grammar),
  [ADR-028 Decisions 10 and 21](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md),
  [ADR-036](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/036-flext-consumes-no-ai-hub-configuration.md)

<!-- TOC START -->

- [Problem](#problem)
- [Goals](#goals)
- [Non-goals](#non-goals)
- [Users](#users)
- [Requirements](#requirements)
  - [Functional](#functional)
  - [Non-functional](#non-functional)
- [Architecture](#architecture)
- [Migration and rollout](#migration-and-rollout)
- [Acceptance criteria](#acceptance-criteria)
- [Risks](#risks)
- [Open questions for the operator](#open-questions-for-the-operator)
- [References](#references)

<!-- TOC END -->

## Problem

`flext-infra` is what enforces the hierarchy: it generates each package's root, elects
the route of each import and rewrites the consumers. The election rule is right; its
output and the package's own facade are not.

1. **The failure does not say what to do.** Route election
   ([`normalization.py:776-858`](../../src/flext_infra/_utilities/_import_law/normalization.py))
   tries the root, the root facade that composes the class and the nearest public
   package. When none fits, the message is only `forbidden imports have no lazy package
   route` and the list of locations
   ([`normalization.py:401`](../../src/flext_infra/_utilities/_import_law/normalization.py)).
   The reader does not learn which package must publish the name, nor in which form. The
   rule landed with `d7f5598756` and `65c97e57d5` (`flext-qq72t`); an internal consumer
   reported its `make gen` stopped by it on 2026-12-24 (not reproduced at this revision).
2. **Workspace reading has no root route.** `FlextInfraWorkspaceDetector` is a service of
   the `workspace` subpackage
   ([`workspace/detector.py:17-20`](../../src/flext_infra/workspace/detector.py)). Since
   [#3495](https://github.com/flext-sh/flext-infra/pull/3495) the `FlextInfra` facade
   imports the class from that subpackage and no longer reaches it through the module
   object. [`api.py:23`](../../src/flext_infra/api.py) still imports the private module
   `flext_infra.codemod._rename`, which ADR-028, Decision 10, forbids.
3. **Guides and tests still name consumers.**
   [#3487](https://github.com/flext-sh/flext-infra/pull/3487) took the names out of the
   code, the configuration and the generated text. They remain in six files of
   `docs/guides`, in tests and in one comment of `config/tooling.yaml`, which changes only
   with the operator's authorization. The hierarchy requires the opposite: the owner does
   not know who consumes it.

## Goals

- Every consumer import has a route at the root, or the failure names the owner and the
  missing form.
- `flext-infra` meets, in its own facade, the rule it enforces on the others.
- The package decides by source and by MRO, never by consumer name.

## Non-goals

- Laws of the old catalog, the `production-usage` phase, test-only code and Git at
  runtime: they belong to the "flext-infra with less code" PRD.
- Generated facades, loading wiring and import budget: they belong to the sibling PRD
  [codegen and gates](hierarchy-enforcement.md).
- An exception list, a hand-written route or a compatibility map (ADR-028 D21).
- Changing the suppression rules in `config/tooling.yaml`.

## Users

| User                         | Need                                                       |
| ---------------------------- | ---------------------------------------------------------- |
| `flext-*` library author     | Learn from the failure what to publish at the root         |
| Consumer author              | Have the imports rewritten by `make mod`, without hand edits |
| `flext-infra` maintainer     | An own facade that passes the rule it enforces             |

## Requirements

### Functional

| ID   | Priority | Requirement                                                                                                                                                                                          | Source          |
| ---- | -------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------- |
| I-01 | Must     | When the root publishes the same object, the codemod rewrites the consumer import to the root, also when it comes from a public subpackage                                                           | Parent PRD P-03 |
| I-02 | Must     | The missing-route failure names, per location, the owning package, the name and the possible publication forms (facade operation, class at the root, port)                                           | Parent PRD P-04 |
| I-03 | Must     | Election handles the "nearest public package" branch according to the operator's decision on question 2 of the parent PRD; until then the current behavior stays                                     | Parent PRD P-01 |
| I-04 | Must     | Reading the workspace specification and the resolution context is published at the root, as part of `u.Infra` if it is a pure read of files and Git, or as an operation of the `FlextInfra` facade | Parent PRD P-07 |
| I-05 | Must     | `flext-infra`'s `api.py` neither reaches a class through a module object nor imports a private module                                                                                                | Parent PRD P-06 |

### Non-functional

| ID    | Priority | Requirement                                                                                              |
| ----- | -------- | -------------------------------------------------------------------------------------------------------- |
| IN-01 | Must     | Route election is computed once per run (already true: `cache(partial(...))` in `normalization.py`)      |
| IN-02 | Must     | No text, rule or test of the package names a consumer (parent PRD P-09)                                   |

## Architecture

```mermaid
flowchart LR
    src[workspace sources] --> gen[generator: lazy root of each package]
    src --> elect[election of the published route]
    gen --> elect
    elect -- root publishes the object --> rewrite[codemod rewrites the import]
    elect -- facade composes --> report2[report: use the facade]
    elect -- no route --> report[failure with owner, name and forms]
    rewrite --> gate[make gen and make check]
```

- The election order stays the one in `normalization.py`; what changes is the output: a
  rewrite when the root publishes the same object (I-01) and a useful report in the other
  cases (I-02). Rewriting a class use to a facade changes semantics and is not done by
  the codemod: it becomes a report item.
- Workspace reading (I-04) follows form (a) or (b) of P-02 in the parent PRD. If the
  detector's class methods only read files and Git facts, they belong to a `_utilities`
  part composed into `u.Infra`; the service keeps what has state.
- IN-02 removes the consumer name from generated text and configuration: the value
  becomes a configuration field of the project that uses it, not a `flext-infra`
  constant.

## Migration and rollout

1. I-02 and I-03 with synthetic consumer fixtures (no real project name).
2. I-04 and I-05 in the same PR: the own facade starts using the route it publishes.
3. IN-02 at any time, without touching `config/tooling.yaml`.
4. I-01 after slice 3 of the hierarchical reuse PRD (loading form at the tip).
5. Each consumer receives the changes through `make upg`; its `make mod` applies the
   rewrites.

## Acceptance criteria

| ID    | Requirement | Observable condition                                                                                                                                                       |
| ----- | ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| AC-01 | I-01        | In a fixture, `from pkg.sub import X` becomes `from pkg import X` on `make mod` when the root publishes `X`                                                                |
| AC-02 | I-02        | In a fixture without a route, the `make gen` failure names the owning package, the name and the three forms                                                               |
| AC-03 | I-04, I-05  | `flext-infra`'s `make check` passes, and `api.py` contains neither `workspace.` nor `check.` as class access                                                              |
| AC-04 | IN-01       | One `make gen` run elects each route once (count in the phase report)                                                                                                      |
| AC-05 | IN-02       | A search for consumer names in `src`, `config` and `docs/guides` finds nothing; `config/tooling.yaml` changes only with operator authorization and release notes are history |

## Risks

| Risk                                                                    | Response                                                           |
| ----------------------------------------------------------------------- | ------------------------------------------------------------------ |
| Changing the failure message breaks tests that read the whole text      | The tests assert owner, name and form, not the text                |
| Moving workspace reading changes internal facade calls                  | I-04 and I-05 land together, with the current behavior tests       |
| Consumers pin different `flext-infra` revisions                         | Fixes arrive through `make upg`; the parent PRD orders the phases  |

## Open questions for the operator

Questions 2 and 3 of the parent PRD ("nearest public package" branch and destination of
workspace reading) decide I-03 and I-04. Recommendation for workspace reading: `u.Infra`,
if the detector review confirms its methods have no state. This PRD has no question of
its own.

## References

- Code at revision `02503bb3`:
  [`_import_law/normalization.py`](../../src/flext_infra/_utilities/_import_law/normalization.py),
  [`api.py`](../../src/flext_infra/api.py),
  [`workspace/detector.py`](../../src/flext_infra/workspace/detector.py).
- Commits `d7f5598756` and `65c97e57d5` (`flext-qq72t`).
- Parent PRD: requirements P-01, P-03, P-04, P-06, P-07 and P-09.
