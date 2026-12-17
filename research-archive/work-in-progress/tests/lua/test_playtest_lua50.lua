-- Standard Lua 5.0 smoke test; mocks only, not a native game launch.
local env=setmetatable({}, {__index=_G})
local chunk=assert(loadfile('mods/current/PlatoonSquadGenerator/lua/runtime.lua'))
setfenv(chunk,env); chunk()
Runtime=env.GetRuntime()

now=0; calls={}; logs={}; Sync={}; threads={}
categories={FACTORY='factory',MOBILE='mobile',ALLUNITS='all'}
ArmyBrains={{Human=true},{Human=false}}
ScenarioInfo={size={512,512}}
function EntityCategoryContains(cat,u) return cat=='all' or u[cat]==true end
function GetGameTick() return now end
function GetTerrainHeight(x,z) return 0 end
function GetSurfaceHeight(x,z) return 0 end
function WARN(s) table.insert(logs,s) end
LOG=WARN
function ForkThread(fn) table.insert(threads,fn) end
function WaitTicks(n) coroutine.yield(n) end
function make(id,isfactory,army)
  local u={id=id,army=army or 1,factory=isfactory or false,mobile=not isfactory,
    pos={20,0,20},bp=isfactory and 'factory' or 'tank',callbacks={},paused=true,
    q={},fraction=1}
  function u:CanBuild(bp) return bp=='tank' or bp=='scout' end
  function u:GetArmy() return self.army end
  function u:GetEntityId() return self.id end
  function u:GetBlueprint() return {BlueprintId=self.bp} end
  function u:GetRallyPoint() return self.rally end
  function u:GetGuardedUnit() return self.guard end
  function u:GetCommandQueue() return self.q end
  function u:GetPosition() return self.pos end
  function u:IsPaused() return self.paused end
  function u:GetFractionComplete() return self.fraction end
  function u:IsUnitState(s) return s=='Attached' and self.attached end
  function u:AddUnitCallback(fn,kind)
    self.callbacks[kind]=self.callbacks[kind] or {}
    table.insert(self.callbacks[kind],fn)
  end
  function u:AddOnStartBuildCallback(fn) self:AddUnitCallback(fn,'start') end
  function u:AddOnUnitBuiltCallback(fn,cat) assert(cat=='all'); self:AddUnitCallback(fn,'built') end
  function u:Event(kind,unit)
    for _,fn in ipairs(self.callbacks[kind] or {}) do fn(self,unit) end
  end
  return u
end
function IssueClearFactoryCommands(units) end
function IssueFactoryRallyPoint(units,p) for _,u in ipairs(units) do u.rally=p end end
function IssueClearCommands(units) for _,u in ipairs(units) do u.q={} end end
function IssueMove(units,p)
  table.insert(calls,{'rally',units,p})
  for _,u in ipairs(units) do u.q={{commandType=2,x=p[1],y=p[2],z=p[3]}} end
end
function IssueFormMove(units,p,f,a) table.insert(calls,{'move',units,p,f,a}) end
function IssueFormPatrol(units,p,f,a) table.insert(calls,{'patrol',units,p,f,a}) end
function template(f)
  f.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}
end
rt=Runtime.New(); root=make(10,true); template(root)
assert(rt:Configure(1,root)); g=rt.current[1]
function action(name,units,p) return rt:Action(1,name,units or {},p) end
function setup()
  action('rally',{}, {50,0,50}); action('move',{}, {100,0,100})
  action('patrol',{}, {120,0,120})
end
function build(f,id,bp)
  local u=make(id,false); u.bp=bp or 'tank'; u.pos={30,0,20}
  f:Event('start',u); f:Event('built',u); return u
end
function arrive(u) u.pos={50,0,50}; u.q={} end

setup()
a=build(root,101); b=build(root,102)
now=30; rt:Tick(); arrive(a); arrive(b); rt:Tick(); rt:Tick()
assert(g.sent==1 and table.getn(g.units)==0)
assert(table.getn(calls)==2 and calls[1][1]=='move' and calls[2][1]=='patrol')
c=build(root,103); d=build(root,104)
now=60; rt:Tick(); arrive(c); arrive(d); rt:Tick()
assert(g.sent==2 and table.getn(calls)==4)
assert(rt:Action(1,'plans_save',{},nil,{plans={
    {items={{blueprint='scout',count=1}},repeats=1},
    {items={{blueprint='tank',count=2}},repeats=1},
}}).key=='plans_saved')
e=build(root,105,'scout'); arrive(e); now=90; rt:Tick()
assert(g.sent==3 and g.planIndex==2)
f=build(root,106); h=build(root,107); arrive(f); arrive(h); now=120; rt:Tick()
assert(g.sent==4 and g.planIndex==1)
assert(rt:Snapshot(1).arrived==0)
for _,path in ipairs({
    'lua/service.lua', 'lua/ui.lua', 'lua/localization.lua', 'lua/map_markers.lua', 'lua/factory_counters.lua', 'mod_info.lua',
    'hook/lua/SimCallbacks.lua', 'hook/lua/UserSync.lua',
    'hook/lua/ui/game/gamemain.lua',
}) do assert(loadfile('mods/current/PlatoonSquadGenerator/' .. path)) end
print('Playtest gameplay cycle and hook syntax: Lua 5.0 OK (mocks only)')
