"""v93: the repeat switches say what they are and never lie about "off".

Playtest 28281252: the Move order was reported as off by default although the
group had it on, because snapshots without a group left the switch unset and
the UI rendered that as ВЫКЛ. The list repeat was an unlabeled icon on the
groups page while the same function had a text switch on the editor page.
"""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / 'experiments/rally-93/PlatoonSquadGenerator'


class OverlayPaths:
    def __truediv__(self, name):
        if name in ('lua/ui.lua', 'lua/localization.lua'):
            return OVERLAY / name
        return ROOT / 'mods/current/PlatoonSquadGenerator' / name


class Defaults(unittest.TestCase):
    def setUp(self):
        from lupa.lua51 import LuaRuntime
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          now=0; Sync={}; threads={}; logs={}
          function GetGameTick() return now end
          function GetTerrainHeight(x,z) return 0 end
          function GetSurfaceHeight(x,z) return 0 end
          function GetUnitsInRect() return nil end
          ScenarioInfo={size={512,512}}
          categories={FACTORY='factory',MOBILE='mobile',LAND='land',AIR='air',NAVAL='naval',STRUCTURE='structure',ENGINEER='engineer',POD='pod',ALLUNITS='all'}
          function WARN(s) table.insert(logs,tostring(s)) end; LOG=WARN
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
        self.lua = lua

    def test_creation_logs_and_keeps_the_switch_defaults(self):
        self.lua.execute("rt=Runtime.New(); root=make(10,true); assert(rt:Configure(1,root)); g=rt.current[1]; now=5; rt:Tick()")
        self.assertTrue(self.lua.eval('g.retryIdleMoves==true'))
        self.assertTrue(self.lua.eval('g.cycleList==true'))
        logged = self.lua.eval('''(function()
            for _,line in ipairs(logs) do
              if string.find(tostring(line),'event=configured',1,true) then return tostring(line) end
            end
            return ''
          end)()''')
        self.assertIn('retry_idle_moves=true', logged)
        self.assertIn('cycle_list=true', logged)

    def test_snapshot_keeps_switches_even_when_the_root_is_lost(self):
        self.lua.execute("rt=Runtime.New(); root=make(10,true); assert(rt:Configure(1,root)); g=rt.current[1]")
        snap = self.lua.eval("rt:Snapshot(1)")
        self.assertTrue(snap.retryIdleMoves)
        self.assertTrue(snap.cycleList)
        # A dead root must not silently drop the switch values: the tombstone
        # carries them so the UI cannot show a false OFF.
        self.lua.execute("g.root.Dead=true")
        tomb = self.lua.eval("rt:Snapshot(1)")
        self.assertTrue(tomb.rootLost)
        self.assertTrue(tomb.retryIdleMoves)
        self.assertTrue(tomb.cycleList)


class Switches(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    SNAPSHOT = ('{id=1,entityId=10,revision=4,state="running",cycleList=true,'
                'retryIdleMoves=true,production={enabled=true},plans={},items={},'
                'catalogue={},route={}}')

    def test_list_repeat_is_a_labelled_switch_with_a_state(self):
        self.runlua('''
          local c=buttons['Повтор списка']
          assert(c, 'list repeat must be a labelled switch')
          assert(c.label and c.label.text~='', 'it must not be a bare icon')
          local s=''' + self.SNAPSHOT + '''
          Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},snapshot=s})
          selected={}; overlay:OnFrame(.4)
          assert(c.texture=='active' and c.label.text=='Список: ВКЛ')
          s.cycleList=false; Update({army=1,snapshot=s})
          selected={}; overlay:OnFrame(.4)
          assert(c.texture=='normal' and c.label.text=='Список: ВЫКЛ')
        ''')

    def test_no_group_means_no_value_not_off(self):
        self.runlua('''
          local move=buttons['Move-приказ']
          Update({army=1,snapshot={state='none',step='step_configure',route={},items={}}})
          selected={}; overlay:OnFrame(.4)
          assert(move.label.text=='Move-приказ',
            'an empty snapshot must not pretend the switch is off, got '..move.label.text)
          assert(move.texture=='normal')
        ''')

    def test_both_pages_carry_the_same_switches(self):
        self.runlua('''
          -- Editor page: the four switches sit in one row.
          buttons['Составы']:OnClick()
          for _,key in ipairs({'Автосбор отрядов','Бесконечный повтор','Move-приказ'}) do
            local c=buttons[key]
            assert(c and not c.hidden, 'missing '..key..' on the editor page')
          end
          -- Groups page: the same set, plus the header dispatch switch, and the
          -- list repeat is a labelled switch here too, not a bare icon.
          buttons['Группы']:OnClick()
          local cycle=buttons['Повтор списка']
          assert(cycle and not cycle.hidden and cycle.label and cycle.label.text~='',
            'list repeat must stay labelled on the groups page')
          assert(buttons['Автопроизводство'] and not buttons['Автопроизводство'].hidden)
          assert(buttons['Повтор Move'] and not buttons['Повтор Move'].hidden)
        ''')


if __name__ == '__main__':
    unittest.main()
