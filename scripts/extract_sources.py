#!/usr/bin/env python3
"""Extract the text of every course material listed in exam_config.json, page by page
(PDF), slide by slide (PPTX) or chapter by chapter (EPUB), so quotes can be checked.

Usage: python3 scripts/extract_sources.py [PROJECT_DIR] [--force]

Writes .cache/sources/index.json, one JSON cache per file, and a plain-text copy per
file under .cache/sources/text/ (with '=== p.3 ===' headers) for reading and grep.
Standard library only; PDFs use `pdftotext` (poppler) or the `pypdf` package.
"""
import html
import os
import re
import shutil
import subprocess
import sys
import zipfile
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CACHE, CONFIG, die, load_json, project_dir, save_json  # noqa: E402

TEXT_EXT = {".txt", ".md", ".markdown"}
SUPPORTED = {".pdf", ".pptx", ".docx", ".html", ".htm", ".epub"} | TEXT_EXT
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic", ".bmp", ".tif", ".tiff"}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        elif tag in ("p", "br", "div", "li", "h1", "h2", "h3", "h4", "tr", "section"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_text(s):
    p = _Text()
    p.feed(s)
    return html.unescape("".join(p.out))


def pdf_units(path):
    if shutil.which("pdftotext"):
        r = subprocess.run(["pdftotext", "-enc", "UTF-8", path, "-"], capture_output=True)
        if r.returncode == 0:
            pages = r.stdout.decode("utf-8", "replace").split("\f")
            if pages and not pages[-1].strip():
                pages = pages[:-1]
            return [{"loc": f"p.{i + 1}", "text": t} for i, t in enumerate(pages)]
    try:
        from pypdf import PdfReader
    except ImportError:
        die("cannot read PDFs: install poppler (pdftotext) or `pip install pypdf`")
    reader = PdfReader(path)
    return [{"loc": f"p.{i + 1}", "text": pg.extract_text() or ""} for i, pg in enumerate(reader.pages)]


def _xml_text(data, tag):
    root = ET.fromstring(data)
    return [el.text or "" for el in root.iter() if el.tag.endswith(tag)]


def pptx_units(path):
    units = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        slides = sorted((n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                        key=lambda n: int(re.findall(r"\d+", n)[-1]))
        for n in slides:
            num = int(re.findall(r"\d+", n)[-1])
            root = ET.fromstring(z.read(n))
            paras = []
            for p in root.iter():
                if p.tag.endswith("}p"):
                    paras.append("".join(t.text or "" for t in p.iter() if t.tag.endswith("}t")))
            text = "\n".join(paras)
            note = f"ppt/notesSlides/notesSlide{num}.xml"
            if note in names:
                text += "\n[speaker notes]\n" + " ".join(_xml_text(z.read(note), "}t"))
            units.append({"loc": f"slide {num}", "text": text})
    return units


def docx_units(path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    paras = []
    for p in root.iter():
        if p.tag.endswith("}p"):
            paras.append("".join(t.text or "" for t in p.iter() if t.tag.endswith("}t")))
    return [{"loc": "all", "text": "\n".join(paras)}]


def _epub_spine(z):
    """Chapter files in the book's reading order (the OPF spine), not file-name order."""
    import posixpath
    import xml.etree.ElementTree as ET
    try:
        cont = ET.fromstring(z.read("META-INF/container.xml"))
        opf = next(e.get("full-path") for e in cont.iter() if e.tag.endswith("rootfile"))
        root = ET.fromstring(z.read(opf))
        base = posixpath.dirname(opf)
        man = {e.get("id"): e.get("href") for e in root.iter() if e.tag.endswith("}item")}
        order = [man.get(e.get("idref")) for e in root.iter() if e.tag.endswith("}itemref")]
        names = set(z.namelist())
        out = []
        for h in order:
            if not h:
                continue
            n = posixpath.normpath(posixpath.join(base, h.split("#")[0]))
            if n in names and n not in out:
                out.append(n)
        return out
    except (KeyError, StopIteration, ET.ParseError):
        return []


def epub_units(path):
    units = []
    with zipfile.ZipFile(path) as z:
        docs = _epub_spine(z) or sorted(n for n in z.namelist() if n.lower().endswith((".xhtml", ".html", ".htm")))
        for n in docs:
            t = html_text(z.read(n).decode("utf-8", "replace"))
            if t.strip():
                units.append({"loc": f"ch {len(units) + 1}", "text": t, "part": n})
    return units or [{"loc": "all", "text": ""}]


def extract(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return pdf_units(path)
    if ext == ".pptx":
        return pptx_units(path)
    if ext == ".docx":
        return docx_units(path)
    if ext == ".epub":
        return epub_units(path)
    with open(path, encoding="utf-8", errors="replace") as f:
        raw = f.read()
    if ext in (".html", ".htm"):
        raw = html_text(raw)
    return [{"loc": "all", "text": raw}]


def walk(entry):
    path = entry["path"]
    if os.path.isdir(path):
        for d, _, files in os.walk(path):
            for fn in sorted(files):
                yield os.path.join(d, fn)
    elif os.path.exists(path):
        yield path
    else:
        print(f"  ! listed in materials but missing: {path}")


def main():
    project_dir(sys.argv)
    force = "--force" in sys.argv
    cfg = load_json(CONFIG)
    mats = cfg.get("materials") or []
    if not mats:
        die("exam_config.json has no 'materials'")
    os.makedirs(os.path.join(CACHE, "text"), exist_ok=True)
    idx_path = os.path.join(CACHE, "index.json")
    old = load_json(idx_path, {"files": {}})["files"]
    files, images, skipped = {}, [], []
    for entry in mats:
        for p in walk(entry):
            rel = os.path.relpath(p).replace("\\", "/")
            ext = os.path.splitext(p)[1].lower()
            if ext in IMAGE_EXT:
                images.append(rel)
                continue
            if ext not in SUPPORTED or os.path.basename(p).startswith((".", "~$")):
                skipped.append(rel)
                continue
            st = os.stat(p)
            stamp = f"{int(st.st_mtime)}-{st.st_size}"
            cache = re.sub(r"[^A-Za-z0-9._-]+", "_", rel) + ".json"
            if not force and rel in old and old[rel].get("stamp") == stamp and os.path.exists(os.path.join(CACHE, cache)):
                files[rel] = old[rel]
                files[rel]["kind"] = entry.get("kind", "other")
                continue
            units = extract(p)
            chars = sum(len(u["text"].strip()) for u in units)
            save_json(os.path.join(CACHE, cache), {"file": rel, "units": units})
            with open(os.path.join(CACHE, "text", cache[:-5] + ".txt"), "w", encoding="utf-8") as f:
                for u in units:
                    f.write(f"=== {u['loc']} ===\n{u['text'].strip()}\n\n")
            files[rel] = {"cache": cache, "kind": entry.get("kind", "other"), "units": len(units),
                          "chars": chars, "stamp": stamp}
            low = len(units) and chars / len(units) < 40
            print(f"  {rel}: {len(units)} unit(s), {chars} characters" + ("  <- little text: scanned? transcribe it to .md" if low else ""))
    save_json(idx_path, {"files": files})
    print(f"Extracted {len(files)} file(s) into {CACHE}/ (plain text in {CACHE}/text/).")
    if images:
        print(f"Images are not extracted ({len(images)}): transcribe any you need to cite into a .md file "
              f"next to them, with the page or slide in the file, and add it to materials.")
    if skipped:
        print(f"Skipped unsupported files: {', '.join(skipped[:8])}{' ...' if len(skipped) > 8 else ''}")


if __name__ == "__main__":
    main()
