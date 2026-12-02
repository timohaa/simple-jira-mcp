"""Tests for pooled Jira clients and shared HTTP sessions."""

from dataclasses import replace

import httpx
import pytest

from simple_jira_mcp.config import load_configs, reset_config_state
from simple_jira_mcp.jira import client as jira_client
from simple_jira_mcp.jira.client import JiraClient, close_clients, get_client
from simple_jira_mcp.utils.errors import is_error


@pytest.fixture
def configs(two_configs):
    jira_client._clients.clear()
    jira_client._retired.clear()
    yield two_configs
    jira_client._clients.clear()
    jira_client._retired.clear()


@pytest.mark.parametrize(
    "overrides,seconds", [({}, 30.0), ({"timeout": 5.0}, 5.0)], ids=["default", "5s"]
)
def test_http_client_uses_config_timeout(client, overrides, seconds):
    config = replace(client.config, **overrides)
    timeout = JiraClient(config)._session.client.timeout

    assert timeout.connect == seconds
    assert timeout.read == seconds
    assert timeout.write == seconds
    assert timeout.pool == seconds


def test_get_client_reuses_client_per_config(configs):
    default = get_client()

    assert isinstance(default, JiraClient)
    assert get_client() is default
    assert get_client("default") is default
    assert get_client("second") is not default
    assert get_client("second").config.id == "second"


def test_get_client_rebuilds_after_config_reload(configs):
    before = get_client()

    load_configs()

    assert get_client() is not before


@pytest.mark.parametrize(
    "config_id,message",
    [
        ("unknown", "Configuration 'unknown' not found"),
        ("", "Configuration '' not found"),
    ],
)
def test_get_client_unknown_config(configs, config_id, message):
    result = get_client(config_id)

    assert is_error(result)
    assert result["error"] == {"code": "CONFIG_NOT_FOUND", "message": message}


def test_get_client_without_configs():
    reset_config_state()

    result = get_client()

    assert is_error(result)
    assert result["error"]["message"] == "No configuration available"


async def test_operations_share_one_authenticated_http_client(
    client, replay, monkeypatch
):
    jira = replay(["get_issue", "get_transitions"])
    created = []
    open_replay_client = httpx.AsyncClient

    def factory(**kwargs):
        created.append(kwargs)
        return open_replay_client(**kwargs)

    monkeypatch.setattr("simple_jira_mcp.jira.base.httpx.AsyncClient", factory)

    await client.get_issue("ONE-1")
    await client.get_transitions("ONE-1")

    assert len(created) == 1
    assert len(jira.requests) == 2
    assert all(r.headers["authorization"].startswith("Basic ") for r in jira.requests)


async def test_close_clients_closes_and_empties_pool(configs):
    client = get_client()
    assert isinstance(client, JiraClient)
    http = client._session.client

    await close_clients()

    assert http.is_closed
    assert jira_client._clients == {}
    # Closing a session that never opened a connection is a no-op.
    await JiraClient(configs[0]).aclose()


async def test_close_clients_closes_client_replaced_by_reload(configs):
    before = get_client()
    assert isinstance(before, JiraClient)
    http = before._session.client

    load_configs()
    after = get_client()
    await close_clients()

    assert after is not before
    assert http.is_closed
    assert jira_client._retired == []


def test_is_error_only_matches_error_payloads(configs):
    assert is_error({"isError": True, "error": {"code": "X", "message": "m"}})
    assert not is_error({"key": "ONE-1"})
    assert not is_error({"isError": False})
    assert not is_error(get_client())
