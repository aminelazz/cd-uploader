"""DisallowChannel extension for disallowing specific channels."""

from interactions import Extension, Permissions, SlashContext, slash_command

from utils import file_utils
from utils.logger import get_logger

logger = get_logger(__name__)


class DisallowChannel(Extension):
    """Extension for disallowing specific channels."""

    @slash_command(
        default_member_permissions=Permissions.ADMINISTRATOR,
    )
    async def disallow_channel(self, ctx: SlashContext):
        """Disallows current channel to use the bot."""
        await ctx.defer()
        try:
            file_utils.remove_allowed_channel(
                guild_id=str(ctx.guild_id),
                channel_id=str(ctx.channel_id),
            )
            await ctx.send("This channel has been disallowed from using the bot.")
            logger.info(
                '"%s" Channel disallowed in "%s"',
                ctx.channel.name if ctx.channel else ctx.channel_id,
                ctx.guild.name if ctx.guild else "DM",
            )
        except Exception as exc:
            await ctx.send(f"An error occurred while disallowing this channel: {exc}")
            logger.error("Error disallowing channel %s: %s", ctx.channel_id, exc)


def setup(bot):
    """Sets up the DisallowChannel extension."""
    DisallowChannel(bot)
