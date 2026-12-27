"""The v159 archive: v159 minus the last two Lua 5.1 calls.

v159 fixed the parse error (`%` in `ui.lua`); v159 fixes what parses and fails
only at call time: `string.match` (v148, the trajectory-unfit wait) and
`math.fmod` (v121, route diagnostics). Both were found by asking a stock Lua 5.0
binary about every library call in the archive. The archive checks are the v159
ones with the new UID and the claim that the two sites use `string.find` and
`math.mod`.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally159_experiment as package

MOD = ROOT / 'experiments/rally-159/PlatoonSquadGenerator'


class V159ArchiveTests(unittest.TestCase):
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

    def test_the_module_list_has_the_sacu_module(self):
        self.assertEqual(sorted(package.ADDITIVE),
                         ['hook/lua/SimSync.lua', 'lua/chain_diagnostics.lua', 'lua/composition.lua',
                          'lua/experimental.lua', 'lua/heavy.lua', 'lua/perf.lua',
                          'lua/sacu.lua', 'lua/succession.lua', 'lua/trajectory.lua'])
        with ZipFile(package.ARCHIVE) as archive:
            for name in ('PlatoonSquadGenerator/lua/trajectory.lua',
                         'PlatoonSquadGenerator/lua/heavy.lua',
                         'PlatoonSquadGenerator/lua/experimental.lua'):
                self.assertIn(name, archive.namelist())
                self.assertEqual(archive.read(name), (MOD / name.split('PlatoonSquadGenerator/')[1]).read_bytes())

    def test_the_version_and_uid_are_v159(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_159"', info)
        self.assertIn('version = 159', info)
        # The owner's rule: the card never claims a version we did not play.
        self.assertIn('v139 to v159 were not run in game', info)

    def test_the_runtime_asks_for_every_module(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        for marker in (b"rawget(_G,'PSGTrajectory152')", b"rawget(_G,'PSGHeavy152')",
                       b"rawget(_G,'PSGExperimental159')",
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

    def test_the_zone_and_the_counter_are_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            experimental = archive.read('PlatoonSquadGenerator/lua/experimental.lua')
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            markers = archive.read('PlatoonSquadGenerator/lua/map_markers.lua')
        for marker in (b'function Module.Bounds', b'function Module.IsInsideBounds',
                       b'function Module.Radius', b'function Module.Qualified',
                       b'function Module.Counter', b'ZONE_DEFAULT'):
            self.assertIn(marker, experimental, marker)
        for marker in (b'GetListOfUnits', b'categories.EXPERIMENTAL', b'IsInsideBounds',
                       b'next(q)==nil', b'experimental_zone_place', b'experimental_take',
                       b'out.experimentalZone=self:ExperimentalZoneSnapshot()',
                       b'out.experimentalWave=counter'):
            self.assertIn(marker, runtime, marker)
        self.assertIn(b'GetUnitsInRect', runtime, 'the v150 fallback must stay')
        for marker in (b'trajectory_sub_zone', b'trajectory_zone_shape', b'trajectory_zone_wave',
                       b'trajectory_zone_list', b'SendExperimental', b'groups[1]=WaveCounterText()'):
            self.assertIn(marker, ui, marker)
        for marker in (b"zone='ff4a1e'", b'local function DrawZone', b"kind='zone'"):
            self.assertIn(marker, markers, marker)

    def test_the_wave_orders_one_wide_front_formation(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        for marker in (b'function Methods:ExperimentalWaveTick', b"IssueFormPatrol",
                       b"IssueFormMove", b"'AttackFormation'", b'IssueClearCommands',
                       b'quarantineDepartures(objects)', b'experimental_wave_issued',
                       b'experimental_wave_wait'):
            self.assertIn(marker, runtime, marker)
        # The model stays free of orders: only the runtime may issue one.
        model = (MOD / 'lua/experimental.lua').read_text(encoding='utf-8')
        for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally'):
            self.assertNotIn(forbidden, model, forbidden)

    def test_the_new_texts_are_in_the_archive_in_both_languages(self):
        with ZipFile(package.ARCHIVE) as archive:
            localization = archive.read('PlatoonSquadGenerator/lua/localization.lua')
        for key in (b'trajectory_sub_zone', b'trajectory_zone_hint', b'trajectory_zone_shape',
                    b'trajectory_zone_place', b'trajectory_zone_clear', b'trajectory_zone_take',
                    b'trajectory_wave_counter', b'trajectory_wave_no_experimental',
                    b'trajectory_wave_no_squads', b'trajectory_wave_ready',
                    b'experimental_zone_armed', b'experimental_shape_circle',
                    b'experimental_shape_square', b'experimental_wave_on',
                    b'experimental_revision_conflict', b'marker_zone'):
            for language in (b'L.ru.', b'L.en.'):
                self.assertEqual(localization.count(language + key + b'='), 1,
                                 f'{key} missing in {language.decode()}')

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

    def test_the_panel_still_asks_the_sim_for_the_weight(self):
        # v156: the sim ranks squads with the metric; the panel must not compute a
        # weight of its own.
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertIn('Methods.HeavyWeight', runtime)
        self.assertIn('HEAVY.Squad(entries)', runtime)
        ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        for forbidden in ('HeavyWeight', 'HEAVY.', 'Weigh('):
            self.assertNotIn(forbidden, ui, forbidden)

    def test_the_merge_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            experimental = archive.read('PlatoonSquadGenerator/lua/experimental.lua')
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
        for marker in (b'function Module.Merge(', b'function Module.Split(',
                       b'function Module.MergeIndex(', b'function Module.SameId(',
                       b'MERGED_MAX = 2', b"return nil, 'stack'", b"return nil, 'same'",
                       b"return nil, 'squads'", b"dead = true", b"unreachable = true",
                       b'function Module.Formation(', b'FORMATIONS = {wide ='):
            self.assertIn(marker, experimental, marker)
        for marker in (b'function Methods:ExperimentalMergeAction',
                       b'function Methods:ExperimentalSplit',
                       b'function Methods:ExperimentalMergeTick',
                       b'function Methods:ExperimentalMergeSnapshot',
                       b"experimental_merge'", b"experimental_split'",
                       b'experimental_merge_ready', b'out.experimentalMerges='):
            self.assertIn(marker, runtime, marker)
        for marker in (b"Button(page,'experimental_merge'", b"Button(page,'experimental_split'",
                       b"Button(page,'experimental_formation'", b'trajectory_merge_row',
                       b'trajectory_merge_none'):
            self.assertIn(marker, ui, marker)

    def test_the_formation_reaches_the_order(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        wave = runtime[runtime.index('function Methods:ExperimentalWaveTick'):]
        self.assertIn('local formation=plan.formation', wave)
        self.assertIn('IssueFormPatrol(objects,step.position,formation,0)', wave)
        self.assertIn('IssueFormMove(objects,step.position,formation,0)', wave)
        self.assertNotIn("IssueFormMove(objects,step.position,'AttackFormation',0)", wave)
        # The default is still the wide front the owner asked for.
        model = (MOD / 'lua/experimental.lua').read_text(encoding='utf-8')
        self.assertIn("FORMATION_DEFAULT = 'AttackFormation'", model)

    def test_the_new_texts_of_v154_are_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            localization = archive.read('PlatoonSquadGenerator/lua/localization.lua')
        for key in (b'experimental_merge', b'experimental_split', b'experimental_formation',
                    b'experimental_formation_wide', b'experimental_formation_column',
                    b'experimental_merge_state_merging', b'experimental_merge_state_led',
                    b'trajectory_merge_row', b'trajectory_merge_none',
                    b'tip_experimental_merge', b'tip_experimental_split',
                    b'tip_experimental_formation'):
            for language in (b'L.ru.', b'L.en.'):
                self.assertEqual(localization.count(language + key + b'='), 1,
                                 f'{key} missing in {language.decode()}')

    def test_the_merge_issues_no_order_of_its_own(self):
        model = (MOD / 'lua/experimental.lua').read_text(encoding='utf-8')
        for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally'):
            self.assertNotIn(forbidden, model, forbidden)



class V159PickerTests(unittest.TestCase):
    def test_the_picker_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            experimental = archive.read('PlatoonSquadGenerator/lua/experimental.lua')
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
        for marker in (b'function Module.Kind(', b'function Module.KindWord(',
                       b'function Module.Class(', b'function Module.Suggest(',
                       b'function Module.Suggested(',
                       b"Module.KINDS = {'amph', 'air', 'naval', 'land', 'mixed'}",
                       b'Module.KIND_ORDER = {amph = 1, air = 2, naval = 3, land = 4, mixed = 5}'):
            self.assertIn(marker, experimental, marker)
        for marker in (b'function Methods:ExperimentalSuggest', b'out.experimentalSuggest=',
                       b"return entry,'manual'", b"return entry,'auto'", b"' pick='"):
            self.assertIn(marker, runtime, marker)
        for marker in (b"Button(page,'trajectory_sub_pick',256,128,80",
                       b"'experimental_pick_'..index", b"'experimental_squad_'..index",
                       b'S.trajectoryPickList', b'S.experimentalFocus'):
            self.assertIn(marker, ui, marker)

    def test_the_kinds_win_in_the_order_the_owner_named(self):
        experimental = (MOD / 'lua/experimental.lua').read_text(encoding='utf-8')
        kind = experimental[experimental.index('function Module.Kind('):]
        kind = kind[:kind.index('function Module.KindWord(')]
        order = [kind.index('hash.AIR'), kind.index('hash.NAVAL'),
                 kind.index('hash.AMPHIBIOUS')]
        self.assertEqual(order, sorted(order), 'air, then naval, then amphibious, land by default')

    def test_the_walk_and_the_above_plan_are_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        for marker in (b'function Methods:SquadWalksMerge', b'function Methods:MergeWalkRoute',
                       b'g.mergeWalk={sig=sig,ok=walks,reason=reason}', b'TRAJECTORY.Select',
                       b"experimentalLog('experimental_above_plan'", b"' extra='"):
            self.assertIn(marker, runtime, marker)

    def test_the_pick_issues_no_order_of_its_own(self):
        ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        start = ui.index("Button(page,'trajectory_sub_pick'")
        block = ui[start:ui.index('S.Render=function()')]
        for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally'):
            self.assertNotIn(forbidden, block, forbidden)
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        pick = runtime[runtime.index('function Methods:ExperimentalSuggest'):]
        pick = pick[:pick.index('function Methods:ExperimentalMergeLead')]
        for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally'):
            self.assertNotIn(forbidden, pick, forbidden)

    def test_the_new_texts_of_v155_are_still_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            localization = archive.read('PlatoonSquadGenerator/lua/localization.lua')
        for key in (b'trajectory_sub_pick', b'trajectory_pick_list', b'trajectory_pick_hint',
                    b'trajectory_pick_empty', b'trajectory_pick_fits',
                    b'trajectory_pick_nofits', b'trajectory_pick_row',
                    b'trajectory_pick_no_group', b'experimental_squad_hint',
                    b'experimental_kind_amph', b'experimental_kind_air',
                    b'experimental_kind_naval', b'experimental_kind_land',
                    b'experimental_kind_mixed', b'tip_trajectory_sub_pick',
                    b'tip_trajectory_pick_list', b'tip_experimental_pick',
                    b'tip_experimental_squad'):
            for language in (b'L.ru.', b'L.en.'):
                self.assertEqual(localization.count(language + key + b'='), 1,
                                 f'{key} missing in {language.decode()}')

    def test_no_preset_word_and_no_version_in_a_hover(self):
        with ZipFile(package.ARCHIVE) as archive:
            for name in ('experimental.lua', 'runtime.lua', 'ui.lua', 'localization.lua'):
                body = archive.read('PlatoonSquadGenerator/lua/' + name)
                self.assertNotIn(b'preset', body.lower(), name)
            localization = archive.read('PlatoonSquadGenerator/lua/localization.lua').decode()
        for line in localization.splitlines():
            if line.startswith(('L.ru.tip_', 'L.en.tip_')):
                self.assertNotRegex(line, r'\bv\d{2,4}\b', line)

class V159MarkArchiveTests(unittest.TestCase):
    def test_the_mark_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            experimental = archive.read('PlatoonSquadGenerator/lua/experimental.lua')
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
        for marker in (b'function Module.MarkValue', b'function Module.Order(',
                       b'local ordered = Module.Order(candidates, center)'):
            self.assertIn(marker, experimental, marker)
        for marker in (b"elseif action=='experimental_mark' then", b'event=experimental_mark',
                       b'mark=zone.mark', b'function Methods:SquadRank',
                       b'g.mergeRank=bundle', b"experimentalLog('experimental_squad_pick'",
                       b"' why='..tostring(whyWord)"):
            self.assertIn(marker, runtime, marker)
        for marker in (b"SendExperimental('experimental_mark',{squad=group})",
                       b'trajectory_pick_marked', b'experimentalZone.mark'):
            self.assertIn(marker, ui, marker)

    def test_the_metric_answers_the_formula(self):
        with ZipFile(package.ARCHIVE) as archive:
            heavy = archive.read('PlatoonSquadGenerator/lua/heavy.lua')
        for marker in (b'function Module.AaTier', b'function Module.Squad',
                       b'AMPHIBIOUS_HALF_FROM_TECH = 2', b'AMPHIBIOUS_HALF_UNTIL_TECH = 2'):
            self.assertIn(marker, heavy, marker)

    def test_the_mark_issues_no_order(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        action = runtime[runtime.index("elseif action=='experimental_mark' then"):]
        action = action[:action.index("elseif action=='experimental_merge' then")]
        for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally'):
            self.assertNotIn(forbidden, action, forbidden)

    def test_the_marked_line_is_in_both_languages(self):
        with ZipFile(package.ARCHIVE) as archive:
            localization = archive.read('PlatoonSquadGenerator/lua/localization.lua')
        for language in (b'L.ru.', b'L.en.'):
            self.assertEqual(localization.count(language + b'trajectory_pick_marked='), 1,
                             language.decode())


class V159SacuArchiveTests(unittest.TestCase):
    def test_the_sacu_module_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            sacu = archive.read('PlatoonSquadGenerator/lua/sacu.lua')
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
        for marker in (b'function Module.IsSac', b'function Module.Alone',
                       b'function Module.Choose', b'JOIN_RADIUS = 40'):
            self.assertIn(marker, sacu, marker)
        for marker in (b"local SACU=rawget(_G,'PSGSacu159')", b'function Methods:TickSacu',
                       b'sacu_walking', b'sacu_joined', b'out.sacu=self:SacuSnapshot()',
                       b"experimental_merge_wait", b"reason='better_tier'"):
            self.assertIn(marker, runtime, marker)
        for marker in (b'trajectory_sacu_row', b'trajectory_pick_wait'):
            self.assertIn(marker, ui, marker)

    def test_the_sacu_never_orders_the_target(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        pass_ = runtime[runtime.index('function Methods:TickSacu'):]
        pass_ = pass_[:pass_.index('function Methods:SacuSnapshot')]
        for forbidden in ('IssueForm', 'SetTarget', 'SetRally', 'IssueClear'):
            self.assertNotIn(forbidden, pass_, forbidden)

    def test_the_wait_is_in_the_model(self):
        with ZipFile(package.ARCHIVE) as archive:
            experimental = archive.read('PlatoonSquadGenerator/lua/experimental.lua')
            heavy = archive.read('PlatoonSquadGenerator/lua/heavy.lua')
        for marker in (b'function Module.Wait(', b'Module.WAIT_WINDOW = 2', b'Module.WAIT_BY_TOTAL'):
            self.assertIn(marker, experimental, marker)
        self.assertIn(b'tier = 0', heavy)


class V159NotesTests(unittest.TestCase):
    def setUp(self):
        self.todo = (ROOT / 'TODO.md').read_text(encoding='utf-8')
        self.design = (ROOT / 'docs/design/TRAJECTORY.md').read_text(encoding='utf-8')

    def test_the_model_the_weight_and_the_pick_are_recorded_as_done(self):
        for marker in ('trajectory.lua', 'heavy.lua', 'experimental.lua', 'v152'):
            self.assertIn(marker, self.todo, marker)

    def test_the_merge_and_the_formation_are_recorded(self):
        for marker in ('v154', 'слияние', 'два ближайших', 'формация'):
            self.assertIn(marker, self.todo, marker)

    def test_the_field_notes_exist(self):
        notes = (ROOT / 'experiments/rally-154/NOTES.md').read_text(encoding='utf-8')
        for marker in ('MERGED_MAX', 'stack', 'unreachable', 'не запускалось'):
            self.assertIn(marker, notes, marker)

    def test_the_lua50_fix_is_recorded_as_done(self):
        for marker in ('v159', 'Lua 5.0', 'math.mod', 'дальше'):
            self.assertIn(marker, self.todo, marker)

    def test_the_v159_notes_exist(self):
        notes = (ROOT / 'experiments/rally-159/NOTES.md').read_text(encoding='utf-8')
        for marker in ('Lua 5.0', 'math.mod', 'не запускалось'):
            self.assertIn(marker, notes, marker)

    def test_the_next_steps_are_written_down(self):
        for marker in ('вкладк', 'маршрут', 'экспериментал'):
            self.assertIn(marker, self.todo, marker)

    def test_the_specification_still_holds_the_owners_rules(self):
        for marker in ('ближайш', 'широкий фронт', 'inCount:1'):
            self.assertIn(marker, self.design, marker)


if __name__ == '__main__':
    unittest.main()
