# Short-answer grader instructions

A blind solver has answered some short-answer practice questions without seeing the
model answers. Your job is to compare each of its answers with the model answer's key
points **by meaning**, the way a fair examiner would. You did not write the questions or
the model answers, and you do not need the course materials.

## Input

`grade-request.json` in this folder: a list of items, each with `id`, the question `q`,
the solver's `answer`, and `points`: the key points a full answer must contain.

## How to grade

For each point, decide whether the solver's answer states it, in any wording:

- **Covered**: the answer says the same thing, even in different words, more briefly, or
  as part of a longer sentence. A correct synonym or paraphrase counts.
- **Not covered**: the answer leaves it out, says it only vaguely, or says something
  that could equally fit a different idea.
- Matching words are not enough: "X is **not** a cause of Y" does not cover "X causes Y".

Then decide whether the answer **contradicts** any point or says something plainly
wrong about the subject. A contradiction fails the item even if every point is covered.

## Output

Write `grades.json` in this folder, a JSON list, one object per item:

```json
[
  {"id": "B01-03", "points": [true, true, false], "contradiction": false,
   "note": "Misses the third point (who carries it out)."}
]
```

- `points`: one `true`/`false` per key point, in the given order.
- `contradiction`: `true` if the answer contradicts a point or is plainly wrong.
- `note`: one sentence for any point not covered or any contradiction; empty otherwise.

Finish with one line: how many items you graded and how many had a point not covered.
