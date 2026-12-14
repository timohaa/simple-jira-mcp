"""Tests for tolerating malformed or unexpected Jira response bodies."""

import httpx
import pytest

from simple_jira_mcp.jira.base import JiraClientBase
from simple_jira_mcp.jira.client import CreateIssueParams

NOT_AN_OBJECT = [(None, None), ("string", None), ({}, None)]


@pytest.mark.parametrize(
    "value,name",
    [
        *NOT_AN_OBJECT,
        ({"name": "Test"}, "Test"),
        ({"id": "1"}, None),
        ({"name": {}}, None),
    ],
)
def test_extract_name_tolerates_non_objects(value, name):
    assert JiraClientBase._extract_name(value) == name


@pytest.mark.parametrize(
    "value,name",
    [*NOT_AN_OBJECT, ({"displayName": "User"}, "User"), ({"accountId": "1"}, None)],
)
def test_extract_display_name_tolerates_non_objects(value, name):
    assert JiraClientBase._extract_display_name(value) == name


@pytest.mark.parametrize("body", ["not json", "[]", '"text"', ""])
@pytest.mark.parametrize("operation", ["search", "get_issue", "create_issue"])
async def test_non_object_success_body_is_jira_error(
    client, patch_async_client, operation, body
):
    """A 200/201 whose body is not a JSON object must not raise."""
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(200, content=body)))

    if operation == "search":
        result = await client.search("project = ONE")
    elif operation == "get_issue":
        result = await client.get_issue("ONE-1")
    else:
        result = await client.create_issue(
            CreateIssueParams(project_key="ONE", summary="Title")
        )

    assert result["isError"] is True
    assert result["error"] == {
        "code": "JIRA_ERROR",
        "message": "Invalid JSON response from Jira API",
    }


async def test_transitions_missing_id_or_name_do_not_raise(client, patch_async_client):
    body = {"transitions": [{"to": {"name": "Done"}}, {"id": 7, "name": None}]}
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(200, json=body)))

    result = await client.get_transitions("ONE-1")

    assert [(t["id"], t["name"]) for t in result["transitions"]] == [
        ("", ""),
        ("7", ""),
    ]

    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(200, json=body)))
    result = await client.transition_issue("ONE-1", "nope")
    assert result["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "body,expected",
    [
        ({"errorMessages": {"detail": "denied"}}, "Jira API error: 403"),
        ({"errorMessages": "Access denied"}, "Access denied"),
        (
            {"errorMessages": ["First error", "Second error"]},
            "First error, Second error",
        ),
        (
            {
                "errors": {"summary": "Too short"},
                "errorMessages": ["Workflow validator failed"],
            },
            "summary: Too short, Workflow validator failed",
        ),
        (
            {
                "errors": {"project": "Missing project"},
                "errorMessages": ["Missing project", "Extra detail"],
            },
            "project: Missing project, Extra detail",
        ),
        ({"errorMessages": [""]}, "Jira API error: 403"),
    ],
)
async def test_malformed_error_messages(client, replay, body, expected):
    replay("delete_issue", {0: httpx.Response(403, json=body)})
    result = await client.delete_issue("ONE-3")
    assert result["error"] == {"code": "JIRA_ERROR", "message": expected}


@pytest.mark.parametrize("operation", ["get_issue", "search"])
@pytest.mark.parametrize(
    "fields",
    [
        None,
        "invalid",
        {"comment": None, "attachment": None},
        {"comment": {"comments": None}, "attachment": [None]},
    ],
)
async def test_missing_issue_metadata(client, replay, operation, fields):
    issue = {"key": "ONE-1", "fields": fields}
    body = {"issues": [issue]} if operation == "search" else issue
    replay(operation, {0: httpx.Response(200, json=body)})
    if operation == "search":
        result = await client.search("project = ONE", fields=["comment", "attachment"])
        item = result["issues"][0]
    else:
        item = await client.get_issue("ONE-1")
    assert item["comments"] == []
    assert item["attachments"] == []


@pytest.mark.parametrize(
    "attachment", [{"size": None}, {"size": "unknown", "id": None}]
)
async def test_attachment_without_id_or_size(client, replay, attachment):
    body = {"fields": {"attachment": [attachment]}}
    replay("get_issue", {0: httpx.Response(200, json=body)})
    result = await client.get_issue("ONE-1")
    assert result["attachments"][0]["id"] is None
    assert result["attachments"][0]["size_kb"] == 0


async def test_attachment_with_non_string_filename(client, replay):
    body = {"fields": {"attachment": [{"id": "1", "filename": 123}]}}
    replay("get_issue", {0: httpx.Response(200, json=body)})
    result = await client.get_issue("ONE-1")
    assert result["attachments"][0]["filename"] is None


async def test_search_null_issues(client, replay):
    replay("search", {0: httpx.Response(200, json={"issues": None})})
    result = await client.search("project = ONE")
    assert result == {"issues": [], "is_last": True}


async def test_search_issue_without_key(client, replay):
    replay("search", {0: httpx.Response(200, json={"issues": [{}]})})
    result = await client.search("project = ONE", fields=["summary"])
    assert result["issues"] == [{"key": None, "url": None, "summary": None}]


async def test_null_transitions(client, replay):
    replay("get_transitions", {0: httpx.Response(200, json={"transitions": None})})
    assert await client.get_transitions("ONE-1") == {"transitions": []}


async def test_null_transition_id_and_fields(client, replay):
    body = {"transitions": [{"id": None, "fields": None}]}
    replay("get_transitions", {0: httpx.Response(200, json=body)})
    assert await client.get_transitions("ONE-1") == {
        "transitions": [{"id": "", "fields": {}, "name": "", "status": None}]
    }


async def test_null_post_transition_fields(client, replay):
    replay("transition_issue", {2: httpx.Response(200, json={"fields": None})})
    result = await client.transition_issue("ONE-1", "11")
    assert result == {
        "key": "ONE-1",
        "status": None,
        "resolution": None,
        "resolutiondate": None,
    }


@pytest.mark.parametrize(
    "metadata", [None, {"operations": None}, {"operations": "set"}]
)
async def test_invalid_screen_operations(
    client, replay, workflow_transitions, metadata
):
    workflow_transitions[1]["fields"]["resolution"] = metadata
    body = {"transitions": workflow_transitions}
    jira = replay("transition_issue", {0: httpx.Response(200, json=body)})
    result = await client.transition_issue("ONE-1", "31", resolution="Fixed")
    assert len(jira.requests) == 1
    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert "does not accept fields: resolution" in result["error"]["message"]


@pytest.mark.parametrize("index", [0, 1])
async def test_null_agile_page(client, replay, index):
    replay(
        "list_sprints",
        {index: httpx.Response(200, json={"values": None, "isLast": False})},
    )
    result = await client.list_sprints(
        project_key="ONE", board_id=None, states=["active", "future"]
    )
    assert result == {"sprints": []}


@pytest.mark.parametrize("values", ["unexpected", [None], [{}]])
async def test_malformed_board_page_returns_jira_error(client, replay, values):
    replay("list_sprints", {0: httpx.Response(200, json={"values": values})})
    result = await client.list_sprints(
        project_key="ONE", board_id=None, states=["active", "future"]
    )
    assert result["error"] == {
        "code": "JIRA_ERROR",
        "message": "Invalid JSON response from Jira API",
    }


async def test_transition_without_id_cannot_be_applied(client, replay):
    body = {"transitions": [{"id": None, "name": "Finish"}]}
    jira = replay("transition_issue", {0: httpx.Response(200, json=body)})
    result = await client.transition_issue("ONE-1", "Finish")
    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert len(jira.requests) == 1


async def test_search_string_error_message_is_kept_whole(client, replay):
    fault = httpx.Response(400, json={"errorMessages": "Bad JQL"})
    replay("search_invalid_jql", {0: fault})
    result = await client.search('project = "ONE" AND (')
    assert result["error"] == {"code": "INVALID_JQL", "message": "Bad JQL"}


@pytest.mark.parametrize(
    "status,code", [(400, "VALIDATION_ERROR"), (500, "JIRA_ERROR")]
)
async def test_create_string_error_message_is_kept_whole(client, replay, status, code):
    fault = httpx.Response(status, json={"errorMessages": "Not allowed"})
    replay("create_issue", {0: fault})
    result = await client.create_issue(
        CreateIssueParams(project_key="ONE", summary="Recorded issue")
    )
    assert result["error"] == {"code": code, "message": "Not allowed"}


@pytest.mark.parametrize("key", [None, "", 7])
async def test_get_issue_without_usable_key_has_no_url(client, replay, key):
    replay("get_issue", {0: httpx.Response(200, json={"key": key, "fields": {}})})
    result = await client.get_issue("ONE-1")
    assert result["url"] is None


@pytest.mark.parametrize("body", [{"id": "10025", "key": None}, {"id": "10025"}])
async def test_created_issue_without_key_is_jira_error(client, replay, body):
    replay("create_issue", {0: httpx.Response(201, json=body)})
    result = await client.create_issue(
        CreateIssueParams(project_key="ONE", summary="Recorded issue")
    )
    assert result["error"] == {
        "code": "JIRA_ERROR",
        "message": "Invalid JSON response from Jira API",
    }


@pytest.mark.parametrize("operation", ["get_issue", "search"])
@pytest.mark.parametrize(
    "labels,expected", [(None, []), ("urgent", []), (["urgent", None], ["urgent"])]
)
async def test_malformed_labels(client, replay, operation, labels, expected):
    issue = {"key": "ONE-1", "fields": {"labels": labels}}
    body = {"issues": [issue]} if operation == "search" else issue
    replay(operation, {0: httpx.Response(200, json=body)})
    if operation == "search":
        result = await client.search("project = ONE", fields=["labels"])
        item = result["issues"][0]
    else:
        item = await client.get_issue("ONE-1")
    assert item["labels"] == expected


@pytest.mark.parametrize(
    "transition",
    [{"id": "11", "name": None, "to": {"name": "Done"}}, {"id": "11", "name": "Go"}],
    ids=["no-name", "no-status"],
)
async def test_blank_transition_matches_nothing(client, replay, transition):
    body = {"transitions": [transition]}
    jira = replay("transition_issue", {0: httpx.Response(200, json=body)})
    result = await client.transition_issue("ONE-1", "  ")
    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert "was not found" in result["error"]["message"]
    assert len(jira.requests) == 1
