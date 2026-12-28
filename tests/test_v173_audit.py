"""Regression checks for the v173 candidate.

The v172 versions of these cases are kept as expected failures in
``test_v172_audit.py``.  Here the same scenarios must pass against the v173
overlay.  They remain mock/Lupa checks, not a native FAF playtest.
"""

import unittest
from pathlib import Path
from unittest.mock import patch

import test_v172_panel as panel


ROOT = Path(__file__).resolve().parents[1]
MOD173 = ROOT / 'experiments/rally-173/PlatoonSquadGenerator'


PICKER_STUB = r'''
commandModeStub={starts={},ended=0,feedback={}}
escapeStub={handlers={},available=true}
escapeStub.HandleEsc=function()
  local handler=escapeStub.handlers[table.getn(escapeStub.handlers)]
  if handler then handler() end
end
local realImport=import
function import(path)
  if path=='/lua/ui/game/commandmode.lua' then
    return {
      StartCommandMode=function(mode,data)
        table.insert(commandModeStub.starts,{mode=mode,data=data})
      end,
      EndCommandMode=function(isCancel)
        commandModeStub.ended=commandModeStub.ended+1
        commandModeStub.cancel=isCancel
      end,
      AddCommandFeedbackByType=function(command)
        table.insert(commandModeStub.feedback,{commandType=command.CommandType,
          position=command.Target.Position})
      end,
    }
  end
  if path=='/lua/ui/dialogs/eschandler.lua' then
    if not escapeStub.available then return nil end
    return {
      PushEscapeHandler=function(handler) table.insert(escapeStub.handlers,handler) end,
      PopEscapeHandler=function(handler)
        for i=table.getn(escapeStub.handlers),1,-1 do
          if escapeStub.handlers[i]==handler then table.remove(escapeStub.handlers,i); return end
        end
      end,
    }
  end
  return realImport(path)
end
'''


class V173AuditPanelTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD173):
            self.harness = panel._ui_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    def click(self, key):
        self.runlua(f"assert(psgControl('{key}')); psgControl('{key}'):OnClick()")

    def test_closed_panel_stays_closed_after_a_snapshot(self):
        self.click('trajectory')
        self.click('auto_panel')
        self.runlua("Update({army=1,groups={},snapshot=v172Snapshot()})")
        self.assertTrue(self.ev("psgControl('trajectory_row_1').hidden"),
                        'the empty trajectory row was re-shown while the panel was closed')
        self.assertTrue(self.ev('''
          (function()
            for _,c in ipairs(controls) do
              if c.hidden==false and c.rows then
                for _,row in ipairs(c.rows) do
                  if string.find(row,'Траекторий нет.',1,true) then return false end
                end
              end
            end
            return true
          end)()
        '''), 'an empty trajectory list was re-shown while the panel was closed')

    def test_group_subtab_can_assign_the_open_factory_group(self):
        self.click('trajectory')
        self.runlua("Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})")
        self.click('trajectory_sub_groups')
        self.click('trajectory_assign')
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_assign')
        self.assertEqual(self.ev('sent[1].Args.id'), 7)
        self.assertEqual(self.ev('sent[1].Args.groupId'), 1)
        self.assertTrue(self.ev('sent[1].Args.value'))
        self.assertEqual(self.ev('sent[1].Args.expectedRevision'), 4)

    def test_drag_preview_follows_mouse_without_sending_a_command(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y,nativeVector2=true} end
          function UnProject(view,p) return {p.x,0,p.y} end
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          sceneXs={}
          local originalScene=markers.Scene
          markers.Scene=function(input)
            if input.trajectory and input.trajectory.points[1] then
              table.insert(sceneXs,input.trajectory.points[1][1])
            end
            return originalScene(input)
          end
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=100,MouseY=200})
          view:HandleEvent({Type='MouseMotion',Modifiers={Left=true},MouseX=110,MouseY=220})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0,
                         'starting or moving a drag must not commit a point move')
        self.assertEqual(self.ev('sceneXs[table.getn(sceneXs)]'), 110,
                         'the map scene did not receive the live drag position')

    def test_alt_click_on_an_existing_point_is_not_a_drag(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y} end
          function UnProject(view,p) return {p.x,0,p.y} end
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          stockEvents=0
          view:HandleEvent({Type='ButtonPress',
            Modifiers={Left=true,Alt=true},MouseX=100,MouseY=200})
          view:HandleEvent({Type='MouseMotion',
            Modifiers={Left=true,Alt=true},MouseX=110,MouseY=220})
          view:HandleEvent({Type='ButtonRelease',
            Modifiers={Left=true,Alt=true},MouseX=110,MouseY=220})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0,
                         'Alt over an existing point must not move that point')
        self.assertEqual(self.ev('stockEvents'), 3,
                         'press, motion and release must all reach the native handler')

    def test_waypoint_cursors_match_move_attack_and_patrol(self):
        self.runlua(PICKER_STUB)
        self.runlua("Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})")
        self.click('trajectory')
        for key, expected in (('trajectory_move', 'RULEUCC_Move'),
                              ('trajectory_attack', 'RULEUCC_Attack'),
                              ('trajectory_patrol', 'RULEUCC_Patrol')):
            with self.subTest(key=key):
                self.click(key)
                self.assertEqual(self.ev('commandModeStub.starts[table.getn(commandModeStub.starts)].data.name'), expected)
                self.assertEqual(self.ev('commandModeStub.starts[table.getn(commandModeStub.starts)].data.cursor'), expected)
                self.assertEqual(self.ev('table.getn(escapeStub.handlers)'), 1,
                                 're-arming must replace, not stack, the Escape handler')

    def test_point_click_requests_native_feedback_without_issuing_a_stock_order(self):
        self.runlua(PICKER_STUB)
        self.runlua("Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})")
        self.click('trajectory')
        self.click('trajectory_move')
        self.runlua("view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('commandModeStub.feedback[1].commandType'), 'Move')
        self.assertEqual(self.ev('table.getn(sent)'), 1)
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_point_add')
        self.assertEqual(self.ev('stockEvents'), 0,
                         'the custom point click must not issue a stock order')
        self.assertNotEqual(self.ev('commandModeStub.feedback[1].commandType'), 'Guard')

    def test_escape_cancels_picker_and_removes_its_native_handler(self):
        self.runlua(PICKER_STUB)
        self.runlua("Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})")
        self.click('trajectory')
        self.click('trajectory_patrol')
        self.assertEqual(self.ev('table.getn(escapeStub.handlers)'), 1)
        self.runlua('escapeStub.HandleEsc()')
        self.assertEqual(self.ev('commandModeStub.ended'), 1)
        self.assertEqual(self.ev('table.getn(escapeStub.handlers)'), 0)
        before = self.ev('table.getn(sent)')
        self.runlua("view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('table.getn(sent)'), before,
                         'Escape must disarm the point, not leave an invisible click armed')

    def test_worldview_escape_fallback_also_cancels_without_native_stack(self):
        self.runlua(PICKER_STUB)
        self.runlua('escapeStub.available=false')
        self.runlua("Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})")
        self.click('trajectory')
        self.click('trajectory_attack')
        self.runlua("view:HandleEvent({Type='KeyDown',KeyCode=27})")
        self.assertEqual(self.ev('commandModeStub.ended'), 1)
        before = self.ev('table.getn(sent)')
        self.runlua("view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('table.getn(sent)'), before)

    def test_tab_switch_and_right_click_remove_the_picker_handler(self):
        self.runlua(PICKER_STUB)
        self.runlua("Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})")
        self.click('trajectory')
        self.click('trajectory_move')
        self.assertEqual(self.ev('table.getn(escapeStub.handlers)'), 1)
        self.click('groups')
        self.assertEqual(self.ev('table.getn(escapeStub.handlers)'), 0,
                         'leaving Trajectory left a native Escape handler behind')
        self.assertEqual(self.ev('commandModeStub.ended'), 1)
        self.click('trajectory')
        self.click('trajectory_patrol')
        self.runlua("view:HandleEvent({Type='ButtonPress',Modifiers={Right=true}})")
        self.assertEqual(self.ev('table.getn(escapeStub.handlers)'), 0)
        self.assertEqual(self.ev('commandModeStub.ended'), 2)
        before = self.ev('table.getn(sent)')
        self.runlua("view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})")
        self.assertEqual(self.ev('table.getn(sent)'), before)

    def test_panel_destruction_ends_the_picker_and_pops_its_handler(self):
        self.runlua(PICKER_STUB)
        self.runlua("Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})")
        self.click('trajectory')
        self.click('trajectory_attack')
        self.assertEqual(self.ev('table.getn(escapeStub.handlers)'), 1)
        self.runlua('overlay:OnDestroy()')
        self.assertEqual(self.ev('table.getn(escapeStub.handlers)'), 0)
        self.assertEqual(self.ev('commandModeStub.ended'), 1)


class V173AuditRuntimeTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD173):
            self.harness = panel._runtime_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def test_model_accepts_the_group_assignment_payload(self):
        self.runlua('''
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          assert(made.key=='trajectory_ok',made.key)
          local tid=made.args.id
          local assigned=rt:Action(1,'trajectory_assign',{},nil,
            {id=tid,groupId=g.id,value=true,expectedRevision=0})
          assert(assigned.key=='trajectory_ok',assigned.key)
          local snap=rt:Snapshot(99)
          assert(snap.trajectories[1].groups[1]==g.id,
            'the model did not retain the assigned group')
        ''')

    def test_point_height_comes_from_the_sim_terrain_read(self):
        self.runlua('''
          GetTerrainHeight=function(x,z) return 37 end
          logs={}
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          assert(made.key=='trajectory_ok',made.key)
          local tid=made.args.id
          local added=rt:Action(1,'trajectory_point_add',{},nil,{id=tid,x=100,z=200})
          assert(added.key=='trajectory_ok',added.key)
          local snap=rt:Snapshot(99)
          assert(snap.trajectories[1].points[1][2]==37,
            'point add stored Y='..tostring(snap.trajectories[1].points[1][2]))
          local moved=rt:Action(1,'trajectory_point_move',{},nil,
            {id=tid,index=1,x=110,z=210})
          assert(moved.key=='trajectory_ok',moved.key)
          snap=rt:Snapshot(99)
          assert(snap.trajectories[1].points[1][2]==37,
            'point move stored Y='..tostring(snap.trajectories[1].points[1][2]))
        ''')

    def test_readable_empty_unit_rectangle_does_not_log_a_pin_failure(self):
        self.runlua('''
          GetUnitsInRect=function(x1,z1,x2,z2) return {} end
          logs={}
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          assert(made.key=='trajectory_ok',made.key)
          local added=rt:Action(1,'trajectory_point_add',{},nil,
            {id=made.args.id,x=100,z=200})
          assert(added.key=='trajectory_ok',added.key)
          for _,line in ipairs(logs) do
            assert(not string.find(line,'trajectory_pin_unavailable',1,true),
              'a readable empty rectangle was logged as a pin failure: '..tostring(line))
          end
        ''')

    def test_nil_unit_rectangle_is_unavailable_not_a_readable_empty_result(self):
        self.runlua('''
          GetUnitsInRect=function(x1,z1,x2,z2) return nil end
          logs={}
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          assert(made.key=='trajectory_ok',made.key)
          local added=rt:Action(1,'trajectory_point_add',{},nil,
            {id=made.args.id,x=100,z=200,waypoint='attack',pin=true,targetKind='attack'})
          assert(added.key=='trajectory_ok',added.key)
          assert(added.args.pin=='unavailable' and added.args.pinReason=='unreadable',
            'nil must not be presented as a readable empty rectangle')
          local found=false
          for _,line in ipairs(logs) do
            if string.find(line,'trajectory_pin_unavailable',1,true)
              and string.find(line,'reason=unreadable',1,true) then found=true end
          end
          assert(found,'the unavailable pin observation was not logged')
        ''')

    def test_point_response_distinguishes_empty_pin_from_unreadable_scan(self):
        self.runlua('''
          GetUnitsInRect=function(x1,z1,x2,z2) return {} end
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          local empty=rt:Action(1,'trajectory_point_add',{},nil,
            {id=made.args.id,x=100,z=200})
          assert(empty.key=='trajectory_ok',empty.key)
          assert(empty.args.pin=='none',tostring(empty.args.pin))
          assert(empty.args.pinReason=='none',tostring(empty.args.pinReason))
          GetUnitsInRect=function(x1,z1,x2,z2) error('scan failed') end
          local unreadable=rt:Action(1,'trajectory_point_add',{},nil,
            {id=made.args.id,x=110,z=210})
          assert(unreadable.key=='trajectory_ok',unreadable.key)
          assert(unreadable.args.pin=='unavailable',tostring(unreadable.args.pin))
          assert(unreadable.args.pinReason=='unreadable',tostring(unreadable.args.pinReason))
        ''')

    def test_move_attack_and_patrol_waypoints_reach_the_route_steps(self):
        self.runlua('''
          GetUnitsInRect=function(x1,z1,x2,z2) return {} end
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          local id=made.args.id
          local move=rt:Action(1,'trajectory_point_add',{},nil,
            {id=id,x=10,z=10,waypoint='move',pin=false})
          local patrol=rt:Action(1,'trajectory_point_add',{},nil,
            {id=id,x=20,z=20,waypoint='patrol',pin=false})
          local attack=rt:Action(1,'trajectory_point_add',{},nil,
            {id=id,x=30,z=30,waypoint='attack',pin=true,targetKind='attack'})
          assert(move.key=='trajectory_ok' and patrol.key=='trajectory_ok'
            and attack.key=='trajectory_ok')
          local snapshot=rt:TrajectorySnapshot()
          local trajectory=snapshot.list[1]
          assert(trajectory.points[1][5]=='move')
          assert(trajectory.points[2][5]=='patrol')
          assert(trajectory.points[3][5]=='attack')
          local steps=PSGTrajectory152.Steps(trajectory,0,0)
          assert(steps[1].action=='move' and steps[2].action=='patrol'
            and steps[3].action=='attack','waypoint type was lost in Steps')
          local invalid=rt:Action(1,'trajectory_point_add',{},nil,
            {id=id,x=40,z=40,waypoint='repair'})
          assert(invalid.key=='trajectory_invalid' and invalid.args.reason=='waypoint')
        ''')

    def test_attack_waypoint_does_not_pin_an_own_unit(self):
        self.runlua('''
          local own=make(999,false,1)
          own.pos={30,0,30}
          GetUnitsInRect=function(x1,z1,x2,z2) return {own} end
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          local added=rt:Action(1,'trajectory_point_add',{},nil,
            {id=made.args.id,x=30,z=30,waypoint='attack',pin=true,targetKind='attack'})
          assert(added.key=='trajectory_ok',added.key)
          assert(added.args.pin=='none' and added.args.pinReason=='none')
          local point=rt:TrajectorySnapshot().list[1].points[1]
          assert(point[4]==nil and point[5]=='attack',
            'an own unit was incorrectly turned into an Assist/repair target')
        ''')

    def test_route_view_includes_own_rows_without_granting_publication(self):
        self.lua.execute((MOD173 / 'lua/service.lua').read_text(encoding='utf-8'))
        self.runlua('''
          Request(Runtime,1,'configure',{root})
          Request(Runtime,1,'rally',{}, {50,0,50})
          Request(Runtime,1,'move',{}, {100,0,100})
          assert(Sync.SquadAssemblyPlaytest.armies[1].groups[1].route==nil)
          local callsBefore=table.getn(calls)
          Request(Runtime,1,'route_view',{},nil,{value=true})
          local army=Sync.SquadAssemblyPlaytest.armies[1]
          assert(army.mapVisibility==false,'route_view changed publication consent')
          assert(army.groups[1].route and army.groups[1].route[1].action=='move',
            'own route rows were not included for the local route view')
          assert(table.getn(calls)==callsBefore,'route_view issued a unit or factory order')
          Request(Runtime,1,'route_view',{},nil,{value=false})
          assert(Sync.SquadAssemblyPlaytest.armies[1].groups[1].route==nil)
        ''')


class V173AuditInteractionTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD173):
            self.harness = panel._ui_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def test_shift_point_clicks_are_sent_one_at_a_time_with_fresh_revisions(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y} end
          function UnProject(view,p) return {p.x,0,p.y} end
          local s=v172Snapshot()
          s.trajectories={
            {id=7,revision=4,points={{100,0,200}},groups={},mode='precise'},
            {id=8,revision=2,points={{300,0,400}},groups={},mode='precise'}}
          Update({army=1,groups={},snapshot=s})
          psgControl('trajectory'):OnClick()
          psgControl('trajectory_row_2'):OnClick()
          psgControl('trajectory_point'):OnClick()
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true,Shift=true},MouseX=100,MouseY=200})
          view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true,Shift=true},MouseX=100,MouseY=200})
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true,Shift=true},MouseX=110,MouseY=220})
          view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true,Shift=true},MouseX=110,MouseY=220})
          assert(table.getn(sent)==1,'a second click must wait for the first response')
          assert(sent[1].Args.id==8 and sent[1].Args.x==100)
          assert(sent[1].Args.expectedRevision==2)
          local nextSnapshot=v172Snapshot()
          nextSnapshot.trajectoryRevision=6
          nextSnapshot.trajectories={
            {id=7,revision=4,points={{100,0,200}},groups={},mode='precise'},
            {id=8,revision=3,points={{300,0,400},{100,0,200}},groups={},mode='precise'}}
          Update({army=1,snapshot=nextSnapshot,
            acks={{id=sent[1].Args.ackId,message={key='trajectory_ok'}}}})
          assert(table.getn(sent)==2,'the queued Shift click was not released')
          assert(sent[2].Args.id==8 and sent[2].Args.x==110)
          assert(sent[2].Args.expectedRevision==3,'the queued click used a stale point revision')
          assert(sent[2].Args.expectedTrajectoryRevision==6,
            'the queued click used a stale army revision')
        ''')

    def test_second_trajectory_row_is_selectable_and_addresses_that_row(self):
        self.runlua('''
          local s=v172Snapshot()
          s.trajectories={
            {id=7,revision=4,points={{100,0,200}},groups={},mode='precise'},
            {id=8,revision=2,points={{300,0,400}},groups={},mode='precise'}}
          Update({army=1,groups={},snapshot=s})
          psgControl('trajectory'):OnClick()
          assert(psgControl('trajectory_row_1').color=='ff234958')
          psgControl('trajectory_row_2'):OnClick()
          assert(psgControl('trajectory_row_1').color=='ff182632')
          assert(psgControl('trajectory_row_2').color=='ff234958')
          psgControl('trajectory_sub_groups'):OnClick()
          psgControl('trajectory_assign'):OnClick()
          assert(table.getn(sent)==1)
          assert(sent[1].Args.action=='trajectory_assign')
          assert(sent[1].Args.id==8,'the command targeted the first row instead of the selected second row')
        ''')

    def test_unified_route_control_has_four_states_and_hides_legacy_switches(self):
        self.runlua('''
          psgControl('overview'):OnClick()
          assert(not psgControl('route_visibility').hidden)
          assert(psgControl('map_mode').hidden and psgControl('share_routes').hidden
            and psgControl('ally_routes').hidden)
          assert(psgControl('route_visibility').label.text=='Отображение пути: при выделении')
          psgControl('route_visibility'):OnClick()
          assert(psgControl('route_visibility').label.text=='Отображение пути: все')
          assert(sent[1].Args.action=='route_view' and sent[1].Args.value==true)
          psgControl('route_visibility'):OnClick()
          assert(psgControl('route_visibility').label.text=='Отображение пути: свои')
          assert(table.getn(sent)==1,'own mode must not regrant publication')
          psgControl('route_visibility'):OnClick()
          assert(psgControl('route_visibility').label.text=='Отображение пути: скрыть')
          assert(sent[2].Args.action=='route_view' and sent[2].Args.value==false)
          psgControl('route_visibility'):OnClick()
          assert(psgControl('route_visibility').label.text=='Отображение пути: при выделении')
          assert(table.getn(sent)==2)
        ''')

    def test_waypoint_buttons_have_command_icons_and_three_payload_types(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y} end
          function UnProject(view,p) return {p.x,0,p.y} end
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          assert(psgControl('trajectory_move') and psgControl('trajectory_attack')
            and psgControl('trajectory_patrol'))
          assert(string.find(psgControl('trajectory_move').icon.texture,'move_btn_up',1,true))
          assert(string.find(psgControl('trajectory_attack').icon.texture,'attack_btn_up',1,true))
          assert(string.find(psgControl('trajectory_patrol').icon.texture,'patrol_btn_up',1,true))
          psgControl('trajectory_move'):OnClick()
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          assert(sent[1].Args.waypoint=='move' and sent[1].Args.pin==false)
          local s=v172Snapshot(); s.trajectoryRevision=6
          s.trajectories={{id=7,revision=5,points={{42,0,99}},groups={},mode='precise'}}
          Update({army=1,snapshot=s,acks={{id=sent[1].Args.ackId,message={key='trajectory_ok'}}}})
          psgControl('trajectory_patrol'):OnClick()
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=30,MouseY=40})
          assert(sent[2].Args.waypoint=='patrol' and sent[2].Args.pin==false)
          s=v172Snapshot(); s.trajectoryRevision=7
          s.trajectories={{id=7,revision=6,points={{42,0,99},{30,0,40}},groups={},mode='precise'}}
          Update({army=1,snapshot=s,acks={{id=sent[2].Args.ackId,message={key='trajectory_ok'}}}})
          psgControl('trajectory_attack'):OnClick()
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=50,MouseY=60})
          assert(sent[3].Args.waypoint=='attack' and sent[3].Args.pin==true
            and sent[3].Args.targetKind=='attack')
        ''')

    def test_route_scene_covers_own_all_and_never_without_hiding_active_zone(self):
        self.runlua('''
          local route={{action='patrol',position={60,0,60}}}
          local input={army=1,mode='route_own',main=1,
            snapshot={id=1,state='running',route={}},groups={
              {id=1,rally={10,0,10},route={{action='move',position={20,0,20}}}},
              {id=2,rally={30,0,30},route=route}},
            trajectories={{id=8,points={{70,0,70},{80,0,80}}}},
            allies={{position={90,0,90},color='ff0000ff'}},
            allyRoutes={{rally={90,0,90},route=route,color='ff0000ff'}}}
          local own=markers.Scene(input)
          assert(own and own.allyTracks==0)
          local ownPatrol=false; local ownTrajectory=false
          for _,p in ipairs(own.points) do
            if p.kind=='patrol' and p.position[1]==60 then ownPatrol=true end
            if p.kind=='trajectory' and p.position[1]==70 then ownTrajectory=true end
          end
          assert(ownPatrol and ownTrajectory,'own mode did not include group route or trajectory')
          input.mode='route_all'
          local all=markers.Scene(input)
          assert(all and all.allyTracks==1,'all mode did not include a consented ally route')
          input.mode='route_never'; input.zone=nil
          assert(markers.Scene(input)==nil)
          input.zone={shape='circle',x=50,z=50,radius=20,placed=true}
          local zoneOnly=markers.Scene(input)
          assert(zoneOnly and zoneOnly.zone and table.getn(zoneOnly.points)==1,
            'route never must hide routes without hiding the active zone')
        ''')


if __name__ == '__main__':
    unittest.main()
