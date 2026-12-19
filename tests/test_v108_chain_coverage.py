"""Executable function-by-function allowlist matrix for the v108 chain."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-108/PlatoonSquadGenerator'

RUNTIME_LOCAL_EXCLUSIONS = {
    'Msg': 'message constructor/scalar formatting',
    'assemblyLog': 'diagnostic logging and its throttle',
    'diagnosticId': 'log scalar formatting',
    'diagnosticScalar': 'log scalar formatting',
    'distance': 'pure arithmetic',
    'logConcurrentApproaches': 'diagnostic logging',
    'logRootFailure': 'diagnostic logging',
    'memberDropped': 'diagnostic logging',
    'scanScalar': 'log scalar formatting',
    'size': 'pure table-count arithmetic',
}
RUNTIME_METHOD_EXCLUSIONS = {
    'Copy': 'copy helper',
    'Counters': 'presentation/sync readout',
    'Groups': 'presentation/sync readout',
    'LogRallySearch': 'diagnostic logging',
    'Metrics': 'presentation/sync readout',
    'ObserveLog': 'diagnostic logging',
    'Radius': 'constant presentation report',
    'Snapshot': 'presentation/sync readout',
    'Trace': 'diagnostic counter/logging',
}
UI_LOCAL_EXCLUSIONS = {
    'Copy': 'copy helper',
    'FaultText': 'localized scalar formatting',
    'Help': 'presentation tooltip',
    'Name': 'localized scalar formatting',
    'PagesVisible': 'presentation visibility',
    'RallySearchLine': 'localized scalar formatting',
    'RootCheckText': 'localized scalar formatting',
    'Rows': 'presentation rows',
    'SetLit': 'presentation button face',
    'T': 'localization/scalar formatting',
    'TreeVisible': 'presentation visibility',
}


def definitions(source, pattern):
    return set(re.findall(pattern, source))


class ChainCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        cls.ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        cls.service = (MOD / 'lua/service.lua').read_text(encoding='utf-8')
        cls.hook = (MOD / 'hook/lua/SimCallbacks.lua').read_text(encoding='utf-8')

    def test_every_runtime_top_level_function_is_wrapped_or_explicitly_excluded(self):
        locals_ = definitions(self.runtime, r'(?m)^local function\s+([A-Za-z_]\w*)')
        methods = definitions(self.runtime, r'(?m)^function Methods:([A-Za-z_]\w*)')
        wrapped_locals = definitions(self.runtime, r'(?m)^([A-Za-z_]\w*)=D\.Wrap\(')
        wrapped_methods = definitions(self.runtime, r'(?m)^Methods\.([A-Za-z_]\w*)=D\.Wrap\(')
        self.assertEqual(locals_ - wrapped_locals, set(RUNTIME_LOCAL_EXCLUSIONS))
        self.assertEqual(methods - wrapped_methods, set(RUNTIME_METHOD_EXCLUSIONS))
        self.assertEqual(wrapped_locals - locals_, {'registerIdleRuntime'})
        self.assertFalse((locals_ & set(RUNTIME_LOCAL_EXCLUSIONS)) & wrapped_locals)
        self.assertFalse((methods & set(RUNTIME_METHOD_EXCLUSIONS)) & wrapped_methods)

    def test_every_ui_top_level_function_is_wrapped_or_explicitly_excluded(self):
        locals_ = definitions(self.ui, r'(?m)^local function\s+([A-Za-z_]\w*)')
        globals_ = definitions(self.ui, r'(?m)^function\s+([A-Za-z_]\w*)')
        wrapped = definitions(self.ui, r'(?m)^([A-Za-z_]\w*)=D\.Wrap\(')
        self.assertEqual(locals_ - wrapped, set(UI_LOCAL_EXCLUSIONS))
        self.assertEqual(globals_ - wrapped, set())
        self.assertFalse((locals_ & set(UI_LOCAL_EXCLUSIONS)) & wrapped)

    def test_nested_decisions_callbacks_and_exposed_references_are_named(self):
        combined = '\n'.join((self.runtime, self.ui, self.service, self.hook))
        names = set(re.findall(r"(?:D|TUNING\.ChainDiagnostics|S\.Diagnostics)\.Wrap\('([^']+)'", combined))
        # safe(fn, name) forwards these names into its D.Wrap callback.
        names.update(re.findall(r"'(runtime\.Install\.[^']+)'", combined))
        required = {
            'runtime.rootOwned.fail', 'runtime.StageFactoryExit.approachQuota',
            'runtime.partialProductionQuiet.quiet', 'runtime.TickGroup.eligibleForTakeover',
            'runtime.InfluenceProductionRecovery.hold', 'runtime.Action.quarantineSuccessor',
            'runtime.Install.onStart', 'runtime.Install.onBuilt',
            'runtime.Install.onFailed', 'runtime.Install.onKilled',
            'runtime.Install.invalidate', 'ui.ResolveEntity.try', 'ui.ChangeUnit',
            'ui.OrderHint.OnCommandIssued', 'ui.OpenGroup', 'ui.RemoveGroup',
            'ui.ClearSquads', 'ui.panel.OnFrame', 'ui.visibility.OnFrame',
            'service.Authorized', 'service.Publish', 'service.Request', 'service.tick',
            'hook.SquadAssemblyPlaytest',
        }
        self.assertLessEqual(required, names)
        for prefix in ('ui.Button.', 'ui.FlatRow.', 'ui.UnitCell.', 'ui.worldview.'):
            self.assertIn(prefix, names)
        allowlist = self.runtime.index('-- Explicit chain allowlist')
        for name in ('SelectRallyPoint', 'UnitIdle', 'New'):
            self.assertGreater(self.runtime.rfind(f'Runtime.{name}='), allowlist)

    def test_service_yield_shell_is_outside_the_wrapped_tick_body(self):
        wrap = self.service.index("local tickBody=D.Wrap('service.tick'")
        fork = self.service.index('ForkThread(function()', wrap)
        wait = self.service.index('WaitTicks(10)', fork)
        call = self.service.index('tickBody()', wait)
        self.assertLess(wrap, fork)
        self.assertLess(fork, wait)
        self.assertLess(wait, call)


if __name__ == '__main__':
    unittest.main()
