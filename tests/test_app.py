"""Tests for Kooli Kural.

Run with:  python -m pytest -q

The rate tests check the entered figures against the printed notifications and
against an independent published table, so a typo in the data file fails the
build rather than producing a wrong wage.
"""

from __future__ import annotations

import os
import tempfile
from decimal import Decimal

import pytest

os.environ.setdefault("DB_PATH", os.path.join(tempfile.mkdtemp(), "test.db"))

from fastapi.testclient import TestClient  # noqa: E402

from app import compute, db, matcher, rates_data  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


# --------------------------------------------------------------------------
# The rate tables
# --------------------------------------------------------------------------

def test_dearness_allowance_matches_the_statement():
    for emp in rates_data.EMPLOYMENTS:
        da = emp["da"]
        computed = Decimal(da["per_point"]) * da["points"]
        printed = Decimal(da["monthly"])
        # The statement prints the allowance to the rupee.
        assert abs(computed - printed) < 1, (emp["code"], computed, printed)


def test_shops_zone_a_totals_match_the_published_table():
    """Independent check: a published summary of the 1 April 2026 revision."""
    published = {
        "Shop Assistant": "14044",       # unskilled
        "Salesman": "14182",             # semi-skilled
        "Supervisor": "14233",           # skilled
        "Manager": "14743",              # highly skilled
    }
    shops = rates_data.SHOPS
    for class_name, expected in published.items():
        total = rates_data.total_monthly(shops, class_name, "A")
        assert total == Decimal(expected), (class_name, total)


def test_shops_bands_are_as_printed():
    shops = rates_data.SHOPS
    assert rates_data.rate_for(shops, "Manager", "A") == Decimal("7390.00")
    assert rates_data.rate_for(shops, "Manager", "D") == Decimal("7214.00")
    assert rates_data.rate_for(shops, "Shop Assistant", "A") == Decimal("6691.00")
    assert rates_data.rate_for(shops, "Shop Assistant", "D") == Decimal("6470.00")
    # The one row in the schedule that does not follow its band.
    assert rates_data.rate_for(shops, "Beautician", "D") == Decimal("6675.00")
    assert rates_data.rate_for(shops, "Beautician", "C") == Decimal("6753.00")


def test_security_guard_rates_are_as_printed():
    sec = rates_data.SECURITY
    assert rates_data.rate_for(sec, "Security Guard (Male / Female)", "A") == Decimal("9915.00")
    assert rates_data.rate_for(sec, "Security Guard (Male / Female)", "C") == Decimal("9031.00")
    assert rates_data.rate_for(sec, "Manager", "A") == Decimal("17428.00")
    assert rates_data.rate_for(sec, "Chief Watchman / Senior Watchman", "C") == Decimal("10799.00")
    assert rates_data.total_monthly(sec, "Security Guard (Male / Female)", "A") == Decimal("20163.00")


def test_every_class_has_a_rate_in_every_zone():
    for emp in rates_data.EMPLOYMENTS:
        for name, _ta, _band in emp["classes"]:
            for zone, _label, _defn in emp["zones"]:
                assert rates_data.rate_for(emp, name, zone) > 0


# --------------------------------------------------------------------------
# The computation
# --------------------------------------------------------------------------

def test_shortfall_case_with_overtime():
    """Shop assistant, Zone A, 60 hours, paid 400 a day for 6 days."""
    c = compute.compute_week(
        basic_monthly=Decimal("6691.00"),
        da_monthly=Decimal("7353.00"),
        hours_week=Decimal("60"),
        days_worked=Decimal("6"),
        paid_amount=Decimal("400"),
        paid_period="day",
    )
    assert c.monthly_minimum == Decimal("14044.00")
    assert c.daily_rate == Decimal("540.15")
    assert c.hourly_rate == Decimal("67.52")
    assert c.ordinary_hours == Decimal("48")
    assert c.overtime_hours == Decimal("12")
    assert c.ordinary_amount == Decimal("3240.96")
    assert c.overtime_amount == Decimal("1620.48")
    assert c.weekly_minimum == Decimal("4861.44")
    assert c.paid_weekly == Decimal("2400.00")
    assert c.shortfall == Decimal("2461.44")
    assert c.has_shortfall


def test_no_shortfall_case():
    """Security guard, Zone A, 48 hours, paid a monthly rate above the minimum."""
    c = compute.compute_week(
        basic_monthly=Decimal("9915.00"),
        da_monthly=Decimal("10248.00"),
        hours_week=Decimal("48"),
        days_worked=Decimal("6"),
        paid_amount=Decimal("22000"),
        paid_period="month",
    )
    assert c.monthly_minimum == Decimal("20163.00")
    assert c.overtime_hours == Decimal("0")
    assert c.weekly_minimum == Decimal("4653.12")   # 48 x 96.94
    assert c.paid_weekly == Decimal("5076.92")      # 22000 x 12 / 52
    assert c.shortfall == Decimal("0.00")
    assert not c.has_shortfall


def test_part_week_is_pro_rata():
    c = compute.compute_week(
        basic_monthly=Decimal("6691.00"),
        da_monthly=Decimal("7353.00"),
        hours_week=Decimal("24"),
        days_worked=Decimal("3"),
        paid_amount=Decimal("300"),
        paid_period="day",
    )
    assert c.ordinary_hours == Decimal("24")
    assert c.overtime_hours == Decimal("0")
    assert c.weekly_minimum == Decimal("1620.48")   # 24 x 67.52
    assert c.paid_weekly == Decimal("900.00")
    assert c.shortfall == Decimal("720.48")


def test_lines_add_up_to_the_total():
    c = compute.compute_week(
        basic_monthly=Decimal("6691.00"),
        da_monthly=Decimal("7353.00"),
        hours_week=Decimal("60"),
        days_worked=Decimal("6"),
        paid_amount=Decimal("400"),
        paid_period="day",
    )
    paid_lines = c.ordinary_amount + c.overtime_amount
    assert paid_lines == c.weekly_minimum


def test_bad_input_is_refused():
    with pytest.raises(ValueError):
        compute.compute_week(
            basic_monthly=Decimal("6691.00"), da_monthly=Decimal("7353.00"),
            hours_week=Decimal("200"), days_worked=Decimal("6"),
            paid_amount=Decimal("400"), paid_period="day",
        )
    with pytest.raises(ValueError):
        compute.compute_week(
            basic_monthly=Decimal("6691.00"), da_monthly=Decimal("7353.00"),
            hours_week=Decimal("60"), days_worked=Decimal("6"),
            paid_amount=Decimal("400"), paid_period="fortnight",
        )


# --------------------------------------------------------------------------
# Reading the note
# --------------------------------------------------------------------------

def test_reads_english_note():
    u = matcher.understand(
        "I work as a shop assistant in Chennai. They paid me 400 rupees a day "
        "and I worked 60 hours this week."
    )
    assert u["employment"] == "shops"
    assert u["job_class"] == "Shop Assistant"
    assert u["zone"] == "A"
    assert u["hours_week"] == Decimal("60")
    assert u["paid_amount"] == Decimal("400")
    assert u["paid_period"] == "day"


def test_reads_tamil_note():
    u = matcher.understand(
        "நான் ஒரு கடையில் உதவியாளரா வேலை செய்றேன். நாளைக்கு 400 ரூபாய் "
        "கொடுத்தாங்க. இந்த வாரம் 60 மணி நேரம் வேலை செஞ்சேன்."
    )
    assert u["employment"] == "shops"
    # "கடையில் உதவியாளர்" is the schedule's Shop Assistant, not Helper.
    assert u["job_class"] == "Shop Assistant"
    assert u["hours_week"] == Decimal("60")
    assert u["paid_amount"] == Decimal("400")


def test_reads_security_note():
    u = matcher.understand(
        "I am a security guard in Coimbatore, 12 hours a day, 6 days, "
        "they pay 15000 per month."
    )
    assert u["employment"] == "security"
    assert u["job_class"].startswith("Security Guard")
    assert u["zone"] == "A"
    assert u["paid_period"] == "month"
    assert u["paid_amount"] == Decimal("15000")
    assert u["hours_week"] == Decimal("72")   # 12 a day x 6 days


def test_unknown_job_falls_back_to_the_catch_all_class():
    u = matcher.understand("I work in a shop in Madurai, 50 hours, 500 a day")
    assert u["employment"] == "shops"
    assert u["job_class"] == "Shop Assistant"
    assert "class_default" in u["notes"]


def test_missing_numbers_stay_missing():
    u = matcher.understand("I work in a shop in Chennai")
    assert u["hours_week"] is None
    assert u["paid_amount"] is None


def test_reads_tamil_numerals_written_as_words():
    u = matcher.understand(
        "நான் கடையில் வேலை செய்றேன். அறுபது மணி நேரம் வேலை செஞ்சேன். "
        "நாளைக்கு நானூறு ரூபாய் கொடுத்தாங்க."
    )
    assert u["hours_week"] == Decimal("60")
    assert u["paid_amount"] == Decimal("400")
    assert u["paid_period"] == "day"


def test_security_guard_with_overtime():
    c = compute.compute_week(
        basic_monthly=Decimal("9915.00"),
        da_monthly=Decimal("10248.00"),
        hours_week=Decimal("72"),
        days_worked=Decimal("6"),
        paid_amount=Decimal("22000"),
        paid_period="month",
    )
    assert c.overtime_hours == Decimal("24")
    assert c.ordinary_amount == Decimal("4653.12")
    assert c.overtime_amount == Decimal("4653.12")
    assert c.weekly_minimum == Decimal("9306.24")


def test_hourly_paid_rate():
    c = compute.compute_week(
        basic_monthly=Decimal("6691.00"),
        da_monthly=Decimal("7353.00"),
        hours_week=Decimal("50"),
        days_worked=Decimal("6"),
        paid_amount=Decimal("60"),
        paid_period="hour",
    )
    assert c.paid_weekly == Decimal("3000.00")
    assert c.weekly_minimum == Decimal("3511.04")


def test_zone_d_totals():
    shops = rates_data.SHOPS
    assert rates_data.total_monthly(shops, "Shop Assistant", "D") == Decimal("13823.00")
    assert rates_data.total_monthly(shops, "Manager", "D") == Decimal("14567.00")


# --------------------------------------------------------------------------
# The app
# --------------------------------------------------------------------------

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_pages_render(client):
    for path in ("/", "/rates", "/pattern"):
        r = client.get(path)
        assert r.status_code == 200
        assert "கூலிக் குரல்" in r.text


def test_compute_endpoint(client):
    r = client.post("/api/compute", json={
        "employment": "shops", "job_class": "Shop Assistant", "zone": "A",
        "hours_week": "60", "days_worked": "6", "paid_amount": "400",
        "paid_period": "day",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["weekly_minimum"] == "4861.44"
    assert body["shortfall"] == "2461.44"
    assert body["has_shortfall"] is True
    assert body["order"]["number"] == "G.O.(2D) No.65"


def test_compute_endpoint_refuses_unknown_class(client):
    r = client.post("/api/compute", json={
        "employment": "shops", "job_class": "Astronaut", "zone": "A",
        "hours_week": "60", "days_worked": "6", "paid_amount": "400",
        "paid_period": "day",
    })
    assert r.status_code == 400


def test_slip_is_a_pdf(client):
    r = client.post("/api/slip", json={
        "employment": "security", "job_class": "Security Guard (Male / Female)",
        "zone": "A", "hours_week": "60", "days_worked": "6",
        "paid_amount": "15000", "paid_period": "month",
        "employer": "Test Agency", "transcript": "test",
    })
    assert r.status_code == 200
    url = r.json()["url"]
    pdf = client.get(url)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"
    assert len(pdf.content) > 8000


def test_slip_url_needs_its_token(client):
    r = client.post("/api/slip", json={
        "employment": "shops", "job_class": "Helper", "zone": "B",
        "hours_week": "50", "days_worked": "5", "paid_amount": "350",
        "paid_period": "day",
    })
    url = r.json()["url"]
    slip_id = url.split("/")[2]
    assert client.get(f"/s/{slip_id}/wrong-token").status_code == 404


def test_pattern_groups_one_employer_written_two_ways(client):
    before = len(db.pattern()["employers"])
    for name in ("Sri Balaji Stores", "  sri   balaji stores "):
        client.post("/api/slip", json={
            "employment": "shops", "job_class": "Helper", "zone": "B",
            "hours_week": "50", "days_worked": "6", "paid_amount": "350",
            "paid_period": "day", "employer": name,
        })
    after = len(db.pattern()["employers"])
    assert after == before + 1


def test_pattern_shows_counts_not_names(client):
    r = client.get("/pattern")
    assert r.status_code == 200
    assert "Test Agency" not in r.text
    data = db.pattern()
    assert data["total_slips"] >= 1
