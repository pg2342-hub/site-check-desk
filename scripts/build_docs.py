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
x_dt = dt["tally"].get("X", 0)
B["point"] = (
    f"<b>{dt['tally'].get('S', 0)} of the {n_dt}</b> new drive-throughs Chicago permitted since 2019 sit in districts where the table says "
    f"special use, so each one needed a hearing, and <b>{x_dt}</b> sit on a pedestrian street, where the code bans them. The other "
    f"{dt['tally'].get('EXPERT', 0)} are in Planned Developments and other districts the tool routes to an expert. In San Francisco, "
    f"<b>{fr['tally'].get('C', 0)} of {n_fr}</b> permits that name formula retail are in neighborhood commercial districts, where the tool says conditional use."
)
B["note"] = (
    f"The surprise is warehouses: {wh['tally'].get('EXPERT', 0)} of {n_wh} new Chicago warehouses since 2019 are in Planned Developments "
    f"or Planned Manufacturing Districts, where the base table does not decide and the tool routes to an expert. A rule table alone covers the "
    f"easy quarter of industrial sites; the rest is reading each PD ordinance. The one warehouse case the tool calls not allowed is a permit to "
    f"convert a ground-floor warehouse to retail in a B3 district, which is the code working as written."
)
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
