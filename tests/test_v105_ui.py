"""v105 UI geometry, global-mode sync, reply timing and native-state safety."""
from pathlib import Path
from unittest.mock import patch
import unittest
from lupa.lua51 import LuaRuntime
import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / 'experiments/rally-105/PlatoonSquadGenerator'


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
          assert(count==3,'v105 must not disturb the three editor switches: '..count)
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
        lua.globals().PSGChainDiagnostics105 = lua.execute(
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
        lua.execute('local D=rawget(_G,"PSGChainDiagnostics105")\nlocal function InstallOrderHint()' + hook + '\ninstall=InstallOrderHint')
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
          local errorBefore=PSGChainDiagnostics105.ErrorCount
          button:OnClick()
          SimCallback=original
          assert(sendCalls==1,'click error duplicated the native request')
          local diagnostic=PSGChainDiagnostics105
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


if __name__ == '__main__':
    unittest.main()
