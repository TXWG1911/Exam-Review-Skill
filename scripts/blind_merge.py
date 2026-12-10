#!/usr/bin/env python3
"""Step 5b: compare the blind solver's answers with the keys and update bank.json.

Usage: python3 scripts/blind_merge.py [PROJECT_DIR] [--round N]

A reply is only counted if it is complete: a clear answer of the right kind, evidence
({file, loc, quote}) that is found word for word in the materials, and flags taken
only from ambiguous / unsupported / meta / flawed. A question edited after it was
packed is not decided either. These questions are HELD: they stay "checked" and go out
again in the next round, without using up a revision.

A counted reply passes when the answer equals the key and no flag is raised; the
question becomes "verified". Short answers are not decided by keywords: an independent
grader compares the solver's answer with each key point by meaning
(references/blind-grader.md). The first run of a round writes a grading workspace for
them; run this script again once grades.json is there.

A failing question goes to "revise" with the reasons; one already revised twice is
removed from bank.json and stored in rejected.json. The solver's evidence and its
strongest wrong option are kept with every decision. Writes reports/blind-round-N.md.
"""
import glob
import os
import shutil
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (BANK, FLAGS, REJECTED, check_src, content_hash, load_json, load_sources,  # noqa: E402
                    project_dir, save_json)

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_REVISIONS = 2
LET = "ABCDEFGHIJ"


class Bad(Exception):
    pass


def _int(x):
    if isinstance(x, bool):
        raise Bad("not an index")
    if isinstance(x, int):
        return x
    if isinstance(x, str) and x.strip().isdigit():
        return int(x.strip())
    raise Bad(f"'{x}' is not an option number")


def parse(q, ans, m):
    """The solver's answer in the bank's own option order. Raises Bad if it is not a clear
    answer of the right kind."""
    t = q["type"]
    if ans is None:
        raise Bad("no answer")
    if t == "mc":
        i = _int(ans)
        if not 0 <= i < len(q["opts"]):
            raise Bad(f"option {i} does not exist")
        return m.get("perm", list(range(len(q["opts"]))))[i]
    if t == "ma":
        if not isinstance(ans, list) or not ans:
            raise Bad("choose-all needs a list of option numbers")
        perm = m.get("perm", list(range(len(q["opts"]))))
        idx = sorted({_int(x) for x in ans})
        if any(not 0 <= i < len(q["opts"]) for i in idx):
            raise Bad("an option number does not exist")
        return sorted(perm[i] for i in idx)
    if t == "tf":
        if isinstance(ans, bool):
            return ans
        if isinstance(ans, str) and ans.strip().lower() in ("true", "false"):
            return ans.strip().lower() == "true"
        raise Bad(f"true/false answer is '{ans}'")
    if t == "dd":
        rows = q["blanks"]
        if not isinstance(ans, list) or len(ans) != len(rows):
            raise Bad("matching needs one option number per row")
        perms = m.get("row_perms") or [list(range(len(b["opts"]))) for b in rows]
        out = []
        for r, (x, b) in enumerate(zip(ans, rows)):
            i = _int(x)
            if not 0 <= i < len(b["opts"]):
                raise Bad(f"row {r + 1}: option {i} does not exist")
            out.append(perms[r][i])
        return out
    if t == "num":
        if isinstance(ans, bool):
            raise Bad("not a number")
        try:
            return float(ans)
        except (TypeError, ValueError):
            raise Bad(f"'{ans}' is not a number")
    if t == "sa":
        if not isinstance(ans, str) or len(ans.split()) < 3:
            raise Bad("short answer is missing or too short")
        return ans.strip()
    raise Bad(f"unknown type {t}")


def key(q):
    t = q["type"]
    return [b["a"] for b in q["blanks"]] if t == "dd" else sorted(q["a"]) if t == "ma" else q["a"]


def correct(q, a):
    if q["type"] == "num":
        return abs(a - float(q["a"])) <= float(q.get("tol", 0)) + 1e-9
    return a == key(q)


def keywords(q, text):
    """Old keyword screen for short answers: reported for information only."""
    if not q.get("match"):
        return None
    low = " ".join(str(text).lower().split())
    return all(any(alt.lower() in low for alt in grp) for grp in q["match"])


def show(q, a):
    try:
        if q["type"] == "mc":
            return LET[a]
        if q["type"] == "ma":
            return ", ".join(LET[i] for i in a)
        if q["type"] == "dd":
            return ", ".join(f"row {i + 1}: {LET[x]}" for i, x in enumerate(a))
        if q["type"] == "tf":
            return "True" if a else "False"
    except (TypeError, IndexError):
        pass
    return str(a)


def rival_of(q, r, m):
    rv = r.get("rival")
    if not isinstance(rv, dict):
        return None
    out = {"why_not": rv.get("why_not", ""), "evidence": rv.get("evidence")}
    try:
        if q["type"] == "mc":
            out["answer"] = m.get("perm", list(range(len(q["opts"]))))[_int(rv.get("answer"))]
        elif q["type"] == "dd" and isinstance(rv.get("answer"), dict):
            row = _int(rv["answer"].get("row"))
            perms = m.get("row_perms") or [list(range(len(b["opts"]))) for b in q["blanks"]]
            out["answer"] = {"row": row, "option": perms[row][_int(rv["answer"].get("option"))]}
        else:
            out["answer"] = rv.get("answer")
    except (Bad, IndexError, KeyError, TypeError):
        out["answer"] = rv.get("answer")
    return out


def load_rows(paths):
    rows = {}
    for a in paths:
        data = load_json(a)
        for row in (data.get("answers") if isinstance(data, dict) else data) or []:
            if isinstance(row, dict) and row.get("id"):
                rows[row["id"]] = row
    return rows


def main():
    project_dir(sys.argv)
    rounds = sorted(int(p.rsplit("-", 1)[1]) for p in glob.glob(os.path.join("blind", "round-*")) if p.rsplit("-", 1)[1].isdigit())
    if not rounds:
        print("No blind rounds found. Run blind_pack.py first.")
        sys.exit(2)
    rnd = int(sys.argv[sys.argv.index("--round") + 1]) if "--round" in sys.argv else rounds[-1]
    folder = os.path.join("blind", f"round-{rnd}")
    mpath = os.path.join(folder, "map.json")

    # ---- the solver's replies, in the bank's own ids ----
    if os.path.exists(mpath):
        mp = load_json(mpath)
        stage = mp["stage"]
        if os.path.isdir(stage):  # keep a copy of the replies with the project's records
            for f in glob.glob(os.path.join(stage, "answers-*.json")) + glob.glob(os.path.join(mp.get("grade_stage", "") or "-", "grades.json")):
                shutil.copyfile(f, os.path.join(folder, os.path.basename(f)))
        raw = load_rows(sorted(glob.glob(os.path.join(folder, "answers-*.json"))))
        items = mp["items"]
        replies = {items[n]["id"]: (n, raw[n]) for n in items if n in raw}
        packed = {it["id"]: (n, it) for n, it in items.items()}
        g = os.path.join(folder, "grades.json")
        grades = {}
        if os.path.exists(g):
            for row in load_json(g):
                if isinstance(row, dict) and row.get("id") in items:
                    grades[items[row["id"]]["id"]] = row
    else:  # rounds packed by older versions: batch files with the real ids in the project
        mp, stage, grades = None, None, {}
        packed = {}
        for b in sorted(glob.glob(os.path.join(folder, "batch-*.json"))):
            for q in load_json(b)["questions"]:
                packed[q["id"]] = (q["id"], {})
        raw = load_rows(sorted(glob.glob(os.path.join(folder, "answers-*.json"))))
        replies = {i: (i, r) for i, r in raw.items()}

    missing = [i for i in packed if i not in replies]
    if missing:
        print(f"{len(missing)} packed question(s) have no reply yet (e.g. {', '.join(missing[:5])}). "
              "Finish those batches, or go on: unanswered ones stay 'checked' and go out again.")

    sources = load_sources()
    bank = load_json(BANK)
    rejected = load_json(REJECTED, [])
    keep, passed, revise, dropped, held, to_grade = [], [], [], [], [], []
    for q in bank:
        qid = q.get("id")
        if qid not in replies or qid not in packed or q.get("status") != "checked":
            keep.append(q)
            continue
        nid, r = replies[qid]
        m = packed[qid][1]

        # ---- is the reply complete enough to count? ----
        hold = []
        if m.get("hash") and m["hash"] != content_hash(q):
            hold.append("the question was edited after it was packed; it needs a fresh solve")
        flags = r.get("flags") or []
        if not isinstance(flags, list):
            flags = [flags]
        odd = [f for f in flags if f not in FLAGS]
        if odd:
            hold.append("unknown flag " + ", ".join(f"'{f}'" for f in odd))
        try:
            ans = parse(q, r.get("answer"), m)
        except Bad as e:
            ans = None
            hold.append(f"no clear answer ({e})")
        ev = r.get("evidence")
        ev_ok, ev_msg = False, "no evidence"
        if isinstance(ev, dict):
            ev_ok, ev_msg, _ = check_src(sources, ev)
        if not ev_ok:
            hold.append(f"evidence not usable ({ev_msg})")
        if not hold and q["type"] == "sa" and not flags and qid not in grades and mp is not None:
            hold.append("awaiting the short-answer grader")
            to_grade.append((nid, q, ans))
        if hold:
            q["blind_hold"] = {"round": rnd, "reason": "; ".join(hold)}
            held.append(qid)
            keep.append(q)
            continue
        q.pop("blind_hold", None)

        # ---- decide ----
        why, grade = [], None
        if q["type"] == "sa":
            ok = False
            if not flags and mp is None:  # round packed by an older version: old keyword rule
                ok = bool(keywords(q, ans))
                if not ok:
                    why.append("the solver's answer lacks a required keyword (older round, no grader)")
            elif not flags:
                grade = grades[qid]
                pts = grade.get("points")
                if not (isinstance(pts, list) and len(pts) == len(q.get("points", [])) and all(isinstance(p, bool) for p in pts)):
                    q["blind_hold"] = {"round": rnd, "reason": "the grader's reply does not give one true/false per key point"}
                    held.append(qid)
                    keep.append(q)
                    continue
                ok = all(pts) and not grade.get("contradiction")
                if not ok:
                    gaps = [q["points"][i] for i, p in enumerate(pts) if not p]
                    if gaps:
                        why.append("grader: the solver's answer did not cover " + "; ".join(f"'{x}'" for x in gaps))
                    if grade.get("contradiction"):
                        why.append("grader: the answer contradicts the key")
                    if grade.get("note"):
                        why.append("grader: " + grade["note"])
            match = ok
        else:
            match = correct(q, ans)
            ok = match and not flags
            if not match:
                why.append(f"solver answered {show(q, ans)}, key is {show(q, key(q))}")
        if flags:
            why.append("flags: " + ", ".join(flags))
        rv = rival_of(q, r, m)
        q.setdefault("blind", []).append({
            "round": rnd, "answer": ans, "match": match, "flags": flags, "confidence": r.get("confidence"),
            "evidence": {k: ev.get(k) for k in ("file", "loc", "quote")}, "evidence_checked": True,
            "rival": rv, "grade": grade, "keywords": keywords(q, ans) if q["type"] == "sa" else None,
            "note": r.get("note", ""), "hash": content_hash(q)})
        if ok:
            q["status"], q["hash"] = "verified", content_hash(q)
            q["verified_on"] = date.today().isoformat()
            passed.append(qid)
            keep.append(q)
            continue
        if r.get("note") and q["type"] != "sa":
            why.append("solver: " + r["note"])
        why.append(f"solver's evidence: {ev.get('file')} {ev.get('loc')} \"{ev.get('quote', '')}\"")
        if rv and rv.get("why_not"):
            why.append(f"solver's strongest wrong option: {show(q, rv['answer']) if isinstance(rv.get('answer'), int) else rv.get('answer')}, \"{rv['why_not']}\"")
        if q.get("revisions", 0) >= MAX_REVISIONS:
            q["status"], q["rejected_reason"] = "rejected", "; ".join(why)
            rejected.append(q)
            dropped.append(qid)
        else:
            q["status"] = "revise"
            q["revisions"] = q.get("revisions", 0) + 1
            q["revise_reason"] = "; ".join(why)
            revise.append(qid)
            keep.append(q)

    save_json(BANK, keep)
    if dropped:
        save_json(REJECTED, rejected)

    # ---- grading workspace for short answers, separate from the solvers' ----
    grade_msg = ""
    if to_grade and mp is not None:
        gs = mp.get("grade_stage")
        if not gs or not os.path.isdir(gs):
            gs = tempfile.mkdtemp(prefix=f"grade-r{rnd}-")
            mp["grade_stage"] = gs
            save_json(mpath, mp)
        shutil.copyfile(os.path.join(HERE, "..", "references", "blind-grader.md"), os.path.join(gs, "GRADER.md"))
        save_json(os.path.join(gs, "grade-request.json"),
                  [{"id": nid, "q": q["q"], "answer": a, "points": q.get("points", [])} for nid, q, a in to_grade])
        grade_msg = (f"{len(to_grade)} short answer(s) await grading. Give this to one separate agent with a fresh context:\n"
                     f'  "Your workspace is {gs}. Read GRADER.md there, grade grade-request.json and write grades.json there."\n'
                     "Then run blind_merge.py again.")

    # the report covers the whole round, also when the merge is run again after grading
    os.makedirs("reports", exist_ok=True)
    rep = os.path.join("reports", f"blind-round-{rnd}.md")
    everyone = keep + [q for q in rejected if q.get("id") in packed]
    in_round = [q for q in everyone if (q.get("blind") or [{}])[-1].get("round") == rnd and q.get("id") in packed]
    n_ver = [q for q in in_round if q.get("status") == "verified"]
    n_rev = [q for q in in_round if q.get("status") == "revise"]
    n_rej = [q for q in in_round if q.get("status") == "rejected"]
    n_hold = [q for q in everyone if (q.get("blind_hold") or {}).get("round") == rnd]
    with open(rep, "w", encoding="utf-8") as f:
        f.write(f"# Blind check, round {rnd}\n\n{len(n_ver)} verified, {len(n_rev)} to revise, "
                f"{len(n_rej)} removed, {len(n_hold)} held.\n\n")
        if n_rev or n_rej:
            f.write("## To revise or removed\n\n" + "\n".join(
                f"- **{q['id']}** " + (f"removed after {MAX_REVISIONS} revisions. {q.get('rejected_reason', '')}"
                                       if q.get("status") == "rejected" else
                                       f"(revision {q.get('revisions')} of {MAX_REVISIONS}): {q.get('revise_reason', '')}")
                for q in n_rev + n_rej) + "\n\n")
        if n_hold:
            f.write("## Held (not counted; they go out again)\n\n" + "\n".join(
                f"- **{q['id']}**: {q['blind_hold']['reason']}" for q in n_hold) + "\n\n")
        unsure_all = [q for q in n_ver if q["blind"][-1].get("confidence") in ("medium", "low")]
        if unsure_all:
            f.write("## Passed, but the solver was not sure\n\nRead these again: a correct key the solver "
                    "reached with medium or low confidence often rests on an inference rather than a stated "
                    "sentence.\n\n" + "\n".join(f"- **{q['id']}** ({q['blind'][-1].get('confidence')}): "
                                                 + (q['blind'][-1].get('note') or 'no note') for q in unsure_all) + "\n")
    print(f"Round {rnd} so far: {len(n_ver)} verified, {len(n_rev)} to revise, {len(n_rej)} removed, {len(n_hold)} held "
          f"(this run decided {len(passed) + len(revise) + len(dropped)}). Details: {rep}")
    if grade_msg:
        print(grade_msg)
    if revise:
        print("Revise each question listed (fix the key, the wording or the options; or delete it), "
              "then run check_bank.py --mark, blind_pack.py and blind_merge.py again for the next round.")
    if held and not grade_msg:
        print("Held questions stay 'checked'; blind_pack.py sends them out again.")


if __name__ == "__main__":
    main()
