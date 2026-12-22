from unittest.mock import Mock

import httpx
import pytest

from providers.base import FetchStatus
from providers.modelfold import ModelFoldFetcher


def test_no_key_does_not_make_request(monkeypatch):
    fetcher = ModelFoldFetcher()
    request = Mock()
    monkeypatch.setattr(fetcher, "get_api_key", lambda: None)
    monkeypatch.setattr(fetcher, "_http_get", request)
    assert fetcher.fetch_models().status == FetchStatus.AUTH_ERROR
    request.assert_not_called()


@pytest.mark.parametrize("payload,status,expected", [
    ({"data": [{"id": "deepseek-v4-flash"}, {"id": "unverified-model"}, {"id": "deepseek-v4-flash"}]}, FetchStatus.SUCCESS, ["deepseek-v4-flash"]),
    ({"data": [{"id": "unverified-model"}]}, FetchStatus.EMPTY, []),
    ({"data": [{}]}, FetchStatus.PARSE_ERROR, []),
])
def test_catalog(monkeypatch, payload, status, expected):
    fetcher = ModelFoldFetcher()
    request = Mock(return_value=httpx.Response(200, json=payload))
    monkeypatch.setattr(fetcher, "get_api_key", lambda: "test-fixture-only")
    monkeypatch.setattr(fetcher, "_http_get", request)
    result = fetcher.fetch_models()
    assert (result.status, result.models) == (status, expected)
    request.assert_called_once_with(
        "https://modelfold.ai/v1/models",
        headers={"Accept": "application/json", "Authorization": "Bearer test-fixture-only"},
        follow_redirects=False,
    )


@pytest.mark.parametrize("user_provided,key", [(True, "user_provided"), (False, "${MODELFOLD_API_KEY}")])
def test_endpoint_key_modes(user_provided, key):
    endpoint = ModelFoldFetcher.build_endpoint(list(ModelFoldFetcher.chat_models), user_provided=user_provided)
    assert endpoint["apiKey"] == key
    assert endpoint["baseURL"] == "https://modelfold.ai/v1"
    assert endpoint["models"] == {"default": ["deepseek-v4-flash"], "fetch": False}


def test_generator_inserts_once_without_changing_other_providers():
    from update_models import update_yaml_models

    endpoints = [{"name": "Alpha"}, {"name": "Zulu"}]
    document = {"endpoints": {"custom": endpoints}}
    assert not update_yaml_models(document, "Unnamed", ["example"])
    for _ in range(2):
        assert update_yaml_models(document, "ModelFold", list(ModelFoldFetcher.chat_models),
                                  endpoint_factory=ModelFoldFetcher.build_endpoint, user_provided=True)
    assert [entry["name"] for entry in endpoints] == ["Alpha", "ModelFold", "Zulu"]
    assert endpoints[0] == {"name": "Alpha"} and endpoints[2] == {"name": "Zulu"}
    assert endpoints[1]["apiKey"] == "user_provided"
