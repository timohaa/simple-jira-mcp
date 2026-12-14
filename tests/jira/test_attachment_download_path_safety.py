"""Tests that attachment downloads stay inside the issue directory.

Covers filename sanitising, symlinks and same-named attachments.
"""

from pathlib import Path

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
        "10008", tmp_path, "ONE-1", filename=filename
    )

    assert str(jira.requests[0].url).endswith("/rest/api/3/attachment/content/10008")
    assert result["success"] is True
    assert Path(result["path"]) == tmp_path / "ONE-1" / saved_as
    assert Path(result["path"]).read_bytes() == b"recorded attachment\n"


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

    result = await client.download_attachment("10008", tmp_path, "ONE-1", "notes.txt")

    assert not outside.exists()
    assert Path(result["path"]) == issue_dir / "notes-10008.txt"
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
    link = issue_dir / "notes-10008.txt"
    link.symlink_to(outside)

    result = await client.download_attachment("10008", tmp_path, "ONE-1", "notes.txt")

    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    assert outside.read_bytes() == b"keep me"
    assert link.is_symlink()


async def test_download_refuses_symlink_issue_directory(client, replay, tmp_path):
    """A symlink at <output_dir>/<issue_key> is refused instead of followed."""
    replay("download_attachment")
    outside = tmp_path / "outside"
    outside.mkdir()
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "ONE-1").symlink_to(outside)

    result = await client.download_attachment("10008", out_dir, "ONE-1", "notes.txt")

    assert result["error"]["code"] == "DOWNLOAD_FAILED"
    assert list(outside.iterdir()) == []
