"""Regression checks for the v176 candidate (owner's log game_28340317, v175).

What that game showed and what is checked here:

1. clicked trajectory points vanished: every add that was sent was answered
   (14 of 14), so the loss was in the UI -- the queue was thrown away with the
   point mode (right click, Esc, another icon) and a click behind a plain one
   was refused.  Now every click stays queued until it has gone out;
2. the panel said "Не удалось обновить каталог" from tick 7272 to the end:
   ``ipairs(self:WaveSquads())`` handed the game's ``ipairs`` two values and
   the loop had no iterator (ENGINE-RULES E-45).  The static guard is
   ``tools/check_fa_ipairs_arguments.py``; here the runtime also runs under an
   engine-faithful ``ipairs``;
3. 28 dispatches went by the group's own route while the army switch was off
   all game, and the factory had no route of its own at all: assigning a group
   now turns the switch on and says so, a group without an own route takes the
   trajectory on every dispatch, and the phase log names the switch;
4. the joined trajectory is told apart from the edited one (yellow, glowing,
   named in the list), and the point under the mouse button gets a ring.

These remain mock/Lupa checks, not a native FAF playtest.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import test_v172_panel as panel
import test_v175_audit as audit


ROOT = Path(__file__).resolve().parents[1]
MOD176 = ROOT / 'experiments/rally-176/PlatoonSquadGenerator'
MOD175 = ROOT / 'experiments/rally-175/PlatoonSquadGenerator'

# The game's ipairs (scfa-re, LuaObjectBaseLib luaB_ipairs): one function for
# the first call and for every step, and ANY second argument means "step".
FA_IPAIRS = '''
  local function faIpairs(t,i)
    if i==nil then
      if type(t)~='table' then
        error('bad argument #1 to `ipairs` (table expected, got '..type(t)..')')
      end
      return faIpairs,t,0
    end
    local n=(tonumber(i) or 0)+1
    local v=t[n]
    if v==nil then return nil end
    return n,v
  end
  ipairs=faIpairs
'''


def table(lua, mapping):
    made = lua.table()
    for key, value in mapping.items():
        made[key] = value
    return made


def ipairs_scanner():
    tools = str(ROOT / 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import check_fa_ipairs_arguments as scanner
    return scanner


class TrajectoryModelTests(unittest.TestCase):
    """Assigning a group turns the army switch on; switching off stays explicit."""

    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.model = self.lua.execute((MOD176 / 'lua/trajectory.lua').read_text(encoding='utf-8'))
        self.text = self.lua.execute((MOD176 / 'lua/localization.lua').read_text(encoding='utf-8'))
        self.state = self.model.New()
        self.id = self.act('trajectory_create', name='A').args.id

    def act(self, action, **data):
        return self.model.Action(self.state, action, table(self.lua, data))

    def test_the_first_assignment_turns_the_switch_on_and_says_so(self):
        self.assertFalse(self.model.Snapshot(self.state).on)
        before = self.model.Snapshot(self.state).revision
        answer = self.act('trajectory_assign', id=self.id, groupId=3)
        self.assertEqual(answer.key, 'trajectory_ok')
        self.assertTrue(answer.args.switchedOn)
        self.assertTrue(answer.args.on)
        self.assertTrue(self.model.Snapshot(self.state).on)
        self.assertGreater(self.model.Snapshot(self.state).revision, before,
                           'the army revision must move: the panel releases its wait on it')
        self.assertEqual(self.text.Message(answer, 'ru'),
                         'Группа назначена; траектории этой армии включены.')
        self.assertEqual(self.text.Message(answer, 'en'),
                         "Group assigned; this army's trajectories are now on.")

    def test_an_assignment_while_already_on_is_a_plain_save(self):
        self.act('trajectory_toggle', value=True)
        answer = self.act('trajectory_assign', id=self.id, groupId=3)
        self.assertEqual(answer.key, 'trajectory_ok')
        self.assertFalse(answer.args.switchedOn)
        self.assertEqual(self.text.Message(answer, 'ru'), 'Траектория сохранена.')

    def test_removing_a_group_does_not_touch_the_switch(self):
        self.act('trajectory_assign', id=self.id, groupId=3)
        answer = self.act('trajectory_assign', id=self.id, groupId=3, value=False)
        self.assertEqual(answer.key, 'trajectory_ok')
        self.assertFalse(answer.args.switchedOn)
        self.assertTrue(self.model.Snapshot(self.state).on, 'switching off stays a button press')

    def test_switching_off_after_the_automatic_on_still_works(self):
        self.act('trajectory_assign', id=self.id, groupId=3)
        self.assertEqual(self.act('trajectory_toggle', value=False).key, 'trajectory_ok')
        self.assertFalse(self.model.Snapshot(self.state).on)
        # and a second group does not flip it back on behind the player's back:
        # the switch-on happens only when a group is added, which this is...
        answer = self.act('trajectory_assign', id=self.id, groupId=4)
        self.assertTrue(answer.args.switchedOn, 'adding a group is the intent to use trajectories')

    def test_a_refused_assignment_does_not_switch(self):
        for group in range(1, self.model.MAX_GROUPS + 1):
            self.act('trajectory_assign', id=self.id, groupId=group)
        self.act('trajectory_toggle', value=False)
        refused = self.act('trajectory_assign', id=self.id, groupId=99)
        self.assertEqual(refused.key, 'trajectory_invalid')
        self.assertFalse(self.model.Snapshot(self.state).on)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD176):
            self.harness = panel._runtime_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    # --- E-45 ---------------------------------------------------------------

    E45_SCENE = audit.RuntimeTests.WAVE_SCENE + '''
      rt3.groups={fakeGroup(1,10,10)}
      function rt3:SquadFitsMerge(squad) return true end
    '''

    def test_the_catalogue_survives_the_games_ipairs(self):
        self.runlua(FA_IPAIRS)
        self.runlua(self.E45_SCENE + '''
          local list,pick,reason,qualified,spare=rt3:ExperimentalSuggest()
          assert(pick and pick.id==777,'the picker lost the experimental')
          assert(type(spare)=='table','the spare list is missing')
          assert(rt3:ExperimentalWait(pick)~=false)
          -- the whole army snapshot, which is what Publish asks for every tick
          assert(rt:Snapshot(1),'the snapshot failed under the engine ipairs')
          rt:Tick()
        ''')

    def test_the_v175_runtime_fails_under_the_same_ipairs_at_the_logged_line(self):
        with patch.object(panel, 'MOD172', MOD175):
            old = panel._runtime_harness()
        old.lua.execute(FA_IPAIRS)
        with self.assertRaises(Exception) as caught:
            old.lua.execute(self.E45_SCENE + 'rt3:ExperimentalSuggest()')
        self.assertIn(':3109:', str(caught.exception), 'game_28340317 named runtime.lua(3109)')

    def test_the_overlay_has_no_ipairs_over_a_multi_value_call(self):
        scanner = ipairs_scanner()
        self.assertEqual(scanner.scan_path(MOD176 / 'lua'), [])

    def test_the_ipairs_guard_still_sees_the_v175_calls(self):
        scanner = ipairs_scanner()
        findings = scanner.scan_path(MOD175 / 'lua/runtime.lua')
        self.assertIn(3109, [line for _, line, _ in findings])
        self.assertEqual(len(findings), 4, findings)
        self.assertEqual(len(scanner.scan_path(MOD175 / 'lua/ui.lua')), 1)

    # --- the trajectory of a group with no route of its own -------------------

    ASSIGNED = '''
      logs={}
      assert(rt:Action(1,'rally',{},{50,0,50}))
      local made=rt:Action(1,'trajectory_create',{},nil,{})
      TID=made.args.id
      assert(rt:Action(1,'trajectory_point_add',{},nil,{id=TID,x=100,z=100}).key=='trajectory_ok')
      assert(rt:Action(1,'trajectory_point_add',{},nil,{id=TID,x=200,z=100}).key=='trajectory_ok')
      assert(rt:Action(1,'trajectory_mode',{},nil,{id=TID,mode='alternate'}).key=='trajectory_ok')
      function routeLines()
        local out={}
        for _,line in ipairs(logs) do
          if string.find(line,'event=trajectory_route',1,true) then table.insert(out,line) end
        end
        return out
      end
    '''

    def test_assigning_through_the_runtime_turns_the_switch_on(self):
        self.runlua(self.ASSIGNED + '''
          assert(rt:TrajectorySnapshot().on==false)
          local answer=rt:Action(1,'trajectory_assign',{},nil,{id=TID,groupId=g.id})
          assert(answer.key=='trajectory_ok',answer.key)
          assert(answer.args.switchedOn==true)
          assert(rt:TrajectorySnapshot().on==true,'the runtime snapshot does not show the switch')
        ''')

    def test_without_an_own_route_the_trajectory_takes_every_dispatch(self):
        self.runlua(self.ASSIGNED + '''
          assert(rt:Action(1,'trajectory_assign',{},nil,{id=TID,groupId=g.id}).key=='trajectory_ok')
          assert(table.getn(g.route)==0,'the fixture group must have no route of its own')
          g.trajectoryTurn=false
          local steps=rt:Route(g)
          assert(type(steps)=='table' and table.getn(steps)>0,'the own turn left the squad without a path')
          assert(steps[1].position[1]==100 and steps[1].position[3]==100)
          assert(g.routeFromTrajectory==true)
          local lines=routeLines()
          assert(table.getn(lines)==1,'one trajectory_route line expected, got '..table.getn(lines))
          assert(string.find(lines[1],'reason=no_own_route',1,true),lines[1])
          g.trajectoryTurn=true
          steps=rt:Route(g)
          assert(table.getn(steps)>0)
          lines=routeLines()
          assert(string.find(lines[2],'reason=turn',1,true),lines[2])
        ''')

    def test_with_an_own_route_the_alternation_is_untouched(self):
        self.runlua(self.ASSIGNED + '''
          assert(rt:Action(1,'trajectory_assign',{},nil,{id=TID,groupId=g.id}).key=='trajectory_ok')
          g.route={{action='move',position={300,0,300}}}
          g.trajectoryTurn=false
          local steps=rt:Route(g)
          assert(steps[1].position[1]==300,'the own turn must still take the own route')
          assert(g.routeFromTrajectory==nil)
          assert(table.getn(routeLines())==0)
          g.trajectoryTurn=true
          steps=rt:Route(g)
          assert(steps[1].position[1]==100,'the trajectory turn must still take the trajectory')
        ''')

    def test_the_army_switch_off_still_means_no_trajectory(self):
        self.runlua(self.ASSIGNED + '''
          assert(rt:Action(1,'trajectory_assign',{},nil,{id=TID,groupId=g.id}).key=='trajectory_ok')
          assert(rt:Action(1,'trajectory_toggle',{},nil,{value=false}).key=='trajectory_ok')
          g.trajectoryTurn=false
          local steps=rt:Route(g)
          assert(type(steps)=='table' and table.getn(steps)==0,'a switched-off trajectory must not answer')
          assert(g.routeFromTrajectory==nil)
          assert(table.getn(routeLines())==0)
        ''')

    def test_the_phase_log_names_the_switch(self):
        source = (MOD176 / 'lua/runtime.lua').read_text(encoding='utf-8')
        body = source.split("assemblyLog(g,'trajectory_phase'", 1)[1][:400]
        self.assertIn("' switch='..((type(snapshot)=='table' and snapshot.on==true) and 'on' or 'off')", body)
        self.runlua(self.ASSIGNED + '''
          assert(rt:Action(1,'trajectory_assign',{},nil,{id=TID,groupId=g.id}).key=='trajectory_ok')
          assert(rt:Action(1,'trajectory_toggle',{},nil,{value=false}).key=='trajectory_ok')
          logs={}
          g.routeFromTrajectory=nil
          rt:RecordDispatch(g,{},{},0)
          local found=nil
          for _,line in ipairs(logs) do
            if string.find(line,'trajectory_phase',1,true) then found=line end
          end
          assert(found,'no trajectory_phase line')
          assert(string.find(found,'went=own switch=off',1,true),found)
        ''')


class PanelTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD176):
            self.harness = panel._ui_harness()
        self.lua = self.harness.lua
        self.runlua('''
          local function findState(fn)
            for i=1,30 do
              local name,value=debug.getupvalue(fn,i)
              if not name then return nil end
              if name=='S' and type(value)=='table' and value.snapshot then return value end
              if name=='fn' and type(value)=='function' then
                local found=findState(value)
                if found then return found end
              end
            end
            return nil
          end
          S=findState(Update)
          assert(S,'PSG UI state must be reachable in the mock')
          notices={}
          local setText=S.notice.SetText
          S.notice.SetText=function(self,text) table.insert(notices,text); return setText(self,text) end
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y} end
          function UnProject(view,p) return {p.x,0,p.y} end
          POINTS={{300,0,400}}; REV=2
          function show(extra)
            local s=v172Snapshot()
            s.trajectoryRevision=10+REV
            s.trajectories={
              {id=7,revision=4,points={{100,0,200}},groups={},mode='precise'},
              {id=8,revision=REV,points=POINTS,groups={},mode='precise'}}
            local data={army=1,groups={},snapshot=s}
            if extra then for k,v in pairs(extra) do data[k]=v end end
            Update(data)
          end
          function click(x,y,shift)
            view:HandleEvent({Type='ButtonPress',Modifiers={Left=true,Shift=shift},MouseX=x,MouseY=y})
            view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true,Shift=shift},MouseX=x,MouseY=y})
          end
          -- The sim's answer to the last add: the point is in, revisions moved.
          function answer()
            local last=sent[table.getn(sent)]
            REV=REV+1; table.insert(POINTS,{last.Args.x,0,last.Args.z})
            show({acks={{id=last.Args.ackId,message={key='trajectory_ok'}}}})
          end
          function drain()
            local guard=0
            while S.trajectoryPending and guard<50 do answer(); guard=guard+1 end
          end
          function sentPoints()
            local out={}
            for i,c in ipairs(sent) do out[i]=c.Args.x..':'..tostring(c.Args.expectedRevision)..':'..tostring(c.Args.waypoint) end
            return table.concat(out,' ')
          end
          show()
          psgControl('trajectory'):OnClick()
          psgControl('trajectory_row_2'):OnClick()
        ''')

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    def test_fast_shift_clicks_survive_the_right_click_that_ends_the_mode(self):
        self.runlua('''
          psgControl('trajectory_patrol'):OnClick()
          for i=1,5 do click(100+i,200+i,true) end
          assert(table.getn(sent)==1,'one add in flight, the rest queued')
          assert(table.getn(S.trajectoryPointQueue)==4)
          view:HandleEvent({Type='ButtonPress',Modifiers={Right=true},MouseX=50,MouseY=50})
          assert(S.armed==false and not S.trajectoryPointMode,'the right click must end the cursor')
          assert(table.getn(S.trajectoryPointQueue)==4,'the right click threw the clicked points away')
          drain()
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 5)
        self.assertEqual(self.ev('sentPoints()'),
                         '101:2:patrol 102:3:patrol 103:4:patrol 104:5:patrol 105:6:patrol')
        self.assertEqual(self.ev('table.getn(S.trajectoryPointQueue)'), 0)
        self.assertEqual(self.ev('notices[table.getn(notices)]'),
                         'Точек в очереди: 4. Ставятся по одной, по мере ответов.',
                         'the cancel notice must say that the points are still coming')

    def test_the_same_series_lost_three_of_five_points_in_v175(self):
        with patch.object(panel, 'MOD172', MOD175):
            old = panel._ui_harness()
        old.lua.execute('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y} end
          function UnProject(view,p) return {p.x,0,p.y} end
          local s=v172Snapshot()
          s.trajectories={{id=7,revision=4,points={{100,0,200}},groups={},mode='precise'},
                          {id=8,revision=2,points={{300,0,400}},groups={},mode='precise'}}
          Update({army=1,groups={},snapshot=s})
          psgControl('trajectory'):OnClick(); psgControl('trajectory_row_2'):OnClick()
          psgControl('trajectory_patrol'):OnClick()
          for i=1,5 do
            view:HandleEvent({Type='ButtonPress',Modifiers={Left=true,Shift=true},MouseX=100+i,MouseY=200+i})
            view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true,Shift=true},MouseX=100+i,MouseY=200+i})
          end
          view:HandleEvent({Type='ButtonPress',Modifiers={Right=true},MouseX=50,MouseY=50})
          local rev,pts=2,{{300,0,400}}
          for round=1,10 do
            local last=sent[table.getn(sent)]
            rev=rev+1; table.insert(pts,{last.Args.x,0,last.Args.z})
            local ns=v172Snapshot(); ns.trajectoryRevision=10+rev
            ns.trajectories={{id=7,revision=4,points={{100,0,200}},groups={},mode='precise'},
                             {id=8,revision=rev,points=pts,groups={},mode='precise'}}
            Update({army=1,snapshot=ns,acks={{id=last.Args.ackId,message={key='trajectory_ok'}}}})
          end
        ''')
        self.assertEqual(old.lua.eval('table.getn(sent)'), 1, 'v175: the queue died with the mode')

    def test_a_plain_click_behind_a_pending_add_is_queued_not_refused(self):
        self.runlua('''
          psgControl('trajectory_move'):OnClick()
          click(101,201,true)
          click(102,202,false)   -- v175 queued this one as the finisher ...
          click(103,203,false)   -- ... and refused this one with command_waiting
          click(104,204,false)
          assert(table.getn(sent)==1)
          assert(table.getn(S.trajectoryPointQueue)==3,'a click was refused')
          assert(S.armed=='trajectory_point_add','the cursor stays until the last plain click has gone out')
          drain()
        ''')
        self.assertEqual(self.ev('sentPoints()'), '101:2:move 102:3:move 103:4:move 104:5:move')
        self.assertEqual(self.ev('S.armed'), False)
        self.assertEqual(self.ev('S.trajectoryPointMode'), False)

    def test_the_mode_ends_with_the_last_plain_click_not_the_first(self):
        self.runlua('''
          psgControl('trajectory_move'):OnClick()
          click(101,201,false)
          assert(table.getn(sent)==1 and S.armed==false,'a plain click with nothing in flight is sent at once and ends the mode')
          psgControl('trajectory_move'):OnClick()
          click(102,202,true)
          click(103,203,false)
          assert(S.armed=='trajectory_point_add')
          answer()
          assert(table.getn(sent)==2,'one add per response')
          assert(S.armed=='trajectory_point_add','the cursor stays while the finisher waits')
          answer()
          assert(table.getn(sent)==3,'the finisher must go out on the next response')
          assert(S.armed==false,'the finisher ends the mode once it has gone out')
          drain()
        ''')
        self.assertEqual(self.ev('sentPoints()'), '101:2:move 102:3:move 103:4:move')

    def test_re_arming_another_icon_keeps_the_queued_points_and_their_kind(self):
        self.runlua('''
          psgControl('trajectory_patrol'):OnClick()
          click(101,201,true)
          click(102,202,true)
          psgControl('trajectory_attack'):OnClick()
          assert(S.armedExtra.waypoint=='attack')
          assert(table.getn(S.trajectoryPointQueue)==1,'re-arming dropped the queue')
          click(103,203,false)
          drain()
        ''')
        self.assertEqual(self.ev('sentPoints()'), '101:2:patrol 102:3:patrol 103:4:attack')
        self.assertFalse(self.ev('S.armed'))

    def test_arming_is_never_refused_while_an_add_is_in_flight(self):
        self.runlua('''
          psgControl('trajectory_patrol'):OnClick()
          click(101,201,false)
          psgControl('trajectory_patrol'):OnClick()   -- v175: command_waiting, nothing armed
          click(102,202,false)
          assert(S.armed=='trajectory_point_add' or table.getn(S.trajectoryPointQueue)==1)
          drain()
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 2)
        self.assertNotIn('Команда отправлена, ждём ответа игры.', self.ev('table.concat(notices,"|")'))

    def test_escape_and_a_tab_change_keep_the_queue(self):
        self.runlua('''
          psgControl('trajectory_patrol'):OnClick()
          for i=1,3 do click(100+i,200+i,true) end
          view:HandleEvent({Type='KeyDown',KeyCode=27})
          assert(table.getn(S.trajectoryPointQueue)==2,'Esc threw the queue away')
          psgControl('groups'):OnClick()
          assert(table.getn(S.trajectoryPointQueue)==2,'the tab change threw the queue away')
          drain()
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 3)

    def test_the_queue_is_logged_while_anything_waits(self):
        self.runlua('''
          logs={}
          local oldLog=LOG
          LOG=function(line) table.insert(logs,line) end
          psgControl('trajectory_patrol'):OnClick()
          for i=1,3 do click(100+i,200+i,true) end
          LOG=oldLog
          queued=0
          for _,line in ipairs(logs) do
            if string.find(line,'trajectory_point_queued waiting=',1,true) then queued=queued+1 end
          end
        ''')
        self.assertEqual(self.ev('queued'), 2)

    # --- the joined trajectory and the held point -----------------------------

    def test_the_linked_trajectory_reaches_the_scene_and_the_list(self):
        self.runlua('''
          local s=v172Snapshot()
          s.trajectories={
            {id=7,revision=4,points={{100,0,200},{150,0,200}},groups={},mode='alternate',link=8},
            {id=8,revision=2,points={{300,0,400},{340,0,420}},groups={},mode='alternate',link=7}}
          Update({army=1,groups={},snapshot=s})
          psgControl('trajectory_row_1'):OnClick()
        ''')
        self.assertEqual(self.ev('S.trajectoryMap.link'), 8)
        self.assertEqual(self.ev('S.trajectoryRows[2].title.text'), 'Траектория #8  <-> соединена с #7')
        self.assertEqual(self.ev('S.trajectoryRows[2].title.color'), 'ffffe066')
        self.assertEqual(self.ev('S.trajectoryRows[2].button.color'), 'ff3a3418')
        self.assertEqual(self.ev('S.trajectoryRows[1].title.text'), 'Траектория #7')
        self.assertEqual(self.ev('S.trajectoryRows[1].title.color'), 'ffd6e4ea')
        # The scene the map layer gets on the next sync carries the partner.
        self.runlua('''
          given=nil
          S.routeMode='route_own'   -- the mock selects no factory
          local update=S.markers.Update
          S.markers.Update=function(self,scene,army) given=scene; return update(self,scene,army) end
          local s=v172Snapshot()
          s.trajectories={
            {id=7,revision=4,points={{100,0,200},{150,0,200}},groups={},mode='alternate',link=8},
            {id=8,revision=2,points={{300,0,400},{340,0,420}},groups={},mode='alternate',link=7}}
          Update({army=1,groups={},snapshot=s})
          S.markers.Update=update
        ''')
        self.assertIsNotNone(self.ev('given'), 'the map layer was not updated')
        yellow = [t for t in self.ev('given.tracks').values() if t.rgb == 'ffe066']
        self.assertEqual(len(yellow), 1, 'the partner must be the yellow track')
        self.assertTrue(yellow[0].glow)
        self.assertEqual([p.rgb for p in self.ev('given.points').values()],
                         ['c69bff', 'c69bff', 'ffe066', 'ffe066'])

    def test_the_panel_renders_under_the_games_ipairs(self):
        # v175 ui.lua 2679 iterated `ipairs(TrajectoryList())`, a two-value call.
        self.runlua(FA_IPAIRS)
        self.runlua('''
          show()
          psgControl('trajectory_row_1'):OnClick()
          psgControl('trajectory_row_2'):OnClick()
          S.Render()
        ''')


class MapSceneTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
          function import(path) return {} end
          function LOG() end
          function WARN() end
          function GetFocusArmy() return 1 end
          function GetPreference() return nil end
          function SetPreference() end
        ''')
        self.lua.execute((MOD176 / 'lua/map_markers.lua').read_text(encoding='utf-8'))
        self.markers = self.lua.globals().GetMapMarkers()

    def scene(self, **extra):
        self.lua.globals()['extra'] = table(self.lua, extra)
        return self.lua.execute('''
          local input={mode='always',army=1,main=1,groups={},snapshot={},
            trajectory={id=7,points={{42,0,99},{200,0,300}}}}
          for k,v in pairs(extra) do input[k]=v end
          return GetMapMarkers().Scene(input)
        ''')

    def test_the_joined_trajectory_is_yellow_and_glows(self):
        linked = self.lua.eval("{id=9,points={{400,0,400},{500,0,500}}}")
        scene = self.scene(linked=linked)
        tracks = [(t.rgb, bool(t.glow)) for t in scene.tracks.values()]
        self.assertEqual(sorted(tracks), [('c69bff', False), ('ffe066', True)])
        points = [(p.text, p.rgb) for p in scene.points.values()]
        self.assertEqual(points, [('1', 'c69bff'), ('2', 'c69bff'), ('1', 'ffe066'), ('2', 'ffe066')])

    def test_the_joined_one_is_drawn_once_in_the_all_own_modes(self):
        linked = self.lua.eval("{id=9,points={{400,0,400},{500,0,500}}}")
        both = self.lua.eval("{{id=7,points={{42,0,99},{200,0,300}}},{id=9,points={{400,0,400},{500,0,500}}}}")
        scene = self.scene(linked=linked, trajectories=both, mode='route_all')
        self.assertEqual(len(scene.tracks), 2)
        self.assertEqual(len(scene.points), 4)

    def test_only_the_held_point_gets_a_ring(self):
        scene = self.scene()
        self.assertEqual(len(scene.rings), 0, 'a resting trajectory has no rings')
        scene = self.scene(dragIndex=2)
        rings = list(scene.rings.values())
        self.assertEqual(len(rings), 1)
        self.assertTrue(rings[0].handle)
        self.assertEqual(rings[0].position[1], 200)
        self.assertEqual(rings[0].rgb, 'c69bff')


class StaticGuardTests(unittest.TestCase):
    def test_the_v176_overlay_has_no_deferred_closure_over_a_loop_variable(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import check_lua50_for_closures as scanner
        scanner.IMMEDIATE_CALLEES.add('read')
        self.assertEqual(scanner.scan_path(MOD176 / 'lua'), [])

    def test_the_ipairs_guard_self_test_passes(self):
        scanner = ipairs_scanner()
        self.assertEqual(scanner.self_test(), [])


if __name__ == '__main__':
    unittest.main()
