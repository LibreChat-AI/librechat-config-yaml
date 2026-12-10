from unittest.mock import Mock

import httpx
import pytest

from providers.base import FetchStatus
from providers.therouter import TheRouterFetcher


def test_missing_key_keeps_starter_configuration(monkeypatch):
    fetcher = TheRouterFetcher()
    monkeypatch.setattr(fetcher, "get_api_key", lambda: None)
    get = Mock()
    monkeypatch.setattr(fetcher, "_http_get", get)
    result = fetcher.run()

    assert result.status == FetchStatus.AUTH_ERROR
    assert result.models == []
    get.assert_not_called()


def test_fetch_catalog_filters_at_the_gateway_and_deduplicates(monkeypatch):
    fetcher = TheRouterFetcher()
    monkeypatch.setattr(fetcher, "get_api_key", lambda: "test-key")
    get = Mock(
        return_value=httpx.Response(
            200, json={"data": [{"id": "vendor/b"}, {"id": "vendor/a"}, {"id": "vendor/b"}]}
        ),
    )
    monkeypatch.setattr(fetcher, "_http_get", get)
    result = fetcher.run()

    assert result.status == FetchStatus.SUCCESS
    assert result.models == ["vendor/a", "vendor/b"]
    get.assert_called_once_with(
        "https://api.therouter.ai/v1/models",
        headers={"Authorization": "Bearer test-key"},
        params={"input_modalities": "text", "output_modalities": "text"},
        follow_redirects=False,
    )


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({"data": []}, FetchStatus.EMPTY),
        ({"data": [{"id": " "}]}, FetchStatus.EMPTY),
        ({"data": [{"unexpected": "entry"}]}, FetchStatus.PARSE_ERROR),
    ],
)
def test_empty_or_invalid_catalog_is_not_published(monkeypatch, body, status):
    fetcher = TheRouterFetcher()
    monkeypatch.setattr(fetcher, "get_api_key", lambda: "test-key")
    monkeypatch.setattr(fetcher, "_http_get", Mock(return_value=httpx.Response(200, json=body)))

    assert fetcher.run().status == status


@pytest.mark.parametrize(
    ("code", "status"),
    [(401, FetchStatus.AUTH_ERROR), (429, FetchStatus.NETWORK_ERROR)],
)
def test_catalog_http_failure(monkeypatch, code, status):
    fetcher = TheRouterFetcher()
    monkeypatch.setattr(fetcher, "get_api_key", lambda: "test-key")
    request = httpx.Request("GET", "https://api.therouter.ai/v1/models")
    failure = httpx.HTTPStatusError("test", request=request, response=httpx.Response(code))
    monkeypatch.setattr(fetcher, "_http_get", Mock(side_effect=failure))

    assert fetcher.run().status == status
