import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "scripts"))
from site_check import check


def test_chicago_drive_through_is_special_use_in_b3():
    assert check("chicago", "B3-1", "drive_thru")["status"] == "S"


def test_chicago_pedestrian_street_bans_drive_through():
    v = check("chicago", "B3-2", "drive_thru", pedstreet="Y")
    assert v["status"] == "X" and v["section"] == "17-3-0504-H"


def test_chicago_warehouse_by_district():
    assert check("chicago", "B1-1", "warehouse")["status"] == "X"
    assert check("chicago", "C2-2", "warehouse")["status"] == "P"
    assert check("chicago", "M2-3", "warehouse")["status"] == "P"


def test_chicago_pd_and_pmd_go_to_expert():
    assert check("chicago", "PD 1585", "warehouse")["status"] == "EXPERT"
    assert check("chicago", "PMD 8", "warehouse")["status"] == "EXPERT"


def test_sf_formula_retail_is_conditional_in_any_nc_district():
    assert check("sf", "NCD", "chain_retail", name="INNER SUNSET NEIGHBORHOOD COMMERCIAL")["status"] == "C"
    assert check("sf", "NC-3", "chain_retail")["status"] == "C"


def test_sf_formula_retail_banned_in_named_districts():
    v = check("sf", "NCD", "chain_retail", name="HAYES-GOUGH NEIGHBORHOOD COMMERCIAL TRANSIT")
    assert v["status"] == "X" and v["section"] == "303.1(f)(1)"


def test_sf_drive_up_not_allowed_in_nc3():
    assert check("sf", "NC-3", "drive_thru")["status"] == "X"


def test_unknown_district_is_never_answered():
    assert check("sf", "UMU", "warehouse")["status"] == "EXPERT"
    assert check("chicago", "DX-12", "chain_retail")["status"] == "EXPERT"


def test_sf_map_name_for_hayes_gough_still_bans_chains():
    # the zoning map labels Hayes-Gough NCT as "HAYES NCT"
    assert check("sf", "NCT", "chain_retail", name="HAYES NCT")["status"] == "X"
