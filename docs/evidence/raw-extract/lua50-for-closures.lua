-- E-43: closures created in a `for` body and called AFTER the loop.
-- Run with stock Lua 5.0 (the CI build) and with Lua 5.1 and compare:
--   LUA50:  generic-for ipairs: nil/nil nil/nil nil/nil
--           generic-for + inner local: move/1 attack/2 patrol/3
--           numeric-for: 3 3 3
--           while + local: 1 2 3
--   Lua 5.1: move/1 attack/2 patrol/3 in both generic cases, 1 2 3 in numeric.
local defs={{waypoint='move'},{waypoint='attack'},{waypoint='patrol'}}

-- 1. the shape of ui.lua:2732 (waypoint icons): the handler reads the loop variable
local fns={}
for index,definition in ipairs(defs) do
    fns[index]=function() return tostring(definition and definition.waypoint)..'/'..tostring(index) end
end
local out={}
for i=1,3 do table.insert(out,fns[i]()) end
print('generic-for ipairs: '..table.concat(out,' '))

-- 2. the fix: copy the loop variables into body locals before creating the closure
local fns2={}
for index,definition in ipairs(defs) do
    local def=definition; local idx=index
    fns2[index]=function() return tostring(def.waypoint)..'/'..tostring(idx) end
end
out={}
for i=1,3 do table.insert(out,fns2[i]()) end
print('generic-for + inner local: '..table.concat(out,' '))

-- 3. the shape of ui.lua:2635 (trajectory rows): numeric for keeps the last value
local fns3={}
for i=1,3 do fns3[i]=function() return i end end
print('numeric-for: '..fns3[1]()..' '..fns3[2]()..' '..fns3[3]())

-- 4. a body local is per iteration in every Lua version
local fns4={}; local i=1
while i<=3 do local j=i; fns4[i]=function() return j end; i=i+1 end
print('while + local: '..fns4[1]()..' '..fns4[2]()..' '..fns4[3]())

-- 5. what the icon handler itself does on stock 5.0: indexing the nil loop variable raises
local fns5={}
for index,definition in ipairs(defs) do
    fns5[index]=function() return definition.waypoint end
end
local ok,err=pcall(fns5[1])
print('direct index after loop: ok='..tostring(ok)..' err='..tostring(err))
