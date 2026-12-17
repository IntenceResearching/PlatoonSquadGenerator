"""SquadManager's separate identity, discovery hooks, and reproducible archive."""
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from lupa import LuaRuntime
import sys

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/squadmanager-0.9.105/SquadManager'
sys.path.insert(0, str(ROOT / 'tools'))
import package_squadmanager_0_9_105 as pack

class SeparateModTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
          __active_mods={{uid='platoon_squad_generator_105',location='/mods/old'},
                         {uid='SquadManager',location='/mods/SquadManager'}}
          paths={}; created=nil; updated=false; requested=false; warned=false
          Runtime={OrderHint=function(self,army,ids) hinted=army end}
          function import(path)
            table.insert(paths,path)
            if path=='/mods/SquadManager/lua/ui.lua' then
              return {Create=function(mod) created=mod.location end,Update=function(payload) updated=payload.flag end}
            elseif path=='/mods/SquadManager/lua/runtime.lua' then
              return {GetRuntime=function() return Runtime end}
            elseif path=='/mods/SquadManager/lua/service.lua' then
              return {Request=function(runtime,army,action,units,point,data) requested=action end}
            elseif path=='/mods/SquadManager/lua/probe.lua' then
              return {GetProbe=function() return {Run=function() end} end}
            elseif path=='/lua/simutils.lua' then return {GetCurrentCommandSourceArmy=function() return 1 end} end
            error('wrong import: '..path)
          end
          function WARN(message) warned=message end
          function CreateUI(replay) end
          function OnSync() end
          function SecureUnits(units) return units end
          Callbacks={}; Sync={SquadAssemblyPlaytest={flag=true}}
        ''')

    def execute_hook(self, name):
        self.lua.execute((MOD / name).read_text(encoding='utf-8'))

    def test_ui_and_sync_select_new_mod_even_if_old_is_first(self):
        self.execute_hook('hook/lua/ui/game/gamemain.lua')
        self.execute_hook('hook/lua/UserSync.lua')
        self.lua.execute('CreateUI(false); OnSync()')
        self.assertEqual(self.lua.eval('created'), '/mods/SquadManager')
        self.assertTrue(self.lua.eval('updated'))
        self.assertFalse(self.lua.eval('warned'))

    def test_sim_callback_selects_new_mod(self):
        self.execute_hook('hook/lua/SimCallbacks.lua')
        self.lua.execute("Callbacks.SquadAssemblyPlaytest({action='focus'},{}); Callbacks.SquadAssemblyPlaytest({action='orderHint',ids={1}}, {})")
        self.assertEqual(self.lua.eval('requested'), 'focus')
        self.assertEqual(self.lua.eval('hinted'), 1)
        self.assertFalse(self.lua.eval('warned'))

    def test_archive_identity_and_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            rebuilt=pack.build(Path(tmp)/'rebuilt.zip')
            with ZipFile(rebuilt) as archive, ZipFile(pack.ARCHIVE) as committed:
                self.assertEqual(sorted(archive.namelist()), sorted(committed.namelist()))
                self.assertTrue(all(n.startswith('SquadManager/') for n in archive.namelist()))
                for name in archive.namelist(): self.assertEqual(archive.read(name), committed.read(name))
                metadata=archive.read('SquadManager/mod_info.lua').decode()
                self.assertIn('name = "SquadManager"', metadata)
                self.assertIn('uid = "SquadManager"', metadata)
                self.assertIn('version = "0.9.105"', metadata)
