# File formats

All files live in the project folder next to `exam_config.json`. Paths inside them are
relative to that folder and use forward slashes.

## scope.json (written in step 1 from the review guide)

```json
{
  "groups": [
    {"name": "Electoral systems", "terms": ["District magnitude", "Duverger's law"]}
  ],
  "themes": ["Why do party systems change?"]
}
```

- One term per item on the review guide, in the guide's own wording and order.
- `themes`: broad questions the guide asks across several terms. Optional.
- Every `terms` value in bank.json and notes.json must match a term here exactly.

## past.json (step 2)

Every question from the past papers, transcribed in full, whether answered right or wrong:

```json
[
  {"id": "past-q3-04", "paper": "past/Quiz3.jpg", "loc": "Q4", "type": "mc",
   "q": "…", "opts": ["…", "…", "…", "…"], "a": 2,
   "my_answer": 0, "correct": false, "terms": ["District magnitude"]}
]
```

- `a`: the instructor's key, read from the marks on the paper. `my_answer`: what the
  student chose. If the key cannot be read, set `"a": null` and list it for the student.
- Questions with `"correct": false` are the student's mistakes. They go into the bank
  (step 2) together with new variants.

## bank.json (steps 2–5)

A list of questions. Common fields:

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique, stable, short: `term-abbrev-NN` |
| `type` | yes | `mc`, `ma`, `tf`, `dd`, `num` or `sa` |
| `q` | yes | The stem. Self-contained: answerable without seeing the options for mc |
| `terms` | yes* | Review-guide terms it tests (first = main term). *Theme-only questions may use `themes` instead |
| `themes` | no | Themes from scope.json |
| `hint` | yes for new questions | A nudge towards the reasoning; never the answer |
| `exp` | yes | Why the key is right and why each tempting option is wrong. Name options by content, not by letter |
| `know` | no | Background worth knowing: a definition, a date, the author's argument, a link to another term |
| `src` | yes | At least one `{"file", "loc", "quote"}` (below) |
| `origin` | yes | `new`, `past` (a past-paper question the student got wrong) or `variant` (new question on the same idea as a past mistake) |
| `of` | for past/variant | The `id` in past.json it comes from |
| `past` | for past | `{"paper": "...", "loc": "Q4"}`, shown in the app |
| `status` | yes | `draft` → `checked` → `verified`; `revise`; scripts set it, writers set only `draft` |
| `revisions` | scripts | How many times the blind check sent it back (max 2) |
| `hash` | scripts | Fingerprint of everything graded (stem, options, key, rows, `tol`, `unit`, `points`, `match`), set at verification. Hints, explanations, sources and tags are not in it |
| `blind` | scripts | One record per decided blind round: the solver's answer (in the bank's option order), flags, confidence, `evidence` `{file, loc, quote}` with `evidence_checked`, `rival` (its strongest wrong option and why), `grade` for short answers, `note` |
| `blind_hold` | scripts | Why the last reply was not counted (no evidence, unknown flag, no clear answer, edited after packing, awaiting the grader). Cleared when the question is decided |

Answer fields by type:

| type | fields | `a` |
| --- | --- | --- |
| `mc` | `opts` (3–5) | index of the key, from 0 |
| `ma` | `opts` | list of indices |
| `tf` | — | `true` or `false` |
| `dd` | `blanks`: `[{"label", "opts", "a"}]` | per row, inside `blanks` |
| `num` | `work` (worked solution with units), `tol` (optional), `unit` (optional) | the number |
| `sa` | `points`: the key points a full answer must contain, one idea each; `match` (optional, information only): keyword groups | the model answer, as a string |

### Sources

```json
"src": [{"file": "materials/lectures/Week5.pdf", "loc": "p.12",
         "quote": "Exact words copied from that page, at least four of them."}]
```

- `file`: as listed by `extract_sources.py` (the basename is enough if it is unique).
- `loc`: `p.N` for PDFs, `slide N` for PPTX, `ch N` for EPUB, `all` for files with no
  pages (docx, md, txt, html). Ranges such as `pp.3-4` work.
- `quote`: copied word for word. Use `...` to skip words. No `[editorial]` brackets of
  your own; brackets the source itself prints (a slide quoting "[A]ll real democracy")
  are fine. Keep it under about 40 words. Case, accents, punctuation, spacing and line
  breaks are ignored when matching; words and their order are not. Letters of every
  script count (in Chinese, Japanese and Korean each character counts as a word).
- With `lecture_only` on, at least one source per question must be a `lecture` file.

## notes.json (step 3)

```json
[{"id": "n-elec", "title": "Electoral systems", "terms": ["District magnitude"],
  "body": "Short paragraphs. **bold**, *italic*, lines starting with - for bullets, ### for subheadings.",
  "src": [{"file": "...", "loc": "...", "quote": "..."}]}]
```

Every note cites at least one source the same way; the check verifies them too.

## Files the scripts write

- `.cache/sources/`: extracted text (`index.json`, one JSON per file, `text/*.txt`). EPUB
  chapters (`ch N`) follow the book's reading order (its spine).
- `reports/check.json`, `reports/blind-round-N.md`, `reports/release.md`, `reports/app-test.md`.
- `blind/round-N/map.json`: the neutral ids, option orders and fingerprints of a round,
  and where its workspace is; copies of the solver's `answers-XX.json` and the grader's
  `grades.json`. The workspace itself (outside the project) holds no keys.
- `rejected.json`: questions removed after two failed revisions, with the reason.
