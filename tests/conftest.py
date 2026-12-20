"""Provision all business records through the same HTTP endpoints clients use."""

import pytest

from bookstore_qa.api import Store
from bookstore_qa.data import Seller, book_data, credentials, employee_data
from bookstore_qa.stack import isolated_store


@pytest.fixture(scope="session")
def server():
    with isolated_store() as instance:
        yield instance


@pytest.fixture(scope="session")
def admin(server):
    client = Store(server.origin)
    try:
        yield client.login("qa_admin", server.password)
    finally:
        client.close()


@pytest.fixture
def new_client(server):
    clients = []

    def create():
        client = Store(server.origin)
        clients.append(client)
        return client

    yield create
    for client in clients:
        client.close()


@pytest.fixture
def guest(new_client):
    return new_client()


@pytest.fixture
def make_book(admin):
    def create(**changes):
        return admin.post("books/", book_data(**changes))

    return create


@pytest.fixture
def make_employee(admin):
    def create(**changes):
        return admin.post("employees/", employee_data(**changes))

    return create


@pytest.fixture
def make_seller(admin, new_client, make_employee):
    def create():
        account = credentials()
        client = new_client()
        pending = client.post("registrations/", account)
        employee = make_employee(email=account["email"])
        linked = admin.post(
            f"registrations/{pending['id']}/approve/", {"employee": employee["id"]}, expected=200
        )
        assert linked["user"] == pending["id"]
        client.login(account["username"], account["password"])
        return Seller(client, linked, account["username"], account["password"])

    return create


@pytest.fixture
def seller(make_seller):
    return make_seller()
