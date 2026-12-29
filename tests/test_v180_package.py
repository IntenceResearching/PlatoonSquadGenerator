"""The v180 candidate contains the reviewed overlay and its latest guards.

The archive is built in a temporary directory: these tests never touch
``releases/PlatoonSquadGenerator-180.zip``.  The published archive is the
owner's playtest build; native FAF verification is still pending (TODO.md, v180).
"""

import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally180_experiment as package


class V180ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.archive = Path(self.temporary.name) / 'PlatoonSquadGenerator-180-candidate.zip'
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

    def test_the_version_and_uid_are_v180(self):
        info = self.read('mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_180"', info)
        self.assertIn('version = 180', info)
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
        self.assertIn("rawget(_G,'PSGComposition180')", runtime)
        self.assertIn('Волна ждёт все свои отряды', readme)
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

    def test_the_v177_wave_holds_its_squads_and_matches_by_kind(self):
        runtime = self.read('lua/runtime.lua')
        experimental = self.read('lua/experimental.lua')
        ui = self.read('lua/ui.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        # The model: squad type, who leads what, the mixture rule, the match.
        for name in ('function Module.SquadKind(kinds)', 'function Module.Compatible(leaderKind, squadKind)',
                     'function Module.MixAllowed(leaderKind, factories)',
                     'function Module.Holds(leaders, squadKind, factories)',
                     'function Module.Match(leaders, squads, factories, take)',
                     "Module.LEADS = {air = {'air'}, naval = {'naval'}, land = {'land'}, amph = {'land', 'naval'}, mixed = {}}"):
            self.assertIn(name, experimental, name)
        # The runtime: the hold, the release, the wave over held squads only.
        for name in ('function Methods:WaveHold(g,chosen,selected)',
                     'function Methods:WaveHoldCheck(g,route,tick)',
                     'function Methods:DispatchSquad(g,chosen,selected,route,tick,advance)',
                     'function Methods:AdvanceCompletes(g)',
                     'function Methods:WaveHoldDecision(kind)',
                     'function Methods:WaveFactories()',
                     'local EXPERIMENTAL_HOLD_GRACE=150',
                     'if not partialAllowed and self:WaveHold(g,chosen,selected) then return end',
                     'if self:WaveHoldCheck(g,route,GetGameTick()) then return end',
                     "assemblyLog(g,'experimental_hold','squad='",
                     "assemblyLog(g,'experimental_hold_released','squad='",
                     "assemblyLog(g,'experimental_hold_skipped','reason='",
                     "if e.phase=='held' and e.staged and g.required[e.blueprint] and not e.wave then",
                     "if needed[e.blueprint] and (e.staged or e.stage) and not e.wave then",
                     "local ofSquad=(squad.batch or 0)==0 and entry.wave==nil or entry.wave==squad.batch",
                     "if table.getn(plan.squads or {})<take and not self.experimentalWaveWant then",
                     "parts[table.getn(parts)+1]='s'..tostring(squad.id)..'.'..tostring(squad.batch or 0)",
                     'counter.held=progress and progress.held or 0',
                     'waveSquads=size(g.waveSquads or {}),'):
            self.assertIn(name, runtime, name)
        # The panel and its words.
        self.assertIn("tostring(wave.held or 0),tostring(wave.take or 0)", ui)
        self.assertIn("'group_row_wave_forwarded' or 'group_row_wave',{g.waveSquads,g.waveForwarded or 0}", ui)
        for key in ('trajectory_wave_squads_forming', 'trajectory_wave_forming_none',
                    'trajectory_wave_mixed_note', 'group_row_wave'):
            self.assertIn(f'L.ru.{key}=', text, key)
            self.assertIn(f'L.en.{key}=', text, key)
        self.assertIn('Волна уйдёт, когда соберутся все', text)
        self.assertIn('Кто с кем идёт', readme)
        self.assertIn('Лидер пропал', readme)

    def test_the_v178_pair_goes_ahead_and_the_factory_keeps_building(self):
        runtime = self.read('lua/runtime.lua')
        experimental = self.read('lua/experimental.lua')
        ui = self.read('lua/ui.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        # The model: one rally within 4 (the mod's ring at the spawn zoom), whole
        # pairs of one site, the point between the experimental and the rally.
        for name in ('Module.RALLY_SITE_RADIUS = 4', 'Module.FORWARD_PAIR = 2',
                     'Module.FORWARD_STANDOFF = 24', 'Module.FORWARD_SPREAD = 14',
                     'Module.FORWARD_MIN_DISTANCE = 60', 'Module.FORWARD_TOLERANCE = 40',
                     'function Module.SameSite(a, b, radius)', 'function Module.Sites(squads, radius)',
                     'function Module.ForwardPairs(squads, held, take, radius)',
                     'function Module.ForwardPoint(leader, anchor, order)',
                     'function Module.IsForwardOrder(command, point)'):
            self.assertIn(name, experimental, name)
        # The runtime: the forward, the take on the way, the free cell, the deficit.
        for name in ('function Methods:WaveForward(progress,zone,tick)',
                     'local function isOurForwardMove(q, forward)',
                     "self:WaveForward(progress,zone,tick)",
                     "experimentalLog('experimental_forward','squads='",
                     "experimentalLog('experimental_forward_skipped','reason='",
                     "experimentalLog('experimental_forward_failed','phase=clear",
                     "assemblyLog(g,'experimental_forward','squad='",
                     "assemblyLog(item.group,'experimental_wave_left_behind','unit='",
                     "onTheWay=okQueue and isOurForwardMove(q,entry.forward) or false",
                     "if e.phase=='held' and not e.staged and not e.stage and e.heldTick and not e.forward then",
                     "or (e.forward~=nil and isOurForwardMove(q, e.forward))",
                     "if not e.wave then counts[e.blueprint]=(counts[e.blueprint] or 0)+1 end",
                     "..' forwarded='..tostring(progress and progress.forwarded or 0)",
                     'counter.forwarded=progress and progress.forwarded or 0',
                     'local function waveForwardedCount(g)',
                     'waveForwarded=waveForwardedCount(g),',
                     '-- v178: a forwarded unit taken back goes to a cell at the rally again.\n    e.forward=nil',
                     'e.wave=nil; e.waveTick=nil; e.forward=nil'):
            self.assertIn(name, runtime, name)
        self.assertNotIn('for _,e in ipairs(g.units) do counts[e.blueprint]=(counts[e.blueprint] or 0)+1 end', runtime)
        # The panel and its words.
        self.assertIn("if (wave.forwarded or 0)>0 then text=text..' '..T('trajectory_wave_forwarded_note'", ui)
        for key in ('trajectory_wave_forwarded_note', 'group_row_wave_forwarded'):
            self.assertIn(f'L.ru.{key}=', text, key)
            self.assertIn(f'L.en.{key}=', text, key)
        self.assertIn('Уже отправлены к эксперименталу', text)
        self.assertIn('Пара идёт к эксперименталу', readme)
        self.assertIn('считаются одним', readme)

    def test_the_v179_gesture_is_the_owners_rule(self):
        runtime = self.read('lua/runtime.lua')
        ui = self.read('lua/ui.lua')
        readme = self.read('README.md')
        # The owner's numbers (2026-12-29): three Move clicks within 15 ticks;
        # declared before the keep pass that reads them (a later `local` is nil
        # inside TickGroup -- the first harness run of v179 found exactly that).
        for name in ('local PLAYER_ORDER_CLICKS=3', 'local PLAYER_ORDER_WINDOW=15',
                     'local PLAYER_ORDER_GRACE=20', 'local PLAYER_ORDER_KINDS={Move=true,FormMove=true}',
                     'local ORDER_HINT_IDS_MAX=256',
                     'function Methods:PlayerClicks(army,wanted,data)',
                     'function Methods:OrderHint(army,ids,data)',
                     "self:OrderHint(army,data.ids,data)",
                     'local okClicks,errClicks=TUNING.ChainDiagnostics.Pcall(function() self:PlayerClicks(army,wanted,data) end)',
                     "e.playerOrder=now; e.clicks=nil",
                     "assemblyLog(g,'player_order','units='",
                     "assemblyLog(g,'player_click','units='",
                     'if keep and e.playerOrder then',
                     "self:Trace(g,'player_order_released',u)",
                     "assemblyLog(g,'player_order_release','units='",
                     "assemblyLog(g,'control_wait','units='",
                     'now-e.clickSeen<=PLAYER_ORDER_GRACE',
                     "..' clicks='..tostring(e.clicks and size(e.clicks) or 0)",
                     'e.clicks=nil; e.clickSeen=nil',
                     "player_order=true,player_order_release=true,"):
            self.assertIn(name, runtime, name)
        self.assertLess(runtime.index('local PLAYER_ORDER_GRACE=20'), runtime.index('function Methods:TickGroup(g)'))
        # The UI names the click: the command's units, kind, clear flag and tick.
        for name in ('local function OrderHintTick()',
                     "if type(command)=='table' and type(command.Units)=='table' and table.getn(command.Units)>0 then",
                     'if table.getn(ids)>=256 then break end',
                     "if type(command.CommandType)=='string' then args.kind=command.CommandType end",
                     'args.clear=command.Clear==true',
                     'args.tick=OrderHintTick()',
                     "order_hint_submit status=attempt ids='..count..' kind='..tostring(args.kind)"):
            self.assertIn(name, ui, name)
        self.assertIn('Три быстрых клика Move', readme)
        self.assertIn('Один клик — не приказ', readme)

    def test_the_v180_arrays_follow_the_engines_table_length(self):
        runtime = self.read('lua/runtime.lua')
        trajectory = self.read('lua/trajectory.lua')
        # E-47: no array in the archive mixes table.insert/remove/setn with
        # growth by index (`t[table.getn(t)+1]=v`) -- after a library call the
        # engine's `table.getn` keeps the recorded length and the slot is lost.
        import check_fa_table_length as scanner
        content = package.payload()
        for name, data in content.items():
            if name.endswith('.lua'):
                self.assertEqual(scanner.scan_text(data.decode('utf-8')), [], name)
        # The four v179 arrays are shrunk by rebuilding.
        for name in ('local function Without(list, skip)',
                     't.groups = Without(t.groups, found)',
                     'state.order = order'):
            self.assertIn(name, trajectory, name)
        for name in ("local previous=type(e.clicks)=='table' and e.clicks or {}",
                     'local from=size(previous)-(PLAYER_ORDER_CLICKS-1)+1',
                     'if other~=batch then remaining[table.getn(remaining)+1]=other end',
                     'g.waveSquads=remaining',
                     # The budget of the assembly log no longer hides the trajectory phases.
                     'trajectory_phase=true'):
            self.assertIn(name, runtime, name)
        for gone in ('table.remove(state.order', 'table.remove(t.groups'):
            self.assertNotIn(gone, trajectory, gone)
        for gone in ('table.remove(clicks', 'table.remove(g.waveSquads'):
            self.assertNotIn(gone, runtime, gone)


if __name__ == '__main__':
    unittest.main()
