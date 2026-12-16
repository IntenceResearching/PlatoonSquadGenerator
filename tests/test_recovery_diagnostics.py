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
          setup(); obstacle=make(900,false); obstacle.bp='engineer'
          obstacle.q={{commandType=25}}; function GetUnitsInRect() return {obstacle} end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          function countOcc()
            local n=0; for _,s in ipairs(logs) do if string.find(s,'[PSG_OCCUPANCY]',1,true) then n=n+1 end end; return n
          end
          first=countOcc(); assert(first>0 and first<=25)
          assert(obstacle.q[1].commandType==25 and table.getn(calls)==0)
          now=60; rt:Tick(); assert(countOcc()==first)
          now=130; rt:Tick(); assert(countOcc()>first and countOcc()<=first+25)
        ''')

    def test_missing_diagnostic_attributes_do_not_fault(self):
        self.runlua('''
          setup(); obstacle=make(900,false)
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
          assert(table.getn(orders)==2 and g.production.issued.tank==2 and g.production.issued.scout==1)
          assert(table.getn(cleared)==0)
        ''')
