"""SetConfig extension for creating a channel's release configuration."""

from interactions import Extension, Permissions, SlashContext, check, slash_command

from utils import config_wizard, file_utils
from utils.core import is_allowed_channel
from utils.logger import get_logger

logger = get_logger(__name__)


class SetConfig(Extension):
    """Extension for setting up a channel configuration."""

    @slash_command(
        default_member_permissions=Permissions.ADMINISTRATOR,
    )
    @check(is_allowed_channel)
    async def set_config(self, ctx: SlashContext):
        """Configures release, muxing, and upload settings for the current channel."""
        existing = file_utils.get_channel_config(
            guild_id=str(ctx.guild_id),
            channel_id=str(ctx.channel_id),
        )
        if existing is not None:
            await ctx.send(
                "This channel is already configured. Use `/edit_config` to modify it.",
                ephemeral=True,
            )
            return

        await config_wizard.run_config_wizard(ctx, existing_config=None, is_edit=False)


def setup(bot):
    """Sets up the SetConfig extension."""
    SetConfig(bot)
