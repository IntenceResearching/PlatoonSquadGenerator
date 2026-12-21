"""Lua 5.0 behavior tests for the v120 audit-hardening fixes.

Two independent pieces of code:
- SetLit (ui.lua): the button state must only be recorded together with an
  actual face application. A button whose faces are missing must not claim
  the state, otherwise the later apply is skipped by the early equality
  return (the audit finding).
- hook/lua/sim/Unit.lua: PSGNativeUpgradeTarget must be cleared by
  OnStopBuild/OnFailedToBuild for the matching target only, and the hooks
  must be skipped when the native methods do not exist.

SimCallbacks probe import is covered by the Lua 5.0 compile checks and the
package content test; the probe path already has its dedicated behavior
tests (test_lua50_sim_callbacks.py).
"""
from pathlib import Path
from unittest.mock import patch
import unittest

from lupa.lua51 import LuaRuntime
import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
V120 = ROOT / 'experiments/rally-120/PlatoonSquadGenerator'
BASELINE = ROOT / 'mods/current/PlatoonSquadGenerator'


class OverlayPaths:
    """v120 overlay: the twelve shipped files come from rally-120."""

    FILES = {
        'README.md', 'mod_info.lua',
        'hook/lua/SimCallbacks.lua', 'hook/lua/sim/Unit.lua',
        'lua/chain_diagnostics.lua', 'lua/factory_counters.lua',
        'lua/localization.lua', 'lua/map_markers.lua', 'lua/perf.lua',
        'lua/runtime.lua', 'lua/service.lua', 'lua/ui.lua',
    }

    def __truediv__(self, name):
        if name in self.FILES:
            return V120 / name
        return BASELINE / name


class V120SetLitTests(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)

    def runlua(self, text): return self.lua.execute(text)

    def snapshot(self):
        # Same minimal payload shape as the v107/v108 UI tests
        # (test_v107_ui.py:404): no groups, no selection -- the default tab
        # still renders the run toggles, including the power button.
        self.runlua('''
          Update({army=1,snapshot={id=1,state='running',items={},
            plans={},catalogue={'tank'},route={}}})
        ''')

    def test_state_is_claimed_only_with_the_apply(self):
        # Render 1: the power button has faces from its constructor, so the
        # state is claimed and applied together.
        self.snapshot()
        self.runlua('''
          local b=buttons['Автоотряды: вкл / выкл']
          assert(b, 'power button must exist after the first render')
          assert(type(b.psgLit)=='boolean',
            'render 1 must claim the state together with the apply, got '..tostring(b.psgLit))
          applied=0
          local original=b.SetNewTextures
          function b:SetNewTextures(...) applied=applied+1; return original(self,...) end
          -- Simulate a button whose faces are not available yet while the
          -- renderer drives a state change (audit scenario).
          b.psgFaces=nil
          b.psgLit=true
        ''')
        # Render 2: same payload -> the renderer asks for lit=false again.
        self.snapshot()
        self.runlua('''
          local b=buttons['Автоотряды: вкл / выкл']
          assert(b.psgLit==true,
            'a face-less SetLit must not claim the state, got '..tostring(b.psgLit))
          assert(applied==0,
            'nothing may be applied while the faces are missing, applied='..tostring(applied))
        ''')
        # Render 3: the faces arrive; the pending change must now apply.
        self.runlua('''
          local b=buttons['Автоотряды: вкл / выкл']
          b.psgFaces={normal='N',active='A',highlight='H',disabled='D'}
        ''')
        self.snapshot()
        self.runlua('''
          local b=buttons['Автоотряды: вкл / выкл']
          assert(b.psgLit==false,
            'the state must be claimed once the apply happened, got '..tostring(b.psgLit))
          assert(applied>=1,
            'the texture must be applied once the faces arrive, applied='..tostring(applied))
          assert(b.mNormal=='N',
            'the normal face must be applied, got '..tostring(b.mNormal))
        ''')

    def test_early_return_keeps_a_matching_state_idempotent(self):
        self.snapshot()
        self.runlua('''
          local b=buttons['Автоотряды: вкл / выкл']
          assert(type(b.psgLit)=='boolean', 'state must be claimed after render 1')
          applied=0
          local original=b.SetNewTextures
          function b:SetNewTextures(...) applied=applied+1; return original(self,...) end
        ''')
        self.snapshot()  # identical state: SetLit must early-return
        self.runlua('''
          local b=buttons['Автоотряды: вкл / выкл']
          assert(applied==0,
            'an unchanged state must not re-apply, applied='..tostring(applied))
        ''')


class V120NativeUpgradeTargetTests(unittest.TestCase):
    """PSGNativeUpgradeTarget lifecycle in the v120 Unit.lua hook."""

    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
          Unit={
            OnStartBuild=function(self,built,order)
              startSeen=self.PSGNativeUpgradeTarget
              return 'native-start'
            end,
            OnStopBuild=function(self,built)
              stopSeen=built
              return 'native-stop'
            end,
            OnFailedToBuild=function(self,built)
              failSeen=built
              return 'native-fail'
            end,
          }
        ''')
        self.source = (V120 / 'hook/lua/sim/Unit.lua').read_text()
        self.lua.execute(self.source)

    def test_stop_and_failure_clear_the_matching_target(self):
        self.lua.execute('''
          local candidate,other={},{}
          local root={}
          -- record + delegate
          local r=Unit.OnStartBuild(root,candidate,'Upgrade')
          assert(root.PSGNativeUpgradeTarget==candidate,
            'the upgrade target must be recorded')
          -- the recorder sets the identity BEFORE delegating, so the native
          -- method (and anything it triggers) already sees it
          assert(startSeen==candidate and r=='native-start',
            'OnStartBuild must set the target first and then delegate')
          -- stop clears the matching target
          r=Unit.OnStopBuild(root,candidate)
          assert(root.PSGNativeUpgradeTarget==nil,
            'OnStopBuild must clear the matching target')
          assert(stopSeen==candidate and r=='native-stop',
            'OnStopBuild must delegate to the native method')
          -- mismatched target stays
          Unit.OnStartBuild(root,candidate,'Upgrade')
          Unit.OnStopBuild(root,other)
          assert(root.PSGNativeUpgradeTarget==candidate,
            'a mismatched OnStopBuild must not clear the target')
          -- failure clears the matching target
          r=Unit.OnFailedToBuild(root,candidate)
          assert(root.PSGNativeUpgradeTarget==nil,
            'OnFailedToBuild must clear the matching target')
          assert(failSeen==candidate and r=='native-fail',
            'OnFailedToBuild must delegate to the native method')
          -- a non-upgrade start resets the target through OnStartBuild
          Unit.OnStartBuild(root,candidate,'Upgrade')
          Unit.OnStartBuild(root,other,'MobileBuild')
          assert(root.PSGNativeUpgradeTarget==nil,
            'a non-upgrade start must reset the target')
        ''')

    def test_hooks_are_skipped_without_native_methods(self):
        self.lua.execute('''
          Unit={}
          Unit.OnStartBuild=nil; Unit.OnStopBuild=nil; Unit.OnFailedToBuild=nil
        ''')
        self.lua.execute(self.source)
        self.lua.execute('''
          assert(Unit.OnStartBuild==nil,
            'OnStartBuild hook must not be installed without the native method')
          assert(Unit.OnStopBuild==nil,
            'OnStopBuild hook must not be installed without the native method')
          assert(Unit.OnFailedToBuild==nil,
            'OnFailedToBuild hook must not be installed without the native method')
        ''')


if __name__ == '__main__':
    unittest.main()
