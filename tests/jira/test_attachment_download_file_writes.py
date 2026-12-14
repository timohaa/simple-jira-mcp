"""Tests for JiraClient download_attachment operations."""

from pathlib import Path
from unittest.mock import AsyncMock

import anyio
import httpx
import pytest


@pytest.mark.parametrize(
    "filename,saved_as",
    [("../../etc/passwd.txt", "passwd.txt"), ("..", "attachment")],
    ids=["path-traversal", "dot-only"],
)
async def test_download_attachment_sanitizes_filename(
    client, replay, tmp_path, filename, saved_as
):
    """Unsafe filenames are reduced to a safe name inside the issue directory."""
    jira = replay("download_attachment")

    result = await client.download_attachment(
        "10007", tmp_path, "ONE-1", filename=filename
    )

    assert str(jira.requests[0].url).endswith("/rest/api/3/attachment/content/10007")
    assert result["success"] is True
    assert Path(result["path"]) == tmp_path / "ONE-1" / saved_as
    assert Path(result["path"]).read_bytes() == b"recorded attachment\n"


async def test_download_attachment_write_failure_returns_error(
    client, replay, tmp_path
):
    """Test filesystem errors return DOWNLOAD_FAILED."""
    replay("download_attachment")
    # Occupy the issue directory's path with a file so mkdir fails
    (tmp_path / "ONE-1").write_text("in the way")

    result = await client.download_attachment("10007", tmp_path, "ONE-1", "notes.txt")

    assert result["isError"] is True
    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    assert "File write failed" in result["error"]["message"]


@pytest.mark.parametrize(
    "status,code,message",
    [
        (401, "AUTH_FAILED", "Invalid credentials"),
        (429, "RATE_LIMITED", "Too many requests"),
        (500, "DOWNLOAD_FAILED", "Download failed: 500"),
    ],
    ids=["401", "429", "500"],
)
async def test_download_attachment_bare_status_errors(
    client, patch_async_client, tmp_path, status, code, message
):
    """Bare statuses a live site cannot be made to return on demand."""
    patch_async_client(httpx.MockTransport(lambda _: httpx.Response(status)))

    result = await client.download_attachment("12345", tmp_path, "ONE-123", "f.txt")

    assert result == {"isError": True, "error": {"code": code, "message": message}}
    assert list(tmp_path.iterdir()) == []


async def test_download_attachment_request_error(client, patch_async_client, tmp_path):
    """Test download_attachment handles connection errors."""

    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.RequestError("Connection failed")

    patch_async_client(httpx.MockTransport(handler))

    result = await client.download_attachment("12345", tmp_path, "ONE-123", "file.txt")

    assert result["isError"] is True
    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    assert "Download failed" in result["error"]["message"]


async def test_same_named_attachments_do_not_overwrite(
    client, patch_async_client, tmp_path
):
    """A second attachment with a taken filename gets its ID in the name.

    The recordings hold one attachment, so two with the same name are built here.
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=request.url.path.rsplit("/", 1)[-1].encode())

    patch_async_client(httpx.MockTransport(handler))

    first = await client.download_attachment("111", tmp_path, "ONE-123", "log.txt")
    second = await client.download_attachment("222", tmp_path, "ONE-123", "log.txt")
    again = await client.download_attachment("222", tmp_path, "ONE-123", "log.txt")

    assert first["filename"] == "log.txt"
    assert second["filename"] == "log-222.txt"
    assert again["path"] == second["path"]
    assert Path(first["path"]).read_bytes() == b"111"
    assert Path(second["path"]).read_bytes() == b"222"


async def test_parallel_same_named_downloads_get_separate_files(
    client, patch_async_client, tmp_path
):
    """Two downloads racing for one filename must not share a file.

    The recordings hold one attachment, so two with the same name are built here.
    """
    both_requested = anyio.Event()
    seen = []

    async def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if len(seen) == 2:
            both_requested.set()
        await both_requested.wait()
        return httpx.Response(200, content=request.url.path.rsplit("/", 1)[-1].encode())

    patch_async_client(httpx.MockTransport(handler))
    results = {}

    async def download(attachment_id: str) -> None:
        results[attachment_id] = await client.download_attachment(
            attachment_id, tmp_path, "ONE-123", "log.txt"
        )

    async with anyio.create_task_group() as group:
        group.start_soon(download, "111")
        group.start_soon(download, "222")

    assert Path(results["111"]["path"]).read_bytes() == b"111"
    assert Path(results["222"]["path"]).read_bytes() == b"222"
    names = {results["111"]["filename"], results["222"]["filename"]}
    assert names in ({"log.txt", "log-222.txt"}, {"log.txt", "log-111.txt"})


async def test_download_does_not_write_through_dangling_symlink(
    client, replay, tmp_path
):
    """A broken symlink at the target counts as taken instead of being followed."""
    replay("download_attachment")
    outside = tmp_path / "outside.txt"
    issue_dir = tmp_path / "ONE-1"
    issue_dir.mkdir()
    (issue_dir / "notes.txt").symlink_to(outside)

    result = await client.download_attachment("10007", tmp_path, "ONE-1", "notes.txt")

    assert not outside.exists()
    assert Path(result["path"]) == issue_dir / "notes-10007.txt"
    assert Path(result["path"]).read_bytes() == b"recorded attachment\n"


async def test_download_does_not_write_through_symlink_at_fallback_name(
    client, replay, tmp_path
):
    """A symlink at the ID-suffixed name fails the download and stays intact."""
    replay("download_attachment")
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"keep me")
    issue_dir = tmp_path / "ONE-1"
    issue_dir.mkdir()
    (issue_dir / "notes.txt").write_bytes(b"first")
    link = issue_dir / "notes-10007.txt"
    link.symlink_to(outside)

    result = await client.download_attachment("10007", tmp_path, "ONE-1", "notes.txt")

    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    assert outside.read_bytes() == b"keep me"
    assert link.is_symlink()


async def test_download_streams_body_and_reports_size(
    client, patch_async_client, tmp_path
):
    """The recorded attachment is tiny, so a large body is built here."""
    payload = b"x" * 300_000

    patch_async_client(
        httpx.MockTransport(
            lambda _: httpx.Response(
                200, content=payload, headers={"content-type": "application/zip"}
            )
        )
    )

    result = await client.download_attachment("1", tmp_path, "ONE-123", "big.zip")

    assert Path(result["path"]).read_bytes() == payload
    assert result["size_kb"] == 292.97
    assert result["mime_type"] == "application/zip"


async def test_interrupted_download_leaves_no_partial_file(
    client, patch_async_client, tmp_path
):
    class BrokenStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"partial"
            raise httpx.ReadError("connection dropped")

    patch_async_client(
        httpx.MockTransport(lambda _: httpx.Response(200, stream=BrokenStream()))
    )

    result = await client.download_attachment("1", tmp_path, "ONE-123", "file.bin")

    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    assert "connection dropped" in result["error"]["message"]
    assert list((tmp_path / "ONE-123").iterdir()) == []


async def test_download_follows_recorded_redirect_to_media_host(
    client, replay, tmp_path
):
    """Jira answers the content URL with a redirect to its media store."""
    jira = replay("download_attachment")

    result = await client.download_attachment("10007", tmp_path, "ONE-1", "notes.txt")

    assert [str(request.url) for request in jira.requests] == [
        "https://example.atlassian.net/rest/api/3/attachment/content/10007",
        "https://media.example.net/file",
    ]
    assert Path(result["path"]).read_bytes() == b"recorded attachment\n"
    assert result["filename"] == "notes.txt"
    assert result["size_kb"] == 0.02
    assert result["mime_type"] == "text/plain"


async def test_download_of_missing_attachment_is_not_found(client, replay, tmp_path):
    """A missing attachment returns not found and creates no directory."""
    replay("download_attachment_not_found")

    result = await client.download_attachment(
        "99999999", tmp_path, "ONE-1", "notes.txt"
    )

    assert result["error"]["code"] == "ATTACHMENT_NOT_FOUND"
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("directory", [False, True], ids=["read-only", "directory"])
async def test_failed_open_preserves_existing_target(
    client, replay, tmp_path, monkeypatch, directory
):
    replay("download_attachment")
    issue_dir = tmp_path / "ONE-1"
    issue_dir.mkdir()
    (issue_dir / "notes.txt").write_bytes(b"first")
    target = issue_dir / "notes-10007.txt"
    if directory:
        target.mkdir()
    else:
        target.write_bytes(b"original")
        real_open = anyio.Path.open

        async def fail_temp_open(path, mode="r", *args, **kwargs):
            if path.name.endswith(".part"):
                raise PermissionError("read only")
            return await real_open(path, mode, *args, **kwargs)

        monkeypatch.setattr(anyio.Path, "open", fail_temp_open)

    unlink = AsyncMock(side_effect=OSError("cleanup masked the open error"))
    if directory:
        monkeypatch.setattr(anyio.Path, "unlink", unlink)
    result = await client.download_attachment("10007", tmp_path, "ONE-1", "notes.txt")

    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    if directory:
        assert target.is_dir()
        unlink.assert_not_awaited()
    else:
        assert target.read_bytes() == b"original"
        assert result["error"]["message"] == "File write failed: read only"


async def test_download_refuses_symlink_issue_directory(client, replay, tmp_path):
    """A symlink at <output_dir>/<issue_key> is refused instead of followed."""
    replay("download_attachment")
    outside = tmp_path / "outside"
    outside.mkdir()
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "ONE-1").symlink_to(outside)

    result = await client.download_attachment("10007", out_dir, "ONE-1", "notes.txt")

    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    assert list(outside.iterdir()) == []


async def test_interrupted_redownload_preserves_existing_suffixed_file(
    client, patch_async_client, tmp_path
):
    """A mid-stream failure while updating a suffixed copy keeps the previous copy."""

    class BrokenStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"partial"
            raise httpx.ReadError("connection dropped")

    issue_dir = tmp_path / "ONE-1"
    issue_dir.mkdir()
    (issue_dir / "notes.txt").write_bytes(b"first")
    existing = issue_dir / "notes-10007.txt"
    existing.write_bytes(b"previous-good-content")

    patch_async_client(
        httpx.MockTransport(lambda _: httpx.Response(200, stream=BrokenStream()))
    )

    result = await client.download_attachment("10007", tmp_path, "ONE-1", "notes.txt")

    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    assert existing.read_bytes() == b"previous-good-content"
    assert sorted(p.name for p in issue_dir.iterdir()) == [
        "notes-10007.txt",
        "notes.txt",
    ]


async def test_parallel_redownloads_of_same_attachment_do_not_corrupt(
    client, patch_async_client, tmp_path
):
    """Concurrent writes to the same ID-suffixed path do not interleave chunks."""
    issue_dir = tmp_path / "ONE-1"
    issue_dir.mkdir()
    (issue_dir / "log.txt").write_bytes(b"other")

    both_started = anyio.Event()
    started = 0

    class TwoChunkStream(httpx.AsyncByteStream):
        def __init__(self, fill: bytes) -> None:
            self._fill = fill

        async def __aiter__(self):
            nonlocal started
            yield self._fill * 1024
            started += 1
            if started == 2:
                both_started.set()
            await both_started.wait()
            yield self._fill * 1024

    payloads = iter([b"A", b"B"])
    patch_async_client(
        httpx.MockTransport(
            lambda _: httpx.Response(200, stream=TwoChunkStream(next(payloads)))
        )
    )

    results = []

    async def download() -> None:
        results.append(
            await client.download_attachment("111", tmp_path, "ONE-1", "log.txt")
        )

    async with anyio.create_task_group() as group:
        group.start_soon(download)
        group.start_soon(download)

    assert all(r.get("success") is True for r in results)
    saved = (issue_dir / "log-111.txt").read_bytes()
    assert saved in (b"A" * 2048, b"B" * 2048)
    assert sorted(p.name for p in issue_dir.iterdir()) == ["log-111.txt", "log.txt"]


async def test_cancelled_download_removes_partial_file(
    client, replay, tmp_path, monkeypatch
):
    replay("download_attachment")
    write = anyio.AsyncFile.write
    with anyio.CancelScope() as scope:

        async def cancel_after_write(file, chunk):
            await write(file, chunk)
            scope.cancel()
            await anyio.lowlevel.checkpoint()

        monkeypatch.setattr(anyio.AsyncFile, "write", cancel_after_write)
        await client.download_attachment("10007", tmp_path, "ONE-1", "notes.txt")

    assert scope.cancelled_caught
    assert list((tmp_path / "ONE-1").iterdir()) == []
