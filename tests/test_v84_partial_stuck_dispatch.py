"""Opt-in heuristic and partial dispatch in a simulated Lua environment."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME=Path(__file__).resolve().parents[1]/'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class PartialStuckDispatchTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        # The fixture may itself load v84 under substitution: use a fresh scenario.
        self.lua.execute('ScenarioInfo={size={512,512}}')
        self.lua.globals().Runtime=self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root); rt:Configure(1,root)
          g=rt.current[1]; setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; a.q={}; b.pos={30,0,20}; b.idle=true
          assert(rt:Action(1,'idle_retry_set',{},nil,{groupId=g.id,expectedRevision=g.revision,value=true}).key=='idle_retry_enabled')
          now=30; rt:Tick(); assert(g.sent==0 and g.units[1].staged and g.units[2].stage)
          function stuckUntil(last)
            for t=40,last,10 do b.q={}; b.idle=true; now=t; rt:Tick() end
          end
        ''')
    runlua=fixture.PlaytestRuntimeTests.runlua

    def test_repeated_fast_idle_and_thirty_seconds_dispatch_only_arrived(self):
        self.runlua('''
          stuckUntil(330); assert(g.sent==0 and table.getn(g.units)==2)
          b.q={}; now=340; rt:Tick()
          assert(g.sent==1 and table.getn(g.units)==0 and g.released==1)
          assert(table.getn(dispatchCalls())==1 and table.getn(dispatchCalls()[1][2])==1
              and dispatchCalls()[1][2][1]==a)
          assert(calls[table.getn(calls)-1][1]=='move' and calls[table.getn(calls)-1][2][1]==a)
          local callsBefore=table.getn(calls); now=350; rt:Tick()
          assert(table.getn(calls)==callsBefore and not g.stuckExclusions)
        ''')

    def test_four_seconds_of_observed_movement_clears_quick_return_history(self):
        self.runlua('''
          stuckUntil(100); assert(g.units[2].stage.recovery.quickReturns>=2)
          for t=110,150,10 do
            b.pos={b.pos[1]+0.2,0,b.pos[3]}
            b.q={{commandType=2,x=50,y=0,z=50}}; now=t; rt:Tick()
          end
          assert(g.sent==0 and g.units[2].stage.recovery.quickReturns==0)
          assert(g.units[2].stage.recovery.lastMotion==150)
        ''')

    def test_slow_cumulative_motion_prevents_false_stationary_exclusion(self):
        self.runlua('''
          for t=40,440,10 do
            b.pos={b.pos[1]+0.06,0,b.pos[3]}; b.q={}; b.idle=true; now=t; rt:Tick()
          end
          assert(g.sent==0 and table.getn(g.units)==2 and not g.stuckExclusions)
          assert(g.units[2].stage.recovery.lastMotion>400)
        ''')

    def test_no_quick_returns_never_creates_stuck_credit(self):
        self.runlua('''
          function GetUnitsInRect() error('unavailable') end
          stuckUntil(400)
          assert(g.sent==0 and table.getn(g.units)==2 and not g.stuckExclusions)
        ''')

    def test_cannot_dispatch_empty_squad(self):
        self.runlua('''
          g.units={}; g.stuckExclusions={tank=2}; now=40; local before=table.getn(calls)
          rt:Tick(); assert(g.sent==0 and table.getn(calls)==before and not g.stuckExclusions)
        ''')

    def test_foreign_order_is_not_retried_or_credited_as_stuck(self):
        self.runlua('''
          stuckUntil(100); local n=table.getn(calls)
          b.q={{commandType=10,x=200,z=200}}; now=110; rt:Tick()
          assert(g.sent==0 and g.released==1 and b.q[1].commandType==10)
          assert(table.getn(calls)==n and not g.stuckExclusions)
        ''')

    def test_optout_never_reissues_or_partially_dispatches(self):
        self.runlua('''
          rt:Action(1,'idle_retry_set',{},nil,{groupId=g.id,expectedRevision=g.revision,value=false})
          b.q={}; local n=table.getn(calls); now=40; rt:Tick()
          assert(g.sent==0 and g.released==1 and table.getn(calls)==n and not g.stuckExclusions)
        ''')

    def test_short_or_interrupted_observations_do_not_count_as_stuck(self):
        self.runlua('''
          stuckUntil(110); b.q={}; now=310; rt:Tick()
          assert(g.sent==0 and table.getn(g.units)==2 and not g.stuckExclusions)
          for t=320,420,10 do b.q={}; now=t; rt:Tick() end
          assert(g.sent==0 and table.getn(g.units)==2 and not g.stuckExclusions)
        ''')

    def test_excluded_slot_does_not_order_a_duplicate_before_dispatch(self):
        self.runlua('''
          g.route={}; root.q={}; function root:GetNumBuildOrders() return 0 end
          local p={enabled=true,army=1,issued={},active={},activeProducer={},nativeRepeat=false,status='ready',issuedCalls=0}
          g.production=p; rt.productionLocks[root]=p
          buildCalls=0; function IssueBuildFactory() buildCalls=buildCalls+1; return 55 end
          stuckUntil(340)
          assert(g.sent==0 and g.stuckExclusions.tank==1 and table.getn(g.units)==1)
          assert(buildCalls==0 and not p.waiting and not p.blocked)
        ''')

    def test_rechecks_player_order_and_optin_after_path_screen(self):
        self.runlua('''
          local before=table.getn(calls)
          function GetUnitsInRect() b.q={{commandType=10,x=200,z=200}}; return nil end
          b.q={}; now=40; rt:Tick()
          assert(table.getn(calls)==before and b.q[1].commandType==10 and g.sent==0)
          now=50; rt:Tick(); assert(g.released==1 and not g.stuckExclusions)
        ''')
        self.setUp()
        self.runlua('''
          local before=table.getn(calls)
          function GetUnitsInRect() g.retryIdleMoves=false; return nil end
          b.q={}; now=40; rt:Tick()
          assert(table.getn(calls)==before and g.sent==0)
        ''')

    def test_other_missing_and_unresolved_ledger_block_partial_dispatch(self):
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          stuckUntil(340); assert(g.sent==0 and table.getn(g.units)==1)
          assert(g.stuckExclusions.tank==1)
          now=350; rt:Tick(); assert(g.sent==0)
        ''')
        self.setUp()
        self.runlua('''
          g.production={army=1,enabled=false,waiting=33,issued={},active={}}
          stuckUntil(340); assert(g.sent==0 and g.stuckExclusions.tank==1)
          g.production.waiting=nil; now=350; rt:Tick(); assert(g.sent==1)
        ''')


if __name__=='__main__': unittest.main()
