"""
build_country_conditions.py

Builds the data file behind the Country Conditions Dashboard on ksekyere.github.io.

Pulls annual indicators for 27 countries, 2000 to the latest year, from the World Bank API
(World Development Indicators and Worldwide Governance Indicators), plus political inclusion
measures from V-Dem (its official data package on GitHub) and Freedom House (Freedom in the
World scores, through Our World in Data's copy, whose address does not change), and writes:

    data/country_conditions.json      read by the dashboard
    data/country_conditions_long.csv  the same data in tidy (long) form, for analysis

It also reads hand-checked reference data for the Patent viability screen from data/sources/
(treaty membership and US Special 301 status; see data/sources/README.md), plus an optional
World Justice Project file if one is saved there.

Run from the repository root:

    pip install -r pipeline/requirements.txt
    python pipeline/build_country_conditions.py

No API key is needed. The script is safe to rerun: it rebuilds both files from scratch. If a
source cannot be reached, the indicator keeps its values from the previous data file (marked as
not refreshed) instead of disappearing from the dashboard.

Data licenses: World Bank, CC BY 4.0; V-Dem, CC BY-SA 4.0 (the V-Dem values in the output are
shared under the same license); Freedom House, free for personal, academic and nonprofit use,
commercial use needs Freedom House's permission. See NOTICE.
"""

from __future__ import annotations

import io
import json
import re
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import requests

# --------------------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]          # repository root
OUT_JSON = ROOT / "data" / "country_conditions.json"
OUT_CSV = ROOT / "data" / "country_conditions_long.csv"

SOURCES = ROOT / "data" / "sources"
IP_REFERENCE = SOURCES / "ip_reference.csv"
SPECIAL301_YEAR = 2026            # update each April with the new USTR Special 301 Report

# Political inclusion sources outside the World Bank
VDEM_DATA = "https://raw.githubusercontent.com/vdeminstitute/vdemdata/master/data/vdem.RData"
VDEM_DESCRIPTION = "https://raw.githubusercontent.com/vdeminstitute/vdemdata/master/DESCRIPTION"
OWID_CSV = "https://ourworldindata.org/grapher/{slug}.csv?v=1&csvType=full&useColumnShortNames=true"

START_YEAR = 2000
END_YEAR = date.today().year
API = "https://api.worldbank.org/v2"

# Country selection rule (stated on the site):
#   1. cover each focus region, plus the US and two high-income peers for comparison;
#   2. within each region, take the largest economies by GDP;
#   3. drop countries with large data gaps (e.g. Venezuela, Sudan, Russia after 2022, Iran).
REGIONS = [
    {"id": "east_africa",     "name": "East Africa",     "countries": ["KEN", "ETH", "TZA", "UGA"]},
    {"id": "west_africa",     "name": "West Africa",     "countries": ["NGA", "GHA", "CIV", "SEN"]},
    {"id": "eastern_europe",  "name": "Eastern Europe",  "countries": ["POL", "ROU", "UKR", "HUN"]},
    {"id": "latin_america",   "name": "Latin America",   "countries": ["BRA", "MEX", "ARG", "COL"]},
    {"id": "central_america", "name": "Central America", "countries": ["GTM", "CRI", "HND", "SLV"]},
    {"id": "west_asia",       "name": "West Asia",       "countries": ["TUR", "SAU", "ARE", "JOR"]},
    {"id": "comparison",      "name": "Comparison",      "countries": ["USA", "GBR", "DEU"]},
]

# Indicators, grouped into themes.
#   codes:     World Bank indicator codes, tried in order (the first one with data is used;
#              later codes are fallbacks for indicators the World Bank has renamed)
#   source:    World Bank API source id (2 = World Development Indicators,
#              3 = Worldwide Governance Indicators)
#   search:    optional; if none of the codes work, look the indicator up by this name
#              (the World Bank renamed the governance codes in its 2025 update)
#   scale:     optional; values are divided by this (e.g. 1e9 to show US$ billions)
#   direction: "up" if higher is generally better, "down" if lower is better,
#              None if neither (used only for wording on the dashboard, never for scoring)
#   provider:  optional; "vdem" (column = V-Dem variable) or "fh" (slug = Our World in Data chart
#              of Freedom House scores, with expected range lo..hi); World Bank if absent
THEMES = [
    {"id": "governance", "name": "Governance and rule of law", "indicators": [
        {"id": "rule_of_law",  "codes": ["GOV_WGI_RL.EST", "GOV_WGI_RL_EST", "RL.EST"], "source": 3, "search": "Rule of Law", "short": "Rule of law",
         "unit": "score", "decimals": 2, "direction": "up",
         "note": "Estimate from about -2.5 (weak) to 2.5 (strong)."},
        {"id": "regulatory",   "codes": ["GOV_WGI_RQ.EST", "GOV_WGI_RQ_EST", "RQ.EST"], "source": 3, "search": "Regulatory Quality", "short": "Regulatory quality",
         "unit": "score", "decimals": 2, "direction": "up",
         "note": "Estimate from about -2.5 (weak) to 2.5 (strong)."},
        {"id": "corruption",   "codes": ["GOV_WGI_CC.EST", "GOV_WGI_CC_EST", "CC.EST"], "source": 3, "search": "Control of Corruption", "short": "Control of corruption",
         "unit": "score", "decimals": 2, "direction": "up",
         "note": "Estimate from about -2.5 (weak) to 2.5 (strong)."},
        {"id": "stability",    "codes": ["GOV_WGI_PV.EST", "GOV_WGI_PV_EST", "PV.EST"], "source": 3, "search": "Political Stability", "short": "Political stability",
         "unit": "score", "decimals": 2, "direction": "up",
         "note": "Political stability and absence of violence; about -2.5 to 2.5."},
    ]},
    {"id": "inclusion", "name": "Political inclusion", "indicators": [
        {"id": "voice",        "codes": ["GOV_WGI_VA.EST", "GOV_WGI_VA_EST", "VA.EST"], "source": 3, "search": "Voice and Accountability", "short": "Voice and accountability",
         "unit": "score", "decimals": 2, "direction": "up",
         "note": "How far citizens can take part in choosing their government, with free expression, association and media; estimate from about -2.5 (weak) to 2.5 (strong)."},
        {"id": "women_parl",   "codes": ["SG.GEN.PARL.ZS"], "source": 2, "short": "Women in parliament",
         "unit": "% of seats", "decimals": 1, "direction": "up",
         "note": "Share of seats in the national parliament (lower or single house) held by women, from the Inter-Parliamentary Union."},
        {"id": "fh_pr",        "provider": "fh", "slug": "political-rights-score-fh", "lo": 0, "hi": 40, "short": "Political rights",
         "unit": "score", "decimals": 0, "direction": "up",
         "note": "Freedom House political rights score, from 0 to 40: free and fair elections, political pluralism and participation, and a functioning government. The year is the year rated."},
        {"id": "fh_cl",        "provider": "fh", "slug": "civil-liberties-score-fh", "lo": 0, "hi": 60, "short": "Civil liberties",
         "unit": "score", "decimals": 0, "direction": "up",
         "note": "Freedom House civil liberties score, from 0 to 60: freedom of expression and belief, association, rule of law, and personal autonomy. The year is the year rated."},
        {"id": "excl_gender",  "provider": "vdem", "column": "v2xpe_exlgender", "short": "Exclusion by gender",
         "unit": "index", "decimals": 2, "direction": "down",
         "note": "V-Dem index of how far people are denied public services or a say in public life because of their gender, from 0 (none) to 1 (most). Lower is more inclusive."},
        {"id": "excl_social",  "provider": "vdem", "column": "v2xpe_exlsocgr", "short": "Exclusion by social group",
         "unit": "index", "decimals": 2, "direction": "down",
         "note": "V-Dem index of exclusion based on social group, such as ethnicity, religion, caste, race or language, from 0 (none) to 1 (most). Lower is more inclusive."},
        {"id": "excl_econ",    "provider": "vdem", "column": "v2xpe_exlecon", "short": "Exclusion by income group",
         "unit": "index", "decimals": 2, "direction": "down",
         "note": "V-Dem index of exclusion based on socio-economic group (income, wealth or class), from 0 (none) to 1 (most). Lower is more inclusive."},
        {"id": "excl_place",   "provider": "vdem", "column": "v2xpe_exlgeo", "short": "Exclusion by urban or rural home",
         "unit": "index", "decimals": 2, "direction": "down",
         "note": "V-Dem index of exclusion based on living in an urban or rural area, from 0 (none) to 1 (most). Lower is more inclusive."},
    ]},
    {"id": "trade", "name": "Trade and investment", "indicators": [
        {"id": "fdi",          "codes": ["BX.KLT.DINV.WD.GD.ZS"], "source": 2, "short": "Foreign direct investment",
         "unit": "% of GDP", "decimals": 1, "direction": None,
         "note": "Net inflows of foreign direct investment."},
        {"id": "trade_open",   "codes": ["NE.TRD.GNFS.ZS"], "source": 2, "short": "Trade openness",
         "unit": "% of GDP", "decimals": 0, "direction": None,
         "note": "Exports plus imports of goods and services."},
        {"id": "current_acct", "codes": ["BN.CAB.XOKA.GD.ZS"], "source": 2, "short": "Current account balance",
         "unit": "% of GDP", "decimals": 1, "direction": None,
         "note": "Positive values are surpluses, negative values deficits."},
    ]},
    {"id": "innovation", "name": "Innovation and intellectual property", "indicators": [
        {"id": "pat_res",      "codes": ["IP.PAT.RESD"], "source": 2, "short": "Patent applications by residents",
         "unit": "applications", "decimals": 0, "direction": None,
         "note": "Patent applications filed by residents of the country, all patent offices reporting to WIPO."},
        {"id": "pat_nres",     "codes": ["IP.PAT.NRES"], "source": 2, "short": "Patent applications by foreigners",
         "unit": "applications", "decimals": 0, "direction": None,
         "note": "Patent applications filed in the country by nonresidents; a signal of foreign interest in protecting inventions there."},
        {"id": "trademarks",   "codes": ["IP.TMK.NRCT"], "source": 2, "short": "Trademark applications by foreigners",
         "unit": "applications", "decimals": 0, "direction": None,
         "note": "Trademark applications filed in the country by nonresidents, by count; a signal of foreign brands entering the market."},
        {"id": "rnd",          "codes": ["GB.XPD.RSDV.GD.ZS"], "source": 2, "short": "R&D spending",
         "unit": "% of GDP", "decimals": 2, "direction": None,
         "note": "Gross domestic spending on research and development."},
        {"id": "hightech",     "codes": ["TX.VAL.TECH.MF.ZS"], "source": 2, "short": "High-tech exports",
         "unit": "% of manufactured exports", "decimals": 0, "direction": None,
         "note": "Exports with high R&D intensity, such as aerospace, computers, pharmaceuticals and scientific instruments."},
        {"id": "ip_paid",      "codes": ["BM.GSR.ROYL.CD"], "source": 2, "short": "IP payments abroad",
         "unit": "US$ billions", "decimals": 2, "direction": None, "scale": 1e9,
         "note": "Payments to other countries for the use of patents, trademarks, copyrights and similar rights, current US dollars."},
        {"id": "ip_recv",      "codes": ["BX.GSR.ROYL.CD"], "source": 2, "short": "IP receipts from abroad",
         "unit": "US$ billions", "decimals": 2, "direction": None, "scale": 1e9,
         "note": "Receipts from other countries for the use of the country's intellectual property, current US dollars."},
        {"id": "gdp",          "codes": ["NY.GDP.MKTP.CD"], "source": 2, "short": "GDP (economy size)",
         "unit": "US$ billions", "decimals": 0, "direction": None, "scale": 1e9,
         "note": "Gross domestic product in current US dollars; a rough guide to market size."},
    ]},
    {"id": "people", "name": "People and inequality", "indicators": [
        {"id": "unemployment", "codes": ["SL.UEM.TOTL.ZS"], "source": 2, "short": "Unemployment",
         "unit": "% of labor force", "decimals": 1, "direction": "down",
         "note": "Modeled ILO estimate."},
        {"id": "gini",         "codes": ["SI.POV.GINI"], "source": 2, "short": "Income inequality (Gini)",
         "unit": "index", "decimals": 1, "direction": "down",
         "note": "0 is perfect equality, 100 perfect inequality. Measured in survey years only."},
        {"id": "remittances",  "codes": ["BX.TRF.PWKR.DT.GD.ZS"], "source": 2, "short": "Remittances received",
         "unit": "% of GDP", "decimals": 1, "direction": None,
         "note": "Personal transfers and compensation of employees received."},
    ]},
    {"id": "health", "name": "Health", "indicators": [
        {"id": "life_exp",     "codes": ["SP.DYN.LE00.IN"], "source": 2, "short": "Life expectancy",
         "unit": "years", "decimals": 1, "direction": "up",
         "note": "Life expectancy at birth, total."},
        {"id": "under5",       "codes": ["SH.DYN.MORT"], "source": 2, "short": "Under-5 mortality",
         "unit": "per 1,000 births", "decimals": 0, "direction": "down",
         "note": "Deaths before age 5 per 1,000 live births."},
        {"id": "health_spend", "codes": ["SH.XPD.CHEX.GD.ZS"], "source": 2, "short": "Health spending",
         "unit": "% of GDP", "decimals": 1, "direction": None,
         "note": "Current health expenditure."},
    ]},
    {"id": "environment", "name": "Environment and climate", "indicators": [
        {"id": "co2",          "codes": ["EN.GHG.CO2.PC.CE.AR5", "EN.ATM.CO2E.PC"], "source": 2,
         "short": "CO₂ emissions per person", "unit": "tonnes", "decimals": 1, "direction": "down",
         "note": "Carbon dioxide emissions per person, excluding land use change."},
        {"id": "renewables",   "codes": ["EG.FEC.RNEW.ZS"], "source": 2, "short": "Renewable energy",
         "unit": "% of energy use", "decimals": 0, "direction": "up",
         "note": "Renewable share of total final energy consumption. Includes traditional biomass."},
        {"id": "pm25",         "codes": ["EN.ATM.PM25.MC.M3"], "source": 2, "short": "Air pollution (PM2.5)",
         "unit": "µg/m³", "decimals": 0, "direction": "down",
         "note": "Mean annual exposure to fine particulate matter."},
    ]},
]

# --------------------------------------------------------------------------------------
# World Bank API helpers
# --------------------------------------------------------------------------------------

session = requests.Session()
session.headers["User-Agent"] = "country-conditions-dashboard (github.com/ksekyere)"


def get_json(url: str, params: dict, tries: int = 4) -> list:
    """GET a World Bank API URL and return the parsed JSON, retrying on network errors."""
    for attempt in range(1, tries + 1):
        try:
            r = session.get(url, params=params, timeout=60)
            r.raise_for_status()
            payload = r.json()
            # The API returns [metadata, records]; errors come back as [{"message": ...}]
            if isinstance(payload, list) and payload and "message" in payload[0]:
                return []
            return payload
        except (requests.RequestException, ValueError) as err:
            if attempt == tries:
                print(f"  ! giving up on {url}: {err}", file=sys.stderr)
                return []
            time.sleep(2 * attempt)
    return []


def fetch_indicator(code: str, source: int | None, countries: list[str]) -> pd.DataFrame:
    """All countries' annual values for one indicator, as a tidy DataFrame."""
    url = f"{API}/country/{';'.join(countries)}/indicator/{code}"
    params = {"format": "json", "date": f"{START_YEAR}:{END_YEAR}", "per_page": 20000}
    if source is not None:
        params["source"] = source
    payload = get_json(url, params)
    if len(payload) < 2 or not payload[1]:
        return pd.DataFrame(columns=["iso3", "year", "value"])
    df = pd.DataFrame(
        {"iso3": rec["countryiso3code"], "year": int(rec["date"]), "value": rec["value"]}
        for rec in payload[1]
    )
    return df.dropna(subset=["value"])


def search_indicator(source: int, name: str) -> list[str]:
    """Find indicator codes in a source whose name contains `name` and is an estimate."""
    payload = get_json(f"{API}/sources/{source}/indicators", {"format": "json", "per_page": 5000})
    try:
        hits = [i["id"] for i in payload[1]
                if name.lower() in i.get("name", "").lower() and "estimate" in i.get("name", "").lower()]
    except (IndexError, TypeError, KeyError):
        return []
    return hits


def fetch_indicator_name(code: str, source: int | None) -> tuple[str, str]:
    """Official indicator name and source organization, for citations."""
    params = {"format": "json"}
    if source is not None:
        params["source"] = source
    payload = get_json(f"{API}/indicator/{code}", params)
    try:
        meta = payload[1][0]
        return meta.get("name", code), (meta.get("sourceOrganization") or "").strip()
    except (IndexError, TypeError, KeyError):
        return code, ""


def fetch_country_names(countries: list[str]) -> dict[str, str]:
    payload = get_json(f"{API}/country/{';'.join(countries)}", {"format": "json", "per_page": 100})
    try:
        return {c["id"]: c["name"] for c in payload[1]}
    except (IndexError, TypeError, KeyError):
        return {}


# --------------------------------------------------------------------------------------
# Political inclusion: V-Dem and Freedom House
# --------------------------------------------------------------------------------------

_VDEM: dict = {}


def load_vdem() -> tuple[pd.DataFrame | None, str]:
    """V-Dem country-year data from V-Dem's own data package on GitHub (downloaded once)."""
    if "df" in _VDEM:
        return _VDEM["df"], _VDEM["version"]
    df, version = None, ""
    try:
        import pyreadr   # reads the package's .RData file without R
        resp = requests.get(VDEM_DATA, timeout=180)
        resp.raise_for_status()
        tmp = ROOT / "data" / ".vdem_download.RData"
        tmp.write_bytes(resp.content)
        try:
            frames = pyreadr.read_r(str(tmp))
        finally:
            tmp.unlink(missing_ok=True)
        df = next(iter(frames.values()))
        df["year"] = pd.to_numeric(df["year"], errors="coerce")
        desc = requests.get(VDEM_DESCRIPTION, timeout=30).text
        m = re.search(r"^Version:\s*(\d+)", desc, flags=re.M)
        version = f"v{m.group(1)}" if m else ""
    except Exception as err:
        print(f"  ! could not load V-Dem data: {err}", file=sys.stderr)
        df = None
    _VDEM.update(df=df, version=version)
    return df, version


def fetch_vdem(column: str, countries: list[str]) -> tuple[pd.DataFrame, str]:
    df, version = load_vdem()
    if df is None or column not in df.columns:
        if df is not None:
            print(f"  ! V-Dem has no column {column}", file=sys.stderr)
        return pd.DataFrame(columns=["iso3", "year", "value"]), version
    out = df[["country_text_id", "year", column]].rename(
        columns={"country_text_id": "iso3", column: "value"})
    out = out[out["iso3"].isin(countries) & out["year"].between(START_YEAR, END_YEAR)].dropna(subset=["value"])
    out["year"] = out["year"].astype(int)
    return out, version


def fetch_fh(slug: str, lo: float, hi: float, countries: list[str]) -> pd.DataFrame:
    """Freedom House scores from Our World in Data's copy (columns entity, code, year, one score
    column and owid_region)."""
    empty = pd.DataFrame(columns=["iso3", "year", "value"])
    try:
        resp = requests.get(OWID_CSV.format(slug=slug), timeout=60,
                            headers={"User-Agent": "country-conditions-pipeline (github.com/ksekyere)"})
        resp.raise_for_status()
        raw = pd.read_csv(io.StringIO(resp.text))
    except Exception as err:
        print(f"  ! could not download {slug}: {err}", file=sys.stderr)
        return empty
    # Column names vary in case, and Our World in Data adds its own region column (owid_region)
    raw.columns = [str(c).strip().lower() for c in raw.columns]
    value_cols = [c for c in raw.columns
                  if c not in ("entity", "code", "year") and not c.startswith("owid_")
                  and pd.api.types.is_numeric_dtype(raw[c])]
    if "code" not in raw.columns or "year" not in raw.columns or len(value_cols) != 1:
        print(f"  ! unexpected columns in {slug}: {list(raw.columns)}", file=sys.stderr)
        return empty
    out = raw.rename(columns={"code": "iso3", value_cols[0]: "value"})[["iso3", "year", "value"]]
    out = out[out["iso3"].isin(countries) & out["year"].between(START_YEAR, END_YEAR)].dropna(subset=["value"])
    if not out["value"].between(lo, hi).all():
        print(f"  ! {slug} has values outside {lo}-{hi}; the scale may have changed, so it was not used",
              file=sys.stderr)
        return empty
    out["year"] = out["year"].astype(int)
    return out


def previous_data(path: Path) -> dict:
    """The last data file, so an indicator whose source is down keeps its old values."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


# --------------------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------------------

# --------------------------------------------------------------------------------------
# Reference data for the Patent viability screen
# --------------------------------------------------------------------------------------

def read_ip_reference(countries: list[str]) -> dict:
    """Treaty membership and Special 301 status, from the hand-checked CSV."""
    if not IP_REFERENCE.exists():
        print(f"  ! {IP_REFERENCE.relative_to(ROOT)} not found; the viability screen will be incomplete",
              file=sys.stderr)
        return {}
    ref = pd.read_csv(IP_REFERENCE, dtype=str, keep_default_na=False)   # keep "n/a" as text
    out = {}
    for row in ref.itertuples(index=False):
        if row.iso3 in countries:
            out[row.iso3] = {
                "pct": row.pct_member.strip() == "1",
                "paris": row.paris_member.strip() == "1",
                "special301": row.special301.strip(),
                "note": row.note.strip(),
            }
    missing = [c for c in countries if c not in out]
    if missing:
        print(f"  ! no reference row for: {', '.join(missing)}", file=sys.stderr)
    print(f"  IP reference data             {len(out)} countries (Special 301: {SPECIAL301_YEAR})")
    return out


def read_wjp_civil_justice(countries: list[str]) -> dict:
    """Optional: latest World Justice Project Civil Justice score (0 to 1) per country.

    Looks for an .xlsx in data/sources/ with "wjp" in its name. The WJP layout has changed over
    the years, so this searches each sheet for a header row containing a country-code column,
    a year column and a "Civil Justice" factor column, and skips the file if it can't find them.
    """
    files = sorted(SOURCES.glob("*[wW][jJ][pP]*.xls*")) if SOURCES.exists() else []
    if not files:
        print("  World Justice Project file    not found (optional; skipped)")
        return {}
    path = files[-1]
    try:
        sheets = pd.read_excel(path, sheet_name=None, header=None)
    except Exception as err:      # e.g. openpyxl not installed, or an unreadable file
        print(f"  ! could not read {path.name}: {err}", file=sys.stderr)
        return {}

    for raw in sheets.values():
        for h in range(min(15, len(raw))):
            header = [str(v).strip() for v in raw.iloc[h].tolist()]
            low = [v.lower() for v in header]
            code_col = next((i for i, v in enumerate(low) if v in ("country code", "country_code", "iso3", "code")), None)
            year_col = next((i for i, v in enumerate(low) if v in ("year", "edition")), None)
            cj_col = next((i for i, v in enumerate(low)
                           if "civil justice" in v and not v[:1].isdigit()), None)
            if None in (code_col, year_col, cj_col):
                continue
            df = raw.iloc[h + 1:, [code_col, year_col, cj_col]]
            df.columns = ["iso3", "year", "score"]
            df["year"] = df["year"].astype(str).str.extract(r"(\d{4})(?!.*\d{4})")[0]
            df["score"] = pd.to_numeric(df["score"], errors="coerce")
            df = df.dropna(subset=["year", "score"])
            df = df[df["iso3"].astype(str).str.upper().isin(countries)]
            if df.empty:
                continue
            df["year"] = df["year"].astype(int)
            latest = df.sort_values("year").groupby(df["iso3"].astype(str).str.upper()).tail(1)
            out = {str(r.iso3).upper(): {"score": round(float(r.score), 3), "year": int(r.year)}
                   for r in latest.itertuples(index=False)}
            print(f"  World Justice Project         {len(out)} countries, Civil Justice "
                  f"(latest {max(v['year'] for v in out.values())})")
            return out
    print(f"  ! couldn't find Country Code, Year and Civil Justice columns in {path.name}; skipped",
          file=sys.stderr)
    return {}


def main() -> None:
    countries = [c for region in REGIONS for c in region["countries"]]
    names = fetch_country_names(countries)
    missing_names = [c for c in countries if c not in names]
    if missing_names:
        print(f"  ! no name returned for: {', '.join(missing_names)}", file=sys.stderr)

    prev = previous_data(OUT_JSON)
    frames, indicators, stale = [], {}, []
    for theme in THEMES:
        for ind in theme["indicators"]:
            provider = ind.get("provider", "wb")
            df, used = pd.DataFrame(), None
            if provider == "vdem":
                df, version = fetch_vdem(ind["column"], countries)
                if not df.empty:
                    used = ind["column"]
                    official_name = f"V-Dem {ind['column']}"
                    source_name = f"V-Dem Dataset {version}".strip()
                    organization = "Varieties of Democracy (V-Dem) Institute, University of Gothenburg"
            elif provider == "fh":
                df = fetch_fh(ind["slug"], ind["lo"], ind["hi"], countries)
                if not df.empty:
                    used = ind["slug"]
                    official_name = ind["short"] + " score"
                    source_name = "Freedom House, Freedom in the World (via Our World in Data)"
                    organization = "Freedom House"
            else:
                # Try each listed code with its source, then without a source filter
                attempts = [(code, src) for src in (ind["source"], None) for code in ind["codes"]]
                for code, src in attempts:
                    df = fetch_indicator(code, src, countries)
                    if not df.empty:
                        used = code
                        break
            # Last resort: look the code up by name in the source's indicator list
            if used is None and provider == "wb" and ind.get("search"):
                for code in search_indicator(ind["source"], ind["search"]):
                    df = fetch_indicator(code, ind["source"], countries)
                    if not df.empty:
                        used = code
                        print(f"  (found {ind['short']} by name as {code})")
                        break
            if used is None:
                # Keep last month's values rather than dropping the indicator from the dashboard
                old = prev.get("data", {}).get(ind["id"])
                if old and ind["id"] in prev.get("indicators", {}):
                    df = pd.DataFrame([(iso3, y, v) for iso3, pts in old.items() for y, v in pts],
                                      columns=["iso3", "year", "value"])
                    df["indicator"] = ind["id"]
                    frames.append(df)
                    indicators[ind["id"]] = {**prev["indicators"][ind["id"]], "refreshed": False}
                    stale.append(ind["short"])
                    print(f"  ! {ind['short']}: source not reachable; kept values from the previous data file",
                          file=sys.stderr)
                else:
                    print(f"  ! no data for {ind['short']}; skipped", file=sys.stderr)
                continue

            if ind.get("scale"):
                df["value"] = df["value"] / ind["scale"]
            if provider == "wb":
                official_name, organization = fetch_indicator_name(used, ind["source"])
                if official_name == used:   # name lookup can fail for renamed codes; try without source
                    official_name, organization = fetch_indicator_name(used, None)
                source_name = "Worldwide Governance Indicators" if ind["source"] == 3 else "World Development Indicators"
            df["indicator"] = ind["id"]
            frames.append(df)
            indicators[ind["id"]] = {
                "short": ind["short"],
                "name": official_name,
                "code": used,
                "unit": ind["unit"],
                "decimals": ind["decimals"],
                "direction": ind["direction"],
                "note": ind["note"],
                "source": source_name,
                "organization": organization,
                "refreshed": True,
            }
            print(f"  {ind['short']:<28} {used:<24} {len(df):>5} values, "
                  f"{df['year'].min()}–{df['year'].max()}")

    if not frames:
        sys.exit("No data downloaded. Check your internet connection and try again.")

    long = pd.concat(frames, ignore_index=True)
    long = long[long["iso3"].isin(countries)]
    long["value"] = long["value"].astype(float)
    long = long.sort_values(["indicator", "iso3", "year"]).reset_index(drop=True)

    # Tidy CSV for analysis in pandas, R or a spreadsheet
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    long.assign(country=long["iso3"].map(names))[
        ["indicator", "iso3", "country", "year", "value"]
    ].to_csv(OUT_CSV, index=False)

    # Compact JSON for the dashboard: data[indicator][iso3] = [[year, value], ...]
    data: dict[str, dict[str, list]] = {}
    for (ind_id, iso3), grp in long.groupby(["indicator", "iso3"]):
        dec = indicators[ind_id]["decimals"] + 2   # keep a little extra precision for charts
        data.setdefault(ind_id, {})[iso3] = [[int(y), round(float(v), dec)] for y, v in zip(grp["year"], grp["value"])]

    print()
    ip_reference = read_ip_reference(countries)
    wjp = read_wjp_civil_justice(countries)

    region_of = {c: r["id"] for r in REGIONS for c in r["countries"]}
    out = {
        "meta": {
            "title": "Country Conditions",
            "source": "World Bank, World Development Indicators and Worldwide Governance Indicators; "
                      "V-Dem Institute (CC BY-SA 4.0); Freedom House, Freedom in the World",
            "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "first_year": int(long["year"].min()),
            "last_year": int(long["year"].max()),
            "sample": False,
            "not_refreshed": stale,
        },
        "regions": [{"id": r["id"], "name": r["name"], "countries": r["countries"]} for r in REGIONS],
        "countries": {c: {"name": names.get(c, c), "region": region_of[c]} for c in countries},
        "themes": [
            {"id": t["id"], "name": t["name"],
             "indicators": [i["id"] for i in t["indicators"] if i["id"] in indicators]}
            for t in THEMES
        ],
        "indicators": indicators,
        "data": data,
        "ip_reference": {"special301_year": SPECIAL301_YEAR, "countries": ip_reference},
        "wjp_civil_justice": wjp,
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    size_kb = OUT_JSON.stat().st_size / 1024
    print(f"\nWrote {OUT_JSON.relative_to(ROOT)} ({size_kb:.0f} KB) and {OUT_CSV.relative_to(ROOT)}")
    print(f"{len(indicators)} indicators, {len(countries)} countries, "
          f"{out['meta']['first_year']}–{out['meta']['last_year']}")


if __name__ == "__main__":
    main()
