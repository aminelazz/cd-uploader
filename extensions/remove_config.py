"""RemoveConfig extension for deleting a channel's saved configuration."""

from interactions import Extension, Permissions, SlashContext, check, slash_command

from utils import file_utils
from utils.core import is_allowed_channel
from utils.logger import get_logger

logger = get_logger(__name__)


class RemoveConfig(Extension):
    """Extension for removing a channel configuration."""

    @slash_command(
        default_member_permissions=Permissions.ADMINISTRATOR,
    )
    @check(is_allowed_channel)
    async def remove_config(self, ctx: SlashContext):
        """Removes the saved release configuration for the current channel."""
        await ctx.defer()
        try:
            removed = file_utils.remove_channel_config(
                guild_id=str(ctx.guild_id),
                channel_id=str(ctx.channel_id),
            )
            if removed:
                await ctx.send("This channel's configuration has been removed.")
                logger.info(
                    'Removed configuration for channel "%s" in "%s"',
                    ctx.channel.name if ctx.channel else ctx.channel_id,
                    ctx.guild.name if ctx.guild else "DM",
                )
            else:
                await ctx.send("This channel has no configuration to remove.")
        except Exception as exc:
            await ctx.send(f"An error occurred while removing this channel's configuration: {exc}")
            logger.error("Error removing config for channel %s: %s", ctx.channel_id, exc)


def setup(bot):
    """Sets up the RemoveConfig extension."""
    RemoveConfig(bot)
