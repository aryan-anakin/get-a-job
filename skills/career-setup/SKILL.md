---
name: career-setup
version: 1.0.0
description: |
  Adaptive career interview that builds a complete professional profile and a
  master resume. Questions are generated one at a time by Opus 4.8 running on
  this machine, each conditioned on every previous answer. Produces
  ~/.job-agent/profile.md (the memory file) and ~/.job-agent/master-resume.md.
  Use when asked to "set up my career profile", "build my master resume",
  "interview me about my career", or "career setup". Companion skill:
  ats-score (screens the resume against job postings).
triggers:
  - career setup
  - build my resume
  - interview me about my career
  - set up my job profile
---

# career-setup

You are the orchestrator, not the interviewer. All judgment (what to ask next,
when the interview is done, how to write the profile and resume) happens in
Opus 4.8 through the scripts below. Your job: run scripts, relay questions,
collect answers, report progress. Do not generate interview questions,
profile content, or resume prose yourself, whatever model you are running on.

## Ground rules

- `SKILL_DIR` below means the directory containing this SKILL.md. Run every
  command with an absolute path.
- Each script call makes one Opus 4.8 call and can take 30-120 seconds. Set
  your shell tool timeout to at least 300000 ms. Never call the `claude` CLI
  directly; the scripts handle model pinning, auth, and sandbox quirks.
- Relay questions as PLAIN conversational messages. Never use a
  multiple-choice or forms UI (it does not exist in every harness, and the
  interview needs open answers).
- Codex note: these scripts need network access and write to ~/.job-agent.
  If sandboxed, request approval escalation instead of failing silently.
- Data lives in ~/.job-agent/: interview/state.json (resumable transcript),
  profile.md, master-resume.md, inputs/ (seed documents).

## Flow

### Step 0: check existing state

- If ~/.job-agent/interview/state.json exists with status "in_progress", tell
  the user how many questions were answered and ask: resume or restart?
  Restart runs step 2's first call with `--restart`.
- If ~/.job-agent/profile.md already exists and the user wants a fresh start,
  confirm before anything gets overwritten.

### Step 1: seed documents (once, before the first question)

Ask the user: "Do you have an existing resume, LinkedIn profile text, or bio
you can paste? It shortens the interview a lot. Or say 'no' and we start from
scratch." If they paste something, save it verbatim to
~/.job-agent/inputs/seed.md.

### Step 2: interview loop

First call (include `--seed-file` only if step 1 produced one, `--restart`
only if chosen in step 0):

    python3 SKILL_DIR/scripts/interview_turn.py --seed-file ~/.job-agent/inputs/seed.md

Then loop:

1. The script prints JSON. If `action` is "ask": show `question` to the user
   as a plain message, verbatim. Nothing else in that message.
2. Wait for the user's reply. Write it EXACTLY as given (multi-line included)
   to ~/.job-agent/interview/answer.txt, then run:

       python3 SKILL_DIR/scripts/interview_turn.py --answer-file ~/.job-agent/interview/answer.txt

3. Repeat until `action` is "complete".

Rules during the loop:

- Never answer for the user, never embellish their answers, never skip a
  question because you think you know the answer.
- Every ~8 questions, prepend the script's `progress` line to your message so
  the user knows where they stand.
- If the user says anything like "wrap it up", "that's enough", "I'm tired":
  run the next call with `--finish-early` (plus their last answer if any).
- If the script exits nonzero, show the user its stderr and stop; do not
  improvise questions to keep the interview going.

### Step 3: synthesize the profile

    python3 SKILL_DIR/scripts/synthesize.py --mode profile

Show the user a short summary of what was captured (roles, project count,
how many metrics) and ask them to skim ~/.job-agent/profile.md for factual
errors. Apply any corrections they give by editing the file directly. This
file is their career memory; everything downstream traces back to it.

### Step 4: ask what they want to do next

The interview is done. Do NOT silently generate the resume. Ask the user, as
a plain message, exactly what they want (open answer, no forms UI):

    Your profile is ready. What would you like to do with your resume?
    1. Build a new master resume from your profile
    2. Improve a resume you already have (paste it or give me the file path)
    3. Nothing right now

Wait for their reply, then branch:

- Answer 1 (or "build" / "create" / "update"): go to Step 5, build mode.
- Answer 2 (or "improve"): ask for their existing resume. If they give a
  path, use it; if they paste text, save it to
  ~/.job-agent/inputs/existing-resume.md first. Then go to Step 5, improve
  mode (pass `--seed-resume` that path).
- Answer 3 (or "nothing" / "later"): stop. Remind them profile.md is saved
  and they can run this skill again anytime to build the resume.

### Step 5: generate the resume (markdown, then LaTeX)

Build mode:

    python3 SKILL_DIR/scripts/synthesize.py --mode resume

Improve mode (their existing resume becomes the new master):

    python3 SKILL_DIR/scripts/synthesize.py --mode resume --seed-resume PATH

Either way the script lints against the writing rules (no em-dashes, no
AI-slop vocabulary) and self-corrects up to 3 passes. Exit 9 means it is
still failing lint; show the violations and ask the user how to proceed. The
markdown master (~/.job-agent/master-resume.md) is canonical and is what
ats-score reads; keep it.

Then render the LaTeX deliverable:

    python3 SKILL_DIR/scripts/synthesize.py --mode resume-latex

Always produce the resume as LaTeX. Never build a resume PDF with a generic
PDF export skill (for example /make-pdf); this skill's LaTeX path is the only
approved way, because it re-lays the already linted prose without inventing
anything and re-lints for TeX en/em dashes.

Both synthesize commands write into ~/.job-agent AND mirror the finished file
into this skill's install folder (the repo root, printed as the second output
line), so master-resume.md and master-resume.tex sit right next to the skill.
Tell the user both locations.

Compile the LaTeX to PDF if an engine is available (run it in the repo folder
so the PDF lands next to the .tex):

    (cd "$(dirname REPO_TEX)" && (pdflatex -interaction=nonstopmode master-resume.tex \
      || xelatex -interaction=nonstopmode master-resume.tex \
      || tectonic master-resume.tex))

If no engine is installed, tell the user the .tex is ready and can be compiled
with a local TeX install (MacTeX / TeX Live) or by pasting it into Overleaf.
Do not fall back to a PDF-generation skill.

On success, show the resume, tell the user where profile.md, master-resume.md,
and master-resume.tex live (both ~/.job-agent and the repo folder), and
mention the ats-score skill for screening it against real job postings.

## Cost note

A full interview is roughly 15-35 Opus 4.8 calls (one per question) plus 2-4
synthesis calls, billed to the local Claude subscription. The seed document
in step 1 is the cheapest way to cut that down.
