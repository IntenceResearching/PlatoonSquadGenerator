"""Behaviour checks for the v180 candidate: the engine's table length (ENGINE-RULES E-47).

game_28342505 (the first v179 game): the owner deleted his trajectory, pressed
"create" four times, got four `trajectory_ok` replies and an empty list; the
switch answered `trajectory_invalid reason=empty`.  The code was right on Lua 5.1
and wrong on the game's Lua 5.0: `table.remove` had recorded the list's length
in the engine's weak sizes table, and the `state.order[size(state.order)+1]=id`
of every later `trajectory_create` wrote to a slot that length did not cover.

The same mix (library call plus growth by index on one array) sat in three more
places: `t.groups` (unassign, then assign -- the group walks its own route and
the panel shows it as unassigned), the v179 click window `e.clicks` (after the
fourth click the window froze, a fast triple was never the player's order) and
`g.waveSquads` (after one `no_leader`/`wave_off` release the next held squad did
not count and was never released).

What v180 does and what is checked here:

1. the four arrays are shrunk by rebuilding, never by `table.remove`
   (`Without` in trajectory.lua, a rebuilt window in PlayerClicks, a rebuilt
   list in WaveHoldCheck);
2. the harness can now see the engine's behaviour: `tests/fa_lua.py` installs
   Lua 5.0's `luaL_getn`/`luaL_setn` semantics into lupa, and every runtime
   test here runs under it; the stock Lua 5.0 binary (`LUA50`) confirms the shim;
3. the static guard `tools/check_fa_table_length.py` reports the four v179
   sites and nothing in v180 (the archive-wide check is in test_v180_package);
4. `trajectory_phase` is an essential log line: in game_28342505 the 1000-line
   budget cut it for groups 1..3 right when the question was the trajectory.

These remain mock/Lupa checks, not a native FAF playtest.
"""

import os
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import fa_lua
import test_v172_panel as panel
import test_v177_audit as v177
import test_v179_audit as v179


ROOT = Path(__file__).resolve().parents[1]
MOD180 = ROOT / 'experiments/rally-180/PlatoonSquadGenerator'
MOD179 = ROOT / 'experiments/rally-179/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')

# The probes both Lua states answer; the stock 5.0 binary is the reference.
PROBES = '''
local out={}
local function say(text) out[table.getn(out)+1]=text end
local function s(v) return tostring(v) end
local t={1}; table.remove(t,1); t[table.getn(t)+1]=2
say('remove+assign '..s(table.getn(t))..' '..s(t[1]))
t[table.getn(t)+1]=3; say('again '..s(table.getn(t))..' '..s(t[1])..' '..s(t[2]))
table.insert(t,4); say('insert '..s(table.getn(t))..' '..s(t[1])..' '..s(t[2]))
local u={}; u[table.getn(u)+1]=7; u[table.getn(u)+1]=8; say('fresh '..s(table.getn(u)))
local w={}; table.insert(w,1); w[table.getn(w)+1]=2; say('insert+assign '..s(table.getn(w)))
local v={}; table.insert(v,1); table.insert(v,2); v[2]=nil; say('insert+nil '..s(table.getn(v)))
local n={n=2}; table.insert(n,'a'); say('n field '..s(table.getn(n))..' '..s(n.n)..' '..s(n[3]))
local so={3,1,2}; table.remove(so); so[table.getn(so)+1]=0; table.sort(so)
say('sort '..s(table.getn(so))..' '..s(so[1])..' '..s(so[2])..' '..s(so[3]))
local r={'a','b','c'}; local got=table.remove(r,1)
say('remove returns '..s(got)..' '..s(table.getn(r))..' '..s(r[1])..' '..s(r[2])..' '..s(r[3]))
local e={}; local none=(table.remove(e)); say('remove empty '..s(none)..' '..s(table.getn(e)))
local q={}; table.insert(q,1,'x'); table.insert(q,1,'y'); say('insert at '..s(table.getn(q))..' '..s(q[1])..' '..s(q[2]))
local c={}; table.insert(c,'a'); c[table.getn(c)+1]='b'; say('concat '..table.concat(c,','))
return table.concat(out,'\\n')
'''


def lua50_output(script):
    result = subprocess.run([LUA50, '-e', 'print((function() ' + script + ' end)())'],
                            capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return result.stdout.strip()


class ShimTests(unittest.TestCase):
    """The harness shim answers like the engine's Lua 5.0."""

    def test_the_shim_records_the_length_the_library_set(self):
        lua = fa_lua.FaLuaRuntime(unpack_returned_tuples=True)
        self.assertTrue(lua.eval('PSG_FA_TABLE_LENGTH_SHIM'))
        lines = lua.execute(PROBES).split('\n')
        self.assertEqual(lines, [
            'remove+assign 0 2',      # after table.remove the length stays recorded
            'again 0 3 nil',          # the next assignment overwrites slot 1
            'insert 1 4 nil',
            'fresh 2',                # an untouched array is counted
            'insert+assign 1',
            'insert+nil 2',
            'n field 3 3 a',
            'sort 2 1 3 0',           # the slot past the recorded length is not sorted
            'remove returns a 2 b c nil',
            'remove empty nil 0',
            'insert at 2 y x',
            'concat a',               # concat stops at the recorded length
        ])

    def test_plain_lupa_counts_the_border_so_the_shim_is_needed(self):
        from lupa.lua51 import LuaRuntime
        lua = LuaRuntime(unpack_returned_tuples=True)
        self.assertEqual(lua.execute(PROBES).split('\n')[0], 'remove+assign 1 2')

    @unittest.skipUnless(LUA50, 'set LUA50 to a stock Lua 5.0 executable')
    def test_the_shim_matches_stock_lua50_on_every_probe(self):
        lua = fa_lua.FaLuaRuntime(unpack_returned_tuples=True)
        self.assertEqual(lua.execute(PROBES), lua50_output(PROBES))


class TrajectoryModelTests(unittest.TestCase):
    """The model under engine semantics: delete then create, unassign then assign."""

    def load(self, mod):
        lua = fa_lua.FaLuaRuntime(unpack_returned_tuples=True)
        module = lua.execute((mod / 'lua/trajectory.lua').read_text(encoding='utf-8'))
        return lua, module

    def act(self, lua, module, state, action, **data):
        return module.Action(state, action, lua.table_from(data))

    def delete_then_create(self, mod):
        lua, module = self.load(mod)
        state = module.New()
        first = self.act(lua, module, state, 'trajectory_create')['args']['id']
        self.assertEqual(self.act(lua, module, state, 'trajectory_point_add', id=first, x=10, z=10)['key'], 'trajectory_ok')
        self.assertEqual(self.act(lua, module, state, 'trajectory_toggle', value=True)['key'], 'trajectory_ok')
        self.assertEqual(self.act(lua, module, state, 'trajectory_delete', id=first)['key'], 'trajectory_ok')
        created = [self.act(lua, module, state, 'trajectory_create')['args']['id'] for _ in range(4)]
        self.assertEqual(created, [2, 3, 4, 5], 'four "created" replies, as the owner saw')
        snapshot = module.Snapshot(state)
        listed = [item['id'] for item in snapshot['list'].values()]
        toggle = self.act(lua, module, state, 'trajectory_toggle', value=True)
        return lua, module, state, listed, toggle

    def test_a_trajectory_created_after_a_deletion_is_listed_and_switchable(self):
        lua, module, state, listed, toggle = self.delete_then_create(MOD180)
        self.assertEqual(listed, [2, 3, 4, 5])
        self.assertEqual(toggle['key'], 'trajectory_ok')
        # And the list keeps working after a deletion in the middle.
        self.assertEqual(self.act(lua, module, state, 'trajectory_delete', id=3)['key'], 'trajectory_ok')
        self.assertEqual(self.act(lua, module, state, 'trajectory_create')['args']['id'], 6)
        self.assertEqual([item['id'] for item in module.Snapshot(state)['list'].values()], [2, 4, 5, 6])

    def test_v179_lost_every_trajectory_created_after_a_deletion(self):
        # The shim is not vacuous: the shipped v179 model fails the owner's sequence.
        _, _, _, listed, toggle = self.delete_then_create(MOD179)
        self.assertEqual(listed, [], 'v179 under engine semantics: the list stays empty')
        self.assertEqual((toggle['key'], toggle['args']['reason']), ('trajectory_invalid', 'empty'))

    def unassign_then_assign(self, mod):
        lua, module = self.load(mod)
        state = module.New()
        tid = self.act(lua, module, state, 'trajectory_create')['args']['id']
        self.assertEqual(self.act(lua, module, state, 'trajectory_assign', id=tid, groupId=1)['key'], 'trajectory_ok')
        self.assertEqual(self.act(lua, module, state, 'trajectory_assign', id=tid, groupId=1, value=False)['key'], 'trajectory_ok')
        self.assertEqual(self.act(lua, module, state, 'trajectory_assign', id=tid, groupId=2)['key'], 'trajectory_ok')
        groups = list(module.Snapshot(state)['list'][1]['groups'].values())
        assigned = module.Assigned(state, 2)
        return groups, assigned

    def test_a_group_assigned_after_an_unassign_is_assigned(self):
        groups, assigned = self.unassign_then_assign(MOD180)
        self.assertEqual(groups, [2])
        self.assertIsNotNone(assigned)
        self.assertEqual(assigned['id'], 1)

    def test_v179_forgot_the_group_assigned_after_an_unassign(self):
        groups, assigned = self.unassign_then_assign(MOD179)
        self.assertEqual(groups, [])
        self.assertIsNone(assigned)

    def test_point_add_and_remove_stay_one_mechanism(self):
        lua, module = self.load(MOD180)
        state = module.New()
        tid = self.act(lua, module, state, 'trajectory_create')['args']['id']
        for x in (0, 10, 20):
            self.assertEqual(self.act(lua, module, state, 'trajectory_point_add', id=tid, x=x, z=0)['key'], 'trajectory_ok')
        self.assertEqual(self.act(lua, module, state, 'trajectory_point_remove', id=tid, index=2)['key'], 'trajectory_ok')
        self.assertEqual(self.act(lua, module, state, 'trajectory_point_add', id=tid, x=30, z=0)['key'], 'trajectory_ok')
        points = [p[1] for p in module.Snapshot(state)['list'][1]['points'].values()]
        self.assertEqual(points, [0, 20, 30])


# The owner's sequence of game_28342505 on the model alone, for the stock Lua 5.0
# binary: one line per answer, the same for both overlays.
MODEL_SCRIPT = '''
local T=assert(loadfile(arg[1]))()
local state=T.New()
local function act(a,d) local m=T.Action(state,a,d or {}); return m.key..(m.args and m.args.reason and (':'..m.args.reason) or '') end
local out={}
local function say(text) out[table.getn(out)+1]=text end
say('create '..act('trajectory_create'))
say('add '..act('trajectory_point_add',{id=1,x=10,z=10}))
say('delete '..act('trajectory_delete',{id=1}))
for i=1,4 do say('create '..act('trajectory_create')) end
say('listed '..table.getn(T.Snapshot(state).list))
say('toggle '..act('trajectory_toggle',{value=true}))
say('assign '..act('trajectory_assign',{id=2,groupId=1}))
say('unassign '..act('trajectory_assign',{id=2,groupId=1,value=false}))
say('assign '..act('trajectory_assign',{id=2,groupId=2}))
say('assigned '..tostring(T.Assigned(state,2)~=nil))
print(table.concat(out,'\\n'))
'''

ENGINE_ANSWERS = ['create trajectory_ok', 'add trajectory_ok', 'delete trajectory_ok',
                  'create trajectory_ok', 'create trajectory_ok', 'create trajectory_ok', 'create trajectory_ok',
                  'listed 4', 'toggle trajectory_ok',
                  'assign trajectory_ok', 'unassign trajectory_ok', 'assign trajectory_ok', 'assigned true']


@unittest.skipUnless(LUA50, 'set LUA50 to a stock Lua 5.0 executable')
class StockLua50Tests(unittest.TestCase):
    """The same sequence on the interpreter the game is built from."""

    def run_model(self, mod):
        script = Path('/tmp') / 'psg_v180_model.lua'
        script.write_text(MODEL_SCRIPT, encoding='utf-8')
        result = subprocess.run([LUA50, str(script), str(mod / 'lua/trajectory.lua')],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip().split('\n')

    def test_v180_lists_the_trajectories_created_after_a_deletion(self):
        self.assertEqual(self.run_model(MOD180), ENGINE_ANSWERS)

    def test_v179_answered_created_and_listed_nothing(self):
        answers = self.run_model(MOD179)
        self.assertEqual(answers[:7], ENGINE_ANSWERS[:7], 'four "created" replies')
        self.assertEqual(answers[7:9], ['listed 0', 'toggle trajectory_invalid:empty'])
        self.assertEqual(answers[-1], 'assigned false')

    def test_the_shim_agrees_with_the_binary_on_both_overlays(self):
        for mod in (MOD179, MOD180):
            lua = fa_lua.FaLuaRuntime(unpack_returned_tuples=True)
            lua.globals().arg = lua.table_from([str(mod / 'lua/trajectory.lua')])
            lua.globals().arg[1] = str(mod / 'lua/trajectory.lua')
            said = []
            lua.globals()['print'] = lambda text: said.append(text)
            lua.execute(MODEL_SCRIPT)
            self.assertEqual(said[0].split('\n'), self.run_model(mod), mod.name)


class RuntimeTests(unittest.TestCase):
    """The click window and the held squads under engine semantics."""

    SCENE = v179.RuntimeTests.SCENE

    def harness(self, mod):
        with fa_lua.engine_length_semantics(), patch.object(panel, 'MOD172', mod):
            harness = panel._runtime_harness()
        lua = harness.lua
        self.assertTrue(lua.eval('PSG_FA_TABLE_LENGTH_SHIM'), 'the harness runs without the engine shim')
        lua.execute(self.SCENE)
        lua.execute('squad({101,102},30); now=35; rt:Tick(); logs={}; cleared={}')
        self.assertEqual(lua.eval('heldSquads()'), 1)
        return lua

    # Four clicks, each inside the grace of the one before (no takeover) but
    # spread wider than the window (no gesture): the window is trimmed once.
    # Then the owner's triple.
    SLOW_THEN_FAST = '''
      click({101,102},'Move',100); now=100; rt:Tick()
      click({101,102},'Move',112); now=112; rt:Tick()
      click({101,102},'Move',124); now=124; rt:Tick()
      click({101,102},'Move',136); now=136; rt:Tick()
      logs={}
      click({101,102},'Move',140); now=140; rt:Tick()
      click({101,102},'Move',144); now=144; rt:Tick()
      click({101,102},'Move',148); now=148; rt:Tick()
    '''

    def test_a_fast_triple_after_four_slow_clicks_is_still_the_players_order(self):
        lua = self.harness(MOD180)
        lua.execute(self.SLOW_THEN_FAST)
        order = lua.eval("last('event=player_order ')")
        self.assertIsNotNone(order, 'the window froze: the fast triple was not recognised')
        self.assertIn('player_order units=2 first=101 clicks=3 window=15 kind=Move', order)
        self.assertIn('units=2 held=2 forwarded=0 idle=0 first=101 control=true',
                      lua.eval("last('player_order_release')") or '')
        self.assertEqual(lua.eval('table.getn(g.units)'), 0)
        self.assertEqual(lua.eval("table.getn(lines('control_taken'))"), 0)
        self.assertIsNone(lua.eval('g.fault'))

    def test_v179_froze_the_window_after_the_fourth_click(self):
        lua = self.harness(MOD179)
        lua.execute(self.SLOW_THEN_FAST)
        self.assertIsNone(lua.eval("last('event=player_order ')"), 'v179 under engine semantics: no gesture')
        self.assertEqual(lua.eval('table.getn(g.units)'), 2, 'the squad is still held')
        # ...and after the grace Control takes the pair back with a frozen count.
        lua.execute('tickTo(169)')
        self.assertIn('clicks=3 cleared=true', lua.eval("last('control_taken')") or '')

    def test_the_window_keeps_only_the_last_three_clicks(self):
        lua = self.harness(MOD180)
        lua.execute('''
          click({101},'Move',100); now=100; rt:Tick()
          click({101},'Move',112); now=112; rt:Tick()
          click({101},'Move',124); now=124; rt:Tick()
          click({101},'Move',136); now=136; rt:Tick()
        ''')
        clicks = lua.eval('entryOf(101).clicks')
        self.assertEqual(list(clicks.values()), [112, 124, 136])
        self.assertEqual(lua.eval('table.getn(entryOf(101).clicks)'), 3)
        self.assertIn('control_wait units=1 clicks=3 grace=20', lua.eval("last('control_wait')") or '')

    HOLD_RELEASE_HOLD = '''
      zone.wave=false; now=36; rt:Tick()          -- wave off: the held squad leaves
      zone.wave=true; logs={}
      squad({103,104},60)                          -- the next full squad is held again
    '''

    def test_a_held_squad_after_a_release_counts_and_is_released_again(self):
        lua = self.harness(MOD180)
        lua.execute(self.HOLD_RELEASE_HOLD)
        self.assertEqual(lua.eval('g.sent'), 1)
        self.assertIn('held_squads=1 take=2', lua.eval("last('event=experimental_hold ')") or '',
                      'the second hold does not count')
        self.assertEqual(lua.eval('heldSquads()'), 1)
        lua.execute('zone.wave=false; now=70; rt:Tick()')
        self.assertIn('squad=2 reason=wave_off units=2', lua.eval("last('experimental_hold_released')") or '',
                      'the second held squad was never released')
        self.assertEqual(lua.eval('g.sent'), 2)
        self.assertEqual(lua.eval('heldSquads()'), 0)
        self.assertIsNone(lua.eval('g.fault'))

    def test_v179_lost_count_of_the_held_squads_after_a_release(self):
        lua = self.harness(MOD179)
        lua.execute(self.HOLD_RELEASE_HOLD)
        self.assertIn('held_squads=0 take=2', lua.eval("last('event=experimental_hold ')") or '',
                      'v179 under engine semantics: the second hold is not counted')
        lua.execute('zone.wave=false; now=70; rt:Tick()')
        self.assertIsNone(lua.eval("last('experimental_hold_released')"))

    def test_the_inherited_wave_and_gesture_checks_hold_under_engine_semantics(self):
        # A sample of the v177/v179 behaviour under the shim: nothing else moved.
        lua = self.harness(MOD180)
        lua.execute('''
          click({101,102},'Move',101); now=101; rt:Tick()
          click({101,102},'Move',106); now=106; rt:Tick()
          click({101,102},'Move',115); now=115; rt:Tick()
        ''')
        self.assertIn('units=2 held=2 forwarded=0 idle=0 first=101 control=true',
                      lua.eval("last('player_order_release')") or '')
        self.assertEqual(lua.eval('table.getn(g.units)'), 0)


class DragQueueTests(unittest.TestCase):
    """game_28342505, army 8: a drag released while the previous move was in flight.

    The log has 18 `trajectory_point_move` of army 8 and two of them refused with
    `trajectory_revision_conflict` (ticks 23729 and 23940, each 14..19 ticks after
    the move before it).  A remote client waits a beat for the sim's answer; a
    point grabbed in that beat carried the old revision, and the release was
    refused -- the point jumped back.  v180 sends the release through the click
    queue of v176: one move in flight, the next waits for the answer and reads
    the revision at send time.
    """

    def harness(self, mod):
        with patch.object(panel, 'MOD172', mod):
            harness = panel._ui_harness()
        lua = harness.lua
        # The panel scene of test_v176_audit: trajectory 8 with one point at
        # (300, 400), `show()` publishes the snapshot, `answerMove()` is the sim.
        lua.execute('''
          local function findState(fn)
            for i=1,30 do
              local name,value=debug.getupvalue(fn,i)
              if not name then return nil end
              if name=='S' and type(value)=='table' and value.snapshot then return value end
              if name=='fn' and type(value)=='function' then
                local found=findState(value)
                if found then return found end
              end
            end
            return nil
          end
          S=findState(Update)
          assert(S,'PSG UI state must be reachable in the mock')
          notices={}
          local setText=S.notice.SetText
          S.notice.SetText=function(self,text) table.insert(notices,text); return setText(self,text) end
          ScenarioInfo={size={512,512}}
          function Vector2(x,y) return {x=x,y=y} end
          function UnProject(view,p) return {p.x,0,p.y} end
          POINTS={{300,0,400}}; REV=2
          function show(extra)
            local s=v172Snapshot()
            s.trajectoryRevision=10+REV
            s.trajectories={
              {id=7,revision=4,points={{100,0,200}},groups={},mode='precise'},
              {id=8,revision=REV,points=POINTS,groups={},mode='precise'}}
            local data={army=1,groups={},snapshot=s}
            if extra then for k,v in pairs(extra) do data[k]=v end end
            Update(data)
          end
          function drag(x0,y0,x1,y1)
            view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=x0,MouseY=y0})
            view:HandleEvent({Type='MouseMotion',Modifiers={Left=true},MouseX=x1,MouseY=y1})
            view:HandleEvent({Type='ButtonRelease',Modifiers={Left=true},MouseX=x1,MouseY=y1})
          end
          -- The sim's answer to the last move: the point moved, revisions moved.
          function answerMove()
            local last=sent[table.getn(sent)]
            REV=REV+1; POINTS[last.Args.index]={last.Args.x,0,last.Args.z}
            show({acks={{id=last.Args.ackId,message={key='trajectory_ok'}}}})
          end
          function moves()
            local out={}
            for i,c in ipairs(sent) do
              out[i]=c.Args.action..':'..tostring(c.Args.index)..'@'..tostring(c.Args.x)..','..tostring(c.Args.z)
                ..' rev='..tostring(c.Args.expectedRevision)
            end
            return table.concat(out,' | ')
          end
          show()
          psgControl('trajectory'):OnClick()
          psgControl('trajectory_row_2'):OnClick()
        ''')
        return lua

    def test_a_second_drag_in_the_beat_of_the_first_waits_and_goes_with_the_fresh_revision(self):
        lua = self.harness(MOD180)
        lua.execute('drag(300,400,320,420)')
        self.assertEqual(lua.eval('moves()'), 'trajectory_point_move:1@320,420 rev=2')
        self.assertIsNotNone(lua.eval('S.trajectoryPending'), 'the first move is in flight')
        # The picture still shows the point where it was; the player grabs it again.
        lua.execute('drag(300,400,340,440)')
        self.assertEqual(lua.eval('table.getn(sent)'), 1, 'nothing is sent with the stale revision')
        self.assertEqual(lua.eval('table.getn(S.trajectoryPointQueue)'), 1)
        self.assertIn('очереди', lua.eval('notices[table.getn(notices)]'))
        # The answer to the first move arrives: the queued move leaves with the new revision.
        lua.execute('answerMove()')
        self.assertEqual(lua.eval('moves()'),
                         'trajectory_point_move:1@320,420 rev=2 | trajectory_point_move:1@340,440 rev=3')
        self.assertEqual(lua.eval('table.getn(S.trajectoryPointQueue)'), 0)
        lua.execute('answerMove()')
        self.assertIsNone(lua.eval('S.trajectoryPending'))
        self.assertEqual(lua.eval('POINTS[1][1]'), 340)

    def test_a_drag_with_nothing_in_flight_is_sent_at_once_as_before(self):
        lua = self.harness(MOD180)
        lua.execute('drag(300,400,320,420); answerMove(); drag(320,420,330,430)')
        self.assertEqual(lua.eval('moves()'),
                         'trajectory_point_move:1@320,420 rev=2 | trajectory_point_move:1@330,430 rev=3')
        self.assertEqual(lua.eval('table.getn(S.trajectoryPointQueue)'), 0)

    def test_v179_dropped_the_second_drag(self):
        lua = self.harness(MOD179)
        lua.execute('drag(300,400,320,420); drag(300,400,340,440); answerMove()')
        self.assertEqual(lua.eval('moves()'), 'trajectory_point_move:1@320,420 rev=2',
                         'v179: the second release was refused locally and forgotten')
        self.assertTrue(lua.eval('''(function()
          for _,text in ipairs(notices) do
            if string.find(text,'ждём ответа игры',1,true) then return true end
          end
          return false
        end)()'''), 'v179 answered the release with command_waiting')


class SourceTests(unittest.TestCase):
    def test_the_four_arrays_are_shrunk_by_rebuilding(self):
        runtime = (MOD180 / 'lua/runtime.lua').read_text(encoding='utf-8')
        trajectory = (MOD180 / 'lua/trajectory.lua').read_text(encoding='utf-8')
        self.assertIn('local function Without(list, skip)', trajectory)
        self.assertIn('t.groups = Without(t.groups, found)', trajectory)
        self.assertNotIn('table.remove(state.order', trajectory)
        self.assertNotIn('table.remove(t.groups', trajectory)
        self.assertIn('state.order = order', trajectory)
        self.assertNotIn('table.remove(clicks', runtime)
        self.assertNotIn('table.remove(g.waveSquads', runtime)
        self.assertIn('local from=size(previous)-(PLAYER_ORDER_CLICKS-1)+1', runtime)
        self.assertIn('if other~=batch then remaining[table.getn(remaining)+1]=other end', runtime)

    def test_trajectory_phase_is_an_essential_log_line(self):
        runtime = (MOD180 / 'lua/runtime.lua').read_text(encoding='utf-8')
        essential = runtime.split('LOG_ESSENTIAL={', 1)[1].split('},', 1)[0]
        self.assertIn('trajectory_phase=true', essential)

    def test_the_scanner_is_clean_on_v180_and_names_the_v179_sites(self):
        import sys
        tools = str(ROOT / 'tools')
        if tools not in sys.path:
            sys.path.insert(0, tools)
        import check_fa_table_length as scanner
        self.assertEqual(scanner.self_test(), [])
        self.assertEqual(scanner.scan_path(MOD180), [])
        self.assertEqual(sorted((Path(file).name, line) for file, line, _ in scanner.scan_path(MOD179)),
                         [('runtime.lua', 5131), ('runtime.lua', 7526),
                          ('trajectory.lua', 187), ('trajectory.lua', 719)])

    def test_the_version_card_is_v180(self):
        info = (MOD180 / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_180"', info)
        self.assertIn('version = 180', info)
        runtime = (MOD180 / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertIn("rawget(_G,'PSGComposition180')", runtime)

    def test_nothing_else_moved_against_v179(self):
        changed = []
        for path in sorted(MOD180.rglob('*')):
            if path.is_dir():
                continue
            other = MOD179 / path.relative_to(MOD180)
            if not other.exists() or other.read_bytes() != path.read_bytes():
                changed.append(str(path.relative_to(MOD180)))
        self.assertEqual(changed, ['lua/runtime.lua', 'lua/trajectory.lua', 'lua/ui.lua', 'mod_info.lua'])


if __name__ == '__main__':
    unittest.main()
