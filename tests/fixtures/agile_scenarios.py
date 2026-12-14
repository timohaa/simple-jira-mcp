"""Record board and sprint scenarios, including a temporary sprint."""

import logging

from simple_jira_mcp.jira.client import CreateSprintParams, UpdateSprintParams
from simple_jira_mcp.utils.errors import is_error
from tests.fixtures.board_scenarios import record_board_listing_scenarios

logger = logging.getLogger("record")


async def record_agile_scenarios(session, keys):
    client, project = session.client, session.project
    key = keys[0]
    async with session.scenario("list_boards"):
        boards = await client.list_boards(project_key=project, board_type=None)
    async with session.scenario("list_sprints"):
        sprints = await client.list_sprints(
            project_key=project, board_id=None, states=["active", "future"]
        )
    async with session.scenario("move_issues_sprint_not_found"):
        await client.move_issues_to_sprint(99999999, [key])
    async with session.scenario("create_sprint_board_not_found"):
        await client.create_sprint(
            CreateSprintParams(board_id=99999999, name="Missing board")
        )
    async with session.scenario("update_sprint_not_found"):
        await client.update_sprint(99999999, UpdateSprintParams(name="Missing"))

    board_list = [] if is_error(boards) else boards.get("boards", [])
    sprint_board = next(
        (b for b in board_list if b.get("type") in ("scrum", "simple")), None
    )
    if sprint_board is None:
        logger.warning("no sprint-capable board: sprint lifecycle not recorded")
        return

    created_sprint_id = None
    try:
        async with session.scenario("create_sprint"):
            created = await client.create_sprint(
                CreateSprintParams(
                    board_id=sprint_board["id"],
                    name="MCP Fixture Sprint",
                    goal="Initial fixture goal",
                )
            )
        if is_error(created):
            logger.warning("create_sprint failed: %s", created["error"])
            return
        created_sprint_id = created["id"]

        async with session.scenario("update_sprint"):
            await client.update_sprint(
                created_sprint_id,
                UpdateSprintParams(
                    name="MCP Fixture Sprint Updated",
                    start_date="2026-12-01T09:00:00.000Z",
                    end_date="2026-12-15T17:00:00.000Z",
                    goal="Updated fixture goal",
                ),
            )
        async with session.scenario("move_issues_to_sprint"):
            await client.move_issues_to_sprint(created_sprint_id, [key])
        async with session.scenario("move_issues_to_backlog"):
            await client.move_issues_to_backlog([key])

        await record_board_listing_scenarios(session, sprint_board["id"])

        existing_sprints = [] if is_error(sprints) else sprints.get("sprints", [])
        has_active = any(
            s.get("boardId") == sprint_board["id"] and s.get("state") == "active"
            for s in existing_sprints
        )
        if not has_active:
            await record_sprint_state_scenarios(session, created_sprint_id)
        else:
            logger.warning(
                "board %s already has an active sprint: start/close not recorded",
                sprint_board["id"],
            )
    finally:
        if created_sprint_id is not None:
            response = await client._session.client.delete(
                f"{session.config.url}/rest/agile/1.0/sprint/{created_sprint_id}"
            )
            if response.status_code not in (200, 204, 404):
                logger.error(
                    "could not delete temporary sprint %s: %s",
                    created_sprint_id,
                    response.status_code,
                )


async def record_sprint_state_scenarios(session, sprint_id):
    """Record start and close of a future sprint and the transitions Jira rejects."""
    client = session.client
    async with session.scenario("close_future_sprint_rejected"):
        await client.close_sprint(sprint_id)
    async with session.scenario("start_sprint"):
        started = await client.start_sprint(sprint_id)
    if is_error(started):
        return
    async with session.scenario("close_sprint"):
        await client.close_sprint(sprint_id)
    async with session.scenario("start_closed_sprint_rejected"):
        await client.start_sprint(
            sprint_id,
            start_date="2026-12-01T09:00:00.000Z",
            end_date="2026-12-15T17:00:00.000Z",
        )
