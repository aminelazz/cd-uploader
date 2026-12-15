# CD-Uploader

A Python 3.10+ Discord bot built with `discord-py-interactions` that automates fansub episode downloading (via Aria2 RPC), Matroska muxing (via `mkvmerge`), CRC32 tagging, and uploading to **Buzzheavier** and **Google Drive** (via `rclone`).

## Features

- **Per-Channel Configuration Wizard**: Interactive 2-modal + button panel flow (`/set_config` and `/edit_config`) stored per guild/channel in `data/config.json` with live filename preview and field validation.
- **Aria2 RPC Downloads**: Supports direct download links, `.torrent` files, `magnet:` URIs, and `nyaa.si/view/...` URLs with live Discord progress updates.
- **Automated Fansub Muxing (`mkvmerge`)**:
  - Keeps only Japanese audio tracks (`jpn`/`ja`), or keeps all audio tracks if none are Japanese.
  - Strips all original subtitles and original attachments.
  - Keeps original chapters (or applies an uploaded `.xml` chapters file).
  - Muxes uploaded subtitles (`.ass`, `.srt`, `.ssa`, or `.zip`/`.7z`/`.rar`) with language `ara` and track name `[{GROUP}] Arabic`.
  - Attaches uploaded fonts (`.ttf`, `.otf`, `.ttc`, or `.zip`/`.7z`/`.rar`).
  - Computes and appends `[CRC32]` to the final `.mkv` filename when enabled.
- **Dual Upload Targets**:
  - **Buzzheavier**: Streams `PUT` uploads with Bearer token authentication and live progress.
  - **Google Drive (`rclone`)**: Runs `rclone copy` and retrieves a shareable URL via `rclone link`.
  - Either destination is automatically skipped if left blank in the channel config.
- **Channel Allowlisting & Single-Job Lock**: Restricts commands to allowlisted channels and prevents concurrent `/upload` runs.
- **Docker & CI/CD Ready**: Multi-stage Alpine image (`aminelazz/cd-uploader:latest`), `docker-compose.yml`, and a tag-triggered GitHub Actions workflow.

---

## Requirements

### External Tools

- **Aria2** (`aria2c` with RPC enabled)
- **MKVToolNix** (`mkvmerge`)
- **rclone** (configured with a Google Drive remote in `rclone.conf`)
- **7-Zip** (`7z` / `7zz`) and/or **unrar** (for `.7z` / `.rar` subtitle & font archives; `.zip` uses Python's built-in `zipfile`)

### Python

- **Python 3.10+**
- Dependencies in [requirements.txt](requirements.txt): `discord-py-interactions==5.15.0`, `aria2p==0.12.1`, `python-dotenv==1.1.1`, `aiohttp`, `requests`, `tqdm`

---

## Local Installation

### 1. Install External Tools

#### Linux (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install -y aria2 mkvtoolnix rclone p7zip-full unzip unrar
```

#### Windows
Install [Aria2](https://github.com/aria2/aria2/releases), [MKVToolNix](https://mkvtoolnix.download/downloads.html), [rclone](https://rclone.org/downloads/), and [7-Zip](https://www.7-zip.org/), and ensure they are in your `PATH`.

### 2. Clone & Install Python Dependencies

```bash
git clone https://github.com/aminelazz/cd-uploader.git
cd cd-uploader
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows:     .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure Environment & `rclone.conf`

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

Key environment variables:
- `DISCORD_TOKEN` — Discord bot token (required)
- `APP_ID` — Discord application ID (required)
- `BUZZHEAVIER_TOKEN` — Buzzheavier Bearer API token
- `RCLONE_CONF_PATH` — Path to your `rclone.conf` file (default `./rclone.conf`)
- `RCLONE_REMOTE` — Optional rclone remote name; if omitted, the first remote in `rclone.conf` is used automatically
- `ARIA2_RPC_HOST` / `ARIA2_RPC_PORT` / `ARIA2_RPC_SECRET` — Aria2 RPC connection settings

### 4. Start Aria2 RPC & Run the Bot

```bash
aria2c --conf-path=./config/aria2.conf --daemon
python bot.py
```

---

## Docker Deployment

The included [Dockerfile](Dockerfile) builds a multi-stage `python:3.10-alpine3.22` image cloning `https://github.com/aminelazz/cd-uploader.git` and bundling `aria2`, `mkvtoolnix`, `rclone`, `7zip`, `unzip`, and `su-exec`.

1. Create a `.env` file with `DISCORD_TOKEN`, `APP_ID`, `BUZZHEAVIER_TOKEN`, and optionally `RCLONE_CONF_PATH`, `RCLONE_REMOTE`, `CD_UPLOADER_DATA_DIR`, `USERID`, and `GROUPID`.
2. Place your `rclone.conf` next to `docker-compose.yml` (or set `RCLONE_CONF_PATH`).
3. Start the container:

```bash
docker compose up -d
```

---

## Discord Commands

| Command | Permission | Channel Check | Description |
| :--- | :--- | :--- | :--- |
| `/help` | Everyone | Allowed channels | Lists all registered bot commands. |
| `/allow_channel` | Administrator | Any channel | Allows the current channel to use the bot. |
| `/disallow_channel` | Administrator | Any channel | Removes the current channel from allowed channels. |
| `/set_config` | Administrator | Allowed channels | Opens the config wizard to create a channel config (errors if already configured). |
| `/edit_config` | Administrator | Allowed channels | Opens the config wizard pre-filled from saved config (errors if unconfigured). |
| `/remove_config` | Administrator | Allowed channels | Removes the saved configuration for the current channel. |
| `/list_configs` | Administrator | Allowed channels | Lists all channel configurations in the current guild (paginated). |
| `/logs` | Administrator | Allowed channels | Sends the `bot` or `aria2` log file (up to 1 MB). |
| `/upload` | Administrator | Allowed channels | Downloads, muxes, and uploads an episode using the channel's saved config. |

### `/upload` Options

- `episode` *(string, required)* — Episode number (e.g. `01`, `12`, `OVA`).
- `video_url` *(string, required)* — Direct download URL, `.torrent`, `magnet:`, or `nyaa.si/view/<id>`. Must resolve to a single video file (`.mkv`, `.mp4`, `.m4v`).
- `subs` *(attachment, required)* — `.ass`, `.srt`, `.ssa`, or `.zip`/`.7z`/`.rar` archive.
- `fonts` *(attachment, optional)* — `.ttf`, `.otf`, `.ttc`, or `.zip`/`.7z`/`.rar` archive.
- `add_episode` *(boolean, optional, default `True`)* — Whether to include the episode number in the output filename.
- `chapters` *(attachment, optional)* — Custom `.xml` chapters file.

---

## `data/config.json` Schema

Channel configurations are stored as an array of guild entries:

```json
[
  {
    "guild_id": "123456789012345678",
    "settings": [
      {
        "channel_id": "987654321098765432",
        "group": "Celestial Dragons",
        "anime_name": "One Piece",
        "source": "BD",
        "add_source": false,
        "resolution": "1080p",
        "encoding": "HEVC",
        "add_encoding": true,
        "audio_codec": "AAC",
        "add_audio": false,
        "add_crc32": true,
        "buzzheavier_folder_id": "your_folder_id",
        "gdrive_path": "Anime/One Piece"
      }
    ]
  }
]
```

---

## GitHub Actions (Docker Hub Publishing)

[.github/workflows/docker-publish.yml](.github/workflows/docker-publish.yml) triggers on every tag push, strips a leading `v` if present (e.g. `v1.0.0` -> `1.0.0`), builds the Docker image, and pushes both:
- `aminelazz/cd-uploader:<TAG>`
- `aminelazz/cd-uploader:latest`

Configure these repository secrets in GitHub before pushing a tag:
- `DOCKERHUB_USERNAME`
- `DOCKERHUB_TOKEN`

---

## Running Tests

```bash
python -m compileall -q bot.py config.py extensions utils tests
python -m unittest discover -s tests -v
```
