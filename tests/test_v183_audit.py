"""Behaviour checks for the v183 candidate: the whole squad is ordered at once.

Owner decision for v183: a production pass orders EVERY short type of the
squad -- one IssueBuildFactory call per type, in the order of the template --
instead of the first short type only (v84..v182 ordered one type, returned,
and ordered the next type when that handle had been observed complete, i.e.
when every unit of the first type was already built).  The owner's answers:

* order: the whole deficit at once, in the order of the template;
* a call that fails (error or the ambiguous zero) stops the pass: the orders
  already accepted stay with the factory, the rest is ordered after the
  unknown_result latch is settled -- never twice in one pass;
* a nil handle ("accepted, nothing to poll", game_28281447) does not stop the
  pass.

What is checked here, on the v131 factory world (`test_v131_succession.ENGINE`)
booted on the v183 overlay:

1. every short type is ordered in the same pass, in template order, and the
   squad is built and sent without a second order;
2. with handles the wait is on the list of them: the pass is not repeated
   while any handle is pending, and ends when all are complete;
3. a later deficit orders only the missing types;
4. a failed call stops the pass and keeps what was accepted; the standing
   rule for a raised call (latched until the player's resolution) is
   unchanged, and the resolution then orders the rest;
5. the inherited v136 case that spelled out the one-type-per-pass queue
   (`test_ordered_units_of_a_lost_level_...`) holds with the whole squad in
   the queue.

These remain mock/Lupa checks under the engine's table-length semantics
(`tests/fa_lua.py`), not a native FAF playtest.
"""

import os
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import fa_lua
import test_playtest_runtime as fixture
import test_v131_succession as model
import test_v136_tiers as tiers
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD183 = ROOT / 'experiments/rally-183/PlatoonSquadGenerator'
MOD182 = ROOT / 'experiments/rally-182/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')

# A squad of several types on the v131 world, and an IssueBuildFactory that can
# answer with a handle: the handle is complete when the factory holds no unit
# of that lot any more (queued or on the pad).
SQUADS = '''
  function squadOf(main,...)
    assert(rt:Configure(1,main)); local g=rt.current[1]
    g.rally={main.rally[1],0,main.rally[3]}; g.nativeRally=rt:Copy(g.rally); g.retryIdleMoves=false
    local items={}
    for i=1,arg.n,2 do table.insert(items,{blueprint=arg[i],count=arg[i+1]}) end
    local r=rt:SavePlans(g,{{items=items,repeats=1}},true); assert(r.key=='plans_saved',r.key)
    g.cycleList=false   -- a finite list: the lots end with the last squad
    g.confirmedRoute={{action='patrol',position={300,0,300}},{action='patrol',position={320,0,320}}}
    g.confirmedKey=string.format('%.1f,%.1f',g.rally[1],g.rally[3]); g.confirmedTick=now
    return g
  end
  function waitingList(p) return type(p.waiting)=='table' and type(p.waiting.list)=='table' and p.waiting.list or nil end
  handled=false; handles={}; failOn=nil; failWith=nil; nilOn=nil
  function IssueBuildFactory(units,bp,n)
    if failOn==bp then
      table.insert(lots,{f=units[1],bp=bp,n=n,failed=true})
      if failWith=='zero' then return 0 end
      error('native refused '..bp)
    end
    for _,f in ipairs(units) do for i=1,n do table.insert(f.native,bp) end end
    local lot={f=units[1],bp=bp,n=n}
    table.insert(lots,lot)
    if handled and nilOn~=bp then
      local h={lot=lot,id=table.getn(lots)}; table.insert(handles,h); return h
    end
  end
  function IsCommandDone(h)
    if type(h)~='table' then return true end
    local f,left=h.lot.f,0
    for _,bp in ipairs(f.native) do if bp==h.lot.bp then left=left+1 end end
    if f.job and f.job.bp==h.lot.bp then left=left+1 end
    return left==0
  end
  function lotText()
    local out={}
    for _,o in ipairs(lots) do table.insert(out,o.bp..':'..o.n..(o.failed and '!' or '')) end
    return table.concat(out,' ')
  end
  function accepted(bp) local n=0; for _,o in ipairs(lots) do if o.bp==bp and not o.failed then n=n+o.n end end; return n end
  function madeOf(g) local n={}; for _,e in ipairs(g.units) do n[e.blueprint]=(n[e.blueprint] or 0)+1 end; return n end
  function untilSent(g,limit)
    for i=1,limit or 120 do run(1); work(); if g.sent>0 then return i end end
    return nil
  end
  function expect(a,b) if a~=b then error('expected <'..tostring(b)..'>, got <'..tostring(a)..'>',2) end end
'''


def boot_model(case, mod=MOD183):
    """The v131 factory world (`test_v131_succession.ENGINE`) on an overlay."""
    with patch.object(v127, 'MOD127', mod), patch.object(model.boot, '__defaults__', (mod,)):
        model.boot(case)
    case.lua.execute('''
      function IssueClearFactoryCommands(units) for _,f in ipairs(units) do f.guard=nil; f.assist=nil end end
      function lines(needle)
        local out={}
        for _,line in ipairs(logs) do
          if string.find(tostring(line),needle,1,true) then out[table.getn(out)+1]=tostring(line) end
        end
        return out
      end
      function last(needle) local found=lines(needle); return found[table.getn(found)] end
      function act(name,units,data) local r=rt:Action(1,name,units or {},nil,data or {}); return r and r.key, r end
    ''')
    case.lua.execute(SQUADS)


class ModelCase(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev
    mod = MOD183

    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        boot_model(self, self.mod)

    def tearDown(self):
        try:
            self.runlua('''
              assert(dead==0,'calls on destroyed factories: '..dead..' '..tostring(deadAt))
              for _,x in ipairs(rt.groups) do assert(not x.fault,'fault '..tostring(x.fault)) end
            ''')
        finally:
            self.semantics.__exit__(None, None, None)


# ---------------------------------------------------------------------------
# 1. the whole squad in one pass
# ---------------------------------------------------------------------------

class WholeSquadInOnePass(ModelCase):
    def test_every_short_type_is_ordered_in_the_same_pass_in_template_order(self):
        self.runlua('''
          main=fac(100,200,200,3); g=squadOf(main,'tank',4,'heavy',2,'t3',1); run(4); enable(g)
          run(1)
          expect(lotText(),'tank:4 heavy:2 t3:1')
          expect(table.getn(main.native),7)
          local p=g.production
          expect(p.issued.tank,4); expect(p.issued.heavy,2); expect(p.issued.t3,1)
          expect(p.issuedCalls,3)
          -- the world answers without a handle: nothing to poll, the pass is complete
          expect(p.status,'issued_no_handle'); assert(p.waiting==nil)
          assert(last('event=production_squad types=3 units=7 handles=0 plan=1 repeat=1'),'no production_squad line')
          assert(last('event=production_request blueprint=t3 count=1 plan=1 repeat=1 part=3'),'parts are numbered')
        ''')

    def test_the_squad_is_built_and_sent_without_a_second_order(self):
        self.runlua('''
          main=fac(100,200,200,3); g=squadOf(main,'tank',4,'heavy',2,'t3',1); run(4); enable(g)
          assert(untilSent(g),'not sent: '..tostring(g.production.status)..' '..lotText())
          expect(g.sent,1)
          expect(lotText(),'tank:4 heavy:2 t3:1')   -- no duplicate of any type
          expect(table.getn(main.native),0)
        ''')

    def test_v182_ordered_the_first_type_only(self):
        """The rule this version replaces, pinned on the v182 overlay."""
        self.semantics.__exit__(None, None, None)
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        boot_model(self, MOD182)
        self.runlua('''
          main=fac(100,200,200,3); g=squadOf(main,'tank',4,'heavy',2,'t3',1); run(4); enable(g)
          run(1)
          expect(lotText(),'tank:4'); expect(table.getn(main.native),4)
          assert(untilSent(g),'not sent')
          expect(lotText(),'tank:4 heavy:2 t3:1')  -- one type per pass, three passes
        ''')

    def test_a_single_type_squad_is_unchanged(self):
        self.runlua('''
          main=fac(100,200,200,3); g=squadOf(main,'t3',5); run(4); enable(g)
          run(1); expect(lotText(),'t3:5'); assert(last('event=production_squad')==nil,'one call is not a squad line')
          assert(untilSent(g)); expect(lotText(),'t3:5')
        ''')

    def test_each_type_is_still_bounded_to_sixty_four(self):
        self.runlua('''
          main=fac(100,200,200,3); g=squadOf(main,'tank',70,'heavy',3); run(4); enable(g)
          run(1); expect(lotText(),'tank:64 heavy:3')
        ''')

    def test_the_next_squad_of_the_list_is_also_ordered_whole(self):
        self.runlua('''
          main=fac(100,200,200,3); g=squadOf(main,'tank',2,'heavy',1); run(4)
          local r=rt:SavePlans(g,{{items={{blueprint='tank',count=2},{blueprint='heavy',count=1}},repeats=2}},true)
          assert(r.key=='plans_saved',r.key); enable(g)
          assert(untilSent(g)); assert(string.find(lotText(),'^tank:2 heavy:1'),lotText())
          for i=1,120 do run(1); work(); if g.sent>1 then break end end
          expect(g.sent,2); expect(lotText(),'tank:2 heavy:1 tank:2 heavy:1')
        ''')


# ---------------------------------------------------------------------------
# 2. the wait is on every handle of the pass
# ---------------------------------------------------------------------------

class HandlesOfOnePass(ModelCase):
    def test_the_pass_waits_for_all_handles_and_is_not_repeated(self):
        self.runlua('''
          handled=true
          main=fac(100,200,200,3); g=squadOf(main,'tank',2,'heavy',2,'t3',1); run(4); enable(g)
          run(1)
          local p=g.production
          assert(waitingList(p) and table.getn(waitingList(p))==3,'three handles')
          expect(p.status,'waiting_native')
          assert(last('event=production_squad types=3 units=5 handles=3 plan=1 repeat=1'))
          -- the tanks are done, the heavies are not: still the same pass
          for i=1,10 do run(1); work(); if IsCommandDone(handles[1]) then break end end
          assert(IsCommandDone(handles[1]) and not IsCommandDone(handles[2]),'tanks done, heavies pending')
          run(1); expect(p.status,'waiting_native'); assert(waitingList(p))
          expect(lotText(),'tank:2 heavy:2 t3:1')
          -- every handle complete: the wait ends, nothing is ordered twice
          assert(untilSent(g),'not sent: '..tostring(p.status))
          expect(lotText(),'tank:2 heavy:2 t3:1')
        ''')

    def test_one_unreadable_handle_holds_the_whole_wait(self):
        self.runlua('''
          handled=true
          main=fac(100,200,200,3); g=squadOf(main,'tank',1,'heavy',1); run(4); enable(g); run(1)
          local p=g.production; assert(table.getn(waitingList(p))==2)
          local done3=IsCommandDone
          -- the handles are read in order and the reading stops at the first one still
          -- pending (the queue is sequential), so the unreadable one is the first here
          function IsCommandDone(h) if h==handles[1] then error('unreadable') end; return done3(h) end
          run(6); expect(p.status,'waiting_handle_unknown'); assert(waitingList(p))
          assert(last('event=production_wait reason=handle_observation_unknown'))
          expect(lotText(),'tank:1 heavy:1')   -- nothing is ordered again while a handle is unreadable
          IsCommandDone=done3; assert(untilSent(g)); expect(lotText(),'tank:1 heavy:1')
        ''')

    def test_a_nil_handle_does_not_stop_the_pass(self):
        self.runlua('''
          handled=true; nilOn='heavy'
          main=fac(100,200,200,3); g=squadOf(main,'tank',2,'heavy',2,'t3',1); run(4); enable(g); run(1)
          local p=g.production
          expect(lotText(),'tank:2 heavy:2 t3:1')
          assert(waitingList(p) and table.getn(waitingList(p))==2,'two handles, one nil')
          expect(p.handlelessPending.heavy,2); expect(p.handleless,1)
          assert(last('event=production_handleless blueprint=heavy count=2'))
          expect(p.status,'waiting_native')
          assert(untilSent(g)); expect(lotText(),'tank:2 heavy:2 t3:1')
        ''')

    def test_a_scalar_handle_written_by_older_code_is_still_read(self):
        self.runlua('''
          handled=true
          main=fac(100,200,200,3); g=squadOf(main,'tank',1,'heavy',1); run(4); enable(g); run(1)
          local p=g.production; p.waiting=handles[2]   -- the old single handle (a table here, not a list)
          run(1); expect(p.status,'waiting_native')
          assert(untilSent(g)); assert(p.waiting==nil); expect(lotText(),'tank:1 heavy:1')
        ''')


# ---------------------------------------------------------------------------
# 3. a later deficit orders only the missing types
# ---------------------------------------------------------------------------

class LaterDeficit(ModelCase):
    def test_a_unit_lost_at_the_rally_is_ordered_alone(self):
        self.runlua('''
          main=fac(100,200,200,3); g=squadOf(main,'tank',3,'heavy',2); run(4); enable(g)
          -- the three tanks are built first; one of them dies while the heavies are still queued
          for i=1,30 do run(1); work(); if (madeOf(g).tank or 0)==3 then break end end
          expect(madeOf(g).tank,3); assert(table.getn(main.native)>0,'heavies still queued')
          local lost=g.units[1].object; lost.Dead=true
          assert(untilSent(g),'not sent: '..tostring(g.production.status))
          expect(lotText(),'tank:3 heavy:2 tank:1')
        ''')

    def test_two_types_lost_are_ordered_together(self):
        self.runlua('''
          main=fac(100,200,200,3); g=squadOf(main,'tank',2,'heavy',2,'t3',1); run(4); enable(g)
          for i=1,40 do run(1); work(); if (madeOf(g).heavy or 0)==2 then break end end
          expect(madeOf(g).heavy,2)
          for _,e in ipairs(g.units) do if e.blueprint=='tank' or e.blueprint=='heavy' then e.object.Dead=true; break end end
          for _,e in ipairs(g.units) do if e.blueprint=='heavy' and not e.object.Dead then e.object.Dead=true; break end end
          assert(untilSent(g),'not sent: '..tostring(g.production.status))
          local tail=string.sub(lotText(),string.len('tank:2 heavy:2 t3:1 ')+1)
          assert(tail=='tank:1 heavy:1' or tail=='heavy:2',tail)
        ''')


# ---------------------------------------------------------------------------
# 4. a failed call stops the pass
# ---------------------------------------------------------------------------

class FailedCallStopsThePass(ModelCase):
    def test_the_accepted_part_stays_and_the_rest_waits_for_the_resolution(self):
        for how in ('error', 'zero'):
            with self.subTest(how=how):
                self.setUp()
                self.runlua('''
                  handled=true; failOn='heavy'; failWith='%s'
                  main=fac(100,200,200,3); g=squadOf(main,'tank',2,'heavy',2,'t3',1); run(4); enable(g); run(1)
                  local p=g.production
                  expect(lotText(),'tank:2 heavy:2!')          -- the pass stopped at the failure; t3 was never asked
                  expect(table.getn(main.native),2)
                  expect(p.blocked,'unknown_result'); assert(p.unknownNativeIssue==true)
                  expect(p.issued.tank,2); expect(p.issued.heavy,2); assert(p.issued.t3==nil)
                  assert(waitingList(p) and table.getn(waitingList(p))==1,'the accepted handle is kept')
                  -- the factory carries out the accepted tanks; the latch stays (standing rule for a raised call)
                  runWork(40)
                  expect(madeOf(g).tank,2); expect(lotText(),'tank:2 heavy:2!')
                  expect(p.blocked,'unknown_result'); assert(p.waiting==nil,'the accepted handle was observed complete')
                  assert(p.issued.tank==0 or p.issued.tank==nil)
                  -- the player's resolution: production off, then on with the lock resolved
                  failOn=nil
                  expect(act('production_disable',{},{groupId=g.id,expectedRevision=g.revision}),'production_stopped')
                  expect(act('production_enable',{},{groupId=g.id,expectedRevision=g.revision,nativeRepeat=false,resolveLock=true}),'production_started')
                  assert(untilSent(g),'not sent: '..tostring(g.production.status))
                  expect(lotText(),'tank:2 heavy:2! heavy:2 t3:1')   -- the rest, and only the rest
                ''' % how)
                self.tearDown()

    def test_a_failure_on_the_first_type_orders_nothing_else(self):
        self.runlua('''
          handled=true; failOn='tank'
          main=fac(100,200,200,3); g=squadOf(main,'tank',2,'heavy',2); run(4); enable(g); run(1)
          local p=g.production
          expect(lotText(),'tank:2!'); expect(p.blocked,'unknown_result'); assert(p.waiting==nil)
          expect(table.getn(main.native),0)
        ''')


# ---------------------------------------------------------------------------
# 5. the inherited v136 case, with the whole squad in the queue
# ---------------------------------------------------------------------------

class TiersCase(unittest.TestCase):
    """`test_v136_tiers.ProductionTests.test_ordered_units_of_a_lost_level_...` on v183.

    The inherited case waited until the queue held exactly the four T3 (the
    first type) before the level was lost.  With the whole squad ordered at
    once the queue holds both types -- eight entries -- and the rest of the
    rule is unchanged: orders the engine dropped are given up and the squad
    is composed anew; orders the engine keeps are waited for.
    """
    runlua = fixture.PlaytestRuntimeTests.runlua

    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        model.boot(self, MOD183)
        self.runlua(tiers.TIERS)

    def tearDown(self):
        self.semantics.__exit__(None, None, None)

    def test_ordered_units_of_a_lost_level_are_waited_for_and_given_up_only_when_the_order_is_gone(self):
        for dropped in (False, True):
            with self.subTest(dropped=dropped):
                self.setUp()
                self.runlua('''
                  main=fac(100,200,200,3); g=start(main,'t3:4 tank:4'); run(4); enable(g)
                  for i=1,20 do run(1); if table.getn(main.native)>0 and main.native[1]=='t3' then break end end
                  assert(table.getn(main.native)==8 and ordered('t3')==4 and ordered('tank')==4,'the whole squad is in the queue')
                ''')
                self.runlua('main.native={}' if dropped else '''
                  -- the engine still makes what it has accepted
                  main.CanBuild=function(self,bp) asked=asked+1; return LEVEL[bp]<=(making and 3 or self.tier) end
                  local begin3=begin; function begin(f) making=true; local u=begin3(f); making=false; return u end''')
                self.runlua('''main.tier=2; g.buildCache=nil; for i=1,140 do runWork(1); if g.sent>0 then break end; squad1=text(g.template); tanks=ordered('tank') end
                  assert(g.sent==1 and not g.fault,g.production.status)''')
                self.runlua("expect(squad1,'tank:8'); expect(ordered('t3'),4)" if dropped else "expect(squad1,'t3:4 tank:4'); expect(tanks,4)")
                self.tearDown()


# ---------------------------------------------------------------------------
# source checks
# ---------------------------------------------------------------------------

class SourceTests(unittest.TestCase):
    def test_the_overlay_is_v183_and_the_rule_is_in_the_source(self):
        info = (MOD183 / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_183"', info)
        self.assertIn('version = 183', info)
        runtime = (MOD183 / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertIn("rawget(_G,'PSGComposition183')", runtime)
        for text in ('local function pendingHandles(p)',
                     'local function observeHandles(p)',
                     'local function handleCount(p)',
                     'local PRODUCTION_LOG_CALLS = 1024',
                     'local ordered,orderedUnits,handles=0,0,nil',
                     "if ordered==0 and scan and (scan.status=='searching' or scan.status=='capped') then",
                     "event=production_squad types='..ordered..' units='..orderedUnits",
                     "p.waiting={list=handles}; p.waitingSince=GetGameTick(); p.handleTimeoutReported=nil; p.status='waiting_native'",
                     "if handles then p.waiting={list=handles}; p.waitingSince=GetGameTick(); p.handleTimeoutReported=nil end"):
            self.assertTrue(text in runtime, text)
        # Every observation of the wait goes through the list; no direct single-handle poll is left.
        self.assertNotIn('Pcall(IsCommandDone,p.waiting)', runtime)
        self.assertNotIn('Pcall(IsCommandDone,lock.waiting)', runtime)
        self.assertEqual(runtime.count('observeHandles(p)'), 4, 'the definition and three observations')
        self.assertEqual(runtime.count('observeHandles(lock)'), 1)
        self.assertEqual(runtime.count('p.waiting={list=handles}'), 2, 'the pass and the stopped pass')
        self.assertNotIn('p.waiting=handle;', runtime)
        # Lua 5.0 (M-7): the helpers stand before their first user.
        self.assertLess(runtime.index('local function observeHandles(p)'),
                        runtime.index('local function unresolvedProductionLock(lock)'))
        self.assertLess(runtime.index('local PRODUCTION_LOG_CALLS = 1024'),
                        runtime.index('function Methods:ProductionTick(g)'))
        # The one-type-per-pass return is gone.
        self.assertNotIn("p.waiting=handle; p.waitingSince=GetGameTick(); p.handleTimeoutReported=nil; p.status='waiting_native'; return",
                         runtime)

    def test_only_runtime_manual_and_identity_differ_from_v182(self):
        import filecmp
        changed = []
        for path in sorted(MOD183.rglob('*')):
            if path.is_file():
                other = MOD182 / path.relative_to(MOD183)
                self.assertTrue(other.exists(), f'{path} is new to v183')
                if not filecmp.cmp(path, other, shallow=False):
                    changed.append(str(path.relative_to(MOD183)))
        self.assertEqual(changed, ['README.md', 'lua/runtime.lua', 'mod_info.lua'])

    @unittest.skipUnless(LUA50, 'LUA50 is not set')
    def test_the_runtime_compiles_under_lua_5_0(self):
        script = ('local f,err=loadfile(%r); if not f then io.stderr:write(err); os.exit(1) end'
                  % str(MOD183 / 'lua/runtime.lua'))
        result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
