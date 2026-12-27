"""v138: the "Control" switch -- take tracked units back, or leave them alone.

Owner's decision (2026-12-26): ON (default) lets the mod take a unit it already
tracks out of any situation -- attack, move, anything -- because the squad must
end up complete, at its places and unoccupied, and only then receive the
standard patrol route. OFF does not fight the player or the engine: the unit
leaves the squad as before, and is adopted again once it stands idle at the
rally. The switch is army-wide, green = ON, red = OFF.

The world is a mock: it checks the mod's decisions, not the engine.
"""
from pathlib import Path
from unittest.mock import patch
import unittest

import test_playtest_integration as integration
import test_playtest_runtime as fixture
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD138 = ROOT / 'experiments/rally-138/PlatoonSquadGenerator'

FACTORY = '''
  root.q={}; root.paused=false; root.PSGNativeRepeat=false
  native=0; orders={}; built={}
  function root:GetNumBuildOrders() return native end
  function IsCommandDone() return true end
  function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); native=native+n end
  function build(x,z,q)
    native=math.max(0,native-1)
    local u=produce(root,'tank',x,z); u.q=q or {}; table.insert(built,u); return u
  end
  function patrol() return {{commandType=16,x=100,y=0,z=100},{commandType=16,x=120,y=0,z=120}} end
  function run(n) for i=1,n do step(10); arriveOrders() end end
  function tracked(u) for _,e in ipairs(g.units) do if e.object==u then return e end end end
  function trackedCount() return table.getn(g.units) end
  -- An order the player gave: Move or Attack.
  function playerMove(u,x,z) u.q={{commandType=2,x=x or 300,y=0,z=z or 300}} end
  function playerAttack(u) u.q={{commandType=10,target={}}} end
  function patrolIssued()
    local n=0
    for _,c in ipairs(calls) do if c[1]=='patrol' then n=n+1 end end
    return n
  end
  plan('tank',10)
  assert(rt:Action(1,'production_enable',{},nil,{groupId=g.id,expectedRevision=g.revision,nativeRepeat=false}).key
    =='production_started')
  g.retryIdleMoves=true
'''

# Four of the ten planned units: the squad stays incomplete, so nothing is
# dispatched and the tracked units can be observed.
PARTIAL = '''
  step(10); assert(native==10,'the mod orders the squad')
  for i=1,4 do build(60,40,patrol()) end
  run(40)
  assert(trackedCount()==4,trackedCount())
  assert(g.sent==0,'the squad was dispatched with 4 of 10: '..g.sent)
'''

# The remaining six complete the squad, which is then dispatched.
REST = '''
  for i=5,10 do build(60,40,patrol()) end
  run(60)
'''


class RuntimeBase(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua

    def boot(self):
        old, v127.MOD127 = v127.MOD127, MOD138
        try:
            v127.boot(self)
        finally:
            v127.MOD127 = old
        self.runlua(FACTORY)


class ControlOnTests(RuntimeBase):
    def setUp(self):
        self.boot()

    def test_control_is_on_by_default(self):
        self.runlua('''
          assert(rt:ControlEnabled()==true)
          local s=rt:Snapshot(1,g.id)
          assert(s.controlOn==true and s.controlRevision==0,tostring(s.controlOn))
        ''')

    def test_a_player_move_is_taken_back(self):
        self.runlua(PARTIAL + '''
          u=built[1]; playerMove(u); step(10)
          assert(tracked(u)~=nil,'the unit left the squad')
          assert(table.getn(u.q)==0,'the foreign queue was not cleared')
          assert(logHas('event=control_taken'),'no takeover line')
          run(100)
          local e=tracked(u); assert(e and e.staged,'the unit did not return to its place')
        ''')

    def test_an_attack_is_taken_back(self):
        self.runlua(PARTIAL + '''
          u=built[2]; playerAttack(u); step(10)
          assert(tracked(u)~=nil,'the unit left the squad')
          assert(logHas('was=type=10'),'the observed command is not in the log')
          run(100)
          assert(tracked(u).staged,'the unit did not return to its place')
        ''')

    def test_the_takeover_names_its_source(self):
        self.runlua(PARTIAL + '''
          u=built[3]; playerAttack(u); step(10)
          assert(logHas('source=foreign_queue'),'source missing')
          assert(logCount('event=control_taken')==1,logCount('event=control_taken'))
        ''')

    def test_the_squad_receives_the_standard_patrol_after_a_takeover(self):
        self.runlua(PARTIAL + '''
          u=built[1]; playerAttack(u); step(10)
          assert(tracked(u)~=nil,'the unit left the squad')
        ''')
        self.runlua(REST)
        self.runlua('''
          while g.sent==0 and now<3000 do step(10); arriveOrders() end
          assert(g.sent==1,'the squad was not dispatched: '..g.sent)
          assert(patrolIssued()>0,'the standard patrol command was not issued')
          assert(not tracked(u),'the dispatched unit is still in the buffer')
          local last
          for _,c in ipairs(calls) do if c[1]=='patrol' then last=c end end
          local found=false
          for _,v in ipairs(last[2]) do if rawequal(v,u) then found=true end end
          assert(found,'the taken unit is not in the patrol command')
        ''')

    def test_our_own_staging_is_not_a_takeover(self):
        """Control ON reacts to foreign orders, not to the mod's own moves."""
        self.runlua(PARTIAL + '''
          run(100)
          assert(logCount('event=control_taken')==0,logCount('event=control_taken'))
          assert(trackedCount()==4,'units were lost: '..trackedCount())
        ''')

    def test_a_released_unit_is_taken_back_when_control_returns(self):
        self.runlua('''
          rt:Action(1,'control_set',{},nil,{expectedControlRevision=0,value=false})
        ''' + PARTIAL + '''
          u=built[2]; playerMove(u); step(10)
          assert(not tracked(u),'Control OFF took the unit back')
          rt:Action(1,'control_set',{},nil,{expectedControlRevision=1,value=true})
          -- ON does not adopt on its own; the registry is dropped instead.
          assert(g.releasedUnits==nil,'the registry survived')
        ''')


class ControlOffTests(RuntimeBase):
    def setUp(self):
        self.boot()
        self.runlua('''
          local r=rt:Action(1,'control_set',{},nil,{expectedControlRevision=0,value=false})
          assert(r.key=='control_off',tostring(r.key))
        ''')

    def test_off_releases_the_unit_and_remembers_it(self):
        self.runlua(PARTIAL + '''
          u=built[1]; playerMove(u); step(10)
          assert(not tracked(u),'the unit stayed in the squad')
          assert(logHas('event=manual_or_foreign_release'),'no release line')
          local list=g.releasedUnits
          assert(type(list)=='table' and table.getn(list)==1,'not remembered: '..tostring(list))
        ''')

    def test_the_unit_is_adopted_again_when_it_stands_idle_at_the_rally(self):
        self.runlua(PARTIAL + '''
          u=built[1]; playerMove(u); step(10)
          assert(not tracked(u))
          -- The player lets it go; it stands at the rally with nothing queued.
          u.q={}; u.pos={g.rally[1],0,g.rally[3]}
          run(50)
          assert(tracked(u)~=nil,'the unit was not adopted again')
          assert(logHas('event=control_readopted'),'no adoption line')
          assert(not g.production.blocked,'the release block stayed: '..tostring(g.production.blocked))
        ''')

    def test_a_busy_unit_is_not_adopted(self):
        self.runlua(PARTIAL + '''
          u=built[2]; playerMove(u); step(10)
          u.pos={g.rally[1],0,g.rally[3]}
          run(80)
          assert(tracked(u)==nil,'a unit with its own order was adopted')
          assert(logCount('event=control_readopted')==0)
        ''')

    def test_the_memory_expires(self):
        self.runlua(PARTIAL + '''
          u=built[3]; playerMove(u); step(10)
          -- Older than the memory window: the mod does not steal it back.
          g.releasedUnits[1].tick=now-1000
          u.q={}; u.pos={g.rally[1],0,g.rally[3]}
          run(50)
          assert(tracked(u)==nil,'an expired entry was adopted')
          assert(g.releasedUnits==nil,'the expired entry was kept')
        ''')

    def test_the_switch_back_on_forgets_the_registry(self):
        self.runlua(PARTIAL + '''
          u=built[4]; playerMove(u); step(10)
          assert(g.releasedUnits~=nil)
          local r=rt:Action(1,'control_set',{},nil,{expectedControlRevision=1,value=true})
          assert(r.key=='control_on',tostring(r.key))
          assert(g.releasedUnits==nil,'the registry survived')
          assert(rt:ControlEnabled()==true)
        ''')


class InfluenceTests(RuntimeBase):
    """Control and Influence are two different decisions, not two degrees of one.

    Influence decides what the mod may order and claim while assembling; Control
    decides the fate of an already tracked unit that got an order. The only place
    they meet is red influence, which promises not to clear a player's queue at
    assembly -- Control ON still takes that unit back, as its hover says.
    """

    def setUp(self):
        self.boot()

    def red(self):
        self.runlua('''
          local r=rt:Action(1,'influence_set',{},nil,{expectedInfluenceRevision=0,mode='red'})
          assert(r.key=='influence_red',tostring(r.key))
        ''')

    def test_on_still_takes_the_unit_back_in_red_influence(self):
        self.red()
        self.runlua(PARTIAL + '''
          u=built[1]; playerAttack(u); step(10)
          assert(tracked(u)~=nil,'red influence kept the foreign order')
          assert(logHas('event=control_taken') and logHas('source=foreign_queue'),'no takeover line')
          run(100)
          assert(tracked(u).staged,'the unit did not return to its place')
        ''')

    def test_off_leaves_the_unit_alone_in_red_influence(self):
        self.red()
        self.runlua('''
          local r=rt:Action(1,'control_set',{},nil,{expectedControlRevision=0,value=false})
          assert(r.key=='control_off',tostring(r.key))
        ''')
        self.runlua(PARTIAL + '''
          u=built[2]; playerAttack(u); step(10)
          assert(tracked(u)==nil,'Control OFF took the unit back')
          assert(g.releasedUnits~=nil,'the unit was not remembered')
        ''')

    def test_influence_does_not_change_the_tracked_unit(self):
        """A green->red change alone must not release or adopt anybody."""
        self.runlua(PARTIAL)
        self.red()
        self.runlua('''
          assert(trackedCount()==4,'units changed with the influence mode')
          assert(logCount('event=control_taken')==0,'influence acted as Control')
        ''')


class SwitchTests(RuntimeBase):
    def setUp(self):
        self.boot()

    def test_the_revision_guards_the_press(self):
        self.runlua('''
          rt:Action(1,'control_set',{},nil,{expectedControlRevision=0,value=false})
          local r=rt:Action(1,'control_set',{},nil,{expectedControlRevision=0,value=true})
          assert(r.key=='control_revision_conflict',tostring(r.key))
          r=rt:Action(1,'control_set',{},nil,{expectedControlRevision=1,value=true})
          assert(r.key=='control_on',tostring(r.key))
          assert(rt.controlRevision==2,'revision='..tostring(rt.controlRevision))
        ''')

    def test_toggle_flips_the_switch(self):
        self.runlua('''
          local r=rt:Action(1,'control_toggle',{},nil,{expectedControlRevision=0})
          assert(r.key=='control_off' and rt:ControlEnabled()==false,tostring(r.key))
          r=rt:Action(1,'control_toggle',{},nil,{expectedControlRevision=1})
          assert(r.key=='control_on' and rt:ControlEnabled()==true,tostring(r.key))
        ''')

    def test_a_value_that_is_not_a_boolean_is_refused(self):
        self.runlua('''
          for _,bad in ipairs({'off',0,1.5}) do
            local r=rt:Action(1,'control_set',{},nil,{expectedControlRevision=rt.controlRevision,value=bad})
            assert(r.key=='invalid_control',tostring(bad)..' -> '..tostring(r.key))
          end
        ''')

    def test_the_snapshot_carries_the_switch_for_every_group_row(self):
        self.runlua('''
          rt:Action(1,'control_set',{},nil,{expectedControlRevision=0,value=false})
          local s=rt:Snapshot(1,g.id)
          assert(s.controlOn==false and s.controlRevision==1,tostring(s.controlOn))
          assert(rt:ControlEnabled()==false)
        ''')


class PanelTests(unittest.TestCase):
    """Maui is mocked; the native layout still needs a game check."""

    runlua = integration.PlaytestUITests.runlua

    def setUp(self):
        with patch.object(integration, 'MOD', MOD138):
            integration.PlaytestUITests.setUp(self)

    def test_five_switches_share_one_row(self):
        """68 px each at 4/72/140/208/276: one pitch, no gap, no overlap.

        Maui scales the coordinates, so the test compares the switches with each
        other: it looks for the longest unbroken run with pitch == width and
        expects exactly five members, the last being Control.
        """
        self.runlua('''
          local names={}
          for _,key in ipairs({'production_toggle','idle_retry_toggle','run_cycle','influence_toggle','control_toggle'}) do
            names[localization.Text(key,nil,'ru')]=key
          end
          local ctrl=buttons[localization.Text('control_toggle',nil,'ru')]
          assert(ctrl,'no control switch')
          local top,width=ctrl.Top(),ctrl.Width()
          assert(width>0,'no width')
          local row={}
          for _,c in ipairs(controls) do
            if c.label and c.label.text and names[c.label.text] and c.Top()==top and c.Width()==width then
              table.insert(row,c)
            end
          end
          table.sort(row,function(a,b) return a.Left()<b.Left() end)
          -- Maui rounds each x separately, so a 68 px pitch may become 54 or 55.
          local function pitched(a,b) return math.abs(b.Left()-a.Left()-width)<=1 end
          local bestFrom,bestLen=1,0
          local from=1
          for i=2,table.getn(row)+1 do
            if i>table.getn(row) or not pitched(row[i-1],row[i]) then
              if i-from>bestLen then bestFrom,bestLen=from,i-from end
              from=i
            end
          end
          assert(bestLen==5,'the row run is '..bestLen..' long')
          local last=row[bestFrom+bestLen-1]
          assert(last==ctrl,'Control is not the fifth switch')
          assert(row[bestFrom].label.text==localization.Text('production_toggle',nil,'ru'),'the row does not start with Production')
        ''')

    def test_the_control_switch_is_green_on_and_red_off(self):
        self.runlua('''
          local b=buttons[localization.Text('control_toggle',nil,'ru')]
          Update({army=1,groups={},snapshot={id=1,state='running',plans={},items={},route={},catalogue={},
            influenceMode='green',influenceRevision=0,controlOn=true,controlRevision=0}})
          assert(b.label.color=='ff8df0aa',tostring(b.label.color))
          Update({army=1,groups={},snapshot={id=1,state='running',plans={},items={},route={},catalogue={},
            influenceMode='green',influenceRevision=0,controlOn=false,controlRevision=1}})
          assert(b.label.color=='ffff8a80',tostring(b.label.color))
        ''')

    def test_the_switch_is_grey_when_nothing_is_known(self):
        self.runlua('''
          local b=buttons[localization.Text('control_toggle',nil,'ru')]
          Update({army=1,groups={},snapshot={id=1,state='none',plans={},items={},route={},catalogue={},
            influenceMode='green',influenceRevision=0,controlOn=false,controlRevision=0}})
          -- A snapshot without a mode must not claim the switch is off.
          Update({army=1,groups={},snapshot={id=1,state='running',plans={},items={},route={},catalogue={},
            influenceMode='green',influenceRevision=0}})
          assert(b.label.color=='ffb5bdc4',tostring(b.label.color))
          assert(localization.Text('control_toggle',nil,'ru')==b.label.text and not string.find(b.label.text,'control',1,true))
        ''')

    def test_the_press_sends_the_next_value_and_its_revision(self):
        self.runlua('''
          local b=buttons[localization.Text('control_toggle',nil,'ru')]
          Update({army=1,groups={},snapshot={id=1,revision=5,state='running',plans={},items={},route={},catalogue={},
            influenceMode='green',influenceRevision=0,controlOn=true,controlRevision=3}})
          b:OnClick()
          assert(table.getn(sent)==1,'presses: '..table.getn(sent))
          local a=sent[1].Args
          assert(a.action=='control_set' and a.value==false and a.expectedControlRevision==3,
            tostring(a.action)..' '..tostring(a.value)..' '..tostring(a.expectedControlRevision))
          assert(a.groupId==1 and a.expectedRevision==5,'the group address is missing')
        ''')

    def test_a_second_press_waits_for_the_reply(self):
        self.runlua('''
          local b=buttons[localization.Text('control_toggle',nil,'ru')]
          Update({army=1,groups={},snapshot={id=1,revision=5,state='running',plans={},items={},route={},catalogue={},
            influenceMode='green',influenceRevision=0,controlOn=true,controlRevision=3}})
          b:OnClick(); b:OnClick()
          assert(table.getn(sent)==1,'a double press sent two changes')
          overlay:OnFrame(6)
          b:OnClick()
          assert(table.getn(sent)==2,'the switch stayed locked')
        ''')

    def test_the_reply_moves_the_switch(self):
        self.runlua('''
          local b=buttons[localization.Text('control_toggle',nil,'ru')]
          Update({army=1,groups={},snapshot={id=1,revision=5,state='running',plans={},items={},route={},catalogue={},
            influenceMode='green',influenceRevision=0,controlOn=true,controlRevision=3}})
          b:OnClick()
          local id=sent[1].Args.requestId
          Update({army=1,groups={},snapshot={id=1,revision=6,state='running',plans={},items={},route={},catalogue={},
            influenceMode='green',influenceRevision=0,controlOn=false,controlRevision=4,
            controlReply={requestId=id,key='control_off'}}})
          assert(b.label.color=='ffff8a80',tostring(b.label.color))
        ''')


if __name__ == '__main__':
    unittest.main()
