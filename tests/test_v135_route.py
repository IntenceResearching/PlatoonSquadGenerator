"""v135: native route samples survive modelled single-precision ID collisions.

The older tests in test_v129_playtest_defects intentionally remain expected
failures on rally-131.  These tests run the same fixture against rally-135;
they are model tests, not native FAF validation.
"""
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v129_playtest_defects as defects

ROOT = Path(__file__).resolve().parents[1]
MOD135 = ROOT / 'experiments/rally-135/PlatoonSquadGenerator'


class CommandIdTests135(defects.Base):
    def setUp(self):
        with patch.object(defects, 'MOD', MOD135):
            super().setUp()

    sample = defects.CommandIdTests.sample

    def test_second_source_is_accepted(self):
        self.sample(1)
        self.runlua('''
          step(10); observe()
          assert(g.nativeObservation and table.getn(g.nativeObservation.route)==9)
          assert(logHas('event=native_route_accepted') and logHas('duplicate_ids='))
        ''')

    def test_full_squad_leaves_for_the_second_source(self):
        self.sample(1)
        self.runlua(defects.FULL_SQUAD_RALLY_MOVED)
        self.runlua('gather(1200)')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertTrue(self.lua.eval("logHas('submitted_batch=') and logHas('army=1') and logHas('factory=')"))

    def test_revision_conflict_names_the_factory_and_army(self):
        self.runlua('''
          local result=rt:Action(1,'production_enable',{},nil,{groupId=g.id,expectedRevision=g.revision-1})
          assert(result.key=='revision_conflict')
          assert(logHas('event=revision_conflict') and logHas('army=1') and logHas('factory='))
        ''')

    def test_invalid_command_id_is_still_rejected(self):
        self.runlua('''
          step(10)
          rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=g.revision,
            entityId=root.id,observedTick=now,status='ok',commands={
              {type='Patrol',ID=-1,position={100,0,100}}}})
          assert(not g.nativeObservation)
          assert(logHas('event=native_route_rejected') and logHas('reason=command_id') and logHas('id=-1'))
        ''')

    def test_move_only_sample_has_an_explicit_reason(self):
        self.runlua('''
          step(10)
          local function check(kind)
            logs={}; g.nativeObservation=nil; rt.lastNativeObservation=nil; g.lastObserveLog=nil
            now=now+10
            rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=g.revision,
              entityId=root.id,observedTick=now,status='ok',commands={
                {type=kind,ID=1,position={100,0,100}}}})
            assert(not g.nativeObservation)
            assert(logHas('event=native_route_rejected') and logHas('reason=move_only'))
          end
          check('Move'); check('FormMove')
        ''')

    def test_malformed_sample_reasons_are_specific(self):
        self.runlua('''
          step(10)
          local cases={
            {reason='commands_type',data={status='ok',commands='bad'}},
            {reason='command_count',data={status='ok',commands={}}},
            {reason='command_keys',data={status='ok',commands={
              {type='Patrol',ID=1,position={100,0,100}},extra=true}}},
            {reason='command_entry',data={status='ok',commands={'bad'}}},
            {reason='command_point',data={status='ok',commands={
              {type='Patrol',ID=1,position={513,0,100}}}}},
            {reason='route_empty',data={status='ok',commands={
              {type='Build',ID=1,position={100,0,100}}}}}
          }
          for _,case in ipairs(cases) do
            logs={}; g.nativeObservation=nil; rt.lastNativeObservation=nil; g.lastObserveLog=nil
            now=now+10
            local data=case.data
            data.entityId=root.id; data.observedTick=now
            rt:ObserveNativeRoute(g,data)
            assert(not g.nativeObservation,case.reason)
            assert(logHas('reason='..case.reason),case.reason..' missing: '..table.concat(logs,'\\n'))
            if case.reason=='command_keys' then assert(logHas('key=extra')) end
            if case.reason=='command_point' then assert(logHas('id=1')) end
          end
        ''')

    def test_inactive_and_throttled_samples_have_reasons(self):
        self.runlua('''
          step(10)
          local savedPlans=g.plans; local savedFault=g.fault
          local data={entityId=root.id,observedTick=now,status='ok',commands={
            {type='Patrol',ID=1,position={100,0,100}}}}
          g.plans={}; logs={}; rt.lastNativeObservation=nil; g.lastObserveLog=nil
          rt:ObserveNativeRoute(g,data)
          assert(logHas('reason=no_plans'))
          g.plans=savedPlans; g.fault='test_fault'; logs={}; rt.lastNativeObservation=nil; g.lastObserveLog=nil
          rt:ObserveNativeRoute(g,data)
          assert(logHas('reason=group_fault'))
          g.fault=savedFault; logs={}; rt.lastNativeObservation=now; g.lastObserveLog=nil
          rt:ObserveNativeRoute(g,data)
          assert(logHas('reason=observation_throttled'))
          -- A rejection does not consume the independent accepted-log budget.
          rt.lastNativeObservation=nil; g.lastObserveAcceptLog=nil; logs={}; now=now+10; data.observedTick=now
          rt:ObserveNativeRoute(g,data)
          assert(g.nativeObservation)
          assert(logHas('event=native_route_accepted'))
        ''')

    def test_missing_revision_and_long_status_are_bounded_diagnostics(self):
        self.runlua('''
          step(10)
          rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,
            entityId=root.id,observedTick=now,status='ok',commands={
              {type='Patrol',ID=1,position={100,0,100}}}})
          assert(not g.nativeObservation)
          assert(logHas('reason=revision_conflict'))
          logs={}; g.nativeObservation=nil; rt.lastNativeObservation=nil; g.lastObserveLog=nil
          now=now+10
          rt:ObserveNativeRoute(g,{entityId=root.id,observedTick=now,status=string.rep('x',500),commands={}})
          assert(not g.nativeObservation)
          local found=false
          for _,line in ipairs(logs) do
            if string.find(line,'event=native_route_rejected',1,true) then
              found=true
              assert(string.len(line)<300,string.len(line))
              assert(string.find(line,'reason=status ',1,true))
            end
          end
          assert(found,'bounded status rejection was not logged')
        ''')


if __name__ == '__main__':
    unittest.main()
