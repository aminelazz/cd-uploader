"""Upload extension for downloading, muxing, and uploading anime episodes."""

from interactions import (
    Attachment,
    Extension,
    OptionType,
    Permissions,
    SlashContext,
    check,
    slash_command,
    slash_option,
)

from utils import core, file_utils
from utils.logger import get_logger

logger = get_logger(__name__)

SUB_ALLOWED_EXTS = (".ass", ".srt", ".ssa", ".zip", ".7z", ".rar")
FONT_ALLOWED_EXTS = (".ttf", ".otf", ".ttc", ".zip", ".7z", ".rar")


class Upload(Extension):
    """Extension for the /upload mux and upload pipeline."""

    @slash_command(
        default_member_permissions=Permissions.ADMINISTRATOR,
    )
    @check(core.is_allowed_channel)
    @slash_option(
        name="episode",
        description="Episode number (e.g. 01, 12, OVA).",
        required=True,
        opt_type=OptionType.STRING,
    )
    @slash_option(
        name="video_url",
        description="Direct download, .torrent, magnet:, or nyaa.si/view/ URL for the episode.",
        required=True,
        opt_type=OptionType.STRING,
    )
    @slash_option(
        name="subs",
        description="Subtitle file (.ass/.srt/.ssa) or archive (.zip/.7z/.rar).",
        required=True,
        opt_type=OptionType.ATTACHMENT,
    )
    @slash_option(
        name="fonts",
        description="Optional font file (.ttf/.otf/.ttc) or archive (.zip/.7z/.rar).",
        required=False,
        opt_type=OptionType.ATTACHMENT,
    )
    @slash_option(
        name="add_episode",
        description="Include episode number in the output filename (default: True).",
        required=False,
        opt_type=OptionType.BOOLEAN,
    )
    @slash_option(
        name="chapters",
        description="Optional XML chapters file (.xml).",
        required=False,
        opt_type=OptionType.ATTACHMENT,
    )
    async def upload(
        self,
        ctx: SlashContext,
        episode: str,
        video_url: str,
        subs: Attachment,
        fonts: Attachment | None = None,
        add_episode: bool = True,
        chapters: Attachment | None = None,
    ):
        """Downloads a video, muxes Arabic subs & fonts, and uploads to Buzzheavier / Google Drive."""
        await ctx.defer()

        channel_cfg = file_utils.get_channel_config(
            guild_id=str(ctx.guild_id),
            channel_id=str(ctx.channel_id),
        )
        if channel_cfg is None:
            await ctx.send(
                "This channel has no configuration yet. Please run `/set_config` first."
            )
            return

        if not subs.filename.lower().endswith(SUB_ALLOWED_EXTS):
            await ctx.send(
                "❌ Invalid `subs` file type. Allowed: `.ass`, `.srt`, `.ssa`, `.zip`, `.7z`, `.rar`."
            )
            return

        if fonts is not None and not fonts.filename.lower().endswith(FONT_ALLOWED_EXTS):
            await ctx.send(
                "❌ Invalid `fonts` file type. Allowed: `.ttf`, `.otf`, `.ttc`, `.zip`, `.7z`, `.rar`."
            )
            return

        if chapters is not None and not chapters.filename.lower().endswith(".xml"):
            await ctx.send("❌ Invalid `chapters` file type. Only `.xml` is allowed.")
            return

        await core.run_upload_pipeline(
            ctx=ctx,
            channel_cfg=channel_cfg,
            episode=episode,
            video_url=video_url,
            subs_attachment=subs,
            fonts_attachment=fonts,
            add_episode=bool(add_episode),
            chapters_attachment=chapters,
        )


def setup(bot):
    """Sets up the Upload extension."""
    Upload(bot)
