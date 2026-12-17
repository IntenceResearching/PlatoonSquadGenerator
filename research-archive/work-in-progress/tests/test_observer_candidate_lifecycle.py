"""Candidate loss notifications on mock objects, not a FAF lifecycle test."""
import unittest
import test_squad_observer as fixture


class CandidateLifecycleTests(unittest.TestCase):
    setUp = fixture.ObserverTests.setUp
    ev = fixture.ObserverTests.ev
    runlua = fixture.ObserverTests.runlua
    def collect(self):
        self.runlua("a=unit(100,1); b=unit(101,1); start(root,a); finish(root,a); start(root,b); finish(root,b)")

    def test_loss_events_remove_only_lost_candidate(self):
        for event in ('OnKilled', 'OnCaptured', 'OnGiven'):
            with self.subTest(event=event):
                self.setUp()
                self.collect()
                self.runlua("a.Dead=true; a.army=2; a.callbacks['%s'](a)" % event)
                self.assertIsNone(self.ev('core.groups[10].units[100]'))
                self.assertIsNotNone(self.ev('core.groups[10].units[101]'))
                self.assertEqual(self.ev('core.bufferedCount'), 1)
                self.assertEqual(self.ev('core.groups[10].state'), 'COLLECTING')

    def test_loss_invalidates_selection_and_replacement_completes(self):
        self.collect()
        self.runlua("token=core:ReserveSelection(10); assert(token); a.callbacks.OnKilled(a)")
        self.assertIsNone(self.ev('core.groups[10].selection'))
        self.runlua("c=unit(102,1); start(assistant,c); finish(assistant,c)")
        ids, _ = self.ev('core:Preview(10)')
        self.assertEqual(list(ids.values()), [101, 102])

    def test_multiple_loss_callbacks_are_idempotent(self):
        self.collect()
        self.runlua('a.callbacks.OnCaptured(a); a.callbacks.OnGiven(a); a.callbacks.OnKilled(a)')
        self.assertEqual(self.ev('core.bufferedCount'), 1)
        self.assertFalse(self.ev('obs.invalid'))

    def test_late_loss_after_commit_does_not_cancel_next_selection(self):
        self.collect()
        self.runlua('''
          token=core:ReserveSelection(10); assert(core:CommitSelection(10,token))
          c=unit(102,1); d=unit(103,1)
          start(root,c); finish(root,c); start(root,d); finish(root,d)
          nextToken=core:ReserveSelection(10); assert(nextToken)
          a.callbacks.OnKilled(a)
          assert(core:CommitSelection(10,nextToken))
        ''')
        self.assertEqual(self.ev('core.bufferedCount'), 0)

    def test_callback_object_mismatch_fails_closed(self):
        self.collect()
        self.runlua('a.callbacks.OnKilled(unit(100,1))')
        self.assertTrue(self.ev('obs.invalid'))
        self.assertEqual(self.ev('core.invalid'), 'candidate_callback_ambiguous')

    def test_partial_registration_error_makes_callbacks_inert(self):
        self.runlua('''
          a=unit(100,1)
          function a:AddUnitCallback(fn,name)
            if name=='OnCaptured' then error('registration failed') end
            self.callbacks[name]=fn
          end
          start(root,a); finish(root,a)
        ''')
        self.assertTrue(self.ev('obs.invalid'))
        self.runlua('a.callbacks.OnKilled(a)')
        self.assertEqual(self.ev('core.bufferedCount'), 1)

    def test_core_removal_exception_is_contained(self):
        self.collect()
        self.runlua("core.RemoveUnit=function() error('failed') end; a.callbacks.OnKilled(a)")
        self.assertEqual(self.ev('core.invalid'), 'candidate_callback_error')

    def test_other_group_selection_is_not_cancelled(self):
        self.collect()
        self.runlua('''
          other=unit(20,1,'factory'); assert(obs:Configure(other,1,{{blueprint='tank',count=1}}))
          c=unit(200,1); start(other,c); finish(other,c)
          token=core:ReserveSelection(20); assert(token)
          a.callbacks.OnGiven(a)
          assert(core:CommitSelection(20,token))
        ''')

    def test_outside_template_does_not_register_candidate_callbacks(self):
        self.runlua("a=unit(100,1,'other'); start(root,a); finish(root,a)")
        self.assertIsNone(self.ev('a.callbacks.OnKilled'))

