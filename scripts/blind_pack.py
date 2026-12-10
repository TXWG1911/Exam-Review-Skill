#!/usr/bin/env python3
"""Step 5a: pack checked questions for the blind check, with every answer hidden.

Usage: python3 scripts/blind_pack.py [PROJECT_DIR] [--batch 25] [--stage DIR]

Takes every question with status "checked" (past-paper originals are skipped: their
key comes from the instructor) and stages them in a workspace OUTSIDE the project
folder, so the solver has no path to bank.json, notes or keys:

  <stage>/SOLVER.md          the solver's instructions
  <stage>/materials.json     the course files the solver may read, and their text copies
  <stage>/materials/*.txt    plain-text copies of those files (page/slide markers kept)
  <stage>/batch-XX.json      questions with neutral ids (B01-07) and shuffled options

The key to the neutral ids and option orders, and each question's fingerprint at
packing time, stay in the project: blind/round-N/map.json. The stage defaults to a new
folder in the system's temporary directory; --stage chooses another (never inside the
project).
"""
import glob
import os
import random
import re
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BANK, CACHE, content_hash, die, load_json, project_dir, save_json  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "..", "references")


def visible(q, nid, rng):
    """What a student would see, with options in a fresh random order. Returns the view
    and the permutation needed to map the solver's answer back (perm[new] = original)."""
    v = {"id": nid, "type": q["type"], "q": q["q"]}
    m = {}
    if q["type"] in ("mc", "ma"):
        perm = list(range(len(q["opts"])))
        rng.shuffle(perm)
        v["opts"] = [q["opts"][i] for i in perm]
        m["perm"] = perm
    if q["type"] == "dd":
        rows, perms = [], []
        shared = all(b["opts"] == q["blanks"][0]["opts"] for b in q["blanks"])
        base = list(range(len(q["blanks"][0]["opts"])))
        rng.shuffle(base)
        for b in q["blanks"]:
            perm = list(base) if shared else rng.sample(range(len(b["opts"])), len(b["opts"]))
            rows.append({"label": b["label"], "opts": [b["opts"][i] for i in perm]})
            perms.append(perm)
        v["rows"] = rows
        m["row_perms"] = perms
    if q["type"] == "num" and q.get("unit"):
        v["unit"] = q["unit"]
    return v, m


def safe_name(rel):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", rel.replace("\\", "/").split("/")[-1]) or "file"


def main():
    root = project_dir(sys.argv)
    size = int(sys.argv[sys.argv.index("--batch") + 1]) if "--batch" in sys.argv else 25
    bank = load_json(BANK)
    todo = [q for q in bank if q.get("status") == "checked" and q.get("origin") != "past"]
    if not todo:
        print("Nothing to check: no questions with status 'checked'. Run check_bank.py --mark first.")
        return
    done = [int(p.rsplit("-", 1)[1]) for p in glob.glob(os.path.join("blind", "round-*")) if p.rsplit("-", 1)[1].isdigit()]
    rnd = max(done, default=0) + 1
    rec = os.path.join("blind", f"round-{rnd}")

    if "--stage" in sys.argv:
        stage = os.path.abspath(sys.argv[sys.argv.index("--stage") + 1])
        if os.path.commonpath([stage, root]) == root:
            die("the stage must be outside the project folder, so the solver has no path to the keys.")
        if os.path.exists(stage) and os.listdir(stage):
            die(f"{stage} is not empty; choose a new folder.")
        os.makedirs(stage, exist_ok=True)
    else:
        stage = tempfile.mkdtemp(prefix=f"blind-r{rnd}-")

    # allowed reading: the extracted text of every course material, under neutral file names
    idx = load_json(os.path.join(CACHE, "index.json"), {"files": {}})["files"]
    os.makedirs(os.path.join(stage, "materials"), exist_ok=True)
    mats, used = [], set()
    for rel, meta in sorted(idx.items()):
        src = os.path.join(CACHE, "text", meta["cache"][:-5] + ".txt")
        name = safe_name(rel)
        while name in used:
            name = "_" + name
        used.add(name)
        shutil.copyfile(src, os.path.join(stage, "materials", name + ("" if name.endswith(".txt") else ".txt")))
        mats.append({"file": rel.replace("\\", "/"), "text": "materials/" + name + ("" if name.endswith(".txt") else ".txt")})
    save_json(os.path.join(stage, "materials.json"), mats)
    shutil.copyfile(os.path.join(REF, "blind-solver.md"), os.path.join(stage, "SOLVER.md"))

    rng = random.Random()  # options are reshuffled every round
    rng.shuffle(todo)
    batches = [todo[i:i + size] for i in range(0, len(todo), size)]
    items = {}
    for bi, b in enumerate(batches, 1):
        views = []
        for qi, q in enumerate(b, 1):
            nid = f"B{bi:02d}-{qi:02d}"
            v, m = visible(q, nid, rng)
            views.append(v)
            items[nid] = dict(m, id=q["id"], hash=content_hash(q), batch=bi)
        save_json(os.path.join(stage, f"batch-{bi:02d}.json"), {
            "round": rnd, "batch": bi, "answers_file": f"answers-{bi:02d}.json", "questions": views})
    save_json(os.path.join(rec, "map.json"), {"round": rnd, "stage": stage, "batches": len(batches), "items": items})

    print(f"Round {rnd}: {len(todo)} question(s) in {len(batches)} batch(es), staged in {stage}")
    print("Give each batch to a separate agent with a fresh context, in parallel, with this message:")
    print(f'  "Your workspace is {stage}. Read SOLVER.md there and follow it for batch-XX.json.\n'
          f'   Open only files inside that folder; write your answers to answers-XX.json in it."')
    print("Then run blind_merge.py. The key to the neutral ids stays in " + os.path.join(rec, "map.json") + ".")


if __name__ == "__main__":
    main()
