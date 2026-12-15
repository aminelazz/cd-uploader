"""Upload utilities for Buzzheavier (requests) and Google Drive (rclone)."""

import asyncio
import configparser
import io
import time
from pathlib import Path
from typing import BinaryIO, cast
from urllib.parse import quote

import requests
from interactions import Message
from requests.exceptions import (
    ConnectionError as ReqConnectionError,
    HTTPError,
    InvalidURL,
    MissingSchema,
    RequestException,
    Timeout,
)
from tqdm.auto import tqdm
from tqdm.utils import CallbackIOWrapper

from config import BUZZHEAVIER_TOKEN, BUZZHEAVIER_URL, RCLONE_CONF_PATH, RCLONE_REMOTE
from utils.logger import get_logger
from ._types import BuzzheavierUploadResult, BuzzheavierUploadResultDict, UploadResult

logger = get_logger("upload")


class UploadProgress:
    """Tracks streaming upload progress with an in-memory tqdm instance."""

    def __init__(self, file_path: Path, total_size: int) -> None:
        self.file_path = file_path
        self.file_name = file_path.name
        self.total_size = total_size
        self._null_buffer = io.StringIO()
        self.progress_bar = tqdm(
            total=total_size,
            file=self._null_buffer,
            unit="B",
            unit_scale=True,
            unit_divisor=1024,
            ascii=False,
            desc=f"Uploading {self.file_name}",
        )

    def update(self, bytes_uploaded: int) -> None:
        """Advances the progress bar."""
        self.progress_bar.update(bytes_uploaded)

    @property
    def uploaded_size(self) -> int:
        return int(self.progress_bar.n)

    @property
    def speed(self) -> float:
        return float(self.progress_bar.format_dict.get("rate") or 0.0)

    @property
    def percentage(self) -> float:
        if self.total_size <= 0:
            return 0.0
        return min(100.0, (self.uploaded_size / self.total_size) * 100.0)

    @property
    def eta_formatted(self) -> str:
        rate = self.speed
        if rate > 0 and self.total_size > 0:
            remaining = max(0.0, (self.total_size - self.uploaded_size) / rate)
            return tqdm.format_interval(remaining)
        return "00:00"

    def format_status(self) -> str:
        """Formats current progress for Discord status messages."""
        uploaded_str = tqdm.format_sizeof(self.uploaded_size, suffix="B", divisor=1024)
        total_str = tqdm.format_sizeof(self.total_size, suffix="B", divisor=1024)
        speed_str = (
            f"{tqdm.format_sizeof(self.speed, suffix='B', divisor=1024)}/s"
            if self.speed > 0
            else "0 B/s"
        )
        return (
            f"⏳ Uploading `{self.file_name}` to **Buzzheavier**...\n"
            f"Progress: `{self.percentage:.1f}%` ({uploaded_str} / {total_str}) • "
            f"Speed: `{speed_str}` • ETA: `{self.eta_formatted}`"
        )

    def close(self) -> None:
        self.progress_bar.close()
        self._null_buffer.close()


def _perform_buzzheavier_put(
    path: Path,
    upload_url: str,
    headers: dict[str, str],
    progress: UploadProgress,
) -> requests.Response:
    """Executes the synchronous Buzzheavier PUT request in a worker thread."""
    with open(path, "rb") as f:
        wrapped_file = cast(BinaryIO, CallbackIOWrapper(progress.update, f, "read"))
        response = requests.put(
            upload_url,
            headers=headers,
            data=wrapped_file,
            timeout=(15, 600),
        )
        response.raise_for_status()
        return response


async def _poll_progress_message(
    message: Message,
    progress: UploadProgress,
    stop_event: asyncio.Event,
    interval: float = 3.0,
) -> None:
    """Periodically updates the Discord status message while an upload runs."""
    while not stop_event.is_set():
        try:
            await message.edit(content=progress.format_status())
        except Exception:
            pass
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
        except asyncio.TimeoutError:
            continue


async def upload_to_buzzheavier(
    message: Message,
    file_path: Path,
    folder_id: str,
    token: str = BUZZHEAVIER_TOKEN,
    base_url: str = BUZZHEAVIER_URL,
) -> UploadResult:
    """Uploads file_path to a Buzzheavier folder, or skips if folder_id is empty."""
    cleaned_folder = folder_id.strip()
    if not cleaned_folder:
        logger.info("Skipping Buzzheavier upload: folder_id is empty.")
        return UploadResult(success=True, skipped=True)

    if not file_path.exists() or not file_path.is_file():
        return UploadResult(
            success=False,
            error_message=f"File not found for Buzzheavier upload: `{file_path}`",
        )

    file_size = file_path.stat().st_size
    encoded_filename = quote(file_path.name)
    upload_url = f"{base_url.rstrip('/')}/{cleaned_folder}/{encoded_filename}"

    headers: dict[str, str] = {"Content-Length": str(file_size)}
    if token.strip():
        headers["Authorization"] = f"Bearer {token.strip()}"

    progress = UploadProgress(file_path, file_size)
    stop_event = asyncio.Event()
    poll_task = asyncio.create_task(_poll_progress_message(message, progress, stop_event))

    try:
        response = await asyncio.to_thread(
            _perform_buzzheavier_put,
            file_path,
            upload_url,
            headers,
            progress,
        )
        raw_json: BuzzheavierUploadResultDict = response.json()
        parsed = BuzzheavierUploadResult.from_dict(raw_json)
        if not parsed.success or not parsed.download_url:
            err = parsed.error or response.text[:200] or "Unknown Buzzheavier error"
            return UploadResult(success=False, error_message=f"Buzzheavier failed: {err}")

        logger.info("Uploaded %s to Buzzheavier: %s", file_path.name, parsed.download_url)
        return UploadResult(success=True, file_url=parsed.download_url)
    except (InvalidURL, MissingSchema) as exc:
        return UploadResult(success=False, error_message=f"Invalid Buzzheavier URL: {exc}")
    except Timeout as exc:
        return UploadResult(success=False, error_message=f"Buzzheavier upload timed out: {exc}")
    except ReqConnectionError as exc:
        return UploadResult(success=False, error_message=f"Buzzheavier connection failed: {exc}")
    except HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else "Unknown"
        body = exc.response.text[:200] if exc.response is not None else ""
        return UploadResult(success=False, error_message=f"Buzzheavier HTTP {code}: {body}")
    except RequestException as exc:
        return UploadResult(success=False, error_message=f"Buzzheavier request error: {exc}")
    except Exception as exc:
        logger.exception("Unexpected error uploading to Buzzheavier: %s", exc)
        return UploadResult(success=False, error_message=f"Buzzheavier error: {exc}")
    finally:
        stop_event.set()
        await poll_task
        progress.close()


def resolve_rclone_remote(conf_path: Path, env_remote: str = RCLONE_REMOTE) -> str:
    """Resolves the rclone remote name from env_remote or the first section in rclone.conf."""
    if env_remote and env_remote.strip():
        return env_remote.strip().rstrip(":")

    if not conf_path.exists() or not conf_path.is_file():
        raise FileNotFoundError(f"rclone config file not found: {conf_path}")

    parser = configparser.ConfigParser()
    parser.read(conf_path, encoding="utf-8")
    sections = parser.sections()
    if not sections:
        raise ValueError(f"No remotes defined in rclone config: {conf_path}")
    return sections[0]


async def upload_to_gdrive(
    message: Message,
    file_path: Path,
    gdrive_path: str,
    conf_path: Path = Path(RCLONE_CONF_PATH),
    env_remote: str = RCLONE_REMOTE,
) -> UploadResult:
    """Uploads file_path to Google Drive using rclone copy and fetches a link via rclone link."""
    cleaned_path = gdrive_path.strip().strip("/")
    if not cleaned_path:
        logger.info("Skipping Google Drive upload: gdrive_path is empty.")
        return UploadResult(success=True, skipped=True)

    if not file_path.exists() or not file_path.is_file():
        return UploadResult(
            success=False,
            error_message=f"File not found for Google Drive upload: `{file_path}`",
        )

    try:
        remote = resolve_rclone_remote(conf_path, env_remote)
    except Exception as exc:
        return UploadResult(success=False, error_message=f"rclone config error: {exc}")

    remote_dest = f"{remote}:{cleaned_path}"
    await message.edit(
        content=f"☁️ Uploading `{file_path.name}` to **Google Drive** (`{remote_dest}`)..."
    )

    copy_cmd = [
        "rclone",
        "copy",
        "--config",
        str(conf_path),
        "--stats",
        "2s",
        "--stats-one-line",
        "--stats-log-level",
        "NOTICE",
        str(file_path),
        remote_dest,
    ]

    try:
        proc = await asyncio.create_subprocess_exec(
            *copy_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError:
        return UploadResult(success=False, error_message="`rclone` binary is not installed.")
    except Exception as exc:
        return UploadResult(success=False, error_message=f"Failed to start rclone: {exc}")

    stderr_lines: list[str] = []
    last_edit = 0.0
    if proc.stderr is not None:
        while True:
            raw_line = await proc.stderr.readline()
            if not raw_line:
                break
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line:
                continue
            stderr_lines.append(line)
            if len(stderr_lines) > 20:
                stderr_lines.pop(0)
            now = time.monotonic()
            if now - last_edit >= 3.0 and ("Transferred:" in line or "%" in line):
                last_edit = now
                try:
                    await message.edit(
                        content=(
                            f"☁️ Uploading `{file_path.name}` to **Google Drive** (`{remote_dest}`)...\n"
                            f"`{line}`"
                        )
                    )
                except Exception:
                    pass

    return_code = await proc.wait()
    if return_code != 0:
        err_tail = "\n".join(stderr_lines[-5:]) if stderr_lines else f"Exit code {return_code}"
        logger.error("rclone copy failed (%d): %s", return_code, err_tail)
        return UploadResult(success=False, error_message=f"rclone copy failed: {err_tail}")

    remote_file = f"{remote_dest}/{file_path.name}"
    try:
        link_proc = await asyncio.create_subprocess_exec(
            "rclone",
            "link",
            "--config",
            str(conf_path),
            remote_file,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout_b, _ = await link_proc.communicate()
        link_out = stdout_b.decode("utf-8", errors="replace").strip()
        if link_proc.returncode == 0 and link_out:
            return UploadResult(success=True, file_url=link_out)
    except Exception as exc:
        logger.warning("rclone link failed for %s: %s", remote_file, exc)

    return UploadResult(success=True, file_url=remote_file)
