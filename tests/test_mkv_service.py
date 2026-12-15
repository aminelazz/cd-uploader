"""Unit tests for mkv_service filename building, track filtering, and CRC32."""

import tempfile
import unittest
from pathlib import Path

from utils.file_utils._types import ChannelConfig
from utils.mkv_service import (
    build_base_filename,
    build_mkvmerge_command,
    build_preview_filename,
    calculate_crc32,
    collect_subs,
    select_japanese_audio_ids,
)


class TestMkvService(unittest.TestCase):
    """Tests muxing rules, filename formatting, and CRC32."""

    def test_filename_formatting(self):
        cfg = ChannelConfig(
            channel_id="1",
            group="CD",
            anime_name="One Piece",
            source="BD",
            add_source=True,
            resolution="1080p",
            encoding="HEVC",
            add_encoding=True,
            audio_codec="FLAC",
            add_audio=True,
            add_crc32=True,
        )
        self.assertEqual(
            build_base_filename(cfg, episode="05", add_episode=True),
            "[CD] One Piece - 05 [BD][1080p][HEVC][FLAC]",
        )
        self.assertEqual(
            build_preview_filename(cfg, episode="05", add_episode=False),
            "[CD] One Piece [BD][1080p][HEVC][FLAC][CRC32].mkv",
        )

    def test_select_japanese_audio_ids(self):
        tracks_with_jpn = [
            {"id": 1, "language": "eng", "language_ietf": "en"},
            {"id": 2, "language": "jpn", "language_ietf": "ja"},
        ]
        self.assertEqual(select_japanese_audio_ids(tracks_with_jpn), ["2"])

        tracks_without_jpn = [
            {"id": 1, "language": "eng", "language_ietf": "en"},
            {"id": 2, "language": "ara", "language_ietf": "ar"},
        ]
        self.assertIsNone(select_japanese_audio_ids(tracks_without_jpn))

    def test_collect_subs_sets_arabic_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            subs_dir = Path(tmp)
            (subs_dir / "01.ass").write_text("[Script Info]", encoding="utf-8")
            (subs_dir / "02_signs.ass").write_text("[Script Info]", encoding="utf-8")

            subs = collect_subs(subs_dir, group="CD")
            self.assertEqual(len(subs), 2)
            self.assertEqual(subs[0]["lang"], "ara")
            self.assertEqual(subs[0]["name"], "[CD] Arabic")
            self.assertTrue(subs[0]["default"])
            self.assertFalse(subs[0]["forced"])
            self.assertEqual(subs[1]["lang"], "ara")
            self.assertEqual(subs[1]["name"], "[CD] Arabic")
            self.assertTrue(subs[1]["forced"])
            self.assertFalse(subs[1]["default"])

    def test_build_mkvmerge_command(self):
        cmd_with_jpn = build_mkvmerge_command(
            input_video=Path("in.mkv"),
            output_file=Path("out.mkv"),
            audio_ids=["2"],
            subs=[
                {
                    "path": Path("sub.ass"),
                    "lang": "ara",
                    "name": "[CD] Arabic",
                    "default": True,
                    "forced": False,
                }
            ],
            fonts=[Path("font.ttf")],
            chapters_file=None,
        )
        self.assertIn("--no-subtitles", cmd_with_jpn)
        self.assertIn("--no-attachments", cmd_with_jpn)
        self.assertNotIn("--no-chapters", cmd_with_jpn)
        self.assertIn("--audio-tracks", cmd_with_jpn)
        self.assertIn("2", cmd_with_jpn)
        self.assertIn("0:ara", cmd_with_jpn)
        self.assertIn("0:[CD] Arabic", cmd_with_jpn)
        self.assertIn("--attach-file", cmd_with_jpn)

        # When no Japanese tracks exist (audio_ids=None), --audio-tracks must be omitted to keep all
        cmd_no_jpn = build_mkvmerge_command(
            input_video=Path("in.mkv"),
            output_file=Path("out.mkv"),
            audio_ids=None,
            subs=[],
            fonts=[],
        )
        self.assertNotIn("--audio-tracks", cmd_no_jpn)

    def test_calculate_crc32(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "sample.bin"
            f.write_bytes(b"123456789")
            self.assertEqual(calculate_crc32(f), "CBF43926")


if __name__ == "__main__":
    unittest.main()
