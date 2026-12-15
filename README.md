# ksekyere.github.io

Personal site of Kofi Forkuo-Sekyere: economic and policy research. Live at https://ksekyere.github.io

## Country Conditions Dashboard

**Sources**

- [World Bank](https://data.worldbank.org): World Development Indicators and Worldwide Governance Indicators
- [V-Dem](https://v-dem.net) (Varieties of Democracy): political exclusion indices
- [Freedom House](https://freedomhouse.org/report/freedom-world), *Freedom in the World*: political rights and civil liberties, via [Our World in Data](https://ourworldindata.org)
- WIPO and the US Trade Representative: reference data for the patent viability screen (`data/sources/`)

**Licenses**

- Code: Apache 2.0 (`LICENSE`). The data is not covered by it; see `NOTICE`.
- World Bank data: CC BY 4.0.
- V-Dem data: CC BY-SA 4.0. The V-Dem values in `data/` are shared under the same license.
- Freedom House data: free for personal, academic and nonprofit use; commercial use needs Freedom House's permission.

**Rebuild the data by hand**

```bash
python3 -m pip install -r pipeline/requirements.txt
python3 pipeline/build_country_conditions.py
```

How the data is built, updated and chosen: [DATA.md](DATA.md). For research and discussion; not investment, legal or tax advice.
