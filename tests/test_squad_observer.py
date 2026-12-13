"""Mock callback bridge tests; not evidence of real FAF lifecycle or MP safety."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]

class ObserverTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().Core = self.lua.execute((ROOT / 'mods/legacy/SquadAssembly/lua/squad_core.lua').read_text())
        self.lua.globals().Observer = self.lua.execute((ROOT / 'mods/legacy/SquadAssembly/lua/observer.lua').read_text())
        self.lua.execute('''
            function unit(id, owner, bp)
                local u = {id=id, army=owner, bp=bp or 'tank', callbacks={}, guard=nil, fraction=1}
                function u:GetEntityId() return self.id end
                function u:GetArmy() return self.army end
                function u:GetBlueprint() return {BlueprintId=self.bp} end
                function u:GetGuardedUnit() return self.guard end
                function u:GetFractionComplete() return self.fraction end
                function u:AddOnStartBuildCallback(fn) self.callbacks.start=fn end
                function u:AddOnUnitBuiltCallback(fn, cat) assert(cat == 'all'); self.callbacks.built=fn end
                function u:AddUnitCallback(fn, name) self.callbacks[name]=fn end
                return u
            end
            core=assert(Core.New({maxTrackedUnits=1000,maxBufferedUnits=1000}))
            obs=assert(Observer.New(core, 'all'))
            root=unit(10,1,'factory'); assistant=unit(11,1,'factory'); assistant.guard=root
            assert(obs:Configure(root,1,{{blueprint='tank',count=2}}))
            assert(obs:Bind(10,assistant))
            function start(factory, built) factory.callbacks.start(factory,built) end
            function finish(factory, built) factory.callbacks.built(factory,built) end
        ''')
    def ev(self, source): return self.lua.eval(source)
    def runlua(self, source): return self.lua.execute(source)

    def test_completion_notification_is_only_for_accepted_candidates(self):
        self.runlua("""
          got={}; c=assert(Core.New({maxTrackedUnits=10,maxBufferedUnits=10}))
          o=assert(Observer.New(c,'all',function(root,id,obj,bp) table.insert(got,{root,id,obj,bp}) end))
          f=unit(30,1,'factory'); assert(o:Configure(f,1,{{blueprint='tank',count=1}}))
          a=unit(301,1,'tank'); b=unit(302,1,'other')
          start(f,a); finish(f,a); start(f,b); finish(f,b)
        """)
        self.assertEqual(self.ev('table.getn(got)'),1)
        self.assertEqual(self.ev('got[1][1]'),30)
        self.assertEqual(self.ev('got[1][2]'),301)
        self.assertTrue(self.ev('rawequal(got[1][3],a)'))
        self.assertEqual(self.ev('got[1][4]'),'tank')

    def test_notification_exception_invalidates_entire_observation(self):
        self.runlua("""
          c=assert(Core.New({maxTrackedUnits=10,maxBufferedUnits=10}))
          o=assert(Observer.New(c,'all',function() error('failed') end))
          f=unit(30,1,'factory'); assert(o:Configure(f,1,{{blueprint='tank',count=1}}))
          a=unit(301,1,'tank'); start(f,a); finish(f,a)
        """)
        self.assertTrue(self.ev('o.invalid'))
        self.assertEqual(self.ev('c.invalid'),'callback_error')
        self.assertEqual(self.ev('c.groups[30].state'),'SUSPENDED')

    def test_notification_requires_function(self):
        self.assertEqual(self.ev("Observer.New(core,'all','not a callback')"),(None,'invalid_arguments'))

    def test_callbacks_pair_only_registered_builders(self):
        self.runlua("a=unit(100,1); b=unit(101,1); start(root,a); start(assistant,b); finish(root,a); finish(assistant,b)")
        ids, status = self.ev('core:Preview(10)')
        self.assertEqual(list(ids.values()), [100,101])
        self.assertEqual(status, 'composition_only_not_ready')
        self.assertEqual(self.ev('obs:Audit(10)'), (True, 'snapshot_only'))

    def test_string_ids_like_observed_faf_callbacks_stay_in_separate_groups(self):
        # Synthetic objects with the decimal-string ID shape seen in game;
        # no real game log or native objects are embedded in the test.
        self.runlua("""          c2=assert(Core.New({maxTrackedUnits=50,maxBufferedUnits=50}))
          o2=assert(Observer.New(c2,'all'))
          r1=unit('10',1,'factory'); a1=unit('11',1,'factory'); a1.guard=r1
          r2=unit('20',1,'factory'); a2=unit('21',1,'factory'); a2.guard=r2
          assert(o2:Configure(r1,1,{{blueprint='tank',count=2}})); assert(o2:Bind('10',a1))
          assert(o2:Configure(r2,1,{{blueprint='tank',count=1}})); assert(o2:Bind('20',a2))
          u1=unit('101',1); u2=unit('102',1); u3=unit('103',1)
          start(r1,u1); start(a1,u2); start(a2,u3)
          finish(a2,u3); finish(r1,u1); finish(a1,u2)
        """)
        first, first_status = self.ev("c2:Preview('10')")
        second, second_status = self.ev("c2:Preview('20')")
        self.assertEqual(list(first.values()), ['101','102'])
        self.assertEqual(list(second.values()), ['103'])
        self.assertEqual(first_status, 'composition_only_not_ready')
        self.assertEqual(second_status, 'composition_only_not_ready')

    def test_assistant_transfer_is_detected_when_next_event_arrives(self):
        self.runlua("""          other=unit(20,1); assert(obs:Configure(other,1,{{blueprint='tank',count=1}}))
          a=unit(100,1); start(assistant,a); assistant.guard=other; finish(assistant,a)
        """)
        self.assertEqual(self.ev('core.groups[10].reason'), 'factory_or_guard_changed')
        self.assertIsNone(self.ev('core.groups[20].units[100]'))

    def test_callback_change_cancels_model_reservation(self):
        self.runlua("""          a=unit(100,1); b=unit(101,1); start(root,a); finish(root,a)
          start(assistant,b); finish(assistant,b); token=core:ReserveSelection(10)
          c=unit(102,1); start(root,c)
        """)
        self.assertEqual(self.ev('core:CommitSelection(10,token)'), (False,'selection_stale'))
        self.assertEqual(self.ev('core.bufferedCount'), 2)

    def test_guard_change_blocks_model_reservation_commit(self):
        self.runlua("""          a=unit(100,1); b=unit(101,1); start(root,a); finish(root,a)
          start(assistant,b); finish(assistant,b); token=core:ReserveSelection(10)
          assistant.guard=unit(20,1); assert(not obs:Audit(10))
        """)
        self.assertEqual(self.ev('core:CommitSelection(10,token)'), (False,'group_unavailable'))
        self.assertEqual(self.ev('core.bufferedCount'), 2)

    def test_candidate_to_observed_group_uses_fixed_counts_and_bound_factories(self):
        # Synthetic scenario shaped like the paused snapshot in game_28259895.
        # It is not a replay, proof of a complete native queue, or a game test.
        self.runlua("""          c2=assert(Core.New({maxTrackedUnits=50,maxBufferedUnits=50}))
          o2=assert(Observer.New(c2,'all'))
          main=unit('10',1,'factory'); helper=unit('13',1,'factory'); helper.guard=main
          q={{commandType=7,blueprintId='uel0105'},{commandType=7,blueprintId='uel0101'},{commandType=7,blueprintId='uel0101'}}
          candidate=assert(Core.CandidateFromQueue(q)); assert(o2:Configure(main,1,candidate)); assert(o2:Bind('10',helper))
          -- A later queue edit does not silently revise the confirmed template.
          q[4]={commandType=7,blueprintId='uel0201'}
          scout1=unit('101',1,'uel0101'); scout2=unit('102',1,'uel0101'); eng=unit('103',1,'uel0105')
          start(main,scout1); finish(main,scout1); start(helper,eng); finish(helper,eng)
          start(helper,scout2); finish(helper,scout2)
          token,ids,status=c2:ReserveSelection('10')
        """)
        self.assertEqual(list(self.lua.globals().ids.values()), ['101','103','102'])
        self.assertEqual(self.lua.globals().status,'reserved_model_only')
        self.assertIsNone(self.ev("c2.groups['10'].required['uel0201']"))
        self.assertEqual(self.ev("c2:CommitSelection('10',token)"),(True,'committed_model_only_no_orders'))

    def test_other_guard_rejected_without_enrollment(self):
        self.runlua('other=unit(20,1); outsider=unit(21,1); outsider.guard=other')
        self.assertEqual(self.ev('obs:Bind(10,outsider)'), (False, 'guard_not_verified'))
        self.assertIsNone(self.ev('core.bindings[21]'))

    def test_changed_guard_suspends_before_collecting(self):
        self.runlua('a=unit(100,1); start(assistant,a); assistant.guard=unit(20,1); finish(assistant,a)')
        self.assertEqual(self.ev('core.groups[10].reason'), 'factory_or_guard_changed')
        self.assertEqual(self.ev('core:Preview(10)'), (None, 'group_unavailable'))

    def test_changed_owner_or_dead_factory_suspend(self):
        self.runlua('assistant.army=2')
        self.assertEqual(self.ev('obs:Audit(10)'), (False, 'factory_or_guard_changed'))
        self.assertEqual(self.ev('core.groups[10].state'), 'SUSPENDED')

    def test_different_object_with_same_id_suspends(self):
        self.runlua('a=unit(100,1); b=unit(100,1); start(root,a); finish(root,b)')
        self.assertEqual(self.ev('core.groups[10].reason'), 'unit_identity_unknown')

    def test_completion_without_start_suspends(self):
        self.runlua('finish(root,unit(100,1))')
        self.assertEqual(self.ev('core.groups[10].reason'), 'unit_identity_unknown')

    def test_cross_group_ambiguous_identity_suspends_both(self):
        self.runlua("other=unit(20,1); assert(obs:Configure(other,1,{{blueprint='tank',count=1}})); start(root,unit(100,1)); finish(other,unit(100,1))")
        self.assertEqual(self.ev('core.groups[10].state'), 'SUSPENDED')
        self.assertEqual(self.ev('core.groups[20].state'), 'SUSPENDED')

    def test_invalid_callback_object_invalidates_all(self):
        self.runlua('root.callbacks.start(unit(10,1),unit(100,1))')
        self.assertEqual(self.ev('core.invalid'), 'callback_factory_ambiguous')
        self.assertEqual(self.ev('core:Preview(10)'), (None, 'observation_invalid'))

    def test_partial_registration_failure_invalidates_observation(self):
        self.runlua("other=unit(20,1); function other:AddOnUnitBuiltCallback() error('boom') end")
        self.assertEqual(self.ev("obs:Configure(other,1,{{blueprint='tank',count=1}})"), (False, 'configure_error'))
        self.assertEqual(self.ev('core.invalid'), 'configure_error')
        self.runlua('other.callbacks.start(other,unit(100,1))')
        self.assertIsNone(self.ev('core.starts[100]'))

    def test_bad_getter_fails_closed_and_does_not_escape_callback(self):
        self.runlua("a=unit(100,1); function a:GetBlueprint() error('bad') end; start(root,a)")
        self.assertEqual(self.ev('core.invalid'), 'callback_error')

    def test_factory_removal_and_build_failure_suspend(self):
        self.runlua("assistant.callbacks.OnFailedToBuild(assistant)")
        self.assertEqual(self.ev('core.groups[10].reason'), 'build_failed')

    def test_more_than_100_direct_assistants(self):
        self.runlua('for i=1000,1100 do local f=unit(i,1); f.guard=root; assert(obs:Bind(10,f)) end')
        self.assertEqual(self.ev('core.bindings[1100].root'), 10)

    def test_no_orders(self):
        source = (ROOT / 'mods/legacy/SquadAssembly/lua/observer.lua').read_text()
        for value in ['IssueMove(', 'IssueForm', 'IssueClear', 'ForkThread', 'GetUnitsAroundPoint']:
            self.assertNotIn(value, source)

if __name__ == '__main__': unittest.main()
