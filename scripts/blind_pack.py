#!/usr/bin/env python3
"""Step 5a: pack checked questions for the blind check, with every answer hidden.

Usage: python3 scripts/blind_pack.py [PROJECT_DIR] [--batch 25]

Takes every question with status "checked" (past-paper originals are skipped: their
key comes from the instructor). Writes blind/round-N/batch-XX.json containing only
what a student would see: stem, options or rows, and type. No key, hint,
explanation or source. The solver reads the materials in .cache/sources/text/.
"""
import glob
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BANK, CACHE, load_json, project_dir, save_json  # noqa: E402


def visible(q):
    v = {"id": q["id"], "type": q["type"], "q": q["q"]}
    if q["type"] in ("mc", "ma"):
        v["opts"] = q["opts"]
    if q["type"] == "dd":
        v["rows"] = [{"label": b["label"], "opts": b["opts"]} for b in q["blanks"]]
    if q["type"] == "num" and q.get("unit"):
        v["unit"] = q["unit"]
    return v


def main():
    project_dir(sys.argv)
    size = 25
    if "--batch" in sys.argv:
        size = int(sys.argv[sys.argv.index("--batch") + 1])
    bank = load_json(BANK)
    todo = [q for q in bank if q.get("status") == "checked" and q.get("origin") != "past"]
    if not todo:
        print("Nothing to check: no questions with status 'checked'. Run check_bank.py --mark first.")
        return
    done = [int(p.rsplit("-", 1)[1]) for p in glob.glob(os.path.join("blind", "round-*")) if p.rsplit("-", 1)[1].isdigit()]
    rnd = max(done, default=0) + 1
    out = os.path.join("blind", f"round-{rnd}")
    os.makedirs(out, exist_ok=True)
    random.seed(rnd)
    random.shuffle(todo)
    idx = load_json(os.path.join(CACHE, "index.json"), {"files": {}})["files"]
    texts = [{"file": rel, "text": os.path.join(CACHE, "text", meta["cache"][:-5] + ".txt").replace("\\", "/")}
             for rel, meta in sorted(idx.items())]
    batches = [todo[i:i + size] for i in range(0, len(todo), size)]
    for i, b in enumerate(batches, 1):
        save_json(os.path.join(out, f"batch-{i:02d}.json"), {
            "round": rnd, "batch": i,
            "answers_file": os.path.join(out, f"answers-{i:02d}.json").replace("\\", "/"),
            "materials": texts,
            "questions": [visible(q) for q in b],
        })
    print(f"Round {rnd}: {len(todo)} question(s) in {len(batches)} batch(es) under {out}/")
    for i in range(1, len(batches) + 1):
        print(f"  {out}/batch-{i:02d}.json -> {out}/answers-{i:02d}.json")
    print("Give each batch to a separate agent with references/blind-solver.md; then run blind_merge.py.")


if __name__ == "__main__":
    main()
