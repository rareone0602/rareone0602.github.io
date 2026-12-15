"""The page read as a tree of elements and texts, with the helpers the checks walk it by."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

VOID = {"meta", "link", "br", "img", "input", "hr", "source", "area", "base", "col", "wbr"}


def tokens(value: str) -> set:
    """A space-separated attribute's tokens. HTML splits them on ASCII whitespace only, so a no-break space
    joins its neighbours into one token."""
    return set(re.split(r"[ \t\n\f\r]+", value)) - {""}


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
        return tokens(self.attrs.get("class", ""))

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
        node = Node(tag, {}, parent=self.cur)
        for k, v in attrs:  # A repeated attribute is a parse error, and the browser keeps the first.
            node.attrs.setdefault(k, v or "")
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


def srcset_urls(value: str) -> list[str]:
    """The URL of each image candidate in a srcset, split as the HTML standard splits them. Past any whitespace
    and commas, a URL runs to the next whitespace and may hold commas; trailing commas end it and its candidate,
    and otherwise the candidate's descriptors run to the next comma outside parentheses."""
    urls, i = [], 0
    while m := re.compile(r"[ \t\n\f\r,]*([^ \t\n\f\r,][^ \t\n\f\r]*)").match(value, i):
        urls.append(m.group(1).rstrip(","))
        i = m.end() if m.group(1).endswith(",") else re.compile(r"(?:[^,(]|\([^)]*\)?)*").match(value, m.end()).end()
    return urls
