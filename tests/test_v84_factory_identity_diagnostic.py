"""Identity/Guard diagnostics never authorize a failed observation."""
import unittest
from pathlib import Path
import test_playtest_runtime as fixture

SOURCE = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class FactoryIdentityDiagnosticTests(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua

    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.execute('ScenarioInfo={size={512,512}}')
        self.lua.globals().Runtime = self.lua.execute(SOURCE.read_text())
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root).key=='m05'); g=rt.current[1]; logs={}
          function countlog(prefix)
            local n=0; for _,s in ipairs(logs) do if string.find(s,prefix,1,true) then n=n+1 end end
            return n
          end
          function lastlog(prefix)
            for i=table.getn(logs),1,-1 do if string.find(logs[i],prefix,1,true) then return logs[i] end end
          end
        ''')

    def test_failed_read_is_reported_and_root_remains_unavailable(self):
        self.runlua('''
          function root:GetBlueprint() error('engine read error') end
          local snapshot=rt:Snapshot(1); assert(snapshot.rootLost and snapshot.state=='fault')
          local line=lastlog('[PSG_ROOT_DIAG]'); assert(line and string.find(line,'reason=blueprint_read_error',1,true))
          rt:Groups(1); rt:Groups(1); assert(countlog('[PSG_ROOT_DIAG]')==1)
          now=100; rt:Groups(1); assert(countlog('[PSG_ROOT_DIAG]')==2)
          assert(rt:Action(1,'power',{}).key=='group_unavailable' and table.getn(calls)==0)
        ''')

    def test_invalid_id_type_does_not_authorize_operation(self):
        self.runlua('''
          function root:GetEntityId() return '10' end
          local groups=rt:Groups(1); assert(groups[1].rootLost)
          local line=lastlog('[PSG_ROOT_DIAG]'); assert(string.find(line,'reason=id_type detail=string',1,true))
          assert(rt:Action(1,'power',{}).key=='group_unavailable' and table.getn(calls)==0)
        ''')

    def test_missing_blueprint_identity_recorded_without_crash(self):
        self.runlua('''
          local other=make(11,true); template(other)
          function other:GetBlueprint() return {} end
          assert(rt:Configure(1,other).key=='m05')
          local line=lastlog('[PSG_ROOT_DIAG]')
          assert(line and string.find(line,'reason=identity_not_recorded',1,true))
        ''')

    def test_each_failed_stage_stops_before_later_probes(self):
        cases = [
            ("root.Dead=true", 'dead_confirmed'),
            ("setmetatable(root,{__index=function(_,k) if k=='Dead' then error('unreadable') end end})", 'dead_read_error'),
            ("root.Dead='unknown'", 'dead_unknown'),
            ("function root:GetArmy() error('unreadable') end", 'owner_read_error'),
            ("function root:GetArmy() return nil end", 'owner_unknown'),
            ("root.army=2", 'owner_changed'),
            ("function root:GetEntityId() error('unreadable') end", 'id_read_error'),
            ("function root:GetEntityId() return '10' end", 'id_type'),
            ("function root:GetBlueprint() error('unreadable') end", 'blueprint_read_error'),
            ("function root:GetBlueprint() return nil end", 'blueprint_type'),
        ]
        for setup, reason in cases:
            with self.subTest(reason=reason):
                self.setUp()
                self.runlua('''
                  readOwner=0; readId=0; readBlueprint=0
                  local getOwner=root.GetArmy; local getId=root.GetEntityId; local getBp=root.GetBlueprint
                  function root:GetArmy() readOwner=readOwner+1; return getOwner(self) end
                  function root:GetEntityId() readId=readId+1; return getId(self) end
                  function root:GetBlueprint() readBlueprint=readBlueprint+1; return getBp(self) end
                ''' + setup + '''
                  local s=rt:Snapshot(1)
                  assert(s.rootLost and s.rootCheckReason=="''' + reason + '''")
                  assert(rt:Groups(1)[1].rootCheckReason==s.rootCheckReason)
                ''')
                if reason.startswith('dead_'):
                    self.assertEqual(self.lua.eval('readOwner'), 0)
                    self.assertEqual(self.lua.eval('readId'), 0)
                    self.assertEqual(self.lua.eval('readBlueprint'), 0)
                elif reason.startswith('owner_'):
                    self.assertEqual(self.lua.eval('readId'), 0)
                    self.assertEqual(self.lua.eval('readBlueprint'), 0)
                elif reason.startswith('id_'):
                    self.assertEqual(self.lua.eval('readBlueprint'), 0)

    def test_failed_root_check_suspends_new_commands_without_erasing_ledger(self):
        self.runlua('''
          g.production={enabled=true,status='ready',issued={tank=1},active={},army=1}
          local p=g.production; rt.productionLocks[root]=p
          function root:GetBlueprint() error('temporary read error') end
          now=10; rt:Tick()
          local s=rt:Snapshot(1)
          assert(s.rootLost and s.rootCheckReason=='blueprint_read_error')
          assert(s.production.enabled and s.production.status=='root_check_wait')
          assert(p.issued.tank==1 and not p.blocked and table.getn(calls)==0 and table.getn(cleared)==0)
          function root:GetBlueprint() return {BlueprintId='factory',CategoriesHash={FACTORY=true}} end
          s=rt:Snapshot(1); assert(not s.rootLost and s.production.enabled and p.issued.tank==1)
        ''')

    def test_guard_change_diagnostic_does_not_issue_orders(self):
        self.runlua('''
          local other=make(12,true); root.guard=other
          now=10; rt:Tick()
          assert(g.fault=='factory_or_guard_changed')
          local line=lastlog('[PSG_FACTORY_DIAG]')
          assert(line and string.find(line,'root=true',1,true) and string.find(line,'reason=root_guarding',1,true))
          assert(rt:Snapshot(1).guardCheckReason=='root_guarding')
          assert(rt:Groups(1)[1].guardCheckReason=='root_guarding')
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        ''')


if __name__ == '__main__': unittest.main()
