"""Conservative handling of visibly changed unit patrols in the v84 mock."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84ManualPatrolTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]; setup()')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_changed_patrol_before_takeover_is_released_without_clear_or_move(self):
        self.runlua('''
          a=build(root,101); a.attached=true
          a.q={{commandType=2,x=50,z=50},{commandType=16,x=100,z=100}}
          now=1; rt:Tick(); assert(g.units[1].baseline and not g.units[1].commanded)
          a.q={{commandType=16,x=333,z=444}}; a.attached=false; now=30; rt:Tick()
          assert(g.released==1 and table.getn(g.units)==0)
          assert(a.q[1].commandType==16 and a.q[1].x==333 and a.q[1].z==444)
          assert(table.getn(cleared)==0 and table.getn(calls)==0)
          for t=31,100 do now=t; rt:Tick() end
          assert(a.q[1].x==333 and table.getn(cleared)==0 and table.getn(calls)==0)
        ''')

    def test_changed_identified_command_at_same_point_is_not_overwritten(self):
        self.runlua('''
          a=build(root,101); a.attached=true
          a.q={{commandType=2,x=50,z=50,ID=1},{commandType=16,x=100,z=100,ID=2}}
          now=1; rt:Tick(); assert(g.units[1].baseline)
          a.q={{commandType=16,x=100,z=100,ID=3}}; a.attached=false; now=30; rt:Tick()
          assert(g.released==1 and table.getn(g.units)==0 and a.q[1].ID==3)
          assert(table.getn(cleared)==0 and table.getn(calls)==0)
        ''')

    def test_unchanged_rotated_inherited_patrol_is_not_released(self):
        self.runlua('''
          a=build(root,101); a.attached=true
          a.q={{commandType=2,x=50,z=50},{commandType=16,x=100,z=100},{commandType=16,x=120,z=120}}
          now=1; rt:Tick(); assert(g.units[1].baseline)
          a.q={{commandType=16,x=120,z=120},{commandType=16,x=100,z=100}}
          a.attached=false; now=30; rt:Tick()
          assert(g.released==0 and table.getn(g.units)==1 and a.moveTo)
          drive(a); now=34; rt:Tick(); assert(g.units[1].staged and g.sent==0)
        ''')


if __name__ == '__main__':
    unittest.main()
