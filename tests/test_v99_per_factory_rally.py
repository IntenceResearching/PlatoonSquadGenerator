"""v99: arrival is judged against the rally of the factory that built a unit.

Evidence game_28281570: factory 28 rally=(248.98,82.26), factory 85 rally=
(275.50,81.50), about 27 units apart. Units from factory 85 gathered at their
own rally but were measured against the group's single rally with a limit of
20, so the log showed count=7/20 while 20 units were tracked and 25 were held.

This mock test reproduces that geometry. It is a mock result only: the engine's
own rally readings and arrival positions are still unverified in a player log.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'experiments/rally-99/PlatoonSquadGenerator/lua/runtime.lua'


class PerFactoryRally(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')
        production.ManagerProductionTests.prepare(self)
        self.runlua('''
          root.rally={50,0,50}; g.rally={50,0,50}
          g.template={{blueprint='tank',count=20}}; g.required={tank=20}
          -- Second factory: its own native rally, about 27 units east of the first.
          f2=make(11,true); f2.rally={77,0,50}; f2.pos={80,0,50}
          g.units={}
          function member(producer,x,z,staged)
            local u=make(#g.units+100,false)
            u.pos={x,0,z}
            table.insert(g.units,{object=u,blueprint='tank',producer=producer,
              phase='held',staged=staged,tick=0,heldTick=0})
            return u
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_7_of_20_scenario_keeps_both_factories_at_their_own_rally(self):
        # 7 units from the first factory and 13 from the second, all staged at
        # their own producer's rally. The displacement check runs in the group
        # tick; before v99 it measured the 13 against the first rally and
        # released them, leaving 7 tracked.
        self.runlua('''
          for i=1,7 do member(root,50+i*0.3,50,true) end
          for i=1,13 do member(f2,77+i*0.3,50,true) end
          rt:TickGroup(g)
        ''')
        text = self.ev("table.concat(logs,'\\n')")
        self.assertNotIn('displaced_release', text)
        self.assertIn('ready=tank:20/20', text)

    def test_unit_far_from_its_own_rally_is_still_released(self):
        self.runlua('''
          for i=1,13 do member(f2,77,50,true) end
          far=member(f2,140,50,true); g.units[table.getn(g.units)].stageRetries=99
          rt:TickGroup(g)
        ''')
        self.assertEqual(self.ev('table.getn(g.units)'), 13)
        self.assertIn('displaced_release', self.ev("table.concat(logs,'\\n')"))
        self.assertIn('member_dropped reason=cycle_released count=1', self.ev("table.concat(logs,'\\n')"))

    def test_unreadable_producer_rally_falls_back_to_group_rally(self):
        self.runlua('''
          f2.GetRallyPoint=function() return nil end
          member(f2,52,50,true)
          rt:TickGroup(g)
        ''')
        self.assertEqual(self.ev('table.getn(g.units)'), 1)

    def test_rally_change_logs_member_dropped_with_count(self):
        self.runlua('''
          for i=1,3 do member(root,50,50,true) end
          logs={}
          action('rally',{}, {90,0,90})
        ''')
        text = self.ev("table.concat(logs,'\\n')")
        self.assertIn('event=member_dropped reason=rally_changed count=3', text)

    def test_rally_search_status_change_is_logged_once(self):
        self.runlua('''
          logs={}; g.rallyScan={x=50,z=50,radius=5,status='waiting'}
          rt:LogRallySearch(g); rt:LogRallySearch(g)
          g.rallyScan.status='searching'; rt:LogRallySearch(g)
        ''')
        text = self.ev("table.concat(logs,'\\n')")
        self.assertEqual(text.count('event=rally_search status=waiting'), 1)
        self.assertEqual(text.count('event=rally_search status=searching'), 1)


if __name__ == '__main__':
    unittest.main()
