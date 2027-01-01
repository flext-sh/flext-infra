# Hierarchical reuse gates requirements

- **Status:** Draft
- **Owner:** flext-infra
- **Decision date:** 2026-12-24
- **Target phase:** MVP
- **Shared record:**
  [PRD set, measured state and reuse matrix](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/prd/platform/runtime-configuration.md);
  this PRD is the last of three
- **Related PRD:**
  [hierarchical reuse](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/prd/platform/hierarchical-reuse.md)
  owns the placement rule and the loading order; this PRD owns the gates
- **Governing ADRs:**
  [ADR-005 §6](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/005-config-settings-constants-templates-schemas-ssot.md#6-enforcement-is-declarative-data-over-a-rope-semantic-engine),
  [ADR-010 §3a](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/010-unified-project-standardization-via-codegen.md#3a-namespaced-runtime-directories-via-settings),
  [ADR-014](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/014-family-part-shape-rope-codemod-rules.md),
  [ADR-018](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/018-generator-declarations.md),
  [ADR-028](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/028-facade-boundary-orchestrators-declarative-enforcement.md)
  (Decisions 10 and 16); agents ADR-0044

<!-- TOC START -->

- [Problem](#problem)
- [Goals](#goals)
- [Non-goals](#non-goals)
- [Users and use cases](#users-and-use-cases)
- [User stories](#user-stories)
- [Requirements](#requirements)
- [Acceptance criteria](#acceptance-criteria)
- [Success metrics](#success-metrics)
- [User journey](#user-journey)
- [Scope boundary](#scope-boundary)
- [Assumptions and risks](#assumptions-and-risks)
- [Open questions](#open-questions)
- [Approval](#approval)

<!-- TOC END -->

## Problem

The facades and the `__init__` files are generated, but nothing refuses a consumer that
writes again what a library below already owns. A consumer can keep its own names for
the XDG variables, its own placeholder engine and its own home paths, and `make check`
accepts them.

## Goals

- A generated facade inherits the libraries below it through the native MRO (operator
  decision 2026-12-24).
- `make check` fails when a project duplicates what a library below owns, and says what
  to use instead.

## Non-goals

- The owner of directories and placeholders, required in the
  [flext-core PRD](https://github.com/flext-sh/flext-core/blob/0.12.0-dev/docs/prd/runtime-dirs-config-settings.md).
- Rewriting consumers beyond the Rope codemods that ADR-014 already has.

## Users and use cases

| User                                                | Need                                   | Use case                                            |
| --------------------------------------------------- | -------------------------------------- | --------------------------------------------------- |
| Maintainer of a `flext-*` library or a consumer     | To learn of a duplicate before a merge | Runs `make check` and reads the name to use instead |
| Author of a rule                                    | A new owned concept without new code   | Adds one row to the table in `config/`              |

## User stories

- As a maintainer, I want the error to name the replacement, so that I correct the code
  without searching for the owner.
- As a rule author, I want rules to be data, so that a new row needs no engine change.

## Requirements

| ID    | Priority | Requirement                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | Phase |
| ----- | -------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----- |
| R-001 | Must     | The generator writes each facade (`c`, `m`, `p`, `t`, `u` and the others) as an ordinary class that inherits its direct parts, imported by name through the lazy `__init__` of its package (operator decision 2026-12-24)                                                                                                                                                                                                                                                                                                                                       | MVP   |
| R-002 | Must     | Gate `upstream-ownership` reads a table in `config/` (owned concept, forbidden pattern, upstream symbol). Its first rows are listed below                                                                                                                                                                                                                                                                                                                                                                                                                       | MVP   |
| R-003 | Must     | The gate names the upstream replacement, such as `settings.state_dir`, `FlextConfig.PLACEHOLDERS` or `u.Cli.bind_home`                                                                                                                                                                                                                                                                                                                                                                                                                                          | MVP   |
| R-004 | Must     | The generator checks the bases: a consumer facade inherits the facade of every `flext-*` package it depends on in `pyproject.toml`, and shadows no attribute of an upstream namespace; the check uses `PythonModuleFacts.classes`                                                                                                                                                                                                                                                                                                                               | MVP   |
| R-005 | Must     | A facade uses no metaclass, proxy, `__getattr__` or table of members. Heavy code stays in a subfolder, which a method of the direct part imports when it runs                                                                                                                                                                                                                                                                                                                                                                                                   | MVP   |
| R-006 | Must     | Rule `unused-parent` refuses a base whose package gives no name that the consumer reads                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | MVP   |
| R-007 | Must     | A gate in a fresh process holds the package, each letter and each entry point below 200 modules of each FLEXT library, and finds a letter that loads a package below a family, loads a library its tier forbids, or is not the class of its facade module (ADR-028 Decision 16, R6); weight only warns until the facades fit; a forbidden library or another class is refused, except Pydantic in `u`, pytest in `u`, `s` or an entry point, and `d`, which warn until the codemod converts them; an excess is repaired by codemod, never by raising the budget | MVP   |
| R-008 | Must     | Rules are data, in YAML or TOML under `config/`, not branches in code                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | MVP   |
| R-009 | Must     | The gate takes less than 2 s on the largest consumer and reuses the existing parse, one per module                                                                                                                                                                                                                                                                                                                                                                                                                                                              | MVP   |
| R-010 | Must     | The only suppression is the authorized mechanism that already exists                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | MVP   |

First rows of the table of R-002. Each pattern is refused outside flext-core:

| Pattern                                                                                       | Where it is searched |
| --------------------------------------------------------------------------------------------- | -------------------- |
| Literal text `XDG_(DATA\|STATE\|CONFIG\|CACHE)_HOME` and `XDG_RUNTIME_DIR`                    | `src/`               |
| `Path.home()`                                                                                 | `src/`               |
| A regular expression that matches `\$\{…:-`                                                   | `src/`               |
| A subclass of `YamlConfigSettingsSource` or `FlextStrictYamlConfigSource`                     | `src/`               |

The rules live in `src/flext_infra/config/`, and the gate runs in `make check` beside
the generation of lazy exports. Ownership follows the order flext-core, flext-cli,
flext-infra, consumers. This is the inheritance the generator must produce, the same for
every letter:

```text
FlextConstants
 └ FlextCliConstants            (adds Cli)
    ├ FlextApiConstants         (adds Api)
    │  └ FlextAuthConstants     (adds Auth)
    └ FlextInfraConstants       (adds Infra)
AcmeConstants(FlextAuthConstants, FlextInfraConstants)   (adds Acme)
```

The gate starts as an error once flext-core ships the owners, with no list of tolerated
offenders. The first consumer removes its own in the same campaign.

## Acceptance criteria

| ID     | Requirement         | Pass condition                                                                                                                |
| ------ | ------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| AC-001 | R-002, R-003        | Before its migration, the gate reports in the first consumer every module that matches; the list is in the consumer's own PRD |
| AC-002 | R-002               | The gate reports zero in flext-core, flext-cli and flext-infra                                                                |
| AC-003 | R-004               | A facade without an upstream base fails `make check`, and the message names the base                                          |
| AC-004 | R-001, R-005, R-007 | Each generated facade opens in fewer than 200 modules of each FLEXT library                                                   |

R-006 has no criterion yet, and neither have R-008 to R-010.

## Success metrics

| Metric                                    | Numeric target | Measurement method                   | Review point             |
| ----------------------------------------- | -------------: | ------------------------------------ | ------------------------ |
| Duration of the gate on a consumer        |          < 2 s | duration of the gate in `make check` | the pull request         |
| Findings in the three FLEXT base packages |              0 | the gate                             | the pull request         |
| Modules of one FLEXT library in a facade  |          < 200 | `sys.modules` in a fresh process     | nested parts load on use |

## User journey

```mermaid
flowchart LR
    A[Maintainer runs make check] --> B{Declares again what a library owns?}
    B -- no --> C[Green]
    B -- yes --> D[Error with the name to use]
    D --> A
```

## Scope boundary

```mermaid
flowchart LR
    I[Generated facades, ownership, parents, budget] -. excluded .-> O[Owners in flext-core, rewriting consumers]
```

## Assumptions and risks

| Assumption or risk                                                                     | Validation or response                                                                                          |
| -------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| The facades of flext-core, flext-cli and flext-infra still load more than their budget | The fresh-import gate warns until they fit, then refuses again                                                  |
| Test fixtures may give false positives                                                 | The gate reads `src/` only                                                                                      |
| Four flext-infra modules match the first rows today, listed in the shared record       | Correct each one, or decide its case, before AC-002                                                             |
| A surface may need more than the shared budget                                         | `fresh_import_budget_exceptions` raises it for one library on one surface, with the dated words of the operator |

Measured on 2026-12-25: `flext_infra` holds 387 of its own modules after `u.Infra`, so
AC-004 does not pass. The pending work is item C of the
[handoff of 2026-12-25](https://github.com/datacosmos-br/ai-hub/blob/dev/docs/handoffs/2026-12-25-flext-speed-facades-handoff.md).

## Open questions

1. Is `Path.home()` legitimate in a consumer that means the live user, such as a check
   that an acceptance run is isolated? Proposed: use `settings.home`.

## Approval

| Stakeholder    | Decision | Date       |
| -------------- | -------- | ---------- |
| FLEXT operator | Pending  | 2026-12-24 |
