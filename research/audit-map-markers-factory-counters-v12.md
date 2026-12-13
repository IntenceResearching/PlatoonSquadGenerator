# Независимый аудит `map_markers.lua` / `factory_counters.lua`, заявленная версия 12

**Дата:** 2026-12-13 UTC
**Объект:** видимость маршрутных меток и счётчиков фабрик в Maui/FAF
**Статус:** **частичный аудит; проверка самого кода v12 заблокирована отсутствием его исходников.** Это заключение намеренно не выдаёт анализ API FAF за подтверждение работы мода.

## Краткий вывод

По исходникам FAF подтверждаются следующие полезные факты:

1. `Group` — полноценный Maui `Control`; для него можно задать `OnFrame`, но нужно запросить frame updates через `SetNeedsFrameUpdate(true)`. Размер `1×1` сам по себе не является доказанным механизмом запуска callback. Точная нативная политика вызова при скрытом/нулевом контроле в открытых Lua-обёртках не описана.
2. `UIRP_PostGlow = 8` — штатный render pass, а `SetRenderPass` находится на базовом `Control`, от которого наследуется `Text`. Следовательно, применение pass к `Text` допустимо по API. Это **не** доказывает, что конкретный текст v12 реально появляется в игре.
3. `WorldView:Project(Vector)` возвращает `Vector2` в **control space**, не координаты мира и не гарантированно координаты корневого `GetFrame(0)`. Штатные метки прибавляют результат к началу `WorldView`; при корневом parent нужны перенос начала viewport, проверка его границ и правильное преобразование offsets для LayoutHelpers.
4. Основной вид — `WorldCamera`; split-view добавляет `WorldCamera2`; Multihead может добавить `CameraHead2`; `MiniMap` тоже зарегистрирован, но штатные метки его исключают. Нельзя выбирать «первый» элемент `pairs(GetWorldViews())` и считать его главным.
5. Переданный log подтверждает сессию PSG v11 и четыре предупреждения LazyVar (два `Top`, два `Right`). При игре на commit `f643861f…` строки FAF `layouthelpers.lua` 318/371 соответствуют вызовам `parent.Right()`/`parent.Top()` в отложенных closure. Ошибка означает, что соответствующее поле было nil в момент вызова. Stack в log заканчивается на `LayoutHelpers` → `Control` → `LazyVar`; definition-site помечен заглушкой. Он не называет модуль/контрол и не доказывает tooltip, уничтоженный parent или конкретную ошибку closure.

### Ограничение по целевым артефактам

В проверенном checkout (`HEAD=fbf7335ba82e73a270acce46a358033d263bbfd3`) нет `map_markers.lua`, `factory_counters.lua` или сборки/архива версии 12. Текущий [`PlatoonSquadGenerator/mod_info.lua`](../PlatoonSquadGenerator/mod_info.lua#L1-L3) указывает версию 5. Единственный игровой лог, отслеживаемый Git, — `game_28263638.log`: он относится к версии 9 и сообщает FAF 3841 на commit `f643861f1a37c4f7d72d66582d7cd495c442a515` ([лог, строки 1127 и 2080](../game_28263638.log#L1127)); его повторяющиеся ошибки `IsHidden` не смешиваются с v11.

После подготовки первой версии отчёта пользователь приложил `/tmp/arena-coding-uploads/game_28264023.log`. Подтверждено: в нём указаны Client 2026.11.2 и Game 3841 (строки 1–2), FAF commit `f643861f1a37c4f7d72d66582d7cd495c442a515` (строка 1127) и `PSG_PLAYTEST_UI ready version=11` (строка 2079). SHA-256 входного файла: `931472e87536440a429447626ffe3d40644bec5fcbd2e83da10ea87eab09216f`. Raw log не копируется в PR: он содержит посторонние данные о клиенте/других модах; ниже зафиксированы только релевантные строки. Лог подтверждает runtime-ошибки v11, но не содержит изображения экрана и не сериализует полный список точек, поэтому само визуальное наблюдение остаётся сообщённым пользователем, а не доказанным этим текстовым логом.

Исходники v12 по-прежнему отсутствуют. Изменения v12 (root `GetFrame(0)`, `PostGlow=8`, Group 1×1 и два обновления 30 Гц) здесь считаются заявленными изменениями из запроса, пока не появятся сами файлы. Следовательно, можно уточнить выводы по логу v11, но нельзя завершить code-level аудит реализации v12 или заявить, что её рендеринг исправлен.

## База исходников FAF

API ниже сопоставлен с FA-репозиторием на точном SHA `f643861f1a37c4f7d72d66582d7cd495c442a515` (FAF game version 3841, указанная в локальном логе выше). Ссылки зафиксированы на этот SHA, не на движущийся `develop`/`master`. Lua-репозиторий описывает обёртки и обычное использование Maui; часть реализации `CScriptObject`, рендерера и расписания callbacks остаётся нативной.

## Проверенные факты об отрисовке

### 1. Maui `Group`, `OnFrame`, размер и видимость

`Group` создаётся через `InternalCreateGroup(self, parent)` и наследуется от `moho.group_methods` и `Control` ([`group.lua`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/group.lua#L1-L15)). `Control` объявляет `OnFrame(self, elapsedTime)`; описание говорит, что он вызывается при готовности frame update ([`control.lua`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/control.lua#L28-L98)). Нативная поверхность `moho.control_methods` включает `SetNeedsFrameUpdate(bool)`, `NeedsFrameUpdate`, `Hide/Show`, `IsHidden`, `GetParent`, `GetRootFrame`, `SetRenderPass` и layout LazyVars ([`CMauiControl.lua`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/engine/User/CMauiControl.lua#L1-L138)). У `Group` нет отдельного Lua-планировщика или специального требования к размеру.

Штатное использование подтверждает модель «создать control → `SetNeedsFrameUpdate(true)` → назначить `OnFrame`»:

- маркеры стартовых позиций создаются как `Bitmap(WorldView)`, запрашивают updates и в callback проецируют позицию; callback явно проверяет скрытый WorldView и ограничивает метку прямоугольником viewport ([`worldview.lua`, строки 46–120](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/worldview.lua#L46-L120));
- штатные ping labels используют `Group(WorldView)`, задают `SetNeedsFrameUpdate(true)`, а затем скрывают группу и меняют её видимость из `OnFrame` ([`controls/worldview.lua`, строки 1150–1285](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/controls/worldview.lua#L1150-L1285));
- сам `Text:StreamText` тоже выставляет флаг перед `OnFrame` и снимает его после завершения ([`text.lua`, строки 71–85](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/text.lua#L71-L85)).

**Что это доказывает:** Group пригоден как невизуальный драйвер, если ему задан update-флаг; штатный код рассчитывает на `OnFrame` у скрытой группы, которую callback должен показать позже.
**Чего это не доказывает:** открытые Lua-файлы не содержат нативного условия диспетчеризации. Они не задают формальную гарантию поведения скрытого parent, нулевой/минимальной геометрии, уничтоженного объекта или очередности относительно рендера. Поэтому утверждать «1×1 заставляет Maui вызывать OnFrame» нельзя. Сам размер не заменяет `SetNeedsFrameUpdate(true)`; фактическое поведение драйвера v12 — только игровая проверка.

### 2. `Text`, render pass и `GetFrame(0)`

`UIRP_PostGlow` определён как `8` с комментарием «render without glow»; `UIRP_Glow=4` отдельно помечен как не рисуемый, когда мир не виден ([`uiutil.lua`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/uiutil.lua#L72-L81)). `SetRenderPass(int)` — метод базового `Control`, а `Text` наследуется от `Control` ([`CMauiControl.lua`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/engine/User/CMauiControl.lua#L90-L131), [`text.lua`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/text.lua#L11-L20)). Следовательно, `Text:SetRenderPass(8)` или `Text:SetRenderPass(UIRP_PostGlow)` не является вызовом неизвестного методу для типа Text. Штатный код ставит `PostGlow` как минимум на bitmap ping-эффекта, а штатные WorldView используют композицию `UnderWorld + PostGlow` ([`controls/worldview.lua`, строки 1101–1115](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/controls/worldview.lua#L1101-L1115), [`worldview.lua`, строки 180–205](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/worldview.lua#L180-L205)).

Это подтверждает допустимость выбранного pass на уровне Lua/API, но не подтверждает нативный draw для конкретной комбинации parent/depth/clip/viewport. `GetFrame(0)` — штатный корневой Frame для элементов основного экрана (например, HUD создаёт screen group от него; `gamemain.lua`), однако корневой parent сам по себе не превращает локальные координаты WorldView в экранные и не выбирает правильный монитор. Для Multihead исходник создаёт отдельный WorldView под `GetFrame(1)` и регистрирует его как `CameraHead2` ([`multihead.lua`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/multihead.lua#L35-L66)). Значит, `GetFrame(0)` уместен как root для основного экрана, но не является универсальным root для каждого дополнительного WorldView.

Render pass также не задаёт depth. Для root-элемента надо отдельно выбирать глубину выше нужных UI-controls, отключить hit-test у декорационных меток и проверить, что метка не оказывается под окном/panel.

### 3. `WorldView:Project`, UI scale и viewport offset

Нативная сигнатура объявляет `Project(position: Vector) -> Vector2` и описывает операцию как перевод мировой позиции в **control space** ([`CUIWorldView.lua`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/engine/User/CUIWorldView.lua#L96-L100)). API-stub не документирует, что это уже глобальные screen coordinates или что результат возвращает `nil` вне viewport.

Штатное использование разрешает ключевую неоднозначность:

- для метки, parent-ом которой является `worldView`, FAF передаёт в `AtLeftTopIn` `(projected.x - halfWidth) / GetPixelScaleFactor()`; helper умножает фиксированный offset на pixel scale factor ([`worldview.lua`, строки 111–116](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/worldview.lua#L111-L116), [`layouthelpers.lua`, строки 44–57 и 653–656](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/layouthelpers.lua#L44-L57));
- другой штатный код для child-control задаёт экранное положение как `worldView.Left() + coords.x` / `worldView.Top() + coords.y` ([`controls/worldview.lua`, строки 1101–1122](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/controls/worldview.lua#L1101-L1122)).

Итого: результат — координата внутри control/viewport WorldView в тех же уже-пиксельных единицах, что и абсолютные `Left/Top` Maui-controls. Не умножайте его повторно на UI scale при прямой установке экранного положения. Деление на `GetPixelScaleFactor()` требуется, когда передаёте такой пиксельный сдвиг как **layout-helper offset**, потому что helper сам масштабирует offset.

Если v12 создаёт подписи как children корневого Frame, корректное преобразование центра метки для данного `view` имеет вид:

```text
projected = view:Project(worldPosition)
screenX   = view.Left() + projected.x
screenY   = view.Top()  + projected.y
rootLocal = (screenX - root.Left(), screenY - root.Top())
```

Дальше надо сдвинуть левый верх метки на её половинные размеры либо поставить label в центр. При `AtLeftTopIn(label, root, dx, dy)` передаваемые `dx/dy` должны быть в layout units: `(rootLocalX - label.Width()/2)/pixelScale` и аналогично для Y. При прямом `Left/Top:SetFunction` используйте согласованные абсолютные координаты Maui без повторного scale. У каждого `view` отдельно проверяйте границы `view.Left/Top/Right/Bottom`; проверка только относительно всего root допускает рисование метки в соседнем split viewport. Штатная реализация именно скрывает маркер, если его прямоугольник выходит за границы текущего WorldView ([`worldview.lua`, строки 111–122](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/worldview.lua#L111-L122)).

Это — правило преобразования из штатного кода; **проверить, что v12 использует именно его, сейчас невозможно**.

### 4. Выбор основного/дополнительного вида и стратегический режим

FAF ведёт реестр `MapControls`, индексированный по `_cameraName`; `GetWorldViews()` возвращает этот реестр, а `GetTopmostWorldViewAt(x,y)` выбирает верхний вид по `HitTest` и `Depth` ([`worldview.lua`, строки 20–40 и 354–395](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/worldview.lua#L20-L40)). Основной экран создаёт `WorldCamera`; split-view создаёт слева `WorldCamera`, справа `WorldCamera2` ([там же, строки 180–210](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/worldview.lua#L180-L210)); Multihead добавляет `CameraHead2`. Minimap зарегистрирован как `MiniMap`, использует `UnderWorld` и cartographic mode ([`minimap.lua`, строки 116–125](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/minimap.lua#L116-L125)). Стартовые метки FAF создаются по одному экземпляру на каждый зарегистрированный view, кроме `MiniMap` ([`worldview.lua`, строки 128–149](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/worldview.lua#L128-L149)).

Практические правила:

- не считать порядок `pairs()` порядком «main/secondary»;
- если нужно отображать метки в каждом доступном игровом окне, делать per-view проекцию и использовать `view:GetRootFrame()`/соответствующий root этого view; не создавать одну метку на `GetFrame(0)` для всех камер;
- для одного viewport выбирать вид по явному `_cameraName`/назначению либо `GetTopmostWorldViewAt(mouseX, mouseY)`, а не «первый не скрытый» без проверки `MiniMap`;
- при уничтожении/пересоздании view обновлять подписки и marker controls: `UnregisterWorldView` удаляет запись из реестра, но сам по себе не доказывает очистку внешних таблиц мода.

В источнике отдельно существуют cartographic mode и видимость strategic icons: `ToggleMainCartographicView()` меняет `viewLeft:IsCartographic()` только у левого/основного вида ([`worldview.lua`, строки 348–352](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/worldview.lua#L348-L352)); callback `WorldView:OnIconsVisible(areIconsVisible)` вызывается движком при переключении strategic icons, но stock Lua implementation пустая ([`controls/worldview.lua`, строки 1383–1386](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/controls/worldview.lua#L1383-L1386)). Из этих файлов нельзя вывести, что `PostGlow` подпись автоматически скрывается/появляется вместе со strategic icons. Требуемое поведение v12 надо определить и проверить отдельно в обоих режимах и при cartographic toggle.

## Ошибки `LayoutHelpers`, closures и parent lifetime

На зафиксированном FAF SHA строки совпадают с двумя указанными местами:

| Строка FAF | Helper | Отложенная операция |
|---:|---|---|
| 318 | `AnchorToRight(control, parent, padding)` | `control.Left:SetFunction(function() return parent.Right() end)` |
| 371 | `AtVerticalCenterIn(control, parent, topOffset)` | `control.Top:SetFunction(function() return parent.Top() + ... end)` |

([`layouthelpers.lua`, строки 310–378](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/layouthelpers.lua#L310-L378)). `LazyVar:SetFunction` сохраняет функцию для вычисления значения; когда LazyVar dirty/не закэширован, она вызывается позже ([`lazyvar.lua`, строки 41–86 и 129–169](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/lazyvar.lua#L41-L86)). Поэтому ошибка может проявиться после создания связи, а не в строке первоначального вызова helper.

#### Что именно подтверждает приложенный log v11

- `PSG_PLAYTEST_UI ready version=11` есть в строке 2079; запуск — FAF 3841 / commit `f643861f1a37c4f7d72d66582d7cd495c442a515`.
- Перед первым `send action=patrol` (строка 2364) записаны четыре `Evaluating LazyVar failed`: `Top` на строках 2242 и 2284, `Right` на 2263 и 2294. Ключевые строки оригинала:

```text
2242 ... control.lua(39) ... layouthelpers.lua(371): attempt to call field `Top' (a nil value)
2263 ... control.lua(38) ... layouthelpers.lua(318): attempt to call field `Right' (a nil value)
2284 ... layouthelpers.lua(371): attempt to call field `Top' (a nil value)
2294 ... layouthelpers.lua(318): attempt to call field `Right' (a nil value)
```

В первых двух сообщениях stack проходит через `control.lua(39)`/`control.lua(38)`, затем в указанную строку `layouthelpers.lua`.
- Для данного SHA `control.lua` 39 вычисляет `Bottom` через `self.Top()`, а 38 — `Right` через `self.Left()` ([`control.lua`, строки 35–41](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/control.lua#L35-L41)). Значит, это сбой в графе зависимостей LazyVar конкретного Maui layout-control, а не случайный текст без связи с Maui layout. Но эти строки не идентифицируют сам control или исходный вызов helper.
- В stack напечатано `Stack trace from definition: [Set lazyvar.ExtendedErrorMessages for extra trace info]`: definition-site не сохранён. Поиск по полному приложенному файлу не находит ни `map_markers.lua`, ни `factory_counters.lua`. Поэтому log подтверждает runtime-ошибки, но не связывает их именно с этими двумя модулями и не даёт диагноз «destroyed parent»/tooltip/closure.
- В текстовом журнале есть три `send action=patrol` (2364, 2368, 2372) и два `response=point_set` (2367, 2374), но нет сериализованного финального списка маршрута или факта видимости подписей. Это не подтверждает и не опровергает наблюдение игрока о трёх пунктах в панели.

**Вывод, который поддержан самим логом и source:** в момент вызова closure поле `Top`/`Right` отсутствовало на объекте, который helper ожидал использовать как parent. Это может быть неподходящий объект либо closure/lifetime-ситуация; сам stack не выбирает между ними. Ошибки зафиксированы до действий добавления Patrol-точек, поэтому они не следуют за этими кликами; их связь с инициализацией UI/самими маркерами остаётся неизвестной.

**Tooltips:** stock tooltip кода на этом SHA позиционирует окно относительно parent и читает `parent.Top()/Right()` ([`tooltip.lua`, строки 95–123](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/tooltip.lua#L95-L123)), но в этом пути вызывает `AtHorizontalCenterIn`/`AtLeftTopIn`, а не `AnchorToRight` или `AtVerticalCenterIn`. Если у штатного tooltip parent отсутствовал бы `Top/Right`, часть прямых чтений ошиблась бы в `tooltip.lua`, а не автоматически объяснила бы именно два callsite `layouthelpers.lua`. Третий-party tooltip/другая layout-ветка, которая вызывает эти helpers с неподходящим объектом, **может** дать такой симптом; доказательства, что именно она участвовала, нет.

В приложенном `game_28264023.log` есть общий stack через `LayoutHelpers`, `Control` и `LazyVar`, но нет definition-site (он явно заменён заглушкой) и нет путей `map_markers.lua`/`factory_counters.lua`. Поэтому нельзя приписать эти сообщения tooltip, конкретному модулю или конкретному closure. Текущего кода v12 нет, поэтому проверить цикл захвата `view`, повторное переопределение `OnFrame`/`HandleEvent`, ссылки на destroyed parents и порядок teardown невозможно. Минимальная проверка в v12: на каждом layout binding фиксировать имя/type и parent на момент установки; отдельно логировать создание/уничтожение view; перед пересозданием уничтожать controls и bindings старого поколения. Не маскировать эти ошибки `pcall` без устранения неверного parent.

## Нагрузка, события и Sync

Из запроса известно, что в v12 два общих обновления ограничены 30 Гц; исходники, которые должны это делать, здесь отсутствуют, поэтому это не подтверждено независимым просмотром. Сам по себе throttle ограничивает **частоту** конкретного update-кода, но не доказывает ограничение количества объектов/обработчиков или отсутствие утечки:

- один callback на каждый из N controls может стоить O(N) на каждом тике;
- два независимых общих цикла по 30 Гц — не то же самое, что один общий цикл; суммарная цена зависит от содержимого;
- повторное оборачивание `WorldView.HandleEvent`, повторная подписка на Sync/OnSync или повторное создание драйверов при каждом открытии UI могут накапливаться, даже если каждый цикл throttled;
- если `SetNeedsFrameUpdate(true)` оставлен у неактивного драйвера, он продолжает запрашивать работу; одноразовые callbacks в штатном коде снимают флаг после завершения, например `Text:StreamText` и minimap reset.

Чтобы подтвердить отсутствие неконтролируемой нагрузки, в исходниках v12 надо найти единственный владелец каждого driver, все пути включения/отключения update-флага, каждый handler/Sync subscribe и симметричное удаление. На native check записать число драйверов/обработчиков до и после нескольких циклов hide/show/recreate, измерить фактические тики, количество объектов и количество Sync-сообщений при неизменном состоянии. Наличие лимита «30 Гц» без этих проверок не закрывает leak/perf-риск.

## Доказано / гипотеза / неизвестно

### Доказано исходниками FAF

- `Group` наследует `Control`; базовый Maui `Control` предоставляет `OnFrame`, `SetNeedsFrameUpdate`, `IsHidden`, `SetRenderPass`.
- `PostGlow=8` штатно определён; `Text` наследует `Control`, поэтому метод render-pass доступен.
- `Project` принимает world `Vector`, возвращает `Vector2` control-space; штатный код переносит его на origin текущего WorldView и проверяет границы текущего view.
- `WorldCamera`, `WorldCamera2`, `CameraHead2`, `MiniMap` — разные зарегистрированные views; cartographic toggle и strategic-icons callback — разные механизмы.
- На commit `f643861f…` LayoutHelpers lines 318/371 вызывают `parent.Right()`/`parent.Top()` из LazyVar closures.

### Не подтверждено / гипотезы до получения v12 source

- что v12 Group-драйвер реально вызывается нужным образом при всех его parent/visibility/size состояниях;
- что все подписи v12 получают правильную проекцию, root frame, depth и clipping в split-view/Multihead;
- что v12 callback-closures не захватывают изменяемый `view`/родителя и не переживают их уничтожение;
- что tooltip вызвал ошибки `Top/Right` в v11;
- что ограничение 30 Гц исключает повторные handlers, per-control work, неограниченный рост таблиц или Sync-поток.

### Подтверждённых дефектов именно v12 нет

Это **не** означает «ошибок не найдено» или «рендеринг исправен»: targeted files отсутствуют, поэтому такой вывод был бы неподтверждённым.

## Минимальные предложения перед финальной проверкой

1. **Источник/артефакт:** приложить два исходных файла v12 (и `mod_info.lua`/zip для идентификации версии). Лог v11 уже изучен как conversation attachment; SHA-256 приведён выше, но raw log намеренно не добавлен в Git.
2. **Проекция:** на каждый вид, где нужна метка, вычислять `view:Project(worldPosition)`, переносить на `view.Left()/Top()`, затем в координаты его `GetRootFrame()`; учитывать размеры текста и clip по прямоугольнику именно view. Для layout-helper offsets делить пиксельный offset на `GetPixelScaleFactor()` один раз.
3. **Pass/driver:** `Text:SetRenderPass(UIRP_PostGlow)` — допустимый API-кандидат; для Group-driver явно ставить `SetNeedsFrameUpdate(true)`. Не считать `1×1` доказательством scheduling/render.
4. **Teardown:** делать idempotent cleanup: прекратить запрос frame updates, разрушить child markers/labels, удалить ссылки/handler wrappers, затем освободить owner/control; новый view должен получать только один набор handlers и объектов.
5. **Layout:** вызывать `AnchorToRight` / `AtVerticalCenterIn` только с живыми Maui Controls; переменные view/parent в отложенных closures должны быть стабильны на время жизни layout. Повторить с `LazyVar` extended trace/диагностикой, чтобы связать definition-site closure с ошибкой, а не лечить конкретное имя поля вслепую.
6. **Sync/perf:** отдавать UI только изменившееся/схлопнутое состояние; не отправлять per-frame Sync; один общий throttled driver на модуль предпочтительнее N независимых, если v12 действительно нужна общая частота. Проверить cleanup при закрытии/повторном открытии.

Это предложения для review, не изменения рабочего кода: в этой ветке меняется только данный документ.

## Сценарий нативной проверки FAF

Mocks и Lua 5.0-тесты могут проверить вычисления, но **не являются доказательством видимости Maui-контрола в игре**. Финальную проверку делать на установленной версии мода v12 внутри FAF, зафиксировав точный commit игры/мода.

1. Отключить старые/дублирующие версии мода. Начать local skirmish с воспроизводимой картой; включить диагностический лог с числом созданных WorldView, драйверов, labels и обновлений/с.
2. В основной камере поставить ровно три известные Patrol-точки. Подтвердить отдельно: три значения в панели, три живых Text-controls, правильный `GetParent()`/`GetRootFrame()`, `GetRenderPass()==8`, положительные width/height, видимый не перекрытый depth и вызовы driver `OnFrame`.
3. Перемещать камеру/zoom, увести одну точку за край viewport и вернуть. Текст должен следовать за проекцией, скрываться за границей viewport и возвращаться; проверить, что не остаётся метки на старой позиции.
4. Повторить с UI scale (минимум default и одна отличная настройка), двумя разрешениями и с открытой/закрытой minimap. Панель, minimap и world viewport не должны смешивать координаты.
5. Если режимы доступны: включить стратегические icons, переключить cartographic mode, включить split-view (`WorldCamera2`) и Multihead (`CameraHead2`, если конфигурация поддерживает). Проверить ожидаемую видимость каждой метки в каждом отдельном viewport/root; убедиться, что `MiniMap` не получает route labels, если это не задумано.
6. Повторить hide/show панели и несколько циклов создания/уничтожения UI/WorldView. Проверить отсутствие `Top/Right` LazyVar errors, stale callbacks, дублированных обработчиков и роста количества controls/handlers.
7. Нагрузить максимальное поддерживаемое число точек/фабрик и несколько минут наблюдать фактические update ticks, CPU и частоту Sync. Сравнить логи до/после teardown; никакой рост объектов при каждом тике.
8. Сохранить game.log и снимки экрана для обычного, strategic/cartographic и split/multihead сценариев. Это будет доказательством только проверенных конкретных сценариев; не экстраполировать на непроверенные режимы.

## Источники (все ссылки SHA-pinned)

- [FAF commit 3841: `f643861f1a37c4f7d72d66582d7cd495c442a515`](https://github.com/FAForever/fa/commit/f643861f1a37c4f7d72d66582d7cd495c442a515)
- [Maui `Group`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/group.lua)
- [Maui `Control`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/control.lua)
- [Native Maui control API surface](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/engine/User/CMauiControl.lua)
- [Maui `Text`](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/text.lua)
- [WorldView C API](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/engine/User/CUIWorldView.lua)
- [WorldView UI manager / marker implementation](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/worldview.lua)
- [WorldView Maui wrapper / ping markers](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/controls/worldview.lua)
- [Multihead secondary view](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/multihead.lua)
- [Render-pass constants](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/uiutil.lua)
- [LayoutHelpers](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/maui/layouthelpers.lua)
- [LazyVar](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/lazyvar.lua)
- [Stock tooltip](https://github.com/FAForever/fa/blob/f643861f1a37c4f7d72d66582d7cd495c442a515/lua/ui/game/tooltip.lua)
