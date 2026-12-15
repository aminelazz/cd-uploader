"""Configuration module for the cd-uploader Discord bot."""

import os
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
APP_ID = os.getenv("APP_ID")

BUZZHEAVIER_TOKEN = os.getenv("BUZZHEAVIER_TOKEN", "")
BUZZHEAVIER_URL = os.getenv("BUZZHEAVIER_URL", "https://w.buzzheavier.com")

RCLONE_CONF_PATH = os.getenv("RCLONE_CONF_PATH", "./rclone.conf")
RCLONE_REMOTE = os.getenv("RCLONE_REMOTE", "")

ARIA2_RPC_HOST = os.getenv("ARIA2_RPC_HOST", "http://localhost")
ARIA2_RPC_PORT = os.getenv("ARIA2_RPC_PORT", "6800")
ARIA2_RPC_SECRET = os.getenv("ARIA2_RPC_SECRET", "")

DATA_DIR = os.getenv("DATA_DIR", "./data")
TEMP_DIR = os.getenv("TEMP_DIR", "./data/temp")
DOWNLOAD_DIR = os.getenv("DOWNLOAD_DIR", "./data/temp/downloads")
WORK_DIR = os.getenv("WORK_DIR", "./data/temp/work")

ALLOWED_CHANNELS_FILE = os.getenv("ALLOWED_CHANNELS_FILE", "./data/allowed_channels.json")
CONFIG_FILE = os.getenv("CONFIG_FILE", "./data/config.json")
CURRENT_JOB_FILE = os.getenv("CURRENT_JOB_FILE", "./data/current_job.json")
