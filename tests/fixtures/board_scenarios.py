"""Record board and sprint listings that need temporary boards or a project.

Kanban boards cannot hold sprints, and a business project has no boards.
The sandbox has neither, so these scenarios create them and delete them
again afterwards.
"""

import logging
from contextlib import asynccontextmanager, contextmanager

from simple_jira_mcp.jira import agile

logger = logging.getLogger("record")

KANBAN_BOARDS = 2
EMPTY_PROJECT_KEY = "MCPNB"
BUSINESS_TEMPLATE = (
    "com.atlassian.jira-core-project-templates:jira-core-simplified-task-tracking"
)


@contextmanager
def page_size(size):
    """Make the client fetch Agile lists `size` items per page."""
    original = agile.PAGE_SIZE
    agile.PAGE_SIZE = size
    try:
        yield
    finally:
        agile.PAGE_SIZE = original


def _checked(response, what):
    """Return the JSON body of a successful setup request, or stop the run."""
    if response.is_error:
        raise SystemExit(
            f"Cannot create {what}: {response.status_code} {response.text}"
        )
    return response.json()


async def _delete(http, url, what):
    response = await http.delete(url)
    if response.status_code not in (200, 202, 204, 404):
        logger.error("could not delete %s: %s", what, response.status_code)


@asynccontextmanager
async def kanban_boards(session):
    """Create kanban boards in the sandbox project and yield their IDs."""
    http, site = session.client._session.client, session.config.url
    filter_id, board_ids = None, []
    try:
        created = _checked(
            await http.post(
                f"{site}/rest/api/3/filter",
                json={
                    "name": "MCP fixture kanban filter",
                    "jql": f'project = "{session.project}" ORDER BY Rank ASC',
                },
            ),
            "filter",
        )
        filter_id = created["id"]
        for number in range(1, KANBAN_BOARDS + 1):
            board = _checked(
                await http.post(
                    f"{site}/rest/agile/1.0/board",
                    json={
                        "name": f"MCP Fixture Kanban {number}",
                        "type": "kanban",
                        "filterId": int(filter_id),
                        "location": {
                            "type": "project",
                            "projectKeyOrId": session.project,
                        },
                    },
                ),
                "kanban board",
            )
            board_ids.append(board["id"])
        yield board_ids
    finally:
        for board_id in board_ids:
            await _delete(
                http, f"{site}/rest/agile/1.0/board/{board_id}", f"board {board_id}"
            )
        if filter_id is not None:
            await _delete(
                http, f"{site}/rest/api/3/filter/{filter_id}", f"filter {filter_id}"
            )


@asynccontextmanager
async def project_without_boards(session):
    """Create a business project, which has no boards, and yield its key."""
    http, site = session.client._session.client, session.config.url
    me = _checked(await http.get(f"{site}/rest/api/3/myself"), "user lookup")
    _checked(
        await http.post(
            f"{site}/rest/api/3/project",
            json={
                "key": EMPTY_PROJECT_KEY,
                "name": "MCP Fixture No Boards",
                "projectTypeKey": "business",
                "projectTemplateKey": BUSINESS_TEMPLATE,
                "leadAccountId": me["accountId"],
                "assigneeType": "UNASSIGNED",
            },
        ),
        "business project",
    )
    try:
        yield EMPTY_PROJECT_KEY
    finally:
        await _delete(
            http,
            f"{site}/rest/api/3/project/{EMPTY_PROJECT_KEY}?enableUndo=false",
            f"project {EMPTY_PROJECT_KEY}",
        )


async def record_board_listing_scenarios(session, sprint_board_id):
    """Record board and sprint listings across pages and board types.

    Call it while the sprint board holds at least two active or future
    sprints, so the paged sprint listing spans two pages.
    """
    client, project = session.client, session.project
    states = ["active", "future"]
    async with session.scenario("list_sprints_by_board"):
        await client.list_sprints(
            project_key=None, board_id=sprint_board_id, states=states
        )
    async with kanban_boards(session) as kanban_ids:
        with page_size(1):
            async with session.scenario("list_boards_kanban_two_pages"):
                await client.list_boards(project_key=project, board_type="kanban")
            async with session.scenario("list_sprints_paged_with_kanban_boards"):
                await client.list_sprints(
                    project_key=project, board_id=None, states=states
                )
        async with session.scenario("list_sprints_kanban_board"):
            await client.list_sprints(
                project_key=None, board_id=kanban_ids[0], states=["active"]
            )
    async with (
        project_without_boards(session) as empty_project,
        session.scenario("list_sprints_no_boards"),
    ):
        await client.list_sprints(
            project_key=empty_project, board_id=None, states=["active"]
        )
