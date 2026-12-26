"""The v140 archive: the reviewed v82 baseline plus the overlay, and the plan.

v140 is the v138 build carried under a new number, so the archive checks are the
v138 ones with the new UID. The second class guards the Trajectory task the owner
added: the specification must exist and stay linked from TODO.md, because the
feature itself is not implemented in this build.
"""
import os
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally140_experiment as package


class V140ArchiveTests(unittest.TestCase):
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

    def test_only_the_documented_files_came_from_the_overlay(self):
        sources = package.compose(package.SOURCE_ROOT / package.MOD_FOLDER, package.OVERLAY,
                                  package.FILES, package.OVERLAY_FILES, package.ADDITIVE)
        overlay = sorted(name for name, _, origin in sources if origin == 'overlay')
        self.assertEqual(overlay, sorted(package.OVERLAY_FILES))
        self.assertEqual(sorted(package.ADDITIVE),
                         ['hook/lua/SimSync.lua', 'lua/chain_diagnostics.lua', 'lua/composition.lua',
                          'lua/perf.lua', 'lua/succession.lua'])

    def test_the_control_switch_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            service = archive.read('PlatoonSquadGenerator/lua/service.lua')
            localization = archive.read('PlatoonSquadGenerator/lua/localization.lua')
            for marker in (b'function Methods:ControlEnabled', b'function Methods:ControlTakeover',
                           b'function Methods:RememberReleased', b'function Methods:ReadoptReleased',
                           b'function Methods:ControlAction', b'RELEASED_MAX=64',
                           b'READOPT_CHECK_TICKS=30', b"rawget(_G,'PSGComposition140')"):
                self.assertIn(marker, runtime)
            for marker in (b"Send('control_set'", b'controlPending', b'controlRequestId',
                           b"entry.kind=='control'"):
                self.assertIn(marker, ui)
            self.assertIn(b"action=='control_toggle'", service)
            self.assertIn(b"L.ru.control_toggle=", localization)
            self.assertIn(b"L.en.control_toggle=", localization)

    def test_the_version_is_built_from_v136_only(self):
        """The owner restricted v140 to the v136 base: no v137 auto-attack code."""
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
        for marker in (b'AutoAttackCandidate', b'RememberOrderHint', b'engine_auto_attack_kept',
                       b'ORDER_HINT_KEEP_TICKS'):
            self.assertNotIn(marker, runtime)
        self.assertNotIn(b'commandType=commandType', ui)

    def test_the_card_follows_the_faf_vault_rules(self):
        """FAF lua/MODS.LUA, the wiki Vault Rules and faf-java-api ModService."""
        with ZipFile(package.ARCHIVE) as archive:
            metadata = archive.read('PlatoonSquadGenerator/mod_info.lua')
        self.assertIn(b'uid = "platoon_squad_generator_140"', metadata)
        self.assertIn(b'version = 140', metadata)
        self.assertEqual(metadata.count(b'uid ='), 1)
        self.assertEqual(metadata.count(b'version ='), 1)
        self.assertNotIn(b'experimental', metadata.lower())
        for text in (b'License: MIT', b'Attribution: original mod author MacJoystick', b'AI disclosure'):
            self.assertIn(text, metadata)
        self.assertIn(b'Sim mod: every player needs it', metadata)
        self.assertIn(b'v140', metadata)

    def test_the_card_names_a_product_not_a_version(self):
        """AGENTS.md section 4: the vault hides a mod whose name carries a version."""
        with ZipFile(package.ARCHIVE) as archive:
            metadata = archive.read('PlatoonSquadGenerator/mod_info.lua')
        self.assertIn(b'name = "Platoon Squad Generator"', metadata)
        name = re.search(r'name = "([^"]*)"', metadata.decode('utf-8')).group(1)
        self.assertEqual(name, 'Platoon Squad Generator')
        self.assertTrue(3 <= len(name) <= 100)
        self.assertTrue(all(32 <= ord(c) <= 126 for c in name))
        for word in ('v1', 'v13', 'experimental', 'test', '2026'):
            self.assertNotIn(word.lower(), name.lower())

    def test_the_card_fields_follow_the_faf_rules(self):
        with ZipFile(package.ARCHIVE) as archive:
            card = archive.read('PlatoonSquadGenerator/mod_info.lua').decode('utf-8')
        uid = re.search(r'uid = "([^"]*)"', card).group(1)
        version = int(re.search(r'version = (\d+)', card).group(1))
        self.assertEqual(uid, f'platoon_squad_generator_{version}')
        self.assertTrue(1 <= version <= 9999)
        self.assertRegex(uid, r'^platoon_squad_generator_\d+$')
        self.assertIn('author = "MacJoystick"', card)
        self.assertLess(len('MacJoystick'), 20)
        url = 'https://github.com/IntenceResearching/PlatoonSquadGenerator'
        self.assertEqual(card.count(f'url = "{url}"'), 1)
        self.assertEqual(card.count(f'github = "{url}"'), 1)
        for line in ('selectable = true', 'enabled = true', 'exclusive = false',
                     'ui_only = false', 'requires = {}', 'conflicts = {}'):
            self.assertEqual(card.count(line), 1, line)
        self.assertNotIn('icon =', card)
        # The first three lines are all the mod list shows: what it does, how to
        # use it, and the AI disclosure -- in that order.
        block = re.search(r'description = (.*?)\nselectable', card, re.S).group(1)
        text = ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', block)).replace('\\n', '\n')
        lines = [line for line in text.split('\n') if line.strip()]
        self.assertGreaterEqual(len(lines), 5)
        self.assertIn('Factories gather', lines[0])
        self.assertIn('Control switch', lines[1])
        self.assertTrue(lines[2].startswith('AI disclosure:'))
        self.assertIn('Sim mod: every player needs it.', ''.join(lines))
        self.assertIn('License: MIT', ''.join(lines))
        self.assertIn('Attribution: original mod author MacJoystick', ''.join(lines))
        self.assertIn('power526', ''.join(lines))
        self.assertNotIn('v104', ''.join(lines))

    def test_the_packer_never_overwrites_an_archive(self):
        with self.assertRaises(FileExistsError):
            package.build()


class TrajectoryPlanTests(unittest.TestCase):
    """The owner's Trajectory task: specified, linked, not implemented yet."""

    design = ROOT / 'docs/design/TRAJECTORY.md'
    todo = ROOT / 'TODO.md'

    def test_the_specification_exists_and_is_linked_from_todo(self):
        self.assertTrue(self.design.exists(), 'docs/design/TRAJECTORY.md is missing')
        text = self.todo.read_text(encoding='utf-8')
        self.assertIn('docs/design/TRAJECTORY.md', text)
        self.assertIn('Траектория', text)

    def test_the_specification_keeps_the_owners_rules(self):
        spec = self.design.read_text(encoding='utf-8')
        for marker in ('Precise Group', 'Чередование', 'Соединение',
                       'Траектория', 'точки', 'патрул'):
            self.assertIn(marker, spec, marker)
        # The strict rule: a unit may only follow a trajectory it can physically
        # travel -- land, water or air -- and the check is per point.
        for marker in ('MotionType', 'CategoriesHash', 'строг', 'каждой точк'):
            self.assertIn(marker, spec, marker)

    def test_v140_ships_no_trajectory_code_yet(self):
        with ZipFile(package.ARCHIVE) as archive:
            for name in archive.namelist():
                if not name.endswith('.lua'):
                    continue
                body = archive.read(name)
                for marker in (b'Trajectory', b'trajectory', b'PSGTrajectory'):
                    self.assertNotIn(marker, body, f'{name} already ships {marker!r}')

    def test_the_specification_starts_the_squad_at_the_nearest_point(self):
        # The owner's rule from 2026-12-26: points 1 (home), 2 (between), 3
        # (enemy base); a squad near point 2 walks 2 -> 3 -> 1 -> 2, not 1 -> 2.
        spec = self.design.read_text(encoding='utf-8')
        for marker in ('ближайш', '2 → 3 → 1', 'trajectory_start'):
            self.assertIn(marker, spec, marker)
        self.assertIn('ближайш', self.todo.read_text(encoding='utf-8'))

    def test_the_native_map_input_research_is_written_and_linked(self):
        # "Out-source reconnaissance on the UI": the report and the brief for an
        # external researcher must both exist and be reachable from the spec.
        recon = ROOT / 'docs/research/TRAJECTORY-NATIVE-UI-RECON.md'
        brief = ROOT / 'docs/research/OUTSOURCE-TRAJECTORY-UI-TASK.md'
        self.assertTrue(recon.exists(), recon)
        self.assertTrue(brief.exists(), brief)
        spec = self.design.read_text(encoding='utf-8')
        self.assertIn('TRAJECTORY-NATIVE-UI-RECON.md', spec)
        self.assertIn('RULEUCC_Patrol', spec)
        body = recon.read_text(encoding='utf-8')
        for marker in ('StartCommandMode', 'AddEndBehavior', 'GetMouseWorldPos',
                       'DeleteCommand', 'HandleEvent', 'AddShape', 'WorldMesh'):
            self.assertIn(marker, body, marker)
        self.assertIn('7302cf33f4e2659064b1a840134080e363117176', body)
        todo = self.todo.read_text(encoding='utf-8')
        for name in ('docs/research/TRAJECTORY-NATIVE-UI-RECON.md',
                     'docs/research/OUTSOURCE-TRAJECTORY-UI-TASK.md'):
            self.assertIn(name, todo)

    def test_the_specification_covers_sacu_and_experimentals(self):
        spec = self.design.read_text(encoding='utf-8')
        # SACU alone merges into the nearest squad; two or more keep their own.
        for marker in ('САКУ', 'SUBCOMMANDER', 'sacu_joined', 'самостоятельный сквад'):
            self.assertIn(marker, spec, marker)
        # Experimentals: the owner registered them in the mod, they take two
        # squads into one, the formation is a wide front but player-changeable.
        for marker in ('EXPERIMENTAL', 'экспериментал', 'широкий фронт',
                       'experimental_merge', 'experimental_split',
                       'AttackFormation', 'два ближайших'):
            self.assertIn(marker, spec, marker)
        # The experimental rides above the plan, and the "for the experimental"
        # squad pick is recorded as a proposal whose formula still needs the
        # owner's confirmation -- not as a decided behaviour.
        for marker in ('сверх плана', 'экспериментал + полный отряд', 'под экспу',
                       'totalHEAVYcount', 'explicitSquad', 'предложение владельца',
                       'ANTIAIR', 'тяжёл', 'inCount:1'):
            self.assertIn(marker, spec, marker)

    def test_the_heavy_weight_metric_research_is_written_and_linked(self):
        # The owner asked whether "heavy" can be computed instead of a hand
        # table; the report answers with the blueprint numbers that back it.
        research = ROOT / 'docs/research/HEAVY-WEIGHT-METRIC.md'
        self.assertTrue(research.exists(), research)
        body = research.read_text(encoding='utf-8')
        for marker in ('BuildCostMass', 'Defense.Health', 'RateOfFire',
                       'WeaponCategory', 'Artillery', 'heavy_rank_missing',
                       'HEAVY_OVERRIDE', 'xel0305', 'ual0303'):
            self.assertIn(marker, body, marker)
        spec = self.design.read_text(encoding='utf-8')
        self.assertIn('HEAVY-WEIGHT-METRIC.md', spec)
        self.assertIn('HEAVY-WEIGHT-METRIC.md', self.todo.read_text(encoding='utf-8'))

    def test_the_scd_area_scan_research_is_written_and_linked(self):
        # "Eat experimentals into PSG with SCD's native area scan": the report
        # must name the exact scan SCD uses and keep the pinned commits.
        research = ROOT / 'docs/research/SCD-AREA-SCAN-EXPERIMENTALS.md'
        self.assertTrue(research.exists(), research)
        body = research.read_text(encoding='utf-8')
        # The scan is copied as a technique: no cross-mod bridge, so the report
        # must cite SCD's functions and must not promise a bridge we will build.
        for marker in ('GetListOfUnits', 'IsInsideBounds', 'IsIdleState',
                       'PSGFactoryBridge', 'EXPERIMENTAL', 'EntityId'):
            self.assertIn(marker, body, marker)
        self.assertIn('копируем приём', body)
        self.assertNotIn('SCDAreaScan', body)
        for sha in ('331070e9dcd18e086a8bf74c3f1fcc97ba9a3ec6',
                    '7302cf33f4e2659064b1a840134080e363117176'):
            self.assertIn(sha, body, sha)
        self.assertIn('SCD-AREA-SCAN-EXPERIMENTALS.md',
                      self.design.read_text(encoding='utf-8'))
        self.assertIn('SCD-AREA-SCAN-EXPERIMENTALS.md',
                      self.todo.read_text(encoding='utf-8'))

    def test_the_notes_say_what_v140_is(self):
        notes = (ROOT / 'experiments/rally-140/NOTES.md').read_text(encoding='utf-8')
        self.assertIn('138', notes)
        self.assertIn('Траектория', notes)


if __name__ == '__main__':
    unittest.main()
