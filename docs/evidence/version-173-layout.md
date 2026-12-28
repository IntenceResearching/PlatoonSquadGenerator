# v173: layout and flat trajectory slider — 2026-12-28

**Статус:** код кандидата и mock/Lupa проверки; это не нативный FAF playtest,
не официальный `main`-релиз и не закрытие native checkbox в `TODO.md`.
Отдельный playtest ZIP был пересобран в коммите `4ff53e1` после Alt/ring и
picker/pin правок; он совпадает с текущим составленным payload v173. Его нативная
проверка ещё не выполнялась, а numbered `PlatoonSquadGenerator-173.zip` не создан.

## Что было неясно

Standalone `tools/check_ui_layout.py` сообщал два наложения на Trajectory:
`trajectoryPointButton`/`button#3` и `button#4`/`trajectoryPointRemoveButton`.
Они были ложными с точки зрения исполняемого panel:

- `trajectoryPointButton` — compatibility control, который код явно скрывает;
- `waypointButtons` перебирается через `ipairs`, а статический reader ошибочно
  наследовал предыдущий numeric loop и выдумывал четвёртый button.

Checker теперь учитывает безусловно скрытые compatibility controls и длину
литерального `ipairs` table. Dynamic visible-control checks остаются главным
признаком реального наложения: статический reader не выполняет Lua и не знает
условную видимость.

## Native FAF API, inspected read-only

В snapshot `FAForever/fa` (`/tmp/psg-faf-src`) проверены:

- `lua/ui/uiutil.lua:1360–1365`: `CreateTextBox` создаёт `ItemList` и вызывает
  `CreateVertScrollbarFor`;
- `lua/ui/uiutil.lua:926–978`: scrollbar связывается через `SetScrollable`;
- `engine/User/CMauiItemList.lua`: native `GetItemCount`, `GetRowHeight`,
  `ShowItem`, `ScrollToTop`, `ScrollToBottom` и `NeedsScrollBar`;
- `lua/maui/control.lua:133–160`: Lua `GetScrollValues`, `ScrollLines`,
  `ScrollPages`, `ScrollSetTop` и `IsScrollable` — base-control stubs;
- `lua/UI-Framework/Views/StaticScrollable.lua`: Lua scrolling uses zero-based
  top/visible bounds and delegates line/page scrolling to `ScrollSetTop`; this
  is a Lua reference, not proof of the native ItemList body;
- `engine/User/CMauiControl.lua:23`: declaration `ApplyFunction` says that it
  applies to the control and all children; the snapshot contains no C++ body.

Следствие для v173: native ItemList не должен полагаться на Lua `ScrollSetTop`
или нулевые `GetScrollValues` stubs. Flat slider использует native row API,
а старый playtest mock сохраняет отдельный stateful fallback. Точный native
thumb alignment, keyboard/drag behavior и скрытие chrome всё равно требуют
проверки в игре; third-party engine PRs не считаются доказательством FAF behavior.

## Layout and slider changes

- Четыре squad cells образуют сетку 2×2; sim предлагает два picked squads и до
  двух spares. README описывает именно этот layout.
- Flat slider сохраняет `rows`, `psgHelpKey`, `psgName` и native ItemList;
  native chrome скрывается, а hidden page/subtab/closed panel не показывает
  slider обратно на экран при повторном painting.
- Native metrics (screen pixels) разделены с design units, которые использует
  Maui `Size`/`Place` для thumb.
- `ui.lua` `Create`: **32 upvalues**; Lua 5.1 upvalue scan exits 0.

## Validation

- `test_v173_regression`: **527 OK** (included in the latest full run).
- `test_playtest_integration`: **53 OK in 16.405 s**.
- Older layout modules: **53 OK**.
- `test_v173_layout test_v173_audit test_v173_panel test_v173_package` после
  добавления picker/audit регрессий: **84 OK in 12.258 s**.
- `test_v173_audit test_v173_ring`: **26 OK in 3.117 s**.
- `tools/run_checks.py full --jobs 2 --slowest 12` после этих правок:
  **4049 ok, 0 skipped, 9 expected failures, 0 broken across 271 modules in 91.1 s**.
- New mock regression: Alt+press/motion/release over an existing trajectory point
  reaches the stock handler three times and sends no `trajectory_point_move`.
- The playtest candidate ZIP is explicitly excluded from numbered-release parsing;
  arbitrary nonnumeric non-candidate ZIPs remain a repository-layout error.
- `tools/check_ui_layout.py experiments/rally-173/PlatoonSquadGenerator/lua/ui.lua`:
  **overlaps: 0**, exit 0.

New `tests/test_v173_layout.py` covers the four-cell/two-spare layout, the old
mock list API and fallback, a native-like ItemList double, hidden-panel repaint,
wheel over the list and track, track paging, thumb dragging, and the static
checker's three-waypoint-pool guard. A separate filled-snapshot pass opens all
five tabs and both trajectory sub-tabs and checks visible rectangles. The
eight-row visible-control probe reports no overlaps after reserving the separate
8-pixel slider strip. These are deliberately labelled mock checks, not native
verification. An earlier temporary candidate ZIP passed stock-Lua-5.0 parsing and
library-call checks; no numbered release ZIP was created. The current post-candidate
`ui.lua` and `runtime.lua` also passed a direct stock-Lua-5.0 `loadfile` parse, and
the upvalue scanner still reports `Create` at the 32-upvalue limit.

## Post-candidate picker and pin audit

The source tree contains the post-archive UI/runtime fixes, and the committed
playtest ZIP was rebuilt afterward in `4ff53e1`; it now matches the current composed
payload. It remains a playtest candidate, not a native-verified numbered release.

- `ArmTrajectoryPoint` supplies both `name` and `cursor`: Move, Attack and Patrol
  use their corresponding `RULEUCC_*` cursors. The mode remains FAF `ping`, so
  the custom click handler, rather than a stock order, creates the point. Attack
  is a ground Attack request, not Guard/Assist.
- A point click asks `commandmode.AddCommandFeedbackByType` for a Move/Attack/
  Patrol position blip when that native helper exists. It does not call a stock
  order callback and does not add an Assist waypoint.
- The picker pushes an `eschandler` handler while armed and pops it when the
  mode ends. Escape, tab switching, right-click cancellation and panel
  destruction are covered with native-like `commandmode`/`eschandler` mocks;
  a WorldView KeyDown fallback covers clients without the dialog stack.
- `GetUnitsInRect` returning `nil` is now treated conservatively as an
  unavailable observation (`pin=unavailable`, `pinReason=unreadable`), while a
  literal `{}` remains a readable empty result (`pin=none`). FAF's annotation
  alone does not prove which native nil convention applies; this is a mock
  distinction, not a native semantics claim. The legacy v165 direct repair pin
  remains separate from the owner-facing Attack button; no Assist path was
  added.

These additions are covered by `tests/test_v173_audit.py` (including the
26-test audit+ring focused run above) and the full run. Native cursor rendering,
feedback appearance, Escape delivery and actual `GetUnitsInRect` nil behavior
still require an isolated FAF playtest.

## Still required before release

1. Isolated native FAF run with the candidate installed: inspect native chrome,
   icons, flat thumb, wheel/track/drag scrolling, keyboard behavior, all visible
   page/subtab layouts, and the four-cell experimental page. Create eight
   trajectory points, select the second row, exercise Move/Attack/Patrol and a
   queued Shift sequence, then cycle all four route states in a two-army game;
   allied routes must remain hidden unless the publisher explicitly consented.
   Check Alt+click both over an existing point and in armed placement: it must
   remain the native attack-move order, not a point drag or a new waypoint.
   Also verify the Move/Attack/Patrol cursor and feedback meshes, Escape and
   right-click cancellation, tab/destroy cleanup, and the native nil-versus-empty
   rectangle observation; the mocks do not establish those native details.
2. Native post-fix log for the original trajectory/patrol/loss actions; the old
   v172 log remains only a baseline.
3. Only after that evidence, decide whether to publish a numbered v173 ZIP and
   update the publication PR. The separately requested
   `releases/PlatoonSquadGenerator-173-candidate.zip` was first committed as `92a5eef`
   (SHA-256 `a87ae620b5701447c04ff140d7955a2936c00dcc796414de7896d77e94c7c6ba`)
   and rebuilt in `4ff53e1` with SHA-256
   `5311ba76f645e8fcd8565d09cc5b5a738c2b82d4c26e57b3b926d9c1c142f6c8`.
   The rebuilt candidate includes the post-archive fixes but is not a native-verified
   release. The separately added `releases/PlatoonSquadGenerator-174.zip` has the same
   payload and differs only in the v174 UID/version in `mod_info.lua`.
