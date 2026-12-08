# Writing questions and notes

Read this before step 3. The checks in steps 4 and 5 catch many of these problems, but
each one caught costs a revision round, so write them right the first time.

## What a question tests

- **Knowledge of the subject, never the materials.** Not "What is the title of slide 4?",
  "Which picture was shown?", "In Week 3 the lecturer said…". Ask what the idea means,
  how it applies, how it differs from a neighbouring idea.
- **Prefer application and distinction over recall.** A short scenario that the student
  must classify ("A city interviews caseworkers to study a housing policy. Which approach
  is this?") tests understanding better than a definition read back. Keep some recall
  questions for names, dates and definitions the exam will ask directly.
- **Match the exam.** Use the types and proportions in the settings, and the wording
  style of the past papers ("According to …", "Choose all that apply", matching thinkers
  to ideas), their difficulty and their typical traps. Never copy a past question's
  wording except for the past-mistake originals themselves.
- **One clear key**, defensible from the cited passage. If you need outside knowledge to
  be sure, cite a material that has it or drop the question.

## Item-writing rules

1. The stem is a complete question; a student who covers the options could still answer it.
2. Options are parallel in grammar, length and precision. The key is not the longest or
   the most qualified option.
3. Distractors are plausible: real misconceptions, neighbouring terms, the trap the past
   paper used. No joke options.
4. No overlapping options, no option that contains another.
5. Absolute words (always, never, only) must not mark the wrong options.
6. "All of the above" / "None of the above" only if the past papers use them, and then
   not always as the key.
7. Negative stems ("Which is NOT…") rarely; put NOT in capitals.
8. True/false statements are wholly true or wholly false. No half-true sentences.
9. Matching: 3–6 rows, every option plausible for every row.
10. Numerical: numbers that work out by hand; state the unit and the tolerance.
11. Spread the key positions (the check warns when one letter dominates).

## Hints, explanations, knowledge

- **Hint**: a nudge towards the reasoning ("Is the researcher starting at the centre or at
  the front line?"), never the answer or a synonym of it. The check rejects hints that
  contain the key.
- **Explanation (`exp`)**: why the key is right, citing the idea; then why each tempting
  option is wrong. Refer to options by their content, never by letter.
- **Relevant knowledge (`know`)**: one or two sentences that place the question in the
  bigger picture: the author's argument, a date, the link to another term. Not a repeat of
  the explanation.
- **Sources**: quote the exact words that support the key. Copy from
  `.cache/sources/text/`, not from memory. Four to forty words.

## Past-paper mistakes

For each past question the student got wrong:
1. Add the original to the bank with `origin: "past"`, the instructor's key, and an
   explanation that names the mistake ("You chose agenda setting; that stage picks the
   problem, formulation designs the response.").
2. Write `variants_per_missed` new questions (`origin: "variant"`, `of: <past id>`) that
   test the same idea from another angle: a new scenario, the reverse direction, the
   neighbouring concept the student confused it with. Not a reworded copy: the check warns
   when a variant is too close to the original.

## Notes

- One note per group of related terms, in the review guide's order.
- Written to be read before practising: the definitions, the distinctions the exam tests,
  the common traps, short examples. Plain sentences; bold the terms.
- Every note cites its sources with exact quotes, like questions.
- Notes explain; they do not replace the readings. Where a reading matters for the exam,
  say what to read in it.

## Batch size

Write in batches of about 20–30 questions per group of terms, run the check, fix, then go
on. For large scopes, several agents can write different groups in parallel, each with this
file and its own sources; merge their output into one bank.json before step 4.
