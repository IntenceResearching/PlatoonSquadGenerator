"""The v173 candidate contains the reviewed overlay and its latest guards.

The archive is built in a temporary directory.  In particular, these tests do
not create or replace ``releases/PlatoonSquadGenerator-173.zip``; native FAF
playtesting is still required before that release is published.
"""

import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally173_experiment as package


class V173ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.archive = Path(self.temporary.name) / 'PlatoonSquadGenerator-173-candidate.zip'
        package.build(self.archive)

    def read(self, name):
        with ZipFile(self.archive) as archive:
            return archive.read(f'{package.MOD_FOLDER}/{name}').decode('utf-8')

    def test_exact_composition(self):
        content = package.payload()
        with ZipFile(self.archive) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(content))
            self.assertIsNone(archive.testzip())
            for name, data in content.items():
                self.assertEqual(archive.read(name), data, name)

    def test_the_candidate_is_what_the_packer_composes(self):
        self.assertEqual(package.verify(self.archive), self.archive)

    def test_the_module_list_did_not_grow(self):
        self.assertEqual(sorted(package.ADDITIVE),
                         ['hook/lua/SimSync.lua', 'lua/chain_diagnostics.lua',
                          'lua/composition.lua', 'lua/experimental.lua',
                          'lua/heavy.lua', 'lua/perf.lua', 'lua/sacu.lua',
                          'lua/succession.lua', 'lua/trajectory.lua'])

    def test_the_version_and_uid_are_v173(self):
        info = self.read('mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_173"', info)
        self.assertIn('version = 173', info)
        self.assertIn('name = "Platoon Squad Generator"', info)

    def test_the_card_says_no_version_history(self):
        info = self.read('mod_info.lua')
        description = info[info.index('description ='):info.index('selectable = true')]
        for banned in ('v12', 'v13', 'v14', 'v15', 'v16', 'fix', 'Fix',
                       'not run in game', 'experimental build', 'experimental mod',
                       'Experimental build'):
            self.assertNotIn(banned, description, banned)
        self.assertIn('Factories gather their finished units into squads', description)
        self.assertIn('AI disclosure', description)
        self.assertIn('Sim mod: every player in the game needs it', description)
        self.assertIn('License: MIT', description)

    def test_the_mod_readme_is_a_manual(self):
        text = self.read('README.md')
        self.assertIn('## 1. Как запустить', text)
        self.assertIn('## 2. Что мод делает сам', text)
        self.assertIn('## 7. Нюансы', text)
        self.assertIn('1. Распакуйте архив', text)
        self.assertIn('Squad Manager', text)
        for banned in ('v141', 'v158', 'v168', 'исправлен', 'Исправлен', 'fix',
                       'не запускалось', 'было исправлено'):
            self.assertNotIn(banned, text, banned)

    def test_the_latest_army_scan_and_projection_guards_are_shipped(self):
        runtime = self.read('lua/runtime.lua')
        service = self.read('lua/service.lua')
        trajectory = self.read('lua/trajectory.lua')
        ui = self.read('lua/ui.lua')
        for text in (
                'function Runtime.New(army)',
                'local entryOk,entry=D.Pcall(function()',
                'local qOk,q=D.Pcall(function() return u:GetCommandQueue() end)',
                "if entryOk and type(entry)=='table' then",
                'if table.getn(found)>EXPERIMENTAL_SCAN_MAX then',
                "busyLeader,busyReason=leader.id,'queue_unknown'"):
            self.assertIn(text, runtime)
        self.assertIn('local function NewRuntime(Runtime,army)', service)
        self.assertIn('local rt=Runtime.New(army)', service)
        self.assertIn('entry={rt=NewRuntime(Runtime,target)', service)
        self.assertIn('entry={rt=NewRuntime(Runtime,source)', service)
        self.assertIn("root.byArmy[key] = slot", trajectory)
        self.assertIn('local ok,made=S.Diagnostics.Pcall(unproject,view,screen)', ui)
        self.assertIn('if ok then point=made end', ui)
        self.assertIn('S.MapWorldPosition=function(view,x,y)', ui)
        self.assertIn('local p=S.MapWorldPosition(self,event.MouseX or event.x,event.MouseY or event.y)', ui)
        self.assertIn('if projectionFailed then', ui)
        self.assertIn('-- Consume the matching release too', ui)
        self.assertIn('if x0==nil then return false end', ui)
        self.assertIn('if not ZoneFinite(area[i]) then return nil end', ui)


if __name__ == '__main__':
    unittest.main()
