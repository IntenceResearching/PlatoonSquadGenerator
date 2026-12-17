"""Composition checks for the experimental overlay; never builds a ZIP."""
from pathlib import Path
import importlib.util
import os
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('overlay_preflight', ROOT / 'tools/check_v84_overlay.py')
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)
pack_spec = importlib.util.spec_from_file_location('pack82', ROOT / 'tools/package_squad_playtest.py')
pack = importlib.util.module_from_spec(pack_spec)
pack_spec.loader.exec_module(pack)


class OverlayPreflightTests(unittest.TestCase):
    def test_actual_composition_and_identity(self):
        base = ROOT / 'mods/current/PlatoonSquadGenerator'
        overlay = ROOT / 'experiments/rally-84/PlatoonSquadGenerator'
        selected = preflight.composition(base, overlay, pack.FILES)
        self.assertEqual(len(selected), len(pack.FILES))
        self.assertEqual({name for name, _, origin in selected if origin == 'overlay'}, preflight.EXPECTED_OVERLAY)
        self.assertEqual(pack.read_release(base / 'mod_info.lua')[0],
                         int(os.environ.get('PSG_TEST_SUBSTITUTED_VERSION','84')) if os.environ.get('PSG_TEST_FULL_OVERLAY') == '1' else 82)
        self.assertEqual(pack.read_release(overlay / 'mod_info.lua'), (84, 'platoon_squad_generator_84'))
        for name, path, origin in selected:
            self.assertEqual(path.read_bytes(), ((overlay if origin == 'overlay' else base) / name).read_bytes())

    def test_historical_release_baseline_is_independent_of_substitution(self):
        from zipfile import ZipFile
        base = ROOT / 'mods/current'
        selected = Path(os.environ.get('PSG_TEST_V82_SOURCE_ROOT', str(base)))
        self.assertEqual(pack.read_release(selected/'PlatoonSquadGenerator/mod_info.lua'),
                         (82, 'platoon_squad_generator_82'))
        if os.environ.get('PSG_TEST_V82_SOURCE_ROOT'):
            self.assertNotEqual(selected.resolve(), base.resolve())
        with ZipFile(ROOT/'releases/PlatoonSquadGenerator-82.zip') as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(pack.FILES))
            for name in pack.FILES:
                self.assertEqual(archive.read(name), (selected/name).read_bytes(), name)

    def test_missing_extra_and_duplicate_entries_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base'; overlay = Path(tmp) / 'overlay'
            base.mkdir(); overlay.mkdir()
            (base / 'one').write_text('old'); (base / 'two').write_text('base')
            (overlay / 'one').write_text('changed')
            names = ['PlatoonSquadGenerator/one', 'PlatoonSquadGenerator/two']
            result = preflight.composition(base, overlay, names, {'one'})
            self.assertEqual([(name, origin) for name, _, origin in result], [('one', 'overlay'), ('two', 'base')])
            for invalid in (names + [names[0]], names + ['PlatoonSquadGenerator/../outside'], names[:1]):
                with self.assertRaises(ValueError):
                    preflight.composition(base, overlay, invalid, {'one'})
            (overlay / 'extra').write_text('not reviewed')
            with self.assertRaises(ValueError):
                preflight.composition(base, overlay, names, {'one'})
            (overlay / 'extra').unlink(); (overlay / 'one').unlink()
            with self.assertRaises(ValueError):
                preflight.composition(base, overlay, names, {'one'})

    def test_symlinks_are_not_followed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base'; overlay = Path(tmp) / 'overlay'
            base.mkdir(); overlay.mkdir()
            (base / 'one').write_text('base')
            (overlay / 'one').symlink_to(base / 'one')
            with self.assertRaises(ValueError):
                preflight.composition(base, overlay, ['PlatoonSquadGenerator/one'], {'one'})


if __name__ == '__main__':
    unittest.main()
