# App test: Demo_Practice.html

Browser test: run.
61 passed, 0 failed.

- PASS page contains its data
- PASS page has questions
- PASS question ids are unique
- PASS page scripts parse (node)
- PASS page loads with its test hook
- PASS every answer key is graded correct by the page
- PASS every question renders completely
- PASS answering a dd question with its key shows 'Correct'
- PASS answering a ma question with its key shows 'Correct'
- PASS answering a mc question with its key shows 'Correct'
- PASS answering a tf question with its key shows 'Correct'
- PASS hint appears before answering
- PASS confidence can be chosen
- PASS a confident wrong answer is called out
- PASS 'I don't know' reveals the answer
- PASS missed questions appear in 'Review due'
- PASS 'Review due' starts a set
- PASS mock exam starts
- PASS mock exam can be submitted and shows results
- PASS weak spots: the overview shows no automatic weak/secure labels
- PASS weak spots: with nothing marked, the set asks the student to mark terms first
- PASS weak spots: the star on a term marks it
- PASS weak spots: the set holds only questions on the marked term
- PASS weak spots: the question shows the term as marked
- PASS weak spots: W unmarks and marks the question's term
- PASS weak spots: the text lists the marked term and no score-based list
- PASS weak spots: marks are kept after reload
- PASS drop: every question has a Drop button
- PASS drop: the question leaves the pool and the set moves on
- PASS drop: a short note offers Undo
- PASS drop: Undo brings the question back into the set
- PASS drop: the X key drops the current question
- PASS drop: dropped questions are listed in the text for Claude
- PASS drop: dropped questions stay out after reload
- PASS review: answering right three times on one day counts once
- PASS review: a second day sends it 3 days ahead
- PASS review: a right guess or a hinted answer comes back the next day without a step up
- PASS review: a third separate day retires it
- PASS review: a miss brings it back now and restarts the count
- PASS review: nothing is scheduled after the cutoff before the exam
- PASS weak spots: in a mixed set the star does not reveal a marked term before the answer
- PASS confidence counts leave out a dropped question
- PASS the overview shows how many questions were dropped
- PASS 'Restore all' brings dropped questions back
- PASS questions with no lecture source are tagged
- PASS every note opens and renders (no raw **markdown**)
- PASS font size changes the overview text
- PASS font size changes the question text
- PASS font size leaves buttons alone
- PASS font size changes the notes
- PASS font size is remembered after reload
- PASS progress is saved after reload
- PASS dark mode switches colours
- PASS phone: overview fits the width
- PASS phone: top bar stays on one row
- PASS phone: question fits the width
- PASS phone: feedback fits the width
- PASS phone: every question fits the width at the largest font
- PASS phone: notes and their tables fit the width at the largest font
- PASS no JavaScript errors
- PASS the page makes no network requests (works offline)

Screenshots: desktop-1-home.png, desktop-2-feedback.png, desktop-3-question.png, desktop-4-mock.png, desktop-5-results.png, desktop-6-notes.png, desktop-7-marked.png, phone-1-home.png, phone-2-question.png, phone-3-largest-font.png, phone-4-dark.png
