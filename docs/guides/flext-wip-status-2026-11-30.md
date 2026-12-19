# Documentation

<!-- TOC START -->

- [FLEXT WIP status and continuation handoff](#flext-wip-status-and-continuation-handoff)
    - [Document control](#document-control)
- [3047 remains a separate open two-file wrapper removal; its two changed](#3047-remains-a-separate-open-two-file-wrapper-removal-its-two-changed)
- [2949 projections/two-pass/store acceptance, hook publication and the](#2949-projectionstwo-passstore-acceptance-hook-publication-and-the)
- [769 is merged at 0641b4903353c5f22770945928743ec1e628d389](#769-is-merged-at-0641b4903353c5f22770945928743ec1e628d389)
- [773 is closed without its own PR merge, but the fresh ancestry comparison](#773-is-closed-without-its-own-pr-merge-but-the-fresh-ancestry-comparison)
    - [1. Operator mandate and execution boundary](#1-operator-mandate-and-execution-boundary)
    - [769 at 58ce3f1b98ba6fc3ecb78fcd744ab92e1d09c10c](#769-at-58ce3f1b98ba6fc3ecb78fcd744ab92e1d09c10c)
    - [772 at a9789a53b9c8c0cebee1a8c711bac6bbb522f8bc, and](#772-at-a9789a53b9c8c0cebee1a8c711bac6bbb522f8bc-and)
    - [772 and #773 are ready with auto-merge enabled; #769 has no auto-merge](#772-and-773-are-ready-with-auto-merge-enabled-769-has-no-auto-merge)
    - [773 was created at 2026-11-30T12:31:18Z, branch wip/flext-5dbxq.1](#773-was-created-at-2026-11-30t123118z-branch-wipflext-5dbxq1)

<!-- TOC END -->

<!--
Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
-->

## FLEXT WIP status and continuation handoff

### Document control

- Version: **1.14**.
- Date: **2026-12-07**, America/Sao_Paulo.
- Author: **Marlon Costa <marlon.costa@datacosmos.com.br>**, Datacosmos.
- Delivery status: **IN PROGRESS**.
- Repository: `flext-sh/flext-infra`.
- Integrated bounded source delivery: [PR #3034][v16-profile-pr],
  merge `c33f9b697c11899cb213fa6ae5e6e24b59994fce`.
- Current bounded continuation: [PR #3041][v18-adoption-pr], branch
  `fix/rope-tip-adoption-20261206`, against `0.12.0-dev`.
- Documentary #3042, collection repair #3043, assertion-binding #3046 and
  lazy-message #3048 are integrated at
  `54ddc5cdb36a9e1d7edfb4b9e7af8cd1a25be337`.
  Preserve the original facade acceptance and every concurrent contribution.
  Documentary #2950, continuation #2960 and historical #2948/#2949 are merged.
- Publication scope: refresh the requested handoff with exact current receipts;
  preserve earlier revision-bound records and their unresolved acceptances.

<!-- checkpoint-v1.14:start -->

**Current execution checkpoint — revision 1.14, 2026-12-07.**

The operator authorized public SonarCloud API reads for this continuation.
GitHub remains the source and CI execution route. No browser, local project
runtime or authenticated Sonar mutation was used.

**Qualified consumer retained.** [The terminal receipt][v114-receipt]
qualifies HEAD `92f62b9f2adfff1fa41b09c20c4614bb7ca49fb7`:
[CI 47806776845 / job 146586623950][v114-consumer] passed on attempt 1
with **2,627 tests in 132.12 s**, zero captured runtime warnings and no
test near its deadline. The executed tree was
`85b7af55803fba543b03830d35c91679b71ff699`, identical to that HEAD.
Rope remained `29730e558b185e4db44216ba43f0270547906e8b` / dc.11.
CI, PR Sonar, Semgrep, Cubic and the latest release-plan passed.
All five review threads were resolved. The 2,627-nodeid population,
ordinary 2.0 s limit and original snapshot assertions were preserved.
FULL and the two slow consolidator cases did not execute.
This supersedes the earlier pending documentary CI statement for 1.13.

**Core access boundary.** The Core integration still resolves to
`55f5a2e23a6b07463cc0330485afa2ee188232ea`.
Its official [Sonar check146108620299][v113-core-sonar] still reports
Reliability E on new code, required A. The configured project key and
the check both identify `flext-sh_flext-core`.
The [public organization census][v114-public-projects] returned 31 projects
and did not expose Core. Issue queries for default, main and 0.12.0-dev
returned zero; component, branch and analysis retrieval did not expose
the project. This is an access limit, not proof of a green project,
a private project, deletion or a wrong key. GitHub supplies no rule,
line, annotation or analysis ID. An authorized finding export must
provide the issue ID, rule, component, line, message and analysis,
branch or revision binding before a causal Core repair is possible.
No credential is requested or recorded.

**Integrated Infra findings.** The [public security query][v114-issues]
still returns four open vulnerabilities on 0.12.0-dev, consistent with
[Security C in the quality gate][v114-gate]:

- Three `yaml:S2068` findings, `AaHDJM8o__TgKab75PGM`,
  `AaHDJM8o__TgKab75PGN` and `AaHDJM8o__TgKab75PGO`, concern
  lines 4, 10 and 30 of the deliberate secret-literal snapshot.
  [Draft #3027][v18-rule-test-classification] owns their source/test
  classification repair. Its authored source is preserved. Native
  `.sonarcloud.properties` and `_protocols/codegen_render.py`
  projections and the composed runtime receipt remain pending.
- `AaFW-IYcx7x0cPygmn5y`, rule `pythonsecurity:S8707`, points
  from `profile_child.py:181` to `clock.py:467`.

**The specific S8707 trace is infeasible in the current source.**
The [launcher][v114-child] obtains `output` from its CLI argument,
then calls `publish_profile(profile, output)` without
`previous_output`. The [clock][v114-clock] defaults that argument
to `None`; it calls `_preserve_previous` only when the argument
is not `None`. That launcher path therefore cannot execute the
reported `os.link` sink. Signal registration also omits the argument.
Its `None` value is stored and forwarded unchanged by the checkpoint.
The startup and atexit paths do not supply it either.

The preservation branch remains required by `profile_operation`,
which derives the previous destination from the selected output and a
UUID. The application CLI prepares the capture through the existing
[report admission owner][v114-admission] before filesystem effects.
The [public destination tests][v114-admission-tests] preserve refusal,
unchanged prior artifacts, valid captures and nested ownership.
Two independent source reviews agree on the infeasible reported trace.
This is strong evidence for false-positive triage of that trace, not
proof that every profiler path is risk-free. The separate
`lstat` / link / identity-check race has no new reproduced exploit.
No source restriction, rule suppression, issue acceptance or Sonar
status transition was applied. The security gate remains open.

**Mise remains a separate producer defect.**
The [native #3045 producer on 2026-12-07][v114-mise-producer]
repeated the same Python warning three times: remote 3.13.17 below
locked 3.13.18. Its candidate `135a6e43` was preserved without adoption.
[Mise v2026.12.5][v114-mise-release] was released during this continuation,
but its `python.rs` remains blob
`18a8a67280af6ec705f0bd7ebd5a49089ec9adfc`, unchanged from
2026.12.1 and 2026.12.4. It still deduplicates builds before the age
filter; upgrading only this version does not supply the causal fix.
The existing maintenance route transports only Makefile,
pyproject.toml, uv.lock and mise.lock. No downgrade, cooldown reduction,
warning suppression or manual generated output was used.

This revision changes only the authored handoff. Its CI must be bound
to its own resulting HEAD in #3041; the 92f62b9f result is not transferred
to a changed commit. Core evidence access, native projection production,
Sonar triage and the Mise supplier repair remain concrete next units.
The original causal cProfile and installed/published runtime acceptances
remain open. Overall delivery remains **IN PROGRESS**.

[v114-receipt]: https://github.com/flext-sh/flext-infra/pull/3041#issuecomment-7480442732
[v114-consumer]: https://github.com/flext-sh/flext-infra/actions/runs/47806776845/job/146586623950
[v114-public-projects]: https://sonarcloud.io/api/components/search?organization=flext-sh&qualifiers=TRK&ps=100
[v114-issues]: https://sonarcloud.io/api/issues/search?componentKeys=flext-sh_flext-infra&branch=0.12.0-dev&resolved=false&types=VULNERABILITY&ps=100
[v114-gate]: https://sonarcloud.io/api/qualitygates/project_status?projectKey=flext-sh_flext-infra&branch=0.12.0-dev
[v114-child]: https://github.com/flext-sh/flext-infra/blob/92f62b9f2adfff1fa41b09c20c4614bb7ca49fb7/src/flext_infra/_pytest/profile_child.py
[v114-clock]: https://github.com/flext-sh/flext-infra/blob/92f62b9f2adfff1fa41b09c20c4614bb7ca49fb7/src/flext_infra/_pytest/clock.py
[v114-admission]: https://github.com/flext-sh/flext-infra/blob/92f62b9f2adfff1fa41b09c20c4614bb7ca49fb7/src/flext_infra/validate/cprofile_report.py
[v114-admission-tests]: https://github.com/flext-sh/flext-infra/blob/92f62b9f2adfff1fa41b09c20c4614bb7ca49fb7/tests/unit/validate/test_profile_destination_admission.py
[v114-mise-producer]: https://github.com/flext-sh/flext-infra/actions/runs/47802093769/job/146570476680
[v114-mise-release]: https://github.com/jdx/mise/releases/tag/v2026.12.5

<!-- checkpoint-v1.14:end -->

<!-- checkpoint-v1.13:start -->

**Current execution checkpoint — revision 1.13, 2026-12-07.**

The native Rope adoption and the newly integrated #3047 cleanup now have
one qualified consumer composition in [#3041][v18-adoption-pr].
[CI 47803335700 / job 146574759370][v113-consumer] completed successfully
on attempt 1 for HEAD
`b528a0e906ad6d684fa8d94748788f4afea16c44`:
**2,627 passed in 139.44 s**, with **zero captured runtime warnings**.
Setup, lint and Pyrefly passed. No test was reported near its deadline.

The executed preview
`70173255e65256a1ab2abe84d09bb5554a0959c5` has parents
[integration d7cf085c, candidate b528a0e9] and tree
`27cefe0ba156bbb3c30b6e0d55700139ab65ed71`, identical to the reviewed
candidate. The log authenticates Rope
`29730e558b185e4db44216ba43f0270547906e8b` / dc.11 at line474,
CLI bef2da1c at390, Core 55f5a2e2 at391 and Tests 93c78fd2 at393.

All six original snapshot cases passed, including the second public
planning call and the idempotence and physical-file assertions.
The original init and provider-removal cases passed at log1762/2208.
The ordinary budget remains **2.0 s**, `func_only=True`.
Full terminal nodeids, including spaces inside parameters, match c05:
**2,627 unique cases in both runs; zero removed and zero added**.
FULL was skipped. The two changed consolidator cases remain `slow`
and were not executed. This receipt does not claim their execution
or an isolated performance improvement.

PR Sonar check146576579048 passed with zero new issues.
Semgrep check146574735407 and the latest release-plan146575196156 passed.
The earlier release-plan cancellations remain distinct historical receipts.
Cubic completed the merge check without running semantic review; the
two independent material reviews of the candidate remain recorded separately.

**Retirement already completed.** The temporary facade spans and `-raP`
were removed in [1e37d935][v15-retirement], an ancestor of this candidate.
The three source owners remain uninstrumented. The canonical
`tooling.yaml` report policy and its generated Makefile both use `-ra`.
The existing ordinary deadlines, duration reports and native cProfile
capture remain functional owners and are preserved. The older instruction
to retire those spans is fulfilled; it must not trigger another code
removal. Historical text stating that the temporary spans remain is
superseded by this source-verified checkpoint. Retirement alone does not
supply a causal cProfile baseline or prove a performance gain.

**Current publication gates.** Integrated Infra
`d7cf085c594f00769d3eb011f4e1c3f8037e7364` has its own
[Sonar failure146573258562][v113-infra-sonar]: Security C, required A.
Core `55f5a2e23a6b07463cc0330485afa2ee188232ea` still has
[Sonar failure146108620299][v113-core-sonar]: Reliability E, required A.
Its GitHub output supplies no finding ID, rule, file or line.
The [Mise producer warning and causal source diagnosis][v112-mise-cause]
remain open. These gates are not cleared by the consumer's green CI.

CLI #519 was subsequently integrated as
`eaffbeda8b98f00fb714d1d78424051aa5a32d46`; this consumer still
installs bef2da1c and does not claim that later correction.
The original causal cProfile acceptance and integrated or published
runtime acceptance remain open. No tracker state is inferred.

This revision changes only the authored handoff. Source, tests, native
outputs and lock identities remain identical to b528a0e9. Its own CI is
pending. Its result and the next action will be recorded on #3041 against
the actual documentary head. First re-read that receipt and current refs.
Do not redo completed diagnostic retirement or reopen #3047.
Continue from a concrete unresolved gate, preserving the ordinary CI
scope selected for this slice.
Overall delivery remains **IN PROGRESS**.

[v113-consumer]: https://github.com/flext-sh/flext-infra/actions/runs/47803335700/job/146574759370
[v113-infra-sonar]: https://github.com/flext-sh/flext-infra/runs/146573258562
[v113-core-sonar]: https://github.com/flext-sh/flext-core/runs/146108620299

<!-- checkpoint-v1.13:end -->

<!-- checkpoint-v1.12:start -->

**Current execution checkpoint — revision 1.12, 2026-12-07.**

The active unit remains [Infra #3041][v18-adoption-pr]. This continuation
composes the existing [#3047][v111-wrapper-pr] consumer cleanup with the
natively adopted Rope tip. The integration branch advanced from
`54ddc5cdb36a9e1d7edfb4b9e7af8cd1a25be337` to
`d7cf085c594f00769d3eb011f4e1c3f8037e7364` while this composition
was reviewed: #3047 is now merged. The adoption lane incorporates that
ordinary merge and its history. The Rope adoption remains WIP; no
integration or release qualification is claimed for the combined lane.

**Qualified starting point.** HEAD
`c05be71f134cde693774e30488f0642d49acc0ec`, tree
`b9ede811d080991e6a5d44671367fdf4686dad5f`, passed
[CI47672005682/job146153050219][v112-c05-ci]:
**2,627 passed in 127.87 s**, zero captured runtime warnings, with the ordinary
2.0 s call limit. The eight directory-discovery cases retain their real
per-case Git inputs through the typed fixture owner. The recorded
installation is Rope 29730e55 / dc.11, CLI bef2da1c, Core 55f5a2e2 and
Tests 93c78fd2. No result from that SHA is transferred to the new composition.

**Supplier revalidation.** The fork's `dc-use` still resolves to
`29730e558b185e4db44216ba43f0270547906e8b`. Its existing
[post-merge CI][v111-rope-ci] qualified the native Make path,
53 installed-wheel contracts, and Linux/macOS/Windows. No later integrated
supplier was found. The latest published release remains dc.9; these
receipts do not establish a dc.11 release or isolated performance gain.

**Exact composition and preservation.** #3047's original source commit
`fdcefd6fb109eb8c59f7ed56ffbee110fabac042` is one commit over
`a262c3216adc73e319a6b603eecf0e5e9ea8620d`. Its later head
`b085cae3c05c35df3f4706cfd8471277cd0ba424` merged integration 54ddc5cd,
and integration d7cf085c preserves that head. Its two authored paths
are unchanged between that merge base and c05be71f. The composed history
therefore preserves its existing blobs without rewriting them:

| Path                                       | Adopted blob                               |
| ------------------------------------------ | ------------------------------------------ |
| `tests/_utilities/codegen.py`              | `ec38b3f6385305fc8ed2dbc0137b6e5689d0f511` |
| `tests/unit/codegen/consolidator_tests.py` | `600c186c3cbb2b93637fd7dda5fad97e9aeba7e3` |

The redundant forwarding helper is removed and its two consumers retain
the same public constructor, explicit arguments and single `execute()`
call. Every existing test, assertion, fixture and marker is preserved.
All other c05be71f leaves remain unchanged except this authored checkpoint.
The native source pin, projections, locks and producer commits remain intact.

**Required next receipt.** Run the existing standard CI on the composed
head and verify installation identities and the original six snapshot
cases. Preserve the second public planning call, its empty-plan
idempotence assertion and physical-file checks. The historical #3047
[RED][v112-wrapper-red] used Rope1745c16c; the same unchanged snapshot
already passed with later dependency sets. A new green is consumer
qualification, not a causal timing experiment.

The two changed consolidator cases retain their module-level `slow`
marker. Standard CI does not execute them, and this slice adds no optional
full-suite gate or claim about their execution. Their behavioral equivalence
was independently reviewed in the existing patch. The composed CI receipt
is **pending** and will be recorded on #3041 with its exact head and checkout.

**Remaining gates.** Core 55f5a2e2 still reports Sonar Reliability E,
with no finding identity in its GitHub output. The last reviewed integrated
Sonar receipt at Infra 54ddc5cd reports Security C; d7cf085c requires its
own result. The producer's Mise warning and upstream
selection diagnosis remain [open][v112-mise-cause]; no warning is
suppressed, no cooldown changed and no maintenance output envelope widened.
The original cProfile baseline, required broader acceptances and integrated
or published runtime remain open. No parent gitlink or release changes.
Beads, OpenViking, native coordination, code-review-graph and inaccessible
unpublished work remain **unverified**.

[v112-c05-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47672005682/job/146153050219
[v112-wrapper-red]: https://github.com/flext-sh/flext-infra/actions/runs/47663622416/job/146126530435
[v112-mise-cause]: https://github.com/flext-sh/flext-infra/pull/3041#issuecomment-7460422793

<!-- checkpoint-v1.12:end -->

<!-- checkpoint-v1.11:start -->

**Current execution checkpoint — revision 1.11, 2026-12-06.**

[Infra #3041][v18-adoption-pr] remains **IN PROGRESS**. The previous
composed HEAD `3643abd7266cc03875113373af58f15f4d0d39b6` now has its own
qualified consumer receipt. The next bounded unit adopts integrated
Rope `29730e558b185e4db44216ba43f0270547906e8b` through the existing
native lifecycle. Its version remains **1.15.2+dc.11**; the installed
source SHA, not the version alone, distinguishes this producer.

**Qualified preceding consumer.**
[CI47668850479/job146142994858][v111-preceding-consumer], attempt 1,
executed preview `139eecf963fd140c3d5e5264fb47600ad5b55f7f`, parents
[54ddc5cd, 3643abd7], with the exact reviewed tree
`70dbb742c3d4a76e21a7aa37601a3c18f06ad935`.
It installed CLI2046d6c1/Core55f5a2e2/Tests93c78fd2/Rope9f799f0f.
Setup/check passed. **2,627 tests passed in 107.47 s**, with runtime
warnings0 and no case reported near its limit. The original init and
provider-removal consumers passed at log1761/2222; lazy-message, binding,
public composition and Rope service passed at2372/2375/2626/4665.
The full terminal-nodeid comparison found 2,627 unique cases, no loss
from eb528's 2,626, and only the lazy-message case added.
All 56 distinct collection-repair cases remain. FULL was skipped.

That HEAD preserved the original native CLI commit54ee53c8 and integrated
tip54ddc5cd as its ordered parents. Its preview ran the same tree.
The ordinary timeout remained **2.0 s**, signal, func_only=True
(log579–581). The log does not print individual durations for every case.
[Receipt2.1][v111-preceding-receipt] retains the artifact digest, resolved
threads, COMMENTED reviews and the cancelled earlier release-plan.
Cubic skipped semantic review of that merge; two material reviews are
recorded separately.

**New Rope producer, already integrated.**
[Rope #94][v111-rope94] preserves initializer bindings during named package
lookup and adds three public real-file cases. Its native RED identified
the unrelated broken star import. [Rope #95][v111-rope95] removes seven
lines that eagerly copied assignment context already resolved by the
inference owner. Public source-index requests, explicit contexts,
rebinding and native dependent errors remain. No cache, fallback,
test-limit change or suppression was added by this adoption.

The exact integrated [run47667757264/job146139542009][v111-rope-ci]
executed setup/check/docs/build/test at29730e55:
**3,533 passed, 56 skipped, 269 subtests in58.13s**, plus **53 installed
wheel contracts in0.35s** outside the checkout. The wheel SHA256 is
`06e87cdb79db9145df5760d9695d6c7eef8ca54772baf9ca79410b2e031fa232`.
Linux/macOS/Windows also passed. Their editable-installation
BuildBackendWarning remains recorded; no all-CI zero-warning claim is
made. The latest observed GitHub release is still dc.9. This build and
external installation do not prove a dc.11 distribution publication.

**Native Infra adoption.**
The reviewed authorial pin is
`2dd5f2568c1052727e33b837b842d95b0efdb950`, parent3643abd7,
tree`fc52266f578c4c63831988a1625a0f01c779a304`.
It changes only codegen.yaml:337. Two independent material reviews
verified every leaf before its publication.
Command [`/infra-maintain 2dd5f2568c1052727e33b837b842d95b0efdb950`][v111-request]
used the existing four-output workflow at integrated54ddc5cd.
The [producer146146766750][v111-producer] checked out2dd5f256 itself,
generated makefile/pyproject, ran `make upg`, setup and check.
The [preparer146147325494][v111-preparer] created the immutable original
candidate **`ebb40d94f7bfc156d9bd962c228c423a203412ce`**, parent2dd5f256,
tree`935b3b3cd4d63bbe7ae638a774fc294d5fdb9c05`, without moving a ref.
This documentary continuation preserves that original commit in its ancestry.

Its complete native delta contains only two paths: pyproject.toml has
two Rope SHA substitutions; uv.lock has the four Rope SHA occurrences
and CLI2046d6c1 becomes **`bef2da1cfb9ddcbe5eb81f789558fec2a379ccdc`**.
The lock still has **160 unique packages**. Versions, dependency edges,
registry artifacts, Core55f5a2e2 and Tests93c78fd2 remain identical.
Makefile, mise.lock and all other source/test leaves are unchanged.
No generated output was written manually.

The additionally resolved CLI tip contains [#517][v111-cli517] over2046:
it preserves the native XLSX load cause through snapshot and parity,
using the existing public Result combinators and real workbook tests.
Its exact [post-merge CI47667671344/job146139271151][v111-cli-ci] passed
**1,465 tests, 70 deselected in37.38s**. Both new regressions passed,
along with the prior defined-name cause regression. The second existing
stage selected0/174deselected; it is not a second test population.
Its runtime uses workspace Core20296849/Infra86d1dd78, not the consumer
lock's Core55f5a2e2. Sonar passed; its output lists32newissues, not zero.
The preexisting process-termination case passed at1.83/2.00s.

The producer installed CLIbef2da1c at log617/759 and Rope29730e55 at701/762,
synchronized uv.lock at763 and reported lint0/Pyrefly0 at803/808.
It also emitted **Mise WARN at557**: remotely selected Python3.13.17
is older than locked3.13.18; it retained3.13.18.
This warning **blocks publication** under AGENTS.md:179–181 and410–414,
even though the workflow returned success. The earlier same warning is
preserved. No downgrade, warning classifier, suppression or bypass is used.

Artifact **15996322903** contains the four admitted outputs,97,254bytes,
SHA256`777362f5a24881be1e50c1e6314da34ff03858514ecdb0501becf2fde5194121`.
GitHub logs, artifact metadata and the original Git candidate were
correlated. No inspection of downloaded ZIP bytes is claimed.

| item                             | command                                                                 | directory                                           | exit                 | decisive output                                         | receipt/SHA                                                     | file:line                                                                                 |
| -------------------------------- | ----------------------------------------------------------------------- | --------------------------------------------------- | -------------------- | ------------------------------------------------------- | --------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| Preceding public consumer        | `make setup`; `make check`; `make tests`                                | /home/runner/work/flext-infra/flext-infra           | 0                    | 2627passed/107.47s; runtime warnings0; 2s call gate     | [47668850479/job146142994858][v111-preceding-consumer],3643abd7 | log:392–395,476,579–581,5849,5858                                                         |
| Integrated Rope producer         | `make setup`; `make check`; `make docs`; `make build`; `make test`      | /home/runner/work/rope/rope and external wheel venv | 0                    | 3533passed/56skipped/269subtests;53installed contracts  | [47667757264/job146139542009][v111-rope-ci],29730e55            | log:995,1079,1142,8817                                                                    |
| Native generation and resolution | `make setup`; native generation; `make upg`; `make setup`; `make check` | /home/runner/work/flext-infra/flext-infra           | 0; warning gate open | Rope2973 and CLIbef2 installed;160packages;Mise warning | [47670033482/job146146766750][v111-producer],target2dd5f256     | log:203,524,547,557,617,701,759–765,803,808                                               |
| Immutable native candidate       | Existing preparer                                                       | flext-sh/flext-infra                                | 0                    | original ebb40d94,parent2dd5; no ref advance            | [job146147325494][v111-preparer]                                | log:61–62                                                                                 |
| Final consumer                   | `make setup`; `make check`; `make tests`                                | final candidate checkout                            | pending              | prove Rope2973/CLIbef2 and actual unchanged population  | final HEAD CI required                                          | tests/unit/codegen/main_tests.py; test_facade_provider_removal.py; test_family_flatten.py |

**Causal qualification and next unproven criterion.**
The second public semantic-plan call in [#3047][v111-wrapper-pr] failed
historically under2s with Rope1745/CLI02162526/Corec191941b.
The same unchanged six-parameter test already passed at3643 with
Rope9f/CLI2046/Core55f (log2586–2608). Therefore a future green with2973
is not an isolated RED-to-GREEN performance experiment.
Preserve the second call, empty-plan assertion, physical-file checks
and all six cases. The next acceptance is the final consumer's own
installation, origin and behavior with the newly generated native lock.

## 3047 remains a separate open two-file wrapper removal; its two changed

slow cases require their own receipt. No concurrent PR is recreated.

Core55f5a2e2 ReliabilityE, integrated Infra54ddc5cd SecurityC and the
Mise warning remain red publication gates. The unchanged temporary
diagnostics do not replace the required cProfile baseline or establish
causality through cross-thread cumulative rankings. Preserve the
permanent execution-context correction and existing `-ra` selection.
Build of the Infra candidate, FULL/check-full/harness where required,

## 2949 projections/two-pass/store acceptance, hook publication and the

integrated/published runtime remain open. No maintenance envelope was
expanded. No parent gitlink or release was changed; no branch or worktree
was removed.
Beads, OpenViking, native coordination, code-review-graph and inaccessible
unpublished work remain **unverified**.

<!-- checkpoint-v1.11:end -->

The revision1.10 record below retains its original pending statements
as historical evidence. The receipt above qualifies3643 specifically;
it does not transfer that result to the new documentary HEAD.

<!-- checkpoint-v1.10:start -->

**Current execution checkpoint — revision 1.10, 2026-12-06.**

The active unit remains [Infra #3041][v18-adoption-pr], **IN PROGRESS**.
The reconciled HEAD `eb52819df68e041d550741058117c3f8d9f112b3`
has its own qualified consumer receipt. The subsequent admitted
maintenance produced native commit
`54ee53c8642cacba1c991ad5bedca8e2bd5d2d2d`, with that exact parent and
tree `0eb0d1319063ba40b5691d1619f62dd1a2c7af4c`.
This checkpoint accompanies that original native commit in the ancestry;
the final documentary HEAD needs its own consumer CI.

The integration advanced again to
`54ddc5cdb36a9e1d7edfb4b9e7af8cd1a25be337`, which integrates
[#3048][v110-lazy-message-pr] over bf99f474. Its four source/fixture/test
paths are disjoint from the native outputs and the checkpoint. Preserve
those exact blobs through a normal merge with parents [native54ee53c8,
54ddc5cd], keeping the original producer commit in the ancestry.
The added public physical-file case checks lazy formatted assertion
messages. The expected final ordinary population becomes **2,627**;
this is not an executed result. The new integration's own
[CI47668127050/job146140708628][v110-integration-ci] later completed:
2,625 passed in 101.98 s, runtime warnings0, including both assertion
cases under the unchanged 2 s call limit. That checkout retains its old
lock and omits the two restored consumers; it does not qualify this union.

**Qualified reconciliation before the dependency update.**
[CI47666496984/job146135550173][v110-reconciled-ci] checked out preview
`47d3c417a6770e8aaaa9415145051563cf912a58`, parents [bf99f474, eb52819d],
tree `162698190ba3e61c29e595a4e84ea7873848ce4d`.
Setup/check succeeded; **2,626 tests passed in 134.46 s**, with
**zero runtime warnings**. Init passed at log1761, provider removal at2223,
the public composed facade at2634 and assertion binding at2382.
The 2 s call budget remained unchanged; FULL was skipped.
A complete terminal-nodeid comparison preserved all 56 distinct #3043
cases, removed exactly 51 repeated executions and added the one #3046 case.
The older 2,676 count is retained as the actual earlier execution count.

**Native adoption of the corrected CLI.** Command
[`/infra-maintain eb52819df68e041d550741058117c3f8d9f112b3`][v110-request]
ran through the existing four-output contract.
[Run47667146208][v110-maintenance] is an issue_comment run of the
integrated bf99f474 workflow, attempt 1. Its producer
[job146137637916][v110-producer] checked out eb52819d itself.
It executed setup, native makefile/pyproject generation, `make upg`,
setup and check. Both projections reported zero written files.
The [preparer job146138111443][v110-preparer] created native54ee53c8
without advancing the PR ref.

The complete native delta is **one line in uv.lock:398**:
CLI715c6960 becomes
`2046d6c1dec7d18b022ef20af8f36900f33631c5`, still version **0.12.1**.
The 160 packages, every dependency edge and all registry artifacts remain
identical. Makefile, pyproject.toml, mise.lock, catalogue, tests and all
other source/document leaves are unchanged by that native commit.
The new lock blob is `0b8318a43031764787c3ad71f4f471d07a176c0d`.
No lock was edited by hand.

CLI2046 contains the integrated cause repair #514 and concurrent #516.
Its only delta after 7a2902e0 is the public environment scope used by one
existing YAML test; the production correction is preserved.
The producer really installed CLI2046 (log613,755), Core55f5a2e2,
Tests93c78fd2 and Rope9f799f0f/**1.15.2+dc.11**.
The new setup synchronized the lock, and lint/Pyrefly reported zero errors.
This installation/check proof is separate from the new consumer test proof.

The producer emitted a **Mise WARN** at log557: the remotely discovered
Python3.13.17 was older than locked3.13.18, so it retained3.13.18.
The unchanged mise.lock and successful lifecycle do not erase that warning;
no zero-warning claim applies to the maintenance run.
Artifact **15995317095** contains the four admitted outputs, 97,250 bytes,
SHA256
`fd9c64eefa23e0dc76ecf65244abfefb18c226b364b003849fb960e8ebda228d`.
The artifact identity and preparer output were correlated through GitHub.
No claim is made that this session opened the ZIP bytes.

| item                       | command                                                                 | directory                                 | exit    | decisive output                                                              | receipt/SHA                                                   | file:line                                                         |
| -------------------------- | ----------------------------------------------------------------------- | ----------------------------------------- | ------- | ---------------------------------------------------------------------------- | ------------------------------------------------------------- | ----------------------------------------------------------------- |
| Reconciled consumer        | `make setup`; `make check`; `make tests`                                | /home/runner/work/flext-infra/flext-infra | 0       | 2626 passed/134.46s; warnings0; original consumers and #3046 passed          | [47666496984/job146135550173][v110-reconciled-ci], eb52819d   | log:1761,2223,2382,2634,5849,5859                                 |
| Native dependency adoption | `make setup`; native generation; `make upg`; `make setup`; `make check` | same Infra directory                      | 0       | CLI2046 installed; one native lock line; 160 packages; Mise warning retained | [47667146208/job146137637916][v110-producer], target eb52819d | uv.lock:398; log:525,547,557,581,613,755,796,801                  |
| Native candidate           | Existing four-output preparer                                           | flext-sh/flext-infra                      | 0       | original native54ee53c8, parenteb52819d; no ref advance                      | [job146138111443][v110-preparer]                              | log:62                                                            |
| New consumer acceptance    | `make setup`; `make check`; `make tests`                                | final candidate checkout                  | pending | verify actual CLI2046/Rope9f origins and 2627 distinct cases under 2 s       | final HEAD CI required                                        | tests/unit/codegen/main_tests.py; test_facade_provider_removal.py |

**Next unproven criterion.** Qualify the final HEAD with the native lock,
including the original public consumers and the concurrent binding and
lazy-message cases.
Do not transfer the eb52819d green or the CLI repository's regression
receipt to that new Infra checkout. The public defined-name regression is
proved in the CLI's own runtime; the Infra suite must prove its actual
consumer behavior with the installed child.

Core55f5a2e2 Reliability E and the current integrated Infra54ddc5cd
Security C remain independent red gates. The latter's exact
[Sonar check146141884353][v110-integration-sonar] failed despite its
successful native CI. The final candidate has no inherited qualification. The
original cProfile baseline, COMPLETE/FULL/harness where
required, #2949 projection/convergence/store acceptance, hook publication,
build and integrated/published runtime remain open. No new maintenance
route, test selection waiver, parent gitlink update or cleanup is claimed.
Beads, OpenViking, native coordination, code-review-graph and unpublished
local work remain **unverified**.

<!-- checkpoint-v1.10:end -->

The following revision 1.9 and both revision 1.8 records remain
SHA-bound history. Their earlier installed CLI715c identities do not
describe the newly produced native lock above.

<!-- checkpoint-v1.9:start -->

**Current execution checkpoint — revision 1.9, 2026-12-06.**

The current bounded continuation is [Infra #3041][v18-adoption-pr].
Delivery remains **IN PROGRESS**. The reviewed branch HEAD before this
reconciliation is `e861beffbc6a570bbacd7ee4c70fb07ce0c39f36`.
The integration tip advanced through 3bb68f09 to
`bf99f474d64afdc7a36c1c5e2996e04a8b39b933`.
A normal merge must retain both parents, qualify the resulting SHA and
preserve every concurrent leaf. The next PR receipt must name that exact
HEAD and its executed preview; earlier receipts do not validate it.

**Concurrent work and documentary conflict.** The integration advance
contains [#3043][v19-collection-pr], [#3042][v19-profile-document-pr]
and [#3046][v19-binding-pr]. The first two change six test/support files
and this document. The last adds six disjoint source/document/fixture/test
paths, including the integrated execution-context revision. There is no
overlapping catalogue, projection or lock change. The only content conflict is between
two independently written revision 1.8 checkpoints. Both records and all
their source links are preserved below; their assertions remain tied to
their original SHAs. The adoption record has a distinct comment marker to
avoid a duplicate checkpoint identifier. This reconciliation creates no
new authority or tracker.

The #3043 change moves workflow rendering to the existing public fixture
owner and prevents imported test classes from being collected repeatedly.
Keep its six file blobs exactly as integrated. The recorded removal of
51 duplicate executions does not remove distinct test definitions or
weaken their assertions. With the two original facade/init consumers
restored by #3041, the expected ordinary population after this merge is
2,626: the prior 2,676 executions, minus 51 duplicates, plus the new public
binding-scope case from #3046. This is an expected count, not an execution
receipt; the actual new run must prove the selected population, both
original nodeids and the concurrent assertion-binding consumer.

**Proven original consumers at the previous branch HEAD.**
[CI 47662153919/job146121901247][v19-original-consumers] succeeded for
e861beff. It checked out preview
`eac52e298ebacc5414bfe92da006135b1da6260e`, whose parents are
c33f9b69 and e861beff; its tree is
`36293d1ae2e17b2598c6cf547f3207f8f5f976e8`.
Setup installed Rope **1.15.2+dc.11** from
`9f799f0f7be5c4ae9827ea22ce179d6737e22ffa`, CLI715c6960,
Core55f5a2e2 and Tests93c78fd2. Check passed. The ordinary suite reported
**2,676 passed in 96.38 s**, with **zero runtime warnings**.
`test_init_command` passed at log1752, and
`test_removed_provider_leaves_the_regenerated_facade` passed at log2354.
The unchanged call timeout was **2.0 s**, signal, func_only=True.
No test was reported near either limit. Individual durations for these
two consumers were not printed; no timing headroom is inferred.
FULL was skipped.

The catalogue and native pyproject/uv/mise blobs from the admitted producer
remain unchanged in this merge. Makefile also remains identical.
No generated output is resolved by hand, and this ancestry reconciliation
does not introduce a dependency update requiring a second upgrade.
The next candidate still needs its native setup/check/tests receipts.
Build and the eventual integrated/public runtime remain separate open
criteria.

**Additional causal CLI correction.** [CLI #514][v19-defined-name-pr]
was integrated concurrently by normal merge
`7a2902e05ce6d4e484822975b523044dd817ff43`, with parents
5d6beb18 and `54d35f584b0ac4570f4cac99cfc215572166da75`.
The loader Result previously became a synthetic ValueError and then lost
its native cause in the defined-name consumer. The corrected owner uses
the existing `from_failure(...).map_error(...)` contract before unwrapping.
The original public prefix, exception identity, traceback and metadata
remain under the existing Core contract. The real-workbook regression is
unchanged between its native RED and GREEN.

[RED 47663839039/job146127227306][v19-defined-name-red] failed with
`Expected KeyError, got NoneType` after the prefix assertion; its first
stage reported 1 failed, 40 passed and 70 deselected in 5.32 s.
[GREEN 47664997908/job146130839127][v19-defined-name-green] executed preview
`aaf5917c0a08edd515fa0a1c72f685b957aeac6a`, tree
`8c43b7c9d4ae42da22f9acb09cf95237ef9e3b98`.
Its first stage reported **1,463 passed, 70 deselected in 40.12 s**,
including #507/#511/#513 and the new public regression.
The second existing stage selected zero tests: 174 deselected in 0.76 s.
It is not another executed population. The limit remains 2 s;
a preexisting process-termination case passed in 1.84 s, 92% of that limit.

The CLI CI used parent6d4dc1e4, Core20296849, Infra86d1dd78 and
Tests93c78fd2 from the workspace, not its standalone lock pin.
CI/Sonar/Cubic/Semgrep are green for that PR HEAD. Its only finding is
resolved and the exact tree received two material reviews.
[Post-merge CI 47665808468/job146133369882][v19-defined-name-integrated]
checked out 7a2902e0 itself, with the same reviewed tree and workspace
suppliers. Setup/check passed; the first stage reported **1,463 passed,
70 deselected in 40.11 s**. The regression passed at log1293. The second
stage selected zero tests: 174 deselected in 0.77 s. The native 2 s limit
remained, and the existing process case again passed in 1.84 s.
Integrated CI and Sonar checks are green. Build, downstream adoption and
package publication remain unverified. These receipts do not clear the
separate Core gate. The Infra candidate still installs CLI715c6960,
so it does not contain #514.

**Independent red gates remain open.** Core55f5a2e2 still reports
Reliability E against required A (check146108620299).
The Core20296849 used by CLI has the same red criterion
(check146103909438). The authorized GitHub feedback supplies no issue,
rule or source line for those checks. The actual diagnostic was requested;
no finding is guessed and no quality rule is waived.

The current Infra integration bf99f474 has a separate red
[Sonar check146133230770][v19-infra-sonar]: Security C against required A.
The integrated #3042 checkpoint below records four finding identities at
c33f9b69, including three deliberate rule-test fixtures and the profile
publication `os.link` path. Their source classification work in #3027,
its pending native projections and the separate path finding must be
preserved. This session read that report through GitHub; it did not
re-query the linked external Sonar APIs. The newer check alone does not
prove unchanged individual findings or causal attribution.
A green PR check does not clear either integrated red gate.

| item                             | command                                                 | directory                                       | exit                       | decisive output                                                                                  | receipt/SHA                                                          | file:line                                     |
| -------------------------------- | ------------------------------------------------------- | ----------------------------------------------- | -------------------------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------- | --------------------------------------------- |
| Original consumers restored      | `make setup`; `make check`; `make tests`                | /home/runner/work/flext-infra/flext-infra       | 0                          | 2676 passed/96.38s; both original consumers passed; runtime warnings 0; 2s call budget           | [47662153919/job146121901247][v19-original-consumers], e861beff      | log:575–577,1752,2354,5942,5950               |
| Defined-name cause               | `make setup`; `make check`; `make tests`                | /home/runner/work/flext-cli/flext-cli/flext-cli | 0                          | 1463 passed/70 deselected/40.12s; native KeyError identity preserved                             | [47664997908/job146130839127][v19-defined-name-green], 54d35f58      | tests/test_xlsx_render.py:94; log:1293,2726   |
| Integrated defined-name consumer | `make setup`; `make check`; `make tests`                | same CLI directory                              | 0                          | 1463 passed/70 deselected/40.11s; second stage selected zero; 2s call budget                     | [47665808468/job146133369882][v19-defined-name-integrated], 7a2902e0 | log:517,1246–1248,1293,2726,2751,2758         |
| Concurrent preservation          | GitHub complete-tree comparison; normal merge candidate | flext-sh/flext-infra                            | publication and CI pending | 3362 leaves; all #3043/#3046 leaves retained; only authored checkpoint needs conflict resolution | parents e861beff / bf99f474                                          | docs/guides/flext-wip-status-2026-11-30.md:51 |
| Integrated quality               | Read exact commit check-runs                            | flext-sh/flext-infra                            | failure                    | Security C, required A; native CI is a separate receipt                                          | bf99f474; check146133230770                                          | check output.summary                          |

**Next unproven criteria.** Qualify the reconciled candidate with its
actual population and original public consumers, resolve the responsible
Core/Infra quality findings, then qualify children before any separate
parent gitlink update. Preserve Rope #72 and parent #769/#772/#773.
No branch, artifact or unknown local work is discarded.

The existing four-output maintenance contract is unchanged. The workflows
and hook projections have no newly admitted publication route.
The #2949 merge is preserved, while projection publication, two-pass
convergence and the installed store consumer remain unverified.
COMPLETE, FULL, harness, native cProfile baseline, causal cross-thread
attribution and integrated/public runtime proof keep their original
acceptances. Passing latencies or counts does not replace cProfile.
Beads, OpenViking, native coordination, code-review-graph and unpublished
local WIP remain **unverified**.

<!-- checkpoint-v1.9:end -->

**Preserved revision-bound records.** The two revision 1.8 records below
originated on separate branches. They are retained as historical evidence;
revision 1.9 above qualifies the current continuation and open gates.

<!-- checkpoint-v1.8-adoption:start -->

**Current execution checkpoint — revision 1.8, 2026-12-06.**

The bounded continuation is [Infra #3041][v18-adoption-pr]. Delivery remains
**IN PROGRESS**. The integration tip read for this unit is
`c33f9b697c11899cb213fa6ae5e6e24b59994fce`, which integrates #3034.
The authorial pin commit is `d60bd6386025ad9b8af313fd955924c16cc31fbd`.
Its native output commit is `65d00f7f6c522dbd032ce54a89ccb2f1d7771344`.
Normal merge `128dacb22c17ef9aadd130bdce1ac362f2caa05d` incorporates
c33f9b69 into that feature ancestry. Revalidate the final documentary HEAD
and integration ref; none of these identities substitutes for another.

**Native supplier adoption.** The current Rope `dc-use` revision
`9f799f0f7be5c4ae9827ea22ce179d6737e22ffa` remains version
**1.15.2+dc.11** and contains merged #72. Its [exact supplier CI][v18-rope-ci]
built the wheel, ran 53 installed-wheel contracts outside the checkout,
then reported **3,530 passed, 56 skipped and 269 subtests in 51.89 s**.
This is build/test evidence, not proof of a published dc.11 release.
The 102 runtime files under `rope/` match the earlier 1745c16c revision;
this adoption advances authenticated provenance and ancestry, not a
claimed runtime optimization.

The catalogue elects 9f799f0f at `codegen.yaml:337`. Existing command
`/infra-maintain d60bd6386025ad9b8af313fd955924c16cc31fbd` ran the
admitted lifecycle and produced the original candidate 65d00f7f.
Only pyproject.toml, uv.lock and mise.lock changed; Makefile was identical.
Two independent material reviewers compared the complete Git trees and
generated blobs, correlating the artifact identity and producer/preparer
receipts. The four-output contract was not broadened.
No generated file or lock was written or merged by hand.

The native lock retains 160 packages and their dependency graph. It
advances ten registry versions, Rope/CLI/Core Git origins and four Mise
tools. Python remains 3.13.18. The installed sources are:

| Consumer dependency | Version      | Resolved source                            |
| ------------------- | ------------ | ------------------------------------------ |
| Rope                | 1.15.2+dc.11 | `9f799f0f7be5c4ae9827ea22ce179d6737e22ffa` |
| CLI                 | 0.12.1       | `715c696098932cf39a3cac7ce02146dc08da48f2` |
| Core                | 0.12.1       | `55f5a2e23a6b07463cc0330485afa2ee188232ea` |
| Tests               | 0.12.0       | `93c78fd22f332acf5bfc708f4721d9c0f05ef9e4` |

**Consumer receipt and its limits.** [CI 47660645609][v18-consumer-ci]
checked out preview `927a77b7a14e719dc3ed379ab611aaaba59933ba`, whose
parents are c33f9b69 and 65d00f7f. Its tree
`058bfbf210b5e7bdc668d6fc34908d72f8aca607` is the exact disjoint union:
eight preserved #3034 files and four adoption files, with no other
changed leaf. Setup installed the Rope version and SHA above.
Check passed; **2,674 tests passed in 94.38 s**, with zero captured runtime
warnings and the ordinary two-second limit. The real public semantic
cutover case `test_composed_facade_keeps_the_wrapper_callers_still_use`
passed. FULL was skipped.

That case proves its stated public Rope-backed behavior. It does not
replace the original provider-removal or init consumer. Both original
cases carried slow markers at those SHAs and were absent from this run.
This continuation removes only those two markers to restore the current
operator's original two-second acceptance in ordinary CI. Fixtures,
assertions, test bodies, all other markers and timeout policy remain
unchanged. The budget applies to the test call; setup and teardown retain
the suite budget. This is selection restoration, not a performance result.
The resulting HEAD must execute both original nodeids and qualify their
actual outcomes. Its eventual integration SHA also needs its own receipts.

**Red gate at the resolved Core owner.** The Core SHA above has green
[native CI][v18-core-ci]: **2,513 passed, 13 deselected in 21.52 s**.
Its [Sonar check 146108620299][v18-core-checks] is nevertheless
**failure**: Reliability Rating on New Code E, required A. The accessible
GitHub output contains no rule, source location or issue identifier and
reports zero annotations. The integration finding is not cleared by a
PR-level zero-new-issues result or by the native CI. Publication for
inspection is allowed; landing and full delivery closure remain pending
the actual owner finding and a qualified correction. No quality rule,
severity, exclusion or required gate was changed.

**Other completed source work and preserved WIP.** CLI #507 integrated
at `b773667236be5b6ae7eec421a4f9a0f8d529f82c`. It preserves the original
XLSX load exception in the existing failure result. A real malformed
workbook regression verifies the public renderer, native KeyError,
traceback and identity on value access; it uses no mock or private seam.
[Post-merge CI][v18-cli-ci] passed **1,442 tests, 70 deselected in 29.74 s**.
The newly resolved CLI 715c6960 contains that integration. This does not
claim repair of every snapshot or defined-name failure boundary.
The current native Makefile uses `-ra` at line 197; the historical
`-raP` projection divergence is no longer current. Preserve the earlier
diagnostic-retirement receipts and the permanent execution-context fix.

Rope #72 remains merged at 50a8207a with auto-merge null. Parent #769
remains merged at 0641b490 with auto-merge null. Parent #772 remains merged
at 97c59aa3; its returned auto-merge metadata still records method merge.
Parent #773 remains closed and unmerged at 35d2e9d1 with auto-merge null.
These states were reread through GitHub. No parent gitlink, branch or
worktree cleanup is claimed by this unit.

**Remaining #2949 acceptance.** Its source merge remains complete.
The current `test_codegen_beads_projection.py:16` still marks the entire
module slow. No case from that module appeared in the consumer run above.
Generated publication, two-pass convergence, installed consumer/store
checks and Beads identity remain unverified. Do not repeat the merge or
count the ordinary suite as projection acceptance.

| item                  | command                                                                                                                                                                  | directory                                 | exit             | decisive output                                                                                                | receipt/SHA                                                     | file:line                      |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------- | ---------------- | -------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- | ------------------------------ |
| Native adoption       | `make setup`; `.venv/bin/flext-infra codegen generate --root "$PWD" --scope self --what "$component"` for makefile and pyproject; `make upg`; `make setup`; `make check` | /home/runner/work/flext-infra/flext-infra | 0                | 160 packages; Rope9f799f0f installed; lint/Pyrefly zero errors                                                 | [47659913205/job146114847406][v18-maintenance-ci], d60bd638     | log:492–547,647–865,902–916    |
| Native publication    | Existing preparer, then GitHub ref update with expected SHA                                                                                                              | PR #3041                                  | success          | Candidate65d00f7f; artifact15991518859, digest679eea31c6dc34e6cac07b897da6e78b82711ab60c241e676efa156e7b57a283 | [job146115360047][v18-prepare-ci]                               | log:62                         |
| Real consumer         | `make setup`; `make check`; `make tests`                                                                                                                                 | /home/runner/work/flext-infra/flext-infra | 0                | 2674 passed/94.38s; zero warnings; composed facade case passed                                                 | [47660645609/job146117143492][v18-consumer-ci], preview927a77b7 | log:200,473,576,2717,5940–5949 |
| Core owner gate       | Read exact commit checks and native CI                                                                                                                                   | flext-sh/flext-core                       | failure at Sonar | Reliability E; occurrence unavailable; native2513/13 green                                                     | 55f5a2e2; check146108620299                                     | check output.summary           |
| Integrated XLSX cause | `make setup`; `make check`; `make tests`                                                                                                                                 | /home/runner/work/flext-cli/flext-cli     | 0                | 1442 passed/70 deselected/29.74s                                                                               | [47659241296/job146112723248][v18-cli-ci], b7736672             | log:1288,2706                  |

**Next admissible criteria.** Finish the exact continuation HEAD review
and CI, including both original consumers under the two-second call budget.
Obtain the Core Sonar occurrence through authorized feedback,
repair its responsible owner, and qualify that child before final
consumer landing. A subsequent normal merge must preserve the current
Infra tip and receive its own setup/check/test and build receipts.

The existing CI exposes tests-full only through workflow_dispatch.
This connector exposes reruns, not dispatch with a selected ref or new
inputs. FULL retains the 20-second budget for tests that remain marked
slow. The two restored consumers use the ordinary two-second call budget;
any FULL receipt must identify their actual execution and outcomes.
Current COMPLETE validation is reserved to the admitted local route.
The existing Docs push workflow will run make build when this pyproject
change integrates; no build receipt is yet claimed for the candidate.
No new execution route is introduced here. Harness, original two-second
consumer acceptance, native cProfile baseline and published runtime proof
remain open. The native profiling/binary proposal in
revision1.5 still requires its explicit operator decision. Latencies,
counts and crossed-thread cumulative rankings do not replace cProfile.
Beads, OpenViking, native coordination, code-review-graph and unpublished
local WIP remain unverified. No tracker is closed.

<!-- checkpoint-v1.8-adoption:end -->

<!-- checkpoint-v1.8:start -->

**Current execution checkpoint — revision 1.8, 2026-12-06.**

The bounded profiling source delivery [PR #3034][v16-profile-pr] is integrated
at `c33f9b697c11899cb213fa6ae5e6e24b59994fce`, with parents
`b5531266d2865df1d0a4e60677e65b9aab0a0aaf` and
`08e0bf4486521d24c50a7849913966715f464dd7`.
This documentary continuation records the terminal results without reopening
that delivery. The overall facade/runtime acceptance remains **IN PROGRESS**.
Revision 1.7 and earlier records remain below as SHA-bound history.

| Source HEAD | Native receipt                                         | Observed result                                                                                                                                                                                                                                  |
| ----------- | ------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `f369f7e1`  | [47659112939/job146112317452][v18-repair-cancelled]    | Setup/check passed; cancelled before five-case execution evidence. No terminal runtime qualification.                                                                                                                                            |
| `1791ec22`  | [47659199139/job146112679112][v18-five-case-cancelled] | Setup/check passed. All five public profiling cases passed at log5441,5445,5447,5454,5456. CI ended CANCELLED at log5620, without a terminal suite summary or final warning total; FULL skipped.                                                 |
| `52652f62`  | [47659554901/job146113802542][v18-git-timeout]         | Setup/check passed. Tests: 1 failed, 110 passed in 19.64 s; zero runtime warnings. One call took 2.06 s against the unchanged 2.00 s limit. Profiling cases were not reached; FULL skipped.                                                      |
| `08e0bf44`  | [47660223980/job146115833076][v18-concurrent-ci]       | SUCCESS: setup/check and 2,674 tests in 131.00 s; zero warnings. Five public profiling cases, three first-cause cases and seven Git composition cases passed; FULL skipped.                                                                      |
| `c33f9b69`  | [47660597956/job146116997854][v18-integrated-ci]       | Integrated SUCCESS: setup/check and 2,674 tests in 118.21 s; zero warnings. The same five public profiling cases, first-cause cases and seven Git composition cases passed; FULL skipped. [Integrated Docs][v18-integrated-docs] also succeeded. |

**Separate integrated quality and Release receipts.** The existing
[Release workflow][v18-integrated-release] succeeded. Both qualification jobs
passed (146117045788 and 146118478839), with FULL skipped; tag/build/publish
job146118246518 was skipped. This does not prove a new package publication.
The [SonarCloud check][v18-integrated-sonar] for the same integrated SHA
failed: **C Security Rating on New Code; required ≥ A**.
Its GitHub output contains no annotation or file/line. The [public analysis
receipt][v18-sonar-analyses] identifies analysis
`ca51055f-213a-4cec-b42d-b49951326de1`, dated `2026-12-06T14:24:18+0000`,
for `c33f9b697c11899cb213fa6ae5e6e24b59994fce`. The [public new-code security
query][v18-sonar-issues] reports four OPEN findings:

| Finding                | Rule                   | Source at `c33f9b69`                               |
| ---------------------- | ---------------------- | -------------------------------------------------- |
| `AaHDJM8o__TgKab75PGM` | `yaml:S2068`           | [Rule-test snapshot][v18-secret-snapshot], line 4  |
| `AaHDJM8o__TgKab75PGN` | `yaml:S2068`           | [Rule-test snapshot][v18-secret-snapshot], line 10 |
| `AaHDJM8o__TgKab75PGO` | `yaml:S2068`           | [Rule-test snapshot][v18-secret-snapshot], line 30 |
| `AaFW-IYcx7x0cPygmn5y` | `pythonsecurity:S8707` | [`clock.py:467`, `os.link`][v18-profile-link]      |

Finding identity is verified. Attribution to the profiling delivery and
exploitability remain **unverified**. Native CI success does not erase this
independent RED or establish that all integration gates are green.

Draft [PR #3027][v18-rule-test-classification], head
`3ef87517abdee94e893c888915004b6b1bf56525`, derives rule-test classification
from owned `sgconfig.yml` `testConfigs[].testDir` declarations. It addresses
the classification of the three deliberate YAML fixture findings; the
`pythonsecurity:S8707` path remains separate. The native projections
`.sonarcloud.properties` and `src/flext_infra/_protocols/codegen_render.py`,
followed by that candidate's CI and Sonar reanalysis, remain pending.
No effect on this integrated gate or finding closure is confirmed.

**Exact source and consumer proof.** The candidate CI executed preview
`c75ca09d775bd5079699504e87ec8d99545119a6`, not the later merge.
The preview, candidate `08e0bf44` and integrated `c33f9b69` share tree
`040e35fa965e2bd6b3dc37e6eb17eb5ceab7147f`.
The integrated CI checked out `c33f9b69` itself (log181).
Its five public cases passed at log5437,5441,5443,5445,5455.
They exercise refused destinations, valid immutable capture, nested capture,
post-operation path admission and the direct report's typed failure result,
including original exception identity, absent summary and readable native
profile. The launcher preserves its first cause at log5277,5285,5287.
No earlier green or cancelled run is substituted for this integrated proof.

The report owner keeps one path-admission policy. The clock elects the immutable
destination and prepares publication before execution; the report checks its
current paths again before reading or rendering. `execute()` returns caught
path failures through its existing typed result with their original exception;
the CLI finalizer unwraps that result. The constructor's initial validation and
generic/nested clock contracts are preserved. No compatibility shim, copied
policy, mock, suppression or changed timeout was introduced.

**Separate Git timeout and its evidentiary limit.** The `52652f62` failure
belongs to `test_declarations_carry_path_url_branch_and_managed_flag` in
`tests/unit/_utilities/test_git_submodule_composition.py`.
Its traceback reaches `_workspace:61`, during a real local
`git submodule add`, before the public declarations reader at test line98.
The process waiter was still in `os.waitpid`; this is not proof of a lost wakeup
or of which component consumed the elapsed time. The cause of that latency
remains **unverified**.

Concurrent `08e0bf44` changes only that declarations scenario to a real
repository and physical `.gitmodules`. The Lead Architect and the session's
independent consumer-audit agent checked the [public reader][v18-declarations]
and [native manifest parser][v18-gitmodules-parser], as recorded in the
[source review checkpoint][v18-source-review]. The declared input contract
reads that file through Git and does not consume member checkouts or gitlinks.
The native boolean operation, all assertions and measured two-second call remain.
Gitlink and dependency
graph scenarios still create real submodules and also passed the integrated CI.
This removes construction not consumed by that specific query. It does not
establish the clone's latency cause or qualify the original facade performance.

| item                     | command                                        | directory                                   | exit                                        | decisive output                                                                      | receipt/SHA                                                  | file:line                                                    |
| ------------------------ | ---------------------------------------------- | ------------------------------------------- | ------------------------------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ |
| Independent Git RED      | `make tests`                                   | `/home/runner/work/flext-infra/flext-infra` | 2                                           | Test call exceeded the unchanged 2 s budget while awaiting native submodule addition | [47659554901/job146113802542][v18-git-timeout], `52652f62`   | test_git_submodule_composition.py:61; log:756–783,844,851    |
| Qualified delivery       | `make setup` / `make check` / `make tests`     | same native checkout                        | 0                                           | 2,674 passed; five public profiling cases and retained Git consumers passed          | [47660223980/job146115833076][v18-concurrent-ci], `08e0bf44` | log:5443,5445,5451,5456,5462,5899                            |
| Integrated runtime       | `make setup` / `make check` / `make tests`     | same native checkout                        | 0                                           | 2,674 passed in 118.21 s; zero warnings; first cause preserved                       | [47660597956/job146116997854][v18-integrated-ci], `c33f9b69` | log:181,5277,5285,5287,5437–5455,5881,5890                   |
| Documentary continuation | GitHub authored Markdown commit/ref; native CI | `flext-sh/flext-infra`                      | 0 at `2c70f010`; subsequent HEAD unverified | 2,674 passed in 100.36 s; zero warnings; review corrections require a new receipt    | [47661439518/job146119638880][v18-document-ci], `2c70f010`   | docs/guides/flext-wip-status-2026-11-30.md:42; log:5891,5900 |

**Remaining acceptance and next unit.** A later green does not erase the
`52652f62` timeout or establish its cause. These five public publication
cases do not close the original facade/init acceptance, valid cProfile
baseline, cross-thread attribution, full/harness qualification or the
original public facade consumer in the integrated environment. The integrated
Sonar security gate recorded above also remains unresolved. Keep every earlier failure
separate and retain the original two-second criterion.

After this documentary continuation, prepare a separate parent gitlink
candidate, preserving its other gitlinks. Resolve the integrated security
findings or establish their gate applicability before claiming qualified
parent integration.
The reviewed Infra metadata did not change dependencies, so the parent can
first validate that candidate through its existing frozen CI. The parent's
[`make setup` receipt][v18-parent-baseline] installed filelock 4.3.0 (log714);
the [integrated child's setup][v18-integrated-ci] installed 4.3.1 (log328).
That resolution difference alone does not prove a stale lock or authorize
relocking. If native evidence requires generation or upgrade, use only the
admitted canonical writer; do not create a maintenance trigger or edit a
projection/lock by hand. Beads, OpenViking, native coordination,
code-review-graph and unpublished WIP remain **unverified**.

**Current continuation prompt — revision 1.8.**

```text
Retome pelo checkpoint 1.8 e pela PR documental corrente; revalide refs e CI.
Infra #3034 já foi integrada e validada em c33f9b69. Não a reabra.
Preserve o reparo Result, cinco testes públicos, retirada do adaptador
e o cenário de declarações Git revisado. Os consumidores de gitlinks
e dependências continuam reais. Mantenha separado o timeout 52652f62.
O CI integrado passou 2674/118.21s, warnings 0; FULL foi pulado.
Esse recibo não fecha o aceite original da fachada/init nem o cProfile.
Conclua esta documentação; preserve o Sonar integrado vermelho e os quatro IDs.
Causalidade e exploração seguem não confirmadas; #3027 ainda exige projeções
nativas e reanálise. Verifique a aplicabilidade do gate antes de afirmar
integração qualificada.
Prepare o gitlink do pai em commit separado, mantendo membros e lock congelado.
Use a primeira falha real do consumidor para selecionar o próximo reparo.
Conector GitHub e CI apenas. Trackers ausentes: unverified. IN PROGRESS.
```

<!-- checkpoint-v1.8:end -->

<!-- checkpoint-v1.7:start -->

**Current execution checkpoint — revision 1.7, 2026-12-06.**

The active delivery remains PR #3034. Its integration branch and its delivery
HEAD are separate identities: the recorded `0.12.0-dev` tip is
`075d25779d9f7ba2738bf271ea7e959de0e61dee`; the delivery advanced
through `ea00e094`, normal merge `a51b809a`, documentary `984f4aad`
and the public regression `ac14f61e`. Revalidate both refs before acting.
Revision 1.6 and all earlier records remain below as SHA-bound history.

**Direct public result boundary.** The first four scenarios exercise the CLI
or profiler callback, which unwraps the report's result. The fifth scenario
calls `report.execute()` directly after constructing a valid report and
relocating its directory. A callback that unwraps cannot distinguish an
immediate exception from a returned failure carrying that same exception.

The [installed Core service contract][v17-service] declares that a failure
leaves as `p.Result` carrying its cause. [Accepted ADR-001][v17-result-adr]
requires explicit results for fallible operations. This is separate from
the constructor's rejection of initially invalid data; no private test seam
or new compatibility interface is introduced.

| Source HEAD | Native receipt                                 | Observed result                                                                                                                                                                                                   |
| ----------- | ---------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `984f4aad`  | [47658121254/job146109294610][v17-document-ci] | Setup/check passed; four public cases and 2,673 tests passed in 102.34 s; zero warnings; FULL skipped.                                                                                                            |
| `ac14f61e`  | [47658492516/job146110370496][v17-direct-red]  | Setup/check passed; four existing public cases passed. The fifth failed before receiving a result: domain ValueError escaped execute. 1 failed, 2,466 passed in 95.86 s; zero warnings; no timeout; FULL skipped. |

The `ac14f61e3ea2548dd465c5269a3b560f55a5c0c7` preview is
`5fbe263eaface203e807aa1b97616fa3077aeb41`, with the same tree
`93140dc1b8b30a00277d4d3a34f7949f13a02718`.
Logs 5478–5485 identify `test_profile_destination_admission.py:176` ->
`cprofile_report.py:387` -> `_admit_report_paths:109`.
The post-result assertions were not reached in that RED.

**Forward repair and review.** The correction starts the existing specific
`try` before admission. It preserves the order: admission, file existence,
buffer, rendering, directory creation, atomic publication. The existing
`except (OSError, ValueError)` returns the original cause through
`r[bool].fail(..., exception=failure)`. Constructor admission, the single
path policy, all five public tests, raw captures and two-second limits remain.
The callback still propagates that cause through `unwrap()`.
The resulting source/documentary HEAD needs its own native receipt.
This revision also clarifies the integration-branch wording raised by review
comment 4817097252; the recorded integration identity is not a delivery HEAD.

| item                       | command                                      | directory                                   | exit                         | decisive output                                                                    | receipt/SHA                                               | file:line                    |
| -------------------------- | -------------------------------------------- | ------------------------------------------- | ---------------------------- | ---------------------------------------------------------------------------------- | --------------------------------------------------------- | ---------------------------- |
| Direct consumer RED        | `make setup` / `make check` / `make tests`   | `/home/runner/work/flext-infra/flext-infra` | 2 at tests                   | ValueError escaped before Result; 1 failed, 2,466 passed                           | [47658492516/job146110370496][v17-direct-red], `ac14f61e` | log:5478–5485,5504           |
| Forward repair             | GitHub commit/ref with expected HEAD         | `flext-sh/flext-infra`                      | unverified until publication | Extend existing typed failure boundary; preserve concurrent source/tests           | Resulting SHA and CI recorded in PR #3034                 | cprofile_report.py:387–397   |
| Original facade acceptance | Native cProfile and original public consumer | Integrated runtime                          | unverified                   | The bounded profile-publication repair does not prove the original timeout's cause | Prior receipts preserved in revisions 1.6 and earlier     | Original provider/init tests |

**Current continuation prompt — revision 1.7.**

```text
Retome a continuação Infra #3034 pelo checkpoint 1.7. Use somente GitHub
e feedback do CI. Revalide a tip de integração e o HEAD da entrega.
Preserve os cinco testes públicos e comprove o Result de execute, a identidade
da exceção no unwrap, os artefatos e os gates no SHA resultante.
Não transfira o verde de 984f4aad nem apague o RED de ac14f61e.
Conclua a revisão documental, integre normalmente e valide o SHA integrado.
Depois prepare o gitlink pai separado pelos escritores canônicos admitidos.
O aceite original da fachada, baseline cProfile válido, dois segundos,
qualificação completa e consumidor integrado continuam abertos.
Beads/OpenViking/coordenação/code-review-graph/WIP local: unverified.
Mantenha IN PROGRESS; não feche trackers por este reparo delimitado.
```

<!-- checkpoint-v1.7:end -->

<!-- checkpoint-v1.6:start -->

**Current execution checkpoint — revision 1.6, 2026-12-06.**

This checkpoint updates only the exact revisions and populations stated here.
Revision 1.5 and the earlier timeout, supplier and fleet receipts remain below.
The original causal facade acceptance remains **IN PROGRESS**.

**Installed supplier and integration.** At this recorded read, the directly
revalidated `refs/heads/0.12.0-dev` integration tip is
`075d25779d9f7ba2738bf271ea7e959de0e61dee`, preserving merge #3039's
retirement of the unused profiling adapter and public-entry documentation.
Its push CI is still pending at this checkpoint. Earlier integration
`8cf506a94e433090d6db81778ad3e4d67d06f811` preserves merge #3036
and its two fresh-LibCST-tree copy removals. The earlier integrated receipt
below belongs to `0381d67a3fcd2c8504fe00f99bf07b2ba1736e58`.
The catalogue, generated
project metadata and native lock agree on Rope
`1745c16c46142a7580c848d24fe4978c3022bbd9`, version **1.15.2+dc.11**.
[Integrated CI 47655414995/job146100593321][v16-integration-ci] installed
that exact Git source with CPython **3.13.18**; setup and check passed;
**2,669 tests passed in 122.67 s**, with zero captured runtime warnings.
The later [8cf506a9 push CI 47656502677/job146104033441][v16-tip-ci]
also passed: **2,669 tests in 138.87 s**, zero runtime warnings.
Its separate [Release validation 47656502673/job146105496236][v16-tip-release]
failed on `test_local_homonym_of_the_child_is_never_rewritten`:
`OSError: [Errno 116] atomic destination changed during write`, while reading
`site-packages/annotated_types/__init__.py`; **1 failed, 1,116 passed in
59.43 s**, zero warnings. The first underlying cause of that state change
remains **unverified**; the green push receipt does not erase this failure.
FULL was skipped. These receipts prove stated installation and populations, not a new
reconstruction of every canonical adoption command. The older dc.9 receipts
remain valid only for their recorded SHAs. #2960 is now merged at
`534c8336a718914edebd03fe6e8776631bd9c80e`; do not recreate it.

**Original acceptance population.** The integrated ordinary CI did not
execute `test_removed_provider_leaves_the_regenerated_facade` or
`test_init_command`. Both currently carry `slow`; the global incremental
selection excludes that marker. Provider removal was marked by
`977450e16abf143fa2f740d4947226b1d02c1424` / PR #2973. Init was restored
by `eb201f00`, then marked again by
`2b365f95326388b0b96ba7e968a9612d867dc58d` on 2026-12-05. Later source
messages cite an operator order; this audit did not authenticate that claim
as a waiver of this delivery's original two-second criterion. Preserve the
published changes while reconciling that authority. The current ordinary
green does not close the original consumers or erase any earlier timeout.

**Bounded profiling repair.** [PR #3034][v16-profile-pr] demonstrated a
different causal defect through the public CLI: destination refusal occurred
after an existing shared profile had been replaced. The report model owns
admission; the clock owns immutable naming, capture and publication; the CLI
composes them. Production `2f68060c` prepares the existing report model
for the actual immutable path before directory creation, profiler startup
or command execution. Finalization retains that model; nested captures
return before preparation and generic callers retain their route.

| Source HEAD | Native receipt                                            | Observed result                                                                                                                                                                                                                           |
| ----------- | --------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `6292bf7c`  | [47654158553/job146096642852][v16-profile-red]            | Original RED: expected refusal followed an overwritten shared artifact; 1 failed, 2,461 passed in 111.78 s.                                                                                                                               |
| `2f68060c`  | [47655042050/job146099423953][v16-profile-repair]         | SUCCESS: 2,670 passed in 151.36 s; original regression passed; zero runtime warnings; FULL skipped.                                                                                                                                       |
| `668b61a1`  | [47655426098/job146100626708][v16-profile-expanded]       | Setup and Ruff passed; Pyrefly reported one finding; check exit 2; tests/FULL skipped. Exact diagnostic remains **unverified**.                                                                                                           |
| `ef9bd65c`  | [47655854282/job146101953477][v16-profile-typed]          | Setup/check passed. Refusal, admitted immutable capture and nested/generic capture each passed; 2,672 passed in 99.20 s, zero warnings. The job and tests step ended **CANCELLED** after the pytest summary; this is not a green CI gate. |
| `44352e00`  | [47656082433/job146102765679][v16-profile-relocation]     | Added a real directory-relocation scenario. Setup and Pyrefly passed; Ruff reported one finding; check exit 2; tests/FULL skipped. Exact lint diagnostic remains **unverified**.                                                          |
| `1ffd32cc`  | [47656569512/job146104249608][v16-profile-relocation-red] | Imports reordered. Setup/check passed; the fourth test failed with the atomic writer's `NotADirectoryError` instead of domain `ValueError`; 1 failed, 2,467 passed in 131.21 s; zero warnings; FULL skipped.                              |
| `0cfc00cb`  | [47657095251/job146105930547][v16-profile-recheck]        | Reused the report owner's path validator before report execution. Setup and Ruff passed; Pyrefly reported one finding; check exit 2; tests/FULL skipped. Exact diagnostic remains **unverified** in this audit.                           |
| `ea00e094`  | [47657550943/job146107362364][v16-profile-qualified]      | One ordinary owner method now implements path admission for both the native validator and execution boundary. Setup/check passed; all four public regressions passed; 2,673 tests passed in 96.59 s; zero warnings; FULL skipped.         |

The `668b61a1` preview `37e664013f96d845f9ff0f90f6ec3b5141029a4a`
includes integration `0381d67a`; its tree is
`dc0b19efcd5bbe69cb69b345def8e66034c87e41`. The intermediate normal
merge `3fbe48c9` adopted that integration and used the public test
namespace. The `ef9bd65c` preview
`0bdcb3c8ee91cdcd87cdee331d0702a3cd11b390` has the same tree as its
HEAD, `0fb6ab19478869df1711adfd9eb3c737bb4861a2`.
Each later receipt remains independent. Neither a later green type check
nor a pytest summary identifies an unread earlier diagnostic or qualifies a newer HEAD.

The `1ffd32cc` preview `321acb64f5751910447a654e575bd093504fa87b`
has parents `8cf506a94e433090d6db81778ad3e4d67d06f811` and
`1ffd32cc26d6286378b9e646d0be25dcdc876217`, tree
`1184cb342211809f1bd870620d0da8e97d1afd34`. The direct branch ref and
preview supersede the stale `0381d67a` base returned by PR metadata.
Its native traceback reaches `publish` -> `execute` -> the CLI atomic writer.
It confirms that the prepared model did not repeat its domain admission after
the operation relocated the directory. The writer rejected the symlink;
no escaped summary write is claimed. The later assertions of this fourth
regression were not reached. Source `0cfc00cb` calls the existing owner
validator before `is_file`, reading and rendering. It preserves the same
prepared model, raw capture, typed result signature and visible domain error.
Its type gate is still red; no fourth-test PASS is inferred from this repair.
The native Pyrefly receipt is
`.reports/gates/20261206T134850.607740Z-3178/check/74cdf80c-4d29-488b-a6c9-bc52abf381db/flext-infra/pyrefly.raw.log`,
artifact `15990543500`; the connector exposes the ZIP, not its internal text.
The concurrent author attributes that finding to `not-callable` on a
`PydanticDescriptorProxy` in the [ea00e094 commit][v16-profile-owner]. This
is an attributed source report, not a claim that this audit read the native ZIP.

Source `ea00e0942546aff3e1c7d9de3b6e96ad0c1177b4` extracts the unchanged
path policy into `_admit_report_paths() -> None`. The Pydantic after-validator
and `execute()` call that ordinary method. Messages, exception chaining,
prepared-instance identity and all four public tests are preserved; no cast,
suppression, compatibility alias or duplicate policy is introduced.
Its green preview `88c736b117bbb7431f2aef2203279868d67002dc` has the
same tree as the source HEAD, `2d339ae9a933fa5a27207d61b9577ab47d77e3db`.
The four public cases pass at log5443,5447,5451,5456; the terminal summary
is log5894. This qualifies that source population, not a newer documentation
or integration HEAD.

[Independent review and ledger][v16-source-review] record source admission,
publication identity, nested reuse and failure propagation. Cubic's success
on the two-parent `2f68060c` commit explicitly skipped AI review; later
COMMENTED reviews cover their stated test deltas. No human approval or
tracker identity is inferred from these checks.

**Current action ledger.** Commands below ran only in the stated native CI
checkout. Source and documentation actions use the GitHub connector.

| item                      | command                                           | directory                                   | exit                         | decisive output                                                                                | receipt/SHA                                                           | file:line                                                   |
| ------------------------- | ------------------------------------------------- | ------------------------------------------- | ---------------------------- | ---------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- | ----------------------------------------------------------- |
| Relocation RED            | `make setup` / `make check` / `make tests`        | `/home/runner/work/flext-infra/flext-infra` | 2 at tests                   | Domain admission absent after operation; atomic writer refuses symlink; 1 failed, 2,467 passed | [47656569512/job146104249608][v16-profile-relocation-red], `1ffd32cc` | log:5486–5517,5535; cprofile_report.py:77                   |
| Owner repair              | Read immutable commit and contract through GitHub | `flext-sh/flext-infra`                      | API success                  | Preserve concurrent one-line reuse of existing domain validation                               | `0cfc00cb31706f6a8d7765cde88aa55429567832`                            | cprofile_report.py:381                                      |
| Repair qualification      | `make setup` / `make check`                       | `/home/runner/work/flext-infra/flext-infra` | 2 at check                   | Ruff 0; Pyrefly 1; tests and FULL skipped; literal finding unverified                          | [47657095251/job146105930547][v16-profile-recheck], `0cfc00cb`        | log:488–508                                                 |
| Typed owner qualification | `make setup` / `make check` / `make tests`        | `/home/runner/work/flext-infra/flext-infra` | 0                            | Four public regressions and 2,673 total tests passed; zero warnings                            | [47657550943/job146107362364][v16-profile-qualified], `ea00e094`      | log:5443,5447,5451,5456,5894; cprofile_report.py:82–119,387 |
| Handoff update            | GitHub tree/commit/ref with expected HEAD         | `flext-sh/flext-infra`                      | unverified until publication | Preserve prior checkpoints; record each terminal result independently                          | Publication SHA and subsequent CI belong in PR #3034 checkpoint       | docs/guides/flext-wip-status-2026-11-30.md:35               |

**Parent preservation.** The observed FLEXT integration is
`6d4dc1e4c767848b1d23345e9e8679efc71a6886`, the merge of #800,
which only advances the Core gitlink to
`20296849176d1516bf9184e4520b093163a05761` (Core #849).
Its first parent `97c59aa30068d62cf2660f95e2f6dad48f9e8269` is the
preserved merge of #772.

## 769 is merged at `0641b4903353c5f22770945928743ec1e628d389`

## 773 is closed without its own PR merge, but the [fresh ancestry comparison][v16-parent773]

proves its original head `35d2e9d13f3754457b4d7ff265957a796bb35dc8`
is an ancestor of `97c59aa3` (behind 0; merge-base equals that head),
which is the direct parent of `6d4dc1e4`. No recreation or cleanup is
authorized by this observation.
The parent still records Infra gitlink
`86d1dd78abb041843b793e708fef768b58de05a8`. Child qualification must
precede a separate parent gitlink adoption and a new consumer receipt.

**Remaining boundary.** The first broad acceptance still requires a valid
cProfile baseline and the original public facade consumer. Profile ownership
and readable native bytes do not prove cross-thread cumulative attribution.
The bounded destination repair does not qualify a new CPython runtime or
substitute latency spans for cProfile. The latest candidate still needs its
own green gates, required review, integration and integrated public proof.
Beads, OpenViking, native coordination, code-review-graph and unpublished
WIP remain **unverified**. No DONE or tracker closure is asserted.

**Current continuation prompt — revision 1.6.**

```text
Continue a entrega AI Hub/FLEXT pelo primeiro aceite ainda não comprovado.
Use somente o conector GitHub e o feedback do CI. Leia este checkpoint 1.6
e a continuação Infra #3034. Revalide refs, HEADs, reviews e recibos.
Não retome o prompt 1.5 abaixo como estado atual. Não reabra entregas
#2948/#2949/#2950/#2960 nem recrie os reparos concorrentes.

Preserve o owner único de admissão do perfil em ea00e094 e a retirada
do adaptador de compatibilidade integrada em 075d2577. Revalide o HEAD
documental/resultante; o verde 2673/96.59s pertence apenas a ea00e094.
Mantenha separados todos os REDs, o cancelamento ef9 e o Release ESTALE
em 8cf506a9. O diagnóstico literal dos ZIPs não lidos segue unverified.

O aceite original exige baseline cProfile válido e o consumidor público
test_removed_provider_leaves_the_regenerated_facade sob dois segundos.
Provider/init atualmente marcados slow não foram cobertos pelo verde
ordinário. Não altere seleção, limites ou semântica para satisfazer o gate.
Não restaure o filtro de threads aposentado. Spans não substituem cProfile.

Rope 1745c16c/dc.11 está coerente e instalado no recibo registrado.
Adotar outra revisão exige catálogo→geração/check→make upg→make setup
→SHA instalado→consumidor público, pelos escritores e rotas canônicos.
Não gere locks/projeções à mão nem crie gatilhos de manutenção.

Integre o filho qualificado, depois o gitlink do pai em commit separado.
Preserve as PRs pai 769/772 integradas e a ancestralidade comprovada
de 773; preserve Core, CLI, Meltano, AIHub e todos os WIPs concorrentes.
Registre item|command|directory|exit|decisive output|receipt/SHA|file:line.
Beads/OpenViking/coordenação/code-review-graph/WIP local: unverified.
Renove evidências a cada HEAD. Até o escopo integral comprovado, IN PROGRESS.
```

<!-- checkpoint-v1.6:end -->

<!-- checkpoint-v1.5:start -->

**Current execution checkpoint — revision 1.5, 2026-12-01.**

This checkpoint supersedes the status assertions below only for the exact
revisions and populations stated here. All earlier records remain intact as
revision-bound history. The existing [PR #2960][v15-pr] owns this continuation at
observed HEAD
`a47a7c0a14993bf450ea5140596bb74180e376f5`, parent `1e37d935`.
Its concurrent Release permission repair, original acceptance population and
retirement of temporary diagnostics are preserved. This documentary increment adds
no runtime implementation,
generated projection, lock, workflow trigger, rule, ADR or test change.

**Current identities and evidence.** Integration is
`3256c552ddab4276d4bc328f74e84d47b078d619`. Documentation
[PR #2950][handoff-pr] is already merged at
`df9db5abb6c502bf3ccf2e749b8d19b93625d028`, preserving its final HEAD
`d16f1b8afab9c789374d2c270f79eaf6b7157013`; do not reopen that delivery.
The earlier #2949/#2948 merges and the authored Gas City `op` contribution
remain historical inputs to preserve, with their own unresolved consumer
acceptance.

[Integration CI 46585641796/job142430750748][v15-infra-ci] passed setup,
PRIMARY and **2,610 tests in 113.12 s**, with zero captured runtime warnings.
It used Python **3.13.18** and still installed Rope
**1.15.2+dc.9@`5cc941b033d49ad710115dd4b2faa352c50b2b7d`**.
The public provider-removal case passed; its authored test remains blob
`07ad2b8df8f181e1a033b940765ee8069a1c0869`. Temporary wall spans and
`-raP` remain, so this is neither an uninstrumented final receipt nor proof
of supplier adoption or the timeout's cause. [Sonar 142432214167][v15-sonar]
failed independently. COMPLETE/FULL, separate harness acceptance, native
convergence and the final published consumer still lack current proof.

Integration #2959 had marked `test_init_command` slow; its ordinary
population therefore omitted that original acceptance case. The operator's
unchanged test selection, assertions and two-second budget remain binding.
A concurrent forward [commit eb201f00][v15-population], authored by
Marlon Costa and retained in the current PR history, has parent
`2daf41e4938c92d92e759eee9808e735d20ac8a6`. It removes only the four
later slow declarations for Git composition, Git worktree state, Rope
analysis and init, plus the import made unused by that deletion. Its four
resulting test files match the original `046fcaae` blobs. This document
adopts that work without recreating it. Its own subsequent CI supplies the
execution receipt for the restored population below.

[CI 46644417228/job142631728718][v15-population-ci] on `eb201f00`
completed successfully: setup, PRIMARY and **2,658 tests/177.62 s**,
with zero captured runtime warnings and three workers. This is 44 more
executed cases than the immediately preceding 2,614-case receipt; it is not
a transfer of the earlier reduced-population green. Init passed at log1754
and the facade case at log2341; their reported call durations were
**1.94 s and 1.93 s** respectively (log12230-12231), under the original
two-second budget. These are instrumented run observations, not causal
attribution or proof of stable headroom. COMPLETE/FULL were skipped.
[Release plan 46644417069][v15-release-plan-new] succeeded separately on
`eb201f00`; the prior bootstrap failure below retains its own SHA.

The subsequent [commit1e37d935][v15-retirement], also authored by
Marlon Costa, removes the temporary facade timing diagnostics from their
three source owners and changes the native report-args declaration from
`-raP` to `-ra`. Its only four changed paths are those three owners and
`config/tooling.yaml`; the permanent profiling documentation and restored
test files are preserved. This source retirement is preserved in the
ancestry of the documentary increment and must not be recreated. It is not
a performance optimization or a qualified causal repair. Integration
`3256c552` still contains the spans and reduced selection; candidate
`1e37d935` contains the restored selection, no temporary facade spans and
`-ra` in the native report policy. The [committed Makefile:174][v15-report-projection]
still declares `-raP`: its public projection has not converged. The native
runner reads the elected tooling policy directly
([command.py:553-567][v15-report-consumer]); it does not consume that
Make variable. The [open P3 review][v15-report-thread] is therefore valid
for source/projection coherence and requires canonical Makefile generation.
The existing maintenance route covers Makefile but has not been invoked in
this session; no generated line was edited manually. Runtime-policy
retirement is not proof of complete projection convergence.
The new [CI46645382222/job142635117249][v15-retirement-ci] ended
**FAILURE** at PRIMARY: lint reported two findings (log538-543), Pyrefly
reported zero errors (log548), and the gate exited2 (log561). Tests,
COMPLETE and FULL were skipped. The detailed lint findings are not
attributed to a causal source repair by this checkpoint. Preserve reports
artifact15487772105 and gates artifact15487867031 as this SHA's receipts.
Its [Release-plan46645382192/job142635116632][v15-retirement-plan]
succeeded separately. That success does not clear the failed PRIMARY gate.
Uninstrumented behavior on this candidate and every later HEAD still
requires its own successful execution. Later results belong in the PR,
bound to their actual SHAs; the `eb201f00` result is not transferred.

The concurrent forward [cleanup a47a7c0a][v15-return-cleanup], published on
`1e37d935`, is the source parent of this documentary commit. It replaces
only the two remaining assignment/immediate-return pairs with the same
return expressions in `facade_components.py` and `facade_members.py`.
The authored Ruff catalog selects `ALL` without a RET504 exception; the
source pattern is confirmed against the installed Ruff 0.17.6 rule. This
preserves evaluation order, lazy `or`/`any()`, `flat_map`, results and
error propagation. Its [CI46646824376/job142640174097][v15-cleanup-ci]
completed successfully: setup and PRIMARY passed, then **2,658 tests in
152.14 s**, with zero captured runtime warnings. The original init and
facade cases passed without those temporary source spans (log1788/2367),
with reported call times **1.84 s / 1.65 s** under the unchanged 2 s limit
(log5908-5909). Rope remains dc.9 (log466); COMPLETE/FULL were skipped.
[Release-plan46646824332][v15-cleanup-plan] also passed independently.
The previous CI's two literal lint messages remain unverified; this newer
receipt confirms the resulting PRIMARY and test behavior without erasing
the prior failure. It is diagnostic cleanup, not performance attribution
or a valid cProfile baseline. The documentary child requires its own CI.

The original facade timeout, `family_flatten` timeout and each init
timeout remain distinct historical evidence. In particular, retain
[46418971776/job141849203765][synced-candidate-ci] on `0a0d5ff0`
(`family_flatten`: 1 failed, 1,052 passed/87.06 s),
[46418454758/job141849225276][v15-init-release] on `e6e0a809`
(init: 1 failed, 638 passed/43.64 s), and
[46420055332/job141852593619][handoff-v11-ci] on `8003713d`
(init: 1 failed, 600 passed/42.95 s). A later pass, marker change or
different workflow does not establish any earlier timeout's cause.

**First missing acceptance and responsible owners.** The open criterion
remains the causal repair of
`test_removed_provider_leaves_the_regenerated_facade`, including a valid
cProfile baseline and the real installed public consumer within two seconds.
The declaring authority is the operator's preserved acceptance and
[parent AGENTS.md:94-98][v15-profile-authority]. The native profiling
implementer is CPython `Modules/_lsprof.c`; the consumer is the existing
Infra capture and public `u.Infra.facade_component_source` operation.
Rope declaration remains owned by
[src/flext_infra/config/codegen.yaml:337][v15-catalogue].
Public contracts, typed models, the direction `c -> t -> p -> m -> u`,
strict C3 and original error propagation remain binding. No active Bead
identity, claim, dependency completion or closure is verified.

The historical capture
`route-49ff338793c448718f756ccb59d6f830.pstats`, SHA-256
`f68821b406d65f0ac30a885df9e3fd4682f076a379c9c2cf6269bb5fc6abc135`,
belongs to [46356201714/job141640755907][v15-profile-ci].
That CI also used Python 3.13.18; log 2454-2457 binds the capture,
and the cross-thread caller relationships at 2566-2567 do not qualify a
causal cost ranking. `partial=False` records capture publication rather
than completion of the public operation. No new profiling execution was
performed in this session.

The [3.13.18 native source at 0d4bd512][v15-cpython-313] has one
`currentProfilerContext` per profiler object and shared entry/subentry
recursion counters (lines 18-57). The same arrangement remains visible in
[upstream ef61ef62][v15-cpython-main]. The
[upstream multithreading test:32-40][v15-cpython-test] explicitly leaves
recursive attribution unqualified. This source audit supports the native
owner diagnosis; it is not a new measured baseline or a completed fix.
No existing route examined yields a qualified current cProfile baseline.
Wall spans are complementary, and the retired thread filter stays retired.

**Reviewable native proposal, not approved or implemented.** Correct
stack ownership and recursion accounting together at the native profiler,
separately for each `PyThreadState`, while preserving public cProfile
behavior and the pstats representation. Qualification must cover overlapping
threads, real recursion, call/return balance, caller edges and counters,
then the unchanged Infra public operation on the authenticated installed
binary. No filtering of threads, serialization, alternate profiler,
synthetic caller graph or weakened test can stand in for that result.
This is an owner/acceptance specification for review, not a qualified patch.

The toolchain declares Python `3.13` and
`python_compile: false` in
[codegen.yaml:276,465-468][v15-toolchain], projected as
[.mise.toml:37-48][v15-mise-config]. The
[committed lock:290-312][v15-python-lock] selects `core:python`
3.13.18 from python-build-standalone release 20261110 for linux-x64,
linux-x64-musl, macos-arm64 and windows-x64. A changed native binary and
its distribution/adoption path require an explicit operator decision.
No runtime-source, architecture or profiling exception was approved in
this session. No generic Python upgrade is presented as the repair.

**Supplier and admitted execution route.** Rope [PR #72][rope-pr72] is
now merged at `50a8207af0a358ec0001945c49fee2cb35b5a5b6`.
The current `dc-use` is
`1745c16c46142a7580c848d24fe4978c3022bbd9`, version
`1.15.2+dc.11`. Its
[CI 46583849727/job142424780699][v15-rope-ci] proves 53 contracts on
the installed wheel outside the checkout, followed by **3,530 passed,
56 skipped and 269 subtests in 39.39 s**. Preserve the earlier
`9b7bba95/dc.10` supplier receipt separately. The macOS
[job142424780945][v15-rope-macos] emitted
`BuildBackendWarning: Editable installation` at log 248; do not claim
a warning-free supplier toolchain. None of these supplier runs proves
Infra adoption, performance or profiling correctness.

The required chain remains **catalogue -> native generation/check ->
make upg -> make setup -> installed SHA/version proof -> original public
consumer**. Metadata and locks must agree and come from their canonical
writers. Reconcile supplier scope and its actual qualified revision before
selection; do not assume that dc.10 or the newer tip alone solves the
consumer failure.

A native maintenance route now exists, unlike the older snapshots:
[execution-context.md:261-269][v15-maintenance-contract] and the
[infra_maintenance.j2 owner][v15-maintenance-owner] declare an authorized
same-repository PR request bound to its exact HEAD. It produces only
`Makefile`, `pyproject.toml`, `uv.lock` and `mise.lock`, then an
immutable candidate for lease-guarded connector publication. Ordinary
approval CI still consumes frozen locks and forbids upgrade. The connector
inventory still exposes no native shell execution or workflow dispatch.
This checkpoint neither creates nor broadens any trigger or execution path.
The maintenance output contract does not cover
`.github/workflows/release.yml`; hand-editing it or synthesizing locks
is not an admitted substitute.

**Preserved Release repair in PR #2960.** The authored template and
permission regression at `2daf41e4` passed
[CI 46602450904][v15-template-ci]: **2,614 tests/172.97 s**.
That population preceded the marker repair. Its
[Release-plan 46602450883][v15-release-plan-old] failed external-tool
checksum verification during bootstrap, including its targeted retry;
retain that failure under `2daf41e4` even though the later
`eb201f00` plan passed. The generated Release workflow remains
unmaterialized through its native writer, and the
[open P1 projection thread][v15-projection-thread] remains a landing
blocker. The resolved token-scope comment is not approval of that missing
projection. Preserve this work on its existing continuation; no broader
maintenance contract is inferred from the documentation request.

**Concurrent fleet census, preserved for later serial units.**

| Root         | Integration SHA                            | Current receipt and remaining limit                                                                                                                                                                 |
| ------------ | ------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| FLEXT parent | `9b32938b9bffb449f82a3c7323d0794d44b03961` | [CI 46546108093/job142297142290][v15-parent-ci]: 15 passed, 1 deselected/4.44 s, runtime warnings 0; [Sonar 142297834392][v15-parent-sonar] failed Security C.                                      |
| Core         | `17b82960084cabcdb94645978ddad1de8472237b` | [CI 46464152430/job142008111062][v15-core-ci]: 2,460 passed, 11 deselected/27.17 s; COMPLETE skipped; [Sonar 142008785064][v15-core-sonar] failed Reliability E.                                    |
| CLI          | `b52336ac99880a6cf29ba85e129803a3380c7caa` | [CI 46465650675/job142013467970][v15-cli-ci]: 1,329 passed, 65 deselected/31.33 s; second test step selected zero; COMPLETE skipped; [Sonar 142013976369][v15-cli-sonar] failed Reliability E.      |
| Meltano      | `01535310ace11a1cd9d9c51090afab667293ade6` | CI46336426094 remains green; [Docs 46336426004/job141577701809][meltano-docs] failed first at `make gen`: no target, exit 2, before the secondary missing upload.                                   |
| AI Hub       | `4df8815e211e1a90410be503257e76784f2b40c9` | [CI 46594931824/job142465494364][v15-ai-ci]: 1,903 passed, 683 deselected/163.34 s and 16 policy cases/6.03 s; COMPLETE skipped; [Release 46594932094/job142472074840][v15-ai-release] failed Boot. |

Parent `9b32938b` actually pins Infra
`a6cafe0ad46d2886a13a9783b666ee1d0cff3384`, Core `17b82960`,
CLI `b52336ac` and Meltano `01535310`; its CI authenticates these
checkouts. The historical parent
[46398554056/job141778730487][parent-ci] still records
`ModelMetaclass.model_fields` before test collection on `58ce3f1b`,
with Infra `86a6956e`. The newer small parent test population does not
independently explain that historical cause.

AI Hub's historical [46349311906/job141618898845][aihub-ci] on
`b1714282` retains the GNU Make resolution failure and 1 failed,
228 passed, 674 deselected/23.32 s. The case with the same name passes at
`4df8815e`, log 893; unchanged test semantics and causal attribution
were not requalified by this census. Its newer Release failure is
different: `mise lock --global` rejected ruff linux-x64 lock-time
provenance verification at log 490, propagated through `custom.mk:450`
and exited 2. The candidate validation's green inside that Release run
does not clear its failed Boot job.

Parent [#769][parent-pr] is merged, final HEAD
`33fc18f58dff9ea0318cda978a46764951b7846b`, integration commit
`0641b4903353c5f22770945928743ec1e628d389`. That commit has one
parent, `df2e1de764c81bef59099c3b724a438942980c5e`; do not call it
a normal two-parent merge. [HEAD-to-tip comparison][v15-parent769-compare]
is diverged, ahead 7 / behind 25. Its old branch returned 404; the commit
and PR remain readable. The only returned review is COMMENTED
6110325475 on older `58ce3f1b`, not a review of the final HEAD.
Preserve the integrated result and reconcile forward.

Parent [#772][parent-pr772] and [#773][parent-pr773] are closed,
not merged, with auto-merge now null. Their refs still exist at
`a9789a53b9c8c0cebee1a8c711bac6bbb522f8bc` and
`35d2e9d13f3754457b4d7ff265957a796bb35dc8`.
Their closure comments say they were superseded by #769; both review
lists are empty. This is lifecycle evidence, not proof of absorption.
[Comparison #772-to-tip][v15-parent772-compare] is ahead 11 / behind 1;
[#773-to-tip][v15-parent773-compare] is ahead 11 / behind 18.

The 13 member gitlinks from #772 were compared individually with the
actual current parent pins: six are ancestral, DB Oracle is identical,
and six remain divergent, each with two commits outside the current
pin's ancestry: auth, dbt-ldap, dbt-ldif, dbt-oracle, dbt-oracle-wms
and grpc. The #773 comparison covered 31 member pins: seven ancestral
(API, CLI, Core, Infra, LDAP, LDIF, tests), 24 divergent, each with
one commit outside the current pin's ancestry. Of its 30 non-gitlink
changes, 21 match the current blob/removal result and nine differ:
the flext-law and WIP skills, WIP readiness, AGENTS, ADR018, ADR032,
Make/testing guides and the stabilization checkpoint. Difference in
ancestry is not proof of lost functionality; semantic reconciliation
of these differences remains unverified. Neither preserved ref is
qualified for removal.

The observed open-PR census was zero for parent/Core/CLI/Meltano.
AI Hub [#2069][v15-ai-pr] remains open on `wip/aihub-3ohgm`,
HEAD `2ffd138391475b7d1580cc44e210407e47f45301`; preserve its work
and re-read its current reviews and CI when that unit is reached.
The parent also has a separate failed Dependabot root run 46561108705,
whose cause was not investigated here. These units remain serial
follow-up scope; this Infra checkpoint does not start their repairs.

**Current traceability ledger.**

```text
item | command | directory | exit | decisive output | receipt/SHA | file:line
integration | existing make setup/check/tests CI | Infra3256c552 | 0 | 2610passed/113.12s;warnings 0;Ropedc.9;reduced population | 46585641796/142430750748 | CI log:12094,12106;codegen.yaml:337
population | existing make setup/check/tests CI | PR2960 eb201f00 | 0 | 2658passed/177.62s;warnings0;init1.94s/facade1.93s;COMPLETE/FULL skipped | 46644417228/142631728718 | CI log:1754,2341,12227,12230-12231,12249
retirement | GitHub commit/diff read | PR2960 1e37d935 | API success | temporary spans and -raP removed;permanent docs and restored tests retained | 1e37d935,parenteb201f00 | facade_components.py;facade_members.py;source_bases_runtime.py;config/tooling.yaml
retirement-ci | existing make check PRIMARY | PR2960 1e37d935 | 2 | lint2findings;Pyrefly0;tests skipped | 46645382222/142635117249 | CI log:538-548,561
return-cleanup | GitHub commit review | PR2960 a47a7c0a | API success | two direct returns;+2/-4 | a47a7c0a14993bf450ea5140596bb74180e376f5 | tooling.yaml:195-197
cleanup-ci | existing make setup/check/tests CI | PR2960 a47a7c0a | 0 | 2658passed/152.14s;warnings0;init1.84s/facade1.65s;2s;Ropedc.9;COMPLETE/FULL skipped | 46646824376/142640174097 | CI log:466,1788,2367,5905,5908-5909,5919
profile-history | existing CI log read | Infra historical runner | attribution invalid | Python3.13.18;published pstats crosses thread callers | 46356201714/141640755907/f68821b4 | CI log:2454-2457,2566-2567
profile-owner | GitHub CPython source/test reads | python/cpython | API success | shared context and recursion state persist;no new execution | 0d4bd512,ef61ef62 | Modules/_lsprof.c:18-57;test_cprofile.py:32-40
runtime-admission | catalogue and native lock read | Infra3256c552 | API success | compile=false;core:python3.13.18/PBS20261110;binary-change decision pending | 3256c552 | codegen.yaml:276,465-468;mise.lock:290-312
maintenance | existing contract/template read | Infra3256c552 | API success | exact-head native route exists;four outputs;Release projection excluded | 3256c552 | execution-context.md:261-269;infra_maintenance.j2:33-45
release-template | existing CI/Release-plan read | PR2960 2daf41e4 | mixed | 2614passed/172.97s;bootstrap checksum failure;projection P1 open | 46602450904;46602450883 | release.yml.j2:80;PR review4750872092
release-plan-new | existing Release-plan read | PR2960 eb201f00 | success | newer plan passed;does not erase prior failure or publish workflow | 46644417069 | PR2960 current checks
supplier | existing native wheel/full tests | Rope1745c16c | 0 | 53contracts;3530passed56skipped269subtests | 46583849727/142424780699 | CI log:1019,8751
fleet | refs/trees/PR/CI and member compares | FLEXT/AI Hub remote | API success | newer pins preserved;772/773 divergent | parent9b32938b;AIHub4df8815e | parent AGENTS.md:202-211
tracking | connector-only visibility | Beads/OpenViking/coordination/local WIP | unverified | no claim,update,closure or cleanup attested | unverified | AGENTS.md:302-308
```

**Current continuation prompt — revision 1.5.**

```text
Continue a entrega AI Hub/FLEXT autorizada pelo primeiro aceite não comprovado.
Use somente o conector GitHub e feedback CI. Leia o checkpoint 1.5 deste
documento e a continuação Infra #2960; revalide refs, HEADs, reviews e recibos.
Não reabra #2948/#2949/#2950 nem recrie trabalhos já integrados.

Preserve o reparo Release, a restauração dos testes em eb201f00 e a retirada
concorrente de spans/-raP em 1e37d935, filho de eb201f00.
CI 46644417228/job142631728718 em eb201f00 passou 2658 testes/177.62s,
init 1.94s e facade 1.93s, warnings0, ainda com instrumentação.
Revalide a operação sem instrumentação e os gates no novo HEAD documental;
não transfira resultados entre SHAs ou populações.
CI 1e37 falhou em PRIMARY/lint (2 findings); testes/COMPLETE/FULL não
executaram. A limpeza dos dois retornos em a47a7c0a é o parent authored
desta revisão; comprove PRIMARY e a população original no SHA publicado.
As mensagens literais do lint anterior permanecem unverified.
CI 46646824376/job142640174097 em a47a7c0a passou setup/PRIMARY e 2.658
casos em 152,14 s; zero warnings, init 1,84 s e fachada 1,65 s sob 2 s,
sem spans temporários.
Rope continua dc.9; COMPLETE/FULL pulados. Esse verde não qualifica o
novo HEAD documental nem explica causalmente os timeouts anteriores.
Mantenha separados family_flatten, init, facade e cada falha de bootstrap.

O primeiro aceite causal continua aberto: baseline cProfile válido e facade
pública original em 2 s no consumidor instalado, sem mudar semântica/testes.
Perfil f68821b4 é histórico em Python 3.13.18 e inválido para atribuição entre
threads. Nenhum novo perfil foi executado nesta sessão. Spans complementam;
não substituem cProfile. Não restaure o filtro de threads aposentado.

A proposta revisável é corrigir pilha e recursão por PyThreadState no owner
CPython, preservando cProfile/pstats, e qualificar o binário antes da adoção.
Não há patch ou exceção aprovado. A toolchain compile=false/core:python
exige decisão explícita antes de alterar fornecedor/distribuição do binário.

A manutenção nativa existente admite só Makefile, pyproject.toml, uv.lock,
mise.lock; não publica release.yml. Preserve o P1 da projeção Release e os
gates correspondentes. Não crie gatilhos, alargue contratos ou edite
locks/projeções manualmente. Catálogo->geração/check->upg->setup->SHA
instalado->consumidor público permanece obrigatório.

Rope dc-use 1745c16c/dc.11 tem recibos próprios; não é adoção pelo Infra,
que ainda instala 5cc941b0/dc.9. Preserve a prova histórica 9b7bba95/dc.10.
Spans temporários e -raP foram retirados dos owners e da política nativa
em 1e37d935. A projeção Makefile ainda declara -raP: preserve o P3 e gere
pelo escritor canônico, sem edição manual. Preserve a documentação
permanente e comprove a operação sem instrumentação no SHA correspondente.

Conclua esta unidade antes dos pais/membros/AI Hub. Pai #769 já integrado;
#772/#773 fechadas mas refs/conteúdos divergentes exigem reconciliação.
Não declare cleanup, reviews, Beads/OpenViking ou WIP local sem prova real.
Atualize checkpoint/Markdown com recibos posteriores, sem apagar os antigos.
IN PROGRESS até todo escopo integrado, revisado, verde e comprovado na
entrada pública do runtime instalado e no consumidor real.
```

**Preserved revision-bound history — versions 1.0 through 1.4.**
All uses of "current", "open", "pending" and continuation instructions below
refer to their original snapshots. The revision 1.5 checkpoint above is the
current continuation cursor; it does not rewrite their historical receipts.

<!-- checkpoint-v1.5:end -->

**Integration checkpoint after #2953.** The integration branch advanced to
`632828f53a3727a5d457a1050d8c3563b63173fc`. Its [ordinary CI](https://github.com/flext-sh/flext-infra/actions/runs/46454260980/job/141972786738)
passed 2,655 tests in 161.09 s. The installation log records Rope
`1.15.2+dc.9@5cc941b033d49ad710115dd4b2faa352c50b2b7d`, matching the
[authoritative pin](https://github.com/flext-sh/flext-infra/blob/632828f53a3727a5d457a1050d8c3563b63173fc/src/flext_infra/config/codegen.yaml#L337).
The [integration Sonar check](https://github.com/flext-sh/flext-infra/runs/141974193315)
reported Security C and Reliability E against required A. Docs quality passed;
deployment and tag/build/publication were skipped.

The first open consumer acceptance is native adoption of Rope dc.10 followed
by the original two-second facade regeneration with a valid causal profile.
The [lock writer contract](https://github.com/flext-sh/flext-infra/blob/632828f53a3727a5d457a1050d8c3563b63173fc/AGENTS.md#L183-L190)
reserves resolution for `make upg`. The [Make template](https://github.com/flext-sh/flext-infra/blob/632828f53a3727a5d457a1050d8c3563b63173fc/src/flext_infra/templates/project/base/Makefile.j2#L144-L151)
rejects it in approval CI. The current connector exposes job reruns; the
inspected workflow inventory provides no admitted generation-and-upgrade
publication operation. Both branches modified this guide after `046fcaae`;
the integration copy includes a generated TOC. Preserve both histories and
reconcile projections with the native documentation producer. Native tracker
identity and live consumer acceptance remain unverified.

This is a revision-bound handoff requested by the operator. It records observed
source and CI evidence and identifies the next unproven acceptance. It does not
replace Beads, OpenViking, an accepted ADR, or a runtime receipt. Re-read remote
refs, the complete current PR description, checks and reviews before resuming.
The revisions below are the measured baseline before this documentation commit;
the PR records the resulting documentation commit and its own CI.

Revision 1.1 reconciles two concurrent source merges: #2949 merged at
`e6e0a8093abc363f53d92d4a9ca2766c4a500f25`; #2948 incorporated that
base in `0a0d5ff0289c70c10fe9f8cfe11e7c30a4e15c29`, then merged at
**`046fcaae035ede5bc03bd573db66a2223b338084`**. Its parents are
`e6e0a809 + 0a0d5ff0`; tree `e914320d46f5055be93c52ea42d99327f64aa4a4`.
The first handoff commit `a8a01fef8c6575f894b6dad761549c59d32376ae`
and all diagnostic work are preserved. These merges occurred in another
concurrent delivery; this receipt does not equate their Git lifecycle with
completed runtime acceptance.
Only this authored document is updated by revision 1.1; application code,
generated outputs, locks and concurrent histories retain their existing owners.

### 1. Operator mandate and execution boundary

The approved goal remains to finish and integrate all relevant FLEXT WIP, one
delivery at a time, against each repository's integration tip. Preserve concurrent
work and the approved architecture; fix causal owners, migrate affected consumers,
and remove obsolete tracked artifacts only after verifying their consumers.
Integrate a subproject first and update the parent gitlink in a separate commit.

The operator's latest execution choice is **GitHub connector and CI feedback
only**. This handoff was prepared through that route. No local shell, browser
session, alternative runtime, manual lock generation, or generated-file repair
is part of this documentation delivery.

The canonical [13 laws][laws] and [session-preflight][preflight] were read through
the connector. `session-preflight.md:59-72` permits separately authorized Git, PR
and CI evidence when the selected tracker is unavailable, with closure left
open. This permission does not prove tracker identity or waive runtime acceptance.

#### Preflight reconciliation

| Surface                                                     | Observed state                          | Consequence                                                                           |
| ----------------------------------------------------------- | --------------------------------------- | ------------------------------------------------------------------------------------- |
| Remote Git and GitHub PR/CI                                 | Available and queried at the SHAs below | Evidence is revision and scope specific                                               |
| OpenViking `FLEXT SOP DONE` and checkpoint                  | **unverified** through this connector   | Do not claim the preference or checkpoint was updated                                 |
| Beads project, approved plan, active owner and dependencies | **unverified**                          | `flext-qryev` is a recorded historical scope reference, not a fresh claim or closure  |
| Codex coordination inbox and local worktree ownership       | **unverified**                          | Do not infer abandonment, adopt unseen local WIP, or create a competing delivery lane |
| code-review-graph checkout freshness                        | **unverified**                          | Remote Git identity does not substitute for a graph snapshot                          |
| Unsaved, untracked and unpublished local WIP                | **unverified**                          | Remote visibility does not prove local cleanliness or preservation                    |

Earlier local-environment and authentication probes are historical context in
[PR #2942][old-pr]. The current authorized route is connector/CI; do not repeat
those probes or request host access as an automatic prerequisite for remote work.

#### 2. Current source identities

| Scope                                  | Revision or branch                                                                                | State at this snapshot                                                                                                                                      |
| -------------------------------------- | ------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Infra integration                      | `046fcaae035ede5bc03bd573db66a2223b338084`                                                        | #2949 and #2948 merged; temporary diagnostics remain; exact post-merge CI and Docs passed; Sonar failed; final Release validation still running at snapshot |
| Infra #2948                            | Head `0a0d5ff0289c70c10fe9f8cfe11e7c30a4e15c29`; merge `046fcaae035ede5bc03bd573db66a2223b338084` | Closed and merged; normal base merge and initial handoff retained; runtime acceptance remains open                                                          |
| Infra #2948 tree before revision 1.1   | `e914320d46f5055be93c52ea42d99327f64aa4a4`                                                        | Original five diagnostic/documentation paths plus this handoff; integrated `op` retained                                                                    |
| Infra #2949                            | Head `2924e6866341f9015d40a396022c7a5f6d6d8bdc`; merge `e6e0a8093abc363f53d92d4a9ca2766c4a500f25` | Closed and merged; specific projection/consumer acceptance still needs its receipts                                                                         |
| Rope supplier integration `dc-use`     | `9b7bba95d2cc45e89521c7bf688617a866bb4f55`                                                        | Supplier repair integrated and tested as `1.15.2+dc.10`                                                                                                     |
| Rope [PR #72][rope-pr72]               | `bcf75a9ce591788c1d2464f30a11566dc43993c4`                                                        | Separate open WIP; Task Completed Checker failed                                                                                                            |
| Rope still installed by Infra #2948 CI | `5cc941b033d49ad710115dd4b2faa352c50b2b7d`                                                        | `1.15.2+dc.9`; supplier adoption remains pending                                                                                                            |
| FLEXT parent integration               | `764b13f735af4fa968956ff15bbe606301db09b6`                                                        | Parent integration unchanged in this audit                                                                                                                  |
| FLEXT parent [PR #769][parent-pr]      | `58ce3f1b98ba6fc3ecb78fcd744ab92e1d09c10c`                                                        | Existing open continuation; preserve its concurrent Core adoption                                                                                           |

The preceding Infra integration `043a52a0` is the merge of `2c83f6a40f1797698eefcb2fbafbe9b989e6955c`
and `f3b4068be9e9d55505c986a7358295573206d31c`, with tree
`0e87b70a797b00ea26ef14bc60e4a2793d3e7f0f`. It supersedes the older
`38acbeb2` snapshot. [Historical integration commit][infra-integration].
The preceding #2949 merge `e6e0a809` has parents `043a52a0 + 2924e686`
and tree `3eb688304f9ae1f366cbc902fc54e5855bea631b`. The current
[integration `046fcaae`][current-integration] preserves that merge and #2948.
Immediately after those merges, only `0.12.0-dev` was listed remotely;
the documentation PR publishing this revision creates its own delivery branch.
Remote branch cleanup does not establish local WIP cleanliness or final acceptance.

The original diagnostic HEAD `0a345aa8`, before the handoff and normal base
merge, changed only:

- `docs/guides/execution-context.md`;
- `src/flext_infra/_utilities/_rope/source_bases_runtime.py`;
- `src/flext_infra/_utilities/facade_components.py`;
- `src/flext_infra/_utilities/facade_members.py`;
- `src/flext_infra/config/tooling.yaml`.

The regression test remains byte-identical to integration, blob
`07ad2b8df8f181e1a033b940765ee8069a1c0869`. This document adds no runtime repair.
[Candidate comparison][infra-compare].

#### 3. Evidence that is actually proven

| Receipt                                                                                            | Actual revision and population                                            | Result and limit                                                                                                                                                                               |
| -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Current integration CI 46419308271][current-integration-ci], job `141850020212`                   | Integrated `046fcaae`, checkout log 187                                   | Success: 2,655 passed/117.63 s, runtime warnings 0; Rope dc.9 still installed. COMPLETE/FULL skipped.                                                                                          |
| [Current integration Docs 46419308305][current-integration-docs], job `141850020117`               | Integrated `046fcaae`, checkout log 181                                   | Success: `make build` produced wheel/sdist `0.12.3`; lint and Pyrefly 0. Documentation/projection qualification and deployment skipped; no finding against this Markdown was reported.         |
| [Preceding integration CI 46418454485][previous-integration-ci], job `141847101676`                | Integrated `e6e0a809`                                                     | Setup/PRIMARY green; 2,655 passed in 171.24 s, runtime warnings 0; COMPLETE/FULL skipped                                                                                                       |
| [Synced candidate CI 46418971776][synced-candidate-ci], job `141849203765`                         | Head `0a0d5ff0`, after normal base merge                                  | Failure: 1 failed, 1,052 passed/87.06 s; runtime warnings 0. `test_family_flatten.py:118` exceeded 2 s in native Rope parsing through `nesting_cst.py:595`. No documentary cause was reported. |
| [Historical integration CI 46352939432][integration-ci], job `141630352351`                        | Integrated `043a52a0`; ordinary CI                                        | Setup and PRIMARY passed; tests failed: **1 failed, 885 passed in 50.39 s**, exit 2                                                                                                            |
| [Infra candidate CI 46361958505][candidate-ci], job `141658898679`                                 | Head `0a345aa8`; merge preview `c9ef8211534523f2e56d1eb2e5d6f5caeb8a4bb9` | Setup, PRIMARY and **2,655 tests in 154.20 s** passed; zero runtime warnings; COMPLETE/FULL skipped                                                                                            |
| [Rope merge CI 46361578798][rope-ci], job `141657708667`                                           | Integrated `9b7bba95`; built wheel installed outside checkout             | **53 installed-package contracts**, then **3,520 passed, 55 skipped, 267 subtests**; supplier proof only                                                                                       |
| [Preceding integrated Release 46418454758][previous-integration-release], final job `141849225276` | Integrated `e6e0a809`                                                     | Candidate: 2,655 passed/116.62 s. Final: 1 failed, 638 passed/43.64 s, `test_init_command` timeout in Jinja compilation. No version bump; publication skipped.                                 |
| [Infra Release 46352939384][integration-release]                                                   | Triggered by `043a52a0`                                                   | Success in its own validation jobs; COMPLETE/FULL and tag/build/publish skipped; does not erase the separate failed CI                                                                         |
| [Infra Docs 46352939360][integration-docs]                                                         | Integrated `043a52a0`                                                     | Docs quality succeeded; deployment skipped; no transfer to a COMPLETE/FULL or consumer receipt                                                                                                 |

The candidate preview has parents `043a52a0 + 0a345aa8` and the same tree as
the candidate. The nominal test count above comes from the job log.
Artifact `15350442672` was enumerated, not downloaded or inspected in this
handoff audit: 3,098 bytes, API-declared SHA-256
`d33a6610a639f84adf8958e15e64dd29d2d0a421cefb42fc620b070768af7286`.
Do not describe its internal files as independently verified.

The Rope log proves the installed `1.15.2+dc.10` identity, 53 contracts in
0.39 s and the full native test result in 60.16 s. Eleven merge checks
succeeded; the mirror job was skipped. Two upstream pre-commit hook-stage
deprecation notices were emitted. No claim of a wholly warning-free supplier
toolchain or measured Infra speedup follows from that receipt.

The pre-documentation #2948 review state has six `COMMENTED` reviews,
including [review 6107628559][candidate-review] on `0a345aa8`, and
no `APPROVED` review or unresolved inline thread. Release-plan and
Semgrep succeeded; Cubic was neutral because its monthly review quota
was exhausted. A neutral check is not a new independent review. Any
changed HEAD requires evidence and review to be reconciled again.

#### Documentation revision 1.1 CI

The [CI for documentation commit `8003713d`][handoff-v11-ci] ran preview
`dba9f30e7abc141fddd2ecb610009eac7be09312`, merging that HEAD with
`046fcaae`. Setup and PRIMARY passed; tests reported **1 failed,
600 passed in 42.95 s**, runtime warnings 0, with the original population
of 2,655 cases and three workers. `test_init_command` exceeded two seconds.
The generation log completed publication before the timeout reached
`tm.that(result, eq=0)` and its `ThatParams.model_fields` access
(log 1733–1767). That interruption is not a measured cumulative hotspot.
No finding against the Markdown was reported. COMPLETE/FULL were skipped.

This result belongs to revision 1.1's exact commit. Revision 1.2 corrects
two remaining temporal references and incorporates these terminal receipts.
Its own publication SHA and CI verdict are recorded in the continuation PR;
the preceding CI is not transferred to the changed HEAD.

#### 4. First causal boundary still open: facade regeneration

The first red ordinary gate recorded on the preceding integration `043a52a0` is:

```text
tests/unit/codegen/test_facade_provider_removal.py
::TestsFlextInfraFacadeProviderRemoval
::test_removed_provider_leaves_the_regenerated_facade
Failed: Timeout (>2.0s) from pytest-timeout
```

The test calls the public `u.Infra.facade_component_source` entry point.
In the integrated failing run, the interruption reached
`protected_edit_linting.py:580/893` during a Ruff pass and thread startup in
the CLI consumer. The interrupted stack is not proof of the dominant
cumulative cost. The original two-second call budget, assertions, selection
and failure propagation remain binding. [Public regression][facade-test].

Current #2948 diagnostics expose inclusive wall intervals:

| Measured operation                                                       |                        Interval |
| ------------------------------------------------------------------------ | ------------------------------: |
| Rewrites                                                                 |                         0.348 s |
| Initializers                                                             |                         0.002 s |
| Planning                                                                 |                         1.130 s |
| First TypedDict query, inside planning                                   |                         0.681 s |
| Public `flext_core.p.ModelType` binding, inside planning                 |                         0.341 s |
| Preparation / receiver / strict C3 / declaration election inside binding | 0.004 / 0.029 / 0.273 / 0.035 s |
| Normalization                                                            |                         0.036 s |
| Final ordering                                                           |                         0.014 s |

These spans include instrumentation and scheduling costs. Nested spans must
not be added to their parents, and variation across runs is not a controlled
speedup. The older cProfile caller graph crossed unrelated threads and did
not qualify a cumulative hotspot ranking. Its capture and failed attribution
are retained in the PR history; do not reuse that ranking as causal proof.

Earlier `test_init_command` timeouts also remain part of the regression
history. A later pass does not establish why an earlier timeout occurred.
Do not increase budgets, omit work, alter workers or markers, replace
strict C3, or use a private provider to make this case pass.

#### 5. Supplier repair and exact adoption boundary

[Rope #70][rope-pr70] integrated the supplier correction, and
[Rope #71][rope-pr71] corrected the invalid profile attribution and
integrated at `9b7bba95`. The public index still completes all bodies;
header bindings, function-scope preparation and assignment-expression
ordering remain preserved according to the reviewed supplier delivery.

The Infra setup log still installs `1.15.2+dc.9` at `5cc941b0`.
Consequently, the earlier green diagnostic CI cannot prove the effect of
the new supplier in the real Infra consumer.

| Responsibility                         | Existing owner                                                    |
| -------------------------------------- | ----------------------------------------------------------------- |
| Supplier revision declaration          | `src/flext_infra/config/codegen.yaml:327-337`                     |
| Projection into distribution metadata  | Existing native generation/check                                  |
| Resolution and native lock publication | `make upg`                                                        |
| Installation from committed locks      | `make setup`                                                      |
| Installed-source and consumer proof    | Original public facade operation and existing CI/runtime receipts |

The prepared catalogue proposal remains **unapplied**:

```diff
- rope @ git+https://github.com/marlon-costa-dc/rope.git@5cc941b033d49ad710115dd4b2faa352c50b2b7d
+ rope @ git+https://github.com/marlon-costa-dc/rope.git@9b7bba95d2cc45e89521c7bf688617a866bb4f55
```

A standalone pin edit would leave generated distribution metadata and
`uv.lock` selecting the old supplier. The required output is a coherent
catalogue, generated metadata and native lock, produced by their declared
writers on the active continuation PR after the already integrated #2948. [Declaration][pin-owner];
[supplier-consumer contract][supplier-contract];
[native writer authority][infra-agents].

#### Measurement admission still requires a decision

The requested use of native stage latency and call counts in place of the
required cProfile causal baseline has **not been explicitly approved in
this conversation**. [Parent AGENTS.md:92–94][profiling-admission] and
[performance-profiling.md:20–31][profiling-standard] remain the deciding
authority. Complementary wall spans do not silently replace that admission
criterion. The operator's request to save status and provide a prompt
authorizes this handoff, not a rule or agreed-architecture exception.

The earlier capture
`route-49ff338793c448718f756ccb59d6f830.pstats`, SHA-256
`f68821b406d65f0ac30a885df9e3fd4682f076a379c9c2cf6269bb5fc6abc135`,
is retained as historical diagnostic evidence. Its cross-thread caller
ranking must not be reused for causal cost attribution. `partial=False`
describes capture publication, not completion of the tested public operation.
Preserve the permanent `execution-context.md` correction at `8ef9d981`
when removing temporary spans; do not resurrect the retired thread filter.

##### Execution capability still missing

The authored Make template selects approval context in GitHub Actions and
explicitly rejects `upg` and internal upgrade goals. Ordinary CI consumes
committed frozen locks and does not publish generation-and-upgrade changes.
[Make admission contract][make-admission].

The exposed GitHub connector has repository mutations, reads and reruns,
but no native command execution, workflow dispatch or branch-ref deletion.
A rerun does not accept a new revision or inputs. Do not manufacture
projections/locks, clear CI indicators, or alter generated workflows to
evade this boundary.

Adding a maintenance execution/publication route would change the admitted
execution contract and requires an explicit operator decision. This
documentation request does not approve that architecture change.

#### 6. COMPLETE, FULL, harness and Sonar

| Open gate                         | Current evidence and required continuation                                                                                                            |
| --------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| COMPLETE/format                   | Not proved on the current candidate or integration; `workflow_dispatch(full_check=true)` selects the existing `make check-full`                       |
| FULL                              | Same dispatch selects `make tests-full` after prior success; not part of ordinary push/PR CI                                                          |
| Harness                           | Public `make tests-harness` remains separate; current workflows do not invoke it                                                                      |
| Local generation convergence      | CI verify-only success does not prove two native local generation passes with no changes                                                              |
| Integrated SonarCloud             | Current check `141851944373` on `046fcaae` failed: Reliability E and Security C where A is required; prior check `141848257403` belongs to `e6e0a809` |
| Final published/installed runtime | No current receipt proves the whole delivery in the agreed real consumer                                                                              |

The latest recorded FULL dispatch is still
[run 46296681511][historical-full], at
`bd898497b64a55dad06f20cbda75c31f875525db`, with failure. It is
historical evidence, not qualification of `043a52a0` or `0a345aa8`.
The older nested-protocol/external-owner corrections and formatting repairs
remain subject to their actual applicable populations and consumer proof.

Workflow authority is `.github/workflows/ci.yml:15-21,167-180`; the
authored FULL condition is `.github/ci-custom-post-steps.yml:4-6`.
COMPLETE in CI covers the declared CI partition. FULL does not include
every remote harness case. The nominal `check-full-native` scenario belongs
to the slow/remote harness module, so a green aggregate without its actual
execution is insufficient. [Current workflow][ci-contract].

The completed diagnostic PR's green Sonar result covers that PR scope.
Current integration `046fcaae` also has a failed Sonar check. Each new
documentation candidate needs its own feedback; a changed SHA alone does
not clear an unresolved finding. The GitHub result exposes ratings
without individual findings; an earlier check also had zero file
annotations. There is no corresponding Sonar Actions job in the inspected
revision. Obtain actual findings through an authorized feedback surface
before selecting a causal source repair; do not introduce exclusions or
claim a fix from a changed rating alone.

#### 7. Other preserved WIP and parent adoption

##### Infra PR #2949

[PR #2949][beads-pr] is now **closed and merged** at `e6e0a809`, with
its single-line candidate `2924e686` preserved as the second parent.
It adds the missing `op` type to the authored Gas City custom-type catalogue.
The existing renderer combines and deduplicates project and required types;
no second renderer is needed. Its body still contains historical WIP text;
the observed merged state takes precedence for Git lifecycle status.

[CI 46358646220][beads-ci], job `141648521640`, passed setup, PRIMARY
and **2,655 tests in 124.89 s**, with zero runtime warnings, on preview
`e7556167138ce5d60fd1f50eca54d650aaf8e3c6`. COMPLETE/FULL were skipped.
The entire `test_codegen_beads_projection.py` module is slow; zero cases
from that module executed in the ordinary run. Projection qualification,
installed-consumer adoption, two-pass convergence and native store checks
remain open. The merge alone does not prove those acceptance criteria.
Read the new integration's CI and preserve this contribution already incorporated
into #2948; do not reopen or recreate the completed source merge.

#### Rope PR #72

[Rope #72][rope-pr72] remains open on
`chore/native-hook-upgrades-20261130@bcf75a9ce591788c1d2464f30a11566dc43993c4`,
against `dc-use@9b7bba95`. It is separate from the integrated #70/#71 delivery.
The PR's Make, matrix, Black and native hook-upgrade checks are green.
Task Completed Checker `141720965013` is **failure**, with
`Some tasks are uncompleted!`; the PR records remaining warnings in its
checker supplier. Its hook-upgrade workflow belongs to Rope; it does not
provide the missing Infra catalogue/lock execution route. Preserve this work
and its own acceptance instead of
treating #70/#71 integration as its closure.

##### Parent FLEXT PR #769

The parent candidate advanced independently with Core adoption. Preserve
that work; do not overwrite it with the earlier `e43bdb18` snapshot.

| Parent pin    | Integration `764b13f7`                     | Candidate `58ce3f1b`                       |
| ------------- | ------------------------------------------ | ------------------------------------------ |
| `flext-infra` | `54bc8c42a91fc5089d3643be9b1ab32f0f3a819d` | `86a6956e9e449912b0fd8259204ebe3f1bf0fc48` |
| `flext-core`  | `778ec9d91119c01c20ae426fdb302ed0406252c2` | `da123f2d0b87cdca92bd06afc0c1c9a25be59c89` |
| `flext-cli`   | `bc939aba4ea2a328d635f5d00f5caea71e2e4898` | `546f3467cdb41de479ac26a21b50d4d736f07bb6` |

Neither parent Infra pin names the current Infra integration. Update that
gitlink in a separate parent commit only after child qualification and
integration. Reconcile parent source, locks and exact-head CI through
their existing owners; changing a gitlink alone does not prove the new
distribution is installed. [Parent PR][parent-pr].

The current parent [CI 46398554056 / job 141778730487][parent-ci]
failed on preview `c86e5ea944add777724e646e8762f42a0456935f`, whose
parents are `764b13f7 + 58ce3f1b` and whose tree equals the candidate's
`bc75a86678cb8bb93cfa5f7683996248e4ce1647`. Setup and check passed;
test selection failed before the cases with `outcome=collection_failed`.

```text
_utilities/pytest_config_dependencies.py:73 -> :139 -> :177
for name in type(node).model_fields
AttributeError: type object 'ModelMetaclass' has no attribute 'model_fields'
make tests: exit 2
```

The log authenticates Core `da123f2d` and Infra `86a6956e`. The PR
reports an observer correction in newer integrated Infra; this handoff
does not establish that correction in the parent consumer while it still
installs the older pin. The parent history also records #772 with
13 gitlinks and seven divergent histories not yet absorbed. That census
is a preserved report, **not independently revalidated** here, and
does not authorize deleting those refs. [Parent #772][parent-pr772] remains
open at `a9789a53b9c8c0cebee1a8c711bac6bbb522f8bc` on
`wip/rig-merge-repair-tip-20261129`.

The current #769 PR review `6110325475` is `COMMENTED`, not merge approval.
Its PR Sonar, Semgrep, conflict-markers and release-plan are green, while
parent integration Sonar check `141136234284` remains failed. Keep the
parent integration receipt distinct from its PR checks.

##### Core and CLI supplier status

- [Core #838][core-pr] is integrated at
  `da123f2d0b87cdca92bd06afc0c1c9a25be59c89`, still the observed
  Core integration tip. [CI 46396608414 / job 141772119360][core-ci]
  passed setup, PRIMARY and **2,460 tests / 11 deselected / 32.94 s**.
  [Docs 46396608383 / job 141772118850][core-docs] built wheel and
  sdist `0.12.1`, built MkDocs, and passed PRIMARY. FULL and actual
  release/Pages publication are not proved by those build jobs. The
  new Core pin is present in the parent candidate, not its integration.
- [CLI #477][cli-pr] is integrated at
  `dc096f6248662dc33efcccda2cd3e906342e5a3b`, still the observed
  CLI integration tip. [CI 46293697662 / job 141442799203][cli-ci]
  passed setup/check and the nominal run of **1,329 tests /
  65 deselected / 30.43 s**. Two `make tests` steps succeeded; do
  not sum their populations without independent evidence. The parent
  candidate still pins `546f3467`, so this is supplier evidence only.

##### Meltano #210: integrated source, Docs still red

[Meltano #210][meltano-pr] is **closed and merged**, despite a stale
opening paragraph in its body saying it remains open. Its preserved
head is `cb604577792e1d191eb0f8ad5678425ec7f601c7`; merge and observed
`0.12.0-dev` tip are `01535310ace11a1cd9d9c51090afab667293ade6`.

[CI 46336426094 / job 141577701912][meltano-ci] passed setup,
PRIMARY and **167 tests / 15 deselected / 3.09 s** after the merge.
[Docs 46336426004 / job 141577701809][meltano-docs] failed first at:

```text
Run make gen
make: *** No rule to make target 'gen'. Stop.
Process completed with exit code 2.
```

Subsequent build/check steps were skipped. The later missing
`audit-summary.json` upload is a secondary error, not the first cause.
Repair the actual workflow/template/Make contract through its owners
when that serial delivery is reached; no manual generated adaptation
or completed Meltano delivery is claimed here.

##### AI Hub #2001: integrated, newer integration still has a failing test

[AI Hub #2001][aihub-pr] is **closed and merged** into `dev` at
`7e740849f87dd54165f05b30d113ddba9f3bb7ac`, preserving head
`5d89205bfa46c58a7b1c734d0714d66f290a3924`. The observed integration
has since advanced to `b171428226bec459e070922ee945fac5d959c43e`.
Do not report the old #2001 Pyrefly findings as the current verdict.

[Current CI 46349311906 / job 141618898845][aihub-ci] passed setup
and PRIMARY, then reported **1 failed / 228 passed / 674 deselected /
23.32 s**, zero runtime warnings, exit 2. The failing case is:

```text
tests/unit/test_aihub_dependency_provenance_policy.py
::TestsAiHubDependencyProvenancePolicy
::test_make_runtime_excludes_flext_checkout_pythonpaths
AssertionError: Makefile:124: *** Cannot resolve physical GNU Make executable: make. Stop.
```

This is the observed failure, not an isolated environmental diagnosis.
[Release 46349312013][aihub-release] also failed. Later lanes
PRs #2010/#2011/#2012 are mentioned in the preserved checkpoint but were
not reconciled in this bounded handoff audit; their current state is
**unverified**.

##### Remaining fleet visibility

The original mandate still includes the wider FLEXT WIP census, Beads
revalidation, unsaved/untracked changes and tracked-artifact cleanup.
This connector audit does not establish that all repositories, worktrees
or local buffers are clean. Preserve unknown work and reconcile each
remaining lane when its dependency-ordered delivery is reached. No
omitted repository or local buffer is implicitly complete or deletable.

#### Additional concurrent work and preservation evidence

Revision 1.3 preserves the complete preceding document at
`89546c1cb9d510de944417f2d50252ad50d55d66`. The final parent census
returned three open PRs:

### 769 at `58ce3f1b98ba6fc3ecb78fcd744ab92e1d09c10c`

### 772 at `a9789a53b9c8c0cebee1a8c711bac6bbb522f8bc`, and

[#773][parent-pr773] at `35d2e9d13f3754457b4d7ff265957a796bb35dc8`.
All target `764b13f735af4fa968956ff15bbe606301db09b6`.

### 772 and #773 are ready with auto-merge enabled; #769 has no auto-merge

### 773 was created at 2026-11-30T12:31:18Z, branch `wip/flext-5dbxq.1`

title `Wip/flext 5dbxq.1`, with no body returned. Its unique source intent
and acceptance remain **unverified**. Preserve and reconcile the contributions;
this census does not authorize dropping a ref or changing an auto-merge setting.

AI Hub still has `dev@b171428226bec459e070922ee945fac5d959c43e` and
zero open PRs in the observed census. This does not close its failed CI.
The historical 31-member preservation capture belongs to
`1ab11c229da7f207a96b35882d8ef38218e01a34`; it is not a current census.
Oracle object `8b41e546cce1df1e16e4c64e6e88b6c37da49930` remains
unverified here. Historical 404/422 responses do not prove present loss;
the current parent CI checked out Oracle
`923ad38fa98cf84edad58cecae1f70c94e177d8a`.

Rope #70 and #71 delivery tips `f5634e38` and `499cfa27` remain
present and fully ancestral to `9b7bba95`, respectively three and one
commits behind, with no unique commits reported. No deletion is claimed.
The 29 observed Rope branches are not all adjudicated for removal.
Historical refs remain subject to their dependent locks and fork policy.
Native `ai-hub wip` help/status/doctor/clean were not executed through this
connector. Local law identity, worktrees and unpublished WIP remain unverified.

The authored handoff also needs native documentation convergence:
`_utilities/_docs/contract.py:117–144,213–229` owns its TOC,
`_utilities/_docs/fix.py:164–166` invokes it, and
`_utilities/_docs/generate_project.py:130–183` generates the guide index.
No generated TOC or index was synthesized manually. PRIMARY alone does not
prove complete formatting or two native generations with zero byte changes.

An earlier documentation proposal, object
`3f99ddac46225ead3d346a4ff86ad061b220a6d1`, was created from
`0a0d5ff0`. Its conditional publication returned a connector error;
readback showed #2948 already merged and its branch removed. It was never
attached to a branch or PR. The existing #2950 and this forward update
supersede it; no runtime work was discarded or retired branch recreated.

#### 8. Historical receipts that must not become current proof

| Historical milestone          | Evidence retained                                                                                 | Present limitation                                                                                              |
| ----------------------------- | ------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| Infra #2939                   | Merge `ef4af4c67eab5181c508536f29615e7b6a58ffdf`; head `1160986dae78945f4fbe943918c87ed72d8c48f7` | Source integrated; later revisions and acceptance still need their own receipts                                 |
| Infra #2944                   | Merge `d686ae63577fe34644afaf4d1e2bfdb2469f2e89`; CI `46339366300`, 2,655 tests passed            | COMPLETE/FULL skipped; not current integration                                                                  |
| Infra #2942                   | Merge `38acbeb23316ddcf9e26a6a162bbcdefacca7be3`; CI `46341120142`, 2,655 tests passed            | Current source advanced beyond this merge; branch Sonar was red                                                 |
| Infra #2945/#2947/#2946       | History advances from `38acbeb2` to `043a52a0`; final merge #2946                                 | The historical `043a52a0` ordinary gate failed with the facade timeout; later revisions have their own receipts |
| FULL dispatch                 | `46296681511` at `bd898497`; three failures in the recorded full population                       | No later current FULL receipt found                                                                             |
| Historical atomic read ESTALE | Failure at `dde63836`, followed by a green retry and later passes                                 | A green repeat alone did not establish the original writer or cause; do not claim a causal repair from it       |
| Earlier cleanup census        | Removal/adoption receipts are retained in the prior PR histories                                  | No fresh fleet-wide/local-WIP cleanup census was executed for this handoff                                      |

Current receipts supersede old status assertions only for the revision,
scope and consumer they actually cover. The earlier
[#2942 connector checkpoint][old-pr] remains useful history but is not
the current integration baseline.

##### 9. Ordered continuation and acceptance

The lifecycle remains `make setup`, planned `make upg` for dependency/lock
advancement, `make check`, `make build` and `make tests`, with
`make check-full` / `make tests-full` on explicit demand and the separate
harness when its acceptance is selected. Use `make mod` only for an
explicitly planned structural rewrite. Configuration, generated outputs,
documentation and CI must continue to follow their existing owners.

1. Reconcile the current Infra tip, #2948 head, #2949, parent #769 and
   supplier `dc-use`, including concurrent changes, reviews and CI. Restore
   the selected tracker/memory context when that capability is available;
   otherwise keep its state explicitly unverified.
2. Continue the original facade-timeout repair from the integrated #2948
   history on the existing active continuation lane, or one new unit if none
   exists. Do not reopen or rewrite the merged PR. Keep the cProfile
   substitution decision explicit before any optimization that relies on it.
   The supplier
   change is already integrated; the missing consumer output is the
   coherent catalogue, generated metadata and native lock, produced by
   admitted writers. If the existing execution contract cannot produce
   it through the selected connector, report the exact missing capability
   or operator decision without inventing an alternate execution path.
3. Install through `make setup`, authenticate the actual Rope Git SHA and
   version, and run the original public consumer under unchanged
   semantics and timing budgets. If it still fails, diagnose that measured
   owner; do not presume the supplier change is sufficient.
4. Remove all temporary wall spans and temporary `-raP` in a forward
   commit, preserving compatible concurrent work and the original test.
   Revalidate the uninstrumented operation and exact-head required CI.
5. Execute the applicable COMPLETE, FULL and separate harness acceptance
   through their canonical entries. Preserve nominal case execution and
   revision-bound receipts; do not count skipped populations as green.
6. Resolve the integrated Sonar findings from their actual diagnostics.
   Finish required review/conversation handling on each new repair head,
   integrate with normal merge history, then validate the resulting SHA
   and real installed consumer. The already completed #2948 merge does
   not establish retirement of its diagnostics or adoption of Rope dc.10.
7. Qualify the remaining #2949 acceptance serially on its integrated
   revision, including slow projection cases, generated publication and
   consumer/store acceptance. Do not repeat its already completed merge.
8. Adopt qualified child SHAs in parent #769 through separate gitlink
   commits and the parent's native lock/installation lifecycle. Preserve
   the existing Core adoption and repair the parent's own first red gate.
9. Reconcile all remaining scoped WIP and Beads. Remove obsolete tracked
   files only after consumer verification, fix ignore owners, and retire
   branches/worktrees only after publication and ancestry checks.
10. Close Beads and declare DONE only when the complete agreed scope
    meets its integrated runtime acceptance. A handoff publication or a
    green diagnostic run is not that closure.

###### 10. Traceability ledger

```text
item | command | directory | exit | decisive output | receipt/SHA | file:line
authority | GitHub fetch canonical law/preflight | datacosmos-br/agents remote | API success | 13 laws read; connector evidence allowed; tracker closure open | b196c66c | commands/governance/session-preflight.md:59-72
identity | GitHub refs/PR/compare/tree reads | flext-sh/flext-infra remote | API success | integration043a52a0; candidate0a345aa8;10ahead0behind5paths | #2948/043a52a0/0a345aa8 | AGENTS.md:121-126
integration | make setup/check PRIMARY/tests via CI | Infra runner /043a52a0 | 2 | setup/PRIMARY green;facade timeout>2s;1failed885passed | 46352939432/141630352351 | tests/unit/codegen/test_facade_provider_removal.py:39
diagnostic | make setup/check PRIMARY/tests via CI | Infra PR2948 previewc9ef8211 | 0 | 2655passed;oldRopedc.9;COMPLETE/FULLskipped | 46361958505/141658898679 | src/flext_infra/_utilities/_rope/source_bases_runtime.py:192-231
supplier | native Make + installed-wheel contracts | Rope dc-use/isolated wheel | 0 | 53contracts;3520passed55skipped267subtests;2hookwarnings | 46361578798/141657708667/9b7bba95 | supplier CI job log
adoption | catalogue/generation/upg/setup | historical Infra PR2948 | not executed | proposal prepared;writer route unavailable;installed supplier unchanged | 0a345aa8/5cc941b0 | Makefile.j2:135-150;execution-context.md:4069-4075
full | GitHub dispatch inventory and workflow read | flext-sh/flext-infra remote | API success | latest dispatch historical;no current COMPLETE/FULL/harness proof | 46296681511/bd898497 | .github/workflows/ci.yml:167-180
sonar | GitHub check-runs read | Infra integration043a52a0 | failure | ReliabilityE;SecurityC;causal findings unverified | check141631165263/043a52a0 | .sonarcloud.properties:6
handoff | update Markdown via connector | docs after merged PR2948 | recorded in PR | one doc path;source merges preserved;runtime open | new commit+CI in PR | operator;AGENTS.md:121-126,275-312
```

###### 11. Continuation prompt

Copy the following prompt with the current PR and document links. Reconcile
new remote facts before applying this snapshot.

```text
Atue como Lead Architect da entrega AI Hub/FLEXT já autorizada.

Use exclusivamente o conector GitHub e o feedback do CI.
Leia primeiro o Markdown docs/guides/flext-wip-status-2026-11-30.md
na PR https://github.com/flext-sh/flext-infra/pull/2950, revisão 1.3,
e o histórico completo da PR
https://github.com/flext-sh/flext-infra/pull/2948, agora integrada.
Preserve o escopo, as decisões e todo WIP.

Revalide as tips e os HEADs antes de alterar qualquer coisa.
Baseline atualizado: Infra 046fcaae, merge já concluído da PR #2948;
ela incorporou o merge e6e0a809 da PR #2949 por merge normal em 0a0d5ff0.
Ambas estão fechadas e integradas; preserve essa história e trabalhe
na PR #2950 ou na continuação ativa identificada.
O diagnóstico anterior 0a345aa8 tinha CI verde; o documento inicial
está em a8a01fef. A revisão 1.1 em 8003713d teve setup/PRIMARY verdes,
mas CI falhou em test_init_command: 1 falha, 600 aprovados/42,95 s.
Leia o SHA e CI da revisão 1.3 na PR; não transfira recibos entre SHAs.
Rope dc-use 9b7bba95/dc.10 já integrado, mas o último consumidor
comprovado ainda instala 5cc941b0/dc.9.

Retome pelo primeiro aceite não comprovado: corrigir o timeout do caso
test_removed_provider_leaves_the_regenerated_facade pelo proprietário causal,
adotar o fornecedor através do catálogo/geração/make upg/make setup e
comprovar o SHA realmente instalado no consumidor.

O pedido de salvar o status não aprovou substituir o cProfile obrigatório
por medições de latência/contagens. Preserve essa decisão pendente,
conforme AGENTS.md do pai:92–94 e performance-profiling.md:20–31.
Spans complementares não são dispensa; o perfil cumulativo cruzado é inválido
para atribuição causal. Não restaure o filtro de threads aposentado.

O diagnóstico já foi integrado por outra atuação; isso não prova o reparo.
Corrija para frente sem desfazer o merge. Preserve o limite de dois
segundos, o teste original, os contratos públicos, a direção c→t→p→m→u,
C3 estrito e propagação dos erros. Retire os spans temporários e -raP
antes da validação final. Não altere locks ou projeções manualmente.

O CI ordinário é aprovação com locks congelados e proíbe upg.
O conector auditado não expõe execução nativa nem workflow_dispatch.
Confira se essas capacidades mudaram. Não invente um transporte, flags
de bypass ou gatilhos para contornar o contrato. Qualquer nova rota de
manutenção requer decisão explícita sobre essa mudança de arquitetura.

Mantenha abertos COMPLETE/FULL, harness, Sonar integrado e prova pública
do runtime até existirem recibos atuais. Rerun de SHA antigo, população
pulada, verde do fornecedor ou verde do PR não provam a integração.

Preserve a contribuição já integrada da PR #2949 e qualifique seu aceite
específico ainda sem recibo; não repita seu merge. Preserve também Rope
PR #72 em bcf75a9c, pai #769 em 58ce3f1b, #772 em a9789a53 e
#773 em 35d2e9d1. #772 e #773 tinham auto-merge ativo; reconcilie o
conteúdo antes de integrar, sem presumir absorção. AI Hub dev b1714282
tem zero PRs abertas, mas CI vermelho por resolução de GNU Make.
O pai falha na coleta por ModelMetaclass.model_fields. Preserve cada
recibo distinto dos timeouts de init/family_flatten e seu SHA.
Conclua uma entrega por vez.
Integre o filho qualificado primeiro e atualize o gitlink do pai em
commit separado. Não descarte WIP local desconhecido nem declare Beads
ou OpenViking atualizados sem acesso e confirmação reais.

Antes da primeira modificação, publique exatamente Done, Missing,
Exact Next Step, Red Gates e Risk. Registre ações como
item | command | directory | exit | decisive output | receipt/SHA | file:line.
Use unverified para evidência ausente. Atualize o registro da PR e o
documento quando houver mudança material, preservando a história.
Declare DONE apenas após todo o aceite integrado; até lá, IN PROGRESS.
```

###### 12. Revision history

| Version | Date       | Author                   | Change                                                                                                                                                                                                                                                         |
| ------- | ---------- | ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.0     | 2026-11-30 | Marlon Costa, Datacosmos | Consolidated current integration, diagnostic, supplier and parent evidence; preserved historical scope and executable continuation cursor                                                                                                                      |
| 1.1     | 2026-11-30 | Marlon Costa, Datacosmos | Reconciled concurrent #2949/#2948 integration and normal base merge; preserved Rope #72 and parent #772; recorded the unapproved cProfile substitution and exact new CI boundaries                                                                             |
| 1.2     | 2026-11-30 | Marlon Costa, Datacosmos | Qualified two historical references; recorded terminal integration CI/Sonar and the documentation revision 1.1 timeout without transferring results to a new HEAD                                                                                              |
| 1.3     | 2026-11-30 | Marlon Costa, Datacosmos | Preserved concurrent documentation; added parent #773 and auto-merge risks, historical preservation and cleanup evidence, native document convergence and the refreshed continuation prompt                                                                    |
| 1.4     | 2026-11-30 | Codex                    | Recorded #2953 integration CI, installed Rope identity, Sonar and maintenance admission.                                                                                                                                                                       |
| 1.5     | 2026-12-01 | Marlon Costa, Datacosmos | Reconciled Infra/Release/fleet receipts and concurrent population/diagnostic retirement; preserved history; recorded the native cProfile/toolchain decision, maintenance boundary and current continuation.                                                    |
| 1.6     | 2026-12-06 | Marlon Costa, Datacosmos | Preserved the concurrent profiling repair and compatibility retirement; recorded exact RED, cancelled and green receipts, installed dc.11, parent ancestry, remaining original acceptance and current continuation.                                            |
| 1.7     | 2026-12-06 | Marlon Costa, Datacosmos | Preserved the four-case green and direct-consumer RED; extended the existing Result failure boundary; clarified integration tip versus delivery HEAD and refreshed continuation.                                                                               |
| 1.8     | 2026-12-06 | Marlon Costa, Datacosmos | Recorded qualified and integrated profiling source, preserved cancelled runs and independent Git timeout, and bounded the next parent adoption without transferring causal proof.                                                                              |
| 1.8     | 2026-12-06 | Marlon Costa, Datacosmos | Recorded native Rope tip adoption and exact consumer receipts; restored selection of the two original acceptances without raising their budget; preserved #3034/XLSX and the red Core, profiling and projection gates.                                         |
| 1.9     | 2026-12-06 | Marlon Costa, Datacosmos | Reconciled both revision 1.8 branches, preserved integrated #3043/#3046 and native outputs, recorded original consumer and CLI cause receipts, and retained the Core/Infra quality and profiling/projection gates.                                             |
| 1.10    | 2026-12-06 | Marlon Costa, Datacosmos | Recorded the qualified population and native CLI adoption, preserved the original maintenance commit/Mise warning and concurrent #3048, and kept final consumer and integrated quality gates explicit.                                                         |
| 1.11    | 2026-12-06 | Marlon Costa, Datacosmos | Recorded qualified3643, integrated Rope2973 and native CLIbef2 adoption; preserved all source/test populations, original producer ancestry and explicit Mise/Core/Infra/profiling/publication gates.                                                           |
| 1.12    | 2026-12-07 | Marlon Costa, Datacosmos | Revalidated the supplier and c05 consumer; incorporated the newly integrated #3047 cleanup and its complete history into native Rope adoption, preserving tests, locks and all historical receipts. New composition CI pending; publication gates remain open. |
| 1.13    | 2026-12-07 | Marlon Costa, Datacosmos | Recorded the successful composed consumer at b528 and unchanged 2,627-case population; reconciled completed diagnostic retirement and current integrated Sonar/Mise gates.                                                                                     |
| 1.14    | 2026-12-07 | Marlon Costa, Datacosmos | Recorded public Sonar triage, the infeasible profiler trace, Core access limits and renewed native Mise evidence; preserved Rope qualification and all publication gates.                                                                                      |

[old-pr]: https://github.com/flext-sh/flext-infra/pull/2942
[parent-pr]: https://github.com/flext-sh/flext/pull/769
[beads-pr]: https://github.com/flext-sh/flext-infra/pull/2949
[laws]: https://github.com/datacosmos-br/agents/blob/b196c66c57cc4001fd0765448d27d1bff9d931eb/rules/law.md
[preflight]: https://github.com/datacosmos-br/agents/blob/b196c66c57cc4001fd0765448d27d1bff9d931eb/commands/governance/session-preflight.md#L59
[infra-integration]: https://github.com/flext-sh/flext-infra/commit/043a52a034b65986df7bfffee4ead26cee8b33a3
[infra-compare]: https://github.com/flext-sh/flext-infra/compare/043a52a034b65986df7bfffee4ead26cee8b33a3...0a345aa88c47a5ac6d4850421203632cf188eeab
[integration-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46352939432/job/141630352351
[candidate-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46361958505/job/141658898679
[integration-release]: https://github.com/flext-sh/flext-infra/actions/runs/46352939384
[integration-docs]: https://github.com/flext-sh/flext-infra/actions/runs/46352939360
[rope-ci]: https://github.com/marlon-costa-dc/rope/actions/runs/46361578798/job/141657708667
[rope-pr70]: https://github.com/marlon-costa-dc/rope/pull/70
[rope-pr71]: https://github.com/marlon-costa-dc/rope/pull/71
[facade-test]: https://github.com/flext-sh/flext-infra/blob/043a52a034b65986df7bfffee4ead26cee8b33a3/tests/unit/codegen/test_facade_provider_removal.py#L39
[pin-owner]: https://github.com/flext-sh/flext-infra/blob/0a345aa88c47a5ac6d4850421203632cf188eeab/src/flext_infra/config/codegen.yaml#L327
[supplier-contract]: https://github.com/flext-sh/flext-infra/blob/0a345aa88c47a5ac6d4850421203632cf188eeab/docs/guides/execution-context.md#L4069
[infra-agents]: https://github.com/flext-sh/flext-infra/blob/0a345aa88c47a5ac6d4850421203632cf188eeab/AGENTS.md#L183
[make-admission]: https://github.com/flext-sh/flext-infra/blob/0a345aa88c47a5ac6d4850421203632cf188eeab/src/flext_infra/templates/project/base/Makefile.j2#L135
[ci-contract]: https://github.com/flext-sh/flext-infra/blob/0a345aa88c47a5ac6d4850421203632cf188eeab/.github/workflows/ci.yml#L167
[historical-full]: https://github.com/flext-sh/flext-infra/actions/runs/46296681511
[beads-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46358646220/job/141648521640
[parent-ci]: https://github.com/flext-sh/flext/actions/runs/46398554056/job/141778730487
[core-pr]: https://github.com/flext-sh/flext-core/pull/838
[core-ci]: https://github.com/flext-sh/flext-core/actions/runs/46396608414/job/141772119360
[core-docs]: https://github.com/flext-sh/flext-core/actions/runs/46396608383/job/141772118850
[cli-pr]: https://github.com/flext-sh/flext-cli/pull/477
[cli-ci]: https://github.com/flext-sh/flext-cli/actions/runs/46293697662/job/141442799203
[candidate-review]: https://github.com/flext-sh/flext-infra/pull/2948#pullrequestreview-6107628559
[meltano-pr]: https://github.com/flext-sh/flext-meltano/pull/210
[meltano-ci]: https://github.com/flext-sh/flext-meltano/actions/runs/46336426094/job/141577701912
[meltano-docs]: https://github.com/flext-sh/flext-meltano/actions/runs/46336426004/job/141577701809
[aihub-pr]: https://github.com/datacosmos-br/ai-hub/pull/2001
[aihub-ci]: https://github.com/datacosmos-br/ai-hub/actions/runs/46349311906/job/141618898845
[aihub-release]: https://github.com/datacosmos-br/ai-hub/actions/runs/46349312013

[current-integration]: https://github.com/flext-sh/flext-infra/commit/046fcaae035ede5bc03bd573db66a2223b338084
[current-integration-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46419308271/job/141850020212
[current-integration-docs]: https://github.com/flext-sh/flext-infra/actions/runs/46419308305/job/141850020117
[previous-integration-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46418454485/job/141847101676
[previous-integration-release]: https://github.com/flext-sh/flext-infra/actions/runs/46418454758
[synced-candidate-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46418971776/job/141849203765
[rope-pr72]: https://github.com/marlon-costa-dc/rope/pull/72
[parent-pr772]: https://github.com/flext-sh/flext/pull/772
[profiling-admission]: https://github.com/flext-sh/flext/blob/764b13f735af4fa968956ff15bbe606301db09b6/AGENTS.md#L92-L94
[profiling-standard]: https://github.com/flext-sh/flext/blob/764b13f735af4fa968956ff15bbe606301db09b6/docs/standards/performance-profiling.md#L20-L31

[handoff-v11-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46420055332/job/141852593619

[handoff-pr]: https://github.com/flext-sh/flext-infra/pull/2950
[parent-pr773]: https://github.com/flext-sh/flext/pull/773

[v15-pr]: https://github.com/flext-sh/flext-infra/pull/2960
[v15-infra-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46585641796/job/142430750748
[v15-sonar]: https://github.com/flext-sh/flext-infra/runs/142432214167
[v15-population]: https://github.com/flext-sh/flext-infra/commit/eb201f002a023da0d3e06c6f15017dc81cf0b10c
[v15-population-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46644417228/job/142631728718
[v15-release-plan-new]: https://github.com/flext-sh/flext-infra/actions/runs/46644417069
[v15-init-release]: https://github.com/flext-sh/flext-infra/actions/runs/46418454758/job/141849225276
[v15-profile-authority]: https://github.com/flext-sh/flext/blob/9b32938b9bffb449f82a3c7323d0794d44b03961/AGENTS.md#L94-L98
[v15-catalogue]: https://github.com/flext-sh/flext-infra/blob/3256c552ddab4276d4bc328f74e84d47b078d619/src/flext_infra/config/codegen.yaml#L337
[v15-profile-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46356201714/job/141640755907
[v15-cpython-313]: https://github.com/python/cpython/blob/0d4bd512fc429e3d4eacdd113c975e161f21644d/Modules/_lsprof.c#L18-L57
[v15-cpython-main]: https://github.com/python/cpython/blob/ef61ef623542deb2db83d0871fe401c1efa01a45/Modules/_lsprof.c#L18-L57
[v15-cpython-test]: https://github.com/python/cpython/blob/ef61ef623542deb2db83d0871fe401c1efa01a45/Lib/test/test_free_threading/test_cprofile.py#L32-L40
[v15-toolchain]: https://github.com/flext-sh/flext-infra/blob/3256c552ddab4276d4bc328f74e84d47b078d619/src/flext_infra/config/codegen.yaml#L465-L468
[v15-mise-config]: https://github.com/flext-sh/flext-infra/blob/3256c552ddab4276d4bc328f74e84d47b078d619/.mise.toml#L37-L48
[v15-python-lock]: https://github.com/flext-sh/flext-infra/blob/3256c552ddab4276d4bc328f74e84d47b078d619/mise.lock#L290-L312
[v15-rope-ci]: https://github.com/marlon-costa-dc/rope/actions/runs/46583849727/job/142424780699
[v15-rope-macos]: https://github.com/marlon-costa-dc/rope/actions/runs/46583849727/job/142424780945
[v15-maintenance-contract]: https://github.com/flext-sh/flext-infra/blob/3256c552ddab4276d4bc328f74e84d47b078d619/docs/guides/execution-context.md#L261-L269
[v15-maintenance-owner]: https://github.com/flext-sh/flext-infra/blob/3256c552ddab4276d4bc328f74e84d47b078d619/src/flext_infra/templates/project/base/.github/workflows/_fragments/infra_maintenance.j2#L33-L45
[v15-template-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46602450904
[v15-release-plan-old]: https://github.com/flext-sh/flext-infra/actions/runs/46602450883
[v15-projection-thread]: https://github.com/flext-sh/flext-infra/pull/2960#discussion_r4750872092
[v15-parent-ci]: https://github.com/flext-sh/flext/actions/runs/46546108093/job/142297142290
[v15-parent-sonar]: https://github.com/flext-sh/flext/runs/142297834392
[v15-core-ci]: https://github.com/flext-sh/flext-core/actions/runs/46464152430/job/142008111062
[v15-core-sonar]: https://github.com/flext-sh/flext-core/runs/142008785064
[v15-cli-ci]: https://github.com/flext-sh/flext-cli/actions/runs/46465650675/job/142013467970
[v15-cli-sonar]: https://github.com/flext-sh/flext-cli/runs/142013976369
[v15-ai-ci]: https://github.com/datacosmos-br/ai-hub/actions/runs/46594931824/job/142465494364
[v15-ai-release]: https://github.com/datacosmos-br/ai-hub/actions/runs/46594932094/job/142472074840
[v15-parent769-compare]: https://github.com/flext-sh/flext/compare/33fc18f58dff9ea0318cda978a46764951b7846b...9b32938b9bffb449f82a3c7323d0794d44b03961
[v15-parent772-compare]: https://github.com/flext-sh/flext/compare/a9789a53b9c8c0cebee1a8c711bac6bbb522f8bc...9b32938b9bffb449f82a3c7323d0794d44b03961
[v15-parent773-compare]: https://github.com/flext-sh/flext/compare/35d2e9d13f3754457b4d7ff265957a796bb35dc8...9b32938b9bffb449f82a3c7323d0794d44b03961
[v15-ai-pr]: https://github.com/datacosmos-br/ai-hub/pull/2069
[v15-retirement]: https://github.com/flext-sh/flext-infra/commit/1e37d93593b472823458571919df6912ea82521d
[v15-retirement-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46645382222/job/142635117249
[v15-retirement-plan]: https://github.com/flext-sh/flext-infra/actions/runs/46645382192/job/142635116632

[v15-return-cleanup]: https://github.com/flext-sh/flext-infra/commit/a47a7c0a14993bf450ea5140596bb74180e376f5

[v15-report-projection]: https://github.com/flext-sh/flext-infra/blob/1e37d93593b472823458571919df6912ea82521d/Makefile#L174
[v15-report-consumer]: https://github.com/flext-sh/flext-infra/blob/1e37d93593b472823458571919df6912ea82521d/src/flext_infra/validate/_pytest_runner/command.py#L553-L567
[v15-report-thread]: https://github.com/flext-sh/flext-infra/pull/2960#discussion_r4754032965

[v15-cleanup-ci]: https://github.com/flext-sh/flext-infra/actions/runs/46646824376/job/142640174097
[v15-cleanup-plan]: https://github.com/flext-sh/flext-infra/actions/runs/46646824332

[v16-integration-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47655414995/job/146100593321
[v16-profile-pr]: https://github.com/flext-sh/flext-infra/pull/3034
[v16-profile-red]: https://github.com/flext-sh/flext-infra/actions/runs/47654158553/job/146096642852
[v16-profile-repair]: https://github.com/flext-sh/flext-infra/actions/runs/47655042050/job/146099423953
[v16-profile-expanded]: https://github.com/flext-sh/flext-infra/actions/runs/47655426098/job/146100626708
[v16-profile-typed]: https://github.com/flext-sh/flext-infra/actions/runs/47655854282/job/146101953477
[v16-profile-relocation]: https://github.com/flext-sh/flext-infra/actions/runs/47656082433/job/146102765679
[v16-source-review]: https://github.com/flext-sh/flext-infra/pull/3034#issuecomment-7458278084
[v16-parent773]: https://github.com/flext-sh/flext/compare/35d2e9d13f3754457b4d7ff265957a796bb35dc8...97c59aa30068d62cf2660f95e2f6dad48f9e8269

[v16-tip-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47656502677/job/146104033441
[v16-tip-release]: https://github.com/flext-sh/flext-infra/actions/runs/47656502673/job/146105496236
[v16-profile-relocation-red]: https://github.com/flext-sh/flext-infra/actions/runs/47656569512/job/146104249608
[v16-profile-recheck]: https://github.com/flext-sh/flext-infra/actions/runs/47657095251/job/146105930547

[v16-profile-qualified]: https://github.com/flext-sh/flext-infra/actions/runs/47657550943/job/146107362364
[v16-profile-owner]: https://github.com/flext-sh/flext-infra/commit/ea00e0942546aff3e1c7d9de3b6e96ad0c1177b4

[v17-service]: https://github.com/flext-sh/flext-core/blob/c191941bdb08797647d9c8d234bbedda77992c46/src/flext_core/service.py#L19
[v17-result-adr]: https://github.com/flext-sh/flext/blob/6d4dc1e4c767848b1d23345e9e8679efc71a6886/docs/architecture/adr/001-railway-oriented-programming.md#L25
[v17-document-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47658121254/job/146109294610
[v17-direct-red]: https://github.com/flext-sh/flext-infra/actions/runs/47658492516/job/146110370496

[v18-repair-cancelled]: https://github.com/flext-sh/flext-infra/actions/runs/47659112939/job/146112317452
[v18-five-case-cancelled]: https://github.com/flext-sh/flext-infra/actions/runs/47659199139/job/146112679112
[v18-git-timeout]: https://github.com/flext-sh/flext-infra/actions/runs/47659554901/job/146113802542
[v18-concurrent-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47660223980/job/146115833076
[v18-integrated-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47660597956/job/146116997854
[v18-integrated-docs]: https://github.com/flext-sh/flext-infra/actions/runs/47660597897

[v18-integrated-release]: https://github.com/flext-sh/flext-infra/actions/runs/47660597932
[v18-integrated-sonar]: https://github.com/flext-sh/flext-infra/runs/146117747671
[v18-document-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47661439518/job/146119638880
[v18-parent-baseline]: https://github.com/flext-sh/flext/actions/runs/47657123628/job/146106019679
[v18-source-review]: https://github.com/flext-sh/flext-infra/pull/3034#issuecomment-7459180202
[v18-declarations]: https://github.com/flext-sh/flext-infra/blob/08e0bf4486521d24c50a7849913966715f464dd7/src/flext_infra/_utilities/_git/worktree_roots.py#L88-L104
[v18-gitmodules-parser]: https://github.com/flext-sh/flext-infra/blob/08e0bf4486521d24c50a7849913966715f464dd7/src/flext_infra/_utilities/_git/worktree_roots.py#L237-L245

[v18-sonar-analyses]: https://sonarcloud.io/api/project_analyses/search?project=flext-sh_flext-infra&branch=0.12.0-dev&ps=100
[v18-sonar-issues]: https://sonarcloud.io/api/issues/search?componentKeys=flext-sh_flext-infra&branch=0.12.0-dev&resolved=false&impactSoftwareQualities=SECURITY&sinceLeakPeriod=true&ps=100
[v18-secret-snapshot]: https://github.com/flext-sh/flext-infra/blob/c33f9b697c11899cb213fa6ae5e6e24b59994fce/src/flext_infra/config/rules/ast-grep/tests/__snapshots__/test-secret-literal-bind-snapshot.yml
[v18-profile-link]: https://github.com/flext-sh/flext-infra/blob/c33f9b697c11899cb213fa6ae5e6e24b59994fce/src/flext_infra/_pytest/clock.py#L467
[v18-rule-test-classification]: https://github.com/flext-sh/flext-infra/pull/3027

[v18-adoption-pr]: https://github.com/flext-sh/flext-infra/pull/3041
[v18-rope-ci]: https://github.com/marlon-costa-dc/rope/actions/runs/46781845776/job/143121765023
[v18-maintenance-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47659913205/job/146114847406
[v18-prepare-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47659913205/job/146115360047
[v18-consumer-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47660645609/job/146117143492
[v18-core-ci]: https://github.com/flext-sh/flext-core/actions/runs/47657854127/job/146108327713
[v18-core-checks]: https://github.com/flext-sh/flext-core/commit/55f5a2e23a6b07463cc0330485afa2ee188232ea/checks
[v18-cli-ci]: https://github.com/flext-sh/flext-cli/actions/runs/47659241296/job/146112723248

[v19-collection-pr]: https://github.com/flext-sh/flext-infra/pull/3043
[v19-profile-document-pr]: https://github.com/flext-sh/flext-infra/pull/3042
[v19-original-consumers]: https://github.com/flext-sh/flext-infra/actions/runs/47662153919/job/146121901247
[v19-defined-name-pr]: https://github.com/flext-sh/flext-cli/pull/514
[v19-defined-name-red]: https://github.com/flext-sh/flext-cli/actions/runs/47663839039/job/146127227306
[v19-defined-name-green]: https://github.com/flext-sh/flext-cli/actions/runs/47664997908/job/146130839127
[v19-infra-sonar]: https://github.com/flext-sh/flext-infra/runs/146133230770
[v19-binding-pr]: https://github.com/flext-sh/flext-infra/pull/3046
[v19-defined-name-integrated]: https://github.com/flext-sh/flext-cli/actions/runs/47665808468/job/146133369882

[v110-reconciled-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47666496984/job/146135550173
[v110-request]: https://github.com/flext-sh/flext-infra/pull/3041#issuecomment-7459883004
[v110-maintenance]: https://github.com/flext-sh/flext-infra/actions/runs/47667146208
[v110-producer]: https://github.com/flext-sh/flext-infra/actions/runs/47667146208/job/146137637916
[v110-preparer]: https://github.com/flext-sh/flext-infra/actions/runs/47667146208/job/146138111443
[v110-lazy-message-pr]: https://github.com/flext-sh/flext-infra/pull/3048
[v110-integration-ci]: https://github.com/flext-sh/flext-infra/actions/runs/47668127050/job/146140708628
[v110-integration-sonar]: https://github.com/flext-sh/flext-infra/runs/146141884353

[v111-preceding-consumer]: https://github.com/flext-sh/flext-infra/actions/runs/47668850479/job/146142994858
[v111-preceding-receipt]: https://github.com/flext-sh/flext-infra/pull/3041#issuecomment-7460258838
[v111-rope94]: https://github.com/marlon-costa-dc/rope/pull/94
[v111-rope95]: https://github.com/marlon-costa-dc/rope/pull/95
[v111-rope-ci]: https://github.com/marlon-costa-dc/rope/actions/runs/47667757264/job/146139542009
[v111-request]: https://github.com/flext-sh/flext-infra/pull/3041#issuecomment-7460301623
[v111-producer]: https://github.com/flext-sh/flext-infra/actions/runs/47670033482/job/146146766750
[v111-preparer]: https://github.com/flext-sh/flext-infra/actions/runs/47670033482/job/146147325494
[v111-cli517]: https://github.com/flext-sh/flext-cli/pull/517
[v111-cli-ci]: https://github.com/flext-sh/flext-cli/actions/runs/47667671344/job/146139271151
[v111-wrapper-pr]: https://github.com/flext-sh/flext-infra/pull/3047
