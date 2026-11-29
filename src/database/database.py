from pathlib import Path
import os
import shutil

BASE_DIR = Path(__file__).resolve().parent
STORAGE_PATH = BASE_DIR / '.turisty'


def remove():
    custom = os.environ.get('TURISTY_DB')
    if custom:
        Path(custom).unlink(missing_ok=True)
    elif STORAGE_PATH.exists():
        shutil.rmtree(STORAGE_PATH)
