# Improvement log

One entry per cycle of [the loop](../.claude/loop.md): what was seen, what changed, how it was
proved, and what was not. Newest first. The backlog at the end is ranked; take the top one.

## Cycles

### 1. A promotion keeps each role's own work (2026-12-23)

- **Seen:** someone with two titles at one company could not save their resume in the app
  ("Two employers share the same company name. Add a distinguishing detail"), so they had to
  alter an employer's name. On the command line the run went ahead and printed the same
  bullets under both titles.
- **Changed:** every role has its own label (`roles.py`). Claude is told which role each fact
  belongs to, and a bullet that cites or repeats the other role's work is dropped. The app
  accepts promotions. Version compare shows each role separately.
- **Also:** the first real run failed where the tests passed, because the second Claude call
  that retyped the draft as JSON mangled the role names. The draft is now read directly
  (`draft_reader.py`), so a normal run makes one fewer Claude call, and a redraft two fewer.
  Two sample facts that YAML cut short at a comma are whole again.
- **Proof:** real generations for a promoted applicant, with and without a fact bank: before,
  no tailored bullets for either role; after, both roles tailored with their own work and no
  drops. New tests in `test_roles.py` and `test_draft_reader.py`.

## Backlog

Score = (impact x reach x confidence) / effort, each 1 to 5.

| Score | What | Seen |
|---|---|---|
| 41 | Resume import misreads 6 of 8 common layouts (titles saved as companies, the next employer glued to a bullet) | Tried 8 typical layouts |
| 20 | New Project: paste a link in the main box and have it imported; fewer choices up front | Walked the page |
| 20 | Workspace header truncates the job title behind four equal buttons; no obvious next step after generating | Seen at 1280px |
| 16 | Setup has five steps and asks about a "fact bank"; draft it automatically | Walked setup |
| 15 | Preferences page scrolls sideways at laptop width; "Cancel sign-in" shows when idle | Seen at 1280px |
| 12 | Job Search says "Searching job boards" while it is only reading the resume | Seen |
| 9 | Stale copy: "All three" templates (there are nine), "the Refresh button" | Seen |
| 6 | Project cards show "Applied" twice | Seen |
