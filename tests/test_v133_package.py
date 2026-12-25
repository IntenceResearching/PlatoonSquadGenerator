"""The v133 ZIP must contain the reviewed baseline+overlay, never a silent v82 build."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally133_experiment as package


class V133ArchiveTests(unittest.TestCase):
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
            metadata = archive.read('PlatoonSquadGenerator/mod_info.lua')
            self.assertIn(b'uid = "platoon_squad_generator_133"', metadata)
            self.assertIn(b'version = 133', metadata)
            self.assertNotIn(b'experimental', metadata.lower())
            for text in (b'License: MIT', b'Attribution: original mod author MacJoystick', b'AI disclosure'):
                self.assertIn(text, metadata)
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            for marker in (b"assemblyLog(g,'grid_layout'", b"assemblyLog(g,'carrier_deploy'",
                           b"assemblyLog(g,'production_settled'", b'event=object_skipped',
                           b"assemblyLog(g,'landed_aside'", b"assemblyLog(g,'surplus_joined'",
                           b"assemblyLog(g,'candidate_settled'"):
                self.assertIn(marker, runtime)
            succession = archive.read('PlatoonSquadGenerator/lua/succession.lua')
            for marker in (b"log(g,'lead_change'", b"log(g,'factory_lost'", b"log(g,'main_factory'", b"log(g,'awaiting_factory'", b"log(g,'helper_released'"):
                self.assertIn(marker, succession)
            composition = archive.read('PlatoonSquadGenerator/lua/composition.lua')
            for marker in (b"report(g,'squad_filled'", b"report(g,'squad_skipped'", b"report(g,'squad_waits'", b"log(g,'squad_refilled'"):
                self.assertIn(marker, composition)
            service = archive.read('PlatoonSquadGenerator/lua/service.lua')
            self.assertIn(b'PSGFactoryBridge', service)
            self.assertNotIn(b'signatureOf', service)
            self.assertIn(b'Module.Scene', archive.read('PlatoonSquadGenerator/lua/map_markers.lua'))
            # The replaced placement must not come back next to the new one.
            for gone in (b'APPROACH_MAX_FLIGHTS', b'resolveAssemblyRally', b'stagingRadius', b'rallyClaims'):
                self.assertNotIn(gone, runtime)

    def test_card_follows_the_faf_vault_rules(self):
        """FAF lua/MODS.LUA, the wiki Vault Rules and faf-java-api ModService."""
        with ZipFile(package.ARCHIVE) as archive:
            source = archive.read('PlatoonSquadGenerator/mod_info.lua').decode('ascii')
        lua = LuaRuntime()
        lua.execute(source)
        card = lua.globals()
        self.assertEqual(card.name, 'Platoon Squad Generator')  # no version, same in every release
        self.assertEqual((card.version, card.uid), (133, 'platoon_squad_generator_133'))
        self.assertLess(len(card.author), 20)
        self.assertEqual(card.url, card.github)
        self.assertIn('https://github.com/', card.url)
        self.assertIs(card.ui_only, False)
        self.assertIsNone(card.icon)  # no image in the package: the stock icon is used
        # The mods manager shows the first three lines of the description.
        self.assertIn('AI disclosure', '\n'.join(card.description.split('\n')[:3]))

    def test_archive_is_not_rebuilt_silently(self):
        with self.assertRaises(FileExistsError):
            package.build()


if __name__ == '__main__':
    unittest.main()
