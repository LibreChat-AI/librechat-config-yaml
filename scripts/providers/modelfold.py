from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import httpx
from dotenv import get_key

from .base import BaseFetcher, FetchResult, FetchStatus
from .response_models import OpenAIModelListResponse


class ModelFoldFetcher(BaseFetcher):
    """Refresh the supported text-chat preset from the authenticated model catalog."""

    provider_name = "ModelFold"
    base_url = "https://modelfold.ai/v1"
    chat_models = ("deepseek-v4-flash",)

    def get_api_key(self) -> Optional[str]:
        key = os.getenv("MODELFOLD_API_KEY")
        if key:
            return key
        env_file = Path(__file__).resolve().parents[1] / ".env"
        return get_key(str(env_file), "MODELFOLD_API_KEY") if env_file.is_file() else None

    @classmethod
    def build_endpoint(cls, models: list[str], *, user_provided: bool) -> dict:
        return {
            "name": cls.provider_name,
            "iconURL": "https://raw.githubusercontent.com/LibreChat-AI/librechat-config-yaml/refs/heads/main/icons/modelfold.png",
            "apiKey": "user_provided" if user_provided else "${MODELFOLD_API_KEY}",
            "baseURL": cls.base_url,
            "models": {"default": list(models), "fetch": False},
            "titleConvo": False,
            "summarize": False,
            "modelDisplayLabel": cls.provider_name,
        }

    def fetch_models(self) -> FetchResult:
        key = self.get_api_key()
        if not key:
            return FetchResult(self.provider_name, [], FetchStatus.AUTH_ERROR, "MODELFOLD_API_KEY not set")
        try:
            response = self._http_get(
                f"{self.base_url}/models",
                headers={"Accept": "application/json", "Authorization": f"Bearer {key}"},
                follow_redirects=False,
            )
            catalog = OpenAIModelListResponse.model_validate(response.json())
        except httpx.HTTPStatusError as error:
            code = error.response.status_code
            status = FetchStatus.AUTH_ERROR if code in (401, 403) else FetchStatus.NETWORK_ERROR
            return FetchResult(self.provider_name, [], status, f"Model catalog returned HTTP {code}")
        except httpx.HTTPError:
            return FetchResult(self.provider_name, [], FetchStatus.NETWORK_ERROR, "Could not reach model catalog")
        except ValueError:
            return FetchResult(self.provider_name, [], FetchStatus.PARSE_ERROR, "Invalid model catalog response")
        models = self.post_process([entry.id for entry in catalog.data])
        if not models:
            return FetchResult(self.provider_name, [], FetchStatus.EMPTY, "No supported chat model in catalog")
        return FetchResult(self.provider_name, models, FetchStatus.SUCCESS)

    def post_process(self, models: list[str]) -> list[str]:
        available = set(models)
        return [name for name in self.chat_models if name in available]
