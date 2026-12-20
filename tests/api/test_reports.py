from datetime import datetime, timedelta, timezone

import allure
import pytest

pytestmark = [pytest.mark.api, allure.feature("Sales reports")]
REPORT = "reports/sales/"


@pytest.mark.smoke
def test_historical_margin_survives_cost_changes(admin, make_book, make_employee):
    book = make_book(stock=2, cost_price="7.40")
    seller = make_employee()
    with allure.step("Use the cost at the time of each sale"):
        first = admin.sell(book, price="14.90", employee=seller)
        admin.patch(f"books/{book['id']}/", {"cost_price": "10.00"})
        admin.sell(book, price="9.50", employee=seller)
        totals = admin.get(REPORT, book=book["id"])
        assert totals["currency"] == "USD"
        assert totals["sales_count"] == 2
        assert totals["revenue"] == "24.40"
        assert totals["profit"] == "7.00"

    with allure.step("Exclude the cancelled receipt and retain a negative margin"):
        admin.cancel(first)
        remaining = admin.get(REPORT, book=book["id"])
        assert remaining["sales_count"] == 1
        assert remaining["revenue"] == "9.50"
        assert remaining["profit"] == "-0.50"


def test_revenue_and_volume_rankings_use_different_metrics(admin, make_employee, make_book):
    first, second = make_employee(), make_employee()
    book = make_book(stock=3)
    admin.sell(book, employee=first, price="1.00")
    admin.sell(book, employee=first, price="1.00")
    high = admin.sell(book, employee=second, price="3.00")
    assert admin.get(REPORT, book=book["id"])["best_employee_id"] == second["id"]
    admin.cancel(high)
    assert admin.get(REPORT, book=book["id"])["best_employee_id"] == first["id"]

    other = make_book(author="Agatha Christie", genre="Mystery")
    admin.sell(other, employee=first, price="30.00")
    ranking = admin.get(REPORT, employee=first["id"])
    assert ranking["best_selling_book_id"] == book["id"]
    assert ranking["best_selling_book"] == book["title"]
    assert ranking["best_selling_author"] == book["author"]
    assert ranking["best_selling_genre"] == book["genre"]


def test_tied_books_follow_first_sale_and_zero_price_is_valid(admin, make_employee, make_book):
    seller = make_employee()
    older = make_book()
    newer = make_book()
    admin.sell(newer, employee=seller, price="0.00")
    admin.sell(older, employee=seller)
    report = admin.get(REPORT, employee=seller["id"])
    assert report["sales_count"] == 2
    assert report["best_selling_book_id"] == newer["id"]


def test_day_and_inclusive_range_match_receipt_date(admin, make_employee, make_book):
    book = make_book()
    sale = admin.sell(book, employee=make_employee())
    instant = datetime.fromisoformat(sale["sale_date"].replace("Z", "+00:00"))
    day = instant.astimezone(timezone.utc).date()
    same_day = {"start_date": day.isoformat(), "end_date": day.isoformat(), "book": book["id"]}
    assert admin.get("sales/", **same_day) == [sale]
    daily = admin.get(REPORT, date=day.isoformat(), book=book["id"])
    assert daily == admin.get(REPORT, **same_day)
    assert daily["sales_count"] == 1

    tomorrow = (day + timedelta(days=1)).isoformat()
    empty = admin.get(REPORT, start_date=tomorrow, book=book["id"])
    assert empty["sales_count"] == 0
    assert empty["revenue"] == empty["profit"] == "0.00"
    assert empty["best_employee"] is None
    assert empty["best_selling_book_id"] is None
    assert empty["best_selling_author"] is None
    assert empty["best_selling_genre"] is None


@pytest.mark.parametrize("filters", [
    {"start_date": "2025-03-02", "end_date": "2025-03-01"},
    {"date": "2025-02-29"},
    {"date": "2025-02-01", "start_date": "2025-02-01"},
    {"employee": 0},
], ids=["reversed-range", "invalid-date", "mixed-date-filters", "invalid-employee"])
def test_history_and_report_reject_invalid_filters(admin, filters):
    for path in ("sales/", REPORT):
        assert admin.get(path, expected=400, **filters)
