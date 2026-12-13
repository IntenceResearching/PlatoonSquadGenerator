"""Mock the installed hooks, point picking and sim loop, not native FAF."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime
import test_playtest_runtime as fixture

MOD = Path(__file__).resolve().parents[1] / 'PlatoonSquadGenerator'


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
        self.assertEqual(self.ev('calls[1][1]'), 'move')
        self.assertEqual(1,self.ev('Sync.SquadAssemblyPlaytest.snapshot.sent'))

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
        self.assertIn('остановка', self.ev("L.Message(Sync.SquadAssemblyPlaytest.message,'ru')"))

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
          __active_mods={{uid='platoon_squad_generator_04',location='/playtest'}}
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

    def test_all_hooks_find_future_uid_and_use_supplied_location(self):
        from lupa.lua51 import LuaRuntime
        for uid in ('platoon_squad_generator_04', 'platoon_squad_generator_99'):
            with self.subTest(uid=uid):
                lua = LuaRuntime(unpack_returned_tuples=True)
                lua.globals().release_uid = uid
                lua.execute('''
                  __active_mods={{uid=release_uid,version=99,name='Platoon Squad Generator',location='/custom-install'}}
                  Callbacks={}; oldCreate=0; oldSync=0
                  function CreateUI(replay) oldCreate=oldCreate+1 end
                  function OnSync() oldSync=oldSync+1 end
                  Sync={SquadAssemblyPlaytest={army=1,text='status'}}
                  function SecureUnits(units) return units end
                  function WARN(message) error(message) end
                  function import(path)
                    assert(string.find(path,'/custom-install/',1,true) or path=='/lua/simutils.lua')
                    if path=='/lua/simutils.lua' then return {GetCurrentCommandSourceArmy=function() return 1 end} end
                    if string.find(path,'runtime.lua',1,true) then return {GetRuntime=function() return {} end} end
                    if string.find(path,'service.lua',1,true) then return {Request=function() requested=true end} end
                    return {Create=function(metadata) created=metadata.version; createdName=metadata.name end, Update=function(payload) updated=payload.text end}
                  end
                ''')
                for name in ('SimCallbacks.lua', 'UserSync.lua', 'ui/game/gamemain.lua'):
                    lua.execute((MOD / 'hook/lua' / name).read_text())
                lua.execute("CreateUI(false); OnSync(); Callbacks.SquadAssemblyPlaytest({action='configure'},{})")
                self.assertEqual(lua.eval('created'), 99)
                self.assertEqual(lua.eval('createdName'), 'Platoon Squad Generator')
                self.assertEqual(lua.eval('updated'), 'status')
                self.assertTrue(lua.eval('requested'))
                self.assertEqual(lua.eval('oldCreate'), 1)
                self.assertEqual(lua.eval('oldSync'), 1)


class PlaytestUITests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().localization=self.lua.execute((MOD / 'lua/localization.lua').read_text())
        self.lua.globals().markers=self.lua.execute((MOD / 'lua/map_markers.lua').read_text())
        self.lua.execute('''
          __language='RU'
          function Vector(x,y,z) return {x,y,z} end
          buttons={}; labels={}; sent={}; stockEvents=0; controls={}; messages={}
          function slot(value)
            return setmetatable({value=value, Set=function(self,v) self.value=v end},
              {__call=function(self)
                if type(self.value)=='function' or type(self.value)=='table' then return self.value() end
                return self.value
              end})
          end
          function control(parent)
            local c={parent=parent}
            c.Left=slot(0); c.Top=slot(0); c.Width=slot(136); c.Height=slot(26)
            c.Right=slot(function() return c.Left()+c.Width() end)
            c.Bottom=slot(function() return c.Top()+c.Height() end)
            c.Depth=slot(parent and parent.Depth()+1 or 0)
            function c:GetTopmostDepth()
              local d=self.Depth()
              for _,v in ipairs(controls) do d=math.max(d,v.Depth()) end
              return d
            end
            function c:SetText(t) self.text=t end
            function c:GetStringAdvance(t) return string.len(t)*4 end
            function c:DisableHitTest() self.noHit=true end
            function c:EnableHitTest() self.noHit=false end
            function c:UseAlphaHitTest(v) self.alphaHit=v end
            function c:SetColor(v) self.color=v end
            function c:IsHidden() return self.hidden end
            function c:Destroy() self.destroyed=true end
            function c:SetNeedsFrameUpdate(v) self.needsFrame=v end
            function c:SetSolidColor(v) self.color=v end
            function c:Hide() self.hidden=true end
            function c:Show() self.hidden=false end
            function c:SetNewClipToWidth(v) assert(type(v)=='boolean') end
            table.insert(controls,c)
            return c
          end
          frame=control(); frame.Width:Set(1568); frame.Height:Set(882)
          function GetFrame() return frame end
          function GetFocusArmy() return 1 end
          function GetMouseWorldPos() return {42,0,99} end
          function LOG(s) table.insert(messages,s) end
          function WARN(s) table.insert(messages,s) end
          function SimCallback(data,selection) assert(selection==true); table.insert(sent,data) end
          view=control(frame); view.Width:Set(1568); view.Height:Set(882); view.Depth:Set(100)
          function view:Project(p) return {x=p[1],y=p[3]} end
          view.HandleEvent=function(self,event) stockEvents=stockEvents+1; return 'stock' end
          function hidden(c)
            return c.hidden or (c.parent and hidden(c.parent))
          end
          function dispatch(x,y,event)
            local best=false
            for _,c in ipairs(controls) do
              if c~=frame and not hidden(c) and not c.noHit and x>=c.Left() and x<c.Right()
                and y>=c.Top() and y<c.Bottom() and (not best or c.Depth()>best.Depth()) then best=c end
            end
            if best and best.HandleEvent then return best:HandleEvent(event) end
          end
          function click(c)
            local x,y=c.Left()+c.Width()/2,c.Top()+c.Height()/2
            dispatch(x,y,{Type='ButtonPress',Modifiers={Left=true}})
            dispatch(x,y,{Type='ButtonRelease',Modifiers={Left=true}})
          end
          local layout={}
          function layout.ScaleNumber(n) return math.floor(n*0.8) end
          function layout.SetWidth(c,w) c.Width:Set(layout.ScaleNumber(w)) end
          function layout.SetDimensions(c,w,h) c.Width:Set(layout.ScaleNumber(w)); c.Height:Set(layout.ScaleNumber(h)) end
          function layout.AtLeftTopIn(c,p,x,y)
            c.Left:Set(function() return p.Left()+layout.ScaleNumber(x) end)
            c.Top:Set(function() return p.Top()+layout.ScaleNumber(y) end)
          end
          function layout.AtRightIn(c,p,x)
            c.Left:Set(function() return p.Right()-layout.ScaleNumber(x)-c.Width() end)
          end
          function layout.AtRightTopIn(c,p,x,y)
            layout.AtRightIn(c,p,x)
            c.Top:Set(function() return p.Top()+layout.ScaleNumber(y) end)
          end
          function layout.FillParent(c,p)
            c.Left:Set(p.Left); c.Top:Set(p.Top); c.Width:Set(p.Width); c.Height:Set(p.Height)
          end
          function import(path)
            if path=='/mod/lua/localization.lua' then return {GetLocalization=function() return localization end} end
            if path=='/mod/lua/map_markers.lua' then return {GetMapMarkers=function() return markers end} end
            if path=='/lua/ui/uiutil.lua' then return {
              bodyFont='font',
              CreateTextBox=function(parent)
                list=control(parent); list.rows={}; list.scrollbar=true
                function list:DeleteAllItems() self.rows={} end
                function list:AddItem(text) table.insert(self.rows,text) end
                function list:ScrollToTop() self.scrolled=true end
                return list
              end,
              CreateVertScrollbarFor=function(c) c.scrollbar=true end,
              CreateText=function(parent,text) local c=control(parent); c.text=text; table.insert(labels,c); return c end,
              CreateButtonWithDropshadow=function(parent,texture,text)
                local c=control(parent); buttons[text]=c
                c.HandleEvent=function(self,event)
                  if event.Type=='ButtonPress' then self.pressed=true
                  elseif event.Type=='ButtonRelease' and self.pressed then self.pressed=false; self:OnClick() end
                  return true
                end
                return c
              end,
              ShowInfoDialog=function(parent,text) dialog=text end,
            } end
            if path=='/lua/maui/text.lua' then return {WrapText=function(text,width,measure)
              local lines={}; local line=''
              for word in string.gfind(text,'%S+') do
                local nextLine=line=='' and word or line .. ' ' .. word
                if measure(nextLine)>width and line~='' then table.insert(lines,line); line=word
                else line=nextLine end
              end
              if line~='' then table.insert(lines,line) end
              return lines
            end} end
            if path=='/lua/maui/layouthelpers.lua' then return layout end
            if path=='/lua/maui/group.lua' then return {Group=function(parent) overlay=control(parent); return overlay end} end
            if path=='/lua/maui/bitmap.lua' then return {Bitmap=function(parent) background=control(parent); return background end} end
            if path=='/lua/ui/game/worldview.lua' then return {GetWorldViews=function() return {main=view} end} end
            error(path)
          end
        ''')
        self.lua.execute((MOD / 'lua/ui.lua').read_text())
        self.lua.execute("Create({name='Platoon Squad Generator',version=6,location='/mod'})")

    def ev(self, text): return self.lua.eval(text)
    def runlua(self, text): return self.lua.execute(text)

    def test_buttons_send_actions_and_point_picker_consumes_press_and_release(self):
        self.runlua("buttons['Состав / открыть'].OnClick(); buttons['Rally фабрики'].OnClick()")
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
        self.runlua("Update({army=2,snapshot={rally={999,0,999}}}); buttons['Список точек'].OnClick()")
        self.assertNotIn('999',self.ev("table.concat(list.rows,'|')"))
        self.runlua("Update({army=1,snapshot={state='paused',step='step_start',items={},rally={40,0,60},route={{action='patrol',position={70,0,90}}}}})")
        self.assertIn('40.0, 60.0',self.ev("table.concat(list.rows,'|')"))
        self.assertIn('1.',self.ev("table.concat(list.rows,'|')"))
        self.assertTrue(self.ev('list.scrollbar'))
        self.assertTrue(self.ev('list.scrolled'))

    def test_hide_cancels_point_pick(self):
        self.runlua("buttons['Rally фабрики'].OnClick(); buttons['Auto squads'].OnClick(); view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('stockEvents'), 1)
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_release_move_has_actual_ui_entry(self):
        self.runlua("buttons['Вывести и Move'].OnClick(); view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('sent[1].Args.action'), 'release_move')

    def test_actual_hit_routing_buttons_above_world_and_selection_not_cleared(self):
        self.runlua("click(buttons['Состав / открыть']); click(buttons['Список точек'])")
        self.assertEqual(self.ev('table.getn(sent)'), 1)
        self.assertEqual(self.ev('sent[1].Args.action'), 'configure')
        self.assertTrue(self.ev('list.scrolled'))
        self.assertEqual(self.ev('stockEvents'), 0)
        self.assertGreater(self.ev('overlay.Depth()'), self.ev('view.Depth()'))

    def test_panel_right_position_and_background_consumes_empty_space(self):
        self.assertGreater(self.ev('overlay.Left()'), 1200)
        self.assertLess(self.ev('overlay.Right()'), 1568)
        self.assertGreater(self.ev('overlay.Top()'), 100)
        self.runlua('dispatch(overlay.Left()+2,overlay.Bottom()-2,{Type="ButtonPress",Modifiers={Left=true}})')
        self.assertEqual(self.ev('stockEvents'), 0)
        self.assertGreater(self.ev('buttons["Пуск / пауза"].Depth()'), self.ev('background.Depth()'))

    def test_blank_map_keeps_stock_handling_and_hidden_panel_does_not_block(self):
        self.runlua('dispatch(100,400,{Type="ButtonPress",Modifiers={Left=true}})')
        self.assertEqual(self.ev('stockEvents'), 1)
        self.runlua('click(buttons["Auto squads"]); dispatch(overlay.Left()+2,overlay.Top()+2,{Type="ButtonPress",Modifiers={Left=true}})')
        self.assertEqual(self.ev('stockEvents'), 2)
        self.runlua('click(buttons["Auto squads"])')
        self.assertFalse(self.ev('overlay.hidden'))

    def test_click_failure_is_reported_instead_of_silent(self):
        self.runlua('SimCallback=function() error("test_send_failure") end; click(buttons["Состав / открыть"])')
        self.assertIn('click_failed action=configure', self.ev('messages[table.getn(messages)]'))
        self.assertEqual(self.ev('stockEvents'), 0)


    def test_actionable_feedback_wraps_into_visible_lines(self):
        message='Не задана точка сбора. Нажмите «Точка сбора», затем ЛКМ по карте. Маршрут не заменяет сбор.'
        self.lua.globals().feedback_message=message
        self.runlua("""
          Update({army=1,text='status',message=feedback_message})
          visible={}
          for i=table.getn(labels)-4,table.getn(labels) do
            if labels[i].text~='' then table.insert(visible,labels[i].text) end
          end
          visibleText=table.concat(visible,' ')
        """)
        self.assertEqual(self.ev('visibleText'),message)
        self.assertGreater(self.ev('table.getn(visible)'),1)

    def test_persistent_markers_reproject_without_intercepting_input(self):
        self.runlua("""Update({army=1,snapshot={state='paused',step='step_start',items={},
          rally={40,0,60},route={{action='move',position={90,0,100}},{action='patrol',position={120,0,140}}}}})
          mapLabels={}
          for _,c in ipairs(controls) do if c.needsFrame then table.insert(mapLabels,c) end end
          assert(table.getn(mapLabels)==3)
          first=mapLabels[1]; assert(first.noHit and not first.hidden)
          oldLeft=first.Left(); view.Left:Set(10); first:OnFrame(); assert(first.Left()==oldLeft+10)
          Update({army=1,snapshot={state='paused',step='step_start',items={},rally={40,0,60},route={}}})
          assert(first.destroyed)
          Update({army=1,snapshot={state='off',step='step_configure',items={},route={}}})
          for _,c in ipairs(controls) do if c.needsFrame then assert(c.destroyed) end end
        """)

    def test_long_waypoint_list_preserves_scroll_on_counter_updates(self):
        self.runlua("""local steps={}
          for i=1,32 do steps[i]={action='patrol',position={i,0,i}} end
          snapshot={state='paused',step='step_start',items={},rally={40,0,60},route=steps}
          Update({army=1,snapshot=snapshot})
          assert(table.getn(list.rows)==33)
          rowsBefore=list.rows; Update({army=1,snapshot=snapshot}); assert(list.rows==rowsBefore)
          buttons['Список точек']:OnClick(); assert(list.scrolled)
        """)
