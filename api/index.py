import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("FAHAMEY_DB", "/tmp/fahameyai.db")
os.environ.setdefault("NO_BROWSER", "1")

from backend.main import app
