import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("NEXORA_DATA_DIR", BASE_DIR / "data")).resolve()
PROJECTS_DIR = DATA_DIR / "projects"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
MAX_PROJECT_FILES = int(os.getenv("MAX_PROJECT_FILES", "80"))
MAX_FILE_BYTES = int(os.getenv("MAX_FILE_BYTES", "300000"))
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

BROWSER_RUNS_DIR = DATA_DIR / "browser-runs"
BROWSER_RUNS_DIR.mkdir(parents=True, exist_ok=True)
