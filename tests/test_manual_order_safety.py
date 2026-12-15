"""Native formation dispatch: one group IssueFormMove + Patrol.

The mod no longer assigns individual slot positions or issues per-unit
IssueFormMove during assembly. Instead, each unit is HELD (cleared) after
it departs the factory pad. When the squad is complete, ONE group
IssueFormMove sends the whole squad to a point near rally in formation,
followed by the factory route as group Patrol. The engine handles
formation layout, pathfinding, straggler waiting and patrol.

Guarantees checked here:
- no per-unit IssueFormMove during assembly (only IssueClearCommands to hold);
- one group IssueFormMove at dispatch, near the rally point;
- Patrol queued with factory route coordinates, in order;
- collection and holding preserved (exit detection, foreign queue release);
- a real player order releases the unit without clearing its queue.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

MOD = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator'


class NativeFormationDispatchTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_no_per_unit_issueformmove_during_assembly(self):
        """During assembly the mod only clears commands to hold units.
        No individual IssueFormMove is issued -- the engine handles
        formation at dispatch time. Uses a single unit (incomplete squad)
        so dispatch does not fire in the same tick."""
        self.runlua('''setup(); a=build(root,101)
          a.pos={50,0,50}; now=30; rt:Tick()''')
        # No IssueFormMove/IssueFormPatrol during assembly.
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        # Unit is held (cleared queue, no individual move).
        self.assertEqual(self.ev('g.units[1].phase'), 'held')
        # No slotPos assigned -- the mod does not position units individually.
        self.assertIsNone(self.ev('g.units[1].slotPos'))

    def test_dispatch_uses_one_group_issueformmove_to_rally(self):
        """When the squad is complete, ONE group IssueFormMove is issued
        near the rally point, with ALL squad units in a single call."""
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={60,0,60}; now=30; rt:Tick()
          arrive(a); arrive(b); rt:Tick()''')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertGreaterEqual(self.ev('table.getn(dispatchCalls())'), 1)
        self.assertEqual(self.ev('dispatchCalls()[1][1]'), 'move')
        self.assertEqual(self.ev('table.getn(dispatchCalls()[1][2])'), 2)
        self.assertGreater(self.ev('dispatchCalls()[1][3][1]'), 50)
        self.assertEqual(self.ev('dispatchCalls()[1][3][3]'), 50)

    def test_patrol_queued_after_formmove_with_route_coordinates(self):
        """After the group FormMove near rally, route steps are queued
        with the factory route coordinates, in order."""
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={60,0,60}; now=30; rt:Tick()
          arrive(a); arrive(b); rt:Tick()''')
        # dispatchCalls: [1]=move to rally {50,0,50},
        # [2]=move to {100,0,100}, [3]=patrol to {120,0,120}
        self.assertEqual(self.ev('dispatchCalls()[1][1]'), 'move')
        self.assertGreater(self.ev('dispatchCalls()[1][3][1]'), 50)
        self.assertEqual(self.ev('dispatchCalls()[2][1]'), 'move')
        self.assertEqual(self.ev('dispatchCalls()[2][3][1]'), 100)
        self.assertEqual(self.ev('dispatchCalls()[2][3][3]'), 100)
        self.assertEqual(self.ev('dispatchCalls()[3][1]'), 'patrol')
        self.assertEqual(self.ev('dispatchCalls()[3][3][1]'), 120)
        self.assertEqual(self.ev('dispatchCalls()[3][3][3]'), 120)

    def test_formation_destinations_rotate_and_scale_with_blueprint(self):
        self.runlua("""setup(); points={}
          for i=1,5 do
            local a=build(root,100+i*2); local b=build(root,101+i*2)
            function a:GetBlueprint() return {BlueprintId='tank',SizeX=4,SizeZ=6} end
            function b:GetBlueprint() return {BlueprintId='tank',SizeX=4,SizeZ=6} end
            a.pos={50,0,50}; b.pos={60,0,60}; now=now+30; rt:Tick()
            points[i]=dispatchCalls()[(i-1)*3+1][3]
          end
        """)
        pts=[(self.ev(f'points[{i}][1]'),self.ev(f'points[{i}][3]')) for i in range(1,6)]
        self.assertEqual(len(set(pts[:4])), 4)
        self.assertEqual(pts[0], pts[4])
        self.assertGreater(((pts[0][0]-50)**2+(pts[0][1]-50)**2)**0.5, 6)
        for a,b in zip(pts[:3],pts[1:4]):
            self.assertGreater(((a[0]-b[0])**2+(a[1]-b[1])**2)**0.5, 14)

    def test_destinations_stay_in_playable_area_near_corner(self):
        self.runlua("""setup(); ScenarioInfo.PlayableArea={10,10,100,100}
          g.rally={10,0,10}; points={}
          for i=1,4 do
            local a=build(root,100+i*2); local b=build(root,101+i*2)
            a.pos={50,0,50}; b.pos={60,0,60}; now=now+30; rt:Tick()
            points[i]=dispatchCalls()[(i-1)*3+1][3]
          end
        """)
        pts=[(self.ev(f'points[{i}][1]'),self.ev(f'points[{i}][3]')) for i in range(1,5)]
        self.assertEqual(len(set(pts)),4)
        self.assertTrue(all(10<=x<=100 and 10<=z<=100 for x,z in pts))

    def test_group_composition_matches_template(self):
        """Only units matching the template's required types and counts
        are selected for dispatch."""
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={60,0,60}; now=30; rt:Tick()
          arrive(a); arrive(b); rt:Tick()''')
        self.assertEqual(self.ev('g.sent'), 1)
        # First dispatch call is the group move; both unit IDs present.
        self.assertEqual(self.ev('dispatchCalls()[1][2][1].id'), 101)
        self.assertEqual(self.ev('dispatchCalls()[1][2][2].id'), 102)

    def test_factory_route_not_modified_by_dispatch(self):
        """The factory route (g.route) is not changed by dispatch."""
        self.runlua('''setup()
          routeLenBefore=table.getn(g.route)
          r1before=g.route[1].position[1]
          r1actionBefore=g.route[1].action
          a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={60,0,60}; now=30; rt:Tick()
          arrive(a); arrive(b); rt:Tick()''')
        self.assertEqual(self.ev('table.getn(g.route)'), self.ev('routeLenBefore'))
        self.assertEqual(self.ev('g.route[1].position[1]'), self.ev('r1before'))
        self.assertEqual(self.ev('g.route[1].action'), self.ev('r1actionBefore'))

    def test_units_held_until_squad_complete(self):
        """A single unit is held (not dispatched) until the squad is complete."""
        self.runlua('''setup(); a=build(root,101)
          a.pos={50,0,50}; now=30; rt:Tick()''')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('g.units[1].phase'), 'held')
        self.runlua('''b=build(root,102); b.pos={60,0,60}; now=60; rt:Tick()
          arrive(a); arrive(b); rt:Tick()''')
        self.assertEqual(self.ev('g.sent'), 1)

    def test_external_order_before_first_tick_releases_unit(self):
        """A player order before the first tick releases the unit with its
        order intact, while the other unit is still assembled normally."""
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={50,0,50}; a.q={{commandType=10}}; now=30; rt:Tick()''')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('a.q[1].commandType'), 10)
        self.assertEqual(self.ev('table.getn(g.units)'), 1)

    def test_stock_departure_not_touched(self):
        """During 'exit' phase the unit's queue is not cleared -- the
        engine's own move-off is left intact."""
        self.runlua('''setup(); a=build(root,101)
          a.pos={30,0,20}; now=5; rt:Tick()''')
        self.assertEqual(self.ev('g.units[1].phase'), 'exit')
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

    def test_player_order_after_takeover_releases_unit(self):
        """After takeover (clear/hold), a player-issued order releases
        the unit from the squad. Uses one unit (incomplete squad) so
        dispatch does not fire immediately."""
        self.runlua('''setup(); a=build(root,101)
          a.pos={50,0,50}; now=30; rt:Tick()''')
        self.assertEqual(self.ev('g.units[1].phase'), 'held')
        self.runlua('''a.q={{commandType=2,x=200,y=0,z=200}}; now=60; rt:Tick()''')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)


if __name__ == '__main__':
    unittest.main()
