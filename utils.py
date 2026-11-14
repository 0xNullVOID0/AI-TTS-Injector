import json
from collections.abc import Container, Mapping, Sequence
from typing import Any, Protocol, runtime_checkable

import requests
from requests import status_codes


def has_keys(array: Container[object], *keys: object) -> bool:
    return all(key in array for key in keys)

BASE_URL: str = "http://127.0.0.1:5000/"
HEADERS: dict[str, str] = {"Content-Type": "application/json"}

# TODO rename json to payload?
def api(
    route: str = "/",
    _json: Mapping[str, Any] | Sequence[Any] | None = None,
    headers: Mapping[str, str] = HEADERS,
) -> requests.Response | None:
    url = BASE_URL + route
    response: requests.Response
    if _json:
        response = requests.post(url, json=_json, headers=HEADERS, timeout=120)
    else:
        response = requests.post(url, headers=HEADERS, timeout=120)

    if response.status_code != 200:
        print(f"ERROR: request {url} failed")
        return

    return response


def is_json(my_string: str | bytes | bytearray) -> bool:
    try:
        json.loads(my_string)
    except ValueError as e:
        return False
    return True


@runtime_checkable
class _Serializable(Protocol):
    """Anything exposing a to_dict hook for the json default callback."""

    def to_dict(self) -> object: ...


def json_serial(obj: object) -> object:
    if isinstance(obj, _Serializable):
        return obj.to_dict()
    raise TypeError(f"Type {type(obj)} not serializable")



data: str = '{"name": "Joker", "active": true}'
print(is_json(data))


# TODO move to own file?
# Global APIClient class for cleaner, more readable and reusable code
class APIClient:
    def __init__(self, BASE_URL: str, HEADERS: Mapping[str, str], client: requests.Session | None = None) -> None:  # TODO set user name fix hardcode
        self.BASE_URL: str = BASE_URL
        self.HEADERS: Mapping[str, str] = HEADERS
        self.client: requests.Session | None = client


    def api(
        self,
        route: str = "/",
        payload: str | bytes | bytearray | None = None,
        req_type: str | None = None,
    ) -> requests.Response | None:
        url = f"{self.BASE_URL}{route}"  # TODO improve
        print(f"[APIClient] Calling: {url}")

        response: requests.Response

        if payload:
            if is_json(payload):
                response = requests.post(url, json=payload, headers=self.HEADERS, timeout=120)
            else:
                print(f"[APIClient] ERROR: payload {payload} failed, NOT (proper?) JSON")
                return None
        elif req_type == "GET":
            response = requests.get(url, headers=self.HEADERS, timeout=120)
        else:
            response = requests.post(url, headers=self.HEADERS, timeout=120)

        if response.status_code == 200:
            print(response)
        else:
            print(f"[APIClient] ERROR: request {url} failed")

        return response
