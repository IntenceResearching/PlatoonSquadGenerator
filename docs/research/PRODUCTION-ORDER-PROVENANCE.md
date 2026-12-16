# Production-order provenance: current FAF signals and required API

## Finding

The repository's primary FAF Lua/API review is pinned to `FAForever/fa` commit
`c22b0048e8f6ce7672ef9f12e4dcfe01783d68ee`. The public sim-Lua surfaces
reviewed so far have not established a reliable ordinary-factory-order identity
that can be joined to a completed unit; the wider alternative search remains
open.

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

## Additional alternatives checked; investigation remains open

A request token is one plausible design, not an established sole solution.
This pass checked several existing FAF/reconstructed-engine signals and found
one internal relation worth further investigation:

- **Factory task → originating command (RE evidence, not Lua API).** In the
  [`Draiget/faf-re` reconstruction at
  `9ac977f`](https://github.com/Draiget/faf-re/tree/9ac977fb45366896bd6cc0d47f92fa23118efee6),
  [`CFactoryBuildTask`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.h)
  is constructed with a `CUnitCommand*` and retains it in a weak `mCommand`
  field. Its task executes the factory build lifecycle and creates the resulting
  unit. This is evidence that the native task layer may retain an exact command
  association; it is not evidence that sim Lua can read the task or join that
  pointer to a callback's `built` object. The current exposed sim API review has
  not found a getter for the active factory task or its originating command.
  This is a concrete alternative to investigate before proposing any new token
  API.
- **Guard helpers.** Public Guard methods expose current graph membership; the
  RE task structure also has a `mRallyPointUnit` alongside `mCommand`. Neither
  reviewed interface exposes to Lua which root order a helper's active build
  task is executing. Whether the internal command pointer remains the same
  across root/helper work needs source and runtime confirmation.
- **Upgrade.** `OnStartBuild(self, built, order)` distinguishes the special
  `Upgrade` operation and its successor. It is useful for detecting producer
  replacement, but ordinary factory builds carry an operation kind such as
  `FactoryBuild`, not a per-order identifier. Upgrade evidence therefore does
  not settle a mobile-unit reservation.
- **IssueBuildFactory handle.** The [public FAF annotation](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L772-L782)
  declares a `SimCommand` return. In the cited RE reconstruction,
  [`cfunc_IssueBuildFactoryL`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L3803-L3859)
  dispatches build commands and returns zero Lua values. This is a
  source/version discrepancy, not proof of the retail runtime's return behavior.
  It makes a non-nil handle an unsafe basis for attribution unless its semantics
  and a callback join are independently established. The nil and non-nil test
  cases remain required.
- **Current state and observer alternatives.** `GetFocusUnit`,
  `UnitBeingBuilt`, `GetNumBuildOrders`, queue snapshots, and callback timing
  report focus, state, or aggregate membership—not the originating order.
  `OnCommandIssued` is a UI-side observer and has known gaps; it is not a
  complete sim-side producer-order journal. None presently establishes exact
  order-to-unit provenance.

The next research step is to trace whether any *already available* sim-Lua
method, task callback, script-object relation, or Guard-assist path exposes the
native `CFactoryBuildTask` command association; then validate it on the target
FAF build and with in-game probes. These checks are not complete. Do not infer
that no alternative exists merely because the reviewed public queue fields lack
an order ID.

## Possible API/design fallback if no existing path is usable

If further source/runtime investigation confirms that the native task relation
cannot be observed from existing sim Lua, a stable production request token is
one possible engine API contract, among others. Such a contract could allocate
an identity before enqueueing, carry it through start/built/failure/cancellation
and producer identity (including Guard assistance), and expose exact terminal
state. Another option could be a supported accessor for the existing active
task-to-command relation. Neither proposal is currently implemented or shown
to be required as the only possible fix. Empty/partial visible queues and
`IsCommandDone` alone are not substitutes for a proven order-to-unit join.

With any proven join, the mod can retain each reservation until all requested
members reach verified terminal states, debit each member at most once, retain
unresolved quantities after partial failure, and only then allow another
same-blueprint batch.

## Regression matrix once provenance exists

- Two complete consecutive batches with nil return plus token callbacks.
- Two complete consecutive batches with a non-nil handle plus matching token.
- Same-blueprint manual unit; manual cancellation; queue change between start
  and built; unrelated queue changes; repeated callback for one identity.
- Multiple Guard factories, Guard reassignment, root upgrade, producer loss,
  partial batch, and independent deficit of another blueprint.
- Host/client multiplayer run and desync/replay check. Mock tests alone do not
  establish engine semantics or multiplayer determinism.
