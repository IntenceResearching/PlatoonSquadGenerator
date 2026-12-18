# v105: function-by-function chain diagnostic coverage

Эта matrix относится только к цепи **mod order → factory order → rally path → squad dispatch**.
Исполняемый источник истины — `tests/test_v105_chain_coverage.py`; он сверяет каждое top-level definition с фактическими wrap assignments и explicit exclusions.

## Границы и контракт

- Wrapped functions получают stable `errorId=PSG-NNNNNN` и nested `path`; default-level `error(err)` не создаёт новый ID.
- Hidden `arg`/`arg.n` + `unpack` сохраняют arguments/returns, включая `nil`, `false`, `Msg.key` и multiple returns. Legitimate `nil` не является error.
- Depth cap 24, name cap 64, path cap 1024, cause cap 512, error ring 32. `Report` логирует максимум 4 сообщения на tick и 64 на module instance; обычная annotation silent, чтобы не дублировать существующие WARN.
- Errors rethrow в существующий fail-closed handler. Queue ownership, manual queues, pause/repeat и append-only unknown-result decisions не менялись.
- Anonymous native-read/presentation closures не получают искусственные имена: protected closures наследуют nearest named parent frame через `D.Pcall`. Action callbacks, которые сами являются chain boundary, имеют explicit names ниже.
- Sim и UI загружают module в своих Lua environments через FAF `import`; test injection использует тот же module. Это mock/bytecode evidence, не native FAF validation.

## `lua/runtime.lua`: top-level local functions

| Line | Function | Disposition |
|---:|---|---|
| 21 | `Msg` | Excluded: message constructor/scalar formatting |
| 24 | `selectRallyPoint` | Wrapped: `runtime.selectRallyPoint` |
| 68 | `size` | Excluded: pure table-count arithmetic |
| 110 | `resetSearchEvidence` | Wrapped: `runtime.resetSearchEvidence` |
| 115 | `recordSearchStart` | Wrapped: `runtime.recordSearchStart` |
| 124 | `recordSearchCompletion` | Wrapped: `runtime.recordSearchCompletion` |
| 136 | `entityNumber` | Wrapped: `runtime.entityNumber` |
| 144 | `sameEntityId` | Wrapped: `runtime.sameEntityId` |
| 148 | `own` | Wrapped: `runtime.own` |
| 151 | `productionObjectLost` | Wrapped: `runtime.productionObjectLost` |
| 161 | `logRootFailure` | Excluded: diagnostic logging |
| 172 | `rootOwned` | Wrapped: `runtime.rootOwned` |
| 201 | `rememberRoot` | Wrapped: `runtime.rememberRoot` |
| 212 | `factory` | Wrapped: `runtime.factory` |
| 216 | `automaticProducer` | Wrapped: `runtime.automaticProducer` |
| 222 | `mobile` | Wrapped: `runtime.mobile` |
| 223 | `position` | Wrapped: `runtime.position` |
| 227 | `distance` | Excluded: pure arithmetic |
| 233 | `unitIdle` | Wrapped: `runtime.unitIdle` |
| 246 | `queue` | Wrapped: `runtime.queue` |
| 338 | `captureBaseline` | Wrapped: `runtime.captureBaseline` |
| 414 | `queueClean` | Wrapped: `runtime.queueClean` |
| 434 | `sameCommand` | Wrapped: `runtime.sameCommand` |
| 461 | `queueIsOurMove` | Wrapped: `runtime.queueIsOurMove` |
| 473 | `isOurNudgeMove` | Wrapped: `runtime.isOurNudgeMove` |
| 482 | `playerOverride` | Wrapped: `runtime.playerOverride` |
| 509 | `queueHead` | Wrapped: `runtime.queueHead` |
| 516 | `setBlocked` | Wrapped: `runtime.setBlocked` |
| 521 | `candidate` | Wrapped: `runtime.candidate` |
| 544 | `checkedPoint` | Wrapped: `runtime.checkedPoint` |
| 553 | `nativeRoutePoint` | Wrapped: `runtime.nativeRoutePoint` |
| 571 | `pruneDepartureHints` | Wrapped: `runtime.pruneDepartureHints` |
| 582 | `rememberDepartures` | Wrapped: `runtime.rememberDepartures` |
| 598 | `effectiveRally` | Wrapped: `runtime.effectiveRally` |
| 601 | `rallyKey` | Wrapped: `runtime.rallyKey` |
| 611 | `factoryRally` | Wrapped: `runtime.factoryRally` |
| 614 | `resolveAssemblyRally` | Wrapped: `runtime.resolveAssemblyRally` |
| 669 | `assemblyLog` | Excluded: diagnostic logging and its throttle |
| 688 | `memberDropped` | Excluded: diagnostic logging |
| 691 | `setUnits` | Wrapped: `runtime.setUnits` |
| 697 | `safetyWait` | Wrapped: `runtime.safetyWait` |
| 712 | `activeClaimAttempts` | Wrapped: `runtime.activeClaimAttempts` |
| 721 | `rallySafety` | Wrapped: `runtime.rallySafety` |
| 764 | `stagingRadius` | Wrapped: `runtime.stagingRadius` |
| 794 | `logConcurrentApproaches` | Excluded: diagnostic logging |
| 832 | `pathProbe` | Wrapped: `runtime.pathProbe` |
| 1140 | `diagnosticScalar` | Excluded: log scalar formatting |
| 1145 | `diagnosticId` | Excluded: log scalar formatting |
| 1201 | `retireDeadQuietLedger` | Wrapped: `runtime.retireDeadQuietLedger` |
| 1480 | `routeFromQueue` | Wrapped: `runtime.routeFromQueue` |
| 1693 | `idleSessionOkay` | Wrapped: `runtime.idleSessionOkay` |
| 1719 | `registerIdleGroup` | Wrapped: `runtime.registerIdleGroup` |
| 1723 | `unregisterIdleGroup` | Wrapped: `runtime.unregisterIdleGroup` |
| 1728 | `quarantineDepartures` | Wrapped: `runtime.quarantineDepartures` |
| 2335 | `sampleApproachRecovery` | Wrapped: `runtime.sampleApproachRecovery` |
| 2357 | `partialProductionQuiet` | Wrapped: `runtime.partialProductionQuiet` |
| 2916 | `unresolvedProductionLock` | Wrapped: `runtime.unresolvedProductionLock` |
| 2944 | `upgradeQuarantined` | Wrapped: `runtime.upgradeQuarantined` |
| 2954 | `unresolvedGuardLock` | Wrapped: `runtime.unresolvedGuardLock` |
| 2966 | `idleLedgerQuiet` | Wrapped: `runtime.idleLedgerQuiet` |
| 2976 | `idleAllLedgersQuiet` | Wrapped: `runtime.idleAllLedgersQuiet` |
| 2985 | `idleStillAvailable` | Wrapped: `runtime.idleStillAvailable` |
| 3100 | `automaticIdleSearch` | Wrapped: `runtime.automaticIdleSearch` |
| 3646 | `scanScalar` | Excluded: log scalar formatting |
| 3761 | `stepsEqual` | Wrapped: `runtime.stepsEqual` |
| 3773 | `queueProgress` | Wrapped: `runtime.queueProgress` |
| 3787 | `issueRouteSteps` | Wrapped: `runtime.issueRouteSteps` |

## `lua/runtime.lua`: Methods

| Line | Method | Disposition |
|---:|---|---|
| 74 | `InfluenceMode` | Wrapped: `runtime.Methods.InfluenceMode` |
| 79 | `InfluenceEnabled` | Wrapped: `runtime.Methods.InfluenceEnabled` |
| 80 | `InfluenceRed` | Wrapped: `runtime.Methods.InfluenceRed` |
| 81 | `SetInfluenceMode` | Wrapped: `runtime.Methods.SetInfluenceMode` |
| 102 | `CycleInfluence` | Wrapped: `runtime.Methods.CycleInfluence` |
| 255 | `InfluenceRepeatState` | Wrapped: `runtime.Methods.InfluenceRepeatState` |
| 271 | `InfluenceQueueSnapshot` | Wrapped: `runtime.Methods.InfluenceQueueSnapshot` |
| 312 | `InfluenceQueueDiagnostic` | Wrapped: `runtime.Methods.InfluenceQueueDiagnostic` |
| 329 | `InfluenceLedgerQuiet` | Wrapped: `runtime.Methods.InfluenceLedgerQuiet` |
| 905 | `StageFactoryExit` | Wrapped: `runtime.Methods.StageFactoryExit` |
| 1132 | `Trace` | Excluded: diagnostic counter/logging |
| 1149 | `UpgradeDiagnostic` | Wrapped: `runtime.Methods.UpgradeDiagnostic` |
| 1191 | `Fail` | Wrapped: `runtime.Methods.Fail` |
| 1222 | `GuardValid` | Wrapped: `runtime.Methods.GuardValid` |
| 1234 | `Install` | Wrapped: `runtime.Methods.Install` |
| 1394 | `RetireHelper` | Wrapped: `runtime.Methods.RetireHelper` |
| 1409 | `DiscoverHelpers` | Wrapped: `runtime.Methods.DiscoverHelpers` |
| 1454 | `Copy` | Excluded: copy helper |
| 1458 | `Wanted` | Wrapped: `runtime.Methods.Wanted` |
| 1534 | `FactoryRoute` | Wrapped: `runtime.Methods.FactoryRoute` |
| 1546 | `Route` | Wrapped: `runtime.Methods.Route` |
| 1663 | `OwnedQueue` | Wrapped: `runtime.Methods.OwnedQueue` |
| 1736 | `UpdateRallyScan` | Wrapped: `runtime.Methods.UpdateRallyScan` |
| 1869 | `LogRallySearch` | Excluded: diagnostic logging |
| 1877 | `InspectIdleCandidates` | Wrapped: `runtime.Methods.InspectIdleCandidates` |
| 1970 | `Activate` | Wrapped: `runtime.Methods.Activate` |
| 1981 | `ReserveFoundUnits` | Wrapped: `runtime.Methods.ReserveFoundUnits` |
| 2026 | `RecheckReservedWaits` | Wrapped: `runtime.Methods.RecheckReservedWaits` |
| 2073 | `InfluenceReserveWaiting` | Wrapped: `runtime.Methods.InfluenceReserveWaiting` |
| 2078 | `InfluenceReserveRecheck` | Wrapped: `runtime.Methods.InfluenceReserveRecheck` |
| 2091 | `Advance` | Wrapped: `runtime.Methods.Advance` |
| 2126 | `UnblockAll` | Wrapped: `runtime.Methods.UnblockAll` |
| 2127 | `Buildable` | Wrapped: `runtime.Methods.Buildable` |
| 2136 | `SavePlans` | Wrapped: `runtime.Methods.SavePlans` |
| 2187 | `Catalogue` | Wrapped: `runtime.Methods.Catalogue` |
| 2206 | `Configure` | Wrapped: `runtime.Methods.Configure` |
| 2249 | `Radius` | Excluded: constant presentation report |
| 2256 | `FinishFactoryUpgrade` | Wrapped: `runtime.Methods.FinishFactoryUpgrade` |
| 2378 | `TickGroup` | Wrapped: `runtime.Methods.TickGroup` |
| 3014 | `ClaimIdleCandidates` | Wrapped: `runtime.Methods.ClaimIdleCandidates` |
| 3128 | `StartProduction` | Wrapped: `runtime.Methods.StartProduction` |
| 3194 | `ClearProductionBlock` | Wrapped: `runtime.Methods.ClearProductionBlock` |
| 3212 | `ProductionDiagnostic` | Wrapped: `runtime.Methods.ProductionDiagnostic` |
| 3252 | `InfluenceProductionRecovery` | Wrapped: `runtime.Methods.InfluenceProductionRecovery` |
| 3295 | `ProductionTick` | Wrapped: `runtime.Methods.ProductionTick` |
| 3651 | `AutoScanState` | Wrapped: `runtime.Methods.AutoScanState` |
| 3655 | `AutoScanObject` | Wrapped: `runtime.Methods.AutoScanObject` |
| 3723 | `AutoScanTick` | Wrapped: `runtime.Methods.AutoScanTick` |
| 3798 | `RecordDispatch` | Wrapped: `runtime.Methods.RecordDispatch` |
| 3813 | `CheckDispatchRecord` | Wrapped: `runtime.Methods.CheckDispatchRecord` |
| 3841 | `CorrectDispatchedTick` | Wrapped: `runtime.Methods.CorrectDispatchedTick` |
| 3869 | `OrderHint` | Wrapped: `runtime.Methods.OrderHint` |
| 3891 | `Tick` | Wrapped: `runtime.Methods.Tick` |
| 3946 | `FindGroup` | Wrapped: `runtime.Methods.FindGroup` |
| 3952 | `ClearSquads` | Wrapped: `runtime.Methods.ClearSquads` |
| 3968 | `ObserveLog` | Excluded: diagnostic logging |
| 3975 | `ObserveNativeRoute` | Wrapped: `runtime.Methods.ObserveNativeRoute` |
| 4055 | `InfluenceAction` | Wrapped: `runtime.Methods.InfluenceAction` |
| 4079 | `Action` | Wrapped: `runtime.Methods.Action` |
| 4379 | `Metrics` | Excluded: presentation/sync readout |
| 4414 | `Snapshot` | Excluded: presentation/sync readout |
| 4509 | `Groups` | Excluded: presentation/sync readout |
| 4568 | `Counters` | Excluded: presentation/sync readout |

## Runtime exposed references and nested named functions

| Function/reference | Disposition |
|---|---|
| `Runtime.SelectRallyPoint` | Reassigned after wrapping to `runtime.selectRallyPoint`; behavioral regression included. |
| `Runtime.UnitIdle` | Reassigned after wrapping to `runtime.unitIdle`; behavioral regression included. |
| `Runtime.New` | Reassigned to `runtime.New`; behavioral regression included. |
| `registerIdleRuntime` | Wrapped as `runtime.registerIdleRuntime`; `Runtime.New` closure sees wrapped local. |
| `GetRuntime` | Excluded: module accessor, not a chain decision. |
| `selectRallyPoint.finite`, `.free` | Excluded: pure scalar/geometry arithmetic inside wrapped parent. |
| `rootOwned.fail` | Wrapped: `runtime.rootOwned.fail`. |
| `StageFactoryExit.approachQuota` | Wrapped: `runtime.StageFactoryExit.approachQuota`. |
| `Install.safe` callbacks | `runtime.Install.onStart`, `.onBuilt`, `.onFailed`, `.onKilled`, `.invalidate`; old `self:Fail` handler retained. |
| `UpdateRallyScan.countInside` | Excluded: pure counting arithmetic inside wrapped parent. |
| `partialProductionQuiet.quiet` | Wrapped: `runtime.partialProductionQuiet.quiet`. |
| `TickGroup.eligibleForTakeover` | Wrapped: `runtime.TickGroup.eligibleForTakeover`. |
| `InfluenceProductionRecovery.hold` | Wrapped: `runtime.InfluenceProductionRecovery.hold`. |
| `Action.quarantineSuccessor` | Wrapped: `runtime.Action.quarantineSuccessor`. |

## `lua/ui.lua`: top-level local functions

| Line | Function | Disposition |
|---:|---|---|
| 22 | `T` | Excluded: localization/scalar formatting |
| 23 | `Copy` | Excluded: copy helper |
| 27 | `Equal` | Wrapped: `ui.Equal` |
| 36 | `EntityNumber` | Wrapped: `ui.EntityNumber` |
| 44 | `SameEntityId` | Wrapped: `ui.SameEntityId` |
| 48 | `ResolveEntity` | Wrapped: `ui.ResolveEntity` |
| 66 | `SelectedFactory` | Wrapped: `ui.SelectedFactory` |
| 89 | `SetLit` | Excluded: presentation button face |
| 101 | `Send` | Wrapped: `ui.Send` |
| 164 | `Name` | Excluded: localized scalar formatting |
| 178 | `Plan` | Wrapped: `ui.Plan` |
| 181 | `Changed` | Wrapped: `ui.Changed` |
| 193 | `FaultText` | Excluded: localized scalar formatting |
| 200 | `RootCheckText` | Excluded: localized scalar formatting |
| 211 | `RallySearchLine` | Excluded: localized scalar formatting |
| 229 | `Rows` | Excluded: presentation rows |
| 237 | `Help` | Excluded: presentation tooltip |
| 249 | `TreeVisible` | Excluded: presentation visibility |
| 254 | `PagesVisible` | Excluded: presentation visibility |
| 257 | `ShowTab` | Wrapped: `ui.ShowTab` |
| 269 | `Arm` | Wrapped: `ui.Arm` |
| 275 | `ApplyData` | Wrapped: `ui.ApplyData` |
| 385 | `InstallOrderHint` | Wrapped: `ui.InstallOrderHint` |

## `lua/ui.lua`: globals and nested boundaries

| Function/reference | Disposition |
|---|---|
| `Update` | Wrapped: `ui.Update`. |
| `Create` | Wrapped: `ui.Create`. |
| `ResolveEntity.try` | Wrapped: `ui.ResolveEntity.try`. |
| `Size`, `Place`, `Text`, `CountBadge`, `RowText`, `List`, `Swallow`, `RenderRunToggle` | Excluded: presentation/layout. |
| `Button`, `FlatRow` | Central named dispatch/action wrappers: `ui.Button.<key>.dispatch`, `ui.Button.<key>`, `ui.FlatRow.<key>.dispatch`, `.event`; old click guards and WARN handlers retained. |
| `TogglePower`, `ToggleProduction`, `ToggleRetry`, `ToggleInfluence` | Covered by their central Button action names, including `ui.Button.influence_toggle`. |
| `GroupCell`, `FactoryCell`, `IconButton` | Presentation factories; their action rows/buttons use central named wrappers. |
| `ChangeUnit` | Wrapped: `ui.ChangeUnit`; both LMB and RMB draft paths reach it. |
| `UnitCell` custom event | Wrapped per index: `ui.UnitCell.<index>.event`. |
| `S.OpenGroup`, `S.RemoveGroup`, `S.ClearSquads` | Wrapped as `ui.OpenGroup`, `ui.RemoveGroup`, `ui.ClearSquads`. |
| `S.panel.OnFrame`, `visibility.OnFrame` | Wrapped as `ui.panel.OnFrame`, `ui.visibility.OnFrame`. |
| Worldview rally pick | Wrapped per view: `ui.worldview.<cameraName>`. |
| `InstallOrderHint` / commandmode callback | Wrapped as `ui.InstallOrderHint` and `ui.OrderHint.OnCommandIssued`; previous command result retained. |

## `lua/service.lua` and `hook/lua/SimCallbacks.lua`

| Entry | Disposition |
|---|---|
| `Authorized` | Wrapped: `service.Authorized`. |
| `Publish` | Wrapped: `service.Publish`. |
| `Request` | Wrapped: `service.Request`. |
| Non-yielding service loop body | Wrapped: `service.tick`; cross-module path regressions included. |
| ForkThread yield shell | Only `WaitTicks(10)` shell is not pcall-wrapped, to avoid yield-across-pcall. It calls wrapped `service.tick`; coroutine resume regression included. |
| `Callbacks.SquadAssemblyPlaytest` | Wrapped: `hook.SquadAssemblyPlaytest`; old `request_failed` WARN retained. |
| Hook initialization | Native outer `pcall` remains because D may not yet be loaded. Once loaded, handler enters `hook.initialize` and annotates; earlier diagnostic-import failure cannot self-annotate. |
| Probe import/fallback closures | Diagnostic-only, outside order chain; existing protected calls use `D.Pcall` without changing fallback behavior. |

## Негативные условия остаются в силе

Нет broad queue clearing, automatic pause/repeat changes, reset unknown production history или трактовки queue snapshot как proof command ownership. Diagnostic wrappers не выдают orders и не повторяют native commands.
