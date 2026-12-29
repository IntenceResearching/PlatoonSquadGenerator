"""Regression checks for the v175 candidate (owner's log game_28338422, v174).

Five observations from that game, each with its own check here:

1. the second trajectory row could not be selected and every waypoint icon
   placed a typeless point -- closures made inside `for` loops read the loop
   variable after the loop (ENGINE-RULES E-43); the static guard lives in
   ``test_lua50_compatibility.py``, here the handlers are exercised;
2. the tab could be switched on with no trajectory at all;
3. a point on bare ground was logged as a failed pin (`reason=unreadable`),
   because the engine answers an empty rectangle with nil (E-44);
4. the Fatboy left with eleven units out of three half-built squads, and four
   more waves left with no leader at all (TRAJECTORY.md 11.4).

These remain mock/Lupa checks, not a native FAF playtest.
"""

import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import test_v172_panel as panel


ROOT = Path(__file__).resolve().parents[1]
MOD175 = ROOT / 'experiments/rally-175/PlatoonSquadGenerator'


def table(lua, mapping):
    made = lua.table()
    for key, value in mapping.items():
        made[key] = value
    return made


class TrajectoryModelTests(unittest.TestCase):
    """The model alone: the switch and the save/load confirmation."""

    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.model = self.lua.execute((MOD175 / 'lua/trajectory.lua').read_text(encoding='utf-8'))
        self.state = self.model.New()

    def act(self, action, **data):
        return self.model.Action(self.state, action, table(self.lua, data))

    def test_the_switch_refuses_an_army_without_trajectories(self):
        refused = self.act('trajectory_toggle', value=True)
        self.assertEqual(refused.key, 'trajectory_invalid')
        self.assertEqual(refused.args.reason, 'empty')
        self.assertFalse(self.model.Snapshot(self.state).on)

    def test_switching_off_is_always_allowed(self):
        self.assertEqual(self.act('trajectory_toggle', value=False).key, 'trajectory_ok')

    def test_one_trajectory_is_enough_to_switch_on(self):
        self.assertEqual(self.act('trajectory_create', name='A').key, 'trajectory_ok')
        self.assertEqual(self.act('trajectory_toggle', value=True).key, 'trajectory_ok')
        self.assertTrue(self.model.Snapshot(self.state).on)

    def test_deleting_the_last_trajectory_does_not_fake_a_switch(self):
        made = self.act('trajectory_create', name='A')
        self.act('trajectory_toggle', value=True)
        self.act('trajectory_delete', id=made.args.id)
        # The state keeps what the player set; the next switch-on is refused again.
        self.act('trajectory_toggle', value=False)
        refused = self.act('trajectory_toggle', value=True)
        self.assertEqual(refused.args.reason, 'empty')

    def test_the_refusal_has_its_own_text(self):
        text = self.lua.execute((MOD175 / 'lua/localization.lua').read_text(encoding='utf-8'))
        refused = self.act('trajectory_toggle', value=True)
        self.assertEqual(text.Message(refused, 'ru'), 'Включать нечего: сначала создайте траекторию.')
        self.assertEqual(text.Message(refused, 'en'), 'Nothing to turn on: create a trajectory first.')
        other = self.lua.table()
        other['key'] = 'trajectory_invalid'
        other['args'] = table(self.lua, {'reason': 'limit'})
        self.assertIn('game.log', text.Message(other, 'ru'))

    def test_a_lost_model_is_confirmed_by_the_first_new_trajectory(self):
        scenario = self.lua.table()
        self.lua.globals().ScenarioInfo = scenario
        full = self.model.AttachSession(self.model.New(), 1)
        self.model.Action(full, 'trajectory_create', table(self.lua, {'name': 'A'}))
        self.model.Sync(full, 1)
        fresh = self.model.AttachSession(self.model.New(), 1)
        self.assertEqual(fresh.lost.reason, 'save_load')
        # The switch cannot confirm: the model is empty.
        refused = self.model.Action(fresh, 'trajectory_toggle', table(self.lua, {'value': True}))
        self.assertEqual(refused.args.reason, 'empty')
        self.assertIsNotNone(fresh.lost)
        self.assertTrue(self.model.Confirm(fresh, 1))
        self.assertIsNone(fresh.lost)

    def test_the_runtime_confirms_on_create_as_well_as_toggle(self):
        body = (MOD175 / 'lua/trajectory.lua').read_text(encoding='utf-8')
        action = body.split('function Methods:TrajectoryAction(', 1)[1].split('function Methods:', 1)[0]
        self.assertIn("(action == 'trajectory_toggle' or action == 'trajectory_create')", action)
        self.assertIn('Module.Confirm(state, self.army)', action)
        self.assertIn('trajectory_restored reason=player_confirmed', action)


class ExperimentalModelTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.model = self.lua.execute((MOD175 / 'lua/experimental.lua').read_text(encoding='utf-8'))

    def test_an_experimental_building_is_not_a_leader(self):
        # game_28338422, tick 325: three Paragons (xab1401) were registered.
        paragon = self.lua.execute("return {CategoriesHash={EXPERIMENTAL=true,STRUCTURE=true}}")
        listed = self.lua.execute("return {Categories={'EXPERIMENTAL','STRUCTURE','ECONOMIC'}}")
        fatboy = self.lua.execute("return {CategoriesHash={EXPERIMENTAL=true,MOBILE=true,LAND=true}}")
        self.assertFalse(self.model.IsExperimental(paragon))
        self.assertFalse(self.model.IsExperimental(listed))
        self.assertTrue(self.model.IsExperimental(fatboy))


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD175):
            self.harness = panel._runtime_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def test_a_nil_rectangle_is_an_empty_rectangle_not_a_failed_pin(self):
        self.runlua('''
          GetUnitsInRect=function(x1,z1,x2,z2) return nil end
          logs={}
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          local added=rt:Action(1,'trajectory_point_add',{},nil,
            {id=made.args.id,x=100,z=200,waypoint='attack',pin=true,targetKind='attack'})
          assert(added.key=='trajectory_ok',added.key)
          assert(added.args.pin=='none',tostring(added.args.pin))
          assert(added.args.pinReason=='none',tostring(added.args.pinReason))
          for _,line in ipairs(logs) do
            assert(not string.find(line,'trajectory_pin_unavailable',1,true),
              'an empty rectangle was logged as a failed pin: '..tostring(line))
          end
        ''')

    def test_a_scan_that_raises_is_still_unreadable(self):
        self.runlua('''
          GetUnitsInRect=function(x1,z1,x2,z2) error('scan failed') end
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          local added=rt:Action(1,'trajectory_point_add',{},nil,
            {id=made.args.id,x=100,z=200,waypoint='attack',pin=true,targetKind='attack'})
          assert(added.key=='trajectory_ok',added.key)
          assert(added.args.pin=='unavailable',tostring(added.args.pin))
          assert(added.args.pinReason=='unreadable',tostring(added.args.pinReason))
        ''')

    def test_move_and_patrol_points_do_not_try_to_pin(self):
        self.runlua('''
          scans=0
          GetUnitsInRect=function(x1,z1,x2,z2) scans=scans+1; return nil end
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          rt:Action(1,'trajectory_point_add',{},nil,{id=made.args.id,x=100,z=200,waypoint='move'})
          rt:Action(1,'trajectory_point_add',{},nil,{id=made.args.id,x=140,z=200,waypoint='patrol'})
          assert(scans==0,'move/patrol points scanned for a target: '..tostring(scans))
          rt:Action(1,'trajectory_point_add',{},nil,{id=made.args.id,x=180,z=200,waypoint='attack'})
          assert(scans==1,'the attack point did not scan: '..tostring(scans))
        ''')

    def test_the_switch_is_refused_through_the_runtime_too(self):
        self.runlua('''
          logs={}
          local refused=rt:Action(1,'trajectory_toggle',{},nil,{value=true})
          assert(refused.key=='trajectory_invalid',refused.key)
          assert(refused.args.reason=='empty',tostring(refused.args.reason))
          local found=false
          for _,line in ipairs(logs) do
            if string.find(line,'trajectory_refused action=trajectory_toggle',1,true)
              and string.find(line,'reason=empty',1,true) then found=true end
          end
          assert(found,'the refusal was not logged')
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          assert(rt:Action(1,'trajectory_toggle',{},nil,{value=true}).key=='trajectory_ok')
        ''')

    SCAN_SCENE = '''
      rt4=Runtime.New(); rt4.army=1
      rt4.groups={}
      function experimentalAt(id,x,z,bp,hash)
        local unit=make(id,false,1)
        unit.bp=bp or 'uel0401'; unit.pos={x,0,z}; unit.idle=true; unit.q={}
        function unit:IsDead() return false end
        function unit:IsIdleState() return true end
        function unit:GetPosition() return {x,0,z} end
        function unit:GetBlueprint()
          return {BlueprintId=bp or 'uel0401',
            CategoriesHash=hash or {EXPERIMENTAL=true,MOBILE=true,LAND=true},
            Physics={MotionType='RULEUMT_Land'}}
        end
        return unit
      end
      function scan(units)
        ArmyBrains[1].GetListOfUnits=function(self,category,include) return units end
        rt4.experimentalScanTick=nil
        rt4:ScanExperimentals()
        return rt4:ExperimentalList()
      end
      function logged(needle)
        local n=0
        for _,line in ipairs(logs) do
          if string.find(line,needle,1,true) then n=n+1 end
        end
        return n
      end
    '''

    def test_without_any_area_nothing_is_registered(self):
        # game_28338422 tick 325: three cheat-spawned Paragons, `areas=0`, registered.
        self.runlua(self.SCAN_SCENE + '''
          logs={}
          local rows=scan({experimentalAt(1,300,300),experimentalAt(2,320,300)})
          assert(table.getn(rows)==0,'an experimental was registered with no area at all')
          assert(logged('event=experimental_registered')==0)
          assert(logged('event=experimental_outside id=1')==1,'the sweep must say it saw and left it')
          assert(logged('areas=0')>=1)
          local plan,reason=rt4:ExperimentalWavePlan()
          assert(plan==nil and reason=='no_area',tostring(reason))
          -- Once per sighting, not once per pass (E-19).
          scan({experimentalAt(1,300,300),experimentalAt(2,320,300)})
          assert(logged('event=experimental_outside id=1')==1,'the outside line repeated on the next pass')
        ''')

    def test_only_the_inside_of_the_drawn_zone_is_registered(self):
        self.runlua(self.SCAN_SCENE + '''
          local zone=rt4:ExperimentalZone()
          zone.shape='rectangle'; zone.placed=true
          zone.minX=100; zone.maxX=200; zone.minZ=100; zone.maxZ=200
          zone.x=150; zone.z=150; zone.radius=50; zone.width=100; zone.height=100
          logs={}
          local rows=scan({experimentalAt(1,150,150),experimentalAt(2,600,600)})
          assert(table.getn(rows)==1 and rows[1].id==1,'the zone did not decide who is registered')
          assert(logged('event=experimental_registered id=1')==1)
          assert(logged('event=experimental_registered id=2')==0)
          local qualified=rt4:ExperimentalQualified()
          assert(table.getn(qualified)==1 and qualified[1].id==1)
          -- The unit walks out of the zone: it is lost, not kept as "idle anywhere".
          scan({experimentalAt(1,650,650),experimentalAt(2,600,600)})
          assert(table.getn(rt4:ExperimentalList())==0,'an experimental outside the zone stayed registered')
          assert(logged('event=experimental_lost id=1')==1)
          local plan,reason=rt4:ExperimentalWavePlan()
          assert(plan==nil and reason=='no_experimental',tostring(reason))
        ''')

    def test_a_squad_rally_or_trajectory_is_not_an_area(self):
        # Owner, 2026-12-28: «400? это вся карта, сделай строго в зоне, отмеченной игроком».
        self.runlua(self.SCAN_SCENE + '''
          rt4.groups={{id=1,army=1,enabled=true,completed=false,sent=false,rally={300,0,300},units={},
            trajectoryRoute={points={{300,0,300}}}}}
          logs={}
          assert(table.getn(rt4:ExperimentalScanAreas())==0,'a rally or a trajectory made an area')
          local rows=scan({experimentalAt(1,320,300)})
          assert(table.getn(rows)==0,'an experimental next to a rally was registered without a zone')
          assert(logged('event=experimental_outside id=1')==1)
          local plan,reason=rt4:ExperimentalWavePlan()
          assert(reason=='no_area',tostring(reason))
          -- The drawn zone is the only area, whatever its size.
          local zone=rt4:ExperimentalZone()
          zone.shape='rectangle'; zone.placed=true
          zone.minX=310; zone.maxX=330; zone.minZ=290; zone.maxZ=310
          zone.x=320; zone.z=300; zone.radius=10; zone.width=20; zone.height=20
          local areas=rt4:ExperimentalScanAreas()
          assert(table.getn(areas)==1 and areas[1].source=='zone' and areas[1].radius==10,
            'the zone area must keep the zone size, not the scan radius')
          rows=scan({experimentalAt(1,320,300),experimentalAt(2,335,300)})
          assert(table.getn(rows)==1 and rows[1].id==1,'the zone did not decide: '..table.getn(rows))
        ''')

    def test_the_runtime_has_no_scan_radius_left(self):
        source = (MOD175 / 'lua/runtime.lua').read_text(encoding='utf-8')
        for name in ('ExperimentalAreaAnchors', 'ExperimentalScanRadius',
                     'EXPERIMENTAL_SCAN_FALLBACK_RADIUS', 'scanRadius'):
            self.assertNotIn(name, source, f'{name} is the v160 area around a rally')

    def test_an_experimental_building_inside_the_zone_is_not_registered(self):
        self.runlua(self.SCAN_SCENE + '''
          local zone=rt4:ExperimentalZone()
          zone.shape='rectangle'; zone.placed=true
          zone.minX=100; zone.maxX=200; zone.minZ=100; zone.maxZ=200
          zone.x=150; zone.z=150; zone.radius=50; zone.width=100; zone.height=100
          logs={}
          local rows=scan({experimentalAt(1,150,150,'xab1401',{EXPERIMENTAL=true,STRUCTURE=true,ECONOMIC=true}),
            experimentalAt(2,160,160)})
          assert(table.getn(rows)==1 and rows[1].id==2,'a Paragon was registered as a leader')
        ''')

    WAVE_SCENE = '''
      rt3=Runtime.New(); rt3.army=1
      leader=make(777,false); leader.q={}
      function leader:IsDead() return false end
      heldUnits={}
      function heldUnit(id)
        local u=make(id,false); u.q={}
        function u:IsDead() return false end
        heldUnits[table.getn(heldUnits)+1]=u
        return u
      end
      function fakeGroup(id,held,required)
        local units={}
        for i=1,held do
          units[i]={object=heldUnit(id*100+i),phase='held',staged=true,blueprint='tank',tick=0}
        end
        return {id=id,enabled=true,fault=false,paused=false,army=1,rally={50,0,50},
          units=units,template={{blueprint='tank',count=required}},
          required={tank=required},plans={},planIndex=1,sent=0}
      end
      rt3.groups={}
      rt3.experimentalObjects={[777]=leader}
      function rt3:ExperimentalZone()
        return {wave=true,formation='AttackFormation',take=2,mark=nil}
      end
      function rt3:ScanExperimentals() end
      function rt3:ExperimentalMergeTick(zone) end
      function rt3:ExperimentalQualified()
        return {{id=777,idle=true,position={0,0,0},reason='idle'}}
      end
      function rt3:Route(group)
        return {{action='move',position={100,0,100}}}
      end
      function waveLog(needle)
        for _,line in ipairs(logs) do
          if string.find(line,needle,1,true) then return line end
        end
        return nil
      end
    '''

    def test_a_half_built_squad_is_not_taken_and_the_wait_names_it(self):
        self.runlua(self.WAVE_SCENE + '''
          rt3.groups={fakeGroup(1,4,10),fakeGroup(2,6,8)}
          logs={}; calls={}; cleared={}
          now=1000
          rt3:ExperimentalWaveTick()
          assert(table.getn(calls)==0 and table.getn(cleared)==0,
            'a wave left with half-built squads')
          local line=waveLog('experimental_wave_wait')
          assert(line and string.find(line,'reason=squads_forming',1,true),tostring(line))
          assert(string.find(line,'squads=1:4/10,2:6/8',1,true),tostring(line))
          assert(rt3.groups[1].sent==0 and table.getn(rt3.groups[1].units)==4,
            'the forming squad lost units to the wave')
        ''')

    def test_a_full_squad_leaves_with_its_leader(self):
        self.runlua(self.WAVE_SCENE + '''
          rt3.groups={fakeGroup(1,4,10),fakeGroup(2,8,8)}
          logs={}; calls={}; cleared={}
          now=1000
          rt3:ExperimentalWaveTick()
          local line=waveLog('experimental_wave_issued')
          assert(line,'no wave was issued for a full squad')
          assert(string.find(line,'leaders=1 squads=1 units=9',1,true),tostring(line))
          assert(table.getn(rt3.groups[1].units)==4,'the half-built squad was taken too')
          assert(table.getn(rt3.groups[2].units)==0 and rt3.groups[2].sent==1)
        ''')

    def test_no_wave_leaves_without_a_ready_leader(self):
        self.runlua(self.WAVE_SCENE + '''
          rt3.groups={fakeGroup(2,8,8)}
          leader.q={{commandType=2,x=1,y=0,z=1}}
          function leader:IsUnitState(s) return s=='Busy' end
          logs={}; calls={}; cleared={}
          now=1000
          rt3:ExperimentalWaveTick()
          assert(table.getn(calls)==0 and table.getn(cleared)==0,'the squad left without its leader')
          local line=waveLog('experimental_wave_wait')
          assert(line and string.find(line,'reason=no_leader candidates=1',1,true),tostring(line))
          assert(table.getn(rt3.groups[1].units)==8 and rt3.groups[1].sent==0)
        ''')

    def test_an_explicit_issue_takes_a_forming_squad_but_still_needs_a_leader(self):
        self.runlua(self.WAVE_SCENE + '''
          rt3.groups={fakeGroup(1,4,10)}
          logs={}; calls={}; cleared={}
          now=1000
          rt3.experimentalWaveWant=true
          rt3:ExperimentalWaveTick()
          local line=waveLog('experimental_wave_issued')
          assert(line and string.find(line,'leaders=1 squads=1 units=5',1,true),tostring(line))
          -- The leader is gone now; the explicit wish does not send squads alone.
          rt3.groups={fakeGroup(3,4,10)}
          rt3.experimentalObjects={}
          rt3.experimentalWaveDone=nil
          rt3.experimentalWaveWant=true
          logs={}; calls={}; cleared={}
          now=2000
          rt3:ExperimentalWaveTick()
          assert(table.getn(calls)==0,'an explicit issue sent a squad without a leader')
          assert(waveLog('reason=no_leader'),'the leaderless wait was not logged')
        ''')

    def test_the_snapshot_counter_carries_the_forming_squads(self):
        self.runlua(self.WAVE_SCENE + '''
          rt3.groups={fakeGroup(1,4,10)}
          function rt3:ExperimentalList() return {} end
          function rt3:ExperimentalZoneSnapshot() return {} end
          function rt3:ExperimentalMergeSnapshot() return {} end
          function rt3:SacuSnapshot() return {} end
          function rt3:ExperimentalSuggest() return nil end
          local plan,reason,qualified,forming=rt3:ExperimentalWavePlan()
          assert(plan==nil and reason=='squads_forming',tostring(reason))
          assert(forming[1].id==1 and forming[1].ready==4 and forming[1].total==10)
        ''')


class PanelTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD175):
            self.harness = panel._ui_harness()
        self.lua = self.harness.lua
        # The panel state is a local of ui.lua; the mock reaches it through the
        # upvalues of Update, as the v172 panel tests do.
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
        ''')

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    def click(self, key):
        self.runlua(f"assert(psgControl('{key}'),'{key}'); psgControl('{key}'):OnClick()")

    def two_trajectories(self):
        self.runlua('''
          local s=v172Snapshot()
          s.trajectories={{id=7,revision=4,points={{100,0,200}},groups={},mode='precise'},
                          {id=9,revision=2,points={{300,0,200},{340,0,220}},groups={},mode='precise'}}
          Update({army=1,groups={},snapshot=s})
        ''')

    def test_each_row_selects_its_own_trajectory(self):
        self.two_trajectories()
        self.click('trajectory')
        self.click('trajectory_row_2')
        self.assertEqual(self.ev('S.trajectoryIndex'), 2)
        self.click('trajectory_row_1')
        self.assertEqual(self.ev('S.trajectoryIndex'), 1)

    def test_a_created_trajectory_becomes_the_selected_one(self):
        self.two_trajectories()
        self.click('trajectory')
        self.click('trajectory_row_1')
        self.assertEqual(self.ev('S.trajectoryIndex'), 1)
        self.click('trajectory_add')
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.action'), 'trajectory_create')
        # The sim answers with a snapshot that lists the new trajectory last.
        self.runlua('''
          local s=v172Snapshot()
          s.trajectoryRevision=6
          s.trajectories={{id=7,revision=4,points={{100,0,200}},groups={},mode='precise'},
                          {id=9,revision=2,points={{300,0,200},{340,0,220}},groups={},mode='precise'},
                          {id=10,revision=0,points={},groups={},mode='precise'}}
          Update({army=1,groups={},snapshot=s,message={key='trajectory_ok',args={id=10,revision=6}}})
        ''')
        self.assertEqual(self.ev('S.trajectoryIndex'), 3)
        self.assertEqual(self.ev('S.trajectorySelectNew'), None)

    def test_each_icon_arms_its_own_waypoint(self):
        self.two_trajectories()
        self.click('trajectory')
        for key, waypoint in (('trajectory_move', 'move'), ('trajectory_attack', 'attack'),
                              ('trajectory_patrol', 'patrol')):
            self.click(key)
            self.assertEqual(self.ev('S.armed'), 'trajectory_point_add', key)
            self.assertEqual(self.ev('S.armedExtra and S.armedExtra.waypoint'), waypoint, key)
            self.assertEqual(self.ev(f"psgControl('{key}').psgWaypoint"), waypoint, key)

    def test_the_forming_wait_is_shown_with_its_counts(self):
        self.runlua('''
          local s=v172Snapshot()
          s.experimentalWave={identified=1,max=3,leaders=0,squads=0,take=2,reason='squads_forming',
            forming={{id=1,ready=4,total=10},{id=2,ready=6,total=8}}}
          Update({army=1,groups={},snapshot=s})
        ''')
        self.click('experimental')
        self.assertTrue(self.ev('''
          (function()
            for _,c in ipairs(controls) do
              if c.rows then
                for _,row in ipairs(c.rows) do
                  if string.find(row,'#1 4/10, #2 6/8',1,true) then return true end
                end
              end
              if type(c.text)=='string' and string.find(c.text,'#1 4/10, #2 6/8',1,true) then return true end
            end
            return false
          end)()
        '''), 'the panel does not show which squads the wave waits for')


class StaticGuardTests(unittest.TestCase):
    def test_the_v175_overlay_has_no_deferred_closure_over_a_loop_variable(self):
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        import check_lua50_for_closures as scanner
        scanner.IMMEDIATE_CALLEES.add('read')
        self.assertEqual(scanner.scan_path(MOD175 / 'lua'), [])

    def test_the_scanner_still_sees_the_v174_handlers(self):
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        import check_lua50_for_closures as scanner
        scanner.IMMEDIATE_CALLEES.add('read')
        findings = scanner.scan_path(ROOT / 'experiments/rally-173/PlatoonSquadGenerator/lua/ui.lua')
        self.assertEqual(sorted((name, for_line) for _, _, name, for_line in findings),
                         [('definition', 2732), ('index', 2635)])


if __name__ == '__main__':
    unittest.main()
