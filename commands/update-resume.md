---
description: Run the career interview, then build your master resume (markdown + LaTeX).
argument-hint: (no arguments)
---

Use the **career-setup** skill to build my resume, running it end to end:

1. Check existing state first (Step 0 of the skill). If an interview is already
   in progress, ask me to resume or restart. If a completed profile.md already
   exists, ask whether to re-run the interview or just rebuild the resume from
   the existing profile. Do not silently overwrite my data.
2. Run the interview loop (Steps 1-2): ask me the Opus-generated questions one
   at a time, as plain messages, and collect my answers. Offer to let me paste
   an existing resume first to shorten it.
3. Synthesize the profile (Step 3) and let me correct any factual errors.
4. Then go straight to building the resume. Skip the Step 4 "what do you want
   to do" question: producing the master resume is the whole point of this
   command. Run Step 5 in build mode (markdown, then LaTeX), lint it, and
   compile the PDF if a TeX engine is available.

Tell me where profile.md, master-resume.md, and master-resume.tex live (both
~/.job-agent and the repo folder) when done, and mention that /check-fit and
/ats-score can screen the resume against real postings.
