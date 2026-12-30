"""Memory probe of a PSG overlay (research tool, not a test of the suite).

Measures what docs/research/SCD-MEMORY-LEAK.md reports: allocation per service
window against the number of tracked units, allocation by `Methods:*`, a
`debug.sethook` profile by source line, the strong holders of dead units (a
walk from `_G`, the registry and module upvalues that honours `__mode`), the
call sites of the protected calls, the payload cost and a per-round census of
reachable tables after unit churn.  Each class prints its measurement; the only
assertions are sanity checks of the scenario.

    PSG_PROBE_MOD=experiments/rally-182/PlatoonSquadGenerator \
        python3 tools/memory_probe.py Census Holders

Lessons that shaped it (docs/research/SCD-MEMORY-LEAK.md §7): the probe itself
must not retain what it counts (`recordPcall` is on only inside the measured
window), a holder walk must skip weak edges, and only the heap after two full
collections measures retention.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import fa_lua  # noqa: E402
import test_playtest_runtime as fixture  # noqa: E402
import test_v131_succession as model  # noqa: E402
import v127_fixture as v127  # noqa: E402

MOD = ROOT / os.environ.get('PSG_PROBE_MOD', 'experiments/rally-182/PlatoonSquadGenerator')

PRELUDE = r'''
rawPcall = pcall
pcallFunctions = {}
pcallCalls = 0
recordPcall = false
pcall = function(fn, ...)
    pcallCalls = pcallCalls + 1
    if recordPcall and type(fn) == "function" then pcallFunctions[fn] = true end
    return rawPcall(fn, unpack(arg))
end
'''


class Probe(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        original = fixture.install_chain_diagnostics

        def patched(lua, mod):
            lua.execute(PRELUDE)
            return original(lua, mod)

        with patch.object(fixture, 'install_chain_diagnostics', patched), \
                patch.object(v127, 'MOD127', MOD), patch.object(model.boot, '__defaults__', (MOD,)):
            model.boot(self)
        self.lua.execute('''
          function IssueClearFactoryCommands(units) for _,f in ipairs(units) do f.guard=nil; f.assist=nil end end
          function countUnique()
            local n=0
            for _ in pairs(pcallFunctions) do n=n+1 end
            return n
          end
          function resetMocks() calls={}; logs={}; moves={}; lots={}; factoryCalls={}; cleared={}; assists={} end
          -- a dispatched unit dies somewhere on its route
          function killDispatched()
            local killed=0
            for _,m in ipairs(moves) do
              local u=m.unit
              if not u.Dead and not u.factory then
                local tracked=false
                for _,group in ipairs(rt.groups) do for _,e in ipairs(group.units) do if e.object==u then tracked=true end end end
                if not tracked then u.Dead=true; killed=killed+1 end
              end
            end
            return killed
          end
        ''')

    def tearDown(self):
        self.semantics.__exit__(None, None, None)

    def scenario(self, groups, squad=10):
        # groups x (main + 2 helpers), `squad` t3 per squad
        self.runlua('''
          gs={}
          local squad=%d
          for i=1,%d do
            local x=200+i*120
            local main=fac(1000+i*10,x,200,3); local a=fac(1001+i*10,x+20,200,3); local b=fac(1002+i*10,x+40,200,3)
            local g=group(main,'t3',squad)
            a.guard=main; b.guard=main
            table.insert(gs,g)
          end
          run(4)
          for _,g in ipairs(gs) do
            g.confirmedRoute={{action='patrol',position={300,0,300}},{action='patrol',position={320,0,320}}}
            g.confirmedKey=string.format('%%.1f,%%.1f',g.rally[1],g.rally[3]); g.confirmedTick=now
            enable(g)
          end
        ''' % (squad, groups))

    def test_closures_per_tick_vs_units(self):
        for groups, squad in ((1, 10), (1, 30), (3, 10), (6, 10), (3, 30)):
            self.setUp() if (groups, squad) != (1, 10) else None
            self.scenario(groups, squad)
            self.runlua('for i=1,%d do runWork(1) end' % (squad // 2))
            out = self.ev('''(function()
                local tracked=0
                for _,g in ipairs(rt.groups) do tracked=tracked+table.getn(g.units) end
                collectgarbage('collect'); collectgarbage('stop')
                recordPcall=true
                pcallFunctions={}; pcallCalls=0
                local before=collectgarbage('count')
                run(1)
                local kb1=collectgarbage('count')-before
                local u1,c1=countUnique(),pcallCalls
                pcallFunctions={}; pcallCalls=0
                before=collectgarbage('count')
                run(1); work()
                local kb2=collectgarbage('count')-before
                local u2,c2=countUnique(),pcallCalls
                collectgarbage('restart')
                return string.format('%d tracked units: idle window unique=%d calls=%d alloc=%.0fKB | window+work unique=%d calls=%d alloc=%.0fKB',
                    tracked,u1,c1,kb1,u2,c2,kb2)
            end)()''')
            print(f'groups={groups} squad={squad}: {out}')
            self.tearDown()
        self.setUp()

    def test_retention_after_churn(self):
        self.scenario(3)
        self.runlua('''
          collectgarbage('collect'); baseline=collectgarbage('count')
          sentBefore=0
        ''')
        checkpoints = []
        for round_ in range(1, 9):
            out = self.ev('''(function()
                for i=1,150 do run(1); work(); if math.mod(i,10)==0 then killDispatched() end end
                local sent=0; local tracked=0
                for _,g in ipairs(rt.groups) do sent=sent+g.sent; tracked=tracked+table.getn(g.units) end
                resetMocks()
                collectgarbage('collect'); collectgarbage('collect')
                return string.format('sent=%d tracked=%d heapKB=%.0f delta=%.0f tick=%d', sent, tracked,
                    collectgarbage('count'), collectgarbage('count')-baseline, now)
            end)()''')
            print(f'round {round_}: {out}')
            checkpoints.append(out)
        # Where do dead units live?  Walk everything reachable from rt and the
        # module upvalues, counting dead unit tables by first path.
        out = self.ev('''(function()
            local seenT={}
            local hits={}
            local deadUnits={}
            local function isUnit(t) return type(t)=='table' and t.Dead==true and t.bp~=nil end
            local function walk(v,path,depth)
                if type(v)~='table' or seenT[v] or depth>8 then return end
                seenT[v]=true
                for k,x in pairs(v) do
                    local label=path..'.'..(type(k)=='table' and (isUnit(k) and '<deadunit-key>' or '<tablekey>') or tostring(k))
                    if isUnit(k) then hits[path..'[deadkey]']=(hits[path..'[deadkey]'] or 0)+1; deadUnits[k]=true end
                    if isUnit(x) then hits[label]=(hits[label] or 0)+1; deadUnits[x]=true end
                    walk(x,label,depth+1)
                    if type(k)=='table' then walk(k,label,depth+1) end
                end
                local mt=getmetatable(v)
                if mt and mt.__mode then hits[path..' <weak '..mt.__mode..'>']=(hits[path..' <weak '..mt.__mode..'>'] or 0) end
            end
            walk(rt,'rt',0)
            -- module upvalues of Runtime.New and Methods.Tick
            local function upvalues(fn,name)
                local i=1
                while true do
                    local k,v=debug.getupvalue(fn,i); if not k then break end
                    if type(v)=='table' then walk(v,name..'/'..k,0) end
                    i=i+1
                end
            end
            upvalues(Runtime.New,'New')
            local total=0; for _ in pairs(deadUnits) do total=total+1 end
            local lines={}
            for k,n in pairs(hits) do if n>0 then table.insert(lines,string.format('%5d %s',n,k)) end end
            table.sort(lines)
            return 'dead units reachable='..total..string.char(10)..table.concat(lines,string.char(10))
        end)()''')
        print(out)



class Attribution(Probe):
    test_closures_per_tick_vs_units = None
    test_retention_after_churn = None

    def test_allocation_by_method(self):
        self.scenario(3, 10)
        self.runlua('for i=1,5 do runWork(1) end')
        out = self.ev('''(function()
            local Methods=getmetatable(rt).__index
            local stats={}
            local stack={}
            local names={}
            for name,fn in pairs(Methods) do if type(fn)=='function' then names[name]=fn end end
            for name,fn in pairs(names) do
                Methods[name]=function(...)
                    local before=collectgarbage('count')
                    table.insert(stack,{name=name,children=0})
                    local result={rawPcall(fn,unpack(arg))}
                    local frame=table.remove(stack)
                    local total=collectgarbage('count')-before
                    local exclusive=total-frame.children
                    local s=stats[name] or {calls=0,exclusive=0,total=0}
                    s.calls=s.calls+1; s.exclusive=s.exclusive+exclusive; s.total=s.total+total
                    stats[name]=s
                    if table.getn(stack)>0 then local parent=stack[table.getn(stack)]; parent.children=parent.children+total end
                    if not result[1] then error(result[2],0) end
                    return unpack(result,2,table.getn(result))
                end
            end
            collectgarbage('collect'); collectgarbage('stop')
            local before=collectgarbage('count')
            local logBefore=table.getn(logs)
            for i=1,10 do step(10) end
            local totalKB=collectgarbage('count')-before
            collectgarbage('restart')
            local logBytes=0
            for i=logBefore+1,table.getn(logs) do logBytes=logBytes+string.len(tostring(logs[i])) end
            local lines={}
            for name,s in pairs(stats) do
                table.insert(lines,string.format('%8.1fKB excl %8.1fKB total %5d calls  %s',s.exclusive,s.total,s.calls,name))
            end
            table.sort(lines,function(a,b) return tonumber(string.sub(a,1,8))>tonumber(string.sub(b,1,8)) end)
            local top={}
            for i=1,25 do if lines[i] then table.insert(top,lines[i]) end end
            return string.format('10 windows: %.0fKB total, %.1fKB per window; log lines=%d (%d bytes)',totalKB,totalKB/10,table.getn(logs)-logBefore,logBytes)..string.char(10)..table.concat(top,string.char(10))
        end)()''')
        print(out)



class HookProfile(Probe):
    test_closures_per_tick_vs_units = None
    test_retention_after_churn = None

    def profile(self, windows=10, top=40, body='step(10)'):
        return self.ev('''(function()
            local stats={}
            local stack={}
            local lastCount=0
            local function key(info)
                local src=info.short_src or '?'
                src=string.gsub(src,'^.*/','')
                return src..':'..tostring(info.linedefined)..' '..tostring(info.name or '?')
            end
            local function hook(event)
                local now=collectgarbage('count')
                local delta=now-lastCount
                local topKey=stack[table.getn(stack)]
                if topKey then
                    local s=stats[topKey]; if not s then s={kb=0,calls=0}; stats[topKey]=s end
                    s.kb=s.kb+delta
                end
                if event=='call' then
                    local info=debug.getinfo(2,'Sn')
                    local k=key(info)
                    table.insert(stack,k)
                    local s=stats[k]; if not s then s={kb=0,calls=0}; stats[k]=s end
                    s.calls=s.calls+1
                else
                    table.remove(stack)
                end
                lastCount=collectgarbage('count')
            end
            collectgarbage('collect'); collectgarbage('stop')
            local before=collectgarbage('count')
            lastCount=before
            debug.sethook(hook,'cr')
            for i=1,%d do BODY end
            debug.sethook()
            local totalKB=collectgarbage('count')-before
            collectgarbage('restart')
            local lines={}
            for k,s in pairs(stats) do
                if s.kb>1 then table.insert(lines,{kb=s.kb,text=string.format('%%8.1fKB %%6d calls  %%s',s.kb,s.calls,k)}) end
            end
            table.sort(lines,function(a,b) return a.kb>b.kb end)
            local out={}
            for i=1,%d do if lines[i] then table.insert(out,lines[i].text) end end
            return string.format('%%d windows: %%.0fKB total, %%.1fKB per window',%d,totalKB,totalKB/%d)..string.char(10)..table.concat(out,string.char(10))
        end)()'''.replace('BODY', body) % (windows, top, windows, windows))

    def test_hook_profile_idle(self):
        self.scenario(3, 10)
        self.runlua('for i=1,5 do runWork(1) end')
        print(self.profile())

    def test_hook_profile_payload(self):
        self.scenario(3, 10)
        self.runlua('for i=1,5 do runWork(1) end')
        print(self.profile(top=25, body='rt:Snapshot(1,nil); rt:Counters(1); rt:Groups(1,true)'))



class Holders(Probe):
    test_closures_per_tick_vs_units = None
    test_retention_after_churn = None

    def test_strong_holders_of_dead_units(self):
        self.scenario(3, 10)
        self.runlua('''
          for i=1,300 do run(1); work(); if math.mod(i,10)==0 then killDispatched() end end
          resetMocks()
          collectgarbage('collect'); collectgarbage('collect')
        ''')
        out = self.ev('''(function()
            local visited={}
            local holders={}
            local function isUnit(t) return type(t)=='table' and rawget(t,'Dead')==true and rawget(t,'bp')~=nil and not rawget(t,'factory') end
            local function pattern(path) return (string.gsub(path,'%.%d+','.#')) end
            local function note(unit,path)
                local p=pattern(path)
                holders[p]=(holders[p] or 0)+1
            end
            local queue={}
            local function push(v,path)
                local t=type(v)
                if (t=='table' or t=='function') and not visited[v] then
                    visited[v]=true
                    table.insert(queue,{v=v,path=path})
                end
            end
            push(_G,'_G')
            push(debug.getregistry(),'registry')
            local steps=0
            while table.getn(queue)>0 and steps<2000000 do
                steps=steps+1
                local item=table.remove(queue)
                local v,path=item.v,item.path
                if type(v)=='table' then
                    local mt=getmetatable(v)
                    local mode=mt and rawget(mt,'__mode') or ''
                    local weakK=string.find(mode,'k',1,true)~=nil
                    local weakV=string.find(mode,'v',1,true)~=nil
                    for k,x in pairs(v) do
                        local label=path..'.'..(type(k)=='table' and '<tablekey>' or type(k)=='function' and '<fnkey>' or tostring(k))
                        if isUnit(k) and not weakK then note(k,path..'[key]') end
                        if isUnit(x) and not weakV then note(x,label) end
                        if not weakK then push(k,path..'[key]') end
                        if not weakV then push(x,label) end
                    end
                    if mt then push(mt,path..'<mt>') end
                elseif type(v)=='function' then
                    local i=1
                    while true do
                        local ok,name,up=pcall(debug.getupvalue,v,i)
                        if not ok or not name then break end
                        local label=path..'^'..tostring(name)
                        if isUnit(up) then note(up,label) end
                        push(up,label)
                        i=i+1
                    end
                end
            end
            local lines={}
            for p,n in pairs(holders) do table.insert(lines,string.format('%6d %s',n,p)) end
            table.sort(lines,function(a,b) return tonumber(string.sub(a,1,6))>tonumber(string.sub(b,1,6)) end)
            local out={}
            for i=1,30 do if lines[i] then table.insert(out,lines[i]) end end
            return 'graph steps='..steps..string.char(10)..table.concat(out,string.char(10))
        end)()''')
        print(out)



class CallSites(Probe):
    test_closures_per_tick_vs_units = None
    test_retention_after_churn = None

    def test_pcall_call_sites(self):
        self.scenario(3, 10)
        self.runlua('for i=1,5 do runWork(1) end')
        out = self.ev('''(function()
            local sites={}
            local wraps={}
            local function hook(event)
                local info=debug.getinfo(2,'S')
                if info.linedefined==137 or info.linedefined==149 then
                    local caller=debug.getinfo(3,'Sl')
                    local k=(info.linedefined==137 and 'Pcall ' or 'Wrap ')..tostring(caller.short_src)..':'..tostring(caller.currentline)
                    sites[k]=(sites[k] or 0)+1
                end
            end
            debug.sethook(hook,'c')
            for i=1,10 do step(10) end
            debug.sethook()
            local lines={}
            for k,n in pairs(sites) do table.insert(lines,{n=n,text=string.format('%6d/10 windows  %s',n,k)}) end
            table.sort(lines,function(a,b) return a.n>b.n end)
            local out={}
            local total=0
            for _,l in ipairs(lines) do total=total+l.n end
            for i=1,45 do if lines[i] then table.insert(out,lines[i].text) end end
            return 'total protected calls per 10 windows='..total..string.char(10)..table.concat(out,string.char(10))
        end)()''')
        print(out)



class Payload(Probe):
    test_closures_per_tick_vs_units = None
    test_retention_after_churn = None

    def test_publish_payload_allocation(self):
        self.scenario(3, 10)
        self.runlua('for i=1,5 do runWork(1) end')
        out = self.ev('''(function()
            local function measure(fn)
                collectgarbage('collect'); collectgarbage('stop')
                local before=collectgarbage('count')
                local result=fn()
                local kb=collectgarbage('count')-before
                collectgarbage('restart')
                return kb,result
            end
            local function nodes(t,seen)
                seen=seen or {}
                if type(t)~='table' or seen[t] then return 0,0 end
                seen[t]=true
                local n,s=1,0
                for k,v in pairs(t) do
                    if type(v)=='string' then s=s+1 elseif type(v)=='table' then local a,b=nodes(v,seen); n=n+a; s=s+b end
                end
                return n,s
            end
            local kbS,snap=measure(function() return rt:Snapshot(1,nil) end)
            local kbC,counters=measure(function() return rt:Counters(1) end)
            local kbG,groups=measure(function() return rt:Groups(1,true) end)
            local nS,sS=nodes(snap); local nC,sC=nodes(counters); local nG,sG=nodes(groups)
            return string.format('Snapshot %.1fKB (%d tables, %d strings) | Counters %.1fKB (%d tables, %d strings) | Groups %.1fKB (%d tables, %d strings)',
                kbS,nS,sS,kbC,nC,sC,kbG,nG,sG)
        end)()''')
        print(out)



class Census(Probe):
    test_closures_per_tick_vs_units = None
    test_retention_after_churn = None

    def test_reachable_census_per_round(self):
        """Where does the heap grow after churn?  Count tables reachable from rt
        (strong edges only) and from the rest of _G, per round, after a full GC."""
        self.scenario(3)
        self.runlua('''
          function census()
            local seen={}
            local function strongWalk(v,acc)
              if type(v)~='table' or seen[v] then return end
              seen[v]=true; acc.n=acc.n+1
              local mt=getmetatable(v); local mode=mt and mt.__mode or ''
              local weakK=string.find(mode,'k',1,true); local weakV=string.find(mode,'v',1,true)
              for k,x in pairs(v) do
                if not weakK then strongWalk(k,acc) end
                if not weakV then strongWalk(x,acc) end
              end
            end
            local function upvalueWalk(fn,acc,fseen)
              if type(fn)~='function' or fseen[fn] then return end
              fseen[fn]=true
              local i=1
              while true do
                local k,v=debug.getupvalue(fn,i); if not k then break end
                if type(v)=='table' then strongWalk(v,acc) elseif type(v)=='function' then upvalueWalk(v,acc,fseen) end
                i=i+1
              end
            end
            local rtAcc={n=0}; strongWalk(rt,rtAcc)
            local upAcc={n=0}; local fseen={}
            upvalueWalk(Runtime.New,upAcc,fseen)
            for k,v in pairs(rt) do if type(v)=='function' then upvalueWalk(v,upAcc,fseen) end end
            local mtRt=getmetatable(rt)
            if mtRt and mtRt.__index then for k,v in pairs(mtRt.__index) do upvalueWalk(v,upAcc,fseen) end end
            local gAcc={n=0}
            for k,v in pairs(_G) do if k~='rt' and k~='_G' then strongWalk(v,gAcc) end end
            local traces=0; for _,g in ipairs(rt.groups) do if type(g.trace)=='table' then traces=traces+table.getn(g.trace) end end
            local fp=rt.MemoryFootprint and rt:MemoryFootprint() or {}
            return string.format('rt=%d upvalues=%d rest=%d traces=%d dispatched=%s departures=%s',
              rtAcc.n,upAcc.n,gAcc.n,traces,tostring(fp.dispatched),tostring(fp.idleDepartures))
          end
        ''')
        for round_ in range(1, 7):
            out = self.ev('''(function()
                for i=1,150 do run(1); work(); if math.mod(i,10)==0 then killDispatched() end end
                resetMocks()
                collectgarbage('collect'); collectgarbage('collect')
                return string.format('heapKB=%.0f tick=%d ', collectgarbage('count'), now)..census()
            end)()''')
            print(f'round {round_}: {out}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
