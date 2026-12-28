"""v173 ring-arrival versus displacement-guard regressions.

These are mock/Lupa checks of the mod's decisions, not native FAF evidence.  The
generic land blueprint makes ordinary grid cells available in the mock; it does
not identify the unit in replay 28335609 or reproduce engine pathing/collisions.
"""

from pathlib import Path
import unittest

import test_playtest_runtime as fixture
import test_v129_surplus as surplus
import test_v130_ring as ring
import v127_fixture as v127


ROOT = Path(__file__).resolve().parents[1]
MOD173 = ROOT / 'experiments/rally-173/PlatoonSquadGenerator'
LAND_FACTORY = surplus.FACTORY.replace('frigate', 'tank')

# Keep one tracked member out of the ready set.  Otherwise the first ring
# arrival dispatches the whole mock squad and hides the following guard pass.
RING_SETUP = r'''
  function prepareRing()
    step(10); for i=1,9 do build(60,40,patrol()) end
    last=build(60,40,patrol()); last.pos={50,0,75}
    blocker=g.units[1]
    blocker.staged=false; blocker.phase='exit'; blocker.departed=false
    blocker.commanded=false; blocker.tick=now; blocker.object.pos={20,0,20}
    blocker.object.q=patrol(); blocker.baseline=patrol()
  end
'''


def boot(case, mod=MOD173):
    old, v127.MOD127 = v127.MOD127, mod
    try:
        v127.boot(case)
    finally:
        v127.MOD127 = old
    case.runlua(LAND_FACTORY)
    case.runlua(ring.HOLD)
    case.runlua(RING_SETUP)


class V173RingHoldTests(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        boot(self)

    def arrive_at_ring(self):
        self.runlua('prepareRing(); runHolding(last,28)')

    def test_ring_arrival_is_not_retried_or_dropped_while_squad_is_incomplete(self):
        self.arrive_at_ring()
        self.assertTrue(self.ev('''
          tracked(last) and tracked(last).staged==true
          and tracked(last).ringArrival~=nil
        '''), 'the ring-arrived member did not remain staged')
        self.assertEqual(self.ev("logCount('displaced_')"), 0)
        self.assertEqual(self.ev("logCount('member_dropped reason=keep_pass')"), 0)
        self.assertEqual(self.ev('g.sent'), 0, 'the deliberately incomplete squad dispatched')

    def test_severe_displacement_after_ring_arrival_is_still_retried(self):
        self.arrive_at_ring()
        self.runlua('last.pos={50,0,120}; step(10); arriveOrders()')
        self.assertTrue(self.ev("logHas('displaced_retry')"),
                        'the rally-area exception disabled the displacement guard')
        self.assertTrue(self.ev('tracked(last) ~= nil'),
                        'the first severe displacement must retry, not silently drop')

    def test_rally_move_clears_the_ring_arrival_area(self):
        self.arrive_at_ring()
        self.runlua("action('rally',{}, {150,0,150}); step(10); arriveOrders()")
        self.assertTrue(self.ev('tracked(last) and tracked(last).ringArrival==nil'),
                        'a stale ring area survived the rally move')


if __name__ == '__main__':
    unittest.main()
