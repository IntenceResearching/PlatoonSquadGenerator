"""v108 influence modes: mocks only, not native FAF/save/multiplayer proof."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-108/PlatoonSquadGenerator'
BASE = ROOT / 'mods/current/PlatoonSquadGenerator'


class InfluenceTests(unittest.TestCase):
    def setUp(self):
        # Load exactly one copy of the v108 runtime into the shared fixture.
        # In particular, do not initialize v82 and v108 idle registries together.
        old = fixture.MOD
        fixture.MOD = MOD
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua('''
          function influence_prepare(count)
            setup(); root.q={}; root.paused=false; root.PSGNativeRepeat=false
            rt:SavePlans(g,{{items={{blueprint='tank',count=count or 2}},repeats=1}},true)
            function root:GetNumBuildOrders()
              local n=0
              for _,c in ipairs(self.q) do if c.commandType==7 then n=n+1 end end
              return n
            end
            orders={}; handles={}
            function IssueBuildFactory(units,bp,n)
              assert(units[1]==root)
              table.insert(orders,{bp=bp,count=n})
              local h={done=false,bp=bp,count=n}; table.insert(handles,h)
              -- Model the native visible queue as well as the returned handle.
              for i=1,n do table.insert(root.q,{commandType=7,blueprintId=bp}) end
              return h
            end
            function IsCommandDone(h) return h.done end
            function influence_enable()
              return rt:Action(1,'production_enable',{},nil,
                {groupId=g.id,expectedRevision=g.revision,nativeRepeat=false})
            end
          end
        ''')

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)

    def test_global_cycle_revision_and_root_lost_snapshot(self):
        self.runlua('''
          first=g; firstRevision=first.revision
          other=make(11,true); other.rally={50,0,50}
          assert(rt:Configure(1,other)); second=rt.current[1]
          local rev=rt.influenceRevision
          local r=rt:Action(1,'influence_cycle',{},nil,
            {groupId=first.id,expectedRevision=first.revision,expectedInfluenceRevision=rev})
          assert(r.key=='influence_yellow' and rt:InfluenceMode()=='yellow')
          assert(first.influenceRevision==rt.influenceRevision)
          assert(second.influenceRevision==rt.influenceRevision)
          assert(first.revision==firstRevision+1)
          local stale=rt:Action(1,'influence_cycle',{},nil,
            {groupId=first.id,expectedRevision=firstRevision,expectedInfluenceRevision=rt.influenceRevision})
          assert(stale.key=='revision_conflict' and rt:InfluenceMode()=='yellow')
          r=rt:Action(1,'influence_cycle',{},nil,{expectedInfluenceRevision=rt.influenceRevision})
          assert(r.key=='influence_red')
          r=rt:Action(1,'influence_cycle',{},nil,{expectedInfluenceRevision=rt.influenceRevision})
          assert(r.key=='influence_green')
          r=rt:Action(1,'influence_cycle',{},nil,{expectedInfluenceRevision=rt.influenceRevision})
          assert(r.key=='influence_yellow')
          first.root.Dead=true
          local snap=rt:Snapshot(1,first.id)
          assert(snap.rootLost and snap.influenceMode=='yellow'
            and snap.influenceRevision==rt.influenceRevision and snap.id==first.id)
          local found=false
          for _,row in ipairs(rt:Groups(1)) do
            if row.id==first.id then
              found=row.rootLost and row.influenceMode=='yellow'
                and row.influenceRevision==rt.influenceRevision
            end
          end
          assert(found)
        ''')

    def test_green_keeps_manual_queue_closed(self):
        self.runlua('''
          influence_prepare(2); root.q={{commandType=7,blueprintId='tank'}}
          assert(rt:InfluenceMode()=='green')
          local r=influence_enable(); assert(r.key=='production_queue_busy')
          rt:Tick(); assert(table.getn(orders)==0 and root.q[1].blueprintId=='tank')
        ''')

    def test_red_appends_only_deficit_and_preserves_manual_queue(self):
        self.runlua('''
          influence_prepare(3)
          root.q={{commandType=7,blueprintId='tank'},{commandType=16,x=120,z=120}}
          local manual=root.q[2]; local clears=table.getn(cleared)
          assert(rt:SetInfluenceMode('red'))
          assert(influence_enable().key=='production_started')
          rt:Tick()
          assert(table.getn(orders)==1 and orders[1].count==2)
          assert(root.q[2]==manual and root.q[2].commandType==16)
          assert(table.getn(cleared)==clears)
          handles[1].done=true; rt:Tick()
          assert(table.getn(orders)==1,'duplicate after visible queue accounting')
        ''')

    def test_red_same_blueprint_manual_queue_is_credited(self):
        self.runlua('''
          influence_prepare(2); root.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}
          assert(rt:SetInfluenceMode('red')); assert(influence_enable().key=='production_started')
          rt:Tick(); assert(table.getn(orders)==0 and table.getn(root.q)==2)
        ''')

    def test_red_pause_is_observed_not_cleared(self):
        self.runlua('''
          influence_prepare(1); root.paused=true
          function root:SetPaused(v) error('influence must not unpause') end
          assert(rt:SetInfluenceMode('red')); assert(influence_enable().key=='production_started')
          rt:Tick(); assert(root.paused==true and table.getn(orders)==0)
          assert(g.production.blocked=='factory_paused')
          root.paused=false; rt:Tick()
          assert(table.getn(orders)==1 and not g.production.blocked)
        ''')

    def test_red_missing_pause_api_fails_closed(self):
        self.runlua('''
          influence_prepare(1); root.paused=true; root.IsPaused=nil
          assert(rt:SetInfluenceMode('red')); assert(influence_enable().key=='production_started')
          rt:Tick(); assert(table.getn(orders)==0 and g.production.status=='pause_unknown')
        ''')

    def test_repeat_unknown_is_not_success_and_can_recover_when_verified(self):
        self.runlua('''
          influence_prepare(1); root.PSGNativeRepeat=nil; root.IsRepeatQueue=nil
          assert(rt:SetInfluenceMode('red')); assert(influence_enable().key=='production_started')
          rt:Tick(); assert(table.getn(orders)==0 and g.production.status=='repeat_unknown')
          root.PSGNativeRepeat=false; rt:Tick()
          assert(table.getn(orders)==1)
        ''')

    def test_red_never_switches_off_native_repeat(self):
        self.runlua('''
          influence_prepare(1); root.PSGNativeRepeat=true
          assert(rt:SetInfluenceMode('red'))
          -- Enrollment still requires the explicit nativeRepeat=false argument;
          -- the sim hook then remains the independent authority on every tick.
          local r=rt:Action(1,'production_enable',{},nil,
            {groupId=g.id,expectedRevision=g.revision,nativeRepeat=false})
          assert(r.key=='production_repeat' and root.PSGNativeRepeat==true)
          assert(table.getn(orders)==0)
        ''')

    def test_unknown_native_result_is_never_cleared_by_red(self):
        self.runlua('''
          influence_prepare(1); assert(rt:SetInfluenceMode('red'))
          assert(influence_enable().key=='production_started')
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); error('partial native issue') end
          rt:Tick(); assert(g.production.blocked=='unknown_result')
          for i=1,30 do now=now+10; rt:Tick() end
          assert(table.getn(orders)==1 and g.production.blocked=='unknown_result')
        ''')

    def test_red_does_not_clear_unknown_history_even_when_ledger_is_drained(self):
        self.runlua('''
          influence_prepare(1); assert(rt:SetInfluenceMode('red'))
          assert(influence_enable().key=='production_started')
          g.production.blocked='unknown_result'; g.production.status='unknown_result'
          g.production.unknownNativeIssue=true; g.production.issued={}
          g.production.active={}; g.production.waiting=nil; g.production.unmatchedAt=nil
          g.sentCompleted=1 -- accounted units must not erase the unknown request
          for i=1,30 do now=now+10; rt:Tick() end
          assert(table.getn(orders)==0 and g.production.blocked=='unknown_result')
          assert(g.production.unknownNativeIssue==true)
        ''')

    def test_queue_rejection_logs_exact_reason_without_issuing_or_spamming(self):
        self.runlua('''
          influence_prepare(1); assert(rt:SetInfluenceMode('red'))
          function root:GetNumBuildOrders() error('native count denied') end
          local before=table.getn(logs)
          assert(influence_enable().key=='production_queue_unknown')
          assert(table.getn(logs)==before+1 and table.getn(orders)==0)
          local message=logs[table.getn(logs)]
          assert(string.find(message,'event=influence_queue_rejected',1,true))
          assert(string.find(message,'factory=10',1,true))
          assert(string.find(message,'reason=count_error',1,true))
          assert(string.find(message,'native count denied',1,true))
          assert(influence_enable().key=='production_queue_unknown')
          assert(table.getn(logs)==before+1,'same-tick rejection spammed the log')
          now=100; assert(influence_enable().key=='production_queue_unknown')
          assert(table.getn(logs)==before+2 and table.getn(orders)==0)
        ''')

    def test_queue_snapshot_identifies_nonnumeric_command_type(self):
        self.runlua('''
          influence_prepare(1); root.q={{commandType='15'}}
          function root:GetNumBuildOrders() return 0 end
          local snapshot,reason,detail=rt:InfluenceQueueSnapshot(root)
          assert(not snapshot and reason=='command_type')
          assert(string.find(detail,'string=15',1,true))
          root.q[1].commandType=15
          snapshot=rt:InfluenceQueueSnapshot(root)
          assert(snapshot and snapshot.total==0 and snapshot.queue[1].commandType==15)
        ''')

    def test_yellow_reserves_found_unit_moves_by_formation_and_rechecks_smoothly(self):
        self.runlua('''
          influence_prepare(2); root.q={}; g.rally={50,0,50}; g.assemblyRally=nil
          g.route={{action='patrol',position={100,0,100}}}
          u=make(101,false); u.pos={20,0,20}; u.q={}
          g.units={{object=u,blueprint='tank',producer=root,phase='held',departed=true,
            commanded=true,staged=false,heldTick=0,tick=0,baseline={},idleClaim=true}}
          assert(rt:SetInfluenceMode('yellow')); rt:Advance(g)
          assert(g.units[1].reservedNext and g.reserveCheckPending)
          g.searchEvidence.completed.tank=2
          rt:InfluenceReserveRecheck(g); assert(g.rallyScan.radius==5)
          now=30; rt:Tick(); assert(u.moveTo,'reserved unit did not receive formation Move')
          drive(u); now=34; rt:Tick(); assert(g.units[1].staged)
          local radius=g.rallyScan.radius
          now=now+20; rt:UpdateRallyScan(g)
          assert(g.rallyScan.radius>=radius and g.rallyScan.status~='unknown')
        ''')

    def test_reserved_unit_counts_toward_next_production_deficit(self):
        self.runlua('''
          influence_prepare(2); root.q={}; g.rally={50,0,50}
          u=make(101,false); u.pos={50,0,50}; u.q={}
          g.units={{object=u,blueprint='tank',producer=root,phase='held',departed=true,
            commanded=true,staged=true,heldTick=0,tick=0,baseline={},idleClaim=true,reservedNext=true}}
          assert(rt:SetInfluenceMode('yellow')); assert(influence_enable().key=='production_started')
          rt:Tick(); assert(table.getn(orders)==1 and orders[1].count==1)
        ''')

    def test_red_protective_latch_does_not_expire(self):
        self.runlua('''
          influence_prepare(1); assert(rt:SetInfluenceMode('red'))
          assert(influence_enable().key=='production_started')
          g.production.blocked='rally_changed'; g.production.status='rally_changed'
          for i=1,30 do now=now+10; rt:Tick() end
          assert(table.getn(orders)==0 and g.production.blocked=='rally_changed')
        ''')

    def test_red_queue_recovery_requires_quiet_ledger_and_two_reads(self):
        self.runlua('''
          influence_prepare(1); assert(rt:SetInfluenceMode('red'))
          assert(influence_enable().key=='production_started')
          g.production.blocked='queue_conflict'; g.production.issued.tank=1
          rt:Tick(); assert(g.production.blocked=='queue_conflict' and table.getn(orders)==0)
          g.production.issued.tank=0
          rt:Tick(); assert(g.production.blocked=='queue_conflict'
            and g.production.status=='influence_recovering')
          now=5; rt:Tick(); assert(g.production.blocked=='queue_conflict' and table.getn(orders)==0)
          now=10; rt:Tick(); assert(not g.production.blocked and table.getn(orders)==1)
        ''')

    def test_started_orders_are_counted_without_duplicate_append(self):
        self.runlua('''
          influence_prepare(3); assert(rt:SetInfluenceMode('red'))
          assert(influence_enable().key=='production_started')
          rt:Tick(); assert(table.getn(orders)==1 and orders[1].count==3)
          handles[1].done=true; rt:Tick(); assert(table.getn(orders)==1)
          first=make(101,false); table.remove(root.q,1); root:Event('start',first)
          rt:Tick()
          assert(g.production.issued.tank==2 and g.production.active[first]=='tank')
          assert(table.getn(orders)==1)
          second=make(102,false); table.remove(root.q,1); root:Event('start',second)
          root:Event('built',first); rt:Tick()
          assert(g.production.issued.tank==1 and g.production.active[second]=='tank')
          assert(table.getn(g.units)==1 and table.getn(orders)==1)
        ''')

    def test_every_leftover_is_reserved_and_nonmatching_reserve_does_not_block_deficit_accounting(self):
        self.runlua('''
          influence_prepare(1); root.q={}; g.rally={50,0,50}
          g.plans={{items={{blueprint='tank',count=1}},repeats=1},
            {items={{blueprint='scout',count=1}},repeats=1}}
          g.planIndex=1; g.planRepeat=1; g.cycleList=true; rt:Activate(g)
          tank=make(101,false); tank.bp='tank'; tank.pos={20,0,20}; tank.q={}
          scout=make(102,false); scout.bp='scout'; scout.pos={22,0,20}; scout.q={}
          g.units={
            {object=tank,blueprint='tank',producer=root,phase='held',departed=true,
              commanded=true,staged=false,heldTick=0,tick=0,baseline={},idleClaim=true},
            {object=scout,blueprint='scout',producer=root,phase='held',departed=true,
              commanded=true,staged=false,heldTick=0,tick=0,baseline={},idleClaim=true}}
          assert(rt:SetInfluenceMode('yellow')); rt:Advance(g)
          assert(g.planIndex==2 and g.required.scout==1 and not g.required.tank)
          assert(table.getn(g.units)==2 and g.units[1].reservedNext and g.units[2].reservedNext)
          assert(influence_enable().key=='production_started')
          now=30; rt:Tick()
          assert(tank.moveTo and scout.moveTo,'every safe reserve needs formation Move')
          assert(table.getn(orders)==0,'matching scout reserve must close the deficit')
        ''')

    def test_reserve_wait_cannot_be_bypassed_by_ordinary_staging(self):
        self.runlua('''
          influence_prepare(2); root.q={}; g.rally={50,0,50}; g.stageNeeded=true
          ambiguous=make(101,false); ambiguous.pos={20,0,20}; ambiguous.q={}
          busy=make(102,false); busy.pos={22,0,20}; busy.q={{commandType=2,x=1,z=1}}
          g.units={
            {object=ambiguous,blueprint='tank',producer=root,phase='held',departed=true,
              commanded=false,staged=false,heldTick=0,tick=0,baseline=nil,reservedNext=true,
              reserveWait='ambiguous_stop'},
            {object=busy,blueprint='tank',producer=root,phase='held',departed=true,
              commanded=true,staged=false,heldTick=0,tick=0,baseline={},reservedNext=true,
              reserveWait='queue_busy'}}
          assert(rt:SetInfluenceMode('yellow'))
          local before=table.getn(calls); now=30; rt.pathBudget=8; rt:StageFactoryExit(g)
          assert(table.getn(calls)==before and not ambiguous.moveTo and not busy.moveTo)
        ''')

    def test_reserve_wait_rechecks_after_natural_queue_drain_without_log_spam(self):
        self.runlua('''
          influence_prepare(1); root.q={}; g.rally={50,0,50}; g.stageNeeded=true
          u=make(101,false); u.pos={20,0,20}; u.q={{commandType=2,x=20,z=20}}
          g.units={{object=u,blueprint='tank',producer=root,phase='held',departed=true,
            commanded=true,staged=false,heldTick=0,tick=0,baseline={},reservedNext=true,
            reserveWait='queue_busy'}}
          assert(rt:SetInfluenceMode('yellow'))
          rt:RecheckReservedWaits(g)
          assert(g.units[1].reserveWait=='queue_busy' and not u.moveTo)
          local generation=g.influenceReserveGeneration or 0
          u.q={}; now=30; rt:RecheckReservedWaits(g)
          assert(not g.units[1].reserveWait and g.stageNeeded)
          assert((g.influenceReserveGeneration or 0)==generation+1 and g.reserveCheckPending)
          rt.pathBudget=8; rt:StageFactoryExit(g); assert(u.moveTo,'drained safe reserve did not receive Move')
          generation=g.influenceReserveGeneration
          now=31; rt:RecheckReservedWaits(g); now=60; rt:RecheckReservedWaits(g)
          assert(g.influenceReserveGeneration==generation,'wait recheck spammed generation/log')
        ''')

    def test_order_hint_uses_instance_action_not_module_method(self):
        self.runlua('''
          u=make(101,false); rec={g=g,army=1,units={u},closed=false,checkNow=false}
          rt.dispatched={rec}
          rt:Action(1,'order_hint',{},nil,{ids={tostring(u.id)}})
          assert(rec.checkNow)
        ''')
        callback = (MOD / 'hook/lua/SimCallbacks.lua').read_text(encoding='utf-8')
        self.assertNotIn('Runtime:OrderHint', callback)
        self.assertIn("'order_hint'", callback)


if __name__ == '__main__':
    unittest.main()
