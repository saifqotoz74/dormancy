from datetime import date

import pytest

from dormancy import engine
from dormancy.letters import build_letter
from dormancy.db import connect, init
from dormancy.rules import RULES


def item(**kw):
    base = {"owner": "Acme", "owner_state": "CA", "property_type": "uncashed_check",
            "amount": 120.0, "last_activity": "2020-06-30", "issue_date": "2020-06-30"}
    base.update(kw)
    return base


def test_california_three_year_dormancy_and_october_deadline():
    r = engine.assess(item(), today=date(2024, 1, 1))
    assert r["dormancy_date"] == "2023-06-30"
    assert r["report_due"] == "2023-10-31"
    assert r["status"] == "overdue"


def test_california_wages_go_dormant_after_one_year():
    r = engine.assess(item(property_type="payroll"), today=date(2021, 8, 1))
    assert r["dormancy_date"] == "2021-06-30"
    assert r["status"] == "dormant" or r["status"] == "due_diligence"


def test_florida_is_five_years_and_april_deadline():
    r = engine.assess(item(owner_state="FL", last_activity="2020-03-15"), today=date(2025, 6, 1))
    assert r["dormancy_date"] == "2025-03-15"
    assert r["report_due"] == "2026-04-30"
    assert r["status"] == "dormant"


def test_texas_is_three_years_and_november_deadline():
    r = engine.assess(item(owner_state="TX", last_activity="2021-02-01"), today=date(2024, 1, 1))
    assert r["dormancy_date"] == "2024-02-01"
    assert r["report_due"] == "2024-11-01"


def test_unconfigured_state_is_flagged_not_guessed():
    r = engine.assess(item(owner_state="NY"), today=date(2024, 1, 1))
    assert r["status"] == "unconfigured"
    assert r["dormancy_date"] is None
    assert "not configured" in r["reason"]


def test_due_diligence_window_opens_before_filing():
    # FL: 90 days before the 2026-04-30 deadline
    r = engine.assess(item(owner_state="FL", last_activity="2020-01-10"), today=date(2026, 1, 25))
    assert r["due_diligence_required"] is True
    start, end = r["due_diligence_window"].split("..")
    assert start < end < r["report_due"]


def test_small_florida_items_are_below_the_due_diligence_threshold():
    r = engine.assess(item(owner_state="FL", amount=25.0, last_activity="2020-01-10"), today=date(2026, 1, 25))
    assert r["due_diligence_required"] is False


@pytest.fixture()
def conn():
    c = connect(); init(c); yield c; c.close()


def test_import_maps_columns_and_creates_items(conn):
    csv_text = """owner,state,type,amount,last_activity,reference
Ridgeway Supply,CA,uncashed_check,"$1,240.50",2019-05-01,CHK-1
Gulf Coast,TX,payroll,300.00,2022-02-02,CHK-2
"""
    result = engine.import_csv(conn, csv_text, holder="Test Co")
    assert result["inserted"] == 2
    row = conn.execute("SELECT * FROM items WHERE reference='CHK-1'").fetchone()
    assert row["amount"] == pytest.approx(1240.50)
    assert row["owner_state"] == "CA"


def test_letter_quotes_state_law_and_deadline(conn):
    engine.import_csv(conn, "owner,state,type,amount,last_activity,reference\nCoral Equipment,FL,uncashed_check,480,2019-01-01,CHK-9\n")
    item_id = conn.execute("SELECT id FROM items WHERE reference='CHK-9'").fetchone()["id"]
    letter = build_letter(conn, item_id)
    assert "Florida" in letter["body"]
    assert "5 years" not in letter["body"]  # the letter states dates, not the period
    assert "$480.00" in letter["body"]
    assert letter["body"].count("2026") >= 1 or letter["body"].count("2025") >= 1


def test_naupa_export_has_the_expected_columns(conn):
    engine.import_csv(conn, "owner,state,type,amount,last_activity,reference\nRidgeway Supply,CA,uncashed_check,1240.50,2019-05-01,CHK-1\n")
    out = engine.naupa_csv(conn, "CA")
    header = out.splitlines()[0]
    assert header.startswith("state,property_type,owner_name")
    assert "CHK-1" in out


def test_rules_carry_a_source_url():
    for code, rule in RULES.items():
        assert rule["source"].startswith("https://"), code
        assert rule["source_note"]
