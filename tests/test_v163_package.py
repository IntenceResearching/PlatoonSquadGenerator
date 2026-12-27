"""Архив v163: тот же состав, что у v163, плюс счётчик чередования.

Состав не менялся — v163 правит `trajectory.lua` и `runtime.lua`, ни одного
нового модуля. Проверки те же, что у v163, плюс две: в архиве лежит счётчик
чередования и в рантайме — строка `trajectory_phase`.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally163_experiment as package

MOD = ROOT / 'experiments/rally-163/PlatoonSquadGenerator'


class V163ArchiveTests(unittest.TestCase):
    def setUp(self):
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)), ('VERSION', 82),
                                ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start(); self.addCleanup(p.stop)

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
        self.assertNotIn('lua/area.lua', package.ADDITIVE)
        self.assertEqual(sorted(package.ADDITIVE),
                         ['hook/lua/SimSync.lua', 'lua/chain_diagnostics.lua',
                          'lua/composition.lua', 'lua/experimental.lua',
                          'lua/heavy.lua', 'lua/perf.lua', 'lua/sacu.lua',
                          'lua/succession.lua', 'lua/trajectory.lua'])

    def test_the_shipped_runtime_carries_the_area_scan(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read(
                f'{package.MOD_FOLDER}/lua/runtime.lua').decode('utf-8')
            model = archive.read(
                f'{package.MOD_FOLDER}/lua/experimental.lua').decode('utf-8')
        self.assertIn('function Methods:ExperimentalScanAreas(', runtime)
        self.assertIn('event=experimental_candidate', runtime)
        self.assertIn('function Module.Areas(', model)
        self.assertIn('SCAN_RADIUS_DEFAULT', model)

    def test_the_shipped_trajectory_carries_the_session_marker(self):
        with ZipFile(package.ARCHIVE) as archive:
            trajectory = archive.read(
                f'{package.MOD_FOLDER}/lua/trajectory.lua').decode('utf-8')
        for name in ('Module.AttachSession(', 'Module.Sync(', 'Module.Confirm(',
                     'PSGTrajectorySession', "reason = 'save_load'"):
            self.assertIn(name, trajectory)

    def test_the_shipped_wave_promotes_one_anti_air_squad(self):
        with ZipFile(package.ARCHIVE) as archive:
            model = archive.read(
                f'{package.MOD_FOLDER}/lua/experimental.lua').decode('utf-8')
            runtime = archive.read(
                f'{package.MOD_FOLDER}/lua/runtime.lua').decode('utf-8')
            heavy = archive.read(
                f'{package.MOD_FOLDER}/lua/heavy.lua').decode('utf-8')
        self.assertIn('function Module.GroupOrder(', model)
        self.assertIn('rule=one_per_group', runtime)
        self.assertIn('Module.OVERRIDES = {}', heavy)

    def test_the_shipped_trajectory_carries_the_alternation_counter(self):
        with ZipFile(package.ARCHIVE) as archive:
            trajectory = archive.read(
                f'{package.MOD_FOLDER}/lua/trajectory.lua').decode('utf-8')
            runtime = archive.read(
                f'{package.MOD_FOLDER}/lua/runtime.lua').decode('utf-8')
        for name in ('Module.Phase(', 'Module.Advance(', 'Module.Turn(',
                     'Module.Assigned('):
            self.assertIn(name, trajectory)
        self.assertIn('phases = {}', trajectory)
        self.assertEqual(runtime.count("'trajectory_phase'"), 1)

    def test_the_version_and_uid_are_v163(self):
        with ZipFile(package.ARCHIVE) as archive:
            info = archive.read(f'{package.MOD_FOLDER}/mod_info.lua').decode('utf-8')
        self.assertIn('uid = "platoon_squad_generator_163"', info)
        self.assertIn('version = 163', info)
        self.assertIn('name = "Platoon Squad Generator"', info)

    def test_the_text_does_not_claim_a_run_in_game(self):
        with ZipFile(package.ARCHIVE) as archive:
            info = archive.read(f'{package.MOD_FOLDER}/mod_info.lua').decode('utf-8')
        self.assertIn('were not run in game', info)
        self.assertIn('v139 to v163', info)


if __name__ == '__main__':
    unittest.main()
