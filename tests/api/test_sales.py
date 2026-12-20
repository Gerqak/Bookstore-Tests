from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import allure
import pytest

pytestmark = [pytest.mark.api, allure.feature("Sales and stock")]


@pytest.mark.smoke
def test_last_copy_and_cancellation(seller, admin, make_book):
    book = make_book(stock=1)
    path = f"books/{book['id']}/"
    with allure.step("Sell one copy at a discount"):
        sale = seller.api.sell(book, price="12.50")
        assert sale["employee"] == seller.employee["id"]
        assert sale["actual_sale_price"] == "12.50"
        assert sale["cancelled_at"] is None
        assert admin.get(path)["stock"] == 0

    with allure.step("Refuse a second sale without creating another record"):
        seller.api.sell(book, expected=409)
        assert admin.get("sales/", book=book["id"]) == [sale]

    with allure.step("Restore the copy exactly once and keep the receipt"):
        cancelled = seller.api.cancel(sale)
        assert cancelled["cancelled_at"]
        seller.api.cancel(sale, expected=409)
        assert admin.get(path)["stock"] == 1
        assert seller.api.get("sales/") == [cancelled]
        assert admin.get(f"sales/{sale['id']}/") == cancelled


def test_seller_history_contains_only_own_sales(seller, make_seller, make_book, admin):
    colleague = make_seller()
    book = make_book(stock=2)
    first = seller.api.sell(book)
    second = colleague.api.sell(book)
    assert seller.api.get("sales/") == [first]
    assert colleague.api.get("sales/") == [second]
    assert admin.get("sales/", book=book["id"]) == [first, second]
    seller.api.cancel(second, expected=404)
    assert admin.get(f"sales/{second['id']}/")["cancelled_at"] is None
    assert admin.get(f"books/{book['id']}/")["stock"] == 0
    admin.cancel(second)
    assert admin.get(f"books/{book['id']}/")["stock"] == 1


def test_sale_must_be_assigned_to_the_right_employee(admin, seller, make_employee, make_book):
    book = make_book()
    employee = make_employee()
    assert "employee" in admin.sell(book, expected=400)
    assert "employee" in seller.api.sell(book, employee=employee, expected=400)
    assert admin.get("sales/", book=book["id"]) == []
    assert admin.get(f"books/{book['id']}/")["stock"] == 1


@pytest.mark.parametrize("price", ["-0.01", "10.999", "invalid"])
def test_invalid_price_preserves_stock(admin, make_employee, make_book, price):
    book = make_book()
    error = admin.sell(book, price=price, employee=make_employee(), expected=400)
    assert "actual_sale_price" in error
    assert admin.get(f"books/{book['id']}/")["stock"] == 1
    assert admin.get("sales/", book=book["id"]) == []


def test_history_protects_book_and_employee_after_cancellation(admin, make_employee, make_book):
    employee, book = make_employee(), make_book()
    sale = admin.sell(book, employee=employee)
    admin.cancel(sale)
    for route, record in (("books", book), ("employees", employee)):
        path = f"{route}/{record['id']}/"
        admin.delete(path, expected=409)
        assert admin.get(path) == record


@pytest.mark.concurrency
def test_two_sellers_competing_for_the_last_copy(make_seller, make_book, admin):
    book = make_book()
    sellers = [make_seller(), make_seller()]
    ready = Barrier(2, timeout=10)

    def checkout(seller):
        payload = {"book": book["id"], "actual_sale_price": book["sale_price"]}
        ready.wait()
        return seller.api.http.post("sales/", json=payload)

    with allure.step("Send two sales at the same time and expect one success and one conflict"):
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(checkout, sellers))
        assert sorted(r.status_code for r in responses) == [201, 409]
        winner = next(r.json() for r in responses if r.status_code == 201)

    assert admin.get("sales/", book=book["id"]) == [winner]
    assert admin.get(f"books/{book['id']}/")["stock"] == 0
    assert admin.get("reports/sales/", book=book["id"])["revenue"] == book["sale_price"]
