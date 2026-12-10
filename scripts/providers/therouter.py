from __future__ import annotations

import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

from .base import BaseFetcher, FetchResult, FetchStatus
from .response_models import OpenAIModelListResponse


class TheRouterFetcher(BaseFetcher):
    """Fetch the text chat catalog available to the authenticated workspace."""

    provider_name = "TheRouter"

    def get_api_key(self) -> str | None:
        load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")
        return os.getenv("THEROUTER_API_KEY")

    def fetch_models(self) -> FetchResult:
        api_key = self.get_api_key()
        if not api_key:
            return FetchResult(
                self.provider_name, [], FetchStatus.AUTH_ERROR, "THEROUTER_API_KEY not set"
            )

        try:
            response = self._http_get(
                "https://api.therouter.ai/v1/models",
                headers={"Authorization": f"Bearer {api_key}"},
                params={"input_modalities": "text", "output_modalities": "text"},
                follow_redirects=False,
            )
        except httpx.HTTPStatusError as error:
            code = error.response.status_code
            status = FetchStatus.AUTH_ERROR if code in (401, 403) else FetchStatus.NETWORK_ERROR
            return FetchResult(self.provider_name, [], status, f"Model catalog returned HTTP {code}")
        except httpx.HTTPError as error:
            return FetchResult(self.provider_name, [], FetchStatus.NETWORK_ERROR, type(error).__name__)

        try:
            data = OpenAIModelListResponse.model_validate_json(response.content)
        except ValueError:
            return FetchResult(self.provider_name, [], FetchStatus.PARSE_ERROR, "Invalid model list")

        model_ids = [entry.id for entry in data.data if entry.id.strip()]
        if not model_ids:
            return FetchResult(self.provider_name, [], FetchStatus.EMPTY, "No text chat models returned")
        return FetchResult(self.provider_name, model_ids, FetchStatus.SUCCESS)

    def post_process(self, models: list[str]) -> list[str]:
        return sorted(set(models))
