"""v129: units the player ordered at the squad's factory join the next squad.

game_28310352, group 3 (50 frigates): the player ordered 25 more frigates while
a full squad was waiting. Five of them reached the rally with an empty queue,
were dropped when the next squad started, and the `candidate_released` latch
kept the group at 45/50 until the end of the log.

The world is a mock: it checks the mod's decisions, not the engine.
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_playtest_runtime as fixture
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD128 = ROOT / 'experiments/rally-128/PlatoonSquadGenerator'
MOD129 = ROOT / 'experiments/rally-129/PlatoonSquadGenerator'

# A squad of ten; the factory builds what is queued, one unit per call.
FACTORY = '''
  root.q={}; root.paused=false; root.PSGNativeRepeat=false; root.naval=true
  native=0; orders={}; built={}
  function root:GetNumBuildOrders() return native end
  function IsCommandDone() return true end
  function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); native=native+n end
  -- `queue` is what the unit inherits from the factory; it stands where told.
  function build(x,z,queue)
    native=math.max(0,native-1)
    local u=produce(root,'frigate',x,z); u.q=queue or {}; table.insert(built,u); return u
  end
  function patrol() return {{commandType=16,x=100,y=0,z=100},{commandType=16,x=120,y=0,z=120}} end
  function run(n) for i=1,n do step(10); arriveOrders() end end
  function buildAll() while native>0 do build(60,40,patrol()) end end
  function tracked(u) for _,e in ipairs(g.units) do if e.object==u then return e end end end
  plan('frigate',10)
  assert(rt:Action(1,'production_enable',{},nil,{groupId=g.id,expectedRevision=g.revision,nativeRepeat=false}).key
    =='production_started')
  g.retryIdleMoves=true
'''

# The player orders four more while the first squad gathers; the squad leaves
# and the mod orders the missing six in the same tick, as in the game log.
SURPLUS = '''
  step(10); assert(native==10,'the mod orders the squad')
  for i=1,10 do build(60,40,patrol()) end
  extra={}
  -- Two have a patrol tail, two inherited only the rally and stand there.
  for i=1,4 do extra[i]=build(56+i,60,i<=2 and patrol() or {}) end
  while g.sent==0 and now<100 do step(10); arriveOrders() end
  assert(g.sent==1 and native==6 and table.getn(g.units)==4,'sent='..g.sent..' native='..native)
'''


def boot(case, mod=MOD129):
    old, v127.MOD127 = v127.MOD127, mod
    try:
        v127.boot(case)
    finally:
        v127.MOD127 = old
    case.runlua(FACTORY)


class Base(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        boot(self)


class PlayerOrdersTests(Base):
    def test_idle_surplus_joins_the_next_squad(self):
        self.runlua(SURPLUS)
        self.runlua('''
          run(2); for i=1,4 do assert(tracked(extra[i]),'dropped '..i) end
          assert(g.production.blocked==nil,tostring(g.production.blocked))
          buildAll(); run(6)
          assert(g.sent==2 and not g.fault,'sent='..g.sent..' tracked='..table.getn(g.units))
          assert(logCount('event=surplus_joined')==2 and not logHas('surplus_ambiguous_stop'))
          local n=0; for _,o in ipairs(orders) do n=n+o.count end
          assert(orders[1].count==10 and orders[2].count==6,'only the deficit was ordered')
          assert(native+table.getn(built)==n+4)
        ''')

    def test_v128_drops_them_and_stops_forever(self):
        boot(self, MOD128)
        self.runlua(SURPLUS)
        self.runlua('''
          buildAll(); run(400)
          assert(g.sent==1 and g.production.blocked=='candidate_released')
          assert(logHas('event=surplus_ambiguous_stop') and table.getn(g.units)<10)
        ''')

    def test_surplus_is_not_commanded_while_the_squad_is_full(self):
        self.runlua('''
          step(10); for i=1,9 do build(60,40,patrol()) end
          function root:GetNumBuildOrders() return 1 end
          g.paused=true; build(60,40,patrol()); local spare=build(70,70,{})
          run(5); assert(g.sent==0 and tracked(spare) and not spare.moveTo and spare.pos[1]==70)
          for _,m in ipairs(moves) do assert(m.unit~=spare) end
          for _,u in ipairs(cleared) do assert(u~=spare) end
        ''')

    def test_surplus_with_a_player_order_is_left_alone(self):
        self.runlua('''
          step(10); for i=1,10 do build(60,40,patrol()) end
          local mine=build(60,60,patrol()); step(10)
          mine.q={{commandType=10,x=300,y=0,z=300}}; local saved=mine.q
          run(6); assert(g.sent==1 and not tracked(mine) and mine.q==saved)
          for _,u in ipairs(cleared) do assert(u~=mine) end
        ''')

    def test_surplus_still_on_the_pad_gets_the_exit_nudge(self):
        self.runlua('''
          step(10); for i=1,10 do build(60,40,patrol()) end
          local pad=build(21,20,{}) -- the engine did not move it off the pad
          run(30); assert(g.sent==1 and logHas('departed=false') and logHas('event=exit_nudge '))
          assert(tracked(pad) and tracked(pad).staged and pad.pos[1]>40,'it must reach the rally')
        ''')


class ReleasedCandidateTests(Base):
    """With the Move retry option off an empty queue may be a manual Stop."""

    def setUp(self):
        super().setUp()
        self.runlua('g.retryIdleMoves=false')
        self.runlua(SURPLUS)

    def test_the_unit_is_released_and_production_waits_then_continues(self):
        self.runlua('''
          step(10); assert(logCount('event=surplus_ambiguous_stop')==2 and table.getn(g.units)==2)
          assert(g.production.blocked=='candidate_released')
          function GetUnitsInRect() return {} end -- nothing for the search to find
          buildAll(); assert(table.getn(orders)==2)
          for i=1,29 do step(10); arriveOrders() end
          assert(g.production.blocked=='candidate_released' and table.getn(orders)==2,'quiet period')
          for i=1,90 do step(10); arriveOrders() end
          assert(logCount('event=candidate_settled cause=candidate_released')==1)
          assert(table.getn(orders)==3 and orders[3].count==2,'only the two released are replaced')
          buildAll(); run(6); assert(g.sent==2 and not g.fault,'sent='..g.sent)
        ''')

    def test_no_order_while_a_native_order_is_alive(self):
        self.runlua('''
          step(10); for i=1,50 do step(10) end -- the six are still in the queue
          assert(native==6 and g.production.blocked=='candidate_released' and table.getn(orders)==2)
        ''')

    def test_second_release_starts_a_new_quiet_period(self):
        self.runlua('''
          local p=g.production; step(10); buildAll()
          for i=1,40 do step(10) end; assert(p.blocked==nil,tostring(p.blocked))
          p.issued={}; p.blocked='candidate_released'
          for i=1,20 do step(10); assert(p.blocked=='candidate_released') end
        ''')


class SearchEvidenceTests(Base):
    def test_carried_units_count_as_produced(self):
        self.runlua(SURPLUS)
        self.runlua('''
          assert(g.searchEvidence.completed.frigate==4,tostring(g.searchEvidence.completed.frigate))
        ''')

    def test_the_search_finds_a_unit_lost_from_a_squad_with_carried_units(self):
        self.runlua(SURPLUS)
        self.runlua('''
          function GetUnitsInRect(x0,z0,x1,z1)
            local out={}
            for _,u in ipairs(built) do
              if u.pos[1]>=x0 and u.pos[1]<=x1 and u.pos[3]>=z0 and u.pos[3]<=z1 then table.insert(out,u) end
            end
            return out
          end
          -- The two idle ones are released as an ambiguous stop and stay at the rally.
          g.retryIdleMoves=false
          step(10); assert(logCount('event=surplus_ambiguous_stop')==2)
          buildAll(); for i=1,150 do step(10); arriveOrders() end
          assert(logHas('event=candidate_settled') and table.getn(orders)==3,'orders='..table.getn(orders))
          assert(g.sent==2 and orders[3].count==10,'found, not built again')
        ''')


class LogBudgetTests(Base):
    def test_release_reason_is_logged_after_the_limit(self):
        self.runlua('''
          g.assemblyLogCount=1000; g.retryIdleMoves=false
        ''')
        self.runlua(SURPLUS)
        self.runlua('''
          step(10); assert(logCount('event=diagnostic_limit')==1)
          assert(logCount('event=surplus_ambiguous_stop')==2 and logHas('event=dispatch_recorded'))
          assert(not logHas('event=approach_ended') and g.assemblyLogCount==1000)
          g.assemblyLogEssential=1000; local before=logCount('[PSG_ASSEMBLY]')
          run(40); assert(logCount('[PSG_ASSEMBLY]')==before,'the second budget is bounded too')
        ''')


@unittest.skipUnless(os.environ.get('LUA50'), 'set LUA50 to a stock Lua 5.0 executable')
class Lua50Tests(unittest.TestCase):
    def run50(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'case.lua'
            path.write_text(text, encoding='utf-8')
            return subprocess.run([os.environ['LUA50'], str(path)], capture_output=True, text=True, timeout=60)

    def test_every_source_compiles(self):
        result = self.run50('\n'.join(f'assert(loadfile([[{p}]]))' for p in sorted(MOD129.rglob('*.lua'))))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_surplus_cycle(self):
        source = Path(fixture.__file__).read_text(encoding='utf-8')
        world = re.search(r"self\.lua\.execute\(\'\'\'(.*?)\'\'\'\)", source, re.S).group(1)
        name = re.search(r'PSGChainDiagnostics\d+', (MOD129 / 'lua/runtime.lua').read_text(encoding='utf-8')).group(0)
        for option, check in (
                ('true', "buildAll(); run(6); assert(g.sent==2,'sent='..g.sent)"),
                ('false', "buildAll(); run(60); assert(logHas('candidate_settled'))")):
            result = self.run50(f"""
              {name}=assert(loadfile([[{MOD129}/lua/chain_diagnostics.lua]]))()
              L=assert(loadfile([[{MOD129}/lua/localization.lua]]))()
              Runtime=assert(loadfile([[{MOD129}/lua/runtime.lua]]))()
              {world}
              {v127.WORLD}
              {FACTORY}
              g.retryIdleMoves={option}
              {SURPLUS}
              run(2); {check}; assert(not g.fault,tostring(g.fault))
              print('cycle ok')
            """)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertIn('cycle ok', result.stdout)


if __name__ == '__main__':
    unittest.main()
