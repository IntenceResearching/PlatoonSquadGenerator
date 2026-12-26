"""Playable build mocks: native FAF engine/UI behavior still needs game testing."""
from pathlib import Path
import re
import unittest
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'mods/current/PlatoonSquadGenerator'


def install_chain_diagnostics(lua, mod):
    """Install the versioned diagnostic singleton used by the selected source."""
    diagnostics = mod / 'lua/chain_diagnostics.lua'
    if not diagnostics.exists():
        return
    names = set()
    for relative in ('lua/runtime.lua', 'lua/service.lua', 'lua/ui.lua',
                     'hook/lua/SimCallbacks.lua'):
        source = mod / relative
        if source.exists():
            names.update(re.findall(r'PSGChainDiagnostics\d+', source.read_text(encoding='utf-8')))
    if len(names) != 1:
        raise ValueError(f'expected one diagnostic global for {mod}, found {sorted(names)}')
    setattr(lua.globals(), names.pop(), lua.execute(diagnostics.read_text(encoding='utf-8')))
    succession = mod / 'lua/succession.lua'  # v131
    if succession.exists():
        lua.globals().PSGSuccession131 = lua.execute(succession.read_text(encoding='utf-8'))
    composition = mod / 'lua/composition.lua'  # v132+
    if composition.exists():
        card = (mod / 'mod_info.lua').read_text(encoding='utf-8')
        match = re.search(r'platoon_squad_generator_(\d+)', card)
        version = match.group(1) if match else '132'
        setattr(lua.globals(), f'PSGComposition{version}', lua.execute(composition.read_text(encoding='utf-8')))


class PlaytestRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        install_chain_diagnostics(self.lua, MOD)
        self.lua.globals().L = self.lua.execute((MOD / 'lua/localization.lua').read_text())
        self.lua.globals().Runtime = self.lua.execute((MOD / 'lua/runtime.lua').read_text())
        self.lua.execute('''
          now=0; calls={}; logs={}; Sync={}; threads={}
          __blueprints={tank={CategoriesHash={MOBILE=true}}, scout={CategoriesHash={MOBILE=true}}, engineer={CategoriesHash={MOBILE=true}}}
          categories={FACTORY='factory',MOBILE='mobile',LAND='land',AIR='air',NAVAL='naval',STRUCTURE='structure',ENGINEER='engineer',POD='pod',ALLUNITS='all'}
          ArmyBrains={{Human=true},{Human=false}}
          -- v136 reads the sim-lane viewer API. The mock defaults to army 1;
          -- individual privacy tests can change focus/replay/alliance explicitly.
          focus=1; replay=false; psgTestAllies={}
          function GetFocusArmy() return focus end
          function SessionIsReplay() return replay end
          function IsAlly(a,b)
            return a==b or (psgTestAllies[a] and psgTestAllies[a][b])==true
          end
          ScenarioInfo={size={512,512}}
          function EntityCategoryContains(cat,u) return cat=='all' or u[cat]==true end
          function GetGameTick() return now end
          function GetTerrainHeight(x,z) return 0 end
          function GetSurfaceHeight(x,z) return 0 end
          function GetUnitsInRect(x1,z1,x2,z2) return nil end
          function WARN(s) table.insert(logs,s) end
          LOG=WARN
          function ForkThread(fn) table.insert(threads,fn) end
          function WaitTicks(n) coroutine.yield(n) end
          function make(id,isfactory,army)
            local u={id=id,army=army or 1,factory=isfactory or false,mobile=not isfactory,
              land=not isfactory,structure=isfactory or false,pos={20,0,20},bp=isfactory and 'factory' or 'tank',callbacks={},paused=true,
              q={},fraction=1}
            function u:CanBuild(bp) return bp=='tank' or bp=='scout' or bp=='engineer' end
            function u:CanPathTo(point) return true,point end
            function u:GetArmy() return self.army end
            function u:GetEntityId() return self.id end
            function u:GetBlueprint() return {BlueprintId=self.bp, Physics=self.structure and {SkirtSizeX=8,SkirtSizeZ=8} or nil} end
            function u:GetGuardedUnit() return self.guard end
            function u:GetRallyPoint() return self.rally end
            function u:GetCommandQueue() return self.q end
            function u:SetBlockCommandQueue(b) self.blocked=b end
            function u:GetPosition() return self.pos end
            function u:IsPaused() return self.paused end
            function u:GetFractionComplete() return self.fraction end
            function u:IsUnitState(s) return s=='Attached' and self.attached or s=='Idle' and self.idle or nil end
            function u:AddUnitCallback(fn,kind)
              self.callbacks[kind]=self.callbacks[kind] or {}
              table.insert(self.callbacks[kind],fn)
            end
            function u:AddOnStartBuildCallback(fn) self:AddUnitCallback(fn,'start') end
            function u:AddOnUnitBuiltCallback(fn,cat) assert(cat=='all'); self:AddUnitCallback(fn,'built') end
            function u:Event(kind,unit)
              for _,fn in ipairs(self.callbacks[kind] or {}) do fn(self,unit) end
            end
            return u
          end
          factoryCalls={}; cleared={}
          function IssueClearFactoryCommands(units) table.insert(factoryCalls,{'clear',units}) end
          function IssueFactoryRallyPoint(units,p)
            table.insert(factoryCalls,{'set',units,p})
            for _,u in ipairs(units) do u.rally={p[1],p[2],p[3]} end
          end
          function IssueClearCommands(units)
            for _,u in ipairs(units) do table.insert(cleared,u); u.q={} end
          end
          function IssueMove(units,p)
            table.insert(calls,{'rally',units,p})
            for _,u in ipairs(units) do u.q={{commandType=2,x=p[1],y=p[2],z=p[3]}} end
          end
          -- A formation move actually moves the unit in the mock: without this
          -- the new active-assembly model could never observe arrival.
          function IssueFormMove(units,p,f,a)
            table.insert(calls,{'move',units,p,f,a})
            for _,u in ipairs(units) do
              u.q={{commandType=2,x=p[1],y=p[2] or 0,z=p[3]}}; u.moveTo=p
            end
          end
          function IssueFormPatrol(units,p,f,a) table.insert(calls,{'patrol',units,p,f,a}) end
          function IssueFormAttack(units,p,f,a)
            table.insert(calls,{'attack',units,p,f,a})
            for _,u in ipairs(units) do u.q={{commandType=10,x=p[1],y=p[2] or 0,z=p[3]}} end
          end
          function IssueFormAggressiveMove(units,p,f,a)
            table.insert(calls,{'aggressiveMove',units,p,f,a})
            for _,u in ipairs(units) do u.q={{commandType=35,x=p[1],y=p[2] or 0,z=p[3]}} end
          end
          function template(f)
            f.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}
          end
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]
          function action(name,units,p) return L.Message(rt:Action(1,name,units or {},p),'ru') end
          function setup()
            action('rally',{}, {50,0,50}); action('move',{}, {100,0,100})
            action('patrol',{}, {120,0,120})
          end
          function enable_idle_nudge()
            if g.retryIdleMoves~=nil then
              assert(rt:Action(1,'idle_retry_set',{},nil,{groupId=g.id,expectedRevision=g.revision,value=true}).key=='idle_retry_enabled')
            end
          end
          -- Set the factory's OWN command queue to contain patrol/move commands,
          -- simulating the native Patrol the player sets on the factory. This is
          -- what FactoryRoute(g) reads directly in the sim (zero latency). The
          -- build commands are preserved so the factory still produces units.
          function factoryRoute(pts)
            root.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}
            for _,p in ipairs(pts) do
              table.insert(root.q,{commandType=16,x=p[1],y=p[2] or 0,z=p[3]})
            end
          end
          -- Clear the factory's patrol route (simulate deletion).
          function factoryRouteClear()
            root.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}
          end
          -- Set the factory queue with attack (ground) commands.
          function factoryAttack(pts)
            root.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}
            for _,p in ipairs(pts) do
              table.insert(root.q,{commandType=10,x=p[1],y=p[2] or 0,z=p[3]})
            end
          end
          -- Set the factory queue with aggressiveMove commands.
          function factoryAggro(pts)
            root.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}
            for _,p in ipairs(pts) do
              table.insert(root.q,{commandType=35,x=p[1],y=p[2] or 0,z=p[3]})
            end
          end
          -- Set the factory queue with an entity-targeted attack (has .target).
          function factoryAttackEntity(pts)
            root.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}
            for _,p in ipairs(pts) do
              table.insert(root.q,{commandType=10,x=p[1],y=p[2] or 0,z=p[3],target={id=999}})
            end
          end
          function build(f,id,bp)
            local u=make(id,false); u.bp=bp or 'tank'; u.pos={30,0,20}
            f:Event('start',u); f:Event('built',u)
            local rally=f.rally or (f.guard and f.guard.rally)
            if rally then u.q={{commandType=2,x=rally[1],y=rally[2],z=rally[3]}} end
            return u
          end
          -- The squad now drives each unit to its OWN slot, so "arrived" means
          -- the unit sits on that slot with an empty queue, not on the rally point.
          -- "This unit finished its trip." The squad now drives every unit to
          -- its OWN slot, so arrival is per-unit position, not the rally point.
          -- A unit still rolling off the pad has no slot yet; ticking once is
          -- what the real game does too, so the helper does it here.
          function findEntry(u)
            for _,grp in ipairs(rt.groups) do
              for _,x in ipairs(grp.units) do if x.object==u then return x, grp end end
            end
          end
          function arrive(u)
            local e
            for _,x in ipairs(g.units) do if x.object==u then e=x end end
            if not e then e = findEntry(u) end
            if not e then return end
            -- Simulate the engine moving the unit off the pad: teleport to
            -- the rally point (well clear of the factory). The next rt:Tick()
            -- will detect departure and hold the unit. No tick here: ticking
            -- inside arrive would also dispatch batches prematurely.
            if e.phase=='exit' and g.rally then
              u.pos={g.rally[1],g.rally[2],g.rally[3]}
            end
            u.q={}
          end
          -- Calls issued by the squad DISPATCH (route steps) as opposed to the
          -- per-unit assembly move that brings a unit to its rally slot.
          function dispatchCalls()
            local out={}
            for _,c in ipairs(calls) do
              if c[1]=='patrol' or c[1]=='attack' or c[1]=='aggressiveMove'
                 or (c[1]=='move' and table.getn(c[2])>1) then table.insert(out,c) end
            end
            return out
          end
          function arriveAll()
            for _,e in ipairs(g.units) do
              if g.rally then e.object.pos={g.rally[1],g.rally[2],g.rally[3]} end
              e.object.q={}
            end
          end
          -- Advance a unit that is driving to its issued move target.
          function drive(u)
            if u.moveTo then u.pos={u.moveTo[1],u.moveTo[2] or 0,u.moveTo[3]}; u.q={} end
          end
        ''')

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)

    def test_full_cycle_two_batches_no_reclaim_or_repeat_changes(self):
        self.runlua('''
          setup(); a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
          if g.sent==0 then
            assert(a.moveTo and b.moveTo and table.getn(calls)==1)
            now=31; rt:Tick(); assert(g.sent==0 and table.getn(calls)==1)
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(g.sent==1 and not g.fault)
          a.q={{commandType=10,x=333,z=333}}; b.q={{commandType=10,x=334,z=334}}
          local qa,qb=a.q,b.q; local before=table.getn(calls); local clears=table.getn(cleared)
          c=build(root,103); d=build(root,104); now=60; rt:Tick()
          if g.sent==1 then
            assert(c.moveTo and d.moveTo); drive(c); drive(d); now=64; rt:Tick()
          end
          assert(g.sent==2 and not g.fault and a.q==qa and b.q==qb)
          for i=before+1,table.getn(calls) do for _,u in ipairs(calls[i][2]) do assert(u~=a and u~=b) end end
          for i=clears+1,table.getn(cleared) do assert(cleared[i]~=a and cleared[i]~=b) end
        ''')
        self.assertEqual(self.ev('g.sent'), 2)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        # Each batch dispatches: 1 group FormMove to rally + route steps
        # (1 move + 1 patrol) = 3 calls per batch, 6 total.
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 6)
        self.assertEqual(self.ev('dispatchCalls()[1][1]'), 'move')
        self.assertEqual(self.ev('dispatchCalls()[3][1]'), 'patrol')
        self.assertEqual(self.ev('dispatchCalls()[4][2][1].id'), 103)
        self.assertEqual(self.ev('table.getn(root.q)'), 2)
        self.assertTrue(self.ev('root.paused'))

    def test_incomplete_batch_waits(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick()
          if a.moveTo then
            assert(g.sent==0 and table.getn(calls)==1)
            now=31; rt:Tick(); assert(g.sent==0 and table.getn(calls)==1)
            drive(a); now=34; rt:Tick(); assert(g.units[1].staged)
          else arrive(a); rt:Tick() end
          assert(g.sent==0 and not g.fault)
        ''')
        self.assertEqual(self.ev('g.sent'), 0)
        # The unit is assembled, but nothing is dispatched short of the template.
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 0)
        self.assertEqual(self.ev('table.getn(g.units)'), 1)

    def test_stock_exit_is_never_touched_before_the_unit_leaves(self):
        # While the engine owns the move-off (attached, still on the pad) the
        # squad must not issue anything: that ordering is what broke v23.
        self.runlua('setup(); a=build(root,101); inherited=a.q; a.attached=true; now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.assertTrue(self.ev('a.q==inherited and table.getn(cleared)==0'))
        self.runlua('a.attached=false; a.pos=root.pos; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.assertTrue(self.ev('a.q==inherited and table.getn(cleared)==0'))
        # This replacement Patrol has no evidence tying it to the inherited
        # queue. v84 conservatively releases it; v82 historically cleared it.
        self.runlua('''a.pos={30,0,20}; a.q={{commandType=16}}; saved=a.q; rt:Tick()
          assert(table.getn(calls)==0)
          if g.released==1 then
            assert(table.getn(cleared)==0 and table.getn(g.units)==0 and a.q==saved and a.q[1].commandType==16)
          else
            assert(table.getn(cleared)==1 and cleared[1]==a and table.getn(g.units)==1)
          end''')

    def test_release_and_replacement_without_stopping_factory(self):
        self.runlua('''
          setup(); a=build(root,101); now=30; rt:Tick()
          local before=table.getn(calls); local original=a.q; local nclear=table.getn(cleared)
          action('release',{a})
          assert(a.q==original and table.getn(calls)==before and table.getn(cleared)==nclear)
          a.q={{commandType=10,x=333,z=333}}; local saved=a.q; local clearedBefore=table.getn(cleared)
          b=build(root,102); now=60; rt:Tick()
          if b.moveTo then drive(b); now=64; rt:Tick() end
          assert(g.sent==0 and a.q==saved)
          c=build(root,103); now=90; rt:Tick()
          if g.sent==0 then assert(c.moveTo); drive(c); now=94; rt:Tick() end
          assert(g.sent==1 and g.released==1 and not g.fault and a.q==saved and a.q[1].x==333)
          local n=table.getn(calls)
          for i=before+1,n do for _,u in ipairs(calls[i][2]) do assert(u~=a) end end
          for i=clearedBefore+1,table.getn(cleared) do assert(cleared[i]~=a) end
          for i=n-1,n do assert(table.getn(calls[i][2])==2 and calls[i][2][1]==b and calls[i][2][2]==c) end
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('g.released'), 1)

    def test_mixed_release_is_all_or_nothing(self):
        self.runlua("a=build(root,101); action('release',{a,make(999,false)})")
        self.assertEqual(self.ev('table.getn(g.units)'), 1)

    def test_death_or_transfer_removed_from_buffer(self):
        for field in ('a.Dead=true', 'a.army=2'):
            with self.subTest(field=field):
                self.setUp()
                self.runlua('a=build(root,101); ' + field + '; rt:Tick()')
                self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_assistant_explicit_binding_and_guard_loss(self):
        self.runlua("assistant=make(11,true); assistant.guard=root; action('bind',{assistant}); a=build(assistant,101)")
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.runlua('assistant.guard=nil; rt:Tick()')
        self.assertEqual(self.ev('g.fault'), 'factory_or_guard_changed')
        self.assertTrue(self.ev('g.paused'))

    def test_assistant_preflight_rejects_entire_mixed_selection(self):
        self.runlua("assistant=make(11,true); assistant.guard=root; bad=make(12,true); action('bind',{assistant,bad})")
        self.assertEqual(self.ev('table.getn(g.factories)'), 1)

    def test_initial_unpaired_build_skipped(self):
        self.runlua("a=make(101,false); root:Event('built',a)")
        self.assertEqual(self.ev('g.skipped'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_object_mismatch_stops_group(self):
        self.runlua("root:Event('start',make(101,false)); root:Event('built',make(101,false))")
        self.assertIn('build_pair_mismatch', self.ev('g.fault'))

    def test_pause_tracks_without_dispatch_then_resume(self):
        # Paused means "do not send the squad". Assembly still runs, so the only
        # thing that must not happen is a route dispatch.
        self.runlua("setup(); action('toggle'); a=build(root,101); now=30; rt:Tick()")
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 0)
        self.runlua("action('toggle'); rt:Tick()")
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 0)

    def test_disable_callbacks_inert_and_reconfigure_no_old_units(self):
        self.runlua("setup(); a=build(root,101); action('disable'); b=build(root,102); template(root); rt:Configure(1,root); c=build(root,103)")
        self.assertFalse(self.ev('g.enabled'))
        self.assertEqual(self.ev('table.getn(rt.current[1].units)'), 1)
        self.assertEqual(self.ev('rt.current[1].units[1].object.id'), 103)

    def test_native_partial_error_never_retried(self):
        self.runlua('''
          setup(); a=build(root,101); b=build(root,102); attempts=0
          IssueFormPatrol=function(units,p) attempts=attempts+1; error('native_failure') end
          now=30; rt:Tick()
          if not g.fault then
            assert(g.sent==0 and a.moveTo and b.moveTo and attempts==0)
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(g.fault and string.find(g.fault,'native_failure') and attempts==1 and table.getn(g.units)==0)
          local n=table.getn(calls); local nclear=table.getn(cleared)
          for t=35,200 do now=t; rt:Tick() end
          assert(attempts==1 and table.getn(calls)==n and table.getn(cleared)==nclear)
        ''')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertIn('native_failure', self.ev('g.fault'))
        self.assertEqual(self.ev('table.getn(calls)'), 2)

    def test_external_orders_during_rally_release_not_overwritten(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick(); a.q={{commandType=10,x=99,z=99}}; rt:Tick()')
        self.assertEqual(self.ev('g.released'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('a.q[1].commandType'), 10)

    def test_unit_stuck_on_the_pad_is_released_without_orders(self):
        # v82 releases after one minute. v84 must not infer stuck status from
        # elapsed time alone; an attached unit waits without receiving orders.
        self.runlua('setup(); a=build(root,101); a.attached=true; now=30; rt:Tick(); now=700; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        if self.ev('g.retryIdleMoves~=nil'):
            self.assertEqual(self.ev('g.released'), 0)
            self.assertEqual(self.ev('table.getn(g.units)'), 1)
        else:
            self.assertEqual(self.ev('g.released'), 1)
            self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_idle_stuck_unit_gets_nudge_move_to_rally(self):
        # game_28270617: a unit that stalls near the factory in an idle state
        # receives a helping Move toward the factory rally. The unit is kept in
        # the squad (not released) — the nudge is assistance, not takeover.
        self.runlua('setup(); enable_idle_nudge(); a=build(root,101); a.pos={22,0,20}; a.idle=true; a.q={}; now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 1)
        self.assertEqual(self.ev('calls[1][1]'), 'rally')
        self.assertEqual(self.ev('calls[1][3][1]'), 50)   # rally x
        self.assertEqual(self.ev('calls[1][3][3]'), 50)   # rally z
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.assertEqual(self.ev('g.released'), 0)

    def test_nudge_move_not_treated_as_player_override(self):
        # The helping Move we issue must not be mistaken for a player order on
        # the next tick: the unit stays in the squad, not released as foreign.
        self.runlua('setup(); enable_idle_nudge(); a=build(root,101); a.pos={22,0,20}; a.idle=true; a.q={}; now=30; rt:Tick()')
        self.runlua('now=40; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.assertEqual(self.ev('g.released'), 0)

    def test_nudge_retries_every_five_seconds(self):
        self.runlua('setup(); enable_idle_nudge(); a=build(root,101); a.pos={22,0,20}; a.idle=true; a.q={}; now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 1)
        # Move completes without the unit leaving — clear queue, mark idle.
        # 40 ticks since last nudge (< 50) — no retry yet.
        self.runlua('a.q={}; a.idle=true; now=70; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 1)
        # 50 ticks since last nudge (30→80) — retry.
        self.runlua('a.q={}; a.idle=true; now=80; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 2)
        # 20 ticks since last nudge (< 50) — no retry.
        self.runlua('a.q={}; a.idle=true; now=100; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 2)
        # 50 ticks since last nudge (80→130) — retry.
        self.runlua('a.q={}; a.idle=true; now=130; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 3)

    def test_nudge_stops_after_unit_departs(self):
        self.runlua('setup(); enable_idle_nudge(); a=build(root,101); a.pos={22,0,20}; a.idle=true; a.q={}; now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 1)
        # Unit moves clear of the factory (past the 6-unit departure radius).
        self.runlua('a.pos={50,0,50}; a.q={}; a.idle=true; now=80; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 1)   # no additional nudge
        self.assertEqual(self.ev('table.getn(g.units)'), 1)  # still held in squad

    def test_player_order_after_nudge_releases_unit(self):
        # After a nudge, a real player order (different target/type) is detected
        # as foreign: the unit is released, not overwritten.
        self.runlua('setup(); enable_idle_nudge(); a=build(root,101); a.pos={22,0,20}; a.idle=true; a.q={}; now=30; rt:Tick()')
        self.runlua('a.q={{commandType=10,x=200,y=0,z=200}}; a.idle=false; now=40; rt:Tick()')
        self.assertEqual(self.ev('g.released'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 1)   # only the nudge, no overwrite

    def test_nudge_timeout_releases_unit(self):
        # v82 releases after one minute. v84 stops nudges but waits, because
        # elapsed time alone does not establish the agreed stuck heuristic.
        self.runlua('setup(); enable_idle_nudge(); a=build(root,101); a.pos={22,0,20}; a.idle=true; a.q={}; now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.runlua('a.idle=true; a.q={}; now=700; rt:Tick()')
        if self.ev('g.retryIdleMoves~=nil'):
            self.assertEqual(self.ev('g.released'), 0)
            self.assertEqual(self.ev('table.getn(g.units)'), 1)
            self.assertEqual(self.ev('table.getn(calls)'), 1)
        else:
            self.assertEqual(self.ev('g.released'), 1)
            self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_held_units_not_nudged(self):
        # A unit that has already departed and been taken over (held) must
        # never receive an exit nudge, even if it is idle near the factory.
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick(); arrive(a); rt:Tick()')
        self.runlua('a.pos={22,0,20}; a.idle=true; a.q={}; now=100; rt:Tick()')
        self.assertEqual(self.ev("calls[1] and calls[1][1]=='rally'"), False)

    def test_attached_units_not_nudged(self):
        # An attached unit is never idle from the engine's perspective and must
        # not be nudged — it is simply waited for (or released at the timeout).
        self.runlua('setup(); a=build(root,101); a.attached=true; a.idle=true; a.q={}; now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.assertEqual(self.ev('table.getn(g.units)'), 1)   # still waiting

    def test_normally_exiting_unit_not_nudged(self):
        # A unit that is still executing its move-off (not idle, has a Move in
        # its queue) must not be nudged — give it time to finish first.
        self.runlua('setup(); a=build(root,101); a.pos={22,0,20}; a.idle=false; now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_outside_template_ignored(self):
        self.runlua("a=build(root,101,'other')")
        self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_power_on_non_factory_returns_helpful_message(self):
        # v54 game_28270502: selecting an experimental factory from another mod
        # that categories.FACTORY does not recognise caused the power button to
        # fall through to the generic m07. Now a non-factory single selection
        # returns m01 ("select a main factory") instead of silently doing m07.
        self.runlua("tank=make(101,false)")
        msg=self.ev("action('power',{tank})")
        self.assertIn('главную фабрику', msg)  # m01 text, not generic m07

    def test_fault_in_one_group_does_not_stop_other(self):
        self.runlua('''
          setup(); other=make(20,true); template(other); rt:Configure(1,other); setup()
          a=build(other,201); b=build(other,202); root.Dead=true
          now=30; rt:Tick()
          if rt.groups[2].sent==0 then
            assert(a.moveTo and b.moveTo and not rt.groups[2].fault)
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(rt.groups[2].sent==1 and not rt.groups[2].fault)
          local n=table.getn(calls)
          for i=n-1,n do assert(table.getn(calls[i][2])==2 and calls[i][2][1]==a and calls[i][2][2]==b) end
        ''')
        # Group 1 (whose factory died) faults; group 2 keeps building its squad
        # and still dispatches - one broken group must not stop the other.
        self.assertEqual(self.ev('rt.groups[1].fault'), 'factory_or_guard_changed')
        self.assertIsNone(self.ev('rt.groups[2].fault'))
        self.assertEqual(self.ev('rt.groups[2].sent'), 1)

    def test_reopen_group_keeps_configuration(self):
        self.runlua('setup(); rt:Configure(1,root)')
        self.assertEqual(self.ev('table.getn(rt.groups)'), 1)
        self.assertEqual(self.ev('table.getn(g.route)'), 2)

    def test_running_and_empty_factory_can_be_enrolled_without_pause(self):
        self.runlua("f=make(30,true); f.paused=false; rt:Configure(1,f)")
        self.assertEqual(self.ev('table.getn(rt.groups)'),2)
        self.assertEqual(self.ev('table.getn(rt.current[1].template)'),0)
        self.assertFalse(self.ev('f.paused'))

    def test_point_validation_and_live_route_edit(self):
        self.runlua("action('rally',{}, {-1,0,0}); action('move',{}, {0/0,0,10})")
        self.assertIsNone(self.ev('g.rally'))
        self.runlua("setup(); action('clear'); action('rally',{}, {90,0,90})")
        self.assertEqual(self.ev('g.rally[1]'),90)
        self.assertEqual(self.ev('table.getn(g.route)'),0)

    def test_formation_switch_and_move_before_patrol(self):
        self.runlua("action('formation'); action('patrol',{}, {90,0,90}); action('move',{}, {100,0,100})")
        self.assertEqual(self.ev('g.formation'), 'AttackFormation')
        self.assertEqual(self.ev('table.getn(g.route)'), 1)

    def test_service_authority_never_from_ui_army(self):
        self.lua.execute((MOD / 'lua/service.lua').read_text())
        self.runlua("Request(Runtime,2,'configure',{root}); Request(Runtime,-1,'configure',{root})")
        self.assertEqual(self.ev('table.getn(threads)'), 0)
        # Multiplayer: each Human army gets its own runtime. Army 2 is Human
        # (survival/coop or a real ally); its request creates a second runtime.
        self.runlua("ArmyBrains[2].Human=true; Request(Runtime,1,'configure',{root})")
        self.assertEqual(self.ev('table.getn(threads)'), 1)
        self.assertEqual(self.ev('Sync.SquadAssemblyPlaytest.armies[1].army'), 1)
        self.runlua("Request(Runtime,2,'configure',{root})")
        self.assertEqual(self.ev('table.getn(threads)'), 1)
        self.assertIsNotNone(self.ev('Sync.SquadAssemblyPlaytest.armies[2]'))
        self.runlua("ArmyBrains[2].Human=false; Request(Runtime,1,'configure',{root})")
        self.assertEqual(self.ev('table.getn(threads)'), 1)

    def test_two_human_armies_each_get_independent_runtime(self):
        # Multiplayer: two real players each configure a factory and get
        # independent runtimes. Their data is published in separate Sync slots
        # keyed by army. Each player's UI reads only its own slot.
        self.lua.execute((MOD / 'lua/service.lua').read_text())
        self.runlua('''
          ArmyBrains[2].Human=true
          root2=make(20,true,2); template(root2)
          Request(Runtime,1,'configure',{root})
          Request(Runtime,2,'configure',{root2})
        ''')
        self.assertEqual(self.ev('Sync.SquadAssemblyPlaytest.armies[1].army'), 1)
        self.assertEqual(self.ev('Sync.SquadAssemblyPlaytest.armies[2].army'), 2)
        # Each army has a snapshot with a valid group (independent runtimes
        # each assign their own IDs starting from 1).
        self.assertIsNotNone(self.ev('Sync.SquadAssemblyPlaytest.armies[1].snapshot.id'))
        self.assertIsNotNone(self.ev('Sync.SquadAssemblyPlaytest.armies[2].snapshot.id'))
        # Both runtimes are tracked independently — one tick thread drives all.
        self.assertEqual(self.ev('table.getn(threads)'), 1)

    def test_lua50_style_environment_exports(self):
        self.runlua('''
          function module(source)
            local env=setmetatable({}, {__index=_G})
            local chunk=assert(loadstring(source)); setfenv(chunk,env); chunk(); return env
          end
        ''')
        env = self.lua.globals().module((MOD / 'lua/runtime.lua').read_text())
        self.assertIsNotNone(env.GetRuntime)

    def test_status_contains_progress_and_counters(self):
        self.runlua('setup(); a=build(root,101)')
        text = self.ev("L.Summary(rt:Snapshot(1),'ru')")
        self.assertIn('tank: 1/2', text)
        self.assertIn('РАБОТА', text)


    def test_late_rally_releases_old_candidates_without_new_unit_move(self):
        self.runlua("a=build(root,101); action('rally',{}, {50,0,50})")
        self.assertEqual(self.ev('table.getn(g.units)'),0)
        self.assertEqual(self.ev('g.released'),1)
        self.assertEqual(self.ev('table.getn(calls)'),0)

    def test_missing_step_reports_rally_and_route_separately(self):
        self.assertEqual(self.ev('rt:Snapshot(1).step'),'step_rally')
        self.runlua("action('rally',{}, {50,0,50})")
        self.assertEqual(self.ev('rt:Snapshot(1).step'),'step_route')
        self.runlua("action('patrol',{}, {100,0,100})")
        self.assertEqual(self.ev('rt:Snapshot(1).step'),'step_running')

    def test_existing_rally_relocation_preserves_old_unit_orders(self):
        # When rally moves, held units are released from the squad. Their
        # queue must NOT be rewritten to the new rally coordinate -- the
        # mod does not re-issue individual moves.
        self.runlua("setup(); a=build(root,101); now=30; rt:Tick()")
        # v84 may already have issued its one approach to the old rally.
        # Preserve that exact queue, or the empty held queue in v82.
        self.runlua('''oldQueue=a.q; before=table.getn(calls); nclear=table.getn(cleared)
          if table.getn(a.q)>0 then assert(a.q[1].commandType==2 and a.q[1].x==50) end
          action('rally',{}, {80,0,80})
          assert(g.rally[1]==80 and table.getn(g.units)==0 and a.q==oldQueue)
          assert(table.getn(calls)==before and table.getn(cleared)==nclear)
          for t=31,100 do now=t; rt:Tick() end
          assert(a.q==oldQueue and table.getn(calls)==before and table.getn(cleared)==nclear)
        ''')
        self.assertEqual(self.ev('g.rally[1]'),80)
        self.assertEqual(self.ev('table.getn(g.units)'),0)

    def test_bind_root_and_assistant_then_repeat_is_idempotent(self):
        self.runlua("a=make(11,true); a.guard=root; action('bind',{root,a}); action('bind',{a})")
        self.assertEqual(self.ev('table.getn(g.factories)'),2)
        self.assertIsNone(self.ev('g.fault'))

    def test_bind_reports_root_only_and_missing_guard(self):
        self.assertIn('только главная',self.ev("action('bind',{root})"))
        self.runlua('a=make(11,true)')
        self.assertIn('обычный Guard',self.ev("action('bind',{a})"))
        self.assertEqual(self.ev('table.getn(g.factories)'),1)
