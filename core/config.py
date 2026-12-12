from pathlib import Path

APP_NAME = "Quillora PDF Studio"
COMPANY = "Bravo Company"
VERSION = "1.0.0"

ROOT_DIR = Path(__file__).resolve().parent.parent

ASSETS_DIR = ROOT_DIR / "assets"
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"
LOG_DIR = ROOT_DIR / "logs"
TEMP_DIR = ROOT_DIR / "temp"

DATABASE_PATH = DATA_DIR / "quillora.db"
LOG_PATH = LOG_DIR / "quillora.log"

for directory in (
    ASSETS_DIR,
    DATA_DIR,
    OUTPUT_DIR,
    LOG_DIR,
    TEMP_DIR,
):
    directory.mkdir(parents=True, exist_ok=True)