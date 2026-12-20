"""HTTP boundary. Report the operation and status without logging credentials."""

import allure
import httpx


class Store:
    def __init__(self, origin):
        self.http = httpx.Client(
            base_url=f"{origin}/api/", timeout=10.0, trust_env=False,
            headers={"Accept": "application/json"},
        )

    def close(self):
        self.http.close()

    def request(self, method, path, *, expected=200, data=None, params=None):
        with allure.step(f"{method} /api/{path} → expect {expected}"):
            response = self.http.request(method, path, json=data, params=params)
            if response.status_code != expected:
                details = ""
                if response.headers.get("content-type", "").startswith("application/json"):
                    payload = response.json()
                    if isinstance(payload, dict):
                        details = f" Response fields: {sorted(payload)}."
                raise AssertionError(
                    f"{method} {path}: expected HTTP {expected}, got {response.status_code}.{details}"
                )
            if expected == 204:
                assert not response.content
                return None
            assert response.headers["content-type"].startswith("application/json")
            return response.json()

    def get(self, path, *, expected=200, **filters):
        return self.request("GET", path, params=filters, expected=expected)

    def post(self, path, data=None, *, expected=201):
        return self.request("POST", path, data=data, expected=expected)

    def patch(self, path, data, *, expected=200):
        return self.request("PATCH", path, data=data, expected=expected)

    def delete(self, path, *, expected=204):
        return self.request("DELETE", path, expected=expected)

    def login(self, username, password):
        result = self.post(
            "auth/login/", {"username": username, "password": password}, expected=200
        )
        if not result.get("token"):
            raise AssertionError("Login succeeded without an API token")
        self.http.headers["Authorization"] = "Token " + result["token"]
        return self

    def sell(self, book, *, price=None, employee=None, expected=201):
        payload = {
            "book": book["id"],
            "actual_sale_price": book["sale_price"] if price is None else price,
        }
        if employee is not None:
            payload["employee"] = employee["id"]
        return self.post("sales/", payload, expected=expected)

    def cancel(self, sale, *, expected=200):
        return self.post(f"sales/{sale['id']}/cancel/", expected=expected)
