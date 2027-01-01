"""v193: the panel and the sim service work for the army the player switched to.

With cheats enabled a player switches to another army through the cheat menu
(``SetFocusArmy``): the client's focus army changes, the command source the sim
sees does not (FAF builds ``CommandSourceToArmyMap`` once from the Human
brains).  Until v192 every request went to ``GetCurrentCommandSourceArmy()``,
the service admitted Human armies only, and the tick failed every group of a
non-Human runtime with ``human_army_changed`` -- so the mod was dead for the
army on screen.

v193, after Supreme Commander Domain v71 (its ``GetRequestingArmy``):

* the panel names the army it looks at in every request (``focusArmy``), as a
  request, never as an authority;
* the sim hook asks the engine whether this command source may touch the named
  army -- ``OkayToMessWithArmy``: the own army, or cheats enabled -- and falls
  back to the command source otherwise, one log line per army admitted or
  refused;
* the service admits a non-Human army on the same engine answer
  (``CheatAuthorized``), marks its runtime ``cheat`` and keeps ticking it;
* the viewer projection (v136) already follows the focus, so the row of the
  focus army reaches the panel once its runtime exists.

The answer of ``OkayToMessWithArmy`` inside a callback is the same on every
client (the command source travels with the callback, cheats are a session
option), so the admission cannot diverge the runtimes.  Mock/Lupa checks, not a
native FAF playtest.
"""

import filecmp
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import test_v172_panel as panel
import test_v192_ui_summary as v192

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
MOD193 = ROOT / 'experiments/rally-193/PlatoonSquadGenerator'
MOD192 = ROOT / 'experiments/rally-192/PlatoonSquadGenerator'


def sim_harness():
    """The v172 runtime harness (real runtime and its modules) on rally-193, with service.lua loaded."""
    with patch.object(panel, 'MOD172', MOD193):
        h = panel._runtime_harness()
    h.lua.execute((MOD193 / 'lua/service.lua').read_text(encoding='utf-8'))
    h.runlua('''
      -- Army 2 is not Human (the harness default); its factory is root2.
      root2=make(20,true,2); template(root2)
      cheats=false; messCalls={}
      function OkayToMessWithArmy(army) table.insert(messCalls,army); return cheats end
      function lines(text)
        local out={}
        for _,l in ipairs(logs) do if string.find(l,text,1,true) then table.insert(out,l) end end
        return out
      end
      function count(text) return table.getn(lines(text)) end
      function row(army)
        local sync=Sync.SquadAssemblyPlaytest
        return sync and sync.armies and sync.armies[army] or nil
      end
      function runTicks(n)
        if not serviceThread then serviceThread=coroutine.create(threads[1]); assert(coroutine.resume(serviceThread)) end
        for _=1,n do now=now+10; assert(coroutine.resume(serviceThread)) end
      end
      -- A unit rolled off an army-2 factory belongs to army 2 (the fixture's build makes army-1 units).
      function build2(f,id)
        local u=make(id,false,2); u.pos={30,0,20}
        f:Event('start',u); f:Event('built',u)
        local rally=f.rally or (f.guard and f.guard.rally)
        if rally then u.q={{commandType=2,x=rally[1],y=rally[2],z=rally[3]}} end
        return u
      end
    ''')
    return h


def hook_harness():
    """The sim harness plus the real SimCallbacks hook, importing the harness runtime and service."""
    h = sim_harness()
    h.runlua('''
      __active_mods={{uid='platoon_squad_generator_193',location='/playtest'}}
      Callbacks={}; secureCalls=0; source=1
      function SecureUnits(units) secureCalls=secureCalls+1; return units end
      function import(path)
        if path=='/playtest/lua/service.lua' then return {Request=Request} end
        if path=='/playtest/lua/runtime.lua' then return {GetRuntime=function() return Runtime end} end
        if path=='/playtest/lua/probe.lua' then return {Run=function() return true end, isKnownCase=function() return true end} end
        if path=='/lua/simutils.lua' then return {GetCurrentCommandSourceArmy=function() return source end} end
        error(path)
      end
      function request(data,units) Callbacks.SquadAssemblyPlaytest(data,units or {}) end
    ''')
    h.lua.execute((MOD193 / 'hook/lua/SimCallbacks.lua').read_text(encoding='utf-8'))
    return h


def calls(h):
    return list(h.ev('messCalls').values())


def lines(h, text):
    return list(h.ev('lines("%s")' % text).values())


class SimHookTests(unittest.TestCase):
    """The hook resolves the army of a request: the named focus army when the engine allows it."""

    def setUp(self):
        self.h = hook_harness()

    def test_a_request_for_the_focus_army_goes_to_that_army_when_the_engine_allows_it(self):
        self.h.runlua("cheats=true; focus=2; PSGService136.NoteFocusArmyChanged(2,1); request({action='configure',focusArmy=2},{root2})")
        self.assertEqual(calls(self.h), [2, 2], 'asked once by the hook and once by the service')
        self.assertEqual(self.h.ev('row(2).army'), 2)
        self.assertEqual(self.h.ev('row(2).snapshot.state'), 'running')
        self.assertIsNone(self.h.ev('row(1)'), 'army 1 is no ally of army 2: not in the projection')
        self.assertEqual(lines(self.h, 'focus_army'), ['[PSG_PLAYTEST] focus_army army=2 source=1 status=admitted'])
        self.assertEqual(self.h.ev('count("request action=configure army=2")'), 1)
        self.assertEqual(self.h.ev('count("cheat_army army=2 runtime=created")'), 1)
        self.assertFalse(self.h.ev('ArmyBrains[2].Human'), 'nothing is rewritten on the brain')

    def test_a_second_request_for_the_same_army_logs_no_second_line(self):
        self.h.runlua("cheats=true; request({action='configure',focusArmy=2},{root2}); request({action='focus',focusArmy=2},{root2})")
        self.assertEqual(self.h.ev('count("focus_army")'), 1)
        self.assertEqual(self.h.ev('count("runtime=created")'), 1)

    def test_without_the_engines_consent_the_command_source_is_used_as_before(self):
        self.h.runlua("request({action='configure',focusArmy=2},{root2})")
        self.assertEqual(calls(self.h), [2])
        self.assertEqual(self.h.ev('row(1).army'), 1, 'the request went to the command source')
        self.assertIsNone(self.h.ev('row(2)'))
        self.assertEqual(lines(self.h, 'focus_army'), ['[PSG_PLAYTEST] focus_army army=2 source=1 status=refused'])
        self.h.runlua("request({action='focus',focusArmy=2},{root2})")
        self.assertEqual(self.h.ev('count("focus_army")'), 1, 'one refusal line per army')
        self.assertEqual(self.h.ev('count("cheat_army")'), 0)

    def test_an_admission_after_a_refusal_and_back_are_each_one_line(self):
        self.h.runlua("request({action='focus',focusArmy=2},{root2}); cheats=true; request({action='focus',focusArmy=2},{root2}); cheats=false; request({action='focus',focusArmy=2},{root2})")
        self.assertEqual(lines(self.h, 'focus_army'),
                         ['[PSG_PLAYTEST] focus_army army=2 source=1 status=refused',
                          '[PSG_PLAYTEST] focus_army army=2 source=1 status=admitted',
                          '[PSG_PLAYTEST] focus_army army=2 source=1 status=refused'])

    def test_the_own_army_named_costs_no_engine_call(self):
        self.h.runlua("cheats=true; request({action='configure',focusArmy=1},{root})")
        self.assertEqual(calls(self.h), [])
        self.assertEqual(self.h.ev('row(1).army'), 1)
        self.assertEqual(self.h.ev('count("focus_army")'), 0)

    def test_a_malformed_focus_army_is_ignored_without_an_engine_call(self):
        for value in ("'2'", '1.5', '0', '-1', 'nil', '0/0', '{}', 'true'):
            with self.subTest(value=value):
                self.h.runlua("messCalls={}; cheats=true; request({action='focus',focusArmy=%s},{root})" % value)
                self.assertEqual(calls(self.h), [])
                self.assertGreaterEqual(self.h.ev('count("request action=focus army=1")'), 1)
        self.assertIsNone(self.h.ev('row(2)'))

    def test_an_engine_check_that_fails_or_is_missing_is_a_refusal(self):
        self.h.runlua("function OkayToMessWithArmy(army) error('no such function') end; request({action='configure',focusArmy=2},{root2})")
        self.assertEqual(self.h.ev('row(1).army'), 1)
        self.assertIsNone(self.h.ev('row(2)'))
        self.h.runlua("OkayToMessWithArmy=nil; request({action='focus',focusArmy=2},{root2})")
        self.assertIsNone(self.h.ev('row(2)'))
        self.assertEqual(self.h.ev('count("request_failed")'), 0, 'a missing engine function never aborts the callback')

    def test_an_observer_without_the_engines_consent_is_still_rejected(self):
        self.h.runlua("source=nil; request({action='configure',focusArmy=2},{root2})")
        self.assertEqual(self.h.ev('count("request_rejected unauthorized_source")'), 1)
        self.assertIsNone(self.h.ev('Sync.SquadAssemblyPlaytest'))

    def test_an_observer_whom_the_engine_allows_drives_the_named_army(self):
        """Cheats on: the engine answers for the command source; the mod adds no rule of its own."""
        self.h.runlua("source=nil; cheats=true; focus=2; PSGService136.NoteFocusArmyChanged(2,-1); request({action='configure',focusArmy=2},{root2})")
        self.assertEqual(self.h.ev('row(2).army'), 2)
        self.assertEqual(lines(self.h, 'focus_army'), ['[PSG_PLAYTEST] focus_army army=2 source=nil status=admitted'])

    def test_the_order_hint_reaches_the_focus_armys_runtime(self):
        self.h.runlua("cheats=true; request({action='configure',focusArmy=2},{root2}); request({action='orderHint',focusArmy=2,ids={'20'},kind='Move'},{root2})")
        self.assertEqual(self.h.ev('count("request action=order_hint army=2")'), 1)
        self.assertEqual(self.h.ev('count("request action=order_hint army=1")'), 0)

    def test_another_human_army_is_admitted_on_the_same_engine_answer_only(self):
        """Without cheats a modified panel cannot reach a partner's runtime by naming it."""
        self.h.runlua("ArmyBrains[2].Human=true; psgTestAllies[2]={[1]=true}; focus=2; PSGService136.NoteFocusArmyChanged(2,1)")
        self.h.runlua("request({action='configure',focusArmy=2},{root2})")
        self.assertIsNone(self.h.ev('row(2)'))
        self.assertEqual(self.h.ev('row(1).army'), 1, 'the request went to the command source')
        self.h.runlua("cheats=true; request({action='configure',focusArmy=2},{root2})")
        self.assertEqual(self.h.ev('row(2).army'), 2)
        self.assertEqual(self.h.ev('row(2).snapshot.state'), 'running')
        self.assertEqual(self.h.ev('count("cheat_army")'), 0, 'a Human army is a Human runtime, not a cheat one')


class ServiceTests(unittest.TestCase):
    """The service admits a non-Human army on the engine's answer and keeps its runtime alive."""

    def setUp(self):
        self.h = sim_harness()

    def test_a_non_human_army_is_rejected_without_the_engine_function(self):
        self.h.runlua("OkayToMessWithArmy=nil; Request(Runtime,2,'configure',{root2})")
        self.assertEqual(self.h.ev('count("request_rejected unauthorized_source")'), 1)
        self.assertEqual(self.h.ev('table.getn(threads)'), 0)

    def test_the_engine_refusing_keeps_the_rejection(self):
        self.h.runlua("Request(Runtime,2,'configure',{root2})")
        self.assertEqual(calls(self.h), [2])
        self.assertEqual(self.h.ev('count("request_rejected unauthorized_source")'), 1)
        self.assertEqual(self.h.ev('table.getn(threads)'), 0)

    def test_a_human_army_is_never_asked_of_the_engine(self):
        self.h.runlua("Request(Runtime,1,'configure',{root})")
        self.assertEqual(calls(self.h), [])
        self.assertEqual(self.h.ev('row(1).army'), 1)
        self.assertEqual(self.h.ev('count("cheat_army")'), 0)

    def test_bad_sources_are_rejected_before_the_engine(self):
        for value in ('-1', '0', '1.5', "'2'", 'nil', '99'):
            with self.subTest(value=value):
                self.h.runlua("messCalls={}; cheats=true; Request(Runtime,%s,'configure',{root2})" % value)
                self.assertEqual(calls(self.h), [])
        self.assertEqual(self.h.ev('table.getn(threads)'), 0)

    def test_an_admitted_army_keeps_its_runtime_through_the_service_tick(self):
        self.h.runlua('''
          cheats=true; focus=2; PSGService136.NoteFocusArmyChanged(2,1)
          Request(Runtime,2,'configure',{root2})
          Request(Runtime,2,'rally',{},{50,0,50}); Request(Runtime,2,'move',{},{100,0,100})
          runTicks(8)
        ''')
        self.assertEqual(self.h.ev('row(2).snapshot.state'), 'running')
        self.assertEqual(self.h.ev('count("human_army_changed")'), 0)
        self.assertFalse(self.h.ev('ArmyBrains[2].Human'))
        self.assertEqual(self.h.ev('table.getn(threads)'), 1, 'one tick thread drives every runtime')

    def test_a_route_view_or_a_share_creates_the_cheat_runtime_the_same_way(self):
        for action, extra in (('route_view', '{value=true}'), ('map_visibility', '{value=true}')):
            with self.subTest(action=action):
                h = sim_harness()
                h.runlua("cheats=true; focus=2; PSGService136.NoteFocusArmyChanged(2,1); Request(Runtime,2,'%s',{},nil,%s)" % (action, extra))
                self.assertEqual(h.ev('count("cheat_army army=2 runtime=created")'), 1)
                h.runlua("Request(Runtime,2,'configure',{root2}); runTicks(6)")
                self.assertEqual(h.ev('row(2).snapshot.state'), 'running')
                self.assertEqual(h.ev('count("human_army_changed")'), 0)

    def test_a_targeted_revoke_from_the_cheat_army_reaches_the_named_runtime(self):
        self.h.runlua('''
          Request(Runtime,1,'configure',{root}); Request(Runtime,1,'map_visibility',{},nil,{value=true})
          cheats=true
          Request(Runtime,2,'map_visibility',{},nil,{value=false,army=1,revoke=true})
        ''')
        self.assertEqual(self.h.ev('row(1).mapVisibility'), False)
        self.assertEqual(self.h.ev('count("runtime=created")'), 0, 'a targeted revoke creates no runtime')

    def test_the_projection_follows_the_focus_to_the_admitted_army_and_back(self):
        self.h.runlua('''
          cheats=true
          Request(Runtime,1,'configure',{root})
          Request(Runtime,2,'configure',{root2})
        ''')
        self.assertEqual(self.h.ev('row(1).army'), 1)
        self.assertIsNone(self.h.ev('row(2)'), 'the viewer is army 1; army 2 is no ally')
        self.h.runlua("focus=2; PSGService136.NoteFocusArmyChanged(2,1)")
        self.assertEqual(self.h.ev('row(2).army'), 2)
        self.assertIsNotNone(self.h.ev('row(2).snapshot'), 'the full row, not the public one')
        self.assertIsNone(self.h.ev('row(1)'))
        self.h.runlua("psgTestAllies[2]={[1]=true}; PSGService136.NoteFocusArmyChanged(2,1)")
        self.assertIsNotNone(self.h.ev('row(1)'), 'an ally of the viewed army: the public row')
        self.assertIsNone(self.h.ev('row(1).snapshot'))
        self.h.runlua("focus=1; PSGService136.NoteFocusArmyChanged(1,2)")
        self.assertIsNotNone(self.h.ev('row(1).snapshot'))
        self.assertIsNone(self.h.ev('row(2)'))

    def test_the_cheat_runtime_issues_the_orders_of_the_mod_for_its_army(self):
        """The runtime of the admitted army behaves like any other: it drives the army's units."""
        self.h.runlua('''
          cheats=true; focus=2; PSGService136.NoteFocusArmyChanged(2,1)
          Request(Runtime,2,'configure',{root2})
          Request(Runtime,2,'rally',{},{50,0,50}); Request(Runtime,2,'move',{},{100,0,100})
          a=build2(root2,201); b=build2(root2,202)
          runTicks(2)
          for _=1,6 do
            for _,u in ipairs({a,b}) do u.pos={50,0,50}; u.q={} end
            runTicks(1)
          end
        ''')
        self.assertIn(self.h.ev('row(2).snapshot.reason'), ('waiting_units', 'dispatch_ready', 'no_route'))
        self.assertTrue(self.h.ev('table.getn(calls)>0'), 'orders were issued for army 2')
        self.assertTrue(self.h.ev('(function() for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do if u.army~=2 then return false end end end return true end)()'),
                        'every order went to units of army 2')


class PanelTests(unittest.TestCase):
    """Every request of the panel names the focus army; the panel reads the focus army's row."""

    def setUp(self):
        with patch.object(v192, 'MOD192', MOD193):
            self.h = v192.harness()
        self.h.runlua('''
          focusArmy=1
          function GetFocusArmy() return focusArmy end
          function lastSent() return sent[table.getn(sent)] end
          function payloadForArmy(army,snapshotId,tick)
            local payload=payloadFor(snapshotId,tick)
            local data=payload.armies[1]; payload.armies[1]=nil
            data.army=army; payload.armies[army]=data
            return payload
          end
          gameTick=100; sync(1,100)
        ''')

    def test_the_focus_line_and_its_callback_name_the_army(self):
        self.h.runlua("selected={selectionFactory(20)}; overlay:OnFrame(.4)")
        self.assertEqual(self.h.ev('lastSent().Args.focusArmy'), 1)
        self.assertEqual(v192.fields(self.h.ev('lastFocus()'))['army'], '1')
        keys = self.h.ev('''(function()
            local keys={}
            for k in pairs(lastSent().Args) do table.insert(keys,k) end
            table.sort(keys)
            return table.concat(keys,',')
          end)()''')
        self.assertEqual(keys, 'action,focusArmy')

    def test_after_the_switch_the_requests_name_the_new_army(self):
        self.h.runlua("focusArmy=5; Update(payloadForArmy(5,7,200)); selected={selectionFactory(20,5)}; overlay:OnFrame(.4)")
        self.assertEqual(self.h.ev('lastSent().Args.action'), 'focus')
        self.assertEqual(self.h.ev('lastSent().Args.focusArmy'), 5)
        self.assertEqual(v192.fields(self.h.ev('lastFocus()'))['army'], '5')
        self.assertEqual(v192.fields(self.h.ev('lastFocus()'))['source'], 'other', 'a unit of the viewed army is no foreign unit')
        # The factory of the open group (snapshot 7 -> entity 70) and the run switch: a command of army 5.
        self.h.runlua("selected={selectionFactory(70,5)}; overlay:OnFrame(.4); click(buttons['Автоотряды: вкл / выкл'])")
        self.assertEqual(self.h.ev('lastSent().Args.action'), 'power')
        self.assertEqual(self.h.ev('lastSent().Args.focusArmy'), 5)

    def test_the_panel_shows_the_row_of_the_army_it_looks_at(self):
        self.h.runlua("focusArmy=5; Update(payloadForArmy(5,7,200)); gameTick=600; seconds(2)")
        self.assertEqual(v192.fields(self.h.ev('lastSummary()'))['group'], '7')
        # A payload without the viewed army clears the panel; the partner row does not replace it.
        self.h.runlua("Update(payloadForArmy(1,3,300)); gameTick=3600; seconds(2)")
        self.assertEqual(v192.fields(self.h.ev('lastSummary()'))['group'], 'nil')

    def test_the_route_controls_name_the_focus_army(self):
        # Sharing is enabled for army 1 ...
        self.h.runlua("psgControl('share_routes'):OnClick()")
        self.assertEqual(self.h.ev('lastSent().Args.action'), 'map_visibility')
        self.assertEqual(self.h.ev('lastSent().Args.value'), True)
        self.assertEqual(self.h.ev('lastSent().Args.focusArmy'), 1)
        self.assertIsNone(self.h.ev('lastSent().Args.army'), 'enabling stays source-only')
        # ... the switch to army 5 revokes it for army 1, through the new focus army ...
        self.h.runlua("focusArmy=5; Update(payloadForArmy(5,7,200))")
        self.assertEqual(self.h.ev('lastSent().Args.action'), 'map_visibility')
        self.assertEqual(self.h.ev('lastSent().Args.value'), False)
        self.assertEqual(self.h.ev('lastSent().Args.revoke'), True)
        self.assertEqual(self.h.ev('lastSent().Args.army'), 1)
        self.assertEqual(self.h.ev('lastSent().Args.focusArmy'), 5)
        # ... and the route mode asks for the own rows of army 5.
        self.h.runlua("psgControl('route_visibility'):OnClick()")
        self.assertEqual(self.h.ev('lastSent().Args.action'), 'route_view')
        self.assertEqual(self.h.ev('lastSent().Args.value'), True)
        self.assertEqual(self.h.ev('lastSent().Args.focusArmy'), 5)

    def test_an_observer_names_no_army(self):
        self.h.runlua("focusArmy=-1; n=table.getn(sent); selected={selectionFactory(20)}; overlay:OnFrame(.4)")
        self.assertGreater(self.h.ev('table.getn(sent)'), self.h.ev('n'))
        self.assertEqual(self.h.ev('lastSent().Args.action'), 'focus')
        self.assertIsNone(self.h.ev('lastSent().Args.focusArmy'))
        self.assertEqual(v192.fields(self.h.ev('lastFocus()'))['army'], 'nil')


class OrderHintTests(unittest.TestCase):
    """The order hint of the panel names the focus army too (the wrapper of commandmode)."""

    def setUp(self):
        source = (MOD193 / 'lua/ui.lua').read_text(encoding='utf-8')
        helper = source.split('S.WithFocusArmy=function(args)', 1)[1].split('\nend\n', 1)[0]
        hook = source.split('local function InstallOrderHint()', 1)[1].split('\nfunction Create(metadata)', 1)[0]
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().PSGChainDiagnostics108 = self.lua.execute(
            (MOD193 / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        self.lua.execute('''
          table.getn=function(t) return #t end
          function callable(f) return type(f)=='function' end
          focusArmy=5
          function GetFocusArmy() return focusArmy end
          S={LedgerNote=function() end}
          cm={OnCommandIssued=function(cmd) return 42 end}
          function import(path) assert(path=='/lua/ui/game/commandmode.lua'); return cm end
          function unit(id) return {GetEntityId=function() return id end} end
          function GetSelectedUnits() return {unit(123)} end
          function SimCallback(data,selected) hint=data end
          function GameTick() return 4321 end
        ''')
        self.lua.execute('S.WithFocusArmy=function(args)' + helper + '\nend')
        self.lua.execute('local D=rawget(_G,"PSGChainDiagnostics108")\nlocal function InstallOrderHint()'
                         + hook + '\ninstall=InstallOrderHint')
        self.lua.execute('install()')

    def test_the_hint_names_the_focus_army(self):
        self.lua.execute("cm.OnCommandIssued({CommandType='Move',Clear=true,Units={unit(101)}})")
        self.assertEqual(self.lua.eval('hint.Args.action'), 'orderHint')
        self.assertEqual(self.lua.eval('hint.Args.focusArmy'), 5)
        self.assertEqual(self.lua.eval('hint.Args.kind'), 'Move')
        self.lua.execute("focusArmy=-1; cm.OnCommandIssued({CommandType='Move',Clear=true,Units={unit(101)}})")
        self.assertIsNone(self.lua.eval('hint.Args.focusArmy'))


class ShipmentTests(unittest.TestCase):
    """What v193 changes, and that nothing else moved."""

    def read(self, name, mod=MOD193):
        return (mod / name).read_text(encoding='utf-8')

    def test_the_version_is_193(self):
        info = self.read('mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_193"', info)
        self.assertIn('version = 193', info)
        self.assertIn("rawget(_G,'PSGComposition193')", self.read('lua/runtime.lua'))

    def test_the_sim_rules_are_v192_but_for_the_version_line(self):
        runtime = self.read('lua/runtime.lua')
        self.assertEqual(runtime.replace("rawget(_G,'PSGComposition193')", "rawget(_G,'PSGComposition192')"),
                         self.read('lua/runtime.lua', MOD192))
        for name in ('lua/sacu.lua', 'lua/experimental.lua', 'lua/localization.lua', 'lua/succession.lua',
                     'lua/composition.lua', 'lua/trajectory.lua', 'lua/heavy.lua', 'lua/map_markers.lua',
                     'lua/factory_counters.lua', 'lua/perf.lua', 'lua/chain_diagnostics.lua', 'lua/route_diagnostics.lua',
                     'hook/lua/SimSync.lua', 'hook/lua/UserSync.lua', 'hook/lua/ui/game/gamemain.lua'):
            self.assertTrue(filecmp.cmp(MOD193 / name, MOD192 / name, shallow=False), name)

    def test_the_hook_resolves_the_army_through_the_engine(self):
        hook = self.read('hook/lua/SimCallbacks.lua')
        self.assertIn('local function RequestArmy(data)', hook)
        self.assertIn('local source=simUtils.GetCurrentCommandSourceArmy()', hook)
        self.assertIn("local wanted=data.focusArmy", hook)
        self.assertIn('return OkayToMessWithArmy(wanted)', hook)
        self.assertIn("service.Request(Runtime,RequestArmy(data),'order_hint',SecureUnits(units) or {},data.point,data)", hook)
        self.assertIn("service.Request(Runtime,RequestArmy(data),data.action,SecureUnits(units) or {},data.point,data)", hook)
        self.assertNotIn('service.Request(Runtime,simUtils.GetCurrentCommandSourceArmy()', hook)
        # The units still come from SecureUnits, never from the panel.
        self.assertEqual(hook.count('SecureUnits(units)'), 3)
        self.assertNotIn('CheatsEnabled', hook, 'the engine logs a cheat attempt on every CheatsEnabled call')

    def test_the_service_admits_the_army_on_the_engine_answer_and_keeps_its_tick(self):
        service = self.read('lua/service.lua')
        self.assertIn('local function CheatAuthorized(source)', service)
        self.assertIn('return OkayToMessWithArmy(source)', service)
        self.assertIn('local function NewEntry(Runtime,army,cheat)', service)
        self.assertIn("cheat=cheat==true}", service)
        self.assertIn('if Authorized(army) or e.cheat then', service)
        self.assertIn("CheatAuthorized=D.Wrap('service.CheatAuthorized',CheatAuthorized)", service)
        self.assertEqual(service.count('NewEntry(Runtime,'), 4, 'the definition and the three creation sites')
        self.assertEqual(service.count('{rt=NewRuntime(Runtime,'), 1, 'no entry is built outside NewEntry')
        self.assertNotIn('CheatsEnabled', service)
        self.assertNotIn('ScenarioInfo.Options', service)
        # The Human rule itself is untouched.
        self.assertIn("    return ArmyBrains[source].Human==true\nend", service)

    def test_the_panel_names_the_army_in_every_request(self):
        ui = self.read('lua/ui.lua')
        self.assertIn('S.WithFocusArmy=function(args)', ui)
        self.assertEqual(ui.count('S.WithFocusArmy('), 5, 'Send, the order hint, the share, the revoke and the view')
        self.assertIn("    local args=S.WithFocusArmy(extra or {}); args.action=action; args.point=point", ui)
        self.assertIn("local args=S.WithFocusArmy({action='orderHint',ids=ids})", ui)
        self.assertIn("Args=S.WithFocusArmy({action='map_visibility',value=S.shareRoutes==true})", ui)
        self.assertIn("Args=S.WithFocusArmy({action='map_visibility',value=false,army=target,revoke=true})", ui)
        self.assertIn("Args=S.WithFocusArmy({action='route_view',value=value})", ui)
        self.assertIn("' army=' .. tostring(args.focusArmy)", ui)
        self.assertNotIn("Args={action=", ui, 'no request is built without the army')

    def test_the_panel_differs_from_v192_in_the_army_field_alone(self):
        before = self.read('lua/ui.lua', MOD192).splitlines()
        after = self.read('lua/ui.lua').splitlines()
        removed = [line for line in before if line not in after]
        inserted = [line for line in after if line not in before and not line.strip().startswith('--')]
        # The six request sites (Send, the order hint, the share, the revoke, the view, the send line).
        self.assertEqual(len(removed), 6, removed)
        for line in removed:
            self.assertTrue(any(candidate.replace('S.WithFocusArmy(', '').replace('})', '}').startswith(line.strip().replace('})', '}')[:40])
                                for candidate in (c.strip() for c in inserted)) or "' group='" in line, line)
        for line in inserted:
            self.assertTrue('WithFocusArmy' in line or 'focusArmy' in line or line.strip() in ('end', 'return args'), line)
        self.assertFalse([line for line in inserted if "T('" in line], 'no new caption')
        for name in ('CreateText', 'CreateButton', 'Bitmap(', 'Group('):
            self.assertNotIn(name, '\n'.join(inserted), name)

    def test_lua50_loads_the_changed_files_and_create_keeps_its_upvalues(self):
        import os
        import subprocess
        import check_lua51_upvalues as scanner
        lua50 = os.environ.get('LUA50')
        for name in ('lua/ui.lua', 'lua/service.lua', 'hook/lua/SimCallbacks.lua'):
            self.assertEqual(scanner.check_file(str(MOD193 / name)), [], name)
            if lua50:
                result = subprocess.run([lua50, '-e', "assert(loadfile('%s'))" % (MOD193 / name)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_readme_describes_the_switch(self):
        readme = self.read('README.md')
        self.assertIn('**За другую армию (читы).**', readme)
        self.assertIn('OkayToMessWithArmy', readme)
        self.assertIn('focus_army', readme)
        self.assertNotIn('исправлен', readme.lower())


if __name__ == '__main__':
    unittest.main()
