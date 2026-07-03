# Profile schema

The profile is the single source of truth about this person's career. Every
later artifact (master resume, tailored resumes, ATS answers) must trace back
to a line in this file. Capture everything true; omit nothing said in the
interview; invent nothing.

Produce a markdown document with exactly these sections, in this order.

## 1. Identity

Name, location, email, phone, links (LinkedIn, GitHub, portfolio), work
authorization. One line each.

## 2. Positioning summary

2-3 sentences: who they are professionally, what they want next, what makes
them worth a call. Written plainly, no slop vocabulary.

## 3. Work history

Most recent first. Per role:

- **Company, title, dates** (heading)
- Context: what the company/team/product does, team size, their scope
- Stack: technologies actually used in this role
- Outcomes: quantified bullets, each traceable to the transcript
- Context notes: true facts that do not belong on the master resume but are
  gold for tailoring later (side responsibilities, tools touched briefly,
  domain exposure, reasons for leaving, internal-only wins)

## 4. Projects

Per project: name, one-line description, stack, status (shipped/ongoing/
abandoned), link if any, quantified outcome if any.

## 5. Skills matrix

A markdown table: skill | depth (1-5) | years | evidence. Depth is honest:
5 = ran it in production for years and could teach it, 1 = tutorial-level.
Evidence points to a role or project above.

## 6. Education and certifications

Degrees, institutions, years, certifications with dates. Coursework only if
early-career.

## 7. Metrics bank

Every number from the interview with enough context to reuse it accurately:
"p99 900ms -> 300ms (payments API rewrite, Acme 2024)". Mark approximations
with "~". This section is the ammunition store for tailored resumes.

## 8. Constraints and preferences

Location/relocation, remote preference, visa/work-auth needs, notice period,
salary expectations, industries or work they refuse.

## 9. Voice notes

Verbatim or near-verbatim phrases the person used to describe their own work.
These calibrate resume prose so it sounds like them, not like a model.
