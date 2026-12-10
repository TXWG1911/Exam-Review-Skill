"""Shared helpers for the exam-practice scripts. Standard library only."""
import hashlib
import json
import os
import re
import sys
import unicodedata

CONFIG = "exam_config.json"
SCOPE = "scope.json"
PAST = "past.json"
BANK = "bank.json"
NOTES = "notes.json"
REJECTED = "rejected.json"
CACHE = os.path.join(".cache", "sources")
TYPES = ("mc", "ma", "tf", "dd", "num", "sa")
FLAGS = ("ambiguous", "unsupported", "meta", "flawed")
VERSION = "2.0"  # recorded in reports and in the built page, so a project's results can be traced to the scripts that made them


def die(msg, code=2):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def load_json(path, default=None):
    if not os.path.exists(path):
        if default is not None:
            return default
        die(f"{path} not found")
    with open(path, encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError as e:
            die(f"{path} is not valid JSON: {e}")


def save_json(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def project_dir(argv):
    """First positional argument, or the current directory."""
    args = [a for a in argv[1:] if not a.startswith("--")]
    root = os.path.abspath(args[0] if args else ".")
    if not os.path.exists(os.path.join(root, CONFIG)):
        die(f"no {CONFIG} in {root}. Run the settings step first.")
    os.chdir(root)
    return root


# ---------- text normalisation ----------
_QUOTES = {"‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
           "“": '"', "”": '"', "„": '"', "″": '"',
           "–": "-", "—": "-", "−": "-", "‐": "-", "‑": "-",
           "­": "", "…": "..."}


def clean(s):
    s = unicodedata.normalize("NFKC", str(s))
    for k, v in _QUOTES.items():
        s = s.replace(k, v)
    return s


def _fold(s):
    """NFKC, typographic quotes and dashes made plain, case folded, accents removed.
    Letters of every script are kept (Greek, Cyrillic, Chinese...), so non-English
    materials can be checked too."""
    s = clean(s).casefold()
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]")


def alnum(s):
    """Letters and digits only (any script), lower case, accents removed. Makes quote
    matching immune to line breaks, hyphenation, spacing and punctuation differences in
    PDF text, while still requiring the same words in the same order."""
    return re.sub(r"[\W_]", "", _fold(s))


def words(s):
    """Words of a text. In Chinese, Japanese and Korean each character counts as a word,
    since those scripts do not separate words with spaces."""
    out = []
    for w in re.findall(r"[^\W_]+", _fold(s)):
        if _CJK.search(w):
            out.extend(_CJK.findall(w))
            rest = _CJK.sub(" ", w).split()
            out.extend(rest)
        else:
            out.append(w)
    return out


def quote_segments(quote):
    """Split a quote on ellipses; each segment must appear in order."""
    q = clean(quote).strip().strip('"').strip()
    q = re.sub(r"\[\s*\.\.\.\s*\]", "...", q)
    return [p for p in (alnum(x) for x in q.split("...")) if p]


def find_quote(text, quote):
    """Return True if every ellipsis-separated segment of quote appears in text, in order."""
    hay = alnum(text)
    pos = 0
    segs = quote_segments(quote)
    if not segs:
        return False
    for seg in segs:
        i = hay.find(seg, pos)
        if i < 0:
            return False
        pos = i + len(seg)
    return True


def longest_run(text, quote):
    """Length of the longest stretch of the quote found in text (alnum chars), for error messages."""
    from difflib import SequenceMatcher
    a, b = alnum(text), alnum(quote)
    if not a or not b:
        return 0, len(b)
    m = SequenceMatcher(None, a, b, autojunk=False).find_longest_match(0, len(a), 0, len(b))
    return m.size, len(b)


# ---------- locators ----------
_LOC = re.compile(r"^\s*(pp?|pages?|slides?|s|ch|chapters?)\.?\s*(\d+)(?:\s*[-–]\s*(\d+))?", re.I)


def parse_loc(loc):
    """'p.12', 'pp. 12-13', 'slide 5', 'slides 5-6', 'ch 3' -> ('p', [12, 13]).
    Anything else (e.g. 'all', a section name) -> (None, [])."""
    m = _LOC.match(clean(loc or ""))
    if not m:
        return None, []
    kind = m.group(1).lower()
    kind = "p" if kind.startswith("p") else "slide" if kind.startswith("s") else "ch"
    a = int(m.group(2))
    b = int(m.group(3) or a)
    if b < a or b - a > 20:
        return kind, [a]
    return kind, list(range(a, b + 1))


def unit_key(loc):
    kind, nums = parse_loc(loc)
    return (kind, nums[0]) if kind else (None, None)


# ---------- sources ----------
def load_sources():
    idx_path = os.path.join(CACHE, "index.json")
    if not os.path.exists(idx_path):
        die("no extracted sources. Run scripts/extract_sources.py first.")
    idx = load_json(idx_path)
    out = {}
    for rel, meta in idx.get("files", {}).items():
        data = load_json(os.path.join(CACHE, meta["cache"]))
        meta = dict(meta)
        meta["units"] = data["units"]
        out[norm_path(rel)] = meta
    return out


def norm_path(p):
    return clean(p).replace("\\", "/").strip().lstrip("./").lower()


def resolve_file(sources, name):
    """Match a cited file name to an extracted source: exact path, then unique basename, then unique stem."""
    n = norm_path(name)
    if n in sources:
        return n
    base = n.rsplit("/", 1)[-1]
    hits = [k for k in sources if k.rsplit("/", 1)[-1] == base]
    if len(hits) == 1:
        return hits[0]
    stem = base.rsplit(".", 1)[0]
    hits = [k for k in sources if k.rsplit("/", 1)[-1].rsplit(".", 1)[0] == stem]
    return hits[0] if len(hits) == 1 else None


def units_for(meta, loc):
    """Units a locator points to. Files kept as one unit ('all') accept any locator."""
    units = meta["units"]
    if len(units) == 1 and units[0]["loc"] == "all":
        return units
    kind, nums = parse_loc(loc)
    if not kind:
        return []
    want = {(kind, n) for n in nums}
    return [u for u in units if unit_key(u["loc"]) in want]


def check_src(sources, src):
    """Validate one {file, loc, quote}. Returns (ok, message, resolved_file)."""
    if not isinstance(src, dict):
        return False, "source must be an object with file, loc and quote", None
    f, loc, quote = src.get("file"), src.get("loc"), src.get("quote")
    if not f or not loc or not quote:
        return False, "source needs file, loc and quote", None
    key = resolve_file(sources, f)
    if not key:
        return False, f"cited file '{f}' is not among the extracted materials", None
    if len(words(quote)) < 4:
        return False, "quote is too short to check (use at least 4 words)", key
    meta = sources[key]
    units = units_for(meta, loc)
    if not units:
        return False, f"locator '{loc}' does not exist in {f} (it has {meta['units'][0]['loc']} to {meta['units'][-1]['loc']})", key
    brackets = [b for b in re.findall(r"\[([^\]]*)\]", clean(quote)) if not re.fullmatch(r"\s*\.\.\.\s*", b)]
    if brackets:
        # A bracket is fine only if the source itself prints it, e.g. a slide quoting "[A]ll real democracy".
        printed = [u for u in units if all(re.sub(r"\s+", "", "[" + b + "]") in re.sub(r"\s+", "", clean(u["text"])) for b in brackets)]
        if not printed:
            return False, "quote contains an editorial [bracket] that is not in the source; quote verbatim and use ... to skip text", key
        units = printed
    if any(find_quote(u["text"], quote) for u in units):
        return True, "", key
    elsewhere = [u["loc"] for u in meta["units"] if find_quote(u["text"], quote)]
    if elsewhere:
        return False, f"quote not on {loc} but found on {', '.join(elsewhere[:3])}; fix the locator", key
    best = max((longest_run(u["text"], quote) for u in units), default=(0, 1))
    return False, f"quote not found on {loc} (longest matching stretch {best[0]}/{best[1]} characters); copy it exactly", key


# ---------- questions ----------
def answer_text(q):
    t = q.get("type")
    try:
        if t == "mc":
            return str(q["opts"][q["a"]])
        if t == "ma":
            return " | ".join(str(q["opts"][i]) for i in sorted(q["a"]))
        if t == "tf":
            return "True" if q["a"] else "False"
        if t == "dd":
            return " | ".join(str(b["opts"][b["a"]]) for b in q["blanks"])
        if t == "num":
            return str(q["a"])
        if t == "sa":
            return str(q["a"])
    except (KeyError, IndexError, TypeError):
        return ""
    return ""


GRADED = ("type", "q", "opts", "a", "blanks", "tol")
GRADED_IF_PRESENT = ("points", "match", "unit")


def _h(keep):
    return hashlib.sha1(json.dumps(keep, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def content_hash(q):
    """Fingerprint of everything that decides what counts as right: stem, options, key,
    rows, tolerance, unit, short-answer points. Hints, explanations, sources and tags are
    left out, so polishing them does not undo verification."""
    keep = {k: q.get(k) for k in GRADED}
    keep.update({k: q[k] for k in GRADED_IF_PRESENT if k in q})
    return _h(keep)


def legacy_hashes(q):
    """Earlier forms of content_hash, so banks verified with older copies of the scripts
    can be migrated instead of re-checked: (1) without 'unit'; (2) a project variant that
    always serialised points and match, as null when absent."""
    one = {k: q.get(k) for k in GRADED}
    one.update({k: q[k] for k in ("points", "match") if k in q})
    two = {k: q.get(k) for k in GRADED + ("points", "match")}
    return {_h(one), _h(two)} - {content_hash(q)}


def stem_text(q):
    s = q.get("q", "")
    if q.get("type") == "dd":
        s += " " + " ".join(b.get("label", "") for b in q.get("blanks", []))
    return s
