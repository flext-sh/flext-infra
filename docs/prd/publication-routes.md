# Root publication routes: flext-infra requirements

- **Status:** Accepted
- **Owner:** FLEXT operator
- **Decision date:** 2026-12-25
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
  [ADR-036](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/README.md)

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
- [References](#references)

<!-- TOC END -->

## Problem

`flext-infra` is what enforces the hierarchy: it generates each package's root, elects
the route of each import and rewrites the consumers. Three defects motivated this PRD.

1. **The failure did not say what to do.** A read without a route listed only its
   location. The reader did not learn which package must publish the name, nor in which
   form.
2. **Workspace reading had no root route.** Its methods were class methods of a service
   of the `workspace` subpackage, so a consumer could only enter below the root.
3. **A public subpackage was a route for anybody.** A reader of another project could
   enter through the nearest package that publishes the name, so a root could stay
   incomplete without anybody noticing.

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

| User                     | Need                                                         |
| ------------------------ | ------------------------------------------------------------ |
| `flext-*` library author | Learn from the failure what to publish at the root           |
| Consumer author          | Have the imports rewritten by `make mod`, without hand edits |
| `flext-infra` maintainer | An own facade that passes the rule it enforces               |

## Requirements

### Functional

| ID   | Priority | Requirement                                                                                                                                                                        | Source          |
| ---- | -------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------- |
| I-01 | Must     | When the root publishes the same object, the codemod rewrites the consumer import to the root, also when it comes from a public subpackage                                         | Parent PRD P-03 |
| I-02 | Must     | The missing-route failure names, per location, the owning package, the name and the possible publication forms (facade operation, class at the root, port)                         | Parent PRD P-04 |
| I-03 | Must     | Only the project that owns a package may enter it below its root, through the nearest public package that publishes the same object; for any other reader that package is no route | Parent PRD P-01 |
| I-04 | Must     | Reading the workspace specification and the resolution context is published at the root as part of `u.Infra`                                                                       | Parent PRD P-07 |
| I-05 | Must     | `flext-infra`'s `api.py` neither reaches a class through a module object nor imports a private module                                                                              | Parent PRD P-06 |

### Non-functional

| ID    | Priority | Requirement                                                                                         |
| ----- | -------- | --------------------------------------------------------------------------------------------------- |
| IN-01 | Must     | Route election is computed once per run (already true: `cache(partial(...))` in `normalization.py`) |
| IN-02 | Must     | No text, rule or test of the package names a consumer (parent PRD P-09)                             |

## Architecture

```mermaid
flowchart LR
    src[workspace sources] --> gen[generator: lazy root of each package]
    src --> elect[election of the published route]
    gen --> elect
    elect -- root publishes the object --> rewrite[codemod rewrites the import]
    elect -- root facade composes the class and keeps what is read --> facade[codemod reads it through the facade]
    elect -- only a subpackage, reader in the same project --> near[nearest public package]
    elect -- no route --> report[failure with owner, name and forms]
    rewrite --> gate[make gen and make check]
    facade --> gate
    near --> gate
```

- `_import_law_published_route` in `normalization.py` elects the route once per run. The
  forms that a failure names are `c.Infra.PUBLICATION_FORMS`.
- A root facade stands for a class it composes only where the read reaches the same
  declaration through it. A subclass is another object, so a read of the class itself
  (a call, a base, an annotation, a value) never moves to the facade, and a class method
  moves only when the facade overrides nothing. Otherwise the reader keeps the class
  through the nearest public package, or the read is a missing route.
- `FlextInfraUtilitiesWorkspaceTopology` reads the workspace from files and Git facts and
  is composed into `u.Infra`. `FlextInfraWorkspaceDetector` keeps only the service that
  `flext-infra workspace detect` runs.
- The value that a consumer needs is a field of its own configuration, never a constant
  of `flext-infra` (IN-02).

## Migration and rollout

Each consumer receives the change through `make upg`; its `make mod` applies the
rewrites. A failure that names a missing publication is repaired in the owning package,
never in the reader.

## Acceptance criteria

| ID    | Requirement | Observable condition                                                                                                                                                         |
| ----- | ----------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| AC-01 | I-01        | In a fixture, `from pkg.sub import X` becomes `from pkg import X` on `make mod` when the root publishes `X`                                                                  |
| AC-02 | I-02        | In a fixture without a route, the `make gen` failure names the owning package, the name and the three forms                                                                  |
| AC-03 | I-04, I-05  | `flext-infra`'s `make check` passes, `u.Infra.load_workspace_spec` serves every reader, and `api.py` contains neither `workspace.` nor `check.` as class access              |
| AC-04 | IN-01       | One `make gen` run elects each route once (count in the phase report)                                                                                                        |
| AC-05 | IN-02       | A search for consumer names in `src`, `config` and `docs/guides` finds nothing; `config/tooling.yaml` changes only with operator authorization and release notes are history |

## Risks

| Risk                                                               | Response                                                                                          |
| ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------- |
| Changing the failure message breaks tests that read the whole text | The tests assert owner, name and form, not the text                                               |
| A root stays incomplete and a consumer is refused                  | The failure names the owner and the form; the owner publishes it and the consumer runs `make upg` |
| Consumers pin different `flext-infra` revisions                    | Fixes arrive through `make upg`; the parent PRD orders the phases                                 |

## References

- Code: [`_import_law/normalization.py`](https://github.com/flext-sh/flext-infra/blob/0.12.0-dev/src/flext_infra/_utilities/_import_law/normalization.py),
  [`_utilities/workspace_topology.py`](https://github.com/flext-sh/flext-infra/blob/0.12.0-dev/src/flext_infra/_utilities/workspace_topology.py),
  [`workspace/detector.py`](https://github.com/flext-sh/flext-infra/blob/0.12.0-dev/src/flext_infra/workspace/detector.py).
- Operator decision of 2026-12-25 on both questions of the parent PRD (`flext-4rjo3.1`).
- Commits `d7f5598756` and `65c97e57d5` (`flext-qq72t`).
- Parent PRD: requirements P-01, P-03, P-04, P-06, P-07 and P-09.
