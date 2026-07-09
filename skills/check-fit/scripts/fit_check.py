#!/usr/bin/env python3
"""Match a resume against a job posting and score the fit 0-10.

One Opus 4.8 call extracts the posting's requirements, judges each against the
resume (and profile, if present), and scores the overall fit. This script then
maps that score to a deterministic band and files a report under
~/.job-agent/applications/<company>-<role>/.

This is the fast "should I even bother with this one" read. For the full ATS
keyword + recruiter-scan callback-odds screen with tailoring, use ats-score.

usage: fit_check.py --jd PATH [--resume PATH] [--profile PATH] [--dir PATH]
  --resume   defaults to ~/.job-agent/master-resume.md
  --profile  defaults to ~/.job-agent/profile.md (used only if it exists)
  --dir      application dir; default derived from company/role in the JD

stdout: one JSON summary line:
  {"company","role","fit_score","band","verdict","must_have_total",
   "matched","partial","missed","total","dir","report","report_json"}
exit: 0 ok | 1 input error | otherwise ask_opus's exit code
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
SKILL_DIR = os.path.dirname(SCRIPT_DIR)
SHARED_DIR = os.path.join(os.path.dirname(SKILL_DIR), "_shared")
ASK_OPUS = os.path.join(SHARED_DIR, "ask_opus.py")
RUBRIC = os.path.join(SKILL_DIR, "references", "fit-rubric.md")

DATA_DIR = os.path.expanduser("~/.job-agent")
DEFAULT_RESUME = os.path.join(DATA_DIR, "master-resume.md")
DEFAULT_PROFILE = os.path.join(DATA_DIR, "profile.md")
APPS_DIR = os.path.join(DATA_DIR, "applications")

# fit_score bands. The user's brief: more than 7 = strong match or
# overqualified; 5 to 7 = partial (roughly 6 of 10 requirements met); below 5 =
# poor (only 2-3 match). Boundaries here are contiguous and match that intent.
BANDS = [
    ("poor", "Poor fit. Only a few requirements match. Do not waste your time.",
     lambda s: s < 5),
    ("partial", "Partial fit. Most of it matches but real gaps remain; "
     "tailor hard or weigh the effort.",
     lambda s: 5 <= s <= 7),
    ("strong", "Strong fit or overqualified. Worth applying.",
     lambda s: s > 7),
]

SCHEMA = {
    "type": "object",
    "properties": {
        "company": {"type": "string"},
        "role": {"type": "string"},
        "requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "requirement": {"type": "string"},
                    "importance": {"type": "string",
                                   "enum": ["must_have", "nice_to_have"]},
                    "status": {"type": "string",
                               "enum": ["match", "partial", "miss"]},
                    "evidence": {"type": "string"},
                },
                "required": ["requirement", "importance", "status",
                             "evidence"],
            },
        },
        "overqualified": {"type": "boolean"},
        "fit_score": {"type": "number", "minimum": 0, "maximum": 10},
        "standout_strengths": {"type": "array", "items": {"type": "string"}},
        "gaps": {"type": "array", "items": {"type": "string"}},
        "verdict_summary": {"type": "string"},
    },
    "required": ["company", "role", "requirements", "overqualified",
                 "fit_score", "standout_strengths", "gaps",
                 "verdict_summary"],
}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def ask_opus(prompt):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                     encoding="utf-8") as f:
        json.dump(SCHEMA, f)
        schema_path = f.name
    try:
        proc = subprocess.run([sys.executable, ASK_OPUS, "--schema-file",
                               schema_path], input=prompt,
                              capture_output=True, text=True)
    finally:
        os.unlink(schema_path)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.exit(proc.returncode)
    return json.loads(proc.stdout)


def build_prompt(jd, resume, profile):
    parts = [
        "Score how well this resume matches this job posting, per the rubric.",
        "",
        "<rubric>", read(RUBRIC), "</rubric>",
        "",
        "<job_posting>", jd, "</job_posting>",
        "",
        "<resume>", resume, "</resume>",
        "",
    ]
    if profile:
        parts += ["<profile>", profile, "</profile>", ""]
    else:
        parts += ["(No profile file available; judge from the resume alone.)",
                  ""]
    parts.append("Output exactly one JSON object matching the schema.")
    return "\n".join(parts)


def band_for(score):
    for name, blurb, test in BANDS:
        if test(score):
            return name, blurb
    # score is clamped 0-10 by the schema, so a fall-through cannot happen;
    # guard anyway rather than return None.
    return ("poor", BANDS[0][1])


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60] or "unknown"


def tally(reqs):
    matched = sum(1 for r in reqs if r["status"] == "match")
    partial = sum(1 for r in reqs if r["status"] == "partial")
    missed = sum(1 for r in reqs if r["status"] == "miss")
    must_have = sum(1 for r in reqs if r["importance"] == "must_have")
    return matched, partial, missed, must_have


def render_report(result, band_name, band_blurb, fit_score, counts):
    matched, partial, missed, must_have = counts
    total = len(result["requirements"])
    band_titles = {"strong": "STRONG FIT", "partial": "PARTIAL FIT",
                   "poor": "POOR FIT"}
    lines = [
        f"# Fit check: {result['role']} at {result['company']}",
        "",
        f"**Verdict: {band_titles[band_name]}**",
        "",
        f"- Fit score: **{fit_score:g}/10** ({band_blurb})",
        f"- Requirements matched: {matched} of {total} "
        f"(partial {partial}, missed {missed}; {must_have} were must-haves)",
        f"- Overqualified: {'yes' if result['overqualified'] else 'no'}",
        "",
        "## Verdict",
        "",
        result["verdict_summary"],
        "",
        "## Requirements",
        "",
        "| Requirement | Importance | Status | Evidence |",
        "|---|---|---|---|",
    ]
    for r in result["requirements"]:
        lines.append(f"| {r['requirement']} | {r['importance']} | "
                     f"{r['status']} | {r['evidence']} |")
    lines += ["", "## Standout strengths", ""]
    if result["standout_strengths"]:
        lines += [f"- {s}" for s in result["standout_strengths"]]
    else:
        lines.append("- (none for this posting)")
    lines += ["", "## Gaps", ""]
    if result["gaps"]:
        lines += [f"- {g}" for g in result["gaps"]]
    else:
        lines.append("- (none material)")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jd", required=True)
    parser.add_argument("--resume", default=DEFAULT_RESUME)
    parser.add_argument("--profile", default=DEFAULT_PROFILE)
    parser.add_argument("--dir")
    args = parser.parse_args()

    for label, path in (("job posting", args.jd), ("resume", args.resume)):
        if not os.path.exists(path):
            print(f"fit_check: {label} not found at {path}", file=sys.stderr)
            return 1

    profile = read(args.profile) if os.path.exists(args.profile) else ""

    result = ask_opus(build_prompt(read(args.jd), read(args.resume), profile))
    fit_score = result["fit_score"]
    band_name, band_blurb = band_for(fit_score)
    counts = tally(result["requirements"])
    matched, partial, missed, must_have = counts

    app_dir = args.dir or os.path.join(
        APPS_DIR, f"{slugify(result['company'])}-{slugify(result['role'])}")
    os.makedirs(app_dir, exist_ok=True)

    # File the JD alongside the report if it lives elsewhere (e.g. .incoming).
    jd_dest = os.path.join(app_dir, "jd.md")
    if os.path.abspath(args.jd) != os.path.abspath(jd_dest):
        shutil.copyfile(args.jd, jd_dest)
        jd_html = os.path.join(os.path.dirname(args.jd), "jd.html")
        if os.path.exists(jd_html):
            shutil.copyfile(jd_html, os.path.join(app_dir, "jd.html"))

    report_md = os.path.join(app_dir, "fit-report.md")
    report_json = os.path.join(app_dir, "fit-report.json")
    full = dict(result, band=band_name, band_blurb=band_blurb,
                matched=matched, partial=partial, missed=missed,
                must_have_total=must_have, total=len(result["requirements"]))
    with open(report_md, "w", encoding="utf-8") as f:
        f.write(render_report(result, band_name, band_blurb, fit_score,
                              counts))
    with open(report_json, "w", encoding="utf-8") as f:
        json.dump(full, f, ensure_ascii=False, indent=1)

    print(json.dumps({
        "company": result["company"], "role": result["role"],
        "fit_score": fit_score, "band": band_name, "verdict": band_blurb,
        "must_have_total": must_have, "matched": matched, "partial": partial,
        "missed": missed, "total": len(result["requirements"]),
        "dir": app_dir, "report": report_md, "report_json": report_json,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
