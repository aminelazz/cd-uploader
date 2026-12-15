"""Type definitions for file utility data structures."""

from typing import NamedTuple, TypedDict


class AllowedChannelsTypeDict(TypedDict, total=False):
    """Type definition for allowed channels data structure in dictionary form."""

    allowed_channels: list["GuildObjectDict"]


class GuildObjectDict(TypedDict):
    """Type definition for guild object in allowed channels in dictionary form."""

    guild: str
    channels: list[str]


class GuildObject(NamedTuple):
    """Type definition for guild object in allowed channels."""

    guild: str = ""
    channels: list[str] = []

    def to_dict(self) -> dict:
        """Converts the GuildObject to a dictionary."""
        return {
            "guild": self.guild,
            "channels": list(self.channels),
        }


class AllowedChannelsType(NamedTuple):
    """Type definition for allowed channels data structure."""

    allowed_channels: list[GuildObject] = []

    @classmethod
    def from_dict(cls, data: AllowedChannelsTypeDict) -> "AllowedChannelsType":
        """Builds the structure from raw data, converting each guild dict."""
        return cls(
            allowed_channels=[
                GuildObject(
                    guild=str(guild.get("guild", "")),
                    channels=[str(ch) for ch in guild.get("channels", [])],
                )
                for guild in data.get("allowed_channels", [])
            ]
        )

    def to_dict(self) -> dict:
        """Converts the AllowedChannelsType to a dictionary."""
        return {
            "allowed_channels": [guild.to_dict() for guild in self.allowed_channels]
        }


class ChannelConfigDict(TypedDict, total=False):
    """Dictionary representation of a per-channel release configuration."""

    channel_id: str
    group: str
    anime_name: str
    source: str
    add_source: bool
    resolution: str
    encoding: str
    add_encoding: bool
    audio_codec: str
    add_audio: bool
    add_crc32: bool
    buzzheavier_folder_id: str
    gdrive_path: str


class ChannelConfig(NamedTuple):
    """Per-channel release, muxing, and upload configuration."""

    channel_id: str = ""
    group: str = ""
    anime_name: str = ""
    source: str = ""
    add_source: bool = False
    resolution: str = "1080p"
    encoding: str = "HEVC"
    add_encoding: bool = True
    audio_codec: str = "AAC"
    add_audio: bool = False
    add_crc32: bool = True
    buzzheavier_folder_id: str = ""
    gdrive_path: str = ""

    @classmethod
    def from_dict(cls, data: ChannelConfigDict) -> "ChannelConfig":
        """Constructs a ChannelConfig from a dictionary."""
        return cls(
            channel_id=str(data.get("channel_id", "")),
            group=str(data.get("group", "")),
            anime_name=str(data.get("anime_name", "")),
            source=str(data.get("source", "")),
            add_source=bool(data.get("add_source", False)),
            resolution=str(data.get("resolution", "1080p")),
            encoding=str(data.get("encoding", "HEVC")),
            add_encoding=bool(data.get("add_encoding", True)),
            audio_codec=str(data.get("audio_codec", "AAC")),
            add_audio=bool(data.get("add_audio", False)),
            add_crc32=bool(data.get("add_crc32", True)),
            buzzheavier_folder_id=str(data.get("buzzheavier_folder_id", "")),
            gdrive_path=str(data.get("gdrive_path", "")),
        )

    def to_dict(self) -> ChannelConfigDict:
        """Converts the ChannelConfig to a dictionary."""
        return {
            "channel_id": self.channel_id,
            "group": self.group,
            "anime_name": self.anime_name,
            "source": self.source,
            "add_source": self.add_source,
            "resolution": self.resolution,
            "encoding": self.encoding,
            "add_encoding": self.add_encoding,
            "audio_codec": self.audio_codec,
            "add_audio": self.add_audio,
            "add_crc32": self.add_crc32,
            "buzzheavier_folder_id": self.buzzheavier_folder_id,
            "gdrive_path": self.gdrive_path,
        }


class GuildConfigEntryDict(TypedDict, total=False):
    """Dictionary representation of a guild's channel configurations."""

    guild_id: str
    settings: list[ChannelConfigDict]


class GuildConfigEntry(NamedTuple):
    """Guild configuration entry stored as an element in config.json."""

    guild_id: str = ""
    settings: list[ChannelConfig] = []

    @classmethod
    def from_dict(cls, data: GuildConfigEntryDict) -> "GuildConfigEntry":
        """Constructs a GuildConfigEntry from a dictionary."""
        return cls(
            guild_id=str(data.get("guild_id", "")),
            settings=[
                ChannelConfig.from_dict(item)
                for item in data.get("settings", [])
                if isinstance(item, dict)
            ],
        )

    def to_dict(self) -> GuildConfigEntryDict:
        """Converts the GuildConfigEntry to a dictionary."""
        return {
            "guild_id": self.guild_id,
            "settings": [item.to_dict() for item in self.settings],
        }


class CurrentJobObjectDict(TypedDict, total=False):
    """Dictionary representation of an active upload job lock."""

    user_id: str
    guild_id: str
    channel_id: str
    episode: str
    gid: str


class CurrentJobObject(NamedTuple):
    """Represents the currently running upload job."""

    user_id: str = ""
    guild_id: str = ""
    channel_id: str = ""
    episode: str = ""
    gid: str = ""

    @classmethod
    def from_dict(cls, data: CurrentJobObjectDict) -> "CurrentJobObject":
        """Builds CurrentJobObject from raw dictionary."""
        return cls(
            user_id=str(data.get("user_id", "")),
            guild_id=str(data.get("guild_id", "")),
            channel_id=str(data.get("channel_id", "")),
            episode=str(data.get("episode", "")),
            gid=str(data.get("gid", "")),
        )

    def to_dict(self) -> CurrentJobObjectDict:
        """Converts CurrentJobObject to a dictionary."""
        return {
            "user_id": self.user_id,
            "guild_id": self.guild_id,
            "channel_id": self.channel_id,
            "episode": self.episode,
            "gid": self.gid,
        }
