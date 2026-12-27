"""The v143 archive: v142 plus the Trajectory tab in the panel.

v143 changes two shipped lua files (`ui.lua`, `localization.lua`) and adds one
test set; the module list is the v142 one. The archive checks are therefore the
v142 ones with the new UID, plus:

* the tab exists in the archive's `ui.lua` and its texts exist in both languages
  in the archive's `localization.lua` -- the file that ships, not a copy;
* the page still issues no order: it places no points and walks no squad, and
  TODO.md says so.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally152_experiment as package

MOD = ROOT / 'experiments/rally-152/PlatoonSquadGenerator'


class V152ArchiveTests(unittest.TestCase):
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

    def test_the_module_list_is_the_v142_one(self):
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

    def test_the_version_and_uid_are_v152(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_152"', info)
        self.assertIn('version = 152', info)
        # The owner's rule: the card never claims a version we did not play.
        self.assertIn('v140 to v152 were not run in game', info)

    def test_the_runtime_asks_for_every_module(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        for marker in (b"rawget(_G,'PSGTrajectory152')", b"rawget(_G,'PSGHeavy152')",
                       b"rawget(_G,'PSGExperimental152')",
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

    def test_the_trajectory_tab_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            localization = archive.read('PlatoonSquadGenerator/lua/localization.lua')
        for marker in (b"S.pages.trajectory", b"trajectory_toggle", b"trajectory_create",
                       b"S.RenderTrajectory", b"S.trajectoryPointList",
                       b"S.trajectoryGroupList"):
            self.assertIn(marker, ui, marker)
        # Four tabs share the row: the step and the width of the three older ones
        # changed, which is why the geometry tests are re-run on this build.
        self.assertIn(b"{'groups','overview','squads','trajectory'}", ui)
        for key in (b'trajectory_tab', b'trajectory_on', b'trajectory_off', b'trajectory_hint',
                    b'tip_trajectory_toggle', b'trajectory_link_chain'):
            self.assertIn(key, localization, key)
            self.assertEqual(localization.count(key), 2, f'{key} must be in ru and en')

    def test_the_point_placement_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            localization = archive.read('PlatoonSquadGenerator/lua/localization.lua')
        for marker in (b"ArmTrajectoryPoint", b"'trajectory_point'", b"'trajectory_point_remove'",
                       b"StartCommandMode", b"RULEUCC_Patrol", b"EndTrajectoryPointMode",
                       b"extra.x=p[1]", b"TrajectoryPointAt", b"S.dragPoint"):
            self.assertIn(marker, ui, marker)
        for key in (b'trajectory_point', b'trajectory_point_remove', b'trajectory_point_armed',
                    b'trajectory_point_remove_sure', b'trajectory_point_drag',
                    b'tip_trajectory_point', b'tip_trajectory_point_remove'):
            for language in (b'L.ru.', b'L.en.'):
                self.assertEqual(localization.count(language + key + b'='), 1,
                                 f'{key} missing in {language.decode()}')

    def test_the_wave_plan_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            experimental = archive.read('PlatoonSquadGenerator/lua/experimental.lua')
        for marker in (b'function Module.Plan', b'no_experimental', b'no_squads'):
            self.assertIn(marker, experimental, marker)

    def test_the_zone_rule_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            experimental = archive.read('PlatoonSquadGenerator/lua/experimental.lua')
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        for marker in (b'function Module.Zone', b'function Module.Inside',
                       b'function Module.Qualifies', b'function Module.Take',
                       b'TAKE_DEFAULT', b'EXPERIMENTAL_MAX = 3'):
            self.assertIn(marker, experimental, marker)
        self.assertIn(b'idle=u:IsIdleState()==true', runtime)

    def test_the_experimental_registry_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            experimental = archive.read('PlatoonSquadGenerator/lua/experimental.lua')
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
        for marker in (b'function Module.IsExperimental', b'function Module.Registry'):
            self.assertIn(marker, experimental, marker)
        for marker in (b'function Methods:ScanExperimentals', b'experimental_registered',
                       b'experimental_lost', b'out.experimentals=self:ExperimentalList()'):
            self.assertIn(marker, runtime, marker)
        self.assertIn(b'trajectory_experimental_row', ui)

    def test_the_water_only_rule_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            trajectory = archive.read('PlatoonSquadGenerator/lua/trajectory.lua')
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        self.assertIn(b'function Module.WaterOnly', trajectory)
        for marker in (b'function Methods:AdjustTemplate', b'count=item.count*2',
                       b'entry.reserve=true', b'trajectory_water_only'):
            self.assertIn(marker, runtime, marker)

    def test_the_waiting_reason_reaches_the_player(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            localization = archive.read('PlatoonSquadGenerator/lua/localization.lua')
        for marker in (b'waiting_for_a_walkable_trajectory', b'g.trajectoryUnfit={reason=reason',
                       b'out.trajectoryUnfit='):
            self.assertIn(marker, runtime, marker)
        for marker in (b"trajectory_point_row_unfit", b'trajectoryUnfit'):
            self.assertIn(marker, ui, marker)
        for key in (b'trajectory_point_row_unfit', b'trajectory_unfit_point_wet',
                    b'trajectory_unfit_point_dry', b'trajectory_unfit_unknown'):
            for language in (b'L.ru.', b'L.en.'):
                self.assertEqual(localization.count(language + key + b'='), 1, f'{key} in {language}')

    def test_the_per_unit_rule_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            trajectory = archive.read('PlatoonSquadGenerator/lua/trajectory.lua')
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        for marker in (b'function Module.Select', b"return false, 'point_wet:'",
                       b"return false, 'point_dry:'", b"kind == 'amphibious'"):
            self.assertIn(marker, trajectory, marker)
        for marker in (b'TRAJECTORY.Select(', b'trajectory_route_split',
                       b'trajectory_route_unfit', b'no_unit_can_walk_every_point',
                       b'g.trajectoryRoute=trajectory'):
            self.assertIn(marker, runtime, marker)

    def test_the_route_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            trajectory = archive.read('PlatoonSquadGenerator/lua/trajectory.lua')
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        for marker in (b'function Module.Steps', b'function Module.Route',
                       b"action = 'patrol'", b'Module.NearestPoint'):
            self.assertIn(marker, trajectory, marker)
        for marker in (b'TRAJECTORY.Route(', b'event=trajectory_route',
                       b'g.routeFromTrajectory=true',
                       b'g.trajectoryTurn=not (g.routeFromTrajectory==true)'):
            self.assertIn(marker, runtime, marker)

    def test_the_map_draws_the_trajectory_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            markers = archive.read('PlatoonSquadGenerator/lua/map_markers.lua')
        for marker in (b"trajectory='c69bff'", b"kind='trajectory'", b"input.trajectory",
                       b"trajectory=rally.Move"):
            self.assertIn(marker, markers, marker)

    def test_the_point_placement_issues_no_order_and_moves_nothing_yet(self):
        ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        for forbidden in ('Issue', 'GiveOrder', 'SetRally'):
            self.assertNotIn(forbidden, ui[ui.index('-- v144: placing a point'):ui.index('S.Render=function()')],
                             forbidden)

    def test_the_weight_and_the_pick_are_not_used_by_the_panel_yet(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertEqual(runtime.count('HEAVY.'), 1)  # the single Methods.HeavyWeight accessor
        ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        for name in ('HeavyWeight', 'ExperimentalPick', 'ExperimentalLeads'):
            self.assertNotIn(name, ui, f'{name} is the next step, not this build')


class V152NotesTests(unittest.TestCase):
    def setUp(self):
        self.todo = (ROOT / 'TODO.md').read_text(encoding='utf-8')
        self.design = (ROOT / 'docs/design/TRAJECTORY.md').read_text(encoding='utf-8')

    def test_the_model_the_weight_and_the_pick_are_recorded_as_done(self):
        for marker in ('trajectory.lua', 'heavy.lua', 'experimental.lua', 'v152'):
            self.assertIn(marker, self.todo, marker)

    def test_the_next_steps_are_written_down(self):
        for marker in ('вкладк', 'маршрут', 'экспериментал'):
            self.assertIn(marker, self.todo, marker)

    def test_the_specification_still_holds_the_owners_rules(self):
        for marker in ('ближайш', 'широкий фронт', 'inCount:1'):
            self.assertIn(marker, self.design, marker)


if __name__ == '__main__':
    unittest.main()
