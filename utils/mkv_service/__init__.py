"""MKV muxing, filename building, track inspection, and CRC32 utilities."""

import json
import os
import subprocess
import zlib
from pathlib import Path
from typing import Any

from utils.file_utils._types import ChannelConfig
from utils.logger import get_logger

logger = get_logger("mkv_service")

SUBTITLE_EXTENSIONS = (".ass", ".srt", ".ssa")
FONT_EXTENSIONS = (".ttf", ".otf", ".ttc")
JAPANESE_LANG_CODES = {"jpn", "ja"}


def build_base_filename(
    cfg: ChannelConfig,
    episode: str = "",
    add_episode: bool = True,
) -> str:
    """Builds the release base filename (without CRC32 or .mkv extension)."""
    ep = str(episode).strip()
    if add_episode and ep:
        base_name = f"[{cfg.group}] {cfg.anime_name} - {ep} "
    else:
        base_name = f"[{cfg.group}] {cfg.anime_name} "

    if cfg.add_source and cfg.source.strip():
        base_name += f"[{cfg.source.strip()}]"
    if cfg.resolution.strip():
        base_name += f"[{cfg.resolution.strip()}]"
    if cfg.add_encoding and cfg.encoding.strip():
        base_name += f"[{cfg.encoding.strip()}]"
    if cfg.add_audio and cfg.audio_codec.strip():
        base_name += f"[{cfg.audio_codec.strip()}]"

    return base_name


def build_preview_filename(
    cfg: ChannelConfig,
    episode: str = "01",
    add_episode: bool = True,
) -> str:
    """Builds a preview release filename including optional [CRC32] and .mkv."""
    name = build_base_filename(cfg, episode=episode, add_episode=add_episode)
    if cfg.add_crc32:
        name += "[CRC32]"
    return f"{name}.mkv"


def get_audio_tracks(video_path: Path) -> list[dict[str, Any]]:
    """Inspects audio tracks in the input video via `mkvmerge -J`."""
    result = subprocess.run(
        ["mkvmerge", "-J", str(video_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(result.stdout)
    audio_tracks: list[dict[str, Any]] = []
    for track in data.get("tracks", []):
        if track.get("type") == "audio":
            props = track.get("properties", {})
            audio_tracks.append(
                {
                    "id": track["id"],
                    "language": props.get("language", "und"),
                    "language_ietf": props.get("language_ietf", ""),
                    "name": props.get("track_name", ""),
                }
            )
    return audio_tracks


def select_japanese_audio_ids(audio_tracks: list[dict[str, Any]]) -> list[str] | None:
    """Selects Japanese audio track IDs; returns None if none exist (keep all audio)."""
    selected = []
    for track in audio_tracks:
        lang = str(track.get("language", "")).strip().lower()
        ietf = str(track.get("language_ietf", "")).strip().lower()
        if lang in JAPANESE_LANG_CODES or ietf == "ja" or ietf.startswith("ja-"):
            selected.append(str(track["id"]))
    return selected if selected else None


def collect_subs(subs_dir: Path, group: str) -> list[dict[str, Any]]:
    """Collects subtitle files (.ass, .srt, .ssa) and assigns Arabic metadata."""
    subs: list[dict[str, Any]] = []
    if not subs_dir.exists():
        return subs

    sub_paths: list[Path] = []
    for root, _, files_list in os.walk(subs_dir):
        for fname in sorted(files_list):
            if fname.lower().endswith(SUBTITLE_EXTENSIONS):
                sub_paths.append(Path(root) / fname)

    sub_paths.sort(key=lambda p: str(p))
    has_default = False
    for path in sub_paths:
        lower = path.name.lower()
        forced = "forced" in lower or "sign" in lower
        is_default = not has_default and not forced
        if is_default:
            has_default = True
        subs.append(
            {
                "path": path,
                "lang": "ara",
                "name": f"[{group}] Arabic",
                "default": is_default,
                "forced": forced,
            }
        )

    if subs and not has_default:
        subs[0]["default"] = True

    return subs


def collect_fonts(fonts_dir: Path) -> list[Path]:
    """Collects font files (.ttf, .otf, .ttc) from fonts_dir."""
    fonts: list[Path] = []
    if not fonts_dir.exists():
        return fonts

    for root, _, files_list in os.walk(fonts_dir):
        for fname in sorted(files_list):
            if fname.lower().endswith(FONT_EXTENSIONS):
                fonts.append(Path(root) / fname)

    fonts.sort(key=lambda p: str(p))
    return fonts


def find_chapters_file(chapters_dir: Path) -> Path | None:
    """Returns the first .xml chapters file in chapters_dir, if any."""
    if not chapters_dir.exists():
        return None
    for root, _, files_list in os.walk(chapters_dir):
        for fname in sorted(files_list):
            if fname.lower().endswith(".xml"):
                return Path(root) / fname
    return None


def build_mkvmerge_command(
    input_video: Path,
    output_file: Path,
    audio_ids: list[str] | None,
    subs: list[dict[str, Any]],
    fonts: list[Path],
    chapters_file: Path | None = None,
) -> list[str]:
    """Builds the mkvmerge command using the default cd-uploader muxing rules."""
    cmd: list[str] = [
        "mkvmerge",
        "-o",
        str(output_file),
        "--no-subtitles",
        "--no-attachments",
    ]

    # Keep chapters by default; only keep Japanese audio if found, else keep all audio tracks
    if audio_ids:
        cmd.extend(["--audio-tracks", ",".join(audio_ids)])

    cmd.append(str(input_video))

    for sub in subs:
        cmd.extend(
            [
                "--language",
                f"0:{sub['lang']}",
                "--track-name",
                f"0:{sub['name']}",
                "--default-track",
                f"0:{'yes' if sub['default'] else 'no'}",
                "--forced-track",
                f"0:{'yes' if sub['forced'] else 'no'}",
                str(sub["path"]),
            ]
        )

    if chapters_file is not None and chapters_file.exists():
        cmd.extend(["--chapters", str(chapters_file)])

    for font in fonts:
        cmd.extend(["--attach-file", str(font)])

    return cmd


def calculate_crc32(filepath: Path, buf_size: int = 1024 * 1024) -> str:
    """Computes an uppercase 8-character hexadecimal CRC32 checksum for filepath."""
    crc = 0
    with open(filepath, "rb") as f:
        while True:
            data = f.read(buf_size)
            if not data:
                break
            crc = zlib.crc32(data, crc)
    return format(crc & 0xFFFFFFFF, "08X")


def mux_video(
    input_video: Path,
    output_dir: Path,
    subs_dir: Path,
    fonts_dir: Path,
    chapters_dir: Path,
    cfg: ChannelConfig,
    episode: str,
    add_episode: bool = True,
) -> tuple[Path, str | None]:
    """Muxes video, Arabic subtitles, fonts, and optional chapters, then computes CRC32."""
    output_dir.mkdir(parents=True, exist_ok=True)
    base_name = build_base_filename(cfg, episode=episode, add_episode=add_episode)
    output_file = output_dir / f"{base_name}.mkv"

    audio_tracks = get_audio_tracks(input_video)
    audio_ids = select_japanese_audio_ids(audio_tracks)
    subs = collect_subs(subs_dir, cfg.group)
    fonts = collect_fonts(fonts_dir)
    chapters_file = find_chapters_file(chapters_dir)

    cmd = build_mkvmerge_command(
        input_video=input_video,
        output_file=output_file,
        audio_ids=audio_ids,
        subs=subs,
        fonts=fonts,
        chapters_file=chapters_file,
    )

    logger.info("Running mkvmerge command: %s", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.stdout:
        logger.info("mkvmerge stdout:\n%s", proc.stdout.strip())
    if proc.returncode not in (0, 1):
        logger.error("mkvmerge stderr:\n%s", proc.stderr.strip())
        raise RuntimeError(f"mkvmerge failed with exit code {proc.returncode}: {proc.stderr.strip()}")

    crc: str | None = None
    if cfg.add_crc32:
        crc = calculate_crc32(output_file)
        final_file = output_dir / f"{base_name}[{crc}].mkv"
        if final_file.exists():
            final_file.unlink()
        output_file.rename(final_file)
        output_file = final_file

    return output_file, crc
