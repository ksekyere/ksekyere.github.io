# ksekyere.github.io

Personal site of Kofi Forkuo-Sekyere: economic and policy research.

Live at https://ksekyere.github.io

## Country Conditions Dashboard

The dashboard reads `data/country_conditions.json`, built by a Python pipeline for 27 countries, 2000 to the
latest year, from:

- **World Bank**: World Development Indicators and Worldwide Governance Indicators, through the World Bank API.
- **V-Dem** (Varieties of Democracy): four indices of political exclusion (by gender, social group, income group
  and urban or rural home), from V-Dem's official data package on GitHub (`vdeminstitute/vdemdata`).
- **Freedom House**: political rights and civil liberties scores from *Freedom in the World*, through
  Our World in Data's copy, whose download address stays the same from year to year.

**Political inclusion** is a theme of eight separate measures: the World Bank's Voice and Accountability
estimate, women's share of parliament seats, the two Freedom House scores and the four V-Dem exclusion indices.
They are shown side by side and not combined into an index. Each source updates once a year: the World Bank's
governance indicators usually in October, V-Dem in March and Freedom House in the spring. V-Dem's exclusion
indices run two years behind its other data (through 2023 in the March 2026 release).

**If a source can't be reached**, the pipeline keeps that indicator's values from the previous data file,
lists it under `meta.not_refreshed`, and the dashboard footer says so, instead of dropping it.

**Licenses.** World Bank data is CC BY 4.0. V-Dem data is CC BY-SA 4.0, and the V-Dem values in `data/` are
shared under the same license. Freedom House data is free for personal, academic and nonprofit use; commercial
use needs Freedom House's permission. See `NOTICE`.

**Rebuild the data by hand**

```bash
python3 -m pip install -r pipeline/requirements.txt
python3 pipeline/build_country_conditions.py
```

This writes `data/country_conditions.json` (for the dashboard) and `data/country_conditions_long.csv`
(the same data in long format, for analysis). No API key is needed. Reading V-Dem's file uses the `pyreadr`
package, installed with the requirements; R is not needed.

**Automatic updates.** `.github/workflows/update-data.yml` reruns the pipeline on the 5th of each month
and commits the new data if anything changed. Run it any time from the Actions tab → Update country data → Run workflow.

**Countries** were chosen by a stated rule: the largest economies by GDP in each focus region
(East Africa, West Africa, Eastern Europe, Latin America, Central America, West Asia), excluding countries with
large data gaps, plus the United States, United Kingdom and Germany for comparison. The list is set at the top
of `pipeline/build_country_conditions.py`.

Data is for research and discussion; it is not investment, legal or tax advice.
