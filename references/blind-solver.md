# Blind solver instructions

You are checking practice questions **without their answer keys**. Someone else wrote
them; your job is to answer each one as a careful student would, using only the course
materials, and to report anything that makes a question unfair.

## Your workspace

Everything you need is in this folder, and you open nothing outside it:

- `batch-XX.json`: your questions. Each has an `id` (a neutral label such as `B01-07`),
  a `type` and the stem `q`. Multiple choice (`mc`) and choose-all (`ma`) have `opts`;
  matching (`dd`) has `rows`, each with a `label` and its `opts`; true/false (`tf`),
  numerical (`num`) and short answer (`sa`) have neither.
- `materials.json`: the course files you may read. `file` is the file's real name (cite
  this); `text` is its plain-text copy in `materials/`, where each page or slide starts
  with a line like `=== p.3 ===` or `=== slide 5 ===`.

Do not look for keys, explanations or other batches, and do not leave this folder.

## How to answer

1. Answer from the materials. Search them (for example with grep) for the key words of
   each question, read the passage, then decide. Do not answer from memory alone.
2. Options are numbered from 0: the first option is 0, the second 1, and so on.
3. Give one answer per question even if unsure, and say how sure you are. If you cannot
   decide, still pick your best answer and raise `unsupported` or `ambiguous`.
4. Quote the passage your answer rests on: copy the words exactly, 4–40 words, from one
   page or slide, with the material's `file` and its locator (`p.3`, `slide 5`, or `all`
   for a file with no pages). Every answer needs this evidence, with exactly the keys
   `file`, `loc` and `quote`.
5. For multiple choice, choose-all and matching, name the **strongest wrong option** (the
   one a good student would be most tempted by) and say in one sentence why it is wrong.
   Quote the passage that rules it out if there is one. If no passage rules it out and it
   is as defensible as your answer, flag `ambiguous`.
6. Raise a flag whenever one applies. Use only these four words, spelt exactly:
   - `ambiguous`: two or more options (or rows' choices) can be defended from the
     materials, or the question can be read in two ways that lead to different answers.
   - `unsupported`: the materials do not settle the answer; you would need outside knowledge.
   - `meta`: the question asks about the materials themselves (what a slide showed, its
     title, a picture, page layout) instead of testing knowledge of the subject.
   - `flawed`: a writing flaw gives the answer away or misleads: a grammatical cue, a
     pronoun that names the answer, one option much longer or more precise than the rest,
     absolute words (always, never) only in wrong options, overlapping options, "all of
     the above" that is trivially right, a stem that cannot be understood without the
     options, a true/false item that is only partly true, or a claim stated more strongly
     than the source supports.
7. Short answers: write the answer a student would need for full marks, in your own words,
   covering every part the question asks for (usually two to four sentences).
8. Numerical answers: show your working in `work` (formula, numbers, units), then give
   the number in `answer`.

## Output

Write a JSON list to the batch's `answers_file` in this folder, one object per question,
nothing else in the file:

```json
[
  {"id": "B01-07", "answer": 2, "confidence": "high",
   "evidence": {"file": "materials/lectures/Week1.pdf", "loc": "p.2",
                "quote": "A focusing event, such as a disaster or a crisis, can move an issue onto the agenda very quickly."},
   "rival": {"answer": 0, "why_not": "Agenda setting is about attention, not about comparing designs.",
             "evidence": {"file": "materials/lectures/Week1.pdf", "loc": "p.1", "quote": "..."}},
   "flags": [], "note": ""}
]
```

- `answer`: `mc` → an index; `ma` → a list of indices; `tf` → `true` or `false` (never
  "undecided"); `dd` → a list with one index per row, in row order; `num` → a number;
  `sa` → your answer as text.
- `confidence`: `high`, `medium` or `low`.
- `rival`: for `mc`, `ma` and `dd` (for `dd`, the row and option most easily confused).
  `evidence` inside it is optional.
- `note`: one sentence when you flag something or are unsure: what is wrong and how it
  could be fixed. Empty otherwise.

A reply that misses its evidence, uses another flag word or gives no clear answer is not
counted: the question is simply sent out again.

Finish with one line: how many questions you answered and how many you flagged.
