"""The v142 archive: v141 plus the experimental's squad pick.

v142 adds one file and wires it into the runtime; nothing else changes. The
archive checks are the v141 ones with the new UID, plus:

* the three additive modules are in the archive and are the files the packer
  composed;
* the runtime really asks for them (`PSGTrajectory142`, `PSGHeavy142`,
  `PSGExperimental142`);
* neither the trajectory model nor the experimental selection issues an order:
  the routing, the panel and the merge itself are the next steps and are named as
  such in TODO.md, so nobody mistakes this build for a finished feature.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally142_experiment as package

MOD = ROOT / 'experiments/rally-142/PlatoonSquadGenerator'


class V142ArchiveTests(unittest.TestCase):
    def setUp(self):
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)), ('VERSION', 82),
                                ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start(); self.addCleanup(p.stop)

    def test_exact_composition(self):
        sources = package.compose(package.SOURCE_ROOT / package.MOD_FOLDER, package.OVERLAY,
                                  package.FILES, package.OVERLAY_FILES, package.ADDITIVE)
        with ZipFile(package.ARCHIVE) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(package.FILES))
            self.assertIsNone(archive.testzip())
            for name, source, _ in sources:
                self.assertEqual(archive.read(f'{package.MOD_FOLDER}/{name}'), source.read_bytes(), name)

    def test_the_archive_is_what_the_packer_composes(self):
        self.assertEqual(package.verify(), package.ARCHIVE)

    def test_the_three_new_modules_are_the_only_additions(self):
        self.assertEqual(sorted(package.ADDITIVE),
                         ['hook/lua/SimSync.lua', 'lua/chain_diagnostics.lua', 'lua/composition.lua',
                          'lua/experimental.lua', 'lua/heavy.lua', 'lua/perf.lua',
                          'lua/succession.lua', 'lua/trajectory.lua'])
        with ZipFile(package.ARCHIVE) as archive:
            for name in ('PlatoonSquadGenerator/lua/trajectory.lua',
                         'PlatoonSquadGenerator/lua/heavy.lua',
                         'PlatoonSquadGenerator/lua/experimental.lua'):
                self.assertIn(name, archive.namelist())
                self.assertEqual(archive.read(name), (MOD / name.split('PlatoonSquadGenerator/')[1]).read_bytes())

    def test_the_version_and_uid_are_v142(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_142"', info)
        self.assertIn('version = 142', info)
        # The owner's rule: the card never claims a version we did not play.
        self.assertIn('v140 to v142 were not run in game', info)

    def test_the_runtime_asks_for_every_module(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        for marker in (b"rawget(_G,'PSGTrajectory142')", b"rawget(_G,'PSGHeavy142')",
                       b"rawget(_G,'PSGExperimental142')",
                       b'trajectory.lua', b'heavy.lua', b'experimental.lua',
                       b'self:TrajectoryAction', b'out.trajectoryOn', b'out.trajectories',
                       b'Methods.ExperimentalPick', b'Methods.ExperimentalLeads'):
            self.assertIn(marker, runtime, marker)

    def test_the_snapshot_carries_the_trajectory_in_both_paths(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        # Once for the "no group yet" answer, once for a real group.
        self.assertEqual(runtime.count('trajectoryOn='), 2)

    def test_nothing_new_issues_an_order_yet(self):
        # The models answer and record; nothing calls an order or a rally from them.
        for name in ('lua/trajectory.lua', 'lua/experimental.lua'):
            body = (MOD / name).read_text(encoding='utf-8')
            for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally', 'Sync.'):
                self.assertNotIn(forbidden, body, f'{name}: {forbidden}')

    def test_the_weight_and_the_pick_are_not_used_by_the_panel_yet(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertEqual(runtime.count('HEAVY.'), 1)  # the single Methods.HeavyWeight accessor
        ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        for name in ('HeavyWeight', 'ExperimentalPick', 'ExperimentalLeads'):
            self.assertNotIn(name, ui)


class V142NotesTests(unittest.TestCase):
    def setUp(self):
        self.todo = (ROOT / 'TODO.md').read_text(encoding='utf-8')
        self.design = (ROOT / 'docs/design/TRAJECTORY.md').read_text(encoding='utf-8')

    def test_the_model_the_weight_and_the_pick_are_recorded_as_done(self):
        for marker in ('trajectory.lua', 'heavy.lua', 'experimental.lua', 'v141', 'v142'):
            self.assertIn(marker, self.todo, marker)

    def test_the_next_steps_are_written_down(self):
        for marker in ('вкладк', 'маршрут', 'экспериментал'):
            self.assertIn(marker, self.todo, marker)

    def test_the_specification_still_holds_the_owners_rules(self):
        for marker in ('ближайш', 'широкий фронт', 'inCount:1'):
            self.assertIn(marker, self.design, marker)


if __name__ == '__main__':
    unittest.main()
