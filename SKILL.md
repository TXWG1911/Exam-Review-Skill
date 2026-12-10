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
  tell the student; suggest they ask the instructor. Then check the wording against each
  use you will make: practice questions and notes; a narrated review video; sending
  material to another service (a voice service, another AI reviewer). If it covers only
  some (for example "summarise course notes"), tell the student which uses go beyond the
  wording, and let them decide or ask the instructor. Record the answer in `ai_policy.uses`.
- **Practice only.** Never answer graded work (homework, quizzes, take-home exams) with
  this skill. Past papers are used only after they have been graded.
- **Private by design.** Course materials, transcriptions and generated questions stay in
  the student's project folder. Never copy them into this skill's folder or anything
  published. The finished page contains the whole answer key and the source quotes: it is
  for the student, not for posting. Sending excerpts or a narration script to an outside
  service is a separate disclosure: do it only when the student chooses it, naming the
  service. The page itself loads nothing from the internet.
- **Be honest about gaps**: unreadable pages, missing readings, keys you could not read,
  questions removed. They go in the final message.
- **The student marks weak spots.** Never decide from scores which terms are weak: a few
  attempts in one browser are a poor and quickly outdated guide. The page shows raw scores
  but labels nothing weak or secure. The student marks weak terms (☆ on a term, or "Weak
  spot" on a question). "Your weak spots" practice, the "My weak spots" text and any
  review video follow only those marks. If you need the list and do not have it, ask the
  student. Never fill it in from scores, past-paper mistakes or your own judgement.
- **The student can drop any question.** Checked keys can still drift from what the course
  means. A small "Drop" button (key X) on every question takes it out of all practice, the
  mock exam, review, the scores and the confidence counts at once; "Undo" brings it back, and
  the overview shows how many are dropped, with one "Restore all". Dropped questions are listed
  in the "My weak spots" text, so the student can send them to you (see "Updating later").
- **Use the skill's scripts, never project copies.** Copies drift (one project's copy
  fingerprinted questions differently from the skill's). If a script needs a fix, fix it
  in the skill and run `python3 $S/test_checks.py`. The only project-level override is
  `$P/app_template.html`, and its fixes belong in the skill too.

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
- [ ] 5 Blind check passed (at most 2 revision rounds); short answers graded
- [ ] 6 Page built; release counts read
- [ ] 7 Browser test passed; review agent's fixes applied; delivered
```

## Step 1: Settings form

1. Copy `assets/exam_config.template.json` to `$P/exam_config.json`. Fill in everything
   the materials answer: course, exam name, date and start time, question types and their shares,
   exam length, past papers, review guide, material folders and their kind (`lecture`,
   `reading`, `other`).
2. Ask the student once, in one message, only for what is still missing or unclear
   (typically: the exam date, the type mix, whether only lecture material is examined,
   topics to leave out). Use multiple-choice questions if your interface has them.
3. Run `python3 $S/extract_sources.py $P`. Scanned PDFs and photos give no text:
   transcribe what you need into a `.md` file with the page or slide numbers, add it to
   `materials`, and run again. Slide text loses what a diagram shows (arrows, axes,
   labels placed on a picture): where a diagram carries meaning, look at the slide and
   transcribe the relations it shows into the `.md` file too.
4. Read the review guide and write `$P/scope.json`: every term in the guide's own
   wording, in groups that follow its structure, plus any broad themes. Format:
   `references/bank-schema.md`.

## Step 2: Past-paper mistakes

1. Read every past paper (look at photos directly). Transcribe each question into
   `$P/past.json` with the instructor's key, the student's answer and whether it was right.
2. Show the student their mistakes in a short list: the question, their answer, the key,
   and the misunderstanding behind it in one line. This is the first piece of review. It
   is information, not a verdict: the student decides which of these are weak spots.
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
hints do not reveal keys, terms match the scope, keys fit the options, past-paper
originals keep the instructor's key, and every note cites a source. Weigh the warnings:

- coverage, counted twice: every tag, and strictly (main term only, matching rows left
  out). A term that passes only the loose count needs questions of its own.
- terms named in every question's stem: add one where the student must recognise the
  term from a description or a scenario.
- questions that cite no lecture file. If the instructor examines only lecture content,
  decide with the student whether they stay (the page tags them "No lecture source") or
  set `lecture_only`.
- type mix, key positions, variants that copy the original.

What the script cannot judge (whether a real quote actually supports the claim, whether a
distractor is defensible, whether wording cues the answer) is the blind check's job.

## Step 5: Blind check

1. `python3 $S/blind_pack.py $P` stages the questions marked `checked` in a workspace
   **outside the project folder** (a new temporary folder; `--stage DIR` to choose one):
   the solver's instructions, the extracted texts, and batches with neutral ids
   (`B01-07`) and freshly shuffled options. No keys, hints, explanations or sources. The
   key to the ids and each question's fingerprint stay in `$P/blind/round-N/map.json`.
2. Give each batch to a **separate agent with a fresh context** (a subagent), in parallel,
   with the message the script prints: its workspace path, to read `SOLVER.md` there, and
   to open nothing outside that folder. A fresh context alone does not stop an agent from
   reading other files; the separate folder and neutral ids leave it no path to the keys.
   If you cannot start a separate agent, do not solve the batches yourself (you know the
   keys): tell the student, build with `--preview`, and explain that the keys are not yet
   blind-checked.
3. `python3 $S/blind_merge.py $P`. A reply counts only if it has a clear answer, evidence
   that is found word for word in the materials, and flags from the four allowed words;
   otherwise, or if the question was edited after packing, the question is **held**: it
   stays `checked` and goes out again next round, without using a revision. A counted
   reply passes when the answer equals the key and nothing is flagged.
4. Short answers are graded by meaning, not keywords: the merge writes a separate grading
   workspace and prints a message for **one more fresh agent**, which follows
   `references/blind-grader.md` and marks each key point covered or not. Run
   `blind_merge.py` again when its `grades.json` is there. A short answer passes when
   every point is covered and nothing contradicts the key.
5. For each question in `reports/blind-round-N.md`, read the solver's answer, evidence,
   strongest wrong option and note, then fix the real problem: a wrong key, a second
   defensible option, a missing source, a cue that gives the answer away, a claim stronger
   than the source. If the solver misread a correct question, the wording let it, so make
   it unambiguous. Also read the "Passed, but the solver was not sure" list: those keys
   often rest on an inference rather than a stated sentence; say so in the explanation,
   or reword. Then repeat steps 4 and 5 for the revised questions. After two revisions a
   question that still fails is removed automatically (`rejected.json`).
6. Run the check once more: removals can leave a term short of questions. Write
   replacements as drafts and send them through steps 4 and 5.

## Step 6: Build

`python3 $S/build_app.py $P` writes the page named in `output`: one offline HTML file
with only verified questions plus past-paper originals. It stops, rather than quietly
leaving questions out, if a verified question was edited, has no fingerprint, or lacks
usable blind evidence, or if a past-paper original lost the instructor's key. It writes
`reports/release.md`: for every term, questions intended, on the page, pending and
removed. Terms with none stay on the page, marked "no questions yet". Put the counts and
any empty terms in the final message.

## Step 7: Test, review and fix, deliver

1. `python3 $S/test_app.py $P` opens the page in a headless browser at desktop and phone
   width. It checks every key against the page's grading and renders every question,
   answers one question of each type by clicking, then tries hint, "I don't know",
   confidence, the review schedule (on a fixed clock), a mock exam, the student's
   weak-spot marks, dropping and restoring, the notes, the font size, dark mode and saved
   progress. It also looks for JavaScript errors, sideways scrolling on a phone (notes'
   tables included) and any network request, and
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
   honestly, clear "Review due" each day until the exam (a question leaves review once it
   is right, sure and unaided on three different days), mark weak terms with ☆ as you go,
   and drop any question that seems wrong or unclear. "My weak spots (text)" copies the
   marked terms, flagged and dropped questions and the student's own notes for Claude.

## Updating later

New lecture or quiz: add it to the materials or past papers, run `extract_sources.py`,
write questions for the new material as drafts, and go through steps 4 to 7 again.
Questions already verified stay verified unless something graded changes (stem,
options, key, rows, tolerance, short-answer points). The student's progress is kept in
the browser and survives a rebuild.

Reusing questions on another page (say, a names page drawn from the main bank): copy the
question objects unchanged, with their `hash` and `blind` history, into the new bank, and
run `check_bank.py --mark`. It keeps them verified only if nothing graded changed and
their sources are found in the new project's materials. Never set `verified` by hand or
with a project script.

Dropped questions sent back by the student: treat each one as a flag, not as a mistake by
the student. Re-read its source and what the course means by the idea, then fix it (status
back to `draft`, through steps 4 and 5) or delete it, and tell the student which. Do not put
a dropped question back unchanged without saying why you think it is right; the student's
browser keeps it dropped until they press Undo or reset.

## Reference files

- `references/bank-schema.md`: formats of scope.json, past.json, bank.json, notes.json.
- `references/question-writing.md`: how to write questions, hints, notes and variants.
- `references/blind-solver.md`: instructions for the blind-check agent.
- `references/blind-grader.md`: instructions for the short-answer grader.
- `references/app-review.md`: instructions for the review-and-fix agent.
- `assets/exam_config.template.json`: the settings form.
- `assets/app_template.html`: the practice page (filled in by `build_app.py`).
- `examples/demo/`: a complete small project built from invented materials.
- `scripts/test_checks.py`: fixture tests of the checking scripts; run after changing any script.
