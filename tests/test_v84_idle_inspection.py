"""Read-only candidate inspection; mock queries do not establish claim rights."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class IdleInspectionTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        # The fixture may itself load v84 under substitution: use a fresh scenario.
        self.lua.execute('ScenarioInfo={size={512,512}}')
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          rt:Configure(1,root); g=rt.current[1]; setup()
          a=build(root,101); a.pos={50,0,50}
          g.units[1].phase='held'; g.units[1].staged=true; g.units[1].departed=true
          now=10; rt:UpdateRallyScan(g)
          assert(g.rallyScan and g.rallyScan.radius==5)
          candidate=make(200,false); candidate.idle=true; candidate.pos={53,0,50}
          function inspect() return rt:InspectIdleCandidates(g) end
          objects={candidate}; queries=0
          function GetUnitsInRect(x1,z1,x2,z2)
            queries=queries+1; assert(x1==45 and z1==45 and x2==55 and z2==55)
            return objects
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_inspects_only_and_does_not_take_over(self):
        self.runlua('''
          local s=inspect(); assert(s.status=='observed' and s.possible==1 and queries==1)
          assert(table.getn(g.units)==1 and g.units[1].object==a)
          assert(table.getn(candidate.q)==0 and table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_filters_other_ownership_orders_state_type_and_circle(self):
        self.runlua('''
          local function none() local s=inspect(); assert(s.status=='observed' and s.possible==0) end
          candidate.army=2; none(); candidate.army=1
          candidate.q={{commandType=2,x=1,z=1}}; none(); candidate.q={}
          candidate.idle=false; none(); candidate.idle=true
          candidate.attached=true; none(); candidate.attached=false
          candidate.fraction=0.9; none(); candidate.fraction=1
          candidate.bp='scout'; none(); candidate.bp='tank'
          candidate.mobile=false; none(); candidate.mobile=true
          candidate.factory=true; none(); candidate.factory=false
          candidate.pos={55,0,55}; none(); candidate.pos={55,0,50}
          assert(inspect().possible==1)
        ''')

    def test_local_membership_and_overlap_exclude_or_fail_closed(self):
        self.runlua('''
          other=make(20,true); other.rally={80,0,80}; template(other)
          rt:Configure(1,other); g2=rt.current[1]
          g2.units={{object=candidate,blueprint='tank'}}
          assert(inspect().possible==0)
          g2.units={}; assert(inspect().status=='unknown')
          g2.rally={53,0,50}; g2.rallyScan={x=53,z=50,radius=5}
          assert(inspect().possible==0)
          g2.rally={80,0,80}; g2.rallyScan={x=80,z=80,radius=5}
          assert(inspect().possible==1)
          g2.enabled=false; g2.rallyScan=nil; assert(inspect().possible==1)
        ''')

    def test_another_runtime_membership_production_and_scan_are_respected(self):
        self.runlua('''
          local rt2=Runtime.New(); local f=make(20,true); template(f)
          rt2:Configure(1,f); local other=rt2.current[1]
          other.rally={80,0,80}; other.rallyScan={x=80,z=80,radius=5}
          other.units={{object=candidate,blueprint='tank'}}
          assert(inspect().possible==0)
          other.units={}; other.production={active={[candidate]='tank'}}
          assert(inspect().possible==0)
          other.production.active={}; other.factories[1].pending=candidate
          assert(inspect().possible==0); other.factories[1].pending=nil
          other.rally={53,0,50}; other.rallyScan={x=53,z=50,radius=5}
          assert(inspect().possible==0)
          other.rallyScan=nil; assert(inspect().status=='unknown')
          other.rally={80,0,80}; other.rallyScan={x=80,z=80,radius=5}
          assert(inspect().possible==1)
          rt2:Action(1,'disable',{},nil,{groupId=other.id})
          assert(inspect().possible==1)
        ''')

    def test_dispatched_units_and_partial_native_failure_are_quarantined(self):
        self.runlua('''
          local rt2=Runtime.New(); local f=make(20,true)
          f.q={{commandType=7,blueprintId='tank'}}; rt2:Configure(1,f)
          local other=rt2.current[1]
          rt2:Action(1,'rally',{}, {53,0,50},{groupId=other.id})
          rt2:Action(1,'move',{}, {100,0,100},{groupId=other.id})
          other.units={{object=candidate,blueprint='tank',producer=f,phase='held',
              staged=true,commanded=true,departed=true,tick=0}}
          local get=GetUnitsInRect; function GetUnitsInRect() return nil end
          rt2:TickGroup(other); assert(other.sent==1 and table.getn(other.units)==0)
          candidate.q={}; candidate.pos={53,0,50}; candidate.idle=true
          GetUnitsInRect=get; rt2:Action(1,'disable',{},nil,{groupId=other.id})
          assert(inspect().possible==0) -- even after commands disappear and group is disabled

          local rt3=Runtime.New(); local f3=make(30,true)
          f3.q={{commandType=7,blueprintId='tank'}}; rt3:Configure(1,f3)
          local third=rt3.current[1]; local fail=make(300,false)
          fail.idle=true; fail.pos={53,0,50}
          rt3:Action(1,'rally',{}, {53,0,50},{groupId=third.id})
          rt3:Action(1,'move',{}, {100,0,100},{groupId=third.id})
          third.units={{object=fail,blueprint='tank',producer=f3,phase='held',
              staged=true,commanded=true,departed=true,tick=0}}
          local oldClear=IssueClearCommands
          function GetUnitsInRect() return nil end
          function IssueClearCommands() error('possibly partial') end
          local ok=pcall(function() rt3:TickGroup(third) end); assert(not ok)
          IssueClearCommands=oldClear; GetUnitsInRect=get
          rt3:Action(1,'disable',{},nil,{groupId=third.id})
          objects={fail}; assert(inspect().possible==0)
        ''')

    def test_registry_capacity_latches_fail_closed_even_after_unregister(self):
        source = RUNTIME.read_text(encoding='utf-8').replace(
            'local IDLE_MAX_GROUPS,IDLE_MAX_DEPARTURES=1024,8192',
            'local IDLE_MAX_GROUPS,IDLE_MAX_DEPARTURES=1,8192')
        self.lua.globals().LimitedRuntime = self.lua.execute(source)
        self.runlua('''
          -- This capacity test uses a separate scenario; another module in the
          -- same scenario is intentionally rejected by the lifecycle gate.
          ScenarioInfo={size={512,512}}
          local r=LimitedRuntime.New(); local f=make(400,true); template(f)
          r:Configure(1,f); local first=r.current[1]; first.rally={50,0,50}
          first.rallyScan={x=50,z=50,radius=5}
          assert(r:InspectIdleCandidates(first).status=='observed')
          local r2=LimitedRuntime.New(); local f2=make(401,true); template(f2)
          r2:Configure(1,f2)
          assert(r:InspectIdleCandidates(first).status=='registry_unavailable')
          local second=r2.current[1]
          r2:Action(1,'disable',{},nil,{groupId=second.id})
          assert(r:InspectIdleCandidates(first).status=='registry_unavailable')
        ''')

    def test_missing_and_surplus_are_limited_by_blueprint_quota(self):
        self.runlua('''
          extra=make(201,false); extra.pos={52,0,50}; extra.idle=true
          objects={candidate,extra,a}; assert(inspect().possible==1)
          g.units[2]={object=extra,blueprint='tank'}
          local s=inspect(); assert(s.status=='no_deficit' and s.possible==0)
        ''')

    def test_unavailable_crowded_malformed_and_uncertain_are_not_empty(self):
        self.runlua('''
          function GetUnitsInRect() error('query failed') end; assert(inspect().status=='unknown')
          function GetUnitsInRect() return 'bad' end; assert(inspect().status=='unknown')
          function GetUnitsInRect() local r={}; for i=1,257 do r[i]=candidate end; return r end
          assert(inspect().status=='crowded')
          function GetUnitsInRect() return {candidate,candidate} end; assert(inspect().status=='unknown')
          function GetUnitsInRect() return {candidate,invalid=candidate} end; assert(inspect().status=='unknown')
          function GetUnitsInRect() return {candidate} end
          function candidate:GetCommandQueue() error('unavailable') end; assert(inspect().status=='unknown')
          function candidate:GetCommandQueue() return {} end
          candidate.pos={0/0,0,0}; assert(inspect().status=='unknown')
        ''')

    def test_nil_query_and_no_automatic_scan(self):
        self.runlua('''
          function GetUnitsInRect() queries=queries+1; return nil end
          assert(inspect().status=='unknown')
          queries=0; rt:UpdateRallyScan(g); assert(queries==0)
          g.rallyScan=nil; assert(inspect().status=='unavailable' and queries==0)
        ''')


if __name__ == '__main__': unittest.main()
