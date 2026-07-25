# Joe Tao Portfolio

This repository contains the static source for [Joe Tao's public product design portfolio](https://joetao.me).

I designed and built the portfolio to connect product decisions, interaction work, and implementation evidence in one inspectable site. The production pages are intentionally static: no framework, database, account, or private source material is required to review them.

## Featured Work

- [Recent mobile product work](https://joetao.me/recent-mobile-work-case-study.html) - mobile journeys, decision flows, and safely redacted commercial exercises.
- [Dēpology commerce design system](https://joetao.me/depology-design-system-case-study.html) - reusable navigation, product-page, cart, and checkout patterns.
- [Explainable Property Search](https://joetao.me/property-nlp-case-study.html) - translating natural-language intent into editable filters and inspectable results.
- [Worldschooling](https://joetao.me/worldschooling-case-study.html) - scoping an education-travel product around comparison, eligibility, and deposit confidence.
- [StairAid](https://joetao.me/case-study.html) - an assistive-mobility product developed through research, prototyping, and physical testing.

Each case study states my role and separates my contribution from team or collaborator work.

## Stack

- Semantic HTML, responsive CSS, and browser-native JavaScript
- Local fonts and optimized web media
- Python 3 standard-library tooling for repository, reference, and confidentiality checks
- Playwright with Chromium for route, console, keyboard, dialog, and responsive behavior

Earlier JSON-driven and preview-only variants are intentionally excluded because they are not part of the current public runtime.

## Run Locally

Requirements: Node.js 18 or newer, npm, and Python 3.

```bash
npm ci
npx playwright install chromium
npm test
```

The test command runs the Python unit tests, repository-surface audit, and Playwright behavior suite. It starts and stops an isolated local server automatically.

To inspect the site manually, run:

```bash
npm run preview
```

Then open `http://127.0.0.1:4273`.

## Repository Map

```text
index.html                         Homepage and primary project index
*-case-study.html                  Public case-study routes
case-study.html                    StairAid case study
assets/                            Runtime-reachable fonts and media only
shared/                            Shared navigation and page transitions
scripts/repository_check.py        Surface, reference, size, and secret checks
tests/                             Repository and browser behavior tests
```

## Quality Notes

The interface uses semantic landmarks, visible focus states, an ARIA tab pattern on the homepage, and keyboard-operable dialogs with focus restoration. Automated checks cover representative 1440 px desktop and 390 px mobile widths, horizontal overflow, local request failures, and browser console errors.

Some commercial and interview work is omitted or visually redacted. This public repository excludes raw exports, credentials, private source documents, editable CV files, and unapproved case-study material. Where the confidential company needs to be named, the approved label is `AI Compliance - Confidential`.

## Rights and Contact

The repository is available for portfolio review and is not licensed for reuse; see [LICENSE](LICENSE). Contact Joe through [joetao.me](https://joetao.me) or [LinkedIn](https://www.linkedin.com/in/joetao/).
