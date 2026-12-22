"""v127: the whole group assembles as one square grid at the main factory rally.

game_28306922 (v126): naval and air squads never left, land squads waited for
minutes. The old ring placement stopped the assembly whenever a structure's
size was unreadable and whenever a squad needed a radius above 30.
"""
import unittest

import test_playtest_runtime as fixture
from v127_fixture import boot


class V127Case(unittest.TestCase):
    def setUp(self): boot(self)
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev


class GridShapeTests(V127Case):
    def test_units_of_all_factories_share_one_square_at_the_main_rally(self):
        self.runlua('''
          plan('tank',9)
          helper=make(11,true); helper.guard=root; helper.pos={400,0,400}; helper.rally={450,0,450}
          function helper:CanBuild(bp) return true end
          action('bind',{helper})
          units={}
          for i=1,5 do table.insert(units,produce(root,'tank')) end
          for i=1,4 do table.insert(units,produce(helper,'tank')) end
          step(30)
          assert(table.getn(moves)==9,'one order per unit, got '..table.getn(moves))
          arriveOrders()
          local x0,x1,z0,z1=box(units)
          -- 3x3 cells, step max(1*2.75, 1+2)=3, centred exactly on the rally
          assert(x0==47 and x1==53 and z0==47 and z1==53,x0..' '..x1..' '..z0..' '..z1)
          checkCells()
          step(10)
          assert(g.sent==1 and not g.fault,tostring(g.fault))
          assert(table.getn(moves)==9,'the assembly must not repeat orders')
        ''')

    def test_each_movement_class_uses_the_faf_spacing(self):
        # 1.3x / +2 air; 1.75x / +4 naval; 2.75x / +2 land.
        for bp, count, step in (('plane', 4, 3), ('bomber', 4, 5), ('frigate', 4, 6),
                                ('battleship', 4, 14), ('heavy', 4, 8.25), ('modded', 4, 8.25)):
            with self.subTest(bp=bp):
                self.setUp()
                self.runlua(f'''
                  if '{bp}'=='frigate' or '{bp}'=='battleship' then
                    function GetTerrainHeight(x,z) return -20 end
                  end
                  plan('{bp}',{count})
                  units={{}}
                  for i=1,{count} do table.insert(units,produce(root,'{bp}')) end
                  step(30); arriveOrders()
                  local x0,x1,z0,z1=box(units)
                  assert(math.abs((x1-x0)-{step})<0.01 and math.abs((z1-z0)-{step})<0.01,
                    (x1-x0)..' '..(z1-z0))
                  assert(math.abs((x1+x0)/2-50)<0.01 and math.abs((z1+z0)/2-50)<0.01)
                  step(10); assert(g.sent==1)
                ''')

    def test_big_naval_squad_is_sent(self):
        # game_28306922: a radius above 30 was reported as "size unknown" forever.
        self.runlua('''
          function GetTerrainHeight(x,z) return -20 end
          g.rally={200,0,200}; root.rally={200,0,200}
          plan('battleship',9,'frigate',12)
          for i=1,9 do produce(root,'battleship') end
          for i=1,12 do produce(root,'frigate') end
          for i=1,4 do step(10); arriveOrders() end
          step(10)
          assert(g.sent==1 and not g.fault,'sent='..g.sent..' '..tostring(g.fault))
        ''')

    def test_mixed_sizes_take_several_cells_and_never_overlap(self):
        self.runlua('''
          plan('tank',12,'heavy',3,'plane',6,'bomber',2)
          for i=1,12 do produce(root,'tank') end
          for i=1,3 do produce(root,'heavy') end
          for i=1,6 do produce(root,'plane') end
          for i=1,2 do produce(root,'bomber') end
          step(30); checkCells(); step(10); arriveOrders(); checkCells()
          assert(table.getn(g.grid.slots)==23 and g.grid.outside==0)
          step(10); assert(g.sent==1,'sent='..g.sent)
        ''')

    def test_unit_already_standing_on_its_cell_gets_no_order(self):
        self.runlua('''
          plan('tank',2)
          a=produce(root,'tank',50,50); step(30)
          b=produce(root,'tank'); step(30); arriveOrders(); step(10)
          assert(g.sent==1)
        ''')

    def test_occupied_exact_cell_inside_the_square_still_counts(self):
        self.runlua('''
          plan('tank',4)
          units={}
          for i=1,4 do table.insert(units,produce(root,'tank')) end
          step(30); arriveOrders()
          -- The engine could not put this one on its point: it stands two
          -- units aside with the Move still in the queue.
          local u=units[4]; local x,z=u.pos[1],u.pos[3]
          u.q={{commandType=2,x=x,y=0,z=z}}; u.pos={x+2,0,z}
          step(10); assert(g.sent==0)
          for i=1,7 do step(10) end
          assert(g.sent==1,'a unit inside the square must count')
        ''')


class ObstacleTests(V127Case):
    def test_structure_takes_cells_and_not_the_assembly(self):
        self.runlua('''
          plan('tank',9)
          building(500,47,47,2)
          units={}
          for i=1,9 do table.insert(units,produce(root,'tank')) end
          step(30); checkCells()
          assert(g.grid.outside==1,tostring(g.grid.outside))
          for _,s in ipairs(g.grid.slots) do
            assert(not (math.abs(s.x-47)<1.5 and math.abs(s.z-47)<1.5),'cell under the structure')
            assert(math.abs(s.x-50)<=6.1 and math.abs(s.z-50)<=6.1,'the extra cell must be adjacent')
          end
          assert(rt:Snapshot(1).outsideSquare==1)
          arriveOrders(); step(10); assert(g.sent==1)
        ''')

    def test_unreadable_zero_and_dead_objects_never_stop_the_assembly(self):
        self.runlua('''
          plan('tank',4)
          building(501,50,50,nil)
          building(502,50,50,0)
          local wreck=building(503,50,50,8); wreck.Dead=true
          local mobile=building(504,50,50,8); mobile.mobile=true
          for i=1,4 do produce(root,'tank') end
          step(30); assert(g.grid.outside==0 and table.getn(moves)==4)
          for i=1,3 do step(30) end
          assert(logCount('event=object_skipped reason=size_unreadable unit=501')==1)
          assert(logCount('event=object_skipped reason=zero_area unit=502')==1)
          assert(not logHas('unit=504'))
        ''')

    def test_new_structure_moves_only_the_cells_it_covers(self):
        self.runlua('''
          plan('tank',9)
          units={}
          for i=1,8 do table.insert(units,produce(root,'tank')) end
          step(30); arriveOrders(); step(10)
          local before=table.getn(moves)
          building(505,53,53,2); step(40)
          assert(table.getn(moves)-before<=1,'only the covered unit moves')
          assert(logHas('event=grid_blocked cells=1'))
          arriveOrders(); step(10)
          produce(root,'tank'); step(30); arriveOrders(); step(10)
          assert(g.sent==1)
        ''')

    def test_land_cells_avoid_water_and_no_room_is_reported(self):
        self.runlua('''
          function GetTerrainHeight(x,z) return x>51 and -20 or 0 end
          plan('tank',9)
          for i=1,9 do produce(root,'tank') end
          step(30); checkCells()
          for _,s in ipairs(g.grid.slots) do assert(s.x<=51,'land cell in water: '..s.x) end
          assert(g.grid.outside==3,tostring(g.grid.outside))
          arriveOrders(); step(10); assert(g.sent==1)
        ''')

    def test_group_without_any_usable_cell_still_goes_to_the_rally(self):
        self.runlua('''
          plan('frigate',2) -- the rally is on dry land
          for i=1,2 do produce(root,'frigate') end
          step(30); assert(g.grid.outside==2 and not g.fault)
          assert(moves[1].x==50 and moves[1].z==50)
        ''')

    def test_cell_cut_off_from_the_rally_is_replaced(self):
        self.runlua('''
          plan('tank',4)
          for i=1,4 do
            local u=produce(root,'tank')
            function u:CanPathTo(p) return not (p[1]>50 and p[3]>50) end
          end
          for i=1,3 do step(30) end
          assert(table.getn(moves)==4,tostring(table.getn(moves)))
          for _,m in ipairs(moves) do assert(not (m.x>50 and m.z>50)) end
          arriveOrders(); step(10); assert(g.sent==1)
        ''')

    def test_stuck_unit_is_named_and_does_not_hold_the_others(self):
        self.runlua('''
          plan('tank',3)
          stuck=produce(root,'tank'); function stuck:CanPathTo() return false end
          for i=1,2 do produce(root,'tank') end
          for i=1,15 do step(30); arriveOrders() end
          assert(table.getn(moves)==2,'others must be sent')
          assert(logCount('event=rally_unreachable')>=1 and logHas('unit='..stuck.id))
        ''')


class RallyTests(V127Case):
    def test_moving_the_rally_moves_the_squad_and_keeps_every_member(self):
        self.runlua('''
          plan('tank',9)
          units={}
          for i=1,8 do table.insert(units,produce(root,'tank')) end
          step(30); arriveOrders(); step(10)
          local before=table.getn(moves)
          action('rally',{},{150,0,150}); step(10)
          assert(table.getn(g.units)==8 and g.released==0,'the buffer must survive')
          assert(table.getn(moves)-before==8,'exactly one new order each')
          arriveOrders(); step(10)
          produce(root,'tank'); step(30); arriveOrders()
          local x0,x1,z0,z1=box(units)
          assert(x0>=147 and x1<=153 and z0>=147 and z1<=153)
          step(10); assert(g.sent==1)
        ''')

    def test_small_rally_shift_does_not_reshuffle_everybody(self):
        self.runlua('''
          plan('tank',5)
          for i=1,4 do produce(root,'tank') end
          step(30); arriveOrders(); step(10)
          local before=table.getn(moves)
          action('rally',{},{51,0,50}); step(10)
          assert(table.getn(moves)==before,'standing inside the square is enough')
        ''')

    def test_unit_on_its_way_to_the_same_cell_keeps_its_order(self):
        self.runlua('''
          plan('tank',4); a=produce(root,'tank'); step(30)
          local e=g.units[1]; local x,z=e.stage.target[1],e.stage.target[3]
          -- 2x2 cells of 3: this shift puts another cell on the same place
          action('rally',{},{x>50 and 53 or 47,0,50}); step(10)
          assert(table.getn(moves)==1,tostring(table.getn(moves)))
          assert(e.stage.target[1]==x and e.stage.target[3]==z and e.stage.center[1]==g.rally[1])
        ''')

    def test_neighbouring_groups_with_one_rally_do_not_share_cells(self):
        self.runlua('''
          plan('tank',4); first=g
          other=make(20,true); template(other); other.pos={90,0,20}
          function other:CanBuild() return true end
          assert(rt:Configure(1,other)); g=rt.current[1]; assert(g~=first)
          g.retryIdleMoves=false; setup(); plan('tank',4)
          for i=1,4 do produce(root,'tank'); produce(other,'tank') end
          for i=1,3 do step(30) end
          for _,a in ipairs(first.grid.slots) do for _,b in ipairs(g.grid.slots) do
            assert(math.abs(a.x-b.x)>=2.9 or math.abs(a.z-b.z)>=2.9,'shared cell')
          end end
        ''')

    def test_route_after_assembly_is_the_players_route(self):
        self.runlua('''
          plan('tank',2)
          produce(root,'tank'); produce(root,'tank')
          step(30); arriveOrders(); step(10); assert(g.sent==1)
          local out=dispatchCalls()
          assert(out[1][1]=='move' and out[1][3][1]==100 and out[1][3][3]==100)
          assert(out[2][1]=='patrol' and out[2][3][1]==120 and out[2][3][3]==120)
          local before=table.getn(calls)
          for i=1,10 do step(30) end
          assert(table.getn(calls)==before,'a sent squad is never commanded again')
        ''')

    def test_player_order_during_the_approach_releases_the_unit(self):
        self.runlua('''
          plan('tank',2); a=produce(root,'tank'); step(30)
          a.q={{commandType=2,x=300,y=0,z=300}}; a.moveTo=nil
          local before=table.getn(moves); step(10)
          assert(table.getn(g.units)==0 and table.getn(moves)==before and a.q[1].x==300)
        ''')


class TextTests(V127Case):
    def test_panel_lines_exist_in_both_languages(self):
        for lang in ('ru', 'us'):
            for key in ('outside_square', 'carrier_wait'):
                text = self.ev(f"L.Text('{key}',{{3}},'{lang}')")
                self.assertIn('3', text)
                self.assertNotIn(key, text)


if __name__ == '__main__':
    unittest.main()
