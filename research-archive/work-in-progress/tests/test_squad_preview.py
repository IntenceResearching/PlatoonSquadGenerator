"""Standalone mock tests for the unverified FAF preview entry point.
FAF import, real UI, native entities, sync privacy, and multiplayer are not emulated.
"""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
CORE = (ROOT/'mods/legacy/SquadAssembly/lua/squad_core.lua').read_text()
SIM = (ROOT/'mods/legacy/SquadAssembly/lua/sim/preview.lua').read_text()
SIM_HOOK = (ROOT/'mods/legacy/SquadAssembly/hook/lua/SimCallbacks.lua').read_text()
UI = (ROOT/'mods/legacy/SquadAssembly/lua/ui/preview.lua').read_text()
UI_HOOK = (ROOT/'mods/legacy/SquadAssembly/hook/lua/UserSync.lua').read_text()
BUTTON_HOOK = (ROOT/'mods/legacy/SquadAssembly/hook/lua/ui/game/gamemain.lua').read_text()

class SimPreviewTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().Core=self.lua.execute(CORE)
        self.lua.execute('''
          Sync={}; ArmyBrains={[1]={Human=true},[2]={Human=false}}
          categories={FACTORY='FACTORY'}
          EntityCategoryContains=function(cat,u) return cat=='FACTORY' and u.factory end
          function makefactory(id,army)
            local f={id=id,army=army,factory=true,paused=true,queue={},Dead=false}
            function f:GetArmy() return self.army end
            function f:GetCommandQueue() return self.queue end
            function f:IsPaused() return self.paused end
            function f:GetGuardedUnit() return self.guard end
            return f
          end
          f=makefactory('10',1)
        ''')
        self.lua.execute(SIM)
    def runlua(self,s):return self.lua.execute(s)
    def ev(self,s):return self.lua.eval(s)
    def invoke(self,units='{f}',army='1'):
        self.runlua('Sync={}; Preview(Core,'+units+','+army+')')
        return self.lua.globals().Sync.SquadAssemblyPreview

    def test_paused_factory_read_has_composition_and_caveats(self):
        self.runlua("f.queue={{commandType=7,blueprintId='uel0105'},{commandType=7,blueprintId='uel0101'},{commandType=7,blueprintId='uel0101'}}")
        r=self.invoke()
        self.assertEqual(r.status,'candidate');self.assertEqual(r.army,1)
        self.assertEqual(r.entries,3);self.assertEqual(r.paused,'yes');self.assertEqual(r.guarding,'no')
        self.assertEqual([(x.blueprint,x.count) for x in r['items'].values()],[('uel0105',1),('uel0101',2)])

    def test_reject_empty_multiple_and_wrong_type_or_owner(self):
        self.assertEqual(self.invoke().status,'queue_empty')
        self.assertEqual(self.invoke('{}').status,'select_one')
        self.runlua('g=makefactory(11,1)')
        self.assertEqual(self.invoke('{f,g}').status,'select_one')
        self.runlua('f.factory=false')
        self.assertEqual(self.invoke().status,'not_own_factory')
        self.runlua('f.factory=true; f.army=2')
        self.assertEqual(self.invoke().status,'not_own_factory')

    def test_wrong_owner_never_reads_their_queue(self):
        self.runlua("f.army=2; reads=0; f.GetCommandQueue=function() reads=reads+1; return {} end")
        self.assertEqual(self.invoke().status,'not_own_factory')
        self.assertEqual(self.ev('reads'),0)

    def test_reply_does_not_erase_other_sync_keys(self):
        self.runlua("f.queue={{commandType=7,blueprintId='a'}}; Sync={unrelated={value=1}}; Preview(Core,{f},1)")
        self.assertEqual(self.ev('Sync.unrelated.value'),1)
        self.assertEqual(self.ev('Sync.SquadAssemblyPreview.status'),'candidate')

    def test_one_human_and_source_required(self):
        self.assertIsNone(self.invoke('{f}','nil'))
        self.assertIsNone(self.invoke('{f}','2'))
        self.runlua('ArmyBrains[2].Human=true')
        self.assertIsNone(self.invoke())

    def test_guard_and_pause_unknown_are_reported_not_defaulted(self):
        self.runlua("f.queue={{commandType=7,blueprintId='a'}}; function f:IsPaused() error('x') end; function f:GetGuardedUnit() error('x') end")
        r=self.invoke();self.assertEqual(r.status,'candidate');self.assertEqual(r.paused,'unknown');self.assertEqual(r.guarding,'unknown')
        self.runlua('f.IsPaused=function() return false end; f.GetGuardedUnit=function() return {} end')
        r=self.invoke();self.assertEqual(r.paused,'no');self.assertEqual(r.guarding,'yes')

    def test_queue_failure_unknown_entry_and_sparse_fail_closed(self):
        self.runlua("function f:GetCommandQueue() error('x') end")
        self.assertEqual(self.invoke().status,'queue_unavailable')
        self.runlua("f.GetCommandQueue=function() return {{commandType=15,blueprintId='a'}} end")
        self.assertEqual(self.invoke().status,'unsupported_queue_entry')
        self.runlua("f.GetCommandQueue=function() return {[1]={commandType=7,blueprintId='a'},[3]={commandType=7,blueprintId='a'}} end")
        self.assertEqual(self.invoke().status,'unsupported_queue_shape')

    def test_limits_are_reported_not_truncated(self):
        self.runlua("for i=1,65 do f.queue[i]={commandType=7,blueprintId='a'} end")
        r=self.invoke();self.assertEqual(r.status,'queue_too_long');self.assertEqual(r.limit,64)
        self.runlua("f.queue={}; for i=1,13 do f.queue[i]={commandType=7,blueprintId='bp'..i} end")
        r=self.invoke();self.assertEqual(r.status,'too_many_types');self.assertEqual(r.limit,12)
        self.runlua("f.queue={{commandType=7,blueprintId=string.rep('a',65)}}")
        self.assertEqual(self.invoke().status,'invalid_blueprint')

    def test_hook_ignores_ui_army_argument_and_filters_selection(self):
        self.runlua('''Callbacks={}; __active_mods={{uid='platoon_squad_assembly_preview_01',location='/mod'}}
          sourceArmy=1; spy=0
          SecureUnits=function(units) spy=spy+1; return units end
          import=function(path)
            if path=='/mod/lua/squad_core.lua' then return {GetCore=function() return Core end} end
            if path=='/mod/lua/sim/preview.lua' then return {Preview=Preview} end
            if path=='/lua/simutils.lua' then return {GetCurrentCommandSourceArmy=function() return sourceArmy end} end
            error('bad import')
          end
          WARN=function() end
        ''')
        self.runlua(SIM_HOOK)
        self.runlua("f.queue={{commandType=7,blueprintId='tank'}}; Callbacks.SquadAssemblyPreview({army=2},{f})")
        self.assertEqual(self.ev('spy'),1)
        self.assertEqual(self.ev('Sync.SquadAssemblyPreview.army'),1)
        self.assertEqual(self.ev('Sync.SquadAssemblyPreview.items[1].blueprint'),'tank')
        self.runlua('Sync={}; sourceArmy=2; Callbacks.SquadAssemblyPreview({army=1},{f})')
        self.assertIsNone(self.ev('Sync.SquadAssemblyPreview'))

    def test_no_command_apis_or_control_group_modifications(self):
        combined=SIM+SIM_HOOK+UI+UI_HOOK+BUTTON_HOOK
        for forbidden in ['IssueMove(', 'IssueForm', 'IssueClear', 'IssueGuard(', 'SetBlockCommandQueue', 'IN_AddKeyMapTable', 'GetUnitsAroundPoint']:
            self.assertNotIn(forbidden,combined)

class UIPreviewTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(UI)
    def runlua(self,s):return self.lua.execute(s)
    def ev(self,s):return self.lua.eval(s)

    def test_format_localizes_names_and_marks_preview_only(self):
        self.runlua("__blueprints={a={Description='Scout'}}; LOC=function(s) return s end")
        text=self.ev("Format({status='candidate',paused='yes',guarding='no',items={{count=2,blueprint='a'}}})")
        self.assertIn('2 x Scout (a)',text);self.assertIn('автоотправки пока нет',text)
    def test_unknown_or_nonpaused_caveats_are_visible(self):
        text=self.ev("Format({status='candidate',paused='unknown',guarding='yes',items={}})")
        self.assertIn('пауза фабрики не подтверждена',text);self.assertIn('ассистентом',text)
        self.assertIn('не поддерживаем',self.ev("Format({status='unsupported_queue_entry'})").replace('неподдерживаемую','не поддерживаем'))

    def test_button_calls_old_ui_and_sends_actual_selection(self):
        self.runlua('''prior=0; CreateUI=function() prior=prior+1 end; frame={}
          GetFrame=function() return frame end
          button={}; UI={CreateButtonWithDropshadow=function() return button end}
          layout={AtLeftTopIn=function(b,p,x,y) assert(b==button and p==frame) end}
          import=function(path) if path=='/lua/ui/uiutil.lua' then return UI end; return layout end
          SimCallback=function(data,selection) sent=data; include=selection end; WARN=function() end
        ''')
        self.runlua(BUTTON_HOOK); self.runlua('CreateUI(false); button.OnClick()')
        self.assertEqual(self.ev('prior'),1);self.assertEqual(self.ev('sent.Func'),'SquadAssemblyPreview');self.assertTrue(self.ev('include'))

    def test_sync_only_displays_for_focus_army(self):
        self.runlua('''prior=0; OnSync=function() prior=prior+1 end; shown=0
          __active_mods={{uid='platoon_squad_assembly_preview_01',location='/mod'}}
          GetFocusArmy=function() return 1 end; GetFrame=function() return {} end
          local format=Format
          import=function(path)
            if path=='/mod/lua/ui/preview.lua' then return {Format=format} end
            if path=='/lua/ui/uiutil.lua' then return {ShowInfoDialog=function() shown=shown+1 end} end
          end
          WARN=function() end
        ''')
        self.runlua(UI_HOOK)
        self.runlua("Sync={SquadAssemblyPreview={army=2,status='select_one'}}; OnSync()")
        self.assertEqual(self.ev('shown'),0)
        self.runlua("Sync={SquadAssemblyPreview={army=1,status='select_one'}}; OnSync()")
        self.assertEqual(self.ev('shown'),1);self.assertEqual(self.ev('prior'),2)

if __name__=='__main__': unittest.main()
