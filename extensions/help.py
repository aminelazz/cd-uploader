"""Help extension for showing available bot commands."""

import asyncio
from interactions import Embed, Extension, SlashContext, check, slash_command

from utils.core import get_bot_infos, get_commands, is_allowed_channel
from utils.logger import get_logger

logger = get_logger(__name__)


class Help(Extension):
    """Extension for showing help information."""

    @slash_command()
    @check(is_allowed_channel)
    async def help(self, ctx: SlashContext):
        """Shows the help information for the bot commands."""
        await ctx.defer()

        embed = Embed(
            title="CD-Uploader Help",
            description="All CD-Uploader Commands",
            color="#800080",
        )

        bot_infos = await asyncio.to_thread(get_bot_infos)
        cmds: list[dict] = await asyncio.to_thread(get_commands)

        bot_avatar = bot_infos.get("bot", {}).get("avatar")
        bot_id = bot_infos.get("bot", {}).get("id") or bot_infos.get("id")

        thumbnail_url = None
        if bot_avatar:
            if isinstance(bot_avatar, str) and bot_avatar.startswith("http"):
                thumbnail_url = bot_avatar
            elif bot_id:
                ext = "gif" if str(bot_avatar).startswith("a_") else "png"
                thumbnail_url = (
                    f"https://cdn.discordapp.com/avatars/{bot_id}/{bot_avatar}.{ext}?size=1024"
                )

        if thumbnail_url and (
            thumbnail_url.startswith("http://") or thumbnail_url.startswith("https://")
        ):
            embed.set_thumbnail(url=thumbnail_url)

        for cmd in cmds:
            params: list[dict] = cmd.get("options", [])
            params_str = " ".join([f"[{p.get('name', '')}]" for p in params])
            embed.add_field(
                name=f"/{cmd['name']} {params_str}".strip(),
                value=cmd.get("description", "No description."),
                inline=False,
            )

        await ctx.send(content=None, embeds=[embed])


def setup(bot):
    """Sets up the Help extension."""
    Help(bot)
