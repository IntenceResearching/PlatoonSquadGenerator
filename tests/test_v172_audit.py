"""Focused regressions for the v172 owner-feedback audit.

These are mock/Lupa checks, not a native FAF playtest.  They exercise the real
v172 Lua modules through the existing playtest harnesses.  The five
``expectedFailure`` cases are intentionally open defects in this candidate:
an unexpected success means a later candidate fixed one of them.  They are kept
as regression specifications rather than presented as a passing fix.
"""

import unittest

import test_v172_panel as panel


class V172AuditPanelTests(unittest.TestCase):
    def setUp(self):
        self.harness = panel._ui_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    def click(self, key):
        self.runlua(f"assert(psgControl('{key}')); psgControl('{key}'):OnClick()")

    @unittest.expectedFailure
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

    @unittest.expectedFailure
    def test_group_subtab_can_assign_the_open_factory_group(self):
        self.click('trajectory')
        self.click('trajectory_sub_groups')
        self.click('trajectory_assign')
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_assign')
        self.assertEqual(self.ev('sent[1].Args.id'), 7)
        self.assertEqual(self.ev('sent[1].Args.groupId'), 1)
        self.assertTrue(self.ev('sent[1].Args.value'))
        self.assertEqual(self.ev('sent[1].Args.expectedRevision'), 4)

    @unittest.expectedFailure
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


class V172AuditRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.harness = panel._runtime_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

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

    @unittest.expectedFailure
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

    @unittest.expectedFailure
    def test_empty_unit_rectangle_is_not_an_unreadable_pin_failure(self):
        self.runlua('''
          GetUnitsInRect=function(x1,z1,x2,z2) return nil end
          logs={}
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          assert(made.key=='trajectory_ok',made.key)
          local added=rt:Action(1,'trajectory_point_add',{},nil,
            {id=made.args.id,x=100,z=200})
          assert(added.key=='trajectory_ok',added.key)
          for _,line in ipairs(logs) do
            assert(not string.find(line,'trajectory_pin_unavailable',1,true),
              'an empty rectangle was logged as unreadable: '..tostring(line))
          end
        ''')


if __name__ == '__main__':
    unittest.main()
