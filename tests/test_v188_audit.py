"""Source and sim checks for the v188 candidate: an explicit Stop on a helper is the order.

Owner's answer (2026-12-30) to the question from ``game_238023_28347049.log``
(three Stops on helper factories at ticks 2883/2937/3027, three
``helper_reassist``): yes -- an explicit Stop is the player's order at the
first press, like an attack-move on a unit (v181).

1. the overlay identity (uid/version 188, the composition alias);
2. what differs from v187: ``runtime.lua`` (alias, ``PlayerStops``),
   ``succession.lua`` (``STOP_WINDOW``, ``stoppedRecently``), one line of the
   manual, the card -- nothing else, no new file;
3. the sim in the v131 factory world: a Stop hint on the helper followed by
   the Guard loss lets the helper go at once (no ``helper_reassist``, no
   Assist order), a bare loss is still answered, a Stop older than the
   window does not count, a Stop on the main factory or a Move stamps nothing,
   a Stop that arrives after the loss was seen cancels the pending reassist;
4. the engine's limits: the upvalue scan, Lua 5.0 compiles both files.

These remain mock/source checks: nothing of this has yet been seen in a FAF game.
"""

import filecmp
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))

import fa_lua  # noqa: E402
import test_v131_succession as model  # noqa: E402
import test_v181_audit as audit  # noqa: E402

MOD188 = ROOT / 'experiments/rally-188/PlatoonSquadGenerator'
MOD187 = ROOT / 'experiments/rally-187/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')


def read(mod, name):
    return (mod / name).read_text(encoding='utf-8')


class IdentityTests(unittest.TestCase):
    def test_the_overlay_is_v188(self):
        info = read(MOD188, 'mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_188"', info)
        self.assertIn('version = 188', info)
        self.assertIn("rawget(_G,'PSGComposition188')", read(MOD188, 'lua/runtime.lua'))
        self.assertNotIn('PSGComposition187', read(MOD188, 'lua/runtime.lua'))

    def test_what_differs_from_v187(self):
        changed, new = [], []
        for path in sorted(MOD188.rglob('*')):
            if path.is_file():
                other = MOD187 / path.relative_to(MOD188)
                if not other.exists():
                    new.append(str(path.relative_to(MOD188)))
                elif not filecmp.cmp(path, other, shallow=False):
                    changed.append(str(path.relative_to(MOD188)))
        self.assertEqual(changed, ['README.md', 'lua/runtime.lua', 'lua/succession.lua', 'mod_info.lua'])
        self.assertEqual(new, [])
        for path in sorted(MOD187.rglob('*')):
            if path.is_file():
                self.assertTrue((MOD188 / path.relative_to(MOD187)).exists(), f'{path} is gone from v188')

    def test_the_runtime_differs_in_the_alias_and_the_stop_stamp_alone(self):
        before = read(MOD187, 'lua/runtime.lua').splitlines()
        after = read(MOD188, 'lua/runtime.lua').splitlines()
        removed = [line for line in before if line not in after]
        self.assertEqual(removed, ["local COMPOSITION=rawget(_G,'PSGComposition187')"])
        inserted = [line for line in after if line not in before and not line.startswith('-- ')]
        self.assertEqual(inserted[0], "local COMPOSITION=rawget(_G,'PSGComposition188')")
        self.assertIn('function Methods:PlayerStops(army,wanted,data)', inserted)
        self.assertIn("Methods.PlayerStops=D.Wrap('runtime.Methods.PlayerStops',Methods.PlayerStops)", inserted)
        # Every inserted line is the alias or belongs to the stamp: the UI hint's
        # Stop on a helper record, under the diagnostics' Pcall.
        self.assertEqual(inserted, [
            "local COMPOSITION=rawget(_G,'PSGComposition188')",
            'function Methods:PlayerStops(army,wanted,data)',
            "    if type(data)~='table' or data.kind~='Stop' then return end",
            '        if g.army==army then',
            '                if not rec.retired and not rawequal(rec.object,g.root) then',
            '                    local ok,id=TUNING.ChainDiagnostics.Pcall(function() return rec.object:GetEntityId() end)',
            '                    if ok and wanted[tostring(id)] then',
            '                        rec.playerStop=now',
            "                        assemblyLog(g,'helper_stop_seen','factory='..tostring(id)..' at='..tostring(now))",
            '        local okStop,errStop=TUNING.ChainDiagnostics.Pcall(function() self:PlayerStops(army,wanted,data) end)',
            "        if not okStop then WARN('[PSG_ASSEMBLY] player_stops_failed: '..tostring(errStop)) end",
            "Methods.PlayerStops=D.Wrap('runtime.Methods.PlayerStops',Methods.PlayerStops)"])

    def test_the_card_did_not_change_except_the_identity(self):
        self.assertEqual(read(MOD187, 'mod_info.lua').replace('187', '188'), read(MOD188, 'mod_info.lua'))

    def test_the_manual_names_the_stop(self):
        readme = read(MOD188, 'README.md')
        self.assertIn('вашему приказу: Stop по помощнику (клавиша S), Assist другому заводу, своя\n  очередь постройки — или четвёртая потеря Assist за минуту.', readme)
        self.assertEqual(read(MOD187, 'README.md').replace(
            '  вашему приказу: Assist другому заводу, своя очередь постройки — или четвёртая\n  потеря Assist за минуту.\n',
            '  вашему приказу: Stop по помощнику (клавиша S), Assist другому заводу, своя\n  очередь постройки — или четвёртая потеря Assist за минуту.\n'), readme)


class EngineLimitTests(unittest.TestCase):
    def test_the_upvalue_limit_holds(self):
        import check_lua51_upvalues as scanner
        for name in ('lua/runtime.lua', 'lua/succession.lua'):
            self.assertEqual(scanner.check_file(MOD188 / name), [], name)

    @unittest.skipUnless(LUA50, 'LUA50 is not set')
    def test_both_files_compile_under_lua_5_0(self):
        for name in ('lua/runtime.lua', 'lua/succession.lua'):
            script = ('local f,err=loadfile(%r); if not f then io.stderr:write(err); os.exit(1) end'
                      % str(MOD188 / name))
            result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, name + ': ' + result.stderr)

    def test_the_stop_window_is_declared_above_its_readers(self):
        source = read(MOD188, 'lua/succession.lua')
        self.assertLess(source.index('local STOP_WINDOW=150'), source.index('local function stoppedRecently(rec,tick)'))
        self.assertLess(source.index('local function stoppedRecently(rec,tick)'), source.index('function Methods:HelperLeft(g,rec)'))
        self.assertEqual(source.count('stoppedRecently(rec,tick)'), 3, 'the definition, HelperLeft, CheckJoining')
        # The stamp is read in the sim only; nothing is issued where it is written.
        runtime = read(MOD188, 'lua/runtime.lua')
        body = runtime[runtime.index('function Methods:PlayerStops('):runtime.index('function Methods:OrderHint(')]
        self.assertNotIn('Issue', body)


class StopCase(audit.ModelCase):
    """The v131 factory world (THREE: main 100, helpers 120 and 110) on the v188 sim."""

    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        audit.boot_model(self, mod=MOD188)

    def test_a_stop_on_the_helper_lets_it_go_at_once(self):
        self.runlua(model.THREE + '''
          enable(g); runWork(3)
          -- The player selects the helper and presses S: the UI hint comes with the
          -- factory's id, then the engine drops the Guard.
          act('order_hint',{a},{ids={'120'},kind='Stop',clear=true,tick=now})
          local seen=last('event=helper_stop_seen')
          assert(seen and string.find(seen,'factory=120',1,true),tostring(seen))
          a.guard=nil; run(2)
          assert(not has(g,a),'the helper was called back after a Stop')
          assert(not last('event=helper_reassist'),'helper_reassist after a Stop')
          local line=last('event=helper_stopped')
          assert(line and string.find(line,'factory=120 main=100',1,true),tostring(line))
          assert(string.find(last('event=helper_released'),'reason=player_order',1,true))
          run(10); assert(table.getn(assists)==0,'an Assist order went out after the Stop')
          assert(has(g,b),'the other helper stays')
        ''')

    def test_a_bare_loss_is_still_answered(self):
        self.runlua(model.THREE + '''
          enable(g); runWork(3)
          a.guard=nil; run(1)
          assert(has(g,a) and last('event=helper_reassist'),'a bare loss is no longer answered')
          run(1); assert(table.getn(assists)==1 and assists[1].f==a,'no Assist order')
        ''')

    def test_a_stop_older_than_the_window_does_not_count(self):
        self.runlua(model.THREE + '''
          enable(g); runWork(3)
          act('order_hint',{a},{ids={'120'},kind='Stop'})
          now=now+151
          a.guard=nil; run(1)
          assert(has(g,a) and last('event=helper_reassist'),'a stale Stop counted')
          assert(not last('event=helper_stopped'))
        ''')

    def test_a_move_or_a_stop_on_the_main_factory_stamps_nothing(self):
        self.runlua(model.THREE + '''
          enable(g); runWork(3)
          act('order_hint',{main,b},{ids={'100','110'},kind='Move'})
          act('order_hint',{main},{ids={'100'},kind='Stop'})
          act('order_hint',{},{ids={'120'}})
          assert(not last('event=helper_stop_seen'),'a Move, the main factory or a kind-less hint stamped a Stop')
          a.guard=nil; run(1)
          assert(has(g,a),'the helper left without its own Stop')
          assert(rt.bindings[main].playerStop==nil and rt.bindings[b].playerStop==nil)
        ''')

    def test_a_stop_that_arrives_after_the_loss_cancels_the_pending_reassist(self):
        self.runlua(model.THREE + '''
          enable(g); runWork(3)
          -- The callback saw the Guard loss first (helper_reassist, waiting for the
          -- group's tick); the Stop hint lands before the Assist goes out.
          a.guard=nil; rt:HelperLeft(g,rt.bindings[a])
          assert(last('event=helper_reassist') and rt.bindings[a].joining and rt.bindings[a].joining.wait)
          act('order_hint',{a},{ids={'120'},kind='Stop'})
          run(2)
          assert(not has(g,a),'the pending reassist went out despite the Stop')
          assert(last('event=helper_stopped'))
          assert(table.getn(assists)==0,'an Assist order went out')
        ''')

    def test_the_second_stop_during_the_joining_phase_still_ends_the_group(self):
        # v181 path kept: a helper the mod re-assisted and the player stops again.
        self.runlua(model.THREE + '''
          enable(g); runWork(3)
          a.guard=nil; run(1); assert(last('event=helper_reassist'))
          run(1); assert(table.getn(assists)==1)
          a.assist=nil; a.guard=main; run(1)
          assert(has(g,a) and not rt.bindings[a].joining,'the helper did not rejoin')
          act('order_hint',{a},{ids={'120'},kind='Stop'})
          a.guard=nil; run(2)
          assert(not has(g,a) and table.getn(assists)==1,'the second Stop was answered with another Assist')
        ''')


if __name__ == '__main__':
    unittest.main()
