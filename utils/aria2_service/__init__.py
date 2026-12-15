"""Aria2 service module for managing downloads via Aria2 RPC."""

import json
import os
import time
from pathlib import Path
from typing import Iterator

import aria2p
import requests

from config import ARIA2_RPC_HOST, ARIA2_RPC_PORT, ARIA2_RPC_SECRET, DOWNLOAD_DIR
from utils.logger import get_logger
from ._types import DownloadStatus, Files

logger = get_logger("aria2_service")

VIDEO_EXTENSIONS = (".mkv", ".mp4", ".m4v")

client = aria2p.Client(
    host=ARIA2_RPC_HOST,
    port=int(ARIA2_RPC_PORT),
    secret=ARIA2_RPC_SECRET,
)
api = aria2p.API(client)


def check_connection() -> bool:
    """Checks the connection to the Aria2 RPC server."""
    try:
        jsonreq = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": "cd-uploader",
                "method": "aria2.getVersion",
                "params": [f"token:{ARIA2_RPC_SECRET}"],
            }
        )
        resp = requests.post(
            f"{ARIA2_RPC_HOST}:{ARIA2_RPC_PORT}/jsonrpc",
            data=jsonreq,
            timeout=20,
        )
        if resp.status_code != 200:
            logger.error("Failed to connect to Aria2 RPC server: HTTP %d", resp.status_code)
            return False
        logger.info("Successfully connected to Aria2 RPC server.")
        return True
    except Exception as exc:
        logger.error("Failed to connect to Aria2 RPC server: %s", exc)
        return False


def add_download(url: str, download_dir: str = DOWNLOAD_DIR) -> str:
    """Adds a magnet, torrent, or direct download URL to Aria2."""
    os.makedirs(Path(download_dir), exist_ok=True)
    if url.startswith("magnet:"):
        download = api.add_magnet(url, options={"dir": download_dir})
    else:
        download = api.add_uris(uris=[url], options={"dir": download_dir})
    return download.gid


def get_status(gid: str) -> DownloadStatus:
    """Retrieves the status of a download by its GID."""
    task = api.get_download(gid)
    return DownloadStatus(
        name=task.name,
        status=task.status,
        progress=task.progress_string(),
        dir=task.dir,
        followed_by_ids=task.followed_by_ids,
        speed=task.download_speed_string(human_readable=True),
        seeders=str(task.num_seeders) if task.is_torrent else "N/A",
        num_selected_files=len([f for f in task.files if f.selected]),
        num_total_files=len(task.files),
        downloaded_size=task.completed_length_string(human_readable=True),
        total_size=task.total_length_string(human_readable=True),
        total_size_bytes=task.total_length,
        eta=task.eta_string(),
        error=task.error_message,
        is_complete=task.is_complete,
        files=[
            Files(
                idx=f.index,
                path=f.path,
                size=f.length_string(human_readable=True),
            )
            for f in task.files
        ],
    )


def get_video_files(gid: str) -> list[Files]:
    """Retrieves selected, fully downloaded video files (.mkv, .mp4, .m4v) for a GID."""
    try:
        task = api.get_download(gid)
        video_list: list[Files] = [
            Files(
                idx=file.index,
                path=file.path,
                size=file.length_string(human_readable=True),
            )
            for file in task.files
            if file.selected
            and file.path.is_file()
            and file.path.suffix.lower() in VIDEO_EXTENSIONS
        ]
        video_list.sort(key=lambda f: str(f.path))
        return video_list
    except Exception as exc:
        logger.error("Error retrieving video files for GID %s: %s", gid, exc)
        return []


def track_progress(gid: str) -> Iterator[DownloadStatus]:
    """Yields DownloadStatus snapshots until completion."""
    download = get_status(gid)
    while not download.is_complete:
        download = get_status(gid)
        yield download


def wait_for_completion(gid: str) -> Path:
    """Waits for a download to complete and returns the download directory."""
    download = api.get_download(gid)
    while not download.is_complete:
        time.sleep(0.5)
        download = api.get_download(gid)
    return download.dir


def remove_download(gid: str, force: bool = False) -> bool:
    """Removes a download by its GID."""
    download = api.get_download(gid)
    return download.remove(force=force)


def remove_all_downloads(force: bool = False) -> bool:
    """Removes all downloads from Aria2."""
    downloads = api.get_downloads()
    all_removed = True
    for download in downloads:
        if not download.remove(force=force):
            all_removed = False
    if downloads:
        time.sleep(1)
    return all_removed
