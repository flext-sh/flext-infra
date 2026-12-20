# SonarCloud triage — flext-sh/flext-infra

<!-- Revision 2026-12-06.1; Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos. -->

<!-- TOC START -->

- [Pull request #2095 — reliability gate (2026-10-24)](#pull-request-2095-reliability-gate-2026-10-24)

<!-- TOC END -->

This is an evidence report, not a task tracker. The canonical tracker is bead
`flext-y9dqj` (P0 security lane under epic `flext-1engx`).

SonarCloud must classify the repository's native rule-test corpus as tests. The
repository's `Infra.codegen.sonarcloud.additional_test_directories` declares the extra
corpus to the SonarCloud projection. The template keeps the existing Python test scope
and includes the additional directories as tests. SonarCloud automatically
removes test-inclusion matches from the main-source scope; the source exclusions,
quality profile, quality gate and new-code baseline stay unchanged.

The ast-grep owner that declared the test directory (`sgconfig.yml`, rule tests and
snapshots) was removed by the ast-grep retirement; the finding below is historical
evidence for a file that no longer exists.

At revision `fc259eeea104c8bab8cc54382e3aa909dbf23549`, the SonarCloud component API
classified `test-secret-literal-bind-snapshot.yml` as `FIL`, while the native
fixture contract classifies it as test data. The rule API reports `yaml:S2068`
with scope `MAIN`. Its three findings on that snapshot describe the same
deliberately rejected synthetic credential snippet. The bind rule's snapshot
preserves the literal until the following reuse rule rewrites it; replacing that
input or editing its generated labels would remove the regression case.

Keep the authored fixtures and their snapshots intact. Regenerate the SonarCloud
projection and the configuration protocol through local `make check` after
`make setup`, then verify the new analysis classifies the corpus as tests. A scope
correction does not regenerate fixture snapshots.

Sources: [SonarCloud source/test scope][sonar-test-scope],
[rule metadata][yaml-credential-rule], and
[snapshot component classification][fixture-classification].

[sonar-test-scope]: https://docs.sonarsource.com/sonarqube-cloud/managing-your-projects/project-analysis/setting-analysis-scope/excluding-files-based-on-patterns
[yaml-credential-rule]: https://sonarcloud.io/api/rules/show?key=yaml%3AS2068&organization=flext-sh
[fixture-classification]: https://sonarcloud.io/api/components/show?component=flext-sh_flext-infra%3Asrc%2Fflext_infra%2Fconfig%2Frules%2Fast-grep%2Ftests%2F__snapshots__%2Ftest-secret-literal-bind-snapshot.yml&branch=0.12.0-dev

## Pull request #2095 — reliability gate (2026-10-24)

The reliability rating on new code was E, from five findings returned by
`api/issues/search?componentKeys=flext-sh_flext-infra&pullRequest=2095&impactSoftwareQualities=RELIABILITY`.

| Rule                | Location                                                       | Disposition                         | Evidence                                                                                                                        |
| ------------------- | -------------------------------------------------------------- | ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `pythonbugs:S2583`  | `src/flext_infra/gates/base_gate.py` (`self._runner or u.Cli`) | Fixed in `ef86e7952c`               | The runner is now a required port whose typed default is `u.Cli`, so the always-true fallback branch is gone.                   |
| `python:S8510` (x2) | `src/flext_infra/codemod/semantic_apply.py:353`                | Fixed in `ef86e7952c`               | The for-else family-suffix loop now uses its own `position`/`part` names instead of shadowing `index`/`word`.                   |
| `python:S930`       | `src/flext_infra/_utilities/rope_class_move.py:137`            | False positive, operator-authorized | `directory` iterates over `target.parents`, where `target` is a `Path`. `Path.with_suffix(".py")` is a valid one-argument call. |
| `python:S8495`      | `src/flext_infra/_utilities/lazy_init_render.py:219`           | False positive, operator-authorized | `_lazy_init_import` returns a variable-length sequence of output lines, typed `Sequence[str]`, not a fixed-length record.       |

Authorization: operator answer of 2026-10-24, recorded in tracker memory
`operator-ruling-2026-10-24-security-cooldown-and-fp`.

Marking the two false positives in SonarCloud needs `SONAR_TOKEN` through the ai-hub
credential projection (ai-hub ADR-0040). That token is not present in the projected
environment yet; the gap is tracked on `flext-y9dqj`.
