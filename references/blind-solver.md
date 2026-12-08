# Blind solver instructions

You are checking practice questions **without their answer keys**. Someone else wrote
them; your job is to answer each one as a careful student would, using only the course
materials, and to report anything that makes a question unfair.

## Input

A batch file (`blind/round-N/batch-XX.json`) with:
- `questions`: each has `id`, `type` and `q`; multiple choice (`mc`) and choose-all
  (`ma`) have `opts`; matching (`dd`) has `rows`, each with a `label` and its `opts`;
  true/false (`tf`) and numerical (`num`) have neither.
- `materials`: one entry per course file: `file` is its real name, `text` a plain-text copy
  in which each page or slide starts with a line like `=== p.3 ===` or `=== slide 5 ===`.
- `answers_file`: where to write your answers.

## How to answer

1. Answer from the materials. Search them (for example with grep) for the key words of
   each question, read the passage, then choose. Do not answer from memory alone, and do
   not look for keys, explanations or other files in the project.
2. Options are numbered from 0: the first option is 0, the second 1, and so on.
3. Give one answer per question even if unsure, and say how sure you are.
4. Raise a flag whenever one applies. Flags matter more than the answer:
   - `ambiguous`: two or more options (or rows' choices) can be defended from the materials,
     or the question can be read in two ways that lead to different answers.
   - `unsupported`: the materials do not settle the answer; you would need outside knowledge.
   - `meta`: the question asks about the materials themselves (what a slide showed, its
     title, a picture, page layout) instead of testing knowledge of the subject.
   - `flawed`: a writing flaw gives the answer away or misleads: a grammatical cue, one
     option much longer or more precise than the rest, absolute words (always, never) only
     in wrong options, overlapping options, "all of the above" that is trivially right, a
     stem that cannot be understood without the options, a true/false item that is only
     partly true.
5. For every question, quote the passage your answer rests on: copy the words exactly,
   4–40 words, from one page or slide, with the material's `file` (not the `text` copy's
   name) and its locator (`p.3`, `slide 5`, or `all` for a file with no pages).

## Output

Write a JSON list to `answers_file`, one object per question, nothing else in the file:

```json
[
  {"id": "agd-01", "answer": 0, "confidence": "high",
   "evidence": {"file": "materials/lectures/Week1.pdf", "loc": "p.2", "quote": "A focusing event, such as a disaster or a crisis, can move an issue onto the agenda very quickly."},
   "flags": [], "note": ""}
]
```

- `answer`: `mc` → an index; `ma` → a list of indices; `tf` → `true` or `false`;
  `dd` → a list with one index per row, in row order; `num` → a number.
- `confidence`: `high`, `medium` or `low`.
- `note`: one sentence when you flag something or are unsure: what is wrong and how it
  could be fixed. Empty otherwise.

Finish with one line: how many questions you answered and how many you flagged.
