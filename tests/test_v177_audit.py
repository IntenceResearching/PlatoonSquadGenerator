"""Behaviour checks for the v177 candidate (owner's design after game_28340317).

What the v175 log showed: with the wave on and ``take=2``, 24 full squads left
by their own routes while the wave waited for "squads forming" the whole game
(0 ``experimental_wave_issued``, 82 ``experimental_wave_wait``).  The assembler
dispatched every full squad; the wave could only take what happened to stand
at the rally in the same tick -- never two squads at once.

The owner's design (TRAJECTORY.md 11.4, 11.5.1) and what is checked here:

1. a full squad whose group stands under a wave is HELD at the rally
   (``experimental_hold``), the group goes on to its next squad, and a second
   full squad is held beside the first one on cells of its own;
2. the wave leaves only when ALL ``take`` squads stand held -- with the leader
   and all of them at once -- and the wait names how many are held of how many;
3. who goes with whom is the type of movement: land with land, air with air,
   naval with naval, an amphibious leader with land squads; a mixture is
   allowed only when the player has no factory of the leader's own type;
4. a held squad is released by its own route when the wave is switched off (at
   once) or when no leader that may take it has been identified for
   ``EXPERIMENTAL_HOLD_GRACE`` ticks; the last squad of a finite list is never
   held;
5. the panel says how many squads wait of how many, which one is forming, and
   when the wave is a mixture; the group row counts the held squads.

These remain mock/Lupa checks, not a native FAF playtest.
"""

import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import test_v172_panel as panel


ROOT = Path(__file__).resolve().parents[1]
MOD177 = ROOT / 'experiments/rally-177/PlatoonSquadGenerator'


class ExperimentalModelTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.model = self.lua.execute((MOD177 / 'lua/experimental.lua').read_text(encoding='utf-8'))

    def ev(self, text):
        return self.lua.execute('local M=... ' + text, self.model)

    def test_a_squad_is_air_or_naval_only_when_every_unit_is(self):
        self.assertEqual(self.ev("return M.SquadKind({'air','air'})"), 'air')
        self.assertEqual(self.ev("return M.SquadKind({'naval'})"), 'naval')
        self.assertEqual(self.ev("return M.SquadKind({'air','land'})"), 'land')
        # hover and amphibious units come from land factories and walk with the land squads
        self.assertEqual(self.ev("return M.SquadKind({'amph','land'})"), 'land')
        self.assertEqual(self.ev("return M.SquadKind({})"), 'land')

    def test_who_leads_what(self):
        for leader, squad, expected in (('land', 'land', True), ('land', 'air', False),
                                        ('air', 'air', True), ('air', 'land', False),
                                        ('naval', 'naval', True), ('naval', 'land', False),
                                        ('amph', 'land', True), ('amph', 'naval', True),
                                        ('amph', 'air', False), ('mixed', 'land', False)):
            self.assertEqual(self.ev(f"return M.Compatible('{leader}','{squad}')"), expected,
                             f'{leader} leads {squad}')
        self.assertEqual(list(self.ev("return M.LEADS.amph").values()), ['land', 'naval'],
                         'an amphibious leader prefers the land squads')

    def test_a_mixture_needs_no_factory_of_the_leaders_type(self):
        self.assertTrue(self.ev("return M.MixAllowed('air',{land=true})"))
        self.assertFalse(self.ev("return M.MixAllowed('air',{land=true,air=true})"))
        self.assertTrue(self.ev("return M.MixAllowed('naval',{land=true,air=true})"))
        self.assertFalse(self.ev("return M.MixAllowed('amph',{naval=true})"))
        self.assertTrue(self.ev("return M.MixAllowed('land',{})"))

    def test_holds_answers_by_type_then_by_mixture(self):
        self.assertEqual(tuple(self.ev("return M.Holds({},'land',{land=true})")), (False, 'no_experimental'))
        self.assertEqual(tuple(self.ev("return M.Holds({{kind='land'}},'land',{land=true})")), (True, 'land', False))
        self.assertEqual(tuple(self.ev("return M.Holds({{kind='amph'}},'naval',{naval=true})")), (True, 'amph', False))
        # A Soul Ripper over a land squad: only without an air factory.
        self.assertEqual(tuple(self.ev("return M.Holds({{kind='air'}},'land',{land=true})")), (True, 'air', True))
        self.assertEqual(tuple(self.ev("return M.Holds({{kind='air'}},'land',{land=true,air=true})")), (False, 'kind'))
        # The matching leader wins over the mixture when both stand there.
        self.assertEqual(tuple(self.ev("return M.Holds({{kind='air'},{kind='land'}},'land',{land=true})")),
                         (True, 'land', False))

    def test_match_takes_a_type_with_all_its_squads_or_reports_the_fullest(self):
        best = self.ev('''
          return M.Match({{id=1,kind='land'}},{{id=10,batch=1,kind='land'}},{land=true},2)
        ''')
        self.assertEqual((best.kind, best.held, best.take, best.mixed), ('land', 1, 2, False))
        full = self.ev('''
          return M.Match({{id=1,kind='land'}},{{id=10,batch=1,kind='land'},{id=10,batch=2,kind='land'}},{land=true},2)
        ''')
        self.assertEqual((full.kind, full.held, len(full.squads)), ('land', 2, 2))
        # Air is looked at first, but with one air squad of two the land wave goes.
        chosen = self.ev('''
          return M.Match({{id=1,kind='air'},{id=2,kind='land'}},
            {{id=10,batch=1,kind='land'},{id=11,batch=2,kind='air'},{id=10,batch=3,kind='land'}},
            {land=true,air=true},2)
        ''')
        self.assertEqual((chosen.kind, chosen.held, chosen.mixed), ('land', 2, False))
        self.assertEqual([squad.batch for squad in chosen.squads.values()], [1, 3])
        # An amphibious leader: the land squads first, naval only after them.
        amph = self.ev('''
          return M.Match({{id=3,kind='amph'}},
            {{id=20,batch=1,kind='naval'},{id=10,batch=2,kind='land'},{id=10,batch=3,kind='land'}},
            {land=true,naval=true},2)
        ''')
        self.assertEqual([squad.kind for squad in amph.squads.values()], ['land', 'land', 'naval'])
        # The mixture: no air factory, so the air leader takes the land squads.
        mixed = self.ev('''
          return M.Match({{id=1,kind='air'}},{{id=10,batch=1,kind='land'},{id=10,batch=2,kind='land'}},{land=true},2)
        ''')
        self.assertEqual((mixed.kind, mixed.held, mixed.mixed), ('air', 2, True))
        self.assertEqual(tuple(self.ev("return M.Match({},{},{},2)")), (None, 'no_experimental'))


class RuntimeTests(unittest.TestCase):
    """The assembler holds, the wave takes, the release sends -- in the harness."""

    HOLD_SCENE = '''
      setup()   -- rally {50,0,50}, move {100,0,100}, patrol {120,0,120}
      leader=make(777,false); leader.q={}; leader.pos={60,0,60}
      function leader:IsDead() return false end
      function leader:IsIdleState() return true end
      rt.experimentalObjects={[777]=leader}
      function rt:ScanExperimentals() end
      qualifiedList={{id=777,idle=true,position={60,0,60},reason='idle',kind='land'}}
      function rt:ExperimentalQualified() return qualifiedList or {} end
      zone=rt:ExperimentalZone(); zone.placed=true; zone.wave=true; zone.take=2
      function lines(needle)
        local out={}
        for _,line in ipairs(logs) do
          if string.find(line,needle,1,true) then out[table.getn(out)+1]=line end
        end
        return out
      end
      function last(needle)
        local found=lines(needle)
        return found[table.getn(found)]
      end
      -- The harness drives every unit to its own cell: a unit stands "at the
      -- rally" when it sits on its slot with an empty queue.
      function park(u)
        local e=findEntry(u)
        if e and e.slot then u.pos={e.slot.x,0,e.slot.z}; u.q={} end
      end
      function squad(ids,t0)
        local made={}
        for i,id in ipairs(ids) do made[i]=build(root,id) end
        now=t0; rt:Tick()
        for _,u in ipairs(made) do park(u) end
        now=t0+4; rt:Tick()
        return made
      end
      function entryOf(id)
        for _,e in ipairs(g.units) do if e.object.id==id then return e end end
        return nil
      end
      function heldSquads() return table.getn(g.waveSquads or {}) end
    '''

    def setUp(self):
        with patch.object(panel, 'MOD172', MOD177):
            self.harness = panel._runtime_harness()
        self.lua = self.harness.lua
        self.runlua(self.HOLD_SCENE)

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    # --- 1: the hold -----------------------------------------------------------

    def test_a_full_squad_under_a_wave_is_held_at_the_rally(self):
        self.runlua('squad({101,102},30)')
        line = self.ev("last('event=experimental_hold ')")
        self.assertIsNotNone(line, 'no experimental_hold line')
        self.assertIn('squad=1 kind=land leader=land mixed=false units=2 held_squads=1 take=2', line)
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 0, 'the squad left by its own route')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('table.getn(g.units)'), 2, 'the held squad left the group')
        self.assertEqual(self.ev('heldSquads()'), 1)
        self.assertEqual(self.ev('entryOf(101).wave'), 1)
        self.assertEqual(self.ev('entryOf(102).wave'), 1)
        self.assertEqual(self.ev("tostring(g.waveSquads[1].kind)..'/'..tostring(g.waveSquads[1].units)"), 'land/2')

    def test_the_second_squad_is_held_beside_the_first_on_its_own_cells(self):
        # The v177 draft counted the held units against the composition, so the
        # next squad had "no quota" and never reached its cells.
        self.runlua('squad({101,102},30); logs={}; squad({103,104},60)')
        self.assertEqual(self.ev('heldSquads()'), 2)
        self.assertIn('squad=2 kind=land leader=land mixed=false units=2 held_squads=2 take=2',
                      self.ev("last('event=experimental_hold ')") or '')
        cells = set()
        for unit in (101, 102, 103, 104):
            self.assertTrue(self.ev(f'entryOf({unit}).staged==true'), f'unit {unit} never reached a cell')
            cells.add(self.ev(f"entryOf({unit}).slot.x..'/'..entryOf({unit}).slot.z"))
        self.assertEqual(len(cells), 4, 'two squads share a cell')
        self.assertEqual(self.ev('entryOf(103).wave'), 2)
        self.assertEqual(self.ev("table.getn(lines('no_quota=2'))"), 0, 'the second squad was refused its cells')

    def test_the_metrics_count_the_held_squad_apart_from_the_forming_one(self):
        self.runlua('squad({101,102},30); c=build(root,103); now=60; rt:Tick()')
        metrics = self.ev('rt:Metrics(g)')
        self.assertEqual((metrics.waveSquads, metrics.waveHeld), (1, 2))
        self.assertEqual(metrics.tracked, 3)
        self.assertEqual(metrics.arrived, 0, 'a held unit of the wave counted as the forming squad')

    # --- 2: the wave ----------------------------------------------------------

    def test_the_wait_counts_the_held_squads_of_the_take(self):
        self.runlua('squad({101,102},30); now=35; rt:Tick()')
        line = self.ev("last('experimental_wave_wait')")
        self.assertIn('reason=squads_forming held=1/2 kind=land squads=none', line)
        wave = self.ev('rt:Snapshot(1).experimentalWave')
        self.assertEqual((wave.reason, wave.held, wave.take, wave.kind, wave.mixed, wave.squads),
                         ('squads_forming', 1, 2, 'land', False, 1))
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 0)

    def test_the_wave_leaves_with_all_its_squads_and_the_leader_at_once(self):
        self.runlua('squad({101,102},30); squad({103,104},60); now=65; rt:Tick()')
        line = self.ev("last('experimental_wave_issued')")
        self.assertIsNotNone(line, 'no wave left with two held squads')
        self.assertIn('leaders=1 squads=2 units=5 steps=2 formation=AttackFormation kind=land mixed=false', line)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('g.sent'), 2)
        self.assertEqual(self.ev('heldSquads()'), 0)
        # One formation order for the five of them, on the group's route.
        self.assertEqual(self.ev('''
          (function()
            for _,c in ipairs(calls) do
              if c[1]=='move' and table.getn(c[2])==5 and c[3][1]==100 and c[4]=='AttackFormation' then return true end
            end
            return false
          end)()
        '''), True, 'the wave did not move leader and squads together')
        self.assertEqual(self.ev('rt:Snapshot(1).experimentalWave.held'), 0)

    def test_the_next_two_squads_make_the_next_wave(self):
        self.runlua('''
          squad({101,102},30); squad({103,104},60); now=65; rt:Tick()
          -- The leader is back and idle (the mock keeps the wave's order in its queue).
          leader.q={}
          squad({105,106},90); squad({107,108},120); now=125; rt:Tick()
        ''')
        self.assertEqual(self.ev("table.getn(lines('experimental_wave_issued'))"), 2,
                         'the second wave was taken for the first one (signature)')
        self.assertEqual(self.ev('g.sent'), 4)
        self.assertEqual(self.ev('heldSquads()'), 0)

    def test_the_forming_squad_next_to_the_held_ones_stays_home(self):
        self.runlua('squad({101,102},30); squad({103,104},60); c=build(root,105); now=65; rt:Tick()')
        self.assertIsNotNone(self.ev("last('experimental_wave_issued')"))
        self.assertEqual(self.ev('table.getn(g.units)'), 1, 'the half-built squad was taken too')
        self.assertEqual(self.ev('g.units[1].object.id'), 105)

    def test_an_explicit_issue_takes_what_stands_there_but_still_needs_a_leader(self):
        self.runlua('squad({101,102},30); rt.experimentalWaveWant=true; now=35; rt:Tick()')
        line = self.ev("last('experimental_wave_issued')")
        self.assertIsNotNone(line, "the player's own hand did not send the held squad")
        self.assertIn('leaders=1 squads=1 units=3', line)
        self.runlua('qualifiedList={}; squad({103,104},60); rt.experimentalWaveWant=true; logs={}; now=65; rt:Tick()')
        self.assertEqual(self.ev("table.getn(lines('experimental_wave_issued'))"), 0,
                         'an explicit issue sent a squad without a leader')

    # --- 3: the type ------------------------------------------------------------

    def test_a_squad_of_another_type_goes_by_its_own_route(self):
        # An air leader while the player also has an air factory: the land squad
        # is not its squad, and it is not held.
        self.runlua('''
          qualifiedList={{id=777,idle=true,position={60,0,60},reason='idle',kind='air'}}
          function rt:WaveFactories() return {land=true,air=true} end
          squad({101,102},30)
        ''')
        self.assertEqual(self.ev("table.getn(lines('event=experimental_hold '))"), 0)
        self.assertIn('reason=kind kind=land', self.ev("last('experimental_hold_skipped')") or '')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertGreater(self.ev('table.getn(dispatchCalls())'), 0)
        self.assertEqual(self.ev('heldSquads()'), 0)

    def test_a_mixture_is_held_only_without_a_factory_of_the_leaders_type(self):
        self.runlua('''
          qualifiedList={{id=777,idle=true,position={60,0,60},reason='idle',kind='air'}}
          assert(rt:WaveFactories().land==true and rt:WaveFactories().air==nil)
          squad({101,102},30); now=35; rt:Tick()
        ''')
        self.assertIn('squad=1 kind=land leader=air mixed=true', self.ev("last('event=experimental_hold ')") or '')
        self.assertIn('held=1/2 kind=air', self.ev("last('experimental_wave_wait')"))
        wave = self.ev('rt:Snapshot(1).experimentalWave')
        self.assertEqual((wave.kind, wave.mixed), ('air', True))
        self.runlua('squad({103,104},60); now=65; rt:Tick()')
        self.assertIn('kind=air mixed=true', self.ev("last('experimental_wave_issued')") or '')

    def test_the_groups_kinds_are_read_from_their_templates(self):
        self.runlua("__blueprints.bomber={CategoriesHash={MOBILE=true,AIR=true}}")
        self.assertEqual(self.ev("rt:SquadKindOf({'bomber','bomber'})"), 'air')
        self.assertEqual(self.ev("rt:SquadKindOf({'bomber','tank'})"), 'land')
        self.assertEqual(self.ev('rt:GroupKind(g)'), 'land')
        self.assertEqual(self.ev("tostring(rt:WaveFactories().land)"), 'true')
        self.assertEqual(self.ev("tostring(rt:WaveFactories().air)"), 'nil')

    # --- 4: the release ---------------------------------------------------------

    def test_a_lost_leader_releases_the_held_squad_after_the_grace(self):
        self.runlua('squad({101,102},30); qualifiedList={}; for t=35,183 do now=t; rt:Tick() end')
        self.assertEqual(self.ev('heldSquads()'), 1, 'released before the grace ran out')
        self.assertEqual(self.ev('g.sent'), 0)
        self.runlua('for t=184,190 do now=t; rt:Tick() end')
        line = self.ev("last('experimental_hold_released')")
        self.assertIsNotNone(line, 'the orphaned squad was never released')
        self.assertIn('squad=1 reason=no_leader units=2 kind=land held_squads=0', line)
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertIn('units=2', self.ev("last('route_submitted')") or '')
        self.assertGreater(self.ev('table.getn(dispatchCalls())'), 0)

    def test_a_leader_back_in_time_keeps_the_squad(self):
        self.runlua('''
          squad({101,102},30); qualifiedList={}
          for t=35,120 do now=t; rt:Tick() end
          qualifiedList={{id=777,idle=true,position={60,0,60},reason='idle',kind='land'}}
          for t=121,300 do now=t; rt:Tick() end
        ''')
        self.assertEqual(self.ev("table.getn(lines('experimental_hold_released'))"), 0)
        self.assertEqual(self.ev('heldSquads()'), 1)
        self.assertEqual(self.ev('g.waveOrphanSince'), None)

    def test_switching_the_wave_off_releases_at_once(self):
        self.runlua('squad({101,102},30); zone.wave=false; now=35; rt:Tick()')
        line = self.ev("last('experimental_hold_released')")
        self.assertIsNotNone(line)
        self.assertIn('reason=wave_off units=2', line)
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('heldSquads()'), 0)
        # And with the wave off the next full squad is not held at all.
        self.runlua('squad({103,104},60)')
        self.assertEqual(self.ev('g.sent'), 2)
        self.assertEqual(self.ev("table.getn(lines('event=experimental_hold '))"), 1)

    def test_the_last_squad_of_a_finite_list_is_not_held(self):
        self.runlua('g.cycleList=false; squad({101,102},30)')
        self.assertIn('reason=last_squad kind=land', self.ev("last('experimental_hold_skipped')") or '')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('heldSquads()'), 0)

    # --- the panel's data ---------------------------------------------------------

    def test_the_group_list_counts_the_held_squads(self):
        self.runlua('squad({101,102},30)')
        self.assertEqual(self.ev('rt:Groups(1)[1].waveSquads'), 1)
        self.runlua('squad({103,104},60)')
        self.assertEqual(self.ev('rt:Groups(1)[1].waveSquads'), 2)

    def test_changing_the_take_or_the_switch_looks_again_at_once(self):
        self.runlua('squad({101,102},30); now=35; rt:Tick()')
        self.assertIsNotNone(self.ev('rt.experimentalWaveCheck'))
        self.runlua("rt:Action(1,'experimental_take',{},nil,{value=1})")
        self.assertIsNone(self.ev('rt.experimentalWaveCheck'))
        self.runlua('now=36; rt:Tick()')
        self.assertIn('squads=1 units=3', self.ev("last('experimental_wave_issued')") or '')


class PanelTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD177):
            self.harness = panel._ui_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    def click(self, key):
        self.runlua(f"assert(psgControl('{key}'),'{key}'); psgControl('{key}'):OnClick()")

    def shown(self, needle):
        return self.ev(f'''
          (function()
            for _,c in ipairs(controls) do
              if c.rows then
                for _,row in ipairs(c.rows) do
                  if string.find(row,"{needle}",1,true) then return true end
                end
              end
              if type(c.text)=='string' and string.find(c.text,"{needle}",1,true) then return true end
            end
            return false
          end)()
        ''')

    def test_the_forming_wait_names_the_held_count_and_the_forming_squad(self):
        self.runlua('''
          local s=v172Snapshot()
          s.experimentalWave={identified=1,max=3,leaders=1,squads=1,take=2,reason='squads_forming',
            held=1,kind='land',mixed=false,forming={{id=1,ready=4,total=10}}}
          Update({army=1,groups={},snapshot=s})
        ''')
        self.click('experimental')
        self.assertTrue(self.shown('ждут волны отрядов: 1 из 2'), 'the held count is missing')
        self.assertTrue(self.shown('собираются: #1 4/10'), 'the forming squad is missing')
        self.assertFalse(self.shown('Смешанная волна'))

    def test_a_mixed_wave_is_said_so(self):
        self.runlua('''
          local s=v172Snapshot()
          s.experimentalWave={identified=1,max=3,leaders=1,squads=2,take=2,reason='squads_forming',
            held=2,kind='air',mixed=true,forming={}}
          Update({army=1,groups={},snapshot=s})
        ''')
        self.click('experimental')
        self.assertTrue(self.shown('ждут волны отрядов: 2 из 2'))
        self.assertTrue(self.shown('собираются: нет'))
        self.assertTrue(self.shown('Смешанная волна: завода под тип «воздух» нет'))

    def test_the_group_row_counts_the_held_squads(self):
        self.runlua('''
          Update({army=1,groups={{id=1,rootEntityId=10,rootBlueprintId='uel0001',status='running',
            factories={},assistants=0,squads=1,waveSquads=2}},snapshot=v172Snapshot()})
        ''')
        self.click('groups')
        self.assertTrue(self.shown('Волна: ждут 2 отр.'))
        self.runlua('''
          Update({army=1,groups={{id=1,rootEntityId=10,rootBlueprintId='uel0001',status='running',
            factories={},assistants=0,squads=1,waveSquads=0}},snapshot=v172Snapshot()})
        ''')
        self.assertFalse(self.shown('Волна: ждут'))


if __name__ == '__main__':
    unittest.main()
