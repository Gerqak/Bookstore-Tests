import allure
from playwright.sync_api import Error as BrowserError, sync_playwright
import pytest


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def page(browser, server):
    context = browser.new_context(base_url=server.origin, viewport={"width": 1280, "height": 800})
    context.set_default_timeout(8000)
    try:
        yield context.new_page()
    finally:
        context.close()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    result = yield
    report = result.get_result()
    page = item.funcargs.get("page")
    if report.when == "call" and report.failed and page and not page.is_closed():
        try:
            picture = page.screenshot(mask=[page.locator('input[type="password"]')], timeout=3000)
            allure.attach(picture, "Browser at failure", allure.attachment_type.PNG)
        except BrowserError:
            # Preserve the original assertion if Chromium itself stopped.
            pass
