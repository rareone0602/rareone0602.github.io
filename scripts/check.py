#!/usr/bin/env python3
"""Check the homepage against the authoritative CV source, record by record.

The CV repository (~/Research/cv, or $CV_DIR) is only read. The checks are:
  1. Header: the name, the line under it and the contact links match main.tex.
  2. Every publication, education entry, experience entry and service row matches its main.tex
     record field by field and in order: titles, names and dates keep their case, and links
     pair with the right paper.
  3. No invented text: every text fragment on the page is either main.tex text or a short
     list of page chrome.
  4. Metadata: the description, Open Graph text and JSON-LD are derived from main.tex.
  The one section not from main.tex, "projects & tools", must match PROJECTS below exactly:
  that list is the source for it, and each entry points at a public repository or page.
  5. Integrity: fragment links resolve, <time> attributes agree with their text, the footer date
     equals the sitemap's lastmod, and the CV PDF is byte-identical to main.pdf.
  6. A denylist of words that must not appear in any published file, read from a file kept
     outside this repository ($HOMEPAGE_DENYLIST, default ~/.config/homepage-site/denylist.txt,
     one word per line). The check fails when that file is missing.
  7. Print and pencil (STYLE.md section 3): the record (each paper's title, authors and venue,
     the projects' names, the entries and the facts) sits inside the kit's .print class, and
     phy's own words (the name, the intro, the contacts, the contents line, the headings, the
     research interests, the projects' descriptions, the links and badge beside a record, and
     the footer) do not. Both faces are preloaded.

`check.py --self-test` mutates the page in known ways and confirms that each mutation fails.
Exit status is 0 when every check passes and 1 otherwise.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CV_DIR = Path(os.environ.get("CV_DIR", Path.home() / "Research" / "cv"))
DENYLIST = Path(os.environ.get("HOMEPAGE_DENYLIST",
                               Path.home() / ".config" / "homepage-site" / "denylist.txt"))
PDF_NAME = "cv.pdf"
KIT = "/phy_friends/lib/style/site/"
FONTS = ["fonts/ShantellSans-Latin.woff2", "fonts/PhyPrint-Latin.woff2"]  # The hand, then the print.
KIT_FILES = {"phy.css", "graphite.js", *FONTS}
ALLOWED_EXTERNAL = {
    "https://rareone0602.github.io/",
    "https://rareone0602.github.io/og.png",
    "https://openfontlicense.org/",
    "https://www.gust.org.pl/fonts/licenses/GUST-FONT-LICENSE.txt",
}
SITE = "https://rareone0602.github.io/"
TRACKED = set(subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)
              .stdout.decode().split("\0")) - {""}
# The projects & tools section: (title, description, [(url, label)]). Each URL is public.
PROJECTS_HEADING = "projects & tools"
PROJECTS = [
    ("Sampling Demons", "Code for the ICLR 2025 paper, and its project page",
     [("https://github.com/rareone0602/demon", "code"),
      ("https://rareone0602.github.io/Demon_page/", "project page")]),
    ("Differentiable shadow estimation", "Core module of the BMVC 2023 paper",
     [("https://github.com/rareone0602/BMVC-shadow", "code")]),
]
ALLOWED_EXTERNAL |= {url for _, _, links in PROJECTS for url, _ in links}
# Page text that is not CV content: labels, the footer and the CV link.
CHROME = {
    "cv (pdf)", "updated", "set in Shantell Sans, by Shantell Martin and Arrow Type, under the",
    "SIL Open Font License", "rareone0602.github.io", "oral", PROJECTS_HEADING,
    "the record in New Computer Modern Book, by Antonis Tsolomitis, as PhyPrint under the", "GUST Font License",
} | {t for title, desc, links in PROJECTS for t in [title, desc] + [label for _, label in links]}
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
VOID = {"meta", "link", "br", "img", "input", "hr", "source", "area", "base", "col", "wbr"}


# ---------------------------------------------------------------- the page as a tree

@dataclass
class Node:
    tag: str
    attrs: dict
    children: list = field(default_factory=list)
    parent: "Node | None" = None

    def text(self) -> str:
        parts = []
        for c in self.children:
            parts.append(c if isinstance(c, str) else c.text())
        return "".join(parts)

    def clean(self) -> str:
        return norm(self.text())

    def classes(self) -> set:
        return set(self.attrs.get("class", "").split())

    def walk(self):
        for c in self.children:
            if isinstance(c, Node):
                yield c
                yield from c.walk()

    def find_all(self, tag=None, cls=None):
        return [n for n in self.walk()
                if (tag is None or n.tag == tag) and (cls is None or cls in n.classes())]

    def find(self, tag=None, cls=None):
        found = self.find_all(tag, cls)
        return found[0] if found else None

    def kids(self, tag=None):
        return [c for c in self.children if isinstance(c, Node) and (tag is None or c.tag == tag)]


class TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {})
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: (v or "") for k, v in attrs}, parent=self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def parse(page: str) -> Node:
    b = TreeBuilder()
    b.feed(page)
    return b.root


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\u00a0", " ")).strip()


# ---------------------------------------------------------------- the CV source

def detex(s: str) -> str:
    """Turns the small TeX subset used in main.tex into plain text."""
    s = re.sub(r"(?<!\\)%.*", "", s)
    s = s.replace(r"\me", "P.-H. Yeh")
    s = re.sub(r"\\href\{[^}]*\}\{([^}]*)\}", r"\1", s)
    s = s.replace(r"\ ", " ").replace("~", " ").replace(r"\&", "&").replace("--", "–")
    s = re.sub(r"\\(textbf|small|large|LARGE)\{([^}]*)\}", r"\2", s)
    s = re.sub(r"\\(enspace|smallskip|medskip|par|small)\b", " ", s)
    s = re.sub(r"\\\\(\[[^\]]*\])?", "", s)
    return norm(s.replace("{", "").replace("}", ""))


def braced(src: str, i: int) -> tuple[str, int]:
    """Returns the brace-delimited group starting at src[i] and the index after it."""
    assert src[i] == "{", src[i:i + 20]
    depth = 0
    for j in range(i, len(src)):
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        if depth == 0:
            return src[i + 1:j], j + 1
    raise ValueError("unbalanced braces")


def macro_calls(src: str, names: list[str]) -> list[tuple[str, list[str]]]:
    """Returns (name, args) for each call of the given macros, in source order."""
    counts = {"pub": 4, "entry": 4, "job": 3, "note": 1, "section": 1}
    out = []
    for m in re.finditer(r"\\(" + "|".join(names) + r")(?![a-zA-Z])", src):
        i, args = m.end(), []
        for _ in range(counts[m.group(1)]):
            while src[i] in " \t\n":
                i += 1
            arg, i = braced(src, i)
            args.append(arg)
        out.append((m.group(1), args))
    return out


@dataclass
class CV:
    name: str
    tagline: str
    contacts: list          # [(url, text)]
    sections: list          # headings
    interests: str
    pubs: list              # [dict]
    education: list         # [dict]
    jobs: list              # [dict]
    facts: list             # [(label, value)]
    corpus: str             # all detexed body text, for fragment checks
    urls: set


def load_cv() -> CV:
    tex = (CV_DIR / "main.tex").read_text()
    body = tex[tex.index(r"\begin{document}"):]
    body = re.sub(r"(?<!\\)%.*", "", body)
    header = re.search(r"\\begin\{center\}(.*?)\\end\{center\}", body, re.S).group(1)
    name = detex(re.search(r"\\LARGE\\scshape ([^}]*)\}", header).group(1))
    tagline = detex(re.search(r"\\medskip\s*(.*?)\\par\\smallskip", header, re.S).group(1))
    contacts = re.findall(r"\\href\{([^}]*)\}\{([^}]*)\}", header)
    sections = [detex(a[0]) for n, a in macro_calls(body, ["section"])]
    interests = detex(re.search(r"\\section\{Research Interests\}(.*?)\\section", body, re.S).group(1))
    pubs = []
    for _, (title, authors, venue, links) in macro_calls(body, ["pub"]):
        badge = re.search(r"\\badge\{([^}]*)\}", venue)
        pubs.append({
            "title": detex(title), "authors": detex(authors),
            "venue": detex(re.sub(r"\\badge\{[^}]*\}", "", venue)),
            "badge": badge.group(1) if badge else None,
            "links": re.findall(r"\\href\{([^}]*)\}\{([^}]*)\}", links),
        })
    education, jobs = [], []
    for kind, args in macro_calls(body, ["entry", "note", "job"]):
        if kind == "entry":
            education.append({"what": detex(args[0]), "when": detex(args[1]), "sub": detex(args[2]),
                              "where": detex(args[3]), "note": None})
        elif kind == "note":
            education[-1]["note"] = detex(args[0])
        else:
            role, org, dates = (detex(a) for a in args)
            jobs.append({"what": role, "sub": org, "when": dates})
    facts = [(detex(a), detex(b)) for a, b in re.findall(r"\\textbf\{([^}]*)\}\s*&\s*(.*?)\\\\", body)]
    return CV(name, tagline, contacts, sections, interests, pubs, education, jobs, facts,
              detex(body), set(re.findall(r"\\href\{([^}]*)\}", body)))


def chrome_text(s: str) -> str:
    """A CV string as page chrome writes it: lower case (STYLE.md section 2)."""
    return s.lower()


# ---------------------------------------------------------------- the checks

def head_links(root: Node) -> list:
    head = root.find("head")
    return head.find_all("link") if head else []


def check_page(page: str, cv: CV, sitemap: str) -> list[str]:
    f: list[str] = []
    root = parse(page)
    body = root.find("body")
    expect = lambda ok, msg: ok or f.append(msg)  # noqa: E731

    # 1. Header.
    header = body.find("header")
    expect(header.find("h1").clean() == cv.name, "h1 is not the CV's name")
    expect(header.find("p", "intro").clean() == cv.tagline, "intro is not main.tex's line under the name, verbatim")
    contact = [(a.attrs.get("href"), a.clean()) for a in header.find("ul", "contact").find_all("a")]
    for (url, text), got in zip(cv.contacts, contact):
        expect(got == (url, chrome_text(text) if "." not in text else text), f"contact link {got} != {(url, text)}")
    for a in header.find("ul", "contact").find_all("a"):
        if a.attrs.get("href", "").startswith("https://"):
            expect(a.attrs.get("rel") == "me", f"profile link {a.attrs.get('href')} lacks rel=me")
    expect(len(contact) == len(cv.contacts) + 1 and contact[-1][0] == PDF_NAME, "contact line is not the CV's links plus the CV PDF")

    # Sections: the CV's headings, as chrome.
    h2s = [h.clean() for h in body.find_all("h2")]
    expect(sorted(h for h in h2s if h != PROJECTS_HEADING) == sorted(chrome_text(s) for s in cv.sections),
           f"section headings {h2s} differ from main.tex")
    sec = {h.attrs.get("id"): h.parent for h in body.find_all("h2")}

    interests = sec.get("interests")
    expect(interests is not None and interests.kids("p")[0].clean() == cv.interests, "research interests differ from main.tex")

    # 2. Publications.
    items = body.find("ol", "pubs").kids("li")
    expect(len(items) == len(cv.pubs), "publication count differs")
    for n, (li, pub) in enumerate(zip(items, cv.pubs), 1):
        ps = li.kids("p")
        expect(ps[0].clean() == pub["title"], f"publication {n}: title differs")
        expect(ps[1].clean() == pub["authors"], f"publication {n}: authors differ")
        expect([s.clean() for s in ps[1].find_all("strong")] == ["P.-H. Yeh"], f"publication {n}: own name not marked once")
        tail = ps[2].find("span", "tail")
        venue = norm("".join(c if isinstance(c, str) else c.text() for c in ps[2].children if c is not tail))
        expect(venue == pub["venue"].rstrip(", "), f"publication {n}: venue differs")
        badges = [s.clean() for s in tail.find_all("strong")] if tail else []
        expect(badges == ([chrome_text(pub["badge"])] if pub["badge"] else []), f"publication {n}: badge differs")
        links = [(a.attrs.get("href"), a.clean()) for a in (tail.find_all("a") if tail else [])]
        want = [(u, t if t.startswith("arXiv:") else chrome_text(t)) for u, t in pub["links"]]
        expect(links == want, f"publication {n}: links {links} != {want}")

    # Projects and tools.
    h2_ids = [h.attrs.get("id") for h in body.find_all("h2")]
    expect(len(h2_ids) == len(set(h2_ids)), "duplicate section ids")
    expect(len(body.find_all("ul", "projects")) == 1, "there must be exactly one projects list")
    s = sec.get("projects")
    lis = s.find("ul", "projects").kids("li") if s else []
    expect(len(lis) == len(PROJECTS), "projects: entry count differs from PROJECTS")
    for n, (li, (title, desc, links)) in enumerate(zip(lis, PROJECTS), 1):
        ps = li.kids("p")
        tail = ps[1].find("span", "tail")
        got_desc = norm("".join(c if isinstance(c, str) else c.text() for c in ps[1].children if c is not tail))
        expect(ps[0].clean() == title and got_desc == desc, f"projects {n}: text differs from PROJECTS")
        got_links = [(a.attrs.get("href"), a.clean()) for a in li.find_all("a")]
        expect(got_links == links, f"projects {n}: links {got_links} != {links}")

    # 7. Print and pencil: the record in print, phy's own words in the hand.
    def in_print(n):
        while n is not None:
            if "tail" in n.classes():
                return False
            if "print" in n.classes():
                return True
            n = n.parent
        return False
    record, hand = [], [header, body.find("nav"), body.find("footer")] + body.find_all("h2")
    hand += interests.kids("p") if interests else []
    for li in items:
        ps = li.kids("p")
        record += ps[:3]
        hand += ps[2].find_all("span", "tail")[:1]
    for li in lis:
        ps = li.kids("p")
        record.append(ps[0])
        hand.append(ps[1])
    for ul in body.find_all("ul", "entries"):
        record += ul.find_all("p")
    facts = body.find("dl", "facts")
    record += facts.kids("dd") if facts else []
    hand += facts.kids("dt") if facts else []
    for n in record:
        expect(in_print(n), f"record not in print: {n.clean()[:40]!r}")
    for n in filter(None, hand):
        expect(not in_print(n) and not n.find_all(cls="print"), f"phy's own words set in print: {n.clean()[:40]!r}")
    preloads = {l.attrs.get("href"): l.attrs for l in head_links(root) if l.attrs.get("rel") == "preload"}
    for font in FONTS:
        a = preloads.get(KIT + font, {})
        expect(a.get("as") == "font" and a.get("type") == "font/woff2" and "crossorigin" in a, f"{font} is not preloaded")

    # Education and experience.
    def entries(section_id, records, fields):
        s = sec.get(section_id)
        lis = s.find("ul", "entries").kids("li") if s else []
        expect(len(lis) == len(records), f"{section_id}: entry count differs")
        for n, (li, rec) in enumerate(zip(lis, records), 1):
            for k in fields:
                node = li.find("p", "note-line" if k == "note" else k)
                got = node.clean() if node else None
                want = rec[k]
                expect(got == want, f"{section_id} {n}: {k} {got!r} != {want!r}")
    entries("education", cv.education, ["what", "when", "sub", "where", "note"])
    entries("experience", cv.jobs, ["what", "sub", "when"])

    s = sec.get("service")
    dl = s.find("dl") if s else None
    got = list(zip([d.clean() for d in dl.kids("dt")], [d.clean() for d in dl.kids("dd")])) if dl else []
    expect(got == [(chrome_text(a), b) for a, b in cv.facts], "service, competitions & skills rows differ")

    # 3. No invented text.
    corpus = cv.corpus.lower()
    for node in [body] + list(body.walk()):
        if node.tag in ("script", "style"):
            continue
        for c in node.children:
            if not isinstance(c, str):
                continue
            t = norm(c).strip(" ·,–")
            if not t or node.tag == "time" and re.fullmatch(r"\d{1,2} [a-z]{3} \d{4}", t):
                continue
            if t in CHROME or t.lower() in corpus or re.fullmatch(r"cv \(pdf, \d+ kB\)", t):
                continue
            f.append(f"text not in main.tex or the chrome list: {t!r}")

    # 4. Metadata.
    head = root.find("head")
    metas = {m.attrs.get("name") or m.attrs.get("property"): m.attrs.get("content", "") for m in head.find_all("meta")}
    interests_lc = cv.interests[0].lower() + cv.interests[1:]
    expect(metas.get("description") == f"{cv.name}, {cv.tagline}. Research interests: {interests_lc}",
           "meta description is not built from main.tex")
    expect(metas.get("og:description") == f"{cv.tagline}.", "og:description is not main.tex's line under the name")
    expect(metas.get("og:title") == cv.name, "og:title is not the name")
    expect(head.find("title").clean() == f"{cv.name} · {cv.tagline}", "title is not built from main.tex")
    ld_scripts = [n for n in head.find_all("script") if n.attrs.get("type") == "application/ld+json"]
    expect(len(ld_scripts) == 1, "head must hold exactly one application/ld+json script")
    ld = json.loads(ld_scripts[0].text()) if ld_scripts else {}
    links = {l.attrs.get("rel"): l.attrs.get("href") for l in head.find_all("link")}
    expect(links.get("canonical") == SITE, "canonical is not the site root")
    expect(metas.get("og:url") == SITE, "og:url is not the site root")
    expect(metas.get("og:image") == SITE + "og.png", "og:image is not the site's og.png")
    expect(ld.get("url") == SITE, "JSON-LD url is not the site root")
    expect(ld.get("@type") == "Person" and ld.get("@context") == "https://schema.org", "JSON-LD is not a schema.org Person")
    expect(ld.get("name") == cv.name, "JSON-LD name differs")
    expect(ld.get("jobTitle") == cv.tagline.split(",")[0], "JSON-LD jobTitle differs")
    expect(ld.get("email") == next(u for u, _ in cv.contacts if u.startswith("mailto:")), "JSON-LD email differs")
    expect(ld.get("sameAs") == [u for u, _ in cv.contacts if u.startswith("https://")], "JSON-LD sameAs differs")
    expect(ld.get("affiliation", {}).get("name") == cv.education[0]["what"], "JSON-LD affiliation differs")
    expect([a["name"] for a in ld.get("alumniOf", [])] == [e["what"] for e in cv.education[1:]], "JSON-LD alumniOf differs")

    # 5. Links, fragments, times.
    ids = {n.attrs["id"] for n in root.walk() if "id" in n.attrs}
    nav = body.find("nav")
    for a in (nav.find_all("a") if nav else []):
        target = next((h for h in body.find_all("h2") if "#" + h.attrs.get("id", "") == a.attrs.get("href")), None)
        expect(target is not None and target.clean() == a.clean(), f"contents link {a.clean()!r} does not lead to its heading")
    for n in root.walk():
        url = n.attrs.get("href") or n.attrs.get("src")
        if not url:
            continue
        if url.startswith("#"):
            expect(url[1:] in ids, f"fragment link to missing id: {url}")
        elif url.startswith(KIT):
            expect(url[len(KIT):] in KIT_FILES, f"unexpected kit file: {url}")
        elif re.match(r"^(https?:|mailto:)", url):
            expect(url in cv.urls or url in ALLOWED_EXTERNAL, f"external link not in main.tex or allow list: {url}")
        else:
            expect(url.lstrip("/") in TRACKED, f"local link target is not a tracked file: {url}")
    for url in cv.urls:
        expect(f'"{url}"' in page, f"main.tex link missing from page: {url}")
    for t in root.find_all("time"):
        dt, text = t.attrs.get("datetime", ""), t.clean()
        m = re.fullmatch(r"(\d{4})-(\d{2})(?:-(\d{2}))?", dt)
        month = MONTHS[int(m.group(2)) - 1] if m else ""
        month = month.capitalize() if in_print(t) else month  # The record keeps main.tex's case; the hand writes lower case.
        want = (f"{int(m.group(3))} " if m and m.group(3) else "") + (f"{month} {m.group(1)}" if m else "")
        expect(text == want, f"<time datetime={dt!r}> reads {text!r}")
    updated = body.find("footer").find("time")
    lastmod = re.search(r"<lastmod>([^<]+)</lastmod>", sitemap)
    expect(updated is not None and lastmod is not None and updated.attrs.get("datetime") == lastmod.group(1),
           "footer date differs from sitemap lastmod")
    return f


def check_files(cv: CV) -> list[str]:
    f: list[str] = []
    sitemap = (ROOT / "sitemap.xml").read_text()
    for t in sorted((ROOT / "_templates").glob("*.html")):
        head = parse(t.read_text()).find("head")
        robots = [m.attrs.get("content") for m in head.find_all("meta") if m.attrs.get("name") == "robots"]
        if robots != ["noindex"]:
            f.append(f"_templates/{t.name}: a template must carry robots noindex until it is filled in")
    if "_templates" in sitemap:
        f.append("sitemap.xml lists a template")
    page = (ROOT / "index.html").read_text()
    pdf, src = ROOT / PDF_NAME, CV_DIR / "main.pdf"
    if hashlib.sha256(pdf.read_bytes()).digest() != hashlib.sha256(src.read_bytes()).digest():
        f.append(f"{PDF_NAME} differs from the CV repository's main.pdf (run scripts/sync-cv.sh)")
    if (CV_DIR / "main.tex").stat().st_mtime > src.stat().st_mtime:
        f.append("main.tex is newer than main.pdf in the CV repository: the PDF may be stale")
    label = re.search(r"cv \(pdf, (\d+)&nbsp;kB\)", page)
    if not label or int(label.group(1)) != round(pdf.stat().st_size / 1000):
        f.append(f"CV size label does not match {round(pdf.stat().st_size / 1000)} kB")
    if not DENYLIST.is_file():
        f.append(f"denylist missing: {DENYLIST} (set HOMEPAGE_DENYLIST)")
    else:
        words = [w.strip().lower() for w in DENYLIST.read_text().splitlines() if w.strip() and not w.startswith("#")]
        if not words:
            f.append(f"denylist {DENYLIST} has no words")
        tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
        for name in sorted(set(tracked.decode().split("\0")) - {""}):
            p = ROOT / name
            if not p.is_file():
                continue
            try:
                text = p.read_bytes().decode("utf-8").lower()
            except UnicodeDecodeError:
                continue  # Binary files (images, the PDF) are not scanned.
            for w in words:
                if re.search(r"(?<![a-z])" + re.escape(w), text):
                    f.append(f"{name}: contains a denylisted word (line {text[:text.index(w)].count(chr(10)) + 1})")
    return f


# ---------------------------------------------------------------- self-test

MUTATIONS = [
    ("swap two publication links", lambda s: s.replace("2410.05760", "@@").replace("2307.08076", "2410.05760").replace("@@", "2307.08076")),
    ("swap education places", lambda s: s.replace("Taipei, Taiwan", "@@").replace("Hsinchu, Taiwan", "Taipei, Taiwan").replace("@@", "Hsinchu, Taiwan")),
    ("drop the oral badge", lambda s: s.replace("<strong>oral</strong> · ", "")),
    ("move the oral badge", lambda s: s.replace("<strong>oral</strong> · ", "").replace("ICLR), 2025<span class=\"tail\"><span class=\"sep\" aria-hidden=\"true\"> · </span>", "ICLR), 2025<span class=\"tail\"><span class=\"sep\" aria-hidden=\"true\"> · </span><strong>oral</strong> · ")),
    ("change an affiliation", lambda s: s.replace("<p class=\"sub\">Academia Sinica, Taipei</p>", "<p class=\"sub\">Academia Sinica, Taiwan</p>")),
    ("wrong datetime", lambda s: s.replace('datetime="2023-08"', 'datetime="2023-09"')),
    ("broken fragment", lambda s: s.replace('href="#education"', 'href="#educaton"')),
    ("change a JSON-LD profile", lambda s: s.replace('"https://github.com/rareone0602",', '"https://github.com/someone",')),
    ("change title capitalisation", lambda s: s.replace("Most of a Formal Proof is Forced</p>", "Most of a formal proof is forced</p>")),
    ("invent a sentence", lambda s: s.replace("</ol>", "<p>Winner of a best paper award.</p></ol>", 1)),
    ("paraphrase the intro", lambda s: s.replace('<p class="intro">', '<p class="intro">I work on formal mathematics. ')),
    ("change a date", lambda s: s.replace("Jul 2023</time>", "Jun 2023</time>")),
    ("lower-case a record date", lambda s: s.replace(">Aug 2025</time>", ">aug 2025</time>")),
    ("drop the first project's page link", lambda s: s.replace(' · <a href="https://rareone0602.github.io/Demon_page/" data-print-url>project page</a>', "")),
    ("stale footer date", lambda s: re.sub(r'(<li>updated <time datetime=")(\d{4})(-\d{2}-\d{2}">\d+ [a-z]{3} )\2(</time>)',
                                           lambda m: f"{m.group(1)}{int(m.group(2)) - 1}{m.group(3)}{int(m.group(2)) - 1}{m.group(4)}", s)),
    ("change the canonical", lambda s: s.replace('<link rel="canonical" href="https://rareone0602.github.io/">', '<link rel="canonical" href="https://example.org/">')),
    ("change og:image", lambda s: s.replace('content="https://rareone0602.github.io/og.png"', 'content="https://rareone0602.github.io/apple-touch-icon.png"')),
    ("change the JSON-LD url", lambda s: s.replace('"url": "https://rareone0602.github.io/"', '"url": "https://rareone0602.github.io/x"')),
    ("swap two contents targets", lambda s: s.replace('href="#education">', '@@').replace('href="#experience">', 'href="#education">').replace('@@', 'href="#experience">')),
    ("change the description", lambda s: s.replace('content="Po-Hung Yeh, ', 'content="Po-Hung Yeh is ')),
    ("change a project link", lambda s: s.replace('href="https://github.com/rareone0602/BMVC-shadow"', 'href="https://github.com/rareone0602/BMVC"')),
    ("drop rel=me", lambda s: s.replace('<a rel="me" href="https://github.com/rareone0602">', '<a href="https://github.com/rareone0602">')),
    ("add a project link", lambda s: s.replace('>code</a></span></p>', '>code</a> · <a href="https://github.com/rareone0602/BMVC-shadow">demo</a></span></p>', 1)),
    ("duplicate the projects section", lambda s: s.replace('<section aria-labelledby="education">', s[s.index('<section aria-labelledby="projects">'):s.index('<section aria-labelledby="education">')] + '<section aria-labelledby="education">')),
    ("mistype the JSON-LD script", lambda s: s.replace('<script type="application/ld+json">', '<script type="text/plain">')),
    ("link an untracked file", lambda s: s.replace('href="cv.pdf" type="application/pdf">cv (pdf)', 'href="CONTENT_TODO.local.md">cv (pdf)')),
    ("drop the Person type", lambda s: s.replace('"@type": "Person"', '"@type": "Thing"')),
    ("set a heading in print", lambda s: s.replace('<h2 id="publications">', '<h2 id="publications" class="print">')),
    ("set the papers in the hand", lambda s: s.replace('<ol class="pubs print" role="list">', '<ol class="pubs" role="list">')),
    ("set a fact in the hand", lambda s: s.replace('<dd class="print">ICLR', '<dd>ICLR')),
    ("set a project's description in print", lambda s: s.replace('<p class="small">Core module', '<p class="small print">Core module')),
    ("drop the print's preload", lambda s: re.sub(r'<link rel="preload" href="[^"]*PhyPrint[^"]*"[^>]*>\n', "", s)),
    ("embellish a project", lambda s: s.replace("Core module of the BMVC 2023 paper", "Full code of the BMVC 2023 paper")),
    ("uncomment an empty identity slot", lambda s: s.replace("<!-- Identity slots", "<!-- x -->\n<li><a rel=\"me\" href=\"https://orcid.org/XXXX-XXXX-XXXX-XXXX\">orcid</a></li>\n<!-- Identity slots")),
]


def main() -> int:
    cv = load_cv()
    page = (ROOT / "index.html").read_text()
    sitemap = (ROOT / "sitemap.xml").read_text()
    if "--self-test" in sys.argv:
        bad = 0
        assert not check_page(page, cv, sitemap), "the unmutated page must pass first"
        for name, mutate in MUTATIONS:
            mutated = mutate(page)
            caught = mutated != page and check_page(mutated, cv, sitemap)
            print(("caught " if caught else "MISSED ") + name)
            bad += not caught
        print(f"{len(MUTATIONS) - bad}/{len(MUTATIONS)} mutations caught")
        return 1 if bad else 0
    failures = check_page(page, cv, sitemap) + check_files(cv)
    for f in failures:
        print("FAIL", f)
    n = len(cv.pubs) + len(cv.education) + len(cv.jobs) + len(cv.facts)
    print(f"{n} CV records and the header, metadata and files checked: "
          f"{'ok' if not failures else f'{len(failures)} failures'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
