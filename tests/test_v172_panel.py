"""v172 panel and drawn-zone regressions.

These tests exercise the Lua model and the existing Maui/playtest mocks.  They
are deliberately not presented as a native FAF playtest: screen projection,
terrain and sim synchronization still need a game run.
"""

from pathlib import Path
import unittest
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import test_playtest_integration as integration
import test_playtest_runtime as fixture
import test_v170_render as render


ROOT = Path(__file__).resolve().parents[1]
MOD172 = ROOT / 'experiments/rally-172/PlatoonSquadGenerator'


def _runtime_harness():
    class Harness(fixture.PlaytestRuntimeTests):
        def runTest(self):
            pass

    with patch.object(fixture, 'MOD', MOD172):
        harness = Harness('runTest')
        harness.setUp()
    lua = harness.lua
    # The historical playtest fixture intentionally loads runtime with its
    # module stubs.  Replace those stubs with the real v172 modules before
    # constructing the runtime used by these tests.
    for filename, global_name, accessor in (
        ('trajectory.lua', 'PSGTrajectory152', 'GetTrajectory'),
        ('heavy.lua', 'PSGHeavy152', 'GetHeavy'),
        ('experimental.lua', 'PSGExperimental172', 'GetExperimental'),
        ('sacu.lua', 'PSGSacu172', 'GetSacu'),
    ):
        lua.globals()['_v172_source'] = (MOD172 / 'lua' / filename).read_text(encoding='utf-8')
        lua.execute(
            f'_v172_module=assert(loadstring(_v172_source))(); '
            f'{global_name}=_v172_module.{accessor}()'
        )
    lua.globals()['Runtime'] = lua.execute((MOD172 / 'lua/runtime.lua').read_text(encoding='utf-8'))
    harness.runlua('''
      rt=Runtime.New(); root=make(10,true); template(root)
      assert(rt:Configure(1,root)); g=rt.current[1]
    ''')
    return harness


def _ui_harness():
    class Harness(integration.PlaytestUITests):
        def runTest(self):
            pass

    with patch.object(integration, 'MOD', MOD172):
        harness = Harness('runTest')
        harness.setUp()
    harness.runlua('''
      function psgControl(key)
        for _,c in ipairs(controls) do if c.psgName==key then return c end end
        return nil
      end
      function psgCount(key)
        local n=0; for _,c in ipairs(controls) do if c.psgName==key then n=n+1 end end
        return n
      end
      function v172Snapshot()
        return {id=1,entityId=10,revision=3,state='running',plans={},items={},route={},catalogue={},
          trajectoryOn=true,trajectoryRevision=5,trajectories={},
          experimentalZone={shape='circle',x=0,z=0,radius=120,placed=false,revision=4,
            take=2,wave=true,formation='AttackFormation'},
          experimentalWave={identified=0,max=3,leaders=0,squads=0,take=2},
          experimentalSuggest={list={},spare={}},experimentalMerges={}}
      end
      function v172TrajectorySnapshot()
        local s=v172Snapshot()
        s.trajectories={{id=7,revision=4,points={{100,0,200}},groups={2},mode='precise'}}
        return s
      end
      Update({army=1,groups={},snapshot=v172Snapshot()})
    ''')
    return harness


class V172ModelTests(unittest.TestCase):
    def setUp(self):
        self.harness = _runtime_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def _merge_queue_scenario(self):
        self.runlua('''
          leader=make(777,false); leaderReads=0
          function leader:GetCommandQueue()
            leaderReads=leaderReads+1
            error('queue unavailable')
          end
          rt.experimentalObjects={[777]=leader}
          rt.experimentals={[777]={id=777,blueprint='uel0401',
            position={0,0,0},idle=true,queueEmpty=true}}
          rt.experimentalMerges={}
          function rt:ExperimentalMergeLead(data)
            return {id=777,blueprint='uel0401',position={0,0,0},idle=true},'manual'
          end
          function rt:WaveSquads()
            return {{id=1,center={10,0,10}}, {id=2,center={20,0,20}}}
          end
          function rt:SquadFitsMerge() return true end
          function rt:ExperimentalMergeIndex() return {} end
        ''')

    def test_rectangle_normalizes_opposite_corners_and_checks_geometry(self):
        self.runlua('''
          local z,reason=PSGExperimental172.Rectangle(100,200,0,50)
          assert(z and z.shape=='rectangle' and reason==nil)
          assert(z.minX==0 and z.maxX==100 and z.minZ==50 and z.maxZ==200)
          assert(z.x==50 and z.z==125 and z.width==100 and z.height==150)
          assert(PSGExperimental172.Inside(z,0,50))
          assert(PSGExperimental172.Inside(z,100,200))
          assert(not PSGExperimental172.Inside(z,101,200))
          local bounds=PSGExperimental172.Bounds(z,5)
          assert(bounds[1]==-5 and bounds[2]==45 and bounds[3]==105 and bounds[4]==205)
          local small,why=PSGExperimental172.Rectangle(0,0,0.5,20)
          assert(small==nil and why=='size')
          local missing,why2=PSGExperimental172.Rectangle(nil,0,2,2)
          assert(missing==nil and why2=='position')
        ''')

    def test_draw_action_saves_bounds_and_rejects_stale_revision(self):
        self.runlua('''
          local made=rt:Action(1,'experimental_zone_draw',{},nil,
            {x1=100,z1=200,x2=0,z2=50,expectedExperimentalRevision=0})
          assert(made.key=='experimental_ok',made.key)
          local snap=rt:Snapshot(99)
          assert(snap.state=='none')
          assert(snap.experimentalZone.shape=='rectangle' and snap.experimentalZone.placed)
          assert(snap.experimentalZone.minX==0 and snap.experimentalZone.maxX==100)
          assert(snap.experimentalZone.minZ==50 and snap.experimentalZone.maxZ==200)
          assert(snap.experimentalZone.revision==1)
          local stale=rt:Action(1,'experimental_zone_draw',{},nil,
            {x1=0,z1=0,x2=10,z2=10,expectedExperimentalRevision=0})
          assert(stale.key=='experimental_revision_conflict',stale.key)
          local after=rt:Snapshot(99).experimentalZone
          assert(after.maxX==100 and after.revision==1)
          local areas=rt:ExperimentalScanAreas()
          assert(areas[1].shape=='rectangle' and areas[1].minX==0 and areas[1].maxZ==200)
        ''')

    def test_army_fields_survive_missing_group_and_root_tombstone(self):
        self.runlua('''
          local made=rt:Action(1,'trajectory_create',{},nil,{})
          assert(made.key=='trajectory_ok',made.key)
          rt:Action(1,'experimental_zone_draw',{},nil,{x1=0,z1=0,x2=80,z2=90})
          local missing=rt:Snapshot(99)
          assert(missing.state=='none' and missing.trajectoryRevision==1)
          assert(table.getn(missing.trajectories)==1)
          assert(missing.experimentalZone.shape=='rectangle' and missing.experimentalZone.width==80)
          rt.current[1].root=nil
          local tombstone=rt:Snapshot(1)
          assert(tombstone.rootLost==true)
          assert(tombstone.trajectoryRevision==1 and table.getn(tombstone.trajectories)==1)
          assert(tombstone.experimentalZone.shape=='rectangle')
        ''')

    def test_service_binds_army_before_first_snapshot_and_scan(self):
        self.lua.execute((MOD172 / 'lua/service.lua').read_text(encoding='utf-8'))
        self.runlua('''
          local function experimentalUnit(id,army)
            local unit=make(id,false,army)
            unit.bp='uel0401'; unit.pos={100,0,100}; unit.idle=true; unit.q={}
            function unit:IsDead() return false end
            function unit:IsIdleState() return true end
            function unit:GetBlueprint()
              return {BlueprintId='uel0401',CategoriesHash={EXPERIMENTAL=true},
                Physics={MotionType='RULEUMT_Amphibious'}}
            end
            return unit
          end
          local unit=experimentalUnit(777,1)
          local foreign=experimentalUnit(778,2)
          ArmyBrains[1].GetListOfUnits=function(self,category,include)
            return {foreign,unit}
          end
          Request(Runtime,1,'map_visibility',{},nil,{value=true})
          local snap=Sync.SquadAssemblyPlaytest.armies[1].snapshot
          assert(snap and snap.state=='none')
          assert(table.getn(snap.experimentals or {})==1,
            'the first snapshot must scan the runtime army')
          assert(snap.experimentals[1].id==777)
          assert(snap.experimentals[1].queueEmpty==true)
          Request(Runtime,1,'trajectory_create',{},nil,{name='army one'})
          assert(ScenarioInfo.PSGTrajectorySession.byArmy['1'])
          assert(ScenarioInfo.PSGTrajectorySession.byArmy['0']==nil)
        ''')

    def test_experimental_scan_cap_is_applied_after_entity_id_sorting(self):
        self.runlua('''
          local units={}
          for id=132,100,-1 do
            local unit=make(id,false,1)
            unit.bp='uel0401'; unit.pos={100,0,100}; unit.idle=true; unit.q={}
            function unit:IsDead() return false end
            function unit:IsIdleState() return true end
            function unit:GetBlueprint()
              return {BlueprintId='uel0401',CategoriesHash={EXPERIMENTAL=true},
                Physics={MotionType='RULEUMT_Amphibious'}}
            end
            table.insert(units,unit)
          end
          ArmyBrains[1].GetListOfUnits=function(self,category,include) return units end
          rt.experimentalScanTick=nil
          rt:ScanExperimentals()
          local rows=rt:ExperimentalList()
          assert(table.getn(rows)==32,table.getn(rows))
          assert(rows[1].id==100 and rows[32].id==131,
            'the cap must choose the lowest sorted ids, not the first native rows')
          assert(rt.experimentalObjects[100] and not rt.experimentalObjects[132])
        ''')

    def test_wave_queue_reread_failure_does_not_issue_an_order(self):
        self.runlua('''
          rt3=Runtime.New(); rt3.army=1
          leader=make(777,false); leader.q={}; leaderReads=0
          squadUnit=make(778,false); squadUnit.q={}
          fakeGroup={id=1,enabled=true,fault=false,paused=false,army=1,
            units={{object=squadUnit,phase='held'}}}
          function leader:GetCommandQueue()
            leaderReads=leaderReads+1
            if leaderReads==1 then return {} end
            error('queue vanished before the wave order')
          end
          rt3.experimentalObjects={[777]=leader}
          function rt3:ExperimentalZone()
            return {wave=true,formation='AttackFormation'}
          end
          function rt3:ScanExperimentals() end
          function rt3:ExperimentalMergeTick(zone) end
          function rt3:ExperimentalWavePlan()
            return {leaders={{id=777}},squads={{id=1,object=fakeGroup}},
              formation='AttackFormation'}
          end
          function rt3:Route(group)
            return {{action='move',position={100,0,100}}}
          end
          waveOk,waveErr=pcall(function() rt3:ExperimentalWaveTick() end)
          assert(waveOk,waveErr)
          assert(leaderReads>=2,'the mandatory queue re-read must happen')
          assert(table.getn(calls)==0 and table.getn(cleared)==0,
            'an unreadable queue must not authorize a wave command')
        ''')

    def test_merge_queue_reread_failure_does_not_authorize_a_merge(self):
        self._merge_queue_scenario()
        self.runlua('''
          mergeResult=rt:ExperimentalMergeAction({lead=777},rt:ExperimentalZone())
          assert(leaderReads==1,'the merge must re-read the leader queue')
          assert(mergeResult.key=='experimental_invalid',mergeResult.key)
          assert(mergeResult.args.reason=='queue_unknown',tostring(mergeResult.args.reason))
          assert(rt.experimentalMerges[777]==nil,'an unreadable queue must not merge')
        ''')

    def test_merge_with_a_readable_empty_queue_still_authorizes(self):
        self._merge_queue_scenario()
        self.runlua('''
          function leader:GetCommandQueue()
            leaderReads=leaderReads+1
            return {}
          end
          mergeResult=rt:ExperimentalMergeAction({lead=777},rt:ExperimentalZone())
          assert(mergeResult.key=='experimental_ok',mergeResult.key)
          assert(rt.experimentalMerges[777] and rt.experimentalMerges[777].lead==777)
        ''')

    def test_merge_without_a_live_leader_object_does_not_authorize_a_merge(self):
        self._merge_queue_scenario()
        self.runlua('''
          rt.experimentalObjects={}
          mergeResult=rt:ExperimentalMergeAction({lead=777},rt:ExperimentalZone())
          assert(mergeResult.key=='experimental_invalid',mergeResult.key)
          assert(mergeResult.args.reason=='queue_unknown',tostring(mergeResult.args.reason))
          assert(rt.experimentalMerges[777]==nil)
        ''')

    def test_map_scene_keeps_zone_without_selected_factory_but_never_hides_it_in_never_mode(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        markers = lua.execute((MOD172 / 'lua/map_markers.lua').read_text(encoding='utf-8'))
        lua.globals()['markers'] = markers
        lua.execute('''
          local zone={shape='rectangle',x=50,z=60,radius=50,placed=true,
            minX=0,maxX=100,minZ=10,maxZ=110}
          local scene=markers.Scene({mode='selected',army=1,zone=zone})
          assert(scene and scene.zone.shape=='rectangle' and scene.zone.maxX==100)
          assert(markers.Scene({mode='never',army=1,zone=zone})==nil)
        ''')


class V172PanelTests(unittest.TestCase):
    def setUp(self):
        self.harness = _ui_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    def click(self, key):
        self.runlua(f"assert(psgControl('{key}')); psgControl('{key}'):OnClick()")

    def test_vertical_list_and_separate_experimental_page_replace_old_controls(self):
        self.click('trajectory')
        self.assertEqual(self.ev("psgCount('trajectory_prev') + psgCount('trajectory_next')"), 0)
        self.assertEqual(self.ev("psgCount('trajectory_row_1') + psgCount('trajectory_row_2') + psgCount('trajectory_row_3') + psgCount('trajectory_row_4')"), 4)
        self.click('experimental')
        self.assertEqual(self.ev("psgControl('experimental_zone_create') ~= nil"), True)
        self.assertEqual(self.ev("psgControl('experimental_zone_delete') ~= nil"), True)
        self.assertEqual(self.ev("psgCount('trajectory_zone_place')"), 0)
        self.assertTrue(self.ev("(function() for _,c in ipairs(labels) do if string.find(c.text or '','Ударный отряд',1,true) then return true end end return false end)()"))

    def test_army_snapshot_merges_while_dirty_editor_keeps_its_group(self):
        self.click('squads')
        self.click('add_plan')
        self.runlua('''
          local s=v172Snapshot(); s.id=2; s.entityId=20; s.revision=8
          s.trajectoryRevision=9
          s.trajectories={{id=88,revision=2,points={{1,0,2}},groups={},mode='precise'}}
          s.experimentalZone={shape='rectangle',x=50,z=60,radius=50,
            width=100,height=20,minX=0,maxX=100,minZ=50,maxZ=70,
            placed=true,revision=7,take=2,wave=true}
          Update({army=1,groups={},snapshot=s})
          psgControl('trajectory'):OnClick()
        ''')
        self.assertTrue(self.ev('''
          (function() for _,c in ipairs(labels) do
            if c.text=='Траектория #88' then return true end
          end return false end)()
        '''))
        self.assertTrue(self.ev('''
          (function() for _,c in ipairs(labels) do
            if c.text and string.find(c.text,'G#1 / F#10',1,true) then return true end
          end return false end)()
        '''))
        self.click('experimental')
        self.assertTrue(self.ev('''
          (function() for _,c in ipairs(lists) do
            for _,row in ipairs(c.rows or {}) do
              if string.find(row,'прямоугольник, 100 × 20',1,true) then return true end
            end
          end return false end)()
        '''))

    def test_trajectory_rows_are_visible_and_retitled_with_the_snapshot(self):
        self.runlua('''
          function assertTrajectoryRow(index,visible,title)
            local row
            for _,c in ipairs(controls) do
              if c.psgName=='trajectory_row_'..index then row=c end
            end
            assert(row and row.hidden==not visible,'row visibility '..index)
            local children={}
            for _,c in ipairs(controls) do if c.parent==row then children[#children+1]=c end end
            if title~=nil then
              assert(children[1] and children[1].text==title,
                'row title '..index..': '..tostring(children[1] and children[1].text))
            end
            assert(children[1].hidden==not visible and children[2].hidden==not visible,
              'row child visibility '..index)
          end
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          assertTrajectoryRow(1,true,'Траектория #7')
          assertTrajectoryRow(2,false,nil)
          assertTrajectoryRow(3,false,nil)
          assertTrajectoryRow(4,false,nil)
          local s=v172TrajectorySnapshot()
          s.trajectories={{id=7,points={{1,0,1}},mode='precise'},
            {id=8,points={{2,0,2}},mode='precise'},
            {id=9,points={{3,0,3}},mode='precise'},
            {id=10,points={{4,0,4}},mode='precise'}}
          Update({army=1,groups={},snapshot=s})
          psgControl('trajectory'):OnClick()
          assertTrajectoryRow(1,true,'Траектория #7')
          assertTrajectoryRow(2,true,'Траектория #8')
          assertTrajectoryRow(3,true,'Траектория #9')
          assertTrajectoryRow(4,true,'Траектория #10')
          s.trajectories={}
          Update({army=1,groups={},snapshot=s})
          psgControl('trajectory'):OnClick()
          assertTrajectoryRow(1,true,'Траекторий нет.')
          assertTrajectoryRow(2,false,nil)
          assertTrajectoryRow(3,false,nil)
          assertTrajectoryRow(4,false,nil)
        ''')

    def test_new_draw_and_tab_labels_exist_in_ru_and_en(self):
        lua = LuaRuntime()
        lua.execute((MOD172 / 'lua/localization.lua').read_text(encoding='utf-8'))
        for key in ('experimental', 'experimental_tab', 'experimental_zone_create',
                    'experimental_zone_delete', 'experimental_zone_draw_armed',
                    'experimental_zone_draw_hint', 'experimental_zone_rectangle_row',
                    'trajectory_filter_air', 'trajectory_filter_sea',
                    'trajectory_filter_land', 'filter_on', 'filter_off'):
            with self.subTest(key=key):
                self.assertIsNotNone(lua.eval(f"GetLocalization().ru['{key}']"))
                self.assertIsNotNone(lua.eval(f"GetLocalization().en['{key}']"))

    def test_experimental_page_keeps_pick_squad_merge_and_wave_controls(self):
        self.runlua('''
          local s=v172Snapshot()
          s.experimentalSuggest={pick=11,list={
            {id=11,kind='air',squads={2,3},distance={10,20},fits=true},
            {id=12,kind='land',squads={4},distance={30,40},fits=false}},spare={5}}
          s.experimentalMerges={{lead=11,squads={2,3},distance={10,20},state='merging'}}
          Update({army=1,groups={},snapshot=s})
          psgControl('experimental'):OnClick()
        ''')
        self.assertFalse(self.ev("psgControl('experimental_pick_1').psgHidden"))
        self.assertFalse(self.ev("psgControl('experimental_pick_2').psgHidden"))
        self.assertFalse(self.ev("psgControl('experimental_squad_1').psgHidden"))
        self.assertFalse(self.ev("psgControl('experimental_squad_3').psgHidden"))
        self.click('experimental_pick_2')
        self.assertFalse(self.ev("psgControl('experimental_squad_1').psgHidden"))
        self.click('experimental_pick_1')
        self.click('experimental_squad_1')
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.action'), 'experimental_mark')
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.squad'), 2)
        self.click('experimental_merge')
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.action'), 'experimental_merge')
        self.click('experimental_wave')
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.action'), 'experimental_wave')
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.value'), False)

    def test_filter_tiles_have_text_colour_and_real_hover_tips(self):
        self.runlua('''
          local s=v172Snapshot()
          s.trajectories={{id=7,revision=4,points={{100,0,200}},groups={2},mode='precise',
            filter={land=true,sea=false,air=true}}}
          Update({army=1,groups={},snapshot=s})
        ''')
        self.click('trajectory')
        self.assertEqual(self.ev("psgControl('trajectory_air').state.text"), 'Вкл')
        self.assertEqual(self.ev("psgControl('trajectory_sea').state.text"), 'Выкл')
        self.assertEqual(self.ev("psgControl('trajectory_air').psgFilterOn"), True)
        self.assertEqual(self.ev("psgControl('trajectory_sea').psgFilterOn"), False)
        self.assertNotEqual(self.ev("psgControl('trajectory_air').icon.color"), self.ev("psgControl('trajectory_sea').icon.color"))
        self.runlua("psgControl('trajectory_air'):HandleEvent({Type='MouseEnter'})")
        self.assertTrue(self.ev("tooltip and string.find(tooltip.data.body,'воздуш',1,true) ~= nil"))
        self.click('trajectory_sea')
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.action'), 'trajectory_filter')
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.kind'), 'sea')
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.value'), True)
        self.assertEqual(self.ev('sent[table.getn(sent)].Args.expectedRevision'), 4)

    def _arm_draw(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function UnProject(view,p) return {p[1],0,p[2]} end
          Update({army=1,groups={},snapshot=v172Snapshot()})
          psgControl('experimental'):OnClick()
          psgControl('experimental_zone_create'):OnClick()
        ''')

    def _arm_experimental_zone_place(self):
        # v172 intentionally has no legacy Place button.  Reach the same armed
        # state through the UI closure so the dormant compatibility path is
        # tested without adding an old control back to the five-tab panel.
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
          local state=findState(Update)
          assert(state,'PSG UI state must be reachable in the mock')
          state.armed='experimental_zone_place'; state.armedExtra=nil
        ''')

    def test_drag_creates_rectangle_with_both_corners_and_revision(self):
        self._arm_draw()
        self.runlua('''
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          assert(postedDragger)
          postedDragger:OnMove(110,220)
          postedDragger:OnRelease(110,220)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1)
        self.assertEqual(self.ev('sent[1].Args.action'), 'experimental_zone_draw')
        self.assertEqual(self.ev('sent[1].Args.x1'), 10)
        self.assertEqual(self.ev('sent[1].Args.z1'), 20)
        self.assertEqual(self.ev('sent[1].Args.x2'), 110)
        self.assertEqual(self.ev('sent[1].Args.z2'), 220)
        self.assertEqual(self.ev('sent[1].Args.expectedExperimentalRevision'), 4)

    def test_zone_drag_uses_faf_vector2_projection(self):
        self._arm_draw()
        self.runlua('''
          function Vector2(x,y) return {x=x,y=y,nativeVector2=true} end
          function UnProject(view,p)
            assert(p.nativeVector2 and type(p.x)=='number' and type(p.y)=='number')
            return {p.x*10,0,p.y*10}
          end
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          assert(postedDragger)
          postedDragger:OnRelease(11,22)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1)
        self.assertEqual(self.ev('sent[1].Args.x1'), 100)
        self.assertEqual(self.ev('sent[1].Args.z1'), 200)
        self.assertEqual(self.ev('sent[1].Args.x2'), 110)
        self.assertEqual(self.ev('sent[1].Args.z2'), 220)

    def test_small_or_outside_drag_does_not_create_a_zone(self):
        self._arm_draw()
        self.runlua('''
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          postedDragger:OnMove(10.5,20.5)
          postedDragger:OnRelease(10.5,20.5)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        self.assertTrue(self.ev("(function() for _,c in ipairs(labels) do if string.find(c.text or '','слишком мал',1,true) then return true end end return false end)()"))

        self._arm_draw()
        self.runlua('''
          function UnProject(view,p)
            if p[1]==600 then return {600,0,600} end
            return {p[1],0,p[2]}
          end
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          postedDragger:OnRelease(600,600)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        self.assertTrue(self.ev("(function() for _,c in ipairs(labels) do if string.find(c.text or '','игрового поля',1,true) then return true end end return false end)()"))

    def test_zone_draw_rejects_point_outside_current_playable_rectangle(self):
        self._arm_draw()
        self.runlua('''
          ScenarioInfo.MapData={PlayableRect={100,100,200,200}}
          ScenarioInfo.PlayableArea={0,0,512,512} -- stale asynchronous value
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=110,MouseY=120})
          assert(postedDragger)
          -- 250,250 is inside the physical map but outside the current playable
          -- rectangle, so it must not become a sim command.
          postedDragger:OnRelease(250,250)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_zone_draw_fails_closed_when_map_bounds_are_unavailable(self):
        self._arm_draw()
        self.runlua('''
          ScenarioInfo=nil
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          if postedDragger then postedDragger:OnRelease(110,220) end
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0,
                         'unknown bounds must not authorize a rectangle command')

    def test_malformed_playable_rectangle_does_not_widen_the_draw_area(self):
        self._arm_draw()
        self.runlua('''
          ScenarioInfo.MapData={PlayableRect={0,'bad',200,200}}
          ScenarioInfo.PlayableArea={0,0,512,512} -- must not rescue bad current data
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          if postedDragger then postedDragger:OnRelease(110,220) end
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_non_finite_drag_points_are_rejected(self):
        for label, expression in (('nan', '0/0'), ('infinity', 'math.huge')):
            with self.subTest(label=label):
                self._arm_draw()
                self.runlua(f'''
                  function UnProject(view,p)
                    if p[1]==110 then return {{{expression},0,220}} end
                    return {{p[1],0,p[2]}}
                  end
                  view:HandleEvent({{Type='ButtonPress',Modifiers={{Left=true}},MouseX=10,MouseY=20}})
                  assert(postedDragger)
                  postedDragger:OnRelease(110,220)
                ''')
                self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_failed_native_projection_does_not_use_stale_mouse_position(self):
        self._arm_draw()
        self.runlua('''
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          assert(postedDragger)
          function UnProject(view,p) error('projection unavailable') end
          function GetMouseWorldPos() return {42,0,99} end
          postedDragger:OnRelease(110,220)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_failed_native_projection_blocks_trajectory_drag(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y,nativeVector2=true} end
          function UnProject(view,p) error('projection unavailable') end
          function GetMouseWorldPos() return {42,0,99} end
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},x=100,y=200})
          view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true},MouseX=110,MouseY=220})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0,
                         'a failed projection must not submit the stale mouse point')

    def test_trajectory_drag_uses_native_projection(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y,nativeVector2=true} end
          function UnProject(view,p) return {p.x*2,0,p.y*2} end
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},x=100,y=200})
          view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true},MouseX=110,MouseY=220})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1)
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_point_move')
        self.assertEqual(self.ev('sent[1].Args.x'), 220)
        self.assertEqual(self.ev('sent[1].Args.z'), 440)

    def test_failed_native_projection_blocks_trajectory_point_placement(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y,nativeVector2=true} end
          function UnProject(view,p) error('projection unavailable') end
          function GetMouseWorldPos() return {42,0,99} end
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          psgControl('trajectory_point'):OnClick()
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=110,MouseY=220})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_failed_native_projection_blocks_experimental_zone_place(self):
        self._arm_experimental_zone_place()
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y,nativeVector2=true} end
          function UnProject(view,p) error('projection unavailable') end
          function GetMouseWorldPos() return {42,0,99} end
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=110,MouseY=220})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_experimental_zone_place_uses_native_projection(self):
        self._arm_experimental_zone_place()
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y,nativeVector2=true} end
          function UnProject(view,p) return {p.x*2,0,p.y*2} end
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=110,MouseY=220})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1)
        self.assertEqual(self.ev('sent[1].Args.action'), 'experimental_zone_place')
        self.assertEqual(self.ev('sent[1].Args.x'), 220)
        self.assertEqual(self.ev('sent[1].Args.z'), 440)

    def test_failed_initial_zone_projection_consumes_the_release(self):
        self._arm_draw()
        self.runlua('''
          function UnProject(view,p) error('projection unavailable') end
          stockEvents=0
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true},MouseX=10,MouseY=20})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        self.assertEqual(self.ev('stockEvents'), 0)

    def test_trajectory_drag_accepts_mouse_coordinate_events(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y,nativeVector2=true} end
          function UnProject(view,p) return {p.x,0,p.y} end
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          stockEvents=0
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=100,MouseY=200})
          view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true},MouseX=110,MouseY=220})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1)
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_point_move')
        self.assertEqual(self.ev('sent[1].Args.x'), 110)
        self.assertEqual(self.ev('sent[1].Args.z'), 220)
        self.assertEqual(self.ev('stockEvents'), 0)

    def test_failed_point_projection_does_not_fall_through_to_stock_order(self):
        self.runlua('''
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          function view:Project(p) error('projection unavailable') end
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},x=100,y=200})
          view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true},x=100,y=200})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        self.assertEqual(self.ev('stockEvents'), 0,
                         'a failed projection must not issue a stock worldview order')

    def test_right_click_cancels_draw_without_a_sim_command(self):
        self._arm_draw()
        self.runlua('''
          view:HandleEvent({Type='ButtonPress',Modifiers={Right=true},MouseX=10,MouseY=20})
          view:HandleEvent({Type='ButtonRelease',Modifiers={Right=true},MouseX=10,MouseY=20})
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        self.assertEqual(self.ev('postedDragger'), None)

    def test_cancelled_active_drag_ignores_a_late_release(self):
        self._arm_draw()
        self.runlua('''
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          assert(postedDragger)
          view:HandleEvent({Type='ButtonPress',Modifiers={Right=true},MouseX=10,MouseY=20})
          -- The engine may already have queued this callback when Destroy ran.
          postedDragger:OnRelease(110,220)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def _trajectory_wait(self):
        self.runlua('''
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          -- Arm Delete before Create so the next Delete is a different command
          -- source; this isolates the structural pending guard from the
          -- ordinary per-button wait.
          psgControl('trajectory_delete'):OnClick()
          psgControl('trajectory_add'):OnClick()
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1)

    def _experimental_wait(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          function UnProject(view,p) return {p[1],0,p[2]} end
          local s=v172Snapshot(); s.experimentalZone.placed=true
          Update({army=1,groups={},snapshot=s})
          psgControl('experimental'):OnClick()
          psgControl('experimental_zone_create'):OnClick()
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=10,MouseY=20})
          assert(postedDragger)
          -- Clear is a structural command. Keep the drag alive so its release
          -- is the second structural command under test.
          psgControl('experimental_zone_delete'):OnClick()
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1)
        self.assertEqual(self.ev('sent[1].Args.action'), 'experimental_zone_clear')

    def test_structural_wait_uses_ack_not_message_prefix(self):
        self._trajectory_wait()
        self.runlua('''
          Update({army=1,snapshot=v172TrajectorySnapshot(),
            message={key='trajectory_ok'}})
          psgControl('trajectory_delete'):OnClick()
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1,
                         'an unrelated message must not unlock Delete')
        self.runlua('''
          Update({army=1,snapshot=v172TrajectorySnapshot(),
            acks={{id=sent[1].Args.ackId,message={key='trajectory_ok'}}}})
          psgControl('trajectory_delete'):OnClick()
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 2)
        self.assertEqual(self.ev('sent[2].Args.action'), 'trajectory_delete')

    def test_newer_trajectory_snapshot_releases_wait_without_ack(self):
        self._trajectory_wait()
        self.runlua('''
          local s=v172TrajectorySnapshot(); s.trajectoryRevision=6
          Update({army=1,snapshot=s})
          psgControl('trajectory_delete'):OnClick()
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 2)

    def test_older_trajectory_snapshot_does_not_release_wait(self):
        self._trajectory_wait()
        self.runlua('''
          local s=v172TrajectorySnapshot(); s.trajectoryRevision=4
          Update({army=1,snapshot=s})
        ''')
        self.click('trajectory')
        self.click('trajectory_row_1')
        self.click('trajectory_delete')
        self.click('trajectory_delete')
        self.assertEqual(self.ev('table.getn(sent)'), 1,
                         'an older snapshot is not proof that the command was accepted')

    def test_missing_trajectory_revision_does_not_release_wait(self):
        self._trajectory_wait()
        self.runlua('''
          local s=v172TrajectorySnapshot(); s.trajectoryRevision=nil
          Update({army=1,snapshot=s})
        ''')
        self.click('trajectory')
        self.click('trajectory_row_1')
        self.click('trajectory_delete')
        self.click('trajectory_delete')
        self.assertEqual(self.ev('table.getn(sent)'), 1,
                         'a snapshot without the revision must not unlock a duplicate')

    def test_newer_army_snapshot_releases_wait_while_editor_is_dirty(self):
        self._trajectory_wait()
        self.click('squads')
        self.click('add_plan')
        self.runlua('''
          local s=v172TrajectorySnapshot(); s.id=2; s.entityId=20; s.trajectoryRevision=6
          Update({army=1,snapshot=s})
        ''')
        self.click('trajectory')
        self.click('trajectory_row_1')
        self.click('trajectory_delete')
        self.click('trajectory_delete')
        self.assertEqual(self.ev('table.getn(sent)'), 2,
                         'army-wide progress must still finish the pending wait')

    def test_failed_sim_send_does_not_leave_structural_wait(self):
        self.runlua('''
          Update({army=1,groups={},snapshot=v172TrajectorySnapshot()})
          psgControl('trajectory'):OnClick()
          originalSimCallback=SimCallback
          SimCallback=function() error('sim unavailable') end
          psgControl('trajectory_add'):OnClick()
          SimCallback=originalSimCallback
          psgControl('trajectory_add'):OnClick()
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1)
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_create')

    def test_experimental_wait_ignores_unrelated_message(self):
        self._experimental_wait()
        self.runlua('''
          Update({army=1,snapshot=v172Snapshot(),message={key='experimental_ok'}})
          postedDragger:OnMove(110,220)
          postedDragger:OnRelease(110,220)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1,
                         'another experimental response must not unlock the draw')

    def test_experimental_matching_ack_releases_wait(self):
        self._experimental_wait()
        self.runlua('''
          Update({army=1,snapshot=v172Snapshot(),
            acks={{id=sent[1].Args.ackId,message={key='experimental_ok'}}}})
          postedDragger:OnMove(110,220)
          postedDragger:OnRelease(110,220)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 2)
        self.assertEqual(self.ev('sent[2].Args.action'), 'experimental_zone_draw')

    def test_older_zone_revision_does_not_release_experimental_wait(self):
        self._experimental_wait()
        self.runlua('''
          local s=v172Snapshot(); s.experimentalZone.revision=3
          Update({army=1,snapshot=s})
          postedDragger:OnMove(110,220)
          postedDragger:OnRelease(110,220)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 1,
                         'an older zone revision must not unlock another draw')

    def test_newer_zone_revision_releases_experimental_wait(self):
        self._experimental_wait()
        self.runlua('''
          local s=v172Snapshot(); s.experimentalZone.placed=true
          s.experimentalZone.revision=5
          Update({army=1,snapshot=s})
          postedDragger:OnMove(110,220)
          postedDragger:OnRelease(110,220)
        ''')
        self.assertEqual(self.ev('table.getn(sent)'), 2)
        self.assertEqual(self.ev('sent[2].Args.action'), 'experimental_zone_draw')


class V172RenderTests(unittest.TestCase):
    def setUp(self):
        self.ui = render.boot(MOD172)

    def test_every_new_page_and_trajectory_subtab_has_no_visible_overlap(self):
        for tab in ('groups', 'overview', 'squads', 'trajectory', 'experimental'):
            with self.subTest(tab=tab):
                render.click(self.ui, tab)
                rows = render.visible(self.ui)
                self.assertGreater(len(rows), 5)
                self.assertEqual([], render.overlaps(rows))
        render.click(self.ui, 'trajectory')
        for subtab in ('points', 'groups'):
            with self.subTest(subtab=subtab):
                render.click(self.ui, 'trajectory_sub_' + subtab)
                rows = render.visible(self.ui)
                self.assertGreater(len(rows), 5)
                self.assertEqual([], render.overlaps(rows))


if __name__ == '__main__':
    unittest.main()
