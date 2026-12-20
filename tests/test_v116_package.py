"""The v116 ZIP must contain the reviewed baseline+overlay, never a silent v82 build."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally116_experiment as package


class V116ArchiveTests(unittest.TestCase):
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
            self.assertIn(b'platoon_squad_generator_116', metadata)
            self.assertIn(b'version = 116', metadata)
            self.assertIn(b'[PSG_PERF]', metadata)
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            # v116: the handleless reservation is tracked, settled by observed
            # starts, reported as a positive fact and shown in the status line.
            self.assertIn(b'p.handlelessPending[item.blueprint]=(p.handlelessPending[item.blueprint] or 0)+n', runtime)
            self.assertIn(b'event=production_handleless_reconciled', runtime)
            self.assertIn(b'handlelessPending={}', runtime)
            self.assertIn(b"' handleless={' .. table.concat(handleless, ',') .. '}'", runtime)
            self.assertIn(b"handlelessPending[bp]=nil", runtime)
            # v115/v114 fixes must survive in the composed archive.
            self.assertIn(b'PSGRepeatObserved', runtime)
            self.assertIn(b"function Methods:MarkProtectiveLatch(g,cause)", runtime)
            self.assertIn(b"return nil,'patrol_rotated'", runtime)
            self.assertIn(b'p.status=p.blocked or cause', runtime)
            self.assertIn(b'sample.repeatQueue=repeatQueue', ui)
            self.assertIn(b"OrderHintClock('GetSystemTimeSeconds')", ui)
            self.assertIn(b'psgOrderHintPending', ui)
            self.assertIn(b'function M.ApiTypes()', archive.read('PlatoonSquadGenerator/lua/perf.lua'))
            loc = archive.read('PlatoonSquadGenerator/lua/localization.lua')
            for key in (b'prod_influence_recovering', b'prod_issued_no_handle', b'prod_pause_unknown'):
                self.assertIn(key, loc)
            service = archive.read('PlatoonSquadGenerator/lua/service.lua')
            self.assertIn(b'sim_init status=ok', service)

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'keep.zip'
            path.write_bytes(b'original')
            with self.assertRaises(FileExistsError):
                package.build(path)
            self.assertEqual(path.read_bytes(), b'original')


if __name__ == '__main__':
    unittest.main()
