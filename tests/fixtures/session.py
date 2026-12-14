"""A recording Jira session that writes each scenario to a fixture file."""

import json
import logging
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path

import httpx

from simple_jira_mcp.jira import base
from simple_jira_mcp.jira.client import CreateIssueParams, JiraClient
from simple_jira_mcp.utils.errors import is_error
from tests.fixtures.scrub import Scrubber

logger = logging.getLogger("record")

FIXTURES = Path(__file__).parent
LABEL = "mcp-fixture"


class Recorder(httpx.AsyncBaseTransport):
    """Send requests to the real site and keep each exchange."""

    def __init__(self):
        self.inner = httpx.AsyncHTTPTransport()
        self.exchanges = []

    async def handle_async_request(self, request):
        # A multipart upload is a stream; read it so the body can be kept.
        await request.aread()
        response = await self.inner.handle_async_request(request)
        body = await response.aread()
        await response.aclose()
        kept = {"content-type", "location"}
        headers = {k: v for k, v in response.headers.items() if k in kept}
        self.exchanges.append(
            {
                "request": {
                    "method": request.method,
                    "url": str(request.url),
                    "body": _decode(request.content),
                },
                "response": {
                    "status": response.status_code,
                    "headers": headers,
                    "body": _decode(body),
                },
            }
        )
        return httpx.Response(
            response.status_code, headers=headers, content=body, request=request
        )


def _decode(content):
    """Return a body as parsed JSON when possible, else as text."""
    if not content:
        return None
    try:
        return json.loads(content)
    except ValueError:
        return content.decode("utf-8", errors="replace")


class Session:
    """A Jira client whose HTTP exchanges are written out per scenario."""

    def __init__(self, config, project, only=None):
        self.config = config
        self.project = project
        self.only = only
        self.recorder = Recorder()
        self.scrubber = Scrubber(config.url, config.email, project)
        httpx_client = partial(httpx.AsyncClient, transport=self.recorder)
        # Route the client under test through the recording transport.
        base.httpx.AsyncClient = httpx_client
        self.client = JiraClient(config)

    @asynccontextmanager
    async def scenario(self, name):
        """Write the exchanges made inside the block to `<name>.json`.

        When `only` is set, a scenario not named in it runs but is not written.
        """
        self.recorder.exchanges = []
        yield
        if self.only is not None and name not in self.only:
            return
        path = FIXTURES / f"{name}.json"
        scrubbed = self.scrubber.scrub(self.recorder.exchanges)
        path.write_text(json.dumps(scrubbed, indent=2, sort_keys=True) + "\n")
        logger.info("wrote %s (%d exchanges)", path.name, len(scrubbed))

    async def create(self, summary, **kwargs):
        """Create a labelled issue and return its key."""
        params = CreateIssueParams(
            project_key=self.project, summary=summary, labels=[LABEL], **kwargs
        )
        result = await self.client.create_issue(params)
        if is_error(result):
            raise SystemExit(f"Cannot create issue: {result['error']}")
        return result["key"]
