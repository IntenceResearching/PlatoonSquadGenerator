"""Read-only UI route snapshots: never a proof that queue trimming is safe."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

ROOT=Path(__file__).resolve().parents[1]


class RouteDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().D=self.lua.execute((ROOT/'mods/current/PlatoonSquadGenerator/lua/route_diagnostics.lua').read_text())
        self.lua.execute('''
          logs={}; reads={}; units={}
          function write(s) table.insert(logs,s) end
          function resolve(id) table.insert(reads,id); return units[id] end
          function make(id,q,army)
            units[id]={q=q,IsDead=function(self) return self.dead end,GetArmy=function() return army or 1 end,
                GetCommandQueue=function(self) return self.q end}
            return units[id]
          end
          snapshot={entityId=10,diagnosticUnits={}}
        ''')

    def test_captures_ui_types_ids_and_positions_without_changing_queue(self):
        self.lua.execute('''
          factory=make(10,{{type='Move',ID=1,position={10,0,20}},{type='Patrol',ID=2,position={30,0,40}}})
          candidate=make(20,{{type='Move',ID=5,position={1,0,2}},{type='Move',ID=1,position={10,0,20}}})
          snapshot.diagnosticUnits={{entityId=20}}
          f=factory.q; c=candidate.q; n=D.Emit(snapshot,1,resolve,write)
          assert(factory.q==f and candidate.q==c and n==6)
        ''')
        self.assertIn('command_id=2 x=30 z=40',self.lua.eval('logs[3]'))
        self.assertEqual(self.lua.eval('table.getn(reads)'),2)

    def test_caps_entities_and_entries_with_truncation_marker(self):
        self.lua.execute('''
          local q={}; for i=1,100 do q[i]={type='Patrol',ID=i,position={i,0,i}} end
          make(10,q)
          for i=20,40 do make(i,q); table.insert(snapshot.diagnosticUnits,{entityId=i}) end
          n=D.Emit(snapshot,1,resolve,write)
        ''')
        self.assertEqual(self.lua.eval('table.getn(reads)'),9)
        self.assertEqual(self.lua.eval('n'),73)
        self.assertIn('truncated=true',self.lua.eval('logs[1]'))

    def test_foreign_dead_or_missing_objects_are_not_read(self):
        self.lua.execute('''
          f=make(10,{},2); function f:GetCommandQueue() error('must not read enemy') end
          d=make(20,{}); d.dead=true; snapshot.diagnosticUnits={{entityId=20},{entityId=30}}
          n=D.Emit(snapshot,1,resolve,write)
        ''')
        self.assertEqual(self.lua.eval('n'),3)
        self.assertTrue(self.lua.eval("string.find(logs[1],'unavailable',1,true)~=nil"))

    def test_queue_error_is_isolated_and_strings_do_not_inject_log_lines(self):
        self.lua.execute('''
          f=make(10,{}); function f:GetCommandQueue() error('read failed') end
          make(20,{{type='Patrol\\nFAKE',ID=2,position={0/0,0,math.huge}}})
          snapshot.diagnosticUnits={{entityId=20}}; n=D.Emit(snapshot,1,resolve,write)
        ''')
        self.assertIn('read_failed',self.lua.eval('logs[1]'))
        self.assertNotIn('\n',self.lua.eval('logs[3]'))
        self.assertIn('x=? z=?',self.lua.eval('logs[3]'))
