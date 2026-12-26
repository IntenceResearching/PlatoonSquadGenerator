"""v137: an aircraft that starts its own attack stays in the squad.

Games 28310673 and 28311373: a waiting aircraft opened fire by itself
(`AutoInitiateAttackCommand`); the engine placed a single entity Attack in its
queue, the mod read that as a player order and released the unit. The v137
candidate exempts exactly that narrow queue shape.

The world is a mock: it supplies the blueprint's weapon table and the queue.
It checks the mod's decisions, not the engine's auto-initiate behaviour, and it
does not prove the provenance of a queue entry in the game.
"""
import unittest
from pathlib import Path

import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD137 = ROOT / 'experiments/rally-137/PlatoonSquadGenerator'

WORLD = '''
  for _,id in ipairs({'plane','bomber'}) do __blueprints[id].Air={CanFly=true,AutoLandTime=1} end
  -- The fixture build() returns a fixed blueprint table; the weapon capability
  -- is supplied per unit here, exactly as an engine blueprint would carry it.
  function weapon(u,capable)
    local base=u.GetBlueprint
    function u:GetBlueprint()
      local b=base(self); b.Weapon={AutoInitiateAttackCommand=capable}; return b
    end
  end
  function fly()
    for _,e in ipairs(g.units) do
      local u=e.object
      if u.moveTo then u.pos={u.moveTo[1],0,u.moveTo[3]}; u.moveTo=nil; u.q={} end
    end
  end
  function run(n) for i=1,n do step(10); fly() end end
  built={}
  function makeN(bp,n) for i=1,n do table.insert(built,produce(root,bp or 'plane')) end end
  function tracked(u) for _,e in ipairs(g.units) do if e.object==u then return e end end end
  function countTracked() return table.getn(g.units) end
  -- One entity Attack: the shape the engine's auto-initiate produces.
  function autoAttack(u) u.q={{commandType=10,target={}}} end
  function hint(u,commandType,army)
    rt:Action(army or 1,'order_hint',{u},nil,{ids={tostring(u:GetEntityId())},commandType=commandType})
  end
  function candidate(u,e)
    weapon(u,true)
    autoAttack(u)
    return rt:AutoAttackCandidate(g,e or tracked(u),u,u.q,now)
  end
'''

GATHER = "plan('plane',6); makeN('plane',5); run(200); u=built[1]"


class Fixture(unittest.TestCase):
    def setUp(self):
        old, v127.MOD127 = v127.MOD127, MOD137
        try:
            v127.boot(self)
        finally:
            v127.MOD127 = old
        self.lua.execute(WORLD)
        self.lua.execute(GATHER)
        self.lua.execute('assert(countTracked()==5 and tracked(u).phase=="held","the squad must be gathered")')

    def assertKept(self):
        self.lua.execute('assert(countTracked()==5,"released: "..countTracked())')
        self.lua.execute('assert(tracked(u)~=nil,"the unit left the squad")')
        self.lua.execute('assert(logCount("engine_auto_attack_kept")==1,tostring(logCount("engine_auto_attack_kept")))')

    def assertReleased(self):
        self.lua.execute('assert(tracked(u)==nil,"the unit stayed in the squad")')
        self.lua.execute('assert(g.released==1,"released="..g.released)')
        self.lua.execute('assert(logCount("engine_auto_attack_kept")==0,"the exception fired")')


class AutoAttackTests(Fixture):
    def test_the_engine_attack_is_not_a_player_order(self):
        self.lua.execute('assert(candidate(u)==true,"not a candidate")')
        self.lua.execute('autoAttack(u); step(10)')
        self.assertKept()

    def test_the_approach_state_is_accepted_too(self):
        self.lua.execute('weapon(u,true); autoAttack(u)')
        for phase in ('staging', 'held'):
            self.lua.execute('e={commanded=true,stage={},phase="' + phase + '"}')
            self.lua.execute('assert(rt:AutoAttackCandidate(g,e,u,u.q,now)==true,"phase ' + phase + ' rejected")')

    def test_an_uncommanded_unit_is_not_exempt(self):
        self.lua.execute('weapon(u,true); autoAttack(u)')
        self.lua.execute('e={commanded=false,staged=true,phase="held"}; assert(rt:AutoAttackCandidate(g,e,u,u.q,now)==false)')

    def test_a_unit_that_never_arrived_is_not_exempt(self):
        self.lua.execute('weapon(u,true); autoAttack(u)')
        self.lua.execute('e={commanded=true,phase="held"}; assert(rt:AutoAttackCandidate(g,e,u,u.q,now)==false)')


class ControlTests(Fixture):
    def test_a_player_attack_releases_the_unit(self):
        self.lua.execute('hint(u,10); autoAttack(u); step(10)')
        self.assertReleased()

    def test_a_recent_move_hint_still_wins(self):
        self.lua.execute('hint(u,2); autoAttack(u); step(10)')
        self.assertReleased()

    def test_an_attack_hint_outlives_the_ordinary_window(self):
        self.lua.execute('hint(u,10); step(200); autoAttack(u)')
        self.lua.execute('assert(rt:AutoAttackCandidate(g,tracked(u),u,u.q,now)==false,"the attack hint expired")')
        self.lua.execute('step(10)')
        self.assertReleased()

    def test_a_hint_to_another_army_does_not_block(self):
        self.lua.execute('weapon(u,true); hint(u,10,2); autoAttack(u)')
        self.lua.execute('assert(rt:AutoAttackCandidate(g,tracked(u),u,u.q,now)==true,"a foreign army hint blocked")')
        self.lua.execute('step(10)')
        self.assertKept()

    def test_a_blueprint_without_the_capability_is_released(self):
        self.lua.execute('weapon(u,false); autoAttack(u); step(10)')
        self.assertReleased()

    def test_a_ground_unit_is_released(self):
        self.lua.execute('u.air=nil; u.land=true; weapon(u,true); autoAttack(u); step(10)')
        self.assertReleased()

    def test_two_commands_are_not_auto_initiate(self):
        self.lua.execute('weapon(u,true); u.q={{commandType=10,target={}},{commandType=2,x=5,y=0,z=5}}; step(10)')
        self.assertReleased()

    def test_an_attack_without_a_target_is_released(self):
        self.lua.execute('weapon(u,true); u.q={{commandType=10}}; step(10)')
        self.assertReleased()

    def test_another_command_type_is_released(self):
        self.lua.execute('weapon(u,true); u.q={{commandType=2,target={}}}; step(10)')
        self.assertReleased()


class BookkeepingTests(Fixture):
    def test_the_hint_is_forgotten_when_the_unit_leaves(self):
        self.lua.execute('hint(u,2); autoAttack(u); step(10)')
        self.assertReleased()
        self.lua.execute('assert(rt.playerOrderHints[tostring(u:GetEntityId())]==nil,"the hint stayed")')

    def test_the_hint_cache_is_bounded(self):
        self.lua.execute('for i=1,600 do rt:RememberOrderHint(1,{tostring(9000+i)},{commandType=2}) end')
        self.lua.execute('assert(table.getn(rt.playerOrderHintOrder)<=512,table.getn(rt.playerOrderHintOrder))')
        self.lua.execute('assert(next(rt.playerOrderHints)~=nil,"every hint was dropped")')

    def test_the_exception_is_logged_on_every_pass(self):
        # The candidate logs each pass that keeps the unit, so a playtest log
        # shows how long the exemption held instead of hiding it.
        self.lua.execute('weapon(u,true); autoAttack(u); step(10); step(10)')
        self.lua.execute('assert(logCount("engine_auto_attack_kept")==2,logCount("engine_auto_attack_kept"))')


if __name__ == '__main__':
    unittest.main()
