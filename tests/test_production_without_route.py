"""Production regression from game_28265594; no native engine claims."""
import unittest
import test_manager_production as fixture


class ProductionReadinessTests(unittest.TestCase):
    setUp=fixture.ManagerProductionTests.setUp
    runlua=fixture.ManagerProductionTests.runlua
    ev=fixture.ManagerProductionTests.ev
    prepare=fixture.ManagerProductionTests.prepare

    def no_route(self):
        self.prepare()
        self.runlua('g.route={}; for _,plan in ipairs(g.plans) do plan.route=nil end')

    def complete_demand(self):
        self.runlua('''
          rt:Tick(); a=build(root,101); b=build(root,102); handles[1].done=true
          rt:Tick(); c=build(root,103,'scout'); handles[2].done=true; rt:Tick()
        ''')

    def test_empty_mod_route_does_not_prevent_current_demand_order(self):
        self.no_route()
        self.runlua('''
          rt:Tick()
          assert(orders[1].bp=='tank' and orders[1].count==2)
          assert(g.production.issued.tank==2 and g.production.status=='waiting_native')
          assert(table.getn(g.route)==0 and table.getn(cleared)==0 and table.getn(factoryCalls)==1)
        ''')

    def test_user_log_composition_ten_url0107_orders_without_mod_route(self):
        self.no_route()
        self.runlua('''
          __blueprints.url0107={CategoriesHash={MOBILE=true}}
          function root:CanBuild(bp) return bp=='url0107' end
          rt:SavePlans(g,{{items={{blueprint='url0107',count=10}},repeats=4}},true)
          rt:Tick(); assert(orders[1].bp=='url0107' and orders[1].count==10)
          for i=1,10 do build(root,200+i,'url0107') end
          handles[1].done=true
          for i=1,500 do rt:Tick() end
          assert(table.getn(orders)==1 and g.production.status=='waiting_dispatch_route')
          assert(table.getn(g.units)==10 and g.sent==0)
        ''')

    def test_missing_rally_does_not_prevent_building_and_is_reported_separately(self):
        self.no_route()
        self.runlua('g.rally=nil; root.rally=nil; g.nativeRally=nil')
        self.complete_demand()
        self.runlua("assert(table.getn(orders)==2 and g.production.status=='waiting_rally' and not g.fault)")

    def test_filled_composition_waits_for_dispatch_without_prefetching_repeats(self):
        self.no_route()
        self.runlua('g.plans[1].repeats=99')
        self.complete_demand()
        self.runlua('''
          for i=1,500 do rt:Tick() end
          assert(table.getn(orders)==2 and orders[1].count==2 and orders[2].count==1)
          assert(g.production.status=='waiting_dispatch_route' and g.planRepeat==1 and g.sent==0)
        ''')

    def test_a_patrol_is_never_treated_as_a_player_order(self):
        # The inherited Patrol is route progress, not a player order: the squad
        # takes the unit over instead of releasing it as 'taken by the player'.
        self.no_route()
        self.complete_demand()
        self.runlua('''
          savedRootQueue=root.q
          for _,u in ipairs({a,b,c}) do u.q={{commandType=16,x=100,y=0,z=100}} end
          now=2001; rt:Tick()
          for i=1,50 do now=now+10; rt:Tick() end
          assert(g.production.blocked=='unknown_result')
          assert(root.q==savedRootQueue and not g.fault)
        ''')

    def test_player_order_releases_member_but_preserves_outstanding_reservation(self):
        self.no_route()
        self.complete_demand()
        self.runlua('''
          -- A recognized external command releases just this unit. It does
          -- not settle or erase the outstanding native tank reservation while
          -- the prior order may still exist.
          a.q={{commandType=10,x=200,y=0,z=200}}; saved=a.q
          local before = table.getn(cleared)
          rt:Tick(); for i=1,100 do rt:Tick() end
          assert(g.production.blocked=='unknown_result')
          assert(a.q==saved)
          assert(table.getn(cleared)==before)
          assert(table.getn(orders)==2 and g.production.issued.tank==2)
          assert(g.production.observedCounts.tank==2)
          assert(not g.fault)
        ''')

    def test_group_pause_and_list_completion_remain_real_production_gates(self):
        self.no_route()
        self.runlua('''
          g.paused=true; rt:Tick(); assert(g.production.status=='group_paused' and table.getn(orders)==0)
          g.paused=false; g.completed=true; rt:Tick(); assert(g.production.status=='list_completed' and table.getn(orders)==0)
          g.completed=false; rt:Tick(); assert(table.getn(orders)==1)
        ''')

    def test_edit_before_first_native_issue_does_not_permanently_lock_production(self):
        self.no_route()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=10}},repeats=1}},true)
          assert(not g.production.blocked)
          rt:Tick(); assert(table.getn(orders)==1 and orders[1].count==10)
        ''')

    def test_edit_after_native_issue_still_blocks_ambiguous_replacement(self):
        self.no_route()
        self.runlua('''
          rt:Tick()
          rt:SavePlans(g,{{items={{blueprint='tank',count=10}},repeats=1}},true)
          for i=1,500 do rt:Tick() end
          assert(g.production.blocked=='plan_changed' and table.getn(orders)==1)
        ''')

    def test_rally_adoption_with_candidates_cannot_start_blind_refill(self):
        self.no_route()
        self.complete_demand()
        self.runlua('''
          root.rally={250,0,250}
          for i=1,5 do now=now+10; rt:Tick() end
          -- Rally is geometry only: exact live members remain registered and
          -- no replacement order is made merely because the marker moved.
          assert(table.getn(g.units)==3 and g.released==0)
          assert(g.production.blocked=='unknown_result' and table.getn(orders)==2)
          assert(root.rally[1]==250)
        ''')

    def test_explicit_withdrawal_keeps_live_issue_reservation(self):
        self.no_route()
        self.complete_demand()
        self.runlua('''
          result=rt:Action(1,'release',{a},nil,{groupId=g.id})
          assert(result.key=='released'); rt:Tick()
          assert(table.getn(orders)==2 and g.production.issued.tank==2)
          assert(g.production.observedCounts.tank==2)
          assert(g.production.blocked=='unknown_result' and table.getn(cleared)==0)
        ''')

    def test_request_is_logged_once_while_native_handle_is_pending(self):
        self.no_route()
        self.runlua('''
          logs={}; for i=1,500 do rt:Tick() end
          local n=0; for _,line in ipairs(logs) do if string.find(line,'event=production_request',1,true) then n=n+1 end end
          assert(n==1 and table.getn(orders)==1)
        ''')

    def test_native_build_count_blocks_append_even_if_queue_snapshot_is_empty(self):
        self.no_route()
        self.runlua('''
          function root:GetNumBuildOrders() return 1 end
          rt:Tick()
          assert(table.getn(orders)==0 and g.production.status=='waiting_queue')
        ''')

    def test_native_build_count_blocks_enable_even_if_queue_snapshot_is_empty(self):
        self.no_route()
        self.runlua('''
          request('production_disable')
          function root:GetNumBuildOrders() return 1 end
          local result=request('production_enable',{nativeRepeat=false})
          assert(result.key=='production_queue_busy' and table.getn(orders)==0)
        ''')

    def test_lost_units_reopen_the_deficit_instead_of_closing_it_forever(self):
        # game_28266541: 10 units were ordered, all left for the patrol and none
        # arrived. The ledger must not treat "ordered" as "delivered" - it has to
        # open the deficit again so a new squad can be produced.
        self.no_route()
        self.runlua('''
          rt:Tick()
          g.production.waiting=nil      -- the native request is done
          g.production.issued.tank=0    -- ...and it was fully attributed
          local before=table.getn(orders)
          for i=1,3 do now=now+10; rt:Tick() end
          assert(table.getn(orders)>before, 'deficit must reopen')
        ''')

    def test_zero_native_result_is_ambiguous_and_never_retried(self):
        self.no_route()
        self.runlua("""
          attempts=0
          function IssueBuildFactory(units,bp,n) attempts=attempts+1; return 0 end
          rt:Tick(); assert(attempts==1 and g.production.blocked=='unknown_result')
          assert(g.production.issued.tank==2)
          for i=1,50 do now=now+10; rt:Tick() end
          -- The tank reservation is never repeated; the independent scout
          -- deficit is allowed through once while the shared queue is empty.
          assert(attempts==2 and g.production.issued.tank==2 and g.production.issued.scout==1)
        """)

    def test_old_unconfirmed_order_is_never_automatically_duplicated(self):
        self.no_route()
        self.runlua("""
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          rt:Tick()
          g.production.waiting=nil
          g.production.issued.tank=3
          g.production.issuedAt.tank=GetGameTick()
          local before=0; for _,o in ipairs(orders) do if o.bp=='tank' then before=before+1 end end
          for i=1,1900 do now=now+10; rt:Tick() end
          local after=0; for _,o in ipairs(orders) do if o.bp=='tank' then after=after+1 end end
          assert(after==before and g.production.issued.tank==3)
          assert(g.production.blocked=='unknown_result' and not g.fault)
        """)

    def test_transient_repeat_latch_clears_by_itself(self):
        # 'native_repeat' describes a live setting, not an unknown native result:
        # once the player turns repeat off production must resume on its own.
        self.no_route()
        self.runlua('''
          rt:Tick()
          g.production.blocked='native_repeat'
          g.production.nativeRepeat=true
          root.PSGNativeRepeat=false
          for i=1,3 do now=now+10; rt:Tick() end
          assert(g.production.blocked==nil, 'repeat latch must clear')
        ''')

    def test_ambiguous_result_latches_are_never_auto_cleared(self):
        # These guard against re-ordering a native request of unknown fate.
        self.no_route()
        self.runlua('''
          rt:Tick()
          for _,cause in ipairs({'unknown_result','unattributed_build','build_cancelled',
                                 'rally_changed','plan_changed'}) do
            g.production.blocked=cause; g.production.status=cause
            for i=1,50 do now=now+10; rt:Tick() end
            assert(g.production.blocked==cause, 'must stay latched: '..cause)
          end
        ''')
