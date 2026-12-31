# Пакет DESYNC-FIX — отчёт о выполнении (формат §8 `PROMPT-CODE-CHANGES.md`)

Три репозитория: **SCD** (`Supreme-Commander-Domain`, база `331070e`, серия
`docs/desync-patches/scd/*.patch`), **CAO** (`Campaign-AI-Overhaul`, база `7fc82f4`, серия
`docs/desync-patches/cao/*.patch`), **PSG** (этот репозиторий, оверлей
`experiments/rally-189/PlatoonSquadGenerator/`, v189). Серии патчей — архив и
документация сделанного, не транспорт: CAO уже целиком в своём `main` по ветке; серия SCD
сделана на базе v66, а `main` SCD ушёл к v67–v73 — `git am` поверх v66 потерял бы их
содержимое, поэтому зоны SCD переносятся на актуальное дерево вручную по этому отчёту
(см. `docs/desync-patches/README.md`). Нумерация зон, тестов (T1–T11) и
ссылки `REPORT.md §…` — из ТЗ (`REPORT.md`, `PROMPT-CODE-CHANGES.md`, `REVIEW-V3.md`).
Правило пакета соблюдено: `mods/current` (v82) не менялся; для PSG всё в оверлее,
который пакуется поверх v82 (`tools/package_rally189_experiment.py`).

## 0. Проверки до кода (§7 шаг 0)

* **Соотношение beat/время** установлено в V3 (две шкалы, калибровка по логу); новых партий в
  пакете нет, сдвиг не пересчитывался. Для партии 28347755 (три лога + реплей) разбор лежит в
  `docs/playtests/analysis-game_28347755-desync.md`: первым разошёлся Dark (beat 8350), вторым
  Salo (12850), checksum на паузе совпадали, расходилось движение юнитов, асимметричных команд
  в реплее нет; в логах играли SCD v72/v69 — строк пробы (`[DESYNC_PROBE]`) нет, поэтому
  классы A/B по этой партии не разделены.
* **Гейт Z12** написан по спецификации (сканера ни в одном репозитории не было) и стоит в CI
  всех трёх репозиториев **после** Z0.
* **Достижимость компаратора SCD** (§8 шаг 7): в Z1 добавлен счётчик входов в ветку равных
  EntityId (`RosterWatch.SortTies`, зеркало `GetJobsMetrics().SortTies`) и одна bounded WARN с
  `tick=`; по коду ветка для живых юнитов недостижима — счётчик это подтвердит или опровергнет
  в игре.
* **Окружение проверок:** `lupa==2.8`; стоковый Lua 5.0 (`v5.0` из `github.com/lua/lua`,
  `gcc -O2`) для `loadfile`; тесты CAO читают мод по пути `Coop_AI_Mod/` — без симлинка
  `Coop_AI_Mod -> Campaign_AI_Overhaul` падают 210 тестов с ложными ошибками «файл не найден»
  (не дефект кода, но ловушка для чистого клона; симлинк в репозитории не закоммичен).

## 1. Зоны

### Z0 — SCD (коммит `6dae9e1`)

```
Z0 SCD
  изменено: hook/lua/SimCallbacks.lua, desync-probe/hook/lua/SimCallbacks.lua,
            hook/lua/UserSync.lua, hook/lua/keymap/misckeyactions.lua,
            hook/lua/ui/controls/worldview.lua, hook/lua/ui/game/gamemain.lua —
            шесть мест поиска себя в __active_mods
    -  for _, activeMod in pairs(__active_mods or {}) do
    -      if uid:sub(1, string.len(DomainModUidPrefix)) == DomainModUidPrefix then modLocation = activeMod.location break end
    +  local selfMod = ResolveSelfMod(DomainModUidPrefix, "Supreme Commander Domain E2")
    +  local modLocation = selfMod and selfMod.location or false
       -- полный проход без break; старшая числовая версия (version, иначе хвост uid);
       -- при равенстве больший uid строкой; WARN только из sim-хука
  почему: порядок массива __active_mods у клиентов различается (REPORT.md §3, §4.1);
          при двух включённых копиях первое совпадение импортирует у клиентов разные папки.
  тест: T1 — прошёл (tests/test_desync_fix_z0.py: пары _49/_50, _9/_50, _99/_126 в обоих
        порядках массива → старшая числовая версия, ровно одна WARN); T2 — прошёл (0 копий →
        nil без исключения); хелпер байт-идентичен во всех шести местах; pairs(__active_mods)
        в моде больше нет.
  риск: при одной копии поведение то же (та же папка, WARN нет). При двух копиях
        клиенты, раньше бравшие старую, теперь берут новую — это и есть цель.
        Проверить в игре: искусственный дубликат → одна строка
        "Supreme Commander Domain E2: N copies of the mod are enabled; using …" у всех.
  не установлено: была ли в партиях 28320264/28306683 именно пара копий (в логах
        только uid играющих модов); ответ даст блок Active game mods двух клиентов.
```

### Z1 — SCD (коммит `611890a`)

```
Z1 SCD
  изменено: lua/sim/domain_visual_prototype.lua — пять компараторов table.sort
            (AutoRecruitForDomain :2193, Park.Shields :3121, Park.Ranks :3169,
            CollectJobCandidates :5544, ScanStructuresForDomain :8330) и хелпер в
            RosterWatch :723
    -  return tostring(a.Unit) < tostring(b.Unit)
    +  -- EntityId → позиция (x, затем z; заданная раньше отсутствующей) → false
    +  return RosterWatch.TieByPosition("job candidates", a.Pos, b.Pos)
    -  return tostring(a.Bp) < tostring(b.Bp)        -- ScanStructuresForDomain
    +  -- сравниваются сами rec.Bp (строка BlueprintId) и rec.EntityId (число снимка)
  почему: tostring(userdata) — адрес в процессе клиента; при равных EntityId порядок
          зависел от клиента (REPORT.md §4.2).
  тест: T3 — прошёл (tests/test_desync_fix_z1_comparators.py: разные EntityId в двух
        входных порядках → одинаковый порядок; полностью равные ключи → одинаковые снимки
        и счётчик SortTies; антисимметрия cmp(a,b) == not cmp(b,a); nil-позиции не роняют).
  риск: при неравных EntityId порядок сортировки тот же, что и раньше (первый ключ не
        менялся); для vanishedList сравниваются rec.Bp/rec.EntityId снимка. Проверить в игре:
        в логе нет "sort tie in …" — ветка недостижима, как и ожидается по коду.
  не установлено: реально ли живые юниты попадают в ветку равных EntityId (счётчик
        SortTies + одна WARN с tick= ответят).
```

### Z2 — SCD (коммит `406dce3`)

```
Z2 SCD
  изменено: lua/sim/domain_visual_prototype.lua RecruitWork.Open :1991
    -  table.sort(list, function(a, b) return a.LegSq < b.LegSq end)
    +  table.sort(list, function(a, b)  -- LegSq → Job.Pos[1] → Job.Pos[3] → (Job.Key or "") → false
       -- усечение до JobCap=12 строго после сортировки
  почему: вход — pairs(domain.Jobs) (хеш-порядок); при равных LegSq (симметричная база)
          усечение до 12 оставляло набор, зависящий от порядка обхода (REPORT.md §4.3).
  тест: T4 — прошёл (tests/test_desync_fix_z2_recruit_work.py: 16 заданий, 12 с равным
        LegSq, три порядка вставки → одни и те же 12 ключей в одном порядке).
  риск: при разных LegSq выбор тот же; при равных — теперь западнее/севернее задание идёт
        первым. Проверить в игре: домен ремонтирует и перестраивает как раньше.
  не установлено: ничего — полный порядок закрыт ключом Job.Key.
```

### Z3 — SCD (коммит `0bbea02`, последний в серии — меняет формат ключа)

```
Z3 SCD
  изменено: lua/sim/domain_visual_prototype.lua HalfGridCoordString → HalfGridKey :2966,
            JobsMetrics :2911 (KeyBoundaryHits/KeyBoundaryLogs)
    -  if half * 2 == twice then return string.format("%d", half) end
    -  return string.format("%d.5", half)
    +  local key = math.floor(value * 2 + 0.5)   -- целые полуметры; "rebuild:25:25" → "rebuild:50:50"
    +  -- координата в ±1e-6 от границы округления: счётчик + LOG сырого значения с tick=
  почему: граница округления лежит у x.25/x.75; один и тот же ключ у клиентов гарантирован
          только вне полосы ±1e-6 (REPORT.md §4.6). Классы эквивалентности не меняются —
          гигиена формата + измерение, не доказанный фикс.
  тест: T5 — прошёл (tests/test_desync_fix_z3_position_key.py: 749.4999999 / 749.5 /
        749.5000001 → один ключ без "."; разбиение совпадает со старым форматом на плотной
        сетке; счётчик срабатывает только у границы; лог ограничен). test_domain_jobs.py:
        ожидание ключа обновлено.
  риск: потребители ключей (36 вызовов PositionKey) ключ не парсят; UI ключей не получает.
        Проверить в игре: строки "position key from a raw coordinate … at a rounding
        boundary" — их число и значения.
  не установлено: встречаются ли сырые координаты в полосе ±1e-6 от границы
        (KeyBoundaryHits в логе ответит).
```

### Z4 — SCD (коммит `fdeec96`)

```
Z4 SCD
  изменено: lua/sim/domain_visual_prototype.lua ReportScanError :2925
    -  "Supreme Commander Domain E4: %s failed (contained): %s", context, tostring(err)
    +  "… %s failed (contained) tick=%s: %s", context, RosterWatch.ReadTick() or "unavailable",
    +  string.gsub(tostring(err), "0x%x+", "0xADDR")
  почему: сбой среза сопоставляется с "Desync at beat N tick T" только по тику сима, а текст
          ошибки нёс адреса объектов, разные у клиентов (REPORT.md §4.5; R6/R7).
  тест: T6 — прошёл (tests/test_desync_fix_z4_scan_error_tick.py: ошибка только на срезе 3 →
        проход завершается, одна bounded WARN с tick=, JobsMetrics.Errors +1, ретрая нет,
        лимит 5 строк).
  риск: поведение не меняется (срез не повторяется, счётчики те же). Проверять нечего,
        кроме формата строки.
  не установлено: ничего.
```

### Z5 — CAO (коммит `5488ad2`, кода нет)

```
Z5 CAO
  изменено: только тесты coop-ai-audit/tests/test_desync_fix_z5_limits.py
  почему: ProjectRoom — fail-closed false на 17-й записи при любом порядке pairs, при ≤16
          полный подсчёт; AvailableAtHome — 0 на 9-м члене. Сортировка перед лимитом
          меняла бы семантику (REPORT.md §4.7), поэтому логика не тронута.
  тест: T7 — прошёл (20 записей в двух порядках → false; ≤16 с совпадениями → одинаковый
        подсчёт); T11 — прошёл (0 при >8, фиксация текущего поведения).
  риск: нет изменений.
  не установлено: семантика AvailableAtHome — отдельное геймплейное решение владельца.
```

### Z6 — CAO (коммит `abb3102`)

```
Z6 CAO
  изменено: Campaign_AI_Overhaul/lua/CoopRandom.lua (новый: Int, OfArray, Report, Debug);
            hook/lua/AI/OpAI/BaseManagerPlatoonThreads.lua :785 :1548 :1576,
            hook/lua/AI/OpAI/aiarchetype-balanced.lua :104, hook/lua/aibrains/campaign-ai.lua
            :570 :633, hook/lua/editor/MiscBuildConditions.lua :82, hook/lua/ScenarioPlatoonAI.lua
    -  local builder = table.random(PossibleBuilders)      -- индекс из pairs-таблицы
    +  local builder = CoopRandom.OfArray(PossibleBuilders) -- массив через table.getn, один draw
    -  Random(1, numPoints)
    +  CoopRandom.Int(1, numPoints)                         -- счётчик draw на тик
  почему: Random() синхронизирован, но последовательность одна на игру: клиенты расходятся,
          если число вызовов на тик различается или индекс берётся из таблицы с
          недетерминированным порядком (REPORT.md §4.6, прецедент faf-re#249).
  тест: T8 — прошёл (coop-ai-audit/tests/test_desync_fix_z6_random.py: одинаковый выбор при
        той же последовательности и массиве; draws = числу вызовов Int/OfArray; сброс при
        смене тика; пустой массив → nil без draw; Debug-лог "[COOP_RNG] tick=… draws=N").
        grep "\bRandom(" и "table\.random" — только в lua/CoopRandom.lua; Lua 5.0 loadfile OK.
  риск: экспорт модуля — глобалы, а не "local M … return M" (import() FAF возвращает
        окружение модуля; отступление от образца ТЗ задокументировано в коммите). Число
        draw на тик не изменилось. Проверить в игре: базы ИИ строят как раньше; при
        CoopRandom.Debug строки [COOP_RNG] совпадают по тикам у клиентов.
  не установлено: Z6a/Z6b (10 скаут-приказов → 1) не делались — отдельное решение с
        игровой проверкой.
```

### Z0 — CAO (коммит `4b3ce3f`)

```
Z0 CAO
  изменено: 20 мест в 17 файлах (hook/lua/AI/*, hook/lua/AI/OpAI/*, hook/lua/aibrains/
            campaign-ai.lua, hook/lua/editor/BaseManagerBuildConditions.lua,
            hook/lua/sim/units/{Factory,Structure}Unit.lua, hook/lua/SimObjectives.lua,
            lua/Coop{AttackPressure,BonusFactoryEngineers,StructureAutoUpgrade}.lua)
    -  for _, mod in pairs(__active_mods) do if string.find(mod.uid, 'campaign_ai_overhaul_') then … break
    +  local mod = ResolveSelfMod('campaign_ai_overhaul_', 'Coop AI')  -- байт-идентичный локальный хелпер
       campaign-ai.lua: assert(CoopDiag, …) → WARN + ранний return (стоковый мозг вместо падения чанка)
  почему: то же, что Z0 SCD; пара campaign_ai_overhaul_49 + _50 у игроков встречалась.
  тест: T1 — прошёл; T2 — прошёл (0 копий → WARN и стоковый мозг, без import);
        байт-идентичность хелпера в 17 файлах; pairs(__active_mods) в моде нет
        (coop-ai-audit/tests/test_desync_fix_z0.py).
  риск: замена assert на return при отсутствии CoopDiag меняет исход с «падение чанка»
        на «стоковый мозг» — безопаснее, но заметно по WARN. Проверить в игре: одна строка
        "Coop AI: N copies …" только при дубликате.
  не установлено: см. Z0 SCD.
```

### Z0 — PSG (v189, `experiments/rally-189`)

```
Z0 PSG
  изменено: 14 мест: lua/runtime.lua :7 :35 :67 :88 :111 :155 :182 :212, lua/service.lua :9 :43,
            lua/ui.lua :4, hook/lua/SimCallbacks.lua :6, hook/lua/UserSync.lua :3,
            hook/lua/ui/game/gamemain.lua :4
    -  for _,mod in pairs(__active_mods or {}) do
    -      if type(mod.uid)=='string' and string.find(mod.uid,'^platoon_squad_generator_%d+$') then location=mod.location; break end
    +  local mod,bestVersion,copies=nil,-1,0   -- полный проход, max tonumber(хвоста uid)
    +  for _,candidate in pairs(__active_mods or {}) do … if version>bestVersion then mod,bestVersion=candidate,version end
    +  WARN('[PSG_PLAYTEST] '..copies..' copies of the mod are enabled; using '..uid..' v'..bestVersion..' - remove the old mod folder')  -- один раз, sim и UI
  почему: то же, что Z0 SCD; инлайн вместо общего хелпера — у PSG 8 независимых
          резолверов в одном файле (rally-оверлеи без общего модуля загрузки), образец
          ТЗ соблюдён по смыслу (без break, числовая версия, одна WARN).
  тест: T1 — прошёл (tests/test_v189_audit.py ResolverRunTests/HookRunTests: все 14 блоков
        при обоих порядках массива берут _189 против _188, _9/_50, _99/_126; версия числовая,
        не лексическая; WARN один раз на окружение); T2 — прошёл (0 копий → nil, чужой мод
        не считается). Контрольный прогон тех же случаев на v188 падает — зависимость от
        порядка была реальной.
  риск: UI-хук в реплее ничего не резолвит и не предупреждает (как и раньше);
        при одной копии текст лога тот же. Проверить в игре: две папки v188+v189 → одна
        строка "copies of the mod are enabled; using platoon_squad_generator_189" у всех,
        панель и сим от v189.
  не установлено: встречался ли дубликат PSG в разошедшихся партиях (в логах 28347755
        один uid у всех троих — там причина не Z0).
```

### Z8 — PSG (v189)

```
Z8 PSG
  изменено: lua/runtime.lua Methods:AdoptPresentUnits :4373 (переписан), pickupTarget :7691
            (тай-брейк), замки [ИНВАРИАНТ] :1215 :3038 :4682; lua/succession.lua :555
    -  for _,u in ipairs(GetUnitsInRect(…)) do … table.insert(g.units,{object=u,…}); adopted=adopted+1 …
    +  -- первый проход только читает; кандидаты {object,blueprint,id=entityNumber(id)}
    +  table.sort(candidates,function(a,b) return a.id<b.id end)
    +  for _,candidate in ipairs(candidates) do … усыновление ≤ STAGE_MAX_BATCH …
    -  if … and (bestDistance==nil or distance<bestDistance) then best,bestDistance=unit,distance
    +  elseif distance==bestDistance then … if id~=nil and (bestId==nil or id<bestId) then best,bestId=unit,id end
  почему: порядок выдачи GetUnitsInRect не контрактен. В v188 при 8 пригодных танках и
          дефиците 5 «какие именно пять» решал порядок списка движка; пин при равных
          расстояниях брал первого в списке. (В ТЗ зона описана по v82 как булев
          запрет — в оверлее v188 код другой, поэтому логика изменена, а не только замок.)
  тест: T9 — прошёл (tests/test_v189_audit.py AdoptionCase: пять младших EntityId
        усыновляются при прямой и обратной выдаче, лог bind_adopted в том же порядке, лимит
        партии и дефицит держатся, юнит без EntityId остаётся для rally-claim, дубль
        усыновляется один раз; PinCase: равные расстояния → меньший EntityId в обоих
        порядках и в шести перестановках, ближний всё равно побеждает). На v188 те же
        случаи падают.
  риск: юнит с нечитаемым EntityId больше не усыновляется в этом проходе (его берёт
        обычный rally-claim); порядок усыновления по id, а не по положению в списке — для
        игрока неразличимо. Проверить в игре: пять bind_adopted unit=<id> по возрастанию.
  не установлено: ничего — выбор теперь функция от множества юнитов.
```

### Z9 — PSG (v189)

```
Z9 PSG
  изменено: замки без изменения логики: lua/runtime.lua :4973 (pairs(__blueprints) →
            table.sort(list), seen снимает дубли), :9148 (сортировка заводов по числу
            EntityId), lua/composition.lua :510 (каталог).
  почему: pairs(__blueprints) — хеш-порядок; безопасен только пока список сортируется до
          чтения. Замок запрещает «первый подходящий» и удаление сортировки.
  тест: T9 — прошёл (tests/test_v189_audit.py CatalogueCase: каталог одинаков при
        перевёрнутом порядке pairs; InvariantSourceTests: каждый GetUnitsInRect/
        pairs(__blueprints) несёт замок или сортировку).
  риск: нет изменений кода. lua/map_markers.lua table.sort(parts) и tostring(view) —
        UI-only (§6 ТЗ), не трогались.
  не установлено: ничего.
```

### Z10 — `mod_info.lua` (все три репо) — сознательно не сделано

```
Z10
  изменено: ничего.
  почему: before/after помогают только для проверенной некоммутативной пары модов; любой
          цикл ограничений в FAF 3841 отбрасывает весь топосорт ("Inconsistent mod order
          lists"); after не наследуется из requires. Ни одна пара не подтверждена:
          исходники Roguelike Mode / Sentinels недоступны, в логах 28347755 порядок sim-модов
          у троих разный, но Z0 снимает зависимость от него для наших модов.
  тест: нет (нечего тестировать).
  риск: при добавлении «на всякий случай» — хуже, чем без него.
  не установлено: некоммутативность пар с Roguelike v31 / Sentinels. Как проверить:
          в логах двух клиентов блок "Active game mods for blueprint loading" с разной
          относительной позицией нашего мода и разный результат (хеш blueprint из пробы Z11).
```

### Z11 — SCD (коммит `834e399`)

```
Z11 SCD
  изменено: desync-probe/lua/sim/desync_probe.lua (FingerprintVersion 2; +230 строк),
            tools/modfinger.py, desync-probe/README.md
    +  [DESYNC_PROBE] bp <BlueprintId> v2 h=<hash>     -- канонический хеш (ключи отсортированы,
                                                        -- глубина 6, %.4f, bool 1/0), ≤96 строк
    +  [DESYNC_PROBE] resolved <family> uid=… v… copies=N <location>   -- правило Z0
    +  [DESYNC_PROBE] state t300 … rng=<draws>/<tick>|na  -- CoopRandom.Report через rawget
  почему: прежняя проба не разделяла класс A (одни моды — разные значения blueprint) и
          класс B (расхождение рантайм-логики) (REPORT.md §4.8).
  тест: tests/test_desync_fix_z11_probe.py — прошёл (хеш не зависит от порядка ключей и
        видит изменение числа; лимит строк; resolved при любом порядке; rng=na/17/2;
        сломанный модуль → na; всё под pcall); modfinger: равные хеши исключают класс A,
        разный хеш называет BlueprintId; схема 1 читается.
  риск: только лог (один агрегат на 300-м тике). Проверить в игре: у двух клиентов
        одинаковые "bp … h=" при разном порядке модов.
  не установлено: ничего до прогона на двух клиентах.
```

### Z12 — все три репо

```
Z12 SCD (ba6bde1) / CAO (0e68033) / PSG (v189)
  изменено: tools/nondet_scan.py (один и тот же файл во всех трёх; в CAO —
            coop-ai-audit/tools/), tools/nondet_allowlist.txt, шаг CI "Desync pattern gate":
            SCD/CAO .github/workflows/nondet-gate.yml, PSG .github/workflows/checks.yml
            (перед mock-тестами). Правила по таблице ТЗ, комментарии Lua отбрасываются до
            сопоставления; out/nondet.json + out/nondet.md; --fail-on=all --strict-allowlist
            (неиспользованная строка allowlist = провал).
  пути PSG: sim-модули оверлея v189 (runtime, service, succession, composition, experimental,
            heavy, sacu, trajectory, chain_diagnostics, perf), hook/lua/SimCallbacks.lua,
            hook/lua/SimSync.lua, hook/lua/sim/ и mods/current/…/lua/probe.lua (единственный
            sim-файл, который архив берёт из v82). ТЗ называло пути mods/current — цель PSG
            по решению владельца оверлей, а не current; состав — то, что реально в zip.
  allowlist: SCD 2 строки (Approval.ClearedPass[tostring(key)], snapshot.Domains[tostring(id)]);
            CAO 2 (tostring(name) < tostring(bestName) — имя BaseManager; строка лога);
            PSG 13: 3 × ACTIVE-MODS-PAIRS (это сами резолверы Z0 — полный проход без break),
            6 × SORT-TOSTRING (fallback-компараторы, где tostring от уже числового EntityId
            или строки; tostring(size(q)>4) — не компаратор), 1 × KEY-TOSTRING
            (wanted[tostring(id)], id — число EntityId), 2 × CLOCK-SYSTEM (perf.lua — часы
            только для строк [PSG_PERF], в решения не входят). Каждая строка с обоснованием.
  почему: критерий приёмки ТЗ — PR с tostring(a) < tostring(b) в сим-пути падает;
          HEAD после Z0–Z6 проходит.
  тест: T10 — прошёл во всех трёх (tests/test_nondet_scan.py: файл с
        tostring(a) < tostring(b) → код 1; то же в комментарии → чисто; allowlist закрывает
        только обоснованную строку; unused-строка падает в strict; сим-пути репозитория
        проходят; PSG дополнительно: шаг CI называет ровно пути новейшего оверлея и не
        сканирует UI-модули; на v188 SimCallbacks.lua гейт падает по ACTIVE-MODS-PAIRS).
  риск: ложные срабатывания при новых sim-строках — лечатся строкой allowlist с причиной.
  не установлено: ничего.
```

## 2. Итоговая таблица

| зона | репо | статус | коммит | тест |
| --- | --- | --- | --- | --- |
| Z0 | SCD | сделано | `6dae9e1` | T1, T2 — OK |
| Z1 | SCD | сделано | `611890a` | T3 — OK |
| Z12 | SCD | сделано (гейт 0 open) | `ba6bde1` | T10 — OK |
| Z2 | SCD | сделано | `406dce3` | T4 — OK |
| Z4 | SCD | сделано | `fdeec96` | T6 — OK |
| Z3 | SCD | сделано (формат + измерение) | `0bbea02` | T5 — OK |
| Z11 | SCD | сделано (инструмент) | `834e399` | test_desync_fix_z11_probe — OK |
| Z0 | CAO | сделано | `4b3ce3f` | T1, T2 — OK |
| Z12 | CAO | сделано (гейт 0 open) | `0e68033` | T10 — OK |
| Z5 | CAO | тесты, кода нет | `5488ad2` | T7, T11 — OK |
| Z6 | CAO | сделано (без Z6a/Z6b) | `abb3102` | T8 — OK |
| Z0 | PSG | сделано (v189, 14 мест) | ветка PR #97 | T1, T2 — OK (`test_v189_audit`) |
| Z8 | PSG | сделано (логика + замки) | ветка PR #97 | T9 — OK |
| Z9 | PSG | замки | ветка PR #97 | T9 — OK |
| Z12 | PSG | сделано (гейт 0 open, 27 строк в allowlist 13) | ветка PR #97 | T10 — OK (`test_nondet_scan`) |
| Z10 | все | **не сделано** (нет проверенной пары) | — | — |

Прогоны: SCD `python3 -m unittest discover -s tests` — 324 OK, гейт 0; CAO
`python3 -m unittest discover -s coop-ai-audit/tests -t coop-ai-audit/tests` — 487 OK
(18 skipped, с симлинком `Coop_AI_Mod`), гейт 0; PSG
`LUA50=… python3 tools/run_checks.py full --jobs 4` — 316 модулей, 5272 OK, 74 skipped,
9 expected failures, 0 broken; `test_v189_regression` — 580 OK (вся цепочка v82…v189).

## 3. Сознательно не сделано

| что | почему |
| --- | --- |
| Z10 `before`/`after` в `mod_info.lua` | ни одна некоммутативная пара не подтверждена; цикл в 3841 отбрасывает весь порядок |
| Z6a/Z6b (10 скаут-приказов → 1) | меняет геймплей разведки; отдельный коммит с игровой проверкой (§7 п.7 ТЗ) |
| Семантика `AvailableAtHome` (0 при >8) | не недетерминизм; геймплейное решение владельца (Z5) |
| Правки `mods/current` (v82) PSG | заморожен: CI пересобирает архивы 82…129 из него; всё в оверлее v189 |
| SCD `Memo*`/`Park.*` через `pairs`, `pcall` как таковой, `ScenarioInfo.Options` CAO, `map_markers.lua` PSG | §6 ТЗ — ложные срабатывания, не трогались |
| Пересчёт beat/время по новым партиям | новых логов двух клиентов с пробой схемы 2 ещё нет |
| Прямая запись в репозитории SCD/CAO | нет прав записи — серии в `docs/desync-patches/{scd,cao}/` как архив сделанного; CAO уже в `main` по ветке, для SCD (main v67–v73, база серии v66) — перенос зон вручную по этому отчёту, не `git am` |

## 4. Игровая проверка (§9 ТЗ) — что смотреть

1. Сборка проходит гейт Z12 во всех трёх репо, T1–T11 зелёные (здесь: да).
2. 2 клиента, 15+ минут, набор партии 28320264 (минимум — 28306683).
3. В логах обоих: одинаковая относительная позиция модов в `Active game mods for blueprint
   loading`; нет `Inconsistent mod order lists`; `copies of the mod are enabled` — только при
   искусственном дубликате; при `CoopRandom.Debug` строки `[COOP_RNG] tick=… draws=N`
   совпадают; `[DESYNC_PROBE] bp … h=` совпадают по всем `BlueprintId`.
4. `python3 tools/desync_scan.py <лог1> <лог2>` и `tools/desync_verdict.py` из клона SCD;
   `python3 tools/modfinger.py` для строк пробы.
5. Регресс геймплея: домен ремонтирует и перестраивает (SCD); отряды собираются и уходят по
   маршруту, `bind_adopted` по возрастанию id (PSG); базы ИИ без изменений (CAO).
