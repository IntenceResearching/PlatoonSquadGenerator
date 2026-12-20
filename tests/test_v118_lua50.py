"""v118: parallel approach flights (owner directive 2026-12-20; game_28298023).

The serial gate (one in-flight batch at a time, v89 / game 28281071) kept
the last units of a squad behind earlier micro-batches: in game_28298023
the attempts 26/28/30 ran strictly one after another and the last units
waited ~3000 ticks in the exit queue (`exit_to_approach`,
`approach_wait reason=approach_in_flight` x172). v118 lets up to
APPROACH_MAX_FLIGHTS=2 batches fly at once; every flight takes a ring slot
at least 90 degrees from active and standing batches, and the centre is
never stacked while another flight is airborne (game 28281071).

These exercise the rally-118 runtime in mocked environments and on stock
Lua 5.0; they do not reproduce FAF/LuaPlus or prove the game behaviour.
"""
import unittest
from pathlib import Path

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD118 = ROOT / 'experiments/rally-118/PlatoonSquadGenerator'
MOD117 = ROOT / 'experiments/rally-117/PlatoonSquadGenerator'

# Mirrors the v89 staging scene: one factory, twenty tanks held on the pad,
# an empty rally query, so the first pass issues exactly STAGE_MAX_BATCH.
SCENE = '''
  rt=Runtime.New(); root=make(10,true); template(root)
  assert(rt:Configure(1,root)); g=rt.current[1]; setup()
  assert(rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true))
  function GetUnitsInRect() return nil end
  agents={}
  for i=1,20 do agents[i]=build(root,1000+i); agents[i].pos={30,0,20+i} end
  function logCount(needle)
    local n=0
    for _,s in ipairs(logs) do
      if string.find(tostring(s),needle,1,true) then n=n+1 end
    end
    return n
  end
  function logHas(needle)
    for _,s in ipairs(logs) do
      if string.find(tostring(s),needle,1,true) then return true end
    end
    return false
  end
'''


class V118ParallelApproachTests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD118
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(SCENE)

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)
    def logs(self): return self.ev("table.concat(logs,'\\n')")

    def test_second_flight_issues_while_first_is_in_flight(self):
        # The core v118 change: no approach_ended in between, disjoint
        # members, ring points at least 90 degrees apart.
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1, 'first batch must be issued')
          assert(table.getn(calls[1][2])==8, 'batch stays at STAGE_MAX_BATCH')
          local first=calls[1][3]
          local issued=false
          for t=33,60 do
            now=t; rt:Tick()
            if table.getn(calls)>=2 then issued=true; break end
          end
          assert(issued, 'second flight must issue while the first is airborne')
          assert(logCount('event=approach_ended')==0, 'no batch has arrived yet')
          for _,u in ipairs(calls[2][2]) do
            for _,v in ipairs(calls[1][2]) do
              assert(u~=v, 'flight members must be disjoint')
            end
          end
          assert(table.getn(calls[2][2])==8, 'second flight capped at STAGE_MAX_BATCH')
          local second=calls[2][3]
          local dx,dz=second[1]-first[1],second[3]-first[3]
          local d=math.sqrt(dx*dx+dz*dz)
          assert(d>=8, 'ring slots must be >=90 degrees apart, got '..tostring(d))
          assert(d<=36, 'ring point stays near the rally')
        ''')

    def test_third_flight_waits_at_the_limit(self):
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1)
          for t=33,60 do
            now=t; rt:Tick()
            if table.getn(calls)>=2 then break end
          end
          assert(table.getn(calls)==2, 'second flight must issue')
          for t=61,80 do now=t; rt:Tick() end
          assert(table.getn(calls)==2, 'third flight waits at APPROACH_MAX_FLIGHTS')
          assert(logCount('approach_in_flight')>=1)
          assert(logHas('flights=2'), 'the wait must report the live flight count')
        ''')

    def test_flights_resolve_and_the_remainder_issues(self):
        # After both flights land, the four units left by the quota (20-16)
        # issue as a third batch; all three ring points stay separated.
        self.runlua('''
          now=30; rt:Tick()
          for t=33,60 do
            now=t; rt:Tick()
            if table.getn(calls)>=2 then break end
          end
          assert(table.getn(calls)==2)
          for _,u in ipairs(calls[1][2]) do drive(u) end
          for _,u in ipairs(calls[2][2]) do drive(u) end
          local third=false
          for t=61,90 do
            now=t; rt:Tick()
            if table.getn(calls)>=3 then third=true; break end
          end
          assert(third, 'remainder must issue after the flights resolve')
          assert(table.getn(calls[3][2])==4, 'quota leaves exactly four units')
          local p1,p2,p3=calls[1][3],calls[2][3],calls[3][3]
          local function dist(a,b)
            local dx,dz=a[1]-b[1],a[3]-b[3]
            return math.sqrt(dx*dx+dz*dz)
          end
          assert(dist(p1,p3)>=8, 'third point separated from the first')
          assert(dist(p2,p3)>=8, 'third point separated from the second')
        ''')

    def test_first_ring_geometry_unchanged(self):
        # Without neighbours the default slot is the v117 angle: the first
        # target is the same ring point in [6,18] around the rally.
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1)
          local p=calls[1][3]
          local rally=g.rally
          local dx,dz=p[1]-rally[1],p[3]-rally[3]
          local d=math.sqrt(dx*dx+dz*dz)
          assert(d>=6 and d<=18, 'ring distance '..tostring(d)..' outside 6..18')
        ''')

    def test_border_rally_second_flight_waits_then_reuses_the_centre(self):
        # At a border rally the ring point leaves the map, so the first
        # flight falls back to the centre. While it is airborne the second
        # must wait (never stack a moving batch on the centre); after it
        # resolves the v117 centre fallback applies again, so nothing
        # deadlocks.
        self.runlua('''
          g.rally={500,0,500}
          now=30; rt:Tick()
          assert(table.getn(calls)==1, 'first batch must be issued')
          local p=calls[1][3]
          assert(p[1]==g.rally[1] and p[3]==g.rally[3],
            'expected fallback to the rally, got '..tostring(p[1])..','..tostring(p[3]))
          for t=33,60 do now=t; rt:Tick() end
          assert(table.getn(calls)==1, 'second flight must not stack on the centre')
          assert(logHas('ring_center_busy'), 'the wait must be named')
          for _,u in ipairs(calls[1][2]) do drive(u) end
          local again=false
          for t=61,90 do
            now=t; rt:Tick()
            if table.getn(calls)>=2 then again=true; break end
          end
          assert(again, 'second flight issues after the first resolves')
          local q=calls[2][3]
          assert(q[1]==g.rally[1] and q[3]==g.rally[3],
            'centre fallback applies again once no flight is airborne')
        ''')


class V117SerialGateDiscrimination(unittest.TestCase):
    """The same scene on rally-117 must stay strictly serial."""

    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD117
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(SCENE)

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)
    def logs(self): return self.ev("table.concat(logs,'\\n')")

    def test_rally117_never_issues_a_second_flight_airborne(self):
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1, 'first batch must be issued')
          for t=33,60 do now=t; rt:Tick() end
          assert(table.getn(calls)==1,
            'v117 keeps one in-flight batch; got '..tostring(table.getn(calls)))
          local n=0
          for _,s in ipairs(logs) do
            if string.find(tostring(s),'approach_in_flight',1,true) then n=n+1 end
          end
          assert(n>=1, 'v117 must report the serial wait')
        ''')


if __name__ == '__main__':
    unittest.main()
