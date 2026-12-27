"""The v137 archive must be exactly the reviewed v82 baseline plus its overlay."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally137_experiment as package


class V137ArchiveTests(unittest.TestCase):
    def setUp(self):
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)), ('VERSION', 82),
                                ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start(); self.addCleanup(p.stop)

    def test_exact_composition(self):
        sources = package.compose(package.SOURCE_ROOT / package.MOD_FOLDER, package.OVERLAY,
                                  package.FILES, package.OVERLAY_FILES, package.ADDITIVE)
        with ZipFile(package.ARCHIVE) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(package.FILES))
            self.assertIsNone(archive.testzip())
            for name, source, _ in sources:
                self.assertEqual(archive.read(f'{package.MOD_FOLDER}/{name}'), source.read_bytes(), name)

    def test_the_archive_is_what_the_packer_composes(self):
        self.assertEqual(package.verify(), package.ARCHIVE)

    def test_only_the_documented_files_came_from_the_overlay(self):
        sources = package.compose(package.SOURCE_ROOT / package.MOD_FOLDER, package.OVERLAY,
                                  package.FILES, package.OVERLAY_FILES, package.ADDITIVE)
        overlay = sorted(name for name, _, origin in sources if origin == 'overlay')
        self.assertEqual(overlay, sorted(package.OVERLAY_FILES))
        self.assertEqual(sorted(package.ADDITIVE),
                         ['hook/lua/SimSync.lua', 'lua/chain_diagnostics.lua', 'lua/composition.lua',
                          'lua/perf.lua', 'lua/succession.lua'])

    def test_the_auto_attack_candidate_is_in_the_archive(self):
        with ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            for marker in (b'function Methods:AutoAttackCandidate', b"assemblyLog(g,'engine_auto_attack_kept'",
                           b'function Methods:RememberOrderHint', b'function Methods:ForgetOrderHint',
                           b'ORDER_HINT_KEEP_TICKS=120', b'ORDER_HINT_CACHE_MAX=512',
                           b"rawget(_G,'PSGComposition137')"):
                self.assertIn(marker, runtime)
            for marker in (b'commandType=commandType', b'targetEntityId=targetEntityId', b'clear='):
                self.assertIn(marker, ui)

    def test_the_card_follows_the_faf_vault_rules(self):
        """FAF lua/MODS.LUA, the wiki Vault Rules and faf-java-api ModService."""
        with ZipFile(package.ARCHIVE) as archive:
            metadata = archive.read('PlatoonSquadGenerator/mod_info.lua')
        self.assertIn(b'uid = "platoon_squad_generator_137"', metadata)
        self.assertIn(b'version = 137', metadata)
        self.assertEqual(metadata.count(b'uid ='), 1)
        self.assertEqual(metadata.count(b'version ='), 1)
        self.assertNotIn(b'experimental', metadata.lower())
        for text in (b'License: MIT', b'Attribution: original mod author MacJoystick', b'AI disclosure'):
            self.assertIn(text, metadata)
        self.assertIn(b'Sim mod: every player needs it', metadata)
        self.assertIn(b'v137', metadata)

    def test_the_packer_never_overwrites_an_archive(self):
        with self.assertRaises(FileExistsError):
            package.build()


if __name__ == '__main__':
    unittest.main()
