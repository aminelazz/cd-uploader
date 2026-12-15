"""ListConfigs extension for displaying all channel configs in the current guild."""

from interactions import Embed, Extension, Permissions, SlashContext, check, slash_command
from interactions.ext.paginators import Paginator

from utils import file_utils, mkv_service
from utils.core import is_allowed_channel
from utils.logger import get_logger

logger = get_logger(__name__)


class ListConfigs(Extension):
    """Extension for listing all configured channels in the current guild."""

    @slash_command(
        default_member_permissions=Permissions.ADMINISTRATOR,
    )
    @check(is_allowed_channel)
    async def list_configs(self, ctx: SlashContext):
        """Displays all channel configurations in the current guild."""
        await ctx.defer()

        configs = file_utils.get_guild_configs(str(ctx.guild_id))
        if not configs:
            await ctx.send("No channel is configured in the current guild.")
            return

        embeds: list[Embed] = []
        total = len(configs)
        for idx, cfg in enumerate(configs, start=1):
            preview = mkv_service.build_preview_filename(cfg, episode="01", add_episode=True)
            embed = Embed(
                title=f"Configured Channels ({idx}/{total})",
                description=f"**Channel:** <#{cfg.channel_id}>\n**Filename Preview:** `{preview}`",
                color="#3498DB",
            )
            embed.add_field(name="Group", value=f"`{cfg.group}`", inline=True)
            embed.add_field(name="Anime Name", value=f"`{cfg.anime_name}`", inline=True)
            embed.add_field(name="Resolution", value=f"`{cfg.resolution}`", inline=True)
            embed.add_field(
                name="Source",
                value=f"`{cfg.source or '—'}` (Add: **{'Yes' if cfg.add_source else 'No'}**)",
                inline=True,
            )
            embed.add_field(
                name="Encoding",
                value=f"`{cfg.encoding}` (Add: **{'Yes' if cfg.add_encoding else 'No'}**)",
                inline=True,
            )
            embed.add_field(
                name="Audio Codec",
                value=f"`{cfg.audio_codec}` (Add: **{'Yes' if cfg.add_audio else 'No'}**)",
                inline=True,
            )
            embed.add_field(
                name="Add CRC32",
                value=f"**{'Yes' if cfg.add_crc32 else 'No'}**",
                inline=True,
            )
            embed.add_field(
                name="Buzzheavier Folder ID",
                value=f"`{cfg.buzzheavier_folder_id or 'Skipped'}`",
                inline=True,
            )
            embed.add_field(
                name="Google Drive Path",
                value=f"`{cfg.gdrive_path or 'Skipped'}`",
                inline=True,
            )
            embeds.append(embed)

        paginator = Paginator.create_from_embeds(self.bot, *embeds)
        await paginator.send(ctx)


def setup(bot):
    """Sets up the ListConfigs extension."""
    ListConfigs(bot)
