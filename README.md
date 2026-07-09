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
Codex `~/.codex/prompts`), all backed by the skills above.

### /update-resume

Runs the career-setup skill end to end. No arguments.

1. Checks existing state first. An in-progress interview offers resume or
   restart; a completed profile.md asks whether to re-interview or just
   rebuild the resume. Nothing is silently overwritten.
2. Runs the interview loop: Opus-generated questions one at a time, as plain
   messages. Pasting an existing resume at the start shortens the interview
   a lot. You can quit anytime; state survives across harnesses.
3. Synthesizes `~/.job-agent/profile.md` and lets you correct factual errors.
4. Builds the master resume: markdown first (linted against the writing
   rules, up to 3 self-correction passes), then the LaTeX render, then a PDF
   if a TeX engine (pdflatex / xelatex / tectonic) is installed.

### /check-fit \<url\>

The fast 0-10 requirement-match read, backed by the check-fit skill.
Requires `~/.job-agent/master-resume.md` (profile.md is optional extra
evidence). Scrapes the posting through Anakin (announced first, see below),
extracts what the role actually requires, and scores the match:

| Band | Score | Meaning |
| --- | --- | --- |
| strong | above 7 | matches the role or overshoots it; worth applying |
| partial | 5 to 7 | real gaps but in range; judgment call |
| poor | below 5 | only a couple of requirements match; skip it |

The verdict comes back straight: score, band, matched vs missed requirement
counts, and the decisive gaps by name. The band is computed deterministically
inside the script; the orchestrating agent is not allowed to soften or
inflate it. After a strong or partial result it offers /ats-score for the
deeper screen.

### /ats-score [url]

The deep screen, backed by the ats-score skill. Requires both
`~/.job-agent/profile.md` and `master-resume.md`. Simulates the ATS keyword
pass and the recruiter 6-second scan, then branches on a deterministic
verdict:

- **dont_bother**: delivered bluntly with the named disqualifiers, plus what
  would change the picture in 6-12 months if the report says so. No
  tailoring offered.
- **apply_as_is**: the master resume is already competitive; tailoring would
  be marginal.
- **tailor**: generates a tailored resume copy, re-scores it, and shows
  before/after composite and band. Provenance flags guard against
  over-claiming: a flagged resume is never presented as ready, and at most
  two tailoring passes run (past that, pushing the score means stretching
  the truth). The master resume itself is never modified.

Everything for one posting lands in
`~/.job-agent/applications/<company>-<role>/` (jd.md, reports, tailored
copy), shared between check-fit and ats-score.

### Fallbacks shared by both scraping commands

- No URL given, no API key, no credits, or a bot-blocked page: the command
  asks you to paste the posting text and proceeds from the paste.
- LinkedIn URLs are refused up front. LinkedIn requires a login and blocks
  scrapers, so the result comes back empty. Use the "Apply on company site"
  URL or paste the JD text.

## How the Anakin API is used

All job-posting scraping goes through one script:
`skills/_shared/scrape_jd.py`. Python stdlib only; no curl, no pip installs.
One scrape runs like this:

1. **Submit**: `POST https://api.anakin.io/v1/url-scraper/batch` with
   `{"urls": [<url>], "country": "us", "useBrowser": false,
   "generateJson": false}`.
2. **Auth**: `X-API-Key` header, read from the `ANAKIN_API_KEY` environment
   variable.
3. **Poll**: `GET https://api.anakin.io/v1/url-scraper/{jobId}` every 2
   seconds until the job completes (240s timeout by default,
   `--timeout` to change).
4. **Extract**: the returned HTML is converted to markdown deterministically
   (stdlib HTMLParser; script/style/nav/header/footer/form stripped) and
   written as `jd.md` next to the raw `jd.html`.

Reliability behavior baked into the script:

- **429 rate limits**: exponential backoff with jitter, up to 5 retries.
- **402 insufficient credits**: clean exit with a clear message instead of a
  stack trace.
- **Thin results** (under 500 chars): one automatic re-scrape with
  `useBrowser: true`, because JS-rendered boards (Greenhouse, Lever,
  Workday) return shell pages without a browser render. `--use-browser`
  forces this from the start.
- **Near-empty results** (under 200 chars) after that: the page is likely
  bot-blocked; the script exits and the skill asks for pasted text instead.

Exit codes, for scripting against it:

| Exit | Meaning |
| --- | --- |
| 0 | ok; last stdout line is the absolute path of jd.md |
| 2 | ANAKIN_API_KEY not set |
| 3 | insufficient Anakin credits (402) |
| 4 | scrape job failed or poll timed out |
| 5 | extracted text near-empty (likely bot-blocked) |
| 6 | rate-limited past retries |
| 7 | network/HTTP error |

Credit usage: one scrape job per posting, two if the browser-render
escalation kicks in.

Consent rule: both skills are required to announce, before running anything,
that they are fetching the posting through Anakin's URL Scraper API and that
it uses your ANAKIN_API_KEY credits. Anakin is never called silently, and if
you object, the skill falls back to pasted text.

### Providing the API key

Get a key at anakin.io. Two ways to supply it:

- Export it in your shell profile: `export ANAKIN_API_KEY=...`
- Or put it in a `.env` file at this repo's root (`ANAKIN_API_KEY=...`).
  `.env` is gitignored so the key never gets committed. Note that
  scrape_jd.py reads the process environment, not .env files, so load it
  before invoking the script: `set -a; source .env; set +a`.

Without a key, the scraping commands still work; they just ask you to paste
the posting text.

## Install

```
./install.sh
```

Symlinks all three skills into `~/.claude/skills/` and `~/.codex/skills/`,
and installs the three slash commands into `~/.claude/commands/` and
`~/.codex/prompts/`. Keep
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
- `ANAKIN_API_KEY` for scraping job posting URLs (see "Providing the API
  key" above). Without it, check-fit and ats-score ask you to paste the
  posting text.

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
call; each ATS screen is 1 call, plus 2-3 more if tailoring runs. Anakin
credits are spent only on URL scrapes (1-2 jobs per posting).

## Testing

```
JOB_AGENT_MODEL=claude-sonnet-5 python3 tests/auto_interview.py
```

Runs a full interview against a fictional persona with zero human input
(persona answers run on Haiku). `--stop-after N` exercises resumability.
JD fixtures in `tests/fixtures/` exercise both ATS verdict branches.
