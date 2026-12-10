# exam-practice

An [Agent Skill](https://agentskills.io) that turns a student's own course materials into
an offline exam-practice page and review notes, built so that AI **helps you study
instead of studying for you**.

This skill is built around those two problems:

- **You do the learning.** The page makes you answer before it shows any key. You can say
  "I don't know" instead of guessing, rate how sure you are, and ask for a hint before the
  answer. Mistakes, guesses and hinted answers come back on a spaced schedule that ends
  before your exam, with confident mistakes first. Practice testing and spaced practice are
  the two study techniques with the strongest evidence (Dunlosky et al., 2013).
- **Every answer is checked.** Each question cites the exact passage of your materials it
  comes from, and a script checks the quote word for word on the cited page. A second AI
  agent then answers every question without seeing the key, from a separate folder that
  holds only the questions and the course texts, and must quote the passage its answer
  rests on. If it disagrees, or finds two defensible answers or a flaw that gives the
  answer away, the question is rewritten. A third agent grades its short answers against
  the model answer point by point. After two failed rewrites a question is deleted.

## How it works

1. **Settings form**: exam date, question types and their share, past papers, scope (the
   review guide), materials, and whether only lecture content is examined.
2. **Past-paper mistakes**: every question you got wrong is transcribed, explained, and
   followed by new questions on the same idea.
3. **Notes and questions**, written from a close reading of the materials.
4. **Automatic checks** (`check_bank.py`):
   - a source for every question;
   - quotes that match the source word for word;
   - no questions about the slides themselves;
   - no duplicates;
   - no hints that give the answer away;
   - past-paper originals keep the instructor's key, and every note cites a source.
5. **Blind check** (`blind_pack.py` → a separate agent in its own folder → `blind_merge.py`,
   plus a grader agent for short answers).
6. **The page** (`build_app.py`, which stops rather than leave questions out silently): one
   offline HTML file with practice by term, mixed sets, weak spots you mark yourself, a small
   "Drop" button for any question that seems wrong, spaced review (a question leaves it once
   you get it right, sure and unaided, on three different days), past-paper mistakes, a
   timed mock exam in the real exam's mix,
   review notes, an adjustable font size for questions, answers, explanations and notes
   (14–26 px), dark mode and a phone layout.
7. **Test, review and fix** (`test_app.py`, then a separate agent): a headless browser
   checks every answer key, renders every question, clicks through each feature, and looks
   for errors and sideways scrolling on a phone. An agent that did not build the page then
   reads the report and the screenshots, and fixes what is broken (at most two rounds).

## Ground rules built in

- It checks the course's AI policy first and stops if study aids are not allowed.
- It is for practice only, never for graded work.


Written by a Penn State student together with Claude (Anthropic), I describe, it codes. The practice page grew
out of study pages made for the student's own courses. Use it for your own study, and
check anything important against your course materials.
