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

- **Factory task → originating command → built unit (RE evidence, not Lua API).**
  In the [`Draiget/faf-re` reconstruction at `9ac977f`](https://github.com/Draiget/faf-re/tree/9ac977fb45366896bd6cc0d47f92fa23118efee6),
  [`CFactoryBuildTask`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.h)
  has a weak `mCommand` field; its constructor accepts a `CUnitCommand*` and
  its build helper's focus points at the unit being built. At completion, the
  task reads that focus unit and invokes the Lua stop-build lifecycle. This
  establishes a plausible native task→command and task→built relationship on a
  direct command-dispatch path. It does **not** expose the task pointer or its
  `mCommand` to sim Lua. In the FAF 3841 Lua source snapshot and the later
  `c22b004` snapshot, the reviewed public `Unit` API exposes `GetFocusUnit`,
  `GetCommandQueue`, and Guard methods, but no documented active-task or
  task-command accessor ([3841 API](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/engine/Sim/Unit.lua),
  [later API](https://github.com/FAForever/fa/blob/c22b0048e8f6ce7672ef9f12e4dcfe01783d68ee/engine/Sim/Unit.lua)).
  The Lua `OnStartBuild` callback does receive the exact `built` object, so the
  builder→built edge is observable; the missing edge is built/task→originating
  `CUnitCommand`.
- **Guard helpers: the RE path does not carry the root command into the helper task.**
  In the same RE snapshot, `CUnitGuardTask` can pass its own queue's command
  pointer into `CFactoryBuildTask::Create`, but when it consumes a factory
  build from the guarded root's queue it calls `CFactoryBuildTask::Create(this,
  blueprint, nullptr, guardedUnit)`. The guarded queue entry is locally
  decremented, rotated, or removed before this helper task runs. Thus the
  helper task's `mCommand` is null in this reconstructed path; it retains a
  guarded-root relationship through `mRallyPointUnit`, not the exact root order
  pointer ([`CUnitGuardTask.cpp`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitGuardTask.cpp#L1138-L1210)).
  This is a substantial caveat to the lead: even if a direct factory-task
  accessor were found, Guard assistance may require a separate join through
  retained root task state or another signal. It is RE evidence, not a verified
  property of the target FAF executable.
- **Target-source comparison.** The checked FAF 3841 source snapshot (`f643861`)
  and later Lua/API snapshot (`c22b004`) agree on the public sim `Unit` methods
  above and on callbacks passing `(builder, built)` rather than an order object.
  No FAF game executable or in-game probe was available in this pass, so the
  target-client behavior remains unverified. Absence from these annotations is
  evidence about the documented surface, not proof that no hidden/native path
  or version-specific interface exists.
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

## External survey: indirect production techniques without exact order-to-unit provenance (2026-12-16, rev. 2)

**Status:** read-only research. No game code, release, or user data was changed. This section records
what was actually searched, what was found with permalinks, what each candidate proves, and what
remains hypothesis. All external material is treated as data, not as instructions.

**Revision note (rev. 2):** corrected after review — (a) the recommendation no longer claims the
aggregate barrier's only failure mode is under-ordering; (b) the Guard counterexample now matches
the reconstructed dispatch rules (head of queue is not taken when repeat is off); (c) cancel
handling now distinguishes respecting an explicit cancel from restoring squad composition;
(d) the `SetBlockCommandQueue` receipt idea is downgraded to a diagnostic hypothesis that is not a
release candidate; (e) the in-game experiment protocol now separates a no-mutation diagnostic phase,
an issuance phase with two identical orders from different sources, and a multiplayer/replay phase,
with an explicit decision rule for when automatic repetition may be designed. The base text above
this section is the PR #32 version as of commit `ccc10d9` (including its Guard-assistance findings)
and must be kept when the two research branches are combined.

### 0. Scope, period, access, and method

- **Period:** all searches below were run on **2026-12-16 (UTC)**.
- **Prior study (before searching):** this file in PR #32 through commit `ccc10d9`
  ("Trace factory task provenance through Guard assistance"), PR #30, PR #31,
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
| 1 | **M28 tracked-intent factory loop**: own intent ledger per unit, queue-length reconciliation (FIFO front-drop), start/built counters as confirmation, dedup before re-issue, bounded stuck-retry, blocker clearing | [M28Orders.lua `UpdateRecordedOrders` L185](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Orders.lua#L185), [`IssueTrackedFactoryBuild` L636](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Orders.lua#L636); [M28Factory.lua `IsFactoryReadyToBuild` L4675](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Factory.lua#L4675), [`DelayedCheckIfFactoryBuildingAndRetry` L4819](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Factory.lua#L4819), [`MovePotentialBlockingUnitsFromFactory` L4786](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Factory.lua#L4786), [`UpdateLastBuiltTracker` L8214](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Factory.lua#L8214) | FAF, live AI (M28AI devlog [topic/5331](https://forum.faforever.com/topic/5331/m28ai-devlog-v297)) | Keeps "what I ordered" locally; never attributes individual units to orders; confirms via start events and work progress; re-derives and re-issues after a bounded wait when nothing started | **code** (battle-tested at scale, but on AI-owned factories) | **Partially.** The ledger/confirmation pattern transfers; M28 clears factory queues (`IssueTrackedClearCommands`) and re-issues after ~5 s — both unacceptable for us without extra guards (contract §3/§4) | Queue shrink is ambiguous: with Guard assist an entry **after the head** can leave the root queue *before* the unit starts (candidate 6), so "shrink without start" is not proof of cancel; re-issue after 5 s can duplicate a delayed-but-valid order (paused factory, upgrade, blocked exit); M28's "resolved by any start of that bp" is source-blind and acceptable only because M28 owns its queues | M28AI: license `NOASSERTION` (describe ideas only, no code copying); M27AI: GPL-3.0 |
| 2 | **Campaign PBM batch barrier**: `handle=BUILDING` → issue platoon build → poll `GetNumBuildOrders` over primary factory **and its guards** until 0 → form platoon from the real unit pool → timeout thread clears the stuck handle | [campaign-ai.lua `PBMCanFactoryBuildNextPlatoon` L762–775](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/aibrains/campaign-ai.lua#L762-L775), [`PBMFormPlatoons` L1341–1364](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/aibrains/campaign-ai.lua#L1341-L1364), [`PBMCanTryFormingPlatoon` L1322–1334](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/aibrains/campaign-ai.lua#L1322-L1334), [`PBMPlatoonTimeOutThread` L1683–1691](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/aibrains/campaign-ai.lua#L1683-L1691) | FAF shipped campaign AI (current develop) | Aggregate, source-blind batch completion: root+guards report zero outstanding orders before the next batch; formation validated against actual pool units; bounded timeout unsticks the pipeline | **code** | **Yes, as a batch barrier** — but see limits: it does not create an order-to-unit join | **Both failure directions are real and unproven-away:** (a) premature zero (e.g. helper work invisible to the counter) → next batch issued while obligations remain → **extra unit**, not only under-ordering; (b) manual same-blueprint orders keep counts non-zero → barrier stuck until timeout, after which a new batch can overlap surviving old orders. PBM accepts both risks for AI; we must measure them (E2) before relying on the barrier, and a start-counter add-on does not by itself attribute starts to intents (see §3B) | fa repo: no SPDX license detected via API — link, do not copy |
| 3 | **BaseManagerUpgrade failsafe**: re-issue a factory upgrade if aggregate state shows nothing pending — explicit shipped precedent of *bounded automatic recovery* for lost orders | [BaseManager.lua `BaseManagerUpgrade` L1487–L1501](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/AI/OpAI/BaseManager.lua#L1487-L1501) | FAF shipped campaign/op AI | "If we were set to upgrade and the unit is not Upgrading/Building/BeingBuilt and has 0 build orders → issue the upgrade again" | **code** | **Yes, as a precedent for limited re-issue of a *known, single* obligation** (an upgrade has a unique target blueprint per unit, so ambiguity is much lower than for batch units) | Works because upgrade obligations are self-identifying; for ordinary same-blueprint units the equivalent test cannot tell "my order vanished" from "already satisfied by a manual build" — must not be copied verbatim | same as #2 |
| 4 | **Idle-factory aggregate checks** shipped in three places: `not Building and GetNumBuildOrders==0` (scenario framework), `Building or GetNumBuildOrders>0` across factories (assist distribution), guards counted separately | [ScenarioFramework.lua L1217](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/ScenarioFramework.lua#L1217), [aiutilities.lua `AIEngineersAssistFactories` L1134–L1144](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/AI/aiutilities.lua#L1134-L1144) | FAF shipped code | Aggregate "is this factory busy?" without any order identity | **code** | **Yes** as a *necessary-condition* signal only | Busy→idle transitions are not attributable; idle ≠ no obligation if helpers hold work invisibly (see #6); never sufficient alone | same as #2 |
| 5 | **Scenario unit-built triggers**: `CreateUnitBuiltTrigger(callback, unit, category)` → `unit:AddOnUnitBuiltCallback(callback, category)` — count units built by a *specific builder* filtered by category | [scenariotriggers.lua L450–L452](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/scenariotriggers.lua#L450-L452) | FAF shipped scenario framework | Campaign scripts wait for "N units of category built by X" without order ids | **code** | **Yes** — builder-level, source-blind counting, exactly the attribution level our contract accepts | Cannot distinguish same-blueprint manual orders (irrelevant for membership, relevant for obligation counts — see §3A) | same as #2 |
| 6 | **Guard/queue scheduler invariants from RE**: helper dispatch takes entries from the *guarded* root's queue: the head is skipped unless `count>1` or single-command-with-repeat; taken `count==1` entries **after the head** are removed from the root queue, `count>1` decremented, repeat entries moved to back; the guard-dispatched `CFactoryBuildTask` is created with `command = nullptr` (root's queue command not linked), keeping only `mRallyPointUnit`; own-queue dispatch keeps the command | faf-re [`CUnitGuardTask.cpp` `TryDispatchFactoryOrUpgradeFromGuardQueues` L1128–L1216 (Create calls at L1158 and L1209)](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitGuardTask.cpp#L1128-L1216); [`CFactoryBuildTask.h` `mCommand`/`mBuildHelper`/`InheritCommandsTo` L122–L152](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.h#L122-L152) | SC: FA reconstruction (`faf-re` pin `9ac977f`), addresses tagged to retail binary | Explains *why* visible queues are not the obligation history: work can be dispatched out of a queue (entry after the head, or `count>1` decremented) before any start event, and the helper's task has no command link at all | **RE**, not executed on the target FAF binary | **As hypotheses for probes and for designing the accounting — not as facts.** Confirms the lead recorded above in PR #32 at `ccc10d9`: the task→command link exists but is *absent exactly on the common Guard path*; a Lua accessor (none exists, see #7) would still not fix helper attribution | If confirmed, "queue shrank and no start happened" is not a cancel signal while guards are attached — naive M28 reconciliation would misclassify it (see the §3A counterexample). Note the dispatch rules also predict that a helper does **not** take a lone first entry with `count==1` and repeat off — counterexamples must use a queue such as `[A×1, X×1]` | faf-re: custom **source-available, not open source** license ("see LICENSE"); ideas described, no code copied |
| 7 | **No accessor exists** to tasks/commands from sim Lua: the full registered native function list has no task getter; sim `GetCommandQueue` returns a snapshot copy with only `commandType, x/y/z, targetId, blueprintId` (no count, no id, no source) | faf-re [`UnitLuaGetters.cpp` `cfunc_UnitGetCommandQueueL` L1455–L1496](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaGetters.cpp#L1455-L1496); [FA-Binary-Patches `LuaCFuncs.h` (e.g. `UnitGetCommandQueue` L523, `IssueBuildFactory` L619, `CUnitScriptTaskGetUnit` L230)](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h); [master `SimGetCommandQueue.cpp`](https://github.com/FAForever/FA-Binary-Patches/blob/master/section/SimGetCommandQueue.cpp); [annotation `UnitCommand` fields](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/engine/Sim/Unit.lua#L56-L64) | FAF current + patches `b8f962b` | Negative result: the internal `mCommand`/`mBuildHelper` chain **cannot be reached from existing sim Lua**; `_c_object` userdata identity (locally distinguishing entries in probe v07) has no field access and no proven link to a built unit | **code/RE** | Only as a **boundary**: using the internal link requires an engine patch or a native extension — never present it as something the current mod can do | Absence of a found accessor is not a proof of impossibility for undocumented entry points; the enumerated registered-function list makes it unlikely | FA-Binary-Patches: MIT |
| 8 | **`Unit:SetBlockCommandQueue(block)` + unit state `BlockCommandQueue`** — shipped sim API; the game itself freezes a factory's queue during roll-off and a human commander's queue during scenario warp-in. Evaluated here only as a *possible diagnostic barrier* for a stable read-back window | [annotation engine/Sim/Unit.lua L509 and state list L50](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/engine/Sim/Unit.lua#L509); usage [FactoryUnit.lua L271, L295, L394](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/sim/units/FactoryUnit.lua#L271); scenario use [`CommanderWarpDelay` in lua/sim/ScenarioUtilities.lua L536–L542](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/sim/ScenarioUtilities.lua#L536-L542) | FAF shipped | A blocked queue *might* give a window where "issue → read back" is not racing consumption | **code** (API exists); the barrier *use* is **hypothesis** | **Not a release candidate.** At most an instrumentation probe inside a diagnostic build | Even if the window works it only proves *presence of an entry at a barrier* — it does **not** prove which order a later built unit came from; blocking visibly pauses the player's production and could interact badly with roll-off/helper dispatch; semantics of blocking vs player edits are unknown until E3. Too early to offer for any release, and never a substitute for provenance | same as #2 |
| 9 | **`GetCurrentCommandSource()`** — sim API returning the army index of the current command source during a callback | [engine/Sim.lua L620–L626](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/engine/Sim.lua#L620-L626); used in [SimCallbacks.lua](https://github.com/FAForever/fa/blob/0cd0b45ea2b8c7147b6a84968c0901d38e7854ae/lua/SimCallbacks.lua) | FAF current | Army-level, context-bound source attribution | **code** | Almost not: our orders and the player's usually share one army; no per-order identity, no post-hoc read | Shared-army/co-op makes army ≠ player; only valid inside the callback context | same as #2 |
| 10 | **Player workarounds for queue hazards** (community practice): Shift-queue assist to avoid destroying current production; use a second assisting factory for one-off units instead of touching the repeat queue; disable the draggable build queue after it was destroying orders; stop + re-queue to reset repeat | [topic/4804 Make single units without destroying queue](https://forum.faforever.com/topic/4804/make-single-units-without-destroying-queue/1) (arma473, veteranashe, MostLostNoob, Azoth-), [topic/7612 disable factory assist (shift-click advice)](https://forum.faforever.com/topic/7612/disable-factory-assist), [topic/1349 Problems with build queue from factories](https://forum.faforever.com/topic/1349/problems-with-build-queue-from-factories) (Tex/ThomasHiatt: draggable queue destroying in-progress builds), [patch thread topic/3034](https://forum.faforever.com/topic/3034/game-patch-3728/16) | FAF 2021–2024 | Real players solve "no safe selective queue operation" by **process design** (shift-queue, second factory, feature off), not by order identity | **report** (public threads read) | As risk-model evidence and as a reminder that the engine/UI can silently cancel in-progress builds during queue edits — our recovery must expect such losses | These workarounds manipulate the player's own queue; the mod must not adopt them (contract: never rewrite manual queues) | forum content (cite only) |
| 11 | **Engine silently drops orders with no callback** (official statements): pathing gives up → command lost, "there is no callback when that happens"; assist rework closed with "the exact change … is applied by the engine and we just get informed … We can not intercept it" | [issue #3093 comments (Garanas, 2020/2022)](https://github.com/FAForever/fa/issues/3093), [issue #3608 (Garanas)](https://github.com/FAForever/fa/issues/3608), related [issue #4416 MP order loss](https://github.com/FAForever/fa/issues/4416), [issue #799 stun loses orders](https://github.com/FAForever/fa/issues/799) | FAF, multiple builds | Establishes that **absence of events proves nothing in either direction**: orders can vanish with no signal, and engine-applied changes cannot be intercepted from Lua | **report** (maintainer statements) | Yes — as a hard constraint on any "wait for a cancel event" design: there is no reliable cancel event for every loss mode | The cited pathing loss concerns movement/attack commands, not factory build entries; factory-specific loss modes still need E4 | issue text (cite only) |
| 12 | **UI-side interception/observation** (`ValidateAssist` sim callback hook, `HandleEvent` input eating, `OnCommandIssued`) | [topic/7612 (clyf's description)](https://forum.faforever.com/topic/7612/disable-factory-assist); anti-cheat boundary in [topic/1601 (Jip/Uveso)](https://forum.faforever.com/topic/1601/is-there-a-way-to-automate-structures-builds-mex-specifically) | FAF current | UI can filter or observe player orders before/independently of sim | **code/report** for the mechanisms; effectiveness as provenance = **hypothesis** | Only as an **advisory hint** to trigger re-checks and to *log* manual actions in experiments (never as authority): UI events are local, not an atomic sim barrier; UI mods issuing sim commands are treated as cheating | Misses orders issued without the hooked path; cannot be authoritative for desync-sensitive decisions (see also `OnCommandIssued` notes in `REPORT-ORDER-UNIT.md`) | forum content (cite only) |
| 13 | **Spring/BAR engine pattern**: every queued command gets a unique `tag`; `Spring.GetUnitCommands` exposes it; `UnitCommand`/`UnitCmdDone` callins deliver `cmdTag` on acceptance and completion; `CMD.REMOVE` deletes by tag | [springrts wiki Lua CMDs (tags, CMD.INSERT/REMOVE)](https://springrts.com/wiki/Lua_CMDs), [Lua:Callins (`UnitCommand`, `UnitCmdDone`, `AllowCommand` with cmdTag)](https://springrts.com/wiki/Lua:Callins) | Spring RTS / BAR (docs current) | The *principle* another RTS ships: exact order identity + completion join + selective cancel, i.e. precisely what FAF sim Lua lacks | **code** (documented engine API) | **No direct transfer** — different engine. Value: it specifies what a FAF engine patch would need to expose (tag in sim queue + done-callback with tag) and proves the design is realistic in RTS engines | Mechanism of another game is not evidence of anything in FAF; BAR/Spring scheduling semantics differ (e.g. factory build queues are per-unitDef entries) | wiki content (cite only) |
| 14 | **scfa-re architecture**: sim publishes per-view command records with ids to the client UI in lockstep; planned-factory pre-orders keep orders on a proxy until the factory starts | [scfa-re issue #419](https://github.com/Draiget/scfa-re/issues/419), [scfa-re PR #395](https://github.com/Draiget/scfa-re/pull/395) | Reconstruction project (active 2026) | Confirms command ids exist engine-side and are already modelled for UI; planned factories carry orders across a state transition | **RE/code** in the reconstruction only | No — current FAF has neither the record lane nor the planned-factory proxy; any use is an engine-change proposal | Reconstruction ≠ retail behavior; PR #395 is gated behind a default-off game option in that project | scfa-re: source-available license (describe only) |

### 2. What this means for the internal `mCommand` lead

- The lead is **confirmed as real and as insufficient** (consistent with the `ccc10d9` findings above):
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
- Additionally the RE shows **why** aggregate accounting must be careful: a `count==1` entry *after
  the head* (or any entry when `count>1`) can be removed/decremented in the root queue at helper
  dispatch time, *before* any start event
  ([L1195–L1210](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitGuardTask.cpp#L1195-L1210)).
  Per the reconstructed `canDispatchSlot` rule a helper does **not** take a lone first entry with
  `count==1` while repeat is off — so the relevant shape is at least `[A×1, X×1]`. If the RE is
  true on the target build, "queue shrank and no start happened" is *not* a cancel signal while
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
   classify every shrink as *consumption* (a start followed), *explicit removal* (cancel/loss), or
   *unresolved* (with guards attached, possibly the RE-predicted dispatch of candidate #6).
   **Respect vs restoration:** detecting that the player explicitly cancelled an obligation means
   we do not blindly re-buy that same reservation as if nothing happened — but it does **not**
   mean a permanent freeze: the manager recomputes the squad's real deficit and may restore
   composition under the stated policy (bounded, logged; explicit confirmation only while the
   fate of obligations stays unresolvable). A permanent stop on every cancel would itself violate
   the resilience requirement.
3. **Confirmation — and its limit:** a start (`OnStartBuild` with `built`) moves one intent to
   `active`, completion (`OnStopBuild` + fraction==1 + alive + owner) moves it to `ready`. **This
   join is source-blind:** a start of the same blueprint from a *manual* order resolves a mod
   intent just as well as the mod's own order would. The ledger therefore tracks "a unit of `bp`
   appeared", never "my order was consumed". M28's per-factory `refiTotalBuildCount` ("Total
   number of units the factory has built",
   [M28Factory.lua L37](https://github.com/maudlin27/M28AI/blob/0d631ea9703a291cceb3a9be804b60d82dcbaa6f/lua/AI/M28Factory.lua#L37);
   increment site not pinned in this pass) has the same source-blind property.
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
player-owned + Guard configuration, and none of them establishes an order-to-unit join.

**Known alternative explanations for every anomaly:** queue shrink ∈ {consumed, cancelled in UI,
drag-reordered, removed by engine loss (#31), RE-predicted guard dispatch (#6)}; missing start ∈
{order still queued behind an upgrade, factory paused, helper not yet dispatched, event loss,
order truly lost}; start of `bp` ∈ {our order, player's identical manual order}.

**Controlled counterexample (must be shown in tests):** guards attached, root queue
`[A×1, X×1]` with repeat off (per the RE rules the helper may take the *second* entry `X` but
not the head `A`), mod holds an intent for `X`. Helper dispatches `X` → queue becomes `[A×1]`,
no start yet → naive M28 reconciliation concludes the newest intent was consumed (or, under a
length-based front-drop, mislabels `A`) → deficit accounting closes `X` early or re-orders it →
**two X's** for one needed slot — or the ledger mislabels `A` and the next decision is wrong for
`A`. The general danger therefore survives with the corrected queue shape. This is the single
most dangerous misclassification for our mod; probes E1/E2 decide whether it is real on the
target build.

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

**Our adaptation and its honest error modes:** the same barrier, with deficit computed against
registered members. It is tempting to add a start-counter ("no premature zero") — but a
source-blind start counter **does not create the missing link**: if a start caused by a manual
same-blueprint order is counted as resolving a mod intent, the ledger closes early while the
mod's own order is still queued, and the deficit re-order produces an **extra unit**; conversely
a genuinely lost mod order that never starts can look like an obligation forever. Therefore:

- **both failure directions must be assumed until measured:** premature/late zero → either an
  extra unit (new batch overlaps surviving obligations) or a stall (counts held non-zero by
  foreign manual orders);
- the barrier may only gate *issuance*, never *attribution*: membership stays source-blind and
  validated against real registered units (as PBM does with its pool);
- the timeout path must not silently start a new batch (contract §5) — it surfaces state and
  falls back to the explicit confirmation path.

**Counterexample:** player keeps a manual non-squad unit order on the root forever → PBM's
condition never reaches 0 → PBM waits for its timeout; our variant must not treat foreign manual
orders as our batch's obligations (exclude by intent ledger, keep them as `UNATTRIBUTED`, and
close the batch on "our intents resolved + our members present") — while accepting that
"resolved" here still means "a same-blueprint unit appeared", not provenance (see §3A.3).

**What "exclude by intent ledger" does and does not do (the unproven part, flagged):** the
ledger records only intents the mod itself registered, so a manual order never *enters* our
batch as a debt — to that extent foreign orders are excluded from *what we owe*. But exclusion
from the debt is not exclusion from *resolution*: start/completion events are source-blind, so a
manual same-blueprint order that starts still decrements the same counters the ledger reads
(§3A.3) and can therefore close our obligation without being attributable to it. Any stronger
exclusion — inferring from queue shape, `GetCurrentCommand`, or count deltas that "this start
was the manual one" — is exactly the unproven join; it must be treated as a hypothesis (E1/E2),
never as part of the barrier. The Phase B race test measures this directly.

#### 3C. Guard/queue RE invariants as *predictions* (candidate #6)

Predictions to verify before any accounting rule depends on them:

- **P1:** with guards and a non-repeat queue, an entry **after the head** can disappear from the
  root queue *before* its unit starts (dispatch to helper); a lone head entry with `count==1`
  should *not* be taken (per `canDispatchSlot`).
- **P2:** `GetNumBuildOrders` on root and/or helpers still reflects that in-flight work (otherwise
  both PBM's barrier and any aggregate barrier fire early — and, per §3B, an early firing is not
  automatically benign: the recovery path can over-order).
- **P3:** head of queue is left to the root unless `count>1` or single-command-with-repeat.
- **P4:** repeat flag read for dispatch decisions is the *guarded* factory's, not the helper's.

If P1/P2 hold simultaneously, a **candidate** completion rule to be *tested* (not an established
criterion — the ⇔ below is a hypothesis for E1/E2, not a proven equivalence): **batch complete ⇔
all of (our intents resolved by start+completion) ∧ (root+guards `GetNumBuildOrders` sum == 0) ∧
(no `Building`/`Busy` state anywhere in the observed guard graph)** for two consecutive polls —
while acknowledging that the first conjunct is source-blind and the second can be held non-zero
by foreign manual orders; the ledger (ours) and the aggregate (engine's) must be combined, never
substituted for each other, and neither creates an order-to-unit join. Even if the probes support
this rule on the tested scenarios, it remains a candidate until the source mechanism behind the
first conjunct is understood (see the decision rule in §4).

If P1 is false (entries persist until start), plain queue snapshots regain value and the M28
reconciliation becomes safer. Either outcome is useful; neither is assumed.

#### 3D. `SetBlockCommandQueue` as a diagnostic probe only (candidate #8)

Hypothesis: block(→ snapshot stable) → issue → read back → unblock gives evidence that *an entry
was present at a barrier*. This is **not** provenance: it says nothing about which order a later
built unit came from, it can visibly pause the player's production, and its semantics vs player
edits and helper dispatch are unknown. It may be tried **only inside a diagnostic build** (E3) to
learn those semantics; it is **too early to offer for release** under any formulation, and it must
never substitute for the explicit confirmation path.

### 4. Experiment plans

**Mock tests (no game; extend the PR #32 regression matrix):**

- M1: event sequences `issue → queue-shrink-without-start` with guards on/off, asserting the
  classifier picks {consumption, explicit removal, unresolved} and never auto-reissues on
  {explicit removal, unresolved}; `unresolved` keeps the reservation (current v79 behavior
  preserved).
- M2: same-blueprint manual order interleaved with mod intent (both directions), asserting
  membership fills from any source and the obligation count never double-charges. **Cancel
  policy assertion (corrected):** after a *detected explicit cancel*, the specific reservation is
  closed and not blindly re-bought as if untouched; the squad's deficit is recomputed and
  restoration may proceed under the bounded/logged policy (or via explicit confirmation while the
  fate of obligations is unresolved) — a permanent stop is asserted to be **not** an acceptable
  terminal state, because it would violate the resilience requirement.
- M3: upgrade/pause/nil-issue/duplicate-callback variants; assert reservations survive and no
  infinite retry loop appears (bounded attempts then explicit state).
- M4: PBM-style barrier with injected premature-zero **and** injected stale-nonzero (foreign
  manual order), asserting: no batch issuance on unresolved state without confirmation, deficit
  re-order only when it cannot be explained by an unresolved obligation, and no silent freeze.
- What mocks **cannot** show: real queue semantics, helper dispatch, callback timing, whether
  counters are complete, replay determinism — every classifier constant stays marked unverified.

**In-game experiments — protocol (pinned FAF build; three separate phases):**

*Phase A — diagnostic, **no queue changes at all** (observation only):* the mod never issues,
clears, or edits anything. For **root and every helper** each sim tick record: unit states
(`IsUnitState` incl. `Building`/`Upgrading`/`Guarding`/`Busy`/`BlockCommandQueue`),
`GetWorkProgress`, `GetFractionComplete`, `GetNumBuildOrders(ALLUNITS)`, full `GetCommandQueue()`
snapshot (type/blueprint/coords + local `_c_object` labels, never serialized), `UnitBeingBuilt`,
guard graph (`GetGuardedUnit`/`GetGuards`), pause and (UI-read, non-authoritative) repeat state,
all start/stop/failed events with builder+built EntityId/blueprint/fraction, and a **manual-action
log**: every player action observable from UI hints (`OnCommandIssued` — flagged as
non-authoritative) plus before/after queue snapshots. Scripted scenarios must include repeated
identical-blueprint orders **from the same source** — e.g. the player queues the same blueprint
twice (two entries / count 2), cancels one of them, re-adds it, and separately orders the same
blueprint on the root and through a shift-queued path — to exercise queue-snapshot, count, and
dedup semantics. This is deliberately **not** the two-source comparison: two entries from one
player say nothing about origin attribution. The genuine "identical bp, different origin" race
(sim-issued order vs the player's manual order) is reserved for Phase B, where issuance actually
happens. Purpose of A: establish whether counters and snapshots are *complete* under each
enumerated condition set (A1: single root, no guards, no repeat, no upgrade; A2: +guards;
A3: +upgrade; A4: +manual edits mid-flight) and whether any event fires when a queued entry is
removed (expect: none — cf. candidate #11).

*Phase B — issuance tests (single-player, separate from A):* the harness issues exactly one order
at a time through the normal sim API with read-back and full Phase-A logging; key variant: the
player **immediately issues the same blueprint manually** (two identical orders from different
sources: sim issue vs player UI) to observe which starts resolve which intent, and whether a
queue-shrink during helper dispatch is distinguishable from a cancel (tests P1/E1 directly).

*Phase C — multiplayer/replay (separate runs):* repeat the key A/B scenarios on 2+ clients with
identical diagnostic builds; compare event streams, watch for desync; re-watch saved replays
divergence check.

**Decision rule (explicit):** in-game probes can only **refute or support** counter/snapshot
completeness **for the scenarios they actually run** — they cannot prove completeness for all
cases by themselves. Designing automatic repetition therefore additionally requires (i) the
*source mechanism* behind the counting rule (the static/RE facts of §2 and the §3C predictions,
each marked as proven-static, RE-only, or hypothesis) and (ii) an explicitly enumerated,
bounded condition set (e.g. "single root, no guards, no repeat, no upgrade, one mod order in
flight"). Only when (i) is understood and (ii) is both enumerated **and** counters are shown
complete within it may we design automatic repetition **for exactly those conditions** — with
the ledger and barrier of §3A/§3B. Everything outside that envelope keeps the PR #32 fallback
(explicit risk confirmation). No condition set is assumed proven in advance; a result from one
condition never licenses another.

**Network / replay:**

- N1: two-client lobby, identical diagnostic build, run the key A/B scenarios; compare
  `game_*.log` event streams and watch for desync prompts; mod decisions must use only sim state
  (no UI reads, no wall clock, deterministic iteration order over EntityIds).
- N2: re-watch saved replays of N1 matches; any divergence invalidates the candidate for release.
- N3: load/stress: 4+ factories with guards, long queues (>64 entries → the documented
  `QUEUE_TOO_LARGE_OR_UNKNOWN` stop must trigger instead of parsing).
- A single mock suite or a single single-player match proves none of N1–N3.

### 5. Ranking (usefulness vs risk)

1. **Aggregate barrier + source-blind membership + deficit-only re-order** (PBM #2 + triggers #5)
   — **no engine patch**. Its failure modes are **not under-order-only**: a premature or
   misattributed zero followed by re-ordering can yield an **extra unit**, and a stale non-zero
   can stall production; both must be measured (E2) and fenced (issuance gating only, explicit
   confirmation for unresolved state). Best *foundation*, not a finished guarantee.
2. **Trusted-intent ledger with classification of every queue shrink** (M28 #1 adapted) — no
   patch; enables precise deficits and dedup, but its start-resolution is source-blind (§3A.3);
   needs E1/E4; must diverge from M28 by handling explicit cancels per the respect-vs-restoration
   policy instead of re-issuing over them.
3. **Explicit-confirmation fallback of PR #32 for unresolved intents** — stays as the safety net
   for everything the first two cannot classify; this is the honest cost of no provenance.
4. **RE-driven probe campaign (E1/E2, Phase A)** — prerequisite, no patch, may *falsify* naive
   rules; cheapest experiment with the highest information gain.
5. **`SetBlockCommandQueue` probe (#8)** — diagnostic-only instrumentation to learn its
   semantics; it does not prove provenance, affects the player's production, and is **not a
   release candidate** at this stage.
6. **UI-side hints (#12)** — advisory only, never authoritative (usable for experiment logging).
7. **Engine patch: per-order token/tag, or task→command accessor, or Spring-like `cmdTag`**
   (#7/#13/#14) — the only path to *exact* provenance and selective cancel; must be designed to
   cover the Guard case where the command link is currently `nullptr`; would become a hard
   dependency on a specific FAF build and must be reported as such, never as existing-mod behavior.

**Honest trade-off:** without an engine patch, every automatic recovery path carries risk in
*both* directions: an extra unit when an obligation is closed early or re-ordered over a
surviving order (misattributed start, premature zero, RE-predicted guard dispatch), and a stall
when genuine obligations are held non-zero by foreign manual orders or unresolvable losses
(silent engine drops per #11). The design above narrows the window (single-in-flight intents,
two-signal completion, deficit-only retries, explicit-cancel policy, confirmation for the
unresolvable) but cannot drive either risk to zero; PR #32's explicit risk-confirmation remains
the only zero-blind-duplicate path for cases that stay unclassified. Conversely, freezing all
production on every ambiguity (pure v79) trades zero duplicates for possibly permanent stalls —
the ranking above prefers recovering *verifiable* deficits automatically, reserving confirmation
for the genuinely unverifiable remainder, and first earning the right to automate through the
Phase A–C measurements rather than assuming it.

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
- **Conclusion:** Discord was **not actually surveyed** — message content was unavailable. No
  statement in this document rests on Discord content, and no claim is made about what any Discord
  thread does or does not say. If a future pass runs with an authorized Discord session, the three
  starting points above (AI-FAQ channel id `832635241318318090` referenced publicly on the forums,
  the AI-development Discord, and the scfa-re thread) are the concrete places to look.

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
