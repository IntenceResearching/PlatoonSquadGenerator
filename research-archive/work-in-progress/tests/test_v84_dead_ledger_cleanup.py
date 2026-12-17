"""Conservative cleanup of quiet dead factory ledgers; mock lifecycle only."""
import unittest
from pathlib import Path
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class DeadLedgerCleanupTests(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua

    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.execute('ScenarioInfo={size={512,512}}')
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text())
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]
          p={enabled=true,issued={tank=0},active={},activeProducer={},army=1}
          g.production=p; rt.productionLocks[root]=p
          function disable() assert(rt:Action(1,'disable',{},nil,{groupId=g.id}).key=='m09') end
          function kill() root.Dead=true; root:Event('OnKilled') end
        ''')

    def test_quiet_lock_drops_after_disabled_factory_death(self):
        self.runlua('''
          disable(); assert(rt.productionLocks[root]==p)
          kill(); assert(rt.productionLocks[root]==nil and rt.bindings[root]==nil)
        ''')

    def test_disabled_after_unobserved_death_can_retire_quiet_lock(self):
        self.runlua('''
          root.Dead=true; disable(); assert(rt.productionLocks[root]==nil)
        ''')

    def test_active_death_fault_stays_latched_on_disable(self):
        self.runlua('''
          kill(); assert(p.blocked=='group_fault' and rt.productionLocks[root]==p)
          disable(); assert(rt.productionLocks[root]==p)
        ''')

    def test_unresolved_cases_preserve_ledger(self):
        cases = ["p.issued.tank=1", "p.waiting=22", "p.unknownNativeIssue=true",
                 "p.blocked='unknown_result'", "p.active[make(20,false)]='tank'",
                 "p.activeProducer[make(20,false)]=root", "p.unmatchedAt={tank=1}",
                 "rt.possibleUpgradeLocks[root]=true", "p.issued.tank=0/0"]
        for case in cases:
            with self.subTest(case=case):
                self.setUp()
                self.runlua(case + "; disable(); kill(); assert(rt.productionLocks[root]==p)")

    def test_unconfirmed_death_does_not_drop_lock(self):
        self.runlua('''
          disable(); root:Event('OnKilled'); assert(rt.productionLocks[root]==p)
          root.Dead=nil; root:Event('OnKilled'); assert(rt.productionLocks[root]==p)
        ''')

    def test_live_upgrade_reference_blocks_cleanup(self):
        self.runlua('''
          disable(); local f=make(11,true); template(f); rt:Configure(1,f)
          local other=rt.current[1]; other.pendingFactoryUpgrades={{old=root,new=f}}
          kill(); assert(rt.productionLocks[root]==p)
        ''')


if __name__ == '__main__': unittest.main()
