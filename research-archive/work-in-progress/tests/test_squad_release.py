"""Manual release bookkeeping only; no engine order or atomicity is implied."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

SOURCE=(Path(__file__).resolve().parents[1]/'mods/legacy/SquadAssembly/lua/squad_core.lua').read_text()

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().Core=self.lua.execute(SOURCE)
        self.lua.execute('''
          m=assert(Core.New({maxTrackedUnits=100,maxBufferedUnits=100}))
          assert(m:Configure(10,1,{{blueprint='tank',count=2},{blueprint='arty',count=1}}))
          assert(m:BindFactory(10,11,1))
          function produce(factory,id,bp)
            assert(m:OnStart(factory,id,1,bp,true)); assert(m:OnBuilt(factory,id,1,bp,1,true))
          end
          function first() produce(10,101,'tank'); produce(11,102,'tank'); produce(10,103,'arty') end
        ''')
    def runlua(self,s): return self.lua.execute(s)
    def ev(self,s): return self.lua.eval(s)

    def test_withdraw_one_waits_for_replacement(self):
        self.runlua('first(); selection=m:ReserveSelection(10); token,ids,why=m:PrepareRelease(10,{101})')
        self.assertEqual(self.ev('why'),'release_prepared_model_only');self.assertEqual(list(self.lua.globals().ids.values()),[101])
        self.assertEqual(self.ev('m:CommitSelection(10,selection)'),(False,'selection_stale'))
        self.assertEqual(self.ev('m:CommitRelease(10,token)'),(True,'released_model_only_no_orders'))
        self.assertEqual(self.ev('m.bufferedCount'),2)
        self.assertEqual(self.ev('select(2,m:Preview(10))'),'composition_incomplete')
        self.runlua("produce(11,104,'tank'); nextToken,nextIds=m:ReserveSelection(10)")
        self.assertEqual(list(self.lua.globals().nextIds.values()),[102,103,104])
        self.assertEqual(self.ev('m:CommitRelease(10,token)'),(False,'release_stale'))
        self.assertEqual(self.ev("select(2,m:OnStart(10,101,1,'tank',true))"),'identity_ambiguous')

    def test_withdraw_multiple_only_specified_entries(self):
        self.runlua('first(); t,ids=m:PrepareRelease(10,{101,103}); ids[1]=102')
        self.assertEqual(self.ev('m:CommitRelease(10,t)'),(True,'released_model_only_no_orders'))
        self.assertEqual(self.ev('m.bufferedCount'),1)
        self.assertIsNotNone(self.ev('m.groups[10].units[102]'))
        self.assertIsNone(self.ev('m.groups[10].units[101]'))
        self.assertIsNone(self.ev('m.groups[10].units[103]'))

    def test_invalid_or_mixed_selection_is_not_partially_removed(self):
        self.runlua("first(); assert(m:Configure(20,1,{{blueprint='tank',count=1}})); produce(20,201,'tank'); selection=m:ReserveSelection(10)")
        self.assertEqual(self.ev('select(3,m:PrepareRelease(10,{101,201}))'),'unit_not_in_group')
        self.assertEqual(self.ev('m.bufferedCount'),4)
        self.assertIsNotNone(self.ev('m.groups[10].units[101]'))
        self.assertIsNotNone(self.ev('m.groups[20].units[201]'))
        self.assertEqual(self.ev('m:CommitSelection(10,selection)'),(False,'selection_stale'))
        for ids in ['{}','{101,101}','{[1]=101,[3]=102}',"{101,''}"]:
            self.assertEqual(self.ev('select(3,m:PrepareRelease(10,'+ids+'))'),'invalid_selection')

    def test_release_cancel_preserves_all_candidates(self):
        self.runlua('first(); t=m:PrepareRelease(10,{101})')
        self.assertEqual(self.ev('m:CancelRelease(10,t)'),(True,'release_cancelled_no_orders'))
        self.assertEqual(self.ev('m:CommitRelease(10,t)'),(False,'release_stale'))
        self.runlua('t2,ids=m:ReserveSelection(10)')
        self.assertEqual(list(self.lua.globals().ids.values()),[101,102,103])

    def test_event_between_preparation_and_commit_makes_token_stale(self):
        self.runlua("first(); t=m:PrepareRelease(10,{101}); assert(m:OnStart(10,104,1,'tank',true))")
        self.assertEqual(self.ev('m:CommitRelease(10,t)'),(False,'release_stale'))
        self.assertEqual(self.ev('m.bufferedCount'),3)
        self.assertIsNotNone(self.ev('m.groups[10].units[101]'))

    def test_other_group_events_do_not_change_plan(self):
        self.runlua("first(); t=m:PrepareRelease(10,{101}); assert(m:Configure(20,1,{{blueprint='tank',count=1}})); produce(20,201,'tank')")
        self.assertEqual(self.ev('m:CommitRelease(10,t)'),(True,'released_model_only_no_orders'))
        self.assertIsNotNone(self.ev('m.groups[20].units[201]'))

    def test_suspended_or_invalid_group_cannot_release(self):
        self.runlua("first(); t=m:PrepareRelease(10,{101}); assert(m:InvalidateGroup(10,'guard_changed'))")
        self.assertEqual(self.ev('m:CommitRelease(10,t)'),(False,'group_unavailable'))
        self.assertEqual(self.ev('m.bufferedCount'),3)
        self.runlua("assert(m:InvalidateObservation('lost_events'))")
        self.assertEqual(self.ev('m:CommitRelease(10,t)'),(False,'observation_invalid'))

    def test_corrupt_selection_or_buffer_stops_before_mutation(self):
        self.runlua('first(); t=m:PrepareRelease(10,{101,102}); m.groups[10].units[102]=nil')
        self.assertEqual(self.ev('m:CommitRelease(10,t)'),(False,'release_inconsistent'))
        self.assertEqual(self.ev('m.groups[10].state'),'SUSPENDED')
        self.assertEqual(self.ev('m.bufferedCount'),3)
        self.assertIsNotNone(self.ev('m.groups[10].units[101]'))

    def test_corruption_in_unselected_buffer_also_prevents_release(self):
        self.runlua('first(); t=m:PrepareRelease(10,{101}); m.groups[10].units[103]=nil')
        self.assertEqual(self.ev('m:CommitRelease(10,t)'),(False,'release_inconsistent'))
        self.assertEqual(self.ev('m.bufferedCount'),3)
        self.assertIsNotNone(self.ev('m.groups[10].units[101]'))

    def test_paused_group_can_prepare_release_but_changing_pause_stales_it(self):
        self.runlua('first(); assert(m:Pause(10)); t=m:PrepareRelease(10,{101})')
        self.assertEqual(self.ev('m:CommitRelease(10,t)'),(True,'released_model_only_no_orders'))
        self.runlua('t2=m:PrepareRelease(10,{102}); assert(m:Resume(10))')
        self.assertEqual(self.ev('m:CommitRelease(10,t2)'),(False,'release_stale'))

    def test_new_plan_cancels_old_without_changing_buffer(self):
        self.runlua('first(); a=m:PrepareRelease(10,{101}); b=m:PrepareRelease(10,{102})')
        self.assertEqual(self.ev('m:CommitRelease(10,a)'),(False,'release_stale'))
        self.assertEqual(self.ev('m:CommitRelease(10,b)'),(True,'released_model_only_no_orders'))
        self.assertEqual(self.ev('m.bufferedCount'),2)

if __name__=='__main__': unittest.main()
