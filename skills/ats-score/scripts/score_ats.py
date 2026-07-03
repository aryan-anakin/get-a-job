#!/usr/bin/env python3
"""Screen a resume against a job posting: ATS + recruiter simulation.

One Opus 4.8 call produces structured findings per the rubric; this script
then applies deterministic verdict rules, renders the report, and files
everything under ~/.job-agent/applications/<company>-<role>/.

usage: score_ats.py --jd PATH [--resume PATH] [--profile PATH]
                    [--dir PATH] [--tailored]
  --resume   defaults to ~/.job-agent/master-resume.md
  --profile  defaults to ~/.job-agent/profile.md
  --dir      application dir; default derived from company/role in the JD
  --tailored re-score mode: runs the provenance audit and writes
             ats-report-tailored.{md,json} instead of ats-report.{md,json}

stdout: one JSON summary line:
  {"verdict","band","composite","gate","keyword_score","recruiter_score",
   "dir","report","report_json"}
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
RUBRIC = os.path.join(SKILL_DIR, "references", "ats-rubric.md")

DATA_DIR = os.path.expanduser("~/.job-agent")
DEFAULT_RESUME = os.path.join(DATA_DIR, "master-resume.md")
DEFAULT_PROFILE = os.path.join(DATA_DIR, "profile.md")
APPS_DIR = os.path.join(DATA_DIR, "applications")

BANDS = [
    (0, 24, "very unlikely (<5%)"),
    (25, 44, "long shot (5-15%)"),
    (45, 64, "possible (15-30%)"),
    (65, 79, "competitive (30-50%)"),
    (80, 100, "strong (50%+)"),
]

SCHEMA = {
    "type": "object",
    "properties": {
        "company": {"type": "string"},
        "role": {"type": "string"},
        "hard_requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "requirement": {"type": "string"},
                    "status": {"type": "string",
                               "enum": ["met", "partial", "not_met"]},
                    "non_negotiable": {"type": "boolean"},
                    "evidence": {"type": "string"},
                },
                "required": ["requirement", "status", "non_negotiable",
                             "evidence"],
            },
        },
        "keyword_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "keywords_matched": {"type": "array", "items": {"type": "string"}},
        "keywords_missing_fixable": {"type": "array",
                                     "items": {"type": "string"}},
        "keywords_missing_absent": {"type": "array",
                                    "items": {"type": "string"}},
        "recruiter_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "recruiter_observations": {"type": "array",
                                   "items": {"type": "string"}},
        "fixable_issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"issue": {"type": "string"},
                               "fix": {"type": "string"}},
                "required": ["issue", "fix"],
            },
        },
        "unfixable_gaps": {"type": "array", "items": {"type": "string"}},
        "provenance_flags": {"type": "array", "items": {"type": "string"}},
        "assessment": {"type": "string"},
    },
    "required": ["company", "role", "hard_requirements", "keyword_score",
                 "keywords_matched", "keywords_missing_fixable",
                 "keywords_missing_absent", "recruiter_score",
                 "recruiter_observations", "fixable_issues",
                 "unfixable_gaps", "assessment"],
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


def build_prompt(jd, resume, profile, tailored):
    parts = [
        "Screen this resume against this job posting per the rubric.",
        "",
        "<rubric>", read(RUBRIC), "</rubric>",
        "",
        "<job_posting>", jd, "</job_posting>",
        "",
        "<resume>", resume, "</resume>",
        "",
        "<profile>", profile, "</profile>",
        "",
    ]
    if tailored:
        parts += [
            "This is a TAILORED resume being re-screened. Run the provenance",
            "audit: report any resume claim without clear profile support in",
            "provenance_flags (empty list if all claims are supported).",
            "",
        ]
    parts.append("Output exactly one JSON object matching the schema.")
    return "\n".join(parts)


def band_for(composite, partial_gate):
    idx = next(i for i, (lo, hi, _) in enumerate(BANDS)
               if lo <= composite <= hi)
    if partial_gate:
        idx = max(0, idx - 1)
    return BANDS[idx][2]


def decide(result):
    reqs = result["hard_requirements"]
    gate_fail = any(r["status"] == "not_met" and r["non_negotiable"]
                    for r in reqs)
    partial_gate = (not gate_fail and
                    any(r["status"] in ("not_met", "partial") for r in reqs))
    composite = round(0.5 * result["keyword_score"] +
                      0.5 * result["recruiter_score"])
    unfixable = result.get("unfixable_gaps", [])

    if gate_fail:
        return "dont_bother", "do not apply (<5%)", composite, "fail"
    gate = "partial" if partial_gate else "pass"
    band = band_for(composite, partial_gate)
    if (composite < 25 and unfixable) or len(unfixable) >= 3:
        return "dont_bother", band, composite, gate
    if result.get("fixable_issues"):
        return "tailor", band, composite, gate
    return "apply_as_is", band, composite, gate


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60] or "unknown"


def render_report(result, verdict, band, composite, gate, tailored):
    verdict_titles = {
        "dont_bother": "DO NOT BOTHER APPLYING",
        "tailor": "APPLY, BUT TAILOR FIRST",
        "apply_as_is": "APPLY AS IS",
    }
    lines = [
        f"# ATS screen: {result['role']} at {result['company']}"
        + (" (tailored resume)" if tailored else ""),
        "",
        f"**Verdict: {verdict_titles[verdict]}**",
        "",
        f"- Callback band: **{band}**",
        f"- Composite: {composite}/100 "
        f"(keywords {result['keyword_score']}, "
        f"recruiter scan {result['recruiter_score']})",
        f"- Hard-requirements gate: {gate}",
        "",
        "## Assessment",
        "",
        result["assessment"],
        "",
        "## Hard requirements",
        "",
        "| Requirement | Status | Non-negotiable | Evidence |",
        "|---|---|---|---|",
    ]
    for r in result["hard_requirements"]:
        lines.append(f"| {r['requirement']} | {r['status']} | "
                     f"{'yes' if r['non_negotiable'] else 'no'} | "
                     f"{r['evidence']} |")
    lines += [
        "",
        "## Keywords",
        "",
        f"- Matched: {', '.join(result['keywords_matched']) or '(none)'}",
        f"- Missing but supported by profile: "
        f"{', '.join(result['keywords_missing_fixable']) or '(none)'}",
        f"- Missing and absent from profile: "
        f"{', '.join(result['keywords_missing_absent']) or '(none)'}",
        "",
        "## Recruiter scan",
        "",
    ]
    lines += [f"- {obs}" for obs in result["recruiter_observations"]]
    if result.get("fixable_issues"):
        lines += ["", "## Fixable issues", ""]
        lines += [f"- **{i['issue']}**: {i['fix']}"
                  for i in result["fixable_issues"]]
    if result.get("unfixable_gaps"):
        lines += ["", "## Unfixable gaps", ""]
        lines += [f"- {g}" for g in result["unfixable_gaps"]]
    if tailored:
        flags = result.get("provenance_flags", [])
        lines += ["", "## Provenance audit", ""]
        if flags:
            lines += [f"- UNSUPPORTED CLAIM: {f}" for f in flags]
        else:
            lines.append("- Clean: every claim traces to the profile.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jd", required=True)
    parser.add_argument("--resume", default=DEFAULT_RESUME)
    parser.add_argument("--profile", default=DEFAULT_PROFILE)
    parser.add_argument("--dir")
    parser.add_argument("--tailored", action="store_true")
    args = parser.parse_args()

    for label, path in (("job posting", args.jd), ("resume", args.resume),
                        ("profile", args.profile)):
        if not os.path.exists(path):
            print(f"score_ats: {label} not found at {path}", file=sys.stderr)
            return 1

    result = ask_opus(build_prompt(read(args.jd), read(args.resume),
                                   read(args.profile), args.tailored))
    verdict, band, composite, gate = decide(result)

    app_dir = args.dir or os.path.join(
        APPS_DIR, f"{slugify(result['company'])}-{slugify(result['role'])}")
    os.makedirs(app_dir, exist_ok=True)

    # File the JD alongside the report if it lives elsewhere.
    jd_dest = os.path.join(app_dir, "jd.md")
    if os.path.abspath(args.jd) != os.path.abspath(jd_dest):
        shutil.copyfile(args.jd, jd_dest)
        jd_html = os.path.join(os.path.dirname(args.jd), "jd.html")
        if os.path.exists(jd_html):
            shutil.copyfile(jd_html, os.path.join(app_dir, "jd.html"))

    suffix = "-tailored" if args.tailored else ""
    report_md = os.path.join(app_dir, f"ats-report{suffix}.md")
    report_json = os.path.join(app_dir, f"ats-report{suffix}.json")
    full = dict(result, verdict=verdict, band=band, composite=composite,
                gate=gate)
    with open(report_md, "w", encoding="utf-8") as f:
        f.write(render_report(result, verdict, band, composite, gate,
                              args.tailored))
    with open(report_json, "w", encoding="utf-8") as f:
        json.dump(full, f, ensure_ascii=False, indent=1)

    print(json.dumps({
        "verdict": verdict, "band": band, "composite": composite,
        "gate": gate, "keyword_score": result["keyword_score"],
        "recruiter_score": result["recruiter_score"],
        "dir": app_dir, "report": report_md, "report_json": report_json,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
