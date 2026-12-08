---
name: exam-practice
description: Builds a personal exam-practice web app and review notes from a student's own course materials, with every answer sourced and checked. Seven steps - settings form, past-paper mistakes, notes and questions, automatic checks (word-for-word quotes, no slide trivia, no duplicates), a blind answer-key check by a second agent, an offline practice page with answer-first practice, hints, confidence ratings and spaced review, then a browser test with an independent agent that reviews and fixes the page. Use when a student wants practice questions, a mock exam, review notes or a study app for an upcoming exam or quiz.
---

# Exam practice

The student does the learning; this skill prepares the practice. The page it builds makes
the student answer before seeing any key, lets them say "I don't know", asks how sure they
are, offers a hint before the answer, and brings mistakes back on a schedule that ends
before the exam. Every fact cites the course materials, and every key is checked twice:
by a script and by a second agent that answers without seeing it.

## Ground rules

- **AI policy first.** Find the course's rule on AI (syllabus, LMS page). Record the
  sentence in `exam_config.json` → `ai_policy`. If AI study aids are not allowed, stop and
  tell the student; suggest they ask the instructor.
- **Practice only.** Never answer graded work (homework, quizzes, take-home exams) with
  this skill. Past papers are used only after they have been graded.
- **Private by design.** Course materials, transcriptions and generated questions stay in
  the student's project folder. Never copy them into this skill's folder or anything
  published.
- **Be honest about gaps**: unreadable pages, missing readings, keys you could not read,
  questions removed. They go in the final message.

## Setup

Scripts are in this skill's `scripts/` folder and need Python 3.8+ (standard library;
PDFs need `pdftotext` from poppler or `pip install pypdf`). Below, `$S` is the path to
`scripts/` and `$P` the project folder: a folder for this exam, holding
`exam_config.json`, with the materials inside it or next to it. If the materials are on
the student's computer and you work elsewhere, copy them into `$P` first and copy the
finished page back.

Copy this checklist into your task list and tick it off:

```
- [ ] 0 AI policy recorded and allows study aids
- [ ] 1 Settings form, extracted sources, scope.json
- [ ] 2 Past papers transcribed; mistakes and variants in the bank
- [ ] 3 Notes and questions written (status draft)
- [ ] 4 check_bank.py --mark: 0 errors
- [ ] 5 Blind check passed (at most 2 revision rounds)
- [ ] 6 Page built
- [ ] 7 Browser test passed; review agent's fixes applied; delivered
```

## Step 1: Settings form

1. Copy `assets/exam_config.template.json` to `$P/exam_config.json`. Fill in everything
   the materials answer: course, exam name and date, question types and their shares,
   exam length, past papers, review guide, material folders and their kind (`lecture`,
   `reading`, `other`).
2. Ask the student once, in one message, only for what is still missing or unclear
   (typically: the exam date, the type mix, whether only lecture material is examined,
   topics to leave out). Use multiple-choice questions if your interface has them.
3. Run `python3 $S/extract_sources.py $P`. Scanned PDFs and photos give no text:
   transcribe what you need into a `.md` file with the page or slide numbers, add it to
   `materials`, and run again.
4. Read the review guide and write `$P/scope.json`: every term in the guide's own
   wording, in groups that follow its structure, plus any broad themes. Format:
   `references/bank-schema.md`.

## Step 2: Past-paper mistakes

1. Read every past paper (look at photos directly). Transcribe each question into
   `$P/past.json` with the instructor's key, the student's answer and whether it was right.
2. Show the student their mistakes in a short list: the question, their answer, the key,
   and the misunderstanding behind it in one line. This is the first piece of review.
3. For each mistake, add the original to the bank (`origin: "past"`) and write
   `variants_per_missed` new questions on the same idea (`origin: "variant"`).
   How: `references/question-writing.md`, "Past-paper mistakes".

## Step 3: Read, then write notes and questions

1. Read all the extracted materials in `$P/.cache/sources/text/` closely, term by term.
2. Write `$P/notes.json`: one note per group of terms, with exact-quote sources.
3. Write questions into `$P/bank.json` (status `draft`) group by group, following
   `references/question-writing.md`: at least `min_questions_per_term` per term, the
   exam's mix of types, application over recall, a hint, an explanation and at least one
   verbatim source for each. Copy quotes from the text files, never from memory.

## Step 4: Automatic checks

Run `python3 $S/check_bank.py $P --mark` and fix every ERROR, then run it again until
there are none. It checks that every question has a source, every quote is on the cited
page word for word, nothing asks about the slides themselves, there are no duplicates,
hints do not reveal keys, terms match the scope, and keys fit the options. Weigh the
warnings (coverage, type mix, key positions, variants that copy the original).

## Step 5: Blind check

1. `python3 $S/blind_pack.py $P` writes `blind/round-N/batch-XX.json`: the questions
   without keys, hints, explanations or sources.
2. Give each batch to a **separate agent with a fresh context** (a subagent), in parallel,
   with this instruction: follow `references/blind-solver.md`; read only that file, the
   batch file and the material texts it lists; never open `bank.json`, `notes.json`,
   `past.json` or other batches. If you cannot start a separate agent, do not solve the
   batches yourself (you know the keys): tell the student, build with `--preview`, and
   explain that the keys are not yet blind-checked.
3. `python3 $S/blind_merge.py $P`. A question passes when the solver's answer equals the
   key and it raised no flag (`ambiguous`, `unsupported`, `meta`, `flawed`). Passing
   questions become `verified`.
4. For each question in `reports/blind-round-N.md`, read the solver's answer, evidence and
   note, then fix the real problem: a wrong key, a second defensible option, a missing
   source, a cue that gives the answer away. If the solver misread a correct question,
   the wording let it, so make the wording unambiguous. Then repeat steps 4 and 5 for
   those questions. After two revisions a question that still fails is removed
   automatically (`rejected.json`).
5. Run the check once more: removals can leave a term short of questions. Write
   replacements as drafts and send them through steps 4 and 5.

## Step 6: Build

`python3 $S/build_app.py $P` writes the page named in `output`: one offline HTML file
with only verified questions plus past-paper originals.

## Step 7: Test, review and fix, deliver

1. `python3 $S/test_app.py $P` opens the page in a headless browser at desktop and phone
   width. It checks every key against the page's grading and renders every question,
   answers one question of each type by clicking, then tries hint, "I don't know",
   confidence, review due, a mock exam, the notes, the font size, dark mode and saved
   progress. It also looks for JavaScript errors and sideways scrolling on a phone, and
   writes `reports/app-test.md` and screenshots in `reports/screens/`. It needs
   Playwright (`pip install playwright && python -m playwright install chromium`). If
   that cannot be installed, it runs static checks only; say so in the final message.
2. Start a **separate agent with a fresh context** to review and fix, even when every
   test passes, because some problems only show in the screenshots. Tell it to follow
   `references/app-review.md`, and give it `$P` and `$S`. It fixes content problems in
   `bank.json`/`notes.json` and page problems in a project copy, `$P/app_template.html`.
   It rebuilds, re-runs the test (at most two rounds) and writes `reports/app-fixes.md`.
3. Read `reports/app-fixes.md`. Questions it set back to `draft` go through steps 4 and
   5 again, then rebuild and re-test. If it changed `app_template.html`, mention it to
   the student: the fix belongs in the skill too.
4. Save the page with the student's course files and tell them, briefly: how many
   questions and notes, how many the blind check removed and why, anything not covered
   or not verifiable, and how to use it: answer before looking, say "I don't know"
   honestly, and clear "Review due" each day until the exam.

## Updating later

New lecture or quiz: add it to the materials or past papers, run `extract_sources.py`,
write questions for the new material as drafts, and go through steps 4 to 7 again.
Questions already verified stay verified unless their wording or key changes. The
student's progress is kept in the browser and survives a rebuild.

## Reference files

- `references/bank-schema.md`: formats of scope.json, past.json, bank.json, notes.json.
- `references/question-writing.md`: how to write questions, hints, notes and variants.
- `references/blind-solver.md`: instructions for the blind-check agent.
- `references/app-review.md`: instructions for the review-and-fix agent.
- `assets/exam_config.template.json`: the settings form.
- `assets/app_template.html`: the practice page (filled in by `build_app.py`).
- `examples/demo/`: a complete small project built from invented materials.
