"""v127 on the stock Lua 5.0 interpreter: the game runs 5.0, Lupa gives 5.1.

Lua 5.0 also enforces the 32-upvalue limit when a file is compiled. Set LUA50
to a stock Lua 5.0 executable. This is still a mock world, not the engine.
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_playtest_runtime as fixture
from v127_fixture import MOD127, WORLD

SCENARIO = """
  plan('tank',9,'heavy',2,'plane',4)
  building(500,47,47,2); building(501,50,50,nil)
  for i=1,8 do produce(root,'tank') end
  for i=1,2 do produce(root,'heavy') end
  for i=1,4 do produce(root,'plane') end
  for i=1,3 do step(30); arriveOrders() end
  checkCells(); step(10); assert(g.sent==0 and not g.fault,tostring(g.fault))
  action('rally',{},{150,0,150})
  for i=1,3 do step(30); arriveOrders() end
  assert(table.getn(g.units)==14)
  produce(root,'tank')
  for i=1,3 do step(30); arriveOrders() end
  assert(g.sent==1 and not g.fault,'sent='..g.sent..' '..tostring(g.fault))
  rt:Snapshot(1)
"""


@unittest.skipUnless(os.environ.get('LUA50'), 'set LUA50 to a stock Lua 5.0 executable')
class V127Lua50Tests(unittest.TestCase):
    def run50(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'case.lua'
            path.write_text(text, encoding='utf-8')
            return subprocess.run([os.environ['LUA50'], str(path)], capture_output=True, text=True, timeout=60)

    def test_every_source_compiles(self):
        lines = ["assert(_VERSION=='Lua 5.0' or string.find(_VERSION,'Lua 5.0',1,true),_VERSION)"]
        for source in sorted(MOD127.rglob('*.lua')):
            lines.append(f"assert(loadfile([[{source}]]))")
        result = self.run50('\n'.join(lines))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_full_assembly_cycle(self):
        source = Path(fixture.__file__).read_text(encoding='utf-8')
        world = re.search(r"self\.lua\.execute\(\'\'\'(.*?)\'\'\'\)", source, re.S).group(1)
        name = re.search(r'PSGChainDiagnostics\d+', (MOD127 / 'lua/runtime.lua').read_text(encoding='utf-8')).group(0)
        result = self.run50(f"""
          {name}=assert(loadfile([[{MOD127}/lua/chain_diagnostics.lua]]))()
          L=assert(loadfile([[{MOD127}/lua/localization.lua]]))()
          Runtime=assert(loadfile([[{MOD127}/lua/runtime.lua]]))()
          {world}
          {WORLD}
          {SCENARIO}
          print('cycle ok')
        """)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn('cycle ok', result.stdout)


if __name__ == '__main__':
    unittest.main()
