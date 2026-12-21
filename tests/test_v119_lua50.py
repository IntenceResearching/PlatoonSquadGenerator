"""v119: ring slot deadlock fix (game_28300326, owner's v118 playtest).

The owner's v118 test produced no assembled squad at all: three flights
took ring slots 1,4,7 and every later submission waited forever
(58x `approach_wait reason=ring_slots_busy`, zero dispatches). Root cause:
Lua 5.0 math.mod is C fmod, so `math.mod(cand-k,8)` went negative for
every k>cand and the negative "distance" blocked all smaller candidates
-- with slot 7 occupied the whole ring became unreachable. v119 replaces
the distance with a sign-safe normalisation and adds a third phase that
reuses a staged slot (never a moving flight's) when the ring is literally
full, so the queue can never stall.

These exercise the rally-119 runtime in mocked environments and on stock
Lua 5.0; they do not reproduce FAF/LuaPlus or prove the game behaviour.
"""
import unittest
from pathlib import Path

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD119 = ROOT / 'experiments/rally-119/PlatoonSquadGenerator'
MOD118 = ROOT / 'experiments/rally-118/PlatoonSquadGenerator'
MOD117 = ROOT / 'experiments/rally-117/PlatoonSquadGenerator'

# Mirrors the v89 staging scene: one factory, tanks held on the pad, an
# empty rally query. __TOTAL__ is substituted per test (20/40/80 tanks).
SCENE = '''
  rt=Runtime.New(); root=make(10,true); template(root)
  assert(rt:Configure(1,root)); g=rt.current[1]; setup()
  assert(rt:SavePlans(g,{{items={{blueprint='tank',count=__TOTAL__}},repeats=1}},true))
  function GetUnitsInRect() return nil end
  agents={}
  for i=1,__TOTAL__ do agents[i]=build(root,1000+i); agents[i].pos={30,0,20+i} end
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


class V119RingSlotTests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD119
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old

    def scene(self, total=20):
        self.lua.execute(SCENE.replace('__TOTAL__', str(total)))

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)
    def logs(self): return self.ev("table.concat(logs,'\\n')")

    def test_fourth_batch_issues_when_three_slots_are_staged(self):
        # Regression for game_28300326: flights take slots 1,4,7; on v118
        # the fourth submission waited forever (math.mod fmod negative
        # distance). v119 must pick slot 6 in phase 2 and keep >=45 degrees
        # from every staged point.
        self.scene(40)
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1, 'first batch must be issued')
          local ok=false
          for t=33,150 do now=t; rt:Tick()
            if table.getn(calls)>=2 then ok=true break end
          end
          assert(ok, 'second flight must issue while the first is airborne')
          for _,u in ipairs(calls[1][2]) do drive(u) end
          for _,u in ipairs(calls[2][2]) do drive(u) end
          ok=false
          for t=151,300 do now=t; rt:Tick()
            if table.getn(calls)>=3 then ok=true break end
          end
          assert(ok, 'third flight must issue after the first two land')
          for _,u in ipairs(calls[3][2]) do drive(u) end
          ok=false
          for t=301,500 do now=t; rt:Tick()
            if table.getn(calls)>=4 then ok=true break end
          end
          assert(ok, 'fourth flight must issue with slots 1,4,7 staged (game_28300326)')
          assert(table.getn(calls[4][2])==8, 'quota leaves a full batch')
          assert(logHas('slot=6 phase=2'), 'expected the phase-2 pick of slot 6')
          local p4=calls[4][3]
          for i=1,3 do
            local p=calls[i][3]
            local dx,dz=p4[1]-p[1],p4[3]-p[3]
            local d=math.sqrt(dx*dx+dz*dz)
            assert(d>=4.5, 'fourth point must stay >=45 degrees from slot '..i..', got '..tostring(d))
          end
        ''')

    def test_full_ring_reuses_a_staged_slot_instead_of_stalling(self):
        # Eight parties fill all eight slots; the ninth must still issue:
        # phase 3 reuses a staged slot while keeping >=45 degrees from the
        # one airborne flight (slot of calls[8], deliberately left flying).
        self.scene(80)
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1, 'first batch must be issued')
          local last=1
          local ninth=false
          for t=33,900 do now=t; rt:Tick()
            local n=table.getn(calls)
            if n>last then
              -- Land the previous flight as the next one appears; the
              -- newest flight (and the eighth, once it appears) stay
              -- airborne so phase 3 must clear a moving flight's slot.
              if last<8 then
                for _,u in ipairs(calls[last][2]) do drive(u) end
              end
              last=n
              if n>=9 then ninth=true break end
            end
          end
          assert(ninth, 'the ninth batch must issue on a completely full ring')
          assert(logHas('phase=3'), 'expected the phase-3 slot reuse')
          local p8,p9=calls[8][3],calls[9][3]
          local dx,dz=p9[1]-p8[1],p9[3]-p8[3]
          local d=math.sqrt(dx*dx+dz*dz)
          assert(d>=4.5, 'phase 3 must keep >=45 degrees from the airborne flight, got '..tostring(d))
        ''')

    def test_second_flight_issues_while_first_is_in_flight(self):
        # v118 invariant preserved: parallel flights, disjoint members,
        # ring points at least ~90 degrees apart.
        self.scene(20)
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1, 'first batch must be issued')
          assert(table.getn(calls[1][2])==8, 'batch stays at STAGE_MAX_BATCH')
          local first=calls[1][3]
          local issued=false
          for t=33,60 do
            now=t; rt:Tick()
            if table.getn(calls)>=2 then issued=true break end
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
        self.scene(20)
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
        self.scene(20)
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
            if table.getn(calls)>=3 then third=true break end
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
        # Without neighbours the default slot is the v117 angle.
        self.scene(20)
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
        self.scene(20)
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
          for t=61,90 do now=t; rt:Tick()
            if table.getn(calls)>=2 then again=true break end
          end
          assert(again, 'second flight issues after the first resolves')
          local q=calls[2][3]
          assert(q[1]==g.rally[1] and q[3]==g.rally[3],
            'centre fallback applies again once no flight is airborne')
        ''')


class V118RingDeadlockDiscrimination(unittest.TestCase):
    """The same scene on rally-118 must stall: that is the shipped bug."""

    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD118
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old

    def scene(self, total=20):
        self.lua.execute(SCENE.replace('__TOTAL__', str(total)))

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)
    def logs(self): return self.ev("table.concat(logs,'\\n')")

    def test_rally118_deadlocks_once_slots_1_4_7_are_staged(self):
        self.scene(40)
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1, 'first batch must be issued')
          local ok=false
          for t=33,150 do now=t; rt:Tick()
            if table.getn(calls)>=2 then ok=true break end
          end
          assert(ok, 'second flight must issue')
          for _,u in ipairs(calls[1][2]) do drive(u) end
          for _,u in ipairs(calls[2][2]) do drive(u) end
          ok=false
          for t=151,300 do now=t; rt:Tick()
            if table.getn(calls)>=3 then ok=true break end
          end
          assert(ok, 'third flight must issue after the first two land')
          for _,u in ipairs(calls[3][2]) do drive(u) end
          for t=301,600 do now=t; rt:Tick() end
          assert(table.getn(calls)==3,
            'v118 deadlocks with slots 1,4,7 staged; got '..tostring(table.getn(calls))..' flights')
          local n=0
          for _,s in ipairs(logs) do
            if string.find(tostring(s),'ring_slots_busy',1,true) then n=n+1 end
          end
          assert(n>=1, 'v118 must report the permanent ring wait')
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
        self.lua.execute(SCENE.replace('__TOTAL__', '20'))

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
