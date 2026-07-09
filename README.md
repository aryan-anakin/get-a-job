# job-agent skills

Three agent skills that work in both Claude Code and OpenAI Codex:

- **career-setup**: an adaptive career interview. Every question is generated
  by Opus 4.8 running on your machine (via the local `claude` CLI), each one
  conditioned on all your previous answers. When coverage is sufficient it
  writes a rich profile file (your career memory) and a master resume that
  does not sound AI-written: no em-dashes, no slop vocabulary, enforced by a
  mechanical linter, not just a prompt.
- **check-fit**: a fast "should I even bother" read on a posting. Scrapes the
  URL through Anakin's URL Scraper, extracts what the role actually requires,
  and scores your resume against it 0-10 (above 7 = strong or overqualified,
  5-7 = partial, below 5 = poor). Answers the range question before you sink
  an afternoon into an application.
- **ats-score**: the deeper screen against a real job posting. Scrapes posting
  URLs through Anakin's URL Scraper, simulates the ATS keyword pass and the
  recruiter 6-second scan, and gives a truthful callback-odds band. If
  targeted tweaks help, it generates a tailored resume copy and re-scores it
  (before/after). If the gaps are fundamental, it says plainly: do not waste
  your time on this one, and why.

## Commands

The installer wires up three slash commands (Claude Code `~/.claude/commands`,
Codex `~/.codex/prompts`), all backed by the skills above:

- `/update-resume` — run the interview, then build your master resume.
- `/check-fit <url>` — scrape a posting and score the 0-10 fit.
- `/ats-score <url>` — full ATS + callback-odds screen, with tailoring.

We cannot scrape LinkedIn (it requires a login and blocks scrapers); for a
LinkedIn listing, use the "Apply on company site" URL or paste the JD text.

## Install

```
./install.sh
```

Symlinks both skills into `~/.claude/skills/` and `~/.codex/skills/`. Keep
this repo where it is; the symlinks point into it (scripts resolve shared
code through the repo, so copying instead of linking breaks them).

When run in a terminal, the installer then hands the tab over to Claude Code
and starts the interview for you. Pass `--no-auto-launch` to skip that and
just print the command. `./install.sh --uninstall` removes the symlinks and
nothing else.

## Requirements

- Claude Code CLI (`claude`) installed and logged in. All judgment calls run
  on Opus 4.8 through it, whichever harness you drive the skill from.
- python3 (stdlib only, no pip installs).
- `ANAKIN_API_KEY` env var for scraping job posting URLs (get one at
  anakin.io). Without it, ats-score asks you to paste the posting text.

## Usage

In Claude Code or Codex:

- "career setup" or "interview me about my career" starts the interview.
  Pasting an old resume when asked shortens it a lot. You can quit anytime
  and resume later; state survives across harnesses. When the interview
  finishes it asks what you want to do next: build a fresh master resume from
  your profile, improve a resume you already have, or stop for now.
- "check fit <url>" runs the fast 0-10 requirement-match read.
- "score this job posting <url>" runs the deep ATS screen. Both require setup
  first.

The generated resume (`master-resume.md` and the LaTeX `master-resume.tex`)
is written both under `~/.job-agent/` and mirrored into this repo folder, so
it sits right next to the skill. Those mirrored copies are gitignored.

## Data

Everything personal lives in `~/.job-agent/`, never in this repo:

```
~/.job-agent/
├── interview/state.json     resumable interview transcript
├── profile.md               your career memory file
├── master-resume.md         the master resume (never modified by tailoring)
└── applications/<company>-<role>/
    jd.md, ats-report.md, tailored-resume.md, ats-report-tailored.md
```

## Cost note

A full interview is roughly 15-35 Opus 4.8 calls (one per question) plus a
few synthesis calls, billed to your Claude subscription. Each fit check is 1
call; each ATS screen is 1 call, plus 2-3 more if tailoring runs.

## Testing

```
JOB_AGENT_MODEL=claude-sonnet-5 python3 tests/auto_interview.py
```

Runs a full interview against a fictional persona with zero human input
(persona answers run on Haiku). `--stop-after N` exercises resumability.
JD fixtures in `tests/fixtures/` exercise both ATS verdict branches.
