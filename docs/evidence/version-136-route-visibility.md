# v136: far-zoom route geometry and opt-in allied routes

Дата: 2026-12-23. Код: `experiments/rally-136`. Это эксперимент, **не игровое подтверждение исправления**.

## Что проверено моделью

- `tests/test_v136_map.py`: 29 тестов, один Lua 5.0 test skipped (нет executable). Проверены сохранение route lines на `zoom=700`, уменьшение chevrons, pooled native-icon fallback, hidden view, failed frame/retry и Update во время retry, два independent preferences, focus revocation, UI filtering и очистка own markers на empty filtered payload.
- `tests/test_v136_route_visibility.py`: 10 тестов. Default payload не содержит route в group row; invalid value и unauthorized army fail closed; `map_visibility` не меняет unit/factory calls; route row содержит только `action` и `position`; stale replies очищаются; targeted enable отклоняется; Human loss revokes sharing и faults group. Новые tests проверяют opponent absence, sanitized allied rows, focus switch, observer/replay/unknown-focus fail-closed, SimSync forwarding, сохранение pending request при view-only refresh и forced canonical refresh после focus change.
- Совместный focused map/route run: **39 tests, OK, 1 skipped**.
- Старые `test_v135_regression test_v135_route test_v135_ui`: **195 tests, OK, 7 skipped**.
- `test_v136_regression`: **180 tests, OK, 7 skipped** (старый far-zoom assertion заменён focused v136 test).
- `test_v136_tiers`: **59 tests, OK, 1 skipped**.
- Экспериментальный ZIP собран: `releases/PlatoonSquadGenerator-136.zip`, **26 entries, `testzip=None`**. Actual wire/replay privacy остаётся неподтверждённой; это не игровое release-подтверждение.
- Full discovery source suite: **3188 tests, OK, 116 skipped, 4 expected failures**.
- Все 15 Lua files v136 компилируются через Lupa Lua 5.1 и проходят upvalue check. Native Lua 5.0 execution не выполнен.

## Почему выбрано такое поведение

v135 `map_markers.lua` имел `FAR_ZOOM=0.4` и пропускал `DrawTracks`, `DrawRings`, `DrawPlaces` выше порога. Это было явно закодированное поведение, а не доказанная native cause marker loss. v136 оставляет порог для detail, но не для route geometry.

FAF API inspection:

- `https://github.com/FAForever/fa/blob/develop/engine/User/CameraImpl.lua` — `GetZoom()` — current zoom distance; `GetTargetZoom()`, `GetMinZoom()`, `GetMaxZoom()` также существуют.
- `https://github.com/FAForever/fa/blob/develop/lua/ui/controls/worldmesh.lua` — `SetMesh` принимает `LODCutoff` (default 1000), `UniformScale`, `MeshName`, `ShaderName`, `TextureName`.
- `https://github.com/bwiemz/supcom-engine/pull/938` описывает engine rule «cutoff 0 или меньше — без ограничения», но это описание другого engine implementation и **не proof** для целевого FAF/SCFA client.
- SCD v63 `8b8cb75` не содержит zoom/camera cutoff; его detail ограничен количеством domains/brackets, а не тем же порогом.

## Privacy и replay

Ранее combined payload публиковал full snapshots всех армий, а `IsAlly` в UI фильтрул только отрисовку. Это было не network-level защитой: `Snapshot` содержит `route`, `sharedRoute`, `nativeRoute` и планы.

Текущий experimental local projection меняет assignment в `service.lua`: canonical full payload используется только для `SamePayload` и publish bookkeeping, а в `Sync.SquadAssemblyPlaytest` попадает own full row и минимальная allied row. Allied row не содержит `snapshot`, `replies`, `acks`, plans, factory queues или unit diagnostics; route содержит только `action` и `position`, и только при publisher `mapVisibility=true`. Opponent rows не создаются. Observer, replay и unavailable focus/replay probe дают пустой `armies`. `hook/lua/SimSync.lua` вызывает native `NoteFocusArmyChanged` и затем обновляет viewer; UI `ClearOwnData` не даёт старому own snapshot рисоваться при пустом filtered payload.

Это candidate design, **не подтверждённая opponent non-disclosure на wire**. Источники для per-client pattern:

- FAF 3841 `lua/ChatUtils.lua`: sim runs deterministically on every client, `Sync` is per-client and `GetFocusArmy()` is the local viewer; `RelayChatMessage` filters before writing `Sync.ChatMessages`.
- FAF 3841 `lua/SimCallbacks.lua` (`SharePaintingBrushStroke`): native focus/`IsAlly` filtering is used for a sim-originated payload.
- FAF 3841 `engine/Core.lua`: `GetFocusArmy`, `SetFocusArmy`, `SessionIsReplay`; SCFA-RE `src/moho/sim/Sim.h` also declares the sim-lane binders and one-based Lua focus.
- SCFA-RE `src/moho/sim/SimLuaGetters.cpp`: the sim-lane `GetFocusArmy` binder reads the routing focus and converts it to one-based Lua indexing. `SimLuaFunctions.cpp` registers sim-lane `SessionIsReplay`; `SimLuaSetters.cpp` forwards sim-lane `SetFocusArmy` to the routing driver. This supports API availability only, not PSG packet privacy.
- SCFA-RE `src/remote/SyncRouting.cpp`/`.h`: dedicated-server routing has `ChatMessages` as `ESyncRoute::Chat`; unknown keys go observer-only with logging. Its validated policy covers native keys, not PSG `SquadAssemblyPlaytest`.

Поэтому actual opponent, allied viewer, observer, focus-switch, replay-parser and wire behavior ещё должны быть измерены на целевом FAF client. Для SCFA-RE dedicated server custom key не получает player routing без отдельной policy; routing его в `Everyone` не satisfies opponent non-disclosure. Viewer «Чужие пути» remains a UI display preference, not a separate sim-side wire consent.

Stale replies исправлены: при `mapVisibility=false`, targeted revocation и потере Human army очищаются `saveReplies`, а `forcePublish` гарантирует новый payload. Targeted callback принимает только `value=false, revoke=true`; enabling другой армии отклоняется. Observer с invalid focus не отправляет callback.

## Что ещё нужно от владельца

1. Подтвердить экспериментальный design двух opt-in switches и allied route limits.
2. Провести playtest на целевом client: far-zoom lines, native icon fallback, two allies with independent consent, enemy/observer invisibility, sharing withdrawal.
3. Собрать логи всех игроков и измерить `map_frame`, `payload`, `signature` при включённых allied routes.
4. Отдельно решить replay/observer и network privacy; не считать UI filter достаточным.
