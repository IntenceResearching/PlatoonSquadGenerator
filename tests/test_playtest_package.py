"""Ensure the downloadable gameplay build actually contains the wired code."""
from pathlib import Path
from zipfile import ZipFile
import importlib.util
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('playtest_packager', ROOT / 'tools/package_squad_playtest.py')
packager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packager)


class PlaytestPackageTests(unittest.TestCase):
    def test_archive_matches_sources_and_contains_only_playtest_mod(self):
        with ZipFile(packager.ARCHIVE) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(packager.FILES))
            self.assertIsNone(archive.testzip())
            for name in packager.FILES:
                self.assertEqual(archive.read(name), (ROOT / name).read_bytes(), name)
                self.assertTrue(name.startswith('SquadAssemblyPlaytest/'))

    def test_hooks_and_runtime_have_no_preview_dependency(self):
        for path in (ROOT / 'SquadAssemblyPlaytest').rglob('*.lua'):
            text = path.read_text()
            self.assertNotIn("import('/mods/SquadAssembly/", text)
            self.assertNotIn('observer.lua', text)
            self.assertNotIn('dispatch_executor.lua', text)
        hook = (ROOT / 'SquadAssemblyPlaytest/hook/lua/SimCallbacks.lua').read_text()
        self.assertIn('SecureUnits(units)', hook)
        self.assertIn('GetCurrentCommandSourceArmy()', hook)
        runtime = (ROOT / 'SquadAssemblyPlaytest/lua/runtime.lua').read_text()
        self.assertIn('IssueFormMove(chosen', runtime)
        self.assertIn('IssueFormPatrol(chosen', runtime)
        self.assertNotIn('GetListOfUnits', runtime)
        self.assertNotIn('ArmyPool', runtime.replace('-- No world scans, ArmyPool, AI changes, control groups or factory orders.', ''))

    def test_public_metadata_identifies_author_and_describes_gameplay(self):
        from lupa.lua51 import LuaRuntime
        lua = LuaRuntime()
        lua.execute((ROOT / 'SquadAssemblyPlaytest/mod_info.lua').read_text())
        metadata = lua.globals()
        self.assertEqual(metadata.name, 'Platoon Squad Generator')
        self.assertEqual(metadata.author, 'MacJoystick')
        self.assertEqual(metadata.version, 3)
        self.assertEqual(metadata.uid, 'platoon_squad_assembly_playtest_01')
        self.assertEqual(metadata.github, 'https://github.com/IntenceResearching/PlatoonSquadGenerator')
        for section in ('Move or Patrol', 'AI disclosure:', 'Attribution:', 'Compatibility:'):
            self.assertIn(section, metadata.description)
        self.assertNotIn('Playtest', metadata.name)
        self.assertNotIn('Experimental', metadata.description)
        self.assertNotIn('MIT License', metadata.copyright)
        self.assertFalse(metadata.ui_only)
