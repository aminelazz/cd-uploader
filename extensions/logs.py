"""Logs extension for sending bot and Aria2 log files."""

from io import BytesIO
from pathlib import Path

from interactions import (
    Extension,
    File,
    OptionType,
    Permissions,
    SlashContext,
    check,
    slash_command,
    slash_option,
)

from utils.core import is_allowed_channel
from utils.file_utils import read_log_file
from utils.logger import get_logger

logger = get_logger(__name__)

BOT_LOG = Path("/tmp/bot.log")
ARIA2_LOG = Path("/tmp/aria2.log")
MAX_LOG_SIZE = 1 * 1024 * 1024

LOG_SOURCES = {
    "bot": (BOT_LOG, "bot.log"),
    "aria2": (ARIA2_LOG, "aria2.log"),
}


class Logs(Extension):
    """Extension for sending log files."""

    @slash_command(
        default_member_permissions=Permissions.ADMINISTRATOR,
    )
    @check(is_allowed_channel)
    @slash_option(
        name="log_type",
        description="Choose what log data to send.",
        required=True,
        opt_type=OptionType.STRING,
        choices=[
            {"name": "Bot", "value": "bot"},
            {"name": "Aria2", "value": "aria2"},
        ],
    )
    async def logs(self, ctx: SlashContext, log_type: str):
        """Sends the requested log file to the user."""
        await ctx.defer()

        log_key = log_type.lower()
        if log_key not in LOG_SOURCES:
            await ctx.send("Invalid log type. Please choose from `bot` or `aria2`.")
            return

        log_path, log_name = LOG_SOURCES[log_key]
        log_content = read_log_file(log_path, max_bytes=MAX_LOG_SIZE)

        if log_content is not None:
            logger.info("Sending %s log file.", log_key)
            await ctx.send(
                file=File(
                    file=BytesIO(log_content.encode("utf-8")[-MAX_LOG_SIZE:]),
                    file_name=log_name,
                )
            )
        else:
            logger.error("Failed to read log file: %s", log_path)
            await ctx.send(f"Log file `{log_name}` not found.")


def setup(bot):
    """Sets up the Logs extension."""
    Logs(bot)
