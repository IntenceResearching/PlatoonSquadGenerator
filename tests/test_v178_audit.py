"""Behaviour checks for the v178 candidate (owner's design after game_28341001).

What the v177 log showed (``take=5``, two Fatboys, two land groups): four full
squads stood held at two rallies from tick 5280 to 7233 -- a fifth never came.
Two things went wrong at once:

* the factories stopped: production counted the held squads against the next
  squad's composition (``waiting_squad`` for 18 status lines of group 2), so
  the fifth squad of ``take=5`` could never be built;
* the held squads were shot at the rally: group 1 lost 15 of 40 held units
  between ticks 6423 and 6783 while waiting.  The wave left only when the
  player lowered the take to 4 (``experimental_wave_issued`` at tick 7233,
  67 units: 65 of the 80 held plus the two leaders).

The owner's design for v178 (TRAJECTORY.md 11.4) and what is checked here:

1. two held squads at ONE rally are a pair; the pair goes in formation towards
   its experimental and waits there (``experimental_forward``), so a rally holds
   at most one squad while the next one forms; its cells are free again;
2. two rallies are one rally when their markers touch: the mod's own ring at the
   zoom of the commander spawn has a radius of 1.92 world units, so the rally
   points are one site within 4 (``RALLY_SITE_RADIUS``);
3. the wave takes a forwarded pair wherever it is -- standing near the
   experimental or still on the way (its only order is our own formation Move);
4. nothing else touches a forwarded unit: our Move is not a foreign queue, the
   unit is not re-staged, and a release (wave off, lost leader) sends it by its
   own route from where it stands;
5. production no longer counts a held squad against the next squad's deficit;
6. the panel names the forwarded squads; the group row counts them.

These remain mock/Lupa checks, not a native FAF playtest.
"""

import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import test_v172_panel as panel
import test_v177_audit as v177


ROOT = Path(__file__).resolve().parents[1]
MOD177 = ROOT / 'experiments/rally-177/PlatoonSquadGenerator'
MOD178 = ROOT / 'experiments/rally-178/PlatoonSquadGenerator'


class ExperimentalModelTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.model = self.lua.execute((MOD178 / 'lua/experimental.lua').read_text(encoding='utf-8'))

    def ev(self, text):
        return self.lua.execute('local M=... ' + text, self.model)

    def test_the_yardstick_is_the_rally_ring_at_the_spawn_zoom(self):
        # map_markers.lua: mark = max(1.2, min(5, zoom*0.015)) -> 1.2 at the spawn
        # zoom (camera distance under 80), ring radius = mark*1.6 = 1.92; two rings
        # touch with their centres 3.84 apart -> 4.
        self.assertEqual(self.ev('return M.RALLY_SITE_RADIUS'), 4)
        self.assertGreater(4, 2 * 1.92)
        self.assertEqual(self.ev('return M.FORWARD_PAIR'), 2)
        self.assertTrue(self.ev("return M.SameSite({50,0,50},{53.9,0,50})"))
        self.assertTrue(self.ev("return M.SameSite({50,0,50},{50,0,54})"))
        self.assertFalse(self.ev("return M.SameSite({50,0,50},{54.1,0,50})"))
        self.assertFalse(self.ev("return M.SameSite({50,0,50},{53,0,53})"), 'the diagonal is 4.24')
        self.assertFalse(self.ev("return M.SameSite(nil,{50,0,50})"))
        self.assertTrue(self.ev("return M.SameSite({50,0,50},{60,0,50},12)"), 'the radius is a parameter')

    def test_the_owners_rallies_of_game_28341001(self):
        # The three air rallies stood within 1.2 of each other; the land rallies
        # 14..21 apart stay separate sites.
        rallies = {5: (792.87, 322.47), 6: (792.96, 322.22), 7: (793.56, 323.14),
                   1: (752.45, 340.97), 2: (767.48, 326.00), 3: (777.81, 315.73), 4: (780.48, 295.84)}
        squads = ','.join(f'{{id={gid},batch={gid},tick={gid},center={{{x},0,{z}}}}}'
                          for gid, (x, z) in sorted(rallies.items()))
        sites = self.ev(f'return M.Sites({{{squads}}})')
        members = sorted(sorted(s.id for s in site.squads.values()) for site in sites.values())
        self.assertEqual(members, [[1], [2], [3], [4], [5, 6, 7]])

    def test_sites_keep_the_order_and_ignore_squads_without_a_centre(self):
        sites = self.ev('''
          return M.Sites({{id=1,batch=1,center={50,0,50}},{id=2,batch=2,center={51,0,50}},
            {id=3,batch=3,center={200,0,50}},{id=1,batch=4,center={50,0,50}},{id=9,batch=9}})
        ''')
        self.assertEqual(len(sites), 2)
        self.assertEqual([s.batch for s in sites[1].squads.values()], [1, 2, 4])
        self.assertEqual([s.batch for s in sites[2].squads.values()], [3])
        self.assertEqual((sites[1].anchor[1], sites[1].anchor[3]), (50, 50), 'the first squad gives the anchor')

    def test_forward_pairs_are_whole_pairs_of_one_site_oldest_first(self):
        squads = '''{{id=1,batch=1,tick=30,center={50,0,50}},{id=2,batch=2,tick=20,center={51,0,50}},
            {id=3,batch=3,tick=5,center={200,0,50}},{id=1,batch=4,tick=40,center={50,0,50}}}'''
        sets = self.ev(f'return M.ForwardPairs({squads},4,5)')
        self.assertEqual(len(sets), 1, 'one pair at the first site, the third squad waits, the far one is alone')
        self.assertEqual([s.batch for s in sets[1].squads.values()], [2, 1], 'the older squad first')
        self.assertEqual((sets[1].anchor[1], sets[1].anchor[3]), (50, 50))
        # Already forwarded squads are not sent twice; the next pair forms from the rest.
        sets = self.ev(f'''
          local squads={squads}
          squads[1].forward={{tick=1}}; squads[2].forward={{tick=1}}
          squads[3]={{id=2,batch=5,tick=50,center={{52,0,51}}}}
          return M.ForwardPairs(squads,4,5)
        ''')
        self.assertEqual(len(sets), 1)
        self.assertEqual([s.batch for s in sets[1].squads.values()], [4, 5])
        # A wave that is complete sends nothing ahead.
        self.assertEqual(len(self.ev(f'return M.ForwardPairs({squads},4,4)')), 0)
        self.assertEqual(len(self.ev(f'return M.ForwardPairs({squads},2,2)')), 0)
        self.assertEqual(len(self.ev('return M.ForwardPairs({},0,5)')), 0)

    def test_the_forward_point_lies_between_the_experimental_and_the_rally(self):
        point = self.ev('return M.ForwardPoint({300,0,300},{50,0,50},1)')
        self.assertEqual(self.ev('return select("#",M.ForwardPoint({300,0,300},{50,0,50},1))'), 1, 'no reason')
        self.assertAlmostEqual(((point[1] - 300) ** 2 + (point[3] - 300) ** 2) ** 0.5, 24, places=6,
                               msg='FORWARD_STANDOFF from the experimental')
        self.assertLess(point[1], 300); self.assertLess(point[3], 300)
        second = self.ev('return M.ForwardPoint({300,0,300},{50,0,50},2)')
        self.assertAlmostEqual(((second[1] - 300) ** 2 + (second[3] - 300) ** 2) ** 0.5, 38, places=6,
                               msg='the next pair stands FORWARD_SPREAD further back')
        # A rally next to the experimental has nothing to send.
        self.assertEqual(tuple(self.ev('return M.ForwardPoint({60,0,60},{50,0,50},1)')), (None, 'near'))
        self.assertEqual(tuple(self.ev('return M.ForwardPoint({100,0,50},{50,0,50},1)')), (None, 'near'))
        self.assertIsNotNone(self.ev('return M.ForwardPoint({111,0,50},{50,0,50},1)'))
        # Not beyond the rally: a late pair of a near experimental stands halfway.
        far = self.ev('return M.ForwardPoint({120,0,50},{50,0,50},9)')
        self.assertEqual((far[1], far[3]), (85, 50))
        self.assertEqual(tuple(self.ev('return M.ForwardPoint(nil,{50,0,50},1)')), (None, 'near'))

    def test_our_forward_order_is_one_move_near_the_point(self):
        self.assertTrue(self.ev('return M.IsForwardOrder({commandType=2,x=283,z=283},{283,0,283})'))
        self.assertTrue(self.ev('return M.IsForwardOrder({commandType=4,x=300,z=283},{283,0,283})'),
                        'a FormMove spreads the unit targets around the point')
        self.assertFalse(self.ev('return M.IsForwardOrder({commandType=2,x=330,z=283},{283,0,283})'))
        self.assertFalse(self.ev('return M.IsForwardOrder({commandType=16,x=283,z=283},{283,0,283})'), 'a patrol')
        self.assertFalse(self.ev('return M.IsForwardOrder({commandType=35,x=283,z=283},{283,0,283})'), 'aggressive')
        self.assertFalse(self.ev('return M.IsForwardOrder({commandType=2},{283,0,283})'))
        self.assertFalse(self.ev('return M.IsForwardOrder(nil,{283,0,283})'))


class RuntimeTests(unittest.TestCase):
    """Two groups, one site; the pair goes ahead and the wave takes it on the way."""

    SCENE = v177.RuntimeTests.HOLD_SCENE + '''
      zone.take=5
      -- The experimental stands far from the rally: {300,0,300}.
      leader.pos={300,0,300}; qualifiedList[1].position={300,0,300}
      -- A second group whose rally is one world unit from the first one.
      root2=make(20,true); root2.pos={20,0,40}; template(root2)
      assert(rt:Configure(1,root2)); g2=rt.current[1]
      action('rally',{},{51,0,50}); action('move',{},{100,0,100}); action('patrol',{},{120,0,120})
      rt.current[1]=g
      function squad2(ids,t0)
        local made={}
        for i,id in ipairs(ids) do made[i]=build(root2,id) end
        now=t0; rt:Tick()
        for _,u in ipairs(made) do park(u) end
        now=t0+4; rt:Tick()
        return made
      end
      function entryIn(grp,id)
        for _,e in ipairs(grp.units) do if e.object.id==id then return e end end
        return nil
      end
      function unitOf(grp,id) local e=entryIn(grp,id); return e and e.object end
      function moveCalls(n)
        local out={}
        for _,c in ipairs(calls) do
          if c[1]=='move' and table.getn(c[2])==n then out[table.getn(out)+1]=c end
        end
        return out
      end
      function tickTo(t) for i=now+1,t do now=i; rt:Tick() end end
      -- The two pairs: squads 1 (g) and 2 (g2) at tick 34/64, 3 (g) and 4 (g2) at 144/184.
      function firstPair() s1=squad({101,102},30); s2=squad2({201,202},60); now=65; rt:Tick() end
      function secondPair() s3=squad({103,104},140); s4=squad2({203,204},180); now=185; rt:Tick() end
    '''

    def setUp(self):
        with patch.object(panel, 'MOD172', MOD178):
            self.harness = panel._runtime_harness()
        self.lua = self.harness.lua
        self.runlua(self.SCENE)

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    # --- 1/2: the pair goes ahead ------------------------------------------------

    def test_a_single_held_squad_stays_at_the_rally(self):
        self.runlua('squad({101,102},30); now=35; rt:Tick()')
        self.assertEqual(self.ev("table.getn(lines('event=experimental_forward'))"), 0)
        self.assertIn('held=1/5 kind=land forwarded=0', self.ev("last('experimental_wave_wait')"))
        self.assertTrue(self.ev('entryOf(101).staged==true and entryOf(101).slot~=nil'))

    def test_two_held_squads_at_one_site_go_ahead_in_formation(self):
        self.runlua('firstPair()')
        line = self.ev("last('event=experimental_forward squads=')")
        self.assertIsNotNone(line, 'the pair was not sent ahead')
        self.assertIn('squads=s1.1,s2.2 units=4 leader=777 kind=land site=50,50 to=283,283 order=1 formation=AttackFormation', line)
        moves = self.ev('moveCalls(4)')
        self.assertEqual(len(moves), 1, 'one formation Move for the four of them')
        self.assertEqual(moves[1][4], 'AttackFormation')
        self.assertAlmostEqual(moves[1][3][1], 283.03, places=1)
        self.assertAlmostEqual(moves[1][3][3], 283.03, places=1)
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 1, 'the forward is the only group order')
        for grp, unit in (('g', 101), ('g', 102), ('g2', 201), ('g2', 202)):
            self.assertIsNotNone(self.ev(f'entryIn({grp},{unit}).forward'), f'{unit} not marked')
            self.assertEqual(self.ev(f"entryIn({grp},{unit}).phase"), 'held')
            self.assertIsNone(self.ev(f'entryIn({grp},{unit}).slot'), f'{unit} still holds a cell')
            self.assertFalse(self.ev(f'entryIn({grp},{unit}).staged'))
        self.assertEqual(self.ev('g.sent'), 0); self.assertEqual(self.ev('g2.sent'), 0)
        self.assertEqual(self.ev('heldSquads()'), 1); self.assertEqual(self.ev('table.getn(g2.waveSquads)'), 1)
        self.assertIsNotNone(self.ev('g.waveSquads[1].forward'))
        self.assertIn('held=2/5 kind=land forwarded=2', self.ev("last('experimental_wave_wait')"))
        wave = self.ev('rt:Snapshot(1).experimentalWave')
        self.assertEqual((wave.held, wave.forwarded, wave.take), (2, 2, 5))
        self.assertEqual(self.ev('rt:Groups(1)[1].waveSquads'), 1)
        self.assertEqual(self.ev('rt:Groups(1)[1].waveForwarded'), 1)
        self.assertEqual(self.ev('rt:Metrics(g).waveForwarded'), 1)

    def test_the_second_pair_stands_behind_the_first(self):
        self.runlua('firstPair(); tickTo(100); secondPair()')
        self.assertEqual(self.ev("table.getn(lines('event=experimental_forward squads='))"), 2)
        self.assertIn('squads=s1.3,s2.4 units=4 leader=777 kind=land site=50,50 to=273,273 order=2',
                      self.ev("last('event=experimental_forward squads=')"))
        self.assertIn('held=4/5 kind=land forwarded=4', self.ev("last('experimental_wave_wait')"))

    def test_two_rallies_apart_are_two_sites(self):
        self.runlua('''
          g2.rally={200,0,50}; root2.rally={200,0,50}
          firstPair()
        ''')
        self.assertEqual(self.ev("table.getn(lines('event=experimental_forward'))"), 0,
                         'squads of two different rallies were paired')
        self.assertIn('held=2/5 kind=land forwarded=0', self.ev("last('experimental_wave_wait')"))
        # The second squad of the first rally makes its pair.
        self.runlua('tickTo(100); squad({103,104},140); now=145; rt:Tick()')
        self.assertIn('squads=s1.1,s1.3 units=4', self.ev("last('event=experimental_forward squads=')") or '')

    def test_a_rally_next_to_the_experimental_sends_nothing(self):
        self.runlua('''
          leader.pos={90,0,90}; qualifiedList[1].position={90,0,90}
          firstPair()
        ''')
        self.assertEqual(self.ev("table.getn(lines('event=experimental_forward squads='))"), 0)
        self.assertIn('reason=near site=50,50 leader=777', self.ev("last('experimental_forward_skipped')") or '')
        self.assertEqual(self.ev("table.getn(lines('experimental_forward_skipped'))"), 1, 'said once')
        self.assertTrue(self.ev('entryOf(101).staged==true'), 'the squad left its cell')

    def test_the_live_position_of_the_experimental_is_used(self):
        self.runlua('leader.pos={50,0,400}; firstPair()')
        self.assertIn('to=50,376', self.ev("last('event=experimental_forward squads=')") or '')

    def test_a_pair_of_two_frees_the_cells_for_the_next_squad(self):
        self.runlua('firstPair(); tickTo(100); squad({103,104},140)')
        self.assertTrue(self.ev('entryOf(103).staged==true and entryOf(104).staged==true'))
        self.assertEqual(self.ev("table.getn(lines('no_quota'))"), 0)
        cells = {self.ev(f"entryOf({unit}).slot.x..'/'..entryOf({unit}).slot.z") for unit in (103, 104)}
        self.assertEqual(len(cells), 2)

    def test_a_complete_take_leaves_at_once_and_forwards_nothing(self):
        self.runlua('zone.take=2; firstPair()')
        self.assertEqual(self.ev("table.getn(lines('event=experimental_forward'))"), 0)
        self.assertIn('squads=2 units=5', self.ev("last('experimental_wave_issued')") or '')

    # --- 3: the wave takes the pair on the way ----------------------------------

    def test_the_wave_takes_the_pair_on_its_way(self):
        self.runlua('firstPair(); tickTo(100); secondPair(); tickTo(200); squad({105,106},220); now=225; rt:Tick()')
        line = self.ev("last('experimental_wave_issued')")
        self.assertIsNotNone(line, 'no wave with five held squads')
        self.assertIn('leaders=1 squads=5 units=11 steps=2 formation=AttackFormation kind=land mixed=false', line)
        self.assertEqual(self.ev('table.getn(g.units)'), 0); self.assertEqual(self.ev('table.getn(g2.units)'), 0)
        self.assertEqual(self.ev('g.sent'), 3); self.assertEqual(self.ev('g2.sent'), 2)
        self.assertEqual(len(self.ev('moveCalls(11)')), 1, 'one formation order for all eleven')
        self.assertEqual(self.ev('rt:Snapshot(1).experimentalWave.forwarded'), 0)
        self.assertIsNone(self.ev('rt.waveForwardOrder'))

    def test_the_wave_takes_the_pair_standing_near_the_experimental(self):
        self.runlua('''
          firstPair()
          for _,u in ipairs(s1) do drive(u) end
          for _,u in ipairs(s2) do drive(u) end
          tickTo(100); secondPair(); tickTo(200); squad({105,106},220); now=225; rt:Tick()
        ''')
        self.assertIn('squads=5 units=11', self.ev("last('experimental_wave_issued')") or '')

    def test_a_unit_the_wave_cannot_take_rejoins_the_forming_squad(self):
        # A held unit the engine reports busy at the moment the wave leaves is
        # not kept for a wave that is gone (v177 kept it held for ever).
        self.runlua('''
          zone.take=2
          squad({101,102},30)
          function s1busy(state) if state=='Busy' then return true end return nil end
          unitOf(g,101).IsUnitState=function(self,state) return s1busy(state) end
          squad({103,104},60); now=65; rt:Tick()
        ''')
        self.assertIn('squads=2 units=4', self.ev("last('experimental_wave_issued')") or '',
                      'the wave did not leave with the units it could take')
        line = self.ev("last('experimental_wave_left_behind')")
        self.assertIsNotNone(line, 'the unit left behind is not named')
        self.assertIn('unit=101 squad=1 queue=0', line)
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.assertEqual(self.ev('g.units[1].object.id'), 101)
        self.assertIsNone(self.ev('g.units[1].wave'))
        self.assertEqual(self.ev('heldSquads()'), 0)
        self.assertEqual(self.ev('rt:Metrics(g).waveHeld'), 0)

    def test_the_next_wave_counts_its_pairs_from_one_again(self):
        self.runlua('''
          zone.take=3
          firstPair(); tickTo(100); squad({103,104},140); now=145; rt:Tick()
          assert(last('experimental_wave_issued'))
          leader.q={}
          tickTo(200); squad({105,106},240); squad2({205,206},280); now=285; rt:Tick()
        ''')
        self.assertIn('order=1', self.ev("last('event=experimental_forward squads=')") or '')

    # --- 4: nothing else touches a forwarded unit --------------------------------

    def test_our_move_is_not_a_foreign_queue_and_the_unit_is_not_restaged(self):
        self.runlua('firstPair(); tickTo(160)')
        self.assertEqual(self.ev("table.getn(lines('release'))"), 0)
        self.assertEqual(self.ev("table.getn(lines('control_taken'))"), 0)
        self.assertEqual(self.ev('table.getn(g.units)'), 2); self.assertEqual(self.ev('table.getn(g2.units)'), 2)
        self.assertEqual(len(self.ev('moveCalls(4)')), 1, 'the pair was ordered again')
        self.assertEqual(self.ev('entryOf(101).phase'), 'held')
        self.assertIsNone(self.ev('entryOf(101).slot'))
        self.assertAlmostEqual(self.ev('s1[1].q[1].x'), 283.03, places=1, msg='the queue is still our Move')
        # Standing at the point with an empty queue is the same.
        self.runlua('for _,u in ipairs(s1) do drive(u) end; for _,u in ipairs(s2) do drive(u) end; tickTo(220)')
        self.assertEqual(self.ev("table.getn(lines('release'))"), 0)
        self.assertEqual(self.ev('table.getn(g.units)'), 2)
        self.assertEqual(len(self.ev('moveCalls(4)')), 1)

    def test_a_players_order_on_a_forwarded_unit_is_his(self):
        # Control OFF (v138): the unit leaves the squad with its player's order.
        self.runlua('''
          firstPair()
          rt.controlOn=false
          s1[1].q={{commandType=2,x=400,z=10}}
          tickTo(70)
        ''')
        self.assertIn('unit=101', self.ev("last('manual_or_foreign_release')") or '',
                      'a Move elsewhere is the player taking the unit')
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.assertEqual(self.ev("table.getn(lines('control_taken'))"), 0)

    def test_control_on_takes_a_forwarded_unit_back_to_a_cell(self):
        # Control ON (the harness default): the order is replaced and the unit
        # goes to a cell at the rally again, no longer forwarded.
        self.runlua('''
          firstPair()
          assert(rt:ControlEnabled())
          s1[1].q={{commandType=2,x=400,z=10}}
          tickTo(70)
        ''')
        self.assertIn('unit=101 source=foreign_queue', self.ev("last('control_taken')") or '')
        self.assertIsNone(self.ev('entryOf(101).forward'))
        self.assertEqual(self.ev('table.getn(g.units)'), 2)

    def test_switching_the_wave_off_releases_the_pair_from_where_it_stands(self):
        self.runlua('firstPair(); zone.wave=false; now=70; rt:Tick(); now=71; rt:Tick()')
        self.assertEqual(self.ev("table.getn(lines('experimental_hold_released'))"), 2)
        self.assertEqual(self.ev('g.sent'), 1); self.assertEqual(self.ev('g2.sent'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 0); self.assertEqual(self.ev('table.getn(g2.units)'), 0)
        self.assertEqual(self.ev('heldSquads()'), 0)

    def test_a_lost_leader_releases_the_pair_after_the_grace(self):
        self.runlua('firstPair(); qualifiedList={}; tickTo(230)')
        self.assertEqual(self.ev("table.getn(lines('experimental_hold_released'))"), 2)
        self.assertEqual(self.ev('table.getn(g.units)') + self.ev('table.getn(g2.units)'), 0)

    # --- 5: production ---------------------------------------------------------------

    PRODUCTION = '''
      root.q={}; root.paused=false; root.PSGNativeRepeat=false
      rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
      function root:GetNumBuildOrders() return table.getn(self.q) end
      handles={}; orders={}
      function IssueBuildFactory(units,bp,n)
        local handle={done=false,bp=bp,count=n}; table.insert(handles,handle)
        table.insert(orders,{bp=bp,count=n}); return handle
      end
      function IsCommandDone(handle) return handle.done end
      assert(rt:Action(1,'production_enable',{},nil,{groupId=g.id,expectedRevision=g.revision,nativeRepeat=false}).key=='production_started')
      now=10; rt:Tick()
      assert(table.getn(orders)==1 and orders[1].count==2,'the first order')
      a=build(root,101); b=build(root,102); handles[1].done=true
      now=40; rt:Tick(); park(a); park(b); now=44; rt:Tick()
      tickTo(80)
    '''

    def test_a_held_squad_does_not_cover_the_next_squads_deficit(self):
        self.runlua(self.PRODUCTION)
        self.assertEqual(self.ev('heldSquads()'), 1)
        self.assertEqual(self.ev('table.getn(orders)'), 2, 'the next squad was never ordered (game_28341001)')
        self.assertEqual(self.ev('orders[2].count'), 2)
        self.assertEqual(self.ev('g.production.status'), 'waiting_native')

    def test_v177_froze_the_factory_behind_its_held_squad(self):
        with patch.object(panel, 'MOD172', MOD177):
            harness = panel._runtime_harness()
        harness.lua.execute(self.SCENE)
        harness.lua.execute(self.PRODUCTION)
        self.assertEqual(harness.lua.eval('table.getn(orders)'), 1)
        self.assertEqual(harness.lua.eval('g.production.status'), 'waiting_squad')


class PanelTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD178):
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

    def test_the_wait_names_the_squads_sent_ahead(self):
        self.runlua('''
          local s=v172Snapshot()
          s.experimentalWave={identified=1,max=3,leaders=1,squads=4,take=5,reason='squads_forming',
            held=4,forwarded=4,kind='land',mixed=false,forming={{id=1,ready=4,total=10}}}
          Update({army=1,groups={},snapshot=s})
        ''')
        self.click('experimental')
        self.assertTrue(self.shown('ждут волны отрядов: 4 из 5'))
        self.assertTrue(self.shown('Уже отправлены к эксперименталу: 4 отр.'), 'the forwarded note is missing')
        self.runlua('''
          local s=v172Snapshot()
          s.experimentalWave={identified=1,max=3,leaders=1,squads=1,take=5,reason='squads_forming',
            held=1,forwarded=0,kind='land',mixed=false,forming={}}
          Update({army=1,groups={},snapshot=s})
        ''')
        self.assertFalse(self.shown('Уже отправлены'))

    def test_the_group_row_counts_the_squads_at_the_experimental(self):
        self.runlua('''
          Update({army=1,groups={{id=1,rootEntityId=10,rootBlueprintId='uel0001',status='running',
            factories={},assistants=0,squads=1,waveSquads=2,waveForwarded=1}},snapshot=v172Snapshot()})
        ''')
        self.click('groups')
        self.assertTrue(self.shown('Волна: ждут 2 отр., у экспериментала 1'))
        self.runlua('''
          Update({army=1,groups={{id=1,rootEntityId=10,rootBlueprintId='uel0001',status='running',
            factories={},assistants=0,squads=1,waveSquads=2,waveForwarded=0}},snapshot=v172Snapshot()})
        ''')
        self.assertTrue(self.shown('Волна: ждут 2 отр.'))
        self.assertFalse(self.shown('у экспериментала'))


if __name__ == '__main__':
    unittest.main()
