# rareone0602.github.io

Po-Hung Yeh's academic homepage and web CV: one static page, served by GitHub Pages at
<https://rareone0602.github.io/>.

![Po-Hung Yeh, hand-lettered on lined paper.](og.png)

## What is here

- `index.html` is the page; `site.css` lays out the CV's entries. The paper, the faces and the
  marks come from the published house kit, linked rather than copied, at
  `https://rareone0602.github.io/phy_friends/lib/style/site/`. The CV's record (papers, entries,
  facts) is set in the kit's print, New Computer Modern Book; everything else is in the hand,
  Shantell Sans.
- `cv.pdf` is an unchanged copy of the CV built from the CV repository (LuaLaTeX, New Computer
  Modern Book); `scripts/sync-cv.sh` refreshes it.
- `_templates/` holds a technical note, a talk as HTML slides and a paper project page, at
  `--informal: 0`, ready to copy; `github-profile/README.md` is a draft profile README.
- `CONTENT_TODO.md` lists what is not on the site yet and where each piece goes.
- `og.png` (the link preview) and `apple-touch-icon.png` are built files; their sources are in
  `scripts/`. `favicon.svg` is drawn by hand.

## Keeping it true to the CV

The CV repository's `main.tex` is the only source of facts. After it changes:

```sh
scripts/sync-cv.sh      # copy main.pdf in, unchanged, and print its checksum
python3 scripts/check.py              # the page against main.tex, record by record
python3 scripts/check.py --self-test  # confirms that known mistakes are caught
```

## Previewing

```sh
scripts/render.sh   # serves the site on a free local port and draws it with headless Chrome
```

Screenshots at 1280 and 390 pixels, a dark-mode screenshot and a print PDF go to `_preview/`,
which git ignores; `og.png` and `apple-touch-icon.png` are redrawn in place. Set `PHY_FRIENDS`
to a phy_friends checkout to take the kit from there, to preview a kit that is not published yet
or to work offline.
