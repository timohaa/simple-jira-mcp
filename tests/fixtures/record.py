"""Record real Jira responses as replay fixtures.

Run against a sandbox project only, with the account language set to
English. The script creates three issues labelled
`mcp-fixture` in that project, runs every client operation against them, and
deletes them again. It touches no other issue.

    JIRA_CONFIG_JSON='[...]' ./venv/bin/python -m tests.fixtures.record \
        --project SBX [--config-id work] [--only list_boards create_sprint]

Each scenario is written to `tests/fixtures/<scenario>.json` as the ordered
list of HTTP exchanges the client made. With `--only`, every scenario still
runs but only the named ones are written. Review every file before committing:
scrubbing replaces the site, project key and user identities, but board,
sprint, status and priority names are kept as recorded.
"""

import argparse
import asyncio
import logging
import tempfile
from dataclasses import replace
from pathlib import Path

from simple_jira_mcp.config import get_config, load_configs
from simple_jira_mcp.jira.client import (
    CreateIssueParams,
    JiraClient,
    UpdateIssueParams,
)
from simple_jira_mcp.utils.errors import is_error
from tests.fixtures.agile_scenarios import record_agile_scenarios
from tests.fixtures.session import LABEL, Session

logger = logging.getLogger("record")

SEARCH_ATTEMPTS = 15
SEARCH_WAIT_SECONDS = 2
ALL_FIELDS = [
    "summary",
    "description",
    "reporter",
    "resolution",
    "project",
    "comment",
    "attachment",
]


async def record_issue_scenarios(session, keys):
    client, project = session.client, session.project
    async with session.scenario("create_issue"):
        keys.append(
            await session.create(
                "Recorded issue", issue_type="Task", description="Line 1\nLine 2"
            )
        )
    key = keys[0]
    keys.append(await session.create("Second recorded issue"))
    keys.append(await session.create("Issue to delete"))

    rejected = CreateIssueParams(project_key=project, summary="Rejected")
    # Jira caps summaries at 255 characters, which adds a second field error.
    too_long = "x" * 256
    for name, params in [
        ("create_invalid_priority", replace(rejected, priority="NoSuchPriority")),
        ("create_invalid_issue_type", replace(rejected, issue_type="NoSuchType")),
        (
            "create_invalid_priority_and_summary",
            replace(rejected, priority="NoSuchPriority", summary=too_long),
        ),
        (
            "create_invalid_issue_type_and_summary",
            replace(rejected, issue_type="NoSuchType", summary=too_long),
        ),
    ]:
        async with session.scenario(name):
            await client.create_issue(params)
    # In the sandbox only Task has the priority field; Bug does not.
    async with session.scenario("create_invalid_priority_type_without_priority"):
        await client.create_issue(
            CreateIssueParams(
                project_key=project,
                summary="Rejected",
                issue_type="Bug",
                priority="NoSuchPriority",
            )
        )
    async with session.scenario("create_project_not_found"):
        await client.create_issue(
            CreateIssueParams(project_key="ZZNOPROJECT", summary="Rejected")
        )

    async with session.scenario("update_issue"):
        await client.update_issue(
            key, UpdateIssueParams(summary="Recorded issue, updated", labels=[LABEL])
        )
    async with session.scenario("update_invalid_priority"):
        await client.update_issue(key, UpdateIssueParams(priority="NoSuchPriority"))
    async with session.scenario("update_invalid_priority_and_duedate"):
        await client.update_issue(
            key,
            UpdateIssueParams(priority="NoSuchPriority", fields={"duedate": "bad"}),
        )
    async with session.scenario("add_comment"):
        await client.add_comment(key, "First line\nSecond line")
    async with session.scenario("get_transitions"):
        transitions = await client.get_transitions(key)
    if is_error(transitions) or not transitions["transitions"]:
        raise SystemExit("The sandbox issue has no transitions to record")
    names = [transition["name"] for transition in transitions["transitions"]]
    async with session.scenario("transition_issue"):
        await client.transition_issue(key, names[0])
    async with session.scenario("transition_with_comment"):
        await client.transition_issue(key, names[-1], comment="Moved by recorder")
    async with session.scenario("transition_not_found"):
        await client.transition_issue(key, "No such transition")


async def record_user_scenarios(session, keys):
    client, project = session.client, session.project
    key = keys[0]
    async with session.scenario("get_current_user"):
        me = await client.get_current_user()
    async with session.scenario("search_assignable_users_by_project"):
        await client.search_assignable_users(
            project_key=project, issue_key=None, query=None, max_results=50
        )
    async with session.scenario("search_assignable_users_by_issue"):
        await client.search_assignable_users(
            project_key=None, issue_key=key, query=None, max_results=50
        )
    account_id = None if is_error(me) else me.get("account_id")
    if account_id:
        async with session.scenario("assign_issue"):
            await client.assign_issue(key, account_id)
        async with session.scenario("unassign_issue"):
            await client.assign_issue(key, None)
        async with session.scenario("assign_issue_not_found"):
            await client.assign_issue(f"{project}-99999999", account_id)
    else:
        logger.warning("no current user account_id: assign scenarios not recorded")


async def record_read_scenarios(session, keys):
    client, project = session.client, session.project
    key = keys[0]
    attachment_id = await upload_attachment(session, key)
    async with session.scenario("get_issue"):
        await client.get_issue(key)
    async with session.scenario("get_issue_not_found"):
        await client.get_issue(f"{project}-99999999")
    with tempfile.TemporaryDirectory() as tmpdir:
        async with session.scenario("download_attachment"):
            await client.download_attachment(
                attachment_id, Path(tmpdir), key, "notes.txt"
            )
        async with session.scenario("download_attachment_not_found"):
            await client.download_attachment("99999999", Path(tmpdir), key, "notes.txt")

    await record_user_scenarios(session, keys)
    await record_agile_scenarios(session, keys)

    async with session.scenario("auth_failed"):
        bad = JiraClient(replace(session.config, token="invalid-token"))
        await bad.get_issue(key)
        await bad.aclose()


async def upload_attachment(session, key):
    """Attach a small text file (the server has no upload tool) and return its ID."""
    response = await session.client._session.client.post(
        f"{session.config.url}/rest/api/3/issue/{key}/attachments",
        headers={"X-Atlassian-Token": "no-check"},
        files={"file": ("notes.txt", b"recorded attachment\n", "text/plain")},
    )
    response.raise_for_status()
    return response.json()[0]["id"]


async def record_search_scenarios(session, keys):
    client = session.client
    jql = f'project = "{session.project}" AND labels = {LABEL} ORDER BY key ASC'
    # Jira indexes new issues asynchronously; wait until both are searchable.
    for _ in range(SEARCH_ATTEMPTS):
        async with session.scenario("search"):
            found = await client.search(jql)
        if not is_error(found) and len(found["issues"]) >= len(keys):
            break
        await asyncio.sleep(SEARCH_WAIT_SECONDS)
    else:
        raise SystemExit("Created issues never appeared in search")

    async with session.scenario("search_all_fields"):
        await client.search(jql, fields=ALL_FIELDS)
    async with session.scenario("search_two_pages"):
        first = await client.search(jql, max_results=1)
        await client.search(
            jql, max_results=1, next_page_token=first["next_page_token"]
        )
    async with session.scenario("search_invalid_jql"):
        await client.search(f'project = "{session.project}" AND (')


async def record(config, project, only=None):
    session = Session(config, project, only)
    keys = []
    try:
        await record_issue_scenarios(session, keys)
        await record_read_scenarios(session, keys)
        await record_search_scenarios(session, keys)
        async with session.scenario("delete_issue"):
            await session.client.delete_issue(keys.pop())
        async with session.scenario("delete_issue_not_found"):
            await session.client.delete_issue(f"{project}-99999999")
    finally:
        for key in keys:
            result = await session.client.delete_issue(key)
            if is_error(result):
                logger.error("could not delete %s: %s", key, result["error"])
        await session.client.aclose()
    logger.info("done; review tests/fixtures/*.json before committing")


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--project", required=True, help="sandbox project key")
    parser.add_argument("--config-id", help="config to use (default: the first)")
    parser.add_argument(
        "--only", nargs="+", metavar="SCENARIO", help="write only these fixtures"
    )
    args = parser.parse_args()

    load_configs()
    config = get_config(args.config_id)
    if config is None:
        raise SystemExit(f"Unknown config: {args.config_id}")
    only = None if args.only is None else set(args.only)
    asyncio.run(record(config, args.project.upper(), only))


if __name__ == "__main__":
    main()
