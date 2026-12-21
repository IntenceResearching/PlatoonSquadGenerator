"""v121: air-group route observation (game_28300726, owner's v120 run).

The air factory's UI samples came back 'invalid' x57 all game, so the group
never formed a confirmed route and dispatch raced the <=120-tick inherited
baseline window (reason=no_route x262). v121 rewrites CaptureFactory to
dense-collect the queue and validate entries one by one, and plants a fresh
unit's inherited patrol as a rally-keyed group exit route.

These exercise the rally-121 overlay in mocked environments and on stock
Lua 5.0; they do not reproduce FAF/LuaPlus or prove the game behaviour.
"""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD121 = ROOT / 'experiments/rally-121/PlatoonSquadGenerator'

PATROL = "{type='Patrol',ID=%d,position={%d,0,%d}}"


class CaptureFactoryV121Tests(unittest.TestCase):
    """Fixtures for the rewritten CaptureFactory (route_diagnostics.lua)."""

    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().D = self.lua.execute(
            (MOD121 / 'lua/route_diagnostics.lua').read_text())
        self.lua.execute('''
          logs={}; warns={}; units={}
          function WARN(s) table.insert(warns,s) end
          function resolve(id) return units[id] end
          function make(id,q)
            units[id]={q=q,dead=false,
              IsDead=function(self) return self.dead end,
              GetArmy=function() return 1 end,
              GetCommandQueue=function(self) return self.q end}
            return units[id]
          end
          function cap(tick)
            return D.CaptureFactory({entityId=10,tick=tick or 500},1,resolve)
          end
          function warnsAt() return table.getn(warns) end
        ''')

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    def test_one_malformed_route_entry_keeps_the_rest_of_the_sample(self):
        # game_28300726: a single structural failure rejected the WHOLE air
        # sample; v121 drops only the bad entry.
        self.runlua('''
          make(10,{%s,{type='Patrol',ID=2,position='oops'}})
          r=cap(500)
          assert(r.status=='ok', 'status='..r.status)
          assert(table.getn(r.commands)==1, 'commands='..table.getn(r.commands))
          assert(table.getn(warns)==0)
        ''' % (PATROL % (1, 10, 10)))

    def test_sparse_queue_keys_are_dense_collected(self):
        self.runlua('''
          q={}
          q[1]={type='Move',ID=1,position={1,0,2}}
          q[3]={type='Patrol',ID=2,position={3,0,4}}  -- hole at key 2
          make(10,q)
          r=cap(500)
          assert(r.status=='ok', 'status='..r.status)
          assert(table.getn(r.commands)==2, 'commands='..table.getn(r.commands))
          assert(r.commands[1].position[1]==1 and r.commands[2].position[1]==3)
        ''')

    def test_non_table_entry_is_skipped_not_fatal(self):
        self.runlua('''
          make(10,{%s,'garbage',%s})
          r=cap(500)
          assert(r.status=='ok', 'status='..r.status)
          assert(table.getn(r.commands)==2, 'commands='..table.getn(r.commands))
        ''' % (PATROL % (1, 10, 10), PATROL % (2, 20, 20)))

    def test_bad_id_drops_only_that_entry(self):
        self.runlua('''
          make(10,{{type='Move',ID=-1,position={1,0,2}},%s})
          r=cap(500)
          assert(r.status=='ok', 'status='..r.status)
          assert(table.getn(r.commands)==1, 'commands='..table.getn(r.commands))
          assert(r.commands[1].ID==2)
        ''' % (PATROL % (2, 20, 20)))

    def test_sole_malformed_entry_is_invalid_never_empty_plus_warn(self):
        # 'empty' would be stored as validated and clear confirmedRoute (v103).
        self.runlua('''
          make(10,{{type='Patrol',ID=1,position='oops'}})
          r=cap(500)
          assert(r.status=='invalid', 'status='..r.status)
          assert(table.getn(r.commands)==0)
          assert(warnsAt()==1, 'warns='..warnsAt())
          assert(string.find(warns[1],'capture_invalid check=route_entry',1,true))
        ''')

    def test_build_only_queue_is_empty_without_warning(self):
        self.runlua('''
          make(10,{{type='Build',ID=1},{type='Build',ID=2}})
          r=cap(500)
          assert(r.status=='empty', 'status='..r.status)
          assert(warnsAt()==0, 'warns='..warnsAt())
        ''')

    def test_extra_dictionary_key_does_not_poison_a_good_sample(self):
        self.runlua('''
          q={%s}; q.foo='bar'
          make(10,q)
          r=cap(500)
          assert(r.status=='ok', 'status='..r.status)
          assert(table.getn(r.commands)==1)
        ''' % (PATROL % (1, 10, 10)))

    def test_dict_shaped_position_is_accepted(self):
        self.runlua('''
          make(10,{{type='Patrol',ID=1,position={x=10,y=0,z=20}}})
          r=cap(500)
          assert(r.status=='ok', 'status='..r.status)
          assert(r.commands[1].position[1]==10 and r.commands[1].position[3]==20)
        ''')

    def test_queue_exception_is_unavailable_with_bounded_warn(self):
        self.runlua('''
          u=make(10,{})
          function u:GetCommandQueue() error('boom') end
          r=cap(500)
          assert(r.status=='unavailable', 'status='..r.status)
          assert(warnsAt()==1, 'warns='..warnsAt())
          assert(string.find(warns[1],'check=exception',1,true))
        ''')

    def test_warn_is_rate_limited_per_300_ticks(self):
        self.runlua('''
          make(10,{{type='Patrol',ID=1,position='oops'}})
          cap(500); cap(600)
          assert(warnsAt()==1, 'after second call warns='..warnsAt())
          cap(1000)
          assert(warnsAt()==2, 'after third call warns='..warnsAt())
        ''')

    def test_more_than_32_route_entries_is_overflow(self):
        self.runlua('''
          q={}
          for i=1,33 do q[i]={type='Patrol',ID=i,position={i,0,i}} end
          make(10,q)
          r=cap(500)
          assert(r.status=='overflow', 'status='..r.status)
        ''')


class ExitRouteV121Tests(unittest.TestCase):
    """Plant/serve/clear behaviour of the rally-keyed exit route."""

    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD121
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua('''
          function logHas(needle)
            for _,s in ipairs(logs) do
              if string.find(tostring(s),needle,1,true) then return true end
            end
            return false
          end
          function noEditorRoute()
            g.route={}
            for _,p in ipairs(g.plans) do p.route=nil end
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def _plant(self):
        """One unit carrying an inherited 2-step patrol; baseline captured."""
        self.runlua('''
          setup(); noEditorRoute()
          a=build(root,101)
          a.q={{commandType=16,x=100,y=0,z=100},{commandType=16,x=200,y=0,z=200}}
          now=30; rt:Tick()
        ''')

    def test_inherited_patrol_is_planted_logged_and_served_after_window(self):
        self._plant()
        self.runlua('''
          assert(logHas('event=baseline_route'), 'baseline_route missing')
          assert(logHas('steps=2'), 'steps=2 missing')
          assert(g.exitRoute~=nil and table.getn(g.exitRoute)==2, 'not planted')
          -- The <=120-tick inherited window is over: only the plant remains.
          g.units[1].baselineTick=now-999
          local r=rt:Route(g)
          assert(r~=nil and table.getn(r)==2, 'exit route not served')
          assert(r[1].position[1]==100 and r[2].position[1]==200)
          assert(logHas('event=exit_route_kept'), 'exit_route_kept missing')
        ''')

    def test_move_off_queue_plants_nothing(self):
        # build() leaves the stock move-to-rally queue (kind 2): not a route.
        self.runlua('''
          setup(); noEditorRoute()
          build(root,101)
          now=30; rt:Tick()
          assert(logHas('event=baseline_route'), 'baseline_route missing')
          assert(logHas('steps=0'), 'steps=0 missing')
          assert(g.exitRoute==nil, 'must not plant a non-route queue')
        ''')

    def test_rally_change_invalidates_the_plant_without_serving_it(self):
        self._plant()
        self.runlua('''
          g.units[1].baselineTick=now-999
          -- rallyKey reads effectiveRally = assemblyRally or rally.
          g.assemblyRally=nil
          g.rally={9,9,9}
          rt:Route(g)
          assert(g.exitRoute==nil, 'stale-key plant must be cleared')
          assert(not logHas('event=exit_route_kept'), 'must not serve a moved rally')
        ''')

    def test_validated_empty_observation_clears_the_plant(self):
        self._plant()
        self.runlua('''
          assert(g.exitRoute~=nil)
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true))
          rt:ObserveNativeRoute(g,{
            entityId=g.root:GetEntityId(),
            observedTick=now,
            status='empty',
            commands={}})
          assert(g.exitRoute==nil, 'empty observation must clear the plant')
        ''')

    def test_live_route_seen_after_the_plant_outranks_it(self):
        self._plant()
        self.runlua('''
          g.units[1].baselineTick=now-999
          g.seenLiveFactoryRoute=true
          g.lastLiveRouteTick=now+50
          rt:Route(g)
          assert(g.exitRoute==nil, 'post-plant live route must outrank the plant')
        ''')

    def test_confirmed_route_keeps_priority_over_the_plant(self):
        self._plant()
        self.runlua('''
          g.units[1].baselineTick=now-999
          g.confirmedRoute={{action='move',position={1,0,1}}}
          g.confirmedKey=g.exitRouteKey
          local r=rt:Route(g)
          assert(r~=nil and r[1].position[1]==1, 'confirmedRoute must win')
          assert(g.exitRoute~=nil, 'plant must stay untouched behind confirmed')
        ''')


if __name__ == '__main__':
    unittest.main()
