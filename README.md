# Bookstore API & Browser Tests

There’s one copy of *Solaris* left in my bookstore. Two sellers have it open on their screens. What happens if they both click **Record sale** at the same time?

That’s one of the things I wanted to check when I built this test suite for [Bookstore](https://github.com/Gerqak/Bookstore). I use **pytest** to run the tests, **HTTPX** to call the API and **Playwright** to go through the checkout in Chromium.

I ran 39 API tests and 5 Chromium scenarios locally against the `backend-migration` branch on 2026-12-19. **44 passed, 0 failed, 0 skipped** in 32.14 seconds.

![Allure report with 44 passing tests and the steps for selling and cancelling the last copy](docs/allure.png)

## So who gets the book?

Either seller can get it. If they both get a receipt, I’ve got a problem.

In the [API test](tests/api/test_sales.py), I use two Python threads to send both requests at once. One should get `201 Created` and the other `409 Conflict`. Then I check the store itself. There should be zero copies left, one receipt and exactly one sale’s worth of revenue.

The [browser test](tests/ui/test_staff.py) is a little different. I leave the checkout page open and sell the book through the API. When the seller clicks **Record sale**, they should see “This book is out of stock.” I check the sales history again to make sure there’s still just one receipt.

## What else do I test?

- [Accounts](tests/api/test_accounts.py) — can a seller see someone else’s sales? What if two people register with the same username?
- [Inventory](tests/api/test_inventory.py) — can two books share a title? Does a rejected edit leave the price and stock alone?
- [Reports](tests/api/test_reports.py) — does changing a book’s cost affect past profit? What happens when you cancel a sale?

## Quick start

You’ll need Python 3.13, Docker with Compose and Java 17+ for the Allure report. Start Docker first. If you already have both projects side by side, skip the two `git clone` commands.

```sh
git clone https://github.com/Gerqak/Bookstore.git
git clone https://github.com/Gerqak/Bookstore-Tests.git
cd Bookstore-Tests
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install --only-shell chromium
python run.py -q
```

On Windows, use `py -3.13 -m venv .venv` and `.\.venv\Scripts\Activate.ps1` in PowerShell. On Linux, add `--with-deps` to the Playwright install command if Chromium needs system libraries.

The [test setup](bookstore_qa/stack.py) starts its own copy of the Django app and a fresh PostgreSQL database. The tests create their data through the API and clean up the containers when they finish. Your demo store stays untouched.

To run just the two scenarios above, use `python run.py -k "two_sellers or stale_checkout" -v`.

For API tests only, you can skip Java and the Chromium download. Run `python -m pytest -m api -q` after installing the Python requirements.

## Reports

After `python run.py -q`, open `reports/<run>/allure-report/index.html` in your browser. Allure shows the HTTP steps. If a browser test fails, the suite tries to attach a screenshot.

I set up [GitHub Actions](.github/workflows/qa.yml) to run the suite on pushes and pull requests and save the Allure and JUnit reports. It uses `Gerqak/Bookstore` on `main` by default and pins the runner to Ubuntu 24.04 for compatibility with the current Playwright version.
