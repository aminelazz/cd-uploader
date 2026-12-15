"""Interactive 2-modal + button panel configuration wizard for channels."""

import asyncio
from typing import Any
from uuid import uuid4

from interactions import (
    ActionRow,
    Button,
    ButtonStyle,
    Embed,
    MISSING,
    Modal,
    ModalContext,
    ShortText,
    SlashContext,
)

from utils import file_utils, mkv_service
from utils.file_utils._types import ChannelConfig
from utils.logger import get_logger

logger = get_logger("config_wizard")

WIZARD_TIMEOUT_SECONDS = 300


def _short_text(
    *,
    label: str,
    custom_id: str,
    value: str = "",
    placeholder: str = "",
    required: bool = True,
) -> ShortText:
    """Builds a ShortText input omitting empty values so Discord accepts optional fields."""
    return ShortText(
        label=label,
        custom_id=custom_id,
        value=value if value else MISSING,
        placeholder=placeholder if placeholder else MISSING,
        required=required,
    )


def _build_core_modal(draft: dict[str, Any], modal_id: str) -> Modal:
    """Modal 1 (5 fields): Group, Anime Name, Resolution, Buzzheavier Folder ID, GDrive Path."""
    return Modal(
        _short_text(
            label="Group",
            custom_id="group",
            value=str(draft.get("group", "")),
            placeholder="e.g. Celestial Dragons",
            required=True,
        ),
        _short_text(
            label="Anime Name",
            custom_id="anime_name",
            value=str(draft.get("anime_name", "")),
            placeholder="e.g. One Piece",
            required=True,
        ),
        _short_text(
            label="Resolution",
            custom_id="resolution",
            value=str(draft.get("resolution", "1080p")),
            placeholder="3-4 digits + p (e.g. 1080p or 720p)",
            required=True,
        ),
        _short_text(
            label="Buzzheavier Folder ID",
            custom_id="buzzheavier_folder_id",
            value=str(draft.get("buzzheavier_folder_id", "")),
            placeholder="Leave empty to skip Buzzheavier upload",
            required=False,
        ),
        _short_text(
            label="Google Drive Path (rclone)",
            custom_id="gdrive_path",
            value=str(draft.get("gdrive_path", "")),
            placeholder="e.g. Anime/One Piece (empty to skip)",
            required=False,
        ),
        title="Channel Configuration — Core Info",
        custom_id=modal_id,
    )


def _build_codecs_modal(draft: dict[str, Any], modal_id: str) -> Modal:
    """Modal 2 (3 fields): Source, Encoding, Audio Codec."""
    return Modal(
        _short_text(
            label="Source",
            custom_id="source",
            value=str(draft.get("source", "")),
            placeholder="Must contain BD, DVD, WEB-DL, BDRip, etc.",
            required=False,
        ),
        _short_text(
            label="Encoding (AVC / HEVC / AV1)",
            custom_id="encoding",
            value=str(draft.get("encoding", "HEVC") or "HEVC"),
            placeholder="Must be AVC, HEVC, or AV1",
            required=True,
        ),
        _short_text(
            label="Audio Codec",
            custom_id="audio_codec",
            value=str(draft.get("audio_codec", "AAC") or "AAC"),
            placeholder="Must contain OPUS, FLAC, AAC, EAC3, AC3, DTS, etc.",
            required=False,
        ),
        title="Channel Configuration — Source & Codecs",
        custom_id=modal_id,
    )


def _build_panel_embed(
    draft: dict[str, Any],
    is_edit: bool,
    errors: list[str] | None = None,
) -> Embed:
    """Builds the ephemeral configuration summary embed with live filename preview."""
    is_valid, auto_errors, normalized = file_utils.validate_channel_config(draft)
    all_errors = errors if errors is not None else auto_errors

    preview_cfg = ChannelConfig.from_dict(normalized)
    preview_name = (
        mkv_service.build_preview_filename(preview_cfg, episode="01", add_episode=True)
        if preview_cfg.group and preview_cfg.anime_name
        else "(set Group and Anime Name to preview)"
    )

    embed = Embed(
        title="Edit Channel Configuration" if is_edit else "New Channel Configuration",
        description=(
            "Toggle booleans or edit fields below, then click **Save Config**.\n"
            f"**Filename Preview:** `{preview_name}`"
        ),
        color="#2ECC71" if is_valid and not all_errors else "#E67E22",
    )

    embed.add_field(name="1. Group", value=f"`{normalized['group'] or '—'}`", inline=True)
    embed.add_field(name="2. Anime Name", value=f"`{normalized['anime_name'] or '—'}`", inline=True)
    embed.add_field(name="5. Resolution", value=f"`{normalized['resolution'] or '—'}`", inline=True)

    embed.add_field(
        name="3-4. Source",
        value=f"`{normalized['source'] or '—'}` (Add: **{'Yes' if normalized['add_source'] else 'No'}**)",
        inline=True,
    )
    embed.add_field(
        name="6-7. Encoding",
        value=f"`{normalized['encoding']}` (Add: **{'Yes' if normalized['add_encoding'] else 'No'}**)",
        inline=True,
    )
    embed.add_field(
        name="8-9. Audio Codec",
        value=f"`{normalized['audio_codec']}` (Add: **{'Yes' if normalized['add_audio'] else 'No'}**)",
        inline=True,
    )

    embed.add_field(
        name="10. Add CRC32",
        value=f"**{'Yes' if normalized['add_crc32'] else 'No'}**",
        inline=True,
    )
    embed.add_field(
        name="11. Buzzheavier Folder ID",
        value=f"`{normalized['buzzheavier_folder_id'] or 'Skipped (empty)'}`",
        inline=True,
    )
    embed.add_field(
        name="12. Google Drive Path",
        value=f"`{normalized['gdrive_path'] or 'Skipped (empty)'}`",
        inline=True,
    )

    if all_errors:
        embed.add_field(
            name="Validation Errors",
            value="\n".join(f"• {err}" for err in all_errors),
            inline=False,
        )

    return embed


def _build_panel_components(draft: dict[str, Any], prefix: str) -> list[ActionRow]:
    """Builds the 2 ActionRows of toggle, modal, and action buttons."""
    row1 = ActionRow(
        Button(
            style=ButtonStyle.SUCCESS if draft.get("add_source") else ButtonStyle.SECONDARY,
            label=f"Add Source: {'ON' if draft.get('add_source') else 'OFF'}",
            custom_id=f"{prefix}:toggle_add_source",
        ),
        Button(
            style=ButtonStyle.SUCCESS if draft.get("add_encoding") else ButtonStyle.SECONDARY,
            label=f"Add Encoding: {'ON' if draft.get('add_encoding') else 'OFF'}",
            custom_id=f"{prefix}:toggle_add_encoding",
        ),
        Button(
            style=ButtonStyle.SUCCESS if draft.get("add_audio") else ButtonStyle.SECONDARY,
            label=f"Add Audio: {'ON' if draft.get('add_audio') else 'OFF'}",
            custom_id=f"{prefix}:toggle_add_audio",
        ),
        Button(
            style=ButtonStyle.SUCCESS if draft.get("add_crc32") else ButtonStyle.SECONDARY,
            label=f"Add CRC32: {'ON' if draft.get('add_crc32') else 'OFF'}",
            custom_id=f"{prefix}:toggle_add_crc32",
        ),
    )
    row2 = ActionRow(
        Button(
            style=ButtonStyle.PRIMARY,
            label="Edit Core Info",
            custom_id=f"{prefix}:edit_core",
        ),
        Button(
            style=ButtonStyle.PRIMARY,
            label="Edit Source & Codecs",
            custom_id=f"{prefix}:edit_codecs",
        ),
        Button(
            style=ButtonStyle.SUCCESS,
            label="Save Config",
            custom_id=f"{prefix}:save",
        ),
        Button(
            style=ButtonStyle.DANGER,
            label="Cancel",
            custom_id=f"{prefix}:cancel",
        ),
    )
    return [row1, row2]


def _apply_core_responses(draft: dict[str, Any], responses: dict[str, str]) -> None:
    draft["group"] = responses.get("group", "").strip()
    draft["anime_name"] = responses.get("anime_name", "").strip()
    draft["resolution"] = responses.get("resolution", "").strip()
    draft["buzzheavier_folder_id"] = responses.get("buzzheavier_folder_id", "").strip()
    draft["gdrive_path"] = responses.get("gdrive_path", "").strip().strip("/")


def _apply_codecs_responses(draft: dict[str, Any], responses: dict[str, str]) -> None:
    draft["source"] = responses.get("source", "").strip()
    draft["encoding"] = responses.get("encoding", "HEVC").strip().upper() or "HEVC"
    draft["audio_codec"] = responses.get("audio_codec", "AAC").strip() or "AAC"


async def run_config_wizard(
    ctx: SlashContext,
    existing_config: ChannelConfig | None = None,
    is_edit: bool = False,
) -> None:
    """Runs the interactive modal + ephemeral button panel wizard for a channel."""
    prefix = f"cfg_{uuid4().hex[:8]}"

    if existing_config is not None:
        draft: dict[str, Any] = dict(existing_config.to_dict())
    else:
        draft = {
            "channel_id": str(ctx.channel_id),
            "group": "Celestial Dragons",
            "anime_name": "",
            "source": "",
            "add_source": False,
            "resolution": "1080p",
            "encoding": "HEVC",
            "add_encoding": True,
            "audio_codec": "AAC",
            "add_audio": False,
            "add_crc32": True,
            "buzzheavier_folder_id": "",
            "gdrive_path": "",
        }

    modal1_id = f"{prefix}:modal_core_init"
    modal1 = _build_core_modal(draft, modal1_id)
    await ctx.send_modal(modal1)

    try:
        modal_ctx: ModalContext = await ctx.bot.wait_for_modal(
            modal1, author=ctx.author, timeout=WIZARD_TIMEOUT_SECONDS
        )
    except asyncio.TimeoutError:
        return

    _apply_core_responses(draft, modal_ctx.responses)
    panel_msg = await modal_ctx.send(
        embed=_build_panel_embed(draft, is_edit=is_edit),
        components=_build_panel_components(draft, prefix),
        ephemeral=True,
    )

    while True:
        try:
            comp_event = await ctx.bot.wait_for_component(
                messages=panel_msg, timeout=WIZARD_TIMEOUT_SECONDS
            )
        except asyncio.TimeoutError:
            try:
                await panel_msg.edit(
                    content="Configuration wizard timed out. Please run the command again.",
                    components=[],
                )
            except Exception:
                pass
            return

        comp_ctx = comp_event.ctx
        if comp_ctx.author_id != ctx.author_id:
            await comp_ctx.send("Only the user who started this configuration can edit it.", ephemeral=True)
            continue

        action = comp_ctx.custom_id.split(":", 1)[-1]

        if action == "toggle_add_source":
            draft["add_source"] = not bool(draft.get("add_source"))
            await comp_ctx.edit_origin(
                embed=_build_panel_embed(draft, is_edit=is_edit),
                components=_build_panel_components(draft, prefix),
            )
        elif action == "toggle_add_encoding":
            draft["add_encoding"] = not bool(draft.get("add_encoding"))
            await comp_ctx.edit_origin(
                embed=_build_panel_embed(draft, is_edit=is_edit),
                components=_build_panel_components(draft, prefix),
            )
        elif action == "toggle_add_audio":
            draft["add_audio"] = not bool(draft.get("add_audio"))
            await comp_ctx.edit_origin(
                embed=_build_panel_embed(draft, is_edit=is_edit),
                components=_build_panel_components(draft, prefix),
            )
        elif action == "toggle_add_crc32":
            draft["add_crc32"] = not bool(draft.get("add_crc32"))
            await comp_ctx.edit_origin(
                embed=_build_panel_embed(draft, is_edit=is_edit),
                components=_build_panel_components(draft, prefix),
            )
        elif action == "edit_core":
            m_id = f"{prefix}:modal_core_{uuid4().hex[:4]}"
            m = _build_core_modal(draft, m_id)
            await comp_ctx.send_modal(m)
            try:
                m_ctx: ModalContext = await ctx.bot.wait_for_modal(
                    m, author=ctx.author, timeout=WIZARD_TIMEOUT_SECONDS
                )
            except asyncio.TimeoutError:
                continue
            _apply_core_responses(draft, m_ctx.responses)
            await m_ctx.defer(edit_origin=True)
            await panel_msg.edit(
                embed=_build_panel_embed(draft, is_edit=is_edit),
                components=_build_panel_components(draft, prefix),
            )
        elif action == "edit_codecs":
            m_id = f"{prefix}:modal_codecs_{uuid4().hex[:4]}"
            m = _build_codecs_modal(draft, m_id)
            await comp_ctx.send_modal(m)
            try:
                m_ctx = await ctx.bot.wait_for_modal(
                    m, author=ctx.author, timeout=WIZARD_TIMEOUT_SECONDS
                )
            except asyncio.TimeoutError:
                continue
            _apply_codecs_responses(draft, m_ctx.responses)
            await m_ctx.defer(edit_origin=True)
            await panel_msg.edit(
                embed=_build_panel_embed(draft, is_edit=is_edit),
                components=_build_panel_components(draft, prefix),
            )
        elif action == "save":
            is_valid, errors, normalized = file_utils.validate_channel_config(draft)
            if not is_valid:
                await comp_ctx.edit_origin(
                    embed=_build_panel_embed(draft, is_edit=is_edit, errors=errors),
                    components=_build_panel_components(draft, prefix),
                )
                continue

            final_cfg = ChannelConfig.from_dict(
                {**normalized, "channel_id": str(ctx.channel_id)}
            )
            file_utils.save_channel_config(str(ctx.guild_id), final_cfg)
            logger.info(
                "Saved channel config for guild=%s channel=%s (group=%s, anime=%s)",
                ctx.guild_id,
                ctx.channel_id,
                final_cfg.group,
                final_cfg.anime_name,
            )

            saved_embed = _build_panel_embed(final_cfg.to_dict(), is_edit=is_edit, errors=[])
            saved_embed.title = "Configuration Updated" if is_edit else "Configuration Saved"
            saved_embed.color = "#2ECC71"
            await comp_ctx.edit_origin(embed=saved_embed, components=[])
            return
        elif action == "cancel":
            await comp_ctx.edit_origin(
                content="Configuration cancelled.",
                embeds=[],
                components=[],
            )
            return
