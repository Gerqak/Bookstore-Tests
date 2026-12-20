import allure
import pytest

from bookstore_qa.data import book_data, employee_data, unique

pytestmark = [pytest.mark.api, allure.feature("Catalog and employees")]


@pytest.mark.smoke
def test_book_lifecycle(admin, make_book):
    item = make_book(stock=0)
    path = f"books/{item['id']}/"
    assert admin.get(path) == item
    changes = {"stock": 4, "sale_price": "15.25"}
    assert admin.patch(path, changes) == {**item, **changes}
    assert admin.get(path)["stock"] == 4
    admin.delete(path)
    admin.get(path, expected=404)


def test_employee_lifecycle(admin, make_employee):
    employee = make_employee()
    path = f"employees/{employee['id']}/"
    assert employee["user"] is None
    changed = admin.patch(path, {"position": "Senior bookseller"})
    assert changed["position"] == "Senior bookseller"
    assert admin.get("employees/", search=employee["email"]) == [changed]
    admin.delete(path)
    admin.get(path, expected=404)


def test_invalid_employee_does_not_create_a_record(admin):
    employee = employee_data(email="invalid")
    error = admin.post("employees/", employee, expected=400)
    assert "email" in error
    assert admin.get("employees/", search=employee["full_name"]) == []


@pytest.mark.parametrize(("field", "value"), [
    ("title", "   "), ("author", ""), ("publication_year", 0), ("publication_year", 10000),
    ("cost_price", "-0.01"), ("sale_price", "-1"), ("sale_price", "1.999"), ("stock", -1),
])
def test_invalid_book_is_rejected(admin, field, value):
    data = book_data(genre=unique("genre"), **{field: value})
    error = admin.post("books/", data, expected=400)
    assert field in error
    assert admin.get("books/", genre=data["genre"]) == []


def test_invalid_update_preserves_price_and_stock(make_book, admin):
    book = make_book(stock=8)
    path = f"books/{book['id']}/"
    admin.patch(path, {"sale_price": "11.00", "stock": -1}, expected=400)
    assert admin.get(path) == book


def test_duplicate_titles_are_distinct_and_filters_combine(make_book, admin):
    title = unique("Dune")
    genre = unique("Classic")
    first = make_book(title=title, genre=genre, author="Author One", stock=0)
    second = make_book(title=title, genre=genre, author="Author Two", stock=3)
    assert first["id"] != second["id"]
    assert admin.get("books/", search=title.lower()) == [first, second]
    assert admin.get("books/", genre=genre.lower(), in_stock=True) == [second]
    assert admin.get("books/", search=title, in_stock=False) == [first]
    assert admin.get("books/", author="author one", genre=genre) == [first]
    assert admin.get("books/", author="author one", genre=genre, in_stock=True) == []
