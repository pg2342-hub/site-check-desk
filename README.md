# site-check-desk

Type an address and a use (drive-through cafe, chain retail store, warehouse). It finds the zoning district on the city's own map, says whether the use is allowed by right, needs a hearing, or is not allowed, quotes the code section, lists what would slow it down, and shows how long similar permits actually took. Chicago and San Francisco.

Demo: https://pranavgudise.dev/site-check-desk/

## What it found

Checked against projects the cities actually permitted since 2019, counted once per address, after dropping revision and foundation-only permits and keyword matches that are not this kind of project (car washes, banks, interior repairs, "no formula retail" notes). The counts per step are in `data/timelines.json`.

- 38 of the 45 new drive-through projects Chicago permitted sit in districts where the use table says special use (a Zoning Board of Appeals hearing). None sits on or within about 25 m of a pedestrian street, where 17-3-0504-H bans them. The other 7 are in Planned Developments and other districts the tool routes to an expert.
- 11 of 13 San Francisco formula retail projects are in neighborhood commercial districts, where 703.4(b) requires conditional use.
- 24 of 34 new Chicago warehouse projects are in Planned Developments or Planned Manufacturing Districts, where the base use table does not decide. That is expected, since many large Chicago sites must be built as Planned Developments, and it means most industrial sites need someone to read that district's own ordinance.
- No issued project got a not allowed call. That only shows the tool does not block sites the city approved; it cannot show the tool never says yes to a site an expert would reject.
- A live check of 500 Hayes St caught a naming gap: the city zoning map calls the Hayes-Gough NCT district "HAYES NCT", so a name match on the code's spelling would have missed a district that bans chains outright (303.1(f)(1)). The rule now matches the map's spelling and a test covers it.

## How it works

1. Address to point with OpenStreetMap Nominatim.
2. Point to zoning district with a spatial query on the city's open zoning map (Chicago dj47-wfun plus the pedestrian street layer v6kn-gc9b; DataSF 3i4a-hu95).
3. District and use to a call from `rules/rules.json`, a hand-read table that quotes the code text and section. No model guesses a zoning answer. Anything not in the table returns "Send to an expert" with the reason.
4. Timelines are every similar building permit issued since 2019 (Chicago ydr8-5enu, DataSF i98e-djp9), filing to issue, one per address. A zoning hearing happens before the building permit is filed, so it is not in these numbers.

`scripts/pull.py` refreshes the timelines and the backtest weekly in GitHub Actions; `scripts/build_docs.py` writes the page data.

## Run it

```
pip install requests shapely pytest
python -m pytest -q tests
python scripts/pull.py
python scripts/build_docs.py
```

## Limits

Two cities, three uses, the districts listed on the page. It does not check height, parking, signs or building code. A hearing call says a hearing is required, not how it will go. It assumes a new use; re-tenanting a site with an existing drive-through or a past special use, drive-through stacking, and curb cuts are not checked. Nominatim is fine for a demo but not for production lookups.
