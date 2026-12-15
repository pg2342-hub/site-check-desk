"""Rule engine shared by the backtest and the page (the page has a JS port)."""
import json, re, pathlib

RULES = json.loads((pathlib.Path(__file__).parent.parent / "rules" / "rules.json").read_text())


def check(city, zone, use, pedstreet=None, name=None):
    c = RULES["cities"][city]
    zone = (zone or "").strip().upper()
    name = (name or "").strip().upper()
    for nr in c.get("name_rules", []):
        if use in nr["uses"] and (re.search(nr["match"], name) or re.search(nr["match"], zone)):
            return {"zone": zone, "name": name, "family": "Named district rule", "status": nr["status"],
                    "section": nr["section"], "quote": nr["quote"], "flags": []}
    for g in c["groups"]:
        if not re.search(g["match"], zone):
            continue
        rule = g["uses"].get(use)
        if not rule:
            break
        status = rule.get("status")
        if "by_prefix" in rule:
            status = rule["by_prefix"].get(zone.split("-")[0])
        out = {"zone": zone, "name": name, "family": g["family"], "status": status, "section": rule["section"],
               "quote": rule["quote"], "flags": []}
        if rule.get("caveat"):
            out["flags"].append(rule["caveat"])
        for ov in c.get("overlays", []):
            if use not in ov["applies_to"]:
                continue
            if "field" in ov and pedstreet:
                out["status"] = ov["effect"]
                out["section"] = ov["section"]
                out["quote"] = ov["quote"]
                out["flags"].append(ov["note"])
            if "name_match" in ov and re.search(ov["name_match"], name):
                out["flags"].append(ov["note"])
            if "district_family" in ov and re.search(ov["district_family"], zone):
                out["flags"].append(ov["note"])
        return out
    for e in c["expert"]:
        if re.search(e["match"], zone):
            return {"zone": zone, "status": "EXPERT", "why": e["why"], "flags": []}
