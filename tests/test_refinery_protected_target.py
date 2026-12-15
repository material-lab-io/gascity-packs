"""gcf-fz5f: the refinery must not push directly to a protected target; it hands off as a pull request."""
import os
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

FORMULA = Path(__file__).resolve().parents[1] / "gastown/formulas/mol-refinery-patrol.toml"
START = "# A protected target refuses the direct push"
END = "\nblock_existing_pr() {"


def block() -> str:
    text = [s["description"] for s in tomllib.loads(FORMULA.read_text())["steps"] if START in s.get("description", "")]
    assert len(text) == 1, "the protected-target block must sit in exactly one step"
    body = text[0]
    return body[body.index(START):body.index(END)]


class ProtectedTarget(unittest.TestCase):
    def strategy(self, protected, rules, start="direct", repo="o/r"):
        """protected / rules: what the fake gh prints, or None for a failed call."""
        with tempfile.TemporaryDirectory() as d:
            gh = Path(d, "gh")
            say = lambda v: "exit 1" if v is None else f"echo '{v}'"
            gh.write_text(f'#!/bin/sh\ncase "$2" in\n  */rules/*) {say(rules)} ;;\n  *) {say(protected)} ;;\nesac\n')
            gh.chmod(0o755)
            script = f'set -u\nMERGE_STRATEGY={start}\nORIGIN_REPO="{repo}"\nTARGET=main\n{block()}\necho "=$MERGE_STRATEGY"\n'
            out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True,
                                 env={**os.environ, "PATH": d + os.pathsep + os.environ["PATH"]}).stdout
        return out.strip().splitlines()[-1][1:]

    def test_classic_protection_switches_to_mr(self):
        self.assertEqual(self.strategy("true", "0"), "mr")

    def test_a_ruleset_alone_switches_to_mr(self):
        self.assertEqual(self.strategy("false", "2"), "mr")

    def test_an_open_branch_stays_direct(self):
        self.assertEqual(self.strategy("false", "0"), "direct")

    def test_unreadable_protection_stays_direct(self):
        self.assertEqual(self.strategy(None, None), "direct")

    def test_no_origin_repo_is_not_looked_up(self):
        self.assertEqual(self.strategy("true", "1", repo=""), "direct")

    def test_an_explicit_other_strategy_is_left_alone(self):
        self.assertEqual(self.strategy("true", "1", start="local"), "local")


if __name__ == "__main__":
    unittest.main()
