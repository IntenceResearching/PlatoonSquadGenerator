"""Sim checks for the v190 candidate: the lone SACU of v157 walks, at last.

v157 wrote the rule -- a squad of exactly one SUBCOMMANDER unit joins the nearest
squad of the same army that has a free place (``lua/sacu.lua``, TODO.md v157) --
and from v157 to v189 the rule never ran once. ``TickSacu`` began with
``if not g or not g.enabled or g.completed or g.sent then return false end`` and
``g.sent`` is the number of batches a group has sent off: ``0`` at creation,
and in Lua a number is true. Every group returned on the first line. The
tests of v157 (``tests/test_v157_sacu.py``) read the text of the block and ran
``Choose`` on a mock; none ran ``TickSacu`` itself. game_238023_28347755 (v188,
army 1, group 2, the quantum gate with the plan ``qtl0301_combat=1``) shows the
result: ``ready=qtl0301_combat:1/1`` and ``route_submitted units=1`` -- the SACU
left alone along the trajectory -- and not one ``sacu_`` line in the whole log.

The cases here run the real ``TickSacu`` in the v131 factory world
(``test_v131_succession.ENGINE``) on the v190 overlay, with the v157 module
installed as the game installs it (``PSGSacu172``). Mock/Lupa checks under the
engine's table-length semantics (``tests/fa_lua.py``): no FAF game has seen v190.
"""

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))

import fa_lua  # noqa: E402
import test_playtest_runtime as fixture  # noqa: E402
import test_v181_audit as audit  # noqa: E402

MOD190 = ROOT / 'experiments/rally-190/PlatoonSquadGenerator'
MOD189 = ROOT / 'experiments/rally-189/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')


def read(mod, name):
    return (mod / name).read_text(encoding='utf-8')


INSTALL = fixture.install_chain_diagnostics


def install_with_sacu(lua, mod):
    """What the game does and the sim fixtures never did: the SACU module is present."""
    INSTALL(lua, mod)
    sacu = mod / 'lua/sacu.lua'
    if sacu.exists():
        lua.globals().PSGSacu172 = lua.execute(sacu.read_text(encoding='utf-8'))


def boot(case, mod):
    with patch.object(fixture, 'install_chain_diagnostics', install_with_sacu):
        audit.boot_model(case, mod=mod)
    case.lua.execute(WORLD)


# The v131 world knows tanks only. A SACU is a land unit whose blueprint carries
# SUBCOMMANDER; the v131 unit answered GetBlueprint without categories at all.
WORLD = '''
  __blueprints.sacu={BlueprintId='sacu',CategoriesHash={MOBILE=true,LAND=true,SUBCOMMANDER=true},
    SizeX=1,SizeZ=1,Footprint={SizeX=1,SizeZ=1},Physics={MotionType='RULEUMT_Land'}}
  local baseMake=make
  function make(id,isfactory,army)
    local u=baseMake(id,isfactory,army)
    if not isfactory then
      function u:GetBlueprint()
        local bp=__blueprints[self.bp] or {}
        return {BlueprintId=self.bp,CategoriesHash=bp.CategoriesHash,Footprint=bp.Footprint,Physics=bp.Physics}
      end
    end
    return u
  end
  -- A quantum gate: a factory that builds SACUs and nothing else.
  function gate(id,x,z,army)
    local f=fac(id,x,z,3,army)
    function f:CanBuild(bp) return bp=='sacu' end
    return f
  end
  function route(g)
    g.confirmedRoute={{action='patrol',position={600,0,600}},{action='patrol',position={620,0,620}}}
    g.confirmedKey=string.format('%.1f,%.1f',g.rally[1],g.rally[3]); g.confirmedTick=now
  end
  function sacuUnits(g)
    local out={}
    for _,e in ipairs(g.units) do if e.blueprint=='sacu' then out[table.getn(out)+1]=e.object end end
    return out
  end
  function count(g,bp)
    local n=0
    for _,e in ipairs(g.units) do if e.blueprint==bp then n=n+1 end end
    return n
  end
  function walked(u)
    local out={}
    for _,m in ipairs(moves) do if m.unit==u then out[table.getn(out)+1]=m end end
    return out
  end
'''

# A squad of ten t3 at (200,215) and a gate 100 game units east: the SACU must walk.
# The shared fixture world owns group 1 (disabled): the squad is group 2, the gate group 3.
NEIGHBOUR = '''
  main=fac(100,200,200,3); door=gate(200,300,200)
  g=group(main,'t3',10); route(g)
  s=group(door,'sacu',1); route(s)
  run(2); enable(g); enable(s)
'''


class SacuCase(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev
    mod = MOD190

    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        boot(self, self.mod)

    def tearDown(self):
        try:
            self.runlua('''
              assert(dead==0,'calls on destroyed factories: '..dead..' '..tostring(deadAt))
              for _,x in ipairs(rt.groups) do assert(not x.fault,'fault '..tostring(x.fault)) end
            ''')
        finally:
            self.semantics.__exit__(None, None, None)

    def lines(self, needle):
        found = self.lua.eval('lines(%r)' % needle)
        return [found[i] for i in range(1, len(found) + 1)]


class TheLoneSacuJoinsTheNeighbour(SacuCase):
    def test_v189_never_ran_the_rule(self):
        """The control: the same world on v189 -- the SACU leaves alone, no sacu_ line."""
        self.lua = None
        boot(self, MOD189)
        self.runlua(NEIGHBOUR + '''
          runWork(6)
          assert(s.sent==1,'v189: the lone SACU was dispatched as a squad of its own, sent='..tostring(s.sent))
          assert(count(g,'sacu')==0,'v189: the neighbour never saw it')
        ''')
        self.assertEqual(self.lines('event=sacu_'), [])
        self.assertEqual(self.lines('sacu_module_missing'), [])

    def test_the_sacu_walks_to_the_neighbour_and_joins_it(self):
        self.runlua(NEIGHBOUR + '''
          runWork(6)
          assert(s.sent==0,'v190: the lone SACU is not dispatched alone, sent='..tostring(s.sent))
          assert(count(g,'sacu')==1,'the neighbour holds the SACU')
          assert(g.required.sacu==1,'the neighbour asks for it in its composition')
          assert(g.required.t3==10,'and still for its own ten')
          assert(g.sacuExtra and g.sacuExtra.sacu==true)
          local u=sacuUnits(g)[1]
          assert(u.army==1 and u.bp=='sacu')
          -- Its Moves: the cell at the gate, the walk to the neighbour's rally, the
          -- cell at the neighbour. No teleport: the walk is a Move like any other.
          local walk=walked(u)
          assert(table.getn(walk)==3,'three Moves: '..table.getn(walk))
          assert(walk[2].x==g.rally[1] and walk[2].z==g.rally[3],'the walk: '..walk[2].x..','..walk[2].z)
          assert(math.abs(walk[3].x-g.rally[1])<=20 and math.abs(walk[3].z-g.rally[3])<=20,'the cell: '..walk[3].x..','..walk[3].z)
          run(1)
          for _,e in ipairs(g.units) do if e.object==u then assert(e.sacu==true and e.phase=='held' and e.staged==true,'staged in the neighbour') end end
        ''')
        walking = self.lines('event=sacu_walking')
        self.assertEqual(len(walking), 1, walking)
        self.assertRegex(walking[0], r'group=3 .*event=sacu_walking target=2 d=100$')
        joined = self.lines('event=sacu_joined')
        self.assertEqual(len(joined), 1, joined)
        self.assertRegex(joined[0], r'group=3 .*event=sacu_joined target=2 slot=\d+ d=\d+ blueprint=sacu$')
        self.assertEqual(len(self.lines('event=member_dropped reason=sacu_joined')), 1)
        # Nothing of the squad's own staging touched the gate's unit on its way.
        self.assertEqual(self.lines('event=control_taken'), [])
        self.assertEqual(self.lines('event=external_queue_released'), [])

    def test_the_joined_sacu_departs_with_the_squad(self):
        self.runlua(NEIGHBOUR + '''
          runWork(14)
          assert(g.sent==1,'the squad departed, sent='..tostring(g.sent))
          assert(count(g,'sacu')==0 and count(g,'t3')==0,'the SACUs went with it')
          assert(g.required.sacu==nil,'the next squad is the plan again')
          run(1)
          assert(g.sacuExtra==nil,'nothing is left of the places they brought')
          joined=0
          for _,line in ipairs(lines('event=sacu_joined')) do joined=joined+1 end
          result={joined=joined}
        ''')
        joined = self.lua.eval('result.joined')
        self.assertEqual(joined, 2)
        # The departed batch carried the ten t3 and both SACUs the gate gave away.
        submitted = [line for line in self.lines('event=route_submitted') if 'group=2 ' in line]
        self.assertEqual(len(submitted), 1, submitted)
        self.assertIn('units=12', submitted[0])
        self.assertEqual(self.lines('event=sacu_place_released'), [])

    def test_the_gate_builds_the_next_sacu_once_the_first_is_given_away(self):
        self.runlua(NEIGHBOUR + '''
          runWork(6)
          assert(count(g,'sacu')==1 and ordered('sacu')==2,'the gate orders the next one at once: '..ordered('sacu'))
          runWork(5)
          assert(count(g,'sacu')==2,'and gives it away too')
        ''')


class TheRuleKeepsItsLimits(SacuCase):
    def test_the_first_of_a_pair_is_not_alone(self):
        self.runlua('''
          main=fac(100,200,200,3); door=gate(200,300,200)
          g=group(main,'t3',10); route(g)
          s=group(door,'sacu',2); route(s)
          run(2); enable(g); enable(s)
          runWork(8)
          assert(count(s,'sacu')==2 or s.sent==1,'two SACUs are a squad of their own: '..count(s,'sacu')..' sent='..tostring(s.sent))
          assert(count(g,'sacu')==0,'the neighbour got none')
        ''')
        self.assertEqual(self.lines('event=sacu_walking'), [])
        self.assertEqual(self.lines('event=sacu_joined'), [])

    def test_a_squad_already_full_is_no_target(self):
        self.runlua('''
          main=fac(100,200,200,3); door=gate(200,300,200)
          g=group(main,'t3',2); route(g)
          run(2); enable(g); runWork(3)
          -- The neighbour is full and goes; only then the gate starts.
          s=group(door,'sacu',1); route(s); run(2); enable(s)
          runWork(1)
          result={full=g.sent}
        ''')
        self.assertEqual(self.lua.eval('result.full'), 1)

    def test_without_a_target_the_sacu_waits_once_in_the_log_and_goes_its_own_way(self):
        self.runlua('''
          door=gate(200,300,200)
          s=group(door,'sacu',1); route(s); run(2); enable(s)
          runWork(6)
          assert(s.sent==1,'no squad to join: the SACU goes along its own route, sent='..tostring(s.sent))
        ''')
        waits = self.lines('event=sacu_wait')
        self.assertEqual(len(waits), 1, waits)
        self.assertIn('reason=no_target', waits[0])

    def test_two_lone_gates_do_not_send_their_sacus_to_each_other(self):
        self.runlua('''
          a=gate(200,300,200); b=gate(210,330,200)
          s1=group(a,'sacu',1); route(s1); s2=group(b,'sacu',1); route(s2)
          run(2); enable(s1); enable(s2)
          runWork(6)
          assert(s1.sent==1 and s2.sent==1,'each gate dispatched its own SACU')
        ''')
        self.assertEqual(self.lines('event=sacu_walking'), [])
        self.assertEqual(self.lines('event=sacu_joined'), [])

    def test_a_single_unit_squad_that_is_not_a_sacu_is_named_once(self):
        self.runlua('''
          main=fac(100,200,200,3); other=fac(120,260,200,3)
          g=group(main,'t3',10); route(g)
          lone=group(other,'t3',1); route(lone)
          run(2); enable(g); enable(lone)
          runWork(6)
          assert(lone.sent>=1,'a lone t3 is a squad of its own')
          assert(count(g,'t3')<=10)
        ''')
        waits = self.lines('event=sacu_wait')
        self.assertEqual(len(waits), 1, waits)
        self.assertIn('reason=not_sacu blueprint=t3', waits[0])
        self.assertEqual(self.lines('event=sacu_walking'), [])

    def test_a_sacu_of_another_army_is_no_target(self):
        self.runlua('''
          main=fac(100,200,200,3); door=gate(200,300,200)
          g=group(main,'t3',10); route(g)
          s=group(door,'sacu',1); route(s)
          run(2); enable(g); enable(s)
          -- The runtime is army 1's; the neighbour is flagged as an ally's squad.
          g.army=2
          runWork(6)
          assert(count(g,'sacu')==0,'another army')
          assert(s.sent==1,'the SACU went its own way')
        ''')
        self.assertEqual(self.lines('event=sacu_walking'), [])


class TheWalkIsGentle(SacuCase):
    def test_the_players_own_order_ends_the_walk(self):
        self.runlua(NEIGHBOUR + '''
          -- Stop the engine's legs: a Move is recorded but nobody arrives.
          local baseArrive=arrive
          function arrive() end
          runWork(5)
          local u=sacuUnits(s)[1]; assert(u,'the SACU is held by the gate')
          assert(s.sacuMoving==2,'the walk started')
          assert(table.getn(u.q)==1 and u.q[1].x==g.rally[1],'our walk is its only order')
          -- The player sends the SACU elsewhere.
          u.q={{commandType=2,x=50,y=0,z=50}}
          run(1)
          assert(s.sacuMoving==nil,'the walk ended')
          assert(s.units[1] and s.units[1].sacuManual==true)
          arrive=baseArrive
        ''')
        released = self.lines('event=sacu_released')
        self.assertEqual(len(released), 1, released)
        self.assertIn('reason=manual', released[0])

    def test_a_walk_that_stops_short_is_retried_a_bounded_number_of_times(self):
        self.runlua(NEIGHBOUR + '''
          -- The engine drops the Move each time without moving the unit.
          local baseArrive=arrive
          function arrive()
            for _,group in ipairs(rt.groups) do for _,e in ipairs(group.units) do
              local u=e.object
              if u.moveTo and e.blueprint~='sacu' then u.pos={u.moveTo[1],0,u.moveTo[3]} end
              if u.moveTo then u.moveTo=nil; u.q={} end
            end end
          end
          runWork(12)
          local u=sacuUnits(s)[1]; assert(u,'the SACU stays with the gate')
          assert(s.units[1].sacuGaveUp==true,'the rule gave up')
          local walks=0
          for _,m in ipairs(walked(u)) do if m.x==g.rally[1] and m.z==g.rally[3] then walks=walks+1 end end
          assert(walks==5,'the walk and four more: '..walks)
          arrive=baseArrive
        ''')
        released = self.lines('event=sacu_released')
        self.assertEqual(len(released), 1, released)
        self.assertIn('reason=route', released[0])
        self.assertEqual(len(self.lines('event=sacu_walking')), 5)


class ThePlaceLivesWithTheUnit(SacuCase):
    def test_a_joined_sacu_that_is_lost_does_not_hold_the_squad(self):
        self.runlua(NEIGHBOUR + '''
          runWork(6)
          assert(count(g,'sacu')==1 and g.required.sacu==1)
          local u=sacuUnits(g)[1]
          u.Dead=true
          run(3)
          assert(count(g,'sacu')==0,'the dead unit left the squad')
          assert(g.required.sacu==nil,'its place went with it')
          assert(g.sacuExtra==nil)
          runWork(10)
          assert(g.sent==1,'the squad departed without it, sent='..tostring(g.sent))
        ''')
        self.assertEqual(len(self.lines('event=sacu_place_released')), 1)


class SourceTests(unittest.TestCase):
    def test_the_overlay_is_v190(self):
        card = read(MOD190, 'mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_190"', card)
        self.assertIn('version = 190', card)
        self.assertIn("rawget(_G,'PSGComposition190')", read(MOD190, 'lua/runtime.lua'))

    def test_the_sent_counter_is_no_longer_a_truth_value(self):
        runtime = read(MOD190, 'lua/runtime.lua')
        self.assertNotIn('or g.completed or g.sent then return false end', runtime)
        self.assertNotIn('sent=other.sent==true', runtime)
        self.assertIn('if not g or not g.enabled or g.completed then return false end\n    self:SacuReconcile(g)', runtime)
        # v189 still has both.
        old = read(MOD189, 'lua/runtime.lua')
        self.assertIn('or g.completed or g.sent then return false end', old)
        self.assertIn('sent=other.sent==true', old)

    def test_what_differs_from_v189(self):
        changed = []
        for path in sorted(MOD190.rglob('*')):
            if path.is_file():
                other = MOD189 / path.relative_to(MOD190)
                if not other.exists() or other.read_bytes() != path.read_bytes():
                    changed.append(str(path.relative_to(MOD190)))
        self.assertEqual(changed, ['README.md', 'lua/runtime.lua', 'mod_info.lua'])

    def test_the_engine_limits_hold(self):
        runtime = MOD190 / 'lua/runtime.lua'
        subprocess.run([sys.executable, str(ROOT / 'tools/check_lua51_upvalues.py'), str(runtime)], check=True)
        if LUA50:
            subprocess.run([LUA50, '-e', 'assert(loadfile([[%s]]))' % runtime], check=True)


if __name__ == '__main__':
    unittest.main()
