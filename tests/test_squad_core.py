"""Pure Lua model tests; these do not execute FAF, hooks, UI or Issue commands."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

SOURCE = (Path(__file__).resolve().parents[1] / 'mods/legacy/SquadAssembly/lua/squad_core.lua').read_text()

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().Core = self.lua.execute(SOURCE)
        self.lua.execute('''
          model = assert(Core.New({maxTrackedUnits=1000,maxBufferedUnits=1000}))
          assert(model:Configure(10,1,{{blueprint='tank',count=2},{blueprint='arty',count=1}}))
          assert(model:BindFactory(10,11,1))
          function produce(factory, id, bp)
            local ok, err = model:OnStart(factory,id,1,bp,true); assert(ok,err)
            return model:OnBuilt(factory,id,1,bp,1,true)
          end
        ''')
    def runlua(self, s): return self.lua.execute(s)
    def ids(self, expr):
        values, status = self.lua.eval(expr)
        return (list(values.values()) if values is not None else None, status)

    def test_template_reading_and_caller_confirmation(self):
        self.runlua("q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='arty'},{commandType=7,blueprintId='tank'}}; t,why=Core.CandidateFromQueue(q)")
        self.assertEqual(self.lua.globals().why, 'candidate_requires_confirmation')
        self.assertEqual(self.lua.eval('t[1].blueprint'), 'tank')
        self.assertEqual(self.lua.eval('t[1].count'), 2)
        self.assertEqual(self.lua.eval('t[2].count'), 1)

    def test_template_rejects_unknown_empty_and_sparse(self):
        self.assertEqual(self.lua.eval('select(2,Core.CandidateFromQueue({}))'), 'queue_empty')
        self.assertEqual(self.lua.eval("select(2,Core.CandidateFromQueue({{commandType=15,blueprintId='tank'}}))"), 'unsupported_queue_entry')
        self.assertEqual(self.lua.eval("select(2,Core.CandidateFromQueue({{commandType=7}}))"), 'unsupported_queue_entry')
        self.assertNotEqual(self.lua.eval("select(2,Core.CandidateFromQueue({[1]={commandType=7,blueprintId='tank'},[3]={commandType=7,blueprintId='tank'}}))"), 'candidate_requires_confirmation')

    def test_template_copied_and_duplicates_rejected(self):
        self.runlua("spec={{blueprint='tank',count=2}}; assert(model:Configure(20,1,spec)); spec[1].count=99")
        self.assertEqual(self.lua.eval('model.groups[20].required.tank'), 2)
        self.assertEqual(self.lua.eval("select(2,model:Configure(30,1,{{blueprint='a',count=1},{blueprint='a',count=2}}))"), 'invalid_template')
        self.assertEqual(self.lua.eval("select(2,model:Configure(30,1,{[1]={blueprint='a',count=1},[3]={blueprint='b',count=1}}))"), 'invalid_configuration')

    def test_collect_exact_types_from_main_and_assistant(self):
        self.runlua("assert(produce(10,101,'tank')); assert(produce(11,102,'tank')); assert(produce(11,103,'arty'))")
        self.assertEqual(self.ids('model:Preview(10)'), ([101, 102, 103], 'composition_only_not_ready'))

    def test_unassigned_factory_and_other_group_not_selected(self):
        self.runlua("assert(model:Configure(20,1,{{blueprint='tank',count=1}})); assert(model:OnStart(20,201,1,'tank',true)); assert(model:OnBuilt(20,201,1,'tank',1,true))")
        self.assertEqual(self.lua.eval("select(2,model:OnStart(99,999,1,'tank',true))"), 'factory_not_bound')
        self.assertEqual(self.ids('model:Preview(10)'), (None, 'composition_incomplete'))
        self.assertEqual(self.ids('model:Preview(20)'), ([201], 'composition_only_not_ready'))

    def test_unknown_origin_stops_not_guesses(self):
        self.assertEqual(self.lua.eval("select(2,model:OnStart(11,101,1,'tank',false))"), 'origin_unknown')
        self.assertEqual(self.lua.eval('model.groups[10].state'), 'SUSPENDED')
        self.assertEqual(self.ids('model:Preview(10)'), (None, 'group_unavailable'))

    def test_built_without_observed_start_suspends(self):
        self.assertEqual(self.lua.eval("select(2,model:OnBuilt(11,101,1,'tank',1,true))"), 'origin_unknown')
        self.assertEqual(self.lua.eval('model.groups[10].reason'), 'origin_unknown')

    def test_late_duplicate_is_not_reused(self):
        self.runlua("assert(produce(10,101,'tank'))")
        self.assertEqual(self.lua.eval("select(2,model:OnBuilt(10,101,1,'tank',1,true))"), 'origin_unknown')
        self.assertEqual(self.lua.eval('model.groups[10].state'), 'SUSPENDED')

    def test_duplicate_start_and_possible_id_reuse_fail_closed(self):
        self.runlua("assert(produce(10,101,'tank'))")
        self.assertEqual(self.lua.eval("select(2,model:OnStart(10,101,1,'tank',true))"), 'identity_ambiguous')
        self.assertEqual(self.lua.eval('model.groups[10].reason'), 'identity_ambiguous')

    def test_wrong_owner_builder_or_type_suspends(self):
        self.runlua("assert(model:OnStart(10,101,1,'tank',true))")
        self.assertEqual(self.lua.eval("select(2,model:OnBuilt(11,101,1,'tank',1,true))"), 'origin_unknown')
        self.assertEqual(self.lua.eval('model.groups[10].state'), 'SUSPENDED')

    def test_wrong_group_built_suspends_other_even_if_origin_already_suspended(self):
        self.runlua("assert(model:Configure(20,1,{{blueprint='tank',count=1}})); assert(model:OnStart(10,101,1,'tank',true)); assert(model:InvalidateGroup(10,'earlier_problem'))")
        self.assertEqual(self.lua.eval("select(2,model:OnBuilt(20,101,1,'tank',1,true))"), 'origin_unknown')
        self.assertEqual(self.lua.eval('model.groups[10].reason'), 'earlier_problem')
        self.assertEqual(self.lua.eval('model.groups[20].reason'), 'origin_unknown')

    def test_reassigning_assistant_suspends_both_groups(self):
        self.runlua("assert(model:Configure(20,1,{{blueprint='tank',count=1}})); assert(model:OnStart(11,101,1,'tank',true))")
        self.assertEqual(self.lua.eval('select(2,model:BindFactory(20,11,1))'), 'factory_reassigned')
        self.assertEqual(self.lua.eval('model.groups[10].state'), 'SUSPENDED')
        self.assertEqual(self.lua.eval('model.groups[20].state'), 'SUSPENDED')
        self.assertEqual(self.lua.eval('model.bindings[11].root'), 10)

    def test_incomplete_and_unexpected_units_never_complete_composition(self):
        self.runlua("assert(model:OnStart(10,101,1,'tank',true)); assert(model:OnBuilt(10,101,1,'tank',0.5,true)); assert(produce(10,102,'other'))")
        self.assertEqual(self.ids('model:Preview(10)'), (None, 'composition_incomplete'))
        self.assertEqual(self.lua.eval('model.bufferedCount'), 0)

    def test_missing_fraction_is_unknown_not_cancelled(self):
        self.runlua("assert(model:OnStart(10,101,1,'tank',true))")
        self.assertEqual(self.lua.eval("select(2,model:OnBuilt(10,101,1,'tank',nil,true))"), 'completion_unknown')
        self.assertEqual(self.lua.eval('model.groups[10].state'), 'SUSPENDED')

    def test_buffer_order_and_explicit_removal(self):
        self.runlua("assert(produce(10,101,'tank')); assert(produce(11,102,'tank')); assert(produce(10,103,'tank')); assert(produce(10,104,'arty'))")
        self.assertEqual(self.ids('model:Preview(10)'), ([101, 102, 104], 'composition_only_not_ready'))
        self.runlua('assert(model:RemoveUnit(10,101))')
        self.assertEqual(self.ids('model:Preview(10)'), ([102, 103, 104], 'composition_only_not_ready'))
        self.assertEqual(self.lua.eval('model.bufferedCount'), 3)
        self.assertEqual(self.lua.eval('table.getn(model.groups[10].buffer)'), 3)

    def test_memory_budget_stops_all_groups(self):
        self.runlua("m=assert(Core.New({maxTrackedUnits=2,maxBufferedUnits=1})); assert(m:Configure(1,1,{{blueprint='a',count=1}})); assert(m:Configure(2,1,{{blueprint='b',count=1}})); assert(m:OnStart(1,11,1,'a',true)); assert(m:OnBuilt(1,11,1,'a',1,true)); assert(m:OnStart(2,12,1,'b',true))")
        self.assertEqual(self.lua.eval("select(2,m:OnBuilt(2,12,1,'b',1,true))"), 'buffer_budget_exceeded')
        self.assertEqual(self.lua.eval('m.groups[1].state'), 'SUSPENDED')
        self.assertEqual(self.lua.eval('m.groups[2].state'), 'SUSPENDED')
        self.assertEqual(self.lua.eval('select(2,m:Preview(1))'), 'observation_invalid')

    def test_more_than_100_factories_can_bind(self):
        self.runlua('for i=1000,1200 do assert(model:BindFactory(10,i,1)) end')
        self.assertEqual(self.lua.eval('model.bindings[1200].root'), 10)

    def test_unknown_guard_chain_invalidates_without_guessing(self):
        self.runlua("assert(model:InvalidateGroup(10,'guard_changed'))")
        self.assertEqual(self.lua.eval("select(2,model:OnStart(10,101,1,'tank',true))"), 'group_suspended')
        self.assertEqual(self.lua.eval('model.groups[10].reason'), 'guard_changed')

    def test_no_issue_commands_or_runtime_hooks(self):
        self.assertNotIn('IssueMove(', SOURCE)
        self.assertNotIn('IssueForm', SOURCE)
        self.assertNotIn('IssueClear', SOURCE)
        self.assertNotIn('ForkThread', SOURCE)

if __name__ == '__main__': unittest.main()
