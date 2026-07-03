# Master resume template (SWE format)

The master resume is the complete, general-purpose resume. Tailored resumes
are derived from it per job; the master itself is never tailored to any one
posting. It must survive both a 6-second recruiter scan and an ATS keyword
parse, and it must read like the person wrote it themselves.

The layout follows the standard single-column SWE resume (the Jake's-resume
style): no summary or objective section, tight sections, every line earning
its space. Produce it as markdown mirroring that structure exactly.

## Structure (markdown, sections in this exact order)

1. **Header**: name as the top-level heading, then ONE line:
   phone | email | linkedin | github (and portfolio if one exists), separated
   by " | ". No location in the header, no titles, no photo references.

2. **Education** (`## Education`): per entry:
   `**Institution** | City, Country | Year(s)` on one line, degree and GPA/CGPA
   on the next. One optional "Relevant Coursework:" bullet, ONLY if the person
   is early-career (under ~3 years experience). Certifications go here as
   single lines with year.

3. **Experience** (`## Experience`): reverse chronological. Per role:
   `**Company** | City, Country | Mon YYYY - Mon YYYY` on one line, the title
   in italics on the next, then 3-6 bullets. Bullet shape: what they did,
   with what technology, and the measured result ("Rewrote the disbursement
   flow as event-driven Kafka consumers, cutting p95 batch time from 40
   minutes to 90 seconds"). Most relevant roles get the most bullets; old or
   irrelevant roles compress to 1-2 bullets.

4. **Projects** (`## Projects`): per project:
   `**Project Name** | *Tech, Stack, Used*` on one line, then 1-3 bullets
   with what it does and any traction (stars, users, downloads). Only
   projects that strengthen the story.

5. **Technical Skills** (`## Technical Skills`): exactly these grouped lines,
   comma-separated, no tables, no ratings:
   - `Languages:` programming and query languages
   - `Technologies:` frameworks, databases, infrastructure, tools
   - `Concepts:` domains and methods actually practiced (event-driven
     systems, on-call operations, distributed systems)
   Only include skills with depth >= 2 in the profile.

Date ranges use an ASCII hyphen ("Mar 2022 - present"), never en- or
em-dashes.

## Length

One page equivalent for under 10 years of experience, two pages maximum
otherwise. When cutting, cut oldest and least relevant first, never metrics.

## Sourcing rules

- Every bullet traces to the profile. No invention, no inflation.
- Prefer the strongest metric available for each role from the metrics bank.
- Follow every rule in writing-rules.md. They are enforced by a linter.
