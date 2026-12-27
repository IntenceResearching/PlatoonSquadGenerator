"""v171 archive: the three forward-reference fixes are in the shipped payload."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally171_experiment as package

MOD = ROOT / 'experiments/rally-171/PlatoonSquadGenerator'


class V171ArchiveTests(unittest.TestCase):
    def setUp(self):
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)), ('VERSION', 82),
                                ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start(); self.addCleanup(p.stop)

    def read(self, name):
        with ZipFile(package.ARCHIVE) as archive:
            return archive.read(f'{package.MOD_FOLDER}/{name}').decode('utf-8')

    def test_exact_composition(self):
        sources = package.compose(package.SOURCE_ROOT / package.MOD_FOLDER,
                                  package.OVERLAY, package.FILES,
                                  package.OVERLAY_FILES, package.ADDITIVE)
        with ZipFile(package.ARCHIVE) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(package.FILES))
            self.assertIsNone(archive.testzip())
            for name, source, _ in sources:
                self.assertEqual(archive.read(f'{package.MOD_FOLDER}/{name}'),
                                 source.read_bytes(), name)

    def test_the_archive_is_what_the_packer_composes(self):
        self.assertEqual(package.verify(), package.ARCHIVE)

    def test_the_module_list_did_not_grow(self):
        self.assertEqual(sorted(package.ADDITIVE),
                         ['hook/lua/SimSync.lua', 'lua/chain_diagnostics.lua',
                          'lua/composition.lua', 'lua/experimental.lua',
                          'lua/heavy.lua', 'lua/perf.lua', 'lua/sacu.lua',
                          'lua/succession.lua', 'lua/trajectory.lua'])

    def test_the_version_and_uid_are_v171(self):
        info = self.read('mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_171"', info)
        self.assertIn('version = 171', info)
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
        self.assertIn('## 6. Нюансы', text)
        self.assertIn('1. Распакуйте архив', text)
        for banned in ('v141', 'v158', 'v168', 'исправлен', 'Исправлен', 'fix',
                       'не запускалось', 'было исправлено'):
            self.assertNotIn(banned, text, banned)

    def test_the_shipped_runtime_declares_helpers_before_callers(self):
        runtime = self.read('lua/runtime.lua')
        self.assertLess(runtime.index('local quarantineDepartures'),
                        runtime.index('quarantineDepartures(objects)'))
        self.assertLess(runtime.index('local livePinUnit'),
                        runtime.index('livePinUnit(pinTarget.id'))
        self.assertIn('quarantineDepartures=function(units)', runtime)
        self.assertIn('livePinUnit=function(id, army)', runtime)

    def test_the_shipped_experimental_declares_distance_before_order(self):
        experimental = self.read('lua/experimental.lua')
        self.assertLess(experimental.index('local Distance'),
                        experimental.index('Distance(origin, a.center)'))
        self.assertIn('Distance=function(a, b)', experimental)

    def test_the_shipped_pin_and_tag_models_are_still_present(self):
        trajectory = self.read('lua/trajectory.lua')
        runtime = self.read('lua/runtime.lua')
        for name in ('local function CopyTarget(', 'function Module.ReleasePin(',
                     'function Module.Tags(', 'function Module.UnitRadius('):
            self.assertIn(name, trajectory)
        for name in ("rawget(_G,'GetUnitById')", 'unit:BeenDestroyed()',
                     'event=trajectory_pin_released', 'TRAJECTORY_PIN_INTERVAL=30'):
            self.assertIn(name, runtime)


if __name__ == '__main__':
    unittest.main()
