from unittest.mock import patch

import httpx
import pytest

from providers.base import FetchStatus
from providers.lunomi import LunomiFetcher


def test_public_catalog():
    fetcher = LunomiFetcher()
    assert fetcher.get_api_key() is None
    entries = [{"id": "b", "input": 0.09}, {"id": "a"}, {"id": "b"}]
    response = httpx.Response(200, json={"models": entries, "currency": "USD"})
    with patch.object(fetcher, "_http_get", return_value=response) as get:
        result = fetcher.run()
    get.assert_called_once_with("https://lunomi.io/pricing.json")
    assert result.status == FetchStatus.SUCCESS
    assert result.models == ["a", "b"]
    assert result.model_count == 2


@pytest.mark.parametrize(
    "body, status",
    [
        ({"models": []}, FetchStatus.EMPTY),
        ({"models": [{"id": " "}]}, FetchStatus.EMPTY),
        ({"models": [{}]}, FetchStatus.PARSE_ERROR),
        ({"data": []}, FetchStatus.PARSE_ERROR),
    ],
)
def test_unusable_catalog(body, status):
    fetcher = LunomiFetcher()
    with patch.object(fetcher, "_http_get", return_value=httpx.Response(200, json=body)):
        result = fetcher.run()
    assert result.status == status
    assert result.models == []


def test_request_failed():
    fetcher = LunomiFetcher()
    with patch.object(fetcher, "_http_get", side_effect=httpx.ReadTimeout("timeout")):
        assert fetcher.run().status == FetchStatus.NETWORK_ERROR
