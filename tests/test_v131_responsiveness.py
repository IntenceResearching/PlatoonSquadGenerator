"""v131, block A3: the panel hears about a change at once.

Mock sim and mock Maui. The cost of the pass in the real game is read from [PSG_PERF] only.
"""
from pathlib import Path
from unittest.mock import patch
import unittest

import test_playtest_integration as integration
import test_playtest_runtime as fixture
import test_v108_perf as v108
import test_v131_succession as model

ROOT = Path(__file__).resolve().parents[1]
MOD131 = ROOT / 'experiments/rally-131/PlatoonSquadGenerator'


class ServedAtOnceTests(model.Base):
    """The round of one group per second stays; a group with a change does not wait for it."""

    MANY = """
      list={}
      for i=1,12 do
        local f=fac(1000+i,40+40*i,200,3); local x=group(f,'t3',5); x.nr=i; list[i]=x
      end
      run(30); order={}
      for _,kind in ipairs({'ProductionTick','DiscoverHelpers'}) do
        local real=rt[kind]
        rt[kind]=function(self,x) table.insert(order,{kind=kind,g=x,at=now}); return real(self,x) end
      end
      function served(kind,x,from)
        for _,o in ipairs(order) do if o.kind==kind and o.g==x and o.at>from then return o.at-from end end
      end
      function perPass(kind)
        local seen,most={},0
        for _,o in ipairs(order) do if o.kind==kind then
          local key=o.at..'/'..o.g.nr; assert(not seen[key],'twice in one pass: '..key); seen[key]=true
          seen[o.at]=(seen[o.at] or 0)+1; most=math.max(most,seen[o.at])
        end end
        return most
      end
    """

    def test_production_of_a_changed_group_does_not_wait_for_its_turn(self):
        self.runlua(self.MANY + """
          for _,x in ipairs(list) do
            enable(x); local from=now; run(1)
            assert(served('ProductionTick',x,from)==10,'enabled group '..x.nr..' '..tostring(served('ProductionTick',x,from)))
          end
          run(40)
          for _,x in ipairs(list) do
            local from=now; local r=sent(x,'plans_save',{plans={{items={{blueprint='t3',count=4}},repeats=1}}})
            assert(r=='plans_saved' or r=='plans_pending',r); run(1)
            assert(served('ProductionTick',x,from)==10,'group '..x.nr..' '..tostring(served('ProductionTick',x,from)))
          end
          assert(perPass('ProductionTick')<=4)
        """)

    def test_a_finished_unit_and_a_departed_squad_count_as_changes(self):
        self.runlua(self.MANY + """
          for _,x in ipairs(list) do enable(x) end; run(40)
          for _,x in ipairs(list) do
            begin(x.root); run(14); local units,from=table.getn(x.units),now
            assert(finish(x.root)); run(1)
            assert(table.getn(x.units)==units+1 and served('ProductionTick',x,from)==10,'group '..x.nr)
          end
        """)

    def test_everyone_changes_at_once_and_nobody_starves(self):
        self.runlua(self.MANY + """
          for _,x in ipairs(list) do enable(x) end; run(40); order={}; local from=now
          for i=1,30 do for _,x in ipairs(list) do rt:Touch(x) end; run(1) end
          assert(perPass('ProductionTick')==4 and perPass('DiscoverHelpers')==4)
          for _,x in ipairs(list) do
            local last=from
            for _,o in ipairs(order) do if o.kind=='ProductionTick' and o.g==x then assert(o.at-last<=60,'group '..x.nr..' waited '..(o.at-last)); last=o.at end end
            assert(now-last<=60)
          end
        """)

    def test_twenty_helpers_are_read_in_two_neighbouring_passes(self):
        self.runlua(self.MANY + """
          local x=list[4]; for i=1,20 do local h=fac(2100+i,200,300+5*i,3); h.guard=x.root end
          order={}; local from=now; rt:Touch(x); run(3)
          local at={}; for _,o in ipairs(order) do if o.kind=='DiscoverHelpers' and o.g==x then table.insert(at,o.at-from) end end
          assert(at[1]==10 and at[2]==20,'passes '..tostring(at[1])..' '..tostring(at[2])); assert(table.getn(x.factories)==21)
          perPass('DiscoverHelpers')
          -- Alone, so that every turn is its own: still once per pass, and the flag does not stay.
          for i,other in ipairs(list) do if other~=x then other.enabled=false end end
          x.guardSnapshot=nil; order={}; rt:Touch(x); run(12); perPass('DiscoverHelpers')
          assert(not x.discoveryTouched or x.discoveryStatus=='scanning')
        """)

    def test_a_click_that_changes_nothing_still_refreshes_the_group(self):
        self.runlua(self.MANY + """
          for _,x in ipairs(list) do enable(x) end; run(60)
          for i=12,1,-1 do -- against the order of the round, or its own turn would come anyway
            local x=list[i]; local from,revision=now,x.revision
            rt:Action(1,'group_open',{},nil,{groupId=x.id}); assert(x.revision==revision); run(1)
            assert(served('ProductionTick',x,from)==10,'group '..x.nr)
          end
        """)

    def test_quiet_groups_still_get_their_turn_and_nothing_more(self):
        self.runlua(self.MANY + """
          for _,x in ipairs(list) do enable(x) end; run(60); order={}; run(24)
          local n={}; for _,o in ipairs(order) do if o.kind=='ProductionTick' then n[o.g.nr]=(n[o.g.nr] or 0)+1 end end
          for i=1,12 do assert(n[i]==2,'group '..i..' '..tostring(n[i])) end
        """)

    def test_an_assist_order_of_the_player_is_seen_in_the_next_pass(self):
        self.runlua(self.MANY + """
          for i=1,12 do
            local x=list[i]; local h=fac(2000+i,40+40*i,260,3); run(1); local from=now
            assert(rt:Action(1,'order_hint',{h},nil,{ids={h.id}})==nil); h.guard=x.root -- the order follows the hint
            run(1); assert(has(x,h),'helper of group '..i); assert(served('DiscoverHelpers',x,from)==10)
          end
          assert(perPass('DiscoverHelpers')<=4)
        """)

    def test_a_hint_about_other_units_costs_nothing(self):
        self.runlua(self.MANY + """
          local tank=make(3000,false); rt:Action(1,'order_hint',{tank},nil,{ids={3000}}); assert(rt.hinted==nil)
          local h=fac(3001,900,200,3); rt:Action(1,'order_hint',{h},nil,{ids={3001}}); assert(rt.hinted); run(5); assert(rt.hinted==nil)
          kill(h); rt.hinted={at=now,list={h}}; run(1)
        """)


class PayloadTests(unittest.TestCase):
    def setUp(self):
        with patch.object(v108, 'MOD', MOD131), patch.object(fixture, 'MOD', MOD131):
            self.case = v108.ServicePublishTests('test_heartbeat_republishes_a_fresh_tick')
            self.case.setUp()
            self.runlua('local New=Runtime.New; Runtime.New=function() rt0=New(); return rt0 end')
            self.case.settle()
        self.runlua("""
          function pass(n) for i=1,n or 1 do now=now+10; assert(coroutine.resume(co)) end; return Sync.SquadAssemblyPlaytest end
          function shared(a,b,path,seen)
            if type(a)~='table' or type(b)~='table' or seen[a] then return end
            seen[a]=true
            if rawequal(a,b) then return path end
            for k,v in pairs(a) do local p=shared(v,b[k],path..'.'..tostring(k),seen); if p then return p end end
          end
        """)

    def runlua(self, text): return self.case.runlua(text)

    def test_the_payload_kept_for_comparison_is_never_changed_later(self):
        # A table of the runtime inside the payload would be equal to itself for ever.
        self.runlua("""
          open=rt0.groups[1]; open.rally={50,0,50}
          rt0:SavePlans(open,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          open.production={enabled=true,status='waiting_queue',issuedCalls=0,issued={},active={},activeProducer={},
            handlelessPending={},issuedAt={}}
          open.rallyScan={x=50,z=50,radius=5,status='searching'}; open.sent=1
          open.route={{action='patrol',position={90,0,90}}}; open.confirmedRoute={{action='patrol',position={90,0,90}}}
          open.nativeObservation={status='ok',entityId=1,observedTick=now,receivedTick=now,route={{action='patrol',position={1,0,1}}}}
          local a=rt0:Snapshot(1); local b=rt0:Snapshot(1); assert(table.getn(a.catalogue)>0 and a.rallySearch and a.nativeRoute)
          assert(not shared(a,b,'snapshot',{}),shared(a,b,'snapshot',{}))
          a,b=rt0:Groups(1),rt0:Groups(1); assert(not shared(a,b,'groups',{}),shared(a,b,'groups',{}))
          a,b=rt0:Counters(1),rt0:Counters(1); assert(not shared(a,b,'counters',{}),shared(a,b,'counters',{}))
        """)

    def test_a_waiting_squad_alone_does_not_republish(self):
        self.runlua("""
          local open=rt0.groups[1]; pass(3)
          local real=rt0.Metrics; rt0.Metrics=function(self,g) local m=real(self,g); m.waitTicks=now; return m end
          pass(1); local from,seen,n=now,Sync.SquadAssemblyPlaytest,0
          for i=1,12 do local p=pass(1); if not rawequal(p,seen) then n=n+1; seen=p end end
          assert(n==4,'only the heartbeat: '..n)
        """)

    def test_a_field_that_goes_away_is_a_change(self):
        self.runlua("""
          local real=rt0.Groups; mark=true
          rt0.Groups=function(self,army) local r=real(self,army); r[1].notice=mark or nil; return r end
          pass(1); pass(1); local p=Sync.SquadAssemblyPlaytest; assert(p.armies[1].groups[1].notice)
          mark=false; assert(not rawequal(pass(1),p),'the removed field waits'); assert(not Sync.SquadAssemblyPlaytest.armies[1].groups[1].notice)
        """)

    def test_a_growing_search_circle_is_a_change(self):
        self.runlua("""
          local open=rt0.groups[1]; open.rally={50,0,50}; open.rallyScan={x=50,z=50,radius=5,status='searching'}
          rt0.RallyScan=nil; pass(1); local p=Sync.SquadAssemblyPlaytest
          local real=rt0.Snapshot
          rt0.Snapshot=function(self,...) local s=real(self,unpack(arg)); s.rallySearch={x=50,z=50,radius=radius,status='searching'}; return s end
          radius=5; pass(1); p=Sync.SquadAssemblyPlaytest; radius=6; assert(not rawequal(pass(1),p))
          assert(Sync.SquadAssemblyPlaytest.armies[1].snapshot.rallySearch.radius==6)
        """)

    def test_every_command_gets_its_own_answer(self):
        self.runlua("""
          local id=rt0.groups[1].id
          Request(Runtime,1,'cycle_list',{},nil,{groupId=id,expectedRevision=rt0.groups[1].revision,value=false,ackId=41})
          Request(Runtime,1,'rally',{},{60,0,60},{groupId=9999,ackId=42})
          local acks=Sync.SquadAssemblyPlaytest.armies[1].acks
          assert(table.getn(acks)==2 and acks[1].id==41 and acks[2].id==42 and acks[2].message.key=='group_unavailable')
          assert(Sync.SquadAssemblyPlaytest.armies[1].requestId==nil,'the open group does not change')
          pass(6); assert(table.getn(Sync.SquadAssemblyPlaytest.armies[1].acks)==0)
          Request(Runtime,1,'order_hint',{},nil,{ackId=43,ids={}}); pass(4)
          assert(table.getn(Sync.SquadAssemblyPlaytest.armies[1].acks)==0)
          for i=1,40 do Request(Runtime,1,'group_open',{},nil,{groupId=id,ackId=100+i}) end
          acks=Sync.SquadAssemblyPlaytest.armies[1].acks; assert(table.getn(acks)==16 and acks[16].id==140)
        """)

    def test_old_answers_with_their_snapshots_leave_the_payload(self):
        self.runlua("""
          local id=rt0.groups[1].id
          Request(Runtime,1,'group_open',{},nil,{groupId=id,requestId=5})
          assert(table.getn(Sync.SquadAssemblyPlaytest.armies[1].replies)==1)
          pass(1); pass(6); assert(table.getn(Sync.SquadAssemblyPlaytest.armies[1].replies)==0)
        """)


class RouteSampleTests(unittest.TestCase):
    runlua = integration.PlaytestUITests.runlua

    def setUp(self):
        with patch.object(integration, 'MOD', MOD131):
            integration.PlaytestUITests.setUp(self)
        self.lua.globals().diagnostics = self.lua.execute((MOD131 / 'lua/route_diagnostics.lua').read_text())

    def test_the_sample_carries_the_clock_of_the_simulation(self):
        self.runlua("""
          diagnostics=GetRouteDiagnostics and GetRouteDiagnostics() or diagnostics
          local function resolve() end
          local function at(tick) return diagnostics.CaptureFactory({entityId=1,tick=tick},1,resolve).observedTick end
          assert(at(500)==500,'without the clock')
          GameTick=function() return 527 end; assert(at(500)==527)
          GameTick=function() return 480 end; assert(at(500)==500,'never older than the snapshot')
          GameTick=function() return 5000 end; assert(at(500)==500,'not believable')
          GameTick=function() return 510.5 end; assert(at(500)==500)
          GameTick=function() error('no session') end; assert(at(500)==500); GameTick=nil
        """)


class ButtonAnswerTests(unittest.TestCase):
    """A pressed button shows that it waits, and only its own answer or 5 seconds end it."""
    runlua = integration.PlaytestUITests.runlua

    WORLD = """
      function snapshot(more)
        local s={id=1,entityId=10,revision=3,state='running',plans={},items={},route={},catalogue={},influenceRevision=0,
          influenceMode='green',production={enabled=false,status='off'},cycleList=true}
        for k,v in pairs(more or {}) do s[k]=v end
        return s
      end
      function world(more,envelope)
        local data={army=1,snapshot=snapshot(more),groups={
          {id=1,revision=3,rootEntityId=10,rootBlueprintId='factory',status='running',assistants=0,squads=1,factories={{entityId=10,role='root'}}},
          {id=2,revision=5,rootEntityId=20,rootBlueprintId='factory',status='running',assistants=0,squads=1,factories={}},
          {id=3,revision=7,rootLost=true,rootEntityId=30,rootBlueprintId='factory',rootTier='T3',status='waiting',
            awaiting={key='rebuild',to='T3',helpers=0,units=7},assistants=0,squads=1,factories={}}}}
        for k,v in pairs(envelope or {}) do data[k]=v end
        Update(data)
      end
      root=selectionFactory(10); other=selectionFactory(20); selected={root}
      function root:IsRepeatQueue() return false end
      ResolveUnits={[10]=root,[20]=other}
      function GetUnitById(id) return ResolveUnits[tonumber(id)] end
      function SelectUnits(units) selected=units end
      function said(text) for _,c in ipairs(controls) do if type(c.text)=='string' and string.find(c.text,text,1,true) then return true end end return false end
      function last() return sent[table.getn(sent)].Args end
      function bar(c) if c.psgWaitBar and not c.psgWaitBar.destroyed then return c.psgWaitBar end end
      -- The panel follows the selection by itself; that is not a click.
      world(); overlay:OnFrame(1); sent={}
    """

    def setUp(self):
        with patch.object(integration, 'MOD', MOD131):
            integration.PlaytestUITests.setUp(self)
        self.runlua(self.WORLD)

    CLICKS = {
        'power': ("buttons['Автоотряды: вкл / выкл']", 'power'),
        'production': ("buttons[localization.Text('production_toggle',nil,'ru')]", 'production_enable'),
        'cycle': ("buttons[localization.Text('cycle_list',nil,'ru')]", 'cycle_list'),
        'influence': ("buttons[localization.Text('influence_toggle',nil,'ru')]", 'influence_cycle'),
        'open': ("row('group_slot_2')", 'group_open'),
        'assign': ("row('group_assign_3')", 'assign_root'),
        'configure': ("buttons[localization.Text('add_group',nil,'ru')]", 'configure'),
    }

    def test_every_command_button_waits_for_its_own_answer(self):
        for name, (button, action) in self.CLICKS.items():
            with self.subTest(name):
                self.setUp()
                self.runlua(f"""
                  local b={button}; assert(b,'no such button'); assert(not bar(b)); b:OnClick()
                  assert(table.getn(sent)==1 and last().action=='{action}' and type(last().ackId)=='number',tostring(last() and last().action))
                  local mine=last().ackId; assert(bar(b),'no sign of the press'); local width=bar(b).Width()
                  overlay:OnFrame(1); assert(bar(b).Width()<width,'the bar shrinks')
                  world(nil,{{acks={{{{id=mine+1000,message={{key='m05'}}}}}}}}); assert(bar(b),'another command was answered')
                  local n=table.getn(sent); b:OnClick(); assert(table.getn(sent)==n,'sent twice')
                  world(nil,{{message={{key='started'}},acks={{{{id=mine,message={{key='started'}}}}}}}}); assert(not bar(b) and not b.psgWaitId)
                """)

    def test_silence_ends_after_five_seconds_with_a_reason(self):
        for name, (button, action) in self.CLICKS.items():
            with self.subTest(name):
                self.setUp()
                self.runlua(f"""
                  local b={button}; b:OnClick(); for i=1,4 do overlay:OnFrame(1.2) end; assert(bar(b))
                  overlay:OnFrame(0.3); assert(not bar(b)); assert(said('Нет ответа игры'),'no reason given')
                  local n=table.getn(sent); overlay:OnFrame(1); b:OnClick(); assert(table.getn(sent)>n,'can be pressed again')
                """)

    def test_a_refusal_frees_the_button_at_once(self):
        # production_enable answered with a key outside the old list kept every toggle locked for 5 s.
        self.runlua("""
          local b=buttons[localization.Text('production_toggle',nil,'ru')]; b:OnClick(); local id=last().ackId
          world(nil,{message={key='pause_unknown'},acks={{id=id,message={key='pause_unknown'}}}}); assert(not bar(b))
          overlay:OnFrame(0.5); local n=table.getn(sent); b:OnClick(); assert(table.getn(sent)==n+1)
        """)

    def test_two_answers_of_one_tick_free_both_buttons(self):
        self.runlua("""
          local a,b=buttons[localization.Text('cycle_list',nil,'ru')],buttons[localization.Text('influence_toggle',nil,'ru')]
          a:OnClick(); local x=last().ackId; b:OnClick(); local y=last().ackId; assert(x~=y and bar(a) and bar(b))
          world(nil,{acks={{id=x},{id=y}}}); assert(not bar(a) and not bar(b))
        """)

    def test_the_same_row_of_another_group_is_not_blocked(self):
        self.runlua("""
          local b=row('group_assign_3'); b:OnClick(); b:OnClick(); assert(table.getn(sent)==1)
          local data={army=1,snapshot=snapshot(),groups={{id=1,revision=3,rootEntityId=10,status='running'},{id=2,revision=5,rootEntityId=20,status='running'},
            {id=9,revision=1,rootLost=true,rootEntityId=90,status='waiting',awaiting={key='rebuild',to='T3',helpers=0,units=7}}}}
          Update(data); b:OnClick(); assert(table.getn(sent)==2 and last().groupId==9)
        """)

    def test_an_answered_opening_does_not_hold_the_panel(self):
        self.runlua("""
          row('group_slot_2'):OnClick(); local id=last().ackId
          world(nil,{message={key='started'},acks={{id=id,message={key='group_unavailable'}}}})
          selected={root}; local n=table.getn(sent); buttons[localization.Text('cycle_list',nil,'ru')]:OnClick(); assert(table.getn(sent)==n+1)
        """)

    def test_the_follow_up_of_a_selection_is_not_a_command_of_the_panel(self):
        self.runlua("""
          selected={other}; overlay:OnFrame(1); assert(last().action=='focus' and last().ackId==nil)
          for i=1,8 do overlay:OnFrame(1) end; assert(not said('Нет ответа игры'))
        """)


if __name__ == '__main__':
    unittest.main()
