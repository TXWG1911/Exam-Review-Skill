# exam-practice

An [Agent Skill](https://agentskills.io) that turns a student's own course materials into
an offline exam-practice page and review notes, built so that AI **helps you study
instead of studying for you**.

## Why

AI can write a thousand practice questions in minutes. Without guardrails, that kind of
help can make studying feel easier while you learn less. In one field experiment, students
who practised with an unrestricted chatbot did better during practice but worse on a later
exam taken without it; a tutor version that gave hints instead of answers avoided most of
that harm (Bastani et al., *PNAS* 2025). AI-written questions also contain mistakes:
studies of LLM-generated quiz items keep finding factual errors and item-writing flaws.

This skill is built around those two problems:

- **You do the learning.** The page makes you answer before it shows any key. You can say
  "I don't know" instead of guessing, rate how sure you are, and ask for a hint before the
  answer. Mistakes, guesses and hinted answers come back on a spaced schedule that ends
  before your exam, with confident mistakes first. Practice testing and spaced practice are
  the two study techniques with the strongest evidence (Dunlosky et al., 2013).
- **Every answer is checked.** Each question cites the exact passage of your materials it
  comes from, and a script checks the quote word for word on the cited page. A second AI
  agent then answers every question without seeing the key. If it disagrees, or finds two
  defensible answers or a flaw that gives the answer away, the question is rewritten. After
  two failed rewrites it is deleted.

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
   - no hints that give the answer away.
5. **Blind check** (`blind_pack.py` → a separate agent → `blind_merge.py`).
6. **The page** (`build_app.py`): one offline HTML file with practice by term, mixed sets,
   weak spots, spaced review, past-paper mistakes, a timed mock exam in the real exam's mix,
   review notes, an adjustable font size for questions, answers, explanations and notes
   (14–26 px), dark mode and a phone layout.
7. **Test, review and fix** (`test_app.py`, then a separate agent): a headless browser
   checks every answer key, renders every question, clicks through each feature, and looks
   for errors and sideways scrolling on a phone. An agent that did not build the page then
   reads the report and the screenshots, and fixes what is broken (at most two rounds).

## Ground rules built in

- It checks the course's AI policy first and stops if study aids are not allowed.
- It is for practice only, never for graded work.
- Course materials and generated questions stay in your own folder. This repository
  contains no course content: `examples/demo` uses three short texts written for the demo.

## Install

Copy the `exam-practice` folder to your agent's skills folder (for Claude Code,
`~/.claude/skills/`), or upload it as a skill in the Claude app. Other tools that
support Agent Skills load it the same way. The scripts need Python 3.8+. For PDFs you
also need `pdftotext` (poppler) or `pip install pypdf`.

Then ask, for example: *"Use exam-practice to build practice for my Midterm 2 from the
files in this folder."*

## Try the demo

```bash
cd examples/demo
python3 ../../scripts/extract_sources.py .
python3 ../../scripts/check_bank.py . --mark
python3 ../../scripts/build_app.py .
python3 ../../scripts/test_app.py .        # needs Playwright
```

`Demo_Practice.html` is the finished page. `reports/blind-round-1.md` shows what the blind
check caught in the first draft: 4 of 14 questions had cues that gave the answer away
(absolute words in the wrong options, a key longer than the rest). They were rewritten and
passed in round 2.

## Credits

Written by a Penn State student together with Claude (Anthropic). The practice page grew
out of study pages made for the student's own courses. Use it for your own study, and
check anything important against your course materials.
