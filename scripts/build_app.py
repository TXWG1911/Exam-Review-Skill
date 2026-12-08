#!/usr/bin/env python3
"""Step 6: build the offline practice page from the verified bank and the notes.

Usage: python3 scripts/build_app.py [PROJECT_DIR] [--preview] [--out FILE]

Only verified questions go in (plus past-paper originals that passed the automatic
checks). A verified question edited after verification is refused until it is
checked again. --preview also includes "checked" questions and shows a banner.
If the project folder has its own app_template.html (a patched copy made in step 7),
that one is used instead of the skill's.
"""
import json
import os
import re
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BANK, CONFIG, NOTES, SCOPE, content_hash, die, load_json, project_dir  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "assets", "app_template.html")
PUBLIC = ("id", "type", "q", "opts", "a", "blanks", "tol", "unit", "hint", "exp", "know", "terms", "themes",
          "src", "origin", "of", "past")


def main():
    project_dir(sys.argv)
    preview = "--preview" in sys.argv
    cfg, scope, bank = load_json(CONFIG), load_json(SCOPE), load_json(BANK)
    notes = load_json(NOTES, [])
    ok_status = {"verified", "checked"} if preview else {"verified"}
    qs, stale = [], []
    for q in bank:
        st = q.get("status")
        if q.get("origin") == "past" and st in ("checked", "verified"):
            pass
        elif st not in ok_status:
            continue
        if st == "verified" and q.get("hash") and q["hash"] != content_hash(q):
            stale.append(q["id"])
            continue
        qs.append({k: q[k] for k in PUBLIC if k in q})
    if stale:
        die(f"{len(stale)} verified question(s) were edited after verification (e.g. {', '.join(stale[:5])}). "
            "Run check_bank.py --mark and the blind check again.")
    if not qs:
        die("no verified questions to build. Finish steps 4 and 5 first (or use --preview).")

    used = {t for q in qs for t in q.get("terms", [])}
    groups = [{"name": g["name"], "terms": [t for t in g.get("terms", []) if t in used]} for g in scope.get("groups", [])]
    groups = [g for g in groups if g["terms"]]
    themes = [t for t in scope.get("themes", []) if any(t in q.get("themes", []) for q in qs)]
    files = sorted({s["file"] for q in qs for s in q.get("src", [])} | {s["file"] for n in notes for s in n.get("src", [])})
    data = {
        "meta": {"course": cfg.get("course", ""), "exam": cfg.get("exam", "Exam"), "exam_date": cfg.get("exam_date"),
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
          + (" [PREVIEW: includes unverified questions]" if preview else ""))


if __name__ == "__main__":
    main()
