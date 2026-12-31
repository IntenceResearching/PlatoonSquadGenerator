"""The v176 candidate contains the reviewed overlay and its latest guards.

The archive is built in a temporary directory: these tests never touch
``releases/PlatoonSquadGenerator-176.zip``.  The published archive is the
owner's playtest build; native FAF verification is still pending (TODO.md, v176).
"""

import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally176_experiment as package


class V176ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.archive = Path(self.temporary.name) / 'PlatoonSquadGenerator-176-candidate.zip'
        package.build(self.archive)

    def read(self, name):
        with ZipFile(self.archive) as archive:
            return archive.read(f'{package.MOD_FOLDER}/{name}').decode('utf-8')

    def test_exact_composition(self):
        content = package.payload()
        with ZipFile(self.archive) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(content))
            self.assertIsNone(archive.testzip())
            for name, data in content.items():
                self.assertEqual(archive.read(name), data, name)

    def test_the_candidate_is_what_the_packer_composes(self):
        self.assertEqual(package.verify(self.archive), self.archive)

    def test_the_module_list_did_not_grow(self):
        self.assertEqual(sorted(package.ADDITIVE),
                         ['hook/lua/SimSync.lua', 'lua/chain_diagnostics.lua',
                          'lua/composition.lua', 'lua/experimental.lua',
                          'lua/heavy.lua', 'lua/perf.lua', 'lua/sacu.lua',
                          'lua/succession.lua', 'lua/trajectory.lua'])

    def test_the_version_and_uid_are_v176(self):
        info = self.read('mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_176"', info)
        self.assertIn('version = 176', info)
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
        self.assertIn('## 7. Нюансы', text)
        self.assertIn('1. Распакуйте архив', text)
        self.assertIn('Squad Manager', text)
        for banned in ('v141', 'v158', 'v168', 'исправлен', 'Исправлен', 'fix',
                       'не запускалось', 'было исправлено'):
            self.assertNotIn(banned, text, banned)

    def test_the_latest_army_scan_and_projection_guards_are_shipped(self):
        runtime = self.read('lua/runtime.lua')
        service = self.read('lua/service.lua')
        trajectory = self.read('lua/trajectory.lua')
        ui = self.read('lua/ui.lua')
        for text in (
                'function Runtime.New(army)',
                'local entryOk,entry=D.Pcall(function()',
                'local qOk,q=D.Pcall(function() return u:GetCommandQueue() end)',
                "if entryOk and type(entry)=='table' then",
                'if table.getn(found)>EXPERIMENTAL_SCAN_MAX then',
                "busyLeader,busyReason=leader.id,'queue_unknown'"):
            self.assertIn(text, runtime)
        self.assertIn('local function NewRuntime(Runtime,army)', service)
        self.assertIn('local rt=Runtime.New(army)', service)
        self.assertIn('entry={rt=NewRuntime(Runtime,target)', service)
        self.assertIn('entry={rt=NewRuntime(Runtime,source)', service)
        self.assertIn("root.byArmy[key] = slot", trajectory)
        self.assertIn('local ok,made=S.Diagnostics.Pcall(unproject,view,screen)', ui)
        self.assertIn('if ok then point=made end', ui)
        self.assertIn('S.MapWorldPosition=function(view,x,y)', ui)
        self.assertIn('local p=S.MapWorldPosition(self,event.MouseX or event.x,event.MouseY or event.y)', ui)
        self.assertIn('if projectionFailed then', ui)
        self.assertIn('-- Consume the matching release too', ui)
        self.assertIn('if x0==nil then return false end', ui)
        self.assertIn('if not ZoneFinite(area[i]) then return nil end', ui)

    def test_the_v175_answers_to_game_28338422_are_shipped(self):
        runtime = self.read('lua/runtime.lua')
        trajectory = self.read('lua/trajectory.lua')
        ui = self.read('lua/ui.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        # E-43: the handlers read copies made in their own iteration.
        self.assertIn("row.button=FlatRow(page,'trajectory_row_'..rowIndex", ui)
        self.assertIn('local at=(S.trajectoryOffset or 0)+rowIndex', ui)
        self.assertIn('local slot,waypoint,key,texture=index,definition.waypoint,definition.key,definition.texture', ui)
        self.assertIn('ArmTrajectoryPoint(t,waypoint)', ui)
        self.assertNotIn('ArmTrajectoryPoint(t,definition.waypoint)', ui)
        # The switch needs a trajectory; the refusal has its own text.
        self.assertIn("return Msg('trajectory_invalid', {reason = 'empty'})", trajectory)
        self.assertIn("(action == 'trajectory_toggle' or action == 'trajectory_create')", trajectory)
        self.assertIn('L.ru.trajectory_invalid_empty=', text)
        self.assertIn("local key='trajectory_invalid_'..message.args.reason", text)
        # E-44: nil from GetUnitsInRect is an empty rectangle.
        self.assertIn("if list==nil then return nil,'none' end", runtime)
        self.assertNotIn("if list==nil then return nil,'unreadable' end", runtime)
        # 11.4: the wave is the experimental plus a full squad, never leaderless.
        self.assertIn('local function squadReadiness(g)', runtime)
        self.assertIn("reason='squads_forming'", runtime)
        self.assertIn("experimentalLog('experimental_wave_wait','reason=no_leader candidates='", runtime)
        self.assertIn("if wave.reason=='squads_forming' then", ui)
        self.assertIn('L.ru.trajectory_wave_squads_forming=', text)
        self.assertIn("rawget(_G,'PSGComposition176')", runtime)
        self.assertIn('Волна ждёт полный отряд', readme)
        self.assertIn('Включать нечего', readme)
        # 11/11.3 (owner, 2026-12-28): the sweep is the player's area, nothing else.
        experimental = self.read('lua/experimental.lua')
        self.assertIn("if entry.inArea==true then", runtime)
        self.assertIn("event=experimental_outside", runtime)
        self.assertIn("reason='no_area'", runtime)
        self.assertIn("if wave.reason=='no_area' then return T('trajectory_wave_no_area') end", ui)
        self.assertIn('L.ru.trajectory_wave_no_area=', text)
        self.assertIn("if hash.STRUCTURE == true then return false end", experimental)
        self.assertIn("if type(EXPERIMENTAL.Areas)~='function' or zone.placed~=true then return {} end", runtime)
        self.assertNotIn('ExperimentalAreaAnchors', runtime)
        self.assertIn('строго внутри вашей зоны', readme)

    def test_the_v176_answers_to_game_28340317_are_shipped(self):
        runtime = self.read('lua/runtime.lua')
        trajectory = self.read('lua/trajectory.lua')
        ui = self.read('lua/ui.lua')
        markers = self.read('lua/map_markers.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        # E-45: no `ipairs(f())` over a multi-value call anywhere in the archive.
        import check_fa_ipairs_arguments as scanner
        content = package.payload()
        for name, data in content.items():
            if name.endswith('.lua'):
                self.assertEqual(scanner.scan_text(data.decode('utf-8')), [], name)
        self.assertIn('local candidates=self:WaveSquads()', runtime)
        self.assertNotIn('ipairs(self:WaveSquads())', runtime)
        self.assertIn('for _,r in ipairs((self:Route(g))) do', runtime)
        self.assertIn('ipairs((TrajectoryList()))', ui)
        # 1: the click queue outlives the point mode and never refuses a click.
        self.assertIn('S.LeaveTrajectoryPointMode=function()', ui)
        self.assertIn('S.CancelPointModeNotice=function()', ui)
        self.assertIn("LOG('[PSG_PLAYTEST_UI] trajectory_point_queued waiting='", ui)
        self.assertNotIn("if S.trajectoryPending then S.notice:SetText(T('command_waiting')); return end\n"
                         "        if S.CancelTrajectoryPointQueue then S.CancelTrajectoryPointQueue() end", ui)
        self.assertEqual(ui.count('S.CancelTrajectoryPointQueue()'), 1, 'only OnDestroy drops the queue')
        self.assertIn('L.ru.trajectory_points_queued=', text)
        # 3/4: the joined trajectory and the held point.
        self.assertIn("linked='ffe066'", markers)
        self.assertIn("loop.rgb=rgb; loop.glow=style=='linked'", markers)
        self.assertIn('if ring.handle then', markers)
        self.assertIn('linked=linked,dragIndex=dragIndex,', ui)
        self.assertIn('L.ru.trajectory_list_linked=', text)
        # 5/7: the switch and the group without a route of its own.
        self.assertIn('function Methods:NoOwnRoute(g,empty)', runtime)
        self.assertIn("reason=no_own_route'", runtime)
        self.assertIn("' switch='..((type(snapshot)=='table' and snapshot.on==true) and 'on' or 'off')", runtime)
        self.assertIn('on = state.enabled == true, switchedOn = switched', trajectory)
        self.assertIn('L.ru.trajectory_assigned_on=', text)
        self.assertIn('Назначение группы', readme)
        self.assertIn('ничего из нажатого не пропадает', readme)
        self.assertIn('жёлтой со свечением', readme)


if __name__ == '__main__':
    unittest.main()
