"""Unit tests for config.json persistence and validation."""

import json
import tempfile
import unittest
from pathlib import Path

from utils.file_utils import (
    get_channel_config,
    get_guild_configs,
    load_all_configs,
    remove_channel_config,
    save_channel_config,
    validate_channel_config,
)
from utils.file_utils._types import ChannelConfig


class TestConfigStore(unittest.TestCase):
    """Tests config.json structure, CRUD operations, and validation rules."""

    def test_save_and_load_array_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "data" / "config.json"

            ch1 = ChannelConfig(
                channel_id="111",
                group="CD",
                anime_name="One Piece",
                source="BD",
                add_source=True,
                resolution="1080p",
                encoding="HEVC",
                add_encoding=True,
                audio_codec="AAC",
                add_audio=False,
                add_crc32=True,
                buzzheavier_folder_id="bh123",
                gdrive_path="Anime/One Piece",
            )
            ch2 = ChannelConfig(
                channel_id="222",
                group="CD",
                anime_name="Bleach",
                resolution="720p",
            )
            save_channel_config("guildA", ch1, file_path=cfg_path)
            save_channel_config("guildA", ch2, file_path=cfg_path)
            save_channel_config(
                "guildB",
                ChannelConfig(channel_id="333", group="Sub", anime_name="Naruto", resolution="1080p"),
                file_path=cfg_path,
            )

            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertIsInstance(raw, list)
            self.assertEqual(len(raw), 2)
            self.assertEqual(raw[0]["guild_id"], "guildA")
            self.assertEqual(len(raw[0]["settings"]), 2)
            self.assertEqual(raw[0]["settings"][0]["channel_id"], "111")

            loaded = get_channel_config("guildA", "111", file_path=cfg_path)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.anime_name, "One Piece")
            self.assertTrue(loaded.add_source)

            # Update existing channel in place
            ch1_updated = ChannelConfig.from_dict({**ch1.to_dict(), "anime_name": "One Piece Film"})
            save_channel_config("guildA", ch1_updated, file_path=cfg_path)
            entries = load_all_configs(file_path=cfg_path)
            self.assertEqual(len(entries[0].settings), 2)
            self.assertEqual(get_channel_config("guildA", "111", file_path=cfg_path).anime_name, "One Piece Film")

    def test_validate_channel_config_rules(self):
        # Valid config with defaults
        ok, errs, norm = validate_channel_config(
            {
                "group": "Celestial Dragons",
                "anime_name": "One Piece",
                "resolution": "1080p",
                "encoding": "",
                "audio_codec": "",
                "gdrive_path": "/Anime/One Piece/",
            }
        )
        self.assertTrue(ok, errs)
        self.assertEqual(norm["encoding"], "HEVC")
        self.assertEqual(norm["audio_codec"], "AAC")
        self.assertEqual(norm["gdrive_path"], "Anime/One Piece")

        # Resolution validation (3-4 digits + lowercase p)
        for bad_res in ("72p", "10800p", "1080P", "1080", "abcdp"):
            ok, errs, _ = validate_channel_config(
                {"group": "CD", "anime_name": "Test", "resolution": bad_res}
            )
            self.assertFalse(ok, f"Expected {bad_res} to fail")

        for good_res in ("480p", "720p", "1080p", "2160p"):
            ok, errs, _ = validate_channel_config(
                {"group": "CD", "anime_name": "Test", "resolution": good_res}
            )
            self.assertTrue(ok, f"Expected {good_res} to pass: {errs}")

        # Encoding validation
        for enc in ("avc", "HEVC", "Av1"):
            ok, errs, norm = validate_channel_config(
                {"group": "CD", "anime_name": "Test", "resolution": "1080p", "encoding": enc}
            )
            self.assertTrue(ok, errs)
            self.assertEqual(norm["encoding"], enc.upper())

        ok, _, _ = validate_channel_config(
            {"group": "CD", "anime_name": "Test", "resolution": "1080p", "encoding": "VP9"}
        )
        self.assertFalse(ok)

        # Conditional source/audio checks
        ok, _, _ = validate_channel_config(
            {"group": "CD", "anime_name": "Test", "resolution": "1080p", "add_source": True, "source": ""}
        )
        self.assertFalse(ok)

    def test_remove_channel_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "data" / "config.json"

            self.assertFalse(remove_channel_config("guildA", "111", file_path=cfg_path))

            save_channel_config(
                "guildA",
                ChannelConfig(channel_id="111", group="CD", anime_name="A", resolution="1080p"),
                file_path=cfg_path,
            )
            save_channel_config(
                "guildA",
                ChannelConfig(channel_id="222", group="CD", anime_name="B", resolution="720p"),
                file_path=cfg_path,
            )

            self.assertFalse(remove_channel_config("guildA", "999", file_path=cfg_path))
            self.assertTrue(remove_channel_config("guildA", "111", file_path=cfg_path))
            self.assertIsNone(get_channel_config("guildA", "111", file_path=cfg_path))
            self.assertIsNotNone(get_channel_config("guildA", "222", file_path=cfg_path))

            # Removing last channel cleans up the guild entry
            self.assertTrue(remove_channel_config("guildA", "222", file_path=cfg_path))
            self.assertEqual(load_all_configs(file_path=cfg_path), [])

    def test_get_guild_configs(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "data" / "config.json"

            self.assertEqual(get_guild_configs("guildA", file_path=cfg_path), [])

            save_channel_config(
                "guildA",
                ChannelConfig(channel_id="111", group="CD", anime_name="A", resolution="1080p"),
                file_path=cfg_path,
            )
            save_channel_config(
                "guildA",
                ChannelConfig(channel_id="222", group="CD", anime_name="B", resolution="720p"),
                file_path=cfg_path,
            )
            save_channel_config(
                "guildB",
                ChannelConfig(channel_id="333", group="Sub", anime_name="C", resolution="1080p"),
                file_path=cfg_path,
            )

            guild_a_cfgs = get_guild_configs("guildA", file_path=cfg_path)
            self.assertEqual([c.channel_id for c in guild_a_cfgs], ["111", "222"])
            self.assertEqual(get_guild_configs("missing", file_path=cfg_path), [])


if __name__ == "__main__":
    unittest.main()
