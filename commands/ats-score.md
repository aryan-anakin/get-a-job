---
description: Screen your resume against a job posting for ATS pass and callback odds.
argument-hint: [job-posting-url]
---

Use the **ats-score** skill to screen my master resume against this job
posting: $ARGUMENTS

Follow the skill exactly. Key points to hold to:

- Preconditions: ~/.job-agent/master-resume.md and profile.md must exist. If
  not, point me to /update-resume first.
- Before scraping a URL, tell me explicitly that you are fetching the posting
  through Anakin's URL Scraper API (it uses my ANAKIN_API_KEY credits). Never
  call Anakin silently. We cannot scrape LinkedIn: if the URL is a linkedin.com
  link, ask me for the direct company posting URL or the pasted JD text.
- If no URL was given above, or scraping fails, ask me to paste the posting
  text.
- Deliver the verdict straight, per the skill's honesty contract. On
  "dont_bother", relay it bluntly with the named disqualifiers and stop. On
  "tailor", generate the tailored resume and show me the before/after scores.
  On "apply_as_is", say the master resume is already competitive.

This is the deep screen. For a quick "is this even in range" read before
committing, /check-fit is the faster call.
