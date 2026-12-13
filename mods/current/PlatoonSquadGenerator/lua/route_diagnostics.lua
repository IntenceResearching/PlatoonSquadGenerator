-- Read-only, explicitly requested native UI observations. No orders or hooks.
local D={}
local function scalar(value)
    if type(value)=='number' and value==value and math.abs(value)<1e12 then return tostring(value) end
    if type(value)=='string' then return string.sub(string.gsub(value,'[^%w_%-]','?'),1,40) end
    return '?'
end
function D.Emit(snapshot,army,resolve,write)
    local rows=0
    local function inspect(id,role,limit)
        local ok,err=pcall(function()
            local u=resolve(id)
            if not u or u:IsDead() or u:GetArmy()~=army then
                write('[PSG_ROUTE_DIAG] role=' .. role .. ' entity=' .. scalar(id) .. ' unavailable'); rows=rows+1; return
            end
            local q=u:GetCommandQueue()
            if type(q)~='table' then error('queue_unavailable') end
            write('[PSG_ROUTE_DIAG] role=' .. role .. ' entity=' .. scalar(id)
                .. ' count=' .. table.getn(q) .. ' truncated=' .. tostring(table.getn(q)>limit))
            rows=rows+1
            for i=1,math.min(limit,table.getn(q)) do
                local c=q[i]
                if type(c)=='table' then
                    local p=c.position or {}
                    write('[PSG_ROUTE_DIAG] entity=' .. scalar(id) .. ' entry=' .. i
                        .. ' type=' .. scalar(c.type) .. ' command_id=' .. scalar(c.ID)
                        .. ' x=' .. scalar(p[1] or p.x) .. ' z=' .. scalar(p[3] or p.z))
                    rows=rows+1
                end
            end
        end)
        if not ok then
            write('[PSG_ROUTE_DIAG] role=' .. role .. ' entity=' .. scalar(id) .. ' read_failed')
            rows=rows+1
        end
    end
    if not snapshot or not snapshot.entityId then return 0 end
    inspect(snapshot.entityId,'factory',32)
    for i,unit in ipairs(snapshot.diagnosticUnits or {}) do
        if i>8 then break end
        inspect(unit.entityId,'candidate',4)
    end
    return rows
end
function GetRouteDiagnostics() return D end
return D
