"""Archive completeness and reproducibility; does not validate a real FAF installation."""
from pathlib import Path
import importlib.util
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('package_squad_preview', ROOT/'tools/package_squad_preview.py')
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)

class PreviewPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Historical ZIPs are no longer tracked. A clean checkout must build
        # this local artifact before checking its members.
        package.main()

    def test_archive_contains_exact_tracked_files(self):
        with ZipFile(package.ARCHIVE) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.namelist(), sorted(package.FILES))
            for name in package.FILES:
                self.assertEqual(archive.read(name), (package.SOURCE_ROOT/name).read_bytes(), name)
    def test_paths_stay_in_mod_directory(self):
        for name in package.FILES:
            self.assertTrue(name.startswith('SquadAssembly/'))
            self.assertNotIn('..', Path(name).parts)

if __name__=='__main__': unittest.main()
