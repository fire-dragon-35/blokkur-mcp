from __future__ import annotations
import os
from typing import Any
import httpx
from mcp.server.mcpserver.exceptions import ToolError

# constants
DEFAULT_URL = "https://ljxhsxalooykniqnkfls.supabase.co/functions/v1/api"


class BlokkurClient:
    def __init__(self) -> None:
        self.base_url = os.environ.get("BLOKKUR_API_URL", DEFAULT_URL).rstrip("/")
        key = os.environ.get("BLOKKUR_API_KEY")
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        self.http = httpx.Client(headers=headers, timeout=30)

    def labels(self) -> Any:
        return self.get("/v1/labels")

    def search(self, labels: list[str], limit: int, registry: str | None) -> Any:
        params: dict[str, Any] = {"labels": ",".join(labels), "limit": limit}
        if registry:
            params["registry"] = registry
        return self.get("/v1/search", params)

    def compare(self, names: list[str]) -> Any:
        return self.get("/v1/compare", {"names": ",".join(names)})

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        try:
            response = self.http.get(self.base_url + path, params=params)
        except httpx.HTTPError as error:
            raise ToolError(f"could not reach the blokkur API: {error}") from error
        if response.status_code == 401:
            raise ToolError("blokkur rejected the API key: check BLOKKUR_API_KEY or unset it to use the anonymous tier")
        if response.status_code == 429:
            wait = response.headers.get("Retry-After")
            raise ToolError("blokkur daily limit reached" + (f", retry in {wait} seconds" if wait else ""))
        if response.status_code >= 400:
            raise ToolError(self.message(response))
        return response.json()

    @staticmethod
    def message(response: httpx.Response) -> str:
        try:
            detail = response.json().get("error")
        except ValueError:
            detail = None
        return f"blokkur API error {response.status_code}: {detail or response.text[:200]}"
