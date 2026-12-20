"""Execute packaged v112, v113 and v114 paths in stock Lua 5.0, with mocked engine/UI APIs.

The existing Python fixture contains the common Lua mock environment. Reuse
its literal rather than silently maintaining a second divergent copy. These
checks still do not reproduce LuaPlus, engine userdata or multiplayer.
"""
import ast
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'releases/PlatoonSquadGenerator-112.zip'
PREFIX = 'PlatoonSquadGenerator/'


def fixture_source(filename, classname):
    tree = ast.parse((ROOT / 'tests' / filename).read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == classname)
    setup = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'setUp')
    literals = [n.args[0].value for n in ast.walk(setup)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == 'execute' and n.args
                and isinstance(n.args[0], ast.Constant)
                and isinstance(n.args[0].value, str) and len(n.args[0].value) > 1000]
    if len(literals) != 1:
        raise ValueError('expected exactly one Lua mock setup in ' + filename)
    return literals[0]


@unittest.skipUnless(os.environ.get('LUA50'), 'set LUA50 to a stock Lua 5.0 executable')
class StockLua50ExecutionTests(unittest.TestCase):
    archive = ARCHIVE

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)
        with ZipFile(self.archive) as archive:
            for name in archive.namelist():
                if name.startswith(PREFIX + 'lua/') and name.endswith('.lua'):
                    (self.tmp / Path(name).name).write_bytes(archive.read(name))
        self.base = str(self.tmp).replace('\\', '/') + '/'

    def run_lua(self, script):
        path = self.tmp / 'scenario.lua'
        path.write_text(script, encoding='utf-8')
        proc = subprocess.run([os.environ['LUA50'], str(path)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + '\n' + proc.stderr)

    def runtime_setup(self):
        return ("local base=" + repr(self.base) + "\n"
                "assert(_VERSION=='Lua 5.0' and string.match==nil and math.huge==nil)\n"
                "PSGChainDiagnostics108=assert(loadfile(base..'chain_diagnostics.lua'))()\n"
                "L=assert(loadfile(base..'localization.lua'))()\n"
                "Runtime=assert(loadfile(base..'runtime.lua'))()\n"
                + fixture_source('test_playtest_runtime.py', 'PlaytestRuntimeTests') + '\n')

    def test_diagnostic_wrappers_keep_nil_arguments_returns_and_errors(self):
        self.run_lua("local base=" + repr(self.base) + '''
          local D=assert(loadfile(base..'chain_diagnostics.lua'))()
          local function pack(...) return arg end
          local function values(...) return arg.n,arg[1],arg[2],arg[3],arg[4] end
          local result=pack(D.Wrap('nil_test',values)(1,nil,false,nil))
          assert(result.n==5 and result[1]==4 and result[2]==1 and result[3]==nil
                 and result[4]==false and result[5]==nil)
          local protected=pack(D.Pcall(function() return 1,nil end))
          assert(protected.n==3 and protected[1]==true and protected[2]==1 and protected[3]==nil)
          local empty=pack(D.Wrap('empty',function() end)())
          assert(empty.n==0)
          local inner=D.Wrap('inner',function() error('probe',0) end)
          local outer=D.Wrap('outer',function() return inner() end)
          local ok,err=pcall(outer)
          local parsed=D.Parse(err)
          assert(not ok and parsed and parsed.path=='outer>inner' and parsed.cause=='probe')
          assert(D.ErrorCount==1 and D.ActiveDepth()==0)
        ''')

    def test_runtime_production_on_nonempty_queue_and_string_id(self):
        self.run_lua(self.runtime_setup() + '''
          root.id='10'; setup(); root.q={}; root.paused=false; root.PSGNativeRepeat=false
          local result=rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          assert(result.key=='plans_saved')
          function root:GetNumBuildOrders()
            local n=0
            for _,c in ipairs(self.q) do if c.commandType==7 then n=n+1 end end
            return n
          end
          table.insert(root.q,{commandType=7})
          local snapshot,reason=rt:InfluenceQueueSnapshot(root)
          assert(snapshot and reason==nil and snapshot.total==1)
          for i=1,2 do
            result=rt:Action(1,'influence_cycle',{},nil,
              {groupId=g.id,expectedRevision=g.revision,expectedInfluenceRevision=rt.influenceRevision})
          end
          assert(rt:InfluenceMode()=='red')
          result=rt:Action(1,'production_enable',{},nil,
            {groupId=g.id,expectedRevision=g.revision,nativeRepeat=false})
          assert(result.key=='production_started', tostring(result.key))
          assert(not g.fault)
        ''')

    def test_runtime_refuses_nonfinite_and_sparse_queues(self):
        self.run_lua(self.runtime_setup() + '''
          function root:GetNumBuildOrders() return 1 end
          root.q={{commandType=0/0}}
          local snapshot,reason=rt:InfluenceQueueSnapshot(root)
          assert(not snapshot and reason=='command_value',tostring(reason))
          root.q={[1]={commandType=7},[3]={commandType=7}}
          snapshot,reason=rt:InfluenceQueueSnapshot(root)
          assert(not snapshot and (reason=='queue_key' or reason=='queue_sparse'),tostring(reason))
        ''')

    def test_runtime_two_complete_batches(self):
        self.run_lua(self.runtime_setup() + '''
          setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()
          if g.sent==0 then
            assert(a.moveTo and b.moveTo); drive(a); drive(b); now=34; rt:Tick()
          end
          assert(g.sent==1 and not g.fault)
          local olda,oldb=a.q,b.q
          c=build(root,103); d=build(root,104); now=60; rt:Tick()
          if g.sent==1 then
            assert(c.moveTo and d.moveTo); drive(c); drive(d); now=64; rt:Tick()
          end
          assert(g.sent==2 and not g.fault and a.q==olda and b.q==oldb)
          assert(table.getn(g.units)==0 and table.getn(root.q)==2 and root.paused)
        ''')

    def test_ui_save_with_numeric_selection_and_string_entity_id(self):
        setup = ("local base=" + repr(self.base) + '''
          PSGChainDiagnostics108=assert(loadfile(base..'chain_diagnostics.lua'))()
          localization=assert(loadfile(base..'localization.lua'))()
          counterModule=assert(loadfile(base..'factory_counters.lua'))()
          routeDiagnostics=assert(loadfile(base..'route_diagnostics.lua'))()
          markers=assert(loadfile(base..'map_markers.lua'))()
        ''' + fixture_source('test_playtest_integration.py', 'PlaytestUITests') + '''
          assert(loadfile(base..'ui.lua'))()
          frame.Width:Set(1568); frame.Height:Set(882); __testScale=0.8
          Create({name='Platoon Squad Generator',version=112,location='/mod'})
          buttons['Squad Manager']:OnClick()
        ''')
        self.run_lua(setup + '''
          Update({army=1,groups={{id=1,rootEntityId='10',status='running',factories={{entityId='10'}}}},
            snapshot={id=1,entityId='10',state='running',revision=3,influenceMode='green',
              influenceRevision=1,items={},route={},plans={},catalogue={'tank'},
              production={enabled=false},total=0}})
          selected={selectionFactory(10)}
          buttons['Составы']:OnClick(); buttons['+ Сквад']:OnClick()
          buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)>0 and sent[table.getn(sent)].Args.action=='plans_save')
          assert(sent[table.getn(sent)].Args.editorEntityId==10)
        ''')


    def test_order_hint_retry_rejects_cfunction_in_v112_and_candidate_recovers(self):
        # The original handler can be a native function supplied by an engine or
        # another mod. Only that handler is modeled as cfunction: Lua-defined
        # diagnostic wrappers still have the normal 'function' type.
        ui = (self.tmp / 'ui.lua').read_text(encoding='utf-8')
        hook = ui.split('local function InstallOrderHint()', 1)[1].split('\nfunction Create(metadata)', 1)[0]
        old = "type(pending.previous)~='function'"
        if self.archive == ARCHIVE:
            self.assertEqual(hook.count(old), 1)
            variants = [(False, hook), (True, hook.replace(old, 'not callable(pending.previous)'))]
        else:
            self.assertNotIn(old, hook)
            self.assertIn('not callable(pending.previous)', hook)
            variants = [(True, hook)]
        for candidate, source in variants:
            # v112 demonstrates the historical failure and an in-memory candidate;
            # v113 must pass with the actual unmodified packaged source.
            self.run_lua("local base=" + repr(self.base) + "\n" + r'''
              local D=assert(loadfile(base..'chain_diagnostics.lua'))()
              function callable(value) local t=type(value); return t=='function' or t=='cfunction' end
              logs={}; callbacks=0; previousCalls=0
              function LOG(s) table.insert(logs,s) end
              WARN=LOG
              function GetGameTime() return 0 end
              function GetSelectedUnits() return {{GetEntityId=function() return 10 end}} end
              function SimCallback() callbacks=callbacks+1 end
              original=function() previousCalls=previousCalls+1; return 42 end
              cm={OnCommandIssued=original}
              function import() return cm end
              local realType=type
              type=function(v) if v==original then return 'cfunction' end; return realType(v) end
            ''' + 'local function install()' + source + '\n' + r'''
              local realRawset=rawset
              local failMarker=true
              rawset=function(t,k,v)
                if t==cm and k=='psgOrderHint' and v~=nil and failMarker then error('marker_denied',0) end
                return realRawset(t,k,v)
              end
              local ok=pcall(install)
              assert(not ok and cm.OnCommandIssued==original and rawget(cm,'psgOrderHintPending'))
              failMarker=false
              local retry,err=pcall(install)
            ''' + (r'''
              assert(retry,tostring(err))
              assert(rawget(cm,'psgOrderHint')==true and rawget(cm,'psgOrderHintPending')==nil)
              assert(cm.OnCommandIssued({})==42 and previousCalls==1 and callbacks==1)
            ''' if candidate else r'''
              assert(not retry and string.find(err,'retry journal is invalid',1,true))
              assert(cm.OnCommandIssued==original and rawget(cm,'psgOrderHintPending'))
            '''))


class V113StockLua50ExecutionTests(StockLua50ExecutionTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-113.zip'


class V114StockLua50ExecutionTests(StockLua50ExecutionTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-114.zip'

class V115StockLua50ExecutionTests(StockLua50ExecutionTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-115.zip'


class V116StockLua50ExecutionTests(StockLua50ExecutionTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-116.zip'

class V117StockLua50ExecutionTests(StockLua50ExecutionTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-117.zip'


class V118StockLua50ExecutionTests(StockLua50ExecutionTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-118.zip'


if __name__ == '__main__':
    unittest.main()
