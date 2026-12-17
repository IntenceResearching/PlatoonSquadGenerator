"""Regression: nearby friendly units do not prohibit direct rally.

Does not yet test expanding recruitment or idle retry: those are unfinished.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84RallyExtraUnitsAllowed(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          outsider=make(900,false); outsider.pos={50,0,50}; outsider.q={{commandType=25}}
          savedQueue=outsider.q; reads=0
          function GetUnitsInRect() reads=reads+1; return {outsider} end
          function untouched(u)
            for _,x in ipairs(cleared) do assert(x~=u) end
            for _,c in ipairs(calls) do for _,x in ipairs(c[2]) do assert(x~=u) end end
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_friendly_at_rally_does_not_block_and_is_not_commanded(self):
        self.runlua('''
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(g.sent==0 and a.moveTo and b.moveTo and not g.fault)
          assert(a.moveTo[1]==50 and a.moveTo[3]==50); untouched(outsider)
          assert(outsider.q==savedQueue and outsider.q[1].commandType==25)
          drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and not g.fault); untouched(outsider)
          assert(outsider.q==savedQueue and outsider.q[1].commandType==25)
        ''')

    def test_large_unclassified_result_waits_without_commanding_it(self):
        self.runlua('''
          crowd={}; for i=1,300 do crowd[i]=make(10000+i,false) end
          function GetUnitsInRect() reads=reads+1; return crowd end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(reads>0 and not a.moveTo and not b.moveTo and g.sent==0 and not g.fault)
          for _,u in ipairs(crowd) do untouched(u) end
        ''')

    def test_structure_still_blocks_while_extra_mobile_unit_does_not(self):
        self.runlua('''
          building=make(901,true); building.pos={50,0,50}; building.q={{commandType=25}}
          savedBuilding=building.q; world={outsider,building}
          function GetUnitsInRect() reads=reads+1; return world end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(reads>0 and not a.moveTo and not b.moveTo and g.sent==0 and not g.fault)
          assert(building.q==savedBuilding and outsider.q==savedQueue); untouched(building); untouched(outsider)
          world={outsider}; now=60; rt:Tick()
          assert(a.moveTo and b.moveTo and g.sent==0)
          drive(a); drive(b); now=64; rt:Tick()
          assert(g.sent==1 and not g.fault); untouched(building); untouched(outsider)
        ''')

    def test_surplus_observed_at_rally_is_counted_without_becoming_ready(self):
        self.runlua('''
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=1},{blueprint='scout',count=1}},repeats=1}},true))
          a=build(root,101); extra=build(root,102); far=build(root,103)
          a.pos={50,0,50}; extra.pos={50,0,50}; far.pos={30,0,20}
          a.q={}; extra.q={}; far.q={}; local saved=extra.q; now=30; rt:Tick()
          local s=rt:Snapshot(1)
          assert(s.arrived==2 and s.ready==1 and s.total==2 and s.tracked==3)
          assert(s.pool.tank.arrived==1 and s.pool.tank.tracked==3)
          assert(s.missing[1].blueprint=='scout' and g.sent==0 and extra.q==saved)
          untouched(extra); untouched(far)
        ''')

    def test_newly_built_surplus_does_not_have_its_queue_cleared(self):
        self.runlua('''
          a=build(root,101); b=build(root,102); extra=build(root,103)
          a.pos={50,0,50}; b.pos={50,0,50}; extra.pos={50,0,50}
          local inherited=extra.q; now=30; rt:Tick()
          assert(g.sent==1 and not g.fault and extra.q==inherited)
          untouched(extra); assert(table.getn(g.units)==1 and g.units[1].object==extra)
        ''')

    def test_stopped_surplus_is_not_reclaimed_in_next_cycle(self):
        self.runlua('''
          a=build(root,101); b=build(root,102); extra=build(root,103)
          a.pos={50,0,50}; b.pos={50,0,50}; extra.pos={65,0,50}
          now=30; rt:Tick(); assert(g.sent==1 and not g.fault)
          -- Empty may be a player's Stop; there is no retry opt-in yet.
          extra.q={}; local stopped=extra.q; now=31; rt:Tick()
          assert(extra.q==stopped and table.getn(extra.q)==0 and not extra.moveTo)
          untouched(extra)
        ''')

    def test_surplus_tracked_unit_is_neither_moved_nor_dispatched(self):
        self.runlua('''
          a=build(root,101); b=build(root,102); extra=build(root,103)
          a.pos={50,0,50}; b.pos={50,0,50}; extra.pos={56,0,50}
          for _,e in ipairs(g.units) do
            e.departed=true; e.commanded=true; e.phase='held'; e.staged=true
            e.object.q={}
          end
          now=30; rt:Tick()
          assert(g.sent==1 and not g.fault and table.getn(g.units)==1 and g.units[1].object==extra)
          assert(table.getn(extra.q)==0 and not extra.moveTo); untouched(extra)
          assert(outsider.q==savedQueue and outsider.q[1].commandType==25); untouched(outsider)
        ''')


if __name__ == '__main__': unittest.main()
