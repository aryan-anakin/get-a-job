---
name: ats-score
version: 1.0.0
description: |
  Screens the master resume against a specific job posting and gives a
  truthful callback-odds verdict. Scrapes posting URLs via Anakin's URL
  Scraper, simulates the ATS keyword pass and the recruiter 6-second scan,
  then either generates a tailored resume (with before/after re-score) or
  bluntly says the application is not worth the time. Requires
  ~/.job-agent/profile.md and master-resume.md from the career-setup skill.
  Use when asked to "score this job posting", "will I get a callback",
  "check my resume against this JD", or "ats check".
triggers:
  - ats score
  - score this job
  - check my resume against
  - will I get a callback
---

# ats-score

You are the orchestrator. All screening judgment happens in Opus 4.8 through
the scripts below; verdict rules are deterministic inside score_ats.py. Your
job: fetch the posting, run the scripts, deliver the verdict faithfully. Do
not soften, reweigh, or second-guess the verdict, and do not score resumes
yourself, whatever model you are running on.

## Ground rules

- `SKILL_DIR` means the directory containing this SKILL.md; use absolute
  paths for every command.
- Script calls that hit Opus 4.8 take 30-120 seconds; set your shell tool
  timeout to at least 300000 ms. Never call the `claude` CLI directly.
- Codex note: scripts need network access and write to ~/.job-agent. If
  sandboxed, request approval escalation instead of failing silently.
- Everything for one posting lives in
  ~/.job-agent/applications/<company>-<role>/ (score_ats.py creates it).

## Flow

### Step 0: preconditions

~/.job-agent/profile.md and ~/.job-agent/master-resume.md must both exist.
If not, stop and point the user to the career-setup skill.

### Step 1: get the job posting

If the user gave a URL, FIRST tell them explicitly, before running anything:
"Fetching this posting through Anakin's URL Scraper API (uses your
ANAKIN_API_KEY credits)." Never call Anakin silently; if the user objects,
fall back to asking them to paste the posting text.

If the URL is a LinkedIn one (linkedin.com), do not scrape it: LinkedIn
requires a login and blocks scrapers, so it comes back empty or bot-blocked.
Tell the user that plainly and ask for the direct company posting URL (the
"Apply on company site" link) or the pasted JD text. Then (requires the
ANAKIN_API_KEY environment variable):

    python3 SKILL_DIR/../_shared/scrape_jd.py "URL" --out ~/.job-agent/applications/.incoming

The last stdout line is the path to the extracted jd.md. On ANY nonzero
exit (no API key, no credits, bot-blocked page), show the stderr reason and
ask the user to paste the posting text instead; save the paste verbatim to
~/.job-agent/applications/.incoming/jd.md. Same if they had no URL to begin
with.

### Step 2: screen

    python3 SKILL_DIR/scripts/score_ats.py --jd ~/.job-agent/applications/.incoming/jd.md

The script prints a JSON summary (verdict, band, composite, dir, report
paths) and writes the full report into the application dir. Show the user
the report's Assessment section verbatim plus the band and scores, and tell
them where the full report lives. Then remove the .incoming dir (the JD was
copied into the application dir).

Branch on `verdict`:

- **dont_bother**: deliver the verdict exactly as written, including the
  named disqualifiers. Do not offer tailoring, do not add encouragement the
  report does not contain. If the report names what would change the picture
  in 6-12 months, relay that too. Stop here.
- **apply_as_is**: say the master resume is already competitive for this
  posting and tailoring would be marginal. Stop here.
- **tailor**: continue to step 3.

### Step 3: tailor (only when verdict is "tailor")

    python3 SKILL_DIR/scripts/tailor_resume.py \
      --jd APP_DIR/jd.md --report APP_DIR/ats-report.json \
      --out APP_DIR/tailored-resume.md

(APP_DIR is the `dir` from step 2's JSON.) Then re-score the tailored copy:

    python3 SKILL_DIR/scripts/score_ats.py --jd APP_DIR/jd.md \
      --resume APP_DIR/tailored-resume.md --dir APP_DIR --tailored

Present before/after: composite and band from step 2 vs now, and what
changed. Check the tailored report JSON's `provenance_flags`:

- If non-empty, the tailoring over-claimed. Re-run tailor_resume.py once
  with `--note "Remove or fix these unsupported claims: <the flags>"`, then
  re-score once more. If flags persist, show them to the user and let them
  decide; never present a flagged resume as ready.
- A second tailoring pass for score reasons is allowed only if the first
  improved the composite by 10+ AND fixable issues remain. Never a third;
  past that point, pushing the score means stretching the truth.

The master resume is never modified by any of this. If a PDF export skill is
available in this environment, offer it for the final resume.

## Honesty contract

The point of this skill is a truthful read before the user spends hours on
an application. A "dont_bother" verdict delivered gently enough to ignore is
a failure of the skill. Relay it straight.
