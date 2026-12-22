"""Shared world for the v127 tests: real footprints, a move that moves, structures.

A mock. It checks the mod's own decisions (cells, orders, accounting); it does
not reproduce the engine and does not prove the game behaviour.
"""
from pathlib import Path

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD127 = ROOT / 'experiments/rally-127/PlatoonSquadGenerator'

WORLD = '''
  local function unitbp(id,motion,foot,hash,size)
    hash.MOBILE=true
    __blueprints[id]={BlueprintId=id,CategoriesHash=hash,SizeX=size or foot,SizeZ=size or foot,
      Footprint={SizeX=foot,SizeZ=foot},Physics={MotionType=motion}}
  end
  unitbp('tank','RULEUMT_Land',1,{LAND=true})
  unitbp('heavy','RULEUMT_Land',3,{LAND=true})
  unitbp('hover','RULEUMT_AmphibiousFloating',1,{LAND=true})
  unitbp('plane','RULEUMT_Air',1,{AIR=true})
  unitbp('bomber','RULEUMT_Air',3,{AIR=true})
  unitbp('frigate','RULEUMT_Water',2,{NAVAL=true})
  unitbp('battleship','RULEUMT_Water',8,{NAVAL=true})
  unitbp('modded','RULEUMT_Land',0,{LAND=true},2.4) -- footprint unset: model size

  structures={}
  function GetUnitsInRect(x0,z0,x1,z1)
    local out={}
    for _,s in ipairs(structures) do
      if s.pos[1]>=x0 and s.pos[1]<=x1 and s.pos[3]>=z0 and s.pos[3]<=z1 then table.insert(out,s) end
    end
    if table.getn(out)==0 then return nil end
    return out
  end
  -- side=nil: a blueprint without any size at all
  function building(id,x,z,side)
    local s=make(id,true); s.pos={x,0,z}; s.bp='building'
    s.EntityId=id
    function s:GetBlueprint()
      return {BlueprintId='building',Footprint=side and {SizeX=side,SizeZ=side} or nil,
        Physics=side and {SkirtSizeX=side,SkirtSizeZ=side,SkirtOffsetX=0,SkirtOffsetZ=0} or {}}
    end
    function s:GetCollisionExtents() error('no collision box') end
    table.insert(structures,s)
    return s
  end

  moves={}
  function IssueMove(units,p)
    table.insert(calls,{'rally',units,p})
    for _,u in ipairs(units) do
      table.insert(moves,{unit=u,x=p[1],z=p[3]})
      u.q={{commandType=2,x=p[1],y=p[2],z=p[3]}}; u.moveTo={p[1],p[2] or 0,p[3]}
    end
  end
  nextId=1000
  function produce(f,bp,x,z)
    nextId=nextId+1
    local u=make(nextId,false); u.bp=bp; u.pos={x or f.pos[1]+10,0,z or f.pos[3]}; u.EntityId=nextId
    local hash=__blueprints[bp].CategoriesHash
    u.land=hash.LAND or false; u.air=hash.AIR or false; u.naval=hash.NAVAL or false
    f:Event('start',u); f:Event('built',u)
    return u
  end
  -- The engine carries out every order it holds.
  function arriveOrders()
    for _,e in ipairs(g.units) do
      local u=e.object
      if u.moveTo then u.pos={u.moveTo[1],0,u.moveTo[3]}; u.moveTo=nil; u.q={} end
    end
  end
  function step(ticks) now=now+(ticks or 10); rt:Tick() end
  function logCount(needle)
    local n=0
    for _,s in ipairs(logs) do if string.find(tostring(s),needle,1,true) then n=n+1 end end
    return n
  end
  function logHas(needle) return logCount(needle)>0 end
  function plan(...)
    local items={}
    for i=1,table.getn(arg),2 do table.insert(items,{blueprint=arg[i],count=arg[i+1]}) end
    local r=rt:SavePlans(g,{{items=items,repeats=1}},true)
    assert(r.key=='plans_saved',tostring(r.key))
  end
  function root:CanBuild(bp) return __blueprints[bp]~=nil end
  g.retryIdleMoves=false
  setup()
  -- Cells of tracked units: no two may overlap within one plane.
  function checkCells()
    for i,a in ipairs(g.grid.slots) do for j,b in ipairs(g.grid.slots) do
      if i<j and a.plane==b.plane and not a.forced and not b.forced then
        local reach=(a.width+b.width)/2-0.02
        assert(math.abs(a.x-b.x)>=reach or math.abs(a.z-b.z)>=reach,
          'cells overlap: '..a.x..':'..a.z..' '..b.x..':'..b.z)
      end
    end end
  end
  function box(units)
    local x0,x1,z0,z1=100000,-100000,100000,-100000
    for _,u in ipairs(units) do
      x0=math.min(x0,u.pos[1]); x1=math.max(x1,u.pos[1]); z0=math.min(z0,u.pos[3]); z1=math.max(z1,u.pos[3])
    end
    return x0,x1,z0,z1
  end
'''


def boot(case, world=WORLD):
    old = fixture.MOD
    fixture.MOD = MOD127
    try:
        fixture.PlaytestRuntimeTests.setUp(case)
    finally:
        fixture.MOD = old
    # Not present in the game's Lua 5.0.
    case.lua.execute('math.huge=nil')
    if world:
        case.lua.execute(world)
