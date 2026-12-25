"""v130: a member that could not reach its cell counts at the rally once the squad is built.

A mock. It checks the mod's own decisions against the owner's rules of 2026-12-23; it does not
reproduce the engine (pathing, collisions) and does not prove the game behaviour.
"""
from pathlib import Path
import unittest

import test_playtest_runtime as fixture
from test_v129_surplus import MOD129, boot as boot129

ROOT = Path(__file__).resolve().parents[1]
MOD130 = ROOT / 'experiments/rally-130/PlatoonSquadGenerator'


def boot(case, mod=MOD130):
    boot129(case, mod)


# The rally is (50,50). Nine of ten arrive normally; the tenth stays under our Move where
# the engine could not finish it: its cell is taken. `hold` keeps that Move in its queue.
HOLD = '''
  function hold(u)
    local e=tracked(u)
    if e and e.stage then
      u.q={{commandType=2,x=e.stage.target[1],y=0,z=e.stage.target[3]}}; u.moveTo=nil
    end
  end
  function runHolding(u,n)
    for i=1,n do step(10); hold(u); arriveOrders() end
  end
'''
STUCK = HOLD + '''
  step(10); for i=1,9 do build(60,40,patrol()) end
'''


class RingAcceptanceTests(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        boot(self)

    def test_member_inside_the_ring_is_counted_once_the_squad_is_built(self):
        self.runlua(STUCK)
        self.runlua('''
          local last=build(60,40,patrol())        -- the squad is fully built
          last.pos={50,0,75}                       -- 25 from the rally, outside the square
          runHolding(last,12)                      -- 120 ticks: the ring is still at 17
          assert(g.sent==0 and tracked(last) and not tracked(last).staged,'counted too early')
          assert(logHas('event=rally_search status=searching'),'search not running')
          runHolding(last,16)                      -- 280 ticks: the ring has passed 25
          assert(g.sent==1,'sent='..g.sent)
          assert(logHas('ring=true') and not logHas('ring_unfound_release'))
          assert(not logHas('approach_timeout'),'the ring must act before the old timeout')
        ''')

    def test_v129_does_not_count_it(self):
        boot(self, MOD129)
        self.runlua(STUCK)
        self.runlua('''
          local last=build(60,40,patrol())
          last.pos={50,0,75}
          runHolding(last,28)
          assert(g.sent==0 and not logHas('ring=true'),'v129 has no ring rule')
        ''')

    def test_member_beyond_the_cap_is_released_and_ordered_again(self):
        self.runlua(STUCK)
        self.runlua('''
          local last=build(60,40,patrol())
          last.pos={50,0,115}                      -- 65 from the rally: beyond the cap of 60
          for i=1,70 do
            step(10); hold(last); arriveOrders()
            if not tracked(last) then break end
          end
          assert(not tracked(last) and logHas('event=ring_unfound_release'),'still tracked')
          assert(logHas('rebuild_stopped=false'))
          for i=1,60 do                            -- v129 settles the block, the factory rebuilds
            step(10); arriveOrders()
            if native>0 then build(60,40,patrol()) end
            if g.sent>0 then break end
          end
          assert(g.sent==1,'sent='..g.sent..' blocked='..tostring(g.production.blocked))
        ''')

    def test_the_ring_waits_while_something_is_still_being_built(self):
        # Nine are built and stand at the rally; the tenth has not left the factory yet.
        self.runlua(HOLD)
        self.runlua('''
          step(10); for i=1,9 do build(60,40,patrol()) end
          run(30)
          assert(g.sent==0 and not logHas('event=rally_search status=searching'),'the search ran too early')
          local last=build(60,40,patrol()); last.pos={50,0,70}
          runHolding(last,20)
          assert(g.sent==1 and logHas('ring=true'),'sent='..g.sent)
        ''')
