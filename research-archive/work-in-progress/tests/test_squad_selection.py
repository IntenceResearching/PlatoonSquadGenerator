"""Pure bookkeeping transactions; not a game integration or dispatch test."""
import unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime

SOURCE=(Path(__file__).resolve().parents[1] / 'mods/legacy/SquadAssembly/lua/squad_core.lua').read_text()

class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().Core=self.lua.execute(SOURCE)
        self.lua.execute('''
          m=assert(Core.New({maxTrackedUnits=100,maxBufferedUnits=100}))
          assert(m:Configure(10,1,{{blueprint='tank',count=2},{blueprint='arty',count=1}}))
          assert(m:BindFactory(10,11,1))
          function produce(factory,id,bp)
            assert(m:OnStart(factory,id,1,bp,true))
            assert(m:OnBuilt(factory,id,1,bp,1,true))
          end
          function first() produce(10,101,'tank'); produce(11,102,'tank'); produce(11,103,'arty') end
        ''')
    def runlua(self, s): return self.lua.execute(s)
    def ev(self, s): return self.lua.eval(s)
    def test_composition_and_one_time_consumption(self):
        self.runlua("first(); produce(10,104,'tank'); token, ids, status=m:ReserveSelection(10)")
        self.assertEqual(self.lua.globals().status,'reserved_model_only')
        self.assertEqual(list(self.lua.globals().ids.values()),[101,102,103])
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(True,'committed_model_only_no_orders'))
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'selection_stale'))
        self.assertEqual(self.ev('m.bufferedCount'),1)
        self.runlua("produce(10,105,'tank'); produce(11,106,'arty'); nextToken,nextIds=m:ReserveSelection(10)")
        self.assertEqual(list(self.lua.globals().nextIds.values()),[104,105,106])

    def test_output_list_mutation_cannot_modify_selection(self):
        self.runlua('first(); token,ids=m:ReserveSelection(10); ids[1]=999; ids[2]=999; ids[3]=999')
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(True,'committed_model_only_no_orders'))
        self.assertEqual(self.ev('m.bufferedCount'),0)
        self.assertEqual(self.ev("select(2,m:OnStart(10,101,1,'tank',true))"),'identity_ambiguous')

    def test_incomplete_and_duplicate_reservation(self):
        self.assertEqual(self.ev('select(3,m:ReserveSelection(10))'),'composition_incomplete')
        self.runlua('first(); token=m:ReserveSelection(10)')
        self.assertEqual(self.ev('select(3,m:ReserveSelection(10))'),'selection_pending')

    def test_cancel_retain_units_and_invalidates_token(self):
        self.runlua('first(); token,ids=m:ReserveSelection(10)')
        self.assertEqual(self.ev('m:CancelSelection(10,token)'),(True,'cancelled_without_orders'))
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'selection_stale'))
        self.runlua('newToken,newIds=m:ReserveSelection(10)')
        self.assertEqual(list(self.lua.globals().newIds.values()),[101,102,103])
        self.assertFalse(self.ev('rawequal(token,newToken)'))

    def test_changes_in_same_group_make_token_stale(self):
        self.runlua("first(); token=m:ReserveSelection(10); assert(m:OnStart(10,104,1,'tank',true))")
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'selection_stale'))
        self.assertEqual(self.ev('m.bufferedCount'),3)
        self.runlua("assert(m:OnBuilt(10,104,1,'tank',1,true)); token2=m:ReserveSelection(10); assert(m:RemoveUnit(10,104))")
        self.assertEqual(self.ev('m:CommitSelection(10,token2)'),(False,'selection_stale'))
        self.runlua('token3=m:ReserveSelection(10); assert(m:BindFactory(10,12,1))')
        self.assertEqual(self.ev('m:CommitSelection(10,token3)'),(False,'selection_stale'))

    def test_events_from_other_group_do_not_cancel_selection(self):
        self.runlua("first(); token=m:ReserveSelection(10); assert(m:Configure(20,1,{{blueprint='tank',count=1}})); produce(20,200,'tank')")
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(True,'committed_model_only_no_orders'))
        ids,status=self.ev('m:Preview(20)')
        self.assertEqual(list(ids.values()),[200]); self.assertEqual(status,'composition_only_not_ready')

    def test_build_complete_after_reservation_invalidates(self):
        self.runlua("first(); assert(m:OnStart(10,104,1,'tank',true)); token=m:ReserveSelection(10); assert(m:OnBuilt(10,104,1,'tank',1,true))")
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'selection_stale'))

    def test_cross_group_token_and_random_token_fail(self):
        self.runlua("first(); token=m:ReserveSelection(10); assert(m:Configure(20,1,{{blueprint='tank',count=1}})); produce(20,200,'tank'); other=m:ReserveSelection(20)")
        self.assertEqual(self.ev('m:CommitSelection(10,other)'),(False,'selection_stale'))
        self.assertEqual(self.ev('m:CommitSelection(10,{})'),(False,'selection_stale'))
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(True,'committed_model_only_no_orders'))
        self.assertEqual(self.ev('m:CommitSelection(20,other)'),(True,'committed_model_only_no_orders'))

    def test_suspension_and_global_invalidation_forbid_commit(self):
        self.runlua("first(); token=m:ReserveSelection(10); assert(m:InvalidateGroup(10,'guard_changed'))")
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'group_unavailable'))
        self.assertEqual(self.ev('m.bufferedCount'),3)
        self.runlua("assert(m:InvalidateObservation('lost_events'))")
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'observation_invalid'))

    def test_internal_inconsistency_fails_without_partial_consumption(self):
        self.runlua('first(); token=m:ReserveSelection(10); m.groups[10].units[102]=nil')
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'selection_inconsistent'))
        self.assertEqual(self.ev('m.bufferedCount'),3)
        self.assertEqual(self.ev('m.groups[10].state'),'SUSPENDED')
        self.assertTrue(self.ev('m.groups[10].units[101] ~= nil'))

    def test_tampered_selection_must_still_have_full_composition(self):
        self.runlua('first(); token=m:ReserveSelection(10); table.remove(m.groups[10].selection.entries,2)')
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'selection_inconsistent'))
        self.assertEqual(self.ev('m.bufferedCount'),3)
        self.assertTrue(self.ev('m.groups[10].units[101] ~= nil'))

    def test_sparse_selection_fails_closed(self):
        self.runlua('first(); token=m:ReserveSelection(10); m.groups[10].selection.entries[2]=nil')
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'selection_inconsistent'))
        self.assertEqual(self.ev('m.bufferedCount'),3)

    def test_corruption_in_surplus_candidate_also_prevents_commit(self):
        self.runlua("first(); produce(10,104,'tank'); token=m:ReserveSelection(10); m.groups[10].units[104]=nil")
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'selection_inconsistent'))
        self.assertEqual(self.ev('m.bufferedCount'),4)
        self.assertTrue(self.ev('m.groups[10].units[101] ~= nil'))

    def test_missing_buffer_entry_stops_without_partial_consumption(self):
        self.runlua('first(); token=m:ReserveSelection(10); table.remove(m.groups[10].buffer,2)')
        self.assertEqual(self.ev('m:CommitSelection(10,token)'),(False,'selection_inconsistent'))
        self.assertEqual(self.ev('m.bufferedCount'),3)
        self.assertTrue(self.ev('m.groups[10].units[101] ~= nil'))

if __name__ == '__main__': unittest.main()
