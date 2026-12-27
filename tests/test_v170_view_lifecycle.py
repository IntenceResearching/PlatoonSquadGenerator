"""v170: a captured WorldView must not be used after it is destroyed.

These are Maui/Lupa regression tests, not a native FAF/LuaPlus playtest.  The
FAF API check is global ``IsDestroyed(view)``; the mock makes a captured view
report itself destroyed and makes both ``IsHidden`` and ``Project`` fail if
called, so a missing lifecycle guard cannot pass accidentally.
"""

import unittest
from pathlib import Path
from unittest.mock import patch

import test_v136_map as map136

ROOT = Path(__file__).resolve().parents[1]
MOD170 = ROOT / 'experiments/rally-170/PlatoonSquadGenerator'


def boot():
    """Boot the v170 overlay in the existing map/Maui harness."""
    class Harness(map136.MapTests136):
        def runTest(self):
            pass

    with patch.object(map136, 'MOD136', MOD170):
        harness = Harness('runTest')
        harness.setUp()
    return harness


class ViewLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.harness = boot()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def test_destroyed_marker_view_is_hidden_before_maui_calls(self):
        self.runlua("""
          Update(envelope()); pick(root)
          hiddenCalls=0; projectCalls=0
          function IsDestroyed(object) return object==view end
          function view:IsHidden() hiddenCalls=hiddenCalls+1; error('dead IsHidden') end
          function view:Project() projectCalls=projectCalls+1; error('dead Project') end
          frames(1)
          assert(hiddenCalls==0 and projectCalls==0,'destroyed view was used')
          assert(numbers()=='','a marker label remained visible')
          assert(table.getn(icons())==0,'a pooled mesh remained visible')
          assert(table.getn(live('circle'))==0 and table.getn(live('line'))==0,
            'a world shape remained visible')
        """)

    def test_destroyed_counter_view_hides_and_is_not_recreated(self):
        self.runlua("""
          cc=counterModule.New(import('/lua/ui/uiutil.lua'))
          cc:Update({{id=1,root={50,0,50},height=7,arrived=1,total=8}},1)
          count=0; for _ in pairs(cc.entries) do count=count+1 end
          assert(count==1,'the live counter was not created')
          hiddenCalls=0; projectCalls=0
          function IsDestroyed(object) return object==view end
          function view:IsHidden() hiddenCalls=hiddenCalls+1; error('dead IsHidden') end
          function view:Project() projectCalls=projectCalls+1; error('dead Project') end
          for _,e in pairs(cc.entries) do e.left.OnFrame(e.left) end
          assert(hiddenCalls==0 and projectCalls==0,'destroyed view was used')
          for _,e in pairs(cc.entries) do assert(e.left.hidden and e.right.hidden) end
          cc:Update({{id=1,root={50,0,50},height=7,arrived=1,total=8}},1)
          count=0; for _ in pairs(cc.entries) do count=count+1 end
          assert(count==0,'a destroyed view retained or recreated a counter')
        """)

    def test_destroyed_view_is_rejected_during_counter_creation(self):
        self.runlua("""
          function IsDestroyed(object) return object==view end
          cc=counterModule.New(import('/lua/ui/uiutil.lua'))
          cc:Update({{id=1,root={50,0,50},height=7,arrived=1,total=8}},1)
          assert(next(cc.entries)==nil,'a destroyed view created a counter')
        """)

    def test_missing_optional_hidden_method_still_projects_a_live_view(self):
        self.runlua("""
          view.IsHidden=nil
          Update(envelope()); pick(root)
          assert(numbers()~='','the live marker did not project')
          cc=counterModule.New(import('/lua/ui/uiutil.lua'))
          cc:Update({{id=1,root={50,0,50},height=7,arrived=1,total=8}},1)
          shown=0
          for _,e in pairs(cc.entries) do
            if not e.left.hidden and not e.right.hidden then shown=shown+1 end
          end
          assert(shown==1,'the live counter did not project')
        """)


if __name__ == '__main__':
    unittest.main()
