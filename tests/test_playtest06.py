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

    def test_moving_congested_units_wait_for_empty_queue_without_clear(self):
        # No-preemption (PR20 §7): a non-empty approach queue cannot be proven
        # inherited vs manual, so dispatch waits for the engine to consume it
        # instead of clearing. Congested units depart only after empty.
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={34,0,50}; b.pos={50,0,68}; now=30; rt:Tick(); rt:Tick()''')
        self.assertEqual(self.ev('g.sent'),0)
        self.assertEqual(self.ev('table.getn(cleared)'),0)
        self.assertEqual(self.ev('table.getn(calls)'),0)
        self.runlua('a.q={}; b.q={}; rt:Tick()')
        self.assertEqual(self.ev('g.sent'),1)
        self.assertEqual(self.ev('table.getn(cleared)'),0)
        self.assertEqual(self.ev('calls[1][1]'),'move')
        self.assertEqual(self.ev('table.getn(calls)'),2)

    def test_external_order_before_first_tick_never_overwritten(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={50,0,50}; a.q={{commandType=10}}; now=30; rt:Tick()''')
        self.assertEqual(self.ev('g.sent'),0)
        self.assertEqual(self.ev('a.q[1].commandType'),10)
        self.assertEqual(self.ev('table.getn(cleared)'),0)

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
