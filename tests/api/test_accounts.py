import allure
import pytest

from bookstore_qa.data import credentials

pytestmark = [pytest.mark.api, allure.feature("Accounts and roles")]


@pytest.mark.smoke
@pytest.mark.parametrize("route", ["books/", "sales/", "employees/", "reports/sales/", "registrations/"])
def test_guest_needs_authentication(guest, route):
    assert "detail" in guest.get(route, expected=401)


@pytest.mark.smoke
def test_registration_approval_and_sign_out(guest, admin, make_employee):
    account = credentials()
    with allure.step("Request a seller account"):
        pending = guest.post("registrations/", account)
        assert sorted(pending) == ["email", "id", "username"]
        assert pending["username"] == account["username"]
        assert pending in admin.get("registrations/")
        guest.post("auth/login/", account, expected=400)

    with allure.step("Link one employee and activate the account"):
        employee = make_employee(email=account["email"])
        route = f"registrations/{pending['id']}/approve/"
        linked = admin.post(route, {"employee": employee["id"]}, expected=200)
        assert linked["user"] == pending["id"]
        assert linked["id"] == employee["id"]
        assert pending not in admin.get("registrations/")
        admin.post(route, {"employee": employee["id"]}, expected=404)

    with allure.step("Sign in, browse the catalog and sign out"):
        guest.login(account["username"], account["password"])
        assert isinstance(guest.get("books/"), list)
        guest.post("auth/logout/", expected=204)
        guest.get("books/", expected=401)


def test_duplicate_username_has_one_pending_request(guest, admin):
    account = credentials()
    created = guest.post("registrations/", account)
    error = guest.post("registrations/", account, expected=400)
    assert "username" in error
    matches = [r for r in admin.get("registrations/") if r["username"] == created["username"]]
    assert matches == [created]


def test_registration_requires_valid_email_and_password(guest):
    payload = credentials()
    assert "email" in guest.post("registrations/", {**payload, "email": "invalid"}, expected=400)
    error = guest.post("registrations/", {**payload, "password": "short"}, expected=400)
    assert "non_field_errors" in error


def test_one_account_per_employee(guest, seller, admin):
    pending = guest.post("registrations/", credentials())
    route = f"registrations/{pending['id']}/approve/"
    link = {"employee": seller.employee["id"]}
    seller.api.post(route, link, expected=403)
    admin.post(route, link, expected=409)
    assert pending in admin.get("registrations/")
    assert admin.get(f"employees/{link['employee']}/")["user"] == seller.employee["user"]


def test_seller_can_only_browse_catalog_and_own_sales(seller, make_book, admin):
    book = make_book()
    path = f"books/{book['id']}/"
    assert "cost_price" not in seller.api.get(path)
    matches = seller.api.get("books/", search=book["title"])
    assert [r["id"] for r in matches] == [book["id"]]
    assert "cost_price" not in matches[0]
    for route in ("employees/", "reports/sales/", "registrations/"):
        seller.api.get(route, expected=403)
    seller.api.patch(path, {"stock": 99}, expected=403)
    seller.api.delete(path, expected=403)
    assert admin.get(path) == book
