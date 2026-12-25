"""v128: an arrived aircraft that lands beside its cell stays in the squad.

The landing model repeats the reconstructed engine search (faf-re b0bf0d6,
CUnitMotion / Unit::PrepareMove): rings every two footprint sides around the
target, stop at the first ring with dry ground or after 900 candidates. It is a
mock of a reconstruction: the game itself still has to confirm it.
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
MOD = Path(os.environ.get('PSG_V128_TEST_MOD', MOD128))  # lets the v127 code be run for comparison

LANDING = '''
  for _,id in ipairs({'plane','bomber'}) do __blueprints[id].Air={CanFly=true,AutoLandTime=1} end
  __blueprints.hoverer={BlueprintId='hoverer',CategoriesHash={AIR=true,MOBILE=true},SizeX=1,SizeZ=1,
    Footprint={SizeX=1,SizeZ=1},Physics={MotionType='RULEUMT_Air'},Air={CanFly=true}}
  dry=function(x,z) return true end
  local function side(bp) return __blueprints[bp].Footprint.SizeX end
  local function search(u)
    local tx,tz,step=u.target[1],u.target[3],2*side(u.bp)
    if dry(tx,tz) then return tx,tz end
    local ring,checked=1,0
    while true do
      local best,bx,bz
      for i=-ring,ring do
        local dz=(i==-ring or i==ring) and 1 or 2*ring
        for j=-ring,ring,dz do
          checked=checked+1
          local x,z=tx+i*step,tz+j*step
          if dry(x,z) then
            local d=(x-u.pos[1])*(x-u.pos[1])+(z-u.pos[3])*(z-u.pos[3])
            if not best or d<best then best=d; bx=x; bz=z end
          end
        end
      end
      if best then return bx,bz end
      if checked>=900 then return nil end
      ring=ring+1
    end
  end
  -- One second of flight: reach the target, or land after a second of idling.
  function fly()
    for _,e in ipairs(g.units) do
      local u=e.object
      if u.moveTo then
        u.target=u.moveTo; u.pos={u.moveTo[1],0,u.moveTo[3]}; u.moveTo=nil; u.q={}; u.idleAt=now; u.down=nil
      elseif u.target and not u.down and table.getn(u.q)==0 and now-u.idleAt>=10 and __blueprints[u.bp].Air
        and __blueprints[u.bp].Air.AutoLandTime then
        local x,z=search(u)
        if x then u.pos={x,0,z}; u.down=true end
      end
    end
  end
  function run(n) for i=1,n do step(10); fly() end end
  function make5(bp) for i=1,5 do produce(root,bp or 'plane') end end
'''


class LandingTests(unittest.TestCase):
    def setUp(self):
        old, v127.MOD127 = v127.MOD127, MOD
        try:
            v127.boot(self)
        finally:
            v127.MOD127 = old
        self.lua.execute(LANDING)

    def test_shore_landing_keeps_the_waiting_squad(self):
        self.lua.execute('''
          plan('plane',6); dry=function(x,z) return x<=g.rally[1]-24 end
          make5(); run(200)
          local far=0
          for _,e in ipairs(g.units) do if math.abs(e.object.pos[1]-e.slot.x)>20 then far=far+1 end end
          assert(far>0,'the case must cross the old limit')
          assert(table.getn(g.units)==5 and g.released==0,'released='..g.released)
          assert(table.getn(moves)==5,'one order per aircraft, got '..table.getn(moves))
          assert(not logHas('displaced_') and logCount('landed_aside')==5,logCount('landed_aside'))
          assert(not g.production or g.production.blocked==nil)
          produce(root,'plane'); run(5)
          assert(g.sent==1 and g.released==0,'sent='..g.sent)
        ''')

    def test_reach_follows_the_footprint(self):
        self.lua.execute('''
          plan('bomber',6); dry=function(x,z) return x<=g.rally[1]-70 end
          make5('bomber'); run(200)
          assert(table.getn(g.units)==5 and g.released==0 and table.getn(moves)==5)
          produce(root,'bomber'); run(5); assert(g.sent==1)
        ''')

    def test_no_dry_ground_at_all_leaves_it_above_its_cell(self):
        self.lua.execute('''
          plan('plane',6); dry=function() return false end
          make5(); run(100)
          assert(table.getn(g.units)==5 and table.getn(moves)==5 and not logHas('landed_aside'))
          produce(root,'plane'); run(5); assert(g.sent==1)
        ''')

    def test_farther_than_the_engine_can_land_is_still_displaced(self):
        self.lua.execute('''
          plan('plane',6); make5(); run(5)
          local u=g.units[1].object; u.pos={u.pos[1]-60,0,u.pos[3]}
          step(10); assert(logHas('displaced_retry'))
        ''')

    def test_aircraft_that_never_lands_keeps_the_old_limit(self):
        self.lua.execute('''
          plan('hoverer',6); make5('hoverer'); run(5)
          local u=g.units[1].object; u.pos={u.pos[1]-25,0,u.pos[3]}
          step(10); assert(logHas('displaced_retry') and not logHas('landed_aside'))
        ''')

    def test_ground_unit_keeps_the_old_limit(self):
        self.lua.execute('''
          plan('tank',6); make5('tank'); run(5)
          local u=g.units[1].object; u.pos={u.pos[1]-25,0,u.pos[3]}
          step(10); assert(logHas('displaced_retry') and not logHas('landed_aside'))
        ''')

    def test_player_order_still_releases_a_landed_aircraft(self):
        self.lua.execute('''
          plan('plane',6); dry=function(x,z) return x<=g.rally[1]-24 end
          make5(); run(10)
          local u=g.units[1].object
          u.q={{commandType=2,x=u.pos[1]-60,y=0,z=u.pos[3]}}
          step(10); assert(table.getn(g.units)==4 and g.released==1)
        ''')

    def test_stop_on_the_way_is_not_a_landing(self):
        self.lua.execute('''
          plan('plane',6); produce(root,'plane'); step(10); step(30)
          local e=g.units[1]; local u=e.object; assert(e.stage and u.moveTo)
          u.moveTo=nil; u.q={}; u.pos={e.stage.target[1]-25,0,e.stage.target[3]}
          for i=1,17 do step(10) end
          assert(g.released==1 and logHas('approach_ambiguous_stop'),g.released)
        ''')

    def test_landing_during_a_pause_is_counted_afterwards(self):
        self.lua.execute('''
          plan('plane',6); dry=function(x,z) return x<=g.rally[1]-24 end
          make5(); for i=1,10 do step(10); if table.getn(moves)==5 then break end end
          assert(table.getn(moves)==5)
          g.paused=true; run(10); assert(g.units[1].stage)
          g.paused=false; run(30)
          assert(table.getn(g.units)==5 and g.released==0 and table.getn(moves)==5,g.released)
          for _,e in ipairs(g.units) do assert(e.staged) end
        ''')

    def test_moved_rally_calls_the_landed_squad_over(self):
        self.lua.execute('''
          plan('plane',6); dry=function(x,z) return x<=g.rally[1]-24 end
          make5(); run(10); local before=table.getn(moves)
          dry=function() return true end
          action('rally',{},{150,0,150}); run(10)
          assert(table.getn(moves)==before+5,table.getn(moves)-before)
          for _,e in ipairs(g.units) do
            assert(e.staged and not e.landed and math.abs(e.object.pos[1]-150)<20)
          end
        ''')

    def test_grid_rebuild_at_the_same_rally_does_not_lift_them(self):
        self.lua.execute('''
          plan('plane',6); dry=function(x,z) return x<=g.rally[1]-24 end
          make5(); run(10); local before=table.getn(moves)
          plan('plane',7); run(30)
          assert(logHas('grid_carried'),'the grid must be rebuilt')
          assert(table.getn(moves)==before and table.getn(g.units)==5,table.getn(moves)-before)
          produce(root,'plane'); produce(root,'plane'); run(5); assert(g.sent==1)
        ''')


@unittest.skipUnless(os.environ.get('LUA50'), 'set LUA50 to a stock Lua 5.0 executable')
class V128Lua50Tests(unittest.TestCase):
    def run50(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'case.lua'
            path.write_text(text, encoding='utf-8')
            return subprocess.run([os.environ['LUA50'], str(path)], capture_output=True, text=True, timeout=60)

    def test_every_source_compiles(self):
        lines = ["assert(_VERSION=='Lua 5.0' or string.find(_VERSION,'Lua 5.0',1,true),_VERSION)"]
        for source in sorted(MOD128.rglob('*.lua')):
            lines.append(f"assert(loadfile([[{source}]]))")
        result = self.run50('\n'.join(lines))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_shore_landing_cycle(self):
        source = Path(fixture.__file__).read_text(encoding='utf-8')
        world = re.search(r"self\.lua\.execute\(\'\'\'(.*?)\'\'\'\)", source, re.S).group(1)
        name = re.search(r'PSGChainDiagnostics\d+', (MOD128 / 'lua/runtime.lua').read_text(encoding='utf-8')).group(0)
        module = MOD128 / 'lua/succession.lua'  # v131
        succession = f'PSGSuccession131=assert(loadfile([[{module}]]))()' if module.exists() else ''
        module = MOD128 / 'lua/composition.lua'  # v132+
        version = re.search(r'rally-(\d+)', str(module)).group(1)
        succession += f' PSGComposition{version}=assert(loadfile([[{module}]]))()' if module.exists() else ''
        result = self.run50(f"""
          {name}=assert(loadfile([[{MOD128}/lua/chain_diagnostics.lua]]))()
          L=assert(loadfile([[{MOD128}/lua/localization.lua]]))()
          {succession}
          Runtime=assert(loadfile([[{MOD128}/lua/runtime.lua]]))()
          {world}
          {v127.WORLD}
          {LANDING}
          plan('plane',6); dry=function(x,z) return x<=g.rally[1]-24 end
          make5(); run(60); plan('plane',7); run(20)
          assert(table.getn(g.units)==5 and g.released==0 and table.getn(moves)==5)
          assert(logCount('landed_aside')>=5)
          produce(root,'plane'); produce(root,'plane'); run(5)
          assert(g.sent==1 and not g.fault,tostring(g.fault))
          print('cycle ok')
        """)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn('cycle ok', result.stdout)


if __name__ == '__main__':
    unittest.main()
