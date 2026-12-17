"""Native-rally regression scenarios; not a replacement for FAF testing."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

MOD=Path(__file__).resolve().parents[1]/'mods/current/PlatoonSquadGenerator'

class NativeRallyTests(unittest.TestCase):
    setUp=fixture.PlaytestRuntimeTests.setUp
    runlua=fixture.PlaytestRuntimeTests.runlua
    ev=fixture.PlaytestRuntimeTests.ev
    def test_factory_native_command_preserves_build_queue_and_guard(self):
        self.runlua("assistant=make(11,true); assistant.guard=root; action('bind',{assistant}); setup()")
        self.assertEqual(self.ev('table.getn(factoryCalls)'),2)
        self.assertEqual(self.ev('table.getn(root.q)'),2)
        self.assertTrue(self.ev('assistant.guard==root'))
        self.assertEqual(self.ev('table.getn(calls)'),0)

    def test_congested_units_are_held_not_individually_moved(self):
        # In this mock, two nearby tracked units share a formation command.
        # v84 issues that command for approach rather than at final dispatch;
        # this test does not simulate physical congestion on the factory pad.
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={60,0,60}; b.pos={61,0,60}; now=30; rt:Tick()
          if g.sent==0 then
            -- v84 uses a group approach and waits for observed arrival.
            assert(table.getn(calls)==1 and a.moveTo and b.moveTo)
            assert(calls[1][1]=='move' and table.getn(calls[1][2])==2)
            now=31; rt:Tick(); assert(g.sent==0 and table.getn(calls)==1)
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(g.sent==1 and not g.fault and table.getn(calls)==3)
          assert(calls[1][1]=='move' and calls[1][3][1]==50 and calls[1][3][3]==50)
          assert(calls[2][1]=='move' and calls[2][3][1]==100)
          assert(calls[3][1]=='patrol' and calls[3][3][1]==120)
          for _,c in ipairs(calls) do assert(table.getn(c[2])==2 and c[2][1]==a and c[2][2]==b) end
        ''')
        self.assertEqual(self.ev('g.sent'),1)

    def test_external_order_before_first_tick_never_overwritten(self):
        # The player took 'a' before the first tick: it must be dropped from the
        # squad with its order intact, while 'b' is still assembled normally.
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={50,0,50}; a.q={{commandType=10}}; now=30; rt:Tick()''')
        self.assertEqual(self.ev('g.sent'),0)
        self.assertEqual(self.ev('a.q[1].commandType'),10)
        self.assertEqual(self.ev('table.getn(g.units)'),1)
        self.assertEqual(self.ev('cleared[1].id'),102)
        self.assertEqual(self.ev('table.getn(cleared)'),1)

    def test_changed_native_rally_is_adopted_without_restoring_player_orders(self):
        self.runlua('setup(); root.rally={100,0,100}; rt:Tick()')
        self.assertEqual(self.ev('g.fault'),None)
        self.assertEqual(self.ev('root.rally[1]'),100)
        self.assertEqual(self.ev('table.getn(factoryCalls)'),2)

    def test_initial_stock_rally_adopted_without_factory_command(self):
        self.runlua('''other=make(20,true); template(other); other.rally={70,0,70}
          rt:Configure(1,other)''')
        self.assertEqual(self.ev('rt.current[1].rally[1]'),70)
        self.assertEqual(self.ev('table.getn(factoryCalls)'),0)

    def test_snapshot_is_copy_and_messages_are_protocol_not_russian_text(self):
        self.runlua("setup(); snap=rt:Snapshot(1); snap.rally[1]=999; snap.route[1].position[1]=999; message=rt:Action(1,'toggle',{})")
        self.assertEqual(self.ev('g.rally[1]'),50)
        self.assertEqual(self.ev('g.route[1].position[1]'),100)
        self.assertEqual(self.ev('message.key'),'paused')
        self.assertEqual(self.ev("L.Text('rally',nil,'RU')"),'Rally фабрики')
        self.assertEqual(self.ev("L.Text('rally',nil,'de')"),'Factory rally')

    def test_all_dictionary_keys_match_and_localize(self):
        self.runlua('''for key,value in pairs(L.ru) do
            assert(type(L.en[key])=='string',key)
            assert(L.Text(key,nil,'ru')==value,key)
          end
          for key in pairs(L.en) do assert(L.ru[key],key) end''')
