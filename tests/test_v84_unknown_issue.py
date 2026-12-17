"""A matching build start does not prove which native request produced it."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84UnknownIssueTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')

    runlua = fixture.PlaytestRuntimeTests.runlua
    prepare = production.ManagerProductionTests.prepare

    def test_matching_starts_do_not_resolve_a_nil_zero_or_thrown_issue(self):
        for outcome in ('return nil', 'return 0', "error('unknown native outcome')"):
            with self.subTest(outcome=outcome):
                self.setUp(); self.prepare()
                self.runlua('''rt:SavePlans(g,{{items={{blueprint='tank',count=2},{blueprint='scout',count=1}},repeats=1}},true)''')
                self.runlua('function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); ' + outcome + ' end')
                self.runlua('''
                  rt:Tick(); assert(table.getn(orders)==1 and g.production.blocked=='unknown_result')
                  a=build(root,101); b=build(root,102)
                  assert(g.production.issued.tank==0 and table.getn(g.units)==2)
                  for t=10,1000,10 do now=t; rt:Tick() end
                  assert(table.getn(orders)==1 and g.production.blocked=='unknown_result' and not g.fault)
                  request('production_disable')
                  assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
                  assert(table.getn(orders)==1)
                ''')

    def test_foreign_release_waits_for_confirmed_handle_before_replacement(self):
        self.prepare()
        self.runlua('''
          -- Two builds have been observed, but the matching native handle is
          -- still outstanding. A visible foreign command is not permission to
          -- duplicate that request while its completion remains uncertain.
          rt:Tick(); a=build(root,101); b=build(root,102)
          assert(g.production.issued.tank==0 and handles[1].done==false)
          now=30; rt:Tick(); a.q={{commandType=10,x=200,z=200}}; local saved=a.q
          local n=table.getn(orders); local clears=table.getn(cleared); local callsBefore=table.getn(calls)
          for i=1,50 do now=now+1; rt:Tick() end
          assert(g.released==1 and g.production.blocked=='candidate_foreign_release')
          assert(table.getn(orders)==n and a.q==saved and a.q[1].x==200)
          assert(table.getn(cleared)==clears and table.getn(calls)==callsBefore and not g.fault)
          -- Once the known handle positively completes, exactly the missing
          -- tank is ordered; no command is issued to the released unit.
          handles[1].done=true; now=now+1; rt:Tick()
          assert(table.getn(orders)==n+1 and orders[n+1].bp=='tank' and orders[n+1].count==1)
          assert(a.q==saved and table.getn(cleared)==clears and table.getn(calls)==callsBefore)
        ''')

    def test_explicit_confirmation_does_not_cancel_old_native_order(self):
        self.prepare()
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); assert(table.getn(orders)==1)
          a=build(root,101); b=build(root,102); factoryCalls={}; cleared={}
          request('production_disable')
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(request('production_enable',{nativeRepeat=false,resolveLock=true}).key=='production_started')
          -- Resolving the bookkeeping does not touch the native factory queue or
          -- cancel the earlier call; the UI explicitly warns about duplicates.
          assert(table.getn(orders)==1 and table.getn(factoryCalls)==0 and table.getn(cleared)==0)
        ''')


if __name__ == '__main__':
    unittest.main()
