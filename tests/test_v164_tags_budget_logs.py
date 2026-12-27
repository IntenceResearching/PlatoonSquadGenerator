"""v164: проходимость по тэгам движка, честные пропуски, бюджет обхода и вода.

Четыре вещи, которые оставались словами в `TODO.md`.

**Теги, не блюпринты (решение владельца).** «Никаких блюпринтов, в игре есть тэги
под конкретные возможности проходимости». Вид юнита читается из `Categories` и
`Physics.MotionType`; в файле проходимости нет ни одного id блюпринта, и это
проверяется отдельно — не глазами, а поиском строковых литералов. Отказ теперь
называет оба тэга в логе (`trajectory_route_split … kind= categories= motion=`),
потому что вердикт, который игрок не может сверить со своим блюпринтом, — не
вердикт.

**Берег проверяется по размеру юнита.** `Radius=0` означал «только сама точка», и
прибрежная точка пропускала наземного юнита; открытый пункт `TODO.md` с v147.
Размер берётся из `Footprint` того блюпринта, который отдаёт движок, а не из
таблицы в моде — ховер на пляже и «Персиваль» на том же пляже не делят одну
догадку.

**Молчаливые пропуски.** Завершённый юнит, которого нет в ledger, и `collect=false`
увеличивали только `g.skipped`. Именно это делало «45/50 → 16/50» нечитаемым:
счётчик двигался, а причина не называлась. Теперь каждая такая единица пишет
`event=unit_skipped reason=… unit=… factory=…`, и сумма `member_dropped
reason=keep_pass` перечисляет снятых юнитов, а не только их число.

**Бюджет обхода групп.** В партии v138 одиннадцать групп стоили 34.26 мс на тик,
из них `groups_scan` 12.31 мс. Проход обслуживает столько групп, сколько влезает в
`GROUP_SCAN_BUDGET`, остальные достаются следующему тику; одна группа
обслуживается всегда, чтобы никто не голодал. Номер отложенной группы пишется в
`event=groups_budget`.

**Вода и «Море: выкл» (§12 п.2).** Механизм был: фильтр и тэги уже отказывают
неподходящим юнитам, смешанный сквад делится. Не хватало видимости — теперь
снимок считает мокрые и сухие точки (`water=`, `dry=`) один раз на ревизию, а
панель пишет «вода, «Море» выкл» в строке траектории и объясняет это в блоке
сообщений. Поведение не меняется: по-прежнему идут те, кто проходит.

Только mock: в игре не запускалось.
"""

import re
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-164/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))


def table(lua, value):
    if isinstance(value, dict):
        made = lua.table()
        for key, item in value.items():
            made[key] = table(lua, item)
        return made
    if isinstance(value, (list, tuple)):
        return lua.table(*[table(lua, item) for item in value])
    return value


def blueprint(motion='RULEUMT_Land', categories=None, size=None):
    hash_ = {'MOBILE': True}
    for name in (categories or ['LAND', 'TECH2']):
        hash_[name] = True
    made = {'CategoriesHash': hash_, 'Physics': {'MotionType': motion}}
    if size is not None:
        made['Footprint'] = {'SizeX': size[0], 'SizeZ': size[1]}
    return made


class TagPassabilityTests(unittest.TestCase):
    """Вид юнита — из тэгов движка, и оба тэга попадают в отчёт."""

    def setUp(self):
        self.lua, self.model = load('trajectory')

    def tags(self, bp):
        return self.model.Tags(table(self.lua, bp))

    def test_categories_alone_decide(self):
        tags = self.tags({'CategoriesHash': {'AMPHIBIOUS': True}})
        self.assertEqual('amphibious', tags.kind)
        self.assertEqual('amphibious', tags.categories)
        self.assertEqual('none', tags.motion)

    def test_motion_type_alone_decides(self):
        tags = self.tags({'Physics': {'MotionType': 'RULEUMT_Hover'}})
        self.assertEqual('amphibious', tags.kind)
        self.assertEqual('none', tags.categories)
        self.assertEqual('amphibious', tags.motion)

    def test_both_tags_travel_together(self):
        tags = self.tags(blueprint(motion='RULEUMT_Water', categories=['NAVAL']))
        self.assertEqual('water', tags.kind)
        self.assertEqual('water', tags.categories)
        self.assertEqual('water', tags.motion)
        self.assertFalse(tags.conflict)

    def test_a_disagreement_is_reported_not_hidden(self):
        # Air category, land motion: the fixture of the v147 matrix. The verdict
        # still has to name both sources and say that they disagreed.
        tags = self.tags(blueprint(motion='RULEUMT_Land', categories=['AIR']))
        self.assertTrue(tags.conflict)
        self.assertEqual('air', tags.categories)
        self.assertEqual('land', tags.motion)
        self.assertEqual('land', tags.kind)

    def test_no_blueprint_id_is_used_to_decide_passability(self):
        source = (MOD / 'lua/trajectory.lua').read_text(encoding='utf-8')
        # Ids like 'uel0202' / 'xal0001' would be a table of blueprints by hand.
        ids = re.findall(r"'([a-z]{3}\d{4})'", source)
        self.assertEqual([], ids)
        # The whole kind is read, never guessed from a name: the category flags of
        # the blueprint hash and its motion type are the only inputs.
        self.assertIn('hash.AIR', source)
        self.assertIn('hash.AMPHIBIOUS', source)
        self.assertIn("physics.MotionType", source)
        self.assertIn('RULEUMT_AmphibiousFloating', source)


class ShorelineRadiusTests(unittest.TestCase):
    """Берег проверяется по размеру юнита, а не по одной точке."""

    def setUp(self):
        self.lua, self.model = load('trajectory')

    def trajectory(self):
        state = self.model.New()
        message = self.model.Action(state, 'trajectory_create', table(self.lua, {'name': 'loop'}))
        self.assertEqual('trajectory_ok', message.key)
        for x in (0, 200, 400):
            message = self.model.Action(state, 'trajectory_point_add',
                                        table(self.lua, {'id': 1, 'x': x, 'z': 0, 'index': x // 200 + 1}))
            self.assertEqual('trajectory_ok', message.key)
        message = self.model.Action(state, 'trajectory_toggle', table(self.lua, {'value': True}))
        self.assertEqual('trajectory_ok', message.key)
        return self.model.Snapshot(state).list[1]

    def env(self, wet_from=195, wet_to=300):
        """Dry ground with one wet strip across it — the shoreline of a coast."""
        lua = self.lua
        holder = lua.table()

        def terrain(x, z):
            return -1 if wet_from <= x < wet_to else 5

        holder['Terrain'] = terrain
        holder['Radius'] = 0
        return holder

    def fits(self, bp, env):
        trajectory = self.trajectory()
        answer = self.model.Fits(trajectory, table(self.lua, bp), env)
        return answer[0], answer[1]

    def test_a_coastal_point_no_longer_passes_a_ground_unit(self):
        # Point 3 is at x=400, so it is dry; the shoreline is 195, and the last
        # point's own square is dry too. Wet strip starts at 195: the point at 200
        # sits in water, 0 and 400 do not.
        ok, reason = self.fits(blueprint(size=(2, 2)), self.env())
        self.assertFalse(ok)
        self.assertEqual('point_wet:2', reason)

    def test_the_unit_square_is_what_makes_the_difference(self):
        # A unit two tiles wide whose own square straddles the shoreline: the point
        # at 200 is in water for both, so this one is decided by the unit size on a
        # point that sits just inside dry ground.
        trajectory = self.trajectory()
        lua = self.lua
        holder = lua.table()
        holder['Terrain'] = lambda x, z: -1 if 202 <= x < 300 else 5
        holder['Radius'] = 0

        def fits(size):
            answer = self.model.Fits(trajectory, table(lua, blueprint(size=size)), holder)
            return answer[0], answer[1]

        self.assertTrue(fits((2, 2))[0], 'a two-tile unit fits a point two tiles from water')
        self.assertFalse(fits((8, 8))[0], 'an eight-tile unit does not: its square is wet')

    def test_amphibious_units_ignore_the_shoreline(self):
        ok, reason = self.fits(blueprint(motion='RULEUMT_AmphibiousFloating',
                                         categories=['AMPHIBIOUS'], size=(8, 8)), self.env())
        self.assertTrue(ok, reason)

    def test_a_blueprint_without_a_footprint_is_still_checked(self):
        # No Footprint at all: one tile is the floor, so the point is still sampled
        # instead of being taken at face value.
        ok, reason = self.fits(blueprint(), self.env(wet_from=201, wet_to=300))
        self.assertFalse(ok)
        self.assertEqual('point_wet:2', reason)

    def test_unit_radius_never_returns_zero(self):
        self.assertEqual(1, self.model.UnitRadius(table(self.lua, {})))
        self.assertEqual(1, self.model.UnitRadius(table(self.lua, {'Footprint': {'SizeX': 1, 'SizeZ': 1}})))
        self.assertEqual(3.0, self.model.UnitRadius(table(self.lua, {'Footprint': {'SizeX': 6, 'SizeZ': 2}})))


class SnapshotWaterTests(unittest.TestCase):
    """Снимок знает, какие точки мокрые, и считает это раз на ревизию."""

    def setUp(self):
        self.lua, self.model = load('trajectory')
        self.state = self.model.New()
        self.model.Action(self.state, 'trajectory_create', table(self.lua, {'name': 'coast'}))
        for index, x in enumerate((0, 100, 200), start=1):
            self.model.Action(self.state, 'trajectory_point_add',
                              table(self.lua, {'id': 1, 'x': x, 'z': 0, 'index': index}))

    def env(self, calls):
        holder = self.lua.table()
        holder['Terrain'] = lambda x, z: calls.append(x) or (-1 if x >= 100 else 5)
        return holder

    def test_wet_and_dry_points_are_counted(self):
        snapshot = self.model.Snapshot(self.state, self.env([]))
        self.assertEqual(2, snapshot.list[1].water)
        self.assertEqual(1, snapshot.list[1].dry)

    def test_without_a_terrain_source_nothing_is_claimed(self):
        snapshot = self.model.Snapshot(self.state)
        self.assertEqual(0, snapshot.list[1].water)
        self.assertEqual(0, snapshot.list[1].dry)

    def test_the_count_is_cached_per_revision(self):
        calls = []
        env = self.env(calls)
        self.model.Snapshot(self.state, env)
        first = len(calls)
        self.model.Snapshot(self.state, env)
        self.assertEqual(first, len(calls), 'a second publish must not read the terrain again')
        self.model.Action(self.state, 'trajectory_point_move',
                          table(self.lua, {'id': 1, 'index': 1, 'x': 150, 'z': 0}))
        self.model.Snapshot(self.state, env)
        self.assertGreater(len(calls), first, 'a moved point has to be measured again')

    def test_the_attach_hands_the_terrain_over(self):
        source = (MOD / 'lua/trajectory.lua').read_text(encoding='utf-8')
        self.assertIn('Module.Snapshot(self:TrajectoryState(), self:TrajectoryTerrain())', source)
        self.assertIn("rawget(_G, 'GetTerrainHeight')", source)


class SilentSkipTests(unittest.TestCase):
    """Пропуск в производстве называет себя, а не только двигает счётчик."""

    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def test_both_silent_paths_write_a_line(self):
        self.assertIn("if not rec.pending then g.skipped=g.skipped+1; skipLog(g,'unledgered',u,f); return end",
                      self.source)
        self.assertIn("if not collect then g.skipped=g.skipped+1; skipLog(g,'not_collected',u,f); return end",
                      self.source)
        self.assertIn("assemblyLog(g,'unit_skipped','reason='", self.source)

    def test_the_skip_log_is_bounded(self):
        block = self.source[self.source.index('local function skipLog'):]
        block = block[:block.index('end\n-- v164 (owner')]
        self.assertIn('>=20', block)

    def test_the_dropped_units_are_named(self):
        self.assertIn("setUnits(g,kept,'keep_pass',dropDetail)", self.source)
        self.assertIn("dropDetail='units='..table.concat(names,',')", self.source)
        self.assertIn('local function memberDropped(g,reason,count,detail)', self.source)


class GroupScanBudgetTests(unittest.TestCase):
    """Обход групп бюджетирован и говорит, сколько отложил."""

    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def test_the_budget_exists_and_is_a_frame_slice(self):
        self.assertIn('GROUP_SCAN_BUDGET=0.004', self.source)

    def test_one_group_is_always_served(self):
        block = self.source[self.source.index('-- v164: the pass is budgeted.'):]
        block = block[:block.index("P.Add('groups_scan'")]
        self.assertIn('if served>0 and groupStart then', block)
        self.assertIn('self.pathGroupCursor=last', block)

    def test_a_deferral_is_reported(self):
        self.assertIn('event=groups_budget served=', self.source)
        self.assertIn("P.Count('groups_scan_n',served)", self.source)

    def test_tags_travel_with_a_refusal(self):
        self.assertIn("..' '..ClassTags(first and first.unit or nil)", self.source)
        self.assertIn("..' '..ClassTags(first and first.unit or nil)\n", self.source)


class WaterWarningTests(unittest.TestCase):
    """§12 п.2: вода плюс «Море: выкл» видны игроку, поведение прежнее."""

    def setUp(self):
        self.ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        self.text = (MOD / 'lua/localization.lua').read_text(encoding='utf-8')

    def test_the_row_says_so(self):
        self.assertIn("(t.water or 0)>0 and not (t.filter and t.filter.sea==true)", self.ui)
        self.assertIn("row=row..' · '..T('trajectory_water_short')", self.ui)

    def test_the_notice_explains_it_once_per_revision(self):
        self.assertIn('S.trajectoryWaterNotice~=noticeKey', self.ui)
        self.assertIn("S.notice:SetText(T('trajectory_water_warning'))", self.ui)

    def test_both_languages_have_the_words(self):
        for key in ('trajectory_water_short', 'trajectory_water_warning'):
            self.assertIn(f'L.ru.{key}=', self.text)
            self.assertIn(f'L.en.{key}=', self.text)

    def test_no_version_numbers_in_the_player_text(self):
        for line in self.text.splitlines():
            if 'trajectory_water_' in line and '=' in line:
                self.assertNotIn('v16', line)
