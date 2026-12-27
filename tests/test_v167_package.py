"""Архив v167: тот же состав, что у v166, плюс селектор по эскизу владельца.

Состав не менялся — v167 правит только `ui.lua` (полосы строк по под-вкладкам,
высота страницы 350, подгонка подписи под кнопку) и версию/UID в `mod_info.lua`,
ни одного нового модуля. Проверки: состав, побайтовое совпадение с упаковщиком,
версия, строки раскладки в архиве и то, что прошлые версии на месте.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally167_experiment as package

MOD = ROOT / 'experiments/rally-167/PlatoonSquadGenerator'


class V167ArchiveTests(unittest.TestCase):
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

    def test_the_shipped_model_carries_the_pin(self):
        with ZipFile(package.ARCHIVE) as archive:
            trajectory = archive.read(
                f'{package.MOD_FOLDER}/lua/trajectory.lua').decode('utf-8')
            runtime = archive.read(
                f'{package.MOD_FOLDER}/lua/runtime.lua').decode('utf-8')
            ui = archive.read(
                f'{package.MOD_FOLDER}/lua/ui.lua').decode('utf-8')
        for name in ('local function CopyTarget(', 'function Module.ReleasePin(',
                     "step.action = target.kind == 'repair' and 'repair' or 'attack'"):
            self.assertIn(name, trajectory)
        for name in ("rawget(_G,'GetUnitById')", 'unit:BeenDestroyed()',
                     'event=trajectory_pin_released', 'TRAJECTORY_PIN_INTERVAL=30',
                     'IssueRepair(units,unit)'):
            self.assertIn(name, runtime)
        self.assertIn('if event.Modifiers.Alt then return previous(self,event) end', ui)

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

    def test_the_shipped_picker_follows_the_sketch(self):
        """v167: selector strip on top, then 3 + 2 + 3 blocks, five cells, three spares."""
        with ZipFile(package.ARCHIVE) as archive:
            ui = archive.read(
                f'{package.MOD_FOLDER}/lua/ui.lua').decode('utf-8')
            runtime = archive.read(
                f'{package.MOD_FOLDER}/lua/runtime.lua').decode('utf-8')
        self.assertIn("List(page,4,158,336,50,'trajectory_pick_strip')", ui)
        self.assertIn("for index=1,5 do", ui)
        self.assertIn("index<=2 and 254 or 302,", ui)
        self.assertIn('if table.getn(spare)>=3 then break end', runtime)

    def test_the_shipped_panel_keeps_its_rows_apart(self):
        """v167: the rows of the four sub-tabs own their bands and the page is 350.

        The player's v166 screenshots showed the Trajectory page as one pile of
        captions: the hint over the sub-tabs, the add-point row over the sweep
        buttons, the merge row inside the notice block.
        """
        with ZipFile(package.ARCHIVE) as archive:
            ui = archive.read(
                f'{package.MOD_FOLDER}/lua/ui.lua').decode('utf-8')
        self.assertIn('Size(S.pages.trajectory,344,350)', ui)
        self.assertNotIn('Size(S.pages.trajectory,344,384)', ui)
        self.assertIn('S.trajectorySubControls={', ui)
        self.assertIn('SubVisible(subGroups.zone,S.trajectorySub==\'zone\')', ui)
        self.assertIn('local function FitLabel(c)', ui)
        # Nothing may be drawn below the notice block: it starts at panel y=458 and
        # a page begins at 104, so 354 is the last usable page row.
        self.assertIn('S.Layout.SetWidth(S.trajectoryHint,336)', ui)

    def test_the_earlier_versions_are_still_there(self):
        with ZipFile(package.ARCHIVE) as archive:
            trajectory = archive.read(
                f'{package.MOD_FOLDER}/lua/trajectory.lua').decode('utf-8')
        for name in ('Module.AttachSession(', 'Module.Phase(', "action == 'trajectory_toggle'"):
            self.assertIn(name, trajectory)

    def test_the_version_and_uid_are_v167(self):
        with ZipFile(package.ARCHIVE) as archive:
            info = archive.read(f'{package.MOD_FOLDER}/mod_info.lua').decode('utf-8')
        self.assertIn('uid = "platoon_squad_generator_167"', info)
        self.assertIn('version = 167', info)
        self.assertIn('name = "Platoon Squad Generator"', info)

    def test_the_text_does_not_claim_a_run_in_game(self):
        with ZipFile(package.ARCHIVE) as archive:
            info = archive.read(f'{package.MOD_FOLDER}/mod_info.lua').decode('utf-8')
        self.assertIn('were not run in game', info)
        self.assertIn('v139 to v167', info)


if __name__ == '__main__':
    unittest.main()
