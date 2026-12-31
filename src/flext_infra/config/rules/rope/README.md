# rope phase parameters (ADR-017)

Parameters and violation models for the rope phases of `make mod` (import-alignment,
accessor-renames, dataclass-modelizer, pydantic-presets, compat-alias, private-import,
future-annotations, class-nesting, deferred-models, contract-drift). Layer order stays
in `config/tooling.yaml` (`lazy-init.import-layer-order`).

`contracts.yaml` declares `ban-manual-typing-alias-outside-typings` with phase
`declaration-relocation` and operation `relocate-typing-declaration`. It detects
module-level `type`, `TypeAlias`, `TypeVar`, `ParamSpec`, `TypeVarTuple` and `NewType`
declarations outside the typings owners (`typings.py`, `_typings.py`, `typings/**`,
`_typings/**`) through native Rope bindings. Each declaration moves into family `t` (the
declaring domain module when it exists, otherwise the existing family `base.py`), keeps
its required imports (`TYPE_CHECKING` for own-package reverse imports), and rewrites
every consumer to `t.<Name>` with the native occurrence and type-region owners. When the
workspace exposes the same public name through the `t` MRO, the most upstream owner is
canonical: equal contracts are reused and descendant duplicates removed; a different
contract aborts with a finding naming both files. `make mod
RULES=ban-manual-typing-alias-outside-typings` selects this rule alone.

`flatten-family-namespace-wrapper.yaml` declares the single-wrapper family rule. The
existing class-nesting phase consumes its typed operation and collision policy; it does
not create another mod loop or publication path. Planning uses a closed, read-only Rope
snapshot so proposed imports and inherited consumers share identities. Real entity
classes remain nested. A wrapper used as a value, an unresolved member, unresolved owner
inheritance, or a second prefix collision fails the complete plan. Receipts report the
exact wrapper and source-edit counts. Publication remains owned by the semantic
transaction, and generated facades remain owned by `make check`.

Class-nesting derives one owner per module and nests every other top-level class inside
it, including `typing.Protocol`, `typing_extensions.Protocol` and Pydantic model
declarations (`BaseModel`, `RootModel`, `BaseSettings`, FLEXT `m.*` presets) proven by
native identity. A sole model in a `_models` domain, including a nested `_models/<domain>/`
package, is wrapped by its same-named namespace without renaming the entity. In the test
tier, non-collected helper modules derive their `Tests<Unit>` owner by the same policy.
Classes bound to the owner by inheritance stay at module level because Python evaluates
the owner's bases before its body exists.

The same class-nesting phase promotes shared behavior from private test fixtures to the
unique declared utilities facade of its tier. Rope resolves the original class and its
external consumers before planning a move; classes with pytest cases and unused helpers
keep their owners. The planner preserves declaration names, rejects ambiguous facades or
occupied destinations, and stages only content changes in the governed source inventory.
Existing nesting and publication complete the cutover; `make check` updates the package
exports. When an existing export needs regeneration, run `make check` before
`make mod` so the move observes the current public binding.

Quoted annotations are resolved before relocation loses the original binding, including
aliases imported through generated reexports. Rope elects the destination import; the
nesting step keeps `get_type_hints` bound to the moved class. Consumers used only in
type positions participate in the same plan. Ordinary literals, `Literal` values,
`Annotated` metadata, and unrelated homonyms retain their values.

`contracts.yaml` here holds universal rules only. A governed repository declares
rules about its own symbols in `config/rules/rope/contracts.yaml` under its root;
the catalogue composes packaged rules first, then that overlay, and a duplicate
rule id fails loud. A packaged rule naming one project's identity would fail every
consumer that cannot import it, so project rules never live here.

Framework-foundation migrations use this existing packaged catalog when their
provider is a declared dependency of Infra itself, as with the existing
`flext_core.FlextModels.Field` constraints. The generic collection-wrapper cutover
is shared foundation policy: elect its provider once, authenticate declarations
through native bindings and consume the same rule in workspace and independent
projects. Do not copy it into each consumer or discover sibling checkouts. A
historical declaration revision is explicit provenance for analysis, never a
replacement runtime or permission to publish an external provider.

The contract-normalization phase consumes its `phase` rows in `contracts.yaml`
through the canonical semantic-phase enum; constant-consumers consumes its own
rows through the same typed catalog and native planner. Unknown phases fail
configuration validation. Python matches and replacements use native Rope
`SimilarFinder`, identity-constrained `Restructure` patterns and ChangeSets.
An empty `goal` delegates statement deletion to native Rope; it is not replaced
with a compatibility statement.
The native model-envelope operation admits only constructor arguments diagnosed by
the existing Pyrefly gate on the complete staged candidate. Source-derived model
and protocol bindings authenticate the diagnostic's concrete/protocol pair; native
Rope authenticates the constructor. The replacement creates the new boundary with
`model_validate` and the original value references. Valid constructors and unrelated
diagnostics retain their original behavior.
The phase shares the existing semantic fixed point and publication transaction;
it has no independent repair loop or CST, AST or regular-expression parser.

Constant consumers reuse declarations already exposed by the package's public
`c` facade. Complete function returns can use a uniquely assigned string or
nonnegative decimal integer constant with the same native scalar type. Enum
members are excluded from that rewrite because returning an enum changes the
observable type. String spelling is taken from Rope's native literal regions,
including raw, Unicode, escaped and triple-quoted forms; formatted strings do
not establish a static value.

Singleton `Literal` field annotations can reuse an existing public `StrEnum`
member with the same value. This rewrite preserves defaults, aliases,
discriminator metadata and the field's accepted JSON values. Function
annotations and multi-value `Literal` declarations are outside this operation.
Static builtin `frozenset` declarations over string sets or a single decimal
integer can replace the complete right operand of `in` and `not in`. Rope must
match the set display or the native frozen constructor with the same members
in declaration order. Subsets and computed members stay untouched.
Construction and return expressions
retain their original object identity. Shadowed constructors, mutable values,
reassigned declarations, conflicting constant owners and competing `c` bindings
cannot authorize a rewrite. These operations do not create new constants or
enum declarations.

Pydantic field rewrites require ancestry established from the native Rope
object graph. Same-spelled factories and declarations outside those model
scopes retain their behavior. The six builtin empty-factory rules require a
read-only collection origin from the configured `readonly_origins`. Rope follows
PEP 695 aliases at their declaring scope; a name's spelling never determines
mutability. Only raw mutable builtin factories (`list`, `set`, `dict`) on those
contracts require repair. Mutable contracts and correct native immutable
`tuple`/`frozenset` factories retain their identity. Typed constructors and
authored callbacks are not builtin empty factories.
The replacement uses the existing typed
`u.empty(contract_factory=lambda: TypeForm(<full annotation>))` overload.
The canonical helper resolves the actual complete contract on first value,
caches its native adapter and seed, and returns validated fresh values even when
the field's `validate_default` policy is false. The normalizer does not clone an
adapter, wrap a raw constructor to hide its identity, or change field flags.
Full-contract validation may correctly reject a formerly unvalidated invalid
default; a test's preferred field error location does not redefine that contract.
Destination imports use Rope's import manager and reject competing lexical
bindings before publication. Configured defaults and factories remain policy
data; projects do not carry copied detectors or symbol mapping tables.

Native restructuring carries imports once: a sequence introduces declarations;
a binding-keyed mapping also reuses existing compatible facade imports. The same
operation contract serves configured rules, symbol migrations and path cutovers.

Facade surface materialization reads the exact scoped module, requires its single
declared facade class, and inserts every configured base expression whose native
identity is absent from that class's MRO. The rule's `bindings` pair each base
expression with the surface identity it must reach; a satisfied class is a fixed
point, and an unbound expression fails before publication.

Runtime equivalence, read-only planning and a second-pass no-op share one
`u.Tests` proof consumed through the real Rope fixture; scenario data retains
distinct validation, factory and binding failures.

A wildcard argument may declare several native identity constraints. The
shared Rope wildcard delegates each alternative to the SDK's exact identity
matcher during the same resource pass. Canonical `Field` publications are
declared once and reused by the field rules; an unrelated same-spelled callable
does not become a Pydantic factory.

When a replacement repeats or reorders annotation evaluation, the rule declares that
effect. The existing Rope word finder supplies call coordinates for the matched
region; authored calls prevent automatic duplication or reordering of their effects.
This proof is separate from collection mutability and destination import
availability. An enclosing class still under construction prevents eager runtime
reuse. `deferred_contract` instead requires native binding proof in the factory's
actual closure, following aliases at their original owner. Quoted type positions,
unproven closure bindings, and authored evaluation effects fail with a declaring-
source repair diagnostic; no string unquoting or namespace recovery is attempted.
The existing native payload classifier preserves `Literal` values and `Annotated`
metadata as data. Canonical `Field` metadata construction remains metadata, not
permission to repeat arbitrary callbacks. An unproven collection origin is not
applicable to automatic normalization and does not suppress a native finding.

Binding stability is not validation-effect safety. The canonical empty factory
validates the full contract before the owning field may validate its default
again. Native `Annotated` metadata is therefore checked separately throughout
the alias-owner walk. Opaque metadata, validator callbacks, and custom schema
hooks require an explicit declaring-source repair; the normalizer does not
attempt to prove arbitrary Python callbacks pure or idempotent.
Declarative constraints are identified from the native SDK's
`FieldInfo.metadata_lookup` owner through Rope, not copied class-name lists or
metadata execution. Inline native `Field` and registered constraint constructors
require declarative arguments. Named constructed constraints additionally require
the SDK's native frozen-dataclass declaration. Mutable metadata aliases and
unregistered grouped metadata remain unsupported rather than being silently
approved. Literal payloads and inert metadata literals retain their meaning;
full metadata and field default-validation flags are never removed or changed
to bypass this proof.

Moving a sole `Field` metadata item out of `Annotated` retains the callable,
field position and arguments. A factory that receives previously validated field
data must keep that signature and its evaluation order; it is not an empty
collection factory. Additional constraints, aliases, validators and serializers
are not discarded to make a pattern match.

Python and JSON validation are separate Pydantic contracts. The former automatic
`fix-json-loads-paired-validate` rewrite is retired. The remaining boundary finding
requires proof of accepted and rejected inputs, validator modes and context, custom
decoder behavior, and parse failures before changing the call. Strict date and
tuple fields alone can distinguish `model_validate` from `model_validate_json`;
the presence of a same-spelled method cannot establish equivalence.

Declaration context uses the captured occurrence and the admission pass's shared
Rope snapshot. Equal short names in different class namespaces are resolved
independently. Model recognition follows BaseModel ancestry, including inherited
fields; settings and behavioral classes remain outside payload relocation.
Native validators, serializers and computed fields preserve their identities.
Generic ancestry contributes its declaration owner only when its subscription
binding is the native Pydantic or Protocol contract; custom subscription behavior
does not establish equivalent ancestry. Protocol admission requires an explicit
direct Protocol base, preserving concrete implementations of existing protocols.
Both `typing.Protocol` and `typing_extensions.Protocol` are resolved through their
native bindings, including aliased and specialized bases. Recognized declaration
decorators must be the decorator expression's actual callable: a native serializer
nested inside an unknown wrapper, or a locally shadowed decorator name, does not
admit relocation.

Typing unification resolves names in concrete-syntax type positions through lexical
bindings. `Any`, `typing.Any`, and `object` do not establish JSON or attribute-probe
contracts; they remain visible to enforcement until their consumer defines the precise
type. Datetime and filesystem paths are not converted to JSON aliases. Imported facade
rewrites preserve ordinary strings, documentation, `Literal` values, and `Annotated`
metadata values, including quoted annotations and aliased typing imports. A referenced
callable may acquire its proven facade path without changing the metadata it produces.
Destination imports keep their declaration scope, and a competing or unproven facade
binding rejects the complete rewrite before publication. Structural type roots are
shared with family relocation, including quoted generic bases. Deferred strings inside
typing factory/cast calls that cannot be migrated by that selected path reject the
complete import rewrite; they never survive as orphaned references after their binding
is removed. Imports from another branch or a `TYPE_CHECKING` suite do not establish
runtime availability: each migrated declaration retains its original execution condition
unless a preceding import in the same suite proves availability.

Introducing a local facade import also requires that it cannot capture existing reads of
an ancestral binding, including reads in closures. Otherwise the source transaction is
rejected. Typing unification explicitly requires runtime availability, including for
`get_type_hints`, PEP 695 aliases, and Pydantic fields. Deferred, conditional, or late
imports do not prove it. A new import of the source file's owning package is also
rejected without an existing runtime binding, preserving package initialization order.
Consumers that explicitly require only type-checking bindings retain that behavior.

## Compatibility-alias cutover

`compat-alias.yaml` declares the protected facade letters and runtime names and the
identifier shape admitted for an alias name. Detection resolves every governed source
through Rope's own module model (`PyName`, `RopeScope`, and the AST already parsed by
Rope in `module.get_ast()`); it does not call `ast.parse`, `libcst`, or `sed`.
Rewriting uses Rope's native `InlineVariable` (`inline_variable_changes`) plus native
import cleanup and `ChangeContents` over one captured source view, with all governed
files as resources.

The detector reads every governed tier, not only `src`: modules, classes and nested
classes, plain and annotated assignments, dotted reference targets, and alias chains.
Outside `src`, a binding is selected only when native occurrence search or reflection
proves it observable, so ordinary local module values are not treated as compatibility
aliases. It refuses reflection on the alias owner, ambiguous bindings, dynamic/unproven
occurrences, and same-name bindings of different objects in an MRO. A name the module
itself publishes in `__all__` is that module's declared facade alias and is never
retired, as documented in `docs/guides/execution-context.md`. Canonical re-exports
under the declaration's own name remain untouched. Pydantic model fields and Enum
members are never aliases. PEP 695 `type` declarations are canonical type owners of
the `t` family (`flext-law`), not compatibility aliases.

## Patterns that never match

Measured on 2026-12-25 over real members. The first two return zero without an error, so
a wrong row looks like a clean tree. Until the catalog refuses them, prove each new
pattern against a known site before you trust its zero.

| Pattern or argument                               | Observed                                                     | Write instead                                                                 |
| ------------------------------------------------- | ------------------------------------------------------------ | ----------------------------------------------------------------------------- |
| `${a}.${b}`                                       | Zero matches, also when the argument lists the names         | `${a}.member`, or `${a}` alone with `name=` of the member                     |
| `${library}.mark` with `name=pytest`              | Zero matches: a module has no name identity                  | `${marker}` with `name=pytest.mark`; it reads every expression, so it is slow |
| `${fixture}.method(...)` with `instance=`         | Finds a parameter only when it is annotated                  | Keep Ruff `unannotated-parameter` active over the same files                  |
| `assert` with captures of other names             | The plan stops: the lowering reads `predicate` and `message` | `assert ${predicate}` and `assert ${predicate}, ${message}`                   |
| `assert` with a comment or statement on its line  | The plan stops, and the other modules are not repaired       | Nothing yet: [plan, task 3][test-law-plan]                                    |
| An empty `goal` over the only statement of a body | The plan stops with a syntax error                           | Nothing yet: [plan, task 6][test-law-plan]                                    |

## Rope operations that lose code here

Measured on 2026-12-25 with the locked fork, over packages with lazy exports. Rope reads
the static `TYPE_CHECKING` imports, but not the text of `_LAZY_IMPORTS`.

| Operation                     | Observed                                                                    | Do instead                                                        |
| ----------------------------- | --------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| `expand_star_imports`         | Deletes the star import of a lazy package; the names it gave are then lost  | Refuse the site, or build the names from the published map        |
| `Rename`, `MoveModule`        | Rewire the consumers and leave the old text in `_LAZY_IMPORTS`              | Let `make check` regenerate the initializer in the same change    |

Ask every question of a run to one open project: the first pass parses it and the next
ones reuse it. The evidence and the cost are in the [import-law PRD][import-law-prd].

[import-law-prd]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/prd/infra/import-law-codemod.md
[test-law-plan]: https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/plans/2026-12-25-test-law-codemod.md
