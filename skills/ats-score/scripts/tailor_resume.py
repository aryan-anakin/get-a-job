#!/usr/bin/env python3
"""Generate a tailored resume copy for one job posting. Master is never touched.

usage: tailor_resume.py --jd PATH --report PATH --out PATH
                        [--master PATH] [--profile PATH] [--note TEXT]
  --report  the ats-report.json from score_ats.py (fixable_issues drive edits)
  --note    extra instruction, e.g. provenance flags from a failed audit

Runs the check_prose.py linter on the draft and re-prompts until clean,
max 3 passes.

exit: 0 ok | 1 input error | 9 still failing lint after 3 passes
      | otherwise ask_opus's exit code
"""
import argparse
import json
import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
SKILL_DIR = os.path.dirname(SCRIPT_DIR)
SHARED_DIR = os.path.join(os.path.dirname(SKILL_DIR), "_shared")
ASK_OPUS = os.path.join(SHARED_DIR, "ask_opus.py")
CHECK_PROSE = os.path.join(SHARED_DIR, "check_prose.py")
WRITING_RULES = os.path.join(SHARED_DIR, "writing-rules.md")
TAILORING_RULES = os.path.join(SKILL_DIR, "references", "tailoring-rules.md")

DATA_DIR = os.path.expanduser("~/.job-agent")
MAX_LINT_PASSES = 3


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def ask_opus(prompt):
    proc = subprocess.run([sys.executable, ASK_OPUS], input=prompt,
                          capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.exit(proc.returncode)
    text = proc.stdout.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    return text


def lint(path):
    proc = subprocess.run([sys.executable, CHECK_PROSE, path],
                          capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jd", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--master",
                        default=os.path.join(DATA_DIR, "master-resume.md"))
    parser.add_argument("--profile",
                        default=os.path.join(DATA_DIR, "profile.md"))
    parser.add_argument("--note")
    args = parser.parse_args()

    for label, path in (("job posting", args.jd), ("report", args.report),
                        ("master resume", args.master),
                        ("profile", args.profile)):
        if not os.path.exists(path):
            print(f"tailor_resume: {label} not found at {path}",
                  file=sys.stderr)
            return 1

    report = json.loads(read(args.report))
    issues = json.dumps(report.get("fixable_issues", []), indent=1)

    parts = [
        "Produce a tailored copy of this master resume for this job posting,",
        "per the tailoring rules. The screening report's fixable_issues list",
        "is your work order: address every item truthfully.",
        "",
        "<tailoring_rules>", read(TAILORING_RULES), "</tailoring_rules>",
        "",
        "<writing_rules>", read(WRITING_RULES), "</writing_rules>",
        "",
        "<job_posting>", read(args.jd), "</job_posting>",
        "",
        "<fixable_issues>", issues, "</fixable_issues>",
        "",
        "<master_resume>", read(args.master), "</master_resume>",
        "",
        "<profile>", read(args.profile), "</profile>",
        "",
    ]
    if args.note:
        parts += [f"Additional instruction: {args.note}", ""]
    parts.append("Output only the tailored resume markdown, nothing else.")

    draft = ask_opus("\n".join(parts))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    for attempt in range(1, MAX_LINT_PASSES + 1):
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(draft.rstrip() + "\n")
        code, violations = lint(args.out)
        if code == 0:
            print(args.out)
            return 0
        print(f"tailor_resume: lint pass {attempt} found violations:\n"
              f"{violations}", file=sys.stderr)
        if attempt == MAX_LINT_PASSES:
            break
        draft = ask_opus("\n".join([
            "A linter found violations of the writing rules in this tailored",
            "resume draft. Rewrite it fixing every violation. Change nothing",
            "else.",
            "",
            "<writing_rules>", read(WRITING_RULES), "</writing_rules>",
            "",
            "<violations>", violations, "</violations>",
            "",
            "<draft>", draft, "</draft>",
            "",
            "Output only the corrected resume markdown, nothing else.",
        ]))

    print(f"tailor_resume: still failing lint after {MAX_LINT_PASSES} passes;"
          f" draft left at {args.out}", file=sys.stderr)
    return 9


if __name__ == "__main__":
    sys.exit(main())
