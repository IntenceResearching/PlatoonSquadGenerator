-- Read-only normalisation of FAF factory templates. Does not issue orders.
local M={}
local function dense(t,limit)
    if type(t)~='table' then return nil end
    local n=table.getn(t)
    if n<1 or n>limit then return nil end
    local count=0
    for k in pairs(t) do
        if type(k)~='number' or k~=math.floor(k) or k<1 or k>n then return nil end
        count=count+1
    end
    if count~=n then return nil end
    return n
end
function M.Normalize(template,catalogue,blueprints)
    if type(template)~='table' then return nil,'template_invalid' end
    local data=template.templateData
    if not dense(data,512) or type(catalogue)~='table' or type(blueprints)~='table' then return nil,'template_invalid' end
    local allowed={}
    for _,id in ipairs(catalogue) do if type(id)=='string' then allowed[id]=true end end
    local found,items,total={}, {},0
    for _,entry in ipairs(data) do
        if type(entry)~='table' then return nil,'template_invalid' end
        local id,n=entry.id,entry.count
        if type(id)~='string' or string.len(id)<1 or string.len(id)>64 or type(n)~='number'
            or n~=n or n<1 or n>512 or n~=math.floor(n) then return nil,'template_invalid' end
        local bp=blueprints[id]
        local hash=type(bp)=='table' and bp.CategoriesHash or nil
        if type(hash)~='table' or not hash.MOBILE or hash.FACTORY or hash.STRUCTURE then
            return nil,'template_invalid_unit',id
        end
        if not allowed[id] then return nil,'template_not_buildable',id end
        total=total+n
        if total>512 then return nil,'template_too_large' end
        local item=found[id]
        if item then item.count=item.count+n
        else
            if table.getn(items)>=32 then return nil,'template_too_large' end
            item={blueprint=id,count=n}; found[id]=item; table.insert(items,item)
        end
    end
    return {items=items,repeats=1,formation='GrowthFormation'},nil,total
end
function GetTemplateImport() return M end
return M
