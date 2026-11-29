import os
import pathlib
import subprocess
import tempfile
import unittest

import yaml

ACTION = pathlib.Path(__file__).resolve().parents[2] / ".github" / "actions" / "resolve-version"


def resolve(version, auto="1.2.0", kind="none", fmt="semver"):
    (step,) = yaml.safe_load((ACTION / "action.yml").read_text())["runs"]["steps"]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        cliff = tmp / "git-cliff"
        cliff.write_text(f"#!/usr/bin/env bash\necho {auto}\n")
        cliff.chmod(0o755)
        repo = tmp / "repo"
        subprocess.run(["git", "-c", "init.templateDir=", "init", "-q", str(repo)], check=True)
        output = tmp / "output"
        output.touch()
        env = {
            **os.environ,
            "PATH": f"{tmp}:{os.environ['PATH']}",
            "GITHUB_ACTION_PATH": str(ACTION),
            "GITHUB_OUTPUT": str(output),
            "REQUESTED": version,
            "FORCE": "true",
            "KIND": kind,
            "FORMAT": fmt,
            "CLIFF_CONFIG": "/dev/null",
        }
        proc = subprocess.run(
            ["bash", "-e", "-o", "pipefail", "-c", step["run"]],
            env=env,
            cwd=repo,
            capture_output=True,
            text=True,
        )
        values = dict(line.split("=", 1) for line in output.read_text().splitlines())
        return proc, values


class PrereleaseClassification(unittest.TestCase):
    def prerelease(self, version, **kw):
        proc, values = resolve(version, **kw)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return values["prerelease"]

    def test_stable_release(self):
        self.assertEqual(self.prerelease("1.2.0"), "false")

    def test_semver_release_candidate(self):
        self.assertEqual(self.prerelease("1.2.0-rc.1"), "true")

    def test_pep440_release_candidate(self):
        self.assertEqual(self.prerelease("1.2.0rc1", fmt="pep440"), "true")

    def test_release_candidate_with_build_metadata_is_still_a_prerelease(self):
        self.assertEqual(self.prerelease("1.2.0-rc.1+build.7"), "true")

    def test_build_metadata_that_looks_like_a_prerelease_is_not_one(self):
        self.assertEqual(self.prerelease("1.2.0+rc1"), "false")

    def test_stable_release_with_build_metadata(self):
        self.assertEqual(self.prerelease("1.2.0+build.7"), "false")


class CandidateFromVersionWithBuildMetadata(unittest.TestCase):
    def test_candidate_suffix_goes_before_the_build_metadata(self):
        proc, values = resolve("1.2.0+build.7", kind="rc")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(values["version"], "1.2.0-rc.1+build.7")
        self.assertEqual(values["prerelease"], "true")

    def test_metadata_that_looks_like_a_prerelease_still_gets_a_candidate(self):
        proc, values = resolve("1.2.0+rc1", kind="rc")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(values["version"], "1.2.0-rc.1+rc1")
        self.assertEqual(values["prerelease"], "true")


if __name__ == "__main__":
    unittest.main()
