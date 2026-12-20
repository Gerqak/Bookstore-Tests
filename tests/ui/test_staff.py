import allure
from playwright.sync_api import expect
import pytest

from bookstore_qa.data import credentials, unique
from bookstore_qa.pages import Checkout, sign_in

pytestmark = [pytest.mark.ui, allure.feature("Staff interface")]


@pytest.mark.smoke
def test_seller_records_and_cancels_last_copy(page, seller, make_book, admin):
    book = make_book(stock=1)
    sign_in(page, seller.username, seller.password)
    expect(page.get_by_role("heading", name="Catalog")).to_be_visible()
    expect(page.get_by_role("link", name="Employees")).to_have_count(0)
    checkout = Checkout(page)
    checkout.choose(book)

    with allure.step("Record a discounted sale and check the stored receipt"):
        checkout.price.fill("11.25")
        checkout.record.click()
        expect(page.get_by_role("status")).to_have_text("Sale recorded.")
        expect(checkout.row(book["title"])).to_contain_text("Sold out")
        receipts = admin.get("sales/", book=book["id"])
        assert len(receipts) == 1
        sale = receipts[0]
        assert sale["employee"] == seller.employee["id"]
        assert sale["actual_sale_price"] == "11.25"

    with allure.step("Cancel from My sales and verify the inventory through the API"):
        page.get_by_role("link", name="My sales").click()
        row = page.get_by_role("row").filter(has_text=book["title"])
        expect(row).to_contain_text("$11.25")
        page.once("dialog", lambda dialog: dialog.accept())
        row.get_by_role("button", name=f"Cancel sale #{sale['id']}", exact=True).click()
        expect(row).to_contain_text("Cancelled")
        expect(row.get_by_role("button")).to_have_count(0)
        assert admin.get(f"books/{book['id']}/")["stock"] == 1
        assert admin.get("reports/sales/", book=book["id"])["sales_count"] == 0

    page.get_by_role("button", name="Sign out").click()
    expect(page.get_by_role("heading", name="Sign in")).to_be_visible()


def test_mobile_filter_clears_hidden_selection(page, seller, make_book):
    page.set_viewport_size({"width": 390, "height": 844})
    author = unique("Author")
    available = make_book(author=author)
    sold_out = make_book(author=author, stock=0)
    sign_in(page, seller.username, seller.password)
    checkout = Checkout(page)
    checkout.search.fill(author)
    expect(checkout.row(sold_out["title"])).to_contain_text("Sold out")
    checkout.in_stock.check()
    expect(checkout.row(sold_out["title"])).to_be_hidden()
    checkout.choose(available)
    checkout.search.fill(sold_out["title"])
    expect(checkout.record).to_be_disabled()
    expect(checkout.price).to_have_value("")
    page.get_by_role("button", name="Clear filters").click()
    expect(checkout.in_stock).not_to_be_checked()
    expect(checkout.row(available["title"]).get_by_role("radio")).not_to_be_checked()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_stale_checkout_shows_stock_conflict(page, seller, make_book, admin, make_employee):
    book = make_book()
    sign_in(page, seller.username, seller.password)
    checkout = Checkout(page)
    checkout.choose(book)
    with allure.step("Another till sells the last copy while this page is open"):
        existing_sale = admin.sell(book, employee=make_employee())
    checkout.record.click()
    expect(page.get_by_role("alert")).to_have_text("This book is out of stock.")
    assert admin.get("sales/", book=book["id"]) == [existing_sale]


def test_admin_records_sale_for_selected_employee(page, make_employee, make_book, admin, server):
    book = make_book(stock=2)
    employee = make_employee()
    sign_in(page, "qa_admin", server.password)
    expect(page.get_by_role("heading", name="Today")).to_be_visible()
    page.get_by_role("link", name="New sale", exact=True).first.click()
    checkout = Checkout(page)
    checkout.choose(book)
    page.get_by_role("combobox", name="Seller").select_option(str(employee["id"]))
    checkout.record.click()
    expect(page.get_by_role("status")).to_have_text("Sale recorded.")
    receipts = admin.get("sales/", book=book["id"])
    assert len(receipts) == 1
    assert receipts[0]["employee"] == employee["id"]
    assert admin.get(f"books/{book['id']}/")["stock"] == 1


def test_new_seller_waits_for_approval(page, admin):
    account = credentials()
    page.goto("/login/")
    page.get_by_role("link", name="Request access").click()
    page.get_by_label("Username").fill(account["username"])
    page.get_by_label("Email").fill(account["email"])
    page.get_by_label("Password").fill(account["password"])
    page.get_by_role("button", name="Request access").click()
    expect(page.get_by_role("status")).to_contain_text("Wait for administrator approval")
    assert account["username"] in [r["username"] for r in admin.get("registrations/")]
    sign_in(page, account["username"], account["password"])
    expect(page.get_by_role("alert")).to_contain_text("New accounts need administrator approval")
