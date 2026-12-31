"""v191: the lone SACU leads a wave of two squads of the highest tier.

The owner's instruction after v190 (2026-12-31): «пусть САКУ объединяет два
отряда, только T3, желательно по той же схеме, что и ударный отряд с экспой».
What game_28348475 (v188, Fort Clarke) showed on the way: the experimental's
wave took a lone SACU as a squad and twelve T2 Blaze while the ten Harbingers
of the same group were next in the queue -- the wave of v177 matched by type
and never looked at the tier.

What is checked here, on the Lua model and in the playtest harness (a mock
world; not a native FAF playtest):

1. ``sacu.lua``: the tier of a blueprint and of a squad, the bar of a wave
   (the highest tier among the squads the running groups build; a plan of one
   unit sets none), the leader rule (one unit by plan, and a SACU);
2. a lone SACU of a quantum gate is held at its rally as a LEADER of the wave
   (``sacu_lead``), never dispatched alone, never released as an orphan; the
   gate goes on to its next one;
3. a full squad of the highest tier is held for it as for an experimental; a
   squad below the bar goes by its own route (``experimental_hold_skipped
   reason=tier``) -- the experimental's wave included;
4. with ``take`` squads held the SACU and all of them leave in one formation
   along the squads' route (``experimental_wave_issued … sacu=1``,
   ``sacu_wave``); the gate counts the SACU as sent;
5. the wave switched off releases the SACU by its own route; a SACU that died
   drops out of the leaders (``sacu_lead_lost``) and the squads it held are
   released after the grace; a gate whose plan is two SACUs builds a squad,
   not a leader;
6. the panel's snapshot and rows name the leaders, the bar and the waves.
"""

import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import test_v172_panel as panel
import test_v177_audit as v177


ROOT = Path(__file__).resolve().parents[1]
MOD191 = ROOT / 'experiments/rally-191/PlatoonSquadGenerator'
MOD190 = ROOT / 'experiments/rally-190/PlatoonSquadGenerator'


class SacuModelTests(unittest.TestCase):
    """The arithmetic of the rule, in sacu.lua."""

    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.model = self.lua.execute((MOD191 / 'lua/sacu.lua').read_text(encoding='utf-8'))
        self.lua.execute('''
          function bp(...)
            local hash={}
            for _,c in ipairs(arg) do hash[c]=true end
            return {CategoriesHash=hash}
          end
          T3=bp('MOBILE','LAND','TECH3'); T2=bp('MOBILE','LAND','TECH2'); T1=bp('MOBILE','LAND','TECH1')
          SACU=bp('MOBILE','LAND','SUBCOMMANDER'); BARE=bp('MOBILE','LAND')
        ''')

    def ev(self, text):
        return self.lua.execute('local M=... ' + text, self.model)

    def test_the_tier_of_a_blueprint_is_its_highest_tech_category(self):
        self.assertEqual(self.ev('return M.Tier(T3)'), 3)
        self.assertEqual(self.ev('return M.Tier(T2)'), 2)
        self.assertEqual(self.ev('return M.Tier(T1)'), 1)
        self.assertEqual(self.ev('return M.Tier(BARE)'), 1, 'no TECH category is T1, as in the engine')
        self.assertEqual(self.ev('return M.Tier(SACU)'), 3, 'a SACU is T3 whatever its categories say')
        self.assertEqual(self.ev("return M.Tier(bp('COMMAND'))"), 3)
        self.assertEqual(self.ev('return M.Tier(nil)'), 1)

    def test_the_tier_of_a_squad_is_the_highest_among_its_units(self):
        self.assertEqual(self.ev('return M.SquadTier({T1,T3,T2})'), 3)
        self.assertEqual(self.ev('return M.SquadTier({T1,T2})'), 2)
        self.assertEqual(self.ev('return M.SquadTier({})'), 0)
        self.assertEqual(self.ev('return M.SquadTier(nil)'), 0)

    def test_the_bar_is_the_highest_tier_the_groups_build(self):
        # The Fort Clarke rotation: T3 x10, T1 x12, T2 x12 -> the bar is 3.
        self.assertEqual(self.ev('return M.Bar({{tier=3,units=10},{tier=1,units=12},{tier=2,units=12}})'), 3)
        self.assertEqual(self.ev('return M.Bar({{tier=1,units=12},{tier=2,units=12}})'), 2)
        # A plan of one unit (the gate's own SACU) sets no bar.
        self.assertEqual(self.ev('return M.Bar({{tier=3,units=1},{tier=1,units=12}})'), 1)
        self.assertEqual(self.ev('return M.Bar({})'), 0)
        self.assertEqual(self.ev('return M.Bar(nil)'), 0)
        self.assertEqual(self.ev('return M.WAVE_TIER_MIN'), 0, 'the strict reading (3) is one constant away')
        self.assertEqual(self.ev('return M.SQUAD_MIN_UNITS'), 2)

    def test_below_the_bar(self):
        self.assertTrue(self.ev('return M.Below(2,3)'))
        self.assertTrue(self.ev('return M.Below(1,3)'))
        self.assertFalse(self.ev('return M.Below(3,3)'))
        self.assertFalse(self.ev('return M.Below(3,0)'))
        self.assertFalse(self.ev('return M.Below(nil,nil)'))

    def test_the_leader_is_one_sacu_by_plan(self):
        self.assertTrue(self.ev('return (M.Leader({{blueprint=SACU}},1))'))
        self.assertEqual(tuple(self.ev('return M.Leader({{blueprint=SACU}},2)')), (False, 'plan'))
        self.assertEqual(tuple(self.ev('return M.Leader({{blueprint=T3}},1)')), (False, 'not_sacu'))
        self.assertEqual(tuple(self.ev('return M.Leader({{blueprint=SACU},{blueprint=SACU}},1)')), (False, 'count'))
        self.assertEqual(tuple(self.ev('return M.Leader({},1)')), (False, 'count'))
        self.assertEqual(self.ev('return M.WAVE_KIND'), 'land')

    def test_the_v190_functions_are_still_there(self):
        for name in ('IsSac', 'Count', 'Alone', 'Choose', 'Reason', 'GetSacu'):
            self.assertEqual(self.ev(f"return type(M.{name})"), 'function', name)
        self.assertEqual(self.ev('return M.JOIN_RADIUS'), 40)


class WaveRuntimeTests(unittest.TestCase):
    """The gate, the land group and the wave -- in the v177 hold scene.

    ``g`` is the land group (factory 10, rally {50,0,50}, route {100,0,100} ->
    {120,0,120}); ``gg`` is the quantum gate (factory 20, rally {210,0,210},
    route {300,0,300}) with a plan of one SACU.  No experimental is identified
    unless a test says so.  ``tank`` is T3, ``t2`` is T2, ``t1`` is T1.
    """

    GATE_SCENE = '''
      qualifiedList={}
      rt.experimentalObjects={}
      __blueprints.tank={CategoriesHash={MOBILE=true,LAND=true,TECH3=true}}
      __blueprints.t2={CategoriesHash={MOBILE=true,LAND=true,TECH2=true}}
      __blueprints.t1={CategoriesHash={MOBILE=true,LAND=true,TECH1=true}}
      __blueprints.sacu={CategoriesHash={MOBILE=true,LAND=true,SUBCOMMANDER=true}}
      gate=make(20,true); gate.pos={200,0,200}
      function gate:CanBuild(bp) return bp=='sacu' end
      gate.q={{commandType=7,blueprintId='sacu'}}
      assert(rt:Configure(1,gate)); gg=rt.current[1]
      assert(gg~=g,'the gate did not get a group of its own')
      action('rally',{},{210,0,210}); action('move',{},{300,0,300})
      function entryIn(grp,id)
        for _,e in ipairs(grp.units) do if e.object.id==id then return e end end
        return nil
      end
      -- A SACU rolls off the gate and reaches its cell.
      function sacu(id,t0)
        local u=build(gate,id,'sacu')
        now=t0; rt:Tick()
        local e=findEntry(u); if e and e.slot then u.pos={e.slot.x,0,e.slot.z}; u.q={} end
        now=t0+4; rt:Tick()
        return u
      end
      -- A squad of the land group of the given blueprint.  After a plan change
      -- the held squad is laid out again first (grid_carried), so a unit may get
      -- its cell one pass later: the helper parks until every unit has one.
      function squadOf(bp,ids,t0)
        local made={}
        for i,id in ipairs(ids) do made[i]=build(root,id,bp) end
        now=t0; rt:Tick()
        for round=1,3 do
          local missing=false
          for _,u in ipairs(made) do
            local e=findEntry(u)
            if e and e.slot then park(u) else missing=true end
          end
          now=t0+4*round; rt:Tick()
          if not missing then break end
        end
        return made
      end
      function gateHeld() return table.getn(gg.waveSquads or {}) end
      -- The land group's rotation, as Fort Clarke had it: the first plan is the
      -- one being built, the second is next in the queue.
      function rotation(first,second)
        function root:CanBuild(bp) return true end
        local r=rt:SavePlans(g,{{items={{blueprint=first,count=2}},repeats=1},
          {items={{blueprint=second,count=2}},repeats=1}},true)
        assert(r.key=='plans_saved',r.key)
      end
      function waveMove(count,x)
        for _,c in ipairs(calls) do
          if c[1]=='move' and table.getn(c[2])==count and c[3][1]==x then
            local ids={}
            for i,u in ipairs(c[2]) do ids[i]=u.id end
            return table.concat(ids,',')
          end
        end
        return nil
      end
    '''

    def setUp(self):
        with patch.object(panel, 'MOD172', MOD191):
            self.harness = panel._runtime_harness()
        self.lua = self.harness.lua
        self.runlua(v177.RuntimeTests.HOLD_SCENE)
        self.runlua(self.GATE_SCENE)

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    # --- 2: the leader ------------------------------------------------------------

    def test_a_lone_sacu_is_held_as_a_leader_and_the_gate_builds_the_next(self):
        self.runlua('s=sacu(501,30)')
        line = self.ev("last('event=sacu_lead ')")
        self.assertIsNotNone(line, 'no sacu_lead line')
        self.assertIn('squad=1 unit=501 blueprint=sacu bar=3 take=2', line)
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 0, 'the SACU left by its own route')
        self.assertEqual(self.ev('gg.sent'), 0)
        self.assertEqual(self.ev('table.getn(gg.units)'), 1)
        self.assertEqual(self.ev('entryIn(gg,501).wave'), 1)
        self.assertEqual(self.ev('gateHeld()'), 1)
        self.assertTrue(self.ev('gg.waveSquads[1].sacuLead==true'))
        self.assertEqual(self.ev("tostring(gg.waveSquads[1].leader)..'/'..tostring(gg.waveSquads[1].units)"), 'sacu/1')
        self.assertEqual(self.ev('table.getn(rt:SacuLeaders())'), 1)
        leader = self.ev('rt:SacuLeaders()[1]')
        self.assertEqual((leader.id, leader.kind, leader.sacu, leader.idle, leader.reason), (501, 'land', True, True, 'sacu'))
        self.assertEqual(self.ev("table.getn(lines('sacu_walking'))"), 0, 'the v190 walk is gone')
        # The leader is nobody's squad: the wave sees a leader and no squads.
        self.runlua('now=40; rt:Tick()')
        self.assertIn('reason=no_squads', self.ev("last('experimental_wave_wait')") or '')
        progress = self.ev('rt:Snapshot(1).experimentalWave')
        self.assertEqual((progress.reason, progress.held), ('no_squads', 0))
        # The gate goes on: the next SACU reaches a cell of its own and stands as
        # a second leader beside the first (both lead the next wave).
        self.runlua('s2=sacu(502,60)')
        self.assertIn('squad=2 unit=502', self.ev("last('event=sacu_lead ')") or '')
        self.assertEqual(self.ev('gateHeld()'), 2)
        self.assertEqual(self.ev('table.getn(rt:SacuLeaders())'), 2)
        self.assertEqual(self.ev('table.getn(gg.units)'), 2)
        self.assertNotEqual(self.ev("entryIn(gg,501).slot.x..'/'..entryIn(gg,501).slot.z"),
                            self.ev("entryIn(gg,502).slot.x..'/'..entryIn(gg,502).slot.z"), 'two leaders share a cell')
        self.assertEqual(self.ev('gg.sent'), 0)

    def test_the_sacu_waits_for_its_squads_and_is_never_released_as_an_orphan(self):
        self.runlua('s=sacu(501,30); for t=35,400 do now=t; rt:Tick() end')
        self.assertEqual(self.ev('gateHeld()'), 1, 'the SACU was released')
        self.assertEqual(self.ev('gg.sent'), 0)
        self.assertEqual(self.ev("table.getn(lines('experimental_hold_released'))"), 0)
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 0)
        self.assertIsNone(self.ev('gg.waveOrphanSince'))

    def test_a_squad_of_the_highest_tier_is_held_for_the_sacu(self):
        self.runlua("s=sacu(501,30); logs={}; squadOf('tank',{101,102},60)")
        line = self.ev("last('event=experimental_hold ')")
        self.assertIsNotNone(line, 'the T3 squad was not held for the SACU')
        self.assertIn('kind=land leader=land mixed=false units=2 held_squads=1 take=2 tier=3 bar=3', line)
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 0)
        self.runlua('now=70; rt:Tick()')
        self.assertIn('reason=squads_forming held=1/2 kind=land', self.ev("last('experimental_wave_wait')") or '')

    def test_a_squad_below_the_bar_goes_by_its_own_route(self):
        # The land group builds T2 now with the T3 plan next in its queue.
        self.runlua("rotation('t2','tank'); s=sacu(501,30); logs={}; squadOf('t2',{201,202},60)")
        self.assertEqual(self.ev("table.getn(lines('event=experimental_hold '))"), 0, 'a T2 squad was held under a T3 bar')
        line = self.ev("last('experimental_hold_skipped')")
        self.assertIsNotNone(line)
        self.assertIn('reason=tier kind=land tier=2 bar=3', line)
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertGreater(self.ev('table.getn(dispatchCalls())'), 0)
        self.assertEqual(self.ev('table.getn(g.waveSquads or {})'), 0)
        # The SACU still stands as the leader.
        self.assertEqual(self.ev('gateHeld()'), 1)
        self.assertEqual(self.ev('gg.sent'), 0)

    def test_the_bar_is_the_highest_tier_the_land_groups_build_not_the_squad_at_hand(self):
        # The land group's plan is T3 tanks; the gate's plan of one SACU sets no bar.
        self.assertEqual(self.ev("rt:WaveTierBar('land')"), 3)
        self.assertEqual(self.ev("rt:WaveTierBar('air')"), 0)
        # A land group of T1 only lowers nothing while the T3 group runs.
        self.runlua('''
          t1f=make(30,true); t1f.pos={400,0,400}
          function t1f:CanBuild(bp) return bp=='t1' end
          t1f.q={{commandType=7,blueprintId='t1'},{commandType=7,blueprintId='t1'}}
          assert(rt:Configure(1,t1f)); g3=rt.current[1]
          action('rally',{},{410,0,410}); action('move',{},{500,0,500})
          now=10; rt:Tick()
        ''')
        self.assertEqual(self.ev("rt:WaveTierBar('land')"), 3)
        # The T3 group disabled: the bar is what is left.
        self.runlua("g.enabled=false; now=11; rt:Tick()")
        self.assertEqual(self.ev("rt:WaveTierBar('land')"), 1)
        self.assertEqual(self.ev("rt:SquadTierOf({'t1','t2','tank'})"), 3)
        self.assertEqual(self.ev("rt:SquadTierOf({'t1','t2'})"), 2)
        self.assertEqual(self.ev("rt:SquadTierOf({'sacu'})"), 3)

    # --- 4: the wave ----------------------------------------------------------------

    def test_the_sacu_and_two_squads_leave_in_one_formation_along_the_squads_route(self):
        self.runlua("s=sacu(501,30); squadOf('tank',{101,102},60); squadOf('tank',{103,104},90); now=95; rt:Tick()")
        line = self.ev("last('experimental_wave_issued')")
        self.assertIsNotNone(line, 'no wave left with the SACU and two held squads')
        self.assertIn('leaders=1 squads=2 units=5 steps=2 formation=AttackFormation kind=land mixed=false sacu=1', line)
        wave = self.ev("last('event=sacu_wave ')")
        self.assertIsNotNone(wave)
        self.assertIn('unit=501 squads=2 units=5', wave)
        self.assertEqual(self.ev('waveMove(5,100)'), '501,101,102,103,104', 'not one formation on the land route')
        self.assertIsNone(self.ev('waveMove(5,300)'), 'the wave took the gate route')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('table.getn(gg.units)'), 0)
        self.assertEqual(self.ev('g.sent'), 2)
        self.assertEqual(self.ev('gg.sent'), 1)
        self.assertEqual(self.ev('gateHeld()'), 0)
        self.assertEqual(self.ev('table.getn(g.waveSquads or {})'), 0)
        self.assertEqual(self.ev('table.getn(rt:SacuLeaders())'), 0)
        snapshot = self.ev('rt:Snapshot(1).sacu')
        self.assertEqual((snapshot.leaders, snapshot.waves, snapshot.bar), (0, 1, 3))

    def test_the_next_sacu_leads_the_next_wave(self):
        self.runlua('''
          s=sacu(501,30); squadOf('tank',{101,102},60); squadOf('tank',{103,104},90); now=95; rt:Tick()
          s2=sacu(502,120); squadOf('tank',{105,106},150); squadOf('tank',{107,108},180); now=185; rt:Tick()
        ''')
        self.assertEqual(self.ev("table.getn(lines('experimental_wave_issued'))"), 2)
        self.assertEqual(self.ev('waveMove(5,100)'), '501,101,102,103,104')
        self.assertEqual(self.ev('gg.sent'), 2)
        self.assertEqual(self.ev('g.sent'), 4)
        self.assertEqual(self.ev('rt:Snapshot(1).sacu.waves'), 2)

    def test_a_squad_held_first_waits_for_the_sacu(self):
        # The squads come before the SACU: with no leader they are not held at
        # all (v177); the squad after the SACU is.
        self.runlua("squadOf('tank',{101,102},30)")
        self.assertIn('reason=no_experimental', self.ev("last('experimental_hold_skipped')") or '')
        self.assertEqual(self.ev('g.sent'), 1)
        self.runlua("s=sacu(501,60); squadOf('tank',{103,104},90); squadOf('tank',{105,106},120); now=125; rt:Tick()")
        self.assertIn('sacu=1', self.ev("last('experimental_wave_issued')") or '')
        self.assertEqual(self.ev('waveMove(5,100)'), '501,103,104,105,106')

    def test_an_experimental_and_a_sacu_lead_the_wave_together(self):
        self.runlua('''
          qualifiedList={{id=777,idle=true,position={60,0,60},reason='idle',kind='land'}}
          rt.experimentalObjects={[777]=leader}
          s=sacu(501,30); squadOf('tank',{101,102},60); squadOf('tank',{103,104},90); now=95; rt:Tick()
        ''')
        line = self.ev("last('experimental_wave_issued')")
        self.assertIsNotNone(line)
        self.assertIn('leaders=2 squads=2 units=6', line)
        self.assertIn('sacu=1', line)
        self.assertEqual(self.ev('waveMove(6,100)'), '777,501,101,102,103,104')

    # --- 3: the experimental's wave and the bar -------------------------------------

    def test_the_experimentals_wave_skips_the_lower_tier_too(self):
        # game_28348475: a GC, twelve T2 Blaze ready, the Harbingers next in the
        # queue.  The T2 squad goes by its own route; the T3 squads make the wave.
        self.runlua('''
          qualifiedList={{id=777,idle=true,position={60,0,60},reason='idle',kind='land'}}
          rt.experimentalObjects={[777]=leader}
          rotation('t2','tank')
          squadOf('t2',{201,202},30)
        ''')
        self.assertIn('reason=tier kind=land tier=2 bar=3', self.ev("last('experimental_hold_skipped')") or '')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev("rt:WaveTierBar('land')"), 3)
        # The T2 squad left: the group is on its T3 plan now; the T3 squad is held,
        # the rotation comes back to T2 (by its own route again), then T3 -- the wave.
        self.assertEqual(self.ev('g.template[1].blueprint'), 'tank')
        self.runlua("logs={}; squadOf('tank',{101,102},60)")
        self.assertIn('tier=3 bar=3', self.ev("last('event=experimental_hold ')") or '')
        self.assertEqual(self.ev('g.template[1].blueprint'), 't2')
        self.runlua("squadOf('t2',{203,204},90)")
        self.assertEqual(self.ev('g.sent'), 2)
        self.assertEqual(self.ev('table.getn(g.waveSquads or {})'), 1, 'the held T3 squad was lost on the way')
        self.runlua("squadOf('tank',{103,104},120); now=125; rt:Tick()")
        self.assertIn('leaders=1 squads=2 units=5', self.ev("last('experimental_wave_issued')") or '')
        self.assertEqual(self.ev('waveMove(5,100)'), '777,101,102,103,104')
        # The refusal is said once per change (E-19), not once per squad.
        self.assertEqual(self.ev("table.getn(lines('reason=tier'))"), 1)

    def test_without_a_higher_plan_the_wave_takes_what_is_built(self):
        # The land group builds T1 only: the bar is 1 and the T1 squads go with the GC.
        self.runlua('''
          qualifiedList={{id=777,idle=true,position={60,0,60},reason='idle',kind='land'}}
          rt.experimentalObjects={[777]=leader}
          __blueprints.tank={CategoriesHash={MOBILE=true,LAND=true,TECH1=true}}
          squadOf('tank',{101,102},30)
        ''')
        self.assertIn('tier=1 bar=1', self.ev("last('event=experimental_hold ')") or '')
        self.assertEqual(self.ev('g.sent'), 0)

    def test_a_squad_held_under_a_lower_bar_is_released_when_the_bar_rises(self):
        self.runlua('''
          qualifiedList={{id=777,idle=true,position={60,0,60},reason='idle',kind='land'}}
          rt.experimentalObjects={[777]=leader}
          __blueprints.tank={CategoriesHash={MOBILE=true,LAND=true,TECH1=true}}
          squadOf('tank',{101,102},30)
          -- A T3 group is enabled: the bar is 3 now, the held T1 squad is below it.
          t3f=make(30,true); t3f.pos={400,0,400}
          function t3f:CanBuild(bp) return bp=='t3' end
          __blueprints.t3={CategoriesHash={MOBILE=true,LAND=true,TECH3=true}}
          t3f.q={{commandType=7,blueprintId='t3'},{commandType=7,blueprintId='t3'}}
          assert(rt:Configure(1,t3f)); g3=rt.current[1]
          action('rally',{},{410,0,410}); action('move',{},{500,0,500})
          for t=35,183 do now=t; rt:Tick() end
        ''')
        self.assertEqual(self.ev("rt:WaveTierBar('land')"), 3)
        self.assertEqual(self.ev('table.getn(g.waveSquads or {})'), 1, 'released before the grace ran out')
        self.runlua('for t=184,190 do now=t; rt:Tick() end')
        line = self.ev("last('experimental_hold_released')")
        self.assertIsNotNone(line, 'the squad under the new bar was never released')
        self.assertIn('squad=1 reason=tier units=2 kind=land held_squads=0', line)
        self.assertEqual(self.ev('g.sent'), 1)
        # And the wave's plan did not offer it in the meantime.
        self.assertEqual(self.ev("table.getn(lines('experimental_wave_issued'))"), 0)

    # --- 5: the release and the edges ----------------------------------------------

    def test_the_wave_switched_off_releases_the_sacu_by_its_own_route(self):
        self.runlua('s=sacu(501,30); zone.wave=false; now=35; rt:Tick()')
        line = self.ev("last('experimental_hold_released')")
        self.assertIsNotNone(line)
        self.assertIn('squad=1 reason=wave_off units=1 kind=land held_squads=0 leader=sacu', line)
        self.assertEqual(self.ev('gg.sent'), 1)
        self.assertEqual(self.ev('gateHeld()'), 0)
        self.assertEqual(self.ev('table.getn(gg.units)'), 0)
        self.assertEqual(self.ev('''
          (function()
            for _,c in ipairs(calls) do
              if c[1]=='move' and table.getn(c[2])==1 and c[2][1].id==501 and c[3][1]==300 then return true end
            end
            return false
          end)()
        '''), True, 'the SACU did not go by the gate route')
        # With the wave off the next SACU is not held at all.
        self.runlua('logs={}; s2=sacu(502,60)')
        self.assertEqual(self.ev('gg.sent'), 2)
        self.assertEqual(self.ev("table.getn(lines('event=sacu_lead '))"), 0)
        self.assertEqual(self.ev("table.getn(lines('sacu_lead_skipped'))"), 0, 'wave_off is silent, as for a squad')

    def test_a_dead_sacu_drops_out_and_its_squad_is_released_after_the_grace(self):
        self.runlua("s=sacu(501,30); squadOf('tank',{101,102},60); s.Dead=true; for t=65,100 do now=t; rt:Tick() end")
        lost = self.ev("last('sacu_lead_lost')")
        self.assertIsNotNone(lost, 'the dead leader was kept')
        self.assertIn('count=1 held_squads=0', lost)
        self.assertEqual(self.ev('gateHeld()'), 0)
        self.assertEqual(self.ev('table.getn(rt:SacuLeaders())'), 0)
        self.assertEqual(self.ev('table.getn(g.waveSquads or {})'), 1, 'released before the grace ran out')
        self.runlua('for t=101,230 do now=t; rt:Tick() end')
        line = self.ev("last('experimental_hold_released')")
        self.assertIsNotNone(line, 'the orphaned squad was never released')
        self.assertIn('reason=no_leader units=2 kind=land', line)
        self.assertEqual(self.ev('g.sent'), 1)

    def test_a_gate_that_builds_two_sacus_builds_a_squad_not_a_leader(self):
        self.runlua('''
          gate.q={{commandType=7,blueprintId='sacu'},{commandType=7,blueprintId='sacu'}}
          rt:AssignRoot(gg,gate)
          gg.template={{blueprint='sacu',count=2}}; gg.required={sacu=2}
          gg.plans={{items={{blueprint='sacu',count=2}},repeats=1,formation='GrowthFormation'}}
          sacu(501,30); sacu(502,60)
        ''')
        self.assertEqual(self.ev("table.getn(lines('event=sacu_lead '))"), 0, 'a squad of two SACUs was taken for a leader')
        self.assertEqual(self.ev('table.getn(rt:SacuLeaders())'), 0)
        # Without a leader the squad of two goes by its own route, as any squad.
        self.assertIn('reason=no_experimental kind=land tier=3', self.ev("last('experimental_hold_skipped')") or '')
        self.assertEqual(self.ev('gg.sent'), 1)

    def test_a_lone_unit_that_is_not_a_sacu_is_a_squad_of_one_as_before(self):
        self.runlua('''
          gate.q={{commandType=7,blueprintId='t1'}}
          function gate:CanBuild(bp) return bp=='t1' end
          rt:AssignRoot(gg,gate)
          gg.template={{blueprint='t1',count=1}}; gg.required={t1=1}
          gg.plans={{items={{blueprint='t1',count=1}},repeats=1,formation='GrowthFormation'}}
          local u=build(gate,601,'t1'); now=30; rt:Tick()
          local e=findEntry(u); if e and e.slot then u.pos={e.slot.x,0,e.slot.z}; u.q={} end
          now=34; rt:Tick()
        ''')
        self.assertEqual(self.ev("table.getn(lines('event=sacu_lead '))"), 0)
        self.assertIn('reason=not_sacu blueprint=t1', self.ev("last('sacu_lead_skipped')") or '')
        self.assertEqual(self.ev('gg.sent'), 1)

    def test_the_last_sacu_of_a_finite_list_is_not_held(self):
        self.runlua('gg.cycleList=false; s=sacu(501,30)')
        self.assertIn('reason=last_squad', self.ev("last('sacu_lead_skipped')") or '')
        self.assertEqual(self.ev('gg.sent'), 1)
        self.assertEqual(self.ev('gateHeld()'), 0)

    # --- 6: the panel's data --------------------------------------------------------

    def test_the_snapshot_names_the_leaders_the_bar_and_the_waves(self):
        self.runlua('s=sacu(501,30)')
        snapshot = self.ev('rt:Snapshot(1).sacu')
        self.assertEqual((snapshot.leaders, snapshot.bar, snapshot.waves), (1, 3, 0))
        self.assertEqual(self.ev('rt:Groups(1)[2].waveSquads'), 1, 'the gate row does not count its leader')
        metrics = self.ev('rt:Metrics(gg)')
        self.assertEqual((metrics.waveSquads, metrics.waveHeld), (1, 1))


class PanelTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD191):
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

    def test_the_zone_page_names_the_sacu_leaders_and_the_bar(self):
        self.runlua('''
          local s=v172Snapshot()
          s.experimentalZone=s.experimentalZone or {}
          s.experimentalZone.wave=true
          s.sacu={leaders=1,bar=3,waves=2}
          Update({army=1,groups={},snapshot=s})
        ''')
        self.click('experimental')
        self.assertTrue(self.shown('САКУ во главе волны: ждут отряды 1, ушли с волной 2'), 'the SACU row is missing')
        self.assertTrue(self.shown('наземные сейчас — T3'), 'the bar row is missing')

    def test_without_sacus_and_without_a_bar_the_rows_stay_out(self):
        self.runlua('''
          local s=v172Snapshot()
          s.experimentalZone=s.experimentalZone or {}
          s.experimentalZone.wave=true
          s.sacu={leaders=0,bar=0,waves=0}
          Update({army=1,groups={},snapshot=s})
        ''')
        self.click('experimental')
        self.assertFalse(self.shown('САКУ во главе волны'))
        self.assertFalse(self.shown('Волна берёт отряды только высшего тира'))

    def test_the_bar_row_is_silent_while_the_wave_is_off(self):
        self.runlua('''
          local s=v172Snapshot()
          s.experimentalZone=s.experimentalZone or {}
          s.experimentalZone.wave=false
          s.sacu={leaders=0,bar=3,waves=0}
          Update({army=1,groups={},snapshot=s})
        ''')
        self.click('experimental')
        self.assertFalse(self.shown('Волна берёт отряды только высшего тира'))

    def test_the_wait_texts_name_the_sacu_as_a_leader(self):
        text = (MOD191 / 'lua/localization.lua').read_text(encoding='utf-8')
        for key in ('trajectory_sacu_row', 'trajectory_wave_bar', 'trajectory_wave_no_experimental',
                    'trajectory_wave_no_squads', 'trajectory_wave_squads_forming'):
            for language in ('L.ru.', 'L.en.'):
                self.assertEqual(text.count(f'{language}{key}='), 1, language + key)
        self.assertIn("L.ru.trajectory_wave_no_squads='Лидер есть (экспериментал или САКУ)", text)
        self.assertIn("L.ru.trajectory_wave_no_experimental='Плана нет: ни опознанного экспериментала, ни САКУ у ралли", text)
        self.assertNotIn("L.ru.trajectory_sacu_row='САКУ: влилось", text)


class SourceTests(unittest.TestCase):
    """What v191 changed, read from the overlay."""

    def setUp(self):
        self.runtime = (MOD191 / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.before = (MOD190 / 'lua/runtime.lua').read_text(encoding='utf-8')

    def test_the_overlay_is_v191(self):
        info = (MOD191 / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_191"', info)
        self.assertIn('version = 191', info)
        self.assertIn("rawget(_G,'PSGComposition191')", self.runtime)
        self.assertNotIn('PSGComposition190', self.runtime)

    def test_what_differs_from_v190(self):
        import filecmp
        changed = []
        for path in sorted(MOD191.rglob('*')):
            if path.is_file():
                name = path.relative_to(MOD191).as_posix()
                if not filecmp.cmp(path, MOD190 / name, shallow=False):
                    changed.append(name)
        self.assertEqual(changed, ['README.md', 'lua/localization.lua', 'lua/runtime.lua',
                                   'lua/sacu.lua', 'lua/ui.lua', 'mod_info.lua'])

    def test_the_v190_walk_is_gone(self):
        for gone in ('function Methods:TickSacu(g)', 'function Methods:SacuTarget(g)',
                     'function Methods:SacuReconcile(g)', 'if self:TickSacu(g) then return end',
                     "assemblyLog(g,'sacu_walking'", "assemblyLog(g,'sacu_joined'", 'sacuExtra', 'sacuManual',
                     'sacuGaveUp', 'sacuMoving'):
            self.assertNotIn(gone, self.runtime, gone)
            self.assertIn(gone, self.before, gone + ' was not in v190 either')

    def test_the_leader_and_the_bar_are_in_the_runtime(self):
        for name in ('function Methods:SquadTierOf(blueprints)', 'function Methods:WaveTierBar(kind)',
                     'function Methods:SacuLeaders()', 'function Methods:WaveLeaders(qualified)',
                     'function Methods:LeaderObject(leader)', 'function Methods:SacuLeaderOf(g,chosen)',
                     'function Methods:SacuLead(g,entry)', 'function Methods:SacuDepart(leader,squads,units)',
                     'function Methods:WaveHoldDecision(kind,tier)',
                     "local ok,word,mixed=EXPERIMENTAL.Holds(self:WaveLeaders(),kind,self:WaveFactories())",
                     "return false,'tier',false,bar",
                     'local leaderEntry,leaderWhy,loneEntry=self:SacuLeaderOf(g,chosen)',
                     'if leaderEntry then return self:SacuLead(g,leaderEntry) end',
                     'local hold,word,mixed,bar=self:WaveHoldDecision(kind,tier)',
                     "match=EXPERIMENTAL.Match(everybody,batches,self:WaveFactories(),zone.take)",
                     'local u=self:LeaderObject(leader)',
                     'self:SacuDepart(leader,table.getn(groups),table.getn(objects))',
                     "if not item.sacuLead then",
                     "why=(word=='tier') and 'tier' or 'no_leader'",
                     "leader='sacu',mixed=false,plan=g.planIndex,sacuLead=true,",
                     "assemblyLog(g,'sacu_lead','squad='", "assemblyLog(g,'sacu_wave','unit='",
                     "assemblyLog(g,'sacu_lead_lost','count='", "assemblyLog(g,'sacu_lead_skipped','reason='",
                     'return {leaders=leaders,bar=self:WaveTierBar(SACU.WAVE_KIND or \'land\'),waves=self.sacuWaves or 0}',
                     'out.sacu=self:SacuSnapshot()'):
            self.assertIn(name, self.runtime, name)
        self.assertEqual(self.runtime.count('self.experimentalObjects and self.experimentalObjects[leader.id]'), 1,
                         'a leader is read through LeaderObject alone')
        self.assertEqual(self.before.count('self.experimentalObjects and self.experimentalObjects[leader.id]'), 2)
        # Lua 5.0 (M-7): the helpers stand before the methods that read them.
        self.assertLess(self.runtime.index('local function sacuSkip(g,why,detail)'),
                        self.runtime.index('function Methods:WaveHold(g,chosen,selected)'))
        self.assertLess(self.runtime.index('local function sacuPlanTotal(g)'),
                        self.runtime.index('function Methods:SacuLeaderOf(g,chosen)'))

    def test_the_stub_without_the_module_is_the_v177_wave(self):
        self.assertIn("SACU={JOIN_RADIUS=40,WAVE_KIND='land',IsSac=function() return false end", self.runtime)
        for guard in ("if type(SACU.SquadTier)~='function' then return 0 end",
                      "local bar=type(SACU.Bar)=='function' and SACU.Bar(plans) or 0",
                      "if type(SACU.Leader)~='function' then return nil,'module' end",
                      "if tier~=nil and type(SACU.Below)=='function' and SACU.Below(tier,bar) then"):
            self.assertIn(guard, self.runtime, guard)

    def test_the_panel_reads_the_new_snapshot(self):
        ui = (MOD191 / 'lua/ui.lua').read_text(encoding='utf-8')
        self.assertIn("if zone.wave~=false and (tonumber(sacu.bar) or 0)>0 then", ui)
        self.assertIn("zoneRows[table.getn(zoneRows)+1]=T('trajectory_wave_bar',{tostring(sacu.bar)})", ui)
        self.assertIn("{tostring(sacu.leaders or 0),tostring(sacu.waves or 0)})", ui)
        self.assertNotIn('sacu.joined', ui)
        self.assertNotIn('sacu.walking', ui)

    def test_the_manual_tells_the_rule(self):
        readme = (MOD191 / 'README.md').read_text(encoding='utf-8')
        for phrase in ('он становится ведущим волны, как', 'Волна берёт только отряды высшего тира',
                       '**Только высший тир.**', '`sacu_lead`', 'reason=tier'):
            self.assertIn(phrase, readme, phrase)
        self.assertNotIn('сам идёт к ближайшему отряду', readme)
        for banned in ('исправлен', 'fix'):
            self.assertNotIn(banned, readme.lower(), banned)

    def test_no_preset_word(self):
        for name in ('sacu.lua', 'ui.lua', 'experimental.lua', 'runtime.lua', 'localization.lua'):
            self.assertNotIn('preset', (MOD191 / 'lua' / name).read_text(encoding='utf-8').lower(), name)


if __name__ == '__main__':
    unittest.main()
