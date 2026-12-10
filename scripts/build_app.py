#!/usr/bin/env python3
"""Step 6: build the offline practice page from the verified bank and the notes.

Usage: python3 scripts/build_app.py [PROJECT_DIR] [--preview] [--out FILE]

Only verified questions go in (plus past-paper originals that passed the automatic
checks). The build stops, instead of quietly leaving questions out, when a verified
question has no fingerprint or was edited after verification, when its last blind
check has no usable evidence, or when a past-paper original no longer has the
instructor's key. --preview also includes "checked" questions and shows a banner.

Writes reports/release.md: for every review-guide term, how many questions were
intended, are on the page, are still pending, and were removed. Terms with no
questions stay on the page, marked as such, so nothing disappears silently.
If the project folder has its own app_template.html (a patched copy made in step 7),
that one is used instead of the skill's.
"""
import json
import os
import re
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (BANK, CACHE, CONFIG, NOTES, PAST, REJECTED, SCOPE, VERSION, alnum, answer_text, content_hash,  # noqa: E402
                    die, legacy_hashes, load_json, load_sources, project_dir, resolve_file)

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "assets", "app_template.html")
PUBLIC = ("id", "type", "q", "opts", "a", "blanks", "tol", "unit", "hint", "exp", "know", "terms", "themes",
          "src", "origin", "of", "past", "points", "work")


def main():
    project_dir(sys.argv)
    preview = "--preview" in sys.argv
    cfg, scope, bank = load_json(CONFIG), load_json(SCOPE), load_json(BANK)
    notes = load_json(NOTES, [])
    ok_status = {"verified", "checked"} if preview else {"verified"}
    past = {p["id"]: p for p in load_json(PAST, [])}
    sources = load_sources() if os.path.exists(os.path.join(CACHE, "index.json")) else {}
    qs, problems = [], []
    for q in bank:
        st, qid = q.get("status"), q.get("id")
        if q.get("origin") == "past" and st in ("checked", "verified"):
            p = past.get(q.get("of"))
            if not p or p.get("a") is None or alnum(answer_text(p)) != alnum(answer_text(q)):
                problems.append(f"{qid}: past-paper original whose key is not the instructor's key in past.json")
                continue
        elif st not in ok_status:
            continue
        elif st == "verified":
            if q.get("hash") != content_hash(q):
                problems.append(f"{qid}: " + ("fingerprint from an older script version; run check_bank.py --mark"
                                              if q.get("hash") in legacy_hashes(q) else
                                              "edited after verification" if q.get("hash") else "verified without a fingerprint"))
                continue
            last = (q.get("blind") or [{}])[-1]
            if q.get("blind") and not last.get("evidence_checked"):
                problems.append(f"{qid}: its last blind check has no evidence that was found in the materials")
                continue
        out = {k: q[k] for k in PUBLIC if k in q}
        kinds = {sources[k]["kind"] for k in (resolve_file(sources, s.get("file", "")) for s in q.get("src", [])) if k}
        if sources and kinds and "lecture" not in kinds:
            out["rd"] = 1  # no lecture source: the page tags it "from the readings"
        qs.append(out)
    if problems:
        die(f"{len(problems)} question(s) cannot go on the page:\n  " + "\n  ".join(problems[:20])
            + ("\n  ..." if len(problems) > 20 else "")
            + "\nRun check_bank.py --mark, then the blind check for these (or fix past.json).")
    if not qs:
        die("no verified questions to build. Finish steps 4 and 5 first (or use --preview).")

    # release counts per term: nothing leaves the page silently
    rejected = load_json(REJECTED, [])
    minimum = int(cfg.get("min_questions_per_term", 0) or 0)
    on_page = {q["id"] for q in qs}
    rows, empty = [], []
    for g in scope.get("groups", []):
        for t in g.get("terms", []):
            inc = sum(1 for q in qs if t in q.get("terms", []))
            pend = sum(1 for q in bank if t in q.get("terms", []) and q.get("id") not in on_page and q.get("status") != "rejected")
            rem = sum(1 for q in rejected if t in q.get("terms", []))
            rows.append(f"| {g['name']} | {t} | {minimum} | {inc} | {pend} | {rem} |")
            if not inc:
                empty.append(t)
    os.makedirs("reports", exist_ok=True)
    with open(os.path.join("reports", "release.md"), "w", encoding="utf-8") as f:
        f.write(f"# Release {date.today().isoformat()}{' (preview)' if preview else ''}\n\n"
                f"{len(qs)} questions on the page; {sum(1 for q in bank if q.get('id') not in on_page and q.get('status') != 'rejected')} "
                f"pending (not yet verified); {len(rejected)} removed by the blind check. Scripts {VERSION}.\n\n"
                "| Group | Term | Intended (minimum) | On the page | Pending | Removed |\n| --- | --- | --- | --- | --- | --- |\n"
                + "\n".join(rows) + "\n")

    groups = [{"name": g["name"], "terms": list(g.get("terms", []))} for g in scope.get("groups", [])]
    groups = [g for g in groups if g["terms"]]
    themes = [t for t in scope.get("themes", []) if any(t in q.get("themes", []) for q in qs)]
    files = sorted({s["file"] for q in qs for s in q.get("src", [])} | {s["file"] for n in notes for s in n.get("src", [])})
    data = {
        "meta": {"course": cfg.get("course", ""), "exam": cfg.get("exam", "Exam"), "exam_date": cfg.get("exam_date"),
                 "exam_time": cfg.get("exam_time") or "09:00", "scripts": VERSION,
                 "built": date.today().isoformat(), "preview": preview, "lang": cfg.get("language", "en-GB"),
                 "lecture_only": bool((cfg.get("scope") or {}).get("lecture_only")), "sources": files,
                 "about": cfg.get("about", "")},
        "mock": {"questions": (cfg.get("mock_exam") or {}).get("questions", 40),
                 "minutes": (cfg.get("mock_exam") or {}).get("minutes"),
                 "mix": cfg.get("question_types") or {}},
        "groups": groups, "themes": themes, "questions": qs,
        "notes": [{k: n[k] for k in ("id", "title", "terms", "body", "src") if k in n} for n in notes],
    }
    template = TEMPLATE
    if os.path.exists("app_template.html"):
        template = "app_template.html"
        print("Using the project's own app_template.html (a patched copy of the skill's template).")
    with open(template, encoding="utf-8") as f:
        html = f.read()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    if "/*__EXAM_DATA__*/" not in html:
        die("template placeholder missing")
    title = f"{cfg.get('course', '')} {cfg.get('exam', '')} · Practice".strip()
    html = html.replace("/*__EXAM_DATA__*/", "window.EXAM = " + payload + ";", 1)
    html = html.replace("<title>Exam practice</title>", f"<title>{title.replace('<', '')}</title>", 1)
    out = cfg.get("output") or re.sub(r"[^A-Za-z0-9]+", "_", f"{cfg.get('course', '')}_{cfg.get('exam', '')}").strip("_") + "_Practice.html"
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Built {out}: {len(qs)} question(s), {len(notes)} note(s), {len(groups)} group(s)"
          + (" [PREVIEW: includes unverified questions]" if preview else "") + ". Counts per term: reports/release.md")
    if empty:
        print(f"WARNING: {len(empty)} review-guide term(s) have no question on the page (shown there as 'no questions yet'): "
              + "; ".join(empty[:10]) + (" ..." if len(empty) > 10 else ""))


if __name__ == "__main__":
    main()
