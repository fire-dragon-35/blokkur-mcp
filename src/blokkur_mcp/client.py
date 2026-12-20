from __future__ import annotations
import os
from typing import Any
import httpx

# constants
DEFAULT_URL = "https://ljxhsxalooykniqnkfls.supabase.co/functions/v1/api"


class BlokkurError(Exception):
    pass


class BlokkurClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None, transport: httpx.BaseTransport | None = None) -> None:
        self.base_url = (base_url or os.environ.get("BLOKKUR_API_URL") or DEFAULT_URL).rstrip("/")
        key = api_key if api_key is not None else os.environ.get("BLOKKUR_API_KEY")
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        self.http = httpx.Client(headers=headers, timeout=30, transport=transport)

    # tool: get labels
    def labels(self) -> Any:
        return self.get("/v1/labels")

    # tool: search by labels
    def search(self, labels: list[str], limit: int, registry: str | None) -> Any:
        params: dict[str, Any] = {"labels": ",".join(labels), "limit": limit}
        if registry:
            params["registry"] = registry
        return self.get("/v1/search", params)

    # tool: compare packages
    def compare(self, names: list[str]) -> Any:
        return self.get("/v1/compare", {"names": ",".join(names)})

    # error handling
    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        try:
            response = self.http.get(self.base_url + path, params=params)
        except httpx.HTTPError as error:
            raise BlokkurError(f"could not reach the blokkur API: {error}") from error
        if response.status_code == 401:
            raise BlokkurError("blokkur rejected the API key: check BLOKKUR_API_KEY or unset it")
        if response.status_code == 429:
            wait = response.headers.get("Retry-After")
            raise BlokkurError("daily limit reached" + (f", retry in {wait} seconds" if wait else ""))
        if response.status_code >= 400:
            raise BlokkurError(self.message(response))
        return response.json()

    @staticmethod
    def message(response: httpx.Response) -> str:
        try:
            detail = response.json().get("error")
        except ValueError:
            detail = None
        return f"API error {response.status_code}: {detail or response.text[:200]}"
