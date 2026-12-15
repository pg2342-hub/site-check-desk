"""Copy the rule table and pulled data into docs/ and write the page's examples and backtest summary."""
import json, re, shutil, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from site_check import check

ROOT = pathlib.Path(__file__).parent.parent
DOCS = ROOT / "docs"
(DOCS / "data").mkdir(parents=True, exist_ok=True)
shutil.copy(ROOT / "rules" / "rules.json", DOCS / "rules.json")
T = json.loads((ROOT / "data" / "timelines.json").read_text())
B = json.loads((ROOT / "data" / "backtest.json").read_text())
(DOCS / "data" / "timelines.json").write_text(json.dumps(T))

# Re-run the current rules over the stored cases so the page never shows a stale call.
for city, uses in B["cities"].items():
    for use, s in uses.items():
        tally = {}
        for c in s["cases"]:
            v = check(city, c["zone"], use, c.get("pedstreet"), c.get("district"))
            c["verdict"] = v["status"]
            tally[v["status"]] = tally.get(v["status"], 0) + 1
        s["tally"] = tally

chi = B["cities"]["chicago"]
sf = B["cities"]["sf"]
dt, wh, fr = chi["drive_thru"], chi["warehouse"], sf["chain_retail"]
n_dt, n_wh, n_fr = len(dt["cases"]), len(wh["cases"]), len(fr["cases"])
t = lambda s, k: s["tally"].get(k, 0)
B["point"] = (
    f"<b>{t(dt, 'S')} of the {n_dt}</b> new drive-through projects Chicago permitted since 2019 sit in districts where the table says "
    f"special use, which means a Zoning Board of Appeals hearing before the building permit. {t(dt, 'EXPERT')} are in Planned Developments "
    f"and other districts the tool sends to an expert. In San Francisco, <b>{t(fr, 'C')} of {n_fr}</b> formula retail projects are in "
    f"neighborhood commercial districts, where the tool says conditional use. Each project is counted once per address, after dropping "
    f"revision and foundation-only permits and keyword matches that are not this kind of project."
)
xs = [(city, use, c) for city, uses in B["cities"].items() for use, s_ in uses.items() for c in s_["cases"] if c["verdict"] == "X"]
B["note"] = (
    f"Warehouses are where a rule table runs out. {t(wh, 'EXPERT')} of {n_wh} new Chicago warehouse projects since 2019 are in Planned "
    f"Developments or Planned Manufacturing Districts, where the base table does not decide. That is expected, since many large Chicago sites "
    f"must be built as Planned Developments, and it means most industrial sites need someone to read that district's own ordinance. "
    + (f"{len(xs)} issued project{'s' if len(xs) != 1 else ''} got a not allowed call ("
       + "; ".join(f"{c['address'].title()}, zone {c['zone']}" for _, _, c in xs[:4])
       + "), which an expert should look at: the permit may predate the rule, or the lookup may be wrong."
       if xs else "No issued project got a not allowed call.")
)
# Raw work descriptions name businesses; keep them in data/ for the record but not on the page.
for uses in B["cities"].values():
    for s_ in uses.values():
        for c in s_["cases"]:
            c.pop("description", None)
for uses in T["cities"].values():
    for s_ in uses.values():
        for c in s_.get("slowest", []):
            c.pop("description", None)
(DOCS / "data" / "timelines.json").write_text(json.dumps(T))
(DOCS / "data" / "backtest.json").write_text(json.dumps(B))


def pick(city, use, cases, pred, label=None):
    for c in cases:
        if pred(c):
            return {"city": city, "u": use, "addr": re.sub(r"(\d)(St|Nd|Rd|Th)\b", lambda m: m.group(1) + m.group(2).lower(), c["address"].title()), "zone": c["zone"], "name": c.get("district") or "",
                    "ped": bool(c.get("pedstreet")), "via": f"Site of permit {c['permit']}" + (f" ({label})" if label else f", issued {c['issued']}")}


ex = [
    pick("chicago", "drive_thru", dt["cases"], lambda c: c["zone"].startswith("B3")),
    pick("chicago", "warehouse", wh["cases"], lambda c: c["zone"].startswith("M")),
    pick("chicago", "warehouse", wh["cases"], lambda c: c["zone"].startswith("PMD")),
    pick("sf", "chain_retail", fr["cases"], lambda c: c["zone"] == "NCD"),
    pick("sf", "drive_thru", fr["cases"], lambda c: c["zone"] == "NC-3", "a formula retail permit"),
]
extra = ROOT / "data" / "extra_examples.json"
if extra.exists():
    ex += json.loads(extra.read_text())
(DOCS / "data" / "examples.json").write_text(json.dumps([e for e in ex if e], indent=1))
print(json.dumps([e for e in ex if e], indent=1))

# Prototype: three rollout programs built from real permitted sites (and one live lookup), scored by the same rules.
PROGRAMS = [
    {"id": "chi-dt", "name": "Drive-through cafes, Chicago", "city": "chicago", "use": "drive_thru", "sites": [
        ("5947 S Kedzie Ave", "B3-1", "", False), ("2442 W Cermak Rd", "M2-3", "", False), ("3162 N Clybourn Ave", "C1-2", "", False),
        ("1103 W Bryn Mawr Ave", "B3-5", "", True), ("11207 S Corliss Ave", "PD 1585", "", False), ("564 W Taylor St", "DS-5", "", False)]},
    {"id": "sf-fr", "name": "Chain retail stores, San Francisco", "city": "sf", "use": "chain_retail", "sites": [
        ("1868 Lombard St", "NC-3", "NEIGHBORHOOD COMMERCIAL, MODERATE SCALE", False), ("236 Clement St", "NCD", "INNER CLEMENT STREET NEIGHBORHOOD COMMERCIAL", False),
        ("2175 Market St", "NCT", "UPPER MARKET NEIGHBORHOOD COMMERCIAL TRANSIT", False), ("500 Hayes St", "NCT", "HAYES NCT", False),
        ("1111 Market St", "C-3-G", "DOWNTOWN- GENERAL", False), ("855 Brannan St", "UMU", "URBAN MIXED USE", False)]},
    {"id": "chi-wh", "name": "Warehouses, Chicago", "city": "chicago", "use": "warehouse", "sites": [
        ("2900 N Western Ave", "M2-3", "", False), ("4141 S Pulaski Rd", "M3-3", "", False), ("2256 S Blue Island Ave", "C1-2", "", False),
        ("2920 W Belmont Ave", "B3-3", "", False), ("2260 W 47th St", "PMD 8", "", False), ("1850 E 95th St", "PD 484", "", False)]},
]
out = []
for p in PROGRAMS:
    tl = T["cities"][p["city"]][p["use"]]
    sites = []
    for addr, zone, name, ped in p["sites"]:
        v = check(p["city"], zone, p["use"], ped, name)
        sites.append({"addr": addr, "zone": zone, "name": name.title(), "ped": ped, **{k: v.get(k) for k in ("status", "section", "quote", "why", "family")},
                      "flags": v.get("flags", [])})
    out.append({**{k: p[k] for k in ("id", "name", "city", "use")}, "timeline": {k: tl.get(k) for k in ("n", "median_days", "p90_days")}, "sites": sites})
(DOCS / "data" / "programs.json").write_text(json.dumps(out, indent=1))
