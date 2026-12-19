"""v108 perf counters and unchanged-payload publish suppression.

These are mock/Lupa checks. They do not measure the retail engine: they prove
that the instrumentation counts what it claims, that it stays bounded, and that
skipping an unchanged publish never hides a request, a message or a fresh tick.
"""
from pathlib import Path
from unittest.mock import patch
import unittest
from lupa.lua51 import LuaRuntime

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-108/PlatoonSquadGenerator'


class PerfModuleTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('logs={} function LOG(text) table.insert(logs,text) end WARN=LOG')
        self.perf = self.lua.execute((MOD / 'lua/perf.lua').read_text(encoding='utf-8'))

    def runlua(self, text): return self.lua.execute(text)

    def test_report_is_one_line_and_resets_the_window(self):
        self.runlua('''
          Perf=GetPerf()
          Perf.Add('tick',0.001); Perf.Add('tick',0.003)
          Perf.Count('publish',2); Perf.Count('skip',1)
          assert(Perf.Report('[PSG_PERF] sim','groups=1'))
          local line=logs[table.getn(logs)]
          assert(string.find(line,'tick=2.00/3.00',1,true),line)
          assert(string.find(line,'publish#2',1,true),line)
          assert(string.find(line,'skip#1',1,true),line)
          assert(string.find(line,'groups=1',1,true),line)
          assert(table.getn(logs)==1)
          assert(Perf.Report('[PSG_PERF] sim','groups=0'))
          local empty=logs[table.getn(logs)]
          assert(not string.find(empty,'tick=',1,true),empty)
        ''')

    def test_report_budget_stops_the_log(self):
        self.runlua('''
          Perf=GetPerf(); Perf.Reset(); Perf.MAX_REPORTS=2
          Perf.Add('tick',0.001)
          assert(Perf.Report('[PSG_PERF] a'))
          Perf.Add('tick',0.001)
          assert(Perf.Report('[PSG_PERF] b'))
          Perf.Add('tick',0.001)
          assert(not Perf.Report('[PSG_PERF] c'))
          local last=logs[table.getn(logs)]
          assert(string.find(last,'reporting=stopped',1,true),last)
          local before=table.getn(logs)
          assert(not Perf.Report('[PSG_PERF] d'))
          assert(table.getn(logs)==before)
        ''')

    def test_frame_window_measures_slow_frames(self):
        self.runlua('''
          Perf=GetPerf(); Perf.Reset()
          for i=1,9 do Perf.Frame(0.033) end
          Perf.Frame(0.2)
          assert(Perf.FrameReport('[PSG_PERF] ui_frame'))
          local line=logs[table.getn(logs)]
          assert(string.find(line,'frames=10',1,true),line)
          assert(string.find(line,'over100=1',1,true),line)
          assert(string.find(line,'max_ms=200.00',1,true),line)
          assert(Perf.SlowFrame(0.2,'detail=1'))
          assert(not Perf.SlowFrame(0.05,'detail=2'))
          local slow=logs[table.getn(logs)]
          assert(string.find(slow,'slow_frame',1,true),slow)
        ''')

    def test_slow_frame_records_are_bounded(self):
        self.runlua('''
          Perf=GetPerf(); Perf.Reset(); Perf.MAX_SLOW=2
          assert(Perf.SlowFrame(0.5,'a'))
          assert(Perf.SlowFrame(0.5,'b'))
          assert(not Perf.SlowFrame(0.5,'c'))
          local slow=0
          for _,line in ipairs(logs) do if string.find(line,'slow_frame',1,true) then slow=slow+1 end end
          assert(slow==2,'expected two bounded slow frames, got '..slow)
        ''')

    def test_missing_clock_degrades_to_noop(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          logs={} function LOG(text) table.insert(logs,text) end
          saved=os; os=nil
        ''')
        perf = lua.execute((MOD / 'lua/perf.lua').read_text(encoding='utf-8'))
        lua.globals().Perf = perf
        lua.execute('''
          assert(Perf.available==false)
          assert(Perf.Now()==nil)
          assert(Perf.Since(nil)==nil)
          Perf.Add('tick',Perf.Since(Perf.Now()))
          Perf.Frame(Perf.Since(Perf.Now()) or 0)
          assert(Perf.Report('[PSG_PERF] noClock'))
          assert(not Perf.SlowFrame(Perf.Since(Perf.Now()) or 0))
        ''')

    def test_module_survives_a_throwing_logger(self):
        self.runlua('''
          Perf=GetPerf(); Perf.Reset()
          function LOG() error('logger_failed',0) end
          Perf.Add('tick',0.001)
          assert(Perf.Report('[PSG_PERF] throwing')==false)
        ''')


class ServicePublishTests(unittest.TestCase):
    def setUp(self):
        with patch.object(fixture, 'MOD', MOD):
            fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.execute((MOD / 'lua/service.lua').read_text(encoding='utf-8'))

    def runlua(self, text): return self.lua.execute(text)

    def settle(self, resumes=4):
        """Drive the service thread until the mock payload stops changing."""
        self.runlua(f'''
          Request(Runtime,1,'configure',{{root}})
          co=coroutine.create(threads[1])
          for i=1,{resumes} do assert(coroutine.resume(co)) end
          settled=Sync.SquadAssemblyPlaytest
        ''')

    def test_unchanged_window_keeps_the_published_payload(self):
        self.settle()
        self.runlua('''
          assert(coroutine.resume(co))                      -- tickBody at the same tick
          assert(rawequal(Sync.SquadAssemblyPlaytest,settled),'identical payload was republished')
          assert(coroutine.resume(co))
          assert(rawequal(Sync.SquadAssemblyPlaytest,settled))
        ''')

    def test_heartbeat_republishes_a_fresh_tick(self):
        self.settle()
        self.runlua('''
          now=now+10; assert(coroutine.resume(co))
          -- Content is unchanged, so only the tick field would differ: nothing is sent.
          assert(rawequal(Sync.SquadAssemblyPlaytest,settled))
          now=now+30; assert(coroutine.resume(co))
          assert(not rawequal(Sync.SquadAssemblyPlaytest,settled),'heartbeat did not refresh the payload')
          assert(Sync.SquadAssemblyPlaytest.tick==now)
        ''')

    def test_request_and_message_always_publish(self):
        self.settle()
        self.runlua('''
          Request(Runtime,1,'configure',{root})
          assert(not rawequal(Sync.SquadAssemblyPlaytest,settled),'request was suppressed')
          assert(Sync.SquadAssemblyPlaytest.armies[1].message~=nil)
        ''')

    def test_order_hint_and_native_observation_do_not_publish(self):
        """215 hints in game_28292236 each rebuilt and serialized a payload."""
        self.settle()
        self.runlua("""
          local before=Sync.SquadAssemblyPlaytest
          Request(Runtime,1,'order_hint',{},nil,{requestId=991})
          assert(rawequal(Sync.SquadAssemblyPlaytest,before),'order hint published a payload')
          Request(Runtime,1,'native_route_observe',{},nil,{observedTick=0})
          assert(rawequal(Sync.SquadAssemblyPlaytest,before),'native observation published a payload')
          -- A real request directly afterwards must still publish.
          Request(Runtime,1,'configure',{root})
          assert(not rawequal(Sync.SquadAssemblyPlaytest,before),'a real request was suppressed')
        """)

    def test_changed_snapshot_is_published_without_waiting_for_heartbeat(self):
        self.settle()
        self.runlua('''
          local id=Sync.SquadAssemblyPlaytest.armies[1].snapshot.id
          Request(Runtime,1,'clear_squads',{},nil,{groupId=id})
          assert(not rawequal(Sync.SquadAssemblyPlaytest,settled),
            'a content change waited for the heartbeat instead of publishing')
          assert(Sync.SquadAssemblyPlaytest.armies[1].message~=nil)
        ''')


class ServicePerfIntegrationTests(unittest.TestCase):
    """The real perf module must be reachable from service.lua and report."""

    def setUp(self):
        with patch.object(fixture, 'MOD', MOD):
            fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().PerfModule = self.lua.execute((MOD / 'lua/perf.lua').read_text(encoding='utf-8'))
        self.lua.execute("""
          __active_mods={{uid='platoon_squad_generator_108',location='/mod'}}
          -- FAF-shaped: import() returns the module ENVIRONMENT. Only globals
          -- defined by the file are visible; the returned table is not.
          function import(path)
            if path=='/mod/lua/perf.lua' then
              return {GetPerf=function() return PerfModule end}
            end
            error('unexpected import: '..tostring(path),0)
          end
          logs={}
          function LOG(text) table.insert(logs,text) end
          WARN=LOG
        """)
        # runtime.lua resolves the optional perf module at load time, so reload
        # it after the import mock exists: that also proves TUNING.Perf wiring.
        self.lua.globals().Runtime = self.lua.execute((MOD / 'lua/runtime.lua').read_text(encoding='utf-8'))
        self.lua.execute((MOD / 'lua/service.lua').read_text(encoding='utf-8'))

    def runlua(self, text): return self.lua.execute(text)

    def test_sim_window_reports_once_per_300_ticks(self):
        self.runlua("""
          Request(Runtime,1,'configure',{root})
          co=coroutine.create(threads[1])
          for i=1,300 do
            now=now+10
            assert(coroutine.resume(co))
          end
          local reported=0
          for _,line in ipairs(logs) do
            if string.find(line,'[PSG_PERF] sim win=',1,true) then reported=reported+1 end
          end
          assert(reported==0,'reported before the 300-tick window: '..reported)
          now=now+10
          assert(coroutine.resume(co))
          reported=0
          local line=nil
          for _,text in ipairs(logs) do
            if string.find(text,'[PSG_PERF] sim win=',1,true) then reported=reported+1; line=text end
          end
          assert(reported==1,'expected exactly one sim report, got '..reported)
          assert(string.find(line,'win=1',1,true),line)
          assert(string.find(line,'tick=',1,true),line)
          assert(string.find(line,'tick_total=',1,true),line)
          assert(string.find(line,'publish',1,true),line)
          assert(PerfModule.reports==1)
          local init=0
          for _,text in ipairs(logs) do
            if string.find(text,'[PSG_PERF] sim_init status=ok',1,true) then init=init+1 end
          end
          assert(init==1,'expected one sim_init status=ok line, got '..init)
        """)

    def test_module_without_accessor_is_reported_not_silent(self):
        with patch.object(fixture, 'MOD', MOD):
            fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.execute("""
          __active_mods={{uid='platoon_squad_generator_108',location='/mod'}}
          function import(path) return {} end   -- env with no GetPerf and no Add
          logs={}
          function LOG(text) table.insert(logs,text) end
          WARN=LOG
        """)
        self.lua.globals().Runtime = self.lua.execute((MOD / 'lua/runtime.lua').read_text(encoding='utf-8'))
        self.lua.execute((MOD / 'lua/service.lua').read_text(encoding='utf-8'))
        self.runlua("""
          local unavailable=0
          for _,text in ipairs(logs) do
            if string.find(text,'[PSG_PERF] sim_init status=unavailable',1,true) then unavailable=unavailable+1 end
          end
          assert(unavailable==1,'a missing perf module must be visible in the log, got '..unavailable)
        """)

    def test_publish_skip_counters_are_visible(self):
        self.runlua("""
          Request(Runtime,1,'configure',{root})
          co=coroutine.create(threads[1])
          for i=1,20 do
            now=now+10
            assert(coroutine.resume(co))
          end
          local skip=PerfModule.SnapshotOf('publish_skip')
          local sent=PerfModule.SnapshotOf('publish')
          assert(sent.count>0,'no publish was recorded')
          assert(skip.count>0,'unchanged windows were not skipped: skip='..tostring(skip.count))
        """)


class InstrumentationWiringTests(unittest.TestCase):
    """Guard the wiring the unit tests cannot execute (real UI frame callback)."""

    def test_ui_frame_and_work_counters_are_wired(self):
        ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        for needle in ("S.Perf.Frame(delta or 0)", "S.Perf.SlowFrame(delta or 0)",
                       "'[PSG_PERF] ui_frame'", "'[PSG_PERF] ui_work'",
                       "S.Perf.Add('apply'", "S.Perf.Add('render'",
                       "S.Perf.Add(item.name"):
            self.assertIn(needle, ui)

    def test_runtime_sections_are_wired_through_tuning(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        for needle in ("Perf=PERF or", "local P=TUNING.Perf or PERF_NOOP",
                       "P.Add('autoscan'", "P.Add('dispatch_check'",
                       "P.Add('groups_scan'", "P.Add('stage'", "P.Add('discovery'",
                       "P.Add('production'", "P.Add('tick_total'"):
            self.assertIn(needle, runtime)

    def test_service_skips_unchanged_publish_and_excludes_volatile_ticks(self):
        service = (MOD / 'lua/service.lua').read_text(encoding='utf-8')
        for needle in ("local VOLATILE_FIELDS={tick=true,replyTick=true,replies=true}",
                       "local PUBLISH_HEARTBEAT=30", "Perf.Count('publish_skip')",
                       "if entry.message~=nil or entry.requestId~=nil then forced=true end",
                       "if unchanged and not forced and not heartbeat then"):
            self.assertIn(needle, service)


if __name__ == '__main__':
    unittest.main()
