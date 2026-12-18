"""Mock the installed hooks, point picking and sim loop, not native FAF."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime
import test_playtest_runtime as fixture

MOD = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator'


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
          a=build(root,101); b=build(root,102)
          co=coroutine.create(threads[1]); assert(coroutine.resume(co))
          now=30; assert(coroutine.resume(co))
          -- The squad drives each unit to its own slot, so the units really do
          -- have to travel. Push them to the rally point and give the service a
          -- few ticks to assign slots, re-issue and dispatch.
          for _=1,6 do
            for _,u in ipairs({a,b}) do u.pos={50,0,50}; u.q={} end
            assert(coroutine.resume(co))
          end
        ''')
        # The service runs its own runtime; results are observed via Sync.
        self.assertIsNotNone(self.ev('Sync.SquadAssemblyPlaytest.armies[1].snapshot'))
        self.assertIn(self.ev('Sync.SquadAssemblyPlaytest.armies[1].snapshot.reason'),
                      ('waiting_units', 'dispatch_ready', 'no_route'))

    def test_manual_release_move_retires_before_clear_and_order(self):
        # A withdrawn unit is retired from tracking BEFORE the clear+move, so it
        # can never be pulled back into a later dispatch.
        self.runlua('''
          seenInGroup={}
          local origClear=IssueClearCommands
          function IssueClearCommands(units)
            for _,u in ipairs(units) do
              local tracked=false
              for _,e in ipairs(g.units) do if e.object==u then tracked=true end end
              seenInGroup[u.id]=tracked
            end
            origClear(units)
          end
          setup(); a=build(root,101); now=30; rt:Tick()
          action('release_move',{a},{150,0,150})
          rt:Tick()
        ''')
        self.assertEqual(self.ev('g.released'), 1)
        # The withdrawn unit was already out of tracking when it was cleared.
        self.assertFalse(self.ev('seenInGroup[101]'))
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
        self.assertIn('остановлен', self.ev("L.Message(Sync.SquadAssemblyPlaytest.armies[1].message,'ru')"))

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
            if path=='/playtest/lua/probe.lua' then return {Run=function() return true end, isKnownCase=function() return true end} end
            if path=='/lua/simutils.lua' then return {GetCurrentCommandSourceArmy=function() return source end} end
            error(path)
          end
        ''')
        self.lua.execute((MOD / 'hook/lua/SimCallbacks.lua').read_text())
        self.runlua("Callbacks.SquadAssemblyPlaytest({action='configure',army=2},{make(99,true,2)})")
        self.assertEqual(self.ev('secureCalls'), 1)
        self.assertEqual(self.ev('Sync.SquadAssemblyPlaytest.armies[1].army'), 1)
        self.runlua("ArmyBrains[2].Human=true; source=2; Sync={}; Callbacks.SquadAssemblyPlaytest({action=\x27configure\x27,army=1},{root})")
        self.assertIsNotNone(self.ev('Sync.SquadAssemblyPlaytest.armies[2]'))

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
                  function WARN(message) end
                  function LOG(message) end
                  function import(path)
                    assert(string.find(path,'/custom-install/',1,true) or path=='/lua/simutils.lua')
                    if path=='/lua/simutils.lua' then return {GetCurrentCommandSourceArmy=function() return 1 end} end
                    if string.find(path,'runtime.lua',1,true) then return {GetRuntime=function() return {} end} end
                    if string.find(path,'service.lua',1,true) then return {Request=function() requested=true end} end
                    if string.find(path,'probe.lua',1,true) then return {Run=function() end, isKnownCase=function() return true end} end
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
        diagnostics = MOD / 'lua/chain_diagnostics.lua'
        if diagnostics.exists():
            self.lua.globals().PSGChainDiagnostics105 = self.lua.execute(diagnostics.read_text())
        self.lua.globals().localization=self.lua.execute((MOD / 'lua/localization.lua').read_text())
        self.lua.globals().counterModule=self.lua.execute((MOD / 'lua/factory_counters.lua').read_text())
        self.lua.globals().routeDiagnostics=self.lua.execute((MOD / 'lua/route_diagnostics.lua').read_text())
        self.lua.globals().markers=self.lua.execute((MOD / 'lua/map_markers.lua').read_text())
        self.lua.execute('''
          __language='RU'
          function Vector(x,y,z) return {x,y,z} end
          selected={}
          function GetSelectedUnits() return selected end
          function selectionFactory(id,army,faction)
            local u={id=id,army=army or 1,faction=faction or 'UEF'}
            function u:IsDead() return false end
            function u:GetArmy() return self.army end
            function u:GetEntityId() return self.id end
            function u:GetBlueprint() return {BlueprintId='ueb0101',CategoriesHash={FACTORY=true,[self.faction]=true}} end
            return u
          end
          function GetCamera() return {GetTargetZoom=function() return 20 end, GetMaxZoom=function() return 1000 end,GetMinZoom=function() return 0 end} end
          function LOC(text) return (string.gsub(text,'^<LOC [^>]+>','')) end
          lists={}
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
            function c:GetRootFrame() return frame end
            function c:GetTopmostDepth()
              local d=self.Depth()
              for _,v in ipairs(controls) do d=math.max(d,v.Depth()) end
              return d
            end
            function c:ApplyFunction(fn)
              fn(self)
              for _,child in ipairs(controls) do if child.parent==self then child:ApplyFunction(fn) end end
            end
            function c:SetText(t) self.text=t end
            function c:GetStringAdvance(t) return string.len(t)*4 end
            function c:DisableHitTest() self.noHit=true end
            function c:EnableHitTest() self.noHit=false end
            function c:UseAlphaHitTest(v) self.alphaHit=v end
            function c:SetRenderPass(v) assert(type(v)=='number'); self.renderPass=v end
            function c:SetTexture(v) self.texture=v end
            function c:SetNewTextures(n,a,h,d) self.mNormal=n; self.mActive=a; self.mHighlight=h; self.mDisabled=d end
            function c:ApplyTextures() self.texture=self.mNormal end
            function c:SetFont(f,s) self.fontSize=s end
            function c:SetColor(v) self.color=v end
            function c:SetColors(fg,bg) self.foreground=fg; self.background=bg end
            function c:IsHidden() return self.hidden end
            function c:Destroy() self.destroyed=true end
            function c:SetNeedsFrameUpdate(v) self.needsFrame=v end
            function c:SetSolidColor(v) self.color=v end
            function c:Hide() self.hidden=true end
            function c:Show() self.hidden=false end
            function c:SetHidden(v) self.hidden=v and true or false end
            function c:SetNewClipToWidth(v) assert(type(v)=='boolean') end
            table.insert(controls,c)
            return c
          end
          frame=control(); frame.Width:Set(1568); frame.Height:Set(882)
          function GetFrame() return frame end
          function GetFocusArmy() return 1 end
          function PostDragger(frame,keycode,dragger) postedDragger=dragger end
          function GetMouseWorldPos() return {42,0,99} end
          function LOG(s) table.insert(messages,s) end
          function WARN(s) table.insert(messages,s) end
          function SimCallback(data,selection) assert(selection==true); table.insert(sent,data) end
          view=control(frame); view.Width:Set(1568); view.Height:Set(882); view.Depth:Set(80)
          function view:Project(p) return {x=p[1],y=p[3]} end
          view.HandleEvent=function(self,event) stockEvents=stockEvents+1; return 'stock' end
          function hidden(c)
            return c.hidden -- Deliberately shallow: native children must be hidden explicitly.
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
            postedDragger=nil
            dispatch(x,y,{Type='ButtonPress',Modifiers={Left=true}})
            if postedDragger then
              postedDragger:OnRelease(x,y)
            else
              dispatch(x,y,{Type='ButtonRelease',Modifiers={Left=true}})
            end
          end
          function row(key)
            for _,c in ipairs(controls) do if c.psgRowKey==key then return c end end
            return nil
          end
          local layout={}
          function layout.ScaleNumber(n) return math.floor(n*(__testScale or 0.8)) end
          function layout.SetWidth(c,w) c.Width:Set(layout.ScaleNumber(w)) end
          function layout.SetDimensions(c,w,h) c.Width:Set(layout.ScaleNumber(w)); c.Height:Set(layout.ScaleNumber(h)) end
          function layout.AtLeftTopIn(c,p,x,y)
            c.leftAnchored=true
            c.Left:Set(function() return p.Left()+layout.ScaleNumber(x) end)
            c.Top:Set(function() return p.Top()+layout.ScaleNumber(y) end)
          end
          function layout.AtRightIn(c,p,x)
            c.Right:Set(function() return p.Right()-layout.ScaleNumber(x) end)
            if not c.leftAnchored then c.Left:Set(function() return c.Right()-c.Width() end) end
          end
          function layout.AtRightTopIn(c,p,x,y)
            layout.AtRightIn(c,p,x)
            c.Top:Set(function() return p.Top()+layout.ScaleNumber(y) end)
          end
          function layout.FillParent(c,p)
            c.Left:Set(p.Left); c.Top:Set(p.Top); c.Width:Set(p.Width); c.Height:Set(p.Height)
          end
          function import(path)
            if path=='/mod/lua/route_diagnostics.lua' then return {GetRouteDiagnostics=function() return routeDiagnostics end} end
            if path=='/mod/lua/localization.lua' then return {GetLocalization=function() return localization end} end
            if path=='/mod/lua/factory_counters.lua' then return {GetFactoryCounters=function() return counterModule end} end
            if path=='/mod/lua/map_markers.lua' then return {GetMapMarkers=function() return markers end} end
            if path=='/lua/ui/game/tooltip.lua' then return {CreateMouseoverDisplay=function(c,data,delay) tooltip={control=c,data=data,delay=delay} end,DestroyMouseoverDisplay=function() tooltip=false end} end
            if path=='/lua/ui/uiutil.lua' then return {
              bodyFont='font', UIRP_PostGlow=8, UIFile=function(path) return path end,
              CreateTextBox=function(parent)
                list=control(parent); list.rows={}; list.scrollbar=true; list.bar=control(list); list.bar.noHit=true; list.arrow=control(list.bar); list.arrow.noHit=true; table.insert(lists,list)
                function list:DeleteAllItems() self.rows={} end
                function list:AddItem(text) table.insert(self.rows,text) end
                function list:ScrollToTop() self.scrolled=true end
                return list
              end,
              CreateVertScrollbarFor=function(c) c.scrollbar=true end,
              CreateText=function(parent,text) local c=control(parent); c.text=text; table.insert(labels,c); return c end,
              CreateButtonWithDropshadow=function(parent,texture,text)
                local c=control(parent); c.mNormal='normal'; c.mActive='active'; c.mHighlight='hover'; c.mDisabled='disabled'; buttons[text]=c; c.label=control(c); c.label:SetText(text); c.label:DisableHitTest()
                c.HandleEvent=function(self,event)
                  if event.Type=='ButtonPress' then self.pressed=true; self.psgMods=event.Modifiers
                  elseif event.Type=='ButtonRelease' and self.pressed then self.pressed=false; self:OnClick(self.psgMods) end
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
            if path=='/lua/maui/group.lua' then return {Group=function(parent) local c=control(parent); if not overlay then overlay=c end; return c end} end
            if path=='/lua/maui/bitmap.lua' then return {Bitmap=function(parent) local c=control(parent); if not background then background=c end; return c end} end
            if path=='/lua/maui/dragger.lua' then return {Dragger=function()
              local d={OnMove=function() end,OnRelease=function() end,OnCancel=function() end,Destroy=function() end}
              return d
            end} end
            if path=='/lua/ui/game/worldview.lua' then return {GetWorldViews=function() return {main=view} end} end
            error(path)
          end
        ''')
        self.lua.execute((MOD / 'lua/ui.lua').read_text())
        self.lua.execute('frame.Width:Set(%s); frame.Height:Set(%s); __testScale=%s' % (getattr(self,'fixture_width',1568),getattr(self,'fixture_height',882),getattr(self,'fixture_scale',0.8)))
        self.lua.execute("Create({name='Platoon Squad Generator',version=8,location='/mod'})")
        if not getattr(self, 'fixture_initial_hidden', False):
            self.lua.execute("buttons['Squad Manager']:OnClick()")

    def ev(self, text): return self.lua.eval(text)
    def runlua(self, text): return self.lua.execute(text)

    def test_power_button_still_works_and_route_editor_is_gone(self):
        # The route editor and its picker buttons were removed with v28; the
        # power toggle is a real feature and must keep working.
        self.runlua("selected={selectionFactory(99)}; click(buttons['Автоотряды: вкл / выкл'])")
        self.assertEqual(self.ev('sent[1].Args.action'),'power')
        self.assertIsNone(self.ev('buttons[' + repr('Маршрут: Move +') + ']'))
        self.assertIsNone(self.ev('buttons[' + repr('Маршрут: Patrol') + ']'))
        self.assertEqual(self.ev('stockEvents'),0)

    def test_selection_status_lighting_and_stale_group_safety(self):
        self.runlua("""local power=buttons['Автоотряды: вкл / выкл']
          local prod=buttons['Автопроизводство']
          assert(power.label.text=='Не выделен завод' and power.texture=='normal')
          local s={id=1,entityId=10,revision=1,state='running',cycleList=true,
            production={enabled=true},plans={},items={},catalogue={},route={}}
          Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},snapshot=s})
          assert(power.label.text=='Не выделен завод' and prod.texture=='normal')
          selected={selectionFactory(10)}; overlay:OnFrame(.4)
          assert(power.label.text=='Автоотряды: ВКЛ' and power.label.color=='ff8df0aa')
          assert(power.texture=='active' and prod.texture=='active')
          s.state='paused'; s.production.enabled=false; Update({army=1,snapshot=s})
          assert(power.label.text=='Автоотряды: ВЫКЛ' and power.label.color=='ffff8a80')
          assert(power.texture=='normal' and prod.texture=='normal')
          selected={selectionFactory(99)}; overlay:OnFrame(.4)
          assert(power.label.text=='Автоотряды: ВЫКЛ' and prod.texture=='normal')
          local n=table.getn(sent); prod:OnClick(); assert(table.getn(sent)==n)
          selected={}; overlay:OnFrame(.4)
          assert(power.label.text=='Не выделен завод')
          n=table.getn(sent); power:OnClick(); assert(table.getn(sent)==n)
        """)

    def test_power_never_toggles_last_group_for_nonfactory_or_multiple_selection(self):
        self.runlua("""local power=buttons['Автоотряды: вкл / выкл']
          Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},
            snapshot={id=1,entityId=10,revision=2,state='running',plans={},items={},catalogue={},route={}}})
          local unit=selectionFactory(77)
          function unit:GetBlueprint() return {CategoriesHash={MOBILE=true}} end
          selected={unit}; overlay:OnFrame(.4); local n=table.getn(sent)
          power:OnClick(); assert(table.getn(sent)==n and power.label.text=='Не выделен завод')
          selected={selectionFactory(10),selectionFactory(20)}; overlay:OnFrame(.4)
          n=table.getn(sent); power:OnClick(); assert(table.getn(sent)==n)
        """)

    def test_assistant_selection_and_faction_accent(self):
        self.runlua("""local power=buttons['Автоотряды: вкл / выкл']
          local s={id=1,entityId=10,revision=2,state='running',plans={},items={},catalogue={},route={}}
          Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={{entityId=11}}}},snapshot=s})
          selected={selectionFactory(11,1,'CYBRAN')}; overlay:OnFrame(.4)
          assert(power.label.text=='Автоотряды: ВКЛ' and power.texture=='active')
          local accent=false
          for _,c in ipairs(controls) do if c.psgFactionAccent then accent=c end end
          assert(accent and accent.color=='ffed7777')
          selected={selectionFactory(11,2,'CYBRAN')}; overlay:OnFrame(.4)
          -- Changing ownership without changing the ID can occur on capture;
          -- the next synced state still clears the display safely.
          Update({army=1,snapshot=s})
          assert(power.label.text=='Не выделен завод')
        """)

    def test_production_button_controls_only_selected_snapshot_group(self):
        self.runlua("""local u=selectionFactory(10)
          function u:IsRepeatQueue() return false end
          function GetUnitById(id) if id==10 then return u end end
          selected={u}
          local s={id=1,entityId=10,revision=3,state='running',production={enabled=false},plans={},items={},catalogue={},route={}}
          Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},snapshot=s})
          buttons['Автопроизводство']:OnClick()
          assert(sent[1].Args.action=='production_enable' and sent[1].Args.groupId==1 and sent[1].Args.nativeRepeat==false)
        """)

    def test_cycle_icon_is_on_groups_page_and_retains_hover(self):
        self.runlua("""assert(not buttons['Ещё'])
          local c=buttons['Повтор списка']; assert(c and not c.hidden and c.label.text=='')
          c:HandleEvent({Type='MouseEnter'}); assert(tooltip and string.find(tooltip.data.body,'списка',1,true))
          buttons['Составы']:OnClick(); assert(c.hidden and not tooltip)
          buttons['Группы']:OnClick(); assert(not c.hidden)
        """)

    def test_first_unit_click_creates_a_draft_instead_of_a_dead_end(self):
        # v30: with no squad, clicking a unit only said "add a squad first". The
        # natural way to start is to click a unit, so that click now creates the
        # first draft. It must stay a DRAFT: nothing may be saved implicitly.
        self.runlua("""
          Update({army=1,snapshot={id=1,state='running',items={},plans={},catalogue={'tank'},route={}}})
          click(buttons['Составы'])
          buttons['unit_slot_1']:OnClick()
        """)
        # No draft existed, so the click must not have sent anything yet.
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        # And the draft it made is a real one unit draft, ready to be saved.
        self.runlua("buttons['Сохранить сквады']:OnClick()")
        self.assertEqual(self.ev('sent[1].Args.action'), 'plans_save')
        self.assertEqual(self.ev('sent[1].Args.plans[1].items[1].count'), 1)

    def test_a_second_unit_click_goes_into_the_same_draft(self):
        # Once a draft exists the old behaviour stands: the click only adjusts
        # counts, it never creates another squad.
        self.runlua("""
          Update({army=1,snapshot={id=1,state='running',items={},plans={},catalogue={'tank'},route={}}})
          click(buttons['Составы'])
          buttons['unit_slot_1']:OnClick()
          buttons['unit_slot_1']:OnClick()
          buttons['Сохранить сквады']:OnClick()
        """)
        self.assertEqual(self.ev('table.getn(sent[1].Args.plans)'), 1, 'no second squad')
        self.assertEqual(self.ev('sent[1].Args.plans[1].items[1].count'), 2)

    def test_a_confirmation_does_not_survive_a_tab_change(self):
        # Deleting a squad requires a second press. That armed state used to
        # persist across tab changes: press Delete, go do something else, come
        # back, press once - and the squad was gone without the player ever
        # confirming deliberately. Leaving a tab must disarm the confirmation.
        self.runlua("""
          Update({army=1,groups={},snapshot={id=1,state='running',items={},plans={},catalogue={'tank'},route={}}})
          click(buttons['Составы'])
          buttons['+ Сквад']:OnClick()
          buttons['unit_slot_1']:OnClick()
        """)
        before = self.ev('table.getn(sent)')
        # Press Delete once, then wander off to another tab and come back.
        self.runlua("buttons['Удалить сквад']:OnClick(); click(buttons['Группы']); click(buttons['Составы'])")
        # The next press must ARM again, not delete.
        self.runlua("buttons['Удалить сквад']:OnClick()")
        self.assertEqual(self.ev('table.getn(sent)'), before,
                         'a confirmation must not survive a tab change')

    def test_a_confirmation_still_works_within_the_same_tab(self):
        # The reset must not break the feature: two presses in a row still act.
        self.runlua("""
          Update({army=1,groups={},snapshot={id=1,state='running',items={},plans={},catalogue={'tank'},route={}}})
          click(buttons['Составы'])
          buttons['+ Сквад']:OnClick()
          buttons['unit_slot_1']:OnClick()
        """)
        before = self.ev('table.getn(sent)')
        self.runlua("buttons['Удалить сквад']:OnClick()")
        self.assertEqual(self.ev('table.getn(sent)'), before, 'first press only arms')
        self.runlua("overlay:OnFrame(0.5); buttons['Удалить сквад']:OnClick()")
        self.assertGreater(self.ev('table.getn(sent)'), before,
                           'second press on the same tab must act')

    def test_world_click_without_an_armed_pick_never_sends_a_mod_order(self):
        # With no pick armed the mod must stay out of the way: no request, and
        # the click reaches the game untouched.
        self.runlua("click(buttons['Составы']); view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}}); view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true}})")
        self.assertEqual(self.ev('table.getn(sent)'),0)

    def test_right_click_cancels_without_stock_order(self):
        # A right click never issues a mod order, armed or not.
        self.runlua("view:HandleEvent({Type='ButtonPress',Modifiers={Right=true}}); view:HandleEvent({Type='ButtonRelease',Modifiers={Right=true}})")
        self.assertEqual(self.ev('table.getn(sent)'),0)

    def test_blank_map_and_hide_preserve_stock_orders(self):
        self.runlua("view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('stockEvents'),1)
        self.runlua("click(buttons['Составы']); buttons['Сбор']:OnClick(); click(buttons['Squad Manager']); view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('stockEvents'),2)

    def test_tabbed_panel_above_world_and_inside_screen(self):
        self.assertGreater(self.ev('overlay.Depth()'),self.ev('view.Depth()'))
        self.assertGreater(self.ev('overlay.Left()'),1000)
        self.assertLess(self.ev('overlay.Right()'),1568)
        self.assertLess(self.ev('overlay.Bottom()'),882)

    def test_click_failure_logged(self):
        self.runlua("selected={selectionFactory(99)}; SimCallback=function() error('send failed') end; click(buttons['Автоотряды: вкл / выкл'])")
        self.assertIn('click_failed power',self.ev('messages[table.getn(messages)]'))

    def test_arbitrary_editor_sends_exact_counts_and_formation(self):
        self.runlua("""Update({army=1,snapshot={id=1,state='running',items={},plans={},catalogue={'tank'},route={}}})
          buttons['+ Сквад']:OnClick();
          buttons['unit_slot_1']:OnClick(); buttons['unit_slot_1']:OnClick(); buttons['Широкий']:OnClick()
          buttons['Сохранить сквады']:OnClick()
        """)
        self.assertEqual(self.ev('sent[1].Args.action'),'plans_save')
        self.assertEqual(self.ev('sent[1].Args.plans[1].items[1].count'),2)
        self.assertEqual(self.ev('sent[1].Args.plans[1].formation'),'AttackFormation')

    # --- LMB / RMB / Shift mouse button identification (v50 fix) ---
    #
    # The FAF Button (lua/maui/button.lua) creates a Dragger on ANY ButtonPress
    # and fires OnClick on ANY release — it does not check which button. The
    # old wrapper let RMB fall through to the FAF button when slot.bp was nil
    # or when Modifiers.Right was not detected, causing RMB to order a unit
    # (+1) instead of removing one (-1). These tests verify the fix.

    def setup_unit_slot(self):
        """Open the composition tab, create a draft, leave unit_slot_1 ready."""
        self.runlua("""Update({army=1,snapshot={id=1,state='running',items={},plans={},catalogue={'tank'},route={}}})
          click(buttons['Составы']); buttons['+ Сквад']:OnClick()
        """)

    def slot_event(self, slot_name, event_type, modifiers_table):
        self.runlua("""local s=buttons['%s']
          local x,y=s.Left()+s.Width()/2,s.Top()+s.Height()/2
          dispatch(x,y,{Type='%s',Modifiers=%s})
        """ % (slot_name, event_type, modifiers_table))

    def save_and_count(self):
        """Save the draft and return the first item's count, or 0 if no save."""
        self.runlua("buttons['Сохранить сквады']:OnClick()")
        n = self.ev('table.getn(sent)')
        if n == 0:
            return 0
        return self.ev('(sent[%d].Args.plans[1].items[1] or {count=0}).count' % n)

    def test_lmb_press_release_increments_by_one(self):
        self.setup_unit_slot()
        self.slot_event('unit_slot_1', 'ButtonPress', '{Left=true}')
        self.slot_event('unit_slot_1', 'ButtonRelease', '{Left=true}')
        self.assertEqual(self.save_and_count(), 1)

    def test_rmb_press_decrements_by_one(self):
        self.setup_unit_slot()
        for _ in range(3):
            self.slot_event('unit_slot_1', 'ButtonPress', '{Left=true}')
            self.slot_event('unit_slot_1', 'ButtonRelease', '{Left=true}')
        self.slot_event('unit_slot_1', 'ButtonPress', '{Right=true}')
        self.slot_event('unit_slot_1', 'ButtonRelease', '{Right=true}')
        self.assertEqual(self.save_and_count(), 2)

    def test_rmb_never_orders_a_unit(self):
        """RMB on a slot with a unit must NOT order (no +1 from FAF OnClick).
        This is the core bug: RMB sometimes increased the count."""
        self.setup_unit_slot()
        self.slot_event('unit_slot_1', 'ButtonPress', '{Right=true}')
        self.slot_event('unit_slot_1', 'ButtonRelease', '{Right=true}')
        # No item ordered → save blocked (empty plan) → 0
        self.assertEqual(self.save_and_count(), 0)

    def test_rmb_on_empty_slot_does_not_order(self):
        """RMB on a slot with no blueprint (empty catalogue slot) must not
        trigger the FAF button's OnClick."""
        self.setup_unit_slot()
        self.slot_event('unit_slot_2', 'ButtonPress', '{Right=true}')
        self.slot_event('unit_slot_2', 'ButtonRelease', '{Right=true}')
        self.assertEqual(self.save_and_count(), 0)

    def test_shift_lmb_increments_by_five(self):
        self.setup_unit_slot()
        self.slot_event('unit_slot_1', 'ButtonPress', '{Left=true,Shift=true}')
        self.slot_event('unit_slot_1', 'ButtonRelease', '{Left=true,Shift=true}')
        self.assertEqual(self.save_and_count(), 5)

    def test_shift_rmb_decrements_by_five(self):
        self.setup_unit_slot()
        # Order 10 via two Shift+LMB clicks
        for _ in range(2):
            self.slot_event('unit_slot_1', 'ButtonPress', '{Left=true,Shift=true}')
            self.slot_event('unit_slot_1', 'ButtonRelease', '{Left=true,Shift=true}')
        # Remove 5 via Shift+RMB
        self.slot_event('unit_slot_1', 'ButtonPress', '{Right=true,Shift=true}')
        self.slot_event('unit_slot_1', 'ButtonRelease', '{Right=true,Shift=true}')
        self.assertEqual(self.save_and_count(), 5)

    def test_rmb_while_lmb_held_does_not_increment(self):
        """LMB press then RMB press+release then LMB release: no spurious +1
        from RMB. The old code let the FAF Dragger fire OnClick on RMB release."""
        self.setup_unit_slot()
        self.slot_event('unit_slot_1', 'ButtonPress', '{Left=true}')
        self.slot_event('unit_slot_1', 'ButtonPress', '{Right=true}')
        self.slot_event('unit_slot_1', 'ButtonRelease', '{Right=true}')
        self.slot_event('unit_slot_1', 'ButtonRelease', '{Left=true}')
        self.assertEqual(self.save_and_count(), 1)

    def test_shift_rmb_below_zero_removes_item_not_negative(self):
        """Shift+RMB (-5) when count is 4: the item is removed entirely (count
        drops to -1 internally, triggers <=0 removal). No negative count is
        stored or displayed. Saving an empty plan is blocked by empty_plan."""
        self.setup_unit_slot()
        # Order 4 via LMB
        for _ in range(4):
            self.slot_event('unit_slot_1', 'ButtonPress', '{Left=true}')
            self.slot_event('unit_slot_1', 'ButtonRelease', '{Left=true}')
        # Shift+RMB (-5) on count=4
        self.slot_event('unit_slot_1', 'ButtonPress', '{Right=true,Shift=true}')
        self.slot_event('unit_slot_1', 'ButtonRelease', '{Right=true,Shift=true}')
        # Plan is now empty → save blocked (returns 0)
        self.assertEqual(self.save_and_count(), 0)

    def test_foreign_payload_not_shown_and_long_route_scroll_stable(self):
        self.runlua("""local route={}
          for i=1,32 do route[i]={action='patrol',position={i,0,i}} end
          s={id=1,state='running',items={},plans={},catalogue={},route=route}
          Update({army=1,snapshot=s}); rows=lists[2].rows
          Update({army=1,snapshot=s}); assert(rows==lists[2].rows)
          Update({army=2,snapshot={id=999}})
          assert(table.getn(lists[2].rows)==32 and lists[2].scrollbar)
        """)

    def test_counter_colours_projection_focus_and_cleanup(self):
        self.runlua("""Update({army=1,counters={{id=1,root={50,0,50},height=7,arrived=11,total=8}}})
          numerator=false; denominator=false
          for _,c in ipairs(labels) do if c.text=='11' then numerator=c elseif c.text=='/8' then denominator=c end end
          assert(numerator and denominator and numerator.noHit and denominator.noHit)
          assert(numerator.color=='ffffcf55' and denominator.color=='ffacb8c0')
          local x=numerator.Left(); view.Left:Set(20); numerator:OnFrame(); assert(numerator.Left()==x+20)
          Update({army=1,counters={{id=1,root={50,0,50},height=7,arrived=16,total=8}}})
          assert(numerator.color=='ffff6060')
          Update({army=1,counters={}}); assert(numerator.destroyed and denominator.destroyed)
        """)

    def test_counter_strategic_size_and_offset(self):
        self.runlua("""function GetCamera() return {GetTargetZoom=function() return 900 end,GetMaxZoom=function() return 1000 end,GetMinZoom=function() return 0 end} end
          Update({army=1,counters={{id=1,root={50,0,50},height=7,arrived=4,total=8}}})
          for _,c in ipairs(labels) do if c.text=='4' then assert(c.fontSize==10 and c.Left()>50) end end
        """)

    def test_boundary_colours_and_small_strategic_text(self):
        self.runlua("""assert(counterModule.Color(8,8)=='ffcbd6dc')
          assert(counterModule.Color(9,8)=='ffffcf55')
          assert(counterModule.Color(15,8)=='ffffcf55')
          assert(counterModule.Color(16,8)=='ffff6060')
          assert(counterModule.Color(17,8)=='ffff6060')
        """)

    def test_visibility_button_cancels_picker_but_does_not_stop_factory(self):
        self.runlua("click(buttons['Составы']); buttons['Сбор']:OnClick(); click(buttons['Squad Manager']); assert(overlay.hidden); view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('stockEvents'),1)
        self.assertEqual(self.ev('table.getn(sent)'),0)

    def test_default_interface_has_no_pause_instruction(self):
        self.runlua("for _,c in ipairs(labels) do assert(not string.find(c.text or '', 'фабрика на паузе',1,true)) end")

    def test_visibility_button_has_one_horizontal_anchor_and_small_hitbox(self):
        self.runlua("""local c=buttons['Squad Manager']
          assert(c.Right()-c.Left()==c.Width() and c.Width()<=160)
          assert(c.Left()>=0 and c.Right()<=frame.Width())
          dispatch(100,c.Top()+3,{Type='ButtonPress',Modifiers={Left=true}})
        """)
        self.assertEqual(self.ev('stockEvents'),1)

    def test_default_button_uses_scaled_hud_offsets(self):
        self.runlua("""local c=buttons['Squad Manager']
          assert(frame.Right()-c.Right()==math.floor(120*__testScale))
          assert(c.Top()-frame.Top()==math.floor(286*__testScale))
        """)

    def test_dragging_button_moves_panel_and_panel_opens_away_from_edge(self):
        # The visibility button is draggable. Dragging it to the left half of
        # the screen makes the panel open to the RIGHT of the button; dragging
        # it to the right half makes the panel open to the LEFT.
        self.runlua("""local c=buttons['Squad Manager']
          -- Default: button is at the right edge, panel opens LEFT.
          assert(overlay.Right()<=c.Left())
          -- Start a drag: press registers the dragger via PostDragger.
          local mx,my=c.Left(),c.Top()
          c:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=mx,MouseY=my})
          assert(postedDragger and postedDragger.OnMove)
          -- Drag the button to near the left edge (screen x=100).
          postedDragger:OnMove(100, my)
          postedDragger:OnRelease(100, my)
          -- Button moved to the left half; panel now opens to the RIGHT.
          assert(c.Left()<frame.Width()*0.5)
          assert(overlay.Left()>=c.Right())
        """)

    def test_drag_invalidates_cached_coordinates_and_panel_follows(self):
        # Model LazyVar caching: changing a plain Lua table does not invalidate
        # a cached coordinate; property :Set() does. The real FAF engine also
        # tracks dependencies between LazyVars.
        self.runlua("""
          local epoch=0
          local function cached(value)
            local p={value=value, epoch=-1}
            function p:Set(v) self.value=v; epoch=epoch+1 end
            return setmetatable(p,{__call=function(self)
              if self.epoch~=epoch then
                self.result=type(self.value)=='function' and self.value() or self.value
                self.epoch=epoch
              end
              return self.result
            end})
          end
          local c=buttons['Squad Manager']
          c.Left=cached(c.Left()); c.Top=cached(c.Top())
          overlay.Left=cached(overlay.Left.value); overlay.Top=cached(overlay.Top.value)
          local x,y=c.Left(),c.Top(); local originalPanel=overlay.Left()
          c:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=x,MouseY=y})
          postedDragger:OnMove(100,200)
          assert(c.Left()==100 and c.Top()==200)
          assert(overlay.Left()~=originalPanel and overlay.Left()>=c.Right())
          postedDragger:OnRelease(100,200)
          assert(c.Left()==100 and c.Top()==200)
        """)

    def test_inactive_tabs_hide_every_descendant_including_labels_and_scrollbars(self):
        self.runlua("""assert(lists[1].hidden and lists[1].bar.hidden and lists[1].arrow.hidden)
          assert(buttons['+ Сквад'].hidden and buttons['+ Сквад'].label.hidden)
          assert(not buttons['Автопроизводство'].hidden and not buttons['Автопроизводство'].label.hidden)
          -- The last 'Составы' button is the overview shortcut, not the visibility toggle.
          buttons['Составы']:OnClick()
          assert(lists[1].hidden and lists[1].bar.hidden and lists[1].arrow.hidden)
          assert(not buttons['+ Сквад'].hidden and not buttons['+ Сквад'].label.hidden)
          assert(buttons['Автопроизводство'].hidden and lists[2].hidden)
          Update({army=1,snapshot={id=1,state='running',plans={},items={},catalogue={'tank'},route={}}})
          assert(buttons['Автопроизводство'].hidden and lists[2].hidden)
        """)

    def test_hide_panel_hides_descendants_and_show_restores_only_active_page(self):
        self.runlua("""buttons['Составы']:OnClick(); click(buttons['Squad Manager'])
          assert(overlay.hidden and buttons['+ Сквад'].hidden and lists[1].arrow.hidden)
          Update({army=1,snapshot={id=1,state='running',plans={},items={},catalogue={'tank'},route={}}})
          assert(buttons['+ Сквад'].hidden and lists[1].arrow.hidden)
          click(buttons['Squad Manager'])
          assert(not overlay.hidden and not buttons['+ Сквад'].hidden)
          assert(buttons['Автопроизводство'].hidden and lists[2].hidden)
        """)

    def test_selected_unit_icon_does_not_leak_out_of_squads_tab_after_sync(self):
        self.runlua("""Update({army=1,snapshot={id=1,state='running',plans={},items={},catalogue={'tank'},route={}}})
          buttons['+ Сквад']:OnClick(); buttons['unit_slot_1']:OnClick()
          selectedIcon=false
          for _,c in ipairs(controls) do if c.texture and string.find(c.texture,'tank_icon',1,true) then selectedIcon=c end end
          assert(selectedIcon and selectedIcon.hidden)
          buttons['Составы']:OnClick(); assert(not selectedIcon.hidden)
          buttons['Группы']:OnClick(); assert(selectedIcon.hidden)
          Update({army=1}); assert(selectedIcon.hidden)
        """)

    def test_empty_catalogue_and_save_explain_missing_input(self):
        self.runlua("""Update({army=1,snapshot={id=1,state='running',plans={},items={},catalogue={},route={}}})
          buttons['+ Сквад']:OnClick()
          assert(string.find(lists[1].rows[1],'Пустой состав',1,true))
          assert(buttons['unit_slot_1'].hidden)
          found=false
          for _,c in ipairs(labels) do if string.find(c.text or '', 'Нет доступных типов',1,true) then found=true end end
          assert(found)
          buttons['Сохранить сквады']:OnClick(); assert(table.getn(sent)==0)
        """)

    def test_add_composition_on_unregistered_selected_factory_requests_enable(self):
        self.runlua("""buttons['+ Сквад']:OnClick(); assert(sent[1].Args.action=='power')
          Update({army=1,snapshot={id=1,state='running',plans={},items={},catalogue={'tank'},route={}}})
          assert(table.getn(lists[1].rows)==1)
          buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(sent[2].Args.action=='plans_save' and sent[2].Args.plans[1].items[1].blueprint=='tank')
        """)

    def test_projection_driver_survives_missing_hidden_method_and_camera_motion_without_sync(self):
        self.runlua("""view.IsHidden=nil
          Update({army=1,snapshot={id=1,state='running',plans={},items={},catalogue={},route={{action='patrol',position={100,0,100}}}},counters={{id=1,root={50,0,50},height=7,arrived=1,total=8}}})
          marker=false; counter=false
          for _,c in ipairs(labels) do if c.text=='[P1]' then marker=c elseif c.text=='1' then counter=c end end
          assert(marker and counter)
          local x,y=marker.Left(),counter.Left()
          view.Left:Set(80)
          for _,c in ipairs(controls) do if c.needsFrame and not c.destroyed then c:OnFrame(1/30) end end
          assert(marker.Left()==x+80 and counter.Left()==y+80)
          assert(not marker.needsFrame and not counter.needsFrame)
          assert(lists[2].rows[1] and string.find(lists[2].rows[1],'100',1,true))
        """)

    def test_broken_projection_does_not_abort_route_list_and_logs_are_bounded(self):
        self.runlua("""function view:Project() error('projection fault') end
          s={id=1,state='running',plans={},items={},catalogue={},route={{action='patrol',position={100,0,100}}}}
          for i=1,500 do
            Update({army=1,snapshot=s,counters={{id=1,root={50,0,50},height=7,arrived=1,total=8}}})
            for _,c in ipairs(controls) do if c.needsFrame and not c.destroyed then c:OnFrame(.1) end end
          end
          assert(table.getn(lists[2].rows)==1)
          n=0
          for _,line in ipairs(messages) do if string.find(line,'disabled:',1,true) then n=n+1 end end
          assert(n<=6)
        """)

    def test_native_hover_delay_and_mouse_exit_keep_click_behavior(self):
        self.runlua("""local c=buttons['unit_slot_1']
          c:HandleEvent({Type='MouseEnter'})
          assert(tooltip.delay==1.2 and string.find(tooltip.data.body,'ЛКМ',1,true))
          c:HandleEvent({Type='MouseExit'}); assert(not tooltip)
          lists[1]:HandleEvent({Type='MouseEnter'}); assert(tooltip.delay==1.2)
          buttons['Группы']:OnClick(); assert(not tooltip)
        """)

    def test_constant_visual_state_does_not_allocate_controls_each_sync(self):
        self.runlua("""local s={id=1,state='running',plans={},items={},catalogue={},route={{action='patrol',position={100,0,100}}}}
          local data={army=1,snapshot=s,counters={{id=1,root={50,0,50},height=7,arrived=1,total=8}}}
          Update(data); local before=table.getn(controls)
          for i=1,500 do Update(data) end
          assert(table.getn(controls)==before)
          local drivers=0
          for _,c in ipairs(controls) do if c.needsFrame and not c.destroyed then drivers=drivers+1 end end
          assert(drivers==3) -- panel selection + marker driver + counter driver
        """)

    def test_delete_has_confirmation_and_sends_explicit_empty_sequence(self):
        self.runlua("""Update({army=1,snapshot={id=1,state='running',plans={{items={{blueprint='tank',count=2}},repeats=1,formation='GrowthFormation'}},items={},catalogue={'tank'},route={}}})
          buttons['Удалить сквад']:OnClick(); assert(table.getn(sent)==0)
          overlay:OnFrame(0.5); buttons['Удалить сквад']:OnClick()
          assert(sent[1].Args.action=='plans_delete' and table.getn(sent[1].Args.plans)==0)
          Update({army=1,snapshot={id=1,state='running',total=0,plans={},items={},catalogue={'tank'},route={}},message={key='plans_deleted',args={}}})
          assert(table.getn(lists[1].rows)==0)
        """)

    def test_fault_never_displays_on_and_primary_recovers_without_reset(self):
        self.runlua("""selected={selectionFactory(10)}
          Update({army=1,groups={{id=1,rootEntityId=10,status='fault',factories={}}},snapshot={id=1,entityId=10,state='fault',faultFactory=11,total=0,plans={},items={},catalogue={},route={}}})
          assert(string.find(buttons['Автоотряды: вкл / выкл'].label.text,'остановлен',1,true))
          buttons['Дальше']:OnClick(); assert(sent[1].Args.action=='repair')
        """)

    def test_formation_repeat_controls_are_visible_in_editor_only(self):
        self.runlua("""buttons['Составы']:OnClick()
          assert(not buttons['Широкий'].hidden and not buttons['Повтор +'].hidden)
          buttons['Группы']:OnClick(); assert(buttons['Широкий'].hidden and buttons['Повтор +'].hidden)
        """)

    def test_world_overlay_controls_use_root_parent_and_native_postglow_pass(self):
        self.runlua("""Update({army=1,snapshot={id=1,state='running',plans={},items={},catalogue={},route={{action='patrol',position={100,0,100}}}},counters={{id=1,root={50,0,50},height=7,arrived=2,total=8}}})
          marker=false; numerator=false
          for _,c in ipairs(labels) do
            if c.text=='[P1]' then marker=c elseif c.text=='2' then numerator=c end
          end
          assert(marker and numerator)
          assert(marker.parent==frame and marker.renderPass==8 and marker.noHit)
          assert(numerator.parent==frame and numerator.renderPass==8 and numerator.noHit)
          local drivers=0
          for _,c in ipairs(controls) do
            if c.needsFrame and c~=overlay and c~=buttons['Squad Manager'] and not c.destroyed then
              drivers=drivers+1; assert(c.parent==frame and c.Width()==1 and c.Height()==1)
              assert(c.text==nil) -- Group driver, not empty/zero-width Text
            end
          end
          assert(drivers==2)
        """)

    def test_callable_engine_projection_is_not_rejected_by_function_type_filter(self):
        self.runlua("""view.Project=setmetatable({}, {__call=function(_,self,p) return {x=p[1],y=p[3]} end})
          Update({army=1,snapshot={id=1,state='running',plans={},items={},catalogue={},route={{action='patrol',position={100,0,100}}}}})
          marker=false
          for _,c in ipairs(labels) do if c.text=='[P1]' then marker=c end end
          assert(marker and not marker.hidden)
        """)
