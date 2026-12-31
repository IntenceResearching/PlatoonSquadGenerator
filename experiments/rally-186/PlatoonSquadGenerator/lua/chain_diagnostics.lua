-- Bounded, return-transparent diagnostics for the v105 order -> factory ->
-- rally -> dispatch chain.  FAF uses Lua 5.0-style varargs: the hidden arg
-- table and arg.n retain nil positions.  Do not replace these pack/unpack
-- helpers with Lua 5.1-only table.pack or a fixed number of return values.
local M={Errors={},ErrorCount=0,LogCount=0,LastError=nil}
local nativePcall=pcall
local nativeError=error
local nativeUnpack=unpack
local nativeTostring=tostring
local PREFIX='[PSG_CHAIN]'
local MAX_DEPTH=24
local MAX_NAME=64
local MAX_PATH=1024
local MAX_CAUSE=512
local MAX_ERRORS=32
local MAX_LOGS=64
local LOGS_PER_TICK=4
local stack={}
local depth=0
local sequence=0
local logWindowTick=nil
local logWindowCount=0

local function pack(...)
    return arg
end
-- FAF Lua 5.0's unpack(list) ignores optional range arguments and uses list.n;
-- Lua 5.1 and LuaPlus 5.1 accept the range.  Use a direct full-range unpack
-- when n already matches; otherwise shift into a fresh, explicitly sized table
-- so both forms return exactly the requested positions, including nils.
local function unpackValues(values,first,last)
    local count=last-first+1
    if count<=0 then return end
    if first==1 and values.n==last then
        return nativeUnpack(values,1,last)
    end
    local shifted={n=count}
    for i=1,count do shifted[i]=values[first+i-1] end
    return nativeUnpack(shifted,1,count)
end
local function scalar(value)
    local result=pack(nativePcall(nativeTostring,value))
    if result[1] and type(result[2])=='string' then return result[2] end
    return '<unprintable '..type(value)..'>'
end
local function argumentCount(values)
    if not values then return 0 end
    return values.n or table.getn(values)
end
-- v110: FA/LuaPlus reports engine-provided functions as 'cfunction', not
-- 'function'.  game_28292578.log proved it: `type(Unit.GetNumBuildOrders)` is
-- 'cfunction', so every `type(x)=='function'` capability check rejected the
-- engine API itself (production_queue_unknown, silently dropped [PSG_PERF]
-- lines, missing unit icons).  Every callability check goes through this helper.
local function callable(value)
    local t=type(value)
    return t=='function' or t=='cfunction'
end

local function currentPath()
    if depth==0 then return 'unwrapped' end
    local parts={}
    for i=1,depth do parts[i]=stack[i] end
    local result=table.concat(parts,'>')
    if string.len(result)>MAX_PATH then
        result=string.sub(result,1,MAX_PATH-3)..'...'
    end
    return result
end
local function gameTick()
    local getter=rawget(_G,'GetGameTick')
    if not callable(getter) then return nil end
    local result=pack(nativePcall(getter))
    if result[1] and type(result[2])=='number' then return result[2] end
    return nil
end
local function emit(text)
    local tick=gameTick()
    if tick~=nil then
        if tick~=logWindowTick then
            logWindowTick=tick; logWindowCount=0
        end
        if logWindowCount>=LOGS_PER_TICK then return end
        logWindowCount=logWindowCount+1
    end
    if M.LogCount>=MAX_LOGS then return end
    M.LogCount=M.LogCount+1
    local logger=rawget(_G,'WARN') or rawget(_G,'LOG')
    if callable(logger) then
        -- Logging must never replace the original exception or recurse into
        -- the diagnostic wrapper.
        nativePcall(logger,text)
    end
end
local function annotate(err)
    -- error(err) at the default level prepends source:line before an already
    -- annotated string.  Recognize the marker anywhere so nested rethrows keep
    -- the original id/path instead of minting one id per wrapper.
    if type(err)=='string' and string.find(err,'%[PSG_CHAIN%] errorId=PSG%-%d+ path=') then
        return err
    end
    sequence=sequence+1
    local id=string.format('PSG-%06d',sequence)
    local cause=string.gsub(scalar(err),'[%c%s]+',' ')
    if string.len(cause)>MAX_CAUSE then cause=string.sub(cause,1,MAX_CAUSE-3)..'...' end
    local text=PREFIX..' errorId='..id..' path='..currentPath()..' cause='..cause
    M.LastError=text
    M.ErrorCount=M.ErrorCount+1
    table.insert(M.Errors,text)
    if table.getn(M.Errors)>MAX_ERRORS then table.remove(M.Errors,1) end
    return text
end

function M.Annotate(err)
    return annotate(err)
end
function M.Report(err)
    -- Annotation is deliberately silent: existing fail-closed handlers already
    -- own their log lines.  New boundaries can opt into this throttled report
    -- without double-logging every protected native read.
    local text=annotate(err)
    emit(text)
    return text
end
function M.Enter(name)
    if depth>=MAX_DEPTH then return false end
    depth=depth+1
    -- v182: a short string is stored as it is. scalar() packs two vararg
    -- tables per call (Lua 5.0 builds `arg` for every vararg call); on the
    -- per-unit, per-tick path that was most of the mod's garbage.
    if type(name)=='string' and string.len(name)<=MAX_NAME then
        stack[depth]=name
    else
        stack[depth]=string.sub(scalar(name or 'unknown'),1,MAX_NAME)
    end
    return true
end
function M.Leave()
    if depth>0 then
        stack[depth]=nil
        depth=depth-1
    end
end
function M.Pcall(fn,...)
    local args=arg or {n=0}
    local n=argumentCount(args)
    local result=pack(nativePcall(fn,unpackValues(args,1,n)))
    if not result[1] then
        result[2]=annotate(result[2])
        result.n=2
    end
    return unpackValues(result,1,result.n)
end
-- v182: the wrapper is the hottest code of the mod -- `own`, `queue`,
-- `position` and the like are wrapped and run for every tracked unit on every
-- pass.  Measured in Lua 5.0 (tests/test_v182_memory.py): the v181 wrapper
-- allocated 1008 bytes per call -- five vararg `arg` tables (the wrapper's own,
-- two in scalar() through M.Enter, two in M.Pcall) plus two shifted tables of
-- unpackValues -- which was more garbage per second than the closure churn
-- that Supreme Commander Domain fixed in its v67 (docs/research/SCD-MEMORY-LEAK.md).
-- Now: the label is made once per wrapper, the protected call is the native
-- pcall with the same annotation, and up to four results are returned without
-- a shifted table.  Return positions, including nils, are unchanged: a fixed
-- `return a,b` returns two values even when b is nil.
function M.Wrap(name,fn)
    if not callable(fn) then nativeError('diagnostic wrapper requires a function: '..scalar(name),0) end
    local label=string.sub(scalar(name or 'unknown'),1,MAX_NAME)
    return function(...)
        local args=arg or {n=0}
        local n=argumentCount(args)
        if depth>=MAX_DEPTH then
            nativeError(annotate('recursive diagnostic depth exceeded at '..label),0)
        end
        depth=depth+1
        stack[depth]=label
        local result=pack(nativePcall(fn,unpackValues(args,1,n)))
        if not result[1] then
            -- annotated while this label is still on the path, as M.Pcall did
            local text=annotate(result[2])
            M.Leave()
            nativeError(text,0)
        end
        M.Leave()
        local count=result.n
        if count<=1 then return end
        if count==2 then return result[2] end
        if count==3 then return result[2],result[3] end
        if count==4 then return result[2],result[3],result[4] end
        if count==5 then return result[2],result[3],result[4],result[5] end
        return unpackValues(result,2,count)
    end
end
function M.Parse(err)
    if type(err)~='string' then return nil end
    local at=string.find(err,PREFIX..' errorId=',1,true)
    if not at then return nil end
    local _,_,id,path,cause=string.find(string.sub(err,at),'^%[PSG_CHAIN%] errorId=([^ ]+) path=([^ ]+) cause=(.*)$')
    if not id then return nil end
    return {errorId=id,path=path,cause=cause}
end
function M.ActiveDepth()
    return depth
end

-- import() returns a module environment in FAF, whereas the test harness
-- executes this file directly and receives the returned table.
function GetChainDiagnostics() return M end
return M
