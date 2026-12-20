"""v116: the `issued` ledger is reconciled for handleless requests (E-11).

PR #43 (v115) left this open: \"реконсиляция `issued` для
`prod_issued_no_handle` — счётчик выдач без дескриптора пока только
показывается, не сверяется\".  A successful `IssueBuildFactory` can return
`nil` (game_28281447: ok=true, handle=nil, 25 units built), so the request
cannot be polled; v97 accounted it from build starts, but nothing reported
the positive reconciliation and nothing showed what was still outstanding.

These exercise the rally-116 runtime in mocked environments and on stock
Lua 5.0; they do not reproduce FAF/LuaPlus or prove the game behaviour.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-116/PlatoonSquadGenerator'
ARCHIVE = ROOT / 'releases/PlatoonSquadGenerator-116.zip'
PREFIX = 'PlatoonSquadGenerator/'

HANDLELESS_PREPARE = '''
  function production_prepare(count)
    setup(); root.q={}; root.paused=false; root.PSGNativeRepeat=false
    rt:SavePlans(g,{{items={{blueprint='tank',count=count or 2}},repeats=1}},true)
    function root:GetNumBuildOrders() return table.getn(self.q) end
    orders={}; handles={}
    -- This engine returns a plain command: ok=true with a nil handle (E-11).
    function IssueBuildFactory(units,bp,n)
      assert(units[1]==root)
      table.insert(orders,{bp=bp,count=n}); return nil
    end
    function IsCommandDone(h) return h.done end
    function enable(nativeRepeat)
      return rt:Action(1,'production_enable',{},nil,
        {groupId=g.id,expectedRevision=g.revision,nativeRepeat=nativeRepeat})
    end
  end
'''


class V116HandlelessReconciliationTests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(HANDLELESS_PREPARE)

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)
    def logs(self): return self.ev("table.concat(logs,'\\n')")

    def _issue(self, count=2):
        self.runlua(f'''
          production_prepare({count})
          assert(enable(false).key=='production_started')
          rt:Tick()
          assert(table.getn(orders)==1, 'expected one request')
          assert(g.production.status=='issued_no_handle',
            tostring(g.production.status))
        ''')

    def test_handleless_request_is_tracked_and_reconciled_by_starts(self):
        self._issue()
        self.assertEqual(self.ev('g.production.issued.tank'), 2)
        self.assertEqual(self.ev('g.production.handlelessPending.tank'), 2)
        self.assertNotIn('production_handleless_reconciled', self.logs())
        self.runlua('a=build(root,101); b=build(root,102)')
        # The same observed starts that debit `issued` settle the handleless
        # reservation, and the positive fact is logged once.
        self.assertIsNone(self.ev('g.production.handlelessPending.tank'))
        self.assertEqual(self.ev('g.production.issued.tank'), 0)
        self.assertIn('event=production_handleless_reconciled blueprint=tank',
                      self.logs())
        self.assertEqual(
            self.logs().count('event=production_handleless_reconciled'), 1)

    def test_reconciliation_never_exceeds_the_issued_ledger(self):
        self._issue()
        self.runlua('a=build(root,101)')
        # Invariant: handlelessPending[bp] <= issued[bp] after every fact.
        self.assertEqual(self.ev('g.production.handlelessPending.tank'), 1)
        self.assertEqual(self.ev('g.production.issued.tank'), 1)
        self.runlua('b=build(root,102)')
        self.assertEqual(self.ev('g.production.handlelessPending.tank or 0'), 0)
        self.assertEqual(self.ev('g.production.issued.tank'), 0)

    def test_status_line_shows_the_outstanding_handleless_reservation(self):
        self._issue()
        self.runlua('rt:Counters(1)')
        text = self.logs()
        self.assertIn('production status=issued_no_handle', text)
        self.assertIn('issued={tank=2}', text)
        self.assertIn('handleless={tank=2}', text)
        # After the reconciliation the same line reports an empty handleless
        # set: the counter is verified, not merely accumulated.  The status
        # line is sampled at most once per 100 ticks, so advance the clock.
        self.runlua('a=build(root,101); b=build(root,102); now=now+100; rt:Counters(1)')
        self.assertIn('handleless={}', self.logs())

    def test_blocked_diagnostic_reports_what_is_still_unmatched(self):
        self._issue()
        self.runlua('a=build(root,101); now=now+700; rt:Tick()')
        # The grace window expired with one unit still unmatched: the latch
        # is the negative verdict, and the diagnostic shows the remainder.
        self.runlua('now=now+10; rt:Tick()')
        self.assertEqual(self.ev('g.production.blocked'), 'unknown_result')
        text = self.logs()
        self.assertIn('event=blocked reason=unknown_result', text)
        self.assertIn('handleless={tank=1}', text)
        self.assertNotIn('production_handleless_reconciled', text)

    def test_no_start_within_the_grace_window_never_reorders_blindly(self):
        self._issue()
        # No start at all: 600 ticks later the reservation latches and the
        # request is not issued again (v97/v115 negative path unchanged).
        self.runlua('now=now+700; rt:Tick(); now=now+10; rt:Tick()')
        self.assertEqual(self.ev('g.production.blocked'), 'unknown_result')
        for _ in range(5):
            self.runlua('now=now+50; rt:Tick()')
        self.assertEqual(self.ev('table.getn(orders)'), 1)
        self.assertNotIn('production_handleless_reconciled', self.logs())

    def test_no_reorder_while_the_handleless_reservation_is_pending(self):
        self._issue(4)
        # One of four units started: `issued` plus `active` still cover the
        # whole demand, so the deficit logic must not issue a second order.
        self.runlua('a=build(root,101)')
        for _ in range(5):
            self.runlua('now=now+10; rt:Tick()')
        self.assertEqual(self.ev('table.getn(orders)'), 1)
        self.assertEqual(self.ev('g.production.handlelessPending.tank'), 3)
        self.assertIsNone(self.ev('g.production.blocked'))


class V116DeadLedgerCleanupTests(unittest.TestCase):
    """A dead quiet ledger keeps its handleless reservation (retire check)."""

    runlua = fixture.PlaytestRuntimeTests.runlua

    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.lua.execute('ScenarioInfo={size={512,512}}')
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]
          p={enabled=true,issued={tank=0},active={},activeProducer={},army=1}
          g.production=p; rt.productionLocks[root]=p
          function disable() return rt:Action(1,'disable',{},nil,{groupId=g.id}) end
          function kill() root.Dead=true; root:Event('OnKilled') end
        ''')

    def ev(self, text): return self.lua.eval(text)

    def test_dead_quiet_ledger_is_not_retired_with_handleless_outstanding(self):
        self.runlua('p.handlelessPending={tank=1}; disable(); kill()')
        self.assertIsNotNone(self.ev('rt.productionLocks[root]'))

    def test_dead_quiet_ledger_retires_once_handleless_is_reconciled(self):
        self.runlua('p.handlelessPending={}; disable(); kill()')
        self.assertIsNone(self.ev('rt.productionLocks[root]'))


def _fixture_source(filename, classname):
    import ast
    tree = ast.parse((ROOT / 'tests' / filename).read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == classname)
    setup = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'setUp')
    literals = [n.args[0].value for n in ast.walk(setup)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == 'execute' and n.args
                and isinstance(n.args[0], ast.Constant)
                and isinstance(n.args[0].value, str) and len(n.args[0].value) > 1000]
    if len(literals) != 1:
        raise ValueError('expected exactly one Lua mock setup in ' + filename)
    return literals[0]


@unittest.skipUnless(os.environ.get('LUA50'), 'set LUA50 to a stock Lua 5.0 executable')
class StockLua50HandlelessReconciliationTests(unittest.TestCase):
    """The packaged v116 handleless flow on stock Lua 5.0, not lupa 5.1."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)
        with ZipFile(ARCHIVE) as archive:
            for name in archive.namelist():
                if name.startswith(PREFIX + 'lua/') and name.endswith('.lua'):
                    (self.tmp / Path(name).name).write_bytes(archive.read(name))
        self.base = str(self.tmp).replace('\\', '/') + '/'

    def run_lua(self, script):
        proc = subprocess.run([os.environ['LUA50'], '-'], input=script,
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + '\n' + proc.stderr)

    def test_handleless_reservation_reconciles_on_stock_lua50(self):
        self.run_lua(
            "local base=" + repr(self.base) + "\n"
            "assert(_VERSION=='Lua 5.0' and string.match==nil and math.huge==nil)\n"
            "PSGChainDiagnostics108=assert(loadfile(base..'chain_diagnostics.lua'))()\n"
            "L=assert(loadfile(base..'localization.lua'))()\n"
            "Runtime=assert(loadfile(base..'runtime.lua'))()\n"
            + _fixture_source('test_playtest_runtime.py', 'PlaytestRuntimeTests') + '\n'
            + r'''
          root.q={}; root.paused=false; root.PSGNativeRepeat=false
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          function root:GetNumBuildOrders() return table.getn(self.q) end
          orders={}
          function IssueBuildFactory(units,bp,n)
            table.insert(orders,{bp=bp,count=n}); return nil
          end
          function IsCommandDone(h) return h.done end
          local r=rt:Action(1,'production_enable',{},nil,
            {groupId=g.id,expectedRevision=g.revision,nativeRepeat=false})
          assert(r.key=='production_started', tostring(r.key))
          rt:Tick()
          assert(table.getn(orders)==1)
          assert(g.production.status=='issued_no_handle', tostring(g.production.status))
          assert(g.production.issued.tank==2 and g.production.handlelessPending.tank==2)
          build(root,101); build(root,102)
          assert(g.production.handlelessPending.tank==nil)
          assert(g.production.issued.tank==0)
          local reconciled=false
          for _,text in ipairs(logs) do
            if string.find(text,'event=production_handleless_reconciled blueprint=tank',1,true) then
              reconciled=true
            end
          end
          assert(reconciled,'positive reconciliation missing from the log')
          rt:Counters(1)
          local shown=false
          for _,text in ipairs(logs) do
            if string.find(text,'handleless={}',1,true) then shown=true end
          end
          assert(shown,'status line does not show the reconciled ledger')
        ''')


if __name__ == '__main__':
    unittest.main()
