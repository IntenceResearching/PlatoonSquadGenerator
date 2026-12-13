"""Bookkeeping pause and template change tests. No gameplay commands are issued."""
import unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime

SOURCE = (Path(__file__).resolve().parents[1] / 'mods/legacy/SquadAssembly/lua/squad_core.lua').read_text()

class PauseAndTemplateTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().Core = self.lua.execute(SOURCE)
        self.lua.execute('''
          m=assert(Core.New({maxTrackedUnits=50,maxBufferedUnits=50}))
          assert(m:Configure(10,1,{{blueprint='tank',count=1}}))
          assert(m:BindFactory(10,11,1))
          function produce(factory,id,bp)
            assert(m:OnStart(factory,id,1,bp,true))
            assert(m:OnBuilt(factory,id,1,bp,1,true))
          end
        ''')
    def runlua(self, source): return self.lua.execute(source)
    def ev(self, source): return self.lua.eval(source)

    def test_pause_invalidates_reservation_and_resume_recollects_same_units(self):
        self.runlua("produce(10,101,'tank'); token,ids=m:ReserveSelection(10)")
        self.assertEqual(self.ev('m:Pause(10)'), (True,'paused_model_only'))
        self.assertEqual(self.ev('m:CommitSelection(10,token)'), (False,'group_paused'))
        self.assertEqual(self.ev('select(3,m:ReserveSelection(10))'), 'group_paused')
        self.assertEqual(self.ev('m:Resume(10)'), (True,'resumed_model_only'))
        self.assertEqual(self.ev('m:CommitSelection(10,token)'), (False,'selection_stale'))
        self.runlua('newToken,newIds=m:ReserveSelection(10)')
        self.assertEqual(list(self.lua.globals().newIds.values()), [101])

    def test_paused_group_still_tracks_callback_events(self):
        self.runlua("assert(m:Pause(10)); produce(11,101,'tank')")
        self.assertEqual(self.ev('m.bufferedCount'),1)
        self.assertEqual(self.ev('select(3,m:ReserveSelection(10))'),'group_paused')
        self.runlua('assert(m:Resume(10)); t,ids=m:ReserveSelection(10)')
        self.assertEqual(list(self.lua.globals().ids.values()),[101])

    def test_pause_and_resume_are_idempotent(self):
        self.assertEqual(self.ev('m:Resume(10)'),(True,'already_running'))
        self.assertEqual(self.ev('m:Pause(10)'),(True,'paused_model_only'))
        self.assertEqual(self.ev('m:Pause(10)'),(True,'already_paused'))
        self.assertEqual(self.ev('m:Resume(10)'),(True,'resumed_model_only'))
        self.assertEqual(self.ev('m:Resume(10)'),(True,'already_running'))

    def test_paused_one_group_does_not_pause_another(self):
        self.runlua("assert(m:Configure(20,1,{{blueprint='tank',count=1}})); assert(m:Pause(10)); produce(20,201,'tank'); t,ids=m:ReserveSelection(20)")
        self.assertEqual(list(self.lua.globals().ids.values()),[201])
        self.assertEqual(self.ev('m:CommitSelection(20,t)'),(True,'committed_model_only_no_orders'))

    def test_pause_cannot_unsuspend_or_recover_invalid_observation(self):
        self.runlua("assert(m:Pause(10)); assert(m:InvalidateGroup(10,'guard_changed'))")
        self.assertEqual(self.ev('m:Resume(10)'),(False,'group_unavailable'))
        self.assertEqual(self.ev('m:Pause(10)'),(False,'group_unavailable'))
        self.runlua("assert(m:InvalidateObservation('event_lost'))")
        self.assertEqual(self.ev('m:Resume(10)'),(False,'observation_invalid'))

    def test_template_change_requires_pause_and_explicit_confirmation(self):
        self.runlua("spec={{blueprint='arty',count=2}}")
        self.assertEqual(self.ev('select(3,m:PrepareTemplateChange(10,spec))'),'pause_required')
        self.runlua('assert(m:Pause(10)); change,summary,status=m:PrepareTemplateChange(10,spec)')
        self.assertEqual(self.ev('summary.releasedCount'),0)
        self.assertEqual(self.ev('status'),'preview_model_only')
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,change,false)'),(False,'confirmation_required'))
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,change,nil)'),(False,'confirmation_required'))
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,change,true)'),(True,'replaced_model_only',0))
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,change,true)'),(False,'template_change_stale'))
        self.assertTrue(self.ev('m.groups[10].paused'))

    def test_template_change_releases_old_buffer_but_not_seen_ids(self):
        self.runlua("produce(10,101,'tank'); produce(11,102,'tank'); assert(m:Pause(10)); spec={{blueprint='arty',count=1}}; change,summary=m:PrepareTemplateChange(10,spec)")
        self.assertEqual(self.ev('summary.releasedCount'),2)
        self.runlua("spec[1].blueprint='other'; summary.releasedCount=0")
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,change,true)'),(True,'replaced_model_only',2))
        self.assertEqual(self.ev('m.bufferedCount'),0)
        self.assertEqual(self.ev('m.groups[10].buffered'),0)
        self.runlua("assert(m:Resume(10)); produce(11,103,'arty'); token,ids=m:ReserveSelection(10)")
        self.assertEqual(list(self.lua.globals().ids.values()),[103])
        self.assertEqual(self.ev("select(2,m:OnStart(10,101,1,'tank',true))"),'identity_ambiguous')

    def test_pending_start_blocks_change_without_losing_old_data(self):
        self.runlua("produce(10,101,'tank'); assert(m:OnStart(11,102,1,'tank',true)); assert(m:Pause(10)); spec={{blueprint='arty',count=1}}")
        self.assertEqual(self.ev('select(3,m:PrepareTemplateChange(10,spec))'),'build_in_progress')
        self.assertEqual(self.ev('m.bufferedCount'),1)
        self.assertEqual(self.ev('m.groups[10].required.tank'),1)
        self.runlua("assert(m:OnBuilt(11,102,1,'tank',1,true)); change,summary=m:PrepareTemplateChange(10,spec)")
        self.assertEqual(self.ev('summary.releasedCount'),2)
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,change,true)'),(True,'replaced_model_only',2))

    def test_pending_build_in_another_group_does_not_block(self):
        self.runlua("assert(m:Configure(20,1,{{blueprint='tank',count=1}})); assert(m:OnStart(20,201,1,'tank',true)); assert(m:Pause(10)); change=m:PrepareTemplateChange(10,{{blueprint='arty',count=1}})")
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,change,true)'),(True,'replaced_model_only',0))
        self.assertTrue(self.ev('m.starts[201] ~= nil'))

    def test_invalid_template_does_not_change_old_buffer(self):
        self.runlua("produce(10,101,'tank'); assert(m:Pause(10))")
        for value in ["{}", "{{blueprint='arty',count=0}}", "{{blueprint='arty',count=1},{blueprint='arty',count=2}}", "{[1]={blueprint='a',count=1},[3]={blueprint='b',count=1}}"]:
            self.assertEqual(self.ev('select(3,m:PrepareTemplateChange(10,'+value+'))'),'invalid_template')
        self.assertEqual(self.ev('m.bufferedCount'),1)
        self.assertEqual(self.ev('m.groups[10].required.tank'),1)
        self.assertTrue(self.ev('m.groups[10].units[101] ~= nil'))

    def test_invalid_buffer_suspends_without_partial_change(self):
        self.runlua("produce(10,101,'tank'); assert(m:Pause(10)); change=m:PrepareTemplateChange(10,{{blueprint='arty',count=1}}); m.groups[10].units[101]=nil")
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,change,true)'),(False,'buffer_inconsistent'))
        self.assertEqual(self.ev('m.groups[10].state'),'SUSPENDED')
        self.assertEqual(self.ev('m.bufferedCount'),1)
        self.assertEqual(self.ev('m.groups[10].required.tank'),1)

    def test_event_between_preview_and_confirm_rejects_stale_change(self):
        self.runlua("produce(10,101,'tank'); assert(m:Pause(10)); change,summary=m:PrepareTemplateChange(10,{{blueprint='arty',count=1}}); produce(11,102,'tank')")
        self.assertEqual(self.ev('summary.releasedCount'),1)
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,change,true)'),(False,'template_change_stale'))
        self.assertEqual(self.ev('m.bufferedCount'),2)
        self.assertEqual(self.ev('m.groups[10].required.tank'),1)

    def test_other_group_change_does_not_stale_preview(self):
        self.runlua("assert(m:Configure(20,1,{{blueprint='tank',count=1}})); assert(m:Pause(10)); change=m:PrepareTemplateChange(10,{{blueprint='arty',count=1}}); produce(20,201,'tank')")
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,change,true)'),(True,'replaced_model_only',0))
        self.assertEqual(self.ev('m.bufferedCount'),1)

    def test_new_preview_or_resume_makes_old_token_stale(self):
        self.runlua("assert(m:Pause(10)); old=m:PrepareTemplateChange(10,{{blueprint='x',count=1}}); new=m:PrepareTemplateChange(10,{{blueprint='y',count=1}})")
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,old,true)'),(False,'template_change_stale'))
        self.runlua('assert(m:Resume(10)); assert(m:Pause(10))')
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,new,true)'),(False,'template_change_stale'))

    def test_invalid_new_preview_invalidates_prior_confirmation(self):
        self.runlua("assert(m:Pause(10)); old=m:PrepareTemplateChange(10,{{blueprint='x',count=1}})")
        self.assertEqual(self.ev('select(3,m:PrepareTemplateChange(10,{}))'),'invalid_template')
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,old,true)'),(False,'template_change_stale'))

    def test_binding_or_removing_candidate_invalidates_preview(self):
        self.runlua("produce(10,101,'tank'); assert(m:Pause(10)); old=m:PrepareTemplateChange(10,{{blueprint='x',count=1}}); assert(m:BindFactory(10,12,1))")
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,old,true)'),(False,'template_change_stale'))
        self.runlua("old=m:PrepareTemplateChange(10,{{blueprint='x',count=1}}); assert(m:RemoveUnit(10,101))")
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,old,true)'),(False,'template_change_stale'))

    def test_cannot_use_another_groups_confirmation(self):
        self.runlua("assert(m:Configure(20,1,{{blueprint='tank',count=1}})); assert(m:Pause(10)); assert(m:Pause(20)); a=m:PrepareTemplateChange(10,{{blueprint='x',count=1}}); b=m:PrepareTemplateChange(20,{{blueprint='y',count=1}})")
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,b,true)'),(False,'template_change_stale'))
        self.assertEqual(self.ev('m:ApplyTemplateChange(10,a,true)'),(True,'replaced_model_only',0))

    def test_paused_budget_overflow_still_invalidates(self):
        self.runlua("small=assert(Core.New({maxTrackedUnits=10,maxBufferedUnits=1})); assert(small:Configure(1,1,{{blueprint='x',count=1}})); assert(small:Pause(1)); assert(small:OnStart(1,11,1,'x',true)); assert(small:OnBuilt(1,11,1,'x',1,true)); assert(small:OnStart(1,12,1,'x',true))")
        self.assertEqual(self.ev("select(2,small:OnBuilt(1,12,1,'x',1,true))"),'buffer_budget_exceeded')
        self.assertEqual(self.ev('small:Resume(1)'),(False,'observation_invalid'))

if __name__ == '__main__': unittest.main()
