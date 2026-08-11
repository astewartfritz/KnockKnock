"""
ZIP-to-tract crosswalk.

import_state_tracts imported tracts but never recorded a single ZIP mapping —
only the bundled loader did. So importing a whole state left enrichment inert
for every ZIP outside the five that ship in the sample, and nothing said so.
"""

import pytest
from fastapi.testclient import TestClient

from knock_knock.api.server import create_app
from knock_knock.core.store import UserStore, TractStore
from knock_knock.ingest import CrosswalkError, load_crosswalk, parse_crosswalk

HUD_STYLE = """ZIP,TRACT,RES_RATIO,BUS_RATIO
90210,06037700700,0.8,0.2
90210,06037701000,0.2,0.8
10001,36061009700,1.0,0.0
"""


def test_parses_hud_style_columns():
    pairs = parse_crosswalk(HUD_STYLE)
    assert ("90210", "06037700700") in pairs
    assert len(pairs) == 3


def test_accepts_alternative_column_names():
    pairs = parse_crosswalk("zip_code,geoid\n90210,06037700700\n")
    assert pairs == [("90210", "06037700700")]


def test_restores_leading_zeros():
    """Spreadsheets strip them from both ZIPs and tract GEOIDs."""
    pairs = parse_crosswalk("ZIP,TRACT\n1001,6037700700\n")
    assert pairs == [("01001", "06037700700")]


def test_rejects_a_file_without_the_needed_columns():
    with pytest.raises(CrosswalkError, match="ZIP column"):
        parse_crosswalk("name,population\nfoo,100\n")


def test_rejects_an_empty_file():
    with pytest.raises(CrosswalkError):
        parse_crosswalk("")


def test_skips_blank_rows():
    assert parse_crosswalk("ZIP,TRACT\n90210,\n,06037700700\n90210,06037700700\n") == [
        ("90210", "06037700700")
    ]


def test_load_writes_mappings_for_known_tracts(tmp_path):
    db = str(tmp_path / "k.db")
    users, tracts = UserStore(db_path=db), TractStore(db_path=db)
    tracts.upsert_tract({"tract_id": "06037700700", "state": "06"})

    path = tmp_path / "cw.csv"
    path.write_text(HUD_STYLE)
    report = load_crosswalk(users, str(path), tracts)

    # Only the pair whose tract is actually imported is stored.
    assert report["pairs_mapped"] == 1
    assert report["pairs_skipped"] == 2
    assert users.tract_for_zip("90210") == ["06037700700"]
    assert users.tract_for_zip("10001") == []


def test_load_without_tract_filtering(tmp_path):
    db = str(tmp_path / "k.db")
    users = UserStore(db_path=db)
    path = tmp_path / "cw.csv"
    path.write_text(HUD_STYLE)

    report = load_crosswalk(users, str(path), tract_store=None, known_tracts_only=False)
    assert report["pairs_mapped"] == 3
    assert report["zips_mapped"] == 2


def test_missing_file_is_reported_clearly(tmp_path):
    with pytest.raises(CrosswalkError, match="not found"):
        load_crosswalk(UserStore(db_path=str(tmp_path / "k.db")), str(tmp_path / "nope.csv"))


# ── The gap is now visible ──

def test_health_reports_how_many_zips_resolve(client):
    """A zero here is the difference between enrichment working and no-oping."""
    health = client.get("/api/health").json()
    assert "mapped_zips" in health
    # The bundled sample ships five ZIPs.
    assert health["mapped_zips"] == 5


def test_crosswalk_endpoint_loads_a_file(tmp_path):
    path = tmp_path / "cw.csv"
    path.write_text("ZIP,TRACT\n94110,06075012502\n")

    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        before = c.get("/api/health").json()["mapped_zips"]
        report = c.post("/api/admin/import-crosswalk", params={"source": str(path)}).json()
        assert report["pairs_mapped"] == 1
        assert c.get("/api/health").json()["mapped_zips"] == before + 1

        # And the newly mapped ZIP now enriches a signup.
        signup = c.post("/api/signup/tier1", json={
            "email": "crosswalk@knock.test", "zip_code": "94110",
        }).json()
        assert signup["enriched"] is True


def test_crosswalk_endpoint_rejects_a_bad_file(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("name,population\nfoo,100\n")
    with TestClient(create_app(data_dir=str(tmp_path))) as c:
        resp = c.post("/api/admin/import-crosswalk", params={"source": str(path)})
        assert resp.status_code == 400
        assert "ZIP column" in resp.json()["detail"]
