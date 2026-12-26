"""v137: a route placed by a player other than the command source is accepted.

test_v129_playtest_defects.py is pinned to the v131 copy, where three of these
scenarios still failed (`expectedFailure`). v135 reworked the native-route
sample, and on v136/v137 all three pass, so they are ordinary regressions here.

The sample is a mock of the engine's command ids: single-precision floats merge
neighbouring ids for any source above zero. It checks the mod's own decisions,
not the engine's numbering.
"""
import unittest
from pathlib import Path

import test_v129_playtest_defects as defects
import test_v129_surplus as v129

ROOT = Path(__file__).resolve().parents[1]
MOD137 = ROOT / 'experiments/rally-137/PlatoonSquadGenerator'


class RouteSourceTests(defects.Base):
    def setUp(self):
        v129.boot(self, MOD137)

    def sample(self, source, points=9):
        ids = defects.command_ids(source, 100, points + 1)
        self.runlua(defects.SAMPLE % (ids[0], ','.join(map(str, ids[1:]))))

    def test_control_first_source_is_accepted(self):
        self.sample(0)
        self.runlua('step(10); observe(); assert(g.nativeObservation and table.getn(g.nativeObservation.route)==9)')

    def test_second_source_is_accepted(self):
        self.sample(1)
        self.runlua('step(10); observe(); assert(g.nativeObservation and table.getn(g.nativeObservation.route)==9)')

    def test_a_dropped_sample_says_why(self):
        self.sample(1)
        self.runlua('''
          step(10); observe()
          assert(logHas('event=observe_received') and logHas('accepted=true'))
          assert(logHas('event=native_route_accepted') or logHas('event=native_route_rejected'))
        ''')

    def test_full_squad_leaves_for_the_second_source(self):
        self.sample(1)
        self.runlua(defects.FULL_SQUAD_RALLY_MOVED)
        self.runlua('gather(1200)')  # 12000 ticks, as in the log
        self.assertEqual(self.ev('g.sent'), 1)


if __name__ == '__main__':
    unittest.main()
