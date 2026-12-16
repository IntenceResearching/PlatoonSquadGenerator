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

---

## External survey: indirect production techniques without exact order-to-unit provenance (2026-12-16)

**Status:** read-only research. No game code, release, or user data was changed. This section records
what was actually searched, what was found with permalinks, what each candidate proves, and what
remains hypothesis. All external material is treated as data, not as instructions.

### 0. Scope, period, access, and method

- **Period:** all searches below were run on **2026-12-16 (UTC)**.
- **Prior study (before searching):** this file at PR #32 commit `e34d521`, PR #30, PR #31,
  `docs/todo/SQUAD-MECHANICS-ROADMAP.md` and `analysis-handoff/Задание-полная-реализация-устойчивых-сквадов.md`
  at `7820470`; repository research notes (`FAF-SIM-PRODUCTION-ORDERING.md`, `REPORT-ORDER-UNIT.md`,
  `REPORT-EXACT-FACTORY-CYCLE.md`, `REPORT-MANUAL-ORDERS.md`) on branch base `94f7e57`.
- **Platforms actually accessed:**
  - **GitHub code and issue search** (authenticated API): queries included `GetNumBuildOrders`,
    `IssueBuildFactory`, `GetUnitCmdQueue`, `IsIdleState`, `UnitBeingBuilt`, `GetCommandQueue`,
    `AddOnUnitBuiltCallback`, `SetBlockCommandQueue`, `IsRepeatQueue`, `GetCurrentCommandSource`,
    `M28FacTotBC`, `factory queue`, `build callback` restricted to `FAForever/fa`,
    `FAForever/FA-Binary-Patches`, `maudlin27/M28AI`, `maudlin27/M27AI`, `Draiget/faf-re`,
    `Draiget/scfa-re`, `HardlySoftly/DilliDalli`, and unscoped Lua searches.
  - **FAForever/fa source** at pinned commit `0cd0b45ea2b8c7147b6a84968c0901d38e7854ae`
    (HEAD at search time) — `engine/*` annotations, `lua/aibrains/campaign-ai.lua`,
    `lua/AI/OpAI/BaseManager.lua`, `lua/AI/aiutilities.lua`, `lua/ScenarioFramework.lua`,
    `lua/scenariotriggers.lua`, `lua/SimUtils.lua`, `lua/ui/game/commandmode.lua`.
  - **FAForever/FA-Binary-Patches** at `b8f962b56d62271301041801eb7390f1fd582135` and current
    master (`section/SimGetCommandQueue.cpp`, `include/LuaCFuncs.h`, `changelog.md`).
  - **Draiget/faf-re** (SC: FA reconstruction) at `9ac977fb45366896bd6cc0d47f92fa23118efee6`:
    `src/moho/unit/tasks/CFactoryBuildTask.{h,cpp}`, `CUnitGuardTask.cpp`, `CBuildTaskHelper.h`,
    `src/moho/unit/core/UnitLuaGetters.cpp`, repository tree listing.
  - **Draiget/scfa-re**: issue #419, PR #395 (read via GitHub API).
  - **M28AI / M27AI** at `0d631ea9703a291cceb3a9be804b60d82dcbaa6f` (M28) and
    `b6f1a44160b9d7ae38bd3570bc0de5ba487c0f0b` (M27 hook): `lua/AI/M28Orders.lua`,
    `lua/AI/M28Factory.lua`, `lua/AI/M28Overseer.lua`, `hook/lua/sim/Unit.lua`,
    `hook/lua/AI/aiutilities.lua`.
  - **Public web:** forums.faforever.com topics (readable without login), wiki.faforever.com
    (AI-Modding page), springrts.com wiki, Steam community, GitHub issue pages via search.
- **Access limits encountered:**
  - The **forum search endpoint requires login** (`/search` redirects to OAuth); individual topic
    pages are public. One topic ("Quick AI brain question", with a relevant maudlin27 quote about
    tracking issued orders) was seen only through a search-engine snippet of
    `forum.faforever.com/category/11/modding-tools?page=3`; its exact permalink was **not resolved**
    and the quote is therefore recorded as snippet-only, not as a read thread.
  - **Discord message content requires an account** (see §7). No private channels were joined, no
    tokens requested, no exports used.
  - `raw.githubusercontent.com` is not reachable from this environment; file contents were fetched
    through `api.github.com` instead. Line numbers below were taken from the fetched blobs.
- **Negative results of the search (explicit):**
  - No public sim-Lua accessor to the active factory task, its `mCommand`, or any per-order id was
    found (enumeration of the registered native functions in `LuaCFuncs.h` contains no task getter;
    the only task-related entries are `CUnitScriptTaskGetUnit` / `CUnitScriptTaskSetAIResult`).
  - No `IsRepeatQueue` getter exists in the sim `Unit` annotations (only UI `UserUnit`).
  - No issue or discussion in `FAForever/fa` was found that establishes an order-to-unit join for
    factory builds (searches for `IssueBuildFactory`, `"build callback"`, `"command queue"`,
    `"repeat queue"` returned unrelated or adjacent topics only).
  - No indexed public Discord mirror with verifiable content about factory-order attribution was
    found; no claim is made about what Discord threads contain.
  - No third-party executables were run; no code was copied from repositories whose licenses do not
    permit it (see license column in §1).

### 1. Candidate table

Legend for "Proven": **code** = present in shipped or widely deployed source (behavior in a live
match still not re-tested here); **RE** = static reverse-engineering of the engine (address-tagged,
not executed); **report** = community/engineer statement or issue; **hypothesis** = proposed use
not yet demonstrated.

| # | Technique | Source (permalink) | Game / version | What the source does | Proven | Usable for our player-owned scenario? | Limits / counterexample | License |
|---|---|---|---|---|---|---|---|---|
| 1 | **M28 tracked-intent factory loop**: own intent ledger per unit, queue-length reconciliation (FIFO front-drop), start/built counters as confirmation, dedup before re-issue, bounded stuck-retry, blocker clearing | [M28Orders.lua `UpdateRecordedOrders` L185](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Orders.lua#L185), [`IssueTrackedFactoryBuild` L636](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Orders.lua#L636); [M28Factory.lua `IsFactoryReadyToBuild` L4675](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Factory.lua#L4675), [`DelayedCheckIfFactoryBuildingAndRetry` L4819](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Factory.lua#L4819), [`MovePotentialBlockingUnitsFromFactory` L4786](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Factory.lua#L4786), [`UpdateLastBuiltTracker` L8214](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Factory.lua#L8214) | FAF, live AI (M28AI devlog [topic/5331](https://forum.faforever.com/topic/5331/m28ai-devlog-v297)) | Keeps "what I ordered" locally; never attributes individual units to orders; confirms via start events and work progress; re-derives and re-issues after a bounded wait when nothing started | **code** (battle-tested at scale, but on AI-owned factories) | **Partially.** The ledger/confirmation pattern transfers; M28 clears factory queues (`IssueTrackedClearCommands`) and re-issues after ~5 s — both are unacceptable for us without extra guards (contract §3/§4) | Queue shrink is ambiguous: with Guard assist an entry can leave the root queue *before* the unit starts (candidate 6), so "shrink without start" is not proof of cancel; re-issue after 5 s can duplicate a delayed-but-valid order (paused factory, upgrade, blocked exit) | M28AI: license `NOASSERTION` (describe ideas only, no code copying); M27AI: GPL-3.0 |
| 2 | **Campaign PBM batch barrier**: `handle=BUILDING` → issue platoon build → poll `GetNumBuildOrders` over primary factory **and its guards** until 0 → form platoon from the real unit pool → timeout thread clears the stuck handle | [campaign-ai.lua `PBMCanFactoryBuildNextPlatoon` L762–775](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/aibrains/campaign-ai.lua#L762-L775), [`PBMFormPlatoons` L1341–1364](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/aibrains/campaign-ai.lua#L1341-L1364), [`PBMCanTryFormingPlatoon` L1322–1334](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/aibrains/campaign-ai.lua#L1322-L1334), [`PBMPlatoonTimeOutThread` L1683–1691](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/aibrains/campaign-ai.lua#L1683-L1691) | FAF shipped campaign AI (current develop) | Aggregate, source-blind batch completion: root+guards report zero outstanding orders before the next batch; formation validated against actual pool units; bounded timeout unsticks the pipeline | **code** | **Yes, as the batch barrier.** Matches our contract: membership decided from real registered units, not from orders | (a) `GetNumBuildOrders` completeness (esp. work dispatched to helpers) is unverified — premature zero → under-batch (recoverable by deficit re-order); (b) manual orders keep count>0 → barrier stuck until timeout, which then allows the next batch while old orders still exist → duplicate risk; PBM accepts this, we must not silently | fa repo: no SPDX license detected via API — link, do not copy |
| 3 | **BaseManagerUpgrade failsafe**: re-issue a factory upgrade if aggregate state shows nothing pending — explicit shipped precedent of *bounded automatic recovery* for lost orders | [BaseManager.lua `BaseManagerUpgrade` L1487–L1501](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/AI/OpAI/BaseManager.lua#L1487-L1501) | FAF shipped campaign/op AI | "If we were set to upgrade and the unit is not Upgrading/Building/BeingBuilt and has 0 build orders → issue the upgrade again" | **code** | **Yes, as a precedent for limited re-issue of a *known, single* obligation** (upgrades have a unique target blueprint per unit, so ambiguity is much lower than for batch units) | Works because upgrade obligations are self-identifying; for ordinary same-blueprint units the equivalent test cannot tell "my order vanished" from "already satisfied" — must not be copied verbatim | same as #2 |
| 4 | **Idle-factory aggregate checks** shipped in three places: `not Building and GetNumBuildOrders==0` (scenario framework), `Building or GetNumBuildOrders>0` across factories (assist distribution), guards counted separately | [ScenarioFramework.lua L1217](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/ScenarioFramework.lua#L1217), [aiutilities.lua `AIEngineersAssistFactories` L1134–L1144](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/AI/aiutilities.lua#L1134-L1144) | FAF shipped code | Aggregate "is this factory busy?" without any order identity | **code** | **Yes** as a *necessary-condition* signal only | Busy→idle transitions are not attributable; idle ≠ no obligation if helpers hold work invisibly (see #6); never sufficient alone | same as #2 |
| 5 | **Scenario unit-built triggers**: `CreateUnitBuiltTrigger(callback, unit, category)` → `unit:AddOnUnitBuiltCallback(callback, category)` — count units built by a *specific builder* filtered by category | [scenariotriggers.lua L450–L452](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/scenariotriggers.lua#L450-L452) | FAF shipped scenario framework | Campaign scripts wait for "N units of category built by X" without order ids | **code** | **Yes** — this is builder-level, source-blind counting, exactly the attribution level our contract already accepts | Cannot distinguish same-blueprint manual orders (irrelevant for membership, relevant for obligation counts) | same as #2 |
| 6 | **Guard/queue scheduler invariants from RE**: helper dispatch takes entries from the *guarded* root's queue: head is skipped unless `count>1` or single-command-with-repeat; taken `count==1` entries are **removed** from the root queue, `count>1` decremented, repeat entries moved to back; the guard-dispatched `CFactoryBuildTask` is created with `command = nullptr` (root's queue command not linked), keeping only `mRallyPointUnit`; own-queue dispatch keeps the command | faf-re [`CUnitGuardTask.cpp` `TryDispatchFactoryOrUpgradeFromGuardQueues` L1128–L1216 (Create calls at L1158 and L1209)](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitGuardTask.cpp#L1128-L1216); [`CFactoryBuildTask.h` `mCommand`/`mBuildHelper`/`InheritCommandsTo` L122–L152](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.h#L122-L152) | SC: FA reconstruction (`faf-re` pin `9ac977f`), addresses tagged to retail binary | Explains *why* visible queues are not the obligation history: work can be dispatched out of a queue before any start event, and the helper's task has no command link at all | **RE**, not executed on the target FAF binary | **As hypotheses for probes and for designing the accounting — not as facts.** Confirms your lead: the task→command link exists but is *absent exactly on the common Guard path*; a Lua accessor (none exists, see #7) would still not fix helper attribution | If confirmed: queue-shrink-without-start can be a legitimate dispatch, not a cancel — the naive M28 reconciliation would misclassify it (see §3A-C2). If RE is wrong on the target build, probes E1–E2 below decide | faf-re: custom **source-available, not open source** license ("see LICENSE"); ideas described, no code copied |
| 7 | **No accessor exists** to tasks/commands from sim Lua: the full registered native function list has no task getter; sim `GetCommandQueue` returns a snapshot copy with only `commandType, x/y/z, targetId, blueprintId` (no count, no id, no source) | faf-re [`UnitLuaGetters.cpp` `cfunc_UnitGetCommandQueueL` L1455–L1496](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaGetters.cpp#L1455-L1496); [FA-Binary-Patches `LuaCFuncs.h` (e.g. `UnitGetCommandQueue` L523, `IssueBuildFactory` L619, `CUnitScriptTaskGetUnit` L230)](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h); [master `SimGetCommandQueue.cpp`](https://github.com/FAForever/FA-Binary-Patches/blob/master/section/SimGetCommandQueue.cpp); [annotation `UnitCommand` fields](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/engine/Sim/Unit.lua#L56-L64) | FAF current + patches `b8f962b` | Negative result: the internal `mCommand`/`mBuildHelper` chain **cannot be reached from existing sim Lua**; `_c_object` userdata identity (locally distinguishing entries in probe v07) has no field access and no proven link to a built unit | **code/RE** | Only as a **boundary**: using the internal link requires an engine patch or a native extension — never present it as something the current mod can do | Absence of a found accessor is not a proof of impossibility for undocumented entry points; the enumerated registered-function list makes it unlikely | FA-Binary-Patches: MIT |
| 8 | **`Unit:SetBlockCommandQueue(block)` + unit state `BlockCommandQueue`** — shipped sim API; the game itself freezes a factory's queue during roll-off and a human commander's queue during scenario warp-in | [annotation engine/Sim/Unit.lua L509 and state list L50](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/engine/Sim/Unit.lua#L509); usage [FactoryUnit.lua L271, L295, L394](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/sim/units/FactoryUnit.lua#L271); scenario use [`CommanderWarpDelay` in lua/sim/ScenarioUtilities.lua L536–L542](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/sim/ScenarioUtilities.lua#L536-L542) | FAF shipped | A potential **state barrier**: a short block could create a window where "issue → read back queue" is not racing against consumption | **code** (API exists and is used by shipped code); the barrier *use* is **hypothesis** | Maybe, as a 1–2 tick verification window on our own registered factories; must stay bounded and player-visible-safe | Unknown: whether blocking prevents only task dispatch or also queue edits; interaction with in-flight helper dispatch and roll-off; a stuck block would freeze production (the game only unblocks in its own code paths). Any use is experimental until E3 passes, including replay/desync checks | same as #2 |
| 9 | **`GetCurrentCommandSource()`** — sim API returning the army index of the current command source during a callback | [engine/Sim.lua L620–L626](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/engine/Sim.lua#L620-L626); used in [SimCallbacks.lua](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/SimCallbacks.lua) | FAF current | Army-level, context-bound source attribution | **code** | Almost not: our orders and the player's usually share one army; no per-order identity, no post-hoc read | Shared-army/co-op makes army ≠ player; only valid inside the callback context | same as #2 |
| 10 | **Player workarounds for queue hazards** (community practice): Shift-queue assist to avoid destroying current production; use a second assisting factory for one-off units instead of touching the repeat queue; disable the draggable build queue after it was destroying orders; stop + re-queue to reset repeat | [topic/4804 Make single units without destroying queue](https://forum.faforever.com/topic/4804/make-single-units-without-destroying-queue/1) (arma473, veteranashe, MostLostNoob, Azoth-), [topic/7612 disable factory assist (shift-click advice)](https://forum.faforever.com/topic/7612/disable-factory-assist), [topic/1349 Problems with build queue from factories](https://forum.faforever.com/topic/1349/problems-with-build-queue-from-factories) (Tex/ThomasHiatt: draggable queue destroying in-progress builds), [patch thread topic/3034](https://forum.faforever.com/topic/3034/game-patch-3728/16) | FAF 2021–2024 | Real players solve "no safe selective queue operation" by **process design** (shift-queue, second factory, feature off), not by order identity | **report** (public threads read) | As risk-model evidence and as a reminder that the engine/UI can silently cancel in-progress builds during queue edits — our recovery must expect such losses | These workarounds manipulate the player's own queue; the mod must not adopt them (contract: never rewrite manual queues) | forum content (cite only) |
| 11 | **Engine silently drops orders with no callback** (official statements): pathing gives up → command lost, "there is no callback when that happens"; assist rework closed with "the exact change … is applied by the engine and we just get informed … We can not intercept it" | [issue #3093 comments (Garanas, 2020/2022)](https://github.com/FAForever/fa/issues/3093), [issue #3608 (Garanas)](https://github.com/FAForever/fa/issues/3608), related [issue #4416 MP order loss](https://github.com/FAForever/fa/issues/4416), [issue #799 stun loses orders](https://github.com/FAForever/fa/issues/799) | FAF, multiple builds | Establishes that **absence of events proves nothing in either direction**: orders can vanish with no signal, and engine-applied changes cannot be intercepted from Lua | **report** (maintainer statements) | Yes — as a hard constraint on any "wait for a cancel event" design: there is no reliable cancel event for every loss mode | The cited pathing loss concerns movement/attack commands, not factory build entries; factory-specific loss modes still need E4 | issue text (cite only) |
| 12 | **UI-side interception/observation** (`ValidateAssist` sim callback hook, `HandleEvent` input eating, `OnCommandIssued`) | [topic/7612 (clyf's description)](https://forum.faforever.com/topic/7612/disable-factory-assist); anti-cheat boundary in [topic/1601 (Jip/Uveso)](https://forum.faforever.com/topic/1601/is-there-a-way-to-automate-structures-builds-mex-specifically) | FAF current | UI can filter or observe player orders before/independently of sim | **code/report** for the mechanisms; effectiveness as provenance = **hypothesis** | Only as an **advisory hint** to trigger re-checks: UI events are local, not an atomic sim barrier; UI mods issuing sim commands are treated as cheating | Misses orders issued without the hooked path; cannot be authoritative for desync-sensitive decisions (see also `OnCommandIssued` notes in `REPORT-ORDER-UNIT.md`) | forum content (cite only) |
| 13 | **Spring/BAR engine pattern**: every queued command gets a unique `tag`; `Spring.GetUnitCommands` exposes it; `UnitCommand`/`UnitCmdDone` callins deliver `cmdTag` on acceptance and completion; `CMD.REMOVE` deletes by tag | [springrts wiki Lua CMDs (tags, CMD.INSERT/REMOVE)](https://springrts.com/wiki/Lua_CMDs), [Lua:Callins (`UnitCommand`, `UnitCmdDone`, `AllowCommand` with cmdTag)](https://springrts.com/wiki/Lua:Callins) | Spring RTS / BAR (docs current) | The *principle* another RTS ships: exact order identity + completion join + selective cancel, i.e. precisely what FAF sim Lua lacks | **code** (documented engine API) | **No direct transfer** — different engine. Value: it specifies what a FAF engine patch would need to expose (tag in sim queue + done-callback with tag) and proves the design is realistic in RTS engines | Mechanism of another game is not evidence of anything in FAF; BAR/Spring scheduling semantics differ (e.g. factory build queues are per-unitDef entries) | wiki content (cite only) |
| 14 | **scfa-re architecture**: sim publishes per-view command records with ids to the client UI in lockstep; planned-factory pre-orders keep orders on a proxy until the factory starts | [scfa-re issue #419](https://github.com/Draiget/scfa-re/issues/419), [scfa-re PR #395](https://github.com/Draiget/scfa-re/pull/395) | Reconstruction project (active 2026) | Confirms command ids exist engine-side and are already modelled for UI; planned factories carry orders across a state transition | **RE/code** in the reconstruction only | No — current FAF has neither the record lane nor the planned-factory proxy; any use is an engine-change proposal | Reconstruction ≠ retail behavior; PR #395 is gated behind a default-off game option in that project | scfa-re: source-available license (describe only) |

### 2. What this means for the internal `mCommand` lead

- The lead is **confirmed as real and as insufficient**:
  - `CFactoryBuildTask` keeps `WeakPtr<CUnitCommand> mCommand` (+ `mHasCommand`), a `CBuildTaskHelper`
    (which tracks the build focus/unit and progress) and `mBlueprint`
    ([header L140–L152](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.h#L140-L152)).
  - On the **common Guard path** the task is created with `command = nullptr`
    ([CUnitGuardTask.cpp L1209](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitGuardTask.cpp#L1209));
    the command is only passed when the helper dispatches from its *own* queue (L1158). So even a
    hypothetical Lua getter would return no command for the classic "helper pulls root's queue"
    case, which is exactly the case our Guard accounting cares about.
  - There is **no sim-Lua accessor** to the task or its command (candidate #7). Using the internal
    link therefore requires an engine patch/native extension — it must never be described as
  something the current mod can do.
- Additionally the RE shows **why** aggregate accounting must be careful: a `count==1` entry can be
  removed from the root queue at helper dispatch time, *before* any start event
  ([L1195–L1210](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitGuardTask.cpp#L1195-L1210)).
  If true on the target build, "queue shrank and no start happened" is *not* a cancel signal while
  guards are attached. This is a testable prediction (probe E1), not a fact yet.

### 3. Deep models of the strongest candidates

#### 3A. M28-style tracked-intent loop (candidate #1), adapted to our contract

Step by step (`player changes queue → what we see → ledger change → next-order decision`):

1. **Before issuing:** record intent `{bp, count, ticket}` in a local ledger; dedup rule: if the last
   recorded intent is the same factory-build `bp` and the queue snapshot still contains it, do not
   issue again. (M28: `IssueTrackedFactoryBuild` L636.)
2. **Player edits the queue:** sim sees only the *result* of polling `GetCommandQueue()` — there is
   no sim event for an edit. M28 reconciles by length: actual < recorded → drop the oldest recorded
   entries; actual == 0 → clear ledger (`UpdateRecordedOrders` L185–L241). Our ledger must instead
   classify every shrink as *consumption* (a start followed) vs *removal without start* (cancel,
   loss, or — with guards — RE-predicted dispatch, candidate #6), because our contract forbids
   re-issuing over a deliberate cancel.
3. **Confirmation:** a start (`OnStartBuild` with `built`, source-blind) moves one intent to
   `active`; completion (`OnStopBuild` + fraction==1 + alive + owner) moves it to `ready`. M28's
   per-factory `refiTotalBuildCount` ("Total number of units the factory has built",
   [M28Factory.lua L37](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Factory.lua#L37);
   increment site not pinned in this pass) plays the same confirmation role.
4. **Next-order decision:** factory "ready" = `GetFractionComplete()==1`, `GetWorkProgress()==0`,
   not `Building`/`Upgrading`/`Busy`, and (`Guarding` or empty queue)
   (`IsFactoryReadyToBuild` L4675) — plus our own: no unresolved intents, batch deficit > 0,
   repeat known-false, no in-flight `SimCommand` question.
5. **Stuck path (M28 only, needs adaptation):** if nothing started for ~5 s after an order,
   M28 clears blockers and re-derives/re-issues (`DelayedCheckIfFactoryBuildingAndRetry` L4819).
   For us this is only admissible as *bounded, deficit-only, logged* recovery in cases where
   cancellation is excluded; otherwise the explicit risk-confirmation path from PR #32 remains.

**Invariants M28 relies on:** (I1) queue length ≥ recorded intents in normal operation;
(I2) one start event per produced unit; (I3) rising work progress ⇒ an effective order exists;
(I4) empty queue + zero work progress + not Building ⇒ no effective order. I1–I4 are
battle-tested *for AI-owned factories without guards-in-the-middle*; none is proven for our
player-owned + Guard configuration.

**Known alternative explanations for every anomaly:** queue shrink ∈ {consumed, cancelled in UI,
drag-reordered, removed by engine loss (#31), RE-predicted guard dispatch (#6)}; missing start ∈
{order still queued behind an upgrade, factory paused, helper not yet dispatched, event loss,
order truly lost}.

**Controlled counterexample (must be shown in tests):** guards attached, root queue `[X×1]` (mod's
intent), helper takes the entry per RE → queue becomes empty, no start yet → naive M28
reconciliation clears the ledger → deficit re-order fires → **two X's** for one needed slot. This
is the single most dangerous misclassification for our mod; probes E1/E2 decide whether it is real
on the target build.

#### 3B. Campaign PBM aggregate barrier (candidate #2)

1. `PBMSetHandleBuilding` marks slot `BUILDING` and `BuildPlatoon(...)` issues the orders (L1285–L1286).
2. Each cycle computes `numBuildOrders = root:GetNumBuildOrders(ALLUNITS)`; if 0, sums guards'
   counts and treats a guard in `Building` state as 1 (L1341–L1364).
3. Next batch is issued only when `PBMCanFactoryBuildNextPlatoon` sees root and all guards at 0
   orders and root not building (L762–L775); platoon formation additionally requires
   `numBuildOrders == 0` *and* the handle (L1322–L1334) and then validates the actual pool units
   via `CanFormPlatoon` (L1376–L1393).
4. `PBMPlatoonTimeOutThread` clears the handle after `BuildTimeOut` seconds (min 5, default 600,
   L1683–L1691) — the pipeline cannot wedge forever; overlap of a second batch with leftover
   orders is *accepted* by that design.

**Our adaptation:** same barrier, but (a) deficit computed against registered members, not a pool
scan alone; (b) timeout does **not** silently start a new batch — it surfaces a state and uses the
explicit confirmation path (contract §5); (c) zero-barrier is combined with start-count evidence
(members started this batch) so a premature zero (helper work invisible to `GetNumBuildOrders`)
is caught.

**Counterexample:** player keeps a manual non-squad unit order on the root forever → PBM's
condition never reaches 0 → PBM would wait for its timeout; our variant must instead *not* treat
foreign manual orders as our batch's obligations (exclude by intent ledger, keep them as
`UNATTRIBUTED`, and let the batch close on "our intents resolved + our members present").

#### 3C. Guard/queue RE invariants as *predictions* (candidate #6)

Predictions to verify before any accounting rule depends on them:

- **P1:** with guards and a non-repeat queue, entries after the head can disappear from the root
  queue *before* their unit starts (dispatch to helper).
- **P2:** `GetNumBuildOrders` on root and/or helpers still reflects that in-flight work (otherwise
  both PBM's barrier and any aggregate barrier fire early).
- **P3:** head of queue is left to the root unless `count>1` or single-command-with-repeat.
- **P4:** repeat flag read for dispatch decisions is the *guarded* factory's, not the helper's.

If P1/P2 hold simultaneously, the safe aggregate rule is: **batch complete ⇔ all of (our intents
resolved by start+completion) ∧ (root+guards `GetNumBuildOrders` sum == 0) ∧ (no
`Building`/`Busy` state anywhere in the observed guard graph)** for two consecutive polls — and
even then a leftover *manual* obligation can keep the sum non-zero, which is why the ledger (ours)
and the aggregate (engine's) must be combined, never substituted for each other.

If P1 is false (entries persist until start), plain queue snapshots regain value and the M28
reconciliation becomes safer. Either outcome is useful; neither is assumed.

#### 3D. `SetBlockCommandQueue` receipt window (candidate #8, experimental)

Hypothesis: block(→ snapshot stable) → issue → read back → unblock gives a *receipt* ("the entry
was accepted") without racing consumption. This does not solve attribution — only proves
presence at a barrier. Counterexamples to test first: does the player's UI still edit the queue
while blocked; does a helper dispatch still drain entries while blocked; does blocking during
roll-off (where the game already blocks) double-apply; does a 1–2 tick block show up in replays
differently. Until E3 passes in single-player *and* two-client replay, this stays experimental and
must not ship.

### 4. Experiment plans

**Mock tests (no game; extend the PR #32 regression matrix):**

- M1: event sequences `issue → queue-shrink-without-start` with guards on/off, asserting the
  classifier picks {cancel, dispatch-hypothesis, unknown} and never auto-reissues on
  {cancel, unknown}; `unknown` keeps the reservation (current v79 behavior preserved).
- M2: same-blueprint manual order interleaved with mod intent (both directions), asserting
  membership fills from any source and obligation count never double-charges; the "player cancels
  mod's X, mod must not re-buy" case is asserted as *no automatic re-issue*.
- M3: upgrade/pause/nil-issue/duplicate-callback variants; assert reservations survive and no
  infinite retry loop appears (bounded attempts then explicit state).
- M4: PBM-style barrier with injected premature-zero (helper work invisible) → assert deficit
  re-order only after start-count evidence, not on first zero.
- What mocks **cannot** show: real queue semantics, helper dispatch, callback timing, replay
  determinism — every classifier constant stays marked unverified.

**In-game probes (single player, pinned FAF build, diagnostic-only mod, no orders issued):**

- **E1 (Guard dispatch):** root queue `[A×1,B×1,C×1]` (repeat off) + one already-guarding helper;
  per-tick snapshots of both queues, `GetNumBuildOrders` on both, all start/stop events. Refutes
  P1 if entries persist until their start; measures exactly when entries leave the root queue.
- **E2 (aggregate semantics):** record `GetNumBuildOrders(ALLUNITS)` on root and helper in states:
  idle, root building, helper building a root-dispatched unit, paused, upgrading, repeat on. This
  decides whether an aggregate zero can mean "batch done".
- **E3 (block barrier):** issue one order under a 1–2 tick block, read back, unblock; then repeat
  with a concurrent UI edit during the block; finish with a replay re-watch for divergence.
- **E4 (cancel vs silent loss):** cancel a queued entry via UI vs cancel the in-progress build
  (fraction<1 stop) vs leave it pending behind an upgrade; capture whether any event fires (expect:
  none for queued-entry removal — consistent with #11).
- **E5 (same-blueprint race):** issue mod X, immediately order X manually; observe start order and
  fill behavior; confirms source-blind membership and quantifies the duplicate window.
- **E6 (mid-batch upgrade):** root upgrade between issue and start; assert obligations suspend,
  not cancel (mirrors v78 observation, now with controlled inputs).

**Network / replay:**

- N1: two-client lobby, identical diagnostic build, run E1 and E5; compare `game_*.log` event
  streams and watch for desync prompts; mod decisions must use only sim state (no UI reads, no
  wall clock, deterministic iteration order over EntityIds).
- N2: re-watch saved replays of N1 matches; any divergence invalidates the candidate for release.
- N3: load/stress: 4+ factories with guards, long queues (>64 entries → the documented
  `QUEUE_TOO_LARGE_OR_UNKNOWN` stop must trigger instead of parsing).
- A single mock suite or a single single-player match proves none of N1–N3.

### 5. Ranking (usefulness vs risk)

1. **Aggregate barrier + source-blind membership + deficit-only re-order** (PBM #2 + triggers #5,
   guarded by start-count evidence) — **no engine patch**; error mode is *under*-ordering (safe,
   recoverable); needs E2. Best foundation.
2. **Trusted-intent ledger with classification of every queue shrink** (M28 #1 adapted) — no
   patch; enables precise deficits and dedup; needs E1/E4; must diverge from M28 by *not*
   re-issuing over detected cancels.
3. **Explicit-confirmation fallback of PR #32 for unresolved intents** — stays as the safety net
   for anything the first two cannot classify; this is the honest cost of no provenance.
4. **RE-driven probe campaign (E1/E2)** — prerequisite, no patch, may *falsify* naive rules;
   cheapest experiment with the highest information gain.
5. **`SetBlockCommandQueue` receipt window (#8)** — no patch but player-visible interference;
   experimental until E3/N1 pass; even then only shrinks the race window, never attributes.
6. **UI-side hints (#12)** — advisory only, never authoritative.
7. **Engine patch: per-order token/tag, or task→command accessor, or Spring-like `cmdTag`**
   (#7/#13/#14) — the only path to *exact* provenance and selective cancel; must be designed to
   cover the Guard case where the command link is currently `nullptr`; would become a hard
   dependency on a specific FAF build and must be reported as such, never as existing-mod behavior.

**Honest trade-off:** without an engine patch, any automatic re-order carries a residual risk of
an extra unit whenever (a) the engine silently drops an order (#11), (b) a queue shrink is
misclassified, or (c) a start event is delayed past the retry timer. The design above minimizes
that window (single-in-flight intents, two-signal completion, deficit-only retries, cancel
detection) but cannot drive it to zero; PR #32's explicit risk-confirmation remains the only
zero-blind-duplicate path for cases that stay unclassified. Conversely, freezing all production on
every ambiguity (pure v79) trades zero duplicates for possibly permanent stalls — the ranking
above prefers recovering *verifiable* deficits automatically and reserving confirmation only for
the genuinely unverifiable remainder.

### 6. What was *not* changed

Game code, releases, and user data were not modified by this research. This document is the only
artifact. No executables from third-party sources were run; no code was copied from
non-permissive licenses (faf-re/scfa-re are source-available; M28AI has no SPDX assertion —
both described by idea and permalink only).

### 7. Discord coverage (separate section)

- **What is publicly visible without an account:** the official FAF Discord invite and discovery
  pages ([invite](https://discord.com/invite/mXahVSKGVb),
  [discovery page](https://discord.com/servers/forged-alliance-forever-197033481883222026)), the
  AI-development Discord invite linked from the public wiki
  ([AI-Modding page](https://wiki.faforever.com/en/Development/AI/AI-Modding)), and one *specific
  message link* quoted in a public GitHub PR
  ([scfa-re PR #395 body → `ptb.discord.com/channels/197033481883222026/1076465987643256853/1570515795144871989`](https://github.com/Draiget/scfa-re/pull/395)).
- **Access method and limits:** searches were run through the available web search for indexed
  `discord.com/channels` content related to FAF factory queues / build callbacks / `IssueBuildFactory`.
  Discord message pages **require an account** in this environment; no login was requested from the
  user, no tokens or exports were used, and no private channel was joined. The one concrete message
  link above could not be opened without authorization, so its content was **not** read.
- **Conclusion:** Discord discussions about production-order attribution are **not covered** by this
  survey. No statement in this document rests on Discord content, and no claim is made about what
  any Discord thread does or does not say. If a future pass runs with an authorized Discord session,
  the three starting points above (AI-FAQ channel id `832635241318318090` referenced publicly on
  the forums, the AI-development Discord, and the scfa-re thread) are the concrete places to look.

### 8. Permalink index of everything cited in this section

- FAF source (`FAForever/fa@0cd0b45`): campaign AI barrier L762/L1322/L1341/L1683; BaseManager
  failsafe L1491; ScenarioFramework L1217; aiutilities L1134; scenariotriggers L450;
  engine/Sim.lua `IssueBuildFactory` L781, `GetCurrentCommandSource` L625; engine/Sim/Unit.lua
  `UnitCommand` L56, `GetNumBuildOrders` L247, `GetGuardedUnit/GetGuards` L217/L222,
  `SetBlockCommandQueue` L509; FactoryUnit roll-off L271/L295/L394.
- Patches (`FA-Binary-Patches@b8f962b` + master): `LuaCFuncs.h`, `section/SimGetCommandQueue.cpp`,
  `changelog.md` L300–L323 (sim queue fields; UI order-id patch).
- RE (`Draiget/faf-re@9ac977f`): `CUnitGuardTask.cpp` L1128–L1216; `CFactoryBuildTask.h`
  L122–L152; `CBuildTaskHelper.h` (focus/progress helper); `UnitLuaGetters.cpp` L1455–L1496.
  License: source-available, not open source.
- M28/M27: `M28Orders.lua` L89/L185/L636; `M28Factory.lua` L37/L4675/L4786/L4819/L8214;
  `M28Overseer.lua` (build-count reads). Licenses: M28AI `NOASSERTION`, M27AI GPL-3.0.
- Issues: FAForever/fa #3093, #3608, #4416, #799, #262, #2; scfa-re #419, PR #395.
- Forum topics (public, read without login): 4804, 7612, 1349, 3034, 6422, 1601, 5331.
- Other engine: springrts.com wiki `Lua_CMDs`, `Lua:Callins`.
- Wiki: wiki.faforever.com `Development/AI/AI-Modding`.
