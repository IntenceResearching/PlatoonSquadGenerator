"""v171: helpers called before their local declaration were nil globals.

Three independent Lua scope defects were reproduced on the published v170 tree:

* `ExperimentalWaveTick` called `quarantineDepartures` before its declaration;
* the pinned-step dispatch in `TickGroup` called `livePinUnit` before its
  declaration;
* `Module.Order` called `Distance` before its declaration.

The tests run the real mod Lua on Lupa (Lua 5.1) and include v170 as a
discrimination control. They are mock/Lupa checks, not proof of native FAF
behaviour; the stock Lua 5.0 compile check is run separately before packaging.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_playtest_runtime as playtest


def mod(version):
    return ROOT / f'experiments/rally-{version}/PlatoonSquadGenerator'


def source(version, relative):
    return (mod(version) / relative).read_text(encoding='utf-8')


def load_experimental(version):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().M = lua.execute(source(version, 'lua/experimental.lua'))
    return lua


def install_playtest_modules(lua, m, version):
    """Load the real additive modules that the runtime imports by global name."""
    for name, global_name, accessor in (
            ('trajectory', 'PSGTrajectory152', 'GetTrajectory'),
            ('heavy', 'PSGHeavy152', 'GetHeavy'),
            ('sacu', f'PSGSacu{version}', None),
            ('experimental', f'PSGExperimental{version}', 'GetExperimental')):
        module = lua.execute((m / f'lua/{name}.lua').read_text(encoding='utf-8'))
        if accessor:
            module = getattr(module, accessor)()
        setattr(lua.globals(), global_name, module)


def playtest_for(version):
    """Build the playtest fixture with the real modules of one version."""
    original_install = playtest.install_chain_diagnostics

    def install(lua, m):
        original_install(lua, m)
        install_playtest_modules(lua, m, version)

    class Case(playtest.PlaytestRuntimeTests):
        def runTest(self):
            pass

    with patch.object(playtest, 'MOD', mod(version)), \
            patch.object(playtest, 'install_chain_diagnostics', install):
        case = Case('runTest')
        case.setUp()
    return case.lua


def wave_scenario(version):
    lua = playtest_for(version)
    lua.execute('''
      rt3=Runtime.New(); rt3.army=1
      leader=make(777,false); leader.q={}
      squadUnit=make(778,false); squadUnit.q={}
      fakeGroup={id=1,enabled=true,fault=false,paused=false,army=1,
        units={{object=squadUnit,phase='held'}}}
      rt3.experimentalObjects={[777]=leader}
      function rt3:ExperimentalZone()
        return {wave=true,formation='AttackFormation'}
      end
      function rt3:ScanExperimentals() end
      function rt3:ExperimentalMergeTick(zone) end
      function rt3:ExperimentalWavePlan()
        return {leaders={{id=777}},squads={{id=1,object=fakeGroup}},
          formation='AttackFormation'}
      end
      function rt3:Route(g)
        return {{action='move',position={100,0,100}}}
      end
      waveOk,waveErr=pcall(function() rt3:ExperimentalWaveTick() end)
    ''')
    return lua


def pinned_dispatch_scenario(version):
    lua = playtest_for(version)
    lua.execute('''
      target=make(777,false)
      function target:BeenDestroyed() return false end
      function target:GetHealth() return 100 end
      function GetUnitById(id) if id==777 then return target end end
      attackTargets={}
      function IssueFormAttack(units,p,f,a)
        table.insert(attackTargets,p)
        for _,u in ipairs(units) do u.q={{commandType=10}} end
      end
      setup()
      local m=rt:Action(1,'trajectory_create',{},nil,{name='pin'})
      tid=m.args.id
      rt:Action(1,'trajectory_point_add',{},nil,{id=tid,x=100,z=100})
      rt:Action(1,'trajectory_point_add',{},nil,
        {id=tid,x=200,z=200,target={id=777,army=1,kind='attack'}})
      rt:Action(1,'trajectory_toggle',{},nil,{value=true})
      rt:Action(1,'trajectory_assign',{},nil,{id=tid,groupId=g.id,on=true})
      a=build(root,101); b=build(root,102)
      for _,u in ipairs({a,b}) do
        function u:GetBlueprint()
          return {BlueprintId='tank',CategoriesHash={MOBILE=true,LAND=true},
            Physics={MotionType='RULEUMT_Land'},Footprint={SizeX=1,SizeZ=1}}
        end
      end
      now=30
      for i=1,20 do
        if g.sent~=0 or g.fault then break end
        arriveAll()
        pcall(function() rt:Tick() end)
        now=now+10
      end
    ''')
    return lua


class ForwardReferenceSourceTests(unittest.TestCase):
    def test_v171_declares_each_helper_before_its_earlier_caller(self):
        runtime = source(171, 'lua/runtime.lua')
        experimental = source(171, 'lua/experimental.lua')
        self.assertLess(runtime.index('local quarantineDepartures'),
                        runtime.index('quarantineDepartures(objects)'))
        self.assertLess(runtime.index('local livePinUnit'),
                        runtime.index('livePinUnit(pinTarget.id'))
        self.assertLess(experimental.index('local Distance'),
                        experimental.index('Distance(origin, a.center)'))

    def test_v170_discrimination_has_all_three_forward_references(self):
        runtime = source(170, 'lua/runtime.lua')
        experimental = source(170, 'lua/experimental.lua')
        self.assertLess(runtime.index('quarantineDepartures(objects)'),
                        runtime.index('local function quarantineDepartures'))
        self.assertLess(runtime.index('livePinUnit(pinTarget.id'),
                        runtime.index('local function livePinUnit'))
        self.assertLess(experimental.index('Distance(origin, a.center)'),
                        experimental.index('local function Distance'))


class ExperimentalOrderTests(unittest.TestCase):
    def exercise(self, version):
        lua = load_experimental(version)
        # Equal ids are intentional: Compare's own id tie-break otherwise hides
        # the distance branch, and this is the branch that called nil Distance.
        lua.execute('''
          function cand(id,x)
            return {id=id,explicit=false,aaTier=0,baseTier=3,
              heavy={t3=0,t2=0,t1=0,score=0},center={x,0,0}}
          end
          list={cand(7,0),cand(7,100)}
          origin={0,0,0}
          orderOk,orderErr=pcall(function() ordered=M.Order(list,origin) end)
        ''')
        return lua

    def test_v171_distance_tie_break_is_a_local_function(self):
        lua = self.exercise(171)
        self.assertTrue(lua.eval('orderOk'), lua.eval('orderErr'))
        self.assertEqual(2, lua.eval('table.getn(ordered)'))
        self.assertEqual(0, lua.eval('ordered[1].center[1]'))

    def test_v170_discrimination_fails_on_nil_distance(self):
        lua = self.exercise(170)
        self.assertFalse(lua.eval('orderOk'))
        self.assertIsNotNone(lua.eval("string.find(tostring(orderErr),'Distance')"))


class ExperimentalWaveTickTests(unittest.TestCase):
    def test_v171_wave_reaches_the_native_order_calls(self):
        lua = wave_scenario(171)
        self.assertTrue(lua.eval('waveOk'), lua.eval('waveErr'))
        self.assertEqual(2, lua.eval('table.getn(cleared)'))
        self.assertTrue(lua.eval(
            "string.find(table.concat(logs,'\\n'),'experimental_wave_issued')~=nil"))

    def test_v170_discrimination_fails_on_nil_quarantine(self):
        lua = wave_scenario(170)
        self.assertFalse(lua.eval('waveOk'))
        self.assertIsNotNone(lua.eval(
            "string.find(tostring(waveErr),'quarantineDepartures')"))


class PinnedDispatchTests(unittest.TestCase):
    def test_v171_pinned_step_is_issued_on_the_unit(self):
        lua = pinned_dispatch_scenario(171)
        self.assertEqual(1, lua.eval('g.sent'))
        self.assertIsNone(lua.eval('g.fault'))
        self.assertEqual(1, lua.eval('table.getn(attackTargets)'))
        self.assertTrue(lua.eval('attackTargets[1]==target'))

    def test_v170_discrimination_fails_on_nil_live_pin_unit(self):
        lua = pinned_dispatch_scenario(170)
        self.assertEqual(0, lua.eval('g.sent'))
        self.assertIsNotNone(lua.eval(
            "string.find(tostring(g.fault),'livePinUnit')"))
        self.assertEqual(0, lua.eval('table.getn(attackTargets)'))


if __name__ == '__main__':
    unittest.main()
