import os
import shutil
import sys
from pathlib import Path


PROJECT_ROOT = Path(os.getenv("PROJECT_TRACKER_ROOT", Path(__file__).resolve().parents[1]))
RUNTIME_ROOT = Path(
    os.getenv(
        "PROJECT_TRACKER_RUNTIME",
        Path(os.getenv("LOCALAPPDATA", str(PROJECT_ROOT / "runtime"))) / "ProjectTrackerAI",
    )
)
DATA_DIR = RUNTIME_ROOT / "data"
REPORTS_DIR = RUNTIME_ROOT / "reports"
DB_PATH = DATA_DIR / "project.db"
SESSION_PATH = RUNTIME_ROOT / "project_tracker_session"
DRIVE_CREDS_PATH = RUNTIME_ROOT / "mycreds.txt"


def ensure_runtime_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def ensure_database() -> str:
    ensure_runtime_dirs()
    if not DB_PATH.exists():
        for candidate in (PROJECT_ROOT / "app" / "data" / "project.db", PROJECT_ROOT / "data" / "project.db"):
            if candidate.exists():
                shutil.copy2(candidate, DB_PATH)
                break
    return str(DB_PATH)


def ensure_runtime_file(filename: str, target: Path) -> str:
    ensure_runtime_dirs()
    if not target.exists():
        candidates = [PROJECT_ROOT / filename]
        if getattr(sys, "frozen", False):
            candidates.append(Path(sys.executable).resolve().parent / filename)
        for source in candidates:
            if source.exists():
                shutil.copy2(source, target)
                break
    return str(target)


def telegram_session_path() -> str:
    session_file = SESSION_PATH.with_suffix(".session")
    ensure_runtime_file("project_tracker_session.session", session_file)
    return str(SESSION_PATH)


def drive_credentials_path() -> str:
    return ensure_runtime_file("mycreds.txt", DRIVE_CREDS_PATH)


def reports_root() -> str:
    ensure_runtime_dirs()
    return str(REPORTS_DIR)
