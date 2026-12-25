# PRD: codegen and gates that enforce hierarchical reuse

<!-- TOC START -->

- [Problem](#problem)
- [Goals](#goals)
- [Non-goals](#non-goals)
- [Users and use cases](#users-and-use-cases)
- [Requirements](#requirements)
- [Proposed design](#proposed-design)
- [Migration](#migration)
- [Acceptance criteria](#acceptance-criteria)
- [Assumptions and risks](#assumptions-and-risks)
- [Open questions](#open-questions)
- [PRD set](#prd-set)
- [References](#references)

<!-- TOC END -->

- **Status:** Draft
- **Owner:** flext-infra
- **Decision date:** 2026-12-24
- **Base:** `0.12.0-dev` at `db11171f60`
- **Governing ADRs (flext-sh/flext):** ADR-005 §6, ADR-010 §3a and Phase 3, ADR-014,
  ADR-018 (generated form), ADR-028 Decisions 10 and 16

## Problem

Facades and `__init__` files are generated, but nothing refuses a consumer that
re-implements a concept an upstream layer owns: a consumer application redeclares
`XDG_*` environment names, a placeholder engine, XDG fallbacks and `Path.home()` in `src/`. The per-member
lazy engine (ADR-018, 2026-12-23) also still needs facade wiring from this generator.

## Goals

1. Generated facades compose upstream layers by MRO and expose them lazily, per ADR-018.
2. `make check` fails when a project duplicates an upstream-owned surface.

## Non-goals

- Implementing the directory and placeholder owner (flext-core PRD).
- Rewriting consumer code automatically beyond the Rope codemods already in ADR-014.

## Users and use cases

Every fleet repository that runs `make check` (flext-*, consumer applications, the
governance catalog).

## Requirements

Functional:

- FR-1 The lazy-init generator wires each facade (`c`, `m`, `p`, `t`, `u`, …) to the
  per-member engine once flext-core integrates it; no pre-generated substitutes and no
  direct module imports (operator decision 2026-12-22).
- FR-2 New gate `upstream-ownership`: a declarative table in `config/` (owner concept,
  forbidden pattern, upstream symbol). Initial rows:
  `XDG_(DATA|STATE|CONFIG|CACHE)_HOME` and `XDG_RUNTIME_DIR` string literals outside
  flext-core; `Path.home()` in `src/` outside flext-core; regexes matching `\$\{…:-`
  outside flext-core; subclasses of `YamlConfigSettingsSource` or
  `FlextStrictYamlConfigSource` outside flext-core.
- FR-3 Gate output names the upstream replacement (`settings.state_dir`,
  `FlextConfig.PLACEHOLDERS`, `u.Cli.bind_home`, …).
- FR-4 The facade generator checks the MRO: a consumer facade inherits the facade of
  every flext-* package it depends on (from `pyproject` dependencies) and does not
  shadow an upstream namespace attribute; it uses `PythonModuleFacts.classes`.
- FR-5 Generated form per ADR-018: under `if not TYPE_CHECKING:` the letter class with
  metaclass `FlextLazyNamespaceMeta` and one `lazy_namespace(...)` call naming direct
  parts as (package root, exported name); under `else:` the same class with real bases.
  No member or linearization tables. Enabled only after the engine passes the ADR-018
  acceptance (`super()`, `__init__` and dunders on unloaded parts).
- FR-6 Rule `unused-parent`: refuse a facade base whose package contributes no name the
  consumer reads (measured: first letter use of flext-api loads 738 modules with
  flext-web, 696 without).
- FR-7 Fresh-process budget gate: package, each letter and each entry point below 100
  new modules (ADR-028 Decision 16 R6); repaired by codemod, never by raising the
  budget.

Non-functional:

- NFR-1 Rules are data (YAML/TOML in `config/`), not code branches.
- NFR-2 Gate runtime below 2 s on a consumer application, reusing the existing parse
  facts (one parse per module).
- NFR-3 No suppression mechanism other than the existing authorized one.

## Proposed design

Rules live in `src/flext_infra/config/` beside the existing codegen and conform config;
the gate runs in the `check` pipeline next to lazy-init. Ownership derives from the
layer order flext-core, flext-cli, flext-infra, consumers.

### MRO chain the generator must produce

```text
FlextConstants
 └ FlextCliConstants            (adds inner Cli)
    ├ FlextApiConstants         (adds Api)        └ FlextAuthConstants (adds Auth)
    └ FlextInfraConstants       (adds Infra)
ConsumerAConstants(FlextAuthConstants, FlextInfraConstants)  (adds ConsumerA)   ; c = ConsumerAConstants
```

The same shape applies to `t`, `p`, `m` and `u` (ADR-028 Decision 10: bases by class
name, own parts inside one nested namespace class, letter rebound as a plain alias).
Consumer-authored code is only the part classes; the facade is generated.

## Migration

The gate lands in fail mode once flext-core ships the owners; each consumer's adoption
work removes the offenders in the same campaign. No allowlist of legacy offenders.

## Acceptance criteria

- AC-1 On consumer A `origin/dev` the gate reports every module that re-derives an
  upstream-owned surface: its settings, constants, configuration and expansion-utility
  modules (the file list lives with the consumer).
- AC-2 On flext-core, flext-cli and flext-infra it reports zero.
- AC-3 A facade missing an upstream base fails `make check` naming the missing base.
- AC-4 Generated facades open in fewer than 100 modules (ADR-028) with the engine wired.

## Assumptions and risks

- Engine wiring is blocked until flext-core re-integrates `flextlazy_namespace`
  (approval withdrawn 2026-12-23).
- False positives on test fixtures: the gate is scoped to `src/`.

## Open questions

- Is `Path.home()` legitimate in consumer code that targets the live user explicitly
  (for example isolation checks in acceptance runs)? Proposed: use `settings.home`.

## PRD set

This PRD is one of three that organize the same capability by owning library, lowest
layer first. Implementation order follows the table; consumer adoption comes after and
is specified in each consumer's repository (first consumer: delete re-derivations, keep
declarations only).

| Order | Repository           | PRD                                        | Scope                                                                              |
| ----- | -------------------- | ------------------------------------------ | ---------------------------------------------------------------------------------- |
| 1     | flext-sh/flext-core  | `docs/prd/runtime-dirs-config-settings.md` | XDG directories, config layers, ingress `${…}` expansion, config/settings contract |
| 2     | flext-sh/flext-cli   | `docs/prd/deferred-binding.md`             | Deferred binding of verbatim values to a chosen home; portability check            |
| 3     | flext-sh/flext-infra | `docs/prd/hierarchy-enforcement.md`        | Generated MRO facades, lazy wiring, upstream-ownership and budget gates            |

The research evidence for the whole set is in `docs/prd/README.md` of each repository
carrying a PRD of the set.

## References

- `src/flext_infra/codegen/lazy_init.py`,
  `src/flext_infra/_models/_codegen/lazy_init.py`, `src/flext_infra/constants.py`.
- `docs/architecture/adr/README.md` (decision map).
- flext-sh/flext ADR-010, ADR-014, ADR-018, ADR-028; the governance decision that
  flext-infra generates consumer Makefile and Mise files.
- Evidence: `docs/prd/README.md` §5, §9, §12.
