import os
import pathlib
import subprocess
import tempfile
import unittest

import yaml

WORKFLOW = pathlib.Path(__file__).resolve().parents[2] / ".github" / "workflows" / "common-release-tag.yml"
STEP = "Check the branch has not moved since dispatch"


def steps():
    (job,) = yaml.safe_load(WORKFLOW.read_text())["jobs"].values()
    return job["steps"]


def names():
    return [s.get("name") for s in steps()]


def run_guard(dispatched_sha, input_ref="", dispatched_ref="refs/heads/main"):
    step = next(s for s in steps() if s.get("name") == STEP)
    with tempfile.TemporaryDirectory() as tmp:
        git = ["git", "-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "-c", "init.templateDir=", "init", "-q", tmp], check=True)
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "dispatched"], cwd=tmp, check=True)
        dispatched = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tmp, text=True).strip()
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "merged during checks"], cwd=tmp, check=True)
        sha = dispatched if dispatched_sha == "first" else subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=tmp, text=True
        ).strip()
        env = {
            **os.environ,
            "SHA": sha,
            "BRANCH": input_ref or dispatched_ref,
            "INPUT_REF": input_ref,
            "DISPATCHED_REF": dispatched_ref,
        }
        return subprocess.run(
            ["bash", "-e", "-o", "pipefail", "-c", step["run"]], cwd=tmp, env=env, capture_output=True, text=True
        )


class TagsTheValidatedCommit(unittest.TestCase):
    def test_guard_sits_between_checkout_and_tagging(self):
        ordered = names()
        self.assertIn(STEP, ordered)
        guard = ordered.index(STEP)
        checkout = next(i for i, s in enumerate(steps()) if str(s.get("uses", "")).startswith("actions/checkout"))
        self.assertLess(checkout, guard)
        self.assertLess(guard, ordered.index("Create and push the tag"))

    def test_guard_passes_when_the_branch_has_not_moved(self):
        proc = run_guard("head")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_guard_fails_before_tagging_when_the_branch_moved(self):
        proc = run_guard("first")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("moved", proc.stdout)

    def test_the_branch_comparison_is_not_a_github_expression(self):
        step = next(s for s in steps() if s.get("name") == STEP)
        self.assertNotIn("if", step)

    def test_a_short_ref_naming_the_dispatched_branch_is_compared(self):
        self.assertNotEqual(run_guard("first", input_ref="main").returncode, 0)

    def test_a_fully_qualified_ref_naming_the_dispatched_branch_is_compared(self):
        self.assertNotEqual(run_guard("first", input_ref="refs/heads/main").returncode, 0)

    def test_an_explicit_ref_naming_another_branch_is_not_compared(self):
        proc = run_guard("first", input_ref="release/1.x")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_branch_names_differing_only_in_case_are_different_branches(self):
        proc = run_guard("first", input_ref="release/rc", dispatched_ref="refs/heads/release/RC")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
