# FAF factory and order safety review (v68)

This is a source and mock review, not a game-engine test. Source references are
FAF `a68486dd8b2606f4f03a1337360160c520dc73d2` (the checkout in the research
environment) unless otherwise noted.

## Upgrades and Guard

`lua/sim/units/FactoryUnit.lua` calls `UnitOnStopBuild`, then on a complete
upgrade calls `NotifyUpgrade(old, new)` and destroys the old object. The unit
callback in `Unit.lua` runs within `UnitOnStopBuild`, before `NotifyUpgrade`.
`OnStartBuild` callbacks execute before the upgrade state transition. This is
why the mod pairs the observed factory result with the original build and
transfers the binding only on a later tick after confirming `Upgrading`,
ownership and completion. It does not issue Guard orders.

In v67 a simultaneously completed helper upgrade could be processed against
the old root even when its successor already guarded the new root. v68 defers
helper transfers while the root upgrade is pending, prioritizes a completed
root, and validates the actual Guard relation and the automatic-producer filter
on the successor. Native Guard transfer timing and unusual factories still
require playtesting. These heuristics do not establish that all objects marked
FACTORY are independent producers.

## Icons and tech level

In FAF `lua/ui/game/construction.lua`, unit build icons are looked up by the
unit blueprint ID (`/icons/units/<id>_icon.dds`). The mod instead preferred
`Display.IconName`, which could point at a different icon. v68 follows the
native ID lookup and exposes blueprint ID and computed tech in the hover text.
The catalogue's category selection gives TECH3 priority over TECH2. This is a
real mismatch from the native lookup, but the available game log does not
identify the icon or metadata that caused the reported T3/T2 observation, so
it is not proof that the report is fixed. Mod-provided icons can themselves be
wrong. A live hover/selection test is needed.

## Aircraft and released candidates

For the `uaa0203` example in `game_28272224.log`, the FAF blueprint has
SizeX/SizeZ 0.9 and footprint 1: 20 such units do not trigger the 30-unit radius
cap. The old log does not distinguish occupancy, reservations, map boundaries
or query failure, so the precise rejection cause cannot be inferred. v67 logs
bounded rejection counters and ignores mobile ground occupants only for pure
air dispatch; it continues to block on aircraft, structures, reservations
and unknown objects. No other unit receives a command. Real air pathing,
spacing and the queue type 36 require a live test; they are not established
by mock tests.

v68 latches production after an assembly-stage timeout or a stop away from the
staging destination. The missing tracked unit may still exist; automatically
ordering a replacement would be ambiguous. It also avoids double-counting an
exit timeout followed by foreign-queue detection in the same tick.

## Native build batches

FAF `engine/Sim.lua` annotates `IssueBuildFactory` as a `SimCommand` and states
that the order takes one tick to apply; an observed/possible return of `0` is
not explained by the Lua source. The queue and built callbacks exposed here do
not prove the origin of identical manual and mod orders, particularly with
Guard factories, cancellation or queue edits. Issuing multiple *different*
blueprint calls in one pass would add unresolved partially-applied orders and
would not solve the attribution problem. Therefore v68 keeps one bounded type
per call, retains commitments on ambiguous outcomes and does not automatically
retry them. A live instrumented test is required before changing that policy.

## Suggested isolated live checks

1. Upgrade a root to HQ and support while a group exists; repeat for an
   assisting factory and cancel an upgrade. Check group IDs, actual Guard,
   counts and no unexpected orders. Try concurrent upgrades separately.
2. Hover the disputed unit in the mod and compare ID, T label and icon with
   the native build menu, including the same active mod set.
3. Reproduce 20 `uaa0203` at the same rally and capture `dispatch_no_safe_area`
   counters plus any `external_queue_released` lines. Confirm no pre-existing
   aircraft or ground units receive orders.
4. Exercise multi-type production with queue edits, Guard and native repeat;
   inspect `production_request`, `production_result`, and the queue before any
   manual restart. Do not infer rejection from `0` or repeat a request blindly.
5. Import a multi-type native factory template, inspect its preview, confirm,
   verify existing drafts and no new orders, then explicitly save. Test a
   type buildable only by an assistant separately from root auto-production.
