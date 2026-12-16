# Production-order provenance: current FAF signals and required API

## Finding

The repository's FAF source review is pinned to `FAForever/fa` commit
`c22b0048e8f6ce7672ef9f12e4dcfe01783d68ee`. It does not expose a reliable
ordinary-factory-order identity that can be joined to a completed unit.

- `Unit.OnStartBuild(self, built, order)` receives an `order` argument, but the
  public factory callback path calls `DoOnStartBuildCallbacks(built)`: the
  callback receives the built object, not the originating order or a request
  identifier. `OnStopBuild` similarly calls `DoOnUnitBuiltCallbacks(built)`.
  `OnFailedToBuild` callbacks carry no built-object argument. The source also
  returns early for paused builders before dispatching start callbacks.
- `GetCommandQueue()` exposes command records without a documented stable order
  ID; `GetNumBuildOrders()` is an aggregate. Equality between those visible
  values is not a completeness guarantee. A queue delta observed between
  `start` and `built` can be unrelated to that unit. `_c_object` stability and
  its relation to an order remain unverified (see `docs/design/DESIGN.md`, V7,
  H1, and H2).
- Guard APIs can identify current builder/root relationships and the runtime
  can retain exact callback identities. They do not attach a root's issued
  order to a particular helper's build. A Guard change or multiple helpers
  therefore cannot make queue-count correlation an order identity.
- The existing `Unit.OnStartBuild` hook identifies the special `Upgrade` path
  and its exact successor. That supports factory-upgrade lifecycle handling;
  it does not identify ordinary mobile-unit build orders.

Thus, neither callbacks, Guard relationships, handles without a callback link,
nor visible queue counts are enough to distinguish (a) a unit produced by the
mod's outstanding request from (b) an identical manual unit, or to prove that
all engine-side obligations are represented in a snapshot.

## Safe fallback in this branch

Keep per-blueprint reservations until provenance is available. Do not debit on
start, built, failure, candidate loss, dispatch, or queue changes. A nil/zero/
throw result is explicitly `unknown_result`; a completed non-nil handle is also
marked unresolved if its units cannot be tied back to that handle. A different
blueprint may still be issued when its own preflight is safe. The existing
explicit risk-confirmation action remains the user's escape hatch and must not
be described as automatic settlement.

This is conservative and preserves the no-blind-duplicate guarantee, but it
means automatic same-blueprint repetition cannot be guaranteed after an
unattributed request. The two-batch mock regression verifies this stop for both
nil and non-nil handles, and that a second batch proceeds only after explicit
risk confirmation; it does not claim that FAF has validated the behavior.

## Required engine-side change for automatic safe repetition

Add a stable production request token allocated before enqueueing, and propagate
it through the ordinary build lifecycle:

1. `IssueBuildFactory` returns or emits the request token even when its usual
   return value is nil.
2. `OnStartBuild` and `OnStopBuild`/failure/cancellation callbacks expose that
   token (plus producer identity) for each resulting unit/order.
3. The token remains stable when a Guard helper performs the work, and upgrade
   transitions explicitly distinguish an upgrade successor from an ordinary
   mobile build.
4. The engine signals cancellation/removal of that exact token. An empty or
   partial visible queue is not a substitute.

With that contract, the mod can keep `issued[bp]` reserved until every requested
unit for that token reaches a verified terminal state, debit each token/member
at most once, retain unresolved quantities after partial failure, and then
allow the next same-blueprint batch. Before implementing this as an FAF
assumption, validate the API change or discover an equivalent existing
engine-provided identity on the pinned source and in-game.

## Regression matrix once provenance exists

- Two complete consecutive batches with nil return plus token callbacks.
- Two complete consecutive batches with a non-nil handle plus matching token.
- Same-blueprint manual unit; manual cancellation; queue change between start
  and built; unrelated queue changes; repeated callback for one identity.
- Multiple Guard factories, Guard reassignment, root upgrade, producer loss,
  partial batch, and independent deficit of another blueprint.
- Host/client multiplayer run and desync/replay check. Mock tests alone do not
  establish engine semantics or multiplayer determinism.
