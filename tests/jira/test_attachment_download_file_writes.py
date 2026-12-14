"""Tests that failed or concurrent attachment writes leave files intact."""

from unittest.mock import AsyncMock

import anyio
import httpx
import pytest


async def test_download_attachment_write_failure_returns_error(
    client, replay, tmp_path
):
    """Test filesystem errors return DOWNLOAD_FAILED."""
    replay("download_attachment")
    # Occupy the issue directory's path with a file so mkdir fails
    (tmp_path / "ONE-1").write_text("in the way")

    result = await client.download_attachment("10008", tmp_path, "ONE-1", "notes.txt")

    assert result["isError"] is True
    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    assert "File write failed" in result["error"]["message"]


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


@pytest.mark.parametrize("directory", [False, True], ids=["read-only", "directory"])
async def test_failed_open_preserves_existing_target(
    client, replay, tmp_path, monkeypatch, directory
):
    replay("download_attachment")
    issue_dir = tmp_path / "ONE-1"
    issue_dir.mkdir()
    (issue_dir / "notes.txt").write_bytes(b"first")
    target = issue_dir / "notes-10008.txt"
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
    result = await client.download_attachment("10008", tmp_path, "ONE-1", "notes.txt")

    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    if directory:
        assert target.is_dir()
        unlink.assert_not_awaited()
    else:
        assert target.read_bytes() == b"original"
        assert result["error"]["message"] == "File write failed: read only"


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
    existing = issue_dir / "notes-10008.txt"
    existing.write_bytes(b"previous-good-content")

    patch_async_client(
        httpx.MockTransport(lambda _: httpx.Response(200, stream=BrokenStream()))
    )

    result = await client.download_attachment("10008", tmp_path, "ONE-1", "notes.txt")

    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    assert existing.read_bytes() == b"previous-good-content"
    assert sorted(p.name for p in issue_dir.iterdir()) == [
        "notes-10008.txt",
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
        await client.download_attachment("10008", tmp_path, "ONE-1", "notes.txt")

    assert scope.cancelled_caught
    assert list((tmp_path / "ONE-1").iterdir()) == []
