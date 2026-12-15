"""Unit tests for archive extraction, nyaa URL parsing, and rclone/upload skipping."""

import asyncio
import tempfile
import unittest
import zipfile
from pathlib import Path

from utils.core import get_nyaa_torrent_link
from utils.file_utils import extract_archive
from utils.upload import resolve_rclone_remote, upload_to_buzzheavier, upload_to_gdrive


class TestUploadUtils(unittest.TestCase):
    """Tests archive extraction, nyaa links, rclone remote detection, and skip logic."""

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


if __name__ == "__main__":
    unittest.main()
