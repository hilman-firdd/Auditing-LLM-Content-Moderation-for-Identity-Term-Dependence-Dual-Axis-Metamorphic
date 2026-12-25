"""run_queue.sh must refuse a mode it does not know instead of falling through to the old ablation queue (which would run other work and end with exit 0,
so that resume_queue.sh would log 'finished'). No model, server or study file is touched: the guard sits before anything else in the script."""
import os, re, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
SRC = open("run_queue.sh", encoding="utf-8").read()


class UnknownModes(unittest.TestCase):
    def run_mode(self, *args): return subprocess.run(["bash", "run_queue.sh", *args], capture_output=True, text=True, timeout=30)

    def test_unknown_modes_are_refused_with_exit_2_and_nothing_runs(self):
        for mode in ("e1cf_sens", "bogus", "E1CF_V2", "main "):
            r = self.run_mode(mode); self.assertEqual(r.returncode, 2, mode); self.assertIn("unknown mode", r.stderr); self.assertIn("Nothing was run", r.stderr)

    def test_the_guard_comes_before_anything_that_could_start_work(self):
        g = SRC.index('case "${1:-}" in')
        for later in ("run_common.sh", "check_ollama", "check_python", "env_manifest.py", "run_one"): self.assertLess(g, SRC.index(later), later)

    def test_every_mode_branch_of_the_script_is_in_the_allowed_list(self):
        branches = set(re.findall(r'if \[ "\$\{1:-\}" = (\w+) \]', SRC)); allowed = set(re.search(r'""\|([\w|]+)\) ;;', SRC).group(1).split("|"))
        self.assertTrue(branches); self.assertEqual(branches, allowed)

    def test_e1cf_sens_stays_refused_until_its_branch_exists(self):
        self.assertNotIn("e1cf_sens", " ".join(re.findall(r'if \[ "\$\{1:-\}" = (\w+) \]', SRC)))


if __name__ == "__main__":
    unittest.main()
