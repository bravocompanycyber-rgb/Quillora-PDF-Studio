"""Application paths and version metadata. User data stays in LocalAppData."""
import os
from pathlib import Path

APP_NAME = "Quillora PDF Studio"
COMPANY = "Bravo Company"
VERSION = "1.1.0"
ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
LOCAL_APP_DATA = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
DATA_DIR = LOCAL_APP_DATA / COMPANY / APP_NAME
OUTPUT_DIR = Path.home() / "Documents" / "Quillora Output"
LOG_DIR = DATA_DIR / "logs"
TEMP_DIR = DATA_DIR / "temp"
DATABASE_PATH = DATA_DIR / "quillora.db"
LOG_PATH = LOG_DIR / "quillora.log"

for directory in (ASSETS_DIR, DATA_DIR, OUTPUT_DIR, LOG_DIR, TEMP_DIR):
    directory.mkdir(parents=True, exist_ok=True)
