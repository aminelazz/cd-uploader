"""File utilities module for persistence, archive extraction, and cleanup."""

import json
import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any

from config import (
    ALLOWED_CHANNELS_FILE,
    CONFIG_FILE,
    CURRENT_JOB_FILE,
    DOWNLOAD_DIR,
    TEMP_DIR,
    WORK_DIR,
)
from utils.logger import get_logger
from ._types import (
    AllowedChannelsType,
    AllowedChannelsTypeDict,
    ChannelConfig,
    CurrentJobObject,
    CurrentJobObjectDict,
    GuildConfigEntry,
    GuildObject,
)

logger = get_logger("file_utils")

VALID_ENCODINGS = ("AVC", "HEVC", "AV1")
RESOLUTION_REGEX = re.compile(r"^\d{3,4}p$")


def clear_directory(path: Path) -> None:
    """Clears all files and subdirectories in the specified directory."""
    if path.exists() and path.is_dir():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def clear_temp(path: Path = Path(TEMP_DIR)) -> None:
    """Clears the temporary directory."""
    clear_directory(path)


def clear_download_dir(path: Path = Path(DOWNLOAD_DIR)) -> None:
    """Clears the download directory."""
    clear_directory(path)


def clear_work_dir(path: Path = Path(WORK_DIR)) -> None:
    """Clears the mux work directory."""
    clear_directory(path)


#region ---- Allowed Channels ----
def load_allowed_channels(
    file_path: Path = Path(ALLOWED_CHANNELS_FILE),
) -> AllowedChannelsType | None:
    """Loads allowed channel IDs from JSON."""
    try:
        if not file_path.exists():
            return None
        with open(file_path, "r", encoding="utf-8") as f:
            data: AllowedChannelsTypeDict = json.load(f)
        return AllowedChannelsType.from_dict(data)
    except (json.JSONDecodeError, TypeError, OSError):
        return None


def save_allowed_channels(
    guild_id: str,
    channel_id: str,
    file_path: Path = Path(ALLOWED_CHANNELS_FILE),
) -> None:
    """Adds a channel ID to the allowed channels JSON file."""
    data = load_allowed_channels(file_path)
    if data is None:
        data = AllowedChannelsType(allowed_channels=[])

    guild = next((g for g in data.allowed_channels if g.guild == guild_id), None)
    if guild is None:
        guild = GuildObject(guild=guild_id, channels=[channel_id])
        data.allowed_channels.append(guild)
    elif channel_id not in guild.channels:
        guild.channels.append(channel_id)

    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data.to_dict(), f, ensure_ascii=False, indent=4)


def remove_allowed_channel(
    guild_id: str,
    channel_id: str,
    file_path: Path = Path(ALLOWED_CHANNELS_FILE),
) -> None:
    """Removes a channel ID from the allowed channels JSON file."""
    data = load_allowed_channels(file_path)
    if data is None:
        return

    guild = next((g for g in data.allowed_channels if g.guild == guild_id), None)
    if guild is not None:
        if channel_id in guild.channels:
            guild.channels.remove(channel_id)
        if not guild.channels:
            data.allowed_channels.remove(guild)

        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data.to_dict(), f, ensure_ascii=False, indent=4)
#endregion ---- Allowed Channels ----


#region ---- Channel Config (config.json) ----
def load_all_configs(file_path: Path = Path(CONFIG_FILE)) -> list[GuildConfigEntry]:
    """Loads all guild/channel configurations from config.json."""
    if not file_path.exists():
        return []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, list):
            return []
        return [GuildConfigEntry.from_dict(item) for item in raw if isinstance(item, dict)]
    except (json.JSONDecodeError, TypeError, OSError) as exc:
        logger.error("Failed to load config file %s: %s", file_path, exc)
        return []


def get_guild_configs(
    guild_id: str,
    file_path: Path = Path(CONFIG_FILE),
) -> list[ChannelConfig]:
    """Retrieves all channel configurations for a specific guild."""
    entries = load_all_configs(file_path)
    guild_entry = next((g for g in entries if g.guild_id == str(guild_id)), None)
    if guild_entry is None:
        return []
    return list(guild_entry.settings)


def get_channel_config(
    guild_id: str,
    channel_id: str,
    file_path: Path = Path(CONFIG_FILE),
) -> ChannelConfig | None:
    """Retrieves the configuration for a specific guild and channel."""
    entries = load_all_configs(file_path)
    guild_entry = next((g for g in entries if g.guild_id == str(guild_id)), None)
    if guild_entry is None:
        return None
    return next((c for c in guild_entry.settings if c.channel_id == str(channel_id)), None)


def save_channel_config(
    guild_id: str,
    channel_config: ChannelConfig,
    file_path: Path = Path(CONFIG_FILE),
) -> None:
    """Inserts or updates a channel configuration in config.json."""
    entries = load_all_configs(file_path)
    guild_id = str(guild_id)
    channel_id = str(channel_config.channel_id)

    guild_entry = next((g for g in entries if g.guild_id == guild_id), None)
    if guild_entry is None:
        entries.append(GuildConfigEntry(guild_id=guild_id, settings=[channel_config]))
    else:
        updated_settings: list[ChannelConfig] = []
        replaced = False
        for existing in guild_entry.settings:
            if existing.channel_id == channel_id:
                updated_settings.append(channel_config)
                replaced = True
            else:
                updated_settings.append(existing)
        if not replaced:
            updated_settings.append(channel_config)
        guild_idx = entries.index(guild_entry)
        entries[guild_idx] = GuildConfigEntry(guild_id=guild_id, settings=updated_settings)

    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump([entry.to_dict() for entry in entries], f, ensure_ascii=False, indent=4)


def remove_channel_config(
    guild_id: str,
    channel_id: str,
    file_path: Path = Path(CONFIG_FILE),
) -> bool:
    """Removes a channel configuration from config.json.

    Returns:
        True if a configuration was found and removed, False otherwise.
    """
    entries = load_all_configs(file_path)
    guild_id = str(guild_id)
    channel_id = str(channel_id)

    guild_entry = next((g for g in entries if g.guild_id == guild_id), None)
    if guild_entry is None:
        return False

    remaining = [c for c in guild_entry.settings if c.channel_id != channel_id]
    if len(remaining) == len(guild_entry.settings):
        return False

    guild_idx = entries.index(guild_entry)
    if remaining:
        entries[guild_idx] = GuildConfigEntry(guild_id=guild_id, settings=remaining)
    else:
        entries.pop(guild_idx)

    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump([entry.to_dict() for entry in entries], f, ensure_ascii=False, indent=4)
    return True


def validate_channel_config(data: dict[str, Any]) -> tuple[bool, list[str], dict[str, Any]]:
    """Validates and normalizes channel configuration fields.

    Returns:
        Tuple of (is_valid, error_messages, normalized_data).
    """
    errors: list[str] = []

    group = str(data.get("group", "")).strip()
    anime_name = str(data.get("anime_name", "")).strip()
    source = str(data.get("source", "")).strip()
    add_source = bool(data.get("add_source", False))
    resolution = str(data.get("resolution", "")).strip()
    encoding = str(data.get("encoding", "")).strip().upper() or "HEVC"
    add_encoding = bool(data.get("add_encoding", True))
    audio_codec = str(data.get("audio_codec", "")).strip() or "AAC"
    add_audio = bool(data.get("add_audio", False))
    add_crc32 = bool(data.get("add_crc32", True))
    buzzheavier_folder_id = str(data.get("buzzheavier_folder_id", "")).strip()
    gdrive_path = str(data.get("gdrive_path", "")).strip().strip("/")

    if not group:
        errors.append("`Group` cannot be empty.")
    if not anime_name:
        errors.append("`Anime Name` cannot be empty.")
    if not RESOLUTION_REGEX.match(resolution):
        errors.append(
            "`Resolution` must contain 3 to 4 digits followed by lowercase `p` (e.g. `720p`, `1080p`, `2160p`)."
        )
    if encoding not in VALID_ENCODINGS:
        errors.append("`Encoding` must be one of: `AVC`, `HEVC`, `AV1`.")
    if add_source and not source:
        errors.append("`Source` cannot be empty when `Add Source` is enabled (e.g. `BD`, `DVD`, `WEB-DL`).")
    if add_audio and not audio_codec:
        errors.append("`Audio Codec` cannot be empty when `Add Audio` is enabled (e.g. `AAC`, `FLAC`, `OPUS`).")

    normalized: dict[str, Any] = {
        "group": group,
        "anime_name": anime_name,
        "source": source,
        "add_source": add_source,
        "resolution": resolution,
        "encoding": encoding,
        "add_encoding": add_encoding,
        "audio_codec": audio_codec,
        "add_audio": add_audio,
        "add_crc32": add_crc32,
        "buzzheavier_folder_id": buzzheavier_folder_id,
        "gdrive_path": gdrive_path,
    }
    return len(errors) == 0, errors, normalized
#endregion ---- Channel Config (config.json) ----


#region ---- Current Job Lock ----
def save_current_job(
    user_id: str = "",
    guild_id: str = "",
    channel_id: str = "",
    episode: str = "",
    gid: str = "",
    file_path: Path = Path(CURRENT_JOB_FILE),
) -> None:
    """Persists active upload job metadata."""
    job = CurrentJobObject(
        user_id=str(user_id),
        guild_id=str(guild_id),
        channel_id=str(channel_id),
        episode=str(episode),
        gid=str(gid),
    )
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(job.to_dict(), f, ensure_ascii=False, indent=4)


def load_current_job(file_path: Path = Path(CURRENT_JOB_FILE)) -> CurrentJobObject | None:
    """Loads the active upload job if one exists."""
    if not file_path.exists():
        return None
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data: CurrentJobObjectDict = json.load(f)
        return CurrentJobObject.from_dict(data)
    except (json.JSONDecodeError, TypeError, OSError):
        return None


def clear_current_job(file_path: Path = Path(CURRENT_JOB_FILE)) -> None:
    """Removes the active job lock file."""
    if file_path.exists():
        os.remove(file_path)
#endregion ---- Current Job Lock ----


#region ---- Archive Extraction ----
def _safe_extract_zip(filepath: Path, dest_dir: Path) -> None:
    """Safely extracts a zip archive into dest_dir preventing path traversal."""
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(filepath, "r") as zf:
        for member in zf.infolist():
            target_path = (dest_resolved / member.filename).resolve()
            if not str(target_path).startswith(str(dest_resolved) + os.sep) and target_path != dest_resolved:
                raise ValueError(f"Unsafe zip member path detected: {member.filename}")
        zf.extractall(dest_resolved)


def _find_7z_binary() -> str | None:
    """Locates a 7-Zip CLI binary."""
    return shutil.which("7z") or shutil.which("7zz") or shutil.which("7za")


def extract_archive(
    filepath: Path,
    dest_dir: Path,
    allowed_exts: tuple[str, ...] = (),
) -> None:
    """Extracts .zip, .7z, or .rar archives into dest_dir and removes the archive."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    lower_name = filepath.name.lower()

    if lower_name.endswith(".zip"):
        _safe_extract_zip(filepath, dest_dir)
        filepath.unlink(missing_ok=True)
    elif lower_name.endswith(".7z"):
        seven_zip = _find_7z_binary()
        if not seven_zip:
            raise RuntimeError("7-Zip binary (`7z`/`7zz`) is not installed.")
        subprocess.run([seven_zip, "x", str(filepath), f"-o{dest_dir}", "-y"], check=True)
        filepath.unlink(missing_ok=True)
    elif lower_name.endswith(".rar"):
        unrar_bin = shutil.which("unrar")
        seven_zip = _find_7z_binary()
        if unrar_bin:
            subprocess.run([unrar_bin, "x", "-o+", str(filepath), str(dest_dir)], check=True)
        elif seven_zip:
            subprocess.run([seven_zip, "x", str(filepath), f"-o{dest_dir}", "-y"], check=True)
        else:
            raise RuntimeError("Neither `unrar` nor `7z` is installed to extract .rar archives.")
        filepath.unlink(missing_ok=True)
    elif allowed_exts and not lower_name.endswith(allowed_exts):
        logger.warning("Unsupported file type removed: %s", filepath.name)
        filepath.unlink(missing_ok=True)
#endregion ---- Archive Extraction ----


#region ---- Logs ----
def read_log_file(log_file_path: Path, max_bytes: int | None = None) -> str | None:
    """Reads a log file, optionally returning only the trailing max_bytes."""
    if not log_file_path.exists():
        return None

    if max_bytes is not None:
        with open(log_file_path, "rb") as f:
            f.seek(0, os.SEEK_END)
            file_size = f.tell()
            f.seek(max(0, file_size - max_bytes))
            return f.read().decode("utf-8", errors="replace")

    with open(log_file_path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()
#endregion ---- Logs ----
