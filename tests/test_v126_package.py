"""The v126 ZIP must contain the reviewed baseline+overlay, never a silent v82 build.

Structure follows test_v125_package.py: compose from the packager itself,
compare byte for byte, and pin the v126 markers (approach queue forensics)
plus the v125 latch/grace/re-gather markers that must survive in the
composed archive.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally126_experiment as package


class V126ArchiveTests(unittest.TestCase):
    def setUp(self):
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)), ('VERSION', 82),
                                ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start(); self.addCleanup(p.stop)

    def test_exact_composition(self):
        # Thirteen overlay files feed the twenty-three entry manifest.
        self.assertEqual(len(package.OVERLAY_FILES), 13)
        sources = package.compose(package.SOURCE_ROOT / package.MOD_FOLDER, package.OVERLAY,
                                  package.FILES, package.OVERLAY_FILES, package.ADDITIVE)
        with ZipFile(package.ARCHIVE) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(package.FILES))
            self.assertIsNone(archive.testzip())
            for name, source, _ in sources:
                self.assertEqual(archive.read(f'{package.MOD_FOLDER}/{name}'), source.read_bytes(), name)
            metadata = archive.read('PlatoonSquadGenerator/mod_info.lua')
            self.assertIn(b'platoon_squad_generator_126', metadata)
            self.assertIn(b'version = 126', metadata)
            # Owner's mod_info standard (2026-12-21): brief expected
            # functionality, credits, AI disclosure, authorship and license
            # (the v82 baseline wording). No feature list in the name, no
            # 'experimental' stage label -- the version shows the stage.
            self.assertIn(b'name = "Platoon Squad Generator v126"', metadata)
            self.assertNotIn(b'experimental', metadata.lower())
            self.assertIn(b'collects newly built units', metadata)
            self.assertIn(b'License: MIT', metadata)
            self.assertIn(b'Attribution: original mod author MacJoystick', metadata)
            self.assertIn(b'AI disclosure', metadata)

            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            # v126: approach queue forensics -- the owner's question "who
            # removed the Move" must be answerable from the game log.
            self.assertIn(b'stage.queueWatch={last=qstate,', runtime)
            self.assertIn(b"assemblyLog(g,'approach_queue_watch'", runtime)
            self.assertIn(b"assemblyLog(g,'approach_queue_history'", runtime)
            self.assertIn(b"' last_state='..tostring(qw.last)", runtime)
            self.assertIn(b"' foreign_seen='..(qw.foreign and '1' or '0')", runtime)
            # A normal arrival is no forensic event: no transition line.
            self.assertIn(b"local arrived=(qstate=='empty'", runtime)
            self.assertIn(b"queue_ours='..tostring(ourMove)", runtime)
            # v125 markers must survive in the composed archive.
            self.assertIn(b'CANDIDATE_BLOCK_TIMEOUT=300', runtime)
            self.assertIn(b'STAGE_EMPTY_GRACE=150', runtime)
            self.assertIn(b"assemblyLog(g,'approach_empty_grace'", runtime)
            self.assertIn(b"grace=expired", runtime)
            self.assertIn(b"assemblyLog(g,'manual_restage_kept'", runtime)
            self.assertIn(b"local deadObjects=setmetatable({},{__mode='k'})", runtime)
            self.assertIn(b'influence_candidate_settled', runtime)

    def test_archive_is_not_rebuilt_silently(self):
        # The destination is opened in 'x' mode: an existing archive is
        # never overwritten by a stray rebuild.
        self.assertTrue(package.ARCHIVE.name.endswith('PlatoonSquadGenerator-126.zip'))
        with self.assertRaises(FileExistsError):
            package.build()


if __name__ == '__main__':
    unittest.main()
