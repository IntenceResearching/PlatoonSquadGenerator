"""Behaviour checks for the v179 candidate: the owner's rule for a player's order.

The owner's answers of 2026-12-29 to the two questions of game_28341001:

* the 227 ``control_taken … was=type=10`` on the gunships of air group 6 were
  not his -- «я не помню, чтобы отдавал приказ ганшипам атаковать; точка
  визуально была в воздухе, игроку такое не провернуть» -- the engine's own
  Attack (auto-attack) that the queue alone cannot tell from a click;
* the rule that tells them apart: «больше трёх очень быстрых кликов мув на
  любую коорду -- это приказ игрока.  Всё равно мод так быстро не выдаёт
  команды, а другие действия движка часто дают их реже, хоть и быстрее.  В
  теч. 15 тиков 3 клика.»

What v179 does and what is checked here:

1. the UI reports every click with the command's own units, its kind, whether
   it replaced the queue and its game tick (``orderHint kind= clear= tick=``),
   up to 256 ids instead of 64 -- a held wave is bigger than 64;
2. three Move clicks within ``PLAYER_ORDER_WINDOW=15`` ticks on a tracked unit
   are the player's order (``player_order``): the keep pass releases the unit
   with its queue untouched, Control ON or OFF, held for the wave or sent ahead
   (``player_order_release``);
3. one click is not an order (v138 stands): Control ON takes the unit back --
   but only ``PLAYER_ORDER_GRACE=20`` ticks after the last click (``control_wait``),
   so a gesture is never cut in the middle; clicks spread over more than the
   window, and clicks of another kind, do not add up;
4. a queue nobody clicked for -- the engine's Attack on a unit -- is taken back
   at once, as before, and the line now says where the command pointed
   (``was=type=10 n=1 target=true clicks=0``).

These remain mock/Lupa checks, not a native FAF playtest.
"""

import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import test_v172_panel as panel
import test_v177_audit as v177
import test_v178_audit as v178


ROOT = Path(__file__).resolve().parents[1]
MOD179 = ROOT / 'experiments/rally-179/PlatoonSquadGenerator'


class OrderHintTests(unittest.TestCase):
    """The UI wrapper of commandmode.OnCommandIssued names the click."""

    def setUp(self):
        source = (MOD179 / 'lua/ui.lua').read_text(encoding='utf-8')
        hook = source.split('local function InstallOrderHint()', 1)[1].split('\nfunction Create(metadata)', 1)[0]
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().PSGChainDiagnostics108 = self.lua.execute(
            (MOD179 / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        self.lua.execute('''
          table.getn=function(t) return #t end
          function callable(f) return type(f)=='function' end
          calls=0; callbacks=0
          cm={OnCommandIssued=function(cmd) calls=calls+1; received=cmd; return 42 end}
          setmetatable(cm,{__index=function(t,k)
            error('access to nonexistent global variable "'..k..'"',2)
          end})
          function import(path) assert(path=='/lua/ui/game/commandmode.lua'); return cm end
          function unit(id) return {GetEntityId=function() return id end} end
          function GetSelectedUnits() return {unit(123)} end
          function SimCallback(data,selected) callbacks=callbacks+1; hint=data; flag=selected end
          function GameTick() return 4321 end
        ''')
        self.lua.execute('local D=rawget(_G,"PSGChainDiagnostics108")\nlocal function InstallOrderHint()'
                         + hook + '\ninstall=InstallOrderHint')
        self.lua.execute('install()')

    def ev(self, text):
        return self.lua.eval(text)

    def test_the_hint_names_the_commands_units_kind_clear_and_tick(self):
        self.lua.execute('''
          cmd={CommandType='Move',Clear=true,Units={unit(101),unit(102)},Target={Type='Position'}}
          result=cm.OnCommandIssued(cmd)
        ''')
        self.assertEqual(self.ev('result'), 42)
        self.assertEqual(self.ev('callbacks'), 1)
        self.assertEqual(self.ev('hint.Args.action'), 'orderHint')
        self.assertEqual(list(self.ev('hint.Args.ids').values()), ['101', '102'],
                         'the units of the command, not the selection')
        self.assertEqual(self.ev('hint.Args.kind'), 'Move')
        self.assertTrue(self.ev('hint.Args.clear'))
        self.assertEqual(self.ev('hint.Args.tick'), 4321)

    def test_a_shift_queued_click_says_so(self):
        self.lua.execute("cm.OnCommandIssued({CommandType='FormMove',Clear=false,Units={unit(7)}})")
        self.assertEqual(self.ev('hint.Args.kind'), 'FormMove')
        self.assertFalse(self.ev('hint.Args.clear'))

    def test_without_units_the_selection_and_without_a_clock_no_tick(self):
        self.lua.execute('GameTick=nil; cmd={CommandType="Attack"}; cm.OnCommandIssued(cmd)')
        self.assertEqual(list(self.ev('hint.Args.ids').values()), ['123'])
        self.assertEqual(self.ev('hint.Args.kind'), 'Attack')
        self.assertIsNone(self.ev('hint.Args.tick'))
        # An older engine without a command table still produces the hint.
        self.lua.execute('cm.OnCommandIssued({})')
        self.assertEqual(self.ev('callbacks'), 2)
        self.assertIsNone(self.ev('hint.Args.kind'))

    def test_the_hint_carries_up_to_256_ids(self):
        self.lua.execute('''
          local many={}
          for i=1,300 do many[i]=unit(1000+i) end
          cm.OnCommandIssued({CommandType='Move',Clear=true,Units=many})
        ''')
        self.assertEqual(self.ev('table.getn(hint.Args.ids)'), 256)
        self.assertEqual(self.ev('hint.Args.ids[256]'), '1256')


class RuntimeTests(unittest.TestCase):
    """A held squad at the rally, Control ON unless a test switches it off."""

    SCENE = v177.RuntimeTests.HOLD_SCENE + '''
      -- A click of the player's: the engine puts his Move into the queue of
      -- every clicked unit and the UI reports the click (order_hint).
      function click(ids,kind,tick,x,z)
        local strs={}
        for i,id in ipairs(ids) do strs[i]=tostring(id) end
        for _,id in ipairs(ids) do
          local e=entryOf(id)
          if e then e.object.q={{commandType=(kind=='Attack' and 10 or 2),x=x or 400,z=z or 10}} end
        end
        -- The click happens at `tick`: the sim receives the hint then.
        if tick then now=tick end
        return rt:Action(1,'order_hint',{},nil,{ids=strs,kind=kind or 'Move',clear=true,tick=now})
      end
      function tickTo(t) for i=now+1,t do now=i; rt:Tick() end end
      function clearedCount(id)
        local n=0
        for _,u in ipairs(cleared) do if u.id==id then n=n+1 end end
        return n
      end
    '''

    def setUp(self):
        with patch.object(panel, 'MOD172', MOD179):
            self.harness = panel._runtime_harness()
        self.lua = self.harness.lua
        self.runlua(self.SCENE)
        self.runlua('squad({101,102},30); now=35; rt:Tick(); logs={}; cleared={}')
        self.assertEqual(self.ev('heldSquads()'), 1)

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    def count(self, needle):
        return self.ev(f"table.getn(lines('{needle}'))")

    # --- 2: three Move clicks within the window are the player's order -------------

    def test_three_move_clicks_within_the_window_release_the_held_squad(self):
        self.runlua('''
          click({101,102},'Move',101); now=101; rt:Tick()
          click({101,102},'Move',106); now=106; rt:Tick()
          click({101,102},'Move',115); now=115; rt:Tick()
        ''')
        order = self.ev("last('event=player_order ')")
        self.assertIsNotNone(order, 'the gesture was not recognised')
        self.assertIn('player_order units=2 first=101 clicks=3 window=15 kind=Move', order)
        release = self.ev("last('player_order_release')")
        self.assertIsNotNone(release, 'the units were not released')
        self.assertIn('units=2 held=2 forwarded=0 idle=0 first=101 control=true', release)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('g.released'), 2)
        self.assertEqual(self.count('control_taken'), 0, 'Control ON must not take the gesture back')
        # The player's Move stays in the queue: nothing was cleared or issued.
        self.assertEqual(self.ev('clearedCount(101)+clearedCount(102)'), 0)
        # The wave forgets the empty squad at its next scan.
        self.runlua('tickTo(150)')
        self.assertEqual(self.ev('heldSquads()'), 0, 'the wave forgot the squad')
        self.assertIsNone(self.ev('g.fault'))

    def test_the_gesture_is_counted_per_unit(self):
        # Only 101 gets three clicks; 102 gets one and is taken back after the grace.
        self.runlua('''
          click({101,102},'Move',101); now=101; rt:Tick()
          click({101},'Move',105); now=105; rt:Tick()
          click({101},'Move',109); now=109; rt:Tick()
        ''')
        self.assertIn('units=1 first=101', self.ev("last('event=player_order ')") or '')
        self.assertIn('units=1 held=1', self.ev("last('player_order_release')") or '')
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.assertEqual(self.ev('g.units[1].object.id'), 102)
        self.runlua('tickTo(130)')
        self.assertIn('unit=102 source=foreign_queue was=type=2 n=1 at=400,10 clicks=1 cleared=true',
                      self.ev("last('control_taken')") or '')

    def test_the_gesture_wins_with_control_off_too_and_the_group_remembers(self):
        # Control OFF releases on the first foreign pass anyway; the gesture
        # arriving in one pass is still named as the player's order.
        self.runlua('''
          rt.controlOn=false
          click({101,102},'Move',101); click({101,102},'Move',103); click({101,102},'Move',105)
          now=105; rt:Tick()
        ''')
        self.assertIn('control=false', self.ev("last('player_order_release')") or '')
        self.assertEqual(self.count('manual_or_foreign_release'), 0)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('table.getn(g.releasedUnits or {})'), 2, 'Control OFF remembers them')

    def test_the_gesture_takes_a_forwarded_pair_from_the_experimental(self):
        with patch.object(panel, 'MOD172', MOD179):
            harness = panel._runtime_harness()
        lua = harness.lua
        lua.execute(v178.RuntimeTests.SCENE + self.SCENE.split(v177.RuntimeTests.HOLD_SCENE, 1)[1])
        lua.execute('''
          firstPair(); logs={}
          click({101,102},'Move',70); now=70; rt:Tick()
          click({101,102},'Move',75); now=75; rt:Tick()
          click({101,102},'Move',80); now=80; rt:Tick()
          tickTo(130)
        ''')
        release = lua.eval("last('player_order_release')")
        self.assertIsNotNone(release)
        self.assertIn('units=2 held=2 forwarded=2', release)
        self.assertEqual(lua.eval('table.getn(g.units)'), 0)
        self.assertEqual(lua.eval('table.getn(g2.units)'), 2, 'the other group keeps its squad')
        self.assertEqual(lua.eval("table.getn(lines('control_taken'))"), 0)
        self.assertIn('held=1/5 kind=land forwarded=1', lua.eval("last('experimental_wave_wait')") or '')

    # --- 3: one click is not an order; Control ON waits the grace ------------------

    def test_one_click_waits_the_grace_then_control_takes_the_unit_back(self):
        self.runlua("click({101},'Move',36); tickTo(56)")
        self.assertIn('control_wait units=1 clicks=1 grace=20', self.ev("last('control_wait')") or '')
        self.assertEqual(self.count('control_wait'), 1, 'one line per change, not per pass')
        self.assertEqual(self.count('control_taken'), 0, 'taken back inside the grace')
        self.assertEqual(self.count('player_order'), 0)
        self.runlua('tickTo(57)')
        line = self.ev("last('control_taken')")
        self.assertIsNotNone(line, 'not taken back after the grace')
        self.assertIn('unit=101 source=foreign_queue was=type=2 n=1 at=400,10 clicks=1 cleared=true', line)
        self.assertEqual(self.ev('table.getn(g.units)'), 2)
        self.assertIsNone(self.ev('entryOf(101).clicks'))
        self.assertIsNone(self.ev('entryOf(101).clickSeen'))

    def test_clicks_spread_over_more_than_the_window_do_not_add_up(self):
        self.runlua('''
          click({101},'Move',40); now=40; rt:Tick()
          click({101},'Move',52); now=52; rt:Tick()
          click({101},'Move',64); now=64; rt:Tick()
          tickTo(84)
        ''')
        self.assertEqual(self.count('player_order'), 0)
        self.assertEqual(self.count('control_taken'), 0, 'every click renews the grace')
        self.runlua('tickTo(85)')
        self.assertIn('clicks=3 cleared=true', self.ev("last('control_taken')") or '')
        # A fourth click right after is a fresh count.
        self.runlua("logs={}; click({101},'Move',90); now=90; rt:Tick()")
        self.assertIn('clicks=1', self.ev("last('control_wait')") or '')

    def test_attack_clicks_are_not_the_gesture_and_get_no_grace(self):
        self.runlua('''
          click({101},'Attack',40); now=40; rt:Tick()
          click({101},'Attack',43); now=43; rt:Tick()
          click({101},'Attack',46); now=46; rt:Tick()
        ''')
        self.assertEqual(self.count('player_order'), 0)
        self.assertEqual(self.count('player_click'), 0)
        self.assertEqual(self.count('control_wait'), 0)
        self.assertGreaterEqual(self.count('control_taken'), 1, 'v138: an Attack is taken back at once')
        self.assertIn('was=type=10 n=1 at=400,10 clicks=0', self.ev("last('control_taken')") or '')

    def test_a_hint_without_a_kind_counts_nothing_and_breaks_nothing(self):
        self.runlua('''
          rt:Action(1,'order_hint',{},nil,{ids={'101'}})
          rt:Action(1,'order_hint',{},nil,{ids={'101'},kind=7})
          now=36; rt:Tick()
        ''')
        self.assertEqual(self.count('player_click'), 0)
        self.assertIsNone(self.ev('g.fault'))

    # --- 4: a queue nobody clicked for is the engine's ----------------------------

    def test_the_engines_own_attack_is_taken_back_at_once(self):
        self.runlua('entryOf(101).object.q={{commandType=10,target={}}}; now=36; rt:Tick()')
        line = self.ev("last('control_taken')")
        self.assertIsNotNone(line)
        self.assertIn('unit=101 source=foreign_queue was=type=10 n=1 target=true clicks=0 cleared=true', line)
        self.assertEqual(self.count('control_wait'), 0)
        self.assertEqual(self.ev('table.getn(g.units)'), 2)


class SourceTests(unittest.TestCase):
    def test_the_constants_are_the_owners_numbers(self):
        runtime = (MOD179 / 'lua/runtime.lua').read_text(encoding='utf-8')
        for line in ('local PLAYER_ORDER_CLICKS=3', 'local PLAYER_ORDER_WINDOW=15',
                     'local PLAYER_ORDER_GRACE=20', 'local PLAYER_ORDER_KINDS={Move=true,FormMove=true}',
                     'local ORDER_HINT_IDS_MAX=256'):
            self.assertIn(line, runtime, line)
        # The constants are declared before the keep pass that reads them (a
        # later `local` would be an undefined global inside TickGroup).
        self.assertLess(runtime.index('local PLAYER_ORDER_GRACE=20'), runtime.index('function Methods:TickGroup(g)'))


if __name__ == '__main__':
    unittest.main()
