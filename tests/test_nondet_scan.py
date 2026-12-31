"""[DESYNC-FIX Z12] the static gate against non-deterministic Sim patterns (T10).

T10: a file with `tostring(a) < tostring(b)` fails the gate; the same text in a
comment does not; an allowlist entry covers a justified line and nothing else;
the shipped build's own Sim paths pass with the committed allowlist, and the
CI step names exactly those paths (the newest overlay plus the v82 baseline
file the archive takes unchanged).
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCANNER = ROOT / "tools/nondet_scan.py"
ALLOWLIST = ROOT / "tools/nondet_allowlist.txt"
WORKFLOW = ROOT / ".github/workflows/checks.yml"
OVERLAY = "experiments/rally-191/PlatoonSquadGenerator"
SIM_PATHS = [f"{OVERLAY}/lua/{name}.lua" for name in (
    "runtime", "service", "succession", "composition", "experimental", "heavy", "sacu",
    "trajectory", "chain_diagnostics", "perf")] + [
    f"{OVERLAY}/hook/lua/SimCallbacks.lua", f"{OVERLAY}/hook/lua/SimSync.lua", f"{OVERLAY}/hook/lua/sim",
    "mods/current/PlatoonSquadGenerator/lua/probe.lua"]

sys.path.insert(0, str(SCANNER.parent))
import nondet_scan  # noqa: E402


def run(args, cwd):
    return subprocess.run([sys.executable, str(SCANNER)] + args, cwd=cwd,
                          capture_output=True, text=True)


class NondetScanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_t10_a_tostring_comparator_fails_the_gate(self):
        self.write("sim/bad.lua", "table.sort(list, function(a, b) return tostring(a) < tostring(b) end)\n")
        result = run(["sim", "--out", "out"], cwd=self.dir)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("SORT-TOSTRING sim/bad.lua:1", result.stdout)
        report = json.loads((self.dir / "out/nondet.json").read_text())
        self.assertEqual([f["rule"] for f in report["findings"]], ["SORT-TOSTRING"])
        self.assertTrue((self.dir / "out/nondet.md").exists())

    def test_every_rule_fires_on_its_pattern_and_not_on_comments(self):
        samples = {
            "SORT-TOSTRING": "return tostring(a.Unit) < tostring(b.Unit)",
            "KEY-TOSTRING": "seen[tostring(unit)] = true",
            "RNG-MATH": "local r = math.random(1, 3)",
            "CLOCK-OS": "local t = os.time()",
            "CLOCK-SYSTEM": "local t = GetSystemTimeSeconds()",
            "BRIDGE-UI-IMPORT": "local ui = import('/lua/ui/game/gamemain.lua')",
            "ACTIVE-MODS-PAIRS": "for _, mod in pairs(__active_mods or {}) do end",
        }
        code = "\n".join(samples.values()) + "\n"
        comments = "\n".join("-- " + line for line in samples.values()) + "\n"
        block = "--[[\n" + "\n".join(samples.values()) + "\n]]\nlocal clean = 1\n"
        self.write("sim/code.lua", code)
        self.write("sim/comments.lua", comments + block)
        findings, _, _ = nondet_scan.scan([str(self.dir / "sim")], [], str(self.dir))
        self.assertEqual(sorted(f["rule"] for f in findings), sorted(samples))
        self.assertTrue(all(f["file"] == "sim/code.lua" for f in findings), findings)

    def test_an_allowlist_entry_covers_only_the_justified_line(self):
        self.write("sim/keys.lua", "cache[tostring(key)] = 1\nseen[tostring(unit)] = 2\n")
        allow = self.write("allow.txt",
                           "KEY-TOSTRING | sim/keys.lua | cache[tostring(key)] | key is a string\n")
        result = run(["sim", "--allowlist", str(allow), "--out", "out"], cwd=self.dir)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("sim/keys.lua:1 (allowed)", result.stdout)
        self.assertIn("KEY-TOSTRING sim/keys.lua:2:", result.stdout)
        self.assertNotIn("sim/keys.lua:2 (allowed)", result.stdout)

    def test_unused_allowlist_entries_are_reported_and_fail_only_in_strict_mode(self):
        self.write("sim/ok.lua", "local a = 1\n")
        allow = self.write("allow.txt", "KEY-TOSTRING | sim/ok.lua | gone[tostring(x)] | stale\n")
        relaxed = run(["sim", "--allowlist", str(allow), "--out", "out"], cwd=self.dir)
        self.assertEqual(relaxed.returncode, 0, relaxed.stdout)
        self.assertIn("UNUSED-ALLOWLIST", relaxed.stdout)
        strict = run(["sim", "--allowlist", str(allow), "--strict-allowlist", "--out", "out"], cwd=self.dir)
        self.assertEqual(strict.returncode, 1, strict.stdout)

    def test_fail_on_selects_the_failing_rules(self):
        self.write("sim/clock.lua", "local t = os.clock()\n")
        self.assertEqual(run(["sim", "--fail-on=none", "--out", "out"], cwd=self.dir).returncode, 0)
        self.assertEqual(run(["sim", "--fail-on=SORT-TOSTRING", "--out", "out"], cwd=self.dir).returncode, 0)
        self.assertEqual(run(["sim", "--fail-on=CLOCK-OS", "--out", "out"], cwd=self.dir).returncode, 1)
        self.assertEqual(run(["sim", "--fail-on=NO-SUCH-RULE", "--out", "out"], cwd=self.dir).returncode, 2)

    def test_a_missing_path_is_a_configuration_error_unless_ignored(self):
        self.assertEqual(run(["nowhere", "--out", "out"], cwd=self.dir).returncode, 2)
        self.assertEqual(run(["nowhere", "--ignore-missing", "--out", "out"], cwd=self.dir).returncode, 0)

    def test_the_repository_sim_paths_pass_with_the_committed_allowlist(self):
        result = run(SIM_PATHS + ["--allowlist", str(ALLOWLIST), "--fail-on=all",
                                  "--strict-allowlist", "--out", os.path.join(self.tmp.name, "out")],
                     cwd=ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(Path(self.tmp.name, "out/nondet.json").read_text(encoding="utf-8"))
        self.assertEqual(report["missing"], [])
        self.assertTrue(all(f["allowed"] for f in report["findings"]), report["findings"])
        # The gate is not vacuous: every rule that fires here is covered by a line with a reason.
        self.assertEqual(sorted({f["rule"] for f in report["findings"]}),
                         ["ACTIVE-MODS-PAIRS", "CLOCK-SYSTEM", "KEY-TOSTRING", "SORT-TOSTRING"])

    def test_the_ci_step_scans_the_newest_overlay_with_the_committed_allowlist(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        step = text[text.index("- name: Desync pattern gate"):text.index("- name: Run mock tests")]
        self.assertIn("python3 tools/nondet_scan.py", step)
        for path in SIM_PATHS:
            self.assertIn(path, step, path)
        self.assertIn("--allowlist tools/nondet_allowlist.txt --fail-on=all --strict-allowlist", step)
        overlays = sorted(int(p.name.split("-")[-1]) for p in (ROOT / "experiments").glob("rally-*")
                          if p.name.split("-")[-1].isdigit())
        self.assertEqual(OVERLAY, f"experiments/rally-{overlays[-1]}/PlatoonSquadGenerator",
                         "the gate must follow the newest overlay")
        # The UI modules are not Sim paths: none of them is scanned.
        for name in ("lua/ui.lua", "lua/map_markers.lua", "lua/localization.lua", "lua/factory_counters.lua",
                     "lua/route_diagnostics.lua", "hook/lua/UserSync.lua", "hook/lua/ui/game/gamemain.lua"):
            self.assertNotIn(name, step, name)

    def test_the_allowlist_names_only_justified_lines(self):
        entries = nondet_scan.load_allowlist(str(ALLOWLIST))
        self.assertTrue(entries)
        for entry in entries:
            self.assertTrue(entry["path"].startswith(OVERLAY + "/"), entry)
            self.assertGreater(len(entry["why"]), 40, entry)
            self.assertNotIn("TODO", entry["why"])
            self.assertNotIn("pending", entry["why"].lower())
        rules = {entry["rule"] for entry in entries}
        self.assertNotIn("RNG-MATH", rules)
        self.assertNotIn("CLOCK-OS", rules)
        self.assertNotIn("BRIDGE-UI-IMPORT", rules)

    def test_the_v188_sim_hook_would_fail_the_gate(self):
        """A first-match lookup (the v188 text) is what the ACTIVE-MODS-PAIRS rule exists for."""
        before = ROOT / "experiments/rally-188/PlatoonSquadGenerator/hook/lua/SimCallbacks.lua"
        result = run([str(before), "--allowlist", str(ALLOWLIST), "--fail-on=all",
                      "--out", os.path.join(self.tmp.name, "out")], cwd=ROOT)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("ACTIVE-MODS-PAIRS", result.stdout)
        self.assertNotIn("(allowed)", result.stdout)


if __name__ == "__main__":
    unittest.main()
