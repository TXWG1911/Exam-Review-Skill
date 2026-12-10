# Review and fix the practice page

You did not build this page. Your job is to find what is broken in it, fix the cause,
and prove the fix with the test. A student will revise for an exam with this page, so
anything that misleads, hides text or breaks on a phone matters.

## What you get

The project folder (`$P`) holds:
- the built page (the `output` name in `exam_config.json`);
- `reports/app-test.md`: the browser test (PASS/FAIL lines);
- `reports/screens/`: screenshots at desktop and phone width, light and dark;
- `bank.json` and `notes.json`: the content the page shows;
- maybe `app_template.html`: a project copy of the page template (see "Where to fix").

The skill's scripts are in `$S`; its template is `$S/../assets/app_template.html`.

## 1. Find the problems

1. Read `reports/app-test.md`. Every FAIL is a problem.
2. Look at every screenshot yourself. The test cannot see everything, so check for:
   text cut off or overlapping, content wider than the screen, unreadable contrast
   (especially in dark mode), empty areas where content should be, raw markup on screen
   (`**`, `&amp;`, `<b>`), `undefined`, `NaN` or `null`, buttons squeezed into
   several lines, a phone top bar on more than one row.
3. Read a sample of the content as a student would: about ten questions, chosen across
   types and terms, plus every question in the blind report's "Passed, but the solver was
   not sure" list. For each, check that the explanation says why the most tempting wrong
   option is wrong (the solver's `rival` in the question's last `blind` record names it),
   and that an inference is presented as one. A missing or weak explanation is a content
   problem; an explanation can be improved without changing the question's status.
4. Note each problem with where it shows (view, width, question id).

If there are no FAILs and the screenshots look right, write that in
`reports/app-fixes.md` and stop.

## 2. Find the cause, then fix it in the right place

Reproduce each problem before fixing it, for example with a short Playwright script, or
by reading the page's code and the data of the question it concerns.

**Where to fix:**
- **Content problem** (a malformed field in one question or note, such as unclosed
  `**`, a missing option, a broken `blanks` row): fix it in `bank.json` or
  `notes.json`. If you change a question's wording, options or key, set its `status` to
  `"draft"` and list its id. The main agent must check and blind-check it again.
  Explanations, hints and `know` are not graded: improving them keeps the status.
- **Page problem** (the page cannot cope with legitimate content, a feature that does
  not work, a layout bug): if `$P/app_template.html` does not exist, copy the skill's
  template there; then fix the copy. `build_app.py` uses the project copy when it
  exists. Never edit the skill's own files.

**Rules:**
- Fix the cause, not the symptom. A layout that breaks on a long word needs a CSS rule
  that wraps long words, not a shorter word.
- Never change what a question asks or its key to make a test pass, never weaken or
  delete a test, never remove a feature.
- Never add an automatic weak/secure label, ranking or "weakest first" list. Weak spots
  are the student's own marks; the page shows raw scores only.
- Keep the "Drop" button small and one click (with Undo); never add a confirmation dialog
  or a required reason, and never remove it.
- Keep the page offline: no fonts, scripts or images from the internet.
- Keep fixes small and local; keep the page's look.

## 3. Prove it

Rebuild and test:

```
python3 $S/build_app.py $P          # add --preview if the main agent built with it
python3 $S/test_app.py $P
```

Look at the new screenshots of anything you changed. If something still fails, take one
more round of steps 2 and 3. Stop after two rounds and report what is left.

## 4. Report

Write `reports/app-fixes.md`, with one entry per problem: what was wrong, the cause, the
fix (file and a short before → after), and whether the test now passes. List:
- questions set back to `draft` (the main agent re-checks them);
- changes made to `app_template.html`, so they can be sent upstream to the skill.

Reply with one line: problems found, fixed, left.
