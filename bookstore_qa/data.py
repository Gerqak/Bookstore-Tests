from dataclasses import dataclass, field
import secrets
from uuid import uuid4

from .api import Store


def unique(prefix):
    return f"{prefix}-{uuid4().hex[:12]}"


def credentials():
    name = unique("seller")
    return {
        "username": name,
        "email": f"{name}@example.com",
        "password": secrets.token_urlsafe(24),
    }


def book_data(**changes):
    return {
        "title": unique("Solaris"), "author": "Stanisław Lem", "genre": "Sci-fi",
        "publication_year": 1961, "stock": 1,
        "cost_price": "7.40", "sale_price": "14.90",
        **changes,
    }


def employee_data(**changes):
    name = unique("Marta")
    return {
        "full_name": name, "position": "Bookseller",
        "phone": "+1 202 555 0100", "email": f"{name}@example.com",
        **changes,
    }


@dataclass
class Seller:
    api: Store
    employee: dict
    username: str
    password: str = field(repr=False)
