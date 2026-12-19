# v106 experimental ZIP: UI-02 order-hint recovery and diagnostics

Локальная дата сборки и проверки: **2026-12-18**. Branch:
`arena/31112c6e-platoonsquadgenerator`; PR base: `main@5f0739d7ed54141a0533db152648665db555a405`.
Непосредственная base этого increment до commit: remote `59d606ff7c082fee0e59897e31a3b49ea6685f2e`.

**Статус: отдельный experimental ZIP, не GitHub release и не release candidate. PR #40 не
мерджится. Native FAF/game, native LuaPlus, save/load и multiplayer для v106 не запускались.**

## 1. Разделение v105 и v106

- Historical `releases/PlatoonSquadGenerator-105.zip` не перезаписан. Его SHA-256 остаётся
  `6b3e254e8c4ad2cd98767a62b47a8c7f00532c40fdfd6cd68bbd20afc9000213`.
- Четыре v105 paths (`lua/ui.lua`, `lua/chain_diagnostics.lua`, `tests/test_v105_ui.py`,
  `tests/test_v105_chain_diagnostics.py`) восстановлены к
  `ab696a99e051836726d7003a46b5bafd791fef29`; `git diff` этих paths против `ab696a9` пуст.
- UI-02 перенесён в `experiments/rally-106/PlatoonSquadGenerator/` и отдельные
  `tests/test_v106_*.py`; старый UI-02 отчёт сохранён как historical snapshot с ссылкой
  на этот текущий отчёт.
- Новый архив создаётся только как `releases/PlatoonSquadGenerator-106.zip`. Packager
  использует mode `x` и отклоняет overwrite.

## 2. Граница v105 → v106 delta

| Path | Изменение |
|---|---|
| `lua/ui.lua` | UI-02 verified assignment/readback, pending previous/wrapped journal, protected rollback и idempotent retry; diagnostic global `PSGChainDiagnostics106`. |
| `lua/chain_diagnostics.lua` | UI-02 FAF-shaped ranged-unpack compatibility и `string.find` captures вместо unavailable `string.match`. |
| `lua/runtime.lua`, `lua/service.lua`, `hook/lua/SimCallbacks.lua` | Только переименование `PSGChainDiagnostics105` → `PSGChainDiagnostics106`; побайтово проверено нормализованным сравнением. |
| `mod_info.lua` | `version = 106`, UID `platoon_squad_generator_106`, experimental UI-02 description; явно указано отсутствие v106 native-game test. |
| `README.md` | Новый текущий v106 раздел; весь прежний README сохранён byte-identical historical suffix. |

Остальные payload files совпадают с v105. Новый squad/influence/production algorithm не
добавляется. `PSGChainDiagnostics106` исключает перезапись diagnostic singleton между
версиями при сравнении. Shared playtest fixtures теперь выбирают versioned global из
фактически загружаемого source вместо hardcoded `105`.

Добавлены `tools/package_rally106_experiment.py`, шесть v106 test modules и explicit
rebuild/compare entries для v106 в `.github/workflows/checks.yml`. Generic composition
helper comment больше не называет additive exception «v105-only».

## 3. Архив и критические hashes

`releases/PlatoonSquadGenerator-106.zip`:

- **154324 bytes**, **22 files**, `ZipFile.testzip() = None`;
- SHA-256: **`383258c008a9bbfe514756c1cf2c58c4a20f972cccd613e43da359a6b0b6c15f`**;
- composition preflight: **8 overlay + 14 baseline = 22 files**;
- package test сверяет каждый archived byte с selected source и точный manifest.

| Source | SHA-256 |
|---|---|
| `mod_info.lua` | `2ee8b3c79456c0f03cc275efa4ffe17dff7391b464428ad00983037614850e68` |
| `README.md` | `06150d7b6e9a93cafc8718b71638b0bf9e910c075df1efe72c99488b089ed750` |
| `lua/ui.lua` | `4275503ed00be2b423b321dc6044164c12bcff8cb0a0eec628a74d6dd01347f2` |
| `lua/chain_diagnostics.lua` | `6c46f0cbccdd94ef1cb6c8b1f461199759d42dcd6f1321801dd1502b25522a42` |
| `lua/runtime.lua` | `daa8d67225fd77a2a1cd22a0705671ec769c24a37c18b65105d48be7765e745a` |
| `lua/service.lua` | `7dce537520c61ed738f06f0182a21040d2fc1a731b961a2304a49798a75530f2` |
| `hook/lua/SimCallbacks.lua` | `02d6eed9b51664cd151a4f5ba8e49d93a0a6618ab6e511484f8edf93dd2151ce` |

## 4. Пост-split verification

| Проверка | Фактический результат |
|---|---|
| Focused v105 non-package modules | **48/48 OK** |
| Focused v106 non-package modules | **61/61 OK** |
| `test_v105_package test_v106_package` | **4/4 OK** |
| Полный `.venv/bin/python -m unittest discover -s tests -v` | **1245 tests, OK, 52.681 s**, exit 0 |
| Python compilation и `git diff --check` | OK |
| `python3 tools/check_repository_layout.py` | `Repository layout OK; 12 historical and 22 newer releases retained` |
| Pre-existing release hashes против `/tmp/ui02-release-hashes-before.json` | **33 checked, 0 changed**, до и после build |

Полный log локального run: `/tmp/v106-full-final.txt`. Строки про `gone.lua`,
`new.lua`, `a.lua` и `2 files, identical contents` являются output passing
`compare_archives` fixtures, не suite failures; итоговый unittest result — `OK`.

### Внешний rebuild без записи в `releases/`

Оба packagers вызваны с destination во временном `/tmp/v106-final-rebuild-*`:

- v105: `compare_archives.py` — **22 files, identical contents**; rebuilt archive
  **byte-identical**, 151717 bytes, SHA-256
  `6b3e254e8c4ad2cd98767a62b47a8c7f00532c40fdfd6cd68bbd20afc9000213`;
- v106: `compare_archives.py` — **22 files, identical contents**; rebuilt archive
  **byte-identical**, 154324 bytes, SHA-256
  `383258c008a9bbfe514756c1cf2c58c4a20f972cccd613e43da359a6b0b6c15f`;
- повторный `build()` на каждом существующем external destination вызвал
  `FileExistsError`; bytes не изменились.

## 5. Ограничения и открытые проверки

- Это Lupa/mock/package evidence. Оно не доказывает native FAF installation, принятие
  order hint sim, gameplay improvement, save/load или multiplayer behavior. Log event
  `returned` означает return из `SimCallback`, не acceptance приказа.
- FAF `lua-lang` binaries отсутствуют после workspace refresh; новый post-split `luac`
  run не выполнялся. Historical compiler/probe results остаются в
  `docs/evidence/version-105-ui02.md` и не выдаются за новую native validation.
- Исторический отдельный direct-overlay comparison давал **61 run / 59 OK / 2 ERROR**
  также на v104/v105: `test_existing_rally_relocation_preserves_old_unit_orders` и
  `test_ambiguous_two_remaining_builds_are_not_automatically_reordered`. Они не скрыты
  и не объявляются исправленными в v106; зелёный default discovery не должен подменять
  этот отдельный сравнительный набор.
- Нужен отдельный disposable one-human native session и новый полный log, если пользователь
  позже запросит игровую проверку. В текущем task она не запрашивалась и не выполнялась.
