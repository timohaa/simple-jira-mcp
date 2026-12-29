"""Tests for Jira workflow request payloads and transition selection."""

import json

import httpx
import pytest


async def test_get_transitions(client, patch_async_client, workflow_transitions):
    """The sandbox has no transition screens, so their field metadata is built here."""
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"transitions": workflow_transitions})

    patch_async_client(httpx.MockTransport(handler))
    result = await client.get_transitions("ONE-123")

    assert requests[0].method == "GET"
    assert requests[0].url.path == "/rest/api/3/issue/ONE-123/transitions"
    assert dict(requests[0].url.params) == {"expand": "transitions.fields"}
    assert requests[0].headers["authorization"].startswith("Basic ")
    assert result == {
        "transitions": [
            {"id": "11", "name": "Start work", "status": "In Progress", "fields": {}},
            {
                "id": "31",
                "name": "Finish work",
                "status": "Done",
                "fields": {
                    "comment": {"name": "Comment", "operations": ["add"]},
                    "resolution": {
                        "name": "Resolution",
                        "required": False,
                        "operations": ["set"],
                        "allowedValues": [{"id": "1", "name": "Fixed"}],
                    },
                    "customfield_10001": {
                        "name": "Completion note",
                        "required": True,
                        "schema": {"type": "string"},
                        "operations": ["set"],
                    },
                },
            },
        ]
    }


@pytest.mark.parametrize("transition", ["31", "finish WORK", "dOnE", " Done "])
async def test_transition_payload_and_result(
    client, patch_async_client, workflow_transitions, transition
):
    """The sandbox has no transition screens, so screen fields are built here."""
    requests = []
    completion = "2026-10-01T12:34:56.000+0000"

    def handler(request):
        requests.append(request)
        if request.method == "POST":
            return httpx.Response(204)
        if request.url.path.endswith("/transitions"):
            return httpx.Response(200, json={"transitions": workflow_transitions})
        assert dict(request.url.params) == {
            "fields": "status,resolution,resolutiondate"
        }
        return httpx.Response(
            200,
            json={
                "fields": {
                    "status": {"name": "Done"},
                    "resolution": {"name": "Fixed"},
                    "resolutiondate": completion,
                }
            },
        )

    patch_async_client(httpx.MockTransport(handler))
    fields = {"customfield_10001": "Completed"}
    comment = "Completed on 2026-09-30.\nVerified today.\n\nReady for release."
    result = await client.transition_issue(
        "ONE-123", transition, comment=comment, resolution="Fixed", fields=fields
    )

    assert [request.method for request in requests] == ["GET", "POST", "GET"]
    assert requests[1].url.path == "/rest/api/3/issue/ONE-123/transitions"
    assert all(request.headers.get("authorization") for request in requests)
    assert json.loads(requests[1].content) == {
        "transition": {"id": "31"},
        "fields": {"resolution": {"name": "Fixed"}, "customfield_10001": "Completed"},
        "update": {
            "comment": [
                {
                    "add": {
                        "body": {
                            "type": "doc",
                            "version": 1,
                            "content": [
                                {
                                    "type": "paragraph",
                                    "content": [
                                        {
                                            "type": "text",
                                            "text": "Completed on 2026-09-30.",
                                        },
                                        {"type": "hardBreak"},
                                        {"type": "text", "text": "Verified today."},
                                    ],
                                },
                                {
                                    "type": "paragraph",
                                    "content": [
                                        {"type": "text", "text": "Ready for release."}
                                    ],
                                },
                            ],
                        }
                    }
                }
            ]
        },
    }
    assert fields == {"customfield_10001": "Completed"}
    assert result == {
        "key": "ONE-123",
        "status": "Done",
        "resolution": "Fixed",
        "resolutiondate": completion,
    }


async def test_screen_field_defaults_to_set_when_operations_are_absent(
    client, replay, workflow_transitions
):
    """The sandbox has no transition screens, so supply the field metadata."""
    workflow_transitions[0]["fields"] = {"customfield_10001": {"name": "Note"}}
    body = {"transitions": workflow_transitions}
    jira = replay("transition_issue", {0: httpx.Response(200, json=body)})

    await client.transition_issue("ONE-1", "11", fields={"customfield_10001": "Ready"})

    assert jira.sent(1) == {
        "transition": {"id": "11"},
        "fields": {"customfield_10001": "Ready"},
    }


async def test_separate_comment_failure_after_transition(
    client, patch_async_client, workflow_transitions
):
    """A 403 on the comment after a successful transition is a built fault."""
    requests = []

    def handler(request):
        requests.append(request)
        if request.url.path.endswith("/comment"):
            return httpx.Response(403, json={"errorMessages": ["No permission"]})
        if request.method == "POST":
            return httpx.Response(204)
        return httpx.Response(200, json={"transitions": workflow_transitions})

    patch_async_client(httpx.MockTransport(handler))
    result = await client.transition_issue("ONE-123", "11", comment="Started")

    assert len(requests) == 3
    assert result["error"] == {
        "code": "JIRA_ERROR",
        "message": "Transition succeeded, but adding the comment failed: No permission",
    }


async def test_transition_id_takes_precedence(client, patch_async_client):
    """The sandbox has no transition named like another's ID, so one is built."""
    posted = []

    def handler(request):
        if request.method == "POST":
            posted.append(json.loads(request.content))
            return httpx.Response(204)
        if request.url.path.endswith("/transitions"):
            return httpx.Response(
                200,
                json={
                    "transitions": [
                        {"id": "11", "name": "Start", "to": {"name": "In Progress"}},
                        {"id": "31", "name": "11", "to": {"name": "Done"}},
                    ]
                },
            )
        return httpx.Response(200, json={"fields": {}})

    patch_async_client(httpx.MockTransport(handler))
    await client.transition_issue("ONE-123", "11")

    assert posted == [{"transition": {"id": "11"}}]


@pytest.mark.parametrize(
    "options,transition,reason",
    [
        ([], "Done", "not found"),
        ([("11", "Finish", "Done"), ("31", "Close", "Done")], "done", "ambiguous"),
        ([("11", "Finish", "Done"), ("31", "Finish", "Closed")], "finish", "ambiguous"),
        ([("11", "Done", "Closed"), ("31", "Close", "Done")], "done", "ambiguous"),
    ],
    ids=[
        "no-transitions",
        "shared-target-status",
        "shared-name",
        "name-matches-other-status",
    ],
)
async def test_transition_selection_errors(
    client, patch_async_client, options, transition, reason
):
    """The sandbox has no empty or ambiguous transition lists, so they are built."""
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "transitions": [
                    {"id": key, "name": name, "to": {"name": status}}
                    for key, name, status in options
                ]
            },
        )

    patch_async_client(httpx.MockTransport(handler))
    result = await client.transition_issue("ONE-123", transition)

    assert len(requests) == 1
    assert result["isError"] is True
    assert result["error"]["code"] == "VALIDATION_ERROR"
    message = result["error"]["message"]
    assert reason in message
    assert "Valid options:" in message
    for key, name, status in options:
        assert f"{key}: {name} -> {status}" in message
    if not options:
        assert "none" in message
