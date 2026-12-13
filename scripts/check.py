#!/usr/bin/env python3
"""Check the homepage against the authoritative CV source, record by record.

The CV repository (~/Research/cv, or $CV_DIR) is only read. The checks are:
  1. Header: the name, the line under it and the contact links match main.tex.
  2. Every publication, education entry, experience entry and service row matches its main.tex
     record field by field and in order: titles, names and dates keep their case, and links
     pair with the right paper.
  3. No invented text: every text fragment on the page is either main.tex text or a short
     list of page chrome. A heading may be shortened to fit a phone's line (SHORT_HEADINGS).
  4. Metadata: the description, Open Graph text and JSON-LD are derived from main.tex.
  The one section not from main.tex, "projects & tools", must match PROJECTS below exactly:
  that list is the source for it, and each entry points at a public repository or page.
  5. Integrity: the head links the kit's phy.css and then site.css, each with only rel and href (so
     neither is disabled or limited to one medium), the contents line links every heading after the
     first in order, the facts are label and value pairs, fragment links resolve, every date in an
     entry is a <time> whose datetime is a real month or day and agrees with its text, the footer
     date equals the sitemap's lastmod, and the CV PDF is byte-identical to main.pdf.
  6. A denylist of words that must not appear in any published file, read from a file kept
     outside this repository ($HOMEPAGE_DENYLIST, default ~/.config/homepage-site/denylist.txt,
     one word per line). The check fails when that file is missing.
  7. Print and pencil (STYLE.md section 3), text by text: every text in the record (each paper's
     title, authors and venue, the projects' names, the entries and the facts) is drawn in the
     kit's .print, and every other text on the page (phy's own words: the name, the intro, the
     contacts, the contents line, the headings, the research interests, the projects'
     descriptions, the links and badge beside a record, and the footer) in the hand. A .tail,
     which site.css returns to the hand, is allowed only as the last child of a venue or project
     line, never carries .print, and holds only its links, dots and, beside a paper only, the CV's
     badge. A project holds only its name, its description and that tail, and every project link
     sits in the tail. site.css sets a face in that one rule and nowhere else, and never redefines
     the kit's --face or --print; the page has no inline style, <style> or <font> to override them.
     Each face is preloaded exactly once, the way @font-face fetches it (crossorigin, anonymous).
  The containers these checks read (the header, the contents line, each section's list, the
  footer) must all be there: a missing one fails by name, and the page is not checked further.

`check.py --self-test` mutates the page and site.css in known ways and confirms that each mutation
fails, and fails for its stated reason. A mutation that changes nothing, or a check that raises, is a
miss.
Exit status is 0 when every check passes and 1 otherwise.
"""

from __future__ import annotations

import datetime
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
# A heading the page shortens, so that it takes one line on a phone (a heading is two rules tall, so a
# wrapped one leaves a blank rule between its lines). The labels under it keep main.tex's words.
SHORT_HEADINGS = {"service, competitions & skills": "service & skills"}
# Page text that is not CV content: labels, the footer and the CV link.
CHROME = set(SHORT_HEADINGS.values()) | {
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


def texts(node: Node):
    """(parent element, text) for each text under node, in document order."""
    for c in node.children:
        if isinstance(c, str):
            yield node, c
        else:
            yield from texts(c)


def under(n: Node, tags: set, stop: Node) -> bool:
    """Whether n, or an ancestor of it below stop, is one of tags."""
    while n is not None and n is not stop:
        if n.tag in tags:
            return True
        n = n.parent
    return False


def lineage(n):
    """n and its ancestors, nearest first."""
    while n is not None:
        yield n
        n = n.parent


def in_print(n: Node) -> bool:
    """Whether the page draws n in the print. The kit's .print sets the print; site.css's more specific
    `.print .tail` returns a .tail that has a .print ancestor to the hand. A .tail with no .print above it
    matches no rule of its own."""
    for a in lineage(n):
        if "tail" in a.classes() and any("print" in b.classes() for b in lineage(a.parent)):
            return False
        if "print" in a.classes():
            return True
    return False


def tail_of(p: Node):
    """A venue or project line's tail, the span.tail holding the links and badge beside the record: its last child."""
    last = next((c for c in reversed(p.children) if not isinstance(c, str) or c.strip()), None)
    return last if isinstance(last, Node) and last.tag == "span" and "tail" in last.classes() else None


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

def check_page(page: str, cv: CV, sitemap: str) -> list[str]:
    f: list[str] = []
    root = parse(page)
    expect = lambda ok, msg: ok or f.append(msg)  # noqa: E731

    # The containers every check below reads. A missing one fails by name and the page is not checked
    # further, since a check that cannot find its container would otherwise pass silently or crash.
    head, body = root.find("head"), root.find("body")
    doc = body.find("div", "doc") if body else None
    sec = {h.attrs.get("id"): h.parent for h in doc.find_all("h2")} if doc else {}
    child = lambda parent, tag, cls=None: parent.find(tag, cls) if parent else None  # noqa: E731
    header = child(body, "header")
    need = {
        "<head>": head,
        "the header": header,
        "the name (header h1)": child(header, "h1"),
        "the intro (header p.intro)": child(header, "p", "intro"),
        "the contact line (header ul.contact)": child(header, "ul", "contact"),
        "the contents line (.doc > nav[aria-label=Contents])":
            next((n for n in (doc.kids("nav") if doc else []) if n.attrs.get("aria-label") == "Contents"), None),
        "the research interests (section #interests > p)": next(iter(sec["interests"].kids("p")), None) if "interests" in sec else None,
        "the papers (section #publications > ol.pubs)": child(sec.get("publications"), "ol", "pubs"),
        "the projects (section #projects > ul.projects)": child(sec.get("projects"), "ul", "projects"),
        "the education entries (section #education > ul.entries)": child(sec.get("education"), "ul", "entries"),
        "the experience entries (section #experience > ul.entries)": child(sec.get("experience"), "ul", "entries"),
        "the facts (section #service > dl.facts)": child(sec.get("service"), "dl", "facts"),
        "the footer": child(body, "footer"),
    }
    missing = [f"missing: {what}" for what, node in need.items() if node is None]
    if missing:
        return missing
    intro, contact_list, nav, interests, pubs, projects, education, experience, facts, footer = list(need.values())[3:]

    # 1. Header.
    expect(header.find("h1").clean() == cv.name, "h1 is not the CV's name")
    expect(intro.clean() == cv.tagline, "intro is not main.tex's line under the name, verbatim")
    contact = [(a.attrs.get("href"), a.clean()) for a in contact_list.find_all("a")]
    for (url, text), got in zip(cv.contacts, contact):
        expect(got == (url, chrome_text(text) if "." not in text else text), f"contact link {got} != {(url, text)}")
    for a in contact_list.find_all("a"):
        if a.attrs.get("href", "").startswith("https://"):
            expect(a.attrs.get("rel") == "me", f"profile link {a.attrs.get('href')} lacks rel=me")
    expect(len(contact) == len(cv.contacts) + 1 and contact[-1][0] == PDF_NAME, "contact line is not the CV's links plus the CV PDF")

    # Sections: the CV's headings, as chrome, one shortened to fit a phone's line.
    h2s = [h.clean() for h in body.find_all("h2")]
    want_h2s = [SHORT_HEADINGS.get(chrome_text(s), chrome_text(s)) for s in cv.sections]
    expect(sorted(h for h in h2s if h != PROJECTS_HEADING) == sorted(want_h2s), f"section headings {h2s} differ from main.tex")
    expect(interests.clean() == cv.interests, "research interests differ from main.tex")

    # 2. Publications: each a title, an authors line and a venue line, whose tail holds the links and badge.
    items, papers = pubs.kids("li"), []
    expect(len(items) == len(cv.pubs), "publication count differs")
    for n, (li, pub) in enumerate(zip(items, cv.pubs), 1):
        ps = li.kids("p")
        if len(ps) != 3:
            f.append(f"publication {n}: not a title, an authors line and a venue line")
            continue
        papers.append(ps)
        expect(ps[0].clean() == pub["title"], f"publication {n}: title differs")
        expect(ps[1].clean() == pub["authors"], f"publication {n}: authors differ")
        expect([s.clean() for s in ps[1].find_all("strong")] == ["P.-H. Yeh"], f"publication {n}: own name not marked once")
        tail = tail_of(ps[2])
        venue = norm("".join(c if isinstance(c, str) else c.text() for c in ps[2].children if c is not tail))
        expect(venue == pub["venue"].rstrip(", "), f"publication {n}: venue differs")
        badges = [s.clean() for s in tail.find_all("strong")] if tail else []
        expect(badges == ([chrome_text(pub["badge"])] if pub["badge"] else []), f"publication {n}: badge differs")
        links = [(a.attrs.get("href"), a.clean()) for a in (tail.find_all("a") if tail else [])]
        want = [(u, t if t.startswith("arXiv:") else chrome_text(t)) for u, t in pub["links"]]
        expect(links == want, f"publication {n}: links {links} != {want}")

    # Projects and tools: each a name and a description line, whose tail holds the links.
    h2_ids = [h.attrs.get("id") for h in body.find_all("h2")]
    expect(len(h2_ids) == len(set(h2_ids)), "duplicate section ids")
    expect(len(body.find_all("ul", "projects")) == 1, "there must be exactly one projects list")
    lis, tools = projects.kids("li"), []
    expect(len(lis) == len(PROJECTS), "projects: entry count differs from PROJECTS")
    for n, (li, (title, desc, links)) in enumerate(zip(lis, PROJECTS), 1):
        ps = li.kids("p")
        if len(ps) != 2:
            f.append(f"projects {n}: not a name and a description line")
            continue
        tools.append(ps)
        tail = tail_of(ps[1])
        got_desc = norm("".join(c if isinstance(c, str) else c.text() for c in ps[1].children if c is not tail))
        expect(ps[0].clean() == title and got_desc == desc, f"projects {n}: text differs from PROJECTS")
        # Nothing else: no mark in the name or the description, and nothing beside the two lines (compared by
        # identity, since Node's dataclass equality would walk the whole tree through each parent).
        extra = [c for c in li.children if not isinstance(c, str) and c is not ps[0] and c is not ps[1]
                 or isinstance(c, str) and norm(c)]
        extra += [c for c in ps[0].children if not isinstance(c, str)]
        extra += [c for c in ps[1].children if not isinstance(c, str) and c is not tail]
        for c in extra:
            what = norm(c) if isinstance(c, str) else f"<{c.tag}> {c.clean()}"
            f.append(f"projects {n}: holds more than a name, a description and its tail: {what[:40]!r}")
        got_links = [(a.attrs.get("href"), a.clean()) for a in (tail.find_all("a") if tail else [])]
        expect(got_links == links, f"projects {n}: links {got_links} != {links}")

    # 7. Print and pencil, text by text: the record in print, every other text on the page in the hand.
    record = [p for ps in papers for p in ps] + [ps[0] for ps in tools]
    record += education.kids("li") + experience.kids("li") + facts.kids("dd")
    pub_tails = [t for t in (tail_of(ps[2]) for ps in papers) if t]
    tool_tails = [t for t in (tail_of(ps[1]) for ps in tools) if t]
    tails = pub_tails + tool_tails
    record_ids, tail_ids = {id(n) for n in record}, {id(n) for n in tails}

    def is_record(n):
        while n is not None:
            if id(n) in tail_ids:
                return False
            if id(n) in record_ids:
                return True
            n = n.parent
        return False
    for parent, t in texts(body):
        if parent.tag in ("script", "style") or not norm(t):
            continue
        if is_record(parent) != in_print(parent):
            f.append(f"{'record in the hand' if is_record(parent) else 'the hand set in print'}: {norm(t)[:40]!r}")
    # Faces, and the kit's --face and --print they read, come from phy.css and site.css only, so nothing on the
    # page restyles inline: an inline style could set font-family or redefine either property on any element.
    for n in root.walk():
        if "style" in n.attrs:
            f.append(f"an inline style on <{n.tag}>: {n.attrs['style'][:40]!r}")
        if n.tag in ("style", "font"):
            f.append(f"a <{n.tag}> element: faces come from phy.css and site.css only")
    # Every .tail is the last child of a venue or project line, and neither it nor a mark inside it carries .print.
    for n in body.walk():
        if "tail" in n.classes() and id(n) not in tail_ids:
            f.append(f"a .tail that is not the last child of a venue or project line: {n.clean()[:40]!r}")
        if "print" in n.classes() and any("tail" in a.classes() for a in lineage(n)):
            f.append(f"a .tail or a mark inside it carries .print: {n.clean()[:40]!r}")
    # A tail holds its links, its dots and, beside a paper only, the badge (checked against main.tex above).
    for tail, marks, says in ([(t, {"a", "strong"}, "a tail holds more than its links, badge and dots") for t in pub_tails]
                              + [(t, {"a"}, "a project's tail holds more than its links and dots") for t in tool_tails]):
        for c in tail.children:
            flat = isinstance(c, str) or all(isinstance(x, str) for x in c.children)
            if isinstance(c, str) or flat and c.tag == "span" and c.classes() == {"sep"}:
                bad = norm(c if isinstance(c, str) else c.text())
                bad = bad if bad.strip("· ") else ""
            else:
                bad = "" if flat and c.tag in marks else f"<{c.tag}> {c.clean()}"
            if bad:
                f.append(f"{says}: {bad[:40]!r}")

    # Education and experience. Every date in an entry is a <time>; only the dash and "present" stand outside one.
    def entries(section_id, ul, records, fields):
        lis = ul.kids("li")
        expect(len(lis) == len(records), f"{section_id}: entry count differs")
        for n, (li, rec) in enumerate(zip(lis, records), 1):
            for k in fields:
                node = li.find("p", "note-line" if k == "note" else k)
                got = node.clean() if node else None
                want = rec[k]
                expect(got == want, f"{section_id} {n}: {k} {got!r} != {want!r}")
                if k == "when" and node is not None:
                    loose = "".join(t for parent, t in texts(node) if not under(parent, {"time"}, li))
                    expect(not re.sub(r"present|[\s–]", "", loose), f"{section_id} {n}: a date outside <time>: {norm(loose)!r}")
    entries("education", education, cv.education, ["what", "when", "sub", "where", "note"])
    entries("experience", experience, cv.jobs, ["what", "sub", "when"])

    kinds = [k.tag for k in facts.kids()] + ["text" for t in facts.children if isinstance(t, str) and norm(t)]
    expect(kinds == ["dt", "dd"] * (len(kinds) // 2), f"the facts are not dt/dd pairs: {kinds}")
    got = list(zip([d.clean() for d in facts.kids("dt")], [d.clean() for d in facts.kids("dd")]))
    expect(got == [(chrome_text(a), b) for a, b in cv.facts], "service rows differ from main.tex")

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

    # 5. The head's stylesheets and preloads, links, fragments and times. Both faces are preloaded the way
    # @font-face fetches a font, with anonymous CORS, or the browser downloads each twice.
    # Each sheet carries only rel and href: a media, disabled or title attribute would keep it from some
    # medium or reader (both sheets hold print rules, so even media="screen" breaks the printed CV).
    rels = lambda l: l.attrs.get("rel", "").lower().split()  # noqa: E731
    sheet_links = [l for l in root.find_all("link") if "stylesheet" in rels(l)]
    sheets = [l.attrs.get("href") for l in sheet_links]
    expect(sheets == [KIT + "phy.css", "site.css"] and all(under(l, {"head"}, root) for l in sheet_links),
           f"stylesheets {sheets} are not the kit's phy.css, then site.css, in the head")
    for l in sheet_links:
        extra = sorted(set(l.attrs) - {"rel", "href"})
        expect(not extra, f"stylesheet {l.attrs.get('href')} carries {', '.join(extra)}: each sheet applies, enabled, to every medium")
        expect(l.attrs.get("rel") == "stylesheet", f"stylesheet {l.attrs.get('href')} has rel={l.attrs.get('rel')!r}")
    # Each face is preloaded exactly once: a second preload, credentialled or from elsewhere, is a second download.
    for font in FONTS:
        family = Path(font).name.split("-")[0].lower()  # shantellsans, phyprint
        found = [l.attrs for l in root.find_all("link") if "preload" in rels(l) and family in l.attrs.get("href", "").lower()]
        expect(len(found) == 1, f"{font} is preloaded {len(found)} times, not once")
        expect(found and all(a.get("href") == KIT + font and a.get("as") == "font" and a.get("type") == "font/woff2"
                             and a.get("crossorigin") in ("", "anonymous") for a in found),
               f"{font} is not preloaded as a font/woff2 font with anonymous crossorigin")
    ids = {n.attrs["id"] for n in root.walk() if "id" in n.attrs}
    # The contents line links every section's heading after the first, which it leads straight into, in order.
    want_nav = [("#" + h.attrs.get("id", ""), h.clean()) for h in body.find_all("h2")[1:]]
    got_nav = [(a.attrs.get("href"), a.clean()) for a in nav.find_all("a")]
    expect(got_nav == want_nav, f"contents links {[u for u, _ in got_nav]} are not the headings after the first, in order")
    nav_items = nav.find_all("li")
    loose = [norm(t) for p, t in texts(nav) if norm(t) and not under(p, {"a"}, nav)]
    expect(len(nav_items) == len(want_nav) and all(len(li.find_all("a")) == 1 for li in nav_items) and not loose,
           f"the contents line has an empty or extra item, or text outside its links: {loose[:3]}")
    for a in nav.find_all("a"):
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
        try:
            day = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3) or 1)) if m else None
        except ValueError:  # Month 00 or 13, day 31 of a short month, and the like.
            day = None
        if day is None:
            f.append(f"<time datetime={dt!r}> is not a real year-month or date")
            continue
        month = MONTHS[day.month - 1]
        month = month.capitalize() if in_print(t) else month  # The record keeps main.tex's case; the hand writes lower case.
        want = (f"{day.day} " if m.group(3) else "") + f"{month} {m.group(1)}"
        expect(text == want, f"<time datetime={dt!r}> reads {text!r}")
    updated = footer.find("time")
    lastmod = re.search(r"<lastmod>([^<]+)</lastmod>", sitemap)
    expect(updated is not None and lastmod is not None and updated.attrs.get("datetime") == lastmod.group(1),
           "footer date differs from sitemap lastmod")
    return f


def css_rules(css: str) -> list:
    """(enclosing at-rules, selector, declarations) for each rule that has declarations, comments stripped."""
    css = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
    rules, stack, buf = [], [], ""
    for ch in css:
        if ch == "{":
            stack.append(norm(buf))
            buf = ""
        elif ch == "}":
            if stack and norm(buf):
                rules.append((tuple(stack[:-1]), stack[-1], [norm(d) for d in buf.split(";") if norm(d)]))
            stack = stack[:-1]
            buf = ""
        else:
            buf += ch
    return rules


TAIL_RULE = ((), ".print .tail", "font-family: var(--face)")


def check_site_css(css: str) -> list[str]:
    """site.css sets a face in one place: the top-level `.print .tail { font-family: var(--face); }` that
    in_print() assumes. Any other font, font-family or all declaration could override it, so none is allowed.
    Nor may site.css redefine the kit's --face or --print, anywhere: inside that rule, a new --face would turn
    the tail's hand into another face, and elsewhere either would change the hand or the print it reads."""
    f = []
    for ctx, sel, decls in css_rules(css):
        for d in decls:
            if re.match(r"--(face|print)\s*:", d):
                f.append(f"site.css redefines the kit's {d.split(':')[0]}: {' '.join(ctx + (sel,))} {{ {d} }}")
    faces = [(ctx, sel, d) for ctx, sel, decls in css_rules(css) for d in decls
             if re.match(r"(font|font-family|all)\s*:", d, re.I)]
    if TAIL_RULE not in faces:
        f.append("site.css does not return a .tail inside .print to the hand, as in_print() assumes")
    for ctx, sel, d in faces:
        if (ctx, sel, d) != TAIL_RULE:
            f.append(f"site.css sets a face outside its one .print .tail rule: {' '.join(ctx + (sel,))} {{ {d} }}")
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
    f += check_site_css((ROOT / "site.css").read_text())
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

# Each planted mistake: its name, a part of the failure it must cause, and the change to the page.
TAIL_2 = 'Core module of the BMVC 2023 paper<span class="tail"><span class="sep" aria-hidden="true"> · </span>'  # The second project's line, up to its links.
MUTATIONS = [
    ("swap two publication links", "publication 3: links", lambda s: s.replace("2410.05760", "@@").replace("2307.08076", "2410.05760").replace("@@", "2307.08076")),
    ("swap education places", "education 2: where", lambda s: s.replace("Taipei, Taiwan", "@@").replace("Hsinchu, Taiwan", "Taipei, Taiwan").replace("@@", "Hsinchu, Taiwan")),
    ("drop the oral badge", "publication 5: badge differs", lambda s: s.replace("<strong>oral</strong> · ", "")),
    ("move the oral badge", "publication 3: badge differs", lambda s: s.replace("<strong>oral</strong> · ", "").replace("ICLR), 2025<span class=\"tail\"><span class=\"sep\" aria-hidden=\"true\"> · </span>", "ICLR), 2025<span class=\"tail\"><span class=\"sep\" aria-hidden=\"true\"> · </span><strong>oral</strong> · ")),
    ("change an affiliation", "experience 2: sub", lambda s: s.replace("<p class=\"sub\">Academia Sinica, Taipei</p>", "<p class=\"sub\">Academia Sinica, Taiwan</p>")),
    ("wrong datetime", "<time datetime='2023-09'> reads", lambda s: s.replace('datetime="2023-08"', 'datetime="2023-09"')),
    ("broken fragment", "fragment link to missing id: #educaton", lambda s: s.replace('href="#education"', 'href="#educaton"')),
    ("change a JSON-LD profile", "JSON-LD sameAs differs", lambda s: s.replace('"https://github.com/rareone0602",', '"https://github.com/someone",')),
    ("change title capitalisation", "publication 1: title differs", lambda s: s.replace("Most of a Formal Proof is Forced</p>", "Most of a formal proof is forced</p>")),
    ("invent a sentence", "text not in main.tex or the chrome list: 'Winner", lambda s: s.replace("</ol>", "<p>Winner of a best paper award.</p></ol>", 1)),
    ("paraphrase the intro", "intro is not main.tex's line", lambda s: s.replace('<p class="intro">', '<p class="intro">I work on formal mathematics. ')),
    ("change a date", "reads 'Jun 2023'", lambda s: s.replace("Jul 2023</time>", "Jun 2023</time>")),
    ("lower-case a record date", "reads 'aug 2025'", lambda s: s.replace(">Aug 2025</time>", ">aug 2025</time>")),
    ("drop the first project's page link", "projects 1: links", lambda s: s.replace(' · <a href="https://rareone0602.github.io/Demon_page/" data-print-url>project page</a>', "")),
    ("stale footer date", "footer date differs from sitemap lastmod", lambda s: re.sub(r'(<li>updated <time datetime=")(\d{4})(-\d{2}-\d{2}">\d+ [a-z]{3} )\2(</time>)',
                                           lambda m: f"{m.group(1)}{int(m.group(2)) - 1}{m.group(3)}{int(m.group(2)) - 1}{m.group(4)}", s)),
    ("change the canonical", "canonical is not the site root", lambda s: s.replace('<link rel="canonical" href="https://rareone0602.github.io/">', '<link rel="canonical" href="https://example.org/">')),
    ("change og:image", "og:image is not the site's og.png", lambda s: s.replace('content="https://rareone0602.github.io/og.png"', 'content="https://rareone0602.github.io/apple-touch-icon.png"')),
    ("change the JSON-LD url", "JSON-LD url is not the site root", lambda s: s.replace('"url": "https://rareone0602.github.io/"', '"url": "https://rareone0602.github.io/x"')),
    ("swap two contents targets", "contents link 'education' does not lead", lambda s: s.replace('href="#education">', '@@').replace('href="#experience">', 'href="#education">').replace('@@', 'href="#experience">')),
    ("change the description", "meta description is not built", lambda s: s.replace('content="Po-Hung Yeh, ', 'content="Po-Hung Yeh is ')),
    ("change a project link", "projects 2: links", lambda s: s.replace('href="https://github.com/rareone0602/BMVC-shadow"', 'href="https://github.com/rareone0602/BMVC"')),
    ("drop rel=me", "lacks rel=me", lambda s: s.replace('<a rel="me" href="https://github.com/rareone0602">', '<a href="https://github.com/rareone0602">')),
    ("add a project link", "projects 2: links", lambda s: s.replace('>code</a></span></p>', '>code</a> · <a href="https://github.com/rareone0602/BMVC-shadow">demo</a></span></p>', 1)),
    ("duplicate the projects section", "there must be exactly one projects list", lambda s: s.replace('<section aria-labelledby="education">', s[s.index('<section aria-labelledby="projects">'):s.index('<section aria-labelledby="education">')] + '<section aria-labelledby="education">')),
    ("mistype the JSON-LD script", "exactly one application/ld+json script", lambda s: s.replace('<script type="application/ld+json">', '<script type="text/plain">')),
    ("link an untracked file", "local link target is not a tracked file: CONTENT_TODO.local.md", lambda s: s.replace('href="cv.pdf" type="application/pdf">cv (pdf)', 'href="CONTENT_TODO.local.md">cv (pdf)')),
    ("drop the Person type", "JSON-LD is not a schema.org Person", lambda s: s.replace('"@type": "Person"', '"@type": "Thing"')),
    ("set a heading in print", "the hand set in print: 'publications'", lambda s: s.replace('<h2 id="publications">', '<h2 id="publications" class="print">')),
    ("set the papers in the hand", "record in the hand: 'Most of a Formal Proof is Forced'", lambda s: s.replace('<ol class="pubs print" role="list">', '<ol class="pubs" role="list">')),
    ("set a fact in the hand", "record in the hand: 'ICLR 2025, ICLR 2026'", lambda s: s.replace('<dd class="print">ICLR', '<dd>ICLR')),
    ("set a project's description in print", "the hand set in print: 'Core module", lambda s: s.replace('<p class="small">Core module', '<p class="small print">Core module')),
    ("drop the print's preload", "PhyPrint-Latin.woff2 is not preloaded", lambda s: re.sub(r'<link rel="preload" href="[^"]*PhyPrint[^"]*"[^>]*>\n', "", s)),
    ("embellish a project", "projects 2: text differs", lambda s: s.replace("Core module of the BMVC 2023 paper", "Full code of the BMVC 2023 paper")),
    ("uncomment an empty identity slot", "contact line is not the CV's links", lambda s: s.replace("<!-- Identity slots", "<!-- x -->\n<li><a rel=\"me\" href=\"https://orcid.org/XXXX-XXXX-XXXX-XXXX\">orcid</a></li>\n<!-- Identity slots")),
    # A .tail returns its text to the hand, so a record fragment wrapped in one leaves the print.
    ("hide part of a title in a tail", "record in the hand: 'Formal Proof'", lambda s: s.replace("Most of a Formal Proof is Forced</p>", 'Most of a <span class="tail">Formal Proof</span> is Forced</p>')),
    ("hide an author in a tail", "record in the hand: 'L. Ong'", lambda s: s.replace(", L. Ong</p>", ', <span class="tail">L. Ong</span></p>', 1)),
    ("hide a venue in a second tail", "record in the hand: 'ICML 2026 Workshop on AI for Math'", lambda s: s.replace(">ICML 2026 Workshop on AI for Math<", '><span class="tail">ICML 2026 Workshop on AI for Math</span><')),
    ("hide a project's name in a tail", "record in the hand: 'Sampling Demons'", lambda s: s.replace('<p class="title print">Sampling Demons</p>', '<p class="title print"><span class="tail">Sampling Demons</span></p>')),
    ("hide an entry's date in a tail", "record in the hand: 'Aug 2025'", lambda s: s.replace('<p class="when"><time datetime="2025-08">Aug 2025</time>', '<p class="when"><span class="tail"><time datetime="2025-08">Aug 2025</time></span>')),
    ("hide a fact in a tail", "record in the hand: 'PyTorch'", lambda s: s.replace("PyTorch</dd>", '<span class="tail">PyTorch</span></dd>')),
    ("write the record into a tail's dots", "a tail holds more than its links, badge and dots: '· 2023 ·'", lambda s: s.replace('<span class="sep" aria-hidden="true"> · </span><strong>oral</strong>', '<span class="sep" aria-hidden="true"> · 2023 · </span><strong>oral</strong>')),
    ("set the footer in print", "the hand set in print: 'updated'", lambda s: s.replace("<footer>", '<footer class="print">')),
    # A container that is gone fails by name rather than letting its checks pass unseen.
    ("drop the facts", "missing: the facts", lambda s: re.sub(r'<dl class="facts">.*?</dl>\n', "", s, flags=re.S)),
    ("drop the contents line", "missing: the contents line", lambda s: re.sub(r'<nav aria-label="Contents">.*?</nav>\n', "", s, flags=re.S)),
    ("drop the experience entries", "missing: the experience entries", lambda s: re.sub(r'(<h2 id="experience">experience</h2>\n)\s*<ul class="entries print" role="list">.*?</ul>\n', r"\1", s, flags=re.S)),
    ("drop the footer", "missing: the footer", lambda s: re.sub(r"<footer>.*?</footer>\n", "", s, flags=re.S)),
    # Dates and the head.
    ("leave an entry's date outside <time>", "education 1: a date outside <time>: 'Aug 2025 – present'", lambda s: s.replace('<time datetime="2025-08">Aug 2025</time>', "Aug 2025")),
    ("give a date month 00", "<time datetime='2023-00'> is not a real year-month", lambda s: s.replace('datetime="2023-08"', 'datetime="2023-00"')),
    ("give a date month 13", "<time datetime='2023-13'> is not a real year-month", lambda s: s.replace('datetime="2023-08"', 'datetime="2023-13"')),
    ("drop site.css", "are not the kit's phy.css, then site.css", lambda s: s.replace('<link rel="stylesheet" href="site.css">\n', "")),
    ("drop the kit's stylesheet", "are not the kit's phy.css, then site.css", lambda s: s.replace('<link rel="stylesheet" href="/phy_friends/lib/style/site/phy.css">\n', "")),
    ("preload the hand with credentials", "ShantellSans-Latin.woff2 is not preloaded", lambda s: s.replace('ShantellSans-Latin.woff2" as="font" type="font/woff2" crossorigin>', 'ShantellSans-Latin.woff2" as="font" type="font/woff2" crossorigin="use-credentials">')),
    ("restore the long heading", "section headings", lambda s: s.replace('<h2 id="service">service &amp; skills</h2>', '<h2 id="service">service, competitions &amp; skills</h2>')),
    # A .tail never carries .print, sits only at the end of a venue or project line, and holds only its links,
    # dots and, beside a paper only, the CV's badge.
    ("print a project's tail", "a .tail or a mark inside it carries .print: '· code'", lambda s: s.replace('Core module of the BMVC 2023 paper<span class="tail">', 'Core module of the BMVC 2023 paper<span class="tail print">')),
    ("print a venue's tail", "a .tail or a mark inside it carries .print: '· oral · proceedings'", lambda s: s.replace('(BMVC), 2023<span class="tail">', '(BMVC), 2023<span class="tail print">')),
    ("print a link inside a tail", "a .tail or a mark inside it carries .print: 'proceedings'", lambda s: s.replace('<a href="https://proceedings.bmvc2023.org/823/" data-print-url>', '<a class="print" href="https://proceedings.bmvc2023.org/823/" data-print-url>')),
    ("invent a project badge", "a project's tail holds more than its links and dots: '<strong> ICLR 2025'", lambda s: s.replace(TAIL_2, TAIL_2 + "<strong>ICLR 2025</strong> · ")),
    ("invent a venue badge", "publication 1: badge differs", lambda s: s.replace('Math<span class="tail"><span class="sep" aria-hidden="true"> · </span>', 'Math<span class="tail"><span class="sep" aria-hidden="true"> · </span><strong>ICLR 2025</strong> · ')),
    ("wrap a project's link in a span", "a project's tail holds more than its links and dots: '<span> code'", lambda s: s.replace('<a href="https://github.com/rareone0602/BMVC-shadow" data-print-url>code</a></span>', '<span><a href="https://github.com/rareone0602/BMVC-shadow" data-print-url>code</a></span></span>')),
    ("wrap a project's description in a second tail", "a .tail that is not the last child of a venue or project line: 'Code for the ICLR 2025 paper",
     lambda s: s.replace('<p class="small">Code for the ICLR 2025 paper, and its project page<span class="tail">', '<p class="small"><span class="tail">Code for the ICLR 2025 paper, and its project page</span><span class="tail">')),
    ("split a venue's tail in two", "a .tail that is not the last child of a venue or project line: '·'",
     lambda s: s.replace('2026<span class="tail"><span class="sep" aria-hidden="true"> · </span>', '2026<span class="tail"><span class="sep" aria-hidden="true"> · </span></span><span class="tail">')),
    # Each face is preloaded once, anonymously; each sheet applies, enabled, to every medium.
    ("preload the hand twice", "ShantellSans-Latin.woff2 is preloaded 2 times", lambda s: re.sub(r'(<link rel="preload" href="[^"]*ShantellSans[^"]*"[^>]*>\n)', r"\1\1", s)),
    ("preload the print with credentials first", "PhyPrint-Latin.woff2 is preloaded 2 times",
     lambda s: s.replace('<link rel="preload" href="/phy_friends/lib/style/site/fonts/PhyPrint', '<link rel="preload" href="/phy_friends/lib/style/site/fonts/PhyPrint-Latin.woff2" as="font" type="font/woff2" crossorigin="use-credentials">\n<link rel="preload" href="/phy_friends/lib/style/site/fonts/PhyPrint')),
    ("set site.css for print only", "stylesheet site.css carries media", lambda s: s.replace('<link rel="stylesheet" href="site.css">', '<link rel="stylesheet" href="site.css" media="print">')),
    ("set site.css for screens only", "stylesheet site.css carries media", lambda s: s.replace('<link rel="stylesheet" href="site.css">', '<link rel="stylesheet" href="site.css" media="screen">')),
    ("disable the kit's stylesheet", "stylesheet /phy_friends/lib/style/site/phy.css carries disabled", lambda s: s.replace('<link rel="stylesheet" href="/phy_friends/lib/style/site/phy.css">', '<link rel="stylesheet" href="/phy_friends/lib/style/site/phy.css" disabled>')),
    # The contents line links every heading after the first, in order; the facts pair one to one.
    ("drop a contents item", "contents links ['#publications', '#projects', '#education', '#service'] are not", lambda s: s.replace('  <li><a href="#experience">experience</a></li>\n', "")),
    ("empty a contents item", "the contents line has an empty or extra item", lambda s: s.replace('<li><a href="#experience">experience</a></li>', "<li></li>")),
    ("add an empty contents item", "the contents line has an empty or extra item", lambda s: s.replace('<li><a href="#service">service &amp; skills</a></li>', '<li><a href="#service">service &amp; skills</a></li>\n  <li></li>')),
    ("reorder the contents", "contents links ['#publications', '#projects', '#experience', '#education', '#service'] are not",
     lambda s: s.replace('<li><a href="#education">education</a></li>', "@@").replace('<li><a href="#experience">experience</a></li>', '<li><a href="#education">education</a></li>').replace("@@", '<li><a href="#experience">experience</a></li>')),
    ("add an unpaired fact label", "the facts are not dt/dd pairs", lambda s: s.replace("</dd>\n  </dl>", "</dd>\n    <dt>reviewing</dt>\n  </dl>")),
    ("add an unpaired trailing fact", "the facts are not dt/dd pairs", lambda s: s.replace("</dd>\n  </dl>", '</dd>\n    <dd class="print">ICPC</dd>\n  </dl>')),
    # Faces come from the stylesheets only: no inline style, <style> or <font> on the page.
    ("set a tail's face inline", "an inline style on <span>: 'font-family: var(--print)'", lambda s: s.replace('(BMVC), 2023<span class="tail">', '(BMVC), 2023<span class="tail" style="font-family: var(--print)">')),
    ("redefine the hand inline on a venue line", "an inline style on <p>: '--face: var(--print)'", lambda s: s.replace('<p class="small">British Machine', '<p class="small" style="--face: var(--print)">British Machine')),
    ("redefine the print inline on the papers", "an inline style on <ol>: '--print: var(--face)'", lambda s: s.replace('<ol class="pubs print" role="list">', '<ol class="pubs print" role="list" style="--print: var(--face)">')),
    ("override the tail in a <style> element", "a <style> element", lambda s: s.replace("</head>", "<style>.print .tail { font-family: var(--print); }</style>\n</head>")),
    ("set a fact with <font>", "a <font> element", lambda s: s.replace("PyTorch</dd>", '<font face="serif">PyTorch</font></dd>')),
    # A project holds its name, its description and the tail, and every link sits in the tail.
    ("invent a badge after a project's description", "projects 2: holds more than a name, a description and its tail: '<strong> oral'",
     lambda s: s.replace('>code</a></span></p>\n    </li>', '>code</a></span></p>\n      <strong>oral</strong>\n    </li>')),
    ("embolden a project's name", "projects 1: holds more than a name, a description and its tail: '<strong> Sampling Demons'",
     lambda s: s.replace('<p class="title print">Sampling Demons</p>', '<p class="title print"><strong>Sampling Demons</strong></p>')),
    ("move a project's link out of its tail", "projects 2: links [] !=",
     lambda s: s.replace(TAIL_2 + '<a href="https://github.com/rareone0602/BMVC-shadow" data-print-url>code</a></span></p>', 'Core module of the BMVC 2023 paper</p>\n      <a href="https://github.com/rareone0602/BMVC-shadow" data-print-url>code</a>')),
    ("link a project's name", "projects 1: holds more than a name, a description and its tail: '<a> Sampling Demons'",
     lambda s: s.replace('<p class="title print">Sampling Demons</p>', '<p class="title print"><a href="https://github.com/rareone0602/demon">Sampling Demons</a></p>')),
]

# site.css sets a face in its one .print .tail rule, read with its comments stripped, and nowhere else.
TAIL_LINE = ".print .tail { font-family: var(--face); }"
CSS_MUTATIONS = [
    ("comment out the tail rule across lines", "site.css does not return a .tail inside .print to the hand",
     lambda s: s.replace("so they are written. */\n" + TAIL_LINE, "so they are written.\n" + TAIL_LINE + " */")),
    ("move the tail rule into the print media", "site.css does not return a .tail inside .print to the hand",
     lambda s: s.replace(TAIL_LINE + "\n", "").replace("@media print {\n", "@media print {\n" + TAIL_LINE + "\n")),
    ("override the tail's face later", "site.css sets a face outside its one .print .tail rule: .print .tail { font-family: inherit }", lambda s: s + "\n.print .tail { font-family: inherit; }\n"),
    ("set a record's links in the print", "site.css sets a face outside its one .print .tail rule: .small a { font-family: var(--print) }", lambda s: s + "\n.small a { font-family: var(--print); }\n"),
    ("reset a tail with all", "site.css sets a face outside its one .print .tail rule: .tail { all: unset }", lambda s: s + "\n.tail { all: unset; }\n"),
    ("redefine --face inside the tail rule", "site.css redefines the kit's --face: .print .tail { --face: var(--print) }",
     lambda s: s.replace(TAIL_LINE, ".print .tail { --face: var(--print); font-family: var(--face); }")),
    ("redefine --print on the papers", "site.css redefines the kit's --print: .pubs { --print: var(--face) }", lambda s: s + "\n.pubs { --print: var(--face); }\n"),
]


def probe(check, base: str, mutate, reason: str) -> tuple[bool, list]:
    """Whether a planted mistake is caught for its stated reason. A mutation that changes nothing is a miss, and
    so is a check that raises, whatever its message says: a crash is not a diagnosis."""
    mutated = mutate(base)
    if mutated == base:
        return False, ["the mutation changed nothing"]
    try:
        found = check(mutated)
    except Exception as e:  # noqa: BLE001
        return False, [f"the check raised {type(e).__name__}: {e}"]
    return any(reason in x for x in found), found


def self_test(cv: CV, page: str, sitemap: str) -> int:
    suites = [("index.html", page, lambda s: check_page(s, cv, sitemap), MUTATIONS),
              ("site.css", (ROOT / "site.css").read_text(), check_site_css, CSS_MUTATIONS)]
    bad = total = 0
    for target, base, check, mutations in suites:
        unmutated = check(base)
        if unmutated:
            print(f"{target} must pass unmutated first: {unmutated[:3]}")
            return 1
        for name, reason, mutate in mutations:
            caught, found = probe(check, base, mutate, reason)
            print(("caught " if caught else "MISSED ") + f"{target}: {name}" + ("" if caught else f": wanted {reason!r}, got {found[:3]}"))
            bad, total = bad + (not caught), total + 1

    # The harness itself: a check that raises is a miss even when its message names the reason.
    def raises(_):
        raise AssertionError("publication 1: title differs")
    miss, _ = probe(raises, page, lambda s: s + " ", "publication 1: title differs")
    print(("MISSED " if miss else "caught ") + "harness: a check that raises, naming the reason, counts as a miss")
    bad, total = bad + miss, total + 1
    print(f"{total - bad}/{total} mutations caught, each for its stated reason")
    return 1 if bad else 0


def main() -> int:
    cv = load_cv()
    page = (ROOT / "index.html").read_text()
    sitemap = (ROOT / "sitemap.xml").read_text()
    if "--self-test" in sys.argv:
        return self_test(cv, page, sitemap)
    failures = check_page(page, cv, sitemap) + check_files(cv)
    for f in failures:
        print("FAIL", f)
    n = len(cv.pubs) + len(cv.education) + len(cv.jobs) + len(cv.facts)
    print(f"{n} CV records and the header, metadata and files checked: "
          f"{'ok' if not failures else f'{len(failures)} failures'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
