-- Bounded, allocation-light performance counters for the v107 lag diagnosis.
-- This module only measures; it never changes gameplay decisions and never
-- throws into a caller.  Every log line it writes is capped, because an
-- unbounded diagnostic log is itself a lag source (game_28263638 produced
-- 40 MB from per-frame tracebacks).
--
-- FAF/Lua 5.0 constraints kept here:
--   * no table.pack, no goto, no integer division;
--   * table.getn instead of the length operator on string keys is fine either
--     way, but getn keeps this file readable next to the rest of the mod;
--   * engine globals are read through rawget(_G, ...) so the strict module
--     environment cannot turn a missing global into an error.
local M={enabled=true,available=false,sections={},order={},reports=0,
    MAX_REPORTS=120,stopped=false,slowLogged=0,MAX_SLOW=12,
    frames={n=0,total=0,max=0,over33=0,over50=0,over100=0,worst=0}}

-- v110: FA/LuaPlus reports engine-provided functions as 'cfunction', not
-- 'function'.  game_28292578.log proved it: `type(Unit.GetNumBuildOrders)` is
-- 'cfunction', so every `type(x)=='function'` capability check rejected the
-- engine API itself (production_queue_unknown, silently dropped [PSG_PERF]
-- lines, missing unit icons).  Every callability check goes through this helper.
local function callable(value)
    local t=type(value)
    return t=='function' or t=='cfunction'
end

-- v114: game_28292730 proved the clock probe failed in the field:
-- `[PSG_PLAYTEST_UI] api types ... clock=nil,available=false` and
-- `[PSG_PERF] sim_init ... clock=nil,available=false`.  With clock==nil every
-- Perf.Add/Since is a no-op, so the ui_work/sim timing columns required for
-- the lag question (O-4) never appeared.  os.clock is tried first (as before);
-- when it is absent or not a number, fall back to the engine's WALL-clock
-- seconds: GetSystemTimeSeconds/CurrentTime in the UI (engine/User.lua) and
-- GetSystemTimeSecondsOnlyForProfileUse in the sim (engine/Sim.lua, the clock
-- FAF's own SimCallbacks.lua uses for timing).  Game-time seconds are NOT a
-- fallback here: GetGameTimeSeconds only moves per tick (and pauses with the
-- game), so a Since() would measure 0.00 inside a tick and hide the cost.
-- Every global is read with rawget(_G, ...) because the module environment
-- forwards missing names to strict _G, which raises.
local clock=nil
local clockName=nil
local function readClock(candidate)
    if not callable(candidate) then return nil end
    local ok,value=pcall(candidate)
    if ok and type(value)=='number' and value==value then return value end
    return nil
end
local oslib=rawget(_G,'os')
if type(oslib)=='table' then
    local candidate=rawget(oslib,'clock')
    if readClock(candidate)~=nil then clock=candidate; clockName='os.clock' end
end
if clock==nil then
    local names={'GetSystemTimeSeconds','CurrentTime',
        'GetSystemTimeSecondsOnlyForProfileUse'}
    local i
    for i=1,table.getn(names) do
        local candidate=rawget(_G,names[i])
        if readClock(candidate)~=nil then clock=candidate; clockName=names[i]; break end
    end
end
M.available=clock~=nil
M.clockName=clockName

local function logger()
    local log=rawget(_G,'LOG')
    if callable(log) then return log end
    local warn=rawget(_G,'WARN')
    if callable(warn) then return warn end
    return nil
end

-- One protected write.  pcall here costs nothing in the hot path because this
-- function is only called from Report/SlowFrame, not per frame or per tick.
-- One-shot view of the engine's own function types, so a log can prove which
-- flavour this client really is instead of requiring another guess.
function M.ApiTypes()
    return 'LOG=' .. type(rawget(_G,'LOG')) .. ',WARN=' .. type(rawget(_G,'WARN'))
        .. ',clock=' .. type(clock) .. ',available=' .. tostring(M.available)
        .. ',source=' .. tostring(M.clockName or 'none')
end

local function emit(text)
    local log=logger()
    if not log then return false end
    local ok=pcall(log,text)
    return ok and true or false
end

function M.Now()
    if clock==nil then return nil end
    local ok,value=pcall(clock)
    if ok and type(value)=='number' then return value end
    return nil
end

-- Difference to a previous Now() value.  Callers use this instead of comparing
-- clocks themselves, so a missing clock cannot turn into an arithmetic error.
function M.Since(start)
    if type(start)~='number' then return nil end
    local now=M.Now()
    if now==nil then return nil end
    return now-start
end

local function section(name,counted)
    local s=M.sections[name]
    if not s then
        s={n=0,total=0,max=0,count=0}
        M.sections[name]=s
        table.insert(M.order,name)
    end
    if counted then s.count=(s.count or 0)+counted end
    return s
end

-- Add one duration sample (seconds).
function M.Add(name,dt)
    if not M.enabled or type(dt)~='number' or dt~=dt then return end
    if dt<0 then dt=0 end
    local s=section(name)
    s.n=s.n+1; s.total=s.total+dt
    if dt>s.max then s.max=dt end
end

-- Add one occurrence count (publishes, skipped publishes, frames, ...).
function M.Count(name,amount)
    if not M.enabled then return end
    local s=section(name,tonumber(amount) or 1)
    if s.n==0 then s.n=0 end
    return s
end

local function milliseconds(value)
    if type(value)~='number' or value~=value then return '0.00' end
    return string.format('%.2f',value*1000)
end

local function buildParts()
    local parts={}
    local i
    for i=1,table.getn(M.order) do
        local name=M.order[i]
        local s=M.sections[name]
        if (s.count or 0)>0 then table.insert(parts,name..'#'..tostring(s.count)) end
        if s.n>0 then
            table.insert(parts,name..'='..milliseconds(s.total/s.n)..'/'..milliseconds(s.max))
        end
        s.n=0; s.total=0; s.max=0; s.count=0
    end
    return parts
end

-- Emit one compact line for a whole window and reset the window counters.
-- Returns false once the report budget is exhausted, so a long session cannot
-- grow the log without bound.
-- v182: the Lua heap of this lane in kilobytes, as `gcinfo()` reports it
-- (Lua 5.0: bytes in use and the next collection threshold, both in KB).  The
-- engine's own `Heap:` line is the whole process; this one says what the Lua
-- state holds, which is what a mod can be blamed for.  Logged only -- never a
-- decision, the number differs between clients.
function M.HeapText()
    local probe=rawget(_G,'gcinfo')
    if not callable(probe) then return '' end
    local ok,used,threshold=pcall(probe)
    if not ok or type(used)~='number' or used~=used then return '' end
    local text=' heap_kb='..tostring(math.floor(used))
    if type(threshold)=='number' and threshold==threshold then
        text=text..' gc_threshold_kb='..tostring(math.floor(threshold))
    end
    return text
end

function M.Report(prefix,extra)
    if not M.enabled then return false end
    if M.stopped then return false end
    if M.reports>=M.MAX_REPORTS then
        M.stopped=true
        emit(prefix..' reporting=stopped reason=cap lines='..tostring(M.MAX_REPORTS))
        return false
    end
    local parts=buildParts()
    M.reports=M.reports+1
    local line=prefix..' win='..tostring(M.reports)..M.HeapText()
    if type(extra)=='string' and string.len(extra)>0 then line=line..' '..extra end
    if table.getn(parts)>0 then line=line..' '..table.concat(parts,' ') end
    return emit(line)
end

-- Accumulate one UI frame duration (seconds) for the frame-health window.
function M.Frame(dt)
    if not M.enabled or type(dt)~='number' or dt~=dt then return end
    if dt<0 then dt=0 end
    local f=M.frames
    f.n=f.n+1; f.total=f.total+dt
    if dt>f.max then f.max=dt end
    if dt>f.worst then f.worst=dt end
    if dt>0.033 then f.over33=f.over33+1 end
    if dt>0.050 then f.over50=f.over50+1 end
    if dt>0.100 then f.over100=f.over100+1 end
end

-- Frame-health line: this is the measurement that can confirm or rule out
-- real client-side lag for the whole session, independent of the mod's own
-- work.  fps is derived from the measured average frame time.
function M.FrameReport(prefix,extra)
    if not M.enabled then return false end
    local f=M.frames
    if f.n==0 then return false end
    if M.reports>=M.MAX_REPORTS then M.stopped=true; return false end
    local average=f.total/f.n
    local fps=0
    if average>0 then fps=1/average end
    M.reports=M.reports+1
    local line=prefix..' frames='..tostring(f.n)
        ..' fps='..string.format('%.1f',fps)
        ..' avg_ms='..milliseconds(average)
        ..' max_ms='..milliseconds(f.max)
        ..' over33='..tostring(f.over33)
        ..' over50='..tostring(f.over50)
        ..' over100='..tostring(f.over100)
    if type(extra)=='string' and string.len(extra)>0 then line=line..' '..extra end
    f.n=0; f.total=0; f.max=0; f.over33=0; f.over50=0; f.over100=0
    return emit(line)
end

-- A bounded record of the worst frames, so a reported stutter can be matched
-- to a log position.  Only frames above one tenth of a second are recorded,
-- and only MAX_SLOW lines per session.
function M.SlowFrame(dt,detail)
    if not M.enabled then return false end
    if type(dt)~='number' or dt~=dt or dt<0.1 then return false end
    if M.slowLogged>=M.MAX_SLOW then return false end
    M.slowLogged=M.slowLogged+1
    local line='[PSG_PERF] slow_frame dt_ms='..milliseconds(dt)
        ..' frame='..tostring(M.slowLogged)
    if type(detail)=='string' and string.len(detail)>0 then line=line..' '..detail end
    return emit(line)
end

function M.Reset()
    local i
    for i=1,table.getn(M.order) do
        local s=M.sections[M.order[i]]
        s.n=0; s.total=0; s.max=0; s.count=0
    end
    M.frames={n=0,total=0,max=0,over33=0,over50=0,over100=0,worst=0}
    M.reports=0; M.stopped=false; M.slowLogged=0
end

function M.SnapshotOf(name)
    local s=M.sections[name]
    if not s then return {n=0,total=0,max=0,count=0} end
    return {n=s.n,total=s.total,max=s.max,count=s.count or 0}
end

-- import() returns a module environment in FAF, whereas the test harness
-- executes this file directly and receives the returned table.
function GetPerf() return M end
return M
