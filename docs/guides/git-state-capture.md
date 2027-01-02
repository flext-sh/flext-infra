# Durable Git state capture

<!-- Revision 2026-12-24.1; Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos. -->

<!-- TOC START -->

- [Git primitives and lane publication](#git-primitives-and-lane-publication)
- [Recovery Branches](#recovery-branches)

<!-- TOC END -->

`u.Infra` owns scoped WIP capture. Callers select literal repository-relative paths in
`m.Infra.GitWorktreeStateRequest`; directories include their tracked and nonignored
untracked descendants. An empty path tuple captures nothing. Nested repositories retain
independent capture ownership. A nested repository the parent does not declare is
already independently captured when it has no index, working or untracked changes and
its HEAD is reachable from a remote-tracking ref of its own `origin`; the parent capture
leaves it out entirely, so no checkpoint tree, apply or cleanup touches it. Any other
nested repository (dirty, without `origin`, or with HEAD unreachable from it) fails the
capture until it is captured independently.

`git_is_inside_work_tree` asks native `rev-parse --is-inside-work-tree` at the
requested directory. Discovering its repository does not make Git control storage
or a staged preview beneath that storage part of the working tree.

`git_snapshot_worktree_state` measures the original HEAD, index entries, raw working
bytes, symlink text and permissions without modifying the source index. Unmerged,
intent-to-add, assume-unchanged and skip-worktree entries fail explicitly.
`git_verify_worktree_state` returns `ok(False)` for different layers in the same
repository at the same HEAD; identity mismatches and read failures return failures.

`git_checkpoint_worktree_state` retains separate index and working trees in a dedicated
Git reference. The working commit has the original HEAD and the index checkpoint as
parents. Its message contains only `FLEXT checkpoint v1 sha256:<digest>`, computed
over the typed snapshot's UTF-8 JSON. Keep that snapshot in the local receipt for
recovery. Its checkout and shared storage paths remain bound to the digest.
Requested retained commits also become parents:
callers use the child repository's checkpoint to retain original parent gitlink HEAD,
index and working OIDs in that child's object database. Parent tree pointers alone do
not retain child objects. Repeating a request verifies the existing checkpoint; a
divergent reference is never overwritten. Temporary indexes live alongside the
repository's shared Git storage, never in a borrowed environment or the source index.

Both publishers verify the reference, parents, trees and digest against the
receipt before publication. Recovery compares historical JSON as a typed
snapshot. A missing optional `base` means no declared base. A trailing newline
is valid. The `branch` field remains required, even when its value is null for
a detached HEAD. Both publishers require a complete (non-shallow)
repository. They check the reachable commit history, including the index, HEAD
and retained parents, for the legacy snapshot signature. It requires a JSON
object with absolute checkout and shared storage paths plus the head, index
and working file arrays. An isolated path example in documentation is allowed.
A legacy snapshot already reachable from the destination's default branch does not
block: that remote holds it, so the push exposes nothing new. The publisher reads that
branch from the destination at that moment, never from a local tracking ref. A legacy
snapshot not reachable from that branch, a remote without a default branch, or one that cannot be
read still refuses.
Existing objects and receipts keep their IDs. Checkpoint publication, alias
publication and alias deletion affect only the requested ref even when
`push.followTags` is enabled.

A capture taken before this format holds the legacy snapshot in its own message and
cannot be published. `git_reissue_worktree_checkpoint(checkpoint)` retains the same
tree and parents under the public message, in a sibling reference, and returns the new
checkpoint to record and publish. The legacy reference stays local. Private ancestry
still refuses publication.

`git_verify_checkpoint_history` checks a full commit OID and all visible
ancestors, including merge parents. It accepts an optional borrowed object
directory. Call `git_alternate_object_directory(directory)` to encode one
entry for `GIT_ALTERNATE_OBJECT_DIRECTORIES` when invoking Git directly.
This keeps separators, quotes and backslashes inside the path.
Git selects candidate messages before their JSON fields are
checked. A shallow repository proves only its visible history. Exporting a
checkpoint additionally requires a complete repository and the exact public
digest message at the tip.

`git_apply_worktree_checkpoint` copies only those durable bytes into a sibling worktree.
Preflight permits the original baseline or the already-applied captured state for each
owned entry, enabling an interrupted operation to resume without overwriting unrelated
work. Gitlink OIDs are retained in trees and indexes; submodule directories are not
copied or reset. Their repositories must retain their own checkpoints and reconcile
their working HEAD independently. Clean destination regular files are recognized by Git
content and executable mode; their other permission bits need not match the source.
Applying the checkpoint restores the captured permission bits. Cleanup preserves
captured non-executable permission bits on surviving regular files while restoring
HEAD's executable mode. Git cannot recover historical permission bits it never stored.

After saving an evolved candidate, `git_verify_worktree_checkpoint_commit` checks the
original checkpoint independently and verifies the destination's current saved
descendant and clean owned scope. Candidate content may intentionally have changed after
capture. `git_publish_worktree_checkpoint` publishes the original reference with an
ordinary atomic push and checks its exact remote advertisement. It returns
`GitWorktreeCheckpointPublication`, binding the remote name, endpoint, reference and
object ID. Credential-bearing endpoints are rejected before they can enter a receipt.
Push retains Git's ordinary fast-forward concurrency rules; it never forces a reference
update. Publishing a branch alone does not preserve this reference remotely.

Only then may `git_cleanup_worktree_state` restore the owned source paths. Its required
`publication` argument is verified against the live endpoint and remote reference before
effects; configuration drift or a missing reference fails closed.
`git_verify_worktree_checkpoint_publication` provides the same live proof before
retiring a lane. Cleanup rejects changed source entries or unresolved nested worktrees
before effects and accepts already-completed cleanup entries on resumption. Staged
additions are removed from the source index without attempting to restore a nonexistent
HEAD path. Checkpoint references remain reachable after cleanup and lane retirement, so
staged-only content survives Git garbage collection.

Retirement callers pass `GitWorktreeRetirementRequest` to the existing cleanup
operation's optional `retirement` argument. The request carries the registration
source and the same ignored-file policy used for final removal. Under the source,
save-destination and registration-source leases, cleanup verifies the checkpoint,
live publication, saved commit and captured source, then consumes fresh retirement
preflight before its first file or index effect. Registration must still identify an
unlocked linked worktree. Every initialized nested repository, ignored path and
private commit must satisfy the removal owner's existing preservation contract.
Root changes outside the captured paths also refuse cleanup. The captured
scope may still be dirty. An earlier public preflight is observational and cannot
authorize cleanup after these conditions change. Ordinary scoped capture cleanup
without `retirement` keeps its existing contract, including primary worktrees and
unrelated files. Final removal still verifies the complete clean state.

Transitions acquire the canonical Git-root codegen journal lease and use guarded
physical file and symlink operations with per-entry content and identity checks.
Cooperative writers must use that same lease. This is not an atomic filesystem
transaction against arbitrary external writers; detected drift fails while the durable
checkpoint remains available for recovery.
The leases cover the selected roots. They do not lock the worktree registry or remote
refs against writers that do not participate in those leases.

The unscoped `git_copy_worktree_state` remains a copy primitive for existing generation
transactions: it preflights a pristine sibling at the same HEAD and applies separate
worktree and index patches. WIP uses durable scoped checkpoints to avoid capturing live
files that appeared after its ownership snapshot.

## Git primitives and lane publication

Branch, worktree, reference and remote-branch operations run the native Git
operation and fail as Git fails. None inspects stash state, lane ownership or the
integration tip. Each keeps the rule its own operation needs:

- `git_push_upstream` updates only the requested branch and rejects divergence.
  Both this push and the leased `git_delete_remote_branch` leave annotated
  tags local even when `push.followTags` is enabled.
- `git_commit` uses native Git with the elected index and the worktree's
  effective hooks. It returns the object ID reported by that invocation
  after verifying the elected HEAD and parent (`flext-drts0.6`).
- `git_merge_no_edit` merges with `--no-ff`. With `prepare_only=True`, it
  uses Git's `--no-commit` to leave the merge open before changing HEAD.
  Use a separate clean worktree to prepare and commit a candidate through its
  native commit hook while leaving the source worktree and index untouched.
  Verify both candidate parents and its tree before any publication. The
  preparation neither updates the source nor promotes the candidate.
- `git_adopt_merge_candidate` takes a caller-qualified commit, its exact two
  parents and tree, the source branch and index digest, and declared resolution
  paths. An already staged resolution must equal the candidate entry.
  It holds the native index lock before comparing the preimage, changes only the
  nominated index paths, and leaves every working file in place. It publishes the
  ref in a transaction that guards the old object and verifies symbolic HEAD
  and the merge parent while Git holds its prepared ref locks.
  A second `verify HEAD` transaction keeps the same index lock and holds the
  ref locks while it verifies symbolic HEAD, replaces and revalidates the index,
  and closes the native merge. A private Git directory receipt lets the same
  request resume between these steps. Drift or a native index lock left by an
  interrupted process refuses the retry. The guarded file publisher preserves
  the source index mode.
- `git_create_branch` refuses a branch that already exists.
- `git_delete_ref` is a compare-and-swap on the expected object ID. A local
  branch must be free of worktrees. Its current tip and both endpoints of each
  reflog entry must remain reachable through an independent shared ref after
  deletion. Git locks the direct branch and its recovery refs in a prepared
  transaction. While those locks are held, the adapter rechecks the reflog,
  reachability and worktree registration. Symbolic aliases cannot serve as
  recovery refs. The workspace manager coordinates concurrent checkout changes:
  Git's ref transaction does not lock the worktree registry.
- `git_delete_remote_branch` requires the observed object ID and deletes on that
  lease only.
- `git_remove_clean_worktree` checks the selected registration and its initialized
  submodules. It retains locked and dirty lanes, ignored files with no cache owner,
  and commits reachable only from the lane's HEAD or its reflog. A shared Git ref
  protects a commit after retirement. In a submodule whose Git storage is removed
  with the lane, its refs and reflogs must be reachable from shared refs in the
  surviving submodule checkout and its independent object storage. The coordinator verifies
  publication, integration ancestry and the disposition of local receipts.
  Cache directories tagged by their producer and Python bytecode with its source
  are regenerable. Other ignored files must be preserved outside the checkout
  before retirement. Callers can opt in to byte-identical peer copies, external
  links with surviving targets, and declared derived files in the root checkout.
  In `accept_retained_ignored`, `True` looks for the peer copy in the source
  repository of the request; a tuple names the retention roots, and the source
  repository counts only when the tuple lists it. Each root is an existing
  absolute directory. A copy counts when it has the same relative path, size and
  SHA-256 as the ignored file and survives the removal. An ignored symlink needs no
  copy in a root: it counts when its target survives the removal. Removal repeats
  the proof, so a copy that changed or disappeared after the preflight blocks
  retirement.
  With the retained-path opt-in, a physical report symlink is retained elsewhere
  only when its target exists outside the retiring checkout and Git storage.
  Broken links, links to retiring bytes, and undeclared regular reports require
  preservation.
  The owner classifies them in its original ignored inventory before changing
  anything. An independent repository remains a blocker even inside a declared
  runtime directory. Native Git requires force for a superproject with submodules
  after every initialized checkout passes the same preflight.

Automated lane publication (`u.Infra.git_publish_lane`, used by `make
release-version` and `flext-infra workspace propagate`) owns one deterministic
protocol branch
(`release/next`, the propagation lane). It starts only from a clean checkout on the
declared integration branch and continues that branch when it already exists
locally or on the remote.

Without `TARGET_VERSION`, `make release-plan` reports the version an open `release/next`
holds; with it, the plan reports the given version. It reads only the refs the checkout
already has and never asks `origin`, so it needs no Git credential. A checkout whose refs
are stale can report an older or already deleted lane. `make release-version` asks
`origin` and fetches the lane before it writes, and an `origin` that cannot answer
stops it.

Both read the published lane unless the local `release/next` already contains it. A local
branch that lacks published commits is a stale copy: it never answers for the lane, and
`make release-version` stops before it writes until that branch is updated or removed.
When `origin` no longer has the lane, a local `release/next` that remains still answers
and is continued, even if its pull request was closed unmerged: remove it to start over.

The lane and the release publication call GitHub only through REST (`gh api`), so they
also work on a host where GitHub refuses GraphQL. The lane reads its open pull request
before it creates a branch, a commit or a push. A missing, unauthenticated or refused
`gh` therefore stops the verb with the native cause and leaves the checkout on its
integration branch. That read proves authentication and reachability, not permission to
write. When GitHub refuses the pull request itself, the verb fails with the native cause
after the push. Grant the token write access to pull requests, return to the integration
branch and run the verb again: it continues the same lane. `make release-publish`
likewise creates its draft only after the release tag on `origin` and the asset upload
host `uploads.github.com` have answered.

Continuing the lane merges the base in with `git merge --no-ff`. A full generated
projection declares itself with the `@flext-generated: full` header, which opens its
comment or JSON value; prose or a code fence that quotes the header declares nothing.
A generated `__init__.py` declares itself with its `AUTO-GENERATED FILE` first line. A
format without comments is listed in `.gitattributes` as `-merge linguist-generated`.
When the base's version of every conflicted path is a regular file, executable or not,
with one of these declarations, the merge concludes with the base's rendering.

The producing step then regenerates what it owns. Propagation regenerates every
projection from the merged sources. The release producer writes only the version stamp,
the documentation bundle, `pyproject.toml` and the relock; every other projection stays
as the base has it. Only the producer commits to a lane, so a change to a generation
source goes to the integration branch, never to `release/next`.

The release producer can also replay its root version stamp on `uv.lock`.
Before changing any conflicted path, the publisher requires three regular
index entries and verifies that applying the planned stamp to the ancestor
reproduces the lane bytes exactly. The new integration lock must accept the
same stamp for the same root package. The merge takes that integration lock
intact. The release phase then runs the normal non-upgrading relock and checks
its exact output. A dependency edit on the lane, a missing stage or any
unrecognized conflict leaves the whole merge unresolved. Propagation has no
release stamp policy.

The lane then refreshes its pull request, resolved by head, base and `open` state.
A merged or closed pull request on the same head, such as the previous release, is
history and is never edited: with none open, the lane opens a new one. Several open
pull requests on one lane fail loud.

## Recovery Branches

`git_create_checkpoint_branch(checkpoint, publication, branch)` creates a history
alias of an actual checkpoint only after revalidating its live independent remote
retention and original scoped index/working bytes. It never switches HEAD, creates
a worktree, accepts a caller-selected start, or carries uncaptured WIP. Creation is
CAS-protected against an existing branch and uses the same writer lease as capture.

`git_publish_checkpoint_branch` publishes only that exact captured commit without
force and verifies its live advertisement. `git_delete_checkpoint_branch` removes
only the remote alias on the exact retained-object lease, while rechecking that the
independent checkpoint remains published. Alias cleanup is not checkpoint retirement
or managed lane integration approval. The original source tree and index remain
unchanged; checkpoint scope remains explicit, not an assertion of global ownership.
