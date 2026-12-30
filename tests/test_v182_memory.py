"""v182: memory hygiene after the Supreme Commander Domain v67 finding.

SCD PR #63 traced the `out of memory` of game_28342505 (Lua heap 1.5 GB,
32-bit process) to four patterns: closures and tables made per unit per pass,
callbacks per building, bookkeeping keyed by units that was never pruned, and
retries after the engine had already said `out of memory`.  The same audit of
PSG (docs/research/SCD-MEMORY-LEAK.md) found two of them:

* the diagnostic wrapper ``D.Wrap`` -- `own`, `queue`, `position` and the like
  run for every tracked unit on every pass -- allocated **1008 bytes per call**
  in Lua 5.0 (five vararg `arg` tables and a shifted result table), more
  garbage per second than the closure churn SCD fixed;
* ``idleDepartures`` kept every dispatched unit, alive or dead, up to 8192
  entries for the whole match (4721 units built through PSG in that game).

v182 keeps the wrapper's contract (return positions, nils, error ids, depth)
and cuts it to one `arg` table and one result table (336 bytes); dead units
leave ``idleDepartures`` in one deterministic sweep per 600 ticks; the
``[PSG_PERF]`` lines carry the Lua heap (`gcinfo`) and the sizes of the
long-lived tables.

Lupa mocks and the stock Lua 5.0 binary (`LUA50`), not a FAF playtest.
"""

import os
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import fa_lua
import test_playtest_runtime as fixture
import test_v107_chain_diagnostics as kernel107
import test_v108_chain_diagnostics as kernel108
import test_v131_succession as model
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD182 = ROOT / 'experiments/rally-182/PlatoonSquadGenerator'
MOD181 = ROOT / 'experiments/rally-181/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')


# ---------------------------------------------------------------------------
# 1. the wrapper keeps its contract
# ---------------------------------------------------------------------------

class WrapperKernelOnV182(kernel107.ChainDiagnosticsKernelTests):
    """The v107 kernel semantics (ids, paths, depth, bounded causes) on v182."""

    def setUp(self):
        patcher = patch.object(kernel107, 'MOD', MOD182)
        patcher.start()
        self.addCleanup(patcher.stop)
        super().setUp()


class FafShapeOnV182(kernel108.ChainDiagnosticsKernelTests):
    """The v108 FAF-shape checks (one-argument unpack, nil positions) on v182."""

    def setUp(self):
        patcher = patch.object(kernel108, 'MOD', MOD182)
        patcher.start()
        self.addCleanup(patcher.stop)
        super().setUp()


class WrapperResultShapes(unittest.TestCase):
    """Every result count the fast paths distinguish, plus the fallback."""

    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
          now=0; logs={}
          function GetGameTick() return now end
          function WARN(text) table.insert(logs,text) end
          function pack(...) return arg end
        ''')
        self.lua.globals().D = self.lua.execute((MOD182 / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))

    def test_zero_to_six_results_keep_their_count_and_positions(self):
        self.lua.execute('''
          local shapes={
            {function() end, 0},
            {function() return nil end, 1},
            {function() return 1 end, 1},
            {function() return 1,nil end, 2},
            {function() return nil,2,nil end, 3},
            {function() return 1,nil,3,nil end, 4},
            {function() return nil,nil,nil,nil,5 end, 5},
            {function() return 1,nil,3,nil,5,nil end, 6},
          }
          for i,shape in ipairs(shapes) do
            local wrapped=D.Wrap('shape'..i,shape[1])
            local expected=pack(shape[1]())
            local got=pack(wrapped())
            assert(got.n==shape[2] and expected.n==shape[2],'shape '..i..': n='..tostring(got.n))
            for k=1,shape[2] do assert(got[k]==expected[k],'shape '..i..' position '..k) end
          end
          assert(D.ActiveDepth()==0)
        ''')

    def test_arguments_with_nil_holes_reach_the_function(self):
        self.lua.execute('''
          local seen=nil
          local f=D.Wrap('args',function(a,b,c,d,e) seen={n=5,a,b,c,d,e}; return d end)
          assert(f(1,nil,nil,4,nil)==4)
          assert(seen[1]==1 and seen[2]==nil and seen[4]==4 and seen[5]==nil)
        ''')

    def test_an_error_is_annotated_once_with_the_label_made_at_wrap_time(self):
        self.lua.execute('''
          local long=string.rep('x',100)
          local bad=D.Wrap(long,function() error('probe',0) end)
          local ok,err=pcall(bad)
          assert(not ok)
          local parsed=D.Parse(err)
          assert(parsed and string.len(parsed.path)==64,'label is cut to MAX_NAME: '..tostring(parsed and parsed.path))
          assert(parsed.errorId=='PSG-000001' and D.ErrorCount==1)
          assert(string.find(parsed.cause,'probe',1,true))
          local again=D.Wrap(nil,function() error('probe2',0) end)
          local ok2,err2=pcall(again)
          assert(not ok2 and D.Parse(err2).path=='unknown','a nil name is still "unknown": '..tostring(D.Parse(err2).path))
          -- a table name is printed by scalar() as v181 did ("table: 0x..."; Parse does not read a path with a space)
          local tbl=D.Wrap({},function() error('probe3',0) end)
          local ok3,err3=pcall(tbl)
          assert(not ok3 and string.find(err3,' path=table: ',1,true),tostring(err3))
          assert(D.ErrorCount==3 and D.ActiveDepth()==0)
        ''')

    def test_enter_keeps_a_short_string_and_still_sanitises_the_rest(self):
        self.lua.execute('''
          assert(D.Enter('hook.initialize')); assert(D.ActiveDepth()==1)
          assert(D.Enter({})); assert(D.ActiveDepth()==2)
          local bad=D.Wrap('inner',function() error('deep',0) end)
          local ok,err=pcall(bad)
          assert(string.find(err,' path=hook.initialize>table: ',1,true),tostring(err))
          assert(string.find(err,'>inner cause=deep',1,true),tostring(err))
          D.Leave(); D.Leave()
          assert(D.Enter(string.rep('y',200))); assert(D.ActiveDepth()==1)
          local ok2,err2=pcall(bad)
          local path2=D.Parse(err2).path
          assert(string.find(path2,'^'..string.rep('y',64)..'>inner$'),path2)
          D.Leave()
          assert(D.ActiveDepth()==0)
        ''')


# ---------------------------------------------------------------------------
# 2. what a wrapped call costs
# ---------------------------------------------------------------------------

BENCH = r'''
local path, N = arg[1], 100000
local D = assert(loadfile(path))()
local x = {GetArmy = function(self) return 1 end}
local function reader(u) return u:GetArmy() end
local function measure(fn)
    collectgarbage(); collectgarbage(1000000)
    local before = gcinfo(); fn(); local after = gcinfo()
    collectgarbage(0)
    return (after - before) * 1024 / N
end
local wrapped = D.Wrap('runtime.own', reader)
local two = D.Wrap('runtime.two', function(u) return 1, nil end)
print(string.format('wrap1=%.0f wrap2=%.0f pcall=%.0f',
    measure(function() for i = 1, N do local v = wrapped(x) end end),
    measure(function() for i = 1, N do local a, b = two(x) end end),
    measure(function() for i = 1, N do local ok, v = D.Pcall(reader, x) end end)))
'''


def lua50_bench(mod):
    script = ROOT / 'tests' / '_v182_bench_tmp.lua'
    script.write_text(BENCH, encoding='utf-8')
    try:
        out = subprocess.run([LUA50, str(script), str(mod / 'lua/chain_diagnostics.lua')],
                             capture_output=True, text=True, timeout=120, check=True).stdout
    finally:
        script.unlink()
    return dict(part.split('=') for part in out.split())


@unittest.skipUnless(LUA50, 'set LUA50=/path/to/lua5.0 to measure with the stock interpreter')
class StockLua50Cost(unittest.TestCase):
    """Bytes per wrapped call in stock Lua 5.0 (the engine's base): the number behind the rule."""

    def test_a_wrapped_call_allocates_at_most_two_vararg_tables(self):
        cost = lua50_bench(MOD182)
        self.assertLessEqual(float(cost['wrap1']), 400, cost)
        self.assertLessEqual(float(cost['wrap2']), 400, cost)
        # D.Pcall is unchanged: its own `arg` and the packed result.
        self.assertLessEqual(float(cost['pcall']), 400, cost)

    def test_v181_was_three_times_as_expensive(self):
        before, after = lua50_bench(MOD181), lua50_bench(MOD182)
        self.assertGreaterEqual(float(before['wrap1']), 900, before)
        self.assertLess(float(after['wrap1']) * 2.5, float(before['wrap1']), (before, after))


class LupaCost(unittest.TestCase):
    """The same ratio under Lupa, so the guard runs without the binary."""

    def cost(self, mod):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          now=0; logs={}
          function GetGameTick() return now end
          function WARN(text) table.insert(logs,text) end
        ''')
        lua.globals().D = lua.execute((mod / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        return lua.execute('''
          local x={GetArmy=function(self) return 1 end}
          local wrapped=D.Wrap('runtime.own',function(u) return u:GetArmy() end)
          local N=20000
          collectgarbage('collect'); collectgarbage('stop')
          local before=collectgarbage('count')
          for i=1,N do local v=wrapped(x) end
          local kb=collectgarbage('count')-before
          collectgarbage('restart')
          return kb*1024/N
        ''')

    def test_the_wrapper_costs_less_than_half_of_v181(self):
        before, after = self.cost(MOD181), self.cost(MOD182)
        self.assertLess(after * 2, before, (before, after))
        self.assertLess(after, 400, after)


# ---------------------------------------------------------------------------
# 3. the runtime: allocation per pass and the dead-unit sweep
# ---------------------------------------------------------------------------

class RuntimeCase(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev
    mod = MOD182

    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        with patch.object(v127, 'MOD127', self.mod), patch.object(model.boot, '__defaults__', (self.mod,)):
            model.boot(self)
        self.runlua('''
          function IssueClearFactoryCommands(units) for _,f in ipairs(units) do f.guard=nil; f.assist=nil end end
          function lines(needle)
            local out={}
            for _,line in ipairs(logs) do
              if string.find(tostring(line),needle,1,true) then out[table.getn(out)+1]=tostring(line) end
            end
            return out
          end
          -- `groups` groups of main+2 helpers, `squad` t3 per squad, production on.
          function world(groups,squad)
            gs={}
            for i=1,groups do
              local x=200+i*120
              local main=fac(1000+i*10,x,200,3); local a=fac(1001+i*10,x+20,200,3); local b=fac(1002+i*10,x+40,200,3)
              local g=group(main,'t3',squad)
              a.guard=main; b.guard=main
              table.insert(gs,g)
            end
            run(4)
            for _,g in ipairs(gs) do
              g.confirmedRoute={{action='patrol',position={300,0,300}},{action='patrol',position={320,0,320}}}
              g.confirmedKey=string.format('%.1f,%.1f',g.rally[1],g.rally[3]); g.confirmedTick=now
              enable(g)
            end
          end
          function tracked()
            local n=0
            for _,g in ipairs(rt.groups) do n=n+table.getn(g.units) end
            return n
          end
          -- KB allocated by one service window (rt:Tick with the mock engine between).
          function windowKB()
            collectgarbage('collect'); collectgarbage('stop')
            local before=collectgarbage('count')
            run(1)
            local kb=collectgarbage('count')-before
            collectgarbage('restart')
            return kb
          end
          -- The registry itself, through the upvalue chain (test-only).
          function debugDepartures()
            local function upvalue(fn,name)
              local i=1
              while true do
                local k,v=debug.getupvalue(fn,i)
                if k==nil then return nil end
                if k==name then return v end
                i=i+1
              end
            end
            -- rt.Tick is the diagnostic wrapper of Methods.Tick: unwrap it first.
            local tick=upvalue(rt.Tick,'fn') or rt.Tick
            local prune=upvalue(tick,'pruneIdleDepartures')
            assert(prune,'pruneIdleDepartures is not an upvalue of Tick')
            local inner=upvalue(prune,'fn') or prune
            local t=upvalue(inner,'idleDepartures')
            assert(type(t)=='table','idleDepartures not found')
            return t
          end
          -- Dispatched units die somewhere on the way.
          function killDispatched()
            local killed=0
            for _,m in ipairs(moves) do
              local u=m.unit
              if not u.Dead and not u.factory then
                local still=false
                for _,g in ipairs(rt.groups) do for _,e in ipairs(g.units) do if e.object==u then still=true end end end
                if not still then u.Dead=true; killed=killed+1 end
              end
            end
            return killed
          end
        ''')

    def tearDown(self):
        try:
            self.runlua('''
              assert(dead==0,'calls on destroyed factories: '..dead..' '..tostring(deadAt))
              for _,x in ipairs(rt.groups) do assert(not x.fault,'fault '..tostring(x.fault)) end
            ''')
        finally:
            self.semantics.__exit__(None, None, None)


class AllocationPerPass(RuntimeCase):
    def test_a_window_of_three_groups_allocates_less_than_v181(self):
        """Measured (Lupa, 3 groups x 10 t3, 30 tracked units): v181 ~960 KB per
        window, v182 ~540 KB.  The guard is the ratio and a generous ceiling.
        """
        self.runlua('world(3,10); for i=1,5 do runWork(1) end')
        after = self.ev('(function() local a=windowKB(); local b=windowKB(); return math.min(a,b) end)()')
        self.assertGreaterEqual(self.ev('tracked()'), 25)
        self.assertLess(after, 750, after)
        # v181 on the same world
        before_case = RuntimeCase('setUp')
        before_case.mod = MOD181
        before_case.setUp()
        try:
            before_case.runlua('world(3,10); for i=1,5 do runWork(1) end')
            before = before_case.ev('(function() local a=windowKB(); local b=windowKB(); return math.min(a,b) end)()')
        finally:
            before_case.tearDown()
        self.assertLess(after * 1.5, before, (before, after))

    def test_the_payload_build_allocates_less_than_v181(self):
        """Snapshot+Counters+Groups are built every window for the UI (v181: ~430 KB, v182: ~245 KB)."""
        def measure(case):
            case.runlua('world(3,10); for i=1,5 do runWork(1) end')
            return case.ev('''(function()
                collectgarbage('collect'); collectgarbage('stop')
                local before=collectgarbage('count')
                rt:Snapshot(1,nil); rt:Counters(1); rt:Groups(1,true)
                local kb=collectgarbage('count')-before
                collectgarbage('restart')
                return kb
            end)()''')
        after = measure(self)
        before_case = RuntimeCase('setUp')
        before_case.mod = MOD181
        before_case.setUp()
        try:
            before = measure(before_case)
        finally:
            before_case.tearDown()
        self.assertLess(after, 350, after)
        self.assertLess(after * 1.4, before, (before, after))


class DeadUnitsLeaveTheDepartureRegistry(RuntimeCase):
    def test_dead_dispatched_units_are_swept_and_live_ones_stay(self):
        self.runlua('''
          world(3,10)
          for i=1,80 do run(1); work() end
          footprint=rt:MemoryFootprint()
          assert(footprint.idleDepartures>=20,'nothing was dispatched: '..footprint.idleDepartures)
          departed=footprint.idleDepartures
          killed=killDispatched()
          assert(killed>=10,'killed '..killed)
          -- the sweep runs once per 600 ticks: wait for it
          for i=1,61 do run(1) end
          after=rt:MemoryFootprint()
        ''')
        departed, killed, after = self.ev('departed'), self.ev('killed'), self.ev('after')
        # new departures may have been registered meanwhile; none of the live ones left
        self.assertGreaterEqual(after['idleDepartures'], departed - killed)
        self.assertLess(after['idleDepartures'], departed)
        pruned = list(self.ev("lines('event=idle_departures_pruned')").values())
        self.assertTrue(len(pruned) >= 1, 'no sweep line')
        self.assertIn(f'removed={killed}', pruned[0])
        live = self.ev("(function() local n=0; for u in pairs(debugDepartures()) do assert(not u.Dead,'dead key kept'); n=n+1 end; return n end)()")
        self.assertEqual(live, after['idleDepartures'])

    def test_the_sweep_is_one_full_pass_not_a_batch(self):
        """Every client must drop the same set: no bounded batch over `pairs` order."""
        self.runlua('''
          world(1,10)
          for i=1,200 do run(1); work() end
          killed=killDispatched()
          assert(killed>=30,'killed '..killed)
          before=rt:MemoryFootprint().idleDepartures
          for i=1,61 do run(1) end
          after=rt:MemoryFootprint().idleDepartures
        ''')
        self.assertEqual(self.ev('before-after'), self.ev('killed'))

    def test_a_dead_unit_is_still_not_recruited_while_it_waits_for_the_sweep(self):
        """The sweep changes no decision: `own()` already refuses a dead unit."""
        self.runlua('''
          world(1,10)
          for i=1,40 do run(1); work() end
          killed=killDispatched()
          assert(killed>0)
          sent=g.sent
          for i=1,30 do run(1) end
        ''')
        for entry in self.ev('rt.groups[1].units').values():
            self.assertFalse(entry['object']['Dead'], 'a dead unit was taken into the squad')

    def test_the_footprint_counts_the_long_lived_tables(self):
        self.runlua('world(2,10); for i=1,10 do run(1); work() end; f=rt:MemoryFootprint()')
        footprint = self.ev('f')
        self.assertEqual(footprint['groups'], 2)
        self.assertEqual(footprint['factories'], 6)
        self.assertGreaterEqual(footprint['bindings'], 6)
        self.assertEqual(footprint['idleCapacity'], 8192)
        self.assertFalse(footprint['idleIncomplete'])
        self.assertGreaterEqual(footprint['units'], 1)
        self.assertLessEqual(footprint['departureHints'], 512)


class HeapPlateauAfterChurn(RuntimeCase):
    """Dispatched units die every ten ticks for rounds of 150 ticks; after a full
    collection the heap must stop growing.  Measured in the harness (3 groups,
    10 t3 per squad): v181 2.66 -> 3.52 -> 4.39 -> 5.25 MB (+0.87 MB per round,
    all of it dead units anchored by `idleDepartures` and their sub-tables),
    v182 2.07 -> 1.93 -> 2.06 -> 1.96 MB.
    """

    ROUNDS = (
        "function churnRound()\n"
        "  for i=1,150 do run(1); work(); if math.mod(i,10)==0 then killDispatched() end end\n"
        "  calls={}; logs={}; moves={}; lots={}; factoryCalls={}; cleared={}; assists={}\n"
        "  collectgarbage('collect'); collectgarbage('collect')\n"
        "  return collectgarbage('count')\n"
        "end\n"
    )

    def rounds(self, case, count):
        case.runlua('world(3,10)\n' + self.ROUNDS)
        return [case.ev('churnRound()') for _ in range(count)]

    def test_the_heap_after_collection_reaches_a_plateau(self):
        after = self.rounds(self, 4)
        growth = after[3] - after[1]
        self.assertLess(growth, 250, after)
        before_case = RuntimeCase('setUp')
        before_case.mod = MOD181
        before_case.setUp()
        try:
            before = self.rounds(before_case, 4)
        finally:
            before_case.tearDown()
        self.assertGreater(before[3] - before[1], 1000, before)


# ---------------------------------------------------------------------------
# 4. the heap is in the log
# ---------------------------------------------------------------------------

class HeapInThePerfLine(unittest.TestCase):
    def perf(self, prelude=''):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          logs={}
          function LOG(text) table.insert(logs,text) end
          WARN=LOG
        ''' + prelude)
        return lua, lua.execute((MOD182 / 'lua/perf.lua').read_text(encoding='utf-8'))

    def test_the_report_carries_the_lua_heap_in_kilobytes(self):
        lua, perf = self.perf()
        perf.Add('tick', 0.001)
        perf.Report('[PSG_PERF] sim', 'groups=2')
        line = lua.eval('logs[1]')
        self.assertRegex(line, r'^\[PSG_PERF\] sim win=1 heap_kb=\d+ groups=2 ')

    def test_without_gcinfo_the_line_is_unchanged(self):
        lua, perf = self.perf('gcinfo=nil')
        perf.Report('[PSG_PERF] ui_work', '')
        self.assertEqual(lua.eval('logs[1]'), '[PSG_PERF] ui_work win=1')

    def test_a_failing_probe_costs_only_the_column(self):
        lua, perf = self.perf('function gcinfo() error("no") end')
        perf.Report('[PSG_PERF] sim', 'groups=1')
        self.assertEqual(lua.eval('logs[1]'), '[PSG_PERF] sim win=1 groups=1')

    def test_lua50_reports_both_numbers(self):
        if not LUA50:
            self.skipTest('LUA50 unset')
        script = ROOT / 'tests' / '_v182_perf_tmp.lua'
        script.write_text('''
          logs={}
          function LOG(text) table.insert(logs,text) end
          WARN=LOG
          local perf=assert(loadfile(arg[1]))()
          perf.Report('[PSG_PERF] sim','groups=0')
          print(logs[1])
        ''', encoding='utf-8')
        try:
            out = subprocess.run([LUA50, str(script), str(MOD182 / 'lua/perf.lua')],
                                 capture_output=True, text=True, timeout=60, check=True).stdout.strip()
        finally:
            script.unlink()
        self.assertRegex(out, r'^\[PSG_PERF\] sim win=1 heap_kb=\d+ gc_threshold_kb=\d+ groups=0$')


class ServiceLineCarriesTheFootprint(unittest.TestCase):
    def test_the_sim_report_names_the_long_lived_tables(self):
        source = (MOD182 / 'lua/service.lua').read_text(encoding='utf-8')
        self.assertIn("' units='..tostring(units)..' bindings='..tostring(bindings)", source)
        self.assertIn("' dispatched='..tostring(dispatched)..' departures='..tostring(departures)", source)
        runtime = (MOD182 / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertIn('function Methods:MemoryFootprint()', runtime)
        self.assertIn("pruneIdleDepartures=D.Wrap('runtime.pruneIdleDepartures',pruneIdleDepartures)", runtime)
        self.assertIn('pruneIdleDepartures(GetGameTick())', runtime)


if __name__ == '__main__':
    unittest.main(verbosity=2)
