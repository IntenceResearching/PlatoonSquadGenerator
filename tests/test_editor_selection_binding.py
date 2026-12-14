"""Wrong-factory save regression; mocked runtime, not engine validation."""
import unittest
import test_manager_production as fixture

class EditorSelectionBindingTests(unittest.TestCase):
    setUp=fixture.ManagerProductionTests.setUp
    runlua=fixture.ManagerProductionTests.runlua
    prepare=fixture.ManagerProductionTests.prepare

    def test_foreign_factory_cannot_write_draft_to_previous_group(self):
        self.prepare()
        self.runlua('''
          other=make(800,true,1)
          local revision=g.revision
          local result=rt:Action(1,'plans_save',{other},nil,{groupId=g.id,expectedRevision=revision,
            editorEntityId=800,plans={{items={{blueprint='tank',count=8}},repeats=1,formation='GrowthFormation'}}})
          assert(result.key=='editor_selection_mismatch' and g.revision==revision)
          assert(g.template[1].count==2)
        ''')

    def test_primary_can_save_explicitly_addressed_draft(self):
        self.prepare()
        self.runlua('''
          local result=rt:Action(1,'plans_save',{root},nil,{groupId=g.id,expectedRevision=g.revision,
            editorEntityId=root:GetEntityId(),plans={{items={{blueprint='tank',count=8}},repeats=1,formation='GrowthFormation'}}})
          assert(result.key=='plans_saved' and g.template[1].count==8)
        ''')

    def test_spoofed_selection_id_cannot_delete(self):
        self.prepare()
        self.runlua('''
          local revision=g.revision
          local result=rt:Action(1,'plans_delete',{root},nil,{groupId=g.id,editorEntityId=999,plans={}})
          assert(result.key=='editor_selection_mismatch' and g.revision==revision and table.getn(g.plans)>0)
        ''')

class EditorSelectionUITests(unittest.TestCase):
    def setUp(self):
        import test_playtest_integration as ui
        self.fixture=ui.PlaytestUITests()
        self.fixture.setUp()

    def test_foreign_selection_does_not_send_save(self):
        self.fixture.runlua('''
          Update({army=1,snapshot={id=1,entityId=10,revision=1,state='running',
            plans={{items={{blueprint='tank',count=2}},repeats=1,formation='GrowthFormation'}},items={},catalogue={'tank'},route={}}})
          buttons['Повтор +']:OnClick()
          function GetSelectedUnits() return {{GetEntityId=function() return 99 end}} end
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==0)
        ''')

    def test_primary_save_carries_draft_group_and_selection_identity(self):
        self.fixture.runlua('''
          Update({army=1,snapshot={id=1,entityId=10,revision=1,state='running',
            plans={{items={{blueprint='tank',count=2}},repeats=1,formation='GrowthFormation'}},items={},catalogue={'tank'},route={}}})
          buttons['Повтор +']:OnClick()
          function GetSelectedUnits() return {{GetEntityId=function() return 10 end}} end
          buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.groupId==1 and sent[1].Args.editorEntityId==10)
        ''')

class DurableAcrossSyncResetTests(unittest.TestCase):
    setUp=fixture.ManagerProductionTests.setUp
    runlua=fixture.ManagerProductionTests.runlua

    def test_reply_history_is_bounded_and_survives_engine_envelope_reset(self):
        from pathlib import Path
        self.lua.execute((Path(fixture.__file__).resolve().parents[1]/'mods/current/PlatoonSquadGenerator/lua/service.lua').read_text())
        self.runlua('''
          Request(Runtime,1,'configure',{root})
          for i=1,20 do
            Sync={}; now=i*10
            local snap=Runtime.New -- use stable addressed id; no mutation needed
            Request(Runtime,1,'plans_save',{},nil,{groupId=1,expectedRevision=0,requestId=i,plans={}})
          end
          local replies=Sync.SquadAssemblyPlaytest.armies[1].replies
          assert(table.getn(replies)==8 and replies[1].requestId==13 and replies[8].requestId==20)
          Sync={}; now=1000; Request(Runtime,1,'focus',{root})
          assert(table.getn(Sync.SquadAssemblyPlaytest.armies[1].replies)==8)
        ''')
