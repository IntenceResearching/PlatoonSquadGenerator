"""v100: the displacement-retry branch must run without an undefined global.

game_28281786 (v99): group=1 fault=... runtime.lua(2415): access to nonexistent
global variable "tick" at tick 1247. The branch used `tick`, which is local to a
different block. The same line exists in v98. Plain Lua 5.1 in the mock returns
nil for an undefined global, so the earlier suite never failed; the game's
environment raises an error. This test makes reads of undefined globals fail,
as the game does, and drives the branch that was not covered before.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'experiments/rally-100/PlatoonSquadGenerator/lua/runtime.lua'


class DisplacementRetry(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')
        production.ManagerProductionTests.prepare(self)
        self.runlua('''
          root.rally={50,0,50}; g.rally={50,0,50}
          g.template={{blueprint='tank',count=2}}; g.required={tank=2}
          g.units={}
          function member(producer,x,z)
            local u=make(#g.units+100,false)
            u.pos={x,0,z}
            table.insert(g.units,{object=u,blueprint='tank',producer=producer,
              phase='held',staged=true,tick=0,heldTick=0,lastTarget={50,0,50}})
            return u
          end
        ''')
        # Reads of undefined globals now raise, as in the game's environment.
        self.runlua('''
          setmetatable(_G, {__index=function(_,k) error('access to nonexistent global variable "'..tostring(k)..'"') end})
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_far_member_with_our_move_is_retried_without_error(self):
        self.runlua('''
          far=member(root,140,50)
          far.q={{commandType=2,x=50,y=0,z=50}}
          rt:TickGroup(g)
        ''')
        text = self.ev("table.concat(logs,'\\n')")
        self.assertIn('displaced_retry', text)
        self.assertNotIn('nonexistent global', text)
        self.assertEqual(self.ev('g.units[1].phase'), 'held')


if __name__ == '__main__':
    unittest.main()
