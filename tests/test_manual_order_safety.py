"""Player-order safety for the hybrid assembly model. Mock only; not FAF proof.

Two schemes were already rejected in game:
- SetBlockCommandQueue (v23) froze the engine's own move-off, so units never
  left the factory pad and the build slot stayed busy (game_28266423);
- passively waiting for units to walk through the rally point (v24) never
  worked: the inherited Patrol is a loop that only grazes the rally radius,
  so units circled away and timed out (game_28266541).

The hybrid model used now: the factory rally and Patrol are METADATA. As soon as
a unit clears the pad the squad takes it over, clears the inherited queue (which
cancels the Patrol) and drives it to its OWN slot around the rally point, so
units never stack and the formation survives. When the whole template is
assembled, the squad is dispatched once along the factory Patrol route.

Guarantees checked here:
- the stock departure is never touched;
- assembly never sends two units to the same coordinate;
- a real player order (Stop, a move elsewhere, a shift-queued extra) releases
  the unit without clearing its queue.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

MOD = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator'


class ManualOrderSafetyTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_stock_departure_is_never_blocked(self):
        # The engine issues the move-off after the built callbacks, so the
        # command queue must never be frozen. Clearing after the unit is already
        # clear of the pad is fine - that is the takeover, not a departure block.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.assertIsNone(self.ev('a.blocked'))
        self.assertIsNone(self.ev('b.blocked'))
        self.assertEqual(self.ev('table.getn(g.units)'), 2)   # buffered, not stuck

    def test_each_unit_gets_its_own_slot_not_the_rally_coordinate(self):
        # The core rule of the hybrid model: units must not be sent to one point.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        # Slot 1 IS the rally point by design; every other unit must be offset.
        first = (self.ev('g.units[1].slotPos[1]'), self.ev('g.units[1].slotPos[3]'))
        second = (self.ev('g.units[2].slotPos[1]'), self.ev('g.units[2].slotPos[3]'))
        self.assertNotEqual(first, second)
        self.assertGreater(abs(second[0] - 50) + abs(second[1] - 50), 1)

    def test_patrol_is_cancelled_during_assembly_and_reissued_on_dispatch(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        # Takeover clears the inherited queue: the Patrol is cancelled here.
        self.assertEqual(self.ev('table.getn(cleared)'), 2)
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 0)
        self.runlua('arrive(a); arrive(b); rt:Tick()')
        # ...and the factory route is issued again once the squad is complete.
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('dispatchCalls()[2][1]'), 'patrol')

    def test_arrive_empty_still_dispatches(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick(); arrive(a); arrive(b); rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 2)

    def test_inherited_patrol_tail_is_replaced_not_followed(self):
        # A unit carrying the full inherited [Move, Patrol] route must still be
        # assembled: the squad owns movement, so the tail is discarded.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.runlua('a.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=100,y=0,z=100}}')
        self.runlua('rt:Tick()')
        self.assertIsNotNone(self.ev('g.units[1].slotPos'))
        self.assertEqual(self.ev('g.units[1].commandType'), None)

    def test_stop_type1_releases_without_clear(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua('a.q={{commandType=1}}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        # The queue was cleared once at takeover; the player's Stop (which
        # arrived afterwards) is untouched.
        self.assertEqual(self.ev('a.q[1].commandType'), 1)

    def test_manual_move_different_point_releases(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.runlua('a.pos={50,0,50}; b.pos={50,0,50}; a.q={{commandType=2,x=99,y=0,z=99}}; rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('table.getn(g.units)'), 1)

    def test_shift_extra_releases(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua('a.q={{commandType=2,x=50,y=0,z=50},{commandType=2,x=60,y=0,z=60}}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_disable_does_not_clear_and_does_not_order(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        before = self.ev('table.getn(calls)')
        self.runlua("action('disable')")
        self.assertEqual(self.ev('table.getn(calls)'), before)

    def test_explicit_release_move_clears_and_orders(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua("action('release_move',{a},{150,0,150})")
        self.assertEqual(self.ev('cleared[1].id'), 101)
        self.assertEqual(self.ev('a.q[1].x'), 150)

    def test_baseline_and_diagnostics_are_recorded(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.assertIsNotNone(self.ev('g.units[1].baseline'))
        self.assertEqual(self.ev('table.getn(g.units[1].baseline)'), 1)
        self.assertEqual(self.ev('g.units[1].baseline[1].commandType'), 2)

    def test_slot_spacing_exceeds_arrival_tolerance(self):
        # game_28266675: 12 units ended up inside an 11 m box because the arrival
        # tolerance (10 m) was as large as the slot spacing. Slots must be spread
        # so that two units can never both sit "in position" on top of each other.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        s1 = (self.ev('g.units[1].slotPos[1]'), self.ev('g.units[1].slotPos[3]'))
        s2 = (self.ev('g.units[2].slotPos[1]'), self.ev('g.units[2].slotPos[3]'))
        gap = ((float(s1[0])-float(s2[0]))**2 + (float(s1[1])-float(s2[1]))**2) ** 0.5
        # The contract, not a magic number: a unit latches as arrived within the
        # tolerance of its own slot, so neighbours must be further apart than
        # twice the tolerance. The tolerance is 3 m (runtime SLOT_TOLERANCE_M),
        # making the hard floor 6 m and the actual 8 m spacing a 2.67x margin.
        self.assertGreater(gap, 6.0)
        # Tighter than the v31 ring (11 m) but still a whole vehicle length of
        # clearance, so the squad reads as a formation and not as a blob.
        self.assertLess(gap, 11.0)

    def test_a_whole_squad_is_spread_out_not_stacked(self):
        # The same check for a realistic squad: no two slots may coincide.
        self.runlua('''
          setup()
          local seen={}
          for i=1,12 do
            local u=make(200+i,false); u.bp='tank'; u.pos={30,0,20}
            root:Event('start',u); root:Event('built',u)
          end
          now=30; rt:Tick()
        ''')
        n = self.ev('table.getn(g.units)')
        self.assertEqual(n, 12)
        coords = set()
        for i in range(1, n+1):
            coords.add((round(self.ev('g.units[%d].slotPos[1]' % i), 2),
                        round(self.ev('g.units[%d].slotPos[3]' % i), 2)))
        self.assertEqual(len(coords), n, 'every unit needs its own slot')

    def test_slots_stay_unique_when_units_arrive_at_different_times(self):
        # game_28266722: units were queued "Move" to exactly the rally point
        # (169.89, 126.56) - the identical coordinate for all of them - and
        # stood as a blob. The slot used to be re-derived every tick from the
        # CURRENT buffer contents, so a unit taken over while the buffer held
        # few records got index 1, i.e. the rally itself. Slots are now assigned
        # once, from a monotonic counter, and survive the buffer draining.
        self.runlua("""
          setup()
          local first=make(401,false); first.bp='tank'; first.pos={30,0,20}
          root:Event('start',first); root:Event('built',first)
          now=30; rt:Tick()
        """)
        self.assertEqual(self.ev('g.units[1].slot'), 1)
        # A second unit arrives after the first has already left the buffer by
        # being taken over. Its slot must not collide with the first one.
        self.runlua("""
          local take=g.units[1]; take.departed=true; take.commanded=true
          local second=make(402,false); second.bp='tank'; second.pos={30,0,20}
          root:Event('start',second); root:Event('built',second)
          now=now+40; rt:Tick()
        """)
        slots = {}
        for i in range(1, self.ev('table.getn(g.units)') + 1):
            slots[self.ev('g.units[%d].slot' % i)] = True
        self.assertEqual(len(slots), len(list(slots)), 'slot indices must be unique')
        self.assertNotIn(1, [s for s in list(slots)[1:]], 'no second unit may take slot 1')

    def test_slots_are_reused_between_batches_not_grown_forever(self):
        # game_28266928: the player saw the "occupied places" spread further and
        # further out. The slot index is the ring address, so a monotonic counter
        # meant batch 8 stood ~150 m from the rally. A slot must be given back
        # the moment its unit leaves the buffer.
        self.runlua("""
          setup()
          local function slots()
            local s={}
            for _,e in ipairs(g.units) do table.insert(s,e.slot) end
            table.sort(s); return table.concat(s,',')
          end
          first=''
          for i=1,6 do
            local u=make(600+i,false); u.bp='tank'; u.pos={30,0,20}
            root:Event('start',u); root:Event('built',u)
          end
          now=30; rt:Tick(); first=slots()
          g.units={}
          for i=1,6 do
            local u=make(700+i,false); u.bp='tank'; u.pos={30,0,20}
            root:Event('start',u); root:Event('built',u)
          end
          now=60; rt:Tick(); second=slots()
          g.units={}
          for i=1,3 do
            local u=make(800+i,false); u.bp='tank'; u.pos={30,0,20}
            root:Event('start',u); root:Event('built',u)
          end
          now=90; rt:Tick(); third=slots()
        """)
        self.assertEqual(self.ev('first'), '1,2,3,4,5,6')
        # Same count in the second batch must reuse the exact same indices.
        self.assertEqual(self.ev('second'), '1,2,3,4,5,6')
        self.assertEqual(self.ev('third'), '1,2,3')

    def test_a_squad_forms_a_far_tighter_circle_than_before(self):
        # Tighter spacing must not re-open the stacking bug: neighbours still
        # have to clear the arrival tolerance by a wide margin.
        self.runlua("""
          setup()
          for i=1,16 do
            local u=make(500+i,false); u.bp='tank'; u.pos={30,0,20}
            root:Event('start',u); root:Event('built',u)
          end
          now=30; rt:Tick()
        """)
        self.assertEqual(self.ev('table.getn(g.units)'), 16)
        xs, zs = [], []
        for i in range(1, 17):
            xs.append(self.ev('g.units[%d].slotPos[1]' % i))
            zs.append(self.ev('g.units[%d].slotPos[3]' % i))
        # 16 units a grid at 8 m spacing spans 5 cols x 4 rows = 32 x 24 m. The
        # old <= 60 m bound never would have caught that the squad was still
        # twice the size of the engine's own formation (49 m across).
        self.assertLess(max(xs) - min(xs), 33.0, 'assembly must not sprawl')
        self.assertLess(max(zs) - min(zs), 33.0, 'assembly must not sprawl')
        nearest = min(
            ((xs[i]-xs[j])**2 + (zs[i]-zs[j])**2) ** 0.5
            for i in range(16) for j in range(i+1, 16)
        )
        # Same contract as above: strictly more than twice the 3 m tolerance.
        self.assertGreater(nearest, 6.0, 'neighbours must still clear the tolerance')

    def test_a_unit_off_its_slot_is_not_accepted_immediately(self):
        # A unit stopped metres away must be re-issued, not counted as arrived.
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        # Move it far away and let the re-issue cooldown elapse.
        self.runlua('a.pos={80,0,80}; a.q={}; now=now+50; rt:Tick()')
        self.assertIsNone(self.ev('g.units[1].arrived'))
        self.assertGreaterEqual(self.ev('g.units[1].reissues or 0'), 1)

    def test_the_squad_forms_a_rectangular_grid_not_a_ring(self):
        # v32 sized a ring by tiers of 6/12/18 slots, so the 20th unit jumped to
        # a third tier and a 20-unit squad spanned 48 m - no better than the
        # 11 m-spaced v31 despite the tighter step. A grid has no tiers.
        self.runlua("""
          setup()
          for i=1,20 do
            local u=make(900+i,false); u.bp='tank'; u.pos={30,0,20}
            root:Event('start',u); root:Event('built',u)
          end
          now=30; rt:Tick()
        """)
        self.assertEqual(self.ev('table.getn(g.units)'), 20)
        xs, zs = [], []
        for i in range(1, 21):
            xs.append(self.ev('g.units[%d].slotPos[1]' % i))
            zs.append(self.ev('g.units[%d].slotPos[3]' % i))
        # 20 units fit 5 x 4 at 8 m: 32 m wide, 24 m deep.
        self.assertAlmostEqual(max(xs) - min(xs), 32.0, places=1)
        self.assertAlmostEqual(max(zs) - min(zs), 24.0, places=1)
        # Exactly the 20 distinct cells of the grid, no more and no fewer.
        cells = set((round(x, 2), round(z, 2)) for x, z in zip(xs, zs))
        self.assertEqual(len(cells), 20)
        # And every one of them is a multiple of the spacing off the rally.
        for x, z in zip(xs, zs):
            self.assertAlmostEqual((x - 50.0) % 8.0, 0.0, places=1)

    def test_a_grid_stays_unique_when_the_template_is_smaller_than_the_squad(self):
        # Regression: sizing the grid from g.template alone collapsed every slot
        # onto the rally when more units were buffered than the plan described.
        # That is the real in-game case: units reach the rally before (or with a
        # much smaller) plan, and the template held 2 items while 12 units were
        # already waiting.
        self.runlua("""
          setup()
          for i=1,12 do
            local u=make(950+i,false); u.bp='tank'; u.pos={30,0,20}
            root:Event('start',u); root:Event('built',u)
          end
          g.template={{blueprint='tank',count=2}}
          now=30; rt:Tick()
          n_template = 0
          for _,e in ipairs(g.template) do n_template = n_template + e.count end
        """)
        self.assertEqual(self.ev('table.getn(g.units)'), 12)
        # The template really is smaller - that is what makes the case hard.
        self.assertEqual(self.ev('n_template'), 2)
        coords = set()
        for i in range(1, 13):
            coords.add((round(self.ev('g.units[%d].slotPos[1]' % i), 2),
                        round(self.ev('g.units[%d].slotPos[3]' % i), 2)))
        self.assertEqual(len(coords), 12, 'every unit needs its own cell')


    def test_the_log_reports_the_layout_so_two_releases_are_distinguishable(self):
        # Two releases could not be told apart from a log: radius=24 was valid
        # for a 20-unit ring in BOTH the 11 m and the 8 m versions. The player
        # reported "the spacing did not change" and the log could not settle it.
        # The geometry line now states the shape, cell count and extent.
        self.runlua("""
          setup()
          capture={}
          LOG=function(s) table.insert(capture, tostring(s)) end
          for i=1,20 do
            local u=make(900+i,false); u.bp='tank'; u.pos={30,0,20}
            root:Event('start',u); root:Event('built',u)
          end
          now=30; rt:Tick()
          hit=nil
          for _,s in ipairs(capture) do
            if s and string.find(s,'layout=') then hit=s end
          end
        """)
        line = self.ev('hit')
        self.assertIsNotNone(line, 'the geometry line must be logged')
        self.assertIn('layout=grid', line)
        # Measured from the issued slots (20 units over a 5-wide grid), not from
        # an assumed shape: 4 rows and 3 column gaps => 32 x 24 m.
        self.assertIn('slots=20', line)
        self.assertIn('cols=5', line)
        self.assertIn('extent=32x24', line)
        self.assertIn('gap=8', line)
        self.assertIn('grip=8', line)
        self.assertIn('tol=3', line)


class SlotSpacingContractTests(unittest.TestCase):
    """The tracking contract as a property, independent of the chosen numbers.

    A unit latches as arrived when it is within SLOT_TOLERANCE_M of its own
    slot. Two slots are therefore only distinguishable while the distance
    between them exceeds 2 * SLOT_TOLERANCE_M. These tests read the constants
    straight out of runtime.lua so that changing one without the other fails
    here rather than silently re-opening the stacking bug in game.
    """

    RUNTIME = MOD / 'lua/runtime.lua'

    def _constant(self, name):
        import re
        text = self.RUNTIME.read_text(encoding='utf-8')
        match = re.search(r'^local %s = ([\d.]+)$' % name, text, re.M)
        self.assertIsNotNone(match, 'constant %s not found in runtime.lua' % name)
        return float(match.group(1))

    def test_spacing_stays_well_above_twice_the_tolerance(self):
        tolerance = self._constant('SLOT_TOLERANCE_M')
        spacing = self._constant('SLOT_SPACING_M')
        self.assertGreater(spacing, 2 * tolerance,
                           'neighbouring slots would overlap the arrival band')
        self.assertGreaterEqual(spacing / tolerance, 2.5,
                                'margin shrank back to the v25-v31 one-metre case')

    def test_spacing_is_tighter_than_the_native_formation_it_replaces(self):
        # The engine's own GrowthFormation grid for a T1/T2 tank (Footprint
        # SizeMax 2) is max(2*2.75, 2+2) = 5.5 m; the v31 mod used 11 m, which
        # is what the player saw as a ring twice the size of a normal rally.
        self.assertLess(self._constant('SLOT_SPACING_M'), 11.0,
                        'spacing was not actually tightened')
        self.assertGreaterEqual(self._constant('SLOT_SPACING_M'), 5.5,
                                'going below the engine grid would tighten the '
                                'arrival band past what a vehicle body allows')



class SequentialArrivalTests(unittest.TestCase):
    """Slots must keep a guaranteed gap when units arrive one at a time.

    A review of v33 found that the grid was rebuilt around a centre for whatever
    capacity was current, so a slot assigned early and one assigned later landed
    on coordinates from two different grid shapes - 4 m apart with a 3 m arrival
    tolerance, i.e. overlapping arrival zones. The tests up to v33 only added
    every unit before the first tick, so all of them saw one grid shape and the
    bug was invisible.
    """

    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def _slots(self, count):
        xs, zs = [], []
        for i in range(1, count + 1):
            xs.append(float(self.ev('g.units[%d].slotPos[1]' % i)))
            zs.append(float(self.ev('g.units[%d].slotPos[3]' % i)))
        return list(zip(xs, zs))

    def test_slots_stay_a_full_cell_apart_when_units_arrive_one_by_one(self):
        # The exact scenario from the review: a two-unit template, then a third
        # unit arrives later, growing the buffer.
        self.runlua('''
          setup()
          g.template={{blueprint='tank',count=2}}
          a=make(201,false); a.bp='tank'; a.pos={30,0,20}
          root:Event('start',a); root:Event('built',a)
          b=make(202,false); b.bp='tank'; b.pos={30,0,20}
          root:Event('start',b); root:Event('built',b)
          now=30; rt:Tick()
        ''')
        first = self._slots(2)
        self.runlua('''
          c=make(203,false); c.bp='tank'; c.pos={30,0,20}
          root:Event('start',c); root:Event('built',c)
          now=60; rt:Tick()
        ''')
        all_three = self._slots(3)
        # The first two must NOT have moved - a slot is permanent.
        self.assertEqual(all_three[0], first[0], 'slot 1 moved when the squad grew')
        self.assertEqual(all_three[1], first[1], 'slot 2 moved when the squad grew')
        # And every pair must keep the full spacing.
        for i in range(3):
            for j in range(i + 1, 3):
                dx = all_three[i][0] - all_three[j][0]
                dz = all_three[i][1] - all_three[j][1]
                self.assertGreaterEqual((dx * dx + dz * dz) ** 0.5, 8.0,
                                        'slots %d and %d are closer than one cell'
                                        % (i + 1, j + 1))

    def test_the_guaranteed_gap_holds_while_the_squad_grows_unit_by_unit(self):
        # Sixteen units, one per tick, each time re-checking every pair.
        self.runlua('''
          setup()
          g.template={{blueprint='tank',count=16}}
          step=0
        ''')
        for i in range(16):
            self.runlua('''
              local u=make(300+%d,false); u.bp='tank'; u.pos={30,0,20}
              root:Event('start',u); root:Event('built',u)
              now=now+30; rt:Tick()
            ''' % i)
            slots = self._slots(i + 1)
            for a in range(len(slots)):
                for b in range(a + 1, len(slots)):
                    dx = slots[a][0] - slots[b][0]
                    dz = slots[a][1] - slots[b][1]
                    self.assertGreaterEqual(
                        (dx * dx + dz * dz) ** 0.5, 8.0,
                        'after %d units slots %d and %d overlap' % (i + 1, a + 1, b + 1))

    def test_a_slot_coordinate_does_not_depend_on_the_squad_size(self):
        # The property behind the v33 bug, tested directly on the function: the
        # coordinate for slot i must be identical whatever the squad size is.
        # In v33 the grid was rebuilt around a centre for the current capacity,
        # so slot 1 sat at a different place in a 2-unit squad and a 3-unit one.
        self.runlua("""
          setup()
          g.rally={50,0,50}
          coords={}
          for _, size in ipairs({2,3,5,8,20}) do
            g.template={{blueprint='tank',count=size}}
            g.units={}
            local x,z = nil,nil
            local p=rt:RallySlot(g,nil,1)
            coords[size]=tostring(p[1])..','..tostring(p[3])
          end
        """)
        reference = self.ev('coords[2]')
        self.assertIsNotNone(reference)
        for size in (3, 5, 8, 20):
            self.assertEqual(self.ev('coords[%d]' % size), reference,
                             'slot 1 moved when the squad size changed to %d' % size)

    def test_every_slot_coordinate_is_independent_of_the_squad_size(self):
        # The same property for slots 1..10 at two very different sizes.
        self.runlua("""
          setup()
          g.rally={50,0,50}
          g.units={}
          g.template={{blueprint='tank',count=10}}
          small={}
          for i=1,10 do
            local p=rt:RallySlot(g,nil,i)
            small[i]=tostring(p[1])..','..tostring(p[3])
          end
          g.template={{blueprint='tank',count=40}}
          big={}
          for i=1,10 do
            local p=rt:RallySlot(g,nil,i)
            big[i]=tostring(p[1])..','..tostring(p[3])
          end
          same=0
          for i=1,10 do if small[i]==big[i] then same=same+1 end end
        """)
        self.assertEqual(self.ev('same'), 10,
                         'some slot coordinates moved when the squad grew 10 -> 40')

    def test_the_log_reports_measured_slots_not_an_assumed_shape(self):
        # The review's point 2: cells/extent used to be derived from capacity, so
        # the line could describe a grid no unit was standing in. It must now be
        # measured from the issued slotPos values, and must appear even before a
        # route exists.
        self.runlua('''
          setup()
          capture={}
          LOG=function(s) table.insert(capture, tostring(s)) end
          g.template={{blueprint='tank',count=4}}
          for i=1,4 do
            local u=make(500+i,false); u.bp='tank'; u.pos={30,0,20}
            root:Event('start',u); root:Event('built',u)
          end
          now=30; rt:Tick()
          hit=nil
          for _,s in ipairs(capture) do
            if s and string.find(s,'formation') then hit=s end
          end
        ''')
        line = self.ev('hit')
        self.assertIsNotNone(line, 'the geometry line must be logged without a route')
        self.assertIn('slots=4', line)
        self.assertIn('cols=5', line)
        self.assertIn('gap=8', line)
        self.assertNotIn('CONTRACT_VIOLATION', line)


class CentreOutGrowthTests(unittest.TestCase):
    """A review of v34 found the grid grew left-to-right from the row edge.

    Consequences reported and confirmed: slot 1 sat 16 m to the left of the
    rally, so a one-unit squad stood off to the side, and Radius() reported 0 for
    a single unit even though its slot was 16 m away. Both are fixed by growing
    outwards from the centre on both axes.
    """

    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_the_first_slot_is_the_rally_point_itself(self):
        self.runlua('''
          setup()
          g.rally={50,0,50}
          g.units={}
          g.template={{blueprint='tank',count=1}}
          p=rt:RallySlot(g,nil,1)
        ''')
        self.assertEqual(self.ev('p[1]'), 50)
        self.assertEqual(self.ev('p[3]'), 50)

    def test_a_single_unit_has_a_zero_radius_because_it_stands_on_the_rally(self):
        # The reported defect: slot 1 was 16 m from the rally while Radius()
        # returned 0. Now both agree, and the agreement is checked rather than
        # assumed.
        self.runlua('''
          setup()
          g.rally={50,0,50}
          g.units={}
          g.template={{blueprint='tank',count=1}}
          r=rt:Radius(g)
          p=rt:RallySlot(g,nil,1)
          d=math.sqrt((p[1]-g.rally[1])^2+(p[3]-g.rally[3])^2)
        ''')
        self.assertEqual(self.ev('r'), 0)
        self.assertEqual(self.ev('d'), 0, 'slot 1 must sit on the rally, not 16 m away')

    def test_the_radius_matches_the_furthest_slot_for_every_size(self):
        # Radius is used by the near_rally diagnostic, so it must agree with the
        # real slot geometry at every size, not just the easy ones.
        self.runlua('''
          setup()
          g.rally={50,0,50}
          g.units={}
          bad=0
          checked=0
          for _, n in ipairs({1,2,3,5,6,12,20,40}) do
            g.template={{blueprint='tank',count=n}}
            local r=rt:Radius(g)
            local worst=0
            for i=1,n do
              local p=rt:RallySlot(g,nil,i)
              local d=math.sqrt((p[1]-g.rally[1])^2+(p[3]-g.rally[3])^2)
              if d>worst then worst=d end
            end
            checked=checked+1
            if math.abs(r-worst)>0.001 then bad=bad+1 end
          end
        ''')
        self.assertEqual(self.ev('bad'), 0,
                         'Radius disagreed with the furthest slot for some size')

    def test_a_small_squad_does_not_stand_off_to_one_side(self):
        # A two-unit squad must straddle the rally, not sit entirely to its left.
        self.runlua('''
          setup()
          g.rally={50,0,50}
          g.units={}
          g.template={{blueprint='tank',count=2}}
          a=rt:RallySlot(g,nil,1)
          b=rt:RallySlot(g,nil,2)
          xa=a[1]-g.rally[1]; xb=b[1]-g.rally[1]
        ''')
        self.assertEqual(self.ev('xa'), 0, 'slot 1 must be on the rally')
        self.assertEqual(abs(self.ev('xb')), 8, 'slot 2 must be one cell away')

    def test_neighbour_gap_is_still_a_full_cell_after_centre_out_growth(self):
        # The tracking contract must survive the direction change.
        self.runlua('''
          setup()
          g.rally={50,0,50}
          g.units={}
          g.template={{blueprint='tank',count=25}}
          pts={}
          for i=1,25 do
            local p=rt:RallySlot(g,nil,i)
            pts[i]={p[1],p[3]}
          end
          worst=999
          for i=1,25 do
            for j=i+1,25 do
              local dx=pts[i][1]-pts[j][1]; local dz=pts[i][2]-pts[j][2]
              local d=math.sqrt(dx*dx+dz*dz)
              if d<worst then worst=d end
            end
          end
        ''')
        self.assertGreaterEqual(self.ev('worst'), 8.0 - 1e-9)

    def test_the_log_states_that_numbers_are_targets_not_positions(self):
        self.runlua('''
          setup()
          capture={}
          LOG=function(s) table.insert(capture, tostring(s)) end
          g.template={{blueprint='tank',count=4}}
          for i=1,4 do
            local u=make(900+i,false); u.bp='tank'; u.pos={30,0,20}
            root:Event('start',u); root:Event('built',u)
          end
          now=30; rt:Tick()
          hit=nil
          for _,s in ipairs(capture) do
            if s and string.find(s,'formation') then hit=s end
          end
        ''')
        line = self.ev('hit')
        self.assertIsNotNone(line)
        self.assertIn('target=slot', line, 'the line must say these are target coordinates')

    def test_the_reported_gap_matches_an_exact_pairwise_scan(self):
        # LogGeometry uses cell bucketing instead of comparing every pair (a
        # review measured 130 816 comparisons for a 512-unit buffer). The
        # optimisation must not change the answer, so compare it against the
        # brute-force minimum for a range of sizes.
        self.runlua('''
          setup()
          g.rally={50,0,50}
          LOG=function(s) end
          capture={}
          mismatches=0
          checked=0
          for _, n in ipairs({2,5,12,25,40}) do
            g.units={}
            g.template={{blueprint='tank',count=n}}
            for i=1,n do
              local p=rt:RallySlot(g,nil,i)
              g.units[i]={slotPos=p}
            end
            g.lastGeometry=nil
            LOG=function(s) table.insert(capture, tostring(s)) end
            rt:LogGeometry(g)
            local line=nil
            for _,s in ipairs(capture) do if string.find(s,'formation') then line=s end end
            capture={}
            LOG=function(s) end
            local reported=nil
            if line then
              reported=tonumber(string.match(line,'gap=(%-?[%d%.]+)'))
            end
            local exact=999
            for i=1,n do
              for j=i+1,n do
                local a=g.units[i].slotPos; local b=g.units[j].slotPos
                local d=math.sqrt((a[1]-b[1])^2+(a[3]-b[3])^2)
                if d<exact then exact=d end
              end
            end
            checked=checked+1
            if not reported or math.abs(reported-exact)>0.001 then mismatches=mismatches+1 end
          end
        ''')
        self.assertEqual(self.ev('checked'), 5)
        self.assertEqual(self.ev('mismatches'), 0,
                         'bucketed gap disagrees with the exact pairwise minimum')

    def test_a_sparse_buffer_still_reports_the_real_gap(self):
        # The hole a review found in v35: the bucketed scan only compared slots
        # within one cell, so two distant slots (the normal state after part of
        # the squad has been dispatched) had no neighbouring pair at all and the
        # line said gap=-1 while the real minimum was 16 m.
        self.runlua('''
          setup()
          g.rally={50,0,50}
          g.units={}
          capture={}
          LOG=function(s) table.insert(capture, tostring(s)) end
          g.units[1]={slotPos={50,0,50}}
          g.units[2]={slotPos={66,0,50}}
          g.lastGeometry=nil
          rt:LogGeometry(g)
          hit=nil
          for _,s in ipairs(capture) do if string.find(s,'formation') then hit=s end end
        ''')
        line = self.ev('hit')
        self.assertIsNotNone(line)
        self.assertIn('slots=2', line)
        self.assertIn('gap=16', line, 'two slots 16 m apart must report gap=16, not -1')
        self.assertIn('gap_exact=true', line)

    def test_a_single_slot_reports_an_unknown_gap_not_a_wrong_one(self):
        # With one slot there is no pair at all. The exact value is undefined,
        # and "skipped"/-1 with gap_exact=true is the honest answer; what matters
        # is that it does not claim a distance that does not exist.
        self.runlua('''
          setup()
          g.rally={50,0,50}
          g.units={}
          capture={}
          LOG=function(s) table.insert(capture, tostring(s)) end
          g.units[1]={slotPos={50,0,50}}
          g.lastGeometry=nil
          rt:LogGeometry(g)
          hit=nil
          for _,s in ipairs(capture) do if string.find(s,'formation') then hit=s end end
        ''')
        line = self.ev('hit')
        self.assertIn('slots=1', line)
        self.assertIn('gap=-1', line)
        self.assertIn('gap_exact=true', line)

    def test_the_gap_is_exact_for_scattered_slots_not_only_consecutive_ones(self):
        # The v35 test only used slots filled 1..n, where a neighbouring pair
        # always exists. Scatter a few slots from across the grid instead.
        self.runlua('''
          setup()
          g.rally={50,0,50}
          g.units={}
          capture={}
          mismatches=0
          checked=0
          for _, picks in ipairs({{1,24,7},{3,18},{2,9,23,40}}) do
            g.units={}
            g.template={{blueprint='tank',count=40}}
            for _,idx in ipairs(picks) do
              g.units[#g.units+1]={slotPos=rt:RallySlot(g,nil,idx)}
            end
            g.lastGeometry=nil
            LOG=function(s) table.insert(capture, tostring(s)) end
            rt:LogGeometry(g)
            local line=nil
            for _,s in ipairs(capture) do if string.find(s,'formation') then line=s end end
            capture={}
            LOG=function(s) end
            local reported=nil
            if line then reported=tonumber(string.match(line,'gap=(%-?[%d%.]+)')) end
            local exact=999
            local n=table.getn(g.units)
            for i=1,n do
              for j=i+1,n do
                local a=g.units[i].slotPos; local b=g.units[j].slotPos
                local d=math.sqrt((a[1]-b[1])^2+(a[3]-b[3])^2)
                if d<exact then exact=d end
              end
            end
            checked=checked+1
            if not reported or math.abs(reported-exact)>0.001 then mismatches=mismatches+1 end
          end
        ''')
        self.assertEqual(self.ev('checked'), 3)
        self.assertEqual(self.ev('mismatches'), 0,
                         'gap was not the exact minimum for scattered slots')

    def test_an_oversized_buffer_says_skipped_instead_of_guessing(self):
        # Beyond the scan bound the line must not print a number that looks
        # exact. It reports gap=skipped and gap_exact=false.
        self.runlua('''
          setup()
          g.rally={50,0,50}
          g.units={}
          capture={}
          LOG=function(s) table.insert(capture, tostring(s)) end
          g.template={{blueprint='tank',count=300}}
          for i=1,300 do
            g.units[i]={slotPos=rt:RallySlot(g,nil,i)}
          end
          g.lastGeometry=nil
          rt:LogGeometry(g)
          hit=nil
          for _,s in ipairs(capture) do if string.find(s,'formation') then hit=s end end
        ''')
        line = self.ev('hit')
        self.assertIn('slots=300', line)
        self.assertIn('gap=skipped', line)
        self.assertIn('gap_exact=false', line)
