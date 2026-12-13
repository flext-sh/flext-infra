# Runtime assertions and source introspection

Tests exercise the real public owner and observe its returned value, failure, or
externally visible effect. Source spelling, private state, fabricated responses,
and cosmetic module structure do not prove that behavior.

`ban-test-source-introspection-assertion` selects calls to `inspect.getsource`
inside assertions, including generator expressions and `tm.that`. The existing
`resolved-symbol` context validates the captured function against the standard
library owner through Rope. Import aliases retain that identity; an unrelated or
shadowed function does not acquire it from its spelling.

The rule deliberately has no fixer. A replacement needs the scenario's public
behavior and preserves its failures. Assertions on generated files remain valid
when those bytes are the product's observable output, rather than the
implementation of the owner being tested.

The ast-grep fixtures prove candidate selection. Semantic integration cases must
also exercise the native codemod context with module and function aliases,
shadowed names, and an unchanged generated-artifact assertion. Source text stored
in an intermediate variable needs binding and dataflow proof before extending
this rule; an arbitrary `read_text` call is not evidence of a violation.

## Declarative test contracts

Revision 2026-12-13.1 · Marlon Costa · <marlon.costa@datacosmos.com.br>.

New-project tests are generated from `templates/project/base/tests/test_api.py.j2`.
Each declared input/output row has a stable pytest identity. The generated test
imports the public `tests` namespace, creates its own settings clone, observes the
returned response and verifies that the original settings remain unchanged.
Subsequent conformance preserves the authored test instead of replacing its cases.

The native pytest policy in `config/tooling.yaml` rejects empty parameter tables
at collection. A missing scenario population is a configuration failure, not a
successful run or an expected skip. The parameter table owns its cases; the
implementation under test never generates its own expected result.

`ban-test-own-private-import` covers both `from package._owner import Name` and
`import package._owner`, including aliases and comma-separated imports. Public
imports and composition inside the tests namespace retain their existing contract.
The rule reports the violation without deleting or mechanically rewriting a test.
Its behavior must be preserved when moving the assertion to a public interface.

The generated native `coverage.run` policy enables branch measurement. Coverage
runs in the existing coverage operation, separate from incremental Testmon. The
consumer proof leaves one branch unvisited and checks the resulting XML, then
executes Testmon against the same configuration. Percentages remain measurements
of that run and source population; they do not certify missing business cases.
