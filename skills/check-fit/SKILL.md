---
name: check-fit
version: 1.0.0
description: |
  Fast requirement-match read on a job posting: scrapes the posting via
  Anakin's URL Scraper, extracts what the role actually requires, and scores
  how well the master resume matches on a 0-10 scale (more than 7 = strong or
  overqualified, 5-7 = partial, below 5 = poor). Answers "should I even bother
  applying to this one" before the deeper ats-score screen. Requires
  ~/.job-agent/master-resume.md from the career-setup skill.
  Use when asked to "check fit", "do I match this job", "is this job worth
  applying to", or "check-fit <url>".
triggers:
  - check fit
  - do I match this job
  - is this worth applying to
  - check-fit
---

# check-fit

You are the orchestrator. The requirement extraction and the fit scoring both
happen in Opus 4.8 through fit_check.py; the band (strong / partial / poor) is
deterministic inside the script. Your job: scrape the posting, run the script,
deliver the verdict straight. Do not score fit yourself, and do not soften or
inflate the band, whatever model you are running on.

This is the quick "is this even in range" read. If the user wants the full ATS
keyword pass, recruiter-scan callback odds, and a tailored resume, that is the
ats-score skill; point them there after.

## Ground rules

- `SKILL_DIR` means the directory containing this SKILL.md; use absolute paths
  for every command.
- The fit_check.py call hits Opus 4.8 and takes 30-120 seconds; set your shell
  tool timeout to at least 300000 ms. Never call the `claude` CLI directly.
- Codex note: scripts need network access and write to ~/.job-agent. If
  sandboxed, request approval escalation instead of failing silently.
- Everything for one posting lives in
  ~/.job-agent/applications/<company>-<role>/ (fit_check.py creates it, and it
  is shared with ats-score for the same posting).

## Flow

### Step 0: preconditions

~/.job-agent/master-resume.md must exist. If not, stop and point the user to
the career-setup skill (or the /update-resume command) to build it first.
~/.job-agent/profile.md is used as extra evidence if present but is optional.

### Step 1: get the job posting

If the user gave a URL, FIRST tell them explicitly, before running anything:
"Fetching this posting through Anakin's URL Scraper API (uses your
ANAKIN_API_KEY credits)." Never call Anakin silently; if the user objects, ask
them to paste the posting text instead.

If the URL is a LinkedIn one (linkedin.com), do NOT scrape it. LinkedIn
requires a login and blocks scrapers, so it comes back empty or bot-blocked.
Say that plainly and ask for the direct company posting URL (the "Apply on
company site" link) or the pasted JD text. Then (requires the ANAKIN_API_KEY
environment variable):

    python3 SKILL_DIR/../_shared/scrape_jd.py "URL" --out ~/.job-agent/applications/.incoming

The last stdout line is the path to the extracted jd.md. On ANY nonzero exit
(no API key, no credits, bot-blocked page), show the stderr reason and ask the
user to paste the posting text instead; save the paste verbatim to
~/.job-agent/applications/.incoming/jd.md. Same if they had no URL to begin
with.

### Step 2: score the fit

    python3 SKILL_DIR/scripts/fit_check.py --jd ~/.job-agent/applications/.incoming/jd.md

The script prints a JSON summary (company, role, fit_score, band, verdict,
matched/partial/missed counts, dir, report paths) and writes the full report
into the application dir. Then remove the .incoming dir (the JD was copied into
the application dir).

Deliver, straight:

- The fit score out of 10 and its band (strong / partial / poor).
- How many requirements matched vs missed (e.g. "6 of 10, 4 missed").
- The verdict_summary from the report, verbatim, plus the named gaps.

Branch on `band`:

- **poor** (below 5): deliver it bluntly. Only 2-3 requirements match; the
  honest call is not to spend time on this one. Name the decisive gaps. Do not
  add encouragement the report does not contain. Stop here.
- **partial** (5 to 7): real gaps but in range. Show what matches and what is
  missing, and say it is a judgment call whether the effort is worth it. Offer
  to run the ats-score skill for the deeper screen and a tailored resume.
- **strong** (above 7): the resume matches the role or overshoots it. Say it is
  worth applying, and offer the ats-score skill to squeeze the callback odds.

## Honesty contract

The point of this skill is a fast, truthful range-check so the user does not
sink an afternoon into a job that was never a match. A "poor" band delivered
softly enough to ignore defeats the purpose. Relay it straight.
