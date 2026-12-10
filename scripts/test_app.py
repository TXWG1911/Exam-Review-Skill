#!/usr/bin/env python3
"""Step 7a: test the built practice page in a real (headless) browser.

Usage: python3 scripts/test_app.py [PROJECT_DIR] [--file PAGE.html]

Needs Playwright:  pip install playwright  &&  python -m playwright install chromium
(without it, only the static checks run and the report says so).

What it does, at desktop width (1280 px) and phone width (390 px):
  - loads the page and records every JavaScript error;
  - checks every answer key against the page's own grading;
  - renders every question and counts its options, rows or input;
  - answers one question of each type through real clicks and expects "Correct";
  - hint, "I don't know", confidence, the review queue, a mock exam to the results,
    the student's weak-spot marks (no automatic weak/secure labels anywhere), dropping a question and Undo,
    every note, the font-size control on each view, dark mode, saved progress;
  - on a phone: no sideways scrolling, a one-row top bar, also at the largest font.
Writes reports/app-test.md and screenshots in reports/screens/. Exit code 1 on failure.
"""
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CONFIG, load_json, project_dir  # noqa: E402

RESULTS = []


def ok(name, cond, detail=""):
    RESULTS.append((bool(cond), name, detail))
    return bool(cond)


def page_file(cfg):
    if "--file" in sys.argv:
        return sys.argv[sys.argv.index("--file") + 1]
    out = cfg.get("output") or re.sub(r"[^A-Za-z0-9]+", "_", f"{cfg.get('course', '')}_{cfg.get('exam', '')}").strip("_") + "_Practice.html"
    return out


def embedded_data(html):
    m = re.search(r"window\.EXAM = (\{.*?\});\n</script>", html, re.S)
    return json.loads(m.group(1).replace("<\\/", "</")) if m else None


def static_checks(html):
    data = embedded_data(html)
    ok("page contains its data", data is not None)
    if not data:
        return None
    qs = data.get("questions", [])
    ok("page has questions", len(qs) > 0, f"{len(qs)} questions")
    ids = [q.get("id") for q in qs]
    ok("question ids are unique", len(ids) == len(set(ids)))
    if shutil.which("node"):
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        r = subprocess.run(["node", "-e", "for (const s of JSON.parse(require('fs').readFileSync(0,'utf8'))) new Function(s);"],
                           input=json.dumps(scripts), capture_output=True, text=True)
        ok("page scripts parse (node)", r.returncode == 0, r.stderr.strip()[:300])
    return data


def run_browser(path, data, shots):
    from playwright.sync_api import sync_playwright
    url = "file://" + os.path.abspath(path).replace("\\", "/") if os.name != "nt" else "file:///" + os.path.abspath(path).replace("\\", "/")
    qs = data["questions"]
    by_type = {}
    for q in qs:
        by_type.setdefault(q["type"], q)
    hinted = next((q for q in qs if q.get("hint") and q["type"] == "mc"), None)
    errors = []

    external = []

    def block(route):  # the page must work offline: record and refuse every request that leaves the file
        external.append(route.request.url)
        route.abort()

    def watch(pg, tag):
        pg.on("pageerror", lambda e: errors.append(f"{tag}: {e}"))
        pg.on("console", lambda m: errors.append(f"{tag} console: {m.text}") if m.type == "error" and "net::ERR" not in m.text and "Failed to load resource" not in m.text else None)
        pg.route(re.compile(r"^(https?|wss?)://.*"), block)

    def size(pg, sel):
        return pg.evaluate("s => { const e = document.querySelector(s); return e ? parseFloat(getComputedStyle(e).fontSize) : null }", sel)

    def no_overflow(pg):
        return pg.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        watch(pg, "desktop")
        pg.goto(url)
        pg.evaluate("() => localStorage.clear()")
        pg.reload()
        ok("page loads with its test hook", pg.evaluate("() => !!window.EXAM_APP"))
        pg.screenshot(path=os.path.join(shots, "desktop-1-home.png"), full_page=True)

        bad = pg.evaluate("""() => { const A = window.EXAM_APP, bad = [];
            for (const q of window.EXAM.questions) { if (!A.grade(q, A.keySel(q))) bad.push(q.id); }
            return bad; }""")
        ok("every answer key is graded correct by the page", not bad, ", ".join(bad[:10]))

        bad = pg.evaluate("""() => { const A = window.EXAM_APP, Q = window.EXAM.questions, bad = [];
            A.start(Q.map(q => q.id));
            Q.forEach((q, i) => { A.go(i);
              const st = document.querySelector('.stem');
              if (!st || !st.textContent.trim()) bad.push(q.id + ': no question text');
              if (/\\b(undefined|NaN|null)\\b/.test(document.querySelector('.qcard').textContent)) bad.push(q.id + ': shows undefined/NaN/null');
              if (document.documentElement.scrollWidth > window.innerWidth + 1) bad.push(q.id + ': wider than the window');
              if (['mc','ma','tf'].includes(q.type)) { const n = document.querySelectorAll('.opt').length, want = q.type === 'tf' ? 2 : q.opts.length; if (n !== want) bad.push(`${q.id}: ${n} options shown, ${want} expected`); }
              if (q.type === 'dd' && document.querySelectorAll('.dd select').length !== q.blanks.length) bad.push(q.id + ': matching rows missing');
              if (q.type === 'num' && !document.querySelector('#num-in')) bad.push(q.id + ': no number input');
              if (q.type === 'sa' && !document.querySelector('#sa-in')) bad.push(q.id + ': no answer box');
            });
            A.home(); return bad; }""")
        ok("every question renders completely", not bad, "; ".join(bad[:10]))
        pg.evaluate("() => localStorage.clear()")
        pg.reload()
        base_stem = None

        for t, q in sorted(by_type.items()):
            pg.evaluate("id => window.EXAM_APP.start([id])", q["id"])
            if base_stem is None:
                base_stem = size(pg, ".stem")
            if t in ("mc", "tf"):
                key = q["a"] if t == "mc" else (0 if q["a"] else 1)
                pg.click(f".opt[data-opt='{key}']")
            elif t == "ma":
                for i in q["a"]:
                    pg.click(f".opt[data-opt='{i}']")
            elif t == "dd":
                for i, b in enumerate(q["blanks"]):
                    pg.select_option(f"select[data-blank='{i}']", str(b["a"]))
            elif t == "num":
                pg.fill("#num-in", str(q["a"]))
            elif t == "sa":
                pg.fill("#sa-in", q["a"])
            pg.click("[data-act='check']")
            if t == "sa":
                ok("short answer: 'Show model answer' reveals the model answer", pg.query_selector(".sa-model") is not None, q["id"])
                pg.click("[data-self='got']")
            good = pg.query_selector(".verdict.ok") is not None
            ok(f"answering a {t} question with its key shows 'Correct'", good, q["id"])
            if t == "mc":
                pg.screenshot(path=os.path.join(shots, "desktop-2-feedback.png"), full_page=True)

        if hinted:
            pg.evaluate("id => window.EXAM_APP.start([id])", hinted["id"])
            pg.click("[data-act='hint']")
            ok("hint appears before answering", pg.query_selector(".hintbox") is not None)
            pg.click("[data-conf='sure']")
            ok("confidence can be chosen", pg.get_attribute("[data-conf='sure']", "aria-pressed") == "true")
            pg.click(f".opt[data-opt='{(hinted['a'] + 1) % len(hinted['opts'])}']")
            pg.screenshot(path=os.path.join(shots, "desktop-3-question.png"), full_page=True)
            pg.click("[data-act='check']")
            ok("a confident wrong answer is called out", pg.query_selector(".callout.bad") is not None)
        other = next((q for q in qs if not hinted or q["id"] != hinted["id"]), qs[0])
        pg.evaluate("id => window.EXAM_APP.start([id])", other["id"])
        pg.click("[data-act='dk']")
        ok("'I don't know' reveals the answer", "Not known yet" in (pg.inner_text(".verdict") if pg.query_selector(".verdict") else ""))
        pg.evaluate("() => window.EXAM_APP.home()")
        ok("missed questions appear in 'Review due'", pg.query_selector("[data-h='due']") is not None)
        pg.click("[data-h='due']")
        ok("'Review due' starts a set", pg.evaluate("() => window.EXAM_APP.view()") == "quiz")

        pg.evaluate("() => window.EXAM_APP.home()")
        pg.click("[data-n]")
        pg.click("[data-h='exam']")
        ok("mock exam starts", pg.evaluate("() => window.EXAM_APP.view()") == "quiz")
        pg.screenshot(path=os.path.join(shots, "desktop-4-mock.png"), full_page=True)
        pg.click("[data-act='submit']")
        pg.click("#modal .btn.primary")
        ok("mock exam can be submitted and shows results", pg.evaluate("() => window.EXAM_APP.view()") == "results" and pg.query_selector(".ring") is not None)
        pg.screenshot(path=os.path.join(shots, "desktop-5-results.png"), full_page=True)

        # Weak spots are the student's own marks; the page must never infer them from scores.
        pg.evaluate("() => window.EXAM_APP.home()")
        ok("weak spots: the overview shows no automatic weak/secure labels",
           pg.evaluate("() => !/Needs work|In progress|Terms secure|weakest/.test(document.querySelector('#view-home').innerText)"))
        if not pg.evaluate("() => window.EXAM_APP.weakTerms().length"):
            pg.click("[data-h='weak']")
            ok("weak spots: with nothing marked, the set asks the student to mark terms first",
               pg.query_selector("#modal.open") is not None and pg.evaluate("() => window.EXAM_APP.view()") == "home")
            pg.keyboard.press("Escape")
        if pg.query_selector("#view-home .wk"):
            mark = pg.evaluate("""() => { const b = document.querySelector('#view-home .wk'), t = b.dataset.weak; b.click();
                const nb = [...document.querySelectorAll('#view-home .wk')].find(x => x.dataset.weak === t);
                return {t, pressed: nb ? nb.getAttribute('aria-pressed') : null, list: window.EXAM_APP.weakTerms()}; }""")
            ok("weak spots: the star on a term marks it", mark["pressed"] == "true" and mark["list"] == [mark["t"]], mark["t"])
            pg.screenshot(path=os.path.join(shots, "desktop-7-marked.png"), full_page=True)
            pg.click("[data-h='weak']")
            got = pg.evaluate("t => { const A = window.EXAM_APP, ids = A.sessionIds(), own = new Set(A.termQ(t)); return {n: ids.length, all: ids.every(id => own.has(id))}; }", mark["t"])
            ok("weak spots: the set holds only questions on the marked term", pg.evaluate("() => window.EXAM_APP.view()") == "quiz" and got["n"] > 0 and got["all"], str(got))
            ok("weak spots: the question shows the term as marked", pg.get_attribute("[data-act='weak']", "aria-pressed") == "true")
            pg.keyboard.press("w")
            off = pg.evaluate("() => window.EXAM_APP.weakTerms().length") == 0 and pg.get_attribute("[data-act='weak']", "aria-pressed") == "false"
            pg.keyboard.press("w")
            ok("weak spots: W unmarks and marks the question's term", off and pg.evaluate("() => window.EXAM_APP.weakTerms().length") == 1)
            rep = pg.evaluate("() => window.EXAM_APP.report()")
            ok("weak spots: the text lists the marked term and no score-based list",
               mark["t"] in rep and "WEAK SPOTS I MARKED (1)" in rep and "NOT YET SECURE" not in rep)
            pg.reload()
            ok("weak spots: marks are kept after reload", pg.evaluate("() => window.EXAM_APP.weakTerms()") == [mark["t"]])

        # Dropping a question: one small button; the question leaves every set, the scores and the mock exam.
        n0 = len(pg.evaluate("() => window.EXAM_APP.liveIds()"))
        two = [q["id"] for q in qs[:2]]
        pg.evaluate("ids => window.EXAM_APP.start(ids)", two)
        ok("drop: every question has a Drop button", pg.query_selector("[data-act='drop']") is not None)
        pg.click("[data-act='drop']")
        live = pg.evaluate("() => window.EXAM_APP.liveIds()")
        ok("drop: the question leaves the pool and the set moves on",
           len(live) == n0 - 1 and two[0] not in live and pg.evaluate("() => window.EXAM_APP.sessionIds()") == two[1:])
        ok("drop: a short note offers Undo", pg.query_selector("#dropNote:not([hidden]) [data-undo]") is not None)
        pg.click("#dropNote [data-undo]")
        ok("drop: Undo brings the question back into the set",
           len(pg.evaluate("() => window.EXAM_APP.liveIds()")) == n0 and pg.evaluate("() => window.EXAM_APP.sessionIds()") == two)
        pg.keyboard.press("x")
        ok("drop: the X key drops the current question", pg.evaluate("() => window.EXAM_APP.dropped()") == [two[0]])
        ok("drop: dropped questions are listed in the text for Claude", "QUESTIONS I DROPPED (1" in pg.evaluate("() => window.EXAM_APP.report()"))
        pg.reload()
        ok("drop: dropped questions stay out after reload", two[0] not in pg.evaluate("() => window.EXAM_APP.liveIds()"))

        # Review schedule: a question counts once per day, comes back after 1 then 3 days, and retires on the third day.
        sch = pg.evaluate("""() => { const A = window.EXAM_APP, D = 864e5, cut = A.cutoff();
            const sod = (t, n) => { const d = new Date(t); return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n).getTime(); };
            const t0 = sod(cut ? cut - 20 * D : Date.UTC(2030, 0, 10), 0) + 10 * 3600e3;   // 10:00, well before the cutoff
            const h = {n:0, c:0, box:0}, r = {};
            A.sched(h, true, 'sure', false, t0); A.sched(h, true, 'sure', false, t0 + 3600e3); A.sched(h, true, 'sure', false, t0 + 7200e3);
            r.sameDay = [h.box, h.due === sod(t0, 1)];
            A.sched(h, true, 'sure', false, sod(t0, 1) + 9 * 3600e3); r.day2 = [h.box, h.due === sod(t0, 4)];
            A.sched(h, true, 'guess', false, sod(t0, 4) + 9 * 3600e3); r.guess = [h.box, h.due === sod(t0, 5)];
            A.sched(h, true, 'sure', true, sod(t0, 5) + 9 * 3600e3); r.hint = [h.box, h.due === sod(t0, 6)];
            A.sched(h, true, 'sure', false, sod(t0, 6) + 9 * 3600e3); r.day3 = [h.box, h.due, h.done];
            A.sched(h, false, 'sure', false, sod(t0, 7) + 9 * 3600e3); r.miss = [h.box, h.days.length, h.due === sod(t0, 7) + 9 * 3600e3];
            if (cut) {
              const g = {n:0, c:0, box:0}; A.sched(g, true, 'sure', false, cut - 2 * 3600e3); r.capped = g.due === cut;
              const a = {n:0, c:0, box:0}, at = cut + 3600e3; A.sched(a, true, 'guess', false, at); r.afterGuess = a.due === at;
              const b = {n:0, c:0, box:0}; A.sched(b, true, 'sure', false, cut + 3600e3); r.afterSure = b.due === null;
            }
            return r; }""")
        ok("review: answering right three times on one day counts once", sch["sameDay"] == [1, True], str(sch["sameDay"]))
        ok("review: a second day sends it 3 days ahead", sch["day2"] == [2, True], str(sch["day2"]))
        ok("review: a right guess or a hinted answer comes back the next day without a step up",
           sch["guess"] == [2, True] and sch["hint"] == [2, True], f"{sch['guess']} {sch['hint']}")
        ok("review: a third separate day retires it", sch["day3"] == [3, None, True], str(sch["day3"]))
        ok("review: a miss brings it back now and restarts the count", sch["miss"] == [0, 0, True], str(sch["miss"]))
        if "capped" in sch:
            ok("review: nothing is scheduled after the cutoff before the exam",
               sch["capped"] and sch["afterGuess"] and sch["afterSure"], str({k: sch[k] for k in ("capped", "afterGuess", "afterSure")}))

        # Short answers: marking yourself "missed" puts the question in review; after the model answer, no hint or rating.
        sa = by_type.get("sa")
        if sa:
            pg.evaluate("id => window.EXAM_APP.start([id])", sa["id"])
            pg.fill("#sa-in", "I am not sure about this one.")
            pg.click("[data-act='check']")
            ok("short answer: no confidence rating or hint once the model answer is shown",
               pg.query_selector(".conf") is None and pg.query_selector("[data-act='hint']") is None)
            pg.click("[data-self='miss']")
            h = pg.evaluate("id => window.EXAM_APP.hist(id)", sa["id"])
            ok("short answer: marking it missed puts it in review", bool(h) and h["last"] is False and h["due"] is not None, str(h)[:120])

        # Weak-spot star in a mixed set: before the answer, it must not reveal which term the student marked.
        terms_multi = [t for g in data["groups"] for t in g["terms"]]
        if len(terms_multi) > 1:
            leak = pg.evaluate("""() => { const A = window.EXAM_APP, Q = window.EXAM.questions;
                const was = A.weakTerms();
                const q = Q.find(x => (x.terms || []).length && was.includes(x.terms[0]) && A.liveIds().includes(x.id));
                if (!q) return null;
                const others = Q.filter(x => x.id !== q.id && !(x.terms || []).includes(q.terms[0])).slice(0, 2).map(x => x.id);
                A.start([q.id, ...others]);
                const before = document.querySelector("[data-act='weak']");
                return {t: q.terms[0], was, pressed: before ? before.getAttribute('aria-pressed') : null, text: before ? before.title : ''}; }""")
            if leak:
                ok("weak spots: in a mixed set the star does not reveal a marked term before the answer",
                   leak["pressed"] == "false" and leak["t"] not in leak["text"], str(leak)[:160])

        # Confidence counts leave out dropped questions; the overview shows how many were dropped and can restore them.
        pg.evaluate("() => window.EXAM_APP.home()")
        drop_now = pg.evaluate("() => window.EXAM_APP.dropped()")
        c_ids = [q["id"] for q in qs if q["type"] in ("mc", "tf") and q["id"] not in drop_now][:1]
        if c_ids:
            q = next(x for x in qs if x["id"] == c_ids[0])
            pg.evaluate("id => window.EXAM_APP.start([id])", q["id"])
            if pg.query_selector("[data-conf='sure']"):
                pg.click("[data-conf='sure']")
            key = q["a"] if q["type"] == "mc" else (0 if q["a"] else 1)
            pg.click(f".opt[data-opt='{key}']")
            pg.click("[data-act='check']")
            n_before = pg.evaluate("() => window.EXAM_APP.cal().sure.n")
            pg.click("[data-act='drop']")
            ok("confidence counts leave out a dropped question", pg.evaluate("() => window.EXAM_APP.cal().sure.n") == n_before - 1,
               f"{n_before} -> {pg.evaluate('() => window.EXAM_APP.cal().sure.n')}")
        pg.evaluate("() => window.EXAM_APP.home()")
        nd = len(pg.evaluate("() => window.EXAM_APP.dropped()"))
        ok("the overview shows how many questions were dropped", pg.query_selector(".dropline") is not None
           and str(nd) in pg.inner_text(".dropline"))
        pg.click("[data-h='restore']")
        pg.click("#modal .btn.primary")
        ok("'Restore all' brings dropped questions back", pg.evaluate("() => window.EXAM_APP.dropped()") == []
           and len(pg.evaluate("() => window.EXAM_APP.liveIds()")) == n0)
        if pg.evaluate("() => window.EXAM.groups.flatMap(g => g.terms).filter(t => !window.EXAM_APP.termQ(t).length).length"):
            ok("terms with no questions stay on the overview, marked as such", pg.query_selector(".tile.empty") is not None)
        if any(q.get("rd") for q in qs):
            rd = next(q for q in qs if q.get("rd"))
            pg.evaluate("id => window.EXAM_APP.start([id])", rd["id"])
            ok("questions with no lecture source are tagged", "no lecture source" in pg.inner_text(".qmeta").lower())
        pg.evaluate("() => window.EXAM_APP.home()")

        if data.get("notes"):
            pg.click("#notesBtn")
            seen = 0
            for _ in range(len(data["notes"])):
                body = pg.inner_text(".note-body") if pg.query_selector(".note-body") else ""
                seen += bool(body.strip()) and "**" not in body
                nxt = pg.query_selector("[data-nn]:not([disabled]).primary")
                if not nxt:
                    break
                nxt.click()
            ok("every note opens and renders (no raw **markdown**)", seen == len(data["notes"]), f"{seen}/{len(data['notes'])}")
            pg.screenshot(path=os.path.join(shots, "desktop-6-notes.png"), full_page=True)

        pg.evaluate("() => window.EXAM_APP.home()")
        lede0 = size(pg, ".hero p.lede")
        pg.click("#textBtn")
        pg.click("#fsUp")
        pg.click("#fsUp")
        label = pg.inner_text("#fsVal")
        ok("font size changes the overview text", (size(pg, ".hero p.lede") or 0) > (lede0 or 0), f"{lede0} -> {size(pg, '.hero p.lede')}")
        pg.keyboard.press("Escape")
        pg.evaluate("id => window.EXAM_APP.start([id])", qs[0]["id"])
        ok("font size changes the question text", (size(pg, ".stem") or 0) > (base_stem or 0), f"{base_stem} -> {size(pg, '.stem')}")
        ok("font size leaves buttons alone", size(pg, "[data-act='dk']") == 14 or size(pg, "[data-act='dk']") is None)
        if data.get("notes"):
            pg.click("#notesBtn")
            ok("font size changes the notes", (size(pg, ".note-body") or 0) > 18)
        pg.reload()
        ok("font size is remembered after reload", pg.inner_text("#fsVal") == label, label)
        ok("progress is saved after reload", pg.evaluate("() => window.EXAM_APP.attempted()") > 0)
        pg.click("#textBtn")
        pg.click("#fsVal")
        bg0 = pg.evaluate("() => getComputedStyle(document.body).backgroundColor")
        pg.click("#themeBtn")
        ok("dark mode switches colours", pg.evaluate("() => getComputedStyle(document.body).backgroundColor") != bg0)
        pg.click("#themeBtn")
        ctx.close()

        ph = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        m = ph.new_page()
        watch(m, "phone")
        m.goto(url)
        m.evaluate("() => localStorage.clear()")
        m.reload()
        ok("phone: overview fits the width", no_overflow(m))
        ok("phone: top bar stays on one row", m.evaluate("() => document.querySelector('.topbar').getBoundingClientRect().height") <= 72)
        m.screenshot(path=os.path.join(shots, "phone-1-home.png"))
        q0 = by_type.get("mc") or qs[0]
        m.evaluate("id => window.EXAM_APP.start([id])", q0["id"])
        ok("phone: question fits the width", no_overflow(m))
        m.screenshot(path=os.path.join(shots, "phone-2-question.png"), full_page=True)
        m.click("[data-act='dk']")
        ok("phone: feedback fits the width", no_overflow(m))
        m.click("#textBtn")
        for _ in range(9):
            if m.is_enabled("#fsUp"):
                m.click("#fsUp")
        m.keyboard.press("Escape")
        wide = m.evaluate("""() => { const A = window.EXAM_APP, Q = window.EXAM.questions, wide = [];
            A.start(Q.map(q => q.id));
            Q.forEach((q, i) => { A.go(i); if (document.documentElement.scrollWidth > window.innerWidth + 1) wide.push(q.id); });
            return wide; }""")
        ok("phone: every question fits the width at the largest font", not wide, ", ".join(wide[:10]))
        m.evaluate("id => window.EXAM_APP.start([id])", q0["id"])
        m.screenshot(path=os.path.join(shots, "phone-3-largest-font.png"), full_page=True)
        if data.get("notes"):
            m.click("#notesBtn")
            inner = []
            for _ in range(len(data["notes"])):
                ok_w = no_overflow(m)
                inner += m.evaluate("""() => [...document.querySelectorAll('.note-body table')].filter(t => {
                    const box = t.parentElement; return t.scrollWidth > box.clientWidth + 1 || t.getBoundingClientRect().right > window.innerWidth + 1; })
                    .map(t => document.querySelector('.note-view h1').textContent.slice(0, 40))""")
                if not ok_w:
                    inner.append("page overflow")
                nxt = m.query_selector("[data-nn]:not([disabled]).primary")
                if not nxt:
                    break
                nxt.click()
            ok("phone: notes and their tables fit the width at the largest font", not inner, "; ".join(inner[:5]))
        m.emulate_media(color_scheme="dark")
        m.evaluate("() => { localStorage.clear(); }")
        m.reload()
        m.screenshot(path=os.path.join(shots, "phone-4-dark.png"))
        ph.close()
        browser.close()
    ok("no JavaScript errors", not errors, "; ".join(errors[:5]))
    ok("the page makes no network requests (works offline)", not external, ", ".join(sorted(set(external))[:3]))


def main():
    project_dir(sys.argv)
    cfg = load_json(CONFIG)
    path = page_file(cfg)
    if not os.path.exists(path):
        print(f"ERROR: {path} not found. Run build_app.py first.")
        sys.exit(2)
    with open(path, encoding="utf-8") as f:
        html = f.read()
    shots = os.path.join("reports", "screens")
    os.makedirs(shots, exist_ok=True)
    data = static_checks(html)
    browser = "not run"
    if data:
        try:
            import playwright  # noqa: F401
            try:
                run_browser(path, data, shots)
                browser = "run"
            except Exception as e:  # a crash in the test is itself a failure to look at
                ok("browser test ran to the end", False, f"{type(e).__name__}: {str(e)[:400]}")
                browser = "crashed"
        except ImportError:
            browser = "skipped: Playwright is not installed (pip install playwright && python -m playwright install chromium)"
    fails = [r for r in RESULTS if not r[0]]
    lines = [f"# App test: {path}", "", f"Browser test: {browser}.", f"{len(RESULTS) - len(fails)} passed, {len(fails)} failed.", ""]
    lines += [f"- {'PASS' if good else '**FAIL**'} {name}" + (f": {detail}" if detail and not good else "") for good, name, detail in RESULTS]
    if os.path.isdir(shots):
        lines += ["", "Screenshots: " + ", ".join(sorted(os.listdir(shots)))]
    with open(os.path.join("reports", "app-test.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    for good, name, detail in RESULTS:
        if not good:
            print(f"  FAIL {name}" + (f": {detail}" if detail else ""))
    print(f"{len(RESULTS) - len(fails)} passed, {len(fails)} failed. Browser test: {browser}. Report: reports/app-test.md")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
