"""v192: the panel's ledger and its `ui_summary` line (audit of game 28353737).

The match (v191, coop Dawn) left the owner's client with 263 `send action=focus`
lines against the partner's 51 in twenty minutes and a process heap that grew
by 480 MiB in the same window; the UI figures of [PSG_PERF] had stopped at the
report cap twelve minutes in.  The focus line itself said nothing (`group=nil
draft=N selected=nil request=nil` every time) because the selection travels to
the sim as the callback's unit list, not as an argument.

v192 adds no behaviour.  It adds:

* `entity=` and `source=` to every focus line -- `same` (a factory of the
  group that is current already: the sim changes nothing), `other` (a factory
  of another group), `unit`, `foreign`, `hidden` (sent during a cinematic);
* one `ui_summary` line per five minutes of GAME time, from the first minute
  on, without the [PSG_PERF] cap: panel visibility, the focus sources, the
  sends, syncs, repaints, map updates and full layer clears of the interval,
  the objects the panel and its two layers created and destroyed
  (created/destroyed/alive), the OnFrame subscriptions alive, and the UI Lua
  heap as `gcinfo()` reports it, with no collection forced.

These tests run the real panel in the v172 UI harness against rally-192.
"""

import filecmp
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import test_playtest_integration as integration
import test_v172_panel as v172

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
MOD192 = ROOT / 'experiments/rally-192/PlatoonSquadGenerator'
MOD191 = ROOT / 'experiments/rally-191/PlatoonSquadGenerator'


def harness():
    """The v172 UI harness (real ui.lua, mocked Maui) on the v192 overlay."""
    with patch.object(v172, 'MOD172', MOD192):
        h = v172._ui_harness()
    h.runlua('''
      -- The harness gives the panel a game clock only when a test says so.
      gameTick=nil
      function GameTick() if gameTick==nil then error('no clock') end return gameTick end
      function payloadFor(snapshotId,tick)
        local snapshot=v172Snapshot()
        snapshot.id=snapshotId; snapshot.entityId=snapshotId*10; snapshot.tick=tick
        return {armies={[1]={army=1,snapshot=snapshot,counters={},
          groups={{id=1,rootEntityId=10,rootBlueprintId='ueb0101',status='running',factories={{entityId=10,blueprintId='ueb0101',role='root'}},
                   rally={100,0,100},circle=20},
                  {id=2,rootEntityId=20,rootBlueprintId='ueb0101',status='running',factories={{entityId=20,blueprintId='ueb0101',role='root'}},
                   rally={200,0,200},circle=20}}}},tick=tick}
      end
      function sync(snapshotId,tick) Update(payloadFor(snapshotId,tick)) end
      function summaries()
        local out={}
        for _,m in ipairs(messages) do if string.find(m,'ui_summary',1,true) then table.insert(out,m) end end
        return out
      end
      function lastSummary() local all=summaries(); return all[table.getn(all)] end
      function focusLines()
        local out={}
        for _,m in ipairs(messages) do if string.find(m,'send action=focus',1,true) then table.insert(out,m) end end
        return out
      end
      function lastFocus() local all=focusLines(); return all[table.getn(all)] end
      function field(line,name)
        local _,_,value=string.find(line or '',' '..name..'=([^%s]+)')
        return value
      end
      function seconds(n) for i=1,n do overlay:OnFrame(1.0) end end
    ''')
    return h


def fields(line):
    return dict(re.findall(r' ([a-z_]+)=([^ ]+)', line or ''))


class FocusLineTests(unittest.TestCase):
    def setUp(self):
        self.h = harness()
        self.h.runlua("gameTick=100; sync(1,100)")

    def test_a_factory_of_the_current_group_is_source_same(self):
        self.h.runlua("selected={selectionFactory(10)}; overlay:OnFrame(.4)")
        line = self.h.ev('lastFocus()')
        self.assertIn('send action=focus', line)
        self.assertEqual(fields(line)['entity'], '10')
        self.assertEqual(fields(line)['source'], 'same')

    def test_a_factory_of_another_group_is_source_other(self):
        self.h.runlua("selected={selectionFactory(20)}; overlay:OnFrame(.4)")
        self.assertEqual(fields(self.h.ev('lastFocus()'))['source'], 'other')
        self.assertEqual(fields(self.h.ev('lastFocus()'))['entity'], '20')

    def test_an_own_unit_that_is_no_known_factory_is_source_unit(self):
        self.h.runlua("selected={selectionFactory(777)}; overlay:OnFrame(.4)")
        self.assertEqual(fields(self.h.ev('lastFocus()'))['source'], 'unit')

    def test_another_armys_unit_is_source_foreign(self):
        self.h.runlua("selected={selectionFactory(20,2)}; overlay:OnFrame(.4)")
        self.assertEqual(fields(self.h.ev('lastFocus()'))['source'], 'foreign')

    def test_a_focus_during_a_cinematic_is_source_hidden(self):
        self.h.runlua("SetGameplayVisible(false); selected={selectionFactory(10)}; overlay:OnFrame(.4)")
        self.assertEqual(fields(self.h.ev('lastFocus()'))['source'], 'hidden')
        self.h.runlua("SetGameplayVisible(true)")

    def test_the_payload_of_the_focus_is_unchanged(self):
        """The reason is a log field only: the callback still carries nothing but the action."""
        self.h.runlua("selected={selectionFactory(20)}; overlay:OnFrame(.4)")
        keys = self.h.ev('''(function()
            local last=sent[table.getn(sent)]
            local keys={}
            for k in pairs(last.Args) do table.insert(keys,k) end
            table.sort(keys)
            return table.concat(keys,',')
          end)()''')
        self.assertEqual(keys, 'action')

    def test_the_same_unit_again_sends_nothing(self):
        self.h.runlua("selected={selectionFactory(10)}; overlay:OnFrame(.4)")
        before = self.h.ev('table.getn(focusLines())')
        self.h.runlua("overlay:OnFrame(.4); overlay:OnFrame(.4); selected={selectionFactory(10)}; overlay:OnFrame(.4)")
        self.assertEqual(self.h.ev('table.getn(focusLines())'), before)


class SummaryCadenceTests(unittest.TestCase):
    def setUp(self):
        self.h = harness()

    def test_nothing_before_the_first_minute_and_nothing_per_frame(self):
        self.h.runlua("gameTick=599; sync(1,599); seconds(30)")
        self.assertEqual(self.h.ev('table.getn(summaries())'), 0)
        self.h.runlua("gameTick=600; seconds(2)")
        self.assertEqual(self.h.ev('table.getn(summaries())'), 1)
        # A hundred more frames at the same game tick write nothing: game time spaces the lines.
        self.h.runlua("seconds(100)")
        self.assertEqual(self.h.ev('table.getn(summaries())'), 1)

    def test_one_line_per_five_game_minutes(self):
        self.h.runlua("gameTick=600; sync(1,600); seconds(2)")
        self.h.runlua("gameTick=3599; seconds(2)")
        self.assertEqual(self.h.ev('table.getn(summaries())'), 1)
        self.h.runlua("gameTick=3600; seconds(2)")
        self.assertEqual(self.h.ev('table.getn(summaries())'), 2)
        line = self.h.ev('lastSummary()')
        f = fields(line)
        self.assertEqual(f['n'], '2')
        self.assertEqual(f['tick'], '3600')
        self.assertEqual(f['game'], '0:06:00')

    def test_a_paused_game_writes_nothing_new(self):
        self.h.runlua("gameTick=600; sync(1,600); seconds(2)")
        self.h.runlua("seconds(600)")   # ten minutes of session time, no game tick
        self.assertEqual(self.h.ev('table.getn(summaries())'), 1)

    def test_without_an_engine_clock_the_snapshot_tick_is_used(self):
        self.h.runlua("GameTick=nil; sync(1,700); seconds(2)")
        line = self.h.ev('lastSummary()')
        self.assertIsNotNone(line)
        self.assertEqual(fields(line)['tick'], '700')

    def test_without_any_clock_nothing_is_written_and_nothing_fails(self):
        self.h.runlua("GameTick=nil; seconds(5)")
        self.assertEqual(self.h.ev('table.getn(summaries())'), 0)
        self.assertEqual(self.h.ev("(function() local n=0; for _,m in ipairs(messages) do if string.find(m,'ui_summary_failed',1,true) then n=n+1 end end; return n end)()"), 0)

    def test_the_line_survives_far_past_the_perf_cap(self):
        """[PSG_PERF] stops after 120 windows; the summary goes on for the whole match."""
        self.h.runlua("gameTick=600; sync(1,600); seconds(2)")
        self.h.runlua("for i=1,130 do gameTick=600+i*3000; seconds(2) end")
        self.assertEqual(self.h.ev('table.getn(summaries())'), 131)
        self.assertEqual(fields(self.h.ev('lastSummary()'))['game'], '10:51:00')


class SummaryContentTests(unittest.TestCase):
    def setUp(self):
        self.h = harness()
        self.h.runlua("gameTick=100; sync(1,100)")

    def line_after(self, lua, tick):
        self.h.runlua(lua)
        self.h.runlua("gameTick=%d; seconds(2)" % tick)
        return self.h.ev('lastSummary()')

    def test_the_line_names_the_panel_state_and_the_clock(self):
        line = self.line_after("", 600)
        f = fields(line)
        self.assertEqual(f['panel'], 'open')
        self.assertEqual(f['hidden'], 'false')
        self.assertEqual(f['tab'], 'groups')
        self.assertEqual(f['group'], '1')
        self.assertEqual(f['groups'], '2')
        self.assertEqual(f['game'], '0:01:00')
        self.assertIn('objects=created/destroyed/alive', line)
        self.assertRegex(line, r' heap_kb=\d+')
        self.assertEqual(f['frame_subscriptions'], str(1 + int(f['frame_drivers'].split('/')[2])))
        # The toggle closes the panel: the next line says so.
        line = self.line_after("buttons['Squad Manager']:OnClick()", 3600)
        self.assertEqual(fields(line)['panel'], 'closed')

    def test_the_focus_sources_and_the_sends_are_counted_per_interval(self):
        line = self.line_after('''
            selected={selectionFactory(10)}; overlay:OnFrame(.4)
            selected={}; overlay:OnFrame(.4)
            selected={selectionFactory(10)}; overlay:OnFrame(.4)
            selected={selectionFactory(20)}; overlay:OnFrame(.4)
            selected={selectionFactory(777)}; overlay:OnFrame(.4)
            selected={selectionFactory(20,2)}; overlay:OnFrame(.4)
        ''', 600)
        f = fields(line)
        self.assertEqual(f['focus'], '5')
        self.assertEqual(f['focus_same'], '2')
        self.assertEqual(f['focus_other'], '1')
        self.assertEqual(f['focus_unit'], '1')
        self.assertEqual(f['focus_foreign'], '1')
        self.assertNotIn('focus_hidden', f)
        self.assertEqual(f['selection'], '6')
        # The next interval starts from zero.
        f = fields(self.line_after("", 3600))
        self.assertEqual(f['focus'], '0')
        self.assertNotIn('focus_same', f)

    def test_syncs_responses_and_repaints_are_counted(self):
        line = self.line_after('''
            for i=1,7 do sync(1,100+i) end
            local payload=payloadFor(1,200); payload.armies[1].message={key='m09',args={}}; Update(payload)
            Update({armies={[2]={army=2,groups={}}},tick=201})
        ''', 600)
        f = fields(line)
        # The harness applied one sync of its own and setUp one more: 2 + 7 + 1.
        self.assertEqual(f['syncs'], '10')
        self.assertEqual(f['responses'], '1')
        self.assertEqual(f['ally_syncs'], '1')
        self.assertGreaterEqual(int(f['renders']), 9)
        self.assertGreaterEqual(int(f['map_updates']), 1)

    def test_commands_are_counted_apart_from_the_focus(self):
        line = self.line_after('''
            selected={selectionFactory(10)}; overlay:OnFrame(.4)
            buttons['Автоотряды: вкл / выкл']:OnClick()
        ''', 600)
        f = fields(line)
        self.assertEqual(f['focus'], '1')
        self.assertEqual(f['commands'], '1')
        self.assertEqual(f['waitbars_made'], '1')
        self.assertEqual(f['waitbars'].split('/')[0], '1')

    def test_the_per_second_observe_sample_is_counted(self):
        """The native-route sample is the most frequent UI-to-sim message: once a second per open group."""
        # A group without plans skips the sample (observe_skip reason=no_plans): nothing to count.
        line = self.line_after("seconds(5)", 600)
        self.assertNotIn('observes', fields(line))
        line = self.line_after('''
            local payload=payloadFor(1,120); payload.armies[1].snapshot.plans={{name='x',items={}}}; Update(payload)
            seconds(5)
        ''', 3600)
        f = fields(line)
        self.assertEqual(f['observes'], '5')
        self.assertEqual(f['focus'], '0')
        self.assertNotIn('commands', f)
        self.assertEqual(self.h.ev('sent[table.getn(sent)].Args.action'), 'native_route_observe')

    def test_the_marker_layer_reports_what_it_made_and_destroyed(self):
        # One press of the route button: route_selected -> route_all, every group is drawn,
        # and the labels of the layer are real mock controls.
        line = self.line_after("psgControl('route_visibility'):OnClick(); sync(1,150)", 600)
        f = fields(line)
        self.assertEqual(f['route_mode'], 'route_all')
        made, gone, alive = (int(x) for x in f['labels'].split('/'))
        self.assertGreater(made, 0)
        self.assertEqual(gone, 0)
        self.assertEqual(alive, made)
        # The mode switch itself changes the scene key: one clear of a still empty layer.
        self.assertEqual(f['layer_clears'], '1')
        self.assertEqual(f['frame_drivers'].split('/')[2], '1')
        # Selecting a factory of the other group changes the scene key: the layer is
        # cleared and rebuilt -- destroyed equals created, alive does not grow.
        line = self.line_after("selected={selectionFactory(20)}; overlay:OnFrame(.4); sync(2,160)", 3600)
        f = fields(line)
        made2, gone2, alive2 = (int(x) for x in f['labels'].split('/'))
        self.assertGreaterEqual(int(f['layer_clears']), 1)
        self.assertGreater(gone2, 0)
        self.assertEqual(made2, gone2)
        self.assertEqual(alive2, alive)
        drivers_made, drivers_gone, drivers_alive = (int(x) for x in f['frame_drivers'].split('/'))
        self.assertEqual(drivers_made, drivers_gone)
        self.assertEqual(drivers_alive, 1)

    def test_no_forced_collection(self):
        ui = (MOD192 / 'lua/ui.lua').read_text(encoding='utf-8')
        block = ui[ui.index('S.LedgerReset=function()'):ui.index('S.FocusSource=function')]
        self.assertNotIn('collectgarbage', block)
        self.assertNotIn('gcinfo(', block.replace("rawget(_G,'gcinfo')", ''))


class SourceTests(unittest.TestCase):
    def test_what_differs_from_v191(self):
        differing = []
        for path in sorted(MOD192.rglob('*')):
            if path.is_file():
                other = MOD191 / path.relative_to(MOD192)
                if not other.is_file() or not filecmp.cmp(path, other, shallow=False):
                    differing.append(str(path.relative_to(MOD192)))
        self.assertEqual(differing, ['README.md', 'lua/factory_counters.lua', 'lua/map_markers.lua',
                                     'lua/runtime.lua', 'lua/ui.lua', 'mod_info.lua'])

    def test_the_sim_is_v191_but_for_the_version_line(self):
        for name in ('lua/service.lua', 'lua/sacu.lua', 'lua/experimental.lua', 'lua/localization.lua',
                     'hook/lua/SimCallbacks.lua', 'hook/lua/UserSync.lua', 'hook/lua/ui/game/gamemain.lua'):
            self.assertTrue(filecmp.cmp(MOD192 / name, MOD191 / name, shallow=False), name)
        after = (MOD192 / 'lua/runtime.lua').read_text(encoding='utf-8')
        before = (MOD191 / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertEqual(after.replace("rawget(_G,'PSGComposition192')", "rawget(_G,'PSGComposition191')"), before)

    def test_the_version_is_192(self):
        info = (MOD192 / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_192"', info)
        self.assertIn('version = 192', info)
        self.assertIn("rawget(_G,'PSGComposition192')", (MOD192 / 'lua/runtime.lua').read_text(encoding='utf-8'))

    def test_the_ledger_lives_on_s_and_create_keeps_its_upvalues(self):
        ui = (MOD192 / 'lua/ui.lua').read_text(encoding='utf-8')
        for name in ('S.LedgerReset=function()', 'S.LedgerNote=function(name,amount)', 'S.LedgerLine=function(tick)',
                     'S.LedgerTick=function()', 'S.FocusSource=function(unit,id)',
                     'local LEDGER_INTERVAL=3000', 'local LEDGER_FIRST=600', 'local LEDGER_MAX_LINES=400',
                     "S.Diagnostics.Pcall(S.LedgerTick)", "S.focusNote={entity=id,source=okSource and source or 'unit'}",
                     "note=' entity='..tostring(focus.entity)..' source='..tostring(focus.source or 'selection')"):
            self.assertIn(name, ui, name)
        import check_lua51_upvalues as scanner
        self.assertEqual(scanner.check_file(str(MOD192 / 'lua/ui.lua')), [])

    def test_the_layers_keep_a_ledger(self):
        markers = (MOD192 / 'lua/map_markers.lua').read_text(encoding='utf-8')
        counters = (MOD192 / 'lua/factory_counters.lua').read_text(encoding='utf-8')
        for name in ("ledger={created={},destroyed={},clears=0,updates=0}", 'function self:Ledger() return self.ledger end',
                     "Made('meshes')", "Made('circles')", "Made('lines')", "Made('labels')", "Made('frame_drivers')",
                     "Gone('labels',table.getn(layer.labels))", "Gone('meshes')", "Gone('frame_drivers')",
                     'self.ledger.clears=self.ledger.clears+1', 'self.ledger.updates=self.ledger.updates+1'):
            self.assertIn(name, markers, name)
        for name in ("ledger={created={},destroyed={},clears=0,updates=0}", 'function self:Ledger() return self.ledger end',
                     "Made('counter_texts',2)", "Gone('counter_texts',2)", "Made('frame_drivers')", "Gone('frame_drivers')"):
            self.assertIn(name, counters, name)

    def test_the_readme_describes_the_line(self):
        readme = (MOD192 / 'README.md').read_text(encoding='utf-8')
        self.assertIn('ui_summary', readme)
        self.assertIn('created/destroyed/alive', readme)
        self.assertIn('source=', readme)


if __name__ == '__main__':
    unittest.main()
