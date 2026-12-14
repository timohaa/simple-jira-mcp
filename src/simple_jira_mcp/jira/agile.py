"""Jira Agile (board and sprint) operations."""

from dataclasses import dataclass
from typing import Any

from simple_jira_mcp.jira.base import (
    AGILE_BASE,
    HTTP_CREATED,
    HTTP_NO_CONTENT,
    HTTP_OK,
    JiraClientBase,
    as_object,
)
from simple_jira_mcp.utils.errors import (
    BOARD_NOT_FOUND,
    ISSUE_NOT_FOUND,
    JIRA_ERROR,
    SPRINT_NOT_FOUND,
    VALIDATION_ERROR,
    ErrorResponse,
    error_response,
    is_error,
)

BOARD_PATH = f"{AGILE_BASE}/board"
SPRINT_PATH = f"{AGILE_BASE}/sprint"
BACKLOG_PATH = f"{AGILE_BASE}/backlog"
PAGE_SIZE = 50
# Jira moves at most this many issues per sprint or backlog request.
MAX_ISSUES_PER_MOVE = 50


@dataclass
class CreateSprintParams:
    """Parameters for creating a future sprint on a board."""

    board_id: int
    name: str
    start_date: str | None = None
    end_date: str | None = None
    goal: str | None = None


@dataclass
class UpdateSprintParams:
    """Partial changes to apply to a sprint. None leaves a field unchanged."""

    name: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    goal: str | None = None
    state: str | None = None


class AgileOperation(JiraClientBase):
    """Handle board lookups, sprint lifecycle, and sprint/backlog issue moves."""

    async def list_boards(
        self, *, project_key: str | None, board_type: str | None
    ) -> dict[str, Any] | ErrorResponse:
        """List Agile boards, optionally filtered by project and board type."""
        params = {
            k: v
            for k, v in (("projectKeyOrId", project_key), ("type", board_type))
            if v is not None
        }
        found = await self._paged(
            f"{self.base_url}{BOARD_PATH}", params, BOARD_NOT_FOUND
        )
        if is_error(found):
            return found
        return {
            "boards": [
                {
                    "id": b.get("id"),
                    "name": b.get("name"),
                    "type": b.get("type"),
                    "project_key": as_object(b.get("location")).get("projectKey"),
                }
                for b in found["values"]
            ]
        }

    async def list_sprints(
        self, *, project_key: str | None, board_id: int | None, states: list[str]
    ) -> dict[str, Any] | ErrorResponse:
        """List sprints of one board or of every board in a project."""
        if board_id is not None:
            boards = [{"id": board_id, "name": None}]
        else:
            found = await self._paged(
                f"{self.base_url}{BOARD_PATH}",
                {"projectKeyOrId": str(project_key)},
                BOARD_NOT_FOUND,
            )
            if is_error(found):
                return found
            boards = found["values"]

        sprints: list[dict[str, Any]] = []
        for board in boards:
            board_sprints = await self._board_sprints(board, states)
            if is_error(board_sprints):
                # Boards without sprint support (kanban) are skipped when
                # discovered through the project.
                is_validation = board_sprints["error"]["code"] == VALIDATION_ERROR
                if board_id is None and is_validation:
                    continue
                return board_sprints
            sprints.extend(board_sprints["values"])
        return {"sprints": sprints}

    async def _board_sprints(
        self, board: dict[str, Any], states: list[str]
    ) -> dict[str, Any] | ErrorResponse:
        """Fetch all sprints of a board in compact form."""
        data = await self._paged(
            f"{self.base_url}{BOARD_PATH}/{board['id']}/sprint",
            {"state": ",".join(states)},
            BOARD_NOT_FOUND,
        )
        if is_error(data):
            return data
        return {
            "values": [
                self._format_sprint(
                    sprint,
                    board_id=board["id"],
                    board_name=board.get("name"),
                    include_board_name=True,
                )
                for sprint in data["values"]
            ]
        }

    @staticmethod
    def _format_sprint(
        sprint: dict[str, Any],
        *,
        board_id: int | None = None,
        board_name: str | None = None,
        include_board_name: bool = False,
    ) -> dict[str, Any]:
        """Extract compact sprint metadata from a Jira sprint object."""
        result: dict[str, Any] = {
            "id": sprint.get("id"),
            "name": sprint.get("name"),
            "state": sprint.get("state"),
            "startDate": sprint.get("startDate"),
            "endDate": sprint.get("endDate"),
            "completeDate": sprint.get("completeDate"),
            "goal": sprint.get("goal"),
            "boardId": (
                board_id if board_id is not None else sprint.get("originBoardId")
            ),
        }
        if include_board_name:
            result["boardName"] = board_name
        return result

    async def _paged(
        self, url: str, params: dict[str, str], not_found: str
    ) -> dict[str, Any] | ErrorResponse:
        """Collect the values of every page of an Agile list endpoint."""
        values: list[dict[str, Any]] = []
        start_at = 0
        while True:
            page = await self._request(
                "GET",
                url,
                params={
                    **params,
                    "startAt": str(start_at),
                    "maxResults": str(PAGE_SIZE),
                },
                not_found=(not_found, "Board not found"),
            )
            if is_error(page):
                return page
            batch = page.get("values")
            if batch is None:
                return {"values": values}
            if not isinstance(batch, list) or any(
                not isinstance(item, dict) or item.get("id") is None for item in batch
            ):
                return error_response(JIRA_ERROR, "Invalid JSON response from Jira API")
            values.extend(batch)
            is_last = page.get("isLast")
            if is_last is not False or not batch:
                return {"values": values}
            start_at += len(batch)

    @staticmethod
    def _sprint_payload(
        params: CreateSprintParams | UpdateSprintParams,
    ) -> dict[str, Any]:
        """Build the Jira sprint request body from non-None fields."""
        extra = (
            ("originBoardId", params.board_id)
            if isinstance(params, CreateSprintParams)
            else ("state", params.state)
        )
        pairs = (
            ("name", params.name),
            ("startDate", params.start_date),
            ("endDate", params.end_date),
            ("goal", params.goal),
            extra,
        )
        return {key: value for key, value in pairs if value is not None}

    def _sprint_result(
        self, data: dict[str, Any] | ErrorResponse
    ) -> dict[str, Any] | ErrorResponse:
        """Validate a create/update sprint response and return compact metadata."""
        if is_error(data):
            return data
        if data.get("id") is None:
            return error_response(JIRA_ERROR, "Invalid JSON response from Jira API")
        return self._format_sprint(data)

    async def create_sprint(
        self, params: CreateSprintParams
    ) -> dict[str, Any] | ErrorResponse:
        """Create a future sprint on a board."""
        data = await self._request(
            "POST",
            f"{self.base_url}{SPRINT_PATH}",
            payload=self._sprint_payload(params),
            success_status=HTTP_CREATED,
            not_found=(BOARD_NOT_FOUND, f"Board {params.board_id} not found"),
        )
        return self._sprint_result(data)

    async def update_sprint(
        self, sprint_id: int, params: UpdateSprintParams
    ) -> dict[str, Any] | ErrorResponse:
        """Partially update a sprint (name, dates, goal, and/or state)."""
        data = await self._request(
            "POST",
            f"{self.base_url}{SPRINT_PATH}/{sprint_id}",
            payload=self._sprint_payload(params),
            success_status=HTTP_OK,
            not_found=(SPRINT_NOT_FOUND, f"Sprint {sprint_id} not found"),
        )
        return self._sprint_result(data)

    async def move_issues_to_sprint(
        self, sprint_id: int, issue_keys: list[str]
    ) -> dict[str, Any] | ErrorResponse:
        """Move issues into a sprint, sending at most 50 per request."""
        moved = await self._move_issue_batches(
            f"{self.base_url}{SPRINT_PATH}/{sprint_id}/issue",
            issue_keys,
            (SPRINT_NOT_FOUND, f"Sprint {sprint_id} not found"),
        )
        if is_error(moved):
            return moved
        return {"sprint_id": sprint_id, "moved": moved}

    async def move_issues_to_backlog(
        self, issue_keys: list[str]
    ) -> dict[str, Any] | ErrorResponse:
        """Move issues to the backlog, sending at most 50 per request."""
        moved = await self._move_issue_batches(
            f"{self.base_url}{BACKLOG_PATH}/issue",
            issue_keys,
            (ISSUE_NOT_FOUND, "Issue not found"),
        )
        if is_error(moved):
            return moved
        return {"moved": moved}

    async def _move_issue_batches(
        self, url: str, issue_keys: list[str], not_found: tuple[str, str]
    ) -> list[str] | ErrorResponse:
        """Send issue move batches of up to 50 keys, reporting partial progress."""
        moved: list[str] = []
        for start in range(0, len(issue_keys), MAX_ISSUES_PER_MOVE):
            batch = issue_keys[start : start + MAX_ISSUES_PER_MOVE]
            result = await self._request(
                "POST",
                url,
                payload={"issues": batch},
                success_status=HTTP_NO_CONTENT,
                not_found=not_found,
            )
            if is_error(result):
                if moved:
                    result["error"]["message"] += (
                        f" Already moved before the failure: {', '.join(moved)}."
                    )
                return result
            moved.extend(batch)
        return moved
