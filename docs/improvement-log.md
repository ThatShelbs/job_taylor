# Improvement log

One entry per cycle of [the loop](../.claude/loop.md): what was seen, what changed, how it was
proved, and what was not. Newest first. The backlog at the end is ranked; take the top one.

## Cycles

### 8. The candidate decides the grey areas (2026-12-23)

- **Asked for:** resumes weren't getting calls; grey areas should be the person's call, not a rule's.
- **Seen:** a Director posting asked for 36 things and the resume visibly answered about 7. "Expert SQL"
  counted as no evidence of SQL, time series was off limits to someone who built demand
  forecasts, and nobody was ever asked about Excel.
- **Changed:** beside the drafting call, every open requirement is matched to the nearest real work
  (`posting-match` skill, `posting_match.py`). What the material proves is used. The rest is put
  to the candidate with a reason and editable wording: everyday skills start as yes, anything
  else takes a tap. A yes is saved for every later resume (`signoffs.py`). Degrees,
  certifications, licenses, years, employers and numbers are never offered.
- **Also:** a tool confirmed without a place is kept out of every job's bullets. An unreadable
  reply is asked for again. A few forgotten skills go into the list instead of costing a second draft.
- **Proof:** in the real app, the same posting went from 13 backed asks to 25 after signing off, one
  page, nothing flagged. A run takes about 25 seconds. `pipeline/test_signoffs.py`, `api/test_signoffs_api.py`.

### 9. A headline, real numbers, and no padding (2026-12-23)

- **Seen:** a blind recruiter comparison (a separate Claude call shown the old and new resume in both
  orders, without being told which was which) split on the first version of cycle 8. It named phrases
  lifted from the posting, skills no bullet shows, and results without scale.
- **Changed:** a line under the name with the role and the posting's top specialties, dropped if it
  claims a level never held. The sign-off list opens with 3 to 5 short questions about scale and
  results ("How many analysts have you hired?"). A tool can be tied to the job it was used in. A
  flagged skill can be confirmed with one tap. The skills list is shorter, with no filler.
- **Also:** a skill confirmed on its own is never written as something they "owned" or "led". The
  second draft for missing terms is gone: it never helped and cost over 30 seconds.
- **Proof:** in all four blind comparisons (two postings, both orders) the new resume won. The
  estimated chance of a call went from 35 to 45 up to 55 to 72. That is a model's opinion, not real
  callbacks. `test_headline.py`, `test_signoffs.py`.

### 10. It works for people who aren't analysts (2026-12-23)

- **Seen:** tried on a nurse moving into care coordination and an office administrator moving into
  customer success. The skill check threw out "Complaint Resolution" next to a bullet saying "resolve
  complaints", and asked a nurse whether BLS was theirs with BLS in their certifications. One draft left its
  own note in the summary ("Correction: no "I" allowed. Final summary below.").
- **Changed:** the draft quotes the candidate's own words for any skill they never named, and Python
  checks the quote. Only what has no line becomes a question. A license they state answers the one the
  posting asks for. Drafting notes are cut before they reach the resume. Bullets end at the last real
  fact instead of "helping the team use it consistently".
- **Proof:** skills asked about without need fell from 7 to 1 for each. Blind comparison with the version
  before today's work: the new one won all four, 22 to 30 before and 38 to 50 after. The answers to the
  detail questions were made up for the test.

### 11. An outside review, and experience first (2026-12-23)

- **Seen:** an independent review of cycles 8 to 10 found ten real problems. The worst: any fact id "proved" a
  certificate; a yes also approved the posting's own term, which nobody had been shown; a tool tied to one
  job could still appear at another; a tool name was cut out of the middle of a sentence; and two answers with the
  same label overwrote each other.
- **Changed:** all ten are fixed, each with tests. Certificates, degrees, years and figures can't be signed off, in
  the app or the API. Products must be named; ordinary skills may be shown in other words.
- **Also:** the default template put a degree above 11 years of work, against our own research notes.
  Experience now comes first. The check-in opens with the quick taps and asks two longer
  questions instead of four. Questions are about the person's own workplace ("Have you written how-to
  guides for staff or patients?"), and ask for the product names their material leaves out.
- **Proof:** real runs for the analyst, the nurse and the administrator after the fixes. `test_signoffs.py`,
  `test_skill_evidence.py`, `test_headline.py`, `test_guards.py`.

### 12. Fewer questions at once, and small things done with care (2026-12-23)

- **Seen, driving the whole flow in the app:** 24 open questions in one panel. A run that was killed showed a file
  path as its error. A skill added with one tap (Terraform) was filed under "Leading Analytics Teams" on the
  resume. "Your questions are ready" covered the open check-in.
- **Changed:** each group shows the five the posting wants most, the rest behind "Show more". Everyday items start as
  yes, so they are never hidden, and "Yes to all" only answers what is on screen. A run that dies without a
  reason says so. An added skill joins a group of its own sort, in the document and the preview.
- **Proof:** full flow in the browser with real Claude and the sample person: after a dozen taps the resume backed 19 of
  33 requirements, up from 11 of 34 (the posting is read afresh each run), still one page with nothing flagged.
  Tests for each change.

### 13. What did you use it for? (2026-12-23)

- **Seen:** eight blind comparisons by a model playing a skeptical recruiter, the version before this loop against
  the current one. The gains came almost entirely from answered questions: 34 to 45 out of 100 before, 58 to 68 now
  for the two people who had answered, but only a few points for the two who hadn't. The doubts repeated: skills listed
  with no job that shows them, "Skilled in X" in the summary, the posting's nouns put on the person's numbers
  ("a caseload of 5 to 6 patients"), a license listed as a skill.
- **Changed:** saying where a skill was used now also asks what for, and a few words become a real bullet
  ("logging order problems and returns in Zendesk"). A yes with no job stays in the skills list. The summary doesn't
  retell the bullets. Numbers keep the thing the person counted. A certificate already on the page isn't repeated as
  a skill. While questions are open, the finished resume no longer says "apply".
- **Also:** suggested wording no longer promotes people ("Owned relationships" for a first point of contact) or
  renames what they counted.
- **Proof:** six more comparisons, all won by the new version. The nurse: 28 to 30 before, 35 to 38 without any
  answers; in the round with answers, 18 to 22 before and 40 to 42 after. The administrator with answers: 25 to 35
  before, 45 to 58 after. It is a model's opinion, not callbacks, and the answers were made up for the test. The
  last two rules (skill-only answers out of the summary, licenses out of the skills) came after those scores.

### 7. Setup is: add your resume, confirm it, done (2026-12-23)

- **Seen:** five steps, one of them asking a newcomer about a "fact bank".
- **Changed:** three steps and one save. The fact bank is drafted afterwards in the background, in its own
  lane so it never delays a resume, and says nothing if it fails. It never touches an existing one.
- **Truth:** nobody has to read that draft before it is used, so each drafted fact now needs its numbers
  and close to its wording in one line of the profile or resume, or it is left out.
- **Serious bug found on the way:** a Word resume that resembled the app's own layout but used Word's "List
  Bullet" style lost every bullet and the contact details, and was reported as fine. The strict reader is
  now trusted only when it accounts for every line of the file.
- **Removed:** the Welcome, Profile and Facts steps.
- **Proof:** walked from an empty folder in the browser, with a real draft (13 facts, about 10 seconds after
  setup) and with one that fails.
- **Not covered:** a computer where Claude is signed out for real. A failed draft is not tried again by itself.

### 6. A home screen with one thing to do (2026-12-23)

- **Seen:** an empty home had four zero statistics, filters over nothing and three New project buttons.
  Cards said "Applied" twice, and their menu had two lists that could disagree.
- **Changed:** an empty home offers setup or "Paste a posting", nothing else. Each card has one status and
  a line with the next step. The menu has one list. Filters appear with the second project.
- **Also:** pressing Enter on a card's menu opened the project; long titles widened the page on phones; a
  failed load looked like having no projects.
- **Removed:** the statistics tiles (the filters already show the counts), the template and outcome badges.

### 5. Job search says what it is doing (2026-12-23)

- **Seen:** Preferences scrolled sideways on a laptop, and all four tabs did on a phone. "Cancel sign-in"
  showed with no sign-in going on. "Searching job boards" showed while only the resume was being read.
- **Changed:** short depth names with the detail below, messages that follow the real stage, and stage
  names that fit the work ("Cutting the pattern" is now only for tailoring). The button is always "Find jobs".
- **Also:** switching tabs during the first setup gave an "already running" error and lost the progress, and
  a finished resume draft replaced preferences someone was still typing. Both are fixed.
- **Not covered:** checked with stand-in jobs, not a real search or a real job-board sign-in.

### 4. A finished resume you can send, in one click (2026-12-23)

- **Seen:** four equal buttons cut off the job title, and nothing said what to do after generating.
  The sample resume ran to a second page only because the profile's project notes repeated the
  Experience bullets. Soft skills the app had kept on purpose were then flagged as problems.
- **Changed:** one Download button, which puts unsaved edits into the files first, and a bar that says
  what to check ("Show me" goes to the line) and records "I applied". Nothing is said twice, and a last
  page with only a few lines is pulled back when tighter spacing is enough.
- **Truth:** one rule (`skill_evidence.py`) now decides whether a skill is backed, everywhere. An
  independent review of the first version broke it, and the older one too: skills listed as *gaps* in
  the search notes, or named only in an interview question, counted as proof. So did "No experience
  with Python", and "known" matched "own". None of these count now.
- **Also from that review:** a failed page pull-back kept the cramped version; an edit or design change
  made while files were being written was lost or not noticed; a real project could be dropped.
- **Removed:** the Re-render button.
- **Proof:** the reviewer's counterexamples are tests (54 skill cases across trades, nursing, finance and
  software). Two real generations: one page each, nothing repeated. "Show me" and the download checked in
  the app at laptop and phone width.
- **Not covered:** a skill backed only by a job title ("Certified welder" for Welding) is still left out.

### 3. One box for the posting: a link or its text (2026-12-23)

- **Seen:** the New project page asked for the posting's full text and put link import in a side
  field behind its own button. On ten live links that import failed for three, took 15 seconds on
  Workday, and brought back one Workday posting with no text at all.
- **Changed:** a link pasted in the main box is read by itself and replaced by the posting. The
  importer asks for that one posting instead of paging the whole board, understands Greenhouse
  postings on a company's own domain and Workable short links, and falls back to the page's own
  text. Nine template cards became one line with "Change". The button says "Create my resume".
- **Also:** Workday sites called "Careers" (Amgen, AstraZeneca, Regeneron) were not recognised
  from a link. "Tailor" on a job-search result whose text was never fetched now reads it instead
  of refusing. An imported link no longer adds a stray card to the job board.
- **Removed:** the link field, its Import button, and the old import route.
- **Proof:** the same ten live links: 10 of 10, each in about 2 seconds or less. Checked in the app
  on a laptop and a phone width, including a LinkedIn link, which is declined with what to do.

### 2. Importing a resume works for the way people really lay them out (2026-12-23)

- **Seen:** of 8 typical layouts, 6 imported wrong: titles saved as companies, the next
  employer glued to a bullet, a job ending "to date" dropped without a word. When nothing at
  all could be read, the person had to find a "Structure with Claude" button.
- **Changed:** jobs are anchored on their dates and each line is read for what it is, not
  where it sits (`resume_ingest/experience.py`); schools and degrees the same way
  (`education.py`). If anything is still missing, Claude reads the file by itself while the
  person waits or fills it in by hand, and lines nobody could place are listed. The upload box
  no longer says the file "stays on this computer", because an unusual one goes to Claude.
- **Also:** pop-up messages covered the Save button; they now appear at the top.
- **Proof:** a set of layouts for four careers, as PDF text and as Word: the old reader got
  20 of the first 112 exactly right, the new one 152 of 152 after more layouts were added.
  Education: 66 of 66 entries. The layouts were written here, so real resumes will still find
  gaps; those now go to Claude. In the app, a normal upload took under 2 seconds and a resume
  written in full sentences took about 5, read by Claude.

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
| 9 | A skill backed only by a job title ("Certified welder" for Welding) is dropped | Found in review |
| 8 | If drafting search preferences fails, Discover tries again (and uses Claude) on every visit | Found in review |
| 6 | An unfinished job-board sign-in says "Something went wrong" | Found in review |
| 6 | Loading the sample data waits for two PDFs, about 20 seconds on a busy computer | Measured |
| 5 | Discover shows filters and sorting before there are any results | Seen |
| 4 | Careers link boxes are too narrow on a phone | Seen at 390px |
