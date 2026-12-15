# Country Conditions data notes

How the data behind the Country Conditions Dashboard is built, updated and chosen. Sources, licenses and the
rebuild commands are in the [README](README.md).

## What the pipeline builds

`pipeline/build_country_conditions.py` covers 27 countries, 2000 to the latest year, and writes:

- `data/country_conditions.json`, read by the dashboard
- `data/country_conditions_long.csv`, the same data in long format, for analysis

No API key is needed. V-Dem's file is read with the `pyreadr` package, installed with the requirements, so R is
not needed.

## Where each source comes from

- **World Bank**: the World Bank API.
- **V-Dem**: V-Dem's official data package on GitHub (`vdeminstitute/vdemdata`).
- **Freedom House**: Our World in Data's copy, whose download address stays the same from year to year.
  Freedom House's own download link changes with each release.

## Political inclusion

A theme of eight separate measures, shown side by side and not combined into an index:

- the World Bank's Voice and Accountability estimate
- women's share of parliament seats
- Freedom House's political rights and civil liberties scores
- V-Dem's indices of exclusion by gender, social group, income group and urban or rural home

Each source updates once a year: the World Bank's governance indicators usually in October, V-Dem in March and
Freedom House in the spring. V-Dem's exclusion indices run two years behind its other data (through 2023 in the
March 2026 release).

## Updates

`.github/workflows/update-data.yml` reruns the pipeline on the 5th of each month and commits the new data if
anything changed. Run it any time from the Actions tab → Update country data → Run workflow.

If a source can't be reached, the pipeline keeps that indicator's values from the previous data file and lists it
under `meta.not_refreshed`, and the dashboard footer says so, instead of dropping it.

## Countries

Chosen by a stated rule: the largest economies by GDP in each focus region (East Africa, West Africa, Eastern
Europe, Latin America, Central America, West Asia), excluding countries with large data gaps, plus the United
States, United Kingdom and Germany for comparison. The list is set at the top of
`pipeline/build_country_conditions.py`.

## Reference data entered by hand

The patent viability screen's treaty membership and Special 301 status, and the optional World Justice Project
file, are described in `data/sources/README.md`.
