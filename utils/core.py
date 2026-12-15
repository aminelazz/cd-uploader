"""Core bot helpers, permission checks, and upload/muxing pipeline."""

import asyncio
import os
import re
from pathlib import Path
from typing import Any

import aiohttp
import requests
from interactions import Attachment, Embed, Message, SlashContext

from config import APP_ID, DISCORD_TOKEN, DOWNLOAD_DIR, WORK_DIR
from utils import aria2_service, file_utils, mkv_service, upload
from utils.file_utils._types import ChannelConfig
from utils.logger import get_logger

logger = get_logger("core")

_upload_job_lock = asyncio.Lock()


def get_download_status_message(status: aria2_service.DownloadStatus, gid: str) -> str:
    """Generates a status message for an Aria2 download."""
    return (
        f"┏**{status.name}**\n"
        f"┠**GID:** `{gid}`\n"
        f"┠**Status:** {status.status}\n"
        f"┠**Progress:** {status.progress}\n"
        f"┠**Processed:** {status.downloaded_size} of {status.total_size}\n"
        f"┠**Speed:** {status.speed}\n"
        f"┠**ETA:** {status.eta}\n"
        f"┠**Seeders:** {status.seeders}\n"
        f"┖**Total Files:** {status.num_selected_files}"
    )


def get_bot_infos() -> dict[str, Any]:
    """Fetches bot application info from the Discord REST API."""
    url = f"https://discord.com/api/v9/applications/{APP_ID}"
    headers = {"Authorization": f"Bot {DISCORD_TOKEN}"}
    return requests.get(url, headers=headers, timeout=20).json()


def get_commands() -> list[dict[str, Any]]:
    """Fetches registered global slash commands from the Discord REST API."""
    url = f"https://discord.com/api/v9/applications/{APP_ID}/commands"
    headers = {"Authorization": f"Bot {DISCORD_TOKEN}"}
    return requests.get(url, headers=headers, timeout=20).json()


async def is_allowed_channel(ctx: SlashContext) -> bool:
    """Checks if the command is run in an allowed channel."""
    guild_id = str(ctx.guild_id)
    channel_id = str(ctx.channel_id)
    allowed_channels_data = file_utils.load_allowed_channels()
    if allowed_channels_data is None:
        return False

    guild_obj = next(
        (g for g in allowed_channels_data.allowed_channels if g.guild == guild_id),
        None,
    )
    if guild_obj is not None:
        return channel_id in guild_obj.channels
    return False


def get_nyaa_torrent_link(url: str) -> str | None:
    """Converts a nyaa.si/view/<id> URL to a direct .torrent download URL."""
    if "nyaa.si" not in url:
        return None
    match = re.match(r"https?://nyaa\.si/view/(?P<id>\d+)", url.strip())
    if match:
        torrent_id = match.group("id")
        logger.info("Converted nyaa.si view URL to torrent link: %s", url)
        return f"https://nyaa.si/download/{torrent_id}.torrent"
    return None


async def download_discord_attachment(attachment: Attachment, dest_dir: Path) -> Path:
    """Downloads a Discord attachment into dest_dir."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(attachment.filename).name
    target_path = dest_dir / safe_name

    timeout = aiohttp.ClientTimeout(total=120)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(attachment.url) as resp:
            resp.raise_for_status()
            with open(target_path, "wb") as f:
                async for chunk in resp.content.iter_chunked(64 * 1024):
                    f.write(chunk)

    return target_path


async def _track_aria2_download(gid: str, message: Message) -> bool:
    """Polls Aria2 download progress and updates the Discord status message."""
    progress = aria2_service.track_progress(gid)
    while True:
        try:
            status = await asyncio.to_thread(next, progress)
        except StopIteration:
            return True

        if status.status == "error":
            err = status.error or "Unknown Aria2 download error."
            await message.edit(content=f"❌ Download error: `{err}`")
            logger.error("Aria2 download error for GID %s: %s", gid, err)
            return False

        try:
            await message.edit(content=get_download_status_message(status, gid))
        except Exception:
            pass

        if status.status == "complete":
            return True

        await asyncio.sleep(2)


def _find_downloaded_videos(gid: str, download_dir: Path) -> list[Path]:
    """Finds downloaded video files via Aria2 file list with a directory walk fallback."""
    aria_videos = [f.path for f in aria2_service.get_video_files(gid)]
    if aria_videos:
        return aria_videos

    found: list[Path] = []
    if download_dir.exists():
        for root, _, files_list in os.walk(download_dir):
            for fname in sorted(files_list):
                if fname.lower().endswith(aria2_service.VIDEO_EXTENSIONS):
                    found.append(Path(root) / fname)
    found.sort(key=lambda p: str(p))
    return found


def _format_size(num_bytes: int) -> str:
    """Formats byte size into human-readable units."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.2f} GB"


async def run_upload_pipeline(
    ctx: SlashContext,
    channel_cfg: ChannelConfig,
    episode: str,
    video_url: str,
    subs_attachment: Attachment,
    fonts_attachment: Attachment | None = None,
    add_episode: bool = True,
    chapters_attachment: Attachment | None = None,
) -> None:
    """Executes the full download -> extract -> mux -> CRC32 -> Buzzheavier/GDrive pipeline."""
    if _upload_job_lock.locked() or file_utils.load_current_job() is not None:
        await ctx.send(
            "An upload job is already in progress. Please wait for it to finish before starting another one."
        )
        return

    async with _upload_job_lock:
        file_utils.save_current_job(
            user_id=str(ctx.author_id),
            guild_id=str(ctx.guild_id),
            channel_id=str(ctx.channel_id),
            episode=episode,
        )

        download_dir = Path(DOWNLOAD_DIR)
        work_dir = Path(WORK_DIR)
        subs_dir = work_dir / "subs"
        fonts_dir = work_dir / "fonts"
        chapters_dir = work_dir / "chapters"
        output_dir = work_dir / "output"

        status_msg = await ctx.send("⏳ Initializing upload job...")
        try:
            # 1. Check Aria2 RPC connection
            if not await asyncio.to_thread(aria2_service.check_connection):
                await status_msg.edit(content="❌ Error: Unable to connect to Aria2 RPC server.")
                return

            # 2. Prepare clean working directories
            file_utils.clear_directory(download_dir)
            file_utils.clear_directory(work_dir)
            for d in (subs_dir, fonts_dir, chapters_dir, output_dir):
                d.mkdir(parents=True, exist_ok=True)

            # 3. Download & extract Discord attachments (subs, optional fonts, optional chapters)
            await status_msg.edit(content="📥 Downloading & extracting subtitles and fonts...")
            sub_path = await download_discord_attachment(subs_attachment, subs_dir)
            await asyncio.to_thread(
                file_utils.extract_archive,
                sub_path,
                subs_dir,
                mkv_service.SUBTITLE_EXTENSIONS,
            )
            extracted_subs = mkv_service.collect_subs(subs_dir, channel_cfg.group)
            if not extracted_subs:
                await status_msg.edit(
                    content="❌ No valid subtitle files (`.ass`, `.srt`, `.ssa`) were found in the uploaded subtitles."
                )
                return

            if fonts_attachment is not None:
                font_path = await download_discord_attachment(fonts_attachment, fonts_dir)
                await asyncio.to_thread(
                    file_utils.extract_archive,
                    font_path,
                    fonts_dir,
                    mkv_service.FONT_EXTENSIONS,
                )

            if chapters_attachment is not None:
                chap_path = await download_discord_attachment(chapters_attachment, chapters_dir)
                if not chap_path.name.lower().endswith(".xml"):
                    await status_msg.edit(content="❌ Chapters file must be an `.xml` file.")
                    return

            # 4. Download video via Aria2 RPC
            resolved_url = get_nyaa_torrent_link(video_url) or video_url.strip()
            await status_msg.edit(content="⬇️ Starting video download via Aria2...")
            gid = await asyncio.to_thread(aria2_service.add_download, resolved_url, str(download_dir))
            file_utils.save_current_job(
                user_id=str(ctx.author_id),
                guild_id=str(ctx.guild_id),
                channel_id=str(ctx.channel_id),
                episode=episode,
                gid=gid,
            )

            if not await _track_aria2_download(gid, status_msg):
                return

            dl_status = await asyncio.to_thread(aria2_service.get_status, gid)
            if dl_status.followed_by_ids:
                gid = dl_status.followed_by_ids[0]
                file_utils.save_current_job(
                    user_id=str(ctx.author_id),
                    guild_id=str(ctx.guild_id),
                    channel_id=str(ctx.channel_id),
                    episode=episode,
                    gid=gid,
                )
                await status_msg.edit(
                    content=f"Metadata complete. Downloading torrent payload (`{gid}`)..."
                )
                if not await _track_aria2_download(gid, status_msg):
                    return

            await asyncio.to_thread(aria2_service.wait_for_completion, gid)

            # 5. Enforce single-video file rule
            videos = await asyncio.to_thread(_find_downloaded_videos, gid, download_dir)
            if len(videos) == 0:
                await status_msg.edit(
                    content="❌ No video file (`.mkv`, `.mp4`, `.m4v`) found in the download."
                )
                return
            if len(videos) > 1:
                await status_msg.edit(
                    content=(
                        f"❌ Found **{len(videos)}** video files in the download. "
                        "Please provide a single-episode link."
                    )
                )
                return

            input_video = videos[0]
            logger.info("Using single input video: %s", input_video)

            # 6. Mux with mkvmerge & compute optional CRC32
            await status_msg.edit(content=f"🎞️ Muxing `{input_video.name}`...")
            muxed_file, crc32_hex = await asyncio.to_thread(
                mkv_service.mux_video,
                input_video=input_video,
                output_dir=output_dir,
                subs_dir=subs_dir,
                fonts_dir=fonts_dir,
                chapters_dir=chapters_dir,
                cfg=channel_cfg,
                episode=episode,
                add_episode=add_episode,
            )

            # 7. Upload to Buzzheavier and Google Drive
            buzz_res = await upload.upload_to_buzzheavier(
                message=status_msg,
                file_path=muxed_file,
                folder_id=channel_cfg.buzzheavier_folder_id,
            )
            gdrive_res = await upload.upload_to_gdrive(
                message=status_msg,
                file_path=muxed_file,
                gdrive_path=channel_cfg.gdrive_path,
            )

            # 8. Build final summary embed
            any_failed = (not buzz_res.success) or (not gdrive_res.success)
            summary_embed = Embed(
                title="Upload Complete" if not any_failed else "Upload Finished with Warnings",
                color="#2ECC71" if not any_failed else "#E67E22",
            )
            summary_embed.add_field(name="File", value=f"`{muxed_file.name}`", inline=False)
            summary_embed.add_field(
                name="Size", value=_format_size(muxed_file.stat().st_size), inline=True
            )
            summary_embed.add_field(
                name="CRC32", value=f"`{crc32_hex}`" if crc32_hex else "Disabled", inline=True
            )

            if buzz_res.skipped:
                buzz_val = "Skipped (no folder ID configured)"
            elif buzz_res.success:
                buzz_val = buzz_res.file_url or "Uploaded"
            else:
                buzz_val = f"❌ {buzz_res.error_message}"

            if gdrive_res.skipped:
                gdrive_val = "Skipped (no Google Drive path configured)"
            elif gdrive_res.success:
                gdrive_val = gdrive_res.file_url or "Uploaded"
            else:
                gdrive_val = f"❌ {gdrive_res.error_message}"

            summary_embed.add_field(name="Buzzheavier", value=buzz_val, inline=False)
            summary_embed.add_field(name="Google Drive", value=gdrive_val, inline=False)

            await status_msg.edit(content=ctx.author.mention, embeds=[summary_embed])

        except Exception as exc:
            logger.exception("Upload pipeline failed: %s", exc)
            try:
                await status_msg.edit(content=f"❌ Upload pipeline failed: `{exc}`")
            except Exception:
                await ctx.send(f"❌ Upload pipeline failed: `{exc}`")
        finally:
            try:
                await asyncio.to_thread(aria2_service.remove_all_downloads, True)
            except Exception as exc:
                logger.warning("Failed to clear Aria2 downloads during cleanup: %s", exc)
            file_utils.clear_directory(download_dir)
            file_utils.clear_directory(work_dir)
            file_utils.clear_current_job()
