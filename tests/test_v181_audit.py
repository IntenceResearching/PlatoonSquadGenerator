"""Behaviour checks for the v181 candidate: the owner's decisions of 2026-12-30.

After game_28342505 the owner answered four questions.  What v181 does and what
is checked here:

1. **A cancelled build is ordered again, always.**  `build_cancelled` left the
   sticky table; ProductionTick drops the verdict on its next pass and orders
   the deficit.  (28342505: Salo's group 1 stood at 9/10 from tick 19588 to
   31162 behind one cancelled build.)
2. **A helper whose Assist merely fell off comes back by itself.**  A rally
   click on a selection that held the helper takes its Guard away; until v180
   that retired the helper for good (`helper_released player_order`), and the
   half-built unit went with it (the cancelled build of point 1).  v181 orders
   the Assist again (`helper_reassist`); only a helper the player gave other
   work to -- an Assist elsewhere, build orders of its own -- leaves.  Three
   losses within 600 ticks are the player's order after all.
3. **Several selected factories are one group.**  `configure` (the "add group"
   button) and `power` with several own factories: one kind (land, air or naval
   by the unit's categories), the main factory is an existing main among them
   or the highest tier with the smaller id, every other one is told to assist.
   Mixed kinds answer `mixed_factories`; two mains answer `several_groups`.
4. **Cells.**  A cell of another group at the same rally is not an obstacle
   any more; "no room" is said only for structures, water and the map edge.
   `unattributed_build` waits for the main factory's queue alone; a factory
   that drops orders is asked again after 300 ticks instead of never.
5. **Smaller decisions recorded earlier:** an attack-move or an attack is the
   player's order at the first click; a factory queue of Moves alone is a rally
   followed by a route.

These remain mock/Lupa checks under the engine's table-length semantics
(`tests/fa_lua.py`), not a native FAF playtest.
"""

import os
import re
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import fa_lua
import test_playtest_runtime as fixture
import test_v131_succession as model
import test_v172_panel as panel
import test_v179_audit as v179
import test_v127_grid as grid
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD181 = ROOT / 'experiments/rally-181/PlatoonSquadGenerator'
MOD180 = ROOT / 'experiments/rally-180/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')


def boot_model(case, mod=MOD181):
    """The v131 factory world (`test_v131_succession.ENGINE`) on an overlay."""
    with patch.object(v127, 'MOD127', mod), patch.object(model.boot, '__defaults__', (mod,)):
        model.boot(case)
    case.lua.execute('''
      -- The v131 world has no factory-queue clear; the engine's drops the Guard.
      function IssueClearFactoryCommands(units) for _,f in ipairs(units) do f.guard=nil; f.assist=nil end end
      function lines(needle)
        local out={}
        for _,line in ipairs(logs) do
          if string.find(tostring(line),needle,1,true) then out[table.getn(out)+1]=tostring(line) end
        end
        return out
      end
      function last(needle) local found=lines(needle); return found[table.getn(found)] end
      function act(name,units,data) local r=rt:Action(1,name,units or {},nil,data or {}); return r and r.key, r end
    ''')


class ModelCase(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        boot_model(self)

    def tearDown(self):
        try:
            self.runlua('''
              for _,o in ipairs(assists) do assert(o.f~=o.target,'a factory assists itself') end
              assert(dead==0,'calls on destroyed factories: '..dead..' '..tostring(deadAt))
              for _,x in ipairs(rt.groups) do assert(not x.fault,'fault '..tostring(x.fault)) end
            ''')
        finally:
            self.semantics.__exit__(None, None, None)


# ---------------------------------------------------------------------------
# 1. a cancelled build is ordered again
# ---------------------------------------------------------------------------

class CancelledBuildIsOrderedAgain(ModelCase):
    def test_a_build_the_main_factory_lost_is_a_deficit_not_a_stop(self):
        self.runlua(model.THREE + '''
          enable(g); runWork(2)
          assert(main.job,'the main factory builds')
          -- The player's click (or fire) ends the build: the engine reports the failure.
          local lost=main.job; main.job=nil; lost.Dead=true; main:Event('OnFailedToBuild')
          assert(g.production.blocked=='build_cancelled','the verdict is recorded first')
          assert(g.production.cancelled==1)
          assert(last('event=build_cancelled'),'no build_cancelled line')
          assert(string.find(last('event=build_cancelled'),'how=failed count=1',1,true))
          before=ordered('t3')
          run(2)
          assert(g.production.blocked==nil,'the verdict stayed: '..tostring(g.production.blocked))
        ''')
        # And the group finishes its squad without the player.
        self.runlua('''
          for i=1,60 do run(1); work(); if g.sent>0 then break end end
          assert(g.sent==1,'sent='..g.sent..' blocked='..tostring(g.production.blocked)..' status='..tostring(g.production.status))
        ''')

    def test_a_cancelled_build_leaves_the_ledger_at_once(self):
        self.runlua(model.THREE + '''
          enable(g); runWork(2)
          local lost=main.job; assert(g.production.active[lost],'the build is in the ledger')
          main.job=nil; lost.Dead=true; main:Event('OnFailedToBuild')
          assert(g.production.active[lost]==nil,'the lost unit is still active')
          assert(g.searchEvidence.starts[lost]==nil,'the rally search still waits for it')
        ''')

    def test_the_verdict_is_not_sticky(self):
        source = (MOD181 / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertIn("local STICKY = { unattributed_build=true }", source)
        self.assertNotIn("build_cancelled=true", source)
        self.assertIn("p.blocked=='build_lost' or p.blocked=='build_cancelled'", source)

    def test_v180_froze_the_group_on_a_cancelled_build(self):
        # The regression is real: the shipped v180 keeps the verdict for the match.
        boot_model(self, MOD180)
        self.runlua(model.THREE + '''
          enable(g); runWork(2)
          local lost=main.job; main.job=nil; lost.Dead=true; main:Event('OnFailedToBuild')
          for i=1,40 do run(1); work() end
          assert(g.production.blocked=='build_cancelled','v180: '..tostring(g.production.blocked))
          assert(g.sent==0)
        ''')

    def test_the_panel_text_says_that_the_deficit_is_ordered_again(self):
        source = (MOD181 / 'lua/localization.lua').read_text(encoding='utf-8')
        self.assertIn("prod_build_cancelled='стройка сорвана; недобор заказывается заново'", source)
        self.assertIn("prod_build_cancelled='build cancelled; the deficit is ordered again'", source)
        self.assertNotIn("prod_build_cancelled='остановлено", source)


# ---------------------------------------------------------------------------
# 2. a helper whose Assist fell off comes back
# ---------------------------------------------------------------------------

class HelperReassistTests(ModelCase):
    def test_a_bare_guard_loss_is_answered_with_a_new_assist(self):
        self.runlua(model.THREE + '''
          enable(g); runWork(3)
          a.guard=nil; run(1)
          assert(has(g,a),'the helper left the group')
          local line=last('event=helper_reassist')
          assert(line and string.find(line,'factory=120 main=100 loss=1',1,true),tostring(line))
          assert(not last('event=helper_released'),'helper_released was logged')
          run(1); assert(table.getn(assists)==1 and assists[1].f==a and assists[1].target==main,'no assist order')
          for i=1,6 do run(1); finish(a); begin(a) end
          assert(a.guard==main and not rt.bindings[a].joining,'the helper did not rejoin')
          assert(last('event=helper_joined'))
        ''')

    def test_the_half_built_unit_is_replaced_without_the_player(self):
        # game_28342505 tick 19588: the rally click took the helper's Guard and its
        # half-built unit at once.
        self.runlua(model.THREE + '''
          enable(g); runWork(3)
          local lost=a.job; a.job=nil; a.guard=nil
          if lost then lost.Dead=true; a:Event('OnFailedToBuild') end
          for i=1,60 do run(1); work(); if g.sent>0 then break end end
          assert(has(g,a),'the helper left'); assert(g.sent==1,'sent='..g.sent..' '..tostring(g.production.blocked))
        ''')

    def test_a_helper_sent_to_assist_someone_else_leaves(self):
        self.runlua(model.THREE + '''
          other=fac(200,300,200,3)
          a.guard=other; run(3)
          assert(not has(g,a) and a.guard==other and table.getn(assists)==0,'the player order was not respected')
          assert(last('event=helper_released') and string.find(last('event=helper_released'),'reason=player_order',1,true))
        ''')

    def test_a_helper_with_its_own_build_orders_leaves(self):
        self.runlua(model.THREE + '''
          table.insert(a.native,'tank'); a.guard=nil; run(3)
          assert(not has(g,a) and table.getn(assists)==0,'a factory the player gave orders to was called back')
        ''')

    def test_the_fourth_loss_within_the_window_is_the_players_order(self):
        self.runlua(model.THREE + '''
          for loss=1,3 do
            a.guard=nil; run(1)
            assert(has(g,a),'loss '..loss..': the helper left')
            run(1); a.assist=nil; a.guard=main; run(1)   -- the engine took the Assist
          end
          assert(table.getn(lines('event=helper_reassist'))==3)
          a.guard=nil; run(2)
          assert(not has(g,a),'the fourth loss did not count as the player order')
          assert(last('event=helper_reassist_given_up'))
          assert(string.find(last('event=helper_released'),'reason=player_order',1,true))
          run(10); assert(table.getn(lines('event=assist_ordered'))==3,'ordered again after giving up')
        ''')

    def test_losses_far_apart_are_each_answered(self):
        self.runlua(model.THREE + '''
          for loss=1,5 do
            a.guard=nil; run(1); assert(has(g,a),'loss '..loss)
            run(1); a.assist=nil; a.guard=main; run(1)
            now=now+700
          end
          assert(table.getn(lines('event=helper_reassist'))==5)
        ''')

    def test_an_upgrading_helper_is_not_reassisted(self):
        # The upgrade keeps the record out of HelperLeft's reassist branch; the
        # player's own upgrade after taking the helper away still ends outside the group.
        self.runlua('''
          main=fac(100,200,200,3); a=fac(120,220,200,2)
          g=group(main,'t3',6); a.guard=main; run(4); assert(has(g,a))
          upgradeStart(a,130); run(3); a.guard=nil; run(2)
          assert(not last('event=helper_reassist'),'an upgrading helper was called back')
          a=upgradeEnd(a); run(5)
          assert(table.getn(assists)==0)
        ''')

    def test_the_lost_main_factory_path_is_unchanged(self):
        # Succession still works: the helper follows the new main factory.
        self.runlua(model.THREE + '''
          kill(main); run(2)
          assert(g.root==b and table.getn(assists)==1 and assists[1].f==a and assists[1].target==b)
          run(3); assert(a.guard==b and not rt.bindings[a].joining)
        ''')


# ---------------------------------------------------------------------------
# 3. several selected factories are one group
# ---------------------------------------------------------------------------

class SelectionConfigureTests(ModelCase):
    def test_three_land_factories_become_one_group_with_two_helpers(self):
        self.runlua('''
          f1=fac(100,200,200,3); f2=fac(120,220,200,2); f3=fac(110,240,200,3)
          local key,r=act('configure',{f2,f1,f3})
          assert(key=='configured_many',tostring(key))
          g=rt.current[1]
          assert(g.root==f1,'the highest tier with the smaller id leads: '..tostring(g.root and g.root.id))
          assert(r.args[1]==g.id and r.args[2]==2,tostring(r.args[2]))
          assert(has(g,f2) and has(g,f3))
          assert(rt.bindings[f2].joining and rt.bindings[f3].joining,'the helpers are not joining')
          run(2)
          assert(table.getn(assists)==2,'assist orders: '..table.getn(assists))
          for _,o in ipairs(assists) do assert(o.target==f1) end
          run(3); assert(f2.guard==f1 and f3.guard==f1,'the engine did not take the assists')
          assert(not rt.bindings[f2].joining and not rt.bindings[f3].joining)
          local line=last('event=selection_configured')
          assert(line and string.find(line,'main=100 kind=land joined=2 skipped=0',1,true),tostring(line))
        ''')

    def test_the_same_tier_picks_the_smaller_id(self):
        self.runlua('''
          f1=fac(300,200,200,3); f2=fac(120,220,200,3)
          assert(act('configure',{f1,f2})=='configured_many')
          assert(rt.current[1].root==f2)
        ''')

    def test_an_existing_main_factory_among_the_selection_leads(self):
        self.runlua('''
          main=fac(100,200,200,3); g=group(main,'t3',4)
          f2=fac(50,220,200,3); f3=fac(60,240,200,3)
          local key,r=act('configure',{f3,main,f2})
          assert(key=='configured_many' and rt.current[1]==g,tostring(key))
          assert(g.root==main,'a smaller id replaced the group main factory')
          assert(has(g,f2) and has(g,f3) and r.args[2]==2)
        ''')

    def test_mixed_kinds_are_refused_with_the_kinds_named(self):
        self.runlua('''
          f1=fac(100,200,200,3); f2=fac(120,220,200,3); f2.air=true; f2.land=false
          local key,r=act('configure',{f1,f2})
          assert(key=='mixed_factories',tostring(key))
          assert(r.args[1]=='air, land',tostring(r.args[1]))
          assert(rt.current[1]==nil and table.getn(rt.groups)==0,'a group was made anyway')
        ''')

    def test_two_main_factories_are_refused(self):
        self.runlua('''
          m1=fac(100,200,200,3); g1=group(m1,'t3',4)
          m2=fac(120,300,200,3); g2=group(m2,'t3',4)
          assert(act('configure',{m1,m2})=='several_groups')
          assert(table.getn(rt.groups)==2 and g1.root==m1 and g2.root==m2 and not has(g1,m2) and not has(g2,m1))
        ''')

    def test_one_factory_and_no_factory_answer_as_before(self):
        self.runlua('''
          f1=fac(100,200,200,3)
          assert(act('configure',{f1})=='m05')
          assert(act('configure',{})=='m07')
          local u=make(900,false); assert(act('configure',{u})=='m07','a non-factory selection')
        ''')

    def test_a_helper_of_another_group_is_moved_by_the_newer_selection(self):
        self.runlua('''
          m1=fac(100,200,200,3); g1=group(m1,'t3',4); h=fac(120,220,200,3); h.guard=m1; run(4); assert(has(g1,h))
          m2=fac(130,300,200,3)
          assert(act('configure',{m2,h})=='configured_many')
          g2=rt.current[1]; assert(g2~=g1 and g2.root==m2)
          assert(has(g2,h) and not has(g1,h),'the helper stayed with the old group')
          assert(h.guard==nil,'the old Guard was not cleared')
          run(2); assert(assists[table.getn(assists)].target==m2)
        ''')

    def test_power_with_several_free_factories_makes_the_group(self):
        self.runlua('''
          f1=fac(100,200,200,3); f2=fac(120,220,200,3)
          assert(act('power',{f1,f2})=='configured_many')
          assert(rt.current[1].root==f1 and has(rt.current[1],f2))
        ''')

    def test_power_with_a_bound_factory_among_several_toggles_that_group(self):
        self.runlua('''
          main=fac(100,200,200,3); g=group(main,'t3',4); f2=fac(120,220,200,3)
          assert(act('power',{f2,main})=='paused' and g.paused)
          assert(act('power',{f2,main})=='started' and not g.paused)
          assert(not has(g,f2),'power must not add helpers')
        ''')

    def test_the_texts_exist_in_both_languages(self):
        source = (MOD181 / 'lua/localization.lua').read_text(encoding='utf-8')
        for key in ('mixed_factories', 'several_groups', 'configured_many'):
            self.assertEqual(len(re.findall(rf'\["{key}"\]=', source)), 2, key)
        self.assertIn('["m07"]="Выделите свой завод или несколько заводов одного типа."', source)
        self.assertIn('Factories of different kinds selected (%s)', source)

    def test_the_ui_sends_power_for_a_multi_selection(self):
        source = (MOD181 / 'lua/ui.lua').read_text(encoding='utf-8')
        self.assertIn("if table.getn(GetSelectedUnits() or {})>1 then Send('power'); return end", source)
        self.assertIn("key=='mixed_factories' or key=='several_groups'", source)


# ---------------------------------------------------------------------------
# 4. cells, unattributed builds, dropped requests
# ---------------------------------------------------------------------------

class SharedRallyCellsTests(grid.V127Case):
    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        with patch.object(v127, 'MOD127', MOD181):
            v127.boot(self)

    def tearDown(self):
        self.semantics.__exit__(None, None, None)

    def test_two_groups_with_one_rally_keep_their_cells_inside_the_square(self):
        self.runlua('''
          plan('tank',4); first=g
          other=make(20,true); template(other); other.pos={90,0,20}
          function other:CanBuild() return true end
          assert(rt:Configure(1,other)); g=rt.current[1]; assert(g~=first)
          g.retryIdleMoves=false; setup(); plan('tank',4)
          for i=1,4 do produce(root,'tank'); produce(other,'tank') end
          for i=1,3 do step(30) end
          assert(first.grid.outside==0,'first group outside='..tostring(first.grid.outside))
          assert(g.grid.outside==0,'second group outside='..tostring(g.grid.outside))
          local shared=0
          for _,a in ipairs(first.grid.slots) do for _,b in ipairs(g.grid.slots) do
            if math.abs(a.x-b.x)<2.9 and math.abs(a.z-b.z)<2.9 then shared=shared+1 end
          end end
          assert(shared>0,'the second square was pushed away')
        ''')

    def test_v180_pushed_the_second_square_out(self):
        # The owner's complaint: two groups on one rally and the second one "has no room".
        with patch.object(v127, 'MOD127', MOD180):
            v127.boot(self)
        self.runlua('''
          plan('tank',4); first=g
          other=make(20,true); template(other); other.pos={90,0,20}
          function other:CanBuild() return true end
          assert(rt:Configure(1,other)); g=rt.current[1]
          g.retryIdleMoves=false; setup(); plan('tank',4)
          for i=1,4 do produce(root,'tank'); produce(other,'tank') end
          for i=1,3 do step(30) end
          assert(first.grid.outside==0 and g.grid.outside==4,'v180: outside='..tostring(g.grid.outside))
        ''')

    def test_a_structure_still_pushes_a_cell_out(self):
        self.runlua('''
          plan('tank',4)
          building(70,50,50,6)
          for i=1,4 do produce(root,'tank') end
          step(30)
          assert(g.grid.outside>0,'the structure on the rally was ignored')
        ''')

    def test_the_text_names_the_causes_and_says_that_work_goes_on(self):
        source = (MOD181 / 'lua/localization.lua').read_text(encoding='utf-8')
        self.assertIn('Постройки, вода или край карты заняли часть квадрата: %d юн. встанут рядом с ним. Сбор и заказы идут', source)
        self.assertIn('Structures, water or the map edge took part of the square: %d units stand next to it. Assembly and orders go on', source)


class UnattributedBuildTests(ModelCase):
    def test_a_helpers_own_build_does_not_block_the_group(self):
        self.runlua(model.THREE + '''
          enable(g); runWork(1)
          -- The player queued a tank on helper a: it starts it on its own.
          table.insert(a.native,'tank'); a.job=nil; begin(a)
          assert(g.production.blocked~='unattributed_build','a helper build blocked the group: '..tostring(g.production.blocked))
          assert(last('event=unattributed_start') and string.find(last('event=unattributed_start'),'factory=120 bp=tank',1,true))
        ''')

    def test_a_players_build_on_the_main_factory_waits_for_that_queue_alone(self):
        self.runlua(model.THREE + '''
          enable(g); runWork(1)
          -- b keeps its own long queue; the main factory starts the player's tank.
          for i=1,5 do table.insert(b.native,'tank') end
          finish(main); table.insert(main.native,1,'tank'); begin(main)
          assert(g.production.blocked=='unattributed_build')
          assert(not last('event=unattributed_start'),'the main factory build was logged as a helper build')
          -- The player's tank is done and the main queue is empty: b's own orders
          -- (and b's queue) do not keep the verdict.
          finish(main); main.native={}
          assert(table.getn(b.native)==5)
          for i=1,4 do run(1) end
          assert(g.production.blocked==nil,'the main queue is quiet but the group waits for b: '..tostring(g.production.blocked))
        ''')


class DroppedRequestsTests(unittest.TestCase):
    """A factory that never starts the order is asked again -- bounded in rate, not in count."""

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        import test_v127_production as production
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        with patch.object(v127, 'MOD127', MOD181):
            production.QueueSettlementTests.setUp(self)

    def tearDown(self):
        self.semantics.__exit__(None, None, None)

    def test_after_three_drops_the_factory_is_asked_once_per_backoff(self):
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}) end
          for i=1,1000 do step(10) end
        ''')
        count = self.ev('table.getn(orders)')
        # v180 stopped at four asks for the rest of the match (test_v127_production
        # QueueSettlementTests.test_factory_that_never_starts_is_asked_a_bounded_number_of_times).
        self.assertGreater(count, 4, 'the group froze after three dropped requests')
        self.assertLessEqual(count, 4 + 10000 // 300 + 1, 'the retry is not paced')
        retries = self.ev("(function() local n=0 for _,l in ipairs(logs) do if string.find(tostring(l),'production_dropped_retry',1,true) then n=n+1 end end return n end)()")
        self.assertEqual(retries, count - 4)
        self.assertEqual(self.ev('g.production.blocked'), 'unknown_result')


# ---------------------------------------------------------------------------
# 5. attack clicks and routes of Moves
# ---------------------------------------------------------------------------

class AttackClickTests(unittest.TestCase):
    """One attack-move on held units is the player's order."""

    SCENE = v179.RuntimeTests.SCENE

    def harness(self, mod):
        with fa_lua.engine_length_semantics(), patch.object(panel, 'MOD172', mod):
            harness = panel._runtime_harness()
        lua = harness.lua
        lua.execute(self.SCENE)
        lua.execute('squad({101,102},30); now=35; rt:Tick(); logs={}; cleared={}')
        self.assertEqual(lua.eval('heldSquads()'), 1)
        return lua

    def test_one_aggressive_move_releases_the_held_squad(self):
        lua = self.harness(MOD181)
        lua.execute("click({101,102},'AggressiveMove',101); now=101; rt:Tick()")
        order = lua.eval("last('event=player_order ')")
        self.assertIsNotNone(order, 'one attack-move was not the player order')
        self.assertIn('player_order units=2 first=101 clicks=1 window=15 kind=AggressiveMove', order)
        self.assertEqual(lua.eval('table.getn(g.units)'), 0)
        lua.execute('tickTo(130)')
        self.assertEqual(lua.eval("table.getn(lines('control_taken'))"), 0, 'Control took the units back')
        self.assertIsNone(lua.eval('g.fault'))

    def test_attack_and_form_variants_count_too(self):
        for kind in ('Attack', 'FormAttack', 'FormAggressiveMove'):
            lua = self.harness(MOD181)
            lua.execute(f"click({{101,102}},'{kind}',101); now=101; rt:Tick()")
            self.assertIn(f'kind={kind}', lua.eval("last('event=player_order ')") or '', kind)

    def test_one_move_click_is_still_not_an_order(self):
        lua = self.harness(MOD181)
        lua.execute("click({101,102},'Move',101); now=101; rt:Tick()")
        self.assertIsNone(lua.eval("last('event=player_order ')"))
        self.assertEqual(lua.eval('table.getn(g.units)'), 2)

    def test_v180_took_the_units_back_after_one_attack_move(self):
        lua = self.harness(MOD180)
        lua.execute("click({101,102},'AggressiveMove',101); now=101; rt:Tick(); tickTo(130)")
        self.assertIsNone(lua.eval("last('event=player_order ')"))
        self.assertGreater(lua.eval("table.getn(lines('control_taken'))"), 0)


class MovesRouteTests(ModelCase):
    def observe(self, commands):
        self.runlua('''
          rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=g.revision,entityId=main.id,
            observedTick=now,status='ok',commands=%s})
        ''' % commands)

    def test_a_queue_of_moves_is_a_rally_and_a_route(self):
        self.runlua(model.THREE + "g.confirmedRoute=nil; g.confirmedKey=nil; g.confirmedTick=nil; g.route={}")
        self.observe("{{type='Move',ID=1,position=main.rally},{type='Move',ID=2,position={90,0,90}},{type='Move',ID=3,position={120,0,90}}}")
        self.runlua('''
          local route=rt:Route(g)
          assert(table.getn(route)==2,'route of '..table.getn(route))
          assert(route[1].action=='move' and route[1].position[1]==90 and route[2].position[1]==120)
          assert(last('event=native_route_moves_route'))
        ''')

    def test_a_single_move_is_still_only_the_rally(self):
        self.runlua(model.THREE + "g.confirmedRoute=nil; g.confirmedKey=nil; g.confirmedTick=nil; g.route={}")
        self.observe("{{type='Move',ID=1,position=main.rally}}")
        self.runlua('''
          assert(table.getn(rt:Route(g))==0)
          assert(last('event=native_route_rejected') and string.find(last('event=native_route_rejected'),'move_only',1,true))
        ''')

    def test_a_patrol_after_moves_still_starts_the_route_there(self):
        self.runlua(model.THREE + "g.confirmedRoute=nil; g.confirmedKey=nil; g.confirmedTick=nil; g.route={}")
        self.observe("{{type='Move',ID=1,position=main.rally},{type='Move',ID=2,position={90,0,90}},{type='Patrol',ID=3,position={120,0,90}}}")
        self.runlua('''
          local route=rt:Route(g)
          assert(table.getn(route)==1 and route[1].action=='patrol',tostring(table.getn(route)))
        ''')


class Lua50Tests(unittest.TestCase):
    @unittest.skipUnless(LUA50, 'set LUA50 to a stock Lua 5.0 executable')
    def test_every_changed_file_loads_in_lua_50(self):
        for name in ('runtime', 'succession', 'localization', 'ui'):
            path = MOD181 / 'lua' / f'{name}.lua'
            result = subprocess.run([LUA50, '-e', f'assert(loadfile("{path}"))'], capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, f'{name}: {result.stderr}')


if __name__ == '__main__':
    unittest.main()
