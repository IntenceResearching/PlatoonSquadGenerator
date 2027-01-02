"""The v194 candidate contains the reviewed overlay and its latest guards.

The archive is built in a temporary directory: these tests never touch
``releases/PlatoonSquadGenerator-194.zip``.  The published archive is the
owner's playtest build; native FAF verification is still pending.
Every v193 shipment check is kept.  v194 reads water the way the engine has it:
the trajectory model is handed the terrain *relative to the water surface*
(``GetTerrainHeight - GetSurfaceHeight`` under water) from every sim source --
the routing pass, the merge screen, the v149 template rule and the panel's
water count -- instead of the bare terrain, which on an FA map is never
negative, so no trajectory point had ever been wet and a naval squad on its
own sea route waited for good (game_28361825, ``point_dry:1 kind=water``).  A
ship also needs the FAF naval depth (1.5) somewhere in the point's square,
``RULEUMT_SurfacingSub`` is water, the v149 water-only rule keeps ships and
aircraft in the order, and the unfit log names the heights behind the verdict.
The manifest is the v186 one (``hook/lua/UserSync.lua`` in the overlay since
v189).
"""

import re
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally194_experiment as package


class V194ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.archive = Path(self.temporary.name) / 'PlatoonSquadGenerator-194-candidate.zip'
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

    def test_the_version_and_uid_are_v194(self):
        info = self.read('mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_194"', info)
        self.assertIn('version = 194', info)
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
        # v193: the three entry constructors went through NewEntry (the army identity is the same).
        self.assertIn('local entry={rt=NewRuntime(Runtime,army)', service)
        self.assertIn('entry=NewEntry(Runtime,target,cheat)', service)
        self.assertIn('entry=NewEntry(Runtime,source,cheat)', service)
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
        self.assertIn("rawget(_G,'PSGComposition194')", runtime)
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
                     'function Methods:WaveHoldDecision(kind,tier)',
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

    def test_the_v181_answers_to_game_28342505_are_the_owners_rules(self):
        runtime = self.read('lua/runtime.lua')
        succession = self.read('lua/succession.lua')
        ui = self.read('lua/ui.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        # 1. A cancelled build is a deficit, not a verdict for the match.
        for name in ('function Methods:BuildCancelled(g,f,u,how)',
                     'local STICKY = { unattributed_build=true }',
                     "p.blocked=='build_lost' or p.blocked=='build_cancelled'",
                     "assemblyLog(g,'build_cancelled','factory='"):
            self.assertIn(name, runtime, name)
        self.assertNotIn('build_cancelled=true', runtime)
        # 2. A helper whose Assist fell off is sent back; the fourth loss in 600 ticks is the order.
        for name in ('local REASSIST_LIMIT=3', 'local REASSIST_WINDOW=600',
                     'rec.joining={wait=true,at=tick,tries=0,reassist=true}',
                     "H.log(g,'helper_reassist','factory='",
                     "H.log(g,'helper_reassist_given_up','factory='"):
            self.assertIn(name, succession, name)
        self.assertLess(succession.index('local REASSIST_WINDOW=600'), succession.index('function Methods:HelperLeft(g,rec)'))
        # 3. Several selected factories are one group (configure and power).
        for name in ('function Methods:ConfigureSelection(army,units)',
                     "return Msg('mixed_factories',{table.concat(names,', ')})",
                     "return Msg('several_groups')",
                     "assemblyLog(g,'selection_configured','main='",
                     "if action == 'configure' then\n        -- v181: one factory or several of one kind (ConfigureSelection).\n        return self:ConfigureSelection(army,units)",
                     'elseif size(units)>1 then',
                     'else return self:ConfigureSelection(army,units) end'):
            self.assertIn(name, runtime, name)
        self.assertIn("if table.getn(GetSelectedUnits() or {})>1 then Send('power'); return end", ui)
        self.assertIn("key=='mixed_factories' or key=='several_groups'", ui)
        for key in ('m07', 'mixed_factories', 'several_groups', 'configured_many', 'outside_square'):
            self.assertEqual(len(re.findall(rf'\["{key}"\]=', text)), 2, key)
        self.assertIn('L.ru.tip_mixed_factories=', text)
        # 4. Cells, the main factory's queue, the paced retry.
        for name in ('function Grid.Free(rt,g,grid,shape,plane,x,z,width)',
                     'local DROPPED_BACKOFF_TICKS=300',
                     "assemblyLog(g,'production_dropped_retry','cause='",
                     "local rootOnly=cause=='unattributed_build'",
                     "if rawequal(f,g.root) then p.blocked='unattributed_build'",
                     "else assemblyLog(g,'unattributed_start','factory='"):
            self.assertIn(name, runtime, name)
        self.assertNotIn('and other.grid and clash(other.grid.slots) then return false end', runtime)
        self.assertIn('prod_build_cancelled=\'стройка сорвана; недобор заказывается заново\'', text)
        # 5. Attack clicks and routes of Moves.
        for name in ('local PLAYER_ATTACK_KINDS={AggressiveMove=true,FormAggressiveMove=true,Attack=true,FormAttack=true}',
                     'local attack=PLAYER_ATTACK_KINDS[data.kind]==true',
                     'if size(route)==0 and size(moves)>=2 then',
                     "self:ObserveLog(g,'moves_route','points='"):
            self.assertIn(name, runtime, name)
        self.assertLess(runtime.index('local PLAYER_ATTACK_KINDS='), runtime.index('function Methods:PlayerClicks('))
        # 6. Every row of the trajectory list has a hover.
        self.assertIn("Help(row.button,'trajectory_row_help',function()", ui)
        self.assertIn('L.ru.tip_trajectory_row_help=', text)
        # The manual tells the player the new rules.
        for phrase in ('несколько заводов одного типа', 'Attack-move', 'заказывается заново', 'Assist вернётся'):
            self.assertIn(phrase, readme, phrase)


    def test_the_v182_memory_hygiene_is_shipped(self):
        """The answers to the SCD v67 finding (docs/research/SCD-MEMORY-LEAK.md)."""
        diagnostics = self.read('lua/chain_diagnostics.lua')
        runtime = self.read('lua/runtime.lua')
        perf = self.read('lua/perf.lua')
        service = self.read('lua/service.lua')
        # 1. The wrapper: label once, native pcall, fixed-arity results.
        for name in ("local label=string.sub(scalar(name or 'unknown'),1,MAX_NAME)",
                     'local result=pack(nativePcall(fn,unpackValues(args,1,n)))',
                     'if count==5 then return result[2],result[3],result[4],result[5] end',
                     "if type(name)=='string' and string.len(name)<=MAX_NAME then"):
            self.assertIn(name, diagnostics, name)
        self.assertNotIn('local result=pack(M.Pcall(fn,unpackValues(args,1,n)))', diagnostics)
        # 2. Dead units leave the idle-departure registry in one full sweep.
        for name in ('local IDLE_PRUNE_TICKS=600',
                     'pruneIdleDepartures=function(tick)',
                     "if type(u)=='table' and u.Dead==true then",
                     "event=idle_departures_pruned removed=",
                     'pruneIdleDepartures(GetGameTick())',
                     "pruneIdleDepartures=D.Wrap('runtime.pruneIdleDepartures',pruneIdleDepartures)",
                     'function Methods:MemoryFootprint()'):
            self.assertIn(name, runtime, name)
        self.assertLess(runtime.index('local pruneIdleDepartures'), runtime.index('local function size(t)'))
        # 3. The heap and the long-lived tables are in the perf lines.
        self.assertIn('function M.HeapText()', perf)
        self.assertIn("local line=prefix..' win='..tostring(M.reports)..M.HeapText()", perf)
        self.assertIn("' dispatched='..tostring(dispatched)..' departures='..tostring(departures)", service)

    def test_the_v183_whole_squad_order_is_shipped(self):
        """Owner decision for v183: a pass orders every short type of the squad."""
        runtime = self.read('lua/runtime.lua')
        readme = self.read('README.md')
        for name in ('local function pendingHandles(p)',
                     "if type(w)=='table' and type(w.list)=='table' then return w.list end",
                     'local function observeHandles(p)',
                     'local function handleCount(p)',
                     'local PRODUCTION_LOG_CALLS = 1024',
                     'local ordered,orderedUnits,handles=0,0,nil',
                     "if ordered==0 and scan and (scan.status=='searching' or scan.status=='capped') then",
                     "event=production_squad types='..ordered..' units='..orderedUnits",
                     "if handles then p.waiting={list=handles}; p.waitingSince=GetGameTick(); p.handleTimeoutReported=nil end",
                     "p.waiting={list=handles}; p.waitingSince=GetGameTick(); p.handleTimeoutReported=nil; p.status='waiting_native'",
                     "p.waiting=nil; p.status='issued_no_handle'",
                     "' waiting='..tostring(p.waiting~=nil)..' handles='..handleCount(p))"):
            self.assertTrue(name in runtime, name)
        # No direct single-handle poll is left; the lock check reads the list too.
        for gone in ('Pcall(IsCommandDone,p.waiting)', 'Pcall(IsCommandDone,lock.waiting)',
                     "p.waiting=handle; p.waitingSince=GetGameTick()", 'if p.issuedCalls<=256 then'):
            self.assertFalse(gone in runtime, gone)
        self.assertEqual(runtime.count('observeHandles(p)'), 4)
        self.assertEqual(runtime.count('observeHandles(lock)'), 1)
        # Lua 5.0 (M-7): helpers and the constant stand before their users.
        self.assertLess(runtime.index('local function observeHandles(p)'),
                        runtime.index('local function unresolvedProductionLock(lock)'))
        self.assertLess(runtime.index('local PRODUCTION_LOG_CALLS = 1024'),
                        runtime.index('function Methods:ProductionTick(g)'))
        # The manual tells the player the squad is ordered whole.
        self.assertIn('весь отряд сразу', readme)


    def test_the_v184_factory_column_is_shipped(self):
        """TODO.md «Группы заводов в траектории» (owner's sketch 04): the column left of the panel."""
        ui = self.read('lua/ui.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        for name in ("S.Strip={WIDTH=56,GAP=4,CELLS=6,CELL=44,STEP=48,HEADER_TOP=8,HEADER_HEIGHT=30,CELLS_TOP=46,",
                     '    local STRIP=S.Strip\n',
                     '    local strip=S.Group(S.panel); Size(strip,STRIP.WIDTH,500)\n',
                     "    local header=FlatRow(strip,'factory_strip_group',4,STRIP.HEADER_TOP,STRIP.WIDTH-8,STRIP.HEADER_HEIGHT,function()",
                     "        cell.button=FlatRow(strip,'factory_strip_'..slot,6,STRIP.CELLS_TOP+(slot-1)*STRIP.STEP,STRIP.CELL,STRIP.CELL,function()",
                     '            SelectUnits({u})\n',
                     '    S.StripGroup=function()\n',
                     '    S.TrajectoryGroupChoice=function(t)\n',
                     '    S.RenderFactoryStrip=function()\n',
                     '        S.Diagnostics.Pcall(S.RenderFactoryStrip)\n',
                     "        S.trajectoryGroupList.OnClick=function(self,row)\n",
                     "row=row..' · '..T('trajectory_group_row_detail',{tostring(g.rootTier or '?'),",
                     'S.factoryStrip=nil; S.stripHeader=nil; S.stripCells={}; S.stripPage=nil; S.stripAccent=nil; '
                     'S.stripFactories={}; S.stripGroupId=nil; S.stripOffset=0; S.trajectoryGroupPick=nil; '):
            self.assertIn(name, ui, name)
        self.assertNotIn('local STRIP_WIDTH', ui, 'E-21: one table on S, not ten upvalues')
        for key in ('factory_strip_group', 'factory_strip_group_title', 'tip_factory_strip_group',
                    'factory_strip', 'tip_factory_strip', 'trajectory_group_row_detail'):
            self.assertEqual(len(re.findall(rf'L\.ru\.{key}=', text)), 1, key)
            self.assertEqual(len(re.findall(rf'L\.en\.{key}=', text)), 1, key)
        self.assertIn('**Колонка заводов слева от панели.**', readme)
        self.assertIn('Клик по иконке выделяет', readme)
        # FAF's 32-upvalue limit on Create (E-21) holds for the shipped panel.
        import check_lua51_upvalues as scanner
        import tempfile as tf
        with tf.NamedTemporaryFile('w', suffix='.lua', encoding='utf-8', delete=False) as handle:
            handle.write(ui)
        try:
            self.assertEqual(scanner.check_file(handle.name), [])
        finally:
            Path(handle.name).unlink(missing_ok=True)


    def test_the_v185_names_and_the_assigned_list_are_shipped(self):
        """Owner, 2026-12-28: names instead of numbers; variant B of the assignment."""
        ui = self.read('lua/ui.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        for name in ('S.TrajectoryName=function(id) return S.L.TrajectoryName(id,S.language) end',
                     'S.GroupName=function(id) return S.L.GroupName(id,S.language) end',
                     'S.GroupTrajectory=function(groupId)',
                     "return t and T('group_badge',{S.TrajectoryName(t.id)}) or ''",
                     '    S.TrajectoryGroupRows=function(t)\n',
                     '        local entries=S.TrajectoryGroupRows(t)\n        for _,entry in ipairs(entries) do\n',
                     "local row=T(entry.assigned and 'trajectory_group_row_on' or 'trajectory_group_row_off',{S.GroupName(entry.id)})",
                     "SendTrajectory('trajectory_assign',{id=t.id,groupId=groupId,value=not (entry and entry.assigned),",
                     "caption=T(entry.assigned and 'trajectory_unassign_name' or 'trajectory_assign_name',{S.GroupName(groupId)})",
                     'S.trajectoryAssignButton.psgHelpTitle=caption',
                     "S.stripHeader.number:SetText(g and S.GroupName(g.id) or '–')",
                     "S.stripHeader.badge:SetText(g and S.GroupBadge(g.id) or '')",
                     "title=title .. ' | ' .. S.WithBadge(S.GroupName(named),named) .. ' / F#' .. tostring(S.snapshot.entityId or '?')",
                     "Button(page,'trajectory_sub_points',222,238,46,",
                     "Button(page,'trajectory_sub_groups',272,238,68,"):
            self.assertIn(name, ui, name)
        self.assertNotIn("' | G#' ..", ui)
        self.assertNotIn('ipairs(S.TrajectoryGroupRows(t))', ui, 'E-45')
        for key in ('trajectory_group_row_on', 'trajectory_group_row_off', 'group_badge',
                    'trajectory_assign_name', 'trajectory_unassign_name'):
            self.assertEqual(len(re.findall(rf'L\.ru\.{key}=', text)), 1, key)
            self.assertEqual(len(re.findall(rf'L\.en\.{key}=', text)), 1, key)
        for name in ("L.ru.trajectory_sub_groups='Назначены'; L.en.trajectory_sub_groups='Assigned'",
                     "L.ru.trajectory_list_title='Траектория %s'; L.en.trajectory_list_title='Trajectory %s'",
                     'function L.TrajectoryName(id,language)', 'function L.GroupName(id,language)',
                     "ru={greek={'Альфа','Бета','Гамма','Дельта','Эпсилон','Дзета','Эта','Тета','Йота','Каппа','Лямбда','Мю',",
                     "surnames={'Adams','Brown','Clark','Davis','Evans','Ford','Grey','Hill','Irwin','Jones','King','Lewis',",
                     "if message.key=='opened' or message.key=='configured_many' or message.key=='assigned' then args[1]=L.GroupName(args[1],language) end"):
            self.assertIn(name, text, name)
        self.assertIn('**Имена вместо номеров.**', readme)
        self.assertIn('**Группы на траектории.**', readme)
        self.assertIn('«Траектория» → «Назначены»', readme)
        # The names are a panel matter: the sim is the v184 one (v188 changed
        # succession.lua for the Stop rule; v189 touched service.lua and
        # composition.lua in the resolver / an invariant comment alone -- test_v189_audit;
        # v194 changed the water reading of trajectory.lua -- test_v194_water_surface).
        import filecmp
        for name in ('lua/heavy.lua',):
            self.assertTrue(filecmp.cmp(package.OVERLAY / name, ROOT / 'experiments/rally-184/PlatoonSquadGenerator' / name,
                                        shallow=False), name)


    def test_the_v186_column_and_the_cinematic_hook_are_shipped(self):
        """Owner, 2026-12-30: the trajectory column on the right; nothing of ours in a cinematic."""
        ui = self.read('lua/ui.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        hook = self.read('hook/lua/ui/game/gamemain.lua')
        # The hook in the archive is the overlay's, not the v82 baseline's.
        self.assertEqual(hook, (package.OVERLAY / 'hook/lua/ui/game/gamemain.lua').read_text(encoding='utf-8'))
        self.assertNotEqual(hook, (package.SOURCE_ROOT / package.MOD_FOLDER / 'hook/lua/ui/game/gamemain.lua').read_text(encoding='utf-8'))
        for name in ('local previousHide=HideGameUI', 'function HideGameUI(state)',
                     'if previousHide then previousHide(state) end', 'if not created then return end',
                     "SetGameplayVisible(gameUIHidden~=true)",
                     "WARN('[PSG_PLAYTEST] ui_visibility_failed: ' .. tostring(err))",
                     "local ok,err=pcall(function() import(mod.location .. '/lua/ui.lua').Create(mod) end)",
                     "WARN('[PSG_PLAYTEST] ui_failed: ' .. tostring(err))"):
            self.assertIn(name, hook, name)
        for name in ('S.TrajectoryCode=function(id) return S.L.TrajectoryCode(id) end',
                     'S.PaintCounters=function(counters,army)',
                     '    local column=S.Group(S.panel); Size(column,STRIP.WIDTH,500)\n',
                     "    local columnHead=FlatRow(column,'trajectory_column_head',4,STRIP.HEADER_TOP,STRIP.WIDTH-8,STRIP.HEADER_HEIGHT,function()",
                     "        cell.button=FlatRow(column,'trajectory_column_'..slot,6,STRIP.CELLS_TOP+(slot-1)*STRIP.STEP,STRIP.CELL,STRIP.CELL,function()",
                     '    S.ColumnTrajectory=function() return TrajectorySelected() end\n',
                     '    S.RenderTrajectoryColumn=function()\n',
                     '        S.Diagnostics.Pcall(S.RenderTrajectoryColumn)\n',
                     "S.columnHeader.code:SetText(t and S.TrajectoryCode(t.id) or '–')",
                     'return math.max(frame.Left()+reserve,bx-S.panel.Width()-S.Layout.ScaleNumber(4)-reserve)',
                     '    S.SetGameplayVisible=function(visible)\n',
                     'TreeVisible(S.panel,false); TreeVisible(visibility,false)',
                     'if S.panelOpenBeforeHide then TreeVisible(S.panel,true) end',
                     'if S.gameplayHidden then return previous(self,event) end',
                     '    if S.gameplayHidden then\n        S.mapSignature=nil\n',
                     'function SetGameplayVisible(visible)\n',
                     "SetGameplayVisible=D.Wrap('ui.SetGameplayVisible',SetGameplayVisible)",
                     'S.trajectoryColumn=nil; S.columnHeader=nil; S.columnCells={}; S.columnPage=nil; S.columnAccent=nil; '
                     'S.columnGroups={}; S.columnTrajectoryId=nil; S.columnOffset=0; S.gameplayHidden=false; S.panelOpenBeforeHide=false end'):
            self.assertIn(name, ui, name)
        for key in ('trajectory_column_head', 'tip_trajectory_column_head', 'trajectory_column',
                    'tip_trajectory_column', 'trajectory_column_empty'):
            self.assertEqual(len(re.findall(rf'L\.ru\.{key}=', text)), 1, key)
            self.assertEqual(len(re.findall(rf'L\.en\.{key}=', text)), 1, key)
        self.assertIn('function L.TrajectoryCode(id)', text)
        self.assertIn("return string.sub(L.TrajectoryName(whole,'en'),1,1)..'-'..tostring(whole)", text)
        self.assertIn('**Колонка траектории справа от панели.**', readme)
        self.assertIn('**Ролики и скрытый интерфейс.**', readme)
        # The sim is the v185 one (succession.lua: v188 Stop rule, checked below;
        # trajectory.lua: the v194 water reading); the overlay list grew by the hook alone.
        import filecmp
        for name in ('lua/heavy.lua', 'hook/lua/SimSync.lua', 'hook/lua/sim/Unit.lua'):
            self.assertTrue(filecmp.cmp(package.OVERLAY / name, ROOT / 'experiments/rally-185/PlatoonSquadGenerator' / name,
                                        shallow=False), name)
        # v189: service.lua, composition.lua and SimCallbacks.lua differ from v185 in the
        # resolver / the invariant comment alone (test_v189_audit pins the exact diff).
        import package_rally185_experiment as before
        self.assertEqual(package.OVERLAY_FILES - before.OVERLAY_FILES,
                         {'hook/lua/ui/game/gamemain.lua', 'hook/lua/UserSync.lua'})
        self.assertEqual(before.OVERLAY_FILES - package.OVERLAY_FILES, set())
        self.assertEqual(package.FILES, before.FILES, 'the manifest did not change: both hooks were always shipped')

    def test_the_v187_marks_on_the_templates_page_are_shipped(self):
        """Owner, 2026-12-30: many FAF templates in, many squads out; 256 squads; names by composition."""
        ui = self.read('lua/ui.lua')
        runtime = self.read('lua/runtime.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        normalizer = self.read('lua/template_import.lua')
        # The normalizer is the v82 one: the panel stopped calling its duplicate check.
        self.assertEqual(normalizer, (package.SOURCE_ROOT / package.MOD_FOLDER / 'lua/template_import.lua').read_text(encoding='utf-8'))
        self.assertIn('function M.SameComposition(items,template)', normalizer)
        self.assertNotIn('SameComposition', ui)
        self.assertNotIn('export_duplicate', ui)
        self.assertNotIn('template_bad_existing', ui)
        for name in ('    maxPlans=256,\n',
                     "            if table.getn(S.draft)>=S.maxPlans then S.notice:SetText(T('add_plan_first')); return end\n",
                     '        if table.getn(S.draft)>=S.maxPlans then return end\n',
                     "        if table.getn(S.draft)+table.getn(marked)>S.maxPlans then S.notice:SetText(T('template_full')); return end\n",
                     '    S.templateMarks={}; S.exportMarks={}; S.markOrder=0; S.transferSource=nil\n',
                     '    S.MarkedIndices=function(marks)\n',
                     '    S.NewestMark=function()\n',
                     '    S.UnitGameName=function(bp)\n',
                     '    S.CompositionLabel=function(items,limit,fallback)\n',
                     '    S.UpdateRows=function(list,rows,focusRow)\n',
                     "        if previous and callable(list.ModifyItem) and table.getn(previous)==table.getn(rows) then\n",
                     '    S.PruneMarks=function()\n',
                     '    S.ShowTransfer=function(source)\n',
                     '    S.SyncTransfer=function()\n',
                     '    S.RenderTransferLists=function(focusList,focusRow)\n',
                     "            local mark=plan and (S.templateMarks[i] and '[x] ' or '[ ] ') or '[!] '\n",
                     '    S.IndexTemplates=function()\n',
                     '    S.ToggleTemplateMark=function(index,row)\n',
                     '    S.ToggleSquadMark=function(index,row)\n',
                     '    S.MarkTemplates=function(on)\n',
                     '    S.MarkSquads=function(on)\n',
                     "    S.MarkButton('template_mark_all',214,0,function() S.MarkTemplates(true) end)\n",
                     "    S.MarkButton('template_mark_none',270,0,function() S.MarkTemplates(false) end)\n",
                     "    S.MarkButton('squad_mark_all',214,90,function() S.MarkSquads(true) end)\n",
                     "    S.MarkButton('squad_mark_none',270,90,function() S.MarkSquads(false) end)\n",
                     "    S.templateList.OnClick=function(_,row) S.ToggleTemplateMark((S.templateRows or {})[row+1],row) end\n",
                     "    S.templatePreview.OnClick=function(_,row) S.ToggleSquadMark(S.draft[row+1] and row+1 or nil,row) end\n",
                     "    S.templateConfirmButton=Button(S.pages.templates,'template_confirm',112,272,212,function()\n",
                     "    S.exportButton=Button(S.pages.templates,'export_template',4,306,320,function()\n",
                     "            S.notice:SetText(T('export_confirm',{table.getn(batch)})); return\n",
                     "        if table.getn(existing or {})+table.getn(batch)>256 then S.notice:SetText(T('export_limit')); return end\n",
                     '            local current=entry\n',
                     '                native.CreateBuildTemplate(current.data)\n',
                     "                if current.name~='' and callable(native.RenameTemplate) then\n",
                     '                    if id>0 then native.RenameTemplate(id,current.name) end\n',
                     "        if written==table.getn(batch) then S.notice:SetText(T('export_done',{written}))\n"):
            self.assertIn(name, ui, name)
        self.assertNotIn('table.getn(S.draft)>=16', ui)
        self.assertNotIn('S.SelectTemplate', ui)
        # The sim applies the same ceiling, declared above the method that reads it (M-7).
        self.assertIn('local MAX_PLANS=256\nfunction Methods:SavePlans(g,plans,immediate)\n', runtime)
        self.assertIn('size(plans)<1 or size(plans)>MAX_PLANS then', runtime)
        self.assertNotIn('size(plans)>16', runtime)
        for key in ('template_confirm_count', 'export_template_count', 'template_mark_all', 'tip_template_mark_all',
                    'template_mark_none', 'tip_template_mark_none', 'squad_mark_all', 'tip_squad_mark_all',
                    'squad_mark_none', 'tip_squad_mark_none', 'export_squad_list', 'tip_export_squad_list',
                    'export_limit', 'export_partial'):
            self.assertEqual(len(re.findall(rf'L\.ru\.{key}=', text)), 1, key)
            self.assertEqual(len(re.findall(rf'L\.en\.{key}=', text)), 1, key)
        for key in ('export_duplicate', 'template_bad_existing'):
            self.assertNotIn(f'L.ru.{key}=', text, key)
            self.assertNotIn(f'L.en.{key}=', text, key)
        self.assertIn("L.ru.template_full='Достигнут предел: 256 сквадов в группе.'", text)
        self.assertIn("L.ru.template_ready='Добавлено сквадов: %s.", text)
        self.assertIn("L.ru.export_done='Сохранено шаблонов FAF: %s.", text)
        self.assertIn("L.ru.template_squad_row='Сквад #%s, юнитов %s: %s'", text)
        self.assertIn('**Шаблоны FAF и сквады.**', readme)
        self.assertIn('- **Пределы.** В группе до 256 сквадов', readme)
        # The manifest is the v187 one; the overlay grew by the UserSync hook (v189), and
        # the modules the resolver or an invariant comment touched are listed in test_v189_audit.
        import filecmp
        import package_rally187_experiment as v187
        self.assertEqual(package.OVERLAY_FILES - v187.OVERLAY_FILES, {'hook/lua/UserSync.lua'})
        self.assertEqual(package.FILES, v187.FILES)
        for name in sorted(v187.OVERLAY_FILES):
            if name not in ('README.md', 'mod_info.lua', 'lua/runtime.lua', 'lua/succession.lua',
                            'lua/service.lua', 'lua/ui.lua', 'lua/composition.lua',
                            'hook/lua/SimCallbacks.lua', 'hook/lua/ui/game/gamemain.lua',
                            # v191: the tier and the leader rule, and the panel's words.
                            'lua/sacu.lua', 'lua/localization.lua',
                            # v192: the ledgers of the two layers (test_v192_render.ThePinIsMoved pins the diff).
                            'lua/map_markers.lua', 'lua/factory_counters.lua',
                            # v194: the water reading (test_v194_water_surface).
                            'lua/trajectory.lua'):
                self.assertTrue(filecmp.cmp(package.OVERLAY / name, v187.OVERLAY / name, shallow=False), name)

    def test_the_v188_stop_on_a_helper_is_shipped(self):
        """Owner, 2026-12-30: an explicit Stop on a helper factory is the order at the first press."""
        runtime = self.read('lua/runtime.lua')
        succession = self.read('lua/succession.lua')
        readme = self.read('README.md')
        self.assertIn('function Methods:PlayerStops(army,wanted,data)\n', runtime)
        self.assertIn("    if type(data)~='table' or data.kind~='Stop' then return end\n", runtime)
        self.assertIn("                        rec.playerStop=now\n", runtime)
        self.assertIn("self:PlayerStops(army,wanted,data)", runtime)
        self.assertIn("Methods.PlayerStops=D.Wrap('runtime.Methods.PlayerStops',Methods.PlayerStops)\n", runtime)
        self.assertIn('local STOP_WINDOW=150\n', succession)
        self.assertIn('    local function stoppedRecently(rec,tick)\n', succession)
        self.assertIn("            if stoppedRecently(rec,tick) then\n                H.log(g,'helper_stopped',", succession)
        self.assertIn("        elseif j.wait and j.reassist and stoppedRecently(rec,tick) then\n", succession)
        self.assertIn('Stop по помощнику (клавиша S)', readme)


    def test_the_v189_resolver_and_the_entity_id_order_are_shipped(self):
        """REPORT.md §4.1/§4.5: the newest copy of the mod, and EntityId instead of the engine's list order."""
        import test_v189_audit as audit
        for name, count in audit.RESOLVER_FILES.items():
            text = self.read(name)
            self.assertEqual(text.count('pairs(__active_mods'), count, name)
            self.assertEqual(text.count("string.find(candidate.uid,'^platoon_squad_generator_(%d+)$')"), count, name)
            self.assertNotIn("string.find(mod.uid,'^platoon_squad_generator_%d+$')", text, name)
        for name in ('hook/lua/SimCallbacks.lua', 'hook/lua/ui/game/gamemain.lua'):
            self.assertEqual(self.read(name).count(audit.WARN_LINE), 1, name)
        runtime = self.read('lua/runtime.lua')
        self.assertIn('table.sort(candidates,function(a,b) return a.id<b.id end)', runtime)
        self.assertIn('if id~=nil and (bestId==nil or id<bestId) then best,bestId=unit,id end', runtime)
        self.assertEqual(runtime.count('[DESYNC-FIX Z8]'), 5)
        self.assertEqual(runtime.count('[DESYNC-FIX Z9]'), 2)
        self.assertEqual(self.read('lua/succession.lua').count('[DESYNC-FIX Z8]'), 1)
        self.assertEqual(self.read('lua/composition.lua').count('[DESYNC-FIX Z9]'), 1)
        self.assertIn('`copies of the mod are enabled`', self.read('README.md'))
        # The shipped hook is the overlay's, not the baseline's.
        self.assertEqual(self.read('hook/lua/UserSync.lua'),
                         (package.OVERLAY / 'hook/lua/UserSync.lua').read_text(encoding='utf-8'))
        self.assertNotEqual(self.read('hook/lua/UserSync.lua'),
                            (package.SOURCE_ROOT / package.MOD_FOLDER / 'hook/lua/UserSync.lua').read_text(encoding='utf-8'))


    def test_the_v191_sacu_leads_the_wave_and_the_tier_bar_is_shipped(self):
        """Owner, 2026-12-31: the lone SACU leads two squads, only T3, by the scheme of the experimental."""
        runtime = self.read('lua/runtime.lua')
        sacu = self.read('lua/sacu.lua')
        ui = self.read('lua/ui.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        # The v190 walk is gone with its events.
        for gone in ('function Methods:TickSacu(g)', 'function Methods:SacuTarget(g)',
                     'function Methods:SacuReconcile(g)', 'if self:TickSacu(g) then return end',
                     "assemblyLog(g,'sacu_walking'", "assemblyLog(g,'sacu_joined'",
                     "assemblyLog(g,'sacu_place_released'", 'sacuExtra', 'sacuManual'):
            self.assertNotIn(gone, runtime, gone)
        # The model: the tier, the bar, the leader.
        for name in ("Module.WAVE_KIND = 'land'", 'Module.WAVE_TIER_MIN = 0', 'Module.SQUAD_MIN_UNITS = 2',
                     'function Module.Tier(blueprint)', 'function Module.SquadTier(blueprints)',
                     'function Module.Bar(plans)', 'function Module.Below(tier, bar)',
                     'function Module.Leader(entries, planTotal)',
                     "if hash.SUBCOMMANDER == true or hash.COMMAND == true then return 3 end"):
            self.assertIn(name, sacu, name)
        self.assertEqual(sacu, (package.OVERLAY / 'lua/sacu.lua').read_text(encoding='utf-8'))
        # The runtime: the leader held like a squad, the wave over everybody, the bar.
        for name in ('function Methods:SquadTierOf(blueprints)', 'function Methods:WaveTierBar(kind)',
                     'function Methods:SacuLeaders()', 'function Methods:WaveLeaders(qualified)',
                     'function Methods:LeaderObject(leader)', 'function Methods:SacuLeaderOf(g,chosen)',
                     'function Methods:SacuLead(g,entry)', 'function Methods:SacuDepart(leader,squads,units)',
                     'function Methods:WaveHoldDecision(kind,tier)',
                     "local ok,word,mixed=EXPERIMENTAL.Holds(self:WaveLeaders(),kind,self:WaveFactories())",
                     "return false,'tier',false,bar",
                     'if leaderEntry then return self:SacuLead(g,leaderEntry) end',
                     'local hold,word,mixed,bar=self:WaveHoldDecision(kind,tier)',
                     "match=EXPERIMENTAL.Match(everybody,batches,self:WaveFactories(),zone.take)",
                     'local u=self:LeaderObject(leader)',
                     'self:SacuDepart(leader,table.getn(groups),table.getn(objects))',
                     "if not item.sacuLead then",
                     "why=(word=='tier') and 'tier' or 'no_leader'",
                     "leader='sacu',mixed=false,plan=g.planIndex,sacuLead=true,",
                     "assemblyLog(g,'sacu_lead','squad='", "assemblyLog(g,'sacu_wave','unit='",
                     "assemblyLog(g,'sacu_lead_lost','count='", "assemblyLog(g,'sacu_lead_skipped','reason='",
                     "..' tier='..tostring(tier)..' bar='..tostring(bar))",
                     "..' sacu='..tostring(sacuCount)",
                     'out.sacu=self:SacuSnapshot()'):
            self.assertIn(name, runtime, name)
        self.assertEqual(runtime.count('self.experimentalObjects and self.experimentalObjects[leader.id]'), 1)
        # The panel and its words.
        self.assertIn("if zone.wave~=false and (tonumber(sacu.bar) or 0)>0 then", ui)
        self.assertIn("zoneRows[table.getn(zoneRows)+1]=T('trajectory_wave_bar',{tostring(sacu.bar)})", ui)
        self.assertIn("{tostring(sacu.leaders or 0),tostring(sacu.waves or 0)})", ui)
        for key in ('trajectory_sacu_row', 'trajectory_wave_bar', 'trajectory_wave_no_experimental',
                    'trajectory_wave_no_squads', 'trajectory_wave_squads_forming'):
            self.assertEqual(len(re.findall(rf'L\.ru\.{key}=', text)), 1, key)
            self.assertEqual(len(re.findall(rf'L\.en\.{key}=', text)), 1, key)
        self.assertIn("L.ru.trajectory_sacu_row='САКУ во главе волны: ждут отряды %s, ушли с волной %s'", text)
        self.assertIn('Лидер есть (экспериментал или САКУ)', text)
        self.assertIn('он становится ведущим волны, как', readme)
        self.assertIn('**Только высший тир.**', readme)
        self.assertNotIn('сам идёт к ближайшему отряду', readme)
        self.assertNotIn('исправлен', readme.lower())
        # Lua 5.0 and the upvalue limit hold for the shipped runtime.
        import check_lua51_upvalues as scanner
        import tempfile as tf
        with tf.NamedTemporaryFile('w', suffix='.lua', encoding='utf-8', delete=False) as handle:
            handle.write(runtime)
        try:
            self.assertEqual(scanner.check_file(handle.name), [])
        finally:
            Path(handle.name).unlink(missing_ok=True)

    def test_the_v192_ledger_and_the_summary_line_are_shipped(self):
        """Audit of game 28353737: a measurement of the panel's own work, no rule changed."""
        ui = self.read('lua/ui.lua')
        markers = self.read('lua/map_markers.lua')
        counters = self.read('lua/factory_counters.lua')
        runtime = self.read('lua/runtime.lua')
        readme = self.read('README.md')
        for name in ('local LEDGER_INTERVAL=3000', 'local LEDGER_FIRST=600', 'local LEDGER_MAX_LINES=400',
                     'S.LedgerReset=function()', 'S.LedgerNote=function(name,amount)',
                     'S.LedgerMade=function(kind,amount)', 'S.LedgerGone=function(kind,amount)',
                     'S.LedgerGameTick=function()', 'S.LedgerLine=function(tick)', 'S.LedgerTick=function()',
                     'S.FocusSource=function(unit,id)',
                     "local text='[PSG_PLAYTEST_UI] ui_summary n='..tostring(ledger.lines)",
                     "text=text..' objects=created/destroyed/alive'",
                     "text=text..' frame_subscriptions='..tostring(1+driversMade-driversGone)",
                     "S.Diagnostics.Pcall(S.LedgerTick)",
                     "S.focusNote={entity=id,source=okSource and source or 'unit'}",
                     "note=' entity='..tostring(focus.entity)..' source='..tostring(focus.source or 'selection')",
                     "S.LedgerNote('focus'); S.LedgerNote('focus_'..tostring(focus.source or 'unit'))",
                     "S.LedgerNote('responses')", "S.LedgerNote('syncs')", "S.LedgerNote('ally_syncs')",
                     "S.LedgerNote('renders')", "S.LedgerNote('map_updates')", "S.LedgerNote('selection')",
                     "S.LedgerMade('waitbars')", "S.LedgerGone('waitbars')", 'S.LedgerReset()'):
            self.assertIn(name, ui, name)
        # Spaced by game time, never per frame; no collection forced anywhere in the panel.
        self.assertIn("local getter=rawget(_G,'GameTick')", ui)
        self.assertNotIn('collectgarbage', ui)
        self.assertNotIn('collectgarbage', markers)
        self.assertNotIn('collectgarbage', counters)
        for name in ("ledger={created={},destroyed={},clears=0,updates=0}", 'function self:Ledger() return self.ledger end',
                     "Made('labels')", "Made('circles')", "Made('lines')", "Made('meshes')", "Made('frame_drivers')",
                     "Gone('labels',table.getn(layer.labels))", "Gone('frame_drivers')"):
            self.assertIn(name, markers, name)
        for name in ("ledger={created={},destroyed={},clears=0,updates=0}", 'function self:Ledger() return self.ledger end',
                     "Made('counter_texts',2)", "Gone('counter_texts',2)", "Made('frame_drivers')", "Gone('frame_drivers')"):
            self.assertIn(name, counters, name)
        # The v192 ledger rules live in the UI files, which v193 and v194 left
        # alone but for the v193 request army (pinned by test_the_v193_cheat_army_is_shipped);
        # the sim modules v194 did not touch are still v191's.
        for name in ('lua/sacu.lua', 'lua/experimental.lua', 'hook/lua/UserSync.lua'):
            self.assertEqual(self.read(name),
                             (ROOT / 'experiments/rally-191/PlatoonSquadGenerator' / name).read_text(encoding='utf-8'), name)
        self.assertIn('**Сводка панели в логе.**', readme)
        self.assertIn('ui_summary', readme)
        self.assertNotIn('исправлен', readme.lower())
        # The upvalue limit of Create holds with the ledger on S.
        import check_lua51_upvalues as scanner
        import tempfile as tf
        with tf.NamedTemporaryFile('w', suffix='.lua', encoding='utf-8', delete=False) as handle:
            handle.write(ui)
        try:
            self.assertEqual(scanner.check_file(handle.name), [])
        finally:
            Path(handle.name).unlink(missing_ok=True)

    def test_the_v193_cheat_army_is_shipped(self):
        """Owner: the mod works for the army the player switched to through the cheat menu (SCD v71)."""
        hook = self.read('hook/lua/SimCallbacks.lua')
        service = self.read('lua/service.lua')
        ui = self.read('lua/ui.lua')
        runtime = self.read('lua/runtime.lua')
        readme = self.read('README.md')
        # The hook: the named army through the engine, the command source otherwise.
        for name in ('local function RequestArmy(data)', 'local source=simUtils.GetCurrentCommandSourceArmy()',
                     'local wanted=data.focusArmy',
                     "if type(wanted)~='number' or wanted~=wanted or wanted<1 or wanted~=math.floor(wanted) or wanted==source then",
                     'local okArmy,allowed=D.Pcall(function() return OkayToMessWithArmy(wanted) end)',
                     "' status=admitted')", "' status=refused')",
                     "service.Request(Runtime,RequestArmy(data),'order_hint',SecureUnits(units) or {},data.point,data)",
                     "service.Request(Runtime,RequestArmy(data),data.action,SecureUnits(units) or {},data.point,data)"):
            self.assertIn(name, hook, name)
        self.assertNotIn('service.Request(Runtime,simUtils.GetCurrentCommandSourceArmy()', hook)
        self.assertNotIn('CheatsEnabled', hook)
        # The service: the second admission, the marked entry, the tick that keeps it.
        for name in ('local function CheatAuthorized(source)', 'return OkayToMessWithArmy(source)',
                     'return ok==true and allowed==true', 'local function NewEntry(Runtime,army,cheat)',
                     "mapVisibility=false,cheat=cheat==true}", "' runtime=created')",
                     '    local cheat=false\n    if not Authorized(source) then\n        cheat=CheatAuthorized(source)',
                     'if Authorized(army) or e.cheat then', "CheatAuthorized=D.Wrap('service.CheatAuthorized',CheatAuthorized)",
                     "    return ArmyBrains[source].Human==true\nend"):
            self.assertIn(name, service, name)
        self.assertEqual(service.count('NewEntry(Runtime,'), 4)
        self.assertEqual(service.count('{rt=NewRuntime(Runtime,'), 1)
        self.assertNotIn('CheatsEnabled', service)
        self.assertNotIn('ScenarioInfo.Options', service)
        self.assertIn("if g.enabled and not g.fault then e.rt:Fail(g,'human_army_changed') end", service)
        # The panel: the army in every request, as a request.
        self.assertIn('S.WithFocusArmy=function(args)', ui)
        self.assertEqual(ui.count('S.WithFocusArmy('), 5)
        self.assertIn("' army=' .. tostring(args.focusArmy)", ui)
        self.assertNotIn("Args={action=", ui)
        # The sim rules of v193 are kept where v194 did not touch them.
        for name in ('lua/sacu.lua', 'lua/experimental.lua', 'lua/succession.lua',
                     'lua/composition.lua', 'lua/heavy.lua', 'lua/map_markers.lua',
                     'lua/factory_counters.lua', 'hook/lua/SimSync.lua', 'hook/lua/UserSync.lua',
                     'hook/lua/SimCallbacks.lua', 'lua/service.lua', 'lua/ui.lua',
                     'hook/lua/ui/game/gamemain.lua'):
            self.assertEqual(self.read(name),
                             (ROOT / 'experiments/rally-193/PlatoonSquadGenerator' / name).read_text(encoding='utf-8'), name)
        self.assertIn('**За другую армию (читы).**', readme)
        self.assertIn('OkayToMessWithArmy', readme)
        self.assertNotIn('исправлен', readme.lower())
        # Create keeps its upvalues: the helper lives on S.
        import check_lua51_upvalues as scanner
        import tempfile as tf
        with tf.NamedTemporaryFile('w', suffix='.lua', encoding='utf-8', delete=False) as handle:
            handle.write(ui)
        try:
            self.assertEqual(scanner.check_file(handle.name), [])
        finally:
            Path(handle.name).unlink(missing_ok=True)

    def test_the_v194_water_surface_is_shipped(self):
        """game_28361825: the naval squads on their sea trajectories never left (point_dry:1)."""
        runtime = self.read('lua/runtime.lua')
        trajectory = self.read('lua/trajectory.lua')
        text = self.read('lua/localization.lua')
        readme = self.read('README.md')
        # One terrain source for the model, relative to the water surface.
        for name in ('local function trajectoryTerrain(x,z)',
                     'local ok,terrain=D.Pcall(GetTerrainHeight,x,z)',
                     'local got,surface=D.Pcall(GetSurfaceHeight,x,z)',
                     "if got and type(surface)=='number' and surface>terrain then return terrain-surface end",
                     'local function trajectoryEnv() return {Radius=0,Terrain=trajectoryTerrain} end',
                     'waterOnly=TRAJECTORY.WaterOnly(route,trajectoryEnv())==true',
                     'local env=trajectoryEnv()',
                     'local function trajectoryPointHeights(point)',
                     '..trajectoryPointHeights(at)',
                     "if kind~='amphibious' and kind~='water' and kind~='air' then dropped=dropped+1 end",
                     "elseif kind=='water' or kind=='air' then",
                     'if dropped==0 then',
                     "' dropped='..tostring(dropped)",
                     "rawget(_G,'PSGComposition194')"):
            self.assertIn(name, runtime, name)
        self.assertNotIn('Terrain=function(x,z)', runtime)
        self.assertEqual(runtime.count('trajectoryEnv()'), 4)
        # The model: the FAF naval depth, the surfacing sub, the snapshot source.
        for name in ('Module.MIN_NAVAL_DEPTH = 1.5',
                     'local function Below(env, point, radius, level)',
                     'local function Navigable(env, point, radius)',
                     "elseif kind == 'water' and not Navigable(env, point, radius) then",
                     "elseif kind == 'land' and Wet(env, point, radius) then",
                     "motion == 'RULEUMT_Water' or motion == 'RULEUMT_SurfacingSub'",
                     "local surface = rawget(_G, 'GetSurfaceHeight')",
                     'return height - level',
                     "rawget(_G, 'GetTerrainHeight')", 'WaterCounts(', 'GetTerrainHeight'):
            self.assertIn(name, trajectory, name)
        self.assertIn("L.ru.trajectory_unfit_point_dry='суша или мелководье для морских'", text)
        self.assertIn("L.en.trajectory_unfit_point_dry='dry land or shallows for naval units'", text)
        self.assertIn('глубина от полутора метров', readme)
        self.assertNotIn('исправлен', readme.lower())
        # Lua 5.0 loads both files, and no function grew past the upvalue limit.
        import check_lua51_upvalues as scanner
        import tempfile as tf
        for name, source in (('runtime', runtime), ('trajectory', trajectory)):
            with tf.NamedTemporaryFile('w', suffix='.lua', encoding='utf-8', delete=False) as handle:
                handle.write(source)
            try:
                self.assertEqual(scanner.check_file(handle.name), [], name)
            finally:
                Path(handle.name).unlink(missing_ok=True)


if __name__ == '__main__':
    unittest.main()
