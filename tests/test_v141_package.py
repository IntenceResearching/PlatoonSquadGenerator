"""The v141 archive: v140 plus the Trajectory model and the heavy weight.

v141 adds two files and wires them into the runtime; nothing else changes. The
archive checks are therefore the v140 ones with the new UID, plus three specific
guards:

* both new modules are in the archive and are the files the packer composed;
* the runtime really asks for them (`PSGTrajectory141`, `PSGHeavy141`) and the
  snapshot carries the trajectory fields -- otherwise the panel would have
  nothing to draw;
* v141 still does not route a squad along the points and has no panel: those are
  the next steps and are named as such in TODO.md, so nobody mistakes this build
  for a finished feature.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally141_experiment as package

MOD = ROOT / 'experiments/rally-141/PlatoonSquadGenerator'


class V141ArchiveTests(unittest.TestCase):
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

    def test_the_two_new_modules_are_the_only_additions(self):
        self.assertEqual(sorted(package.ADDITIVE),
                         ['hook/lua/SimSync.lua', 'lua/chain_diagnostics.lua', 'lua/composition.lua',
                          'lua/heavy.lua', 'lua/perf.lua', 'lua/succession.lua', 'lua/trajectory.lua'])
        with ZipFile(package.ARCHIVE) as archive:
            for name in ('PlatoonSquadGenerator/lua/trajectory.lua',
                         'PlatoonSquadGenerator/lua/heavy.lua'):
                self.assertIn(name, archive.namelist())
                self.assertEqual(archive.read(name), (MOD / name.split('PlatoonSquadGenerator/')[1]).read_bytes())

    def test_the_version_and_uid_are_v141(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_141"', info)
        self.assertIn('version = 141', info)
        # The owner's rule: the card never claims a version we did not play.
        self.assertIn('v140 and v141 were not run in game', info)

    def test_the_runtime_asks_for_both_modules(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        for marker in (b"rawget(_G,'PSGTrajectory141')", b"rawget(_G,'PSGHeavy141')",
                       b'trajectory.lua', b'heavy.lua', b'self:TrajectoryAction',
                       b'out.trajectoryOn', b'out.trajectories'):
            self.assertIn(marker, runtime, marker)

    def test_the_snapshot_carries_the_trajectory_in_both_paths(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        # Once for the "no group yet" answer, once for a real group.
        self.assertEqual(runtime.count('trajectoryOn='), 2)

    def test_v141_does_not_route_a_squad_along_the_points_yet(self):
        # The model answers and records; nothing calls an order or a rally from it.
        trajectory = (MOD / 'lua/trajectory.lua').read_text(encoding='utf-8')
        for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally', 'Sync.'):
            self.assertNotIn(forbidden, trajectory, forbidden)

    def test_the_heavy_module_is_not_used_to_pick_a_squad_yet(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertEqual(runtime.count('HEAVY.'), 1)  # the single Methods.HeavyWeight accessor
        ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        self.assertNotIn('HeavyWeight', ui)


class V141NotesTests(unittest.TestCase):
    def setUp(self):
        self.todo = (ROOT / 'TODO.md').read_text(encoding='utf-8')
        self.design = (ROOT / 'docs/design/TRAJECTORY.md').read_text(encoding='utf-8')

    def test_the_model_and_the_weight_are_recorded_as_done(self):
        self.assertIn('trajectory.lua', self.todo)
        self.assertIn('heavy.lua', self.todo)
        self.assertIn('v141', self.todo)

    def test_the_next_steps_are_written_down(self):
        for marker in ('вкладк', 'маршрут', 'экспериментал'):
            self.assertIn(marker, self.todo, marker)

    def test_the_specification_still_holds_the_owners_rules(self):
        for marker in ('ближайш', 'широкий фронт', 'inCount:1'):
            self.assertIn(marker, self.design, marker)


if __name__ == '__main__':
    unittest.main()
