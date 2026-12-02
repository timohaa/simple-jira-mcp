"""Tests that a request without a mock transport never leaves the machine."""

import httpx
import pytest

# The .invalid TLD never resolves, so a broken guard fails here with a
# connection error and still reaches no live host.
URL = "https://jira.invalid/rest/api/3/myself"


async def test_async_request_without_mock_transport_is_refused(block_network):
    async with httpx.AsyncClient() as http:
        with pytest.raises(AssertionError, match=f"real HTTP request: GET {URL}"):
            await http.get(URL)

    assert block_network == [URL]
    block_network.clear()


def test_sync_request_without_mock_transport_is_refused(block_network):
    with (
        httpx.Client() as http,
        pytest.raises(AssertionError, match=f"real HTTP request: POST {URL}"),
    ):
        http.post(URL)

    assert block_network == [URL]
    block_network.clear()


async def test_mock_transport_still_answers(block_network):
    transport = httpx.MockTransport(lambda _request: httpx.Response(204))

    async with httpx.AsyncClient(transport=transport) as http:
        response = await http.get(URL)

    assert response.status_code == 204
    assert block_network == []
