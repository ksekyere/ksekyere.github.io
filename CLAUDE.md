# Portfolio site: working rules

Read this before working in the repository. It records the site's purpose and the rules that have built up over its life, so anyone joining, people or Claude sessions, works from the same ground.

## Intention

This is the site of Kofi Forkuo-Sekyere's economic and policy research, live at <https://ksekyere.github.io>. It presents work from other repositories, led by the Rich Belly web app, and hosts one tool of its own, the Country Conditions dashboard, and shows the US news feed (UNN) in its own tab. Its readers are researchers, advocates, policymakers, collaborators and a general audience. Every figure on it should hold up to a reader who checks it.

Before adding a project, page, chart or text, check it against these questions:

1. **Is it accurate?** Every figure comes from a named, public source or from a committed output of one of the project repositories, checked against it.
2. **Is it honest about what it shows?** Limits sit next to the finding: what the data counts, what it leaves out, and that an association is not proof of cause.
3. **Could it cause harm?** Several projects cover immigration, sexuality and poverty. Use neutral, accurate terms and do not single out people or places.
4. **Can they read it, on a phone?** Plain language, short sentences, and a layout that works at phone width.

If a change fails one of these, raise it before building rather than working around it.

## Who can change the site

- The maintainer (currently Kofi Forkuo-Sekyere) and collaborators the maintainer has authorized. Collaborators follow this file like anyone else.
- The maintainer, or a collaborator the maintainer has authorized to do so, reviews and merges.
- **Ask the maintainer before adding** any new project, document or file, or any mention of an employer, client, organization or private person. Some documents and topics are deliberately kept off the site; when in doubt, leave it out and ask.

## Projects and where their figures come from

Project pages present results; the work itself lives in its own repository. Figures on the site come from that repository's committed outputs, and the page notes the commit they come from.

| Project | Repository | Standing choices |
|---|---|---|
| The Single Mom Index | `ksekyere/single_mom_index` | Publishes conditions groups, not a score or rank. The policy checklist is never totaled. Not political: it describes conditions and policies, not parties. "Easier" means easier than elsewhere, not easy. |
| Rich Belly | `ksekyere/rich-belly` (private) | The featured work on the home page. An early preview: say what is real (health ratings, USDA nutrient and storage data, recipes, USDA and BLS prices, Kroger ordering) and what is still a sample (15 prices, store names, distances and fees). It is for anyone with a tight food budget and is never presented as an app for single mothers. Credit "© 2026 Rich Belly · Made with Claude"; no person's name in the app. No mention of a company or trademark until counsel advises. The repository is private, so pages link the app (https://richbelly.com/), not the code. |
| Country Conditions dashboard | this repository (`pipeline/`, `data/`) | 27 countries chosen by a stated rule (see `DATA.md`). Indicators are reported side by side, not combined into an index. |
| Waiting on USCIS (USCIS Capacity Scenarios) | `ksekyere/uscis-capacity-scenarios` | Neutral terms (migrant, immigrant, applicant, asylum seeker). Scenarios are arithmetic, not forecasts. |
| US news feed (UNN) | `ksekyere/unn` (private) | Its own tab (`#news`) next to Country Conditions, not in `WORKS`. Shows the live app (https://ksekyere.github.io/unn/) in a phone-sized frame. Headlines only, from official sources; news, not forecasts. No artist who inspired a look is named on the site until counsel advises. The repository is private, so the page links the app, not the code. |
| Cost of Exclusion animations | `ksekyere/cost-of-exclusion` | No country is named in an animation's narrative; countries appear only in source lists. No politicians or lawmakers are named. Each piece says whether it uses real data or is illustrative. Videos and posters are served from that repository's Pages site, not copied here. |

Each project repository has its own CLAUDE.md; follow it for that project's content.

## Data on this site

- The Country Conditions data (`data/country_conditions.json`) is built by `pipeline/build_country_conditions.py` from the World Bank, V-Dem and Freedom House (via Our World in Data). A GitHub Action (`.github/workflows/update-data.yml`) rebuilds it on the 5th of each month and on demand. If a source fails, the previous values are kept and the page says so.
- `pipeline/Build Country Conditions.py` is an old, unused copy; the pipeline is `build_country_conditions.py`.
- Licenses are listed in `README.md` and `NOTICE`. V-Dem data is CC BY-SA 4.0; Freedom House data is free for non-commercial use only. Data whose license does not allow redistribution (for example World Justice Project downloads) is not committed.
- How the data is built and chosen: `DATA.md`. Keep `README.md` to sources, licenses and how to rebuild.
- No keys, tokens or credentials in the repository, in any file or commit.

## Code

- `index.html` is the whole site, with no build step. Projects are entries in the `WORKS` array; each project page is at `#work/<slug>`, with its long text in a `<template>`. The home page is reserved for one featured work (now Rich Belly) under the line "Work you can build on", followed by the four steps (question, sources, analysis, delivery), shown without a section heading; the work page shows every project. The site leads with its information, not with an introduction of the maintainer. The menu (Country Conditions, US news feed, Work) stays on one line at phone width; the name at the top leads home.
- **Share pages.** Link previews (LinkedIn and others) ignore everything after `#`, so each project also has a small page at `work/<slug>/index.html` with its own title, description and preview image, which sends visitors on to `/#work/<slug>`. Share links use that address (`https://ksekyere.github.io/work/<slug>/`). When a project is added or renamed, add or update its share page to match its `WORKS` entry. Preview images are 1200 × 627 and live in `media/og/`.
- Test changes by serving a copy (`python3 -m http.server`) and checking the pages at desktop width and at phone width (390 px): no script errors and no sideways scrolling. Mobile view is essential.
- Say what was and was not tested. A cloud session may not reach github.io, so videos served from other repositories may not play in its tests.

## Credits and wording

- The site footer reads "Maintained by <name>", where <name> is the maintainer. Pages presenting a project credit it as that project's CLAUDE.md asks.
- Never describe work as "built by hand".

## Workflow

- Changes go through a branch and a pull request. Group related changes into one pull request per piece of work; small fixes can ride along.
- Do not merge, force-push or rewrite history without being asked.
- Before adding to a pull request's branch, check that the pull request is still open; if it has been merged, open a new one.
- Commit messages and pull request descriptions say what changed and why, in plain language.

## Style

- Plain language, as for a general reader. Define a term the first time it appears.
- Lead with the finding, then the caveat that changes how it reads.
- Charts: one message per chart, titled with that message; label values directly; keep a consistent color for the same thing across charts.
