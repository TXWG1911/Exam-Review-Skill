#!/usr/bin/env python3
"""Step 5b: compare the blind solver's answers with the keys and update bank.json.

Usage: python3 scripts/blind_merge.py [PROJECT_DIR] [--round N]

A question passes when the solver's answer equals the key and it raised none of the
flags ambiguous / unsupported / meta / flawed. Passing questions become "verified".
A failing question goes to "revise" with the reasons; a question that has already
been revised twice is removed from bank.json and stored in rejected.json.
Writes reports/blind-round-N.md, the list of questions to revise and why.
"""
import glob
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BANK, REJECTED, check_src, content_hash, load_json, load_sources, project_dir, save_json  # noqa: E402

MAX_REVISIONS = 2
BLOCKING = {"ambiguous", "unsupported", "meta", "flawed"}


def same(q, ans):
    t = q["type"]
    try:
        if ans is None:
            return False
        if t == "mc":
            return int(ans) == q["a"]
        if t == "tf":
            if isinstance(ans, str):
                ans = ans.strip().lower() in ("true", "t", "yes")
            return bool(ans) == q["a"]
        if t == "ma":
            return sorted(int(x) for x in ans) == sorted(q["a"])
        if t == "dd":
            return [int(x) for x in ans] == [b["a"] for b in q["blanks"]]
        if t == "num":
            return abs(float(ans) - float(q["a"])) <= float(q.get("tol", 0)) + 1e-9
    except (TypeError, ValueError):
        return False
    return False


def show(q, ans):
    letters = "ABCDEFGHIJ"
    try:
        if q["type"] == "mc":
            return letters[int(ans)]
        if q["type"] == "ma":
            return ", ".join(letters[int(i)] for i in ans)
        if q["type"] == "dd":
            return ", ".join(f"row {i + 1}: {letters[int(x)]}" for i, x in enumerate(ans))
    except (TypeError, ValueError, IndexError):
        pass
    return str(ans)


def key_of(q):
    return show(q, q["a"]) if q["type"] != "dd" else show(q, [b["a"] for b in q["blanks"]])


def main():
    project_dir(sys.argv)
    rounds = sorted(int(p.rsplit("-", 1)[1]) for p in glob.glob(os.path.join("blind", "round-*")) if p.rsplit("-", 1)[1].isdigit())
    if not rounds:
        print("No blind rounds found. Run blind_pack.py first.")
        sys.exit(2)
    rnd = int(sys.argv[sys.argv.index("--round") + 1]) if "--round" in sys.argv else rounds[-1]
    folder = os.path.join("blind", f"round-{rnd}")
    packed = {}
    for b in sorted(glob.glob(os.path.join(folder, "batch-*.json"))):
        for q in load_json(b)["questions"]:
            packed[q["id"]] = b
    answers = {}
    for a in sorted(glob.glob(os.path.join(folder, "answers-*.json"))):
        data = load_json(a)
        for row in (data.get("answers") if isinstance(data, dict) else data):
            answers[row.get("id")] = row
    missing = [i for i in packed if i not in answers]
    if missing:
        print(f"{len(missing)} packed question(s) have no answer yet (e.g. {', '.join(missing[:5])}). "
              "Finish those batches, or re-run with the answers you have; unanswered ones stay 'checked'.")

    sources = load_sources()
    bank = load_json(BANK)
    rejected = load_json(REJECTED, [])
    keep, passed, revise, dropped, lines = [], 0, [], [], []
    for q in bank:
        r = answers.get(q.get("id"))
        if not r or q.get("id") not in packed or q.get("status") != "checked":
            keep.append(q)
            continue
        flags = sorted(set(r.get("flags") or []) & BLOCKING)
        ok = same(q, r.get("answer")) and not flags
        ev = r.get("evidence") or {}
        ev_ok = bool(ev) and check_src(sources, ev)[0]
        q.setdefault("blind", []).append({"round": rnd, "answer": r.get("answer"), "match": same(q, r.get("answer")),
                                          "flags": r.get("flags") or [], "confidence": r.get("confidence"),
                                          "evidence_checked": ev_ok, "note": r.get("note", "")})
        if ok:
            q["status"], q["hash"] = "verified", content_hash(q)
            q["verified_on"] = date.today().isoformat()
            passed += 1
            keep.append(q)
            continue
        why = []
        if not same(q, r.get("answer")):
            why.append(f"solver answered {show(q, r.get('answer'))}, key is {key_of(q)}")
        if flags:
            why.append("flags: " + ", ".join(flags))
        if r.get("note"):
            why.append("solver: " + r["note"])
        if ev:
            why.append(f"solver's evidence: {ev.get('file')} {ev.get('loc')} \"{ev.get('quote', '')}\""
                       + ("" if ev_ok else " (could not be found in the materials)"))
        if q.get("revisions", 0) >= MAX_REVISIONS:
            q["status"], q["rejected_reason"] = "rejected", "; ".join(why)
            rejected.append(q)
            dropped.append(q["id"])
            lines.append(f"- **{q['id']}** removed after {MAX_REVISIONS} revisions. " + "; ".join(why))
        else:
            q["status"] = "revise"
            q["revisions"] = q.get("revisions", 0) + 1
            q["revise_reason"] = "; ".join(why)
            revise.append(q["id"])
            keep.append(q)
            lines.append(f"- **{q['id']}** (revision {q['revisions']} of {MAX_REVISIONS}): " + "; ".join(why))

    save_json(BANK, keep)
    if dropped:
        save_json(REJECTED, rejected)
    os.makedirs("reports", exist_ok=True)
    rep = os.path.join("reports", f"blind-round-{rnd}.md")
    with open(rep, "w", encoding="utf-8") as f:
        f.write(f"# Blind check, round {rnd}\n\n{passed} verified, {len(revise)} to revise, {len(dropped)} removed.\n\n")
        f.write("\n".join(lines) + "\n")
    print(f"Round {rnd}: {passed} verified, {len(revise)} to revise, {len(dropped)} removed. Details: {rep}")
    if revise:
        print("Revise each question listed (fix the key, the wording or the options; or delete it), "
              "then run check_bank.py --mark, blind_pack.py and blind_merge.py again for the next round.")


if __name__ == "__main__":
    main()
