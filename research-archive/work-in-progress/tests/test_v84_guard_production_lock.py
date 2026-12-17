"""Production must not ignore a Guard producer's previous ledger."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84GuardProductionLockTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')

    runlua = fixture.PlaytestRuntimeTests.runlua
    prepare = production.ManagerProductionTests.prepare

    def test_guard_lock_messages_are_localized(self):
        localization = self.lua.execute((RUNTIME.parent / 'localization.lua').read_text(encoding='utf-8'))
        for language in ('ru', 'en'):
            self.assertTrue(localization[language]['production_guard_unresolved'])
            self.assertTrue(localization[language]['prod_guard_unresolved'])

    def test_connected_guard_unresolved_ledger_blocks_already_enabled_production(self):
        self.prepare()
        self.runlua('''
          helper=make(44,true); helper.guard=root; helper.q={}
          function helper:GetNumBuildOrders() return table.getn(self.q) end
          assert(rt:Install(g,helper))
          handle={done=false}; lock={army=1,issued={},active={},waiting=handle}
          rt.productionLocks[helper]=lock
          for t=0,100,10 do now=t; rt:Tick() end
          assert(table.getn(orders)==0 and g.production.status=='guard_unresolved')
          assert(rt.productionLocks[helper]==lock and lock.waiting==handle)
          handle.done=true; now=110; rt:Tick()
          assert(table.getn(orders)==1 and orders[1].bp=='tank')
        ''')

    def test_guard_ledger_cannot_be_silently_discarded_by_root_confirmation(self):
        self.prepare()
        self.runlua('''
          request('production_disable')
          helper=make(44,true); helper.guard=root; helper.q={}
          function helper:GetNumBuildOrders() return table.getn(self.q) end
          assert(rt:Install(g,helper))
          lock={army=1,issued={tank=1},active={},blocked='unknown_result'}
          rt.productionLocks[helper]=lock
          assert(request('production_enable',{nativeRepeat=false}).key=='production_guard_unresolved')
          assert(request('production_enable',{nativeRepeat=false,resolveLock=true}).key=='production_guard_unresolved')
          assert(rt.productionLocks[helper]==lock and lock.issued.tank==1 and table.getn(orders)==0)
        ''')


if __name__ == '__main__':
    unittest.main()
