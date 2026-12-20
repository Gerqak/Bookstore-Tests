"""Interactions shared by the browser scenarios."""

import allure
from playwright.sync_api import Page, expect


def sign_in(page: Page, username: str, password: str):
    with allure.step("Sign in through the web form"):
        page.goto("/login/")
        page.get_by_label("Username").fill(username)
        page.get_by_label("Password").fill(password)
        page.get_by_role("button", name="Sign in").click()


class Checkout:
    def __init__(self, page: Page):
        self.page = page
        self.search = page.get_by_role("searchbox", name="Search by title or author")
        self.price = page.get_by_role("spinbutton", name="Selling price")
        self.record = page.get_by_role("button", name="Record sale")
        self.in_stock = page.get_by_role("checkbox", name="In stock only")

    def row(self, title):
        return self.page.get_by_role("row").filter(has_text=title)

    def choose(self, book):
        with allure.step("Find the title and check the suggested price"):
            self.search.fill(book["title"])
            self.row(book["title"]).get_by_role("radio").check()
            expect(self.price).to_have_value(book["sale_price"])
            expect(self.record).to_be_enabled()
