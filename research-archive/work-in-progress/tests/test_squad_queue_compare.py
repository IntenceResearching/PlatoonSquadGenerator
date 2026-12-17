"""Snapshot count comparisons only; not proof of complete or unchanged FAF queue."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

SOURCE=(Path(__file__).resolve().parents[1]/'mods/legacy/SquadAssembly/lua/squad_core.lua').read_text()

class QueueComparisonTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().Core=self.lua.execute(SOURCE)
        # Synthetic entries reproduce the types/counts visible in a sanitized
        # sample, not an assertion about the player's UI or intended order.
        self.lua.execute('''
          t={{blueprint='uel0101',count=2},{blueprint='uel0105',count=1}}
          q1={{commandType=7,blueprintId='uel0105'}, {commandType=7,blueprintId='uel0101'}, {commandType=7,blueprintId='uel0101'}}
          q2={{commandType=7,blueprintId='uel0101'}, {commandType=7,blueprintId='uel0101'}, {commandType=7,blueprintId='uel0105'}}
          q3={{commandType=7,blueprintId='uel0101'}, {commandType=7,blueprintId='uel0201'}, {commandType=7,blueprintId='uel0101'}, {commandType=7,blueprintId='uel0104'}, {commandType=7,blueprintId='uel0105'}}
        ''')
    def ev(self,s):return self.lua.eval(s)
    def test_rotated_repeat_snapshot_counts_match_without_proving_identity(self):
        self.assertEqual(self.ev('Core.CompareQueueCandidate(t,q1)'),(True,'same_counts_not_proof'))
        self.assertEqual(self.ev('Core.CompareQueueCandidate(t,q2)'),(True,'same_counts_not_proof'))
    def test_changed_counts_are_observations_not_edit_proof(self):
        self.assertEqual(self.ev('Core.CompareQueueCandidate(t,q3)'),(False,'different_counts_not_proof'))
        self.assertEqual(self.ev("Core.CompareQueueCandidate(t,{{commandType=7,blueprintId='uel0105'}})"),(False,'different_counts_not_proof'))
    def test_empty_malformed_and_guard_entries_are_unknown(self):
        self.assertEqual(self.ev('Core.CompareQueueCandidate(t,{})'),(None,'queue_empty'))
        self.assertEqual(self.ev('Core.CompareQueueCandidate(t,nil)'),(None,'queue_unavailable'))
        self.assertEqual(self.ev("Core.CompareQueueCandidate(t,{{commandType=15,blueprintId='ueb0101'}})"),(None,'unsupported_queue_entry'))
        self.assertEqual(self.ev("Core.CompareQueueCandidate(t,{[1]={commandType=7,blueprintId='x'},[3]={commandType=7,blueprintId='x'}})"),(None,'unsupported_queue_shape'))
    def test_bad_template_and_same_size_different_composition(self):
        self.assertEqual(self.ev('Core.CompareQueueCandidate({},q1)'),(None,'invalid_template'))
        self.assertEqual(self.ev("Core.CompareQueueCandidate(t,{{commandType=7,blueprintId='x'},{commandType=7,blueprintId='y'},{commandType=7,blueprintId='y'}})"),(False,'different_counts_not_proof'))
    def test_no_mutations_and_new_candidate_can_be_reused(self):
        self.assertEqual(self.ev('Core.CompareQueueCandidate(t,q1)'),(True,'same_counts_not_proof'))
        self.assertEqual(self.ev('t[1].count'),2)
        self.assertEqual(self.ev('q1[1].blueprintId'),'uel0105')
        self.assertEqual(self.ev("select(2,Core.CandidateFromQueue(q1))"),'candidate_requires_confirmation')

if __name__=='__main__':unittest.main()
