from __future__ import annotations

import httpx
from pydantic import BaseModel, ConfigDict

from .base import BaseFetcher, FetchResult, FetchStatus
from .response_models import ModelEntryById


class LunomiCatalog(BaseModel):
    model_config = ConfigDict(extra="allow")
    models: list[ModelEntryById]


class LunomiFetcher(BaseFetcher):
    """Read the public catalog without requiring a contributor API key."""

    provider_name = "Lunomi"

    def get_api_key(self) -> None:
        return None

    def fetch_models(self) -> FetchResult:
        try:
            response = self._http_get("https://lunomi.io/pricing.json")
            catalog = LunomiCatalog.model_validate_json(response.content)
        except httpx.HTTPError as exc:
            return FetchResult(self.provider_name, [], FetchStatus.NETWORK_ERROR, str(exc))
        except ValueError as exc:
            return FetchResult(self.provider_name, [], FetchStatus.PARSE_ERROR, str(exc))

        models = [entry.id.strip() for entry in catalog.models if entry.id.strip()]
        if not models:
            return FetchResult(self.provider_name, [], FetchStatus.EMPTY, "No model IDs")
        return FetchResult(self.provider_name, models, FetchStatus.SUCCESS)

    def post_process(self, models: list[str]) -> list[str]:
        return sorted(set(models))
