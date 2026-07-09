---
description: Scrape a job posting and score how well your resume matches it (0-10).
argument-hint: <job-posting-url>
---

Use the **check-fit** skill to score how well my master resume matches this job
posting: $ARGUMENTS

Follow the skill exactly. Key points to hold to:

- Before scraping, tell me explicitly that you are fetching the posting through
  Anakin's URL Scraper API (it uses my ANAKIN_API_KEY credits). Never call
  Anakin silently.
- We cannot scrape LinkedIn. If the URL is a linkedin.com link, say so and ask
  me for the direct company posting URL ("Apply on company site") or the pasted
  JD text instead.
- If no URL was given above, or scraping fails, ask me to paste the posting
  text.
- Deliver the fit score straight, on the skill's bands: above 7 means strong
  match or overqualified (worth applying), 5 to 7 means partial (real gaps,
  judgment call), below 5 means poor (only a couple of requirements match, do
  not waste my time). Show how many requirements matched vs missed and name the
  decisive gaps. Do not soften a poor verdict.

After a strong or partial result, offer to run /ats-score for the deeper ATS
and callback-odds screen.
