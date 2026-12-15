# site-check-desk

Type an address and a use (drive-through cafe, chain retail store, warehouse). It finds the zoning district on the city's own map, says whether the use is allowed by right, needs a hearing, or is not allowed, quotes the code section, lists what would slow it down, and shows how long similar permits actually took. Chicago and San Francisco.

Demo: https://pranavgudise.dev/site-check-desk/

## What it found

Checked against permits the cities actually issued since 2019:

- 44 of the 53 new drive-throughs Chicago permitted sit in districts where the use table says special use (a Zoning Board of Appeals hearing). None sits on a pedestrian street, where 17-3-0504-H bans them. The other 9 are in Planned Developments and other districts the tool routes to an expert.
- 17 of 20 San Francisco permits that name formula retail are in neighborhood commercial districts, where 703.4(b) requires conditional use.
- 48 of 64 new Chicago warehouses are in Planned Developments or Planned Manufacturing Districts, where the base use table does not decide. A rule table covers the easy quarter of industrial sites; the rest is reading each PD ordinance.
- A live check of 500 Hayes St caught a naming gap: the city zoning map calls the Hayes-Gough NCT district "HAYES NCT", so a name match on the code's spelling would have missed a district that bans chains outright (303.1(f)(1)). The rule now matches the map's spelling and a test covers it.

## How it works

1. Address to point with OpenStreetMap Nominatim.
2. Point to zoning district with a spatial query on the city's open zoning map (Chicago dj47-wfun plus the pedestrian street layer v6kn-gc9b; DataSF 3i4a-hu95).
3. District and use to a call from `rules/rules.json`, a hand-read table that quotes the code text and section. No model guesses a zoning answer. Anything not in the table returns "Send to an expert" with the reason.
4. Timelines are every similar permit issued since 2019 (Chicago ydr8-5enu, DataSF i98e-djp9), filing to issue.

`scripts/pull.py` refreshes the timelines and the backtest weekly in GitHub Actions; `scripts/build_docs.py` writes the page data.

## Run it

```
pip install requests shapely pytest
python -m pytest -q tests
python scripts/pull.py
python scripts/build_docs.py
```

## Limits

Two cities, three uses, the districts listed on the page. It does not check height, parking, signs or building code. A hearing call says a hearing is required, not how it will go.
