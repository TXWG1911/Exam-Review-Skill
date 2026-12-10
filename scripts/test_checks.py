#!/usr/bin/env python3
"""Regression tests for the checking scripts, run on a throw-away copy of examples/demo.

Usage: python3 scripts/test_checks.py

Each test feeds a controlled input (a solver reply, an edited question, a note without
sources...) through the real command-line scripts and checks the decision. The solver
replies are fixtures: they test the decision code, not any model's ability to answer.
No browser and no network needed.
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(HERE, "..", "examples", "demo")
sys.path.insert(0, HERE)
from common import content_hash  # noqa: E402

RESULTS = []


def ok(name, cond, detail=""):
    RESULTS.append(bool(cond))
    print(("  ok    " if cond else "  FAIL  ") + name + ("" if cond or not detail else f"  ({detail})"))


def run(script, proj, *args):
    r = subprocess.run([sys.executable, os.path.join(HERE, script), proj, *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def jsave(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def fresh():
    d = tempfile.mkdtemp(prefix="xp-test-")
    proj = os.path.join(d, "demo")
    shutil.copytree(DEMO, proj, ignore=shutil.ignore_patterns(".cache", "reports", "blind", "*.html"))
    return d, proj


def blind_round(d, proj, edits_after_pack=None):
    """Fixture solver: the bank's questions marked 'fx' get scripted replies."""
    bank = jload(os.path.join(proj, "bank.json"))
    stage = os.path.join(d, "stage")
    code, out = run("blind_pack.py", proj, "--stage", stage)
    assert code == 0, out
    mp = jload(os.path.join(proj, "blind", "round-1", "map.json"))
    byid = {q["id"]: q for q in bank}
    replies = {}
    for nid, it in mp["items"].items():
        q = byid[it["id"]]
        if "fx" not in q:
            continue
        fx = q["fx"]
        perm = it.get("perm")
        if q["type"] == "mc":
            ans = perm.index(fx.get("answer", q["a"]))
        elif q["type"] == "ma":
            ans = sorted(perm.index(i) for i in q["a"])
        elif q["type"] == "dd":
            ans = [rp.index(b["a"]) for rp, b in zip(it["row_perms"], q["blanks"])]
        else:
            ans = fx.get("answer", q["a"])
        row = {"id": nid, "answer": ans, "confidence": "high", "flags": fx.get("flags", []), "note": "",
               "evidence": fx.get("evidence", q["src"][0])}
        if fx.get("no_evidence"):
            row.pop("evidence")
        replies.setdefault(it["batch"], []).append(row)
    for b, rows in replies.items():
        jsave(os.path.join(stage, f"answers-{b:02d}.json"), rows)
    if edits_after_pack:
        bank = jload(os.path.join(proj, "bank.json"))
        for q in bank:
            if q["id"] in edits_after_pack:
                q["q"] += " (edited)"
        jsave(os.path.join(proj, "bank.json"), bank)
    return stage, mp


def main():
    print("Fixture tests of the checking scripts")
    d, proj = fresh()
    try:
        code, out = run("extract_sources.py", proj)
        assert code == 0, out

        # ---- check_bank ----
        bank = jload(os.path.join(proj, "bank.json"))
        notes = jload(os.path.join(proj, "notes.json"))
        base_bank, base_notes = copy.deepcopy(bank), copy.deepcopy(notes)
        code, out = run("check_bank.py", proj)
        ok("demo bank passes the checks", code == 0, out[-300:])

        bank[0]["src"] = [{"file": "Week1_PolicyCycle.pdf", "loc": "p.1", "quote": "the policy cycle is a law that all governments must obey"}]
        jsave(os.path.join(proj, "bank.json"), bank)
        code, out = run("check_bank.py", proj)
        ok("an invented quotation fails", code == 1 and "quote not found" in out)

        bank[0]["src"] = [dict(base_bank[0]["src"][0], quote="[It] " + base_bank[0]["src"][0]["quote"])]
        jsave(os.path.join(proj, "bank.json"), bank)
        code, out = run("check_bank.py", proj)
        ok("an editorial [bracket] that is not in the source fails", code == 1 and "editorial [bracket]" in out)
        jsave(os.path.join(proj, "bank.json"), base_bank)

        notes[0]["src"] = []
        jsave(os.path.join(proj, "notes.json"), notes)
        code, out = run("check_bank.py", proj)
        ok("a note with no sources fails", code == 1 and "every note cites" in out)
        jsave(os.path.join(proj, "notes.json"), base_notes)

        # a source with a bracket printed in it, accents and Chinese text
        with open(os.path.join(proj, "materials", "readings", "Quotes.md"), "w", encoding="utf-8") as f:
            f.write("Chesterton: “[A]ll real democracy is an attempt (like a jolly hostess) to bring the shy people out.”\n"
                    "Hélène Landemore défend une démocratie ouverte.\n國家權力的正當性來自人民的同意。\n")
        run("extract_sources.py", proj)
        b2 = copy.deepcopy(base_bank)
        b2[0]["src"].append({"file": "Quotes.md", "loc": "all", "quote": "[A]ll real democracy is an attempt (like a jolly hostess)"})
        b2[1]["src"].append({"file": "Quotes.md", "loc": "all", "quote": "Helene Landemore defend une democratie ouverte"})
        b2[2]["src"].append({"file": "Quotes.md", "loc": "all", "quote": "國家權力的正當性來自人民的同意"})
        jsave(os.path.join(proj, "bank.json"), b2)
        code, out = run("check_bank.py", proj)
        ok("a bracket printed in the source, accents and Chinese quotes are matched", code == 0, out[-400:])
        os.remove(os.path.join(proj, "materials", "readings", "Quotes.md"))

        # EPUB chapters follow the book's reading order (spine), not file-name order
        import zipfile
        ep = os.path.join(proj, "materials", "readings", "Book.epub")
        with zipfile.ZipFile(ep, "w") as z:
            z.writestr("mimetype", "application/epub+zip")
            z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf"/></rootfiles></container>')
            z.writestr("OEBPS/content.opf", '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf"><manifest><item id="x" href="text/a_late.xhtml"/><item id="y" href="text/b_first.xhtml"/></manifest><spine><itemref idref="y"/><itemref idref="x"/></spine></package>')
            z.writestr("OEBPS/text/a_late.xhtml", "<html><body><p>This is the second chapter of the little book.</p></body></html>")
            z.writestr("OEBPS/text/b_first.xhtml", "<html><body><p>This is the first chapter of the little book.</p></body></html>")
        run("extract_sources.py", proj)
        idx = jload(os.path.join(proj, ".cache", "sources", "index.json"))["files"]
        meta = next(v for k, v in idx.items() if k.endswith("Book.epub"))
        units = jload(os.path.join(proj, ".cache", "sources", meta["cache"]))["units"]
        ok("EPUB chapters follow the book's reading order", units and units[0]["loc"] == "ch 1" and "first chapter" in units[0]["text"])
        os.remove(ep)
        run("extract_sources.py", proj)

        # fingerprints made by older script versions are migrated, edits are not
        b3 = copy.deepcopy(base_bank)
        import hashlib
        legacy = {k: b3[0].get(k) for k in ("type", "q", "opts", "a", "blanks", "tol", "points", "match")}
        b3[0]["hash"] = hashlib.sha1(json.dumps(legacy, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
        b3[1]["hash"] = "0000000000000000"
        jsave(os.path.join(proj, "bank.json"), b3)
        run("check_bank.py", proj, "--mark")
        b3 = jload(os.path.join(proj, "bank.json"))
        ok("an older-format fingerprint is updated and the question stays verified",
           b3[0]["status"] == "verified" and b3[0]["hash"] == content_hash(b3[0]))
        ok("a question whose fingerprint does not match loses its verification (back to the blind check)",
           b3[1]["status"] in ("draft", "checked"), b3[1]["status"])

        # past-paper original must keep the instructor's key
        b4 = copy.deepcopy(base_bank)
        p = next(q for q in b4 if q.get("origin") == "past")
        p["a"] = (p["a"] + 1) % len(p["opts"])
        jsave(os.path.join(proj, "bank.json"), b4)
        code, out = run("check_bank.py", proj)
        ok("a past-paper original with a changed key fails the check", code == 1 and "instructor's key" in out)
        code, out = run("build_app.py", proj)
        ok("... and stops the build", code != 0 and "instructor's key" in out)

        # ---- build stops ----
        b5 = copy.deepcopy(base_bank)
        b5[0].pop("hash")
        jsave(os.path.join(proj, "bank.json"), b5)
        code, out = run("build_app.py", proj)
        ok("a verified question without a fingerprint stops the build", code != 0 and "without a fingerprint" in out)
        b5 = copy.deepcopy(base_bank)
        b5[0]["blind"][-1]["evidence_checked"] = False
        jsave(os.path.join(proj, "bank.json"), b5)
        code, out = run("build_app.py", proj)
        ok("a verified question whose last blind evidence failed stops the build", code != 0 and "no evidence" in out)
        b5 = copy.deepcopy(base_bank)
        b5[0]["q"] += " Edited."
        jsave(os.path.join(proj, "bank.json"), b5)
        code, out = run("build_app.py", proj)
        ok("a question edited after verification stops the build", code != 0 and "edited after verification" in out)
        jsave(os.path.join(proj, "bank.json"), base_bank)
        code, out = run("build_app.py", proj)
        ok("the demo builds and writes release counts", code == 0 and os.path.exists(os.path.join(proj, "reports", "release.md")))

        # ---- blind check decisions ----
        b6 = copy.deepcopy(base_bank)
        by = {q["id"]: q for q in b6}
        plan = {
            "cyc-01": {},                                   # agrees, valid evidence -> verified
            "agd-01": {"no_evidence": True},                # agrees, no evidence -> held
            "for-02": {},                                   # edited after packing -> held
            "var-q1-02b": {"answer": "undecided"},          # tf keyed False, unclear answer -> held
            "imp-01": {"flags": ["ambigous"]},              # misspelt flag -> held
            "eva-01": {"flags": ["ambiguous"]},             # explicit flag -> revise
            "mss-02": {"answer": 0},                        # wrong answer -> revise
            "cyc-02": {},                                   # matching, shuffled rows -> verified
            "for-01": {},                                   # choose-all, shuffled -> verified
            "imp-02": {"evidence": {"file": "Week2_Implementation.pptx", "loc": "slide 1",
                                    "quote": "street-level bureaucrats rewrite every law they apply"}},  # invented evidence -> held
        }
        for qid, fx in plan.items():
            by[qid].update(status="checked", fx=fx)
            by[qid].pop("hash", None)
        # two short answers: one denies the idea while using its words, one paraphrases without the keywords
        src = by["mss-01"]["src"]
        b6.append({"id": "sa-deny", "type": "sa", "terms": ["Multiple streams framework"], "status": "checked", "origin": "new",
                   "q": "What does the multiple streams framework say about when a policy window opens?",
                   "a": "A window opens when the problem, policy and politics streams come together.",
                   "points": ["a policy window opens when the problem, policy and politics streams come together"],
                   "match": [["window"], ["streams"], ["together", "couple", "join"]], "exp": "x " * 20, "hint": "h", "src": src,
                   "fx": {"answer": "A window never depends on the streams coming together; windows open on a fixed timetable."}})
        b6.append({"id": "sa-para", "type": "sa", "terms": ["Multiple streams framework"], "status": "checked", "origin": "new",
                   "q": "According to the multiple streams framework, when does a policy window open?",
                   "a": "A window opens when the problem, policy and politics streams come together.",
                   "points": ["a policy window opens when the problem, policy and politics streams come together"],
                   "match": [["window"], ["streams"], ["together"]], "exp": "x " * 20, "hint": "h", "src": src,
                   "fx": {"answer": "An opportunity for action appears when a recognised problem, a ready proposal and a favourable political mood all coincide."}})
        jsave(os.path.join(proj, "bank.json"), b6)
        stage, mp = blind_round(d, proj, edits_after_pack={"for-02"})
        ok("the blind workspace lies outside the project", os.path.commonpath([stage, proj]) != proj)
        staged = sorted(os.listdir(stage))
        ok("the workspace holds instructions, materials and batches only",
           "SOLVER.md" in staged and "materials.json" in staged and not any(f in staged for f in ("bank.json", "notes.json", "past.json")))
        batch = jload(os.path.join(stage, "batch-01.json"))
        ok("questions are packed with neutral ids and no keys",
           all(q["id"].startswith("B") for q in batch["questions"]) and not any(k in json.dumps(batch) for k in ('"a":', '"hint"', '"exp"', '"src"')))
        code, out = run("blind_merge.py", proj)
        b7 = {q["id"]: q for q in jload(os.path.join(proj, "bank.json"))}
        st = {k: b7[k]["status"] for k in list(plan) + ["sa-deny", "sa-para"]}
        ok("agreeing answer with evidence found -> verified", st["cyc-01"] == "verified", st["cyc-01"])
        ok("agreeing answer with no evidence -> held", st["agd-01"] == "checked" and "evidence" in b7["agd-01"].get("blind_hold", {}).get("reason", ""))
        ok("agreeing answer with invented evidence -> held", st["imp-02"] == "checked")
        ok("question edited after packing -> held for a fresh solve", st["for-02"] == "checked" and "edited after" in b7["for-02"]["blind_hold"]["reason"])
        ok("'undecided' on a false key -> held, not passed", st["var-q1-02b"] == "checked")
        ok("misspelt flag -> held, not passed", st["imp-01"] == "checked" and "unknown flag" in b7["imp-01"]["blind_hold"]["reason"])
        ok("explicit ambiguity flag -> revise", st["eva-01"] == "revise")
        ok("wrong answer -> revise", st["mss-02"] == "revise")
        ok("matching and choose-all answers are mapped back from the shuffled order",
           st["cyc-02"] == "verified" and st["for-01"] == "verified", f"{st['cyc-02']} {st['for-01']}")
        ok("the evidence is kept with the decision", b7["cyc-01"]["blind"][-1]["evidence"]["quote"] == by["cyc-01"]["src"][0]["quote"])
        ok("short answers wait for the grader", st["sa-deny"] == "checked" and st["sa-para"] == "checked" and "await grading" in out)
        gs = jload(os.path.join(proj, "blind", "round-1", "map.json")).get("grade_stage")
        ok("the grader gets its own workspace", gs and os.path.exists(os.path.join(gs, "grade-request.json"))
           and os.path.commonpath([gs, stage]) != stage)
        req = {r["q"]: r["id"] for r in jload(os.path.join(gs, "grade-request.json"))}
        jsave(os.path.join(gs, "grades.json"), [
            {"id": req[b7["sa-deny"]["q"]], "points": [False], "contradiction": True, "note": "Denies the point."},
            {"id": req[b7["sa-para"]["q"]], "points": [True], "contradiction": False, "note": ""}])
        code, out = run("blind_merge.py", proj)
        b8 = {q["id"]: q for q in jload(os.path.join(proj, "bank.json"))}
        ok("a short answer that uses the keywords but denies the point -> revise", b8["sa-deny"]["status"] == "revise")
        ok("a paraphrase without the keywords, judged covered -> verified", b8["sa-para"]["status"] == "verified")
        ok("re-running the merge does not decide a question twice", len(b8["cyc-01"]["blind"]) == len(b7["cyc-01"]["blind"]))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    n = len(RESULTS)
    print(f"{sum(RESULTS)} passed, {n - sum(RESULTS)} failed.")
    sys.exit(0 if all(RESULTS) else 1)


if __name__ == "__main__":
    main()
