"""Mock-only diagnostics; structures still block, mobile outsiders do not.

Route submission is not physical arrival in FAF.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84ProgressDiagnostics(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''rt=Runtime.New(); root=make(10,true); template(root);
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          function logContains(part)
            for _,s in ipairs(logs) do if string.find(s,part,1,true) then return true end end
            return false
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_observed_exit_wait_approach_arrival_and_submission(self):
        self.runlua('''
          blocker=make(900,true); blocker.q={{commandType=25}}
          reads=0; function GetUnitsInRect() reads=reads+1; return {blocker} end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(reads>0 and g.sent==0 and table.getn(calls)==0)
          assert(logContains('event=factory_exit unit=101'))
          assert(not logContains('event=approach_assigned'))
          function GetUnitsInRect() reads=reads+1; return nil end
          now=60; rt:Tick()
          assert(a.moveTo and b.moveTo and g.sent==0 and reads>=2)
          assert(logContains('event=safety_wait_end phase=approach reason=friendly_at_rally elapsed=30 outcome=screen_passed'))
          assert(logContains('event=approach_assigned attempt=1 unit=101 exit_to_approach=30'))
          assert(not logContains('event=approach_ended'))
          drive(a); drive(b); now=64; rt:Tick()
          assert(g.sent==1 and logContains('event=approach_ended attempt=1 unit=101 elapsed=4 distance=0 exit_to_observed=34'))
          assert(logContains('event=route_submitted attempt=1 units=2 steps=2 remaining=0 submitted_batches=1'))
          assert(blocker.q[1].commandType==25)
        ''')

    def test_preassembled_members_and_dispatch_safety_recovery(self):
        self.runlua('''
          blocker=make(900,true); blocker.q={{commandType=25}}; reads=0
          function GetUnitsInRect() reads=reads+1; return {blocker} end
          a=build(root,101); b=build(root,102); a.pos={50,0,50}; b.pos={50,0,50}
          now=30; rt:Tick(); assert(reads==1 and g.sent==0 and table.getn(calls)==0)
          assert(logContains('event=rally_observed unit=101 source=near_rally exit_to_observed=0'))
          function GetUnitsInRect() reads=reads+1; return nil end
          now=60; rt:Tick(); assert(reads==2 and g.sent==1 and table.getn(calls)==2)
          assert(logContains('event=safety_wait_end phase=dispatch reason=friendly_at_rally elapsed=30 outcome=screen_passed'))
          assert(logContains('event=route_submitted attempt=1 units=2 steps=2 remaining=0 submitted_batches=1'))
          assert(blocker.q[1].commandType==25)
        ''')

    def test_dispatch_wait_cancelled_when_route_disappears(self):
        self.runlua('''
          blocker=make(900,true); function GetUnitsInRect() return {blocker} end
          a=build(root,101); b=build(root,102); a.pos={50,0,50}; b.pos={50,0,50}
          now=30; rt:Tick(); assert(g.sent==0 and g.dispatchWaitReason=='friendly_at_rally')
          g.route={}; for _,p in ipairs(g.plans) do p.route=nil end
          now=31; rt:Tick()
          assert(logContains('event=safety_wait_end phase=dispatch reason=friendly_at_rally elapsed=1 outcome=cancelled'))
          assert(not logContains('outcome=screen_passed') and g.sent==0 and table.getn(calls)==0)
        ''')

    def test_diagnostic_cap_does_not_stop_progress_or_identify_other_army(self):
        self.runlua('''
          outsider=make(987654,false,2); outsider.q={{commandType=25}}
          function GetUnitsInRect() return {outsider} end
          g.assemblyLogCount=999
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(a.moveTo and b.moveTo and g.sent==0)
          drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and not g.fault and outsider.q[1].commandType==25)
          local records,caps=0,0
          for _,s in ipairs(logs) do
            if string.find(s,'[PSG_ASSEMBLY]',1,true) then
              records=records+1
              assert(not string.find(s,'987654',1,true))
              if string.find(s,'event=diagnostic_limit',1,true) then caps=caps+1 end
            end
          end
          assert(records==2 and caps==1 and g.assemblyLogCount==1000)
        ''')

    def test_wait_reason_change_does_not_misrepresent_as_recovery(self):
        self.runlua('''
          blocker=make(900,true); reads=0
          function GetUnitsInRect() reads=reads+1; return {blocker} end
          a=build(root,101); now=30; rt:Tick()
          function GetUnitsInRect() reads=reads+1; error('failed') end
          now=60; rt:Tick()
          assert(reads==2 and not a.moveTo and g.sent==0)
          assert(logContains('event=safety_wait_end phase=approach reason=friendly_at_rally elapsed=30 outcome=changed'))
          function GetUnitsInRect() reads=reads+1; return nil end
          now=90; rt:Tick(); assert(reads==3 and a.moveTo)
          assert(logContains('event=safety_wait_end phase=approach reason=query_unknown elapsed=30 outcome=screen_passed'))
          drive(a); now=94; rt:Tick(); assert(g.units[1].staged and g.sent==0)
        ''')


if __name__ == '__main__':
    unittest.main()
