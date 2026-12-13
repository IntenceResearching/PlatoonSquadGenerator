"""Mock the installed hooks, point picking and sim loop, not native FAF."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime
import test_playtest_runtime as fixture

MOD = Path(__file__).resolve().parents[1] / 'SquadAssemblyPlaytest'


class PlaytestIntegrationTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_service_thread_really_drives_repeated_dispatch_and_sync(self):
        self.lua.execute((MOD / 'lua/service.lua').read_text())
        self.runlua('''
          Request(Runtime,1,'configure',{root})
          Request(Runtime,1,'rally',{}, {50,0,50})
          Request(Runtime,1,'move',{}, {100,0,100})
          Request(Runtime,1,'toggle',{})
          a=build(root,101); b=build(root,102)
          co=coroutine.create(threads[1]); assert(coroutine.resume(co))
          now=30; assert(coroutine.resume(co)); arrive(a); arrive(b)
          assert(coroutine.resume(co))
        ''')
        self.assertEqual(self.ev('calls[3][1]'), 'move')
        self.assertIn('Подано комплектов: 1', self.ev('Sync.SquadAssemblyPlaytest.text'))

    def test_manual_release_move_retires_before_clear_and_order(self):
        self.runlua('''
          cleared={}
          function IssueClearCommands(units)
            assert(table.getn(g.units)==1)
            for _,u in ipairs(units) do table.insert(cleared,u); u.q={} end
          end
          setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()
          action('release_move',{a},{150,0,150})
          arrive(b); rt:Tick()
        ''')
        self.assertEqual(self.ev('g.released'), 1)
        self.assertEqual(self.ev('cleared[1].id'), 101)
        self.assertEqual(self.ev('a.q[1].x'), 150)
        self.assertEqual(self.ev('g.sent'), 0)

    def test_manual_release_failure_never_reclaims_units(self):
        self.lua.execute((MOD / 'lua/service.lua').read_text())
        self.runlua('''
          Request(Runtime,1,'configure',{root})
          a=build(root,101)
          function IssueClearCommands(units) error('partial_clear') end
          Request(Runtime,1,'release_move',{a},{100,0,100})
          Request(Runtime,1,'release_move',{a},{100,0,100})
        ''')
        self.assertIn('остановка', self.ev('Sync.SquadAssemblyPlaytest.message'))

    def test_sim_hook_uses_secure_selection_and_command_source_not_ui_fields(self):
        self.lua.globals().runtimeSource = (MOD / 'lua/runtime.lua').read_text()
        self.lua.globals().serviceSource = (MOD / 'lua/service.lua').read_text()
        self.runlua('''
          function loadmodule(source)
            local env=setmetatable({}, {__index=_G})
            local fn=assert(loadstring(source)); setfenv(fn,env); fn(); return env
          end
          local service=loadmodule(serviceSource)
          local r=loadmodule(runtimeSource)
          __active_mods={{uid='platoon_squad_assembly_playtest_01',location='/playtest'}}
          Callbacks={}; secureCalls=0; source=1
          function SecureUnits(units) secureCalls=secureCalls+1; return {root} end
          function import(path)
            if path=='/playtest/lua/service.lua' then return service end
            if path=='/playtest/lua/runtime.lua' then return r end
            if path=='/lua/simutils.lua' then return {GetCurrentCommandSourceArmy=function() return source end} end
            error(path)
          end
        ''')
        self.lua.execute((MOD / 'hook/lua/SimCallbacks.lua').read_text())
        self.runlua("Callbacks.SquadAssemblyPlaytest({action='configure',army=2},{make(99,true,2)})")
        self.assertEqual(self.ev('secureCalls'), 1)
        self.assertEqual(self.ev('Sync.SquadAssemblyPlaytest.army'), 1)
        self.runlua("source=2; Sync={}; Callbacks.SquadAssemblyPlaytest({action='configure',army=1},{root})")
        self.assertIsNone(self.ev('Sync.SquadAssemblyPlaytest'))


class PlaytestUITests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
          buttons={}; labels={}; sent={}; stockEvents=0
          function control()
            local c={}
            for _,k in ipairs({'Width','Height'}) do c[k]={Set=function() end} end
            function c:SetText(t) self.text=t end
            function c:DisableHitTest() end
            function c:Hide() self.hidden=true end
            function c:Show() self.hidden=false end
            function c:SetNewClipToWidth(v) assert(type(v)=='boolean') end
            return c
          end
          frame=control()
          function GetFrame() return frame end
          function GetFocusArmy() return 1 end
          function GetMouseWorldPos() return {42,0,99} end
          function LOG(s) end
          function WARN(s) error(s) end
          function SimCallback(data,selection) assert(selection==true); table.insert(sent,data) end
          view={HandleEvent=function(self,event) stockEvents=stockEvents+1; return 'stock' end}
          function import(path)
            if path=='/lua/ui/uiutil.lua' then return {
              bodyFont='font',
              CreateText=function(parent,text) local c=control(); c.text=text; table.insert(labels,c); return c end,
              CreateButtonWithDropshadow=function(parent,texture,text) local c=control(); buttons[text]=c; return c end,
              ShowInfoDialog=function(parent,text) dialog=text end,
            } end
            if path=='/lua/maui/layouthelpers.lua' then return {AtLeftTopIn=function() end} end
            if path=='/lua/maui/group.lua' then return {Group=function() return control() end} end
            if path=='/lua/ui/game/worldview.lua' then return {GetWorldViews=function() return {main=view} end} end
            error(path)
          end
        ''')
        self.lua.execute((MOD / 'lua/ui.lua').read_text())
        self.lua.execute('Create()')

    def ev(self, text): return self.lua.eval(text)
    def runlua(self, text): return self.lua.execute(text)

    def test_buttons_send_actions_and_point_picker_consumes_press_and_release(self):
        self.runlua("buttons['Состав / открыть'].OnClick(); buttons['Точка сбора'].OnClick()")
        self.assertEqual(self.ev('sent[1].Args.action'), 'configure')
        self.runlua("view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}}); view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true}})")
        self.assertEqual(self.ev('stockEvents'), 0)
        self.assertEqual(self.ev('sent[2].Args.action'), 'rally')
        self.assertEqual(self.ev('sent[2].Args.point[1]'), 42)
        self.runlua("view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('stockEvents'), 1)

    def test_right_click_cancels_without_stock_order(self):
        self.runlua("buttons['Маршрут: Move +'].OnClick(); view:HandleEvent({Type='ButtonPress',Modifiers={Right=true}}); view:HandleEvent({Type='ButtonRelease',Modifiers={Right=true}})")
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        self.assertEqual(self.ev('stockEvents'), 0)

    def test_status_focus_filter_and_details(self):
        self.runlua("Update({army=2,text='secret',message='no'}); buttons['Подробный статус'].OnClick()")
        self.assertNotIn('secret', self.ev('dialog'))
        self.runlua("Update({army=1,text='line1\\nline2',message='result'}); buttons['Подробный статус'].OnClick()")
        self.assertIn('line1\nline2', self.ev('dialog'))
        self.assertIn('result', self.ev('dialog'))

    def test_hide_cancels_point_pick(self):
        self.runlua("buttons['Точка сбора'].OnClick(); buttons['Auto squads'].OnClick(); view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('stockEvents'), 1)
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_release_move_has_actual_ui_entry(self):
        self.runlua("buttons['Вывести и Move'].OnClick(); view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('sent[1].Args.action'), 'release_move')
