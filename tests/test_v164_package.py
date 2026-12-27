"""Архив v164: тот же состав, что у v163, плюс тэги, пропуски и бюджет.

Состав не менялся — v164 правит `trajectory.lua`, `runtime.lua`, `ui.lua` и
`localization.lua`, ни одного нового модуля. Проверки: состав, побайтовое
совпадение с упаковщиком, версия и то, что новые строки действительно попали в
архив.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally164_experiment as package

MOD = ROOT / 'experiments/rally-164/PlatoonSquadGenerator'


class V164ArchiveTests(unittest.TestCase):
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

    def test_the_shipped_model_reads_the_engine_tags(self):
        with ZipFile(package.ARCHIVE) as archive:
            trajectory = archive.read(
                f'{package.MOD_FOLDER}/lua/trajectory.lua').decode('utf-8')
        for name in ('function Module.Tags(', 'function Module.UnitRadius(',
                     'physics.MotionType', 'hash.AMPHIBIOUS',
                     'WaterCounts(', 'GetTerrainHeight'):
            self.assertIn(name, trajectory)

    def test_the_shipped_runtime_reports_skips_and_the_budget(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read(
                f'{package.MOD_FOLDER}/lua/runtime.lua').decode('utf-8')
        for name in ("'unit_skipped'", 'GROUP_SCAN_BUDGET=0.004',
                     'event=groups_budget served=', 'local function ClassTags(',
                     "setUnits(g,kept,'keep_pass',dropDetail)"):
            self.assertIn(name, runtime)

    def test_the_shipped_panel_warns_about_water(self):
        with ZipFile(package.ARCHIVE) as archive:
            ui = archive.read(
                f'{package.MOD_FOLDER}/lua/ui.lua').decode('utf-8')
            text = archive.read(
                f'{package.MOD_FOLDER}/lua/localization.lua').decode('utf-8')
        self.assertIn("T('trajectory_water_short')", ui)
        self.assertIn("T('trajectory_water_warning')", ui)
        self.assertIn("L.ru.trajectory_water_warning=", text)
        self.assertIn("L.en.trajectory_water_warning=", text)

    def test_the_earlier_versions_are_still_there(self):
        with ZipFile(package.ARCHIVE) as archive:
            trajectory = archive.read(
                f'{package.MOD_FOLDER}/lua/trajectory.lua').decode('utf-8')
        for name in ('Module.AttachSession(', 'Module.Phase(', "action == 'trajectory_toggle'"):
            self.assertIn(name, trajectory)

    def test_the_version_and_uid_are_v164(self):
        with ZipFile(package.ARCHIVE) as archive:
            info = archive.read(f'{package.MOD_FOLDER}/mod_info.lua').decode('utf-8')
        self.assertIn('uid = "platoon_squad_generator_164"', info)
        self.assertIn('version = 164', info)
        self.assertIn('name = "Platoon Squad Generator"', info)

    def test_the_text_does_not_claim_a_run_in_game(self):
        with ZipFile(package.ARCHIVE) as archive:
            info = archive.read(f'{package.MOD_FOLDER}/mod_info.lua').decode('utf-8')
        self.assertIn('were not run in game', info)
        self.assertIn('v139 to v164', info)


if __name__ == '__main__':
    unittest.main()
