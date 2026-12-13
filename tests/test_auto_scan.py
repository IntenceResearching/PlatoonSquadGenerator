"""Bounded passive scanner: mocks are not native timing/FPS evidence."""
import unittest
import test_playtest_runtime as runtime_fixture
import test_playtest_integration as ui_fixture


class AutoScanTests(unittest.TestCase):
    setUp=runtime_fixture.PlaytestRuntimeTests.setUp
    runlua=runtime_fixture.PlaytestRuntimeTests.runlua

    def prepare(self,count=12):
        self.runlua('''
          setup(); units={}; reads={}
          for i=1,%d do
            local u=build(root,100+i); units[i]=u
            function u:GetCommandQueue() reads[self.id]=(reads[self.id] or 0)+1; return self.q end
          end
          logs={}
          function scan(t) now=t; rt:AutoScanTick() end
          function scanLines()
            local n=0; for _,s in ipairs(logs) do if string.find(s,'[PSG_AUTO_SCAN]',1,true) then n=n+1 end end; return n
          end
        ''' % count)

    def test_enabled_by_default_reads_only_four_targets_per_ten_ticks(self):
        self.prepare()
        self.runlua('''
          scan(0); n=0; for _,count in pairs(reads) do n=n+count end
          assert(n==3 and rt:Snapshot(1).autoScan=='on')
          scan(0); scan(5); total=0; for _,count in pairs(reads) do total=total+count end; assert(total==n)
          scan(10); total=0; for _,count in pairs(reads) do total=total+count end; assert(total-n==4)
        ''')

    def test_round_robin_reaches_beyond_first_eight_and_multiple_groups(self):
        self.prepare(20)
        self.runlua('''
          other=make(30,true); template(other); rt:Configure(1,other); second=rt.current[1]
          secondReads=0; function other:GetCommandQueue() secondReads=secondReads+1; return self.q end
          for t=0,100,10 do scan(t) end
          for i=1,20 do assert(reads[100+i]) end
          assert(secondReads>0)
        ''')

    def test_changes_log_phase_position_queue_without_modifying_any_orders(self):
        self.prepare(1)
        self.runlua('''
          original=units[1].q; rootQueue=root.q; oldRevision=g.revision
          scan(0); before=scanLines()
          units[1].q={{commandType=16,x=100,y=0,z=120}}; changed=units[1].q; g.units[1].phase='rally'
          scan(10); found=false
          for _,s in ipairs(logs) do if string.find(s,'entity=101',1,true) and string.find(s,'type=16',1,true) then found=true end end
          assert(found and scanLines()>before and units[1].q==changed and root.q==rootQueue and g.revision==oldRevision)
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_unchanged_samples_are_deduplicated_until_heartbeat(self):
        self.prepare(1)
        self.runlua('''
          scan(0); n=scanLines(); scan(10); scan(90); assert(scanLines()==n)
          scan(100); assert(scanLines()>n)
        ''')

    def test_released_foreign_dead_and_world_units_are_not_scanned(self):
        self.prepare(3)
        self.runlua('''
          units[1].army=2; units[2].Dead=true
          g.units={g.units[1],g.units[2]} -- third is already released
          function GetListOfUnits() error('no world scan') end
          scan(0); assert(not reads[101] and not reads[102] and not reads[103])
        ''')

    def test_clear_and_disable_stop_candidate_observation(self):
        self.prepare(1)
        self.runlua('''
          rt:ClearSquads(g); scan(0); assert(not reads[101])
          local before=scanLines(); rt:Action(1,'disable',{},nil,{groupId=g.id}); scan(10)
          assert(scanLines()==before)
        ''')

    def test_native_getter_error_does_not_fault_group_or_repeat_spam(self):
        self.prepare(1)
        self.runlua("units[1].GetCommandQueue=function(self) error('getter') end")
        self.runlua('''
          scan(0); before=scanLines(); scan(10)
          assert(not g.fault and not g.paused and scanLines()==before)
          found=false; for _,s in ipairs(logs) do if string.find(s,'read_failed=true',1,true) then found=true end end; assert(found)
        ''')

    def test_truncation_and_per_tick_log_bound(self):
        self.prepare(4)
        self.runlua('''
          for _,u in ipairs(units) do u.q={}; for i=1,100 do u.q[i]={commandType=16,x=i,z=i} end end
          scan(0); assert(scanLines()<=20)
          found=false; for _,s in ipairs(logs) do if string.find(s,'truncated=true',1,true) then found=true end end; assert(found)
        ''')

    def test_log_limit_and_explicit_restart_have_bounded_cache(self):
        self.prepare(1)
        self.runlua('''
          local s=rt:AutoScanState(); s.samples=1200
          scan(0); assert(s.exhausted and scanLines()==1 and rt:Snapshot(1).autoScan=='limit')
          scan(10); assert(scanLines()==1)
          assert(rt:Action(1,'auto_scan',{},nil,{value=true}).key=='auto_scan_started')
          scan(20); assert(rt:AutoScanState().samples>0)
          for i=1,200 do
            local u=make(1000+i,false); rt:AutoScanObject(g,u,'exit',10,'candidate')
          end
          local n=0; for _ in pairs(rt:AutoScanState().cache) do n=n+1 end; assert(n<=64)
        ''')

    def test_toggle_off_stops_reads_and_invalid_value_is_not_accepted(self):
        self.prepare(1)
        self.runlua('''
          assert(rt:Action(1,'auto_scan',{},nil,{value='false'}).key=='invalid_plan')
          rt:Action(1,'auto_scan',{},nil,{value=false}); scan(0)
          assert(not reads[101] and rt:Snapshot(1).autoScan=='off')
          rt:Action(1,'auto_scan',{},nil,{value=true}); scan(10); assert(reads[101])
        ''')

    def test_tick_scans_before_queue_based_retirement(self):
        # A same-length queue that is still a baseline suffix is engine progress,
        # not a player order, so the candidate stays buffered. A real player
        # order (queue no longer a suffix) retires it - but the scan must have
        # read the queue first, so the retirement is logged from fresh data.
        self.prepare(1)
        self.runlua('''
          g.units[1].phase='rally'; g.units[1].rally={50,0,50}
          units[1].q={{commandType=16,x=120,y=0,z=120}}
          now=30; rt:Tick(); assert(reads[101] and table.getn(g.units)==1)
          local old=reads[101]
          units[1].q={{commandType=1}}
          now=40; rt:Tick(); assert(reads[101]>old and table.getn(g.units)==0)
        ''')


class AutoScanUITests(unittest.TestCase):
    setUp=ui_fixture.PlaytestUITests.setUp
    runlua=ui_fixture.PlaytestUITests.runlua

    def test_global_toggle_does_not_address_stale_deleted_group(self):
        self.runlua('''
          Update({army=1,snapshot={id=3,state='off',autoScan='on',items={},plans={},catalogue={},route={}}})
          buttons['Авто-скан']:OnClick()
          assert(sent[1].Args.action=='auto_scan' and sent[1].Args.value==false and not sent[1].Args.groupId)
          Update({army=1,snapshot={state='none',autoScan='limit',items={},plans={},catalogue={},route={}}})
          buttons['Авто-скан']:OnClick(); assert(sent[2].Args.value==true)
        ''')
