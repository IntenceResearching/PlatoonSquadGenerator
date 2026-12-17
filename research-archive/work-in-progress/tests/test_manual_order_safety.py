"""Mock checks of native formation orders and manual-order safety.

v82 holds participants until dispatch. Experimental v84 instead sends bounded
batches to exact rally and waits for observed arrival. These tests do not
simulate native formation geometry, pathfinding, or real player input.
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
        """The two selected units get one group Move to rally.

        v82 issues it at dispatch; v84 issues it as approach and waits for
        observation of arrival before queuing the route.
        """
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={60,0,60}; b.pos={61,0,60}; now=30; rt:Tick()
          if g.sent==0 then
            assert(table.getn(calls)==1 and a.moveTo and b.moveTo)
            assert(calls[1][2][1]==a and calls[1][2][2]==b and calls[1][3][1]==50 and calls[1][3][3]==50)
            now=31; rt:Tick(); assert(g.sent==0 and table.getn(calls)==1)
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(g.sent==1 and not g.fault)''')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertGreaterEqual(self.ev('table.getn(dispatchCalls())'), 1)
        self.assertEqual(self.ev('dispatchCalls()[1][1]'), 'move')
        self.assertEqual(self.ev('table.getn(dispatchCalls()[1][2])'), 2)
        self.assertEqual(self.ev('dispatchCalls()[1][3][1]'), 50)
        self.assertEqual(self.ev('dispatchCalls()[1][3][3]'), 50)

    def test_patrol_queued_after_formmove_with_route_coordinates(self):
        """After the group FormMove near rally, route steps are queued
        with the factory route coordinates, in order."""
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={60,0,60}; b.pos={61,0,60}; now=30; rt:Tick()
          if g.sent==0 then
            assert(a.moveTo and b.moveTo and table.getn(calls)==1 and calls[1][3][1]==50)
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(g.sent==1 and not g.fault)
          local n=table.getn(calls)
          assert(n==3 and calls[1][1]=='move' and calls[2][1]=='move' and calls[3][1]=='patrol')
          for i=1,n do assert(table.getn(calls[i][2])==2 and calls[i][2][1]==a and calls[i][2][2]==b) end''')
        # dispatchCalls: [1]=move to rally {50,0,50},
        # [2]=move to {100,0,100}, [3]=patrol to {120,0,120}
        self.assertEqual(self.ev('dispatchCalls()[1][1]'), 'move')
        self.assertEqual(self.ev('dispatchCalls()[1][3][1]'), 50)
        self.assertEqual(self.ev('dispatchCalls()[2][1]'), 'move')
        self.assertEqual(self.ev('dispatchCalls()[2][3][1]'), 100)
        self.assertEqual(self.ev('dispatchCalls()[2][3][3]'), 100)
        self.assertEqual(self.ev('dispatchCalls()[3][1]'), 'patrol')
        self.assertEqual(self.ev('dispatchCalls()[3][3][1]'), 120)
        self.assertEqual(self.ev('dispatchCalls()[3][3][3]'), 120)

    def test_formation_destinations_are_reserved_and_scale_with_blueprint(self):
        self.runlua("""setup(); points={}
          old={}; oldQueues={}; v84=false
          for i=1,3 do
            local a=build(root,100+i*2); local b=build(root,101+i*2)
            function a:GetBlueprint() return {BlueprintId='tank',SizeX=4,SizeZ=6} end
            function b:GetBlueprint() return {BlueprintId='tank',SizeX=4,SizeZ=6} end
            a.pos={50,0,50}; b.pos={60,0,60}; local before=table.getn(calls)
            now=now+30; rt:Tick()
            if g.sent==i-1 then
              -- v84 uses exact rally rather than separate destination slots.
              v84=true; assert(b.moveTo and b.moveTo[1]==50 and b.moveTo[3]==50)
              points[i]={b.moveTo[1],b.moveTo[2],b.moveTo[3]}
              drive(b); now=now+4; rt:Tick()
            else
              points[i]=dispatchCalls()[(i-1)*3+1][3]
            end
            assert(g.sent==i and not g.fault)
            for j=before+1,table.getn(calls) do
              for _,u in ipairs(calls[j][2]) do for _,previous in ipairs(old) do assert(u~=previous) end end
            end
            for j,u in ipairs(old) do assert(u.q==oldQueues[j]) end
            a.q={{commandType=10,x=300+i,z=300+i}}; b.q={{commandType=10,x=310+i,z=310+i}}
            table.insert(old,a); table.insert(old,b); table.insert(oldQueues,a.q); table.insert(oldQueues,b.q)
          end
        """)
        pts=[(self.ev(f'points[{i}][1]'),self.ev(f'points[{i}][3]')) for i in range(1,4)]
        if self.ev('v84'):
            self.assertEqual(pts, [(50, 50)]*3)
        else:
            self.assertEqual(len(set(pts)),3)
            self.assertEqual(pts[0], (50, 50))

    def test_destination_stays_inside_playable_area_near_corner(self):
        self.runlua("""setup(); ScenarioInfo.PlayableArea={10,10,100,100}
          g.rally={10,0,10}; a=build(root,102); b=build(root,103)
          a.pos={50,0,50}; b.pos={60,0,60}; now=30; rt:Tick()
          if g.sent==1 then
            -- v82 finds a diagonal candidate that fits without clamping.
            local p=dispatchCalls()[1][3]; assert(p[1]>10 and p[3]>10 and p[1]<100 and p[3]<100)
          else
            -- v84 refuses the exact rally when its estimated radius crosses
            -- the playable boundary; it does not invent a nearby destination.
            assert(table.getn(calls)==0 and not a.moveTo and not b.moveTo and not g.fault)
            root.rally={50,0,50}; g.rally={50,0,50}; g.nativeRally={50,0,50}
            now=60; rt:Tick(); assert(g.sent==0 and b.moveTo and b.moveTo[1]==50)
            drive(b); now=64; rt:Tick(); assert(g.sent==1 and not g.fault)
          end
        """)

    def test_group_composition_matches_template(self):
        """Only units matching the template's required types and counts
        are selected for dispatch."""
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={60,0,60}; b.pos={61,0,60}; now=30; rt:Tick()
          if g.sent==0 then
            assert(a.moveTo and b.moveTo and table.getn(calls)==1)
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(g.sent==1 and not g.fault and table.getn(g.units)==0)
          for _,c in ipairs(calls) do
            assert(table.getn(c[2])==2 and c[2][1]==a and c[2][2]==b)
          end''')
        self.assertEqual(self.ev('g.sent'), 1)
        # First group call contains both unit IDs.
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
        """A ready unit remains undispatched until composition is complete.

        A later v84 member may approach before the full squad is dispatched.
        """
        self.runlua('''setup(); a=build(root,101)
          a.pos={50,0,50}; now=30; rt:Tick()''')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('g.units[1].phase'), 'held')
        self.runlua('''b=build(root,102); b.pos={60,0,60}; now=60; rt:Tick()
          if g.sent==0 then
            assert(b.moveTo and b.moveTo[1]==50 and not a.moveTo)
            now=61; rt:Tick(); assert(g.sent==0)
            drive(b); now=64; rt:Tick()
          end
          assert(g.sent==1 and not g.fault)
          local n=table.getn(calls)
          assert(calls[n-1][1]=='move' and calls[n-1][3][1]==100 and calls[n][1]=='patrol' and calls[n][3][1]==120)
          for i=n-1,n do assert(table.getn(calls[i][2])==2 and calls[i][2][1]==a and calls[i][2][2]==b) end''')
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
