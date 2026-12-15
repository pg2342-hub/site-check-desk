"""Pull permit timelines and backtest the rule table against permits the cities actually issued.

Runs in GitHub Actions (city open-data portals). Writes data/timelines.json and data/backtest.json.
"""
import json, re, statistics, sys, time, pathlib, datetime as dt
import requests
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from site_check import check

OUT = pathlib.Path(__file__).parent.parent / "data"
OUT.mkdir(exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "site-check-desk (github.com/pg2342-hub/site-check-desk)"
LOG = []

CHI_PERMITS = "https://data.cityofchicago.org/resource/ydr8-5enu.json"
CHI_ZONES = "https://data.cityofchicago.org/resource/dj47-wfun.json"
CHI_PED = "https://data.cityofchicago.org/resource/v6kn-gc9b.json"  # pedestrian street overlay polygons
SF_PERMITS = "https://data.sfgov.org/resource/i98e-djp9.json"
SF_ZONES = "https://data.sfgov.org/resource/3i4a-hu95.json"


def get(url, params, tries=5):
    for i in range(tries):
        try:
            r = S.get(url, params=params, timeout=90)
            if r.status_code == 200:
                return r.json()
            LOG.append(f"{r.status_code} {url} {params} {r.text[:300]}")
        except Exception as e:  # network hiccup
            LOG.append(f"ERR {url} {e}")
        time.sleep(5 * (i + 1))
    return []


def days(a, b):
    try:
        return (dt.datetime.fromisoformat(b[:19]) - dt.datetime.fromisoformat(a[:19])).days
    except Exception:
        return None


def summarize(rows, start, end, ident):
    ds = sorted(d for r in rows if (d := days(r.get(start, ""), r.get(end, ""))) is not None and d >= 0)
    if not ds:
        return {"n": 0}
    q = lambda p: ds[min(len(ds) - 1, int(p * len(ds)))]
    slow = sorted(rows, key=lambda r: -(days(r.get(start, ""), r.get(end, "")) or -1))[:3]
    return {"n": len(ds), "all_days": ds, "median_days": statistics.median(ds), "p25_days": q(0.25), "p75_days": q(0.75),
            "p90_days": q(0.9), "max_days": ds[-1],
            "slowest": [{"permit": r.get(ident), "days": days(r.get(start, ""), r.get(end, "")),
                         "address": addr(r), "description": (r.get("work_description") or r.get("description") or "")[:160]}
                        for r in slow]}


def addr(r):
    if "street_name" in r and "street_direction" in r:
        return f'{r.get("street_number","")} {r.get("street_direction","")} {r.get("street_name","")}'.strip()
    return f'{r.get("street_number","")} {r.get("street_name","")} {r.get("street_suffix","")}'.strip()


SINCE = "2019-01-01T00:00:00"
CHI_QUERIES = {
    "drive_thru": "permit_type='PERMIT - NEW CONSTRUCTION' AND (upper(work_description) like '%DRIVE%THRU%' OR upper(work_description) like '%DRIVE%THROUGH%')",
    "warehouse": "permit_type='PERMIT - NEW CONSTRUCTION' AND upper(work_description) like '%WAREHOUSE%'",
    "chain_retail": "permit_type='PERMIT - RENOVATION/ALTERATION' AND upper(work_description) like '%RETAIL%' AND upper(work_description) like '%INTERIOR%'",
}
# Keyword searches pull in permits that are not a new project of this type. Drop them, and keep one permit per address
# (the city files separate foundation, superstructure and revision permits for one building).
COMMON_X = r"FOUNDATION ONLY|REVISION|REINSTATE|EXTENSION OF PERMIT|TEMPORARY"
EXCLUDE = {
    ("chicago", "drive_thru"): COMMON_X + r"|CAR ?WASH|GAS STATION|FUEL|BANK|\bATM\b|CURRENCY EXCHANGE",
    ("chicago", "warehouse"): COMMON_X + r"|INTERIOR|REPAIR|FROM WAREHOUSE|CONVERT FROM|CNG|FUELING|PARKING LOT|CONVEYOR",
    ("chicago", "chain_retail"): COMMON_X,
    ("sf", "chain_retail"): COMMON_X + r"|\bNO FORMULA|NON[- ]?FORMULA|NOT (A )?FORMULA|\bSIGNS?\b|ACCESSIB|DISABLED ACCESS|TO DOCUMENT|LEGALIZ",
    ("sf", "warehouse"): COMMON_X,
}


def clean(city, use, rows, start):
    """Drop keyword false positives, then keep the earliest-filed permit at each address."""
    desc = lambda r: (r.get("work_description") or r.get("description") or "").upper()
    kept = [r for r in rows if not re.search(EXCLUDE[(city, use)], desc(r))]
    by_addr = {}
    for r in sorted(kept, key=lambda r: r.get(start) or "9999"):
        by_addr.setdefault(re.sub(r"\s+", " ", addr(r).upper()), r)
    out = list(by_addr.values())
    LOG.append(f"{city} {use}: {len(rows)} permits matched, {len(rows) - len(kept)} dropped as not a new project of this type, "
               f"{len(kept) - len(out)} duplicate permits at the same address, {len(out)} projects kept")
    return out, {"permits_matched": len(rows), "dropped_not_this_use": len(rows) - len(kept), "dropped_same_address": len(kept) - len(out)}


SF_QUERIES = {
    "chain_retail": "upper(description) like '%FORMULA RETAIL%' AND NOT upper(description) like '%NON%FORMULA%' AND NOT upper(description) like '%NOT FORMULA%'",
    "warehouse": "upper(proposed_use) like '%WAREHOUSE%' AND upper(permit_type_definition) like '%NEW CONSTRUCTION%'",
}


def ped_where(lat, lon):
    """A building's point can sit back from the street, so test a ~25 m box around it against the pedestrian street layer."""
    la, lo, dy, dx = float(lat), float(lon), 0.00023, 0.0003
    ring = f"{lo-dx} {la-dy}, {lo+dx} {la-dy}, {lo+dx} {la+dy}, {lo-dx} {la+dy}, {lo-dx} {la-dy}"
    return f"intersects(the_geom,'POLYGON (({ring}))')"


def chi_zone(lat, lon):
    where = f"intersects(the_geom,'POINT ({lon} {lat})')"
    rows = get(CHI_ZONES, {"$select": "zone_class,pd_num", "$where": where, "$limit": 2})
    if not rows:
        return None
    ped = get(CHI_PED, {"$select": "name", "$where": ped_where(lat, lon), "$limit": 1})
    rows[0]["pedstreet_"] = ped[0]["name"] if ped else None
    return rows[0]


_SF_POLYS = None


def sf_zone(lat, lon):
    """SF rate-limits point queries, so load the zoning map once and test points locally."""
    global _SF_POLYS
    from shapely.geometry import shape, Point
    if _SF_POLYS is None:
        feats = (get(SF_ZONES.replace(".json", ".geojson"), {"$limit": 50000}) or {}).get("features", [])
        _SF_POLYS = [(shape(f["geometry"]), f["properties"]) for f in feats if f.get("geometry")]
        LOG.append(f"sf zoning polygons: {len(_SF_POLYS)}")
    pt = Point(float(lon), float(lat))
    for geom, props in _SF_POLYS:
        if geom.contains(pt):
            return props
    return None


def ped_example():
    """One real lot on a Chicago pedestrian street, for the page's examples."""
    from shapely.geometry import shape
    fc = get(CHI_PED.replace(".json", ".geojson"), {"$limit": 40}) or {}
    for f in fc.get("features", []):
        pt = shape(f["geometry"]).representative_point()
        z = chi_zone(pt.y, pt.x)
        if not z or not str(z.get("zone_class", "")).startswith("B3"):
            continue
        r = get("https://nominatim.openstreetmap.org/reverse", {"format": "json", "lat": pt.y, "lon": pt.x, "zoom": 18})
        a = r.get("address", {}) if isinstance(r, dict) else {}
        time.sleep(1.2)
        if a.get("road") and a.get("house_number"):
            LOG.append(f"ped example: {a} {z}")
            return [{"city": "chicago", "u": "drive_thru", "addr": f"{a['house_number']} {a['road']}",
                     "zone": z.get("zone_class"), "name": "", "ped": True,
                     "via": "City zoning map and pedestrian street layer"}]
    return None


def main():
    LOG.append("pedestrian street names: " + json.dumps(get(CHI_PED, {"$select": "name,count(*)", "$group": "name", "$limit": 50})))
    timelines, backtest, samples = {"chicago": {}, "sf": {}}, {"chicago": {}, "sf": {}}, {}
    for use, where in CHI_QUERIES.items():
        rows = get(CHI_PERMITS, {"$where": f"({where}) AND issue_date >= '{SINCE}'", "$limit": 5000, "$order": "issue_date DESC"})
        samples[f"chicago_{use}"] = rows[:2]
        rows, counts = clean("chicago", use, rows, "application_start_date")
        timelines["chicago"][use] = {**summarize(rows, "application_start_date", "issue_date", "permit_"), **counts}
        if use == "chain_retail":
            continue
        tally, cases = {}, []
        for r in rows[:400]:
            lat, lon = r.get("latitude"), r.get("longitude")
            if not lat or not lon:
                continue
            z = chi_zone(lat, lon)
            if not z:
                continue
            v = check("chicago", z.get("zone_class"), use, z.get("pedstreet_"))
            st = v["status"]
            tally[st] = tally.get(st, 0) + 1
            cases.append({"permit": r.get("permit_"), "address": addr(r), "issued": r.get("issue_date", "")[:10],
                          "zone": z.get("zone_class"), "pd": z.get("pd_num"), "pedstreet": z.get("pedstreet_"),
                          "verdict": st, "section": v.get("section"), "why": v.get("why"),
                          "description": (r.get("work_description") or "")[:200]})
            time.sleep(0.15)
        backtest["chicago"][use] = {"tally": tally, "cases": cases, "projects": len(rows)}
    for use, where in SF_QUERIES.items():
        rows = get(SF_PERMITS, {"$where": f"({where}) AND issued_date >= '{SINCE}'", "$limit": 5000, "$order": "issued_date DESC"})
        samples[f"sf_{use}"] = rows[:2]
        rows, counts = clean("sf", use, rows, "filed_date")
        timelines["sf"][use] = {**summarize(rows, "filed_date", "issued_date", "permit_number"), **counts}
        tally, cases = {}, []
        for r in rows[:400]:
            loc = r.get("location") or {}
            coords = loc.get("coordinates") if isinstance(loc, dict) else None
            if not coords:
                continue
            lon, lat = coords
            z = sf_zone(lat, lon)
            if not z:
                continue
            v = check("sf", z.get("zoning_sim"), use, name=z.get("districtna"))
            st = v["status"]
            tally[st] = tally.get(st, 0) + 1
            cases.append({"permit": r.get("permit_number"), "address": addr(r), "issued": r.get("issued_date", "")[:10],
                          "zone": z.get("zoning_sim"), "district": z.get("districtna"), "verdict": st,
                          "section": v.get("section"), "why": v.get("why"),
                          "description": (r.get("description") or "")[:200]})
        backtest["sf"][use] = {"tally": tally, "cases": cases, "projects": len(rows)}
    extra = ped_example()
    if extra:
        (OUT / "extra_examples.json").write_text(json.dumps(extra, indent=1))
    stamp = dt.datetime.utcnow().strftime("%Y-%m-%d")
    (OUT / "timelines.json").write_text(json.dumps({"pulled": stamp, "since": SINCE[:10], "cities": timelines}, indent=1))
    (OUT / "backtest.json").write_text(json.dumps({"pulled": stamp, "cities": backtest}, indent=1))
    (OUT / "pull_log.json").write_text(json.dumps({"log": LOG, "samples": samples}, indent=1, default=str))


if __name__ == "__main__":
    main()
