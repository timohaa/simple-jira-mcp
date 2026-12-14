"""Tests for JiraClient search pagination state."""

import httpx
import pytest


async def test_search_follows_next_page_token(client, replay):
    """Test the token from one page fetches the next page."""
    jql = 'project = "ONE" AND labels = mcp-fixture ORDER BY key ASC'
    jira = replay("search_two_pages")

    first = await client.search(jql, max_results=1)
    second = await client.search(
        jql, max_results=1, next_page_token=first["next_page_token"]
    )

    assert first["is_last"] is False
    assert [issue["key"] for issue in first["issues"]] == ["ONE-1"]
    assert "nextPageToken" not in jira.sent(0)
    assert jira.sent(1)["nextPageToken"] == first["next_page_token"]
    assert first["next_page_token"].startswith("EAEY")
    assert [issue["key"] for issue in second["issues"]] == ["ONE-2"]
    assert second["is_last"] is False


@pytest.mark.parametrize(
    "body,is_last,token",
    [
        ({"nextPageToken": "token_page_2"}, False, "token_page_2"),
        ({}, True, None),
        ({"isLast": None, "nextPageToken": "token_page_2"}, False, "token_page_2"),
        ({"isLast": None, "nextPageToken": None}, True, None),
        ({"nextPageToken": ""}, True, None),
        ({"isLast": None, "nextPageToken": ""}, True, None),
    ],
    ids=[
        "absent-token",
        "absent-no-token",
        "null-token",
        "null-no-token",
        "absent-empty-token",
        "null-empty-token",
    ],
)
async def test_search_without_boolean_is_last_falls_back_to_token(
    client, replay, body, is_last, token
):
    """A missing or null isLast is derived from the token, never passed through.

    The site always sends a boolean isLast, so these bodies are built faults.
    """
    replay("search", {0: httpx.Response(200, json={**body, "issues": []})})

    result = await client.search("project = ONE")

    assert result["is_last"] is is_last
    assert result.get("next_page_token") == token
