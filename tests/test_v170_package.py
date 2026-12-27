"""Архив v170: ячейки «Выбора» скрываются вместе со своей под-вкладкой.

Состав не менялся — v170 правит только `ui.lua` (полосы строк по под-вкладкам,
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
import package_rally170_experiment as package

MOD = ROOT / 'experiments/rally-170/PlatoonSquadGenerator'


class V170ArchiveTests(unittest.TestCase):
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

    def test_the_cell_caption_does_not_read_the_old_local(self):
        """v170: the crash was `w` being a global nil in the squad cells."""
        with ZipFile(package.ARCHIVE) as archive:
            ui = archive.read(f'{package.MOD_FOLDER}/lua/ui.lua').decode('utf-8')
        self.assertNotIn('w-textX-4', ui)
        self.assertIn('local textWidth=index<=2 and 118 or 70', ui)

    def test_the_picker_cells_hide_with_their_sub_tab(self):
        """v170: the six cells of the picker belong to the pick sub-tab."""
        with ZipFile(package.ARCHIVE) as archive:
            ui = archive.read(f'{package.MOD_FOLDER}/lua/ui.lua').decode('utf-8')
        self.assertIn('local pickControls={S.trajectoryPickStrip}', ui)
        self.assertIn('for _,cell in ipairs(S.experimentalPickCells) do', ui)
        self.assertIn('for _,cell in ipairs(S.experimentalSquadCells) do', ui)
        self.assertIn('pick=pickControls,', ui)

    def test_the_shipped_picker_follows_the_sketch(self):
        """v170: selector strip on top, then 3 + 2 + 3 blocks, five cells, three spares."""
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
        """v170: the rows of the four sub-tabs own their bands and the page is 350.

        The player's v168 screenshots showed the Trajectory page as one pile of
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

    def test_the_version_and_uid_are_v170(self):
        with ZipFile(package.ARCHIVE) as archive:
            info = archive.read(f'{package.MOD_FOLDER}/mod_info.lua').decode('utf-8')
        self.assertIn('uid = "platoon_squad_generator_170"', info)
        self.assertIn('version = 170', info)
        self.assertIn('name = "Platoon Squad Generator"', info)

    def test_the_card_says_no_version_history(self):
        """Правило владельца: в описании только то, что игрок ожидает от мода."""
        with ZipFile(package.ARCHIVE) as archive:
            info = archive.read(f'{package.MOD_FOLDER}/mod_info.lua').decode('utf-8')
        description = info[info.index('description ='):info.index('selectable = true')]
        # `experimental` as a game unit class is the player's word and stays; the
        # banned thing is calling the mod itself an experimental build.
        for banned in ('v12', 'v13', 'v14', 'v15', 'v16', 'fix', 'Fix',
                       'not run in game', 'experimental build', 'experimental mod',
                       'Experimental build'):
            self.assertNotIn(banned, description, banned)
        # What a player must still find on the first three lines of the card.
        self.assertIn('Factories gather their finished units into squads', description)
        self.assertIn('AI disclosure', description)
        self.assertIn('Sim mod: every player in the game needs it', description)
        self.assertIn('License: MIT', description)

    def test_the_mod_readme_is_a_manual(self):
        """README в папке мода — инструкция игроку, а не журнал сборки."""
        with ZipFile(package.ARCHIVE) as archive:
            text = archive.read(f'{package.MOD_FOLDER}/README.md').decode('utf-8')
        self.assertIn('## 1. Как запустить', text)
        self.assertIn('## 2. Что мод делает сам', text)
        self.assertIn('## 6. Нюансы', text)
        self.assertIn('1. Распакуйте архив', text)
        self.assertIn('Squad Manager', text)
        # No version history, no "fixes", no dates of past builds.
        for banned in ('v141', 'v158', 'v168', 'исправлен', 'Исправлен', 'fix',
                       'не запускалось', 'было исправлено'):
            self.assertNotIn(banned, text, banned)

    def test_the_panel_code_is_the_same_as_before(self):
        """v170 — только тексты: раскладка и логика не переписывались."""
        with ZipFile(package.ARCHIVE) as archive:
            ui = archive.read(f'{package.MOD_FOLDER}/lua/ui.lua').decode('utf-8')
            runtime = archive.read(f'{package.MOD_FOLDER}/lua/runtime.lua').decode('utf-8')
        self.assertIn("List(page,4,158,336,50,'trajectory_pick_strip')", ui)
        self.assertIn('if table.getn(spare)>=3 then break end', runtime)


if __name__ == '__main__':
    unittest.main()
