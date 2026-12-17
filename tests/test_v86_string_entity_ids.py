"""FAF v85 playtest reported sim EntityId as a string; engine remains unmocked."""
from pathlib import Path
import unittest
from unittest.mock import patch
import test_v84_idle_inspection as inspection
import test_playtest_runtime as fixture
import test_playtest_integration as integration

ROOT=Path(__file__).resolve().parents[1]
OVERLAY=ROOT/'experiments/rally-86/PlatoonSquadGenerator'
BASE=ROOT/'mods/current/PlatoonSquadGenerator'


class RuntimeStringEntityTests(unittest.TestCase):
    runlua=fixture.PlaytestRuntimeTests.runlua

    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.execute('ScenarioInfo={size={512,512}}')
        self.lua.globals().Runtime=self.lua.execute((OVERLAY/'lua/runtime.lua').read_text())
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root)
          function root:GetEntityId() return tostring(self.id) end
          assert(rt:Configure(1,root).key=='m05'); g=rt.current[1]; setup()
        ''')

    def test_string_id_allows_configure_snapshot_groups_and_power(self):
        self.runlua('''
          local s=rt:Snapshot(1); local row=rt:Groups(1)[1]
          assert(not s.rootLost and s.entityId=='10' and row.rootEntityId=='10')
          assert(rt:Action(1,'power',{}).key=='paused')
          assert(rt:Action(1,'power',{}).key=='started')
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_mixed_string_and_numeric_ids_sort_and_do_not_hide_guard(self):
        self.runlua('''
          local f=make(2,true); f.guard=root; template(f)
          local h=make(11,true); h.guard=root; template(h)
          function h:GetEntityId() return tostring(self.id) end
          assert(rt:Install(g,f)); assert(rt:Install(g,h))
          local rows=rt:Groups(1); local fs=rows[1].factories
          assert(table.getn(fs)==3 and fs[1].entityId==2 and fs[2].entityId=='10' and fs[3].entityId=='11')
        ''')

    def test_malformed_id_fails_closed_and_stops_further_probe(self):
        for value in ("'bad'", "'1.5'", "'1e2'", "'-1'", "'4294967296'", "'12345678901234567890'", "{}"):
            with self.subTest(value=value):
                self.setUp()
                self.runlua('''
                  function root:GetEntityId() return '''+value+''' end
                  bpReads=0; function root:GetBlueprint() bpReads=bpReads+1; return {} end
                  local s=rt:Snapshot(1)
                  assert(s.rootLost and s.rootCheckReason=='id_type' and bpReads==0)
                  assert(rt:Action(1,'power',{}).key=='group_unavailable' and table.getn(calls)==0)
                ''')

    def test_native_route_rejects_other_id_even_when_types_differ(self):
        self.runlua('''
          now=20; rt:ObserveNativeRoute(g,{entityId=11,observedTick=20,status='empty',commands={}})
          assert(not g.nativeObservation)
          now=40; rt:ObserveNativeRoute(g,{entityId=10,observedTick=40,status='empty',commands={}})
          assert(g.nativeObservation and g.nativeObservation.entityId==10)
        ''')


class IdleStringEntityTests(unittest.TestCase):
    runlua=inspection.IdleInspectionTests.runlua

    def setUp(self):
        with patch.object(inspection,'RUNTIME',OVERLAY/'lua/runtime.lua'):
            inspection.IdleInspectionTests.setUp(self)
        self.runlua('''function candidate:GetEntityId() return tostring(self.id) end''')

    def test_string_candidate_inspection_and_duplicate_mixed_id_rejected(self):
        self.runlua('''
          local result=inspect(); assert(result.status=='observed' and result.possible==1)
          local duplicate=make(200,false); duplicate.idle=true; duplicate.pos={54,0,50}
          objects={candidate,duplicate}; assert(inspect().status=='unknown')
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        ''')


class OverlayPaths:
    def __truediv__(self,name):
        return (OVERLAY if name in ('lua/ui.lua','lua/localization.lua') else BASE)/name


class UIStringEntityTests(unittest.TestCase):
    runlua=integration.PlaytestUITests.runlua
    def setUp(self):
        with patch.object(integration,'MOD',OverlayPaths()):
            integration.PlaytestUITests.setUp(self)

    def test_open_group_looks_up_number_if_engine_rejects_string(self):
        self.runlua('''
          local u=selectionFactory(30)
          function GetUnitById(id)
            if type(id)=='string' then error('expected number') end
            if id==30 then return u end
          end
          function SelectUnits(units) selected=units end
          Update({army=1,groups={{id=3,rootEntityId='30',rootBlueprintId='factory',status='running',factories={}}},
              snapshot={id=3,entityId='30',revision=7,state='running',plans={},items={},route={},catalogue={}}})
          row('group_slot_1'):OnClick()
          assert(selected[1]==u and table.getn(sent)==1 and sent[1].Args.groupId==3)
        ''')

    def test_lookup_never_selects_a_different_entity(self):
        self.runlua('''
          local other=selectionFactory(31); selected={other}
          function GetUnitById(id) return other end
          function SelectUnits(units) error('must not select mismatched entity') end
          Update({army=1,groups={{id=3,rootEntityId='30',status='running',factories={}}}})
          row('group_slot_1'):OnClick(); assert(table.getn(sent)==0 and selected[1]==other)
        ''')

    def test_sim_string_matches_ui_number_without_wrong_group_match(self):
        self.runlua('''
          selected={selectionFactory(30)}
          local g={id=3,rootEntityId='30',status='running',factories={{entityId='30'}}}
          local s={id=3,entityId='30',revision=7,state='running',production={enabled=true,status='ready'},
                   plans={},items={},route={},catalogue={}}
          Update({army=1,groups={g},snapshot=s}); overlay:OnFrame(.4)
          assert(buttons['Автопроизводство'].label.text=='Автопроизводство: ВКЛ')
          selected={selectionFactory(31)}; overlay:OnFrame(.4)
          assert(buttons['Автопроизводство'].label.text~='Автопроизводство: ВКЛ')
        ''')


if __name__=='__main__': unittest.main()
