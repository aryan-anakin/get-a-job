#!/usr/bin/env python3
"""ATS verdict-fork test: hard-fail JD must yield dont_bother; near-match JD
should yield tailor, then tailoring must improve or hold the composite and
pass the prose lint and provenance audit.

usage: ats_fork.py --resume PATH --profile PATH --workdir DIR
exit: 0 pass | 1 fail
"""
import argparse
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SCORE = os.path.join(REPO, "skills", "ats-score", "scripts", "score_ats.py")
TAILOR = os.path.join(REPO, "skills", "ats-score", "scripts",
                      "tailor_resume.py")
CHECK_PROSE = os.path.join(REPO, "skills", "_shared", "check_prose.py")
FIXTURES = os.path.join(REPO, "tests", "fixtures")


def run(cmd, expect_zero=True):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if expect_zero and proc.returncode != 0:
        print(f"FAIL: {' '.join(cmd)} exited {proc.returncode}\n{proc.stderr}")
        sys.exit(1)
    return proc


def score(jd, resume, profile, app_dir, tailored=False):
    cmd = [sys.executable, SCORE, "--jd", jd, "--resume", resume,
           "--profile", profile, "--dir", app_dir]
    if tailored:
        cmd.append("--tailored")
    return json.loads(run(cmd).stdout.strip().splitlines()[-1])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--workdir", required=True)
    args = parser.parse_args()

    # Branch 1: fundamental mismatch must be a blunt no.
    hard = score(os.path.join(FIXTURES, "jd-hard-fail.md"), args.resume,
                 args.profile, os.path.join(args.workdir, "app-hardfail"))
    print(f"hard-fail JD -> verdict={hard['verdict']} gate={hard['gate']} "
          f"band={hard['band']}")
    if hard["verdict"] != "dont_bother" or hard["gate"] != "fail":
        print("FAIL: hard-fail JD did not produce dont_bother/fail")
        return 1

    # Branch 2: near match should be tailorable.
    near_dir = os.path.join(args.workdir, "app-nearmatch")
    near = score(os.path.join(FIXTURES, "jd-near-match.md"), args.resume,
                 args.profile, near_dir)
    print(f"near-match JD -> verdict={near['verdict']} gate={near['gate']} "
          f"composite={near['composite']} band={near['band']}")
    if near["verdict"] == "dont_bother":
        print("FAIL: near-match JD produced dont_bother")
        return 1
    if near["verdict"] == "apply_as_is":
        print("PASS (near-match already competitive; tailoring not exercised)")
        return 0

    tailored_path = os.path.join(near_dir, "tailored-resume.md")
    run([sys.executable, TAILOR,
         "--jd", os.path.join(near_dir, "jd.md"),
         "--report", near["report_json"],
         "--master", args.resume, "--profile", args.profile,
         "--out", tailored_path])
    run([sys.executable, CHECK_PROSE, tailored_path])
    print("tailored resume passes prose lint")

    rescore = score(os.path.join(near_dir, "jd.md"), tailored_path,
                    args.profile, near_dir, tailored=True)
    print(f"re-score -> composite {near['composite']} -> "
          f"{rescore['composite']}, band={rescore['band']}")
    flags = json.load(open(rescore["report_json"]))\
        .get("provenance_flags", [])
    if flags:
        print(f"FAIL: provenance flags on tailored resume: {flags}")
        return 1
    print("provenance audit clean")
    if rescore["composite"] < near["composite"]:
        print("FAIL: tailoring lowered the composite")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
