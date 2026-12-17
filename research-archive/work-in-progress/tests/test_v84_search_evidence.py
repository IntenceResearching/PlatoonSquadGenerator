"""Experimental paired build observations; never authorization to recruit."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class SearchEvidenceTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        # The fixture may itself load v84 under substitution: use a fresh scenario.
        self.lua.execute('ScenarioInfo={size={512,512}}')
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          rt:Configure(1,root); g=rt.current[1]; setup()
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_pair_required_completion_is_bounded_and_not_duplicated(self):
        self.runlua('''
          local a=make(101,false); root:Event('built',a)
          assert(not g.searchEvidence.completed.tank and g.skipped==1)
          root:Event('start',a); assert(g.searchEvidence.count==1)
          root:Event('start',a); assert(g.searchEvidence.count==1)
          root:Event('built',a); root:Event('built',a)
          assert(g.searchEvidence.count==0 and g.searchEvidence.completed.tank==1)
          local b=build(root,102); local c=build(root,103)
          assert(g.searchEvidence.completed.tank==2 and g.searchEvidence.count==0)
        ''')

    def test_changed_rally_or_plan_invalidates_pending_start(self):
        self.runlua('''
          local a=make(101,false); root:Event('start',a)
          rt:Action(1,'rally',{}, {70,0,70},{groupId=g.id})
          root:Event('built',a); assert(not g.searchEvidence.completed.tank)
          local b=build(root,102); assert(g.searchEvidence.completed.tank==1)
          local c=make(103,false); root:Event('start',c)
          local plans={{items={{blueprint='tank',count=1}},repeats=1}}
          rt:SavePlans(g,plans,true); root:Event('built',c)
          assert(not g.searchEvidence.completed.tank)
        ''')

    def test_observation_does_not_clear_unknown_production_ledger(self):
        self.runlua('''
          g.production={enabled=true,issued={tank=1},active={},activeProducer={},unknownNativeIssue=true,blocked='unknown_result'}
          local a=build(root,101)
          assert(g.searchEvidence.completed.tank==1)
          assert(g.production.unknownNativeIssue and g.production.blocked=='unknown_result')
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_dispatch_and_clear_reset_evidence(self):
        self.runlua('''
          local a=build(root,101); local b=build(root,102)
          assert(g.searchEvidence.completed.tank==2)
          arrive(a); arrive(b); now=30; rt:Tick()
          assert(g.sent==1 and not g.searchEvidence.completed.tank)
          local c=build(root,103); assert(g.searchEvidence.completed.tank==1)
          rt:ClearSquads(g); assert(not g.searchEvidence.completed.tank and g.searchEvidence.count==0)
        ''')

    def test_overflow_marks_unknown_and_never_grows_unbounded(self):
        self.runlua('''
          for i=1,513 do root:Event('start',make(1000+i,false)) end
          assert(g.searchEvidence.unknown and g.searchEvidence.count==512)
          assert(not g.searchEvidence.completed.tank)
        ''')


if __name__ == '__main__': unittest.main()
