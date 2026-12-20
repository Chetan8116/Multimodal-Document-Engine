import os
from pathlib import Path
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env')
STORE = (ROOT / os.getenv('STORAGE_DIR', 'storage')).resolve()
STORE.mkdir(parents=True, exist_ok=True)
MAX_MB = int(os.getenv('MAX_MB', '30'))
MAX_PAGES = int(os.getenv('MAX_PAGES', '150'))
DPI = int(os.getenv('RENDER_DPI', '150'))
TOP_K = int(os.getenv('TOP_K', '8'))
MAX_CONTEXT_PAGES = int(os.getenv('MAX_CONTEXT_PAGES', '10'))
