# Writing rules (hard requirements, not suggestions)

These rules apply to every piece of resume or profile prose this system generates.
A mechanical linter (`check_prose.py`) enforces the first two rule groups; a
document that violates them is rejected and rewritten.

## Punctuation

- NO em-dashes, ever. The characters — and – are banned outright.
- Use only the ASCII hyphen (-) for compounds and ranges: "2019-2022", "on-call".
- Prefer commas, colons, or separate sentences where an em-dash would have gone.

## Banned vocabulary

Never use any of these words or phrases, in any casing or inflection:

spearheaded, leveraged, passionate, delve, utilize, honed, robust, seamless,
cutting-edge, synergy, dynamic, results-driven, detail-oriented, self-starter,
fast-paced, "responsible for", "proven track record", "think outside the box",
"wore many hats"

## Sentence and bullet craft

- Start every bullet with a plain past-tense verb: built, shipped, cut, wrote,
  grew, fixed, moved, sped up, reduced, designed, ran.
- Put a concrete number in every bullet that has one available. Never let an
  adjective do a number's job ("significantly faster" -> "41% faster").
- No bullet longer than 2 lines. Vary bullet lengths; identical-length bullets
  in a row read as machine output.
- Name real technologies, products, and outcomes. Cut filler adjectives.
- Do not open consecutive bullets with the same verb.
- Write like the person talks. If voice notes exist in the profile, borrow
  their phrasing where it is accurate.
- Never invent or inflate a fact. Every claim must trace to the profile.
