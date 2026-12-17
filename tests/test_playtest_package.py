"""Ensure the downloadable gameplay build actually contains the wired code."""
from pathlib import Path
from zipfile import ZipFile
import importlib.util
import os
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('playtest_packager', ROOT / 'tools/package_squad_playtest.py')
packager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packager)

# The isolated substitution runner retains the pre-overlay v82 source tree for
# historical release checks. These tests never claim a v84 archive exists.
RELEASE_SOURCE_ROOT = Path(os.environ.get('PSG_TEST_V82_SOURCE_ROOT', str(packager.SOURCE_ROOT)))
RELEASE_VERSION, RELEASE_UID = packager.read_release(RELEASE_SOURCE_ROOT / 'PlatoonSquadGenerator/mod_info.lua')
if (RELEASE_VERSION, RELEASE_UID) != (82, 'platoon_squad_generator_82'):
    raise ValueError('historical release checks require the v82 source baseline')
RELEASE_ARCHIVE = ROOT / 'releases' / f'PlatoonSquadGenerator-{RELEASE_VERSION:02d}.zip'


class PlaytestPackageTests(unittest.TestCase):
    def test_archive_matches_sources_and_contains_only_playtest_mod(self):
        with ZipFile(RELEASE_ARCHIVE) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(packager.FILES))
            self.assertIsNone(archive.testzip())
            for name in packager.FILES:
                self.assertEqual(archive.read(name), (RELEASE_SOURCE_ROOT / name).read_bytes(), name)
                self.assertTrue(name.startswith('PlatoonSquadGenerator/'))

    def test_existing_release_is_not_overwritten(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'existing.zip'
            path.write_bytes(b'original')
            with patch.object(packager, 'ARCHIVE', path):
                with self.assertRaises(FileExistsError):
                    packager.main()
            self.assertEqual(path.read_bytes(), b'original')

    def test_hooks_and_runtime_have_no_preview_dependency(self):
        for path in (ROOT / 'mods/current/PlatoonSquadGenerator').rglob('*.lua'):
            text = path.read_text()
            self.assertNotIn("import('/mods/SquadAssembly/", text)
            self.assertNotIn('observer.lua', text)
            self.assertNotIn('dispatch_executor.lua', text)
        hook = (ROOT / 'mods/current/PlatoonSquadGenerator/hook/lua/SimCallbacks.lua').read_text()
        self.assertIn('SecureUnits(units)', hook)
        self.assertIn('GetCurrentCommandSourceArmy()', hook)
        runtime = (ROOT / 'mods/current/PlatoonSquadGenerator/lua/runtime.lua').read_text()
        self.assertIn('IssueFormMove(chosen', runtime)
        self.assertIn('IssueFormPatrol(chosen', runtime)
        self.assertNotIn('GetListOfUnits', runtime)
        self.assertNotIn('ArmyPool', runtime.replace('-- No world scans, ArmyPool, AI changes or control-group bindings.', ''))

    def test_public_metadata_identifies_author_and_describes_gameplay(self):
        from lupa.lua51 import LuaRuntime
        lua = LuaRuntime()
        lua.execute((RELEASE_SOURCE_ROOT / 'PlatoonSquadGenerator/mod_info.lua').read_text())
        metadata = lua.globals()
        self.assertEqual(metadata.name, 'Platoon Squad Generator')
        self.assertEqual(metadata.author, 'MacJoystick')
        self.assertEqual(metadata.version, 82)
        self.assertEqual(metadata.uid, "platoon_squad_generator_82")
        self.assertEqual(metadata.github, 'https://github.com/IntenceResearching/PlatoonSquadGenerator')
        for section in ('Move or Patrol', 'AI disclosure:', 'Attribution:', 'Compatibility:'):
            self.assertIn(section, metadata.description)
        self.assertNotIn('Playtest', metadata.name)
        self.assertNotIn('Experimental', metadata.description)
        self.assertIn('MIT License', metadata.copyright)
        self.assertFalse(metadata.ui_only)

    def test_license_terms_match_with_distinct_repo_and_mod_attribution(self):
        repo = (ROOT / 'LICENSE').read_text()
        mod = (ROOT / 'mods/current/PlatoonSquadGenerator/LICENSE').read_text()
        self.assertIn('Copyright (c) 2026 IntenceResearching', repo)
        self.assertNotIn('MacJoystick', repo)
        self.assertIn('Copyright (c) 2026 MacJoystick', mod)
        for text in (repo, mod):
            self.assertIn('https://github.com/IntenceResearching', text)
            self.assertTrue(text.startswith('MIT License\n'))
        marker = 'Permission is hereby granted'
        self.assertEqual(repo.split(marker, 1)[1], mod.split(marker, 1)[1])
        self.assertIn('PlatoonSquadGenerator/LICENSE', packager.FILES)

    def test_archive_name_comes_from_metadata_and_folder_is_permanent(self):
        self.assertEqual(packager.MOD_FOLDER, 'PlatoonSquadGenerator')
        self.assertEqual(packager.ARCHIVE.name, f'PlatoonSquadGenerator-{packager.VERSION:02d}.zip')
        self.assertFalse((ROOT / 'SquadAssemblyPlaytest').exists())

    def test_future_release_metadata_does_not_require_folder_change(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            metadata = Path(directory) / 'mod_info.lua'
            metadata.write_text('version = 9\nuid = "platoon_squad_generator_09"\n')
            self.assertEqual(packager.read_release(metadata), (9, 'platoon_squad_generator_09'))
            metadata.write_text('version = 10\nuid = "platoon_squad_generator_09"\n')
            with self.assertRaises(ValueError):
                packager.read_release(metadata)
            metadata.write_text('version = -1\nuid = "bad"\n')
            with self.assertRaises(ValueError):
                packager.read_release(metadata)
