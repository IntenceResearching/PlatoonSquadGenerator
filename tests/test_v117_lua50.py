"""v117: dense-base rally query split (game_28297444).

The v116 field log on Hanna Oasis froze dispatch forever: 92 identical
`assembly_target_wait reason=query_unknown` lines, zero `assembly_target`
successes, squads fully built (30/30, 20/20) but never moving. The root
cause is `selectRallyPoint` rejecting the whole request when more than 256
structures sat within +-90 of the rally -- before the point itself was ever
tested -- while `resolveAssemblyRally` reported all six failure branches
under one `query_unknown` name (M-1: every skip must log its own reason).

These exercise the rally-117 runtime in mocked environments and on stock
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
MOD = ROOT / 'experiments/rally-117/PlatoonSquadGenerator'
ARCHIVE = ROOT / 'releases/PlatoonSquadGenerator-117.zip'
PREFIX = 'PlatoonSquadGenerator/'

# Structures placed beyond half+26 (~33 units for the mock's 8x8 skirt) from
# the rally can never overlap any candidate position; the v116 code rejected
# the request anyway as soon as there were more than 256 of them.
DENSE_STUB = '''
  function dense_far()
    local r={}
    for i=1,300 do
      local s=make(200+i,true)
      s.pos={50+40+(i%7),0,50+40+math.floor(i/7)}
      r[i]=s
    end
    return r
  end
'''

PREPARE = '''
  setup()
''' + DENSE_STUB + '''
  a=build(root,101); b=build(root,102)
'''


class V117DenseRallyQueryTests(unittest.TestCase):
    """The game_28297444 scenario must resolve, and every skip must be named."""

    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PREPARE)

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)
    def logs(self): return self.ev("table.concat(logs,'\\n')")

    def test_dense_base_regression_resolves_and_dispatches(self):
        # game_28297444: >256 structures around a free rally. Under v116 this
        # returned query_unknown forever; v117 resolves and dispatches.
        self.runlua('''
          function GetUnitsInRect() return dense_far() end
          now=30; rt:Tick()
        ''')
        self.assertIsNone(self.ev('g.assemblyResolutionBlocked'))
        self.assertIsNotNone(self.ev('g.assemblyRally'))
        self.assertIsNotNone(self.ev('a.moveTo'),
                             'squad must dispatch from a dense base')
        text = self.logs()
        self.assertIn('event=assembly_target ', text)
        self.assertNotIn('assembly_target_wait', text)

    def test_structure_at_the_rally_still_relocates(self):
        # The filter is exact: a structure inside the candidate zone keeps
        # blocking the centre, no matter how dense the rest of the base is.
        self.runlua('''
          function GetUnitsInRect()
            local r=dense_far()
            local near=make(950,true); near.pos={50,0,50}
            table.insert(r,1,near)
            return r
          end
          now=30; rt:Tick()
        ''')
        self.assertIsNone(self.ev('g.assemblyResolutionBlocked'))
        point = self.ev('g.assemblyRally')
        self.assertIsNotNone(point)
        self.assertTrue(point[0] != 50 or point[2] != 50,
                        'occupied centre must relocate, not ignore the box')
        self.assertIn('result=relocated', self.logs())

    def test_far_obstacles_are_decision_equivalent(self):
        # Direct API: an irrelevant box changes nothing, a relevant box does.
        self.runlua('''
          local bounds={0,0,512,512}
          local p1,s1=Runtime.SelectRallyPoint({50,0,50},{},bounds)
          local p2,s2=Runtime.SelectRallyPoint({50,0,50},
            {{x=90,z=90,halfX=7,halfZ=7}},bounds)
          assert(s1=='original' and s2=='original')
          assert(p1[1]==p2[1] and p1[3]==p2[3], 'far box changed the outcome')
          local p3,s3=Runtime.SelectRallyPoint({50,0,50},
            {{x=52,z=50,halfX=7,halfZ=7}},bounds)
          assert(s3=='relocated', 'near box must still block the centre')
          assert(p3[1]~=50 or p3[3]~=50)
        ''')

    def test_query_rect_is_reported_when_the_rect_query_fails(self):
        self.runlua('''
          function GetUnitsInRect() error('query failed') end
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.assemblyResolutionBlocked'), 'query_rect')
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'dispatch_wait_unknown')
        self.assertIsNone(self.ev('a.moveTo'))

    def test_query_keys_is_reported_for_a_sparse_rect_result(self):
        self.runlua('''
          function GetUnitsInRect() return {[2]=make(7,false)} end
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.assemblyResolutionBlocked'), 'query_keys')
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'dispatch_wait_unknown')

    def test_query_crowded_is_reported_above_the_rect_entry_cap(self):
        self.runlua('''
          function GetUnitsInRect()
            local r={}
            for i=1,4097 do r[i]=make(300+i,true) end
            return r
          end
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.assemblyResolutionBlocked'), 'query_crowded')
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'dispatch_wait_crowded')

    def test_query_category_is_reported_when_the_category_check_throws(self):
        self.runlua('''
          function GetUnitsInRect() return {make(8,false)} end
          function EntityCategoryContains() error('category boom') end
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.assemblyResolutionBlocked'), 'query_category')
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'dispatch_wait_unknown')

    def test_height_unknown_is_reported_when_the_height_read_fails(self):
        # The wrapped checkedPoint rethrows, and the native-adoption call site
        # runs before the gate: remove that source so the terrain error can
        # only fire inside resolveAssemblyRally's own height check.
        self.runlua('''
          function root:GetRallyPoint() return nil end
          function GetTerrainHeight() error('no terrain') end
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.assemblyResolutionBlocked'), 'height_unknown')
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'dispatch_wait_unknown')

    def test_select_invalid_is_reported_for_a_nonfinite_rally(self):
        self.runlua('''
          g.rally={0/0,0,50}
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.assemblyResolutionBlocked'), 'select_invalid')
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'dispatch_wait_unknown')

    def test_select_too_many_is_reported_above_the_obstacle_cap(self):
        self.runlua('''
          local obstacles={}
          for i=1,4097 do obstacles[i]={x=i,z=50,halfX=4,halfZ=4} end
          local p,s=Runtime.SelectRallyPoint({50,0,50},obstacles,{0,0,512,512})
          assert(p==nil and s=='too_many', tostring(s))
        ''')

    def test_every_dispatch_wait_status_has_text_in_both_languages(self):
        import re
        source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        table = re.search(r'local DISPATCH_WAIT_STATUS=\{(.*?)\n\}', source, re.S)
        self.assertIsNotNone(table)
        values = sorted(set(re.findall(r"'(dispatch_wait_\w+)'", table.group(1))))
        self.assertGreaterEqual(len(values), 10)
        for value in values:
            for lang in ('ru', 'en'):
                text = self.ev(f"L.{lang}['{value}']")
                self.assertIsInstance(text, str, (lang, value))
                self.assertGreater(len(text), 5, (lang, value))


class V116DenseBaseStillFails(unittest.TestCase):
    """The regression test discriminates: v116 freezes on the same scene."""

    def setUp(self):
        old = fixture.MOD
        fixture.MOD = ROOT / 'experiments/rally-116/PlatoonSquadGenerator'
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PREPARE)

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)

    def test_v116_rejects_the_dense_base_before_testing_the_point(self):
        self.runlua('''
          function GetUnitsInRect() return dense_far() end
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.assemblyResolutionBlocked'), 'query_unknown')
        self.assertIsNone(self.ev('a.moveTo'))


def _fixture_source(filename, classname):
    import ast
    tree = ast.parse((ROOT / 'tests' / filename).read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == classname)
    setup = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'setUp')
    literals = [n.args[0].value for n in ast.walk(setup)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == 'execute' and n.args
                and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str) and len(n.args[0].value) > 1000]
    if len(literals) != 1:
        raise ValueError('expected exactly one Lua mock setup in ' + filename)
    return literals[0]


@unittest.skipUnless(os.environ.get('LUA50'), 'set LUA50 to a stock Lua 5.0 executable')
class StockLua50DenseRallyTests(unittest.TestCase):
    """The packaged v117 dense-base flow on stock Lua 5.0, not lupa 5.1."""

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

    def test_dense_base_resolves_on_stock_lua50(self):
        self.run_lua(
            "local base=" + repr(self.base) + "\n"
            "assert(_VERSION=='Lua 5.0' and string.match==nil and math.huge==nil)\n"
            "PSGChainDiagnostics108=assert(loadfile(base..'chain_diagnostics.lua'))()\n"
            "L=assert(loadfile(base..'localization.lua'))()\n"
            "Runtime=assert(loadfile(base..'runtime.lua'))()\n"
            + _fixture_source('test_playtest_runtime.py', 'PlaytestRuntimeTests') + '\n'
            + DENSE_STUB + '\n'
            + r'''
          setup()
          function GetUnitsInRect() return dense_far() end
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
          assert(g.assemblyResolutionBlocked==nil,
            tostring(g.assemblyResolutionBlocked))
          assert(g.assemblyRally~=nil)
          assert(a.moveTo, 'squad must dispatch from a dense base')
          local target,waited=false,false
          for _,text in ipairs(logs) do
            if string.find(text,'event=assembly_target ',1,true) then target=true end
            if string.find(text,'assembly_target_wait',1,true) then waited=true end
          end
          assert(target,'assembly_target missing from the log')
          assert(not waited,'dense base must not wait on the query')
        ''')


if __name__ == '__main__':
    unittest.main()
