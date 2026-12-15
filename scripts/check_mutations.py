"""The mistakes that `check.py --self-test` plants in index.html and in site.css.

Each is a name, a part of the failure it must cause, and the change to the text. The changes are plain
string edits, so this module needs nothing from check.py.
"""

from __future__ import annotations

import re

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
    # The head names each piece of metadata once, so a second copy cannot stand in front of the checked one.
    ("add a description before the real one", "the head repeats meta ['description']",
     lambda s: s.replace('<meta name="description"', '<meta name="description" content="Winner of a best paper award.">\n<meta name="description"', 1)),
    ("add a description in capitals", "the head repeats meta ['description']",
     lambda s: s.replace('<meta name="description"', '<meta name="DESCRIPTION" content="Winner of a best paper award.">\n<meta name="description"', 1)),
    ("add an og:description before the real one", "the head repeats meta ['og:description']",
     lambda s: s.replace('<meta property="og:description"', '<meta property="og:description" content="Winner of a best paper award.">\n<meta property="og:description"', 1)),
    ("add a canonical before the real one", "canonical is not the site root, once",
     lambda s: s.replace('<link rel="canonical"', '<link rel="canonical" href="https://rareone0602.github.io/og.png">\n<link rel="canonical"', 1)),
    # Every address the page opens or loads is checked, whichever attribute holds it.
    ("link a protocol-relative address", "external link not in main.tex or allow list: //README.md",
     lambda s: s.replace('<li><a href="cv.pdf" type="application/pdf">cv (pdf)</a></li>', '<li><a href="//README.md" type="application/pdf">cv (pdf)</a></li>')),
    ("load an image by srcset", "external link not in main.tex or allow list: https://example.org/x.png",
     lambda s: s.replace("</footer>", '<img srcset="https://example.org/x.png 2x" alt="">\n</footer>')),
    ("give a link an empty address", "an empty address on <a>",
     lambda s: s.replace('<li><a href="cv.pdf" type="application/pdf">cv (pdf)</a></li>', '<li><a href="" type="application/pdf">cv (pdf)</a></li>')),
    ("redirect with a meta refresh", "a meta refresh sends the reader",
     lambda s: s.replace("</head>", '<meta http-equiv="refresh" content="0; url=https://example.org/">\n</head>')),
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
