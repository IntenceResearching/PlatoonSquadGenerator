"""v91: the three run switches are duplicated on the squad editor page.

Player request after game 28281130: "Бесконечный повтор производства",
"Автосбор отрядов" and "Move-приказ" must be startable from the squads menu,
show an explicit active state, and the Move order must be on by default.
These are UI mock checks; the engine rendering is still unverified.
"""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / 'experiments/rally-91/PlatoonSquadGenerator'


class OverlayPaths:
    def __truediv__(self, name):
        if name in ('lua/ui.lua', 'lua/localization.lua'):
            return OVERLAY / name
        return ROOT / 'mods/current/PlatoonSquadGenerator' / name


class RunSwitchDefaults(unittest.TestCase):
    def test_move_order_is_enabled_by_default(self):
        from lupa.lua51 import LuaRuntime
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          now=0; Sync={}; threads={}
          function GetGameTick() return now end
          function GetTerrainHeight(x,z) return 0 end
          function GetSurfaceHeight(x,z) return 0 end
          function GetUnitsInRect() return nil end
          ScenarioInfo={size={512,512}}
          categories={FACTORY='factory',MOBILE='mobile',LAND='land',AIR='air',NAVAL='naval',STRUCTURE='structure',ENGINEER='engineer',POD='pod',ALLUNITS='all'}
          function WARN(s) end; LOG=WARN
          function ForkThread(fn) table.insert(threads,fn) end
          function EntityCategoryContains(cat,u) return true end
          function make(id,isfactory)
            local u={id=id,army=1,factory=isfactory,mobile=not isfactory,land=not isfactory,
              structure=isfactory,pos={20,0,20},bp='factory',callbacks={},q={},paused=true}
            function u:CanBuild() return true end
            function u:CanPathTo(p) return true,p end
            function u:GetArmy() return 1 end
            function u:GetEntityId() return self.id end
            function u:GetBlueprint() return {BlueprintId='factory'} end
            function u:GetGuardedUnit() return nil end
            function u:GetRallyPoint() return {50,0,50} end
            function u:GetCommandQueue() return self.q end
            function u:SetBlockCommandQueue() end
            function u:GetPosition() return self.pos end
            function u:IsPaused() return self.paused end
            function u:GetFractionComplete() return 1 end
            function u:IsUnitState() return nil end
            function u:AddUnitCallback() end
            function u:AddOnStartBuildCallback() end
            function u:AddOnUnitBuiltCallback() end
            function u:AddOnStopBuildCallback() end
            function u:AddOnFailedToBuildCallback() end
            return u
          end
        ''')
        lua.globals().L = lua.execute((OVERLAY / 'lua/localization.lua').read_text(encoding='utf-8'))
        lua.globals().Runtime = lua.execute((OVERLAY / 'lua/runtime.lua').read_text(encoding='utf-8'))
        lua.execute("rt=Runtime.New(); root=make(10,true); assert(rt:Configure(1,root)); g=rt.current[1]")
        self.assertTrue(lua.eval('g.retryIdleMoves==true'),
                        'v91 turns the experimental Move order on by default')


class RunSwitchRow(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    def test_editor_page_has_the_three_switches_with_short_labels(self):
        self.runlua('''
          local power=buttons['Автосбор отрядов']
          local prod=buttons['Бесконечный повтор']
          local move=buttons['Move-приказ']
          assert(power and prod and move, 'all three duplicated switches must exist')
          buttons['Составы']:OnClick()
          assert(not power.hidden and not prod.hidden and not move.hidden,
            'the row is on the squads page')
          buttons['Группы']:OnClick()
          assert(power.hidden)
        ''')

    def test_active_state_does_not_need_a_selected_factory(self):
        self.runlua('''
          local prod=buttons['Бесконечный повтор']
          local move=buttons['Move-приказ']
          local s={id=1,entityId=10,revision=4,state='running',cycleList=true,
            retryIdleMoves=true,production={enabled=true},plans={},items={},catalogue={},route={}}
          Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},snapshot=s})
          selected={}; overlay:OnFrame(.4)
          assert(prod.texture=='active' and prod.label.text=='Повтор: ВКЛ',
            'production duplicate must look ON without a selection')
          assert(move.texture=='active' and move.label.text=='Move: ВКЛ',
            'move duplicate must look ON without a selection')
          s.production.enabled=false; s.retryIdleMoves=false; Update({army=1,snapshot=s})
          selected={}; overlay:OnFrame(.4)
          assert(prod.texture=='normal' and prod.label.text=='Повтор: ВЫКЛ')
          assert(move.texture=='normal' and move.label.text=='Move: ВЫКЛ')
        ''')

    PREPARE = '''
      local u=selectionFactory(10)
      function u:IsRepeatQueue() return false end
      function GetUnitById(id) if id==10 then return u end end
      selected={u}
      local s={id=1,entityId=10,revision=5,state='running',cycleList=true,
        retryIdleMoves=true,production={enabled=false},plans={},items={},catalogue={},route={}}
      Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},snapshot=s})
    '''

    def test_duplicate_dispatch_switch_sends_power(self):
        # The synchronous toggle debounce allows one toggle per answer, so each
        # duplicate is checked in its own fixture instead of a click chain.
        self.runlua(self.PREPARE)
        self.runlua("buttons['Автосбор отрядов']:OnClick()")
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.action'), 'power')

    def test_duplicate_repeat_switch_sends_production_enable(self):
        self.runlua(self.PREPARE)
        self.runlua("buttons['Бесконечный повтор']:OnClick()")
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.action'), 'production_enable')

    def test_duplicate_move_switch_sends_idle_retry(self):
        self.runlua(self.PREPARE)
        self.runlua("buttons['Move-приказ']:OnClick()")
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.action'), 'idle_retry_set')
        self.assertFalse(self.ev('sent[table.getn(sent)].Args.value'))

    def test_narrow_window_still_builds_the_row(self):
        self.fixture_width = 600
        self.setUp()
        self.runlua('''
          assert(buttons['Автосбор отрядов'] and buttons['Бесконечный повтор'] and buttons['Move-приказ'])
        ''')


if __name__ == '__main__':
    unittest.main()
