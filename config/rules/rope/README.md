# Repository Rope Rules

See the [packaged Rope phase documentation](../../../src/flext_infra/config/rules/rope/README.md)
for shared phase contracts and repository overlay ownership.

[Packaged accessor migrations](../../../src/flext_infra/config/rules/rope/accessor-migrations.yaml)
extend the existing accessor phase with typed expression
rules. Each rule binds a removed accessor to its qualified declaring class, backing
field, origin package, and public normalizer. The phase proves those member identities
through the live Rope graph before replacing a complete read expression. Actual fields
and overrides owned by other classes, and ordinary payload strings, remain outside the
selected contract. An unknown receiver, overridden owned backing field, write use, or
captured normalizer facade rejects the transformation before publication. The public
normalizers preserve scope token parsing and optional path resolution without adding
serialized computed fields. Consumer propagation runs through `make mod`; repeated
passes produce no accessor changes.

The scoped contract annotation rules migrate model references to their existing
protocol owners through the native annotation-member planner. The data-field
rules retain each authenticated model as executable `schema_for_model` metadata
so validation, serialization, and JSON Schema keep their original owner. The
contract planner's constructors and metadata expressions are not type references
and remain concrete. Scope is declared per source module, not by analyzer exclusion.

## MRO membership admission

**Revision 2026-12-14.1 (supersedes 2026-12-13.2) — Marlon Costa
<marlon.costa@datacosmos.com.br>, Datacosmos.**

The packaged
[`rewire-mro-membership-to-issubclass` rule](../../../src/flext_infra/config/rules/ast-grep/rules/rewire-mro-membership-to-issubclass.yml)
retains its ID, scope and `error` diagnostic. It has no automatic fix. The former
`infra-tests-mro-membership-to-issubclass` Rope contract is removed, so the overlay
cannot provide the same unproved rewrite through a parallel engine. This is a
refusal of an unsound transformation; the finding still requires owner repair.

[ADR-014](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/architecture/adr/014-family-part-shape-rope-codemod-rules.md#1-semantic-facade-ownership)
requires proof of the builtin binding, nominal semantics and effect-free operands
before replacing `A in B.__mro__` with `issubclass(B, A)`. This syntax rule proves
none of those preconditions and therefore refuses every replacement, including
the nominal baseline. No selective semantic admission is implemented here.
[Virtual subclass registration](https://docs.python.org/3.13/library/abc.html#abc.ABCMeta.register)
does not change the MRO, and Python preserves
[left-to-right expression evaluation](https://docs.python.org/3.13/reference/expressions.html#evaluation-order).

The existing
[engine contract test](../../../tests/unit/codemod/test_engine_parity.py)
uses four consumer programs through the public selected `refactor mod` apply
route. Each case requires a nonzero verdict, one detection-only `error` without
a replacement, unchanged source bytes, and the following independent runtime
oracle before and after the attempt:

| Consumer case               | Result  | Observable operand reads | Unsafe rewrite risk                               |
| --------------------------- | ------- | ------------------------ | ------------------------------------------------- |
| Nominal inheritance         | `True`  | None                     | Syntax alone does not establish admission.        |
| Registered virtual subclass | `False` | None                     | `issubclass` recognizes registration.             |
| Operands with effects       | `True`  | `base`, then `derived`   | Reversing arguments reverses the reads.           |
| Shadowed `issubclass`       | `True`  | None                     | An inserted call resolves the consumer's binding. |

The original four valid and five invalid native rule fixtures remain. Native
snapshot regeneration records their diagnostic-only output; it must not invent
replacement bytes. The existing CI contract step explicitly selects the slow
consumer cases, the two remaining engine parities, the public Rope capture
migration and the exact enforcement catalog check when their owners change.

Explicit file selection does not bypass applicability. Under `CI=Y`, the
[collection hook](../../../tests/conftest.py) applies the
[configured fixture exclusions](../../../src/flext_infra/config/tooling.yaml).
The four MRO cases use `mod_workspace`, which that policy excludes; they need
a separate native receipt from a context where they are applicable. Report their
actual item outcomes separately from the engine-parity and capture cases.
A successful CI step or a path in its selection does not prove every case ran.

The capture proof preserves its original expected bytes, excluded consumer
and planning side-effect boundary after the duplicate native rule was retired.
It does not claim runtime equivalence of the CLI adapters. The reduced fix census
records the retired fix, without waiving or lowering diagnostic severity.
