"""Mock regressions only: native pathing and formation require an in-game test."""
import unittest
from pathlib import Path
from zipfile import ZipFile
import test_playtest_runtime as fixture

class RallyAssemblyTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        path=Path(__file__).resolve().parents[1] / 'experiments/rally-83/PlatoonSquadGenerator/lua/runtime.lua'
        self.lua.globals().Runtime=self.lua.execute(path.read_text(encoding='utf-8'))
        self.lua.execute("rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]")
    runlua=fixture.PlaytestRuntimeTests.runlua
    ev=fixture.PlaytestRuntimeTests.ev

    def test_remote_guard_moves_to_player_rally_before_direct_route(self):
        self.runlua('''setup(); helper=make(40,true); helper.pos={200,0,200}; helper.guard=root
          assert(rt:Install(g,helper)); a=build(root,101); b=build(helper,102); b.pos={210,0,200}
          now=30; rt:Tick(); now=33; rt:Tick();
          assert(a.moveTo and b.moveTo and a.moveTo[1]==50 and b.moveTo[1]==50)
          assert(g.sent==0 and not g.fault)
          drive(a); drive(b); now=34; rt:Tick(); assert(g.sent==1)
          assert(calls[3][1]=='move' and calls[3][3][1]==100 and calls[3][3][3]==100)
          assert(calls[4][1]=='patrol' and calls[4][3][1]==120)
          assert(table.getn(calls)==4)
        ''')

    def test_manual_order_in_transit_preserved_no_reissue(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick()
          assert(a.moveTo and a.moveTo[1]==50); n=table.getn(calls)
          a.q={{commandType=10,x=333,z=333}}; now=34; rt:Tick()
          assert(g.released==1 and a.q[1].commandType==10)
          for i=1,50 do now=now+3; rt:Tick() end
          assert(table.getn(calls)==n and a.q[1].x==333)
        ''')

    def test_stop_away_releases_and_does_not_reissue(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick()
          assert(a.moveTo); a.q={}; now=34; rt:Tick()
          assert(g.released==1 and table.getn(calls)==1)
          for i=1,20 do now=now+3; rt:Tick() end
          assert(table.getn(calls)==1)
        ''')

    def test_unreachable_rally_keeps_unit_without_clearing_strangers(self):
        self.runlua('''setup(); a=build(root,101); outsider=make(900,false); outsider.q={{commandType=25}}
          function a:CanPathTo(p) return false end
          now=30; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0)
          assert(outsider.q[1].commandType==25 and not g.fault)
        ''')

    def test_full_squad_at_rally_dispatches_without_side_destination(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={50,0,50}; now=30; rt:Tick()
          assert(g.sent==1 and table.getn(calls)==2)
          assert(calls[1][1]=='move' and calls[1][3][1]==100)
          assert(calls[2][1]=='patrol' and calls[2][3][1]==120)
        ''')

    def test_sent_batch_is_never_redirected_after_route_change(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={50,0,50}; now=30; rt:Tick()
          assert(g.sent==1); n=table.getn(calls); a.q={{commandType=2,x=123,z=321}}
          action('move',{}, {250,0,250}); for i=1,20 do now=now+10; rt:Tick() end
          assert(table.getn(calls)==n and a.q[1].x==123)
        ''')

    def test_path_probe_work_is_bounded_per_tick(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=10}},repeats=1}},true)
          pathCalls=0; for i=1,8 do local u=build(root,100+i)
            function u:CanPathTo(p) pathCalls=pathCalls+1; return true end end
          now=30; rt:Tick(); assert(pathCalls<=8 and not g.fault)
        ''')

    def test_single_group_remains_tracked_while_approaching(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick()
          assert(g.sent==0 and table.getn(g.units)==1 and g.units[1].stage)
          drive(a); now=34; rt:Tick()
          assert(g.sent==0 and table.getn(g.units)==1 and g.units[1].staged)
        ''')

    def test_remote_unit_in_motion_does_not_timeout_at_old_deadline(self):
        self.runlua('''setup(); a=build(root,101); a.pos={200,0,200}
          now=30; rt:Tick(); assert(g.units[1].stage)
          for i=1,8 do a.pos={200-i*3,0,200}; now=30+i*100; rt:Tick() end
          assert(g.released==0 and table.getn(g.units)==1 and g.units[1].stage)
          now=1500; rt:Tick(); assert(g.released==1 and table.getn(g.units)==0)
        ''')

    def test_route_changed_while_approaching_is_used(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(g.sent==0); action('clear'); action('move',{}, {250,0,250})
          drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and calls[2][3][1]==250)
        ''')

    def test_unit_from_another_group_is_not_commanded(self):
        self.runlua('''setup(); outsider=make(900,false); outsider.q={{commandType=25}}
          a=build(root,101); now=30; rt:Tick()
          assert(outsider.q[1].commandType==25)
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=outsider) end end
        ''')

    def test_multiple_batches_use_group_orders_and_complete(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          agents={}; for i=1,20 do agents[i]=build(root,100+i) end
          for t=30,70 do now=t; rt:Tick(); for _,u in ipairs(agents) do drive(u) end end
          assert(g.sent==1 and table.getn(g.units)==0 and not g.fault)
          local staged=0
          for _,c in ipairs(calls) do
            if c[1]=='move' and c[3][1]==50 then
              assert(table.getn(c[2])<=8); staged=staged+1
            end
          end
          assert(staged>=3)
        ''')

    def test_same_order_is_not_issued_repeatedly_while_moving(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick(); n=table.getn(calls)
          for t=31,300 do now=t; rt:Tick() end
          assert(table.getn(calls)==n and g.released==0)
        ''')

    def test_path_query_failure_is_not_a_success(self):
        self.runlua('''setup(); a=build(root,101)
          function a:CanPathTo(p) error('engine unavailable') end
          now=30; rt:Tick(); assert(table.getn(calls)==0 and g.sent==0 and not g.fault)
        ''')

    def test_archive_contains_exact_experimental_sources(self):
        root=Path(__file__).resolve().parents[1]
        prefix='PlatoonSquadGenerator/'
        source=root/'experiments/rally-83'/prefix
        with ZipFile(root/'releases/PlatoonSquadGenerator-83.zip') as z:
            for name in ('mod_info.lua','README.md','lua/runtime.lua'):
                self.assertEqual(z.read(prefix+name),(source/name).read_bytes())

    def test_archive_other_files_match_v82_baseline(self):
        import importlib.util
        root=Path(__file__).resolve().parents[1]
        spec=importlib.util.spec_from_file_location('pack82',root/'tools/package_squad_playtest.py')
        pack=importlib.util.module_from_spec(spec); spec.loader.exec_module(pack)
        # Under isolated v84 substitution, compare historical fallback files
        # against the retained pre-substitution v82 baseline, not v84 sources.
        import os
        base=Path(os.environ.get('PSG_TEST_V82_SOURCE_ROOT', str(pack.SOURCE_ROOT)))
        if pack.read_release(base/'PlatoonSquadGenerator/mod_info.lua') != (82,'platoon_squad_generator_82'):
            raise ValueError('v83 archive comparison requires v82 baseline')
        with ZipFile(root/'releases/PlatoonSquadGenerator-83.zip') as z:
            self.assertEqual(sorted(z.namelist()),sorted(pack.FILES))
            for name in pack.FILES:
                source=root/'experiments/rally-83'/name
                if not source.is_file():
                    source=base/name
                self.assertEqual(z.read(name),source.read_bytes(),name)
