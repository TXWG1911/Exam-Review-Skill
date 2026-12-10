#!/usr/bin/env python3
"""Automatic checks on bank.json (and notes.json). Step 4 of the workflow.

Usage: python3 scripts/check_bank.py [PROJECT_DIR] [--mark]

Errors (must be fixed; exit code 1):
  - structure: unique ids, known type, answer key consistent with the options
  - every question cites at least one course material: {file, loc, quote}
  - every quote appears word for word on the cited page or slide
  - lecture_only: at least one source is a lecture file
  - no questions about the slides themselves (slide numbers, titles, layout, pictures)
  - no duplicates (same stem, or near-identical stem with the same answer)
  - a hint must not give away the answer; terms must come from scope.json
  - a past-paper original keeps the instructor's key from past.json
  - every note cites at least one source, and its quotes are found too
Warnings: coverage per term (also counted strictly: main term only, matching rows left
out), terms that every question names in its stem, questions with no lecture source,
type mix, answer-position balance, variants that copy the past-paper original, missing
hints or short explanations, project copies of these scripts.

--mark sets status "checked" on every draft/revise question without errors, puts
questions with errors back to "draft", and resets a verified question to "draft" if
anything graded (stem, options, key, rows, tolerance, short-answer points) changed after
verification. Fingerprints made by older versions of the scripts are recognised and
updated instead.
"""
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (BANK, CONFIG, NOTES, PAST, SCOPE, TYPES, VERSION, alnum, answer_text, check_src,  # noqa: E402
                    clean, content_hash, legacy_hashes, load_json, load_sources, project_dir, save_json,
                    stem_text, words)

HERE = os.path.dirname(os.path.abspath(__file__))

# Questions about the slide deck rather than the subject. Strong = error, weak = warning.
META_STRONG = [
    r"\bon (?:the |this )?slide\b", r"\bslide (?:\d+|number|title)", r"\bwhich slide\b",
    r"\b(?:title|heading|layout|colou?r|font|background) of (?:the |this )?(?:slide|page|lecture)\b",
    r"\b(?:image|picture|photo(?:graph)?|graphic|logo|icon|cartoon) (?:on|in|shown)\b",
    r"\bshown (?:above|below|on the slide)\b", r"\bhow many (?:bullet|slides|pages|images)\b",
    r"\bwhat (?:page|slide) \b", r"\bon page \d+\b", r"\bin (?:the )?lecture \d+\b", r"\bin week \d+\b",
]
META_WEAK = [
    r"\bslides?\b", r"\bin class\b", r"\bthe (?:professor|instructor|lecturer|teacher) (?:said|showed|mentioned)\b",
    r"\bthis (?:lecture|week)\b", r"\bthe (?:video|clip) (?:shown|played)\b",
]


def shingles(s):
    w = words(s)
    return {" ".join(w[i:i + 2]) for i in range(len(w) - 1)} or set(w)


def jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def check_structure(q, errs):
    t = q.get("type")
    if t not in TYPES:
        errs.append(f"unknown type '{t}' (use {', '.join(TYPES)})")
        return
    if not str(q.get("q", "")).strip():
        errs.append("empty question stem")
    if t in ("mc", "ma"):
        opts = q.get("opts")
        if not isinstance(opts, list) or len(opts) < 2:
            errs.append("needs a list of at least 2 options")
            return
        norm = [alnum(o) for o in opts]
        if len(set(norm)) < len(norm):
            errs.append("two options are identical")
        a = q.get("a")
        if t == "mc" and not (isinstance(a, int) and 0 <= a < len(opts)):
            errs.append("'a' must be the index of the correct option")
        if t == "ma" and not (isinstance(a, list) and a and all(isinstance(i, int) and 0 <= i < len(opts) for i in a)):
            errs.append("'a' must be a non-empty list of option indices")
    elif t == "tf":
        if not isinstance(q.get("a"), bool):
            errs.append("'a' must be true or false")
    elif t == "dd":
        bl = q.get("blanks")
        if not isinstance(bl, list) or not bl:
            errs.append("matching question needs 'blanks'")
            return
        for i, b in enumerate(bl):
            if not b.get("label") or not isinstance(b.get("opts"), list) or not isinstance(b.get("a"), int) \
                    or not 0 <= b["a"] < len(b["opts"]):
                errs.append(f"blank {i + 1} needs label, opts and a valid 'a'")
    elif t == "sa":
        if not isinstance(q.get("a"), str) or len(q["a"].split()) < 3:
            errs.append("short answer needs a model answer string in 'a'")
        pts = q.get("points")
        if not isinstance(pts, list) or not pts or not all(isinstance(p, str) and p.strip() for p in pts):
            errs.append("short answer needs 'points': a list of the key points a full answer must contain")
        m = q.get("match")
        if m is not None and not (isinstance(m, list) and all(isinstance(g, list) and g and all(isinstance(x, str) and x.strip() for x in g) for g in m)):
            errs.append("'match' (optional) must be a list of keyword groups, each a list of accepted alternatives")
    elif t == "num":
        if not isinstance(q.get("a"), (int, float)) or isinstance(q.get("a"), bool):
            errs.append("'a' must be a number")
        if "tol" in q and not isinstance(q["tol"], (int, float)):
            errs.append("'tol' must be a number")
        if not str(q.get("work", "")).strip():
            errs.append("numerical question needs 'work': the worked solution with units, so the key can be checked")


def main():
    project_dir(sys.argv)
    mark = "--mark" in sys.argv
    cfg = load_json(CONFIG)
    scope = load_json(SCOPE)
    bank = load_json(BANK)
    notes = load_json(NOTES, [])
    past = {p["id"]: p for p in load_json(PAST, [])}
    sources = load_sources()

    terms = [t for g in scope.get("groups", []) for t in g.get("terms", [])]
    term_set, theme_set = set(terms), set(scope.get("themes", []))
    lecture_only = bool((cfg.get("scope") or {}).get("lecture_only"))
    min_per_term = int(cfg.get("min_questions_per_term", 0) or 0)

    E, W = defaultdict(list), defaultdict(list)
    no_lecture = {}
    ids = Counter(q.get("id") for q in bank)
    for qid, n in ids.items():
        if not qid:
            E["(no id)"].append(f"{n} question(s) without an id")
        elif n > 1:
            E[qid].append(f"id used {n} times")

    for q in bank:
        qid = q.get("id") or "(no id)"
        errs, warns = E[qid], W[qid]
        check_structure(q, errs)

        # sources and verbatim quotes
        srcs = q.get("src")
        if not isinstance(srcs, list) or not srcs:
            errs.append("no source: cite at least one {file, loc, quote} from the course materials")
            srcs = []
        kinds = []
        for s in srcs:
            ok, msg, key = check_src(sources, s)
            if key:
                kinds.append(sources[key].get("kind"))
            if not ok:
                errs.append(f"source {s.get('file', '?')} {s.get('loc', '')}: {msg}")
        if lecture_only and srcs and "lecture" not in kinds:
            errs.append("lecture_only is on, but no source is a lecture file")
        if srcs and "lecture" not in kinds:
            no_lecture[qid] = sorted({k for k in kinds if k})

        # questions about the slides rather than the subject
        txt = clean(stem_text(q)) + " " + " ".join(clean(o) for o in q.get("opts") or [])
        for pat in META_STRONG:
            m = re.search(pat, txt, re.I)
            if m:
                errs.append(f"asks about the materials themselves ('{m.group(0)}'); test the knowledge instead")
                break
        else:
            for pat in META_WEAK:
                m = re.search(pat, txt, re.I)
                if m:
                    warns.append(f"mentions '{m.group(0)}': make sure it tests knowledge, not what a slide showed")
                    break

        # terms, hint, explanation
        for t in q.get("terms", []):
            if t not in term_set:
                errs.append(f"term '{t}' is not in scope.json")
        for t in q.get("themes", []):
            if t not in theme_set:
                warns.append(f"theme '{t}' is not in scope.json")
        hint = q.get("hint", "")
        ans = answer_text(q)
        if hint and q.get("type") in ("mc", "ma", "dd") and len(alnum(ans)) >= 12:
            parts = ans.split(" | ")
            if any(len(alnum(p)) >= 12 and alnum(p) in alnum(hint) for p in parts):
                errs.append("the hint contains the answer; make it a nudge, not the answer")
        if not hint and q.get("origin") != "past":
            warns.append("no hint")
        if len(words(q.get("exp", ""))) < 15:
            warns.append("explanation is missing or very short")
        if q.get("type") in ("mc", "ma") and re.search(r"\b(?:options?|answers?|choices?) \(?[A-H]\)?\b(?! (?:and|or) [a-z])|\([A-H]\)", clean(q.get("exp", ""))):
            warns.append("the explanation names options by letter; name them by content, so reordering options cannot break it")
        if q.get("origin") in ("past", "variant") and q.get("of") and q["of"] not in past:
            errs.append(f"'of' points to '{q['of']}', which is not in past.json")
        if q.get("origin") == "past" and q.get("of") in past:
            p = past[q["of"]]
            if p.get("a") is None:
                errs.append("the instructor's key in past.json could not be read; ask the student before using this question")
            elif p.get("type") != q.get("type") or alnum(answer_text(p)) != alnum(answer_text(q)):
                errs.append(f"key differs from the instructor's key in past.json ({answer_text(p)!r}); a past-paper original keeps the instructor's key")

    # duplicates
    sh = [(q.get("id"), shingles(stem_text(q)), alnum(stem_text(q)), alnum(answer_text(q)), q) for q in bank]
    seen = {}
    for qid, s, norm, ans, q in sh:
        if norm in seen and norm:
            E[qid].append(f"duplicate of {seen[norm]} (same question text)")
        else:
            seen[norm] = qid
    for i in range(len(sh)):
        for j in range(i + 1, len(sh)):
            a, b = sh[i], sh[j]
            if a[2] == b[2]:
                continue
            sim = jaccard(a[1], b[1])
            if sim >= 0.8 and a[3] == b[3]:
                E[b[0]].append(f"near-duplicate of {a[0]} ({sim:.0%} same wording, same answer)")
            elif sim >= 0.7:
                W[b[0]].append(f"very similar to {a[0]} ({sim:.0%}); keep only if it tests something different")
    for q in bank:
        if q.get("origin") == "variant" and q.get("of") in past:
            sim = jaccard(shingles(stem_text(q)), shingles(stem_text(past[q["of"]])))
            if sim >= 0.7:
                W[q["id"]].append(f"copies its past-paper original ({sim:.0%}); a variant should test the same idea differently")

    # notes: same source rule
    NE = defaultdict(list)
    for n in notes:
        if not isinstance(n.get("src"), list) or not n["src"]:
            NE[n.get("id", n.get("title", "?"))].append("no source: every note cites at least one {file, loc, quote}")
        for s in n.get("src", []) or []:
            ok, msg, _ = check_src(sources, s)
            if not ok:
                NE[n.get("id", n.get("title", "?"))].append(f"source {s.get('file', '?')} {s.get('loc', '')}: {msg}")
        for t in n.get("terms", []):
            if t not in term_set:
                NE[n.get("id", "?")].append(f"term '{t}' is not in scope.json")

    # bank-level warnings
    general = []
    live = [q for q in bank if q.get("status") != "rejected"]
    per_term = Counter(t for q in live for t in q.get("terms", []))
    thin = [f"{t} ({per_term.get(t, 0)})" for t in terms if per_term.get(t, 0) < min_per_term]
    if thin:
        general.append(f"{len(thin)} term(s) below {min_per_term} questions: " + "; ".join(thin[:12]) + (" ..." if len(thin) > 12 else ""))
    main_term = Counter(q["terms"][0] for q in live if q.get("terms") and q.get("type") != "dd")
    lean = [f"{t} ({main_term.get(t, 0)} of {per_term[t]})" for t in terms
            if per_term.get(t, 0) >= min_per_term and main_term.get(t, 0) < min_per_term]
    if lean:
        general.append(f"{len(lean)} term(s) reach {min_per_term} only by counting matching rows or questions mainly "
                       "about another term (main-term questions of all): " + "; ".join(lean[:12]) + (" ..." if len(lean) > 12 else ""))

    def name(t):
        return alnum(re.split(r"\s*[(,:\u2014\u2013]|\s-\s", t)[0])
    cued = [t for t in terms if name(t) and any(t in q.get("terms", []) and q.get("type") != "dd" for q in live)
            and all(name(t) in alnum(stem_text(q)) for q in live if t in q.get("terms", []) and q.get("type") != "dd")]
    if cued:
        general.append(f"{len(cued)} term(s) are named in the stem of every question on them, so the student never has to "
                       "recognise them from a description or scenario: " + "; ".join(cued[:12]) + (" ..." if len(cued) > 12 else ""))
    if no_lecture and not lecture_only:
        by_kind = Counter("+".join(v) or "?" for v in no_lecture.values())
        general.append(f"{len(no_lecture)} question(s) cite no lecture file ("
                       + ", ".join(f"{n} {k}" for k, n in by_kind.most_common()) + "). If the instructor examines only "
                       "lecture content, check these are on review-guide terms or set lecture_only; the page tags them "
                       "'No lecture source'.")
    mix = cfg.get("question_types") or {}
    if mix and live:
        have = Counter(q.get("type") for q in live)
        tot = sum(mix.values()) or 1
        off = [f"{t} {100 * have.get(t, 0) / len(live):.0f}% (target {100 * v / tot:.0f}%)" for t, v in mix.items()
               if abs(100 * have.get(t, 0) / len(live) - 100 * v / tot) > 10]
        if off:
            general.append("type mix differs from the settings: " + ", ".join(off))
    mcs = [q["a"] for q in live if q.get("type") == "mc" and isinstance(q.get("a"), int) and q.get("origin") != "past"]
    if len(mcs) >= 8:
        pos = Counter(mcs)
        top, n = pos.most_common(1)[0]
        if n / len(mcs) > (0.4 if len(mcs) >= 20 else 0.5):
            general.append(f"{n / len(mcs):.0%} of multiple-choice answers are option {'ABCDEFGH'[top]}; spread the keys")

    # project copies of the scripts drift from the skill: say so
    mine = {f: open(os.path.join(HERE, f), "rb").read() for f in os.listdir(HERE) if f.endswith(".py")}
    drift = []
    for dirpath, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "blind")]
        for f in files:
            if f in mine and os.path.abspath(os.path.join(dirpath, f)) != os.path.join(HERE, f):
                if open(os.path.join(dirpath, f), "rb").read() != mine[f]:
                    drift.append(os.path.join(dirpath, f))
    if drift:
        general.append(f"{len(drift)} project cop{'y' if len(drift) == 1 else 'ies'} of the skill's scripts differ from them ("
                       + ", ".join(sorted(drift)[:6]) + "); run the skill's scripts and carry any fix back into the skill")

    # report
    n_err = sum(len(v) for v in E.values()) + sum(len(v) for v in NE.values())
    n_warn = sum(len(v) for v in W.values())
    bad = {k for k, v in E.items() if v}
    print(f"Checked {len(bank)} question(s) and {len(notes)} note(s) against {len(sources)} source file(s). (scripts {VERSION})")
    for qid in sorted(bad):
        for m in E[qid]:
            print(f"  ERROR {qid}: {m}")
    for nid, v in NE.items():
        for m in v:
            print(f"  ERROR note {nid}: {m}")
    for qid in sorted(W):
        for m in W[qid]:
            print(f"  warn  {qid}: {m}")
    for m in general:
        print(f"  warn  bank: {m}")
    print(f"{n_err} error(s), {n_warn + len(general)} warning(s). {len(bank) - len(bad)} question(s) pass.")

    os.makedirs("reports", exist_ok=True)
    save_json(os.path.join("reports", "check.json"), {
        "scripts": VERSION, "errors": {k: v for k, v in E.items() if v}, "note_errors": dict(NE),
        "warnings": {k: v for k, v in W.items() if v}, "bank_warnings": general})

    if mark:
        changed = Counter()
        for q in bank:
            qid, st = q.get("id"), q.get("status", "draft")
            if st == "verified" and q.get("hash") != content_hash(q):
                if q.get("hash") and q["hash"] in legacy_hashes(q):
                    q["hash"] = content_hash(q)
                    changed["verified fingerprint updated from an older script version"] += 1
                else:
                    q["status"] = st = "draft"
                    changed["verified -> draft (" + ("edited after verification" if q.get("hash") else "no fingerprint") + ")"] += 1
            if qid in bad and st in ("checked", "verified"):
                q["status"] = "draft"
                changed[f"{st} -> draft (has errors)"] += 1
            elif qid not in bad and st in ("draft", "revise"):
                q["status"] = "checked"
                changed[f"{st} -> checked"] += 1
            q.setdefault("revisions", 0)
        save_json(BANK, bank)
        print("Marked: " + (", ".join(f"{v} {k}" for k, v in changed.items()) or "no changes"))
    sys.exit(1 if n_err else 0)


if __name__ == "__main__":
    main()
