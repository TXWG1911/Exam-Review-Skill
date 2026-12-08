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

    def watch(pg, tag):
        pg.on("pageerror", lambda e: errors.append(f"{tag}: {e}"))
        pg.on("console", lambda m: errors.append(f"{tag} console: {m.text}") if m.type == "error" and "net::ERR" not in m.text and "Failed to load resource" not in m.text else None)
        pg.route(re.compile(r"https?://fonts\.(googleapis|gstatic)\.com/.*"), lambda r: r.abort())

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
            pg.click("[data-act='check']")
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
            ok("phone: notes fit the width", no_overflow(m))
        m.emulate_media(color_scheme="dark")
        m.evaluate("() => { localStorage.clear(); }")
        m.reload()
        m.screenshot(path=os.path.join(shots, "phone-4-dark.png"))
        ph.close()
        browser.close()
    ok("no JavaScript errors", not errors, "; ".join(errors[:5]))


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
