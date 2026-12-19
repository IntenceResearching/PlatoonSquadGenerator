"""v108 UI geometry, global-mode sync, reply timing and native-state safety."""
from pathlib import Path
from unittest.mock import patch
import unittest
from lupa.lua51 import LuaRuntime
import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / 'experiments/rally-108/PlatoonSquadGenerator'


class OverlayPaths:
    def __truediv__(self, name):
        if name in ('lua/ui.lua', 'lua/localization.lua', 'lua/chain_diagnostics.lua'):
            return OVERLAY / name
        return ROOT / 'mods/current/PlatoonSquadGenerator' / name


class InfluenceUITests(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)

    def snapshot(self, mode='green', revision=3):
        self.runlua(f'''
          Update({{army=1,groups={{{{id=1,rootEntityId=10,status='running',factories={{ {{entityId=10}} }} }}}},
            snapshot={{id=1,entityId=10,state='running',revision=7,influenceMode='{mode}',
              influenceRevision={revision},items={{}},route={{}},plans={{}},catalogue={{'tank'}},
              production={{enabled=false}},total=0}}}})
        ''')

    def test_four_switches_fit_and_influence_is_global_addressed(self):
        self.snapshot()
        self.runlua('''
          local influence=buttons['Влияние']; assert(influence)
          assert(influence.Right()<=influence.parent.Right()+1)
          assert(influence.Bottom()<=influence.parent.Bottom()+1)
          local row=influence.Top(); local count=0
          for _,c in ipairs(controls) do
            if c.parent==influence.parent and c.Top()==row and c.Width()>0 then count=count+1 end
          end
          assert(count==4,'expected four group-page switches, got '..count)
          influence:OnClick()
          local args=sent[table.getn(sent)].Args
          assert(args.action=='influence_cycle' and args.groupId==1)
          assert(args.expectedRevision==7 and args.expectedInfluenceRevision==3)
          assert(type(args.requestId)=='number')
        ''')

    def test_editor_row_and_narrow_groups_row_stay_inside_their_pages(self):
        self.snapshot()
        self.runlua('''
          buttons['Составы']:OnClick()
          local move=buttons['Move-приказ']; assert(move)
          local page=move.parent; local row=move.Top(); local count=0
          for _,c in ipairs(controls) do
            if c.parent==page and c.Top()==row and c.Width()>0 then
              count=count+1
              assert(c.Right()<=page.Right()+1 and c.Bottom()<=page.Bottom()+1)
            end
          end
          assert(count==3,'v108 must not disturb the three editor switches: '..count)
          assert(buttons['Влияние'].parent~=page,'influence is not duplicated in the editor')
        ''')
        self.fixture_width = 600
        self.setUp()
        self.snapshot()
        self.runlua('''
          local influence=buttons['Влияние']; local page=influence.parent
          local row=influence.Top(); local count=0
          for _,c in ipairs(controls) do
            if c.parent==page and c.Top()==row and c.Width()>0 then
              count=count+1
              assert(c.Left()>=page.Left()-1 and c.Right()<=page.Right()+1)
              assert(c.Bottom()<=page.Bottom()+1)
            end
          end
          assert(count==4,'narrow groups row must retain four switches: '..count)
        ''')

    def test_mode_label_comes_from_snapshot_including_root_lost(self):
        self.snapshot('yellow', 4)
        self.runlua('''
          assert(string.find(buttons['Влияние'].label.text,'Жёлтый',1,true))
          Update({army=1,snapshot={id=1,state='fault',rootLost=true,revision=8,
            influenceMode='red',influenceRevision=5,items={},route={},plans={},catalogue={}}})
          assert(string.find(buttons['Влияние'].label.text,'Красный',1,true))
        ''')

    def test_late_reply_cannot_replace_or_release_a_newer_press(self):
        self.snapshot()
        self.runlua('''
          local influence=buttons['Влияние']
          influence:OnClick(); local first=sent[1].Args.requestId
          overlay:OnFrame(5) -- timeout permits a deliberate retry
          influence:OnClick(); assert(table.getn(sent)==2)
          local second=sent[2].Args.requestId; assert(second>first)
          function reply(id,mode,revision)
            Update({army=1,requestId=id,
              groups={{id=1,rootEntityId=10,status='running',factories={{entityId=10}}}},
              snapshot={id=1,entityId=10,state='running',revision=7,influenceMode=mode,
                influenceRevision=revision,items={},route={},plans={},catalogue={},production={enabled=false}},
              message={key='influence_'..mode,args={}}})
          end
          reply(first,'yellow',4)
          assert(string.find(influence.label.text,'Зелёный',1,true),'late snapshot replaced newer state')
          local n=table.getn(sent); influence:OnClick()
          assert(table.getn(sent)==n,'late reply released the newer pending press')
          reply(second,'red',5)
          assert(string.find(influence.label.text,'Красный',1,true))
          influence:OnClick(); assert(table.getn(sent)==n+1)
        ''')

    def test_durable_save_reply_still_releases_the_next_save(self):
        self.snapshot()
        self.runlua('''
          buttons['Составы']:OnClick(); buttons['+ Сквад']:OnClick()
          buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.action=='plans_save')
          local id=sent[1].Args.requestId
          local plan={items={{blueprint='tank',count=1}},repeats=1,formation='GrowthFormation'}
          local snap={id=1,entityId=10,state='running',revision=8,influenceMode='green',
            influenceRevision=0,items={},route={},plans={plan},catalogue={'tank'},production={enabled=false}}
          local groups={{id=1,rootEntityId=10,status='running',factories={{entityId=10}}}}
          local reply={army=1,requestId=id,snapshot=snap,groups=groups,message={key='plans_saved',args={}}}
          Update({army=1,requestId=id,snapshot=snap,groups=groups,
            message={key='plans_saved',args={}},replies={reply}})
          buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==2,'durable save reply left pendingSave set')
          assert(sent[2].Args.action=='plans_save' and sent[2].Args.requestId>id)
        ''')

    def test_order_hint_hook_supports_faf_strict_module_globals(self):
        source = (OVERLAY / 'lua/ui.lua').read_text(encoding='utf-8')
        hook = source.split('local function InstallOrderHint()', 1)[1].split('\nfunction Create(metadata)', 1)[0]
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().PSGChainDiagnostics108 = lua.execute(
            (OVERLAY / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        lua.execute('''
          table.getn=function(t) return #t end
          calls=0; callbacks=0
          cm={OnCommandIssued=function(cmd) calls=calls+1; received=cmd; return 42 end}
          setmetatable(cm,{__index=function(t,k)
            error('access to nonexistent global variable "'..k..'"',2)
          end})
          function import(path) assert(path=='/lua/ui/game/commandmode.lua'); return cm end
          function GetSelectedUnits() return {{GetEntityId=function() return 123 end}} end
          function SimCallback(data,selected) callbacks=callbacks+1; hint=data; flag=selected end
        ''')
        lua.execute('local D=rawget(_G,"PSGChainDiagnostics108")\nlocal function InstallOrderHint()' + hook + '\ninstall=InstallOrderHint')
        lua.execute('install(); install(); cmd={}; result=cm.OnCommandIssued(cmd)')
        self.assertEqual(lua.eval('calls'), 1)
        self.assertTrue(lua.eval('received==cmd'))
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('callbacks'), 1)
        self.assertEqual(lua.eval('hint.Args.action'), 'orderHint')
        self.assertEqual(lua.eval('hint.Args.ids[1]'), '123')
        self.assertTrue(lua.eval('flag and rawget(cm,"psgOrderHint")==true'))

    def test_recursive_click_error_has_full_path_and_only_one_send(self):
        self.snapshot()
        self.runlua('''
          local button=buttons['Влияние']
          local original=SimCallback
          sendCalls=0
          function SimCallback(...) sendCalls=sendCalls+1; error('ui_send_probe',0) end
          local errorBefore=PSGChainDiagnostics108.ErrorCount
          button:OnClick()
          SimCallback=original
          assert(sendCalls==1,'click error duplicated the native request')
          local diagnostic=PSGChainDiagnostics108
          local found=nil
          for _,text in ipairs(messages) do
            local at=string.find(text,'[PSG_CHAIN]',1,true)
            if at then
              local parsed=diagnostic.Parse(string.sub(text,at))
              if parsed and string.find(parsed.cause,'ui_send_probe',1,true) then found=parsed end
            end
          end
          assert(found and found.path=='ui.Button.influence_toggle.dispatch>ui.Button.influence_toggle>ui.Send')
          assert(diagnostic.ErrorCount==errorBefore+1 and diagnostic.ActiveDepth()==0)
        ''')

    def test_influence_has_no_native_pause_or_repeat_writer(self):
        ui = (OVERLAY / 'lua/ui.lua').read_text(encoding='utf-8')
        runtime = (OVERLAY / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertNotIn('SetRepeatQueue', ui)
        self.assertNotIn('ProcessInfo', ui)
        self.assertNotIn('SetPaused', runtime)


class OrderHintInstallationTests(unittest.TestCase):
    """Failure atomicity and observable installation states for the UI hook."""

    def setUp(self):
        source = (OVERLAY / 'lua/ui.lua').read_text(encoding='utf-8')
        self.hook = source.split('local function InstallOrderHint()', 1)[1].split('\nfunction Create(metadata)', 1)[0]

    def reload(self, lua):
        lua.execute('local D=rawget(_G,"PSGChainDiagnostics108")\n'
                    'local function InstallOrderHint()' + self.hook + '\ninstall=InstallOrderHint')

    def make_lua(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().PSGChainDiagnostics108 = lua.execute(
            (OVERLAY / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        lua.globals().D = lua.globals().PSGChainDiagnostics108
        lua.execute('''
          table.getn=function(t) return #t end
          logs={}; callbacks=0; previousCalls=0; wrapCalls=0
          function LOG(text) table.insert(logs,text) end
          function WARN(text) table.insert(logs,text) end
          function GetSelectedUnits() return {{GetEntityId=function() return 123 end}} end
          function SimCallback(data,selected) callbacks=callbacks+1; hint=data; flag=selected end
          original=function(cmd) previousCalls=previousCalls+1; received=cmd; return 42 end
          cm={OnCommandIssued=original}
          function import(path) assert(path=='/lua/ui/game/commandmode.lua'); return cm end
          realWrap=D.Wrap
        ''')
        self.reload(lua)
        return lua

    def test_wrap_throw_leaves_no_marker_and_retry_installs_once(self):
        lua = self.make_lua()
        lua.execute('''
          D.Wrap=function(...) wrapCalls=wrapCalls+1; error('wrap_denied',0) end
          ok1,err1=pcall(install)
          marker1=rawget(cm,'psgOrderHint'); same1=cm.OnCommandIssued==original
          D.Wrap=realWrap
          ok2,err2=pcall(install); installedHandler=cm.OnCommandIssued
          install() -- repeated installation must not wrap the wrapper again
          result1=cm.OnCommandIssued({}); result2=cm.OnCommandIssued({})
        ''')
        self.assertFalse(lua.eval('ok1'))
        self.assertIsNone(lua.eval('marker1'))
        self.assertTrue(lua.eval('same1'))
        self.assertTrue(lua.eval('ok2'), lua.eval('err2'))
        self.assertTrue(lua.eval('rawget(cm,"psgOrderHint")==true'))
        self.assertTrue(lua.eval('installedHandler==cm.OnCommandIssued'))
        self.assertEqual(lua.eval('wrapCalls'), 1)
        self.assertEqual(lua.eval('previousCalls'), 2)
        self.assertEqual(lua.eval('callbacks'), 2)
        self.assertEqual(lua.eval('result1'), 42)
        self.assertEqual(lua.eval('result2'), 42)

    def test_nil_wrapper_is_rejected_without_erasing_previous_handler(self):
        lua = self.make_lua()
        lua.execute('''
          D.Wrap=function(...) wrapCalls=wrapCalls+1; return nil end
          ok1,err1=pcall(install)
          marker1=rawget(cm,'psgOrderHint'); same1=cm.OnCommandIssued==original
          D.Wrap=realWrap
          ok2,err2=pcall(install); handlerType=type(cm.OnCommandIssued)
        ''')
        self.assertFalse(lua.eval('ok1'))
        self.assertIsNone(lua.eval('marker1'))
        self.assertTrue(lua.eval('same1'))
        self.assertTrue(lua.eval('ok2'), lua.eval('err2'))
        self.assertEqual(lua.eval('handlerType'), 'function')
        lua.execute('result=cm.OnCommandIssued({})')
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('previousCalls'), 1)
        self.assertEqual(lua.eval('callbacks'), 1)

    def test_assignment_refusal_leaves_no_marker_and_retry_reinstalls(self):
        lua = self.make_lua()
        lua.execute('''
          failAssignment=true; assignmentCalls=0; markerAtAssignment='not-assigned'
          cm=setmetatable({}, {
            __index=function(t,k)
              if k=='OnCommandIssued' then return original end
              return nil
            end,
            __newindex=function(t,k,v)
              if k=='OnCommandIssued' then
                assignmentCalls=assignmentCalls+1
                markerAtAssignment=tostring(rawget(t,'psgOrderHint'))
                if failAssignment then error('assignment_denied',0) end
                rawset(t,k,v); return
              end
              rawset(t,k,v)
            end
          })
          ok1,err1=pcall(install)
          marker1=rawget(cm,'psgOrderHint'); at1=markerAtAssignment
          failAssignment=false
          ok2,err2=pcall(install)
          marker2=rawget(cm,'psgOrderHint'); rawHandler=rawget(cm,'OnCommandIssued')~=nil
        ''')
        self.assertFalse(lua.eval('ok1'))
        self.assertIsNone(lua.eval('marker1'))
        self.assertEqual(lua.eval('at1'), 'nil')
        self.assertTrue(lua.eval('ok2'), lua.eval('err2'))
        self.assertTrue(lua.eval('marker2 and rawHandler'))
        # The refused first assignment is followed by a rollback attempt;
        # the successful retry is the third call.
        self.assertEqual(lua.eval('assignmentCalls'), 3)
        lua.execute('result=cm.OnCommandIssued({})')
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('previousCalls'), 1)
        self.assertEqual(lua.eval('callbacks'), 1)

    def test_silent_assignment_refusal_is_not_reported_as_installed(self):
        lua = self.make_lua()
        lua.execute('''
          allowAssignment=false; assignmentCalls=0
          cm=setmetatable({}, {
            __index=function(t,k)
              if k=='OnCommandIssued' then return original end
              return nil
            end,
            __newindex=function(t,k,v)
              if k=='OnCommandIssued' then
                assignmentCalls=assignmentCalls+1
                if allowAssignment then rawset(t,k,v) end
                return
              end
              rawset(t,k,v)
            end
          })
          ok1,err1=pcall(install)
          marker1=rawget(cm,'psgOrderHint'); same1=cm.OnCommandIssued==original
          installed1=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_install status=installed',1,true) then installed1=installed1+1 end
          end
          allowAssignment=true
          ok2,err2=pcall(install)
          marker2=rawget(cm,'psgOrderHint'); rawHandler=rawget(cm,'OnCommandIssued')~=nil
        ''')
        self.assertFalse(lua.eval('ok1'))
        self.assertIsNone(lua.eval('marker1'))
        self.assertTrue(lua.eval('same1'))
        self.assertEqual(lua.eval('installed1'), 0)
        self.assertTrue(lua.eval('ok2'), lua.eval('err2'))
        self.assertTrue(lua.eval('marker2 and rawHandler'))
        # Silent refusal also gets one rollback attempt before the retry.
        self.assertEqual(lua.eval('assignmentCalls'), 3)

    def test_hint_error_has_attempt_but_no_returned_event_and_preserves_order(self):
        lua = self.make_lua()
        lua.execute('''
          function SimCallback(data,selected)
            callbacks=callbacks+1; error('hint_submit_denied',0)
          end
          install(); result=cm.OnCommandIssued({})
          function eventCount(event)
            local n=0
            for _,text in ipairs(logs) do
              if string.find(text,event,1,true) then n=n+1 end
            end
            return n
          end
          attempts=eventCount('order_hint_submit status=attempt')
          returned=eventCount('order_hint_submit status=returned')
          failed=eventCount('order_hint_submit status=failed')
        ''')
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('previousCalls'), 1)
        self.assertEqual(lua.eval('callbacks'), 1)
        self.assertEqual(lua.eval('attempts'), 1)
        self.assertEqual(lua.eval('returned'), 0)
        self.assertEqual(lua.eval('failed'), 1)
        self.assertEqual(lua.eval('D.ActiveDepth()'), 0)

    def test_reload_skips_existing_hook_and_logs_each_observed_stage(self):
        lua = self.make_lua()
        lua.execute('install(); firstHandler=cm.OnCommandIssued')
        self.reload(lua)
        lua.execute('''
          install(); secondHandler=cm.OnCommandIssued
          result1=cm.OnCommandIssued({}); result2=cm.OnCommandIssued({})
          function eventCount(event)
            local n=0
            for _,text in ipairs(logs) do
              if string.find(text,event,1,true) then n=n+1 end
            end
            return n
          end
          installedEvents=eventCount('order_hint_install status=installed')
          skippedEvents=eventCount('order_hint_install status=skipped reason=marker_present')
          invokedEvents=eventCount('order_hint_wrapper status=invoked')
          attemptEvents=eventCount('order_hint_submit status=attempt')
          returnedEvents=eventCount('order_hint_submit status=returned')
        ''')
        self.assertTrue(lua.eval('firstHandler==secondHandler'))
        self.assertEqual(lua.eval('previousCalls'), 2)
        self.assertEqual(lua.eval('callbacks'), 2)
        self.assertEqual(lua.eval('result1'), 42)
        self.assertEqual(lua.eval('result2'), 42)
        self.assertEqual(lua.eval('installedEvents'), 1)
        self.assertEqual(lua.eval('skippedEvents'), 1)
        self.assertEqual(lua.eval('invokedEvents'), 2)
        self.assertEqual(lua.eval('attemptEvents'), 2)
        self.assertEqual(lua.eval('returnedEvents'), 2)

    def test_readback_failure_rolls_back_assigned_wrapper_and_retry_reuses_journal(self):
        lua = self.make_lua()
        lua.execute('''
          nativeRawget=rawget; failReadback=true
          rawget=function(t,k)
            if t==cm and k=='OnCommandIssued' and failReadback
                and nativeRawget(t,k)~=original then
              error('readback_denied',0)
            end
            return nativeRawget(t,k)
          end
          D.Wrap=function(...) wrapCalls=wrapCalls+1; return realWrap(...) end
          ok1,err1=pcall(install)
          failReadback=false
          handlerAfterFailure=cm.OnCommandIssued
          marker1=nativeRawget(cm,'psgOrderHint')
          journal1=nativeRawget(cm,'psgOrderHintPending')
          ok2,err2=pcall(install)
          journal2=nativeRawget(cm,'psgOrderHintPending')
          result=cm.OnCommandIssued({})
          function eventCount(event)
            local n=0
            for _,text in ipairs(logs) do
              if string.find(text,event,1,true) then n=n+1 end
            end
            return n
          end
          invokedEvents=eventCount('order_hint_wrapper status=invoked')
          rolledBackEvents=eventCount('order_hint_install status=rolled_back')
        ''')
        self.assertFalse(lua.eval('ok1'))
        self.assertTrue(lua.eval('handlerAfterFailure==original'),
                        'readback failure left the assigned wrapper active')
        self.assertIsNone(lua.eval('marker1'))
        self.assertTrue(lua.eval("type(journal1)=='table'"),
                        'retry journal was not retained after partial installation')
        self.assertTrue(lua.eval('ok2'), lua.eval('err2'))
        self.assertIsNone(lua.eval('journal2'))
        self.assertEqual(lua.eval('wrapCalls'), 1,
                         'retry wrapped the already assigned wrapper again')
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('previousCalls'), 1)
        self.assertEqual(lua.eval('callbacks'), 1)
        self.assertEqual(lua.eval('invokedEvents'), 1)
        self.assertEqual(lua.eval('rolledBackEvents'), 1)

    def test_marker_write_failure_rolls_back_and_retry_does_not_duplicate_hint(self):
        lua = self.make_lua()
        lua.execute('''
          nativeRawset=rawset; nativeRawget=rawget; failMarker=true
          rawset=function(t,k,v)
            if t==cm and k=='psgOrderHint' and v~=nil and failMarker then
              error('marker_denied',0)
            end
            return nativeRawset(t,k,v)
          end
          D.Wrap=function(...) wrapCalls=wrapCalls+1; return realWrap(...) end
          ok1,err1=pcall(install)
          failMarker=false
          handlerAfterFailure=cm.OnCommandIssued
          marker1=nativeRawget(cm,'psgOrderHint')
          journal1=nativeRawget(cm,'psgOrderHintPending')
          ok2,err2=pcall(install)
          journal2=nativeRawget(cm,'psgOrderHintPending')
          result=cm.OnCommandIssued({})
          function eventCount(event)
            local n=0
            for _,text in ipairs(logs) do
              if string.find(text,event,1,true) then n=n+1 end
            end
            return n
          end
          invokedEvents=eventCount('order_hint_wrapper status=invoked')
          attemptEvents=eventCount('order_hint_submit status=attempt')
          returnedEvents=eventCount('order_hint_submit status=returned')
        ''')
        self.assertFalse(lua.eval('ok1'))
        self.assertTrue(lua.eval('handlerAfterFailure==original'),
                        'marker failure left the assigned wrapper active')
        self.assertIsNone(lua.eval('marker1'))
        self.assertTrue(lua.eval("type(journal1)=='table'"))
        self.assertTrue(lua.eval('ok2'), lua.eval('err2'))
        self.assertIsNone(lua.eval('journal2'))
        self.assertEqual(lua.eval('wrapCalls'), 1)
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('previousCalls'), 1)
        self.assertEqual(lua.eval('callbacks'), 1)
        self.assertEqual(lua.eval('invokedEvents'), 1)
        self.assertEqual(lua.eval('attemptEvents'), 1)
        self.assertEqual(lua.eval('returnedEvents'), 1)

    def test_failed_rollback_retains_journal_and_retry_does_not_double_wrap(self):
        lua = self.make_lua()
        lua.execute('''
          store={handler=original}; denyPrevious=true; failMarker=true
          cm=setmetatable({}, {
            __index=function(t,k)
              if k=='OnCommandIssued' then return store.handler end
              return nil
            end,
            __newindex=function(t,k,v)
              if k=='OnCommandIssued' then
                if denyPrevious and v==original then error('rollback_denied',0) end
                store.handler=v; return
              end
              rawset(t,k,v)
            end
          })
          nativeRawget=rawget; nativeRawset=rawset
          rawget=function(t,k)
            if t==cm and k=='OnCommandIssued' then return store.handler end
            return nativeRawget(t,k)
          end
          rawset=function(t,k,v)
            if t==cm and k=='psgOrderHint' and v~=nil and failMarker then
              error('marker_denied',0)
            end
            return nativeRawset(t,k,v)
          end
          D.Wrap=function(...) wrapCalls=wrapCalls+1; return realWrap(...) end
          ok1,err1=pcall(install)
          partialHandler=store.handler
          marker1=nativeRawget(cm,'psgOrderHint')
          journal1=nativeRawget(cm,'psgOrderHintPending')
          rollbackFailed=0; installed1=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_install status=rollback_failed',1,true)
                then rollbackFailed=rollbackFailed+1 end
            if string.find(text,'order_hint_install status=installed',1,true)
                then installed1=installed1+1 end
          end
          denyPrevious=false; failMarker=false
          ok2,err2=pcall(install)
          result=cm.OnCommandIssued({})
        ''')
        self.assertFalse(lua.eval('ok1'))
        self.assertTrue(lua.eval('partialHandler~=original'),
                        'fixture did not exercise a refused rollback')
        self.assertIsNone(lua.eval('marker1'))
        self.assertTrue(lua.eval("type(journal1)=='table'"))
        self.assertEqual(lua.eval('rollbackFailed'), 1)
        self.assertEqual(lua.eval('installed1'), 0)
        self.assertTrue(lua.eval('ok2'), lua.eval('err2'))
        self.assertEqual(lua.eval('wrapCalls'), 1,
                         'retry after refused rollback created a nested wrapper')
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('previousCalls'), 1)
        self.assertEqual(lua.eval('callbacks'), 1)

    def test_marker_readback_failure_rolls_back_and_retry_reuses_journal(self):
        lua = self.make_lua()
        lua.execute('''
          nativeRawget=rawget; nativeRawset=rawset
          failMarkerReadback=true; markerWritten=false
          rawset=function(t,k,v)
            if t==cm and k=='psgOrderHint' then markerWritten=v~=nil end
            return nativeRawset(t,k,v)
          end
          rawget=function(t,k)
            if t==cm and k=='psgOrderHint' and failMarkerReadback and markerWritten then
              error('marker_readback_denied',0)
            end
            return nativeRawget(t,k)
          end
          D.Wrap=function(...) wrapCalls=wrapCalls+1; return realWrap(...) end
          ok1,err1=pcall(install)
          failMarkerReadback=false
          handlerAfterFailure=cm.OnCommandIssued
          marker1=nativeRawget(cm,'psgOrderHint')
          journal1=nativeRawget(cm,'psgOrderHintPending')
          ok2,err2=pcall(install)
          journal2=nativeRawget(cm,'psgOrderHintPending')
          result=cm.OnCommandIssued({})
        ''')
        self.assertFalse(lua.eval('ok1'))
        self.assertTrue(lua.eval('handlerAfterFailure==original'))
        self.assertIsNone(lua.eval('marker1'))
        self.assertTrue(lua.eval("type(journal1)=='table'"))
        self.assertTrue(lua.eval('ok2'), lua.eval('err2'))
        self.assertIsNone(lua.eval('journal2'))
        self.assertEqual(lua.eval('wrapCalls'), 1)
        self.assertEqual(lua.eval('previousCalls'), 1)
        self.assertEqual(lua.eval('callbacks'), 1)
        self.assertEqual(lua.eval('result'), 42)

    def test_journal_cleanup_failure_does_not_rewrap_on_reload(self):
        lua = self.make_lua()
        lua.execute('''
          nativeRawset=rawset; failCleanup=true
          rawset=function(t,k,v)
            if t==cm and k=='psgOrderHintPending' and v==nil and failCleanup then
              error('journal_cleanup_denied',0)
            end
            return nativeRawset(t,k,v)
          end
          D.Wrap=function(...) wrapCalls=wrapCalls+1; return realWrap(...) end
          ok1,err1=pcall(install)
          marker1=rawget(cm,'psgOrderHint')
          journal1=rawget(cm,'psgOrderHintPending')
          firstHandler=cm.OnCommandIssued
          failCleanup=false
          ok2,err2=pcall(install)
          secondHandler=cm.OnCommandIssued
          journal2=rawget(cm,'psgOrderHintPending')
          result=cm.OnCommandIssued({})
        ''')
        self.assertTrue(lua.eval('ok1'), lua.eval('err1'))
        self.assertTrue(lua.eval('marker1==true'))
        self.assertTrue(lua.eval("type(journal1)=='table'"))
        self.assertTrue(lua.eval('ok2'), lua.eval('err2'))
        self.assertTrue(lua.eval('firstHandler==secondHandler'))
        self.assertIsNone(lua.eval('journal2'))
        self.assertEqual(lua.eval('wrapCalls'), 1)
        self.assertEqual(lua.eval('previousCalls'), 1)
        self.assertEqual(lua.eval('callbacks'), 1)
        self.assertEqual(lua.eval('result'), 42)


if __name__ == '__main__':
    unittest.main()
