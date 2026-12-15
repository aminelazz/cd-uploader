"""EditConfig extension for modifying an existing channel configuration."""

from interactions import Extension, Permissions, SlashContext, check, slash_command

from utils import config_wizard, file_utils
from utils.core import is_allowed_channel
from utils.logger import get_logger

logger = get_logger(__name__)


class EditConfig(Extension):
    """Extension for editing a channel configuration."""

    @slash_command(
        default_member_permissions=Permissions.ADMINISTRATOR,
    )
    @check(is_allowed_channel)
    async def edit_config(self, ctx: SlashContext):
        """Edits the saved release, muxing, and upload settings for the current channel."""
        existing = file_utils.get_channel_config(
            guild_id=str(ctx.guild_id),
            channel_id=str(ctx.channel_id),
        )
        if existing is None:
            await ctx.send(
                "This channel has no configuration yet. Use `/set_config` to configure it."
            )
            return

        await config_wizard.run_config_wizard(ctx, existing_config=existing, is_edit=True)


def setup(bot):
    """Sets up the EditConfig extension."""
    EditConfig(bot)
