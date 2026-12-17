"""Read-only instrumentation mocks; not a proof of FAF queue or sim semantics."""
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production


class OccupancyDiagnosticsTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_bounded_sample_does_not_command_obstacle(self):
        self.runlua('''
          setup(); obstacle=make(900,true); obstacle.q={{commandType=25}}; saved=obstacle.q
          if Runtime.SelectRallyPoint then function obstacle:GetBlueprint() error('unknown') end end
          local reads=0; function GetUnitsInRect() reads=reads+1; return {obstacle} end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          function countOcc()
            local n=0; for _,s in ipairs(logs) do
              if string.find(s,'[PSG_OCCUPANCY]',1,true) or string.find(s,'event=approach_wait reason=friendly_at_rally',1,true) then n=n+1 end
            end; return n
          end
          if Runtime.SelectRallyPoint then
            assert(g.assemblyResolutionBlocked=='unknown_size' and reads>0 and reads<=25)
            assert(obstacle.q==saved and table.getn(calls)==0 and g.sent==0)
            for _,u in ipairs(cleared) do assert(u~=obstacle) end
            return
          end
          first=countOcc(); assert(first>0 and first<=25 and reads>0 and reads<=25)
          assert(obstacle.q==saved and obstacle.q[1].commandType==25 and table.getn(calls)==0 and g.sent==0)
          now=60; rt:Tick(); assert(countOcc()==first)
          now=130; rt:Tick(); assert(countOcc()>first and countOcc()<=first+25)
          assert(not g.fault and obstacle.q==saved and table.getn(calls)==0 and g.sent==0)
          for _,u in ipairs(cleared) do assert(u~=obstacle) end
        ''')

    def test_missing_diagnostic_attributes_do_not_fault(self):
        self.runlua('''
          setup(); obstacle=make(900,true)
          function obstacle:GetBlueprint() error('unavailable') end
          function GetUnitsInRect() return {obstacle} end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(not g.fault and g.sent==0 and table.getn(calls)==0)
        ''')


class RecoveryDiagnosticsTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev
    prepare = production.ManagerProductionTests.prepare

    def test_blocked_ledger_sample_is_bounded_and_never_reorders(self):
        self.prepare()
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          now=10; rt:Tick(); assert(g.production.blocked=='unknown_result')
          function countRecovery()
            local n=0; for _,s in ipairs(logs) do if string.find(s,'[PSG_RECOVERY]',1,true) then n=n+1 end end; return n
          end
          now=20; rt:Tick(); first=countRecovery(); assert(first==2)
          now=70; rt:Tick(); assert(countRecovery()==first)
          now=120; rt:Tick(); assert(countRecovery()==first+2)
          assert(table.getn(orders)==1 and g.production.issued.tank==2)
          assert(table.getn(cleared)==0)
        ''')
