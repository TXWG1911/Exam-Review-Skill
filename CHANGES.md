# Changes

## 2.0 (December 2026)

After an independent review of the skill and two real runs on a university course.

**Blind check**
- Batches are staged outside the project folder, with neutral ids and options reshuffled
  every round; the key to them stays in `blind/round-N/map.json`.
- A reply counts only with a clear answer, evidence found word for word, and flags from
  the four allowed words. Otherwise, or if the question was edited after packing, it is
  held and sent out again, without using a revision.
- The solver names its strongest wrong option; that and its evidence are kept with the
  decision. The report lists keys that passed with medium or low confidence.
- Short answers are graded by a separate agent, point by point and by meaning
  (`references/blind-grader.md`); keywords no longer decide.

**Checks and build**
- Every note needs a source. Brackets printed in the source itself are accepted.
- Quote matching keeps letters of every script and ignores accents; in Chinese, Japanese
  and Korean each character counts as a word.
- Fingerprints are versioned: forms written by older or project copies of the scripts
  are recognised and updated by `check_bank.py --mark`.
- A past-paper original must keep the instructor's key from `past.json`.
- New warnings: terms covered only by matching rows or multi-term questions; terms named
  in every stem; questions with no lecture source; project copies of the scripts.
- `num` questions need a worked solution (`work`).
- The build stops instead of leaving questions out silently, and writes
  `reports/release.md` (per term: intended, on the page, pending, removed). Terms with no
  questions stay on the page, marked as such.
- EPUB chapters follow the book's reading order.

**Page**
- No network requests: device fonts only.
- Review schedule: a right, sure, unaided answer counts once per day; back after 1 day,
  then 3; retired on the third day. Guesses, hints and "unsure" come back the next day.
  Nothing is scheduled after the cutoff (half a day before `exam_time`).
- Dropped questions: a count beside coverage with one "Restore all"; confidence counts
  leave them out.
- "Not yet attempted" set; "No lecture source" tag; the review-game button picks the
  right theme.

**Tests**
- `scripts/test_checks.py`: fixture tests of the checking scripts (32).
- `test_app.py` adds the review schedule on a fixed clock, offline use, short-answer
  self-marking, the weak-spot star in mixed sets, notes' tables on a phone, dropping and
  restoring.
