"""v110: FAF/LuaPlus types native functions as 'cfunction'.

game_28292578.log proved this in the field:

    [PSG_PLAYTEST] group=1 event=influence_queue_rejected factory=11
        reason=count_api_missing detail=cfunction

v109 used `type(x)=='function'` for every engine API, so the engine's own
`GetNumBuildOrders`/`GetCommandQueue`/`LOG` were treated as absent: yellow and
red production could never start, every [PSG_PERF] report was dropped, and no
unit icon was ever set.  These tests make `type()` answer 'cfunction' for every
function, exactly like the engine, and require the mod to keep working.
"""
from pathlib import Path
from unittest.mock import patch
import unittest
from lupa.lua51 import LuaRuntime

import test_playtest_runtime as fixture
import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-110/PlatoonSquadGenerator'

# Every Lua function becomes a cfunction, the way the engine reports its own.
CFUNCTION_TYPE = '''
realType=type
type=function(value)
    local t=realType(value)
    if t=='function' then return 'cfunction' end
    return t
end
'''

RESTORE_TYPE = 'type=realType'


class PerfLoggerTests(unittest.TestCase):
    """The perf module must find the engine logger and the engine clock."""

    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('logs={} function LOG(text) table.insert(logs,text) end WARN=LOG')
        self.lua.execute(CFUNCTION_TYPE)

    def runlua(self, text): return self.lua.execute(text)

    def test_report_reaches_the_engine_log_with_cfunction_logger(self):
        self.lua.execute((MOD / 'lua/perf.lua').read_text(encoding='utf-8'))
        self.runlua('''
          Perf=GetPerf()
          assert(Perf.Report('[PSG_PERF] sim','groups=1'),'the report was dropped')
          assert(table.getn(logs)==1,'no line reached LOG: '..tostring(table.getn(logs)))
          assert(string.find(logs[1],'[PSG_PERF] sim',1,true),logs[1])
        ''')

    def test_api_types_names_the_engine_flavour(self):
        self.lua.execute((MOD / 'lua/perf.lua').read_text(encoding='utf-8'))
        line = self.runlua('return GetPerf().ApiTypes()')
        self.assertIn('LOG=cfunction', line)
        self.assertIn('WARN=cfunction', line)


class ChainDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('logs={} function LOG(text) table.insert(logs,text) end WARN=LOG')
        self.lua.execute('function GetGameTick() return 7 end')
        self.lua.execute(CFUNCTION_TYPE)

    def test_annotation_and_report_work_with_cfunction_logger(self):
        # annotation stays silent by design; Report is the throttled logger and
        # it must reach LOG even when the engine reports LOG as a cfunction.
        self.lua.execute((MOD / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        text = self.lua.execute('''
          D=GetChainDiagnostics()
          local fn=D.Wrap('test',function() error('boom',0) end)
          pcall(fn)
          local reported=D.Report('reported')
          return tostring(D.Errors[1])..'|'..tostring(reported)
        ''')
        # the annotation of the wrapped failure keeps its own path
        self.assertIn('path=test', text.split('|')[0])
        logs = self.lua.execute('return table.getn(logs)')
        self.assertGreater(logs, 0, 'the chain diagnostic Report was dropped')


class ProductionCfunctionTests(unittest.TestCase):
    """The exact refusal from the field must be gone."""

    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua('''
          setup(); root.q={}; root.paused=false; root.PSGNativeRepeat=false
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          function root:GetNumBuildOrders()
            local n=0
            for _,c in ipairs(self.q) do if c.commandType==7 then n=n+1 end end
            return n
          end
        ''')

    def runlua(self, text): return self.lua.execute(text)

    def test_queue_snapshot_accepts_a_cfunction_api(self):
        self.runlua(CFUNCTION_TYPE)
        try:
            ok = self.runlua('''
              local snapshot,reason,detail=rt:InfluenceQueueSnapshot(root)
              return tostring(snapshot~=nil)..'/'..tostring(reason)..'/'..tostring(detail)
            ''')
        finally:
            self.runlua(RESTORE_TYPE)
        self.assertEqual(ok.split('/')[0], 'true', ok)

    def test_red_production_enable_is_not_refused_as_unknown_queue(self):
        self.runlua('''
          rt:Action(1,'influence_cycle',{},nil,
            {groupId=g.id,expectedRevision=g.revision,expectedInfluenceRevision=rt.influenceRevision})
          rt:Action(1,'influence_cycle',{},nil,
            {groupId=g.id,expectedRevision=g.revision,expectedInfluenceRevision=rt.influenceRevision})
          assert(rt:InfluenceMode()=='red',rt:InfluenceMode())
        ''')
        self.runlua(CFUNCTION_TYPE)
        try:
            key = self.runlua('''
              local r=rt:Action(1,'production_enable',{},nil,
                {groupId=g.id,expectedRevision=g.revision,nativeRepeat=false})
              return tostring(r and r.key)
            ''')
        finally:
            self.runlua(RESTORE_TYPE)
        self.assertNotEqual(key, 'production_queue_unknown')


class OverlayPaths:
    def __truediv__(self, name):
        if name in ('lua/ui.lua', 'lua/localization.lua', 'lua/chain_diagnostics.lua',
                    'lua/perf.lua'):
            return MOD / name
        return ROOT / 'mods/current/PlatoonSquadGenerator' / name


class ObserveDiagnosticsTests(unittest.TestCase):
    """A skipped route sample must say why instead of disappearing silently."""

    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)

    def runlua(self, text): return self.lua.execute(text)

    def test_skip_reason_is_logged_when_the_snapshot_has_no_plans(self):
        self.runlua('''
          Update({army=1,
            groups={ {id=1,rootEntityId=10,status="running",factories={ {entityId=10} }} },
            snapshot={id=1,entityId=10,state='running',revision=3,influenceMode='green',
              influenceRevision=1,items={},route={},plans={},catalogue={'tank'},
              production={enabled=false},total=0}})
          overlay:OnFrame(1.4)
          local found=false
          for _,text in ipairs(messages) do
            if string.find(text,'observe_skip reason=no_plans',1,true) then found=true end
          end
          assert(found,'the skipped observation was silent')
        ''')

    def test_saved_reply_clears_dirty_even_when_the_snapshot_moved(self):
        # v108 compared the reply with S.snapshot.id, so a moved snapshot left
        # the editor dirty forever; a dirty editor is also what silenced the
        # route observation.  After plans_saved the sampler must run again.
        self.runlua("""
          Update({army=1,
            groups={ {id=1,rootEntityId=10,status="running",factories={ {entityId=10} }} },
            snapshot={id=1,entityId=10,state='running',revision=3,influenceMode='green',
              influenceRevision=1,items={},route={},plans={},catalogue={'tank'},
              production={enabled=false},total=0}})
          buttons['Составы']:OnClick(); buttons['+ Сквад']:OnClick()
          buttons['unit_slot_1']:OnClick()
          buttons['Сохранить сквады']:OnClick()
          local request=sent[table.getn(sent)].Args.requestId
          Update({army=1,requestId=request,message={key='plans_saved'},
            groups={ {id=1,rootEntityId=10,status="running",factories={ {entityId=10} }} },
            snapshot={id=1,entityId=10,state='running',revision=4,influenceMode='green',
              influenceRevision=1,items={},route={},plans={ {items={},repeats=1,formation='GrowthFormation'} },
              catalogue={'tank'},production={enabled=false},total=0}})
          overlay:OnFrame(1.4)
          local sentSample=false
          for _,text in ipairs(messages) do
            if string.find(text,'[PSG_PLAYTEST_UI] observe group=',1,true) then sentSample=true end
            assert(not string.find(text,'observe_skip reason=dirty',1,true),text)
          end
          assert(sentSample,'the route sampler stayed blocked after plans_saved')
        """)
