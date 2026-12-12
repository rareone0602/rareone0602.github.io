# Content to fill in

Everything on the live homepage is finished; this list is what is not on it yet. Each item
says where its slot is and what to do once the material exists. After any change, run
`python3 scripts/check.py` and `scripts/render.sh`. This file is public with the repository;
decisions that should not be, keep in `CONTENT_TODO.local.md`, which git ignores.

## Identity

- [ ] **ORCID.** Register at orcid.org if there is no iD yet. Then uncomment the ORCID line in
      the identity-slot comment in `index.html` (in the contact list), add the URL to `sameAs`
      in the JSON-LD in `<head>`, and add it to `cv/main.tex` so that `scripts/check.py` accepts it.
- [ ] **OpenReview profile.** The CV links a paper's forum, not a profile. Put the profile URL
      (`https://openreview.net/profile?id=~...`) in the same slot, `sameAs` and the CV.
- [ ] **Google Scholar.** Already linked from the CV (`user=rDzzITAAAAAJ`). Check that the
      profile is public and lists all five papers.
- [ ] **GitHub profile.** Create the `rareone0602/rareone0602` repository, copy
      `github-profile/README.md` in as `README.md`, fill its two slot comments (pinned
      repositories, current work), and pin `demon` and `BMVC-shadow`.

## Publishing

- [ ] **Push this site.** Create `rareone0602/rareone0602.github.io`, add it as `origin`, push
      `main`, and set Pages to deploy from `main`, root. `.nojekyll` is in place, so every file
      in the repository is served as it is, `_templates/` included (marked noindex).
- [ ] **After it is live:** open the page on a phone, check the link preview in a messaging app,
      and submit `sitemap.xml` in Google Search Console if search traffic matters.

## Writing

- [ ] **First three technical notes.** Pick three results worth a page each, at least one of
      them negative. For each: copy `_templates/note.html` to `notes/<slug>/index.html`, fill
      every bracket, delete the noindex line, add the URL to `sitemap.xml`. When the first one
      exists, add a "notes" section to `index.html` and `scripts/check.py` (as for projects).
      - [ ] Note 1: [topic]
      - [ ] Note 2: [topic]
      - [ ] Note 3: [topic]
- [ ] **Talks.** List the talks given so far, with venue and date. For each one worth keeping:
      copy `_templates/slides.html` to `talks/<slug>/index.html` and export a PDF beside it.
      Add a "talks" section to the homepage once there is one.
- [ ] **Paper project pages.** Copy `_templates/paper-page.html` to `<slug>/index.html` and fill
      it from the camera-ready paper only. Candidates:
      - [ ] Most of a Formal Proof is Forced (ICML 2026 Workshop on AI for Math)
      - [ ] FaithformBench (arXiv:2608.10916); co-authored, so agree it with the first author
      - [ ] Sampling Demons already has `rareone0602.github.io/Demon_page/`; decide whether it
            stays there or moves to a template page
      - [ ] Improved Photometric Stereo (BMVC 2023)

## Decisions

- [ ] **GRPO reproduction.** A public repository with no README yet. List it under projects &
      tools only after it has one.
- [ ] **Intro line.** The line under the name is the CV's own (`Ph.D. student in AI, Nanyang
      Technological University, Singapore`). A first-person line on the work itself would need
      the same sentence in `main.tex` first, so the page stays verbatim.

## Keeping it current

- [ ] **When the CV changes:** rebuild `main.pdf` in the CV repository, run
      `scripts/sync-cv.sh`, update the `cv (pdf, N kB)` label if the size changed, and set the
      footer date and the `lastmod` in `sitemap.xml` to the same day (`scripts/check.py` fails
      until they agree).
