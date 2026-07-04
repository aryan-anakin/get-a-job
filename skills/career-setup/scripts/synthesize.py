#!/usr/bin/env python3
"""Synthesize the profile (memory file) or the master resume via Opus 4.8.

usage: synthesize.py --mode profile      [--state PATH] [--out PATH]
       synthesize.py --mode resume       [--profile PATH] [--out PATH]
       synthesize.py --mode resume-latex  [--resume PATH] [--out PATH]

resume mode runs the check_prose.py linter on the draft and re-prompts with
the violation list until clean, max 3 passes. resume-latex re-lays the already
linted markdown master resume into LaTeX (never regenerating the prose) and
lints it with the same linter in --latex mode. This is the canonical way to
produce a PDF resume; do not route resumes through any generic PDF skill.

exit: 0 ok | 1 usage/input error | 9 resume still failing lint after 3 passes
      | otherwise ask_opus's exit code
"""
import argparse
import datetime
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
REFERENCES = os.path.join(SKILL_DIR, "references")

DATA_DIR = os.path.expanduser("~/.job-agent")
DEFAULT_STATE = os.path.join(DATA_DIR, "interview", "state.json")
DEFAULT_PROFILE = os.path.join(DATA_DIR, "profile.md")
DEFAULT_RESUME = os.path.join(DATA_DIR, "master-resume.md")
DEFAULT_RESUME_TEX = os.path.join(DATA_DIR, "master-resume.tex")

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
    return strip_fence(proc.stdout.strip())


def strip_fence(text):
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[-1].strip() == "```":
            return "\n".join(lines[1:-1]).strip()
    return text


def lint(path, latex=False):
    cmd = [sys.executable, CHECK_PROSE]
    if latex:
        cmd.append("--latex")
    cmd.append(path)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip()


def write_out(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.rstrip() + "\n")


def transcript_block(state):
    lines = []
    for i, turn in enumerate(state["transcript"], 1):
        lines.append(f"Q{i} ({turn.get('topic', '?')}): {turn['q']}")
        lines.append(f"A{i}: {turn.get('a', '(unanswered)')}")
    return "\n".join(lines)


def synthesize_profile(args):
    state = json.loads(read(args.state))
    if not state["transcript"]:
        print("synthesize: interview transcript is empty", file=sys.stderr)
        return 1
    if state["status"] != "complete":
        print("synthesize: note: interview is not marked complete; "
              "synthesizing from a partial transcript", file=sys.stderr)
    schema = read(os.path.join(REFERENCES, "profile-schema.md"))
    prompt = "\n".join([
        "You are synthesizing a complete career profile from an interview",
        "transcript. The schema below defines the exact document to produce.",
        "Capture every fact and every number from the transcript and seed",
        "documents. Invent nothing. Where the person's own phrasing is vivid,",
        "keep it (especially for Voice notes).",
        "",
        "<profile_schema>", schema, "</profile_schema>",
        "",
        "<seed_documents>", state.get("seed") or "(none)", "</seed_documents>",
        "",
        "<transcript>", transcript_block(state), "</transcript>",
        "",
        "Output only the markdown document, starting with '# Profile'.",
    ])
    body = ask_opus(prompt)
    today = datetime.date.today().isoformat()
    frontmatter = "\n".join([
        "---",
        "version: 1",
        f"generated_at: {today}",
        f"question_count: {state['question_count']}",
        "---",
        "",
    ])
    write_out(args.out or DEFAULT_PROFILE, frontmatter + body)
    print(args.out or DEFAULT_PROFILE)
    return 0


def synthesize_resume(args):
    profile_path = args.profile or DEFAULT_PROFILE
    if not os.path.exists(profile_path):
        print(f"synthesize: profile not found at {profile_path}; "
              "run --mode profile first", file=sys.stderr)
        return 1
    template = read(os.path.join(REFERENCES, "resume-template.md"))
    rules = read(WRITING_RULES)
    profile = read(profile_path)
    out_path = args.out or DEFAULT_RESUME

    prompt = "\n".join([
        "Write this person's master resume from their profile. Follow the",
        "template for structure and the writing rules without exception; a",
        "mechanical linter rejects any violation. The resume must read like",
        "the person wrote it themselves. Use the Voice notes section of the",
        "profile to calibrate tone.",
        "",
        "<resume_template>", template, "</resume_template>",
        "",
        "<writing_rules>", rules, "</writing_rules>",
        "",
        "<profile>", profile, "</profile>",
        "",
        "Output only the resume markdown, nothing else.",
    ])

    draft = ask_opus(prompt)
    for attempt in range(1, MAX_LINT_PASSES + 1):
        write_out(out_path, draft)
        code, violations = lint(out_path)
        if code == 0:
            print(out_path)
            return 0
        print(f"synthesize: lint pass {attempt} found violations:\n{violations}",
              file=sys.stderr)
        if attempt == MAX_LINT_PASSES:
            break
        draft = ask_opus("\n".join([
            "A linter found violations of the writing rules in this resume",
            "draft. Rewrite it fixing every violation. Change nothing else.",
            "",
            "<writing_rules>", rules, "</writing_rules>",
            "",
            "<violations>", violations, "</violations>",
            "",
            "<draft>", draft, "</draft>",
            "",
            "Output only the corrected resume markdown, nothing else.",
        ]))

    print(f"synthesize: resume still failing lint after {MAX_LINT_PASSES} "
          f"passes; draft left at {out_path}", file=sys.stderr)
    return 9


def synthesize_resume_latex(args):
    resume_path = args.resume or DEFAULT_RESUME
    if not os.path.exists(resume_path):
        print(f"synthesize: markdown master resume not found at {resume_path}; "
              "run --mode resume first", file=sys.stderr)
        return 1
    template = read(os.path.join(REFERENCES, "resume-latex-template.tex"))
    rules = read(WRITING_RULES)
    resume_md = read(resume_path)
    out_path = args.out or DEFAULT_RESUME_TEX

    prompt = "\n".join([
        "Re-lay this already-approved markdown resume into LaTeX using the",
        "template below. This is a formatting job, not a writing job: keep",
        "every fact, number, and phrase from the markdown verbatim. Do not",
        "add, drop, reword, or 'improve' any prose. Fill the template's",
        "sections with the resume's real content and delete the placeholder",
        "examples.",
        "",
        "The output must compile under a stock pdflatex with only the",
        "template's packages. Obey these transliteration rules; a linter",
        "rejects violations:",
        "- Never emit '--' or '---' (they render as en/em dashes). Use a",
        "  single ASCII hyphen everywhere, including date ranges.",
        "- Write 'approximately' as the word 'about'. Never a bare '~' before",
        "  a number: in LaTeX '~' is a non-breaking space, so '~40' loses the",
        "  approx marker entirely.",
        "- Write currency as ASCII names, not glyphs or special macros:",
        "  the rupee becomes 'INR' (e.g. 'INR 2.8 crore'), never the glyph or",
        "  \\textrupee. Same for other currencies (EUR, GBP, JPY).",
        "- Escape LaTeX special characters in visible text: &, %, #, _, and",
        "  a literal $ become \\&, \\%, \\#, \\_, \\$.",
        "",
        "<latex_template>", template, "</latex_template>",
        "",
        "<writing_rules>", rules, "</writing_rules>",
        "",
        "<markdown_resume>", resume_md, "</markdown_resume>",
        "",
        "Output only the complete LaTeX document, starting with",
        "\\documentclass and ending with \\end{document}. Nothing else.",
    ])

    draft = ask_opus(prompt)
    for attempt in range(1, MAX_LINT_PASSES + 1):
        write_out(out_path, draft)
        code, violations = lint(out_path, latex=True)
        if code == 0:
            print(out_path)
            return 0
        print(f"synthesize: latex lint pass {attempt} found violations:\n"
              f"{violations}", file=sys.stderr)
        if attempt == MAX_LINT_PASSES:
            break
        draft = ask_opus("\n".join([
            "A linter found violations of the writing rules in this LaTeX",
            "resume. Rewrite it fixing every violation, especially any '--' or",
            "'---' which must become a single ASCII hyphen. Change nothing",
            "else.",
            "",
            "<writing_rules>", rules, "</writing_rules>",
            "",
            "<violations>", violations, "</violations>",
            "",
            "<draft>", draft, "</draft>",
            "",
            "Output only the corrected LaTeX document, nothing else.",
        ]))

    print(f"synthesize: latex resume still failing lint after "
          f"{MAX_LINT_PASSES} passes; draft left at {out_path}", file=sys.stderr)
    return 9


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True,
                        choices=["profile", "resume", "resume-latex"])
    parser.add_argument("--state", default=DEFAULT_STATE)
    parser.add_argument("--profile")
    parser.add_argument("--resume")
    parser.add_argument("--out")
    args = parser.parse_args()
    if args.mode == "profile":
        return synthesize_profile(args)
    if args.mode == "resume-latex":
        return synthesize_resume_latex(args)
    return synthesize_resume(args)


if __name__ == "__main__":
    sys.exit(main())
