"""Unit tests for archive extraction, nyaa URL parsing, and rclone/upload skipping."""

import asyncio
import io
import socket
import ssl
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from requests.exceptions import SSLError

from utils.core import get_nyaa_torrent_link
from utils.file_utils import extract_archive, read_log_file
from utils.upload import (
    UploadProgress,
    _BuzzheavierHTTPAdapter,
    _ProgressFile,
    resolve_rclone_remote,
    upload_to_buzzheavier,
    upload_to_gdrive,
)


class TestUploadUtils(unittest.TestCase):
    """Tests archive extraction, nyaa links, rclone remote detection, and Buzzheavier resilience."""

    def test_nyaa_torrent_link(self):
        self.assertEqual(
            get_nyaa_torrent_link("https://nyaa.si/view/2179172"),
            "https://nyaa.si/download/2179172.torrent",
        )
        self.assertIsNone(get_nyaa_torrent_link("https://example.com/video.mkv"))

    def test_extract_zip_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "subs"
            dest.mkdir()
            zip_path = dest / "subs.zip"
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("ep01.ass", "[Script Info]\n")

            extract_archive(zip_path, dest, allowed_exts=(".ass", ".srt", ".ssa"))
            self.assertFalse(zip_path.exists())
            self.assertTrue((dest / "ep01.ass").exists())

    def test_resolve_rclone_remote(self):
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "rclone.conf"
            conf.write_text("[mydrive]\ntype = drive\n", encoding="utf-8")

            self.assertEqual(resolve_rclone_remote(conf, env_remote=""), "mydrive")
            self.assertEqual(resolve_rclone_remote(conf, env_remote="custom:"), "custom")

    def test_empty_destinations_skip_cleanly(self):
        async def _run():
            res_bh = await upload_to_buzzheavier(None, Path("nonexistent.mkv"), folder_id="  ")
            res_gd = await upload_to_gdrive(None, Path("nonexistent.mkv"), gdrive_path=" ")
            return res_bh, res_gd

        res_bh, res_gd = asyncio.run(_run())
        self.assertTrue(res_bh.success and res_bh.skipped)
        self.assertTrue(res_gd.success and res_gd.skipped)

    def test_buzzheavier_adapter_ssl_and_keepalive(self):
        adapter = _BuzzheavierHTTPAdapter()
        pool = adapter.poolmanager
        ctx = pool.connection_pool_kw.get("ssl_context")
        self.assertIsInstance(ctx, ssl.SSLContext)
        expected_flag = getattr(ssl, "OP_IGNORE_UNEXPECTED_EOF", 0)
        if expected_flag:
            self.assertTrue(ctx.options & expected_flag)
        sock_opts = pool.connection_pool_kw.get("socket_options", [])
        self.assertIn((socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1), sock_opts)

    def test_progress_file_len_and_read(self):
        payload = b"hello world!"
        progress = UploadProgress(Path("ep.mkv"), len(payload))
        try:
            pf = _ProgressFile(io.BytesIO(payload), len(payload), progress)
            self.assertEqual(len(pf), len(payload))
            self.assertEqual(pf.read(5), b"hello")
            self.assertEqual(progress.uploaded_size, 5)
            self.assertEqual(pf.read(), b" world!")
            self.assertEqual(progress.uploaded_size, len(payload))
            self.assertAlmostEqual(progress.percentage, 100.0)
        finally:
            progress.close()

    def test_buzzheavier_retries_on_ssl_eof_then_succeeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "ep.mkv"
            sample.write_bytes(b"video-bytes")
            msg = MagicMock()
            msg.edit = AsyncMock()

            ok_resp = MagicMock()
            ok_resp.json.return_value = {"code": 201, "data": {"id": "abc123"}}
            ok_resp.text = '{"code":201,"data":{"id":"abc123"}}'

            with (
                patch(
                    "utils.upload._perform_buzzheavier_put",
                    side_effect=[SSLError("EOF occurred in violation of protocol"), ok_resp],
                ) as mock_put,
                patch("utils.upload.asyncio.sleep", new=AsyncMock()),
            ):
                res = asyncio.run(
                    upload_to_buzzheavier(msg, sample, folder_id="folder1", token="tok")
                )

            self.assertTrue(res.success)
            self.assertEqual(res.file_url, "https://buzzheavier.com/abc123")
            self.assertEqual(mock_put.call_count, 2)

    def test_buzzheavier_reports_missing_token_hint_after_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "ep.mkv"
            sample.write_bytes(b"video-bytes")
            msg = MagicMock()
            msg.edit = AsyncMock()

            with (
                patch(
                    "utils.upload._perform_buzzheavier_put",
                    side_effect=SSLError("EOF occurred in violation of protocol"),
                ) as mock_put,
                patch("utils.upload.asyncio.sleep", new=AsyncMock()),
            ):
                res = asyncio.run(
                    upload_to_buzzheavier(msg, sample, folder_id="folder1", token="")
                )

            self.assertFalse(res.success)
            self.assertEqual(mock_put.call_count, 3)
            self.assertIn("BUZZHEAVIER_TOKEN is empty", res.error_message or "")

    def test_read_log_file_full_and_truncated(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.log"
            self.assertIsNone(read_log_file(missing))

            log_path = Path(tmp) / "bot.log"
            log_path.write_text("0123456789ABCDEF", encoding="utf-8")
            self.assertEqual(read_log_file(log_path), "0123456789ABCDEF")
            self.assertEqual(read_log_file(log_path, max_bytes=6), "ABCDEF")


if __name__ == "__main__":
    unittest.main()
